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
from tests.cogs.content.test_marathon import NOW, URL, a_run, bot, cog, threading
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
            f"**{CREW}** ({CREW}) runs **Pre-show** — Any% · <t:1799085000:f> "
            "(<t:1799085000:R>) · on now · <https://twitch.tv/gdq>",
        ),
        (
            "sent",
            f"**{CREW}** ({CREW}) runs **Day 1 end** — Any% · <t:1799086200:f> "
            "(<t:1799086200:R>) · coming up · <https://twitch.tv/gdq>",
        ),
    ]
