"""The role audit's rules, built from what the audit does right now; never a settings key."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from discord.utils import escape_markdown

from . import role_audit as ra
from . import role_audit_act as act
from .settings_store import (
    DEFAULT_TIMEZONE_KEY,
    ROLE_AUDIT_DM_KEY,
    ROLE_AUDIT_HOUR_KEY,
    ROLE_AUDIT_MEMBER_ROLES_KEY,
    ROLE_AUDIT_SKIP_ROLES_KEY,
    ROLE_AUDIT_STALE_KEY,
)

LIMIT = 2000
NAMES_SHOWN = 10
TITLE = "**Role audit rules**"


def refusal(bot: Any, guild: Any) -> str | None:
    """Off, or no member role: there are no rules to post, and the audit says why."""
    if act.mode_of(bot, guild.id) != act.ON:
        return act.OFF
    if not ra.ids(bot.store.get(guild.id, ROLE_AUDIT_MEMBER_ROLES_KEY)):
        return ra.NO_MEMBER_ROLE
    return None


def names(guild: Any, role_ids: Iterable[Any], shown: int = NAMES_SHOWN) -> str:
    found = [
        f"**{escape_markdown(str(getattr(guild.get_role(one), 'name', None) or one))}**"
        for one in sorted(ra.ids(role_ids))
    ]
    more = len(found) - shown
    listed = found[:shown] if more > 0 else found
    if more > 0:
        listed.append(f"{more} more")
    if len(listed) < 2:
        return "".join(listed)
    return f"{', '.join(listed[:-1])} or {listed[-1]}"


def member_rule(bot: Any, guild: Any, shown: int = NAMES_SHOWN) -> str:
    roles = names(guild, bot.store.get(guild.id, ROLE_AUDIT_MEMBER_ROLES_KEY), shown)
    return (
        f"The audit looks at everyone who does not wear {roles}, bots excepted, and lists the "
        "roles they wear."
    )


def skip_rule(bot: Any, guild: Any, shown: int = NAMES_SHOWN) -> str | None:
    skipped = bot.store.get(guild.id, ROLE_AUDIT_SKIP_ROLES_KEY)
    if not ra.ids(skipped):
        return None
    return f"Anyone who wears {names(guild, skipped, shown)} is never on the audit."


def daily_rule(bot: Any, guild: Any) -> str:
    hour = int(bot.store.get(guild.id, ROLE_AUDIT_HOUR_KEY))
    zone = bot.store.get(guild.id, DEFAULT_TIMEZONE_KEY) or "UTC"
    return (
        f"Black Bloc runs the audit by itself once a day, in the {hour:02d}:00 hour ({zone}), and "
        "tells staff only when someone new is on the list."
    )


def confirm_rule(bot: Any, guild: Any) -> str:
    minutes = int(bot.store.get(guild.id, ROLE_AUDIT_STALE_KEY))
    return (
        "Nothing is removed until a staff member ticks people on the list and confirms. Only the "
        "roles that list showed come off, and only from someone who still has no member role. "
        f"A list older than {minutes} minutes is run again first."
    )


def never_rule(bot: Any, guild: Any, shown: int = NAMES_SHOWN) -> str:
    kept = ra.ids(bot.store.get(guild.id, key) for key in act.RE_APPLIED_KEYS)
    tail = f", or {names(guild, kept, shown)}" if kept else ""
    return (
        "These roles never come off: a role managed by Discord or an app, a role at or above "
        f"Black Bloc's own{tail}."
    )


def keep_rule(bot: Any, guild: Any) -> str:
    return (
        "Staff can **Keep** a person, which leaves them off the audit until staff stop keeping "
        "them."
    )


def revert_rule(bot: Any, guild: Any) -> str:
    return (
        "Every removal is recorded, and **Revert** puts back what it took, once; a timed role "
        "comes back only while its time and its event have not run out."
    )


def dm_rule(bot: Any, guild: Any) -> str:
    if bot.store.get(guild.id, ROLE_AUDIT_DM_KEY):
        return "A person whose roles are removed is sent a DM naming them."
    return "Nobody is sent a DM when their roles are removed."


def sentences(bot: Any, guild: Any, shown: int = NAMES_SHOWN) -> list[str]:
    found = [
        member_rule(bot, guild, shown),
        skip_rule(bot, guild, shown),
        daily_rule(bot, guild),
        confirm_rule(bot, guild),
        never_rule(bot, guild, shown),
        keep_rule(bot, guild),
        revert_rule(bot, guild),
        dm_rule(bot, guild),
    ]
    return [one for one in found if one]


def text(bot: Any, guild: Any) -> str:
    """Inside one Discord message: long role lists shrink before anything is cut."""
    for shown in (NAMES_SHOWN, 3, 1):
        body = "\n".join([TITLE, *(f"- {one}" for one in sentences(bot, guild, shown))])
        if len(body) <= LIMIT:
            return body
    return body[:LIMIT]


__all__ = [
    "LIMIT",
    "TITLE",
    "confirm_rule",
    "daily_rule",
    "dm_rule",
    "keep_rule",
    "member_rule",
    "never_rule",
    "refusal",
    "revert_rule",
    "sentences",
    "skip_rule",
    "text",
]
