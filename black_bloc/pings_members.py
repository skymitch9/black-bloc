"""Member-only ping picking: who may give themselves a ping role while the switch is on."""

from __future__ import annotations

from typing import Any

from discord.utils import escape_markdown

from . import role_audit as ra
from . import role_audit_store as audit_store
from .settings_store import (
    PINGS_MEMBER_ONLY_DEFAULTS,
    PINGS_MEMBER_ONLY_KEY,
    PINGS_MEMBER_ONLY_ONBOARDING_KEY,
    PINGS_MEMBER_ONLY_REPURPOSED_KEY,
    PINGS_MEMBER_ONLY_SAID_KEY,
    PINGS_MEMBER_ONLY_UNMANAGED_KEY,
    PINGS_MEMBER_ONLY_UNSET_KEY,
    ROLE_AUDIT_MEMBER_ROLES_KEY,
    ROLE_AUDIT_SKIP_ROLES_KEY,
)

KEY = PINGS_MEMBER_ONLY_KEY
LEFT_ATTR = "_pings_onboarding_left"


def switched_on(bot: Any, guild_id: int) -> bool:
    return bool(bot.store.get(guild_id, KEY))


def member_ids(bot: Any, guild_id: int) -> frozenset[int]:
    return ra.ids(bot.store.get(guild_id, ROLE_AUDIT_MEMBER_ROLES_KEY))


def unset(bot: Any, guild_id: int) -> bool:
    """On, but the audit names no member role: the switch refuses nobody."""
    return switched_on(bot, guild_id) and not member_ids(bot, guild_id)


def word(bot: Any, guild_id: int, key: str, **fields: Any) -> str:
    try:
        return str(bot.store.get(guild_id, key)).format_map(fields)
    except Exception:
        return str(PINGS_MEMBER_ONLY_DEFAULTS[key]).format_map(fields)


async def kept(bot: Any, guild_id: int) -> frozenset[int]:
    if not getattr(bot.db, "is_connected", False):
        return frozenset()
    return await audit_store.kept_ids(bot.db, guild_id)


async def is_guest(bot: Any, guild: Any, member: Any) -> bool:
    """The role audit's own rule: no member role, no skip role, not kept, not a bot."""
    if not switched_on(bot, guild.id) or member is None or getattr(member, "bot", False):
        return False
    wanted = member_ids(bot, guild.id)
    if not wanted:
        return False
    rule = ra.Rule(
        guild_id=int(guild.id),
        member_ids=wanted,
        skip_ids=ra.ids(bot.store.get(guild.id, ROLE_AUDIT_SKIP_ROLES_KEY)),
        kept=await kept(bot, guild.id),
    )
    return ra.skip_reason(member, rule) is None


def role_name(bot: Any, guild: Any) -> str:
    found = [
        escape_markdown(str(getattr(guild.get_role(one), "name", None) or one))
        for one in sorted(member_ids(bot, guild.id))
    ]
    return " or ".join(found)


async def refusal(bot: Any, guild: Any, member: Any) -> str | None:
    """The sentence a guest is told, or None for anybody the switch lets through."""
    if not await is_guest(bot, guild, member):
        return None
    return word(bot, guild.id, PINGS_MEMBER_ONLY_SAID_KEY, role=role_name(bot, guild))


def onboarding_line(bot: Any, guild_id: int) -> str:
    return word(bot, guild_id, PINGS_MEMBER_ONLY_ONBOARDING_KEY)


def unmanaged(bot: Any, guild_id: int) -> bool:
    """On, but onboarding is not Black Bloc's to write: whatever prompts are there stay."""
    from .pings import ONBOARDING_MANAGED_KEY

    return switched_on(bot, guild_id) and not bot.store.get(guild_id, ONBOARDING_MANAGED_KEY)


def note_left(bot: Any, guild_id: int, titles: Any) -> None:
    """What the last members-only pass had to leave on the screen; memory, like the refusals."""
    found = getattr(bot, LEFT_ATTR, None)
    if found is None:
        found = {}
        setattr(bot, LEFT_ATTR, found)
    if titles:
        found[int(guild_id)] = tuple(str(one) for one in titles)
    else:
        found.pop(int(guild_id), None)


def left(bot: Any, guild_id: int) -> tuple[str, ...]:
    return tuple((getattr(bot, LEFT_ATTR, None) or {}).get(int(guild_id), ()))


def left_lines(bot: Any, guild_id: int) -> list[str]:
    from .pings import ONBOARDING_MANAGED_KEY

    titles = left(bot, guild_id)
    if not (
        titles and switched_on(bot, guild_id) and bot.store.get(guild_id, ONBOARDING_MANAGED_KEY)
    ):
        return []
    named = ", ".join(f"**{escape_markdown(one)}**" for one in titles)
    return [word(bot, guild_id, PINGS_MEMBER_ONLY_REPURPOSED_KEY, prompts=named)]


def staff_line(bot: Any, guild_id: int) -> str | None:
    return word(bot, guild_id, PINGS_MEMBER_ONLY_UNSET_KEY) if unset(bot, guild_id) else None


def staff_lines(bot: Any, guild_id: int) -> list[str]:
    found = [staff_line(bot, guild_id)]
    if unmanaged(bot, guild_id):
        found.append(word(bot, guild_id, PINGS_MEMBER_ONLY_UNMANAGED_KEY))
    found.extend(left_lines(bot, guild_id))
    return [one for one in found if one]


__all__ = [
    "KEY",
    "is_guest",
    "left",
    "left_lines",
    "member_ids",
    "note_left",
    "onboarding_line",
    "refusal",
    "role_name",
    "staff_line",
    "staff_lines",
    "switched_on",
    "unmanaged",
    "unset",
    "word",
]
