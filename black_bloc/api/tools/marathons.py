from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Request

from ... import marathon as mt
from ... import marathon_announce as ma
from ... import marathon_hosts as mh
from ... import marathon_inbox as mi
from ... import marathon_overlay as mo
from ... import marathon_people as mt_people
from ... import marathon_signals as sig
from ... import marathon_thread_controls as mtc
from ... import optouts
from ...cogs.community.role_menus import menus_ending_with
from ...cogs.content.marathon import (
    add_next,
    baf_overrides,
    change_link,
    create_marathon,
    dismiss_next,
    event_status_of,
    get_marathon,
    list_marathons,
    look_again,
    make_event_now,
    marathon_windows,
    mark_done,
    mark_live,
    mark_upcoming,
    pair_runner,
    pairing_by_id,
    pairings_of,
    post_board,
    refresh_marathon,
    rename_marathon,
    run_by_id,
    runs_of,
    set_active,
    set_channel,
    set_pairing_login,
    shout_now,
    unlink_the_event,
    unpair_runner,
    words_for,
)
from ...cogs.content.marathon_announce import (
    baf_rule,
    member_rule_state,
    mention_state,
    optout_except_state,
    person_state,
    set_baf_override,
    set_mention,
    set_opt_out,
    set_run_answer,
)
from ...cogs.content.marathon_archive import (
    archive_marathon,
    archived_marathon,
    archived_pairings,
    archived_people_state,
    archived_runs,
    archived_word,
    count_archived,
    list_archived,
    restore_marathon,
    why_word,
)
from ...cogs.content.marathon_baf_event import set_baf_event, set_question_answer
from ...cogs.content.marathon_baf_event import state_of as baf_event_state
from ...cogs.content.marathon_baf_names import (
    mark_baf_name,
    marked_names,
    preview_baf_name,
    unmark_by_id,
)
from ...cogs.content.marathon_events import (
    default_mode,
    make_run_event_now,
    set_event_mode,
    unlink_run_event,
)
from ...cogs.content.marathon_feeds import get_feed
from ...cogs.content.marathon_hosts import set_switch, switch_state
from ...cogs.content.marathon_inbox import ignore as ignore_marathon
from ...cogs.content.marathon_inbox import inbox_message_url, post_now, words
from ...cogs.content.marathon_inbox import track as track_marathon
from ...cogs.content.marathon_inbox import untrack as untrack_marathon
from ...cogs.content.marathon_people import (
    people_state,
    spotlight_runner,
    unspotlight_runner,
    zone_of,
)
from ...cogs.content.marathon_ping import set_ping_role
from ...cogs.content.marathon_retime import set_start, shift_day
from ...cogs.content.marathon_role_ping import state_of as role_ping_state
from ...cogs.content.marathon_signals import sheet_times
from ...cogs.content.marathon_spotlight import set_spotlight_mode
from ...cogs.content.marathon_spotlight import state_for as spotlight_state_for
from ...cogs.content.marathon_thread_controls import drawer_switches, press, spot_template
from ...cogs.content.spotlight import channel_by_id
from ...events import get_event
from ...golive_replay import BECAUSE_REPLAY
from ...logkinds import VIA_WEBSITE
from ...marathon_archive import REMOVE_GONE, REMOVE_GONE_CODE, STAFF, page_of
from ...marathon_events import MODE_WORDS, MODES
from ...marathon_events import mode_of as event_mode_of
from ...marathon_ping import pings_role
from ...marathon_sources import SOURCE_WORDS, retimes_itself, schedule_page
from ...marathon_spotlight import mode_of as spotlight_mode_of
from ...settings_store import (
    MARATHON_CONTROLS_ARCHIVE_KEY,
    MARATHON_CONTROLS_TRACKER_KEY,
    MARATHON_COUCH_ANNOUNCEMENTS_KEY,
    MARATHON_FAR_POLL_HOURS_KEY,
    MARATHON_HOST_EVENTS_GONE_KEY,
    MARATHON_LEAD_DAYS_KEY,
    MARATHON_LIVE_POLL_MINUTES_KEY,
    MARATHON_MODE_KEY,
    MARATHON_PEOPLE_BUTTON_BAF_NAME_KEY,
    MARATHON_PEOPLE_BUTTON_BAF_NAME_YES_KEY,
    MARATHON_PEOPLE_BUTTON_LINK_NEAR_KEY,
    MARATHON_PEOPLE_BUTTON_SPOTLIGHT_KEY,
    MARATHON_PEOPLE_BUTTON_TWITCH_KEY,
    MARATHON_PEOPLE_BUTTON_UNBAF_NAME_KEY,
    MARATHON_PEOPLE_BUTTON_UNLINK_KEY,
    MARATHON_PEOPLE_BUTTON_UNSPOTLIGHT_KEY,
    MARATHON_POLL_MINUTES_KEY,
    MARATHON_PUBLIC_BUTTON_OPT_IN_KEY,
    MARATHON_PUBLIC_BUTTON_OPT_OUT_KEY,
    MARATHON_RUN_EVENT_UNLINK_KEY,
)
from ..auth import Refused, staff_dependency
from ..names import member_row, resolve_one
from ..writes import actor_for, require_cog, require_db, require_guild, wanted_id, writer_dependency
from .golive import one_spotlight

log = logging.getLogger(__name__)

PEOPLE_LABELS = {
    "link_near": MARATHON_PEOPLE_BUTTON_LINK_NEAR_KEY,
    "unlink": MARATHON_PEOPLE_BUTTON_UNLINK_KEY,
    "twitch": MARATHON_PEOPLE_BUTTON_TWITCH_KEY,
    "spotlight": MARATHON_PEOPLE_BUTTON_SPOTLIGHT_KEY,
    "unspotlight": MARATHON_PEOPLE_BUTTON_UNSPOTLIGHT_KEY,
    "opt_out": MARATHON_PUBLIC_BUTTON_OPT_OUT_KEY,
    "opt_in": MARATHON_PUBLIC_BUTTON_OPT_IN_KEY,
    "baf_name": MARATHON_PEOPLE_BUTTON_BAF_NAME_KEY,
    "baf_name_yes": MARATHON_PEOPLE_BUTTON_BAF_NAME_YES_KEY,
    "unbaf_name": MARATHON_PEOPLE_BUTTON_UNBAF_NAME_KEY,
}

DRAWER_LABELS = {
    "tracker": MARATHON_CONTROLS_TRACKER_KEY,
    "archive": MARATHON_CONTROLS_ARCHIVE_KEY,
    "unlink_event": MARATHON_RUN_EVENT_UNLINK_KEY,
}

COG = "Marathons"
FEATURE = "Marathon schedules"
STATE_WORDS = {
    mt.UPCOMING: "coming up",
    mt.LIVE: "on now",
    mt.DONE: "done",
    mt.DROPPED: "off the schedule",
}
BECAUSE_WORDS = {
    mt.BY_TITLE: "the stream's title",
    mt.BY_CATEGORY: "the stream's Twitch category",
    mt.BY_BOTH: "the stream's title and Twitch category",
    mt.BY_SCHEDULE: "the schedule's clock",
    mt.BY_STAFF: "staff",
    BECAUSE_REPLAY: "a replay starting on the stream",
}
TROUBLE = "could not be read since {when} — {why}"
NEVER_READ = "not read yet"
BAD_ACTIVE = "Say true to read this marathon or false to pause it, so nothing was changed."
BAD_DISMISS = "Say true to dismiss the suggested next event, so nothing was changed."
BAD_MAKE_EVENT = "Say true or false for making it an event, so nothing was added."
ARCHIVED = "archived"


async def event_of(bot: Any, row: Any) -> dict[str, Any]:
    """The drawer's Event line: linked (with the event's own status), waiting, or none."""
    event_id = row["event_id"]
    wanted = mt.wants_its_event(row)
    status = await event_status_of(bot, row)
    return {
        "id": event_id,
        "status": status,
        "wanted": wanted,
        "waiting": wanted and not event_id,
        "line": mt.event_line(row, status),
    }


def _id(value: Any) -> str | None:
    return str(value) if value else None


def answered(outcome: Any) -> Any:
    """The shared function's refusal, in its own words, with the status the site expects."""
    if not outcome.ok:
        raise Refused(outcome.status, outcome.code, outcome.message)
    return outcome


def stored_labels(bot: Any, guild: Any, keys: dict[str, str]) -> dict[str, str]:
    return {name: str(bot.store.get(guild.id, key) or "") for name, key in keys.items()}


def person_row(guild: Any, person: dict[str, Any], announce: Any = None) -> dict[str, Any]:
    user_id = None if mt.is_generic(person) else person.get("user_id")
    return {
        "announce": announce(user_id) if announce is not None and user_id else None,
        "name": person.get("name"),
        "login": person.get("login"),
        "sheet_login": person.get("sheet_login"),
        "part": person.get("part"),
        "user_id": _id(user_id),
        "member_name": resolve_one(guild, user_id)["display_name"] if user_id else None,
        "generic": mt.is_generic(person),
    }


def run_row(
    guild: Any, row: Any, statuses: dict[int, str] | None = None, announce: Any = None
) -> dict[str, Any]:
    """`announce(row, user_id)` answers a BaF person's announcement on this run, when asked."""
    ours = mt.is_ours(row)
    said = (lambda user_id: announce(row, user_id)) if announce is not None else None
    state = str(row["state"])
    event_id = row["event_id"]
    return {
        "event_id": event_id or None,
        "event_status": (statuses or {}).get(int(event_id)) if event_id else None,
        "event_unlinked": event_id == 0,
        "id": row["id"],
        "external_id": row["external_id"],
        "order_no": row["order_no"],
        "game": row["game"],
        "category": row["category"],
        "runners_text": row["runners_text"],
        "people": [person_row(guild, one, said) for one in mt.people_of(row)],
        "scheduled_at": row["scheduled_at"],
        "ends_at": row["ends_at"],
        "previous_scheduled_at": row["previous_scheduled_at"],
        "moved_at": row["moved_at"],
        "moved": bool(row["moved_at"]),
        "state": state,
        "state_word": STATE_WORDS.get(state, state),
        "live_because": row["live_because"],
        "live_because_word": BECAUSE_WORDS.get(str(row["live_because"] or ""), None),
        "ours": ours,
        "shouted": bool(row["shout_message_id"]),
        "shoutable": ours and state in (mt.UPCOMING, mt.LIVE) and not row["shout_message_id"],
        "can_mark_done": state in (mt.UPCOMING, mt.LIVE),
        "can_mark_upcoming": mt.can_mark_upcoming(row),
        "can_mark_live": mt.can_mark_live(row),
        "held": mt.held(row),
        "reminders_sent": mt.marks_of(row),
        "sheet_at": mt._cell(row, "sheet_at") or row["scheduled_at"],
        "retimed": sig.is_retimed(row),
        "actual_started_at": mt._cell(row, "actual_started_at"),
        "certain": sig.is_certain(row),
        "twitch_category": mt._cell(row, "twitch_category"),
        "no_category": sig.no_category(row),
    }


def entry_row(
    guild: Any,
    entry: dict[str, Any],
    opted: set[int] | None = None,
    words: dict[str, str] | None = None,
    mention: Any = None,
    rule: Any = None,
    silent: Any = frozenset(),
) -> dict[str, Any]:
    """One person on the People card: who they are here, how they matched, their Go-live row,
    and — for a BaF person — whether they are opted out of the marathon's public posts."""
    user_id = None if mt.is_generic(entry) else entry.get("user_id")
    member = guild.get_member(int(user_id)) if user_id else None
    found = member_row(member) if member is not None else None
    near = entry.get("looks_like")
    return {
        "key": entry["key"],
        "name": entry["name"],
        "login": entry.get("login"),
        "sheet_login": entry.get("sheet_login"),
        "user_id": _id(user_id),
        "member": bool(user_id),
        "member_name": found["display_name"] if found else None,
        "username": found["name"] if found else None,
        "avatar_url": found["avatar_url"] if found else None,
        "parts": entry["parts"],
        "part_tag": mh.part_tag(entry["parts"], words or {}),
        "runs": entry["runs"],
        "done": entry["done"],
        "live": entry["live"],
        "next_at": entry["next_at"],
        "first_at": entry["first_at"],
        "last_end": entry["last_end"],
        "matched_by": entry.get("matched_by"),
        "matched_word": mt_people.MATCHED_WORDS.get(entry.get("matched_by") or ""),
        "pairing_id": entry.get("pairing_id"),
        "channel_id": entry.get("channel_id"),
        "spotlight_id": entry.get("spotlight_id"),
        "spotlight_starts": entry.get("spotlight_starts"),
        "spotlight_until": entry.get("spotlight_until"),
        "looks_like": (
            {"username": near["username"], "user_id": _id(near["user_id"])} if near else None
        ),
        "opted_out": (int(user_id) in opted) if user_id and opted is not None else None,
        "announce_optout": bool(user_id) and int(user_id) in silent,
        "mention": (
            mention(int(user_id), str(entry.get("name") or user_id))
            if user_id and mention is not None
            else None
        ),
        "baf_rule": rule(entry) if rule is not None else None,
        "generic": mt.is_generic(entry),
        "baf_name_id": mt.baf_name_id(entry),
    }


async def next_row(bot: Any, guild: Any, row: Any, now: datetime) -> dict[str, Any] | None:
    """The Next up card: only a GDQ marathon, and only once it is over or has a record."""
    record = mt.suggestion_of(row)
    over = mt.is_over(row, now)
    if not mt.suggests(row) or (record is None and not over):
        return None
    record = record or {}
    added_id = record.get("added_marathon_id")
    added = await get_marathon(bot.db, guild.id, added_id) if added_id else None
    return {
        "state": mt.next_state(record) if record else None,
        "event_id": record.get("event_id"),
        "short": record.get("short"),
        "name": record.get("name"),
        "datetime": record.get("datetime"),
        "url": record.get("url"),
        "found_at": record.get("found_at"),
        "dismissed_at": record.get("dismissed_at"),
        "added_marathon_id": added_id,
        "added_name": added["name"] if added is not None else None,
        "can_look_again": over,
    }


def host_switch(bot: Any, guild: Any, row: Any, which: str) -> dict[str, Any]:
    return switch_state(bot, guild.id, row, which)


def couch_switch(bot: Any, guild: Any) -> dict[str, Any]:
    on = bool(bot.store.get(guild.id, MARATHON_COUCH_ANNOUNCEMENTS_KEY))
    return {"own": None, "on": on, "default": on, "key": MARATHON_COUCH_ANNOUNCEMENTS_KEY}


def pairing_row(guild: Any, row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "marathon_id": row["marathon_id"],
        "everywhere": row["marathon_id"] is None,
        "runner_name": row["runner_name"],
        "user_id": str(row["user_id"]),
        "member_name": resolve_one(guild, row["user_id"])["display_name"],
        "twitch_login": mt.pairing_login(row),
    }


def baf_name_row(guild: Any, one: dict[str, Any]) -> dict[str, Any]:
    paired = one["paired_to"]
    return {
        "id": one["id"],
        "runner_name": one["runner_name"],
        "added_at": one["added_at"],
        "added_by_name": (
            resolve_one(guild, one["added_by"])["display_name"] if one["added_by"] else None
        ),
        "paired_to": _id(paired),
        "paired_name": resolve_one(guild, paired)["display_name"] if paired else None,
        "paired_everywhere": one["paired_everywhere"],
    }


async def tracking_of(bot: Any, guild: Any, row: Any, *, archived: bool = False) -> dict:
    """The inbox's words for the row: found, tracked or ignored (archived for the archive),
    who and when, and the two Discord links."""
    tracked_by = _cell(row, "tracked_by")
    ignored_by = _cell(row, "ignored_by")
    return {
        "tracked_state": mi.state_of(row, archived=archived),
        "tracked": mi.is_tracked(row),
        "tracked_at": _cell(row, "tracked_at"),
        "tracked_by_name": resolve_one(guild, tracked_by)["display_name"] if tracked_by else None,
        "ignored_at": _cell(row, "ignored_at"),
        "ignored_by_name": resolve_one(guild, ignored_by)["display_name"] if ignored_by else None,
        "thread_id": _id(_cell(row, "thread_id")),
        "thread_url": mi.channel_url(guild.id, _cell(row, "thread_id")),
        "log_thread_id": _id(_cell(row, "log_thread_id")),
        "log_thread_url": mi.channel_url(guild.id, _cell(row, "log_thread_id")),
        "inbox_message_url": await inbox_message_url(bot, guild, row),
        "untracked_alert_at": _cell(row, "untracked_alert_at"),
    }


def _cell(row: Any, key: str) -> Any:
    try:
        return row[key]
    except (IndexError, KeyError):
        return None


async def spotlight_of(bot: Any, guild: Any, row: Any) -> dict[str, Any]:
    """The channel row as the Go-live drawer reads it, and whether it is spotlit and why."""
    channel, state = await spotlight_state_for(bot, guild, row)
    return {
        "channel_spotlight": (
            await one_spotlight(bot, guild, int(channel["id"])) if channel is not None else None
        ),
        "spotlight_state": state,
    }


def trouble_of(row: Any) -> str | None:
    if row["last_fetch_ok"] is None or int(row["last_fetch_ok"]):
        return None
    return TROUBLE.format(when=row["last_fetched_at"] or "", why=row["last_error"] or "")


async def marathon_row(bot: Any, guild: Any, row: Any, runs: Any = None) -> dict[str, Any]:
    db = bot.db
    rows = list(runs) if runs is not None else await runs_of(db, row["id"])
    channel = await channel_by_id(db, int(row["spotlight_id"])) if row["spotlight_id"] else None
    windows = await marathon_windows(db, row["id"])
    now = datetime.now(UTC)
    lead_days = int(bot.store.get(guild.id, MARATHON_LEAD_DAYS_KEY))
    phase = mt.phase(row, now, lead_days=lead_days)
    read_at = mt.next_read_at(
        row,
        now,
        poll_minutes=int(bot.store.get(guild.id, MARATHON_POLL_MINUTES_KEY)),
        far_hours=int(bot.store.get(guild.id, MARATHON_FAR_POLL_HOURS_KEY)),
        lead_days=lead_days,
        live=mt.live_minutes(row, now, bot.store.get(guild.id, MARATHON_LIVE_POLL_MINUTES_KEY)),
    )
    upcoming = await next_row(bot, guild, row, now)
    added_by = row["added_by"]
    feed = await get_feed(db, guild.id, row["feed_id"]) if row["feed_id"] else None
    return {
        "id": row["id"],
        "name": row["name"],
        "schedule_url": row["schedule_url"],
        "schedule_page": schedule_page(row["source"], row["source_ref"]) or row["schedule_url"],
        "source": row["source"],
        "source_word": SOURCE_WORDS.get(row["source"], row["source"]),
        "source_ref": row["source_ref"],
        "spotlight_id": row["spotlight_id"],
        "channel_login": channel["twitch_login"] if channel is not None else None,
        "channel_gone": bool(row["spotlight_id"]) and channel is None,
        "starts_at": row["starts_at"],
        "ends_at": row["ends_at"],
        "active": bool(row["active"]),
        "poll_minutes": row["poll_minutes"],
        "phase": phase,
        "phase_word": mt.PHASE_WORDS.get(phase, phase),
        "runs": len([one for one in rows if one["state"] != mt.DROPPED]),
        "ours": len([one for one in rows if one["state"] != mt.DROPPED and mt.is_ours(one)]),
        "last_fetched_at": row["last_fetched_at"],
        "next_read_at": read_at.isoformat() if read_at is not None else None,
        "last_fetch_ok": None if row["last_fetch_ok"] is None else bool(row["last_fetch_ok"]),
        "last_error": row["last_error"],
        "fetch_failures": int(row["fetch_failures"] or 0),
        "trouble": trouble_of(row),
        "board_message_id": _id(row["board_message_id"]),
        "board_channel_id": _id(row["board_channel_id"]),
        "board_pinned": bool(row["board_pinned"]),
        "window": (
            {
                "id": windows[0]["id"],
                "starts_at": windows[0]["starts_at"],
                "ends_at": windows[0]["ends_at"],
            }
            if windows
            else None
        ),
        "added_at": row["added_at"],
        "added_by_name": resolve_one(guild, added_by)["display_name"] if added_by else None,
        "feed_id": row["feed_id"],
        "feed_name": feed["name"] if feed is not None else None,
        "next": upcoming,
        "next_waiting": bool(upcoming) and upcoming["state"] == mt.NEXT_OPEN,
        "event": await event_of(bot, row),
        "event_mode": event_mode_of(row),
        "event_mode_word": MODE_WORDS[event_mode_of(row)],
        "spotlight_mode": spotlight_mode_of(row),
        "ping_role": pings_role(row),
        "role_ping": role_ping_state(bot, guild, row, rows),
        "baf_event": baf_event_state(bot, guild, row, rows),
        "announcements": host_switch(bot, guild, row, mh.ANNOUNCE),
        "host_announcements": host_switch(bot, guild, row, mh.HOST_ANNOUNCE),
        "couch_announcements": couch_switch(bot, guild),
        "overlay": host_switch(bot, guild, row, mh.OVERLAY) | {"sheet": mo.state_of(row)},
        "role_menus": await menus_ending_with(bot, guild, row["id"]),
        "archived": False,
    } | await tracking_of(bot, guild, row)


async def archived_row(bot: Any, guild: Any, row: Any, runs: Any = None) -> dict[str, Any]:
    """An archived marathon, read-only: what it was, when it moved, who moved it and why."""
    db = bot.db
    rows = list(runs) if runs is not None else await archived_runs(db, row["id"])
    channel = await channel_by_id(db, int(row["spotlight_id"])) if row["spotlight_id"] else None
    feed = await get_feed(db, guild.id, row["feed_id"]) if row["feed_id"] else None
    added_by = row["added_by"]
    by = row["archived_by"]
    why = str(row["archived_why"])
    return {
        "id": row["id"],
        "name": row["name"],
        "schedule_url": row["schedule_url"],
        "schedule_page": schedule_page(row["source"], row["source_ref"]) or row["schedule_url"],
        "source": row["source"],
        "source_word": SOURCE_WORDS.get(row["source"], row["source"]),
        "source_ref": row["source_ref"],
        "spotlight_id": row["spotlight_id"],
        "channel_login": channel["twitch_login"] if channel is not None else None,
        "starts_at": row["starts_at"],
        "ends_at": row["ends_at"],
        "active": False,
        "phase": ARCHIVED,
        "phase_word": ARCHIVED,
        "runs": len([one for one in rows if one["state"] != mt.DROPPED]),
        "ours": len([one for one in rows if one["state"] != mt.DROPPED and mt.is_ours(one)]),
        "added_at": row["added_at"],
        "added_by_name": resolve_one(guild, added_by)["display_name"] if added_by else None,
        "feed_id": row["feed_id"],
        "feed_name": feed["name"] if feed is not None else None,
        "event": await event_of(bot, row),
        "event_mode": event_mode_of(row),
        "event_mode_word": MODE_WORDS[event_mode_of(row)],
        "archived": True,
        "archived_at": row["archived_at"],
        "archived_by_name": resolve_one(guild, by)["display_name"] if by else None,
        "archived_why": why,
        "archived_why_word": why_word(bot, guild.id, why),
        "archived_word": archived_word(bot, guild.id, row),
    } | await tracking_of(bot, guild, row, archived=True)


async def event_statuses(bot: Any, runs: Any) -> dict[int, str]:
    found: dict[int, str] = {}
    for one in runs:
        if one["event_id"]:
            event = await get_event(bot.db, int(one["event_id"]))
            found[int(one["event_id"])] = str(event["status"]) if event is not None else "gone"
    return found


def event_modes() -> list[dict[str, str]]:
    return [{"value": one, "label": MODE_WORDS[one]} for one in MODES]


def build_router(bot: Any) -> APIRouter:
    writer = writer_dependency(bot)
    router = APIRouter(
        prefix="/api/marathons",
        tags=["marathons"],
        dependencies=[Depends(staff_dependency(bot))],
    )

    async def wanted(guild: Any, marathon_id: Any) -> Any:
        row = await get_marathon(bot.db, guild.id, marathon_id)
        if row is None:
            raise Refused(404, "not_found", mt.NO_SUCH_MARATHON.format(given=str(marathon_id)[:40]))
        return row

    async def wanted_run(marathon: Any, run_id: Any) -> Any:
        row = await run_by_id(bot.db, marathon["id"], run_id)
        if row is None:
            raise Refused(404, "no_such_run", mt.NO_SUCH_RUN.format(name=marathon["name"]))
        return row

    async def archived_detail(guild: Any, marathon_id: Any) -> dict[str, Any]:
        row = await archived_marathon(bot.db, guild.id, marathon_id)
        if row is None:
            raise Refused(404, "not_found", mt.NO_SUCH_MARATHON.format(given=str(marathon_id)[:40]))
        runs = await archived_runs(bot.db, row["id"])
        statuses = await event_statuses(bot, runs)
        pairings = await archived_pairings(bot.db, row["id"])
        return await archived_row(bot, guild, row, runs) | {
            "run_list": [run_row(guild, one, statuses) for one in runs],
            "pairings": [pairing_row(guild, one) for one in pairings],
            "unmatched": [],
            "retimed_runs": 0,
            "keeps_clock": False,
            "labels": stored_labels(bot, guild, DRAWER_LABELS),
        }

    async def detail(guild: Any, marathon_id: Any) -> dict[str, Any]:
        if await get_marathon(bot.db, guild.id, marathon_id) is None:
            return await archived_detail(guild, marathon_id)
        row = await wanted(guild, marathon_id)
        runs = await runs_of(bot.db, row["id"])
        pairings = [
            pairing_row(guild, one)
            for one in await pairings_of(bot.db, guild.id)
            if one["marathon_id"] in (None, row["id"])
        ]
        statuses = await event_statuses(bot, runs)

        def announce(run: Any, user_id: Any) -> Any:
            return person_state(bot, guild, row, run, user_id)

        spotlit = await spotlight_of(bot, guild, row)
        return (
            await marathon_row(bot, guild, row, runs)
            | {
                "run_list": [run_row(guild, one, statuses, announce) for one in runs],
                "pairings": pairings,
                "unmatched": mt.unmatched_names(runs),
                "retimed_runs": sig.retimed_count(runs),
                "keeps_clock": not retimes_itself(row["source"]),
                "controls": drawer_switches(
                    bot, guild, row, runs, spotlit["spotlight_state"]["state"]
                ),
                "spotlight_line": spot_template(bot, guild, row, spotlit["spotlight_state"]),
                "labels": stored_labels(bot, guild, DRAWER_LABELS),
            }
            | spotlit
        )

    async def people(guild: Any, marathon: Any) -> list[dict[str, Any]]:
        return [
            pairing_row(guild, one)
            for one in await pairings_of(bot.db, guild.id)
            if one["marathon_id"] in (None, marathon["id"])
        ]

    async def board(guild: Any, marathon: Any) -> dict[str, Any]:
        state = await people_state(bot, guild, marathon)
        opted = ma.opted_out(marathon)
        words = words_for(bot, guild.id)
        overrides = await baf_overrides(bot.db)
        silent = optouts.silenced(bot.db, guild.id)

        def mention(user_id: int, name: str) -> Any:
            return mention_state(bot, guild, marathon, user_id, name)

        def rule(entry: dict[str, Any]) -> Any:
            return baf_rule(
                bot,
                guild,
                held=entry.get(mt.NOT_OURS_ID),
                user_id=entry.get("user_id"),
                overrides=overrides,
            )

        return {
            "marathon_id": marathon["id"],
            "timezone": zone_of(bot, guild),
            "pairings": await people(guild, marathon),
            "baf": [
                entry_row(guild, one, opted, words, mention, rule, silent)
                for one in state["baf"]
            ],
            "others": [
                entry_row(guild, one, None, words, None, rule, silent) for one in state["others"]
            ],
            "labels": stored_labels(bot, guild, PEOPLE_LABELS),
            "baf_names": await baf_names(guild),
        }

    async def baf_names(guild: Any) -> list[dict[str, Any]]:
        return [baf_name_row(guild, one) for one in await marked_names(bot.db, guild.id)]

    async def override_move(
        request: Request, user_id: str, on: bool, reason: Any = None
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        member_id = wanted_id(user_id)
        done = answered(
            await set_baf_override(
                bot,
                guild,
                actor_for(bot, who, guild),
                member_id,
                on,
                reason=reason,
                via=VIA_WEBSITE,
            )
        )
        return {
            "user_id": str(member_id),
            "override": int(member_id) in await baf_overrides(bot.db),
            "message": done.message,
        }

    @router.post("/baf-override/{user_id}")
    async def marathon_baf_override(
        request: Request, user_id: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        return await override_move(request, user_id, True, (payload or {}).get("reason"))

    @router.delete("/baf-override/{user_id}")
    async def marathon_baf_override_clear(request: Request, user_id: str) -> dict[str, Any]:
        return await override_move(request, user_id, False)

    @router.get("")
    async def marathon_list() -> dict[str, Any]:
        guild = require_guild(bot)
        require_db(bot)
        rows = [
            await marathon_row(bot, guild, row) for row in await list_marathons(bot.db, guild.id)
        ]
        return {
            "mode": bot.store.get(guild.id, MARATHON_MODE_KEY),
            "marathons": rows,
            "next_waiting": len([one for one in rows if one["next_waiting"]]),
            "event_mode_default": default_mode(bot, guild.id),
            "event_modes": event_modes(),
        }

    @router.get("/archive")
    async def marathon_archive(limit: int = 50, offset: int = 0) -> dict[str, Any]:
        guild = require_guild(bot)
        require_db(bot)
        wanted_limit, skip = page_of(limit, offset)
        rows = await list_archived(bot.db, guild.id, wanted_limit, skip)
        return {
            "total": await count_archived(bot.db, guild.id),
            "limit": wanted_limit,
            "offset": skip,
            "marathons": [await archived_row(bot, guild, row) for row in rows],
        }

    @router.get("/member-rule")
    async def marathon_member_rule() -> dict[str, Any]:
        guild = require_guild(bot)
        require_db(bot)
        return await member_rule_state(bot, guild)

    @router.get("/optout-except")
    async def marathon_optout_except() -> dict[str, Any]:
        guild = require_guild(bot)
        require_db(bot)
        return await optout_except_state(bot, guild)

    @router.get("/baf-names")
    async def marathon_baf_names() -> dict[str, Any]:
        guild = require_guild(bot)
        require_db(bot)
        return {
            "baf_names": await baf_names(guild),
            "labels": stored_labels(bot, guild, PEOPLE_LABELS),
        }

    @router.post("")
    async def marathon_create(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        if payload.get("next_of") not in (None, ""):
            parent = await wanted(guild, payload["next_of"])
            linked = answered(
                await add_next(
                    bot,
                    guild,
                    actor_for(bot, who, guild),
                    parent,
                    event_id=payload.get("event_id"),
                    via=VIA_WEBSITE,
                )
            )
            return await detail(guild, linked.value["id"]) | {"message": linked.message}
        make_event = payload.get("make_event")
        if make_event is not None and not isinstance(make_event, bool):
            raise Refused(422, "bad_make_event", BAD_MAKE_EVENT)
        made = answered(
            await create_marathon(
                bot,
                guild,
                actor_for(bot, who, guild),
                name=payload.get("name"),
                url=payload.get("schedule_url"),
                spotlight_id=payload.get("spotlight_id"),
                make_event=make_event,
                event_mode=payload.get("event_mode"),
                via=VIA_WEBSITE,
            )
        )
        return await detail(guild, made.value["id"]) | {"message": made.message}

    @router.get("/{marathon_id}")
    async def marathon_one(marathon_id: int) -> dict[str, Any]:
        guild = require_guild(bot)
        require_db(bot)
        return await detail(guild, marathon_id)

    @router.patch("/{marathon_id}")
    async def marathon_patch(
        request: Request, marathon_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        actor = actor_for(bot, who, guild)
        said: list[str] = []
        if "active" in payload:
            if not isinstance(payload["active"], bool):
                raise Refused(422, "bad_active", BAD_ACTIVE)
            if bool(payload["active"]) != bool(row["active"]):
                done = answered(
                    await set_active(bot, guild, actor, row, payload["active"], via=VIA_WEBSITE)
                )
                said.append(done.message)
        if "schedule_url" in payload:
            done = answered(
                await change_link(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    payload["schedule_url"],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if "spotlight_id" in payload:
            given = payload["spotlight_id"]
            wanted_channel = None if given in (None, "", 0, "0") else wanted_id(given)
            if wanted_channel != row["spotlight_id"]:
                answered(await set_channel(bot, guild, actor, row, wanted_channel, via=VIA_WEBSITE))
        if "name" in payload or "poll_minutes" in payload:
            poll = payload.get("poll_minutes")
            renamed = answered(
                await rename_marathon(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    payload.get("name"),
                    "" if "poll_minutes" in payload and poll is None else poll,
                    via=VIA_WEBSITE,
                )
            )
            if renamed.message:
                said.append(renamed.message)
        if "event_mode" in payload:
            done = answered(
                await set_event_mode(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    payload["event_mode"],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if "spotlight_mode" in payload:
            done = answered(
                await set_spotlight_mode(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    payload["spotlight_mode"],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if "ping_role" in payload:
            done = answered(
                await set_ping_role(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    payload["ping_role"],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if "baf_event_answer" in payload:
            done = answered(
                await set_question_answer(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    payload["baf_event_answer"],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if "baf_event" in payload:
            done = answered(
                await set_baf_event(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    payload["baf_event"],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if "scan_hosts" in payload:
            said.append(mh.SCAN_GONE)
        if "host_events" in payload:
            said.append(words(bot, guild.id, MARATHON_HOST_EVENTS_GONE_KEY))
        if mh.ANNOUNCE in payload:
            done = answered(
                await set_switch(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    mh.ANNOUNCE,
                    payload[mh.ANNOUNCE],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if mh.HOST_ANNOUNCE in payload:
            done = answered(
                await set_switch(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    mh.HOST_ANNOUNCE,
                    payload[mh.HOST_ANNOUNCE],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if mh.OVERLAY in payload:
            done = answered(
                await set_switch(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    mh.OVERLAY,
                    payload[mh.OVERLAY],
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        if "public_highlight" in payload:
            said.append(mtc.HIGHLIGHT_GONE)
        if "dismiss_next" in payload:
            if payload["dismiss_next"] is not True:
                raise Refused(422, "bad_dismiss", BAD_DISMISS)
            done = answered(
                await dismiss_next(
                    bot,
                    guild,
                    actor,
                    await wanted(guild, marathon_id),
                    event_id=payload.get("event_id"),
                    via=VIA_WEBSITE,
                )
            )
            said.append(done.message)
        return await detail(guild, marathon_id) | {"message": " ".join(said)}

    @router.post("/{marathon_id}/press")
    async def marathon_press(
        request: Request, marathon_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        await wanted(guild, marathon_id)
        action, to = payload.get("action"), payload.get("to")
        if not mtc.drawer_move(action, to):
            raise Refused(422, "bad_press", mtc.BAD_PRESS)
        actor = actor_for(bot, who, guild)
        done = answered(
            await press(bot, guild, actor, marathon_id, str(action), str(to), via=VIA_WEBSITE)
        )
        said = mtc.site_words(done.message, zone_of(bot, guild))
        return await detail(guild, marathon_id) | {"message": said}

    @router.delete("/{marathon_id}")
    async def marathon_delete(request: Request, marathon_id: int) -> dict[str, Any]:
        await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        await wanted(guild, marathon_id)
        raise Refused(410, REMOVE_GONE_CODE, REMOVE_GONE)

    @router.post("/{marathon_id}/archive")
    async def marathon_archive_one(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        actor = actor_for(bot, who, guild)
        done = answered(await archive_marathon(bot, guild, actor, row, why=STAFF, via=VIA_WEBSITE))
        return await detail(guild, marathon_id) | {"message": done.message}

    def wanted_on(payload: Any) -> bool:
        on = (payload or {}).get("on", True)
        if not isinstance(on, bool):
            raise Refused(422, "bad_on", mi.BAD_ON)
        return on

    @router.post("/{marathon_id}/track")
    async def marathon_track(
        request: Request, marathon_id: int, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        actor = actor_for(bot, who, guild)
        move = track_marathon if wanted_on(payload) else untrack_marathon
        done = answered(await move(bot, guild, actor, row, via=VIA_WEBSITE))
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.post("/{marathon_id}/ignore")
    async def marathon_ignore(
        request: Request, marathon_id: int, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        actor = actor_for(bot, who, guild)
        done = answered(
            await ignore_marathon(bot, guild, actor, row, wanted_on(payload), via=VIA_WEBSITE)
        )
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.post("/{marathon_id}/inbox")
    async def marathon_inbox_now(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        actor = actor_for(bot, who, guild)
        done = answered(await post_now(bot, guild, actor, row, via=VIA_WEBSITE))
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.post("/{marathon_id}/restore")
    async def marathon_restore(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        actor = actor_for(bot, who, guild)
        done = answered(await restore_marathon(bot, guild, actor, marathon_id, via=VIA_WEBSITE))
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.post("/{marathon_id}/refresh")
    async def marathon_refresh(request: Request, marathon_id: int) -> dict[str, Any]:
        await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        read = answered(await refresh_marathon(bot, guild, row))
        return await detail(guild, marathon_id) | {
            "message": mt.REFRESHED.format(
                name=row["name"],
                runs=(read.value or {}).get("runs", 0),
                ours=len([one for one in await runs_of(bot.db, row["id"]) if mt.is_ours(one)]),
            )
        }

    @router.post("/{marathon_id}/sheet-times")
    async def marathon_sheet_times(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await sheet_times(bot, guild, actor_for(bot, who, guild), row, via=VIA_WEBSITE)
        )
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.post("/{marathon_id}/next")
    async def marathon_next(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await look_again(bot, guild, actor_for(bot, who, guild), row, via=VIA_WEBSITE)
        )
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.post("/{marathon_id}/event")
    async def marathon_make_event(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await make_event_now(bot, guild, actor_for(bot, who, guild), row, via=VIA_WEBSITE)
        )
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.delete("/{marathon_id}/event")
    async def marathon_unlink_event(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await unlink_the_event(bot, guild, actor_for(bot, who, guild), row, via=VIA_WEBSITE)
        )
        return await detail(guild, marathon_id) | {"message": done.message}

    @router.post("/{marathon_id}/board")
    async def marathon_board(request: Request, marathon_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await post_board(bot, guild, actor_for(bot, who, guild), row, via=VIA_WEBSITE)
        )
        return await detail(guild, marathon_id) | {"message": done.message}

    async def archived_board(guild: Any, marathon: Any) -> dict[str, Any]:
        state = await archived_people_state(bot, guild, marathon)
        words = words_for(bot, guild.id)
        return {
            "marathon_id": marathon["id"],
            "timezone": zone_of(bot, guild),
            "archived": True,
            "pairings": [pairing_row(guild, one) for one in state["pairings"]],
            "baf": [entry_row(guild, one, ma.opted_out(marathon), words) for one in state["baf"]],
            "others": [entry_row(guild, one, None, words) for one in state["others"]],
        }

    @router.get("/{marathon_id}/people")
    async def marathon_people(marathon_id: int) -> dict[str, Any]:
        guild = require_guild(bot)
        require_db(bot)
        if await get_marathon(bot.db, guild.id, marathon_id) is None:
            gone = await archived_marathon(bot.db, guild.id, marathon_id)
            if gone is not None:
                return await archived_board(guild, gone)
        return await board(guild, await wanted(guild, marathon_id))

    @router.post("/{marathon_id}/people/{person}/spotlight")
    async def marathon_spotlight(
        request: Request, marathon_id: int, person: str, payload: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        run_id = (payload or {}).get("run_id")
        done = answered(
            await spotlight_runner(
                bot,
                guild,
                actor_for(bot, who, guild),
                row,
                person,
                run_id=wanted_id(run_id) if run_id not in (None, "") else None,
                via=VIA_WEBSITE,
            )
        )
        return await board(guild, row) | {"message": done.message}

    @router.delete("/{marathon_id}/people/{person}/spotlight")
    async def marathon_unspotlight(
        request: Request, marathon_id: int, person: str
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await unspotlight_runner(
                bot, guild, actor_for(bot, who, guild), row, person, via=VIA_WEBSITE
            )
        )
        return await board(guild, row) | {"message": done.message}

    async def opt_move(request: Request, marathon_id: int, user_id: str, out: bool) -> Any:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await set_opt_out(
                bot,
                guild,
                actor_for(bot, who, guild),
                row,
                [wanted_id(user_id)],
                out,
                via=VIA_WEBSITE,
            )
        )
        return await board(guild, await wanted(guild, marathon_id)) | {"message": done.message}

    @router.post("/{marathon_id}/people/{user_id}/opt-out")
    async def marathon_opt_out(request: Request, marathon_id: int, user_id: str) -> dict[str, Any]:
        return await opt_move(request, marathon_id, user_id, True)

    @router.delete("/{marathon_id}/people/{user_id}/opt-out")
    async def marathon_opt_in(request: Request, marathon_id: int, user_id: str) -> dict[str, Any]:
        return await opt_move(request, marathon_id, user_id, False)

    @router.post("/{marathon_id}/people/{user_id}/mention")
    async def marathon_mention(
        request: Request, marathon_id: int, user_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await set_mention(
                bot,
                guild,
                actor_for(bot, who, guild),
                row,
                wanted_id(user_id),
                payload.get("to"),
                via=VIA_WEBSITE,
            )
        )
        return await board(guild, await wanted(guild, marathon_id)) | {"message": done.message}

    @router.post("/{marathon_id}/runs/{run_id}/people/{user_id}/announce")
    async def marathon_run_announce(
        request: Request, marathon_id: int, run_id: int, user_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await set_run_answer(
                bot,
                guild,
                actor_for(bot, who, guild),
                row,
                run_id,
                wanted_id(user_id),
                payload.get("to", "missing"),
                via=VIA_WEBSITE,
            )
        )
        return await board(guild, await wanted(guild, marathon_id)) | {"message": done.message}

    @router.post("/{marathon_id}/people")
    async def marathon_pair(
        request: Request, marathon_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        given = payload.get("user_id")
        done = answered(
            await pair_runner(
                bot,
                guild,
                actor_for(bot, who, guild),
                row,
                payload.get("runner_name"),
                wanted_id(given) if given not in (None, "") else None,
                everywhere=bool(payload.get("everywhere")),
                twitch_login=payload["twitch_login"] if "twitch_login" in payload else mh.KEEP,
                via=VIA_WEBSITE,
            )
        )
        return {"pairings": await people(guild, row), "message": done.message}

    @router.patch("/{marathon_id}/people/{pairing_id}")
    async def marathon_pairing_login(
        request: Request, marathon_id: int, pairing_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        pairing = await pairing_by_id(bot.db, guild.id, pairing_id)
        if pairing is None or pairing["marathon_id"] not in (None, row["id"]):
            raise Refused(404, "no_such_pairing", mt.NO_SUCH_PAIRING)
        done = answered(
            await set_pairing_login(
                bot,
                guild,
                actor_for(bot, who, guild),
                row,
                pairing,
                payload.get("twitch_login"),
                via=VIA_WEBSITE,
            )
        )
        return await board(guild, row) | {"message": done.message}

    @router.delete("/{marathon_id}/people/{pairing_id}")
    async def marathon_unpair(
        request: Request, marathon_id: int, pairing_id: int
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        pairing = await pairing_by_id(bot.db, guild.id, pairing_id)
        if pairing is None or pairing["marathon_id"] not in (None, row["id"]):
            raise Refused(404, "no_such_pairing", mt.NO_SUCH_PAIRING)
        done = answered(
            await unpair_runner(
                bot, guild, actor_for(bot, who, guild), row, pairing, via=VIA_WEBSITE
            )
        )
        return {"pairings": await people(guild, row), "message": done.message}

    @router.post("/{marathon_id}/baf-names")
    async def marathon_baf_name(
        request: Request, marathon_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await mark_baf_name(
                bot,
                guild,
                actor_for(bot, who, guild),
                row,
                payload.get("runner_name"),
                via=VIA_WEBSITE,
            )
        )
        return await board(guild, await wanted(guild, marathon_id)) | {"message": done.message}

    @router.post("/{marathon_id}/baf-names/preview")
    async def marathon_baf_name_preview(
        marathon_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """What Count as BaF, no member would reach, in the confirm's words; writes nothing."""
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(await preview_baf_name(bot, guild, row, payload.get("runner_name")))
        found = done.value or {}
        return {
            "runner_name": found.get("runner_name"),
            "runs": int(found.get("runs") or 0),
            "marathons": int(found.get("marathons") or 0),
            "ask": done.value is not None,
            "said": done.message,
        }

    @router.delete("/{marathon_id}/baf-names/{name_id}")
    async def marathon_unbaf_name(
        request: Request, marathon_id: int, name_id: int
    ) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        done = answered(
            await unmark_by_id(
                bot, guild, actor_for(bot, who, guild), row, name_id, via=VIA_WEBSITE
            )
        )
        return await board(guild, await wanted(guild, marathon_id)) | {"message": done.message}

    @router.post("/{marathon_id}/runs/{run_id}/shout")
    async def marathon_shout(request: Request, marathon_id: int, run_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        run = await wanted_run(row, run_id)
        done = answered(
            await shout_now(bot, guild, actor_for(bot, who, guild), row, run, via=VIA_WEBSITE)
        )
        return {
            "run": run_row(guild, await run_by_id(bot.db, row["id"], run_id)),
            "message": done.message,
        }

    @router.post("/{marathon_id}/runs/{run_id}/done")
    async def marathon_run_done(request: Request, marathon_id: int, run_id: int) -> dict[str, Any]:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        run = await wanted_run(row, run_id)
        done = answered(
            await mark_done(bot, guild, actor_for(bot, who, guild), row, run, via=VIA_WEBSITE)
        )
        return {
            "run": run_row(guild, await run_by_id(bot.db, row["id"], run_id)),
            "message": done.message,
        }

    async def run_step(request: Request, marathon_id: int, run_id: int, shared: Any) -> Any:
        who = await writer(request)
        guild = require_guild(bot)
        require_db(bot)
        require_cog(bot, COG, FEATURE)
        row = await wanted(guild, marathon_id)
        run = await wanted_run(row, run_id)
        done = answered(
            await shared(bot, guild, actor_for(bot, who, guild), row, run, via=VIA_WEBSITE)
        )
        return {
            "run": run_row(guild, await run_by_id(bot.db, row["id"], run_id)),
            "message": done.message,
        }

    @router.post("/{marathon_id}/runs/{run_id}/event")
    async def marathon_run_event(
        request: Request, marathon_id: int, run_id: int
    ) -> dict[str, Any]:
        return await run_event_step(request, marathon_id, run_id, make_run_event_now)

    @router.delete("/{marathon_id}/runs/{run_id}/event")
    async def marathon_run_unlink(
        request: Request, marathon_id: int, run_id: int
    ) -> dict[str, Any]:
        return await run_event_step(request, marathon_id, run_id, unlink_run_event)

    async def run_event_step(
        request: Request, marathon_id: int, run_id: int, shared: Any
    ) -> dict[str, Any]:
        found = await run_step(request, marathon_id, run_id, shared)
        run = await run_by_id(bot.db, int(marathon_id), run_id)
        return found | {"run": run_row(require_guild(bot), run, await event_statuses(bot, [run]))}

    @router.post("/{marathon_id}/runs/{run_id}/upcoming")
    async def marathon_run_upcoming(
        request: Request, marathon_id: int, run_id: int
    ) -> dict[str, Any]:
        return await run_step(request, marathon_id, run_id, mark_upcoming)

    @router.post("/{marathon_id}/runs/{run_id}/live")
    async def marathon_run_live(request: Request, marathon_id: int, run_id: int) -> dict[str, Any]:
        return await run_step(request, marathon_id, run_id, mark_live)

    @router.post("/{marathon_id}/runs/{run_id}/start")
    async def marathon_run_start(
        request: Request, marathon_id: int, run_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        async def shared(bot: Any, guild: Any, actor: Any, row: Any, run: Any, *, via: str):
            return await set_start(
                bot, guild, actor, row, run, payload.get("at"), payload.get("tz"), via=via
            )

        return await run_step(request, marathon_id, run_id, shared)

    @router.post("/{marathon_id}/runs/{run_id}/shift")
    async def marathon_run_shift(
        request: Request, marathon_id: int, run_id: int, payload: dict[str, Any]
    ) -> dict[str, Any]:
        async def shared(bot: Any, guild: Any, actor: Any, row: Any, run: Any, *, via: str):
            return await shift_day(bot, guild, actor, row, run, payload.get("minutes"), via=via)

        return await run_step(request, marathon_id, run_id, shared)

    return router
