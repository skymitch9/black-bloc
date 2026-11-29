from __future__ import annotations

import asyncio
import logging
import os
from datetime import UTC, datetime
from typing import Any

import discord
from discord.ext import commands

from .command_errors import install as install_error_handler
from .command_sync import sync_dev_guild
from .command_visibility import install as install_visibility
from .config import Settings
from .guard import TestModeGuard
from .handed_roles import install as install_handed_roles
from .intents import build_intents
from .invite import invite_url
from .one_optout import apply as migrate_one_optout
from .one_test_channel import apply as migrate_test_channel
from .orphaned import install as install_orphaned
from .orphaned import mark as mark_orphaned
from .posts_switch import apply as migrate_posts_switch
from .prefix import no_prefix_commands
from .presence import boot_presence, shutdown_presence
from .role_audit_seed import apply as seed_role_audit
from .runs_genre_format import apply as migrate_runs_genre_format
from .selftest import on_boot as selftest_on_boot
from .settings_store import SettingsStore
from .shadow import install as install_rehearsal_home
from .shadow_one_meaning import apply as migrate_shadow_one_meaning
from .storage.db import Database

log = logging.getLogger(__name__)

COGS: tuple[str, ...] = (
    "black_bloc.cogs.core",
    "black_bloc.cogs.community.role_menus",
    "black_bloc.cogs.community.tempvoice",
    "black_bloc.cogs.community.events",
    "black_bloc.cogs.community.polls",
    "black_bloc.cogs.moderation.honeypot",
    "black_bloc.cogs.content.golive",
    "black_bloc.cogs.content.spotlight",
    "black_bloc.cogs.community.birthdays",
    "black_bloc.cogs.moderation.modmail",
    "black_bloc.cogs.moderation.automod",
    "black_bloc.cogs.moderation.modcmds",
    "black_bloc.cogs.presence",
    "black_bloc.cogs.content.chat",
    "black_bloc.cogs.content.chat_memory",
    "black_bloc.cogs.community.requests",
    "black_bloc.cogs.content.pings",
    "black_bloc.cogs.content.youtube",
    "black_bloc.cogs.content.raidtrain",
    "black_bloc.cogs.content.marathon",
    "black_bloc.cogs.community.applications",
    "black_bloc.cogs.community.posts",
    "black_bloc.cogs.community.frontdoor",
    "black_bloc.cogs.community.minutes",
    "black_bloc.cogs.moderation.quiet_pins",
    "black_bloc.cogs.community.live_blocks",
    "black_bloc.cogs.moderation.sticky",
    "black_bloc.cogs.moderation.structure_backup",
    "black_bloc.cogs.moderation.role_audit",
    "black_bloc.cogs.content.pb_feed",
    "black_bloc.cogs.content.bluesky",
    "black_bloc.cogs.content.points",
    "black_bloc.cogs.community.brackets",
    "black_bloc.cogs.community.questions",
    "black_bloc.cogs.community.ninja",
    "black_bloc.cogs.community.sports",
    "black_bloc.cogs.content.runs",
)


class BlackBlocBot(commands.Bot):
    def __init__(self, settings: Settings) -> None:
        db = Database(settings.database_path)
        store = SettingsStore(db, settings)
        super().__init__(
            command_prefix=no_prefix_commands,
            intents=build_intents(),
            help_command=None,
            **boot_presence(store),
        )
        self.settings = settings
        self.started_at = datetime.now(UTC)
        self.db = db
        self.store = store
        self._background: list[asyncio.Task] = []
        self.exit_now = os._exit
        self.guard: TestModeGuard | None = None
        if settings.test_mode:
            self.guard = TestModeGuard(self, settings.test_channel_id)
            self.guard.install()

    def dispatch(self, event_name: str, /, *args: Any, **kwargs: Any) -> None:
        if event_name == "interaction" and args:
            mark_orphaned(self, args[0])
        super().dispatch(event_name, *args, **kwargs)

    async def setup_hook(self) -> None:
        install_error_handler(self)
        install_orphaned(self)
        await self.db.connect()
        await self.store.load()
        await self._migrate_posts_switch()
        await self._migrate_test_channel()
        await self._migrate_shadow_one_meaning()
        await self._migrate_one_optout()
        await self._migrate_runs_genre_format()
        await self._seed_role_audit()
        install_rehearsal_home(self)
        self._apply_boot_presence()
        log.info("database ready at %s", self.settings.database_path)
        log.info("invite URL: %s", invite_url(self))
        await self._load_cogs()
        await sync_dev_guild(self, self.settings.dev_guild_id)
        install_visibility(self)
        install_handed_roles(self)
        self._start_api()

    async def _migrate_posts_switch(self) -> None:
        """Before any cog loads, so no sticky Desk ever reads a rehearsing row as live."""
        try:
            if await migrate_posts_switch(self):
                await self.store.load()
        except Exception:
            log.exception("posts switch: the boot migration failed; stickies fall back to held")

    async def _migrate_test_channel(self) -> None:
        """Before the guard learns the test channel, so it learns the one the migration wrote."""
        try:
            if await migrate_test_channel(self):
                await self.store.load()
        except Exception:
            log.exception("one test channel: the boot migration failed; the overrides are unread")

    async def _migrate_shadow_one_meaning(self) -> None:
        """Before any cog loads, so no cog reads a folded or retired switch."""
        try:
            if await migrate_shadow_one_meaning(self):
                await self.store.load()
        except Exception:
            log.exception("shadow one meaning: the boot migration failed; retired rows stay unread")

    async def _migrate_one_optout(self) -> None:
        """Before any cog loads, so every announcer's first read finds the one opt-out table."""
        try:
            await migrate_one_optout(self)
        except Exception:
            log.exception("one opt-out: the boot migration failed; the old stores still hold them")

    async def _migrate_runs_genre_format(self) -> None:
        """Before any cog loads, so the runs page and /runs only ever read the house spelling."""
        try:
            await migrate_runs_genre_format(self)
        except Exception:
            log.exception(
                "runs genre format: the boot migration failed; genres keep their spelling"
            )

    async def _seed_role_audit(self) -> None:
        """Before the audit cog loads, so its first daily tick reads the seeded roles."""
        try:
            await seed_role_audit(self)
        except Exception:
            log.exception("role audit seed: the boot seed failed; the audit keeps its stored roles")

    def _apply_boot_presence(self) -> None:
        """setup_hook runs before IDENTIFY, so the stored sentence is the one Discord is sent."""
        wanted = boot_presence(self.store, self.settings.dev_guild_id)
        self.status = wanted.get("status") or discord.Status.online
        self.activity = wanted.get("activity")

    async def _say_shutting_down(self) -> None:
        """Red again for the last second of a planned shutdown; never worth delaying close."""
        wanted = shutdown_presence(self.store, self.settings.dev_guild_id)
        if not wanted:
            return
        try:
            await self.change_presence(**wanted)
        except Exception as exc:
            log.debug("presence: the shutdown status was not set — %s: %s", type(exc).__name__, exc)

    async def _load_cogs(self) -> None:
        for name in COGS:
            await self.load_extension(name)
            log.info("loaded cog %s", name)

    def _start_api(self) -> None:
        if not self.settings.api_enabled:
            return
        from .api.server import start_api

        self._background.append(asyncio.create_task(start_api(self), name="api"))

    async def on_ready(self) -> None:
        assert self.user is not None
        log.info("logged in as %s (%s); %d guild(s)", self.user, self.user.id, len(self.guilds))
        await selftest_on_boot(self)

    async def close(self) -> None:
        await self._say_shutting_down()
        visibility = getattr(self, "command_visibility", None)
        if visibility is not None and visibility.task is not None:
            visibility.task.cancel()
        for task in self._background:
            task.cancel()
        await self.db.close()
        await super().close()
