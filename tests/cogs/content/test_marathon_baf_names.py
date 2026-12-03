# ruff: noqa: F401, F811
import json
from datetime import timedelta

import pytest

from black_bloc import marathon as mt
from black_bloc.cogs.content import marathon_baf_names as names
from black_bloc.cogs.content.marathon import (
    baf_names_of,
    create_marathon,
    pair_runner,
    upsert_pairing,
)
from tests.cogs.content.test_marathon import NOW, SKY, URL, a_run, bot, cog, threading
from tests.cogs.content.test_marathon_public import ready
from tests.cogs.content.test_marathon_runner_posts import (
    EVENTS,
    events_room,
    follow,
    fresh,
    run_of,
    the_thread,
    tracked,
)
from tests.cogs.content.test_spotlight import GUILD, FakeActor, FakeChannel, FakeMessage, kinds

CREW = "Back to Black Crew"
MEMBER = 9100
CREW_RUNS = [
    a_run(3, -10, game="Pre-show", people=((CREW, "gdq", "runner"),)),
    a_run(4, 10, game="Day 1 end", people=((CREW, "gdq", "runner"),)),
]


async def people_of(bot, marathon, game):
    return mt.people_of(await run_of(bot, marathon, game))


async def rows_of(bot, kind):
    cur = await bot.db.conn.execute(
        "SELECT actor_id, target_id, details FROM action_log WHERE kind = ? ORDER BY id", (kind,)
    )
    return [
        (row["actor_id"], row["target_id"], json.loads(row["details"]))
        for row in await cur.fetchall()
    ]


async def test_marking_counts_the_name_on_every_active_schedule_and_unmarking_takes_it_back(
    bot, cog
):
    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)
    made = await create_marathon(bot, bot.guild, FakeActor(), name="BtB", url=URL + "?again")
    assert made.ok, made.message
    other = await fresh(bot, made.value)
    await follow(bot, cog, other)
    assert (await people_of(bot, other, "Pre-show"))[0]["user_id"] is None

    done = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, f"  {CREW} ")

    assert done.ok and done.message == mt.BAF_NAME_MARKED.format(runner=CREW)
    for one in (marathon, other):
        found = await people_of(bot, one, "Pre-show")
        assert found[0]["user_id"] == -done.value and found[0][mt.BAF_NAME] is True
    (logged,) = await rows_of(bot, "marathon.baf_name_marked")
    assert logged[0] == FakeActor().id and logged[1] is None
    assert logged[2] | {} == {
        "marathon_id": marathon["id"],
        "baf_name_id": done.value,
        "runner": CREW,
        "everywhere": True,
        "via": "discord",
    }

    again = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW.lower())
    assert again.ok and again.message == mt.BAF_NAME_ALREADY.format(runner=CREW.lower())
    assert len(await rows_of(bot, "marathon.baf_name_marked")) == 1

    gone = await names.unmark_by_id(bot, bot.guild, FakeActor(), other, done.value, via="website")
    assert gone.ok and gone.message == mt.BAF_NAME_UNMARKED.format(runner=CREW.lower())
    assert await baf_names_of(bot.db, GUILD) == []
    for one in (marathon, other):
        assert (await people_of(bot, one, "Pre-show"))[0]["user_id"] is None
    assert [row[2]["via"] for row in await rows_of(bot, "web.marathon.baf_name_unmarked")] == [
        "website"
    ]
    twice = await names.unmark_by_id(bot, bot.guild, FakeActor(), other, done.value)
    assert not twice.ok and twice.status == 404 and twice.message == mt.NO_SUCH_BAF_NAME


async def test_a_blank_name_or_a_name_a_pairing_decides_is_refused_in_words(bot, cog):
    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)
    blank = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, "   ")
    assert not blank.ok and blank.status == 422 and blank.message == mt.NO_BAF_NAME
    await upsert_pairing(bot.db, GUILD, None, CREW, MEMBER, None)
    paired = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    assert not paired.ok and paired.status == 409
    assert paired.message == mt.BAF_NAME_PAIRED.format(runner=CREW, member=f"<@{MEMBER}>")
    assert await baf_names_of(bot.db, GUILD) == []
    assert "marathon.baf_name_marked" not in await kinds(bot.db)


async def press_mark(bot, marathon, name):
    """The People slot's Count as BaF, no member, as its button hands it over."""
    from black_bloc.cogs.content import marathon_people as mpc

    doing = mpc.doing_for(mpc.BAF_NAME, name, None, None)
    return await doing(bot, bot.guild, FakeActor(), marathon)


async def sky_unmatched_here_linked_there(bot, cog):
    from black_bloc.cogs.content.marathon_announce import set_opt_out

    cog.client.runs_given = [a_run(3, 30, game="Pre-show", people=(("Sky", None, "runner"),))]
    here = await ready(bot, cog)
    cog.client.runs_given = [
        a_run(8, 90, game="Super Metroid", people=(("Sky", "skyruns", "runner"),))
    ]
    made = await create_marathon(bot, bot.guild, FakeActor(), name="Other", url=URL + "?other")
    assert made.ok, made.message
    await follow(bot, cog, made.value)
    there = await fresh(bot, made.value)
    out = await set_opt_out(bot, bot.guild, FakeActor(), there, [SKY], True)
    assert out.ok, out.message
    assert (await people_of(bot, here, "Pre-show"))[0]["user_id"] is None
    assert (await people_of(bot, there, "Super Metroid"))[0]["user_id"] == SKY
    return here, await fresh(bot, there)


async def test_marking_a_name_never_displaces_a_member_another_marathon_matches_by_link(
    bot, cog, monkeypatch
):
    here, there = await sky_unmatched_here_linked_there(bot, cog)
    said: list[str] = []
    sent = FakeChannel.send

    async def send(self, content=None, **kwargs):
        said.append(str(content or ""))
        return await sent(self, content, **kwargs)

    monkeypatch.setattr(FakeChannel, "send", send)

    done = await press_mark(bot, here, "Sky")

    assert done.ok, done.message
    assert mt.is_generic((await people_of(bot, here, "Pre-show"))[0])
    kept = (await people_of(bot, there, "Super Metroid"))[0]
    assert kept["user_id"] == SKY and not mt.is_generic(kept)
    assert not [one for one in said if "Super Metroid" in one]


async def test_a_name_that_matches_a_member_here_is_refused_in_words_and_marks_nothing(bot, cog):
    _here, there = await sky_unmatched_here_linked_there(bot, cog)

    done = await press_mark(bot, there, "Sky")

    assert not done.ok and done.status == 409 and done.code == names.MATCHED_CODE
    assert done.message == mt.BAF_NAME_MATCHED.format(runner="Sky", member=f"<@{SKY}>")
    assert await baf_names_of(bot.db, GUILD) == []
    assert "marathon.baf_name_marked" not in await kinds(bot.db)


async def test_unmarking_by_name_finds_the_folded_name(bot, cog):
    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)
    await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    done = await names.unmark_by_name(bot, bot.guild, FakeActor(), marathon, "back  to black crew")
    assert done.ok and await baf_names_of(bot.db, GUILD) == []
    missing = await names.unmark_by_name(bot, bot.guild, FakeActor(), marathon, CREW)
    assert not missing.ok and missing.code == names.NO_SUCH_CODE


@pytest.mark.parametrize("how", ["pair_everywhere", "mark"])
async def test_first_marking_posts_what_an_everywhere_pairing_posts_less_the_mention(
    bot, cog, monkeypatch, how
):
    said: list[tuple[int, str]] = []
    sent, edited = FakeChannel.send, FakeMessage.edit

    async def send(self, content=None, **kwargs):
        said.append(("sent", str(content or "")))
        return await sent(self, content, **kwargs)

    async def edit(self, content=None, **kwargs):
        said.append(("edited", str(content or "")))
        return await edited(self, content, **kwargs)

    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)
    monkeypatch.setattr(FakeChannel, "send", send)
    monkeypatch.setattr(FakeMessage, "edit", edit)
    if how == "mark":
        done = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    else:
        done = await pair_runner(
            bot, bot.guild, FakeActor(), marathon, CREW, MEMBER, everywhere=True
        )
    assert done.ok, done.message

    shown = "BaF" if how == "mark" else CREW
    written = [(what, text.replace(f"<@{MEMBER}>", CREW)) for what, text in said]
    assert not [text for _, text in said if "<@-" in text]
    if how == "mark":
        assert not [text for _, text in said if f"<@{MEMBER}>" in text]
    assert written == [
        (
            "sent",
            "**SS4C** — BaF on the schedule (2), <t:1799085000:f> to <t:1799089800:f>. " + URL,
        ),
        (
            "sent",
            f"**{CREW}** ({shown}) runs **Pre-show** — Any% · <t:1799085000:f> "
            "(<t:1799085000:R>) · on now · <https://twitch.tv/gdq>",
        ),
        (
            "sent",
            f"**{CREW}** ({shown}) runs **Day 1 end** — Any% · <t:1799086200:f> "
            "(<t:1799086200:R>) · coming up · <https://twitch.tv/gdq>",
        ),
    ]


async def test_a_baf_name_hosting_with_events_and_host_posts_on_writes_no_stand_in_anywhere(
    bot, cog, monkeypatch
):
    said: list[str] = []
    asked: list[int] = []
    sent, edited = FakeChannel.send, FakeMessage.edit

    async def send(self, content=None, **kwargs):
        said.append(str(content or "") + str(getattr(kwargs.get("embed"), "description", "")))
        return await sent(self, content, **kwargs)

    async def edit(self, content=None, **kwargs):
        said.append(str(content or "") + str(getattr(kwargs.get("embed"), "description", "")))
        return await edited(self, content, **kwargs)

    monkeypatch.setattr(FakeChannel, "send", send)
    monkeypatch.setattr(FakeMessage, "edit", edit)
    monkeypatch.setattr(bot.guild, "get_member", lambda user_id: asked.append(int(user_id)))
    for key, value in (
        ("marathon_match_hosts", True),
        ("marathon_hosts_count_as_ours", True),
        ("marathon_host_announcements_default", True),
        ("marathon_couch_announcements", True),
        ("marathon_event_mode_default", "both"),
        ("marathon_thread_reminders", True),
        ("marathon_reminder_minutes", "60, 15"),
    ):
        await bot.store.set(GUILD, key, value)
    cog.client.runs_given = [
        a_run(3, 20, game="Pre-show", people=(("Nobody", None, "runner"), (CREW, None, "host"))),
        a_run(4, 80, game="Day 1 end", people=((CREW, None, "host"), (CREW, None, "commentator"))),
    ]
    marathon = await ready(bot, cog)

    done = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    assert done.ok, done.message
    for minutes in (0, 6, 21, 66, 81, 300):
        cog.clock = lambda minutes=minutes: NOW + timedelta(minutes=minutes)
        await follow(bot, cog, marathon)

    assert any(CREW in one for one in said)
    assert not [one for one in said if "<@-" in one]
    assert [one for one in asked if one < 0] == []
    cur = await bot.db.conn.execute("SELECT kind FROM action_log WHERE target_id < 0")
    assert [row["kind"] for row in await cur.fetchall()] == []
    cur = await bot.db.conn.execute("SELECT title, description FROM events")
    events = [tuple(row) for row in await cur.fetchall()]
    assert events and not [one for one in events if "<@-" in str(one)]
    assert any(CREW in str(one) for one in events)


async def test_marking_reaches_the_active_marathons_still_ahead_and_leaves_one_that_is_over(
    bot, cog, monkeypatch
):
    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)
    cog.client.runs_given = [a_run(9, -600, game="Old show", people=((CREW, "gdq", "runner"),))]
    over = await create_marathon(bot, bot.guild, FakeActor(), name="Over", url=URL + "?over")
    assert over.ok, over.message
    await follow(bot, cog, over.value)
    cog.client.runs_given = [a_run(8, 600, game="Found show", people=((CREW, "gdq", "runner"),))]
    found = await create_marathon(bot, bot.guild, FakeActor(), name="Found", url=URL + "?found")
    assert found.ok, found.message
    await follow(bot, cog, found.value)
    said: list[str] = []
    sent = FakeChannel.send

    async def send(self, content=None, **kwargs):
        said.append(str(content or ""))
        return await sent(self, content, **kwargs)

    monkeypatch.setattr(FakeChannel, "send", send)

    done = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)

    assert done.ok, done.message
    assert (await people_of(bot, over.value, "Old show"))[0]["user_id"] is None
    assert mt.is_generic((await people_of(bot, found.value, "Found show"))[0])
    assert len(said) == 3 and not [one for one in said if "Found show" in one]
    cog.clock = lambda: NOW + timedelta(minutes=5)
    await follow(bot, cog, found.value)
    assert said[3:] == []


async def test_the_preview_counts_what_marking_would_reach_and_writes_and_posts_nothing(
    bot, cog, monkeypatch
):
    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)
    cog.client.runs_given = [a_run(9, -600, game="Old show", people=((CREW, "gdq", "runner"),))]
    over = await create_marathon(bot, bot.guild, FakeActor(), name="Over", url=URL + "?over")
    await follow(bot, cog, over.value)
    cog.client.runs_given = [a_run(8, 600, game="Found show", people=((CREW, "gdq", "runner"),))]
    found = await create_marathon(bot, bot.guild, FakeActor(), name="Found", url=URL + "?found")
    await follow(bot, cog, found.value)
    said: list[str] = []
    sent = FakeChannel.send

    async def send(self, content=None, **kwargs):
        said.append(str(content or ""))
        return await sent(self, content, **kwargs)

    monkeypatch.setattr(FakeChannel, "send", send)
    before = await kinds(bot.db)

    shown = await names.preview_baf_name(bot, bot.guild, marathon, CREW)

    assert shown.ok and shown.value == {"runner_name": CREW, "runs": 3, "marathons": 2}
    assert "Runs ahead: 3 · Marathons: 2" in shown.message
    assert said == [] and await kinds(bot.db) == before and await baf_names_of(bot.db, GUILD) == []
    assert (await people_of(bot, marathon, "Pre-show"))[0]["user_id"] is None
    odd = await names.preview_baf_name(bot, bot.guild, marathon, 5)
    assert not odd.ok and odd.status == 422 and odd.message == mt.NO_BAF_NAME
    done = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    again = await names.preview_baf_name(bot, bot.guild, marathon, CREW)
    assert done.ok and again.ok and again.value is None
    assert again.message == mt.BAF_NAME_ALREADY.format(runner=CREW)


async def test_a_double_press_writes_one_row_and_one_log_row(bot, cog, monkeypatch):
    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)

    async def unseen(db, guild_id, name):
        return None

    monkeypatch.setattr(names, "named_row", unseen)
    first = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    second = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)

    assert first.ok and first.value and second.ok
    assert second.message == mt.BAF_NAME_ALREADY.format(runner=CREW)
    assert len(await baf_names_of(bot.db, GUILD)) == 1
    assert len(await rows_of(bot, "marathon.baf_name_marked")) == 1


async def test_unmarking_keeps_the_row_and_marking_again_brings_back_the_same_stand_in_id(bot, cog):
    cog.client.runs_given = list(CREW_RUNS)
    marathon = await ready(bot, cog)
    done = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    gone = await names.unmark_by_id(bot, bot.guild, FakeActor(), marathon, done.value)
    assert gone.ok and await baf_names_of(bot.db, GUILD) == []
    assert (await people_of(bot, marathon, "Pre-show"))[0]["user_id"] is None

    back = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)

    assert back.ok and back.value == done.value
    assert (await people_of(bot, marathon, "Pre-show"))[0]["user_id"] == -done.value
    assert len(await rows_of(bot, "marathon.baf_name_marked")) == 2


async def test_a_baf_name_hosts_event_rows_name_only_real_members_made_and_called_off(
    bot, cog, monkeypatch
):
    monkeypatch.setattr(bot.guild, "get_member", lambda user_id: None)
    for key, value in (
        ("marathon_match_hosts", True),
        ("marathon_hosts_count_as_ours", True),
        ("marathon_event_mode_default", "both"),
    ):
        await bot.store.set(GUILD, key, value)
    cog.client.runs_given = [
        a_run(3, 120, game="Pre-show", people=(("Nobody", None, "runner"), (CREW, None, "host"))),
    ]
    marathon = await ready(bot, cog)
    done = await names.mark_baf_name(bot, bot.guild, FakeActor(), marathon, CREW)
    assert done.ok, done.message
    await follow(bot, cog, marathon)
    gone = await names.unmark_by_id(bot, bot.guild, FakeActor(), marathon, done.value)
    assert gone.ok, gone.message

    cur = await bot.db.conn.execute(
        "SELECT kind, target_id, details FROM action_log WHERE kind LIKE 'marathon.host_event%'"
    )
    rows = [
        (row["kind"], row["target_id"], json.loads(row["details"])) for row in await cur.fetchall()
    ]
    assert {kind for kind, _, _ in rows} >= {
        "marathon.host_event_made",
        "marathon.host_event_cancelled",
    }
    for _kind, target, details in rows:
        assert target is None
        assert details["members"] == []
