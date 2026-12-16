"""Who is a Member: the one role list and the one test every feature reads."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from typing import Any, NamedTuple

from .settings_store import ROLE_AUDIT_MEMBER_ROLES_KEY

KEY = ROLE_AUDIT_MEMBER_ROLES_KEY

log = logging.getLogger(__name__)
_unworn: dict[int, frozenset[int]] = {}


def ids(values: Iterable[Any] | None) -> frozenset[int]:
    found: set[int] = set()
    for one in values or ():
        try:
            found.add(int(getattr(one, "id", one)))
        except (TypeError, ValueError):
            continue
    return frozenset(found)


def role_list(store: Any, guild_id: int) -> list[int]:
    """The Member roles in their stored order, each once."""
    raw = store.get(int(guild_id), KEY)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "[]")
        except ValueError:
            raw = []
    kept: list[int] = []
    for one in raw if isinstance(raw, list | tuple | set | frozenset) else ():
        try:
            wanted = int(one)
        except (TypeError, ValueError):
            continue
        if wanted not in kept:
            kept.append(wanted)
    return kept


def role_ids(store: Any, guild_id: int) -> frozenset[int]:
    return frozenset(role_list(store, guild_id))


def worn(member: Any) -> frozenset[int]:
    return ids(getattr(member, "roles", ()) or ())


def is_member(member: Any, roles: Iterable[Any] | None) -> bool:
    """Wears one of `roles`; a missing person never is."""
    if member is None:
        return False
    return bool(worn(member) & ids(roles))


def loaded(guild: Any) -> bool:
    """Discord has sent the whole member list, so a person not in it has left."""
    return bool(getattr(guild, "chunked", False)) and not getattr(guild, "unavailable", False)


def everyone(guild: Any) -> list[Any]:
    found = getattr(guild, "members", None) or ()
    return list(found.values() if isinstance(found, dict) else found)


class Roster(NamedTuple):
    """One guild's Member roles and, when the member list is loaded, who wears one."""

    roles: frozenset[int]
    members: frozenset[int] | None

    @property
    def on(self) -> bool:
        return bool(self.roles)

    def standing(self, user_id: Any) -> bool | None:
        """True: a Member or the rule is off. False: not a Member. None: cannot tell yet."""
        if not self.on:
            return True
        if self.members is None:
            return None
        return int(user_id) in self.members


def roster(guild: Any, store: Any) -> Roster:
    roles = role_ids(store, guild.id)
    if not roles or not loaded(guild):
        return Roster(roles, None)
    wearers = [member for member in everyone(guild) if is_member(member, roles)]
    if not any(not getattr(member, "bot", False) for member in wearers):
        if _unworn.get(int(guild.id)) != roles:
            _unworn[int(guild.id)] = roles
            log.warning(
                "member rule: nobody in guild %s wears a Member role %s; nobody is left out",
                guild.id,
                sorted(roles),
            )
        return Roster(roles, None)
    _unworn.pop(int(guild.id), None)
    return Roster(roles, frozenset(int(member.id) for member in wearers))


__all__ = [
    "KEY",
    "Roster",
    "everyone",
    "ids",
    "is_member",
    "loaded",
    "role_ids",
    "role_list",
    "roster",
    "worn",
]
