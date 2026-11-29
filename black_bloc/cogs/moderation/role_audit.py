"""/roleaudit and the audit's daily loop."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ... import role_audit_buttons as buttons
from ... import role_audit_daily as daily
from ... import role_audit_panel as panel
from ... import role_audit_rules as rules_of
from ...command_visibility import STAFF_ONLY
from ...loops import wait_ready
from ...panels import answer
from ...role_audit_act import refusal_said
from ...settings_store import DB_UNAVAILABLE, GUILD_ONLY, require_staff

log = logging.getLogger(__name__)

LOOP_MINUTES = 10


async def post_rules(interaction: discord.Interaction) -> None:
    """Public, in the channel it was run in; a refusal is private and posts nothing."""
    bot, guild = interaction.client, interaction.guild
    code = rules_of.refusal(bot, guild)
    if code is not None:
        await answer(interaction, refusal_said(bot, guild.id, code))
        return
    guard = getattr(bot, "guard", None)
    if guard is not None and not guard.allows_channel(interaction.channel_id):
        await answer(interaction, guard.refusal_message())
        return
    await interaction.response.send_message(
        rules_of.text(bot, guild), allowed_mentions=discord.AllowedMentions.none()
    )


class RoleAudit(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.last_run_at: str | None = None
        self.last_error: str | None = None

    def loop_health(self, name: str) -> tuple[str | None, str | None]:
        if name == "_daily":
            return (self.last_run_at, self.last_error)
        return (None, None)

    async def cog_load(self) -> None:
        self.bot.add_dynamic_items(*buttons.DYNAMIC_ITEMS)
        if not self.bot.db.is_connected:
            return
        self._daily.start()

    async def cog_unload(self) -> None:
        self._daily.cancel()

    async def run_once(self, now: datetime | None = None) -> None:
        for guild in list(self.bot.guilds):
            await daily.run_daily(self.bot, guild, now)

    @tasks.loop(minutes=LOOP_MINUTES)
    async def _daily(self) -> None:
        if not self.bot.db.is_connected:
            return
        try:
            await self.run_once()
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            log.exception("role audit: the daily run failed")
            return
        self.last_error = None
        self.last_run_at = datetime.now(UTC).isoformat()

    @_daily.before_loop
    async def _before_daily(self) -> None:
        await wait_ready(self.bot, self._daily_stopped)

    @_daily.error
    async def _daily_stopped(self, exc: BaseException) -> None:
        """The loop stops for the life of the process unless it is started again."""
        self.last_error = f"{type(exc).__name__}: {exc}"
        log.error("role audit: the daily loop stopped; restarting it", exc_info=exc)
        self._daily.restart()

    @app_commands.command(
        name="roleaudit", description="People without the member role, and the roles they wear"
    )
    @app_commands.describe(rules="Post the audit's rules in this channel instead")
    @app_commands.default_permissions(STAFF_ONLY)
    async def roleaudit(self, interaction: discord.Interaction, rules: bool = False) -> None:
        if interaction.guild is None:
            await answer(interaction, GUILD_ONLY)
            return
        if not await require_staff(interaction):
            return
        if rules:
            await post_rules(interaction)
            return
        if not self.bot.db.is_connected:
            await answer(interaction, DB_UNAVAILABLE)
            return
        await panel.open_panel(interaction)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(RoleAudit(bot))
