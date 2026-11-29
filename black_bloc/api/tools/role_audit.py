from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, Request

from ... import role_audit as ra
from ... import role_audit_act as act
from ... import role_audit_store as store
from ...logkinds import VIA_WEBSITE
from ...settings_store import ROLE_AUDIT_MEMBER_ROLES_KEY
from ..auth import Refused, staff_dependency
from ..names import avatar_url, site_words
from ..writes import (
    actor_for,
    reader_dependency,
    require_db,
    require_guild,
    wanted_id,
    writer_dependency,
)
from .members import hex_colour

HISTORY_LIMIT = 50
REASON_MAX = 300
REASON_TOO_LONG = (
    "That reason is {given} characters and the audit keeps {most}, so nobody was kept. "
    "Shorten it and press Keep again."
)
USER = re.compile(r"<@!?(\d+)>")
ROLE = re.compile(r"<@&(\d+)>")
STATUS = {
    act.OFF: (409, "audit_off"),
    ra.NO_MEMBER_ROLE: (409, "no_member_role"),
    ra.NOT_CHUNKED: (503, "member_list_incomplete"),
    act.STALE: (409, "stale_run"),
    "nobody": (400, "nobody_ticked"),
    "done": (409, "already_reverted"),
    act.GUARDED: (409, "test_mode"),
    "refused": (502, "discord_refused"),
}


def plain(guild: Any, text: Any) -> str:
    """The act's Discord markup as the page shows it: people and roles by name."""

    def person(found: re.Match[str]) -> str:
        member = guild.get_member(int(found[1]))
        return str(getattr(member, "display_name", None) or found[1])

    def role(found: re.Match[str]) -> str:
        return str(getattr(guild.get_role(int(found[1])), "name", None) or found[1])

    return str(site_words(guild, ROLE.sub(role, USER.sub(person, str(text or "")))))


def refused_with(guild: Any, done: act.Done) -> None:
    status, error = STATUS.get(done.code, (409, done.code or "refused"))
    raise Refused(status, error, plain(guild, done.said))


def name_of(guild: Any, user_id: Any) -> str | None:
    if not user_id:
        return None
    member = guild.get_member(int(user_id))
    return str(getattr(member, "display_name", None) or user_id)


def person_fields(guild: Any, user_id: Any, name: Any = None) -> dict[str, Any]:
    member = guild.get_member(int(user_id))
    return {
        "user_id": str(user_id),
        "name": str(getattr(member, "display_name", None) or name or user_id),
        "here": member is not None,
        "avatar": avatar_url(member) if member is not None else None,
    }


def role_fields(guild: Any, role_id: Any) -> dict[str, Any]:
    role = guild.get_role(int(role_id))
    return {
        "role_id": str(role_id),
        "role_name": str(getattr(role, "name", None) or role_id),
        "color": hex_colour(role) if role is not None else None,
    }


def person_row(bot: Any, guild: Any, one: dict[str, Any]) -> dict[str, Any]:
    rows = one["rows"]
    return {
        **person_fields(guild, one["user_id"], one["name"]),
        "remove": [
            {**role_fields(guild, row["role_id"]), "how": row["how"]}
            for row in rows
            if row["verdict"] == ra.REMOVABLE
        ],
        "cant": [
            {**role_fields(guild, row["role_id"]), "why": row["why"],
             "why_said": act.cant_said(bot, guild.id, row["why"])}
            for row in rows
            if row["verdict"] != ra.REMOVABLE
        ],
    }


def refusal_now(bot: Any, guild: Any) -> dict[str, Any] | None:
    """What a run would refuse with right now, read without asking Discord for anything."""
    if act.mode_of(bot, guild.id) != act.ON:
        code = act.OFF
    else:
        code = ra.refusal(guild, bot.store.get(guild.id, ROLE_AUDIT_MEMBER_ROLES_KEY))
    if code is None:
        return None
    return {"code": code, "message": plain(guild, act.refusal_said(bot, guild.id, code))}


async def current(bot: Any, guild: Any) -> dict[str, Any]:
    run_row = await store.latest_run(bot.db, guild.id)
    people = await store.run_people(bot.db, run_row["id"]) if run_row is not None else []
    shown = [person_row(bot, guild, one) for one in people]
    return {
        "mode": act.mode_of(bot, guild.id),
        "refusal": refusal_now(bot, guild),
        "run": None if run_row is None else {
            "id": int(run_row["id"]),
            "ran_at": run_row["ran_at"],
            "ran_by": str(run_row["ran_by"]) if run_row["ran_by"] else None,
            "ran_by_name": name_of(guild, run_row["ran_by"]),
            "source": run_row["source"],
            "stale": act.is_stale(bot, guild.id, run_row),
            "people": len(shown),
            "roles": sum(len(one["remove"]) for one in shown),
        },
        "people": shown,
    }


async def kept(bot: Any, guild: Any) -> list[dict[str, Any]]:
    return [
        {
            **person_fields(guild, row["user_id"]),
            "reason": row["reason"],
            "kept_by": str(row["kept_by"]) if row["kept_by"] else None,
            "kept_by_name": name_of(guild, row["kept_by"]),
            "kept_at": row["kept_at"],
        }
        for row in await store.kept(bot.db, guild.id)
    ]


def removal_row(guild: Any, row: Any) -> dict[str, Any]:
    return {
        **person_fields(guild, row["user_id"]),
        **role_fields(guild, row["role_id"]),
        "how": row["how"],
        "returned": row["returned"],
    }


async def history(bot: Any, guild: Any) -> list[dict[str, Any]]:
    found = []
    for row in await store.history(bot.db, guild.id, HISTORY_LIMIT):
        found.append({
            "confirm_id": int(row["id"]),
            "run_id": int(row["run_id"]),
            "confirmed_by": str(row["confirmed_by"]) if row["confirmed_by"] else None,
            "confirmed_by_name": name_of(guild, row["confirmed_by"]),
            "confirmed_at": row["confirmed_at"],
            "via": row["via"],
            "people": int(row["people"]),
            "roles": int(row["roles"]),
            "reverted_at": row["reverted_at"],
            "reverted_by_name": name_of(guild, row["reverted_by"]),
            "removals": [
                removal_row(guild, one) for one in await store.removals_of(bot.db, row["id"])
            ],
        })
    return found


def user_ids(payload: dict[str, Any] | None) -> list[str]:
    given = (payload or {}).get("user_ids")
    return [str(one) for one in given] if isinstance(given, list) else []


def answered(guild: Any, done: act.Done) -> dict[str, Any]:
    if done.code:
        refused_with(guild, done)
    return {
        "ok": bool(done.ok),
        "message": plain(guild, done.said),
        "confirm_id": done.confirm_id,
        "people": done.people,
        "roles": done.roles,
    }


def build_router(bot: Any) -> APIRouter:
    writer = writer_dependency(bot)
    router = APIRouter(
        prefix="/api/role-audit",
        tags=["role-audit"],
        dependencies=[Depends(staff_dependency(bot))],
    )
    reader = [Depends(reader_dependency(bot))]

    def ready() -> Any:
        guild = require_guild(bot)
        require_db(bot)
        return guild

    @router.get("", dependencies=reader)
    async def role_audit_current() -> dict[str, Any]:
        guild = ready()
        return await current(bot, guild)

    @router.get("/kept", dependencies=reader)
    async def role_audit_kept() -> list[dict[str, Any]]:
        guild = ready()
        return await kept(bot, guild)

    @router.get("/history", dependencies=reader)
    async def role_audit_history() -> list[dict[str, Any]]:
        guild = ready()
        return await history(bot, guild)

    @router.post("/run")
    async def role_audit_run(request: Request) -> dict[str, Any]:
        who = await writer(request)
        guild = ready()
        found = await act.run(
            bot, guild, by=actor_for(bot, who, guild), source=store.SITE, via=VIA_WEBSITE
        )
        if found.code is not None:
            refused_with(guild, act.Done(False, act.refusal_said(bot, guild.id, found.code),
                                         found.code))
        return await current(bot, guild)

    @router.post("/remove")
    async def role_audit_remove(
        request: Request, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = ready()
        done = await act.remove_checked(
            bot, guild, actor_for(bot, who, guild), (payload or {}).get("run_id"),
            user_ids(payload), via=VIA_WEBSITE,
        )
        return answered(guild, done)

    @router.post("/keep")
    async def role_audit_keep(
        request: Request, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = ready()
        reason = str((payload or {}).get("reason") or "").strip() or None
        if reason and len(reason) > REASON_MAX:
            raise Refused(400, "reason_too_long", REASON_TOO_LONG.format(most=REASON_MAX,
                                                                         given=len(reason)))
        done = await act.keep(
            bot, guild, actor_for(bot, who, guild), user_ids(payload), reason=reason,
            via=VIA_WEBSITE,
        )
        return answered(guild, done)

    @router.post("/unkeep")
    async def role_audit_unkeep(
        request: Request, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = ready()
        done = await act.unkeep(
            bot, guild, actor_for(bot, who, guild), user_ids(payload), via=VIA_WEBSITE
        )
        return answered(guild, done)

    @router.post("/history/{confirm_id}/revert")
    async def role_audit_revert(request: Request, confirm_id: str) -> dict[str, Any]:
        who = await writer(request)
        guild = ready()
        done = await act.revert(
            bot, guild, actor_for(bot, who, guild), wanted_id(confirm_id), via=VIA_WEBSITE
        )
        return answered(guild, done)

    return router
