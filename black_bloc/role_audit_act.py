"""The role audit's moves: run, remove the ticked, revert, keep, stop keeping."""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple

import discord

from . import role_audit as ra
from . import role_audit_store as store
from . import rolegrants as grants
from . import timed_roles_by_hand as hand
from .actionlog import log_action
from .golive import parse_ts
from .logkinds import VIA_DISCORD, kind_via
from .settings_store import (
    ROLE_AUDIT_CHANNEL_KEY,
    ROLE_AUDIT_DEFAULTS,
    ROLE_AUDIT_DM_KEY,
    ROLE_AUDIT_MEMBER_ROLES_KEY,
    ROLE_AUDIT_MODE_KEY,
    ROLE_AUDIT_SKIP_ROLES_KEY,
    ROLE_AUDIT_STALE_KEY,
)

log = logging.getLogger(__name__)

ON = "on"
OFF = "off"
LOCKS_ATTR = "_role_audit_locks"
NOTICE_LIMIT = 2000
RE_APPLIED_KEYS: tuple[str, ...] = ("golive_live_role_id", "birthday_role_id")
SKIP_WORDS = {
    ra.NOW_MEMBER: "role_audit_now_member_word",
    ra.KEPT: "role_audit_kept_word",
    ra.SKIP_ROLE: "role_audit_skip_role_word",
    ra.LEFT: "role_audit_left_word",
    ra.NOTHING_LEFT: "role_audit_nothing_left_word",
}
CANT_WORDS = {
    ra.MANAGED: "role_audit_managed_word",
    ra.ABOVE: "role_audit_above_word",
    ra.RE_APPLIED: "role_audit_re_applied_word",
}
REFUSALS = {
    OFF: "role_audit_off_said",
    ra.NO_MEMBER_ROLE: "role_audit_no_member_said",
    ra.NOT_CHUNKED: "role_audit_not_chunked_said",
}
STALE = "stale"
GUARDED = "guarded"
LEFT = "left"
ROLE_GONE = "role_gone"
PASSED = "passed"
ENDED = "ended"
REFUSED = "refused"


class Done(NamedTuple):
    """What one move answered with: the sentence, and what the site half will read."""

    ok: bool
    said: str
    code: str = ""
    confirm_id: int | None = None
    people: int = 0
    roles: int = 0


def word(bot: Any, guild_id: int, key: str, limit: int | None = None, **fields: Any) -> str:
    """Checklist 17: staff words that will not fill fall back to the shipped ones."""
    try:
        text = str(bot.store.get(guild_id, key)).format_map(fields)
    except Exception:
        text = str(ROLE_AUDIT_DEFAULTS[key]).format_map(fields)
    return text[:limit] if limit else text


def mode_of(bot: Any, guild_id: int) -> str:
    return ON if str(bot.store.get(guild_id, ROLE_AUDIT_MODE_KEY)) == ON else OFF


def audit_lock(bot: Any, guild_id: int) -> asyncio.Lock:
    found = getattr(bot, LOCKS_ATTR, None)
    if found is None:
        found = {}
        setattr(bot, LOCKS_ATTR, found)
    return found.setdefault(int(guild_id), asyncio.Lock())


def member_of(user_id: Any) -> str:
    return f"<@{int(user_id)}>"


def roles_of(role_ids: Iterable[Any]) -> str:
    return ", ".join(f"<@&{int(one)}>" for one in role_ids)


def actor_id(actor: Any) -> int | None:
    found = getattr(actor, "id", actor)
    return int(found) if isinstance(found, int) else None


def staff_of(actor: Any) -> str:
    found = actor_id(actor)
    return f"<@{found}>" if found else "Black Bloc"


def refusal_said(bot: Any, guild_id: int, code: str) -> str:
    return word(bot, guild_id, REFUSALS[code])


def why_said(bot: Any, guild_id: int, why: str) -> str:
    return word(bot, guild_id, SKIP_WORDS[why])


def cant_said(bot: Any, guild_id: int, why: str) -> str:
    return word(bot, guild_id, CANT_WORDS[why]) if why in CANT_WORDS else why


def guarded(bot: Any) -> bool:
    return getattr(bot, "guard", None) is not None


def members(guild: Any) -> list[Any]:
    found = getattr(guild, "members", None) or ()
    return list(found.values() if isinstance(found, dict) else found)


def re_applied(bot: Any, guild_id: int) -> frozenset[int]:
    return ra.ids(bot.store.get(guild_id, key) for key in RE_APPLIED_KEYS)


async def pings_roles(bot: Any, guild_id: int) -> frozenset[int]:
    from .pings import owned_role_ids

    return frozenset(await owned_role_ids(bot, guild_id))


async def open_grants(bot: Any, guild_id: int) -> dict[tuple[int, int], list[Any]]:
    found: dict[tuple[int, int], list[Any]] = {}
    for row in await grants.open_grants(bot.db, guild_id):
        found.setdefault((int(row["user_id"]), int(row["role_id"])), []).append(row)
    return found


async def rule_for(bot: Any, guild: Any) -> ra.Rule:
    """Everything the rule reads, gathered once, so a run and a click decide the same way."""
    return ra.Rule(
        guild_id=int(guild.id),
        member_ids=ra.ids(bot.store.get(guild.id, ROLE_AUDIT_MEMBER_ROLES_KEY)),
        skip_ids=ra.ids(bot.store.get(guild.id, ROLE_AUDIT_SKIP_ROLES_KEY)),
        kept=await store.kept_ids(bot.db, guild.id),
        re_applied=re_applied(bot, guild.id),
        pings=await pings_roles(bot, guild.id),
        grants=frozenset(await open_grants(bot, guild.id)),
        top_position=ra.top_position(guild),
    )


async def refused(bot: Any, guild: Any) -> str | None:
    """Off, no member role, or a member list Discord has not finished sending."""
    if mode_of(bot, guild.id) == OFF:
        return OFF
    member_ids = bot.store.get(guild.id, ROLE_AUDIT_MEMBER_ROLES_KEY)
    code = ra.refusal(guild, member_ids)
    if code == ra.NOT_CHUNKED and callable(getattr(guild, "chunk", None)):
        try:
            await guild.chunk()
        except Exception as exc:
            log.info("role audit: the member list of %s could not be filled: %s", guild.id, exc)
        code = ra.refusal(guild, member_ids)
    return code


class Ran(NamedTuple):
    run_id: int | None
    code: str | None
    people: list[ra.Person]


async def run(
    bot: Any, guild: Any, *, by: Any = None, source: str = store.PANEL, via: str = VIA_DISCORD
) -> Ran:
    """The dry run: the list is computed and STORED, so what is acted on is what was shown."""
    code = await refused(bot, guild)
    if code is not None:
        return Ran(None, code, [])
    listed = ra.listed(members(guild), await rule_for(bot, guild))
    run_id = await store.save_run(bot.db, guild.id, listed, ran_by=by, source=source)
    await log_action(
        bot,
        guild,
        kind_via("role_audit.ran", via),
        actor=by,
        details={
            "run_id": run_id,
            "source": source,
            "people": len(listed),
            "roles": sum(len(one.removable) for one in listed),
            "via": via,
        },
    )
    return Ran(run_id, None, listed)


def is_stale(bot: Any, guild_id: int, run_row: Any, now: datetime | None = None) -> bool:
    at = parse_ts(run_row["ran_at"]) if run_row is not None else None
    if at is None:
        return True
    minutes = int(bot.store.get(guild_id, ROLE_AUDIT_STALE_KEY))
    return (now or datetime.now(UTC)) - at > timedelta(minutes=minutes)


def stored_roles(people: Iterable[dict[str, Any]]) -> dict[int, list[int]]:
    return {
        int(one["user_id"]): [
            int(row["role_id"]) for row in one["rows"] if row["verdict"] == ra.REMOVABLE
        ]
        for one in people
    }


def grant_record(row: Any) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "source": row["source"],
        "granted_by": row["granted_by"],
        "expires_at": row["expires_at"],
        "menu_id": row["menu_id"],
    }


async def _remove(bot: Any, guild: Any, member: Any, verdicts: list[ra.Verdict]) -> set[int]:
    """Through each role's own path; every edit is marked ours first, so no listener reads it as
    a change made by hand. Returns the role ids Discord refused."""
    from .pings import wear

    failed: set[int] = set()
    reason = word(bot, guild.id, "role_audit_reason")
    for one in (v for v in verdicts if v.how == ra.PINGS):
        role = guild.get_role(one.role_id)
        grants.remember_change(bot, guild.id, member.id, [one.role_id], grants.REMOVED)
        if role is None or await wear(bot, guild, member, role, add=False) is not None:
            grants.forget_change(bot, guild.id, member.id, [one.role_id], grants.REMOVED)
            failed.add(one.role_id)
    for one in (v for v in verdicts if v.how != ra.PINGS):
        role = guild.get_role(one.role_id)
        if role is None:
            failed.add(one.role_id)
            continue
        grants.remember_change(bot, guild.id, member.id, [one.role_id], grants.REMOVED)
        try:
            await member.remove_roles(role, reason=reason)
        except Exception as exc:
            grants.forget_change(bot, guild.id, member.id, [one.role_id], grants.REMOVED)
            log.warning("role audit: could not take %s off %s: %s", one.role_id, member.id, exc)
            failed.add(one.role_id)
    return failed


async def take_from(
    bot: Any,
    guild: Any,
    member: Any,
    verdicts: list[ra.Verdict],
    *,
    confirm_id: int,
    run_id: int,
    actor: Any,
    held: dict[tuple[int, int], list[Any]],
) -> tuple[list[ra.Verdict], list[int], bool]:
    """(taken, refused, already): the rows are claimed BEFORE the edit, dropped if refused."""
    from .cogs.community import role_menus as rm
    from .timed_roles_waiting_flow import wait_came_off

    claimed: dict[int, int] = {}
    for one in verdicts:
        found = await store.claim_removal(
            bot.db,
            confirm_id=confirm_id,
            run_id=run_id,
            guild_id=guild.id,
            user_id=member.id,
            role_id=one.role_id,
            how=one.how,
            grants=[grant_record(row) for row in held.get((int(member.id), one.role_id), ())],
            by=actor,
        )
        if found is not None:
            claimed[one.role_id] = found
    if not claimed:
        return [], [], True
    claiming = [one for one in verdicts if one.role_id in claimed]
    async with rm.guild_lock(bot, guild.id):
        failed = await _remove(bot, guild, member, claiming)
    for role_id in failed:
        await store.drop_removal(bot.db, claimed[role_id])
    taken = [one for one in claiming if one.role_id not in failed]
    gone = [one.role_id for one in taken]
    for role_id in gone:
        for row in held.get((int(member.id), role_id), ()):
            await grants.end_grant(bot.db, row["id"], grants.ROLE_AUDIT)
    if gone:
        await wait_came_off(bot, guild, member, gone)
        await hand.retire_roles(bot.db, guild.id, member.id, gone)
    return taken, sorted(failed), False


def picked_ids(user_ids: Iterable[Any]) -> list[int]:
    found: list[int] = []
    for one in user_ids or ():
        try:
            value = int(one)
        except (TypeError, ValueError):
            continue
        if value not in found:
            found.append(value)
    return found


async def plan(
    bot: Any, guild: Any, run_id: int, user_ids: Iterable[Any]
) -> tuple[ra.Rule, dict[int, tuple[str | None, list[ra.Verdict]]]]:
    """The re-check of every ticked person, read at the moment of the click."""
    rule = await rule_for(bot, guild)
    stored = stored_roles(await store.run_people(bot.db, run_id))
    found: dict[int, tuple[str | None, list[ra.Verdict]]] = {}
    for user_id in picked_ids(user_ids):
        if user_id not in stored:
            continue
        found[user_id] = ra.recheck(guild.get_member(user_id), stored[user_id], rule)
    return rule, found


async def checked_run(bot: Any, guild: Any, run_id: Any) -> tuple[Any, Done | None]:
    run_row = await store.get_run(bot.db, int(run_id)) if str(run_id).isdigit() else None
    if run_row is None or int(run_row["guild_id"]) != int(guild.id) or is_stale(
        bot, guild.id, run_row
    ):
        minutes = int(bot.store.get(guild.id, ROLE_AUDIT_STALE_KEY))
        return None, Done(False, word(bot, guild.id, "role_audit_stale_said", minutes=minutes),
                          STALE)
    return run_row, None


async def remove_checked(
    bot: Any, guild: Any, actor: Any, run_id: Any, user_ids: Iterable[Any], *,
    via: str = VIA_DISCORD,
) -> Done:
    """Remove all checked: every ticked person re-checked, only their stored roles still worn."""
    code = await refused(bot, guild)
    if code is not None:
        return Done(False, refusal_said(bot, guild.id, code), code)
    if not picked_ids(user_ids):
        return Done(False, word(bot, guild.id, "role_audit_nobody_said"), "nobody")
    async with audit_lock(bot, guild.id):
        run_row, stale = await checked_run(bot, guild, run_id)
        if stale is not None:
            return stale
        rule, checked = await plan(bot, guild, run_row["id"], user_ids)
        if guarded(bot):
            await log_action(
                bot,
                guild,
                kind_via("role_audit.would_remove", via),
                actor=actor,
                details={
                    "run_id": int(run_row["id"]),
                    "would_take": [
                        [user_id, v.role_id, v.how]
                        for user_id, (_, taking) in checked.items()
                        for v in taking
                    ],
                    "via": via,
                },
            )
            return Done(False, word(bot, guild.id, "role_audit_guard_said"), GUARDED)
        return await _confirm(bot, guild, actor, run_row, checked, via)


async def _confirm(
    bot: Any, guild: Any, actor: Any, run_row: Any, checked: dict, via: str
) -> Done:
    run_id = int(run_row["id"])
    confirm_id = await store.add_confirm(bot.db, guild.id, run_id, by=actor, via=via)
    held = await open_grants(bot, guild.id)
    lines: list[str] = []
    said: list[str] = []
    taken_all: list[list[Any]] = []
    failed_all: list[list[int]] = []
    skipped: list[list[Any]] = []
    for user_id, (why, taking) in checked.items():
        earlier = await store.removed_in_run(bot.db, run_id, user_id)
        if earlier:
            confirm_row = await store.get_confirm(bot.db, earlier[0]["confirm_id"])
            said.append(word(bot, guild.id, "role_audit_already_line", member=member_of(user_id),
                             staff=staff_of(confirm_row["confirmed_by"] if confirm_row else None)))
            continue
        if why is not None:
            skipped.append([user_id, why])
            said.append(word(bot, guild.id, "role_audit_skipped_line", member=member_of(user_id),
                             why=why_said(bot, guild.id, why)))
            continue
        member = guild.get_member(user_id)
        taken, failed, already = await take_from(
            bot, guild, member, taking, confirm_id=confirm_id, run_id=run_id, actor=actor,
            held=held,
        )
        if already:
            said.append(word(bot, guild.id, "role_audit_already_line", member=member_of(user_id),
                             staff=staff_of(None)))
            continue
        if taken:
            lines.append(word(bot, guild.id, "role_audit_person_line", member=member_of(user_id),
                              roles=roles_of(v.role_id for v in taken)))
            taken_all.extend([user_id, v.role_id, v.how] for v in taken)
        if failed:
            failed_all.extend([user_id, role_id] for role_id in failed)
            said.append(word(bot, guild.id, "role_audit_failed_line", member=member_of(user_id),
                             roles=roles_of(failed)))
    people = len({one[0] for one in taken_all})
    await store.set_counts(bot.db, confirm_id, people, len(taken_all))
    details = {
        "confirm_id": confirm_id,
        "run_id": run_id,
        "people": people,
        "roles": len(taken_all),
        "taken": taken_all,
        "skipped": skipped,
        "failed": failed_all,
        "via": via,
    }
    if taken_all:
        await log_action(bot, guild, kind_via("role_audit.removed", via), actor=actor,
                         details=details)
    if failed_all:
        await log_action(bot, guild, kind_via("role_audit.remove_failed", via), actor=actor,
                         details=details)
    if taken_all:
        await post_notice(bot, guild, actor, confirm_id, people, len(taken_all), lines)
        await tell_people(bot, guild, taken_all)
    head = word(bot, guild.id, "role_audit_done_said", roles=len(taken_all), people=people)
    return Done(bool(taken_all), "\n".join([head, *said]), "", confirm_id, people,
                len(taken_all))


def notice_target(bot: Any, guild: Any) -> tuple[Any, str]:
    """role_audit_channel_id, else the staff channel; the guard's test channel stands in."""
    from .cogs.community import role_menus as rm

    channel_id = bot.store.get(guild.id, ROLE_AUDIT_CHANNEL_KEY) or bot.store.get(
        guild.id, "staff_channel_id"
    )
    channel = (bot.get_channel(int(channel_id)) or guild.get_channel(int(channel_id))) if (
        channel_id
    ) else None
    return rm.card_target(bot, channel)


def notice_text(bot: Any, guild_id: int, actor: Any, people: int, roles: int, lines: list[str]):
    head = word(bot, guild_id, "role_audit_notice_text", staff=staff_of(actor), roles=roles,
                people=people, lines="{lines}")
    room = NOTICE_LIMIT - len(head)
    body: list[str] = []
    for line in lines:
        if len("\n".join([*body, line])) > room:
            break
        body.append(line)
    return head.replace("{lines}", "\n".join(body))[:NOTICE_LIMIT]


async def post_notice(
    bot: Any, guild: Any, actor: Any, confirm_id: int, people: int, roles: int, lines: list[str]
) -> Any:
    from .role_audit_buttons import revert_view

    target, where = notice_target(bot, guild)
    if target is None:
        await log_action(bot, guild, "role_audit.notice_failed", actor=actor,
                         details={"confirm_id": confirm_id, "reason": where})
        return None
    try:
        message = await target.send(
            notice_text(bot, guild.id, actor, people, roles, lines),
            view=revert_view(bot, guild.id, confirm_id),
            allowed_mentions=discord.AllowedMentions.none(),
        )
    except Exception as exc:
        await log_action(bot, guild, "role_audit.notice_failed", actor=actor,
                         details={"confirm_id": confirm_id,
                                  "reason": f"{type(exc).__name__}: {exc}"[:300]})
        return None
    await store.set_notice(bot.db, confirm_id, target.id, message.id)
    return message


async def tell_people(bot: Any, guild: Any, taken: list[list[Any]]) -> None:
    if not bot.store.get(guild.id, ROLE_AUDIT_DM_KEY):
        return
    per: dict[int, list[int]] = {}
    for user_id, role_id, _ in taken:
        per.setdefault(int(user_id), []).append(int(role_id))
    for user_id, role_ids in per.items():
        member = guild.get_member(user_id)
        names = ", ".join(
            str(getattr(guild.get_role(one), "name", one)) for one in role_ids
        )
        try:
            await member.send(
                word(bot, guild.id, "role_audit_dm_text", guild=guild.name, roles=names),
                allowed_mentions=discord.AllowedMentions.none(),
            )
        except Exception as exc:
            await log_action(bot, guild, "role_audit.dm_failed", target=user_id,
                             details={"reason": f"{type(exc).__name__}: {exc}"[:300]})


def restorable(row: Any, menus: dict[int, Any], now: datetime) -> tuple[list[dict], str | None]:
    """A timed role's grants that may come back; else why not (its end passed, its event ended)."""
    from .cogs.community.role_menus import menu_value

    held = store.grants_of(row)
    if not held:
        return [], None
    back: list[dict] = []
    why = None
    for one in held:
        end = parse_ts(one.get("expires_at"))
        menu = menus.get(int(one["menu_id"])) if one.get("menu_id") else None
        if end is not None and end <= now:
            why = why or PASSED
            continue
        if one.get("menu_id") and (menu is None or menu_value(menu, "ended_at")):
            why = why or ENDED
            continue
        back.append(one)
    return back, (None if back else why)


async def _menus(bot: Any, rows: Iterable[Any]) -> dict[int, Any]:
    from .cogs.community.role_menus import get_menu_by_id

    found: dict[int, Any] = {}
    for row in rows:
        for one in store.grants_of(row):
            menu_id = one.get("menu_id")
            if menu_id and int(menu_id) not in found:
                found[int(menu_id)] = await get_menu_by_id(bot.db, int(menu_id))
    return found


def soonest_end(rows: Iterable[dict]) -> str:
    ends = [parse_ts(one.get("expires_at")) for one in rows]
    known = [one for one in ends if one is not None]
    return grants.stamp(min(known), "D") if known else ""


async def _put_back(bot: Any, guild: Any, member: Any, rows: list[Any]) -> set[int]:
    """Through the path that removed each one; the edit is marked ours first."""
    from .pings import wear

    failed: set[int] = set()
    worn = ra.worn(member)
    for row in (r for r in rows if r["how"] == ra.PINGS and int(r["role_id"]) not in worn):
        role = guild.get_role(int(row["role_id"]))
        grants.remember_change(bot, guild.id, member.id, [role.id], grants.ADDED)
        if await wear(bot, guild, member, role, add=True) is not None:
            grants.forget_change(bot, guild.id, member.id, [role.id], grants.ADDED)
            failed.add(int(role.id))
    reason = word(bot, guild.id, "role_audit_reason")
    for row in (r for r in rows if r["how"] != ra.PINGS and int(r["role_id"]) not in worn):
        role = guild.get_role(int(row["role_id"]))
        grants.remember_change(bot, guild.id, member.id, [role.id], grants.ADDED)
        try:
            await member.add_roles(role, reason=reason)
        except Exception as exc:
            grants.forget_change(bot, guild.id, member.id, [role.id], grants.ADDED)
            log.warning("role audit: could not put %s back on %s: %s", role.id, member.id, exc)
            failed.add(int(role.id))
    return failed


async def regrant(bot: Any, guild: Any, user_id: int, role_id: int, held: list[dict]) -> None:
    for one in held:
        if not one.get("menu_id"):
            standing = await grants.open_grant(bot.db, guild.id, user_id, role_id)
            if standing is not None and not standing["menu_id"]:
                continue
        try:
            await grants.add_grant(
                bot.db,
                guild.id,
                user_id,
                role_id,
                one.get("source") if one.get("source") in grants.SOURCES else grants.STAFF,
                granted_by=one.get("granted_by"),
                until=one.get("expires_at"),
                menu_id=one.get("menu_id"),
            )
        except sqlite3.IntegrityError:
            log.info("role audit: %s already holds %s for event %s", user_id, role_id,
                     one.get("menu_id"))


async def revert(
    bot: Any, guild: Any, actor: Any, confirm_id: Any, *, via: str = VIA_DISCORD
) -> Done:
    """Revert, once: what that confirm took comes back; a timed role keeps its ORIGINAL end."""
    row = await store.get_confirm(bot.db, int(confirm_id)) if str(confirm_id).isdigit() else None
    if row is None or int(row["guild_id"]) != int(guild.id) or row["reverted_at"]:
        return Done(False, word(bot, guild.id, "role_audit_revert_done_said"), "done")
    removals = await store.removals_of(bot.db, row["id"])
    if guarded(bot):
        await log_action(
            bot, guild, kind_via("role_audit.would_revert", via), actor=actor,
            details={"confirm_id": int(row["id"]),
                     "would_return": [[r["user_id"], r["role_id"]] for r in removals],
                     "via": via},
        )
        return Done(False, word(bot, guild.id, "role_audit_guard_said"), GUARDED)
    async with audit_lock(bot, guild.id):
        if not await store.claim_revert(bot.db, row["id"], actor_id(actor)):
            return Done(False, word(bot, guild.id, "role_audit_revert_done_said"), "done")
        return await _revert(bot, guild, actor, row, removals, via)


async def _revert(bot: Any, guild: Any, actor: Any, row: Any, removals: list[Any], via: str):
    from .cogs.community import role_menus as rm

    now = datetime.now(UTC)
    menus = await _menus(bot, removals)
    per: dict[int, list[Any]] = {}
    for one in removals:
        per.setdefault(int(one["user_id"]), []).append(one)
    said: list[str] = []
    back: list[list[int]] = []
    not_back: list[list[Any]] = []
    for user_id, rows in per.items():
        member = guild.get_member(user_id)
        if member is None:
            for one in rows:
                await store.mark_returned(bot.db, one["id"], LEFT)
                not_back.append([user_id, int(one["role_id"]), LEFT])
            said.append(word(bot, guild.id, "role_audit_revert_left_line",
                             member=member_of(user_id)))
            continue
        going: list[Any] = []
        regrants: dict[int, list[dict]] = {}
        for one in rows:
            role_id = int(one["role_id"])
            if guild.get_role(role_id) is None:
                await store.mark_returned(bot.db, one["id"], ROLE_GONE)
                not_back.append([user_id, role_id, ROLE_GONE])
                said.append(word(bot, guild.id, "role_audit_revert_gone_line",
                                 member=member_of(user_id), role=roles_of([role_id])))
                continue
            held, why = restorable(one, menus, now)
            if why is not None:
                await store.mark_returned(bot.db, one["id"], why)
                not_back.append([user_id, role_id, why])
                if why == PASSED:
                    said.append(word(bot, guild.id, "role_audit_revert_passed_line",
                                     member=member_of(user_id), role=roles_of([role_id]),
                                     date=soonest_end(store.grants_of(one))))
                else:
                    said.append(word(bot, guild.id, "role_audit_revert_ended_line",
                                     member=member_of(user_id), role=roles_of([role_id])))
                continue
            going.append(one)
            regrants[role_id] = held
        if not going:
            continue
        async with rm.guild_lock(bot, guild.id):
            failed = await _put_back(bot, guild, member, going)
        for one in going:
            role_id = int(one["role_id"])
            if role_id in failed:
                await store.mark_returned(bot.db, one["id"], REFUSED)
                not_back.append([user_id, role_id, REFUSED])
                continue
            await regrant(bot, guild, user_id, role_id, regrants.get(role_id, []))
            await store.mark_returned(bot.db, one["id"], store.RETURNED)
            back.append([user_id, role_id])
        if failed:
            said.append(word(bot, guild.id, "role_audit_revert_refused_line",
                             member=member_of(user_id), roles=roles_of(sorted(failed))))
    people = len({one[0] for one in back})
    if not back and any(one[2] == REFUSED for one in not_back):
        await store.release_revert(bot.db, row["id"])
        await log_action(
            bot, guild, kind_via("role_audit.revert_failed", via), actor=actor,
            details={"confirm_id": int(row["id"]), "not_returned": not_back, "via": via},
        )
        return Done(False, "\n".join(said), REFUSED, int(row["id"]))
    await log_action(
        bot, guild, kind_via("role_audit.reverted", via), actor=actor,
        details={"confirm_id": int(row["id"]), "people": people, "roles": len(back),
                 "returned": back, "not_returned": not_back, "via": via},
    )
    await edit_notice(bot, guild, row, actor, people, len(back))
    head = word(bot, guild.id, "role_audit_reverted_said", roles=len(back), people=people)
    return Done(True, "\n".join([head, *said]), "", int(row["id"]), people, len(back))


async def edit_notice(bot: Any, guild: Any, row: Any, actor: Any, people: int, roles: int):
    if not row["notice_channel_id"] or not row["notice_message_id"]:
        return
    channel = bot.get_channel(int(row["notice_channel_id"]))
    if channel is None:
        return
    try:
        message = channel.get_partial_message(int(row["notice_message_id"]))
        await message.edit(
            content=word(bot, guild.id, "role_audit_reverted_text", staff=staff_of(actor),
                         roles=roles, people=people)[:NOTICE_LIMIT],
            view=None,
            allowed_mentions=discord.AllowedMentions.none(),
        )
    except Exception as exc:
        log.info("role audit: could not edit the notice of confirm %s: %s", row["id"], exc)


async def keep(
    bot: Any, guild: Any, actor: Any, user_ids: Iterable[Any], *, reason: Any = None,
    via: str = VIA_DISCORD,
) -> Done:
    picked = picked_ids(user_ids)
    if not picked:
        return Done(False, word(bot, guild.id, "role_audit_nobody_said"), "nobody")
    added = [one for one in picked
             if await store.keep(bot.db, guild.id, one, by=actor, reason=reason)]
    if added:
        await log_action(bot, guild, kind_via("role_audit.kept", via), actor=actor,
                         details={"users": added, "reason": reason or None, "via": via})
    return Done(True, word(bot, guild.id, "role_audit_kept_said",
                           members=", ".join(member_of(one) for one in picked)))


async def unkeep(
    bot: Any, guild: Any, actor: Any, user_ids: Iterable[Any], *, via: str = VIA_DISCORD
) -> Done:
    picked = picked_ids(user_ids)
    if not picked:
        return Done(False, word(bot, guild.id, "role_audit_nobody_said"), "nobody")
    lifted = [one for one in picked if await store.unkeep(bot.db, guild.id, one)]
    if lifted:
        await log_action(bot, guild, kind_via("role_audit.unkept", via), actor=actor,
                         details={"users": lifted, "via": via})
    return Done(True, word(bot, guild.id, "role_audit_unkept_said",
                           members=", ".join(member_of(one) for one in picked)))


__all__ = [
    "CANT_WORDS",
    "GUARDED",
    "OFF",
    "ON",
    "RE_APPLIED_KEYS",
    "STALE",
    "Done",
    "Ran",
    "audit_lock",
    "cant_said",
    "remove_checked",
    "is_stale",
    "keep",
    "mode_of",
    "notice_target",
    "plan",
    "refusal_said",
    "refused",
    "restorable",
    "revert",
    "rule_for",
    "run",
    "unkeep",
    "word",
]
