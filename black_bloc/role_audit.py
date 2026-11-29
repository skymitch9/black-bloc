"""The role audit's rule: who is on the list, and what each role they wear is."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any, NamedTuple

REMOVABLE = "removable"
CANT = "cant"
EXCLUDED = "excluded"

MANAGED = "managed"
ABOVE = "above"
RE_APPLIED = "re_applied"

PLAIN = "plain"
PINGS = "pings"
TIMED = "timed"

NO_MEMBER_ROLE = "no_member_role"
NOT_CHUNKED = "not_chunked"

LEFT = "left"
NOW_MEMBER = "now_member"
SKIP_ROLE = "skip_role"
KEPT = "kept"
NOTHING_LEFT = "nothing_left"


class Verdict(NamedTuple):
    """One role one listed person wears."""

    role_id: int
    verdict: str
    why: str = ""
    how: str = ""


class Person(NamedTuple):
    user_id: int
    name: str
    verdicts: tuple[Verdict, ...]

    @property
    def removable(self) -> tuple[Verdict, ...]:
        return tuple(one for one in self.verdicts if one.verdict == REMOVABLE)


class Rule(NamedTuple):
    """Everything the rule reads besides the member, gathered once per run."""

    guild_id: int
    member_ids: frozenset[int]
    skip_ids: frozenset[int] = frozenset()
    kept: frozenset[int] = frozenset()
    re_applied: frozenset[int] = frozenset()
    pings: frozenset[int] = frozenset()
    grants: frozenset[tuple[int, int]] = frozenset()
    top_position: int = 0


def ids(values: Iterable[Any] | None) -> frozenset[int]:
    found: set[int] = set()
    for one in values or ():
        try:
            found.add(int(getattr(one, "id", one)))
        except (TypeError, ValueError):
            continue
    return frozenset(found)


def worn(member: Any) -> frozenset[int]:
    return ids(getattr(member, "roles", ()) or ())


def top_position(guild: Any) -> int:
    me = getattr(guild, "me", None)
    top = getattr(me, "top_role", None)
    return int(getattr(top, "position", 0) or 0)


def is_everyone(role: Any, guild_id: int) -> bool:
    default = getattr(role, "is_default", None)
    if callable(default) and default():
        return True
    return int(role.id) == int(guild_id)


def is_managed(role: Any) -> bool:
    return bool(getattr(role, "managed", False))


def verdict_of(role: Any, user_id: int, rule: Rule) -> Verdict | None:
    if is_everyone(role, rule.guild_id):
        return None
    role_id = int(role.id)
    if is_managed(role):
        return Verdict(role_id, CANT, MANAGED)
    if int(getattr(role, "position", 0) or 0) >= rule.top_position:
        return Verdict(role_id, CANT, ABOVE)
    if role_id in rule.re_applied:
        return Verdict(role_id, EXCLUDED, RE_APPLIED)
    if role_id in rule.pings:
        return Verdict(role_id, REMOVABLE, how=PINGS)
    if (int(user_id), role_id) in rule.grants:
        return Verdict(role_id, REMOVABLE, how=TIMED)
    return Verdict(role_id, REMOVABLE, how=PLAIN)


def verdicts_of(member: Any, rule: Rule) -> tuple[Verdict, ...]:
    found = (verdict_of(role, int(member.id), rule) for role in getattr(member, "roles", ()) or ())
    return tuple(one for one in found if one is not None)


def skip_reason(member: Any, rule: Rule) -> str | None:
    """Why a person is not on the list before their roles are even looked at."""
    if member is None:
        return LEFT
    held = worn(member)
    if held & rule.member_ids:
        return NOW_MEMBER
    if held & rule.skip_ids:
        return SKIP_ROLE
    if int(member.id) in rule.kept:
        return KEPT
    return None


def person_of(member: Any, rule: Rule) -> Person | None:
    if getattr(member, "bot", False) or not rule.member_ids or skip_reason(member, rule):
        return None
    verdicts = verdicts_of(member, rule)
    if not any(one.verdict == REMOVABLE for one in verdicts):
        return None
    name = str(getattr(member, "display_name", None) or getattr(member, "name", "") or member.id)
    return Person(int(member.id), name, verdicts)


def listed(members: Iterable[Any], rule: Rule) -> list[Person]:
    found = [one for one in (person_of(member, rule) for member in members or ()) if one]
    return sorted(found, key=lambda one: (one.name.lower(), one.user_id))


def refusal(guild: Any, member_ids: Iterable[Any] | None) -> str | None:
    """The audit refuses a blank member role and a member cache Discord has not finished."""
    if not ids(member_ids):
        return NO_MEMBER_ROLE
    if not getattr(guild, "chunked", False):
        return NOT_CHUNKED
    return None


def still_removable(member: Any, stored: Iterable[int], rule: Rule) -> list[Verdict]:
    """At the click: only roles stored for them in that run, still worn and still removable."""
    wanted = {int(one) for one in stored or ()}
    return [
        one
        for one in verdicts_of(member, rule)
        if one.role_id in wanted and one.verdict == REMOVABLE
    ]


def recheck(member: Any, stored: Iterable[int], rule: Rule) -> tuple[str | None, list[Verdict]]:
    """(why they are skipped, or None) and what comes off them when they are not."""
    why = skip_reason(member, rule)
    if why is not None:
        return why, []
    taking = still_removable(member, stored, rule)
    return (None, taking) if taking else (NOTHING_LEFT, [])


__all__ = [
    "ABOVE",
    "CANT",
    "EXCLUDED",
    "KEPT",
    "LEFT",
    "MANAGED",
    "NOTHING_LEFT",
    "NOT_CHUNKED",
    "NOW_MEMBER",
    "NO_MEMBER_ROLE",
    "PINGS",
    "PLAIN",
    "REMOVABLE",
    "RE_APPLIED",
    "SKIP_ROLE",
    "TIMED",
    "Person",
    "Rule",
    "Verdict",
    "ids",
    "is_everyone",
    "listed",
    "person_of",
    "recheck",
    "refusal",
    "skip_reason",
    "still_removable",
    "top_position",
    "verdict_of",
    "verdicts_of",
    "worn",
]
