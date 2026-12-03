from __future__ import annotations

import asyncio
import hashlib
import json
import pathlib
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import discord
import pytest
import pytest_asyncio
from discord.ext import tasks

from black_bloc import (
    applications,
    doc_import,
    guides,
    knowledge,
    minutes,
    ninja_store,
    optouts,
    pings,
    post_blocks,
    posts,
    questions_store,
    role_audit_store,
    sticky,
)
from black_bloc import role_audit as ra
from black_bloc import rolegrants as grants
from black_bloc import timed_roles_waiting as timed_waits
from black_bloc.api.auth import SESSION_COOKIE, SESSION_TTL_SECONDS, sign_session
from black_bloc.api.settings_api import grouped
from black_bloc.chat import add_line as add_chat_line
from black_bloc.chat import create_intent
from black_bloc.chat import seed_defaults as seed_chat
from black_bloc.chat_memory import Note as MemoryNote
from black_bloc.chat_memory import Profile as MemoryProfile
from black_bloc.chat_memory import save_profile
from black_bloc.chat_voice import pin as pin_voice
from black_bloc.cogs.community.birthdays import Birthdays, save_birthday
from black_bloc.cogs.community.polls import add_options as add_poll_options
from black_bloc.cogs.community.polls import (
    create_poll,
    options_of,
    record_vote,
    set_posted,
    set_recurrence,
)
from black_bloc.cogs.community.role_menus import add_option, create_menu, get_menu
from black_bloc.cogs.community.tempvoice import add_channel
from black_bloc.cogs.content.golive import set_link, start_session
from black_bloc.cogs.content.marathon import (
    Marathons,
    create_marathon,
    insert_baf_name,
    runs_of,
    upsert_pairing,
)
from black_bloc.cogs.content.marathon_feeds import insert_feed
from black_bloc.cogs.content.marathon_people import spotlight_runner
from black_bloc.cogs.content.raidtrain import create_train
from black_bloc.cogs.content.raidtrain import set_status as set_train_status
from black_bloc.cogs.content.spotlight import add_channel as add_spotlight
from black_bloc.cogs.content.spotlight import add_window as add_ping_window_row
from black_bloc.cogs.content.youtube import YouTube
from black_bloc.cogs.content.youtube import set_link as set_youtube_link
from black_bloc.cogs.moderation.honeypot import record_hit
from black_bloc.cogs.moderation.modmail import add_message, create_ticket, set_ticket_place
from black_bloc.events import WHERE_OTHER, Where, create_event, set_review
from black_bloc.golive import StreamInfo
from black_bloc.llm import ANTHROPIC, GROQ, Usage
from black_bloc.llm import MODEL as HAIKU
from black_bloc.llm import record as llm_record
from black_bloc.marathon_sources import Person, Run
from black_bloc.modcases import add_case, mark_case_void
from black_bloc.modmail import IN
from black_bloc.polls import next_occurrence
from black_bloc.requests import HOLD, IN_PROGRESS, OPEN, REVIEW, create_request
from black_bloc.requests import add_comment as add_request_comment
from black_bloc.requests import set_fields as set_request_fields
from black_bloc.requests import set_status as set_request_status

CONTRACT = Path(__file__).resolve().parents[2] / "site" / "mock" / "contract.json"
MEMBER_ID = 21
YT_CHANNEL = "UCsXVk37bltHxD1rDPwtNM8Q"
PING_MEMBER_ID = 22
HOST_MEMBER_ID = 4242
INBOX_FORUM_ID = 424_242


class FakeClient:
    """The YouTube client, offline: the contract checks payload shapes, never YouTube."""

    keyed = False

    async def resolve(self, text):
        return (YT_CHANNEL, "Ada Makes")

    async def close(self):
        return None


class FakeCog:
    """One loop-bearing cog, because /api/status reports nothing without one."""

    @tasks.loop(minutes=5)
    async def _sweep(self) -> None:
        return None

    def loop_health(self, name: str):
        return (datetime.now(UTC).isoformat(), None)


class ContractSchedule:
    """The GDQ tracker, canned: three runs from two hours out, so every run is upcoming."""

    async def resolve(self, source, ref):
        return ("74", "Awesome Games Done Quick 2027")

    async def runs(self, source, ref):
        start = datetime.now(UTC).replace(microsecond=0) + timedelta(hours=2)

        def one(ident, minutes, game, name, part, login=None):
            return Run(
                str(ident),
                ident,
                game,
                game,
                "Any%",
                (start + timedelta(minutes=minutes)).isoformat(),
                (start + timedelta(minutes=minutes + 60)).isoformat(),
                3600,
                (Person(name, login, part),),
            )

        return [
            one(1, 0, "Celeste", "Somebody", "runner", "somebody_runs"),
            one(2, 60, "Super Metroid", "Contract Runner", "runner", "contractrunner"),
            one(3, 120, "Blaster Master", "Interview Crew", "host"),
        ]

    async def horaro_schedules(self, slug):
        return []

    async def hotfix_sheet(self, page_url=None, fallback=None):
        sheet = pathlib.Path(__file__).parents[1] / "fixtures" / "marathon" / "gdq_hotfix_sheet.csv"
        return (sheet.read_text(encoding="utf-8"), "https://docs.google.com/spreadsheets/d/e/x/pub")

    async def viewer(self, page_url, *, with_rows=False):
        from black_bloc.marathon_viewer import Viewer

        return Viewer(page=page_url, hosts={"anarchy": "anarchyasf"}, rows=3)

    async def events(self, source="gdq"):
        ahead = (datetime.now(UTC) + timedelta(days=90)).replace(microsecond=0)
        return [
            {
                "id": 75,
                "short": "SGDQ2027",
                "name": "Summer Games Done Quick 2027",
                "datetime": ahead.isoformat(),
                "archived": False,
                "draft": True,
            }
        ]

    async def close(self):
        return None


class FakeRaidTrains:
    """The raid-train cog's three side effects, without a Discord channel to post into."""

    @tasks.loop(minutes=5)
    async def sweep(self) -> None:
        return None

    last_sweep_ok_at = None
    last_sweep_error = None
    sweep_failures = 0

    def loop_health(self, name: str):
        return (datetime.now(UTC).isoformat(), None)

    async def publish_lineup(self, guild, train_id) -> None:
        return None

    async def _refresh_lineup(self, guild, train_id) -> None:
        return None

    def _lock(self, train_id) -> asyncio.Lock:
        return asyncio.Lock()

    async def retime_scheduled_event(self, guild, train_id) -> None:
        return None

    async def cancel_train(self, guild, train, reason, actor) -> int:
        await set_train_status(self.db, train["id"], "cancelled", reason=reason)
        return 0


def contract() -> dict:
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


ROUTES = contract()["routes"]
IDS = [f"{route['method']} {route['path']}" for route in ROUTES]


def missing(found: dict, keys: list[str]) -> list[str]:
    return [key for key in keys if key not in found]


def check_rows(where: str, rows: list, keys: list[str], *, allow_empty: bool = False) -> None:
    assert isinstance(rows, list), f"{where} is {type(rows).__name__}, not a list"
    if not rows:
        assert allow_empty, f"{where} came back empty, so its row shape was never checked"
        return
    for row in rows:
        assert not missing(row, keys), f"{where} row is missing {missing(row, keys)}"


def check(where: str, payload, spec: dict) -> None:
    keys = spec.get("keys", [])
    shape = spec["shape"]
    if shape == "list":
        check_rows(where, payload, keys)
    elif shape == "map":
        assert isinstance(payload, dict) and payload, f"{where} came back empty"
        for value in payload.values():
            assert not missing(value, keys), f"{where} entry is missing {missing(value, keys)}"
    elif shape == "namespaces":
        assert isinstance(payload, dict)
        for namespace in spec["namespaces"]:
            assert namespace in payload, f"{where} has no {namespace} namespace"
            check_rows(f"{where}[{namespace}]", payload[namespace], keys)
        for namespace in spec["no_namespaces"]:
            assert namespace not in payload, (
                f"{where} still groups {namespace} on its own; it belongs in automod"
            )
    else:
        assert isinstance(payload, dict), f"{where} is {type(payload).__name__}, not an object"
        assert not missing(payload, keys), f"{where} is missing {missing(payload, keys)}"
    for field, row_keys in (spec.get("rows") or {}).items():
        if shape == "list":
            for row in payload:
                check_rows(f"{where}.{field}", row[field], row_keys)
        else:
            check_rows(f"{where}.{field}", payload[field], row_keys)
    for field, nested_keys in (spec.get("nested") or {}).items():
        found = payload[field]
        assert isinstance(found, dict), f"{where}.{field} is not an object"
        assert not missing(found, nested_keys), (
            f"{where}.{field} is missing {missing(found, nested_keys)}"
        )


async def make_request(
    db, guild_id: int, user_id: int, what: str, status: str, decided_by: int | None = None
) -> int:
    return await create_request(
        db,
        guild_id,
        user_id,
        what=what,
        why="the google doc nobody can find is where ideas go to die",
        due_on=None,
        status=status,
        decided_by=decided_by,
    )


async def make_poll(db, guild_id: int, question: str, status: str) -> int:
    poll_id = await create_poll(
        db,
        guild_id,
        MEMBER_ID,
        question=question,
        kind="single",
        surface="native",
        multi=False,
        anonymous=False,
        results="live",
        hours=24,
        channel_id=None,
        ping_role_id=None,
        status=status,
    )
    await add_poll_options(db, poll_id, ["Saturday", "Sunday"])
    return poll_id


async def sign_in_staff(client, db, wf, uid: int = 7) -> None:
    """The staff cookie without the `sign_in` fixture, which a module-scoped seed cannot ask for."""
    at = datetime.now(UTC)
    sid = f"contract-{uid}"
    await db.conn.execute(
        "INSERT OR REPLACE INTO sessions(id, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (sid, uid, at.isoformat(), (at + timedelta(seconds=SESSION_TTL_SECONDS)).isoformat()),
    )
    await db.conn.commit()
    client.cookies.set(
        SESSION_COOKIE,
        sign_session(
            wf.SECRET,
            {
                "uid": str(uid),
                "name": "Mod",
                "avatar": None,
                "staff": True,
                "sid": sid,
                "exp": int(time.time()) + SESSION_TTL_SECONDS,
            },
        ),
    )


def inbox_forum(guild, wf):
    room = wf.Channel(INBOX_FORUM_ID, "marathons", position=9)
    room.type = discord.ChannelType.forum
    room.guild = guild
    guild.channels.append(room)


TIMED_ROLE_ID = 44
SPARE_ROLE_ID = 46
TIMED_MEMBER_ID = 47
ROLE_AUDIT_VERIFIED_ID = 48
OPTOUT_ROLE_ID = 49
OPTOUT_MEMBER_ID = 50


def seed_members(guild, wf) -> None:
    wf.member(guild, MEMBER_ID, name="ada")
    wf.member(guild, 7, name="lead", staff=True)
    guild.owner_id = 7
    # F14: {member_id} is given a ping role below, so the POST needs somebody who has none —
    # otherwise it answers the 409 that says they already have one.
    wf.member(guild, PING_MEMBER_ID, name="namu")
    guild.roles.append(wf.Role(TIMED_ROLE_ID, "Runner", position=1))
    guild.roles.append(wf.Role(SPARE_ROLE_ID, "Host", position=1))
    wf.member(guild, TIMED_MEMBER_ID, name="runs").roles.append(guild.get_role(TIMED_ROLE_ID))
    guild.roles.append(wf.Role(OPTOUT_ROLE_ID, "Crew", position=2))
    wf.member(guild, OPTOUT_MEMBER_ID, name="crew").roles.append(guild.get_role(OPTOUT_ROLE_ID))
    guild.chunked = True



async def seed_world(client, web, guild, wf) -> dict:
    """One of everything the contract's routes read, so no route answers empty."""
    seed_members(guild, wf)
    db, guild_id = web.db, wf.GUILD_ID
    await web.store.set(guild_id, "marathon_optout_role_ids", [OPTOUT_ROLE_ID], by=7)
    await sign_in_staff(client, db, wf)

    web.cogs["Contract"] = FakeCog()
    web.cogs["Birthdays"] = Birthdays(web)
    # Both **Make the forum** routes need somewhere to make it; the forum keys stay blank so
    # each entry makes its own and neither is refused as already there.
    await web.store.set(guild_id, "modmail_category_id", wf.CATEGORY_ID, by=7)
    await web.store.set(guild_id, "events_create_scheduled", False, by=7)
    # A raid train's own event is reviewed the way a proposal is, so it needs the category a
    # review room is made in — without one `submit_event` refuses and so does the route.
    await web.store.set(guild_id, "events_category_id", wf.CATEGORY_ID, by=7)
    await web.store.set(guild_id, "pings_mode", "on", by=7)
    # The ping roles are the Admin role, never Member: Member is the role-menu entries' role, and
    # a role `/pings` hands out is refused on a menu (pings no longer keeps role menus).
    await pings.set_fan_role(db, guild_id, MEMBER_ID, wf.ADMIN_ROLE_ID, 7)
    # The streamer list: one on it, and PING_MEMBER_ID off it so the restore route has
    # something to restore. Nobody is added by hand in the app — a go-live is what lists them.
    for user_id, listed in ((MEMBER_ID, 1), (PING_MEMBER_ID, 0)):
        await db.conn.execute(
            "INSERT OR REPLACE INTO streamers(guild_id, user_id, first_live_at, last_live_at, "
            "live_count, platform, login, listed, hidden_by, hidden_at) "
            "VALUES (?, ?, ?, ?, 3, 'Twitch', NULL, ?, ?, ?)",
            (
                guild_id,
                user_id,
                "2026-09-01T00:00:00+00:00",
                "2026-09-10T00:00:00+00:00",
                listed,
                None if listed else 7,
                None if listed else "2026-09-11T00:00:00+00:00",
            ),
        )
    await db.conn.commit()

    case_id = await add_case(
        db,
        guild_id,
        MEMBER_ID,
        "warn",
        moderator_id=7,
        reason="contract seed",
        mode="shadow",
        applied=False,
        actions=["warn"],
    )
    # A case already VOIDED, because /restore is only legal from there. The seed is built ONCE
    # per module now, so this id is spent by the single entry that restores it and by nothing else.
    voided_case_id = await add_case(
        db, guild_id, MEMBER_ID, "warn", moderator_id=7, reason="contract seed, voided"
    )
    await mark_case_void(db, voided_case_id, 7, "wrong member")
    starts = datetime.now(UTC) + timedelta(days=1)
    event_id = await create_event(
        db,
        guild_id,
        MEMBER_ID,
        title="Bloc night",
        description="come along",
        where=Where(WHERE_OTHER, None, "the park"),
        starts_at=starts,
        finishes_at=starts + timedelta(hours=2),
    )
    # The room the events page's Remove-its-room entry acts on. The guild is rebuilt for every
    # entry, so the channel it deletes comes back with it.
    await set_review(db, event_id, wf.OTHER_CHANNEL_ID, None)
    ticket_id = await create_ticket(db, guild_id, MEMBER_ID, "channel")
    await set_ticket_place(db, ticket_id, wf.TEST_CHANNEL_ID, None)
    await add_message(db, ticket_id, MEMBER_ID, IN, content="are you there?")
    hit_id = await record_hit(
        db, guild_id, MEMBER_ID, wf.OTHER_CHANNEL_ID, 999, "buy my coins", "shadow", "would_ban"
    )
    await set_link(db, MEMBER_ID, "adastreams", "t-1")
    youtube = YouTube(web)
    youtube.client = FakeClient()
    web.cogs["YouTube"] = youtube
    await set_youtube_link(db, MEMBER_ID, YT_CHANNEL, "@ada", "Ada Makes")
    await optouts.set_out(db, guild_id, MEMBER_ID, optouts.ANNOUNCE)
    await db.conn.execute(
        "INSERT INTO marathon_baf_overrides(user_id, by, at, reason) VALUES (?, 7, ?, ?)",
        (PING_MEMBER_ID, "2026-10-20T09:00:00+00:00", "runs with us every year"),
    )
    await db.conn.commit()
    await start_session(
        db,
        guild_id,
        MEMBER_ID,
        "presence",
        StreamInfo(url="https://twitch.tv/ada", game="Balatro", title="one more"),
        "on",
    )
    await save_birthday(db, guild_id, MEMBER_ID, 3, 4, None, "staff")
    await add_channel(db, wf.VOICE_CHANNEL_ID, guild_id, MEMBER_ID, wf.OTHER_CHANNEL_ID)
    await web.store.set(guild_id, "tempvoice_creator_ids", [wf.VOICE_CHANNEL_ID], by=7)
    # Timed roles (§7.2): the list is the server's own and a timed role is never given ad hoc,
    # so it holds a role of its own — Member stays free for the Timed roles grant routes.
    client.post("/api/rolemenus", json={"title": "Contract"})
    client.post("/api/rolemenus/timed-roles", json={"role_id": str(TIMED_ROLE_ID)})
    client.post("/api/rolemenus", json={"title": "Volunteers", "ends_at": "2099-02-01"})
    # §8: somebody waits for an event, so the Waiting for an event list has a row to check.
    await timed_waits.put(
        db,
        guild_id,
        MEMBER_ID,
        [TIMED_ROLE_ID],
        prompt_id=None,
        assigner_id=7,
        until=datetime.now(UTC) + timedelta(days=10),
        by=7,
    )
    client.put("/api/settings/poll_auto_thread", json={"value": True})
    client.post("/api/modmail/snippets", json={"name": "contract", "content": "hello"})
    client.post("/api/modmail/blocks", json={"user_id": str(MEMBER_ID)})
    await create_menu(
        db, guild_id, "runner", "Runner", None, "multiple", approval=True, expires_days=7
    )
    runner = await get_menu(db, guild_id, "runner")
    await add_option(db, runner["id"], wf.STAFF_ROLE_ID, "Runner", None)
    request_id = await grants.create_request(
        db, guild_id, runner["id"], MEMBER_ID, wf.STAFF_ROLE_ID
    )
    poll_id = await make_poll(db, guild_id, "Best day for the cookout?", "open")
    await set_posted(
        db,
        poll_id,
        channel_id=wf.TEST_CHANNEL_ID,
        message_id=830001,
        finishes_at=datetime.now(UTC) + timedelta(hours=20),
    )
    await record_vote(db, poll_id, (await options_of(db, poll_id))[0]["id"], MEMBER_ID)
    poll_request_id = await make_poll(db, guild_id, "Movie night?", "pending_review")
    recurrence_id = await make_poll(db, guild_id, "Are we running tonight?", "recurring")
    await set_recurrence(
        db,
        recurrence_id,
        "daily",
        "09:00",
        "America/Phoenix",
        next_occurrence("daily", "09:00", "America/Phoenix").isoformat(),
    )
    await seed_chat(db, guild_id, by=7)
    chat_intent_id = await create_intent(
        db, guild_id, "cookout_hours", ["when is the cookout"], by=7
    )
    chat_line_id = await add_chat_line(db, chat_intent_id, "Doors at six, {name}.", by=7)
    # 14b. {chat_section_id} is a STAFF note, the only kind the write entries may touch; the
    # server-written one beside it is what makes the list's two sources both real.
    chat_section_id = await knowledge.add_section(
        db, guild_id, "Cookout hours", "Doors at six, food at seven.", tag="cookout", by=7
    )
    await knowledge.add_section(
        db, guild_id, "Channels", "general, cookout-planning", source=knowledge.SERVER
    )
    # The review loop: three open items with a suggestion each and one already dismissed, so
    # approve, change, dismiss and reopen each reach a row of their own.
    review_ids = [
        await seed_review(db, guild_id, reply_id, kind, status)
        for reply_id, kind, status in (
            (9001, "phrase", "open"),
            (9002, "knowledge", "open"),
            (9003, "none", "open"),
            (9004, "phrase", "dismissed"),
        )
    ]
    # One paid turn and one free one, so /api/costs' model rows are never an empty list —
    # an empty one there would mean the ledger query broke, not that nothing was spent.
    await llm_record(
        db,
        guild_id=guild_id,
        user_id=MEMBER_ID,
        turn="contract-haiku",
        provider=ANTHROPIC,
        model=HAIKU,
        tier="important",
        usage=Usage(input_tokens=1200, output_tokens=300),
    )
    await llm_record(
        db,
        guild_id=guild_id,
        user_id=MEMBER_ID,
        turn="contract-groq",
        provider=GROQ,
        model="llama-3.3-70b-versatile",
        tier="simple",
        usage=Usage(input_tokens=400, output_tokens=90),
    )
    # {feature_request_id} is the signed-in staffer's own OPEN row, so /api/requests/mine
    # is never empty and the staff moves have something to move; {member_request_id} is
    # somebody else's, also open. {held_request_id} is already on hold, because /resume is
    # only legal from there and one entry owns it for the life of the module seed. The mock
    # seeds the same three as 25, 30 and 20.
    feature_request_id = await make_request(
        db, guild_id, 7, "A requests board on the site", OPEN
    )
    await add_request_comment(db, feature_request_id, 7, "Looking at this one this week.")
    member_request_id = await make_request(
        db, guild_id, MEMBER_ID, "Karaoke night", OPEN
    )
    held_request_id = await make_request(
        db, guild_id, MEMBER_ID, "Role menu descriptions", OPEN
    )
    await set_request_status(
        db,
        held_request_id,
        HOLD,
        decided_by=7,
        decline_reason="waiting on the role menu rewrite",
        was=OPEN,
    )
    # Third pass: {review_request_id} is already ready to check, because /sendback and
    # /accept are only legal from there, and {progress_request_id} is being worked on,
    # which is where /ready is legal. The mock seeds the same two as 11 and 12.
    review_request_id = await make_request(
        db, guild_id, MEMBER_ID, "Threads should not get an answer", OPEN
    )
    await set_request_fields(
        db,
        review_request_id,
        built="A chat_reply_in_threads setting, on by default.",
        how_to_test="Turn it off, @-mention the bot in a thread, watch it stay quiet.",
    )
    await set_request_status(
        db, review_request_id, REVIEW, decided_by=7, was=IN_PROGRESS, ready_by=7
    )
    progress_request_id = await make_request(
        db, guild_id, MEMBER_ID, "Honeypot should say what it caught", OPEN
    )
    await set_request_status(
        db, progress_request_id, IN_PROGRESS, decided_by=7, was=OPEN
    )
    # Phase 17: one profile, so GET /api/chat/memory has a row shape to read and DELETE has
    # something to clear. Preferences only, and one of them scoped to a DM.
    await save_profile(
        db,
        MEMBER_ID,
        guild_id,
        MemoryProfile(
            call_me="Sky",
            notes=(
                MemoryNote("likes short answers", "server", "2026-09-02T00:00:00+00:00"),
                MemoryNote("keep it simple", "dm", "2026-09-02T00:00:00+00:00"),
            ),
            threads=(
                MemoryNote("was asking about the cookout", "server", "2026-09-02T00:00:00+00:00"),
            ),
            turns_seen=6,
            created_at="2026-09-01T00:00:00+00:00",
            updated_at="2026-09-02T00:00:00+00:00",
        ),
    )
    # Personality tones: one pinned member, so GET /api/chat/voices has a row shape to read.
    await pin_voice(db, guild_id, MEMBER_ID, "noir", by=7)
    raid_trains = FakeRaidTrains()
    raid_trains.db = db
    web.cogs["RaidTrains"] = raid_trains
    raid_train_id = await create_train(
        db,
        guild_id,
        7,
        title="Saturday raid train",
        description="Everyone welcome.",
        starts_at=datetime.now(UTC) + timedelta(days=2),
        slot_minutes=60,
        slot_count=3,
    )
    # Phase 19: one form with questions and somebody waiting on it, plus an empty second
    # form for the DELETE entry — a form with an application waiting refuses to be deleted.
    await web.store.set(guild_id, "applications_mode", "on", by=7)
    application_form_id = client.post(
        "/api/applications/forms",
        json={
            "name": "twitch-team",
            "title": "Twitch Team",
            "description": "join the Team",
            "role_id": str(wf.PLAIN_ROLE_ID),
        },
    ).json()["id"]
    client.put(
        f"/api/applications/forms/{application_form_id}/questions",
        json={"questions": [{"label": "Twitch handle"}, {"label": "Why the Team"}]},
    )
    empty_form_id = client.post(
        "/api/applications/forms",
        json={"name": "mod-team", "title": "Mod Team", "role_id": str(wf.PLAIN_ROLE_ID)},
    ).json()["id"]
    # Every form in the list needs a question, or the list entry's row check never runs.
    client.put(
        f"/api/applications/forms/{empty_form_id}/questions",
        json={"questions": [{"label": "Why do you want to help moderate", "style": "long"}]},
    )
    application_id = await applications.create_application(
        db,
        guild_id,
        application_form_id,
        MEMBER_ID,
        applications.answers_json([("Twitch handle", "ada"), ("Why the Team", "the vibes")]),
    )
    # The no-role pass: a form that keeps a LIST, with one member approved onto it, so the
    # roster entry has a row and the remove entry has somebody to take off.
    listed_form_id = client.post(
        "/api/applications/forms",
        json={"name": "stream-team", "title": "Stream Team"},
    ).json()["id"]
    client.put(
        f"/api/applications/forms/{listed_form_id}/questions",
        json={"questions": [{"label": "Twitch handle"}]},
    )
    listed_application_id = await applications.create_application(
        db,
        guild_id,
        listed_form_id,
        MEMBER_ID,
        applications.answers_json([("Twitch handle", "ada")]),
    )
    await applications.decide_application(
        db, listed_application_id, grants.APPROVED, decided_by=7
    )
    # Guides (G1): the seventeen Black Bloc ships with, one written here so DELETE has
    # something only staff made, and one shot already stale so /api/guides/stale is never
    # empty. The mock seeds the same shapes as golive-announce and house-rules.
    await guides.seed_guides(db, guild_id)
    scratch = await guides.create_guide(
        db,
        guild_id,
        slug="house-rules",
        title="Write the house rules down",
        goal="A guide staff wrote here rather than one Black Bloc ships with.",
        audience="staff",
        feature="core",
        published=False,
        by=7,
    )
    await guides.put_steps(
        db,
        scratch,
        [{"do_text": "Press **Edit this guide**.", "expect_text": "Every line becomes a box."}],
    )
    # Posts (§C4): the one Black Bloc ships with, pointed at a channel this guild HAS so the
    # publish entry reaches it; one already posted so the takedown entry has something to
    # remove; and one staff wrote here, which is the only kind DELETE takes.
    # posts_mode ships in SHADOW, where Post it goes to the shadow channel; every posts route
    # in the contract is the `on` shape, and shadow has its own tests in tests/api/tools.
    await web.store.set(guild_id, "posts_mode", "on", by=7)
    await posts.seed_posts(web, guild)
    welcome = await posts.get_post(db, guild_id, "welcome")
    await posts.set_post_fields(db, int(welcome["id"]), channel_id=wf.TEST_CHANNEL_ID)
    # The version 1 `Database.connect` backfills for a post that predates the table: it is the
    # `shipped` row the Versions entries read, written the same way the migration writes it.
    await posts.write_version(
        db,
        await posts.get_post(db, guild_id, "welcome"),
        None,
        via="boot",
        because=posts.BECAUSE_BACKFILL,
    )
    posted_id = await posts.create_post(
        db,
        guild_id,
        slug="opening-hours",
        title="When staff are around",
        body="\n".join(
            ["**Staff hours**", "> Somebody is usually around between 6pm and 11pm."]
        ),
        channel_id=wf.TEST_CHANNEL_ID,
        style=posts.EMBED,
        pin=False,
        by=7,
    )
    await posts.publish_post(
        web, guild, await posts.get_post_by_id(db, posted_id), guild.get_member(7)
    )
    await posts.set_post_fields(db, posted_id, body="Edited since it was posted.")
    # Two versions, so {post_version_n} is one the restore entry may take: restoring the
    # CURRENT version is refused in words, which is a tools test rather than a contract one.
    await posts.write_version(
        db,
        await posts.get_post_by_id(db, posted_id),
        None,
        via=wf.VIA_WEBSITE,
        because=posts.BECAUSE_SAVED,
    )
    await posts.create_post(
        db,
        guild_id,
        slug="scratch-post",
        title="A post staff wrote here",
        body="",
        by=7,
    )
    golive_guide = await guides.get_guide(db, guild_id, "golive-announce")
    first_step = (await guides.steps_of(db, golive_guide["id"]))[0]
    shot = await guides.save_media(
        web,
        guild_id,
        int(golive_guide["id"]),
        b"\x89PNG\r\n\x1a\n" + b"\x00" * 8 + (1280).to_bytes(4, "big")
        + (720).to_bytes(4, "big"),
        step_id=int(first_step["id"]),
        caption="the /golive panel",
        shot_release="v110",
        shot_by=7,
    )
    await db.conn.execute(
        "UPDATE guide_steps SET media_id = ? WHERE id = ?", (shot, int(first_step["id"]))
    )
    await db.conn.execute(
        "UPDATE guide_media SET stale = 1, stale_since = ? WHERE id = ?",
        (datetime.now(UTC).isoformat(), shot),
    )
    await db.conn.commit()
    # Wave 5: one finished self-test run with a check row and a card still waiting to be
    # deleted, so GET /api/selftest/{id} has a shape and the purge entry has something to do.
    selftest_run_id = await seed_selftest_run(db, guild_id, wf.TEST_CHANNEL_ID)
    # GET /api/chat/personality fills the trope pool the first time anybody reads it. The seed
    # takes that first read, so no contract entry is the one that writes on a GET.
    client.get("/api/chat/personality")
    grant_id = await grants.add_grant(
        db,
        guild_id,
        MEMBER_ID,
        wf.PLAIN_ROLE_ID,
        grants.STAFF,
        granted_by=7,
        until=grants.expires_at(7),
    )
    spotlight_id = await add_spotlight(
        db,
        guild_id,
        "gamesdonequick",
        added_by=7,
        expires_at=None,
        pin=True,
        display_name="GamesDoneQuick",
        note="the owner's marathon channel",
    )
    # A ping role of the channel's own (schema 50). Its Discord role is deliberately one the
    # fake guild does NOT have, so the DELETE entry cannot take a role another entry reads.
    await pings.set_fan_role(db, guild_id, None, 999_999, 7, spotlight_id=spotlight_id)
    # A staff ping window on it (schema 59), so the windows list has a row and the DELETE entry
    # has one it may take; ping_mode stays `always`, so no other entry's announcement changes.
    window_id = await add_ping_window_row(
        db,
        guild_id,
        spotlight_id,
        (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        (datetime.now(UTC) + timedelta(days=37)).isoformat(),
        note="AGDQ 2027",
        added_by=7,
    )
    # A second channel whose ping role IS a role this guild has, because the rename PATCH edits
    # the role itself. `rewind` builds a fresh guild per entry, so the new name never escapes.
    role_spotlight_id = await add_spotlight(
        db,
        guild_id,
        "esamarathon",
        added_by=7,
        expires_at=None,
        pin=False,
        display_name="ESA Marathon",
    )
    await pings.set_fan_role(
        db, guild_id, None, wf.ADMIN_ROLE_ID, 7, spotlight_id=role_spotlight_id
    )
    # The Members page's Opted out list draws a channel opted out of marathons in its own block.
    quiet_spotlight_id = await add_spotlight(
        db, guild_id, "optedoutfest", added_by=7, expires_at=None, pin=False
    )
    await db.conn.execute(
        "UPDATE spotlight_channels SET marathons = 0 WHERE id = ?", (quiet_spotlight_id,)
    )
    await db.conn.commit()
    # Marathon schedules (schema 60): the real cog on a canned tracker, one marathon on the GDQ
    # row, three runs, and a pairing that makes the second run ours.
    marathons = Marathons(web)
    marathons.client = ContractSchedule()
    web.cogs["Marathons"] = marathons
    await web.store.set(guild_id, "marathon_mode", "on", by=7)
    await web.store.set(guild_id, "marathon_channel_id", wf.TEST_CHANNEL_ID, by=7)
    made = await create_marathon(
        web,
        guild,
        None,
        name="AGDQ 2027",
        url="https://gamesdonequick.com/schedule/74",
        spotlight_id=spotlight_id,
        make_event=False,
    )
    marathon_id = int(made.value["id"])
    # The inbox (marathon-inbox §B2): the bare marathon is tracked without a thread, so the
    # board and a shoutout post in the marathon channel as before; the over one stays found.
    await web.store.set(guild_id, "marathon_track_makes_thread", False, by=7)
    await db.conn.execute(
        "UPDATE marathons SET tracked_at = ?, tracked_by = 7 WHERE id = ?",
        (datetime.now(UTC).isoformat(), marathon_id),
    )
    await db.conn.commit()
    marathon_pairing_id = await upsert_pairing(
        db, guild_id, marathon_id, "Contract Runner", MEMBER_ID, 7
    )
    # Opt-out: Interview Crew hosts Blaster Master and is paired (hosts are always found) — so
    # both opt-out moves reach a BaF person and answer 200 in words.
    await upsert_pairing(db, guild_id, marathon_id, "Interview Crew", HOST_MEMBER_ID, 7)
    marathon_baf_name_id, _ = await insert_baf_name(db, guild_id, "Generic Crew", 7)
    # Request #17: a menu that ends with this marathon and holds an earlier end, so the drawer's
    # Roles ending line has a row and Use the earlier end reaches a held menu.
    held_menu = await create_menu(db, guild_id, "btb-2027", "Back to Black 2027", None, "staff")
    await db.conn.execute(
        "UPDATE role_menus SET ends_source = 'marathon', ends_marathon_id = ?, "
        "ends_at = '2099-03-01T05:00:00+00:00', ends_held_at = '2099-02-21T05:00:00+00:00' "
        "WHERE id = ?",
        (marathon_id, held_menu),
    )
    await db.conn.commit()
    await marathons.rematch(guild, made.value)
    # The People card (marathon-people §B): Contract Runner is spotlit from the marathon, so
    # Stop spotlighting reaches a remembered row; Somebody is not, so Spotlight… reaches them.
    spotlit = await spotlight_runner(web, guild, None, made.value, "contractrunner")
    assert spotlit.ok, spotlit.message
    marathon_run_id = next(
        row["id"] for row in await runs_of(db, marathon_id) if row["game"] == "Super Metroid"
    )
    marathon_done_run_id = next(
        row["id"] for row in await runs_of(db, marathon_id) if row["game"] == "Celeste"
    )
    marathon_host_run_id = next(
        row["id"] for row in await runs_of(db, marathon_id) if row["game"] == "Blaster Master"
    )
    await db.conn.execute(
        "UPDATE marathon_runs SET state = 'done', done_at = ?, actual_started_at = ? WHERE id = ?",
        (datetime.now(UTC).isoformat(), datetime.now(UTC).isoformat(), marathon_done_run_id),
    )
    # Halo Fest is over with SGDQ 2027 suggested and still open, so Look again and Not this
    # one both reach it; its own runs are not needed by any entry.
    ended = datetime.now(UTC) - timedelta(days=20)
    cur = await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, starts_at, "
        "ends_at, suggested_next, added_at) VALUES (?, ?, ?, 'gdq', '73', ?, ?, ?, ?)",
        (
            guild_id,
            "Halo Fest",
            "https://gamesdonequick.com/schedule/73",
            (ended - timedelta(days=2)).isoformat(),
            ended.isoformat(),
            json.dumps(
                {
                    "event_id": "75",
                    "short": "SGDQ2027",
                    "name": "Summer Games Done Quick 2027",
                    "datetime": (datetime.now(UTC) + timedelta(days=90)).isoformat(),
                    "url": "https://tracker.gamesdonequick.com/tracker/event/75",
                    "found_at": ended.isoformat(),
                    "dismissed_at": None,
                    "added_marathon_id": None,
                }
            ),
            ended.isoformat(),
        ),
    )
    marathon_over_id = int(cur.lastrowid)
    cur = await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, event_mode, "
        "added_at) VALUES (?, 'GDQx 2026', 'https://gamesdonequick.com/schedule/72', 'gdq', "
        "'72', 'marathon', ?)",
        (guild_id, ended.isoformat()),
    )
    marathon_waiting_id = int(cur.lastrowid)
    # The tracker's two staff moves: GDQueer keeps Black Bloc's clock, one run not yet started.
    soon = datetime.now(UTC) + timedelta(hours=3)
    cur = await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, starts_at, "
        "ends_at, added_at) VALUES (?, 'GDQueer', 'https://gamesdonequick.com/hotfix/schedule', "
        "'gdq_hotfix', 'gdqueer/contract', ?, ?, ?)",
        (guild_id, soon.isoformat(), (soon + timedelta(hours=1)).isoformat(), ended.isoformat()),
    )
    marathon_clock_id = int(cur.lastrowid)
    cur = await db.conn.execute(
        "INSERT INTO marathon_runs(marathon_id, external_id, order_no, game, scheduled_at, "
        "ends_at, sheet_at, sheet_ends_at, run_seconds, first_seen_at, last_seen_at) "
        "VALUES (?, 'q1', 1, 'Spyro the Dragon', ?, ?, ?, ?, 3600, ?, ?)",
        (
            marathon_clock_id,
            soon.isoformat(),
            (soon + timedelta(hours=1)).isoformat(),
            soon.isoformat(),
            (soon + timedelta(hours=1)).isoformat(),
            ended.isoformat(),
            ended.isoformat(),
        ),
    )
    marathon_clock_run_id = int(cur.lastrowid)
    # marathon-inbox-when: GDQx 2026 has no inbox message yet, so Post it to the inbox now
    # reaches it; the inbox lives in a forum `rewind` adds, which takes its first message.
    await web.store.set(guild_id, "marathon_inbox_channel_id", INBOX_FORUM_ID, by=7)
    # The archive (marathon-archive §C): SGDQ 2026 moved by the sweep, one BaF run on it.
    cur = await db.conn.execute(
        "INSERT INTO marathons_archive(id, guild_id, name, schedule_url, source, source_ref, "
        "starts_at, ends_at, active, added_at, archived_at, archived_why) VALUES (900, ?, "
        "'SGDQ 2026', 'https://gamesdonequick.com/schedule/70', 'gdq', '70', ?, ?, 1, ?, ?, "
        "'ended')",
        (
            guild_id,
            (ended - timedelta(days=60)).isoformat(),
            (ended - timedelta(days=59)).isoformat(),
            ended.isoformat(),
            ended.isoformat(),
        ),
    )
    marathon_archived_id = 900
    await db.conn.execute(
        "INSERT INTO marathon_runs_archive(id, marathon_id, external_id, game, people, state, "
        "scheduled_at, first_seen_at, last_seen_at) VALUES (9000, 900, '9000', 'Mega Man X', ?, "
        "'done', ?, ?, ?)",
        (
            json.dumps(
                [
                    {
                        "name": "Contract Runner",
                        "login": "contractrunner",
                        "part": "runner",
                        "user_id": MEMBER_ID,
                    }
                ]
            ),
            (ended - timedelta(days=60)).isoformat(),
            ended.isoformat(),
            ended.isoformat(),
        ),
    )
    marathon_linked_run_id = next(
        row["id"] for row in await runs_of(db, marathon_id) if row["id"] != marathon_run_id
    )
    run_event_id = await create_event(
        db,
        guild_id,
        7,
        title="Contract Runner runs Kirby at AGDQ 2027",
        description="Any%",
        where=Where(WHERE_OTHER, None, "https://twitch.tv/gamesdonequick"),
        starts_at=datetime.now(UTC) + timedelta(days=3),
        finishes_at=datetime.now(UTC) + timedelta(days=3, hours=1),
    )
    await db.conn.execute(
        "UPDATE marathon_runs SET event_id = ? WHERE id = ?", (run_event_id, marathon_linked_run_id)
    )
    await db.conn.commit()
    # Marathon feeds (schema 63): GDQ in add mode on the GDQ row, remembering one removed event
    # so Forget ignored has something to forget; RPG Limit Break in suggest mode on its own row
    # with one event waiting. The ESA row has no feed (ESA opted out), so POST can start there.
    rpglb_spotlight_id = await add_spotlight(
        db, guild_id, "rpglimitbreak", added_by=7, expires_at=None, pin=False
    )
    feed_id = await insert_feed(
        db,
        guild_id,
        source="tracker",
        feed_ref="https://tracker.gamesdonequick.com/tracker",
        spotlight_id=spotlight_id,
        name="GDQ",
        action="add",
        added_by=7,
    )
    await db.conn.execute("UPDATE marathon_feeds SET ignored = '[\"70\"]' WHERE id = ?", (feed_id,))
    feed_suggest_id = await insert_feed(
        db,
        guild_id,
        source="tracker",
        feed_ref="https://tracker.rpglimitbreak.com",
        spotlight_id=rpglb_spotlight_id,
        name="RPG Limit Break",
        action="suggest",
        added_by=7,
    )
    await db.conn.execute(
        "UPDATE marathon_feeds SET suggested = ? WHERE id = ?",
        (
            json.dumps(
                [
                    {
                        "ref": "22",
                        "name": "RPG Limit Break 2027",
                        "starts_at": (datetime.now(UTC) + timedelta(days=200)).isoformat(),
                        "url": "https://tracker.rpglimitbreak.com/event/22",
                        "found_at": ended.isoformat(),
                        "dismissed_at": None,
                    }
                ]
            ),
            feed_suggest_id,
        ),
    )
    fpe_spotlight_id = await add_spotlight(
        db, guild_id, "fastpacedevents", added_by=7, expires_at=None, pin=False
    )
    feed_horaro_events_id = await insert_feed(
        db,
        guild_id,
        source="horaro_events",
        feed_ref="fastpacedevents",
        spotlight_id=fpe_spotlight_id,
        name="Fast Pace",
        action="add",
        added_by=7,
    )
    hotfix_spotlight_id = await add_spotlight(
        db, guild_id, "gdqhotfix", added_by=7, expires_at=None, pin=False
    )
    feed_hotfix_id = await insert_feed(
        db,
        guild_id,
        source="gdq_hotfix",
        feed_ref="https://gamesdonequick.com/hotfix/schedule",
        spotlight_id=hotfix_spotlight_id,
        name="GDQ Hotfix",
        action="add",
        added_by=7,
    )
    meeting_id, recording_meeting_id = await seed_meetings(db, guild_id, wf.TEST_CHANNEL_ID)
    await db.conn.execute(
        "INSERT OR IGNORE INTO channel_drafts(guild_id, channel_id, draft) VALUES (?, ?, ?)",
        (guild_id, wf.TEST_CHANNEL_ID, "Where Black Bloc is tried out."),
    )
    await db.conn.commit()
    arm_minutes(web)
    for channel_id, paused in ((wf.OTHER_CHANNEL_ID, False), (wf.TEST_CHANNEL_ID, True)):
        await sticky.write_words(db, guild_id, channel_id, "How to submit a run.", 7)
        await sticky.write_paused(db, guild_id, channel_id, paused, 7)
    board_id = await posts.create_post(
        db, guild_id, slug="leaderboard", title="Leaderboard", style="embed", pin=False
    )
    await post_blocks.attach(db, await posts.get_post_by_id(db, board_id), "leaderboard")
    await sticky.write_words(db, guild_id, wf.VOICE_CHANNEL_ID, "", 7, post_id=board_id)
    await questions_store.add_many(db, guild_id, ["Contract question?"], 7, datetime.now(UTC))
    await ninja_store.add(
        db, guild_id, MEMBER_ID, wf.OTHER_CHANNEL_ID, "🥷🏿", 1, None, 7, "x"
    )
    bluesky_uri = await seed_bluesky(db, guild_id)
    structure_old, structure_new = await seed_structure(db, guild_id)
    brackets = await seed_brackets(db, guild_id)
    points = await seed_points(db, guild_id)
    role_audit = await seed_role_audit(web, guild_id, wf)
    return await seed_pbs(web, guild_id, wf.TEST_CHANNEL_ID) | brackets | points | role_audit | {
        "sticky_channel_id": str(wf.OTHER_CHANNEL_ID),
        "sticky_paused_channel_id": str(wf.TEST_CHANNEL_ID),
        "board_channel_id": str(wf.VOICE_CHANNEL_ID),
        "structure_old_id": str(structure_old),
        "bluesky_uri": bluesky_uri,
        "structure_new_id": str(structure_new),
        "member_id": str(MEMBER_ID),
        "case_id": str(case_id),
        "voided_case_id": str(voided_case_id),
        "event_id": str(event_id),
        "ticket_id": str(ticket_id),
        "hit_id": str(hit_id),
        "test_channel_id": str(wf.TEST_CHANNEL_ID),
        "drafted_channel_id": str(wf.TEST_CHANNEL_ID),
        "reach_channel_id": str(wf.OTHER_CHANNEL_ID),
        "lobby_channel_id": str(wf.VOICE_CHANNEL_ID),
        "room_channel_id": str(wf.VOICE_CHANNEL_ID),
        "plain_role_id": str(wf.PLAIN_ROLE_ID),
        "request_id": str(request_id),
        "grant_id": str(grant_id),
        "poll_id": str(poll_id),
        "poll_request_id": str(poll_request_id),
        "poll_recurrence_id": str(recurrence_id),
        "chat_intent_id": str(chat_intent_id),
        "chat_line_id": str(chat_line_id),
        "chat_section_id": str(chat_section_id),
        "chat_review_id": str(review_ids[0]),
        "chat_review_change_id": str(review_ids[1]),
        "chat_review_dismiss_id": str(review_ids[2]),
        "chat_review_dismissed_id": str(review_ids[3]),
        "feature_request_id": str(feature_request_id),
        "member_request_id": str(member_request_id),
        "held_request_id": str(held_request_id),
        "review_request_id": str(review_request_id),
        "progress_request_id": str(progress_request_id),
        "raid_train_id": str(raid_train_id),
        "ping_member_id": str(PING_MEMBER_ID),
        "application_form_id": str(application_form_id),
        "empty_form_id": str(empty_form_id),
        "application_id": str(application_id),
        "listed_form_id": str(listed_form_id),
        "listed_application_id": str(listed_application_id),
        "selftest_run_id": str(selftest_run_id),
        "guide_slug": "golive-announce",
        "scratch_guide_slug": "house-rules",
        "post_slug": "welcome",
        "posted_post_slug": "opening-hours",
        "scratch_post_slug": "scratch-post",
        "post_version_n": "1",
        "spotlight_id": str(spotlight_id),
        "spotlight_role_id": str(role_spotlight_id),
        "window_spotlight_id": str(spotlight_id),
        "window_id": str(window_id),
        "meeting_id": str(meeting_id),
        "marathon_id": str(marathon_id),
        "held_menu": "btb-2027",
        "timed_role_id": str(TIMED_ROLE_ID),
        "waiting_member_id": str(MEMBER_ID),
        "spare_role_id": str(SPARE_ROLE_ID),
        "dated_menu": "volunteers",
        "free_marathon_id": str(marathon_over_id),
        "marathon_run_id": str(marathon_run_id),
        "marathon_pairing_id": str(marathon_pairing_id),
        "marathon_baf_name_id": str(marathon_baf_name_id),
        "marathon_over_id": str(marathon_over_id),
        "marathon_bare_id": str(marathon_id),
        "marathon_retimed_id": str(marathon_id),
        "marathon_clock_id": str(marathon_clock_id),
        "marathon_clock_run_id": str(marathon_clock_run_id),
        "tracker_marathon_id": str(marathon_id),
        "marathon_waiting_id": str(marathon_waiting_id),
        "marathon_unposted_id": str(marathon_waiting_id),
        "marathon_archived_id": str(marathon_archived_id),
        "marathon_done_run_id": str(marathon_done_run_id),
        "marathon_linked_run_id": str(marathon_linked_run_id),
        "marathon_person": "somebody_runs",
        "marathon_spotlit_person": "contractrunner",
        "marathon_host": str(HOST_MEMBER_ID),
        "marathon_host_run_id": str(marathon_host_run_id),
        "feed_id": str(feed_id),
        "feed_suggest_id": str(feed_suggest_id),
        "feed_horaro_events_id": str(feed_horaro_events_id),
        "feed_hotfix_id": str(feed_hotfix_id),
        "feed_event_ref": "22",
        "feedless_spotlight_id": str(role_spotlight_id),
        "recording_meeting_id": str(recording_meeting_id),
    }


class Seed:
    """The module's one seeded database and guild, plus what puts both back between entries."""

    def __init__(self, web, wf, ids: dict, rows: dict, sent: list, cogs: dict) -> None:
        self.web = web
        self.wf = wf
        self.ids = ids
        self.rows = rows
        self.sent = sent
        self.cogs = cogs

    async def rewind(self) -> None:
        # Three of the seed's marks are not rows: its members, the message the role menu was
        # posted as, and its cogs. Every other api fixture resets the shared bot, so the seed
        # puts all three back rather than assuming it ran last.
        guild = self.wf.Guild()
        self.wf.reset_bot(self.web, guild)
        seed_members(guild, self.wf)
        inbox_forum(guild, self.wf)
        for kwargs in self.sent:
            await guild.get_channel(self.wf.TEST_CHANNEL_ID).send(**kwargs)
        self.web.cogs.update(self.cogs)
        arm_pbs(self.web)
        await self.wf.put(self.web.db, self.rows)
        await self.web.store.load()
        arm_minutes(self.web)


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def contract_seed(module_client, module_web, wf):
    """Seeded once for the whole file: ~430 ms of writes, one schema build, one FastAPI app."""
    guild = wf.Guild()
    wf.reset_bot(module_web, guild)
    ids = await seed_world(module_client, module_web, guild, wf)
    sent = [dict(one.kwargs) for one in guild.get_channel(wf.TEST_CHANNEL_ID).messages]
    rows = await wf.take(module_web.db)
    return Seed(module_web, wf, ids, rows, sent, dict(module_web.cogs))


CONTRACT_DOC = "1MockPublicDocAbcdefghijklmnopqrstuvwxyz0123"


@pytest.fixture(autouse=True)
def google_answers_the_contract_doc(monkeypatch):
    """The import entry's one fetch, canned: the contract proves the shape, never the network."""

    async def hop(url, *, seconds, limit):
        assert url == doc_import.EXPORT_URL.format(id=CONTRACT_DOC), url
        page = b"<html><head><title>Contract doc</title></head><body><p>Hi</p></body></html>"
        return doc_import.Hop(200, None, "text/html; charset=utf-8", page)

    monkeypatch.setattr(doc_import, "aiohttp_hop", hop)


PB_MATCHED, PB_FREE, PB_OPTED_OUT, PB_BLOCKED = 5002, 5001, 5003, 5004


class ContractSpeedrun:
    """speedrun.com for the contract: one name it knows, and nobody has any runs."""

    def __init__(self) -> None:
        self.requests = 0

    async def users_by_name(self, name: str) -> list:
        from black_bloc.speedrun import Runner

        self.requests += 1
        return [Runner("e8e5v680", "zfg", "https://www.speedrun.com/users/zfg", "zfg1")]

    async def personal_bests(self, runner_id: str) -> list:
        self.requests += 1
        return []

    async def close(self) -> None:
        return None


def arm_pbs(web) -> None:
    """`reset_bot` empties the bot, so the feed that asks nobody goes back on after every rewind."""
    from black_bloc.pb_looks import Feed

    web._pb_feed = Feed(web, ContractSpeedrun())


async def seed_pbs(web, guild_id: int, rehearsal_id: int) -> dict:
    """One member in each state a staff move is legal from, and one post to send again."""
    from black_bloc import pb_store
    from black_bloc.speedrun import PersonalBest, Runner

    arm_pbs(web)
    for user_id, name in ((PB_MATCHED, "caseyfast"), (PB_OPTED_OUT, "quietkid")):
        runner = Runner(f"sr{user_id}", name, f"https://www.speedrun.com/users/{name}", name)
        await pb_store.write_match(
            web.db, guild_id, user_id, runner, source=pb_store.AUTO, twitch_login=name
        )
    await pb_store.write_state(
        web.db,
        guild_id,
        PB_OPTED_OUT,
        pb_store.OPTED_OUT,
        state_by=pb_store.MEMBER,
        keep_runner=True,
    )
    await pb_store.write_state(
        web.db, guild_id, PB_BLOCKED, pb_store.BLOCKED, state_by=pb_store.STAFF
    )
    claimed = await pb_store.claim_post(
        web.db,
        guild_id,
        PB_MATCHED,
        PersonalBest(
            run_id="yd4ol82m",
            slot="celeste|any||",
            game="Celeste",
            category="Any%",
            seconds=1643.218,
            place=212,
            weblink="https://www.speedrun.com/celeste/runs/yd4ol82m",
            status="verified",
            verified_at=None,
        ),
        "caseyfast",
    )
    await pb_store.settle_post(web.db, claimed, pb_store.REHEARSED, channel_id=1, message_id=2)
    await pb_store.record_ok(web.db, guild_id, found=1)
    await web.store.set(guild_id, "shadow_channel_id", rehearsal_id, by=7)
    return {
        "pb_post_id": str(claimed),
        "pb_matched_member_id": str(PB_MATCHED),
        "pb_free_member_id": str(PB_FREE),
        "pb_opted_out_member_id": str(PB_OPTED_OUT),
        "pb_blocked_member_id": str(PB_BLOCKED),
    }


async def seed_role_audit(web, guild_id: int, wf) -> dict:
    """A stored run with one listed person, one kept person, and one confirm Revert can reach."""
    db = web.db
    await web.store.set(guild_id, "role_audit_member_role_ids", [ROLE_AUDIT_VERIFIED_ID], by=7)
    await web.store.set(guild_id, "role_audit_skip_role_ids", [wf.STAFF_ROLE_ID], by=7)
    listed = ra.Person(
        MEMBER_ID,
        "ada",
        (
            ra.Verdict(wf.PLAIN_ROLE_ID, ra.REMOVABLE, how=ra.PLAIN),
            ra.Verdict(wf.ADMIN_ROLE_ID, ra.CANT, ra.ABOVE),
        ),
    )
    run_id = await role_audit_store.save_run(db, guild_id, [listed], ran_by=7)
    await role_audit_store.keep(db, guild_id, PING_MEMBER_ID, by=7, reason="side account")
    confirm_id = await role_audit_store.add_confirm(db, guild_id, run_id, by=7, via="website")
    await role_audit_store.claim_removal(
        db, confirm_id=confirm_id, run_id=run_id, guild_id=guild_id, user_id=MEMBER_ID,
        role_id=wf.PLAIN_ROLE_ID, how=ra.PLAIN, by=7,
    )
    await role_audit_store.set_counts(db, confirm_id, 1, 1)
    return {
        "role_audit_run_id": str(run_id),
        "role_audit_member_id": str(MEMBER_ID),
        "role_audit_kept_id": str(PING_MEMBER_ID),
        "role_audit_confirm_id": str(confirm_id),
    }


async def seed_brackets(db, guild_id: int) -> dict:
    """One tournament in every state a bracket route is legal from; the staff session (7) plays
    W1-1 of the running one against a guest whose side has reported, so confirm and dispute
    are a player's own moves."""
    from black_bloc import brackets_store as store_
    from black_bloc.brackets import play
    from black_bloc.brackets.model import Options

    async def made(state: str, fmt: str, people: list, **extra) -> tuple[int, list[int]]:
        tid = await store_.create(db, guild_id, {"name": f"Contract {state}", "format": fmt}, 7)
        ids = [
            await store_.add_entrant(db, tid, name, user_id=user, added_by=7)
            for user, name in people
        ]
        await store_.update(db, tid, {"state": state, **extra})
        return tid, ids

    draft, _ = await made("draft", "single", [])
    signups, (entrant, _, removed) = await made(
        "signups", "single", [(MEMBER_ID, "ada"), (None, "Remy"), (PING_MEMBER_ID, "namu")]
    )
    await store_.update_entrant(db, removed, {"dropped": 1, "dropped_why": store_.REMOVED})
    checkin, (checking,) = await made("check_in", "single", [(MEMBER_ID, "ada")])
    seeding, _ = await made(
        "seeding", "double", [(MEMBER_ID, "ada"), (PING_MEMBER_ID, "namu"), (None, "Remy")]
    )
    running, (_, playing, *_) = await made(
        "running",
        "single",
        [(7, "lead"), (MEMBER_ID, "ada"), (PING_MEMBER_ID, "namu"), (None, "Remy")],
    )
    row = await store_.tournament(db, guild_id, running)
    built = play.build(await order_of(db, running), store_.options_of(row))
    reported = play.report(built.bracket, "W1-1", "b", 0, 2, 7, None)
    await store_.save(db, running, reported.bracket, list(reported.bracket.matches), [])
    finished, pair = await made("running", "single", [(None, "P1"), (None, "P2")])
    built = play.build(pair, Options(format="single"))
    done = play.override(built.bracket, "W1-1", 7, None, score_a=3, score_b=1)
    await store_.save(db, finished, done.bracket, list(done.bracket.matches), [])
    complete, _ = await made("complete", "single", [(MEMBER_ID, "ada")])
    cancelled, _ = await made("cancelled", "single", [], state_before="signups")
    rehearsal, _ = await made("signups", "single", [(MEMBER_ID, "ada")], shadow=1)
    pooled = await pools_seeded(db, guild_id, "pools")
    final = await pools_seeded(db, guild_id, "running")
    lists = {"kind": "list", "decide_by": "votes", "vote_minutes": 1440, "best_of": 1}
    voting, pair = await made("running", "single", [(None, "Snickers"), (None, "Twix")], **lists)
    built = play.build(pair, Options(format="single", best_of=1, best_of_finals=1))
    await store_.save(db, voting, built.bracket, list(built.bracket.matches), [])
    await store_.sync_votes(db, await store_.tournament(db, guild_id, voting))
    from black_bloc import sports_names
    from black_bloc.sports import espn
    from tests.sports_fakes import payload

    teams = espn.parse_teams(payload("espn_teams_nba"), "nba")
    await sports_names.upsert(db, "team", "nba", "espn", teams)
    sports, (celtics,) = await made("seeding", "single", [(None, "Boston Celtics")], kind="sports")
    await store_.update_entrant(db, celtics, {"ext_source": "espn", "ext_id": "2", "short": "BOS"})
    live = await seed_sports_live(db, guild_id, made)
    return live | {
        "bracket_draft_id": str(draft),
        "bracket_signups_id": str(signups),
        "bracket_checkin_id": str(checkin),
        "bracket_seeding_id": str(seeding),
        "bracket_running_id": str(running),
        "bracket_finished_id": str(finished),
        "bracket_complete_id": str(complete),
        "bracket_cancelled_id": str(cancelled),
        "bracket_entrant_id": str(entrant),
        "bracket_removed_entrant_id": str(removed),
        "bracket_checkin_entrant_id": str(checking),
        "bracket_running_entrant_id": str(playing),
        "bracket_rehearsal_id": str(rehearsal),
        "bracket_forum_id": str(INBOX_FORUM_ID),
        "bracket_pooled_id": str(pooled),
        "bracket_final_id": str(final),
        "bracket_vote_id": str(voting),
        "bracket_sports_id": str(sports),
        "bracket_sports_entrant_id": str(celtics),
    }


async def seed_sports_live(db, guild_id: int, made) -> dict:
    """K3: a running NHL bracket fed by the recorded 2026 bracket, one with a held set, one
    to Import into and one run by hand to Build."""
    from black_bloc import brackets_store as store_
    from black_bloc.brackets import play, sports_shape

    nhl = {"kind": "sports", "league": "nhl", "season": "2025-26", "best_of": 1}
    teams = [(None, "Sabres"), (None, "Bruins"), (None, "Lightning"), (None, "Canadiens")]
    live, ids = await made("running", "single", teams, source="nhl", **nhl)
    for entrant, ext_id in zip(ids, ("7", "6", "14", "8"), strict=True):
        await store_.update_entrant(db, entrant, {"ext_source": "nhl", "ext_id": ext_id})
    planned = [
        sports_shape.Planned("A", 1, ids[0], ids[1], 7),
        sports_shape.Planned("B", 1, ids[2], ids[3], 7),
        sports_shape.Planned("I", 2, None, None, 7),
    ]
    shaped, sources = sports_shape.shaped(planned, {"A": ("I", "a"), "B": ("I", "b")})
    play.settle(shaped)
    await store_.save(db, live, shaped, list(shaped.matches), [])
    for key, source_key in sources.items():
        await store_.write_sports(db, live, key, {"source_key": source_key})
    held, pair = await made("running", "single", teams[:2], source="own", **nhl)
    built = play.build(pair, store_.options_of(await store_.tournament(db, guild_id, held)))
    await store_.save(db, held, built.bracket, list(built.bracket.matches), [])
    await store_.write_sports(db, held, "W1-1", {"held": 1, "decided_by": "staff"})
    into, _ = await made("seeding", "single", [], source="nhl", **nhl)
    by_hand, _ = await made("seeding", "single", teams[:2], source="own", **nhl)
    pool, picked = await made(
        "running", "single", teams, source="own", picks_on=1, picks_points="1,2", **nhl
    )
    built = play.build(picked, store_.options_of(await store_.tournament(db, guild_id, pool)))
    await store_.save(db, pool, built.bracket, list(built.bracket.matches), [])
    first = built.bracket.matches["W1-1"]
    await store_.write_sheet(db, pool, 7, {"W1-1": first.slot_a}, None)
    return {
        "bracket_picks_id": str(pool),
        "bracket_picks_member_id": "7",
        "bracket_sports_live_id": str(live),
        "bracket_sports_held_id": str(held),
        "bracket_sports_import_id": str(into),
        "bracket_sports_build_id": str(by_hand),
    }


async def seed_points(db, guild_id: int) -> dict:
    """One run in each state a route is legal from, two members on the board, one live bounty."""
    from black_bloc import points_store

    proof = {"proof_url": "https://youtu.be/contract", "category": "Any%"}
    pending = await points_store.add_run(
        db, guild_id, MEMBER_ID, {"game": "Celeste", "seconds": 1825.4, **proof}
    )
    approved = await points_store.add_run(
        db, guild_id, MEMBER_ID, {"game": "Hollow Knight", "seconds": 2400, **proof}
    )
    rejected = await points_store.add_run(
        db, guild_id, PING_MEMBER_ID, {"game": "Hades", "seconds": 610, **proof}
    )
    other = await points_store.add_run(
        db, guild_id, PING_MEMBER_ID, {"game": "Celeste", "seconds": 700, **proof}
    )
    decided = {"decided_by": 7, "decided_at": "2026-10-09T12:00:00+00:00"}
    await points_store.update_run(
        db, approved, {"state": "approved", "xp": 100, "speedpoints": 10, **decided}
    )
    await points_store.update_run(
        db, other, {"state": "approved", "xp": 25, "speedpoints": 20, **decided}
    )
    await points_store.update_run(
        db, rejected, {"state": "rejected", "reason": "no timer in shot", **decided}
    )
    at = datetime.now(UTC)
    bounty = await points_store.add_bounty(
        db,
        guild_id,
        {
            "name": "Game of the month",
            "games": ["Celeste"],
            "kind": "multiplier",
            "amount": 2.0,
            "starts_at": (at - timedelta(days=1)).isoformat(),
            "ends_at": (at + timedelta(days=20)).isoformat(),
        },
        7,
    )
    return {
        "points_pending_id": str(pending),
        "points_approved_id": str(approved),
        "points_rejected_id": str(rejected),
        "points_bounty_id": str(bounty),
    }


async def pools_seeded(db, guild_id: int, state: str) -> int:
    """Four guests in two pools, every pool set played; `running` has its final built, unplayed."""
    from black_bloc import brackets_store as store_
    from black_bloc.brackets import pools

    tid = await store_.create(
        db,
        guild_id,
        {
            "name": f"Contract pools {state}",
            "format": "single",
            "pools_format": "round_robin",
            "advance_per_pool": 1,
        },
        7,
    )
    for name in ("A1", "B1", "B2", "A2"):
        await store_.add_entrant(db, tid, name, user_id=None, added_by=7)
    row = await store_.tournament(db, guild_id, tid)
    whole = pools.build(
        await order_of(db, tid), store_.options_of(row), store_.plan_of(row)
    ).bracket
    for key in list(whole.matches):
        whole = pools.override(whole, key, 7, None, score_a=2, score_b=0).bracket
    if state == "running":
        whole = pools.advance(whole, None).bracket
    await store_.save(db, tid, whole, list(whole.matches), [])
    await store_.update(db, tid, {"state": state})
    return tid


async def order_of(db, tournament_id: int) -> list[int]:
    from black_bloc import brackets_store as store_

    return [one["id"] for one in await store_.entrants(db, tournament_id)]


async def seed_bluesky(db, guild_id: int) -> str:
    """One seen post, so the section's recent rows have a shape to check."""
    from black_bloc import bluesky, bluesky_store

    path = Path(__file__).resolve().parents[1] / "fixtures" / "bluesky" / "author_feed.json"
    [first, *_] = bluesky.items_of(json.loads(path.read_text(encoding="utf-8"))["feed"])
    await bluesky_store.record(db, guild_id, first, bluesky.SKIPPED_OLD, datetime.now(UTC))
    return first.uri


async def seed_structure(db, guild_id: int) -> tuple[int, int]:
    """Two snapshots that differ from each other and from the fake server as it stands."""
    from black_bloc import structure_store
    from black_bloc.structure import DAILY

    def body(*names: str) -> dict:
        roles = [{"id": str(60 + at), "name": name} for at, name in enumerate(names)]
        channels = [{"id": "80", "name": "general", "type": "text"}]
        return {
            "guild": {"id": str(guild_id), "name": "Contract"},
            "roles": roles,
            "channels": channels,
        }

    old = await structure_store.store(db, guild_id, body("Leads"), source=DAILY, keep=60)
    new = await structure_store.store(db, guild_id, body("Leads", "Mods"), source=DAILY, keep=60)
    return old.row["id"], new.row["id"]


@pytest.fixture
async def seeded(contract_seed):
    """Every entry starts on the seed exactly as written; only the building of it is shared."""
    await contract_seed.rewind()
    return contract_seed.ids


@pytest.fixture
async def fresh_seeded(fresh_client, fresh_web, guild, wf):
    """A database, app and seed of its own, for the entry that counts the `web.*` rows."""
    return await seed_world(fresh_client, fresh_web, guild, wf)


READ_ONLY = "GET"


async def snapshot(db) -> dict[str, str]:
    """One hash per table, so a read that writes is named with the tables it touched."""
    cur = await db.conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY name"
    )
    tables = [row["name"] for row in await cur.fetchall()]
    found: dict[str, str] = {}
    for table in tables:
        cur = await db.conn.execute(f"SELECT * FROM {table}")
        rows = sorted(repr(tuple(row)) for row in await cur.fetchall())
        found[table] = hashlib.sha256("\n".join(rows).encode()).hexdigest()
    return found


async def seed_review(db, guild_id: int, reply_id: int, kind: str, status: str) -> int:
    cur = await db.conn.execute(
        "INSERT INTO chat_review(guild_id, channel_id, user_id, asked, answered, tier, reason, "
        "reply_id, at, suggested_kind, suggested_intent, suggested_phrase, suggested_line, "
        "suggested_why, tagged_at, status) VALUES (?, 5, ?, 'when does the grill go on', "
        "'Ask a Lead!', 'important', 'ungrounded', ?, '2026-09-23T15:00:00+00:00', ?, "
        "'cookout_hours', 'when does the grill go on', 'The grill goes on at six.', "
        "'they meant the cookout hours', '2026-09-23T15:00:05+00:00', ?)",
        (guild_id, MEMBER_ID, reply_id, kind, status),
    )
    await db.conn.commit()
    return int(cur.lastrowid)


async def seed_selftest_run(db, guild_id: int, channel_id: int) -> int:
    """One finished run, one check row in the log, one card still waiting to be deleted."""
    at = datetime.now(UTC).isoformat()
    cur = await db.conn.execute(
        "INSERT INTO selftest_runs(guild_id, started_at, finished_at, ok, failed, posted, via, "
        "actor_id) VALUES (?, ?, ?, 1, 0, 1, 'website', 7)",
        (guild_id, at, at),
    )
    run_id = int(cur.lastrowid)
    await db.conn.execute(
        "INSERT INTO action_log(guild_id, at, kind, details) VALUES (?, ?, ?, ?)",
        (
            guild_id,
            at,
            "web.selftest.check",
            json.dumps(
                {
                    "run_id": run_id,
                    "name": "config.log_channel_id",
                    "feature": "core",
                    "ok": True,
                    "detail": "#blackbloc-logs (500); view_channel",
                    "via": "website",
                }
            ),
        ),
    )
    await db.conn.execute(
        "INSERT INTO selftest_messages(run_id, guild_id, channel_id, message_id, posted_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (run_id, guild_id, channel_id, 830042, at),
    )
    await db.conn.commit()
    return run_id


class ContractNotes:
    """The LLM door `/write` goes through, stood in for — no contract entry meets a model."""

    async def reply(self, *, system, messages):
        from black_bloc.llm import Reply, Usage

        return Reply(text="Summary.\nDecisions: none.", provider="anthropic", model="m",
                     usage=Usage())


def arm_minutes(web) -> None:
    """`reset_bot` rebuilds settings from scratch, so the two the minutes routes need go back
    on after every rewind rather than only at seeding."""
    web.settings = web.store.settings = web.settings.model_copy(
        update={"anthropic_api_key": "contract-key", "groq_api_key": "contract-key"}
    )
    web.minutes_notes_client = ContractNotes()


async def seed_meetings(db, guild_id: int, channel_id: int) -> tuple[int, int]:
    """One finished meeting with notes and a three-line transcript, and one still recording."""
    done = await minutes.start_row(db, guild_id, channel_id, 7)
    for at, speaker_id, speaker, text in (
        (1, 7, "Mod", "We should ship the prototype off by default."),
        (2, MEMBER_ID, "Casey", "I will write the guide for it."),
        (3, 7, "Mod", "Agreed. Nobody turns it on until we have tested it."),
    ):
        await minutes.add_line(
            db,
            int(done["id"]),
            speaker_id=speaker_id,
            speaker=speaker,
            started_at=(datetime.now(UTC) - timedelta(minutes=200 - at)).isoformat(),
            text=text,
        )
    await minutes.end_row(db, int(done["id"]), minutes.BY_HAND)
    await minutes.save_notes_row(db, int(done["id"]), "Summary.\nDecisions: none.", minutes.DONE)
    await minutes.save_posted(db, int(done["id"]), channel_id, 830042)
    recording = await minutes.start_row(db, guild_id, channel_id, 7)
    return (int(done["id"]), int(recording["id"]))


def fill(text: str, ids: dict) -> str:
    for name, value in ids.items():
        text = text.replace("{" + name + "}", value)
    return text


@pytest.mark.parametrize("spec", ROUTES, ids=IDS)
async def test_every_route_answers_with_the_keys_the_pages_read(
    module_client, module_web, seeded, spec, wf
):
    path = fill(spec["path"], seeded)
    body = spec.get("body")
    if isinstance(body, dict):
        body = json.loads(fill(json.dumps(body), seeded))
    for key, value in json.loads(fill(json.dumps(spec.get("settings") or {}), seeded)).items():
        wanted = int(value) if isinstance(value, str) and value.isdigit() else value
        await module_web.store.set(wf.GUILD_ID, key, wanted, by=7)
    where = f"{spec['method']} {path}"
    reading = spec["method"] == READ_ONLY
    before = await snapshot(module_web.db) if reading else {}
    response = module_client.request(spec["method"], path, json=body)
    assert response.status_code == 200, f"{where} answered {response.status_code}: {response.text}"
    check(where, response.json(), spec)
    if spec.get("then"):
        back = spec["then"]
        undone = module_client.request(back["method"], fill(back["path"], seeded), json={})
        assert undone.status_code == 200, f"{where}: putting the seed back answered {undone.text}"
    if reading:
        after = await snapshot(module_web.db)
        dirtied = sorted(name for name, digest in after.items() if before.get(name) != digest)
        assert not dirtied, (
            f"{where} is a read, but it changed {dirtied} — the seed the rest of the file "
            "shares is now dirty, so scope it back or make the route stop writing"
        )


UNDONE = [one for one in ROUTES if one.get("then")]


@pytest.mark.parametrize("spec", UNDONE, ids=lambda one: one["path"])
async def test_a_single_use_seed_is_put_back_so_its_route_answers_twice(
    module_client, seeded, spec
):
    path = fill(spec["path"], seeded)
    back = spec["then"]
    body = json.loads(fill(json.dumps(spec.get("body", {})), seeded))
    for _ in range(2):
        response = module_client.request(spec["method"], path, json=body)
        assert response.status_code == 200, response.text
        undone = module_client.request(back["method"], fill(back["path"], seeded), json={})
        assert undone.status_code == 200, undone.text


def test_the_contracts_settings_block_is_the_registry_and_not_a_second_copy():
    """One home. `site/mock/check.mjs` reads the same block, so a bound invented in the mock,
    or one added to the registry and not mirrored, fails one half or the other by name."""
    from black_bloc.settings_store import CORE_KEYS, KEY_MAX, KEY_MIN

    block = contract()["settings"]

    assert block["core_keys"] == sorted(CORE_KEYS)
    assert block["min"] == {key: KEY_MIN[key] for key in sorted(KEY_MIN)}
    assert block["max"] == {key: KEY_MAX[key] for key in sorted(KEY_MAX)}


GOLIVE_PAGE_NAMESPACES = ("golive", "pings", "youtube")


def golive_page_keys() -> list[str]:
    """The keys the Go-live page's settings drawers draw, which is what `help` is scoped to."""
    from black_bloc.settings_store import KEY_TYPES, namespace_of

    return sorted(key for key in KEY_TYPES if namespace_of(key) in GOLIVE_PAGE_NAMESPACES)


def test_the_contracts_help_block_is_the_registrys_own_words():
    """Owner, 2026-09-21: *"what each of the settings does isnt clear"*. The fix put plain
    sentences in KEY_HELP, which the Settings page, `/settings` and the Go-live page all read —
    and the mock kept a SECOND copy that had already drifted on ten of these keys. This block is
    the table both halves read, so one text cannot silently become two again."""
    from black_bloc.settings_store import KEY_HELP

    block = contract()["settings"]["help"]

    assert sorted(block) == golive_page_keys()
    assert block == {key: KEY_HELP[key] for key in golive_page_keys()}


def test_every_golive_page_help_line_says_what_the_setting_does():
    """A help line that is the key name back again, or four words long, is what the owner was
    looking at. Ten words is the floor, not the target."""
    from black_bloc.settings_store import KEY_HELP

    thin = {
        key: KEY_HELP.get(key, "")
        for key in golive_page_keys()
        if len(KEY_HELP.get(key, "").split()) < 10
    }
    assert thin == {}

    named = [key for key in golive_page_keys() if KEY_HELP[key].strip() == key.replace("_", " ")]
    assert named == []


def test_the_real_settings_index_bounds_exactly_what_the_contract_says(client, sign_in, web, wf):
    """The other half of the same guard, against the real router rather than the mock."""
    sign_in(client)
    block = contract()["settings"]
    rows = {
        row["key"]: row | {"namespace": namespace}
        for namespace, found in client.get("/api/settings").json().items()
        for row in found
    }

    core = sorted(key for key, row in rows.items() if row["namespace"] == "core")
    assert core == sorted([*block["core_keys"], "core_log_level"])
    assert {key: row["max"] for key, row in rows.items() if "max" in row} == block["max"]
    assert {key: row["min"] for key, row in rows.items() if "min" in row} == block["min"]


def test_the_real_settings_index_carries_the_help_the_contract_says(client, sign_in, web, wf):
    """The other half again: the route the dashboard actually reads, not just the dict."""
    sign_in(client)
    wanted = contract()["settings"]["help"]
    rows = {
        row["key"]: row
        for found in client.get("/api/settings").json().values()
        for row in found
    }

    assert {key: rows[key]["help"] for key in wanted} == wanted


def test_the_mock_groups_a_key_the_way_the_registry_does():
    """A key the mock files under a group of its own is a settings page that disagrees with
    the real one, and nothing else catches it — the front door was filed twice before this."""
    import re

    from black_bloc.settings_store import NAMESPACE_OVERRIDE

    mock = (CONTRACT.parent / "server.mjs").read_text(encoding="utf-8")
    block = mock.split("const NAMESPACE_OVERRIDE = {", 1)[1].split("};", 1)[0]
    theirs = dict(re.findall(r"(\w+):\s*'([a-z]+)'", block))

    assert theirs == NAMESPACE_OVERRIDE, sorted(
        set(theirs.items()) ^ set(NAMESPACE_OVERRIDE.items())
    )


def test_the_front_door_settings_sit_beside_modmails_own(web, wf):
    found = grouped(web.store, wf.GUILD_ID)
    modmail = {row["key"] for row in found["modmail"]}

    assert {"frontdoor_mode", "frontdoor_channel_id", "frontdoor_title"} <= modmail
    assert "frontdoor" not in found


def test_the_moderation_settings_all_live_in_the_automod_namespace(web, wf):
    """modlog and mod were one-key namespaces of their own; they are moderation keys."""
    found = grouped(web.store, wf.GUILD_ID)
    automod = {row["key"] for row in found["automod"]}

    assert {"modlog_channel_id", "mod_dm_on_action"} <= automod
    assert not {"modlog", "mod"} & set(found)


async def test_every_write_leaves_the_action_kind_the_audit_tab_filters_on(
    fresh_client, fresh_seeded, fresh_web, wf
):
    """The audit tab shows `web.` and nothing else, so every write route must spell it that way."""
    client, web, seeded = fresh_client, fresh_web, fresh_seeded
    client.put("/api/settings/birthday_show_age", json={"value": True})
    client.post("/api/mod/warn", json={"user_id": seeded["member_id"], "reason": "contract"})
    client.post("/api/modmail/snippets", json={"name": "second", "content": "hi"})
    client.put(
        "/api/rolemenus/contract",
        json={"ends_source": "date", "ends_at": "2099-01-01"},
    )
    client.delete(f"/api/roles/grants/{seeded['grant_id']}")

    kinds = [kind for kind in await wf.kinds_in(web.db) if kind.startswith("web")]

    assert kinds, "no write left a web.* line at all"
    known = set(contract()["action_kinds"])
    assert all(kind.startswith("web.") for kind in kinds), kinds
    assert set(kinds) <= known, f"unlisted kinds: {sorted(set(kinds) - known)}"
