"""The role audit's daily run: once, in its hour, and a post only when someone is new."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import discord

from . import role_audit_act as act
from . import role_audit_store as store
from .actionlog import log_action
from .role_audit import Person
from .settings_store import DEFAULT_TIMEZONE_KEY, ROLE_AUDIT_HOUR_KEY
from .timezones import zone

NOT_YET = "not_yet"
DONE_TODAY = "done_today"
QUIET = "quiet"
POSTED = "posted"
FAILED = "failed"


def local_now(bot: Any, guild_id: int, now: datetime | None = None) -> datetime:
    moment = now or datetime.now(UTC)
    return moment.astimezone(zone(bot.store.get(guild_id, DEFAULT_TIMEZONE_KEY)) or UTC)


def daily_text(bot: Any, guild_id: int, people: list[Person]) -> str:
    lines = [
        act.word(bot, guild_id, "role_audit_person_line", member=act.member_of(one.user_id),
                 roles=act.roles_of(v.role_id for v in one.removable))
        for one in people
    ]
    head = act.word(bot, guild_id, "role_audit_daily_text", lines="{lines}")
    room = act.NOTICE_LIMIT - len(head)
    body: list[str] = []
    for line in lines:
        if len("\n".join([*body, line])) > room:
            break
        body.append(line)
    return head.replace("{lines}", "\n".join(body))[: act.NOTICE_LIMIT]


async def post_new(bot: Any, guild: Any, run_id: int, people: list[Person]) -> bool:
    from .role_audit_buttons import open_view

    details = {"run_id": run_id, "users": [one.user_id for one in people]}
    target, where = act.notice_target(bot, guild)
    if target is None:
        await log_action(bot, guild, "role_audit.post_failed", details=details | {"reason": where})
        return False
    try:
        message = await target.send(
            daily_text(bot, guild.id, people),
            view=open_view(bot, guild.id),
            allowed_mentions=discord.AllowedMentions.none(),
        )
    except Exception as exc:
        await log_action(bot, guild, "role_audit.post_failed",
                         details=details | {"reason": f"{type(exc).__name__}: {exc}"[:300]})
        return False
    await log_action(bot, guild, "role_audit.posted",
                     details=details | {"channel_id": int(target.id), "message_id": message.id})
    return True


async def run_daily(bot: Any, guild: Any, now: datetime | None = None) -> str | None:
    """Only in role_audit_hour, once a day; a refusal is silent and leaves the day unstamped."""
    if act.mode_of(bot, guild.id) != act.ON or getattr(guild, "unavailable", False):
        return None
    local = local_now(bot, guild.id, now)
    if local.hour != int(bot.store.get(guild.id, ROLE_AUDIT_HOUR_KEY)):
        return NOT_YET
    day = local.date().isoformat()
    if await store.last_day(bot.db, guild.id) == day:
        return DONE_TODAY
    found = await act.run(bot, guild, source=store.DAILY)
    if found.code is not None:
        return found.code
    await store.set_day(bot.db, guild.id, day)
    await store.forget_announced(bot.db, guild.id, [one.user_id for one in found.people])
    announced = await store.announced_ids(bot.db, guild.id)
    new = [one for one in found.people if one.user_id not in announced]
    if not new:
        return QUIET
    if not await post_new(bot, guild, found.run_id, new):
        return FAILED
    await store.add_announced(bot.db, guild.id, [one.user_id for one in new])
    return POSTED


__all__ = ["DONE_TODAY", "FAILED", "NOT_YET", "POSTED", "QUIET", "daily_text", "run_daily"]
