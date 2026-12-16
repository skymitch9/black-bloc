# ruff: noqa: F401, F811
import json
import re
from datetime import timedelta
from types import SimpleNamespace

import discord
import pytest

from black_bloc import marathon as mt
from black_bloc import marathon_announce as ma
from black_bloc import marathon_hosts as mh
from black_bloc.cogs.content import marathon as cogmod
from black_bloc.cogs.content import marathon_announce as announce
from black_bloc.cogs.content import marathon_hosts as hosts
from black_bloc.cogs.content import marathon_public as public
from black_bloc.cogs.content.marathon import pair_runner
from tests.cogs.content.test_marathon import NOW, SKY, Member, a_run, bot, cog
from tests.cogs.content.test_marathon_host_highlights import (
    ANARCHY,
    HIDDEN_HEROES,
    game_of,
    heads_ups,
    highlights,
    no_pings,
    posts,
    run_named,
    show,
    tick_at,
    walk,
)
from tests.cogs.content.test_marathon_hosts import SHOW_ROOM
from tests.cogs.content.test_marathon_public import current_view
from tests.cogs.content.test_marathon_runner_posts import fresh
from tests.cogs.content.test_spotlight import (
    GUILD,
    FakeActor,
    FakeInteraction,
    details_of,
    kinds,
)


async def test_the_people_a_marathon_can_announce_are_its_baf_runners_and_hosts(bot, cog):
    marathon = await show(bot, cog, HIDDEN_HEROES)
    assert await announce.baf_people(bot, bot.guild, marathon) == {ANARCHY: "anarchy"}


async def test_the_writer_refuses_in_words_and_writes_once(bot, cog):
    marathon = await show(bot, cog, HIDDEN_HEROES)
    bad = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [ANARCHY], "maybe")
    assert not bad.ok and bad.status == 422 and bad.code == ma.BAD_OPT_CODE
    stranger = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [SKY], True)
    assert not stranger.ok and stranger.status == 404 and "Hidden Heroes" in stranger.message

    for _ in range(2):
        said = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [ANARCHY], "out")
        assert said.ok and "**anarchy** is opted out of **Hidden Heroes**" in said.message
    assert ma.opted_out(await fresh(bot, marathon)) == {ANARCHY}
    assert (await kinds(bot.db)).count("marathon.announce_opted_out") == 1

    said = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [ANARCHY], "in")
    assert said.ok and ma.opted_out(await fresh(bot, marathon)) == set()
    assert "marathon.announce_opted_in" in await kinds(bot.db)


async def test_the_switch_follows_the_default_key(bot, cog):
    marathon = await show(bot, cog, HIDDEN_HEROES)
    assert announce.announces(bot, GUILD, marathon)
    await bot.store.set(GUILD, "marathon_announcements_default", False)
    assert not announce.announces(bot, GUILD, marathon)


# --- announce overrides: hosts off by default, a run's own answer, the no-@ choice --------------

HOST = ("anarchy", "anarchyasf", "host")
SKY_RUNS = ("Sky", "skyruns", "runner")
MO = 8202
FOUR = [
    a_run(1, 60, game="Alpha", people=(SKY_RUNS, HOST), length=85),
    a_run(2, 145, game="Beta", people=(SKY_RUNS, HOST), length=35),
    a_run(3, 180, game="Gamma", people=(("sorbet", "ts", "runner"), HOST), length=50),
    a_run(4, 230, game="Delta", people=(("sy", "sy", "runner"), HOST), length=30),
]
PAIR = [a_run(1, 60, game="Alpha", people=(SKY_RUNS, ("Mo", "moruns", "runner")), length=85)]
FANCY = "Sky_*Aiva*"
ESCAPED = "Sky\\_\\*Aiva\\*"
WRITTEN = "Sky"
WITH_MENTION = "{mention} {part} **{game}** on **{marathon}** · {state} · {url}"
DONE_WITH_MENTION = "{mention} {part} **{game}** {day} on **{marathon}** · {url}"


async def answer(bot, marathon, game, user_id, to, actor=None):
    row = await run_named(bot, marathon, game)
    return await announce.set_run_answer(
        bot, bot.guild, actor or FakeActor(), await fresh(bot, marathon), row["id"], user_id, to
    )


async def mention(bot, marathon, user_id, to):
    return await announce.set_mention(
        bot, bot.guild, FakeActor(), await fresh(bot, marathon), user_id, to
    )


def said_of(bot, start):
    return [one for one in posts(bot) if one.content.startswith(start)]


def runner_heads_ups(bot, game, member=SKY):
    return said_of(bot, f"<@{member}> runs **{game}**")


def runner_highlights(bot, game):
    return said_of(bot, f"**Sky** runs **{game}**") + said_of(bot, f"**Sky** ran **{game}**")


def fancy_names(bot):
    bot.guild.get_member = lambda user_id: SimpleNamespace(id=user_id, display_name=FANCY)


async def skipped_because(bot):
    cur = await bot.db.conn.execute(
        "SELECT details FROM action_log WHERE kind = 'marathon.host_reminder_skipped' ORDER BY id"
    )
    return [json.loads(row["details"])["because"] for row in await cur.fetchall()]


async def test_a_host_following_the_defaults_gets_no_public_post_and_the_runner_still_does(
    bot, cog
):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    assert not announce.policy_of(bot, GUILD, marathon).hosts_on

    await walk(bot, cog, marathon, [45, 61])

    assert heads_ups(bot) == [] and highlights(bot) == []
    assert len(runner_heads_ups(bot, "Alpha")) == 1 and len(runner_highlights(bot, "Alpha")) == 1
    assert "host_announcements_off" in await skipped_because(bot)
    assert "marathon.host_reminded" not in await kinds(bot.db)
    assert await announce.baf_people(bot, bot.guild, marathon) == {SKY: "Sky", ANARCHY: "anarchy"}


async def test_host_announcements_on_for_the_marathon_brings_the_hosts_posts_back(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)

    said = await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, True)
    await walk(bot, cog, marathon, [45, 61])

    assert said.ok and "announces its BaF hosts publicly now" in said.message
    assert [game_of(one) for one in heads_ups(bot)] == ["Alpha"]
    assert [game_of(one) for one in highlights(bot)] == ["Alpha"]
    assert len(runner_heads_ups(bot, "Alpha")) == 1
    logged = await details_of(bot.db, "marathon.host_announcements_set")
    assert (logged["from"], logged["to"], logged["on"], logged["via"]) == (
        None,
        True,
        True,
        "discord",
    )
    back = await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, None)
    assert back.ok and (await fresh(bot, marathon))["host_announcements"] is None
    bad = await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, "eh")
    assert not bad.ok and "Host announcements" in bad.message


async def test_both_switches_off_is_everyone_off_by_default(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.ANNOUNCE, False)

    await walk(bot, cog, marathon, [45, 61])

    assert heads_ups(bot) == [] and highlights(bot) == []
    assert runner_heads_ups(bot, "Alpha") == [] and runner_highlights(bot, "Alpha") == []
    assert "host_announcements_off" in await skipped_because(bot)


async def test_a_runs_own_yes_beats_both_switches_off(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    assert (await answer(bot, marathon, "Alpha", ANARCHY, "in")).ok
    assert (await answer(bot, marathon, "Alpha", SKY, "in")).ok
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.ANNOUNCE, False)

    await walk(bot, cog, marathon, [45, 61])

    assert [game_of(one) for one in heads_ups(bot)] == ["Alpha"] and len(highlights(bot)) == 1
    assert len(runner_heads_ups(bot, "Alpha")) == 1 and len(runner_highlights(bot, "Alpha")) == 1


async def test_runner_announcements_off_still_announces_hosts(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=True)
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.ANNOUNCE, False)

    await walk(bot, cog, marathon, [45, 61])

    assert [game_of(one) for one in heads_ups(bot)] == ["Alpha"] and len(highlights(bot)) == 1
    assert runner_heads_ups(bot, "Alpha") == [] and runner_highlights(bot, "Alpha") == []


async def test_a_host_announced_for_one_run_of_a_four_run_block_gets_the_block_once(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)

    said = await answer(bot, marathon, "Gamma", ANARCHY, "in")
    await walk(bot, cog, marathon, [45, 61, 130, 146, 165, 181, 215, 231])

    assert said.ok and "**anarchy** is announced for **Gamma**" in said.message
    assert [game_of(one) for one in heads_ups(bot)] == ["Alpha"]
    assert len(highlights(bot)) == 1
    logged = await details_of(bot.db, "marathon.announce_run_set")
    assert (logged["member"], logged["from"], logged["to"], logged["via"]) == (
        ANARCHY,
        "default",
        "in",
        "discord",
    )


async def test_a_host_left_out_of_every_run_of_their_block_is_silent(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True)
    for game in ("Alpha", "Beta", "Gamma", "Delta"):
        assert (await answer(bot, marathon, game, ANARCHY, "out")).ok

    await walk(bot, cog, marathon, [45, 61])

    assert heads_ups(bot) == [] and highlights(bot) == []
    assert "opted_out" in await skipped_because(bot)
    assert (await answer(bot, marathon, "Delta", ANARCHY, "default")).ok
    await walk(bot, cog, marathon, [146])
    assert [game_of(one) for one in highlights(bot)] == ["Alpha"] and heads_ups(bot) == []


async def test_a_runner_left_out_of_one_run_keeps_their_other_runs(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)

    said = await answer(bot, marathon, "Alpha", SKY, "out")
    await walk(bot, cog, marathon, [45, 61, 130, 146])

    assert said.ok and "Their other runs are unchanged" in said.message
    assert runner_heads_ups(bot, "Alpha") == [] and runner_highlights(bot, "Alpha") == []
    assert len(runner_heads_ups(bot, "Beta")) == 2 and len(runner_highlights(bot, "Beta")) == 1
    assert ma.run_answers(await run_named(bot, marathon, "Beta")) == {}
    assert ma.opted_out(await fresh(bot, marathon)) == set()


async def test_two_people_on_one_run_each_follow_their_own_answer(bot, cog):
    marathon = await show(bot, cog, PAIR, auto=True, hosts=False)
    paired = await pair_runner(bot, bot.guild, FakeActor(), marathon, "Mo", MO, everywhere=True)
    assert paired.ok, paired.message
    assert (await answer(bot, marathon, "Alpha", MO, "out")).ok

    await walk(bot, cog, marathon, [45])

    (heads,) = runner_heads_ups(bot, "Alpha")
    assert f"<@{MO}>" not in heads.content
    assert (await answer(bot, marathon, "Alpha", MO, "default")).ok
    assert (await mention(bot, marathon, MO, "plain")).ok
    assert heads.content.startswith(f"<@{SKY}>, Mo run")
    assert len(said_of(bot, f"<@{SKY}>")) == 1
    await walk(bot, cog, marathon, [61])
    (post,) = said_of(bot, "**Sky, Mo** run")
    assert (await answer(bot, marathon, "Alpha", SKY, "out")).ok
    assert post.content.startswith("**Mo** runs **Alpha**") and len(said_of(bot, "**")) == 1


async def test_a_runs_own_yes_gets_past_the_marathon_wide_opt_out(bot, cog):
    marathon = await show(bot, cog, FOUR, hosts=False)
    out = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [SKY], True)
    assert out.ok and (await answer(bot, marathon, "Beta", SKY, "in")).ok

    await walk(bot, cog, marathon, [45, 130])

    assert runner_heads_ups(bot, "Alpha") == [] and len(runner_heads_ups(bot, "Beta")) == 2


async def test_the_run_answer_refuses_in_words_and_writes_once(bot, cog):
    marathon = await show(bot, cog, FOUR, hosts=False)

    bad = await answer(bot, marathon, "Alpha", SKY, "maybe")
    assert not bad.ok and (bad.status, bad.code) == (422, ma.BAD_RUN_CODE)
    stranger = await answer(bot, marathon, "Gamma", SKY, "out")
    assert not stranger.ok and stranger.status == 404 and "**Gamma**" in stranger.message
    gone = await announce.set_run_answer(bot, bot.guild, FakeActor(), marathon, 999, SKY, "out")
    assert not gone.ok and gone.status == 404
    for _ in range(2):
        assert (await answer(bot, marathon, "Alpha", SKY, "out")).ok
    assert (await kinds(bot.db)).count("marathon.announce_run_set") == 1
    assert ma.run_answers(await run_named(bot, marathon, "Alpha")) == {SKY: "out"}
    back = await answer(bot, marathon, "Alpha", SKY, "default")
    assert back.ok and "follows the defaults again" in back.message
    assert (await run_named(bot, marathon, "Alpha"))["announce_people"] is None


async def test_a_highlight_follows_a_runs_answer_in_place_and_is_never_posted_anew(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61])
    (post,) = runner_highlights(bot, "Alpha")
    count = len(posts(bot))

    assert (await answer(bot, marathon, "Alpha", SKY, "out")).ok
    assert post.content == "Staff took down the highlight for **Sky** on **Hidden Heroes**."
    await tick_at(bot, cog, marathon, 70)
    assert post.content.startswith("Staff took down")
    assert (await answer(bot, marathon, "Alpha", SKY, "default")).ok

    assert post.content.startswith("**Sky** runs **Alpha**") and len(posts(bot)) == count
    assert "marathon.public_highlight_restored" in await kinds(bot.db)
    assert len(runner_heads_ups(bot, "Alpha")) == 1


async def test_a_hosts_highlight_follows_a_runs_answer_in_place(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    assert (await answer(bot, marathon, "Alpha", ANARCHY, "in")).ok
    await walk(bot, cog, marathon, [45, 61])
    (post,) = highlights(bot)
    count = len(posts(bot))

    assert (await answer(bot, marathon, "Alpha", ANARCHY, "default")).ok
    assert post.content == "Staff took down the highlight for **anarchy** on **Hidden Heroes**."
    assert (await answer(bot, marathon, "Beta", ANARCHY, "in")).ok

    assert post.content.startswith("**anarchy** hosts **Alpha**") and len(posts(bot)) == count
    assert len(heads_ups(bot)) == 1


async def test_a_taken_down_highlight_comes_back_on_a_runs_yes_while_runners_are_off(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61])
    (post,) = runner_highlights(bot, "Alpha")
    assert (await answer(bot, marathon, "Alpha", SKY, "out")).ok
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.ANNOUNCE, False)
    assert (await answer(bot, marathon, "Alpha", SKY, "default")).ok
    assert post.content.startswith("Staff took down")

    assert (await answer(bot, marathon, "Alpha", SKY, "in")).ok

    assert post.content.startswith("**Sky** runs **Alpha**")


async def test_host_announcements_going_off_carries_a_highlight_already_up_to_done(bot, cog):
    marathon = await show(bot, cog, HIDDEN_HEROES, auto=True)
    await walk(bot, cog, marathon, [45, 61])
    (post,) = highlights(bot)

    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, False)
    await walk(bot, cog, marathon, [130, 146, 181, 231, 400])

    assert post.content.startswith("**anarchy** hosted **Titanfall 2**")
    assert highlights(bot) == [] and len(heads_ups(bot)) == 1


# --- the no-@ choice ----------------------------------------------------------------------------


async def test_a_plain_name_is_written_on_the_reminder_and_survives_a_move(bot, cog):
    fancy_names(bot)
    marathon = await show(bot, cog, FOUR, hosts=False)
    said = await mention(bot, marathon, SKY, "plain")
    await walk(bot, cog, marathon, [45])

    (heads,) = said_of(bot, f"{WRITTEN} runs **Alpha**")
    assert said.ok and f"**{FANCY}** is written by name, with no @" in said.message
    assert f"<@{SKY}>" not in heads.content and no_pings(heads)
    assert json.loads((await fresh(bot, marathon))["mention_people"]) == {str(SKY): "plain"}
    logged = await details_of(bot.db, "marathon.mention_set")
    assert (logged["member"], logged["from"], logged["to"]) == (SKY, "mention", "plain")

    moved = [a_run(1, 75, game="Alpha", people=(SKY_RUNS, HOST), length=70), *FOUR[1:]]
    cog.client.runs_given = moved
    assert (await cog.refresh(bot.guild, await fresh(bot, marathon))).ok
    await tick_at(bot, cog, marathon, 46)

    assert heads.content.startswith(f"{WRITTEN} runs **Alpha**")
    assert mt.stamp_of(NOW + timedelta(minutes=75), "f") in heads.content
    assert (
        len(said_of(bot, f"{WRITTEN} runs **Alpha**")) == 1 and runner_heads_ups(bot, "Alpha") == []
    )


async def test_a_plain_name_is_written_on_the_highlight_and_on_the_finished_one(bot, cog):
    fancy_names(bot)
    await bot.store.set(GUILD, "marathon_public_template", WITH_MENTION)
    await bot.store.set(GUILD, "marathon_public_done_template", DONE_WITH_MENTION)
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    assert (await mention(bot, marathon, SKY, "plain")).ok

    await walk(bot, cog, marathon, [61])
    (post,) = said_of(bot, f"{WRITTEN} runs **Alpha** on")
    await walk(bot, cog, marathon, [146, 300])

    assert post.content.startswith(f"{WRITTEN} ran **Alpha** today on **Hidden Heroes**")
    assert f"<@{SKY}>" not in post.content


async def test_changing_the_choice_rewrites_what_is_up_in_place_and_posts_nothing(bot, cog):
    fancy_names(bot)
    await bot.store.set(GUILD, "marathon_public_template", WITH_MENTION)
    marathon = await show(bot, cog, FOUR, auto=True)
    await walk(bot, cog, marathon, [45, 61, 130])
    (highlight,) = said_of(bot, f"<@{SKY}> runs **Alpha** on")
    heads = runner_heads_ups(bot, "Beta")[-1]
    (host_heads,) = said_of(bot, f"<@{ANARCHY}> hosts **Alpha** (Any%)")
    count = len(posts(bot))

    assert (await mention(bot, marathon, SKY, "plain")).ok
    assert (await mention(bot, marathon, ANARCHY, "plain")).ok

    assert highlight.content.startswith(f"{WRITTEN} runs **Alpha** on")
    assert heads.content.startswith(f"{WRITTEN} runs **Beta**")
    assert host_heads.content.startswith(f"<@{ANARCHY}> hosts")
    assert len(said_of(bot, "anarchy hosts **Alpha** on")) == 1
    assert len(runner_heads_ups(bot, "Alpha")) == 1
    assert len(posts(bot)) == count
    assert heads.edits[-1]["allowed_mentions"].users is False

    assert (await mention(bot, marathon, SKY, "mention")).ok
    assert highlight.content.startswith(f"<@{SKY}> runs **Alpha** on")
    assert heads.content.startswith(f"<@{SKY}> runs **Beta**") and len(posts(bot)) == count
    assert (await fresh(bot, marathon))["mention_people"] == json.dumps({str(ANARCHY): "plain"})
    assert (await kinds(bot.db)).count("marathon.mention_set") == 3


async def test_a_hosts_plain_name_is_written_on_their_blocks_posts(bot, cog):
    fancy_names(bot)
    marathon = await show(bot, cog, FOUR, hosts=True)
    assert (await mention(bot, marathon, ANARCHY, "plain")).ok

    await walk(bot, cog, marathon, [45])

    assert len(said_of(bot, "anarchy hosts **Alpha**")) == 1 and heads_ups(bot) == []


async def test_the_server_can_write_everyone_plain_and_one_person_can_still_be_an_at(bot, cog):
    await bot.store.set(GUILD, "marathon_mention_people", False)
    marathon = await show(bot, cog, PAIR, hosts=False)
    paired = await pair_runner(bot, bot.guild, FakeActor(), marathon, "Mo", MO, everywhere=True)
    assert paired.ok, paired.message
    assert (await mention(bot, marathon, MO, "mention")).ok
    assert (await mention(bot, marathon, SKY, "plain")).ok

    await walk(bot, cog, marathon, [45])

    assert len(said_of(bot, f"Sky, <@{MO}> runs **Alpha**")) == 1
    assert json.loads((await fresh(bot, marathon))["mention_people"]) == {str(MO): "mention"}
    assert (await kinds(bot.db)).count("marathon.mention_set") == 1


async def test_the_mention_writer_refuses_in_words(bot, cog):
    marathon = await show(bot, cog, FOUR, hosts=False)
    bad = await mention(bot, marathon, SKY, "loud")
    assert not bad.ok and (bad.status, bad.code) == (422, ma.BAD_MENTION_CODE)
    stranger = await mention(bot, marathon, 424242, "plain")
    assert not stranger.ok and stranger.status == 404 and "Hidden Heroes" in stranger.message


# --- the doors on the run's post ----------------------------------------------------------------


def staff_post(bot, game):
    thread = bot.guild.channels[SHOW_ROOM].threads[-1]
    return next(
        one for one in thread.messages if one.content.startswith("**Sky**") and game in one.content
    )


def items_on(message):
    return [getattr(one, "item", one) for one in current_view(message).children]


def labels_on(message):
    return [one.label for one in items_on(message)]


async def test_a_runs_post_carries_each_persons_moves_and_says_who_is_announced(bot, cog):
    marathon = await show(bot, cog, FOUR, hosts=False)
    post = staff_post(bot, "Alpha")
    row = await run_named(bot, marathon, "Alpha")

    assert labels_on(post) == ["Don't announce Sky", "Announce anarchy"]
    assert [one.custom_id for one in items_on(post)] == [
        f"marathon:announce:{marathon['id']}:{row['id']}:{SKY}:out",
        f"marathon:announce:{marathon['id']}:{row['id']}:{ANARCHY}:in",
    ]
    assert [one.row for one in items_on(post)] == [1, 1]
    assert "Sky: announced" not in post.content
    assert post.content.endswith(
        "\nanarchy: not announced for this run — host announcements are off for this marathon"
    )
    count = len(bot.guild.channels[SHOW_ROOM].threads[-1].messages)

    assert (await answer(bot, marathon, "Alpha", ANARCHY, "in")).ok
    assert (await mention(bot, marathon, SKY, "plain")).ok

    assert labels_on(post) == ["Don't announce Sky", "anarchy: back to the default"]
    assert post.content.endswith("\nanarchy: announced for this run — set for this run")
    assert "Sky: announced" not in post.content
    assert len(bot.guild.channels[SHOW_ROOM].threads[-1].messages) == count
    assert post.edits[-1]["allowed_mentions"].users is False
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.ANNOUNCE, False)
    await tick_at(bot, cog, marathon, 1)
    assert "Sky: not announced for this run — runner announcements are off" in post.content
    assert "anarchy: announced for this run — set for this run" in post.content
    assert labels_on(post)[0] == "Announce Sky"


async def test_a_runs_post_never_carries_the_whole_marathon_opt_out(bot, cog):
    marathon = await show(bot, cog, FOUR, hosts=False)
    post = staff_post(bot, "Alpha")
    assert not any(one.startswith("Opt ") for one in labels_on(post))
    assert not any(one.custom_id.startswith("marathon:highlight:") for one in items_on(post))

    await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [SKY], True)

    assert labels_on(post)[0] == "Announce Sky"
    assert not any(one.startswith("Opt ") for one in labels_on(post))
    assert (
        "Sky: not announced for this run — opted out of every run on this marathon" in post.content
    )


@pytest.mark.parametrize("to", ["optout", "optin", "post", "remove"])
async def test_the_retired_whole_marathon_button_answers_in_words_and_changes_nothing(
    bot, cog, to
):
    marathon = await show(bot, cog, FOUR, hosts=False)
    row = await run_named(bot, marathon, "Alpha")
    custom = f"marathon:highlight:{marathon['id']}:{row['id']}:{to}"
    button = await public.HighlightButton.from_custom_id(
        None, None, re.fullmatch(public.mp.TEMPLATE, custom)
    )
    lead = FakeInteraction(bot, FakeActor(), bot.guild)

    await button.on_click(lead)

    assert public.WHOLE_MARATHON_GONE in lead.sent
    assert ma.opted_out(await fresh(bot, marathon)) == set()
    assert "marathon.announce_opted_out" not in await kinds(bot.db)


async def test_a_persons_button_works_after_a_restart_and_refuses_a_stranger_in_words(bot, cog):
    marathon = await show(bot, cog, FOUR, hosts=False)
    row = await run_named(bot, marathon, "Alpha")
    custom = f"marathon:announce:{marathon['id']}:{row['id']}:{SKY}:out"
    restarted = cogmod.Marathons(bot)
    restarted.client, restarted.clock = cog.client, cog.clock
    bot.cogs[cogmod.COG_NAME] = restarted
    button = await public.AnnounceButton.from_custom_id(
        None, None, re.fullmatch(ma.MOVE_TEMPLATE, custom)
    )
    assert (button.marathon_id, button.run_id, button.user_id, button.to) == (
        marathon["id"],
        row["id"],
        SKY,
        "out",
    )
    assert button.item.custom_id == custom

    bot.store.is_staff = lambda member: False
    stranger = FakeInteraction(bot, Member(42), bot.guild)
    await button.on_click(stranger)
    assert "staff only" in stranger.sent
    assert ma.run_answers(await run_named(bot, marathon, "Alpha")) == {}

    bot.store.is_staff = lambda member: True
    lead = FakeInteraction(bot, FakeActor(), bot.guild)
    await button.on_click(lead)
    assert "**Sky** is not announced for **Alpha**" in lead.sent
    assert ma.run_answers(await run_named(bot, marathon, "Alpha")) == {SKY: "out"}
    assert "Sky: back to the default" in labels_on(staff_post(bot, "Alpha"))

    plain = await public.AnnounceButton.from_custom_id(
        None, None, re.fullmatch(ma.MOVE_TEMPLATE, custom.replace(":out", ":plain"))
    )
    lead = FakeInteraction(bot, FakeActor(), bot.guild)
    await plain.on_click(lead)
    assert "with no @" in lead.sent


CROWD = [
    a_run(
        1,
        60,
        game="Alpha",
        people=tuple((f"Runner{one}", f"runner{one}", "runner") for one in range(6)),
        length=85,
    )
]


async def test_a_run_with_more_people_than_buttons_fit_carries_one_menu(bot, cog):
    marathon = await show(bot, cog, CROWD, hosts=False)
    for one in range(6):
        paired = await pair_runner(
            bot, bot.guild, FakeActor(), marathon, f"Runner{one}", 9300 + one, everywhere=True
        )
        assert paired.ok, paired.message
    await tick_at(bot, cog, marathon, 1)
    thread = bot.guild.channels[SHOW_ROOM].threads[-1]
    post = next(one for one in thread.messages if one.content.startswith("**Runner0"))
    row = await run_named(bot, marathon, "Alpha")

    (pick,) = items_on(post)
    assert isinstance(pick, discord.ui.Select)
    assert pick.custom_id == f"marathon:announce:{marathon['id']}:{row['id']}:pick"
    assert pick.placeholder == "Announcements for a person on this run…"
    assert len(pick.options) == 6
    assert (pick.options[0].value, pick.options[0].label) == (
        "9300:out",
        "Don't announce Runner0",
    )
    assert len(current_view(post).to_components()) == 1

    chosen = await public.AnnouncePick.from_custom_id(
        None, None, re.fullmatch(ma.PICK_TEMPLATE, pick.custom_id)
    )
    chosen.item._values = ["9303:out"]
    lead = FakeInteraction(bot, FakeActor(), bot.guild)
    await chosen.on_click(lead)
    assert "**Runner3** is not announced for **Alpha**" in lead.sent
    assert ma.run_answers(await run_named(bot, marathon, "Alpha")) == {9303: "out"}
    assert items_on(post)[0].options[3].label == "Runner3: back to the default"
    chosen.item._values = ["nonsense"]
    lead = FakeInteraction(bot, FakeActor(), bot.guild)
    await chosen.on_click(lead)
    assert "nothing was changed" in lead.sent


# --- review fixes 2026-10-06: a post already up only keeps or loses names -----------------------

BEE = 8103
ZED_RUNS = ("Zed", "zedruns", "runner")
CO_HOST = ("bee", "beehosts", "host")
SHARED = [
    a_run(1, 60, game="Alpha", people=(("clipboard", "cb", "runner"), HOST, CO_HOST), length=85),
    a_run(2, 145, game="Beta", people=(("sorbet", "ts", "runner"), HOST, CO_HOST), length=35),
]
RUNS_ONE = [
    a_run(1, 60, game="Alpha", people=(("clipboard", "cb", "runner"), HOST), length=85),
    a_run(2, 145, game="Beta", people=(("anarchy", "anarchyasf", "runner"), HOST), length=35),
    a_run(3, 180, game="Gamma", people=(("sorbet", "ts", "runner"), HOST), length=50),
    a_run(4, 230, game="Delta", people=(("sy", "sy", "runner"), HOST), length=30),
]


async def counted(bot, cog, runs, **given):
    await bot.store.set(GUILD, "marathon_hosts_count_as_ours", True)
    return await show(bot, cog, runs, **given)


def said_publicly(bot):
    return "\n".join(one.content for one in posts(bot))


def names_the_host(bot):
    said = said_publicly(bot)
    return "anarchy" in said or str(ANARCHY) in said


async def because_of(bot, kind):
    cur = await bot.db.conn.execute(
        "SELECT details FROM action_log WHERE kind = ? ORDER BY id", (kind,)
    )
    return [json.loads(row["details"]).get("because") for row in await cur.fetchall()]


async def reread(bot, cog, marathon, runs):
    cog.client.runs_given = list(runs)
    assert (await cog.refresh(bot.guild, await fresh(bot, marathon))).ok


async def test_a_reminder_already_up_never_gains_a_host_who_is_not_announced(bot, cog):
    marathon = await counted(bot, cog, FOUR, hosts=False)
    await walk(bot, cog, marathon, [45])
    (heads,) = runner_heads_ups(bot, "Alpha")
    assert mt.is_ours(await run_named(bot, marathon, "Alpha")) and not names_the_host(bot)

    assert (await answer(bot, marathon, "Alpha", SKY, "out")).ok
    await walk(bot, cog, marathon, [46, 47])

    assert heads.content.startswith(f"<@{SKY}> runs **Alpha**") and heads.edits == []
    assert not names_the_host(bot)


async def test_a_reminder_remembers_who_it_named(bot, cog):
    marathon = await counted(bot, cog, FOUR, hosts=False)

    await walk(bot, cog, marathon, [45])

    row = await run_named(bot, marathon, "Alpha")
    assert json.loads(row["reminder_posts"])["15"]["public"]["people"] == [SKY]


async def test_a_moved_reminder_is_rewritten_without_the_host_who_is_not_announced(bot, cog):
    marathon = await counted(bot, cog, FOUR, hosts=False)
    await walk(bot, cog, marathon, [45])
    (heads,) = runner_heads_ups(bot, "Alpha")

    await reread(
        bot,
        cog,
        marathon,
        [a_run(1, 75, game="Alpha", people=(SKY_RUNS, HOST), length=70), *FOUR[1:]],
    )
    await tick_at(bot, cog, marathon, 46)

    assert heads.content.startswith(f"<@{SKY}> runs **Alpha**") and len(heads.edits) == 1
    assert mt.stamp_of(NOW + timedelta(minutes=75), "f") in heads.content
    assert not names_the_host(bot)


async def test_a_highlight_whose_runner_left_the_schedule_never_names_the_host_instead(bot, cog):
    marathon = await counted(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61])
    (post,) = runner_highlights(bot, "Alpha")

    await reread(
        bot,
        cog,
        marathon,
        [a_run(1, 60, game="Alpha", people=(ZED_RUNS, HOST), length=85), *FOUR[1:]],
    )
    await walk(bot, cog, marathon, [62, 63])

    assert post.content == "Staff took down the highlight for **Sky** on **Hidden Heroes**."
    assert not names_the_host(bot)
    assert await because_of(bot, "marathon.public_highlight_removed") == ["not_on_run"]


async def test_the_taken_down_line_names_only_who_the_post_named(bot, cog):
    marathon = await counted(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61])
    (post,) = runner_highlights(bot, "Alpha")

    assert (await answer(bot, marathon, "Alpha", SKY, "out")).ok

    assert post.content == "Staff took down the highlight for **Sky** on **Hidden Heroes**."
    assert not names_the_host(bot)
    assert (await answer(bot, marathon, "Alpha", SKY, "default")).ok
    assert post.content.startswith("**Sky** runs **Alpha**") and not names_the_host(bot)


async def test_a_finished_highlight_never_names_a_host_who_is_not_announced(bot, cog):
    marathon = await counted(bot, cog, FOUR, auto=True, hosts=False)

    await walk(bot, cog, marathon, [45, 61, 130, 146, 181, 231, 400])

    assert len(said_of(bot, "**Sky** ran **Alpha**")) == 1
    assert len(said_of(bot, "**Sky** ran **Beta**")) == 1
    assert heads_ups(bot) == [] and highlights(bot) == [] and not names_the_host(bot)


async def test_a_host_block_stays_silent_while_hosts_count_as_ours_and_are_not_announced(bot, cog):
    marathon = await counted(bot, cog, HIDDEN_HEROES, auto=True, hosts=False)

    await walk(bot, cog, marathon, [45, 61, 130, 146, 181, 231, 400])

    assert posts(bot) == []


async def test_a_host_who_counts_as_ours_joins_a_post_only_once_announced(bot, cog):
    marathon = await counted(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61])
    (post,) = runner_highlights(bot, "Alpha")

    assert (await answer(bot, marathon, "Alpha", ANARCHY, "in")).ok

    assert post.content.startswith("**Sky, anarchy** runs **Alpha**")
    assert (await answer(bot, marathon, "Alpha", ANARCHY, "default")).ok
    assert post.content.startswith("**Sky** runs **Alpha**")


async def test_a_highlight_remembers_who_it_named_and_one_from_before_keeps_its_names(bot, cog):
    marathon = await counted(bot, cog, FOUR, auto=True, hosts=True)
    await walk(bot, cog, marathon, [45, 61])
    (post,) = said_of(bot, "**Sky, anarchy** runs **Alpha**")
    row = await run_named(bot, marathon, "Alpha")
    assert [one["user_id"] for one in json.loads(row["public_people"])] == [SKY, ANARCHY]
    await bot.db.conn.execute(
        "UPDATE marathon_runs SET public_people = NULL WHERE id = ?", (row["id"],)
    )
    await bot.db.conn.commit()
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, False)

    await walk(bot, cog, marathon, [62])

    assert post.content.startswith("**Sky, anarchy** runs **Alpha**")
    row = await run_named(bot, marathon, "Alpha")
    assert [one["user_id"] for one in json.loads(row["public_people"])] == [SKY, ANARCHY]


async def co_hosted(bot, cog):
    marathon = await show(bot, cog, SHARED, auto=True, hosts=True)
    paired = await pair_runner(bot, bot.guild, FakeActor(), marathon, "bee", BEE, everywhere=True)
    assert paired.ok, paired.message
    await walk(bot, cog, marathon, [45, 61])
    (post,) = said_of(bot, "**anarchy, bee** hosts **Alpha**")
    return marathon, post


async def test_a_move_on_one_co_host_leaves_the_other_on_the_post(bot, cog):
    marathon, post = await co_hosted(bot, cog)
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, False)
    await tick_at(bot, cog, marathon, 62)
    assert post.content.startswith("**anarchy, bee** hosts **Alpha**")

    assert (await answer(bot, marathon, "Alpha", ANARCHY, "in")).ok
    assert post.content.startswith("**anarchy, bee** hosts **Alpha**")
    assert (await answer(bot, marathon, "Alpha", ANARCHY, "default")).ok

    assert post.content.startswith("**bee** hosts **Alpha**")
    await tick_at(bot, cog, marathon, 63)
    assert post.content.startswith("**bee** hosts **Alpha**")
    assert "marathon.host_highlight_removed" not in await kinds(bot.db)


async def test_a_co_host_left_out_of_every_run_leaves_the_other_and_the_line_names_who_was_up(
    bot, cog
):
    marathon, post = await co_hosted(bot, cog)

    for game in ("Alpha", "Beta"):
        assert (await answer(bot, marathon, game, ANARCHY, "out")).ok
    assert post.content.startswith("**bee** hosts **Alpha**")
    for game in ("Alpha", "Beta"):
        assert (await answer(bot, marathon, game, BEE, "out")).ok

    assert post.content == "Staff took down the highlight for **bee** on **Hidden Heroes**."


async def test_a_runs_own_yes_where_the_host_runs_never_announces_their_block(bot, cog):
    marathon = await show(bot, cog, RUNS_ONE, auto=True, hosts=True)
    out = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [ANARCHY], True)
    assert out.ok

    assert (await answer(bot, marathon, "Beta", ANARCHY, "in")).ok
    await walk(bot, cog, marathon, [45, 61, 130, 146, 165, 181, 215, 231])

    assert heads_ups(bot) == [] and highlights(bot) == []
    assert len(said_of(bot, f"<@{ANARCHY}> runs **Beta**")) == 2
    assert len(said_of(bot, "**anarchy** ran **Beta**")) == 1
    assert "hosts **" not in said_publicly(bot) and "hosted **" not in said_publicly(bot)


async def test_a_runs_own_yes_where_the_host_only_hosts_announces_their_block(bot, cog):
    marathon = await show(bot, cog, RUNS_ONE, auto=True, hosts=True)
    out = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [ANARCHY], True)
    assert out.ok

    assert (await answer(bot, marathon, "Gamma", ANARCHY, "in")).ok
    await walk(bot, cog, marathon, [45, 61])

    assert [game_of(one) for one in heads_ups(bot)] == ["Alpha"]
    assert [game_of(one) for one in highlights(bot)] == ["Alpha"]


async def test_a_run_that_is_over_refuses_its_own_answer_in_words_and_changes_nothing(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61, 146])
    (post,) = said_of(bot, "**Sky** ran **Alpha**")
    row = await run_named(bot, marathon, "Alpha")
    assert row["state"] == mt.DONE

    said = await answer(bot, marathon, "Alpha", SKY, "out")

    assert not said.ok and said.status == 409
    assert said.message == "**Alpha** is over, so nothing was changed."
    assert post.content.startswith("**Sky** ran **Alpha**")
    assert ma.run_answers(await run_named(bot, marathon, "Alpha")) == {}
    assert "marathon.announce_run_set" not in await kinds(bot.db)
    assert "marathon.public_highlight_removed" not in await kinds(bot.db)

    stale = await public.AnnounceButton.from_custom_id(
        None,
        None,
        re.fullmatch(ma.MOVE_TEMPLATE, f"marathon:announce:{marathon['id']}:{row['id']}:{SKY}:out"),
    )
    lead = FakeInteraction(bot, FakeActor(), bot.guild)
    await stale.on_click(lead)
    assert "**Alpha** is over, so nothing was changed." in lead.sent
    assert post.content.startswith("**Sky** ran **Alpha**")


async def test_a_finished_highlight_keeps_how_its_names_were_written(bot, cog):
    await bot.store.set(GUILD, "marathon_public_template", WITH_MENTION)
    await bot.store.set(GUILD, "marathon_public_done_template", DONE_WITH_MENTION)
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [61, 146])
    (done,) = said_of(bot, f"<@{SKY}> ran **Alpha**")
    (live,) = said_of(bot, f"<@{SKY}> runs **Beta**")
    edits = len(done.edits)

    assert (await mention(bot, marathon, SKY, "plain")).ok
    await tick_at(bot, cog, marathon, 147)

    assert done.content.startswith(f"<@{SKY}> ran **Alpha**") and len(done.edits) == edits
    assert live.content.startswith("Sky runs **Beta**")


async def test_a_host_highlight_skipped_for_the_host_default_leaves_one_row_a_block(bot, cog):
    marathon = await show(bot, cog, HIDDEN_HEROES, auto=True, hosts=False)

    await walk(bot, cog, marathon, [45, 61, 62, 146, 147, 181, 182])

    assert highlights(bot) == []
    assert await because_of(bot, "marathon.host_highlight_skipped") == ["host_announcements_off"]
    logged = await details_of(bot.db, "marathon.host_highlight_skipped")
    assert logged["members"] == [ANARCHY] and logged["game"] == "Titanfall 2"


async def test_a_skipped_host_highlight_still_goes_up_once_hosts_are_announced(bot, cog):
    marathon = await show(bot, cog, HIDDEN_HEROES, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61])
    assert highlights(bot) == []

    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, True)
    await walk(bot, cog, marathon, [146])

    assert len(highlights(bot)) == 1


async def test_the_log_says_which_decision_took_a_post_down(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=True)
    await walk(bot, cog, marathon, [45, 61])

    await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [SKY], True)
    await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [ANARCHY], True)

    assert await because_of(bot, "marathon.public_highlight_removed") == ["opted_out"]
    assert await because_of(bot, "marathon.host_highlight_removed") == ["opted_out"]


async def test_a_runs_own_no_says_so_in_the_log(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=True)
    await walk(bot, cog, marathon, [45, 61])

    assert (await answer(bot, marathon, "Alpha", SKY, "out")).ok
    for game in ("Alpha", "Beta", "Gamma", "Delta"):
        assert (await answer(bot, marathon, game, ANARCHY, "out")).ok

    assert await because_of(bot, "marathon.public_highlight_removed") == ["run_answer"]
    assert await because_of(bot, "marathon.host_highlight_removed") == ["run_answer"]


async def test_back_to_the_default_with_hosts_off_says_so_in_the_log(bot, cog):
    marathon = await show(bot, cog, FOUR, auto=True, hosts=False)
    assert (await answer(bot, marathon, "Alpha", ANARCHY, "in")).ok
    await walk(bot, cog, marathon, [45, 61])
    assert len(highlights(bot)) == 1

    assert (await answer(bot, marathon, "Alpha", ANARCHY, "default")).ok

    assert await because_of(bot, "marathon.host_highlight_removed") == ["hosts_off"]


def test_a_plain_name_is_the_schedules_name_and_never_links():
    found = ma.Policy(mentions={SKY: ma.PLAIN, MO: ma.PLAIN})
    people = [
        {"user_id": SKY, "name": "Sky_*Aiva*", "part": "runner"},
        {"user_id": MO, "name": "see https://evil.example/x @everyone", "part": "runner"},
        {"user_id": BEE, "name": "bee", "part": "runner"},
    ]

    first, second, third = announce.named(found, people)

    assert first["plain"] == ESCAPED
    assert "https://" not in second["plain"] and "evil.example/x" in second["plain"]
    assert "@everyone" not in second["plain"]
    assert "plain" not in third


async def crowded(bot, cog, count):
    runs = [
        a_run(
            1,
            60,
            game="Alpha",
            people=tuple((f"Runner{one}", f"runner{one}", "runner") for one in range(count)),
            length=85,
        )
    ]
    marathon = await show(bot, cog, runs, hosts=False)
    for one in range(count):
        paired = await pair_runner(
            bot, bot.guild, FakeActor(), marathon, f"Runner{one}", 9300 + one, everywhere=True
        )
        assert paired.ok, paired.message
    await tick_at(bot, cog, marathon, 1)
    thread = bot.guild.channels[SHOW_ROOM].threads[-1]
    return marathon, next(one for one in thread.messages if one.content.startswith("**Runner0"))


@pytest.mark.parametrize(("count", "sizes"), [(13, [12, 1]), (20, [12, 8])])
async def test_past_twelve_people_a_runs_post_carries_a_menu_for_every_twelve(
    bot, cog, count, sizes
):
    marathon, post = await crowded(bot, cog, count)
    row = await run_named(bot, marathon, "Alpha")

    picks = items_on(post)

    assert [len(one.options) for one in picks] == sizes
    assert [one.custom_id for one in picks] == [
        f"marathon:announce:{marathon['id']}:{row['id']}:pick",
        f"marathon:announce:{marathon['id']}:{row['id']}:pick2",
    ]
    offered = [option.value for one in picks for option in one.options]
    for member in range(9300, 9300 + count):
        assert f"{member}:out" in offered and f"{member}:plain" not in offered
    assert len(current_view(post).to_components()) == 2
    edits = len(post.edits)
    await walk(bot, cog, marathon, [2, 3])
    assert len(post.edits) == edits

    last = await public.AnnouncePick.from_custom_id(
        None, None, re.fullmatch(ma.PICK_TEMPLATE, picks[1].custom_id)
    )
    assert last.item.custom_id == picks[1].custom_id
    last.item._values = [f"{9300 + count - 1}:out"]
    lead = FakeInteraction(bot, FakeActor(), bot.guild)
    await last.on_click(lead)
    assert f"**Runner{count - 1}** is not announced for **Alpha**" in lead.sent
    assert ma.run_answers(await run_named(bot, marathon, "Alpha")) == {9300 + count - 1: "out"}


async def test_a_move_on_one_co_host_leaves_the_other_on_the_blocks_reminder(bot, cog):
    marathon = await show(bot, cog, SHARED, hosts=True)
    paired = await pair_runner(bot, bot.guild, FakeActor(), marathon, "bee", BEE, everywhere=True)
    assert paired.ok, paired.message
    await walk(bot, cog, marathon, [45])
    (heads,) = said_of(bot, f"<@{ANARCHY}>, <@{BEE}> hosts **Alpha**")
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, False)
    assert (await answer(bot, marathon, "Alpha", ANARCHY, "in")).ok
    assert (await answer(bot, marathon, "Alpha", ANARCHY, "default")).ok

    await reread(
        bot,
        cog,
        marathon,
        [
            a_run(
                1,
                75,
                game="Alpha",
                people=(("clipboard", "cb", "runner"), HOST, CO_HOST),
                length=70,
            ),
            SHARED[1],
        ],
    )
    await tick_at(bot, cog, marathon, 46)

    assert heads.content.startswith(f"<@{BEE}> hosts **Alpha**") and len(heads.edits) == 1
    assert mt.stamp_of(NOW + timedelta(minutes=75), "f") in heads.content


async def test_a_host_reminder_already_up_is_carried_when_host_announcements_go_off(bot, cog):
    marathon = await show(bot, cog, HIDDEN_HEROES, hosts=True)
    await walk(bot, cog, marathon, [45])
    (heads,) = heads_ups(bot)
    await hosts.set_switch(bot, bot.guild, FakeActor(), marathon, mh.HOST_ANNOUNCE, False)

    moved = [
        a_run(1, 75, game="Titanfall 2", people=(("clipboard", "cb", "runner"), HOST), length=70),
        *HIDDEN_HEROES[1:],
    ]
    await reread(bot, cog, marathon, moved)
    await tick_at(bot, cog, marathon, 46)

    assert heads.content.startswith(f"<@{ANARCHY}> hosts **Titanfall 2**")
    assert mt.stamp_of(NOW + timedelta(minutes=75), "f") in heads.content
    assert len(posts(bot)) == 1


async def test_a_finished_highlight_whose_runner_left_the_schedule_is_left_as_it_stands(bot, cog):
    marathon = await counted(bot, cog, FOUR, auto=True, hosts=False)
    await walk(bot, cog, marathon, [45, 61, 146])
    (post,) = said_of(bot, "**Sky** ran **Alpha**")
    edits = len(post.edits)
    row = await run_named(bot, marathon, "Alpha")
    people = [one for one in mt.people_of(row) if one.get("user_id") != SKY]
    await bot.db.conn.execute(
        "UPDATE marathon_runs SET people = ? WHERE id = ?", (json.dumps(people), row["id"])
    )
    await bot.db.conn.commit()

    await walk(bot, cog, marathon, [147, 148])

    assert post.content.startswith("**Sky** ran **Alpha**") and len(post.edits) == edits
    assert not names_the_host(bot)
    assert "marathon.public_highlight_removed" not in await kinds(bot.db)


# --- opted-out roles: a role keeps its holders out of BaF, staff can count one as BaF anyway ----

STAFF_ROLE = 6100
OPTOUT_KEY = "marathon_optout_role_ids"
MEMBER_KEY = "role_audit_member_role_ids"
EXCEPT_KEY = "marathon_optout_except_role_ids"
RULE_MODE_KEY = "marathon_member_rule_mode"


class Holder:
    def __init__(self, user_id, role_ids, name="Sky"):
        self.id = user_id
        self.display_name = name
        self.name = name.lower()
        self.bot = False
        self.roles = [SimpleNamespace(id=one, name="Staff", position=53) for one in role_ids]


KEEPER = 4343


def wear(bot, *members):
    members = (*members, Holder(KEEPER, [MEMBER_ROLE], "Keeper"))
    for one in members:
        one.guild = bot.guild
    bot.guild.members = list(members)
    bot.guild.chunked = True
    bot.guild.get_member = lambda user_id: next(
        (one for one in members if one.id == int(user_id)), None
    )
    bot.get_guild = lambda guild_id: bot.guild


def the_highlight(found):
    (post,) = [one for one in found if "on **SS4C**" in one.content]
    return post


async def role_out(bot, cog):
    from functools import partial

    from tests.cogs.content.test_marathon_public import highlighted, ready

    marathon = await ready(bot, cog)
    post = the_highlight(await highlighted(bot, cog, marathon))
    wear(bot, Holder(SKY, [STAFF_ROLE]))
    bot.store.on_change(OPTOUT_KEY, partial(announce.roles_changed, bot))
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE], by=FakeActor.id)
    return marathon, post


async def sky_on(bot, marathon):
    from tests.cogs.content.test_marathon_runner_posts import run_of

    row = await run_of(bot, marathon, "Super Metroid")
    return row, next(one for one in mt.people_of(row) if one["name"] == "Sky")


async def test_a_role_holder_is_not_baf_and_their_highlight_comes_down_the_opt_out_way(bot, cog):
    marathon, post = await role_out(bot, cog)

    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] is None and sky[mt.NOT_OURS] == "role" and sky[mt.NOT_OURS_ID] == SKY
    assert not mt.is_ours(row) and mt.unmatched_names([row]) == []
    assert post.content == "Staff took down the highlight for **Sky** on **SS4C**."
    assert not post.deleted and row["public_removed"] == 1
    logged = await details_of(bot.db, "web.marathon.role_opted_out")
    assert logged["members"] == [SKY] and logged["marathons"] == [marathon["id"]]
    assert ma.opted_out(await fresh(bot, marathon)) == set()


async def test_count_as_baf_anyway_puts_the_same_highlight_back_and_undoing_it_takes_it_down(
    bot, cog
):
    marathon, post = await role_out(bot, cog)

    bare = await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, via="website")
    assert not bare.ok and bare.status == 422 and bare.code == "reason_needed"
    assert bare.message == "Say why **Sky** counts as BaF anyway, so nothing was changed."

    said = await announce.set_baf_override(
        bot, bot.guild, FakeActor(), SKY, True, reason="runs with us", via="website"
    )

    assert said.ok and said.message == "**Sky** counts as BaF on every marathon."
    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] == SKY and mt.NOT_OURS not in sky and mt.is_ours(row)
    assert post.content.startswith("**Sky** runs **Super Metroid**") and not post.deleted
    assert (await details_of(bot.db, "web.marathon.baf_override_set"))["member"] == SKY
    assert (await details_of(bot.db, "web.marathon.role_opted_in"))["members"] == [SKY]

    again = await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, via="website")
    assert (await announce.baf_overrides(bot.db))[SKY]["reason"] == "runs with us"
    assert again.ok and (await kinds(bot.db)).count("web.marathon.baf_override_set") == 1

    back = await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, False, via="website")
    assert back.ok and back.message == "**Sky** follows the opted-out roles again."
    assert not mt.is_ours((await sky_on(bot, marathon))[0])
    assert "took down" in post.content


async def test_an_override_needs_a_member_and_a_hand_opt_out_still_applies_on_top(bot, cog):
    marathon, post = await role_out(bot, cog)

    stranger = await announce.set_baf_override(bot, bot.guild, FakeActor(), 4242, True)
    assert not stranger.ok and stranger.status == 404 and stranger.code == "not_a_member"
    assert "4242" in stranger.message

    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    out = await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [SKY], True)

    assert out.ok and mt.is_ours((await sky_on(bot, marathon))[0])
    assert "took down" in post.content


async def test_a_member_putting_on_or_taking_off_the_role_rematches_at_once(bot, cog):
    from tests.cogs.content.test_marathon_public import highlighted, ready

    marathon = await ready(bot, cog)
    post = the_highlight(await highlighted(bot, cog, marathon))
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    plain, staff = Holder(SKY, []), Holder(SKY, [STAFF_ROLE])
    plain.guild = staff.guild = bot.guild

    wear(bot, staff)
    await cog.on_member_update(plain, staff)
    assert not mt.is_ours((await sky_on(bot, marathon))[0]) and "took down" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_out"))["via"] == "discord"

    wear(bot, plain)
    await cog.on_member_update(staff, plain)
    assert mt.is_ours((await sky_on(bot, marathon))[0]) and "**Super Metroid**" in post.content
    assert "marathon.role_opted_in" in await kinds(bot.db)


async def test_a_member_update_that_is_not_about_the_listed_roles_changes_nothing(bot, cog):
    from tests.cogs.content.test_marathon_public import ready

    marathon = await ready(bot, cog)
    before = Holder(SKY, [1])
    after = Holder(SKY, [1, 2])
    before.guild = bot.guild
    wear(bot, after)
    await cog.on_member_update(before, after)
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    await cog.on_member_update(before, after)

    assert mt.is_ours((await sky_on(bot, marathon))[0])
    assert not [one for one in await kinds(bot.db) if "role_opted" in one]


async def test_a_pairing_is_not_a_back_door_round_the_role(bot, cog):
    from tests.cogs.content.test_marathon_public import ready

    marathon = await ready(bot, cog)
    wear(bot, Holder(SKY, [STAFF_ROLE]))
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    done = await pair_runner(bot, bot.guild, FakeActor(), marathon, "Sky", SKY)

    assert done.ok
    _row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] is None and sky[mt.NOT_OURS_ID] == SKY


async def test_the_marathon_cog_hooks_the_role_setting_when_it_loads():
    hooked = []
    made = cogmod.Marathons.__new__(cogmod.Marathons)
    made.bot = SimpleNamespace(
        db=SimpleNamespace(is_connected=False),
        add_dynamic_items=lambda *items: None,
        store=SimpleNamespace(on_change=lambda key, callback: hooked.append(key)),
    )
    await cogmod.Marathons.cog_load(made)

    assert hooked == [OPTOUT_KEY, MEMBER_KEY, EXCEPT_KEY, RULE_MODE_KEY]


async def test_the_role_rule_reads_in_the_sites_words(bot, cog):
    wear(bot, Holder(SKY, [STAFF_ROLE]))
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])

    held = announce.baf_rule(bot, bot.guild, held=SKY)
    kept = announce.baf_rule(bot, bot.guild, user_id=SKY, overrides={SKY})

    assert held["said"] == "not BaF (Staff)" and held["move"] == "set"
    assert held["move_label"] == "Count as BaF anyway" and held["user_id"] == str(SKY)
    assert kept["said"] == "BaF (staff override)" and kept["move"] == "clear"
    assert announce.baf_rule(bot, bot.guild, user_id=SKY, overrides=()) is None
    await bot.store.set(GUILD, "marathon_not_baf_role_word", "GDQ crew ({role})")
    assert announce.baf_rule(bot, bot.guild, held=SKY)["said"] == "GDQ crew (Staff)"


# --- the Member rule: someone with no Member role is not BaF (member-role-universal, 2026-12-16) --

TIMED_ROLE = 6200
MEMBER_ROLE = 6300
RUNNER_R = (TIMED_ROLE, "Runner")
MEMBER_R = (MEMBER_ROLE, "Member")
STAFF_R = (STAFF_ROLE, "Staff")


def sky_wearing(*roles):
    holder = Holder(SKY, [])
    holder.roles = [SimpleNamespace(id=one, name=name, position=10) for one, name in roles]
    return holder


async def member_rule_ready(bot, cog, *roles):
    from functools import partial

    from black_bloc import timed_roles
    from tests.cogs.content.test_marathon_public import highlighted, ready

    bot.guild.roles = [SimpleNamespace(id=one, name=name) for one, name in (MEMBER_R, RUNNER_R)]
    marathon = await ready(bot, cog)
    post = the_highlight(await highlighted(bot, cog, marathon))
    await timed_roles.add(bot.db, GUILD, TIMED_ROLE, "Runner")
    wear(bot, sky_wearing(*roles))
    await bot.store.set(GUILD, RULE_MODE_KEY, "on")
    bot.store.on_change(MEMBER_KEY, partial(announce.roles_changed, bot))
    bot.store.on_change(OPTOUT_KEY, partial(announce.roles_changed, bot))
    return marathon, post


async def sky_is_ours(bot, marathon):
    return mt.is_ours((await sky_on(bot, marathon))[0])


async def test_with_the_member_key_blank_nobody_is_left_out_by_it(bot, cog):
    marathon, post = await member_rule_ready(bot, cog)

    found = await announce.role_rematch(bot, bot.guild)

    assert found == {"out": [], "in": [], "marathons": []}
    assert await sky_is_ours(bot, marathon) and "took down" not in post.content
    assert announce.baf_rule(bot, bot.guild, user_id=SKY, overrides=()) is None


@pytest.mark.parametrize("roles", [(), (RUNNER_R,)])
async def test_someone_with_no_member_role_is_left_out_timed_role_or_not(bot, cog, roles):
    marathon, post = await member_rule_ready(bot, cog, *roles)

    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE], by=FakeActor.id)

    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] is None and sky[mt.NOT_OURS_ID] == SKY and not mt.is_ours(row)
    assert "took down" in post.content
    assert (await details_of(bot.db, "web.marathon.role_opted_out"))["members"] == [SKY]
    rule = announce.baf_rule(bot, bot.guild, held=SKY)
    assert rule["said"] == "not BaF (no Member role)"
    assert rule["state"] == "role" and rule["move"] == "set"
    await bot.store.set(GUILD, "marathon_not_baf_member_word", "guest ({role})")
    assert announce.baf_rule(bot, bot.guild, held=SKY)["said"] == "guest (Member)"


async def test_a_member_is_kept_and_clearing_the_key_brings_a_non_member_back(bot, cog):
    marathon, post = await member_rule_ready(bot, cog, MEMBER_R)

    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon) and "took down" not in post.content

    wear(bot, sky_wearing())
    await announce.role_rematch(bot, bot.guild)
    assert not await sky_is_ours(bot, marathon)
    await bot.store.clear(GUILD, MEMBER_KEY)
    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content


async def test_someone_who_has_left_the_server_is_not_baf_and_reads_as_no_member(bot, cog):
    marathon, post = await member_rule_ready(bot, cog, MEMBER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon)

    wear(bot)
    await announce.role_rematch(bot, bot.guild)

    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] is None and sky[mt.NOT_OURS_ID] == SKY and not mt.is_ours(row)
    assert "took down" in post.content
    assert announce.baf_rule(bot, bot.guild, held=SKY)["said"] == "not BaF (no Member role)"


async def test_an_unloaded_member_list_takes_nobody_out_and_lets_nobody_back(bot, cog):
    marathon, post = await member_rule_ready(bot, cog)
    bot.guild.chunked = False

    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon) and "took down" not in post.content

    bot.guild.chunked = True
    await announce.role_rematch(bot, bot.guild)
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content

    bot.guild.chunked = False
    wear(bot, sky_wearing(MEMBER_R))
    bot.guild.chunked = False
    await announce.role_rematch(bot, bot.guild)
    _row, sky = await sky_on(bot, marathon)
    assert sky[mt.NOT_OURS_ID] == SKY and "took down" in post.content


async def test_count_as_baf_anyway_wins_over_the_member_rule(bot, cog):
    marathon, post = await member_rule_ready(bot, cog, RUNNER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])

    said = await announce.set_baf_override(
        bot, bot.guild, FakeActor(), SKY, True, reason="runs with us", via="website"
    )

    assert said.ok and await sky_is_ours(bot, marathon)
    assert "**Super Metroid**" in post.content


async def test_an_opt_out_role_and_the_member_rule_together_read_as_the_opt_out(bot, cog):
    marathon, _post = await member_rule_ready(bot, cog, STAFF_R)
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])

    assert not await sky_is_ours(bot, marathon)
    assert announce.baf_rule(bot, bot.guild, held=SKY)["said"] == "not BaF (Staff)"


async def test_the_opt_out_role_still_leaves_out_a_member(bot, cog):
    marathon, _post = await member_rule_ready(bot, cog, STAFF_R, MEMBER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon)

    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])

    assert not await sky_is_ours(bot, marathon)


async def test_putting_on_or_taking_off_a_member_role_rematches_at_once(bot, cog):
    marathon, post = await member_rule_ready(bot, cog)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert not await sky_is_ours(bot, marathon)
    bare, member, timed = sky_wearing(), sky_wearing(MEMBER_R), sky_wearing(RUNNER_R)

    wear(bot, member)
    await cog.on_member_update(bare, member)
    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_in"))["via"] == "discord"

    wear(bot, bare)
    await cog.on_member_update(member, bare)
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_out"))["via"] == "discord"

    rows = len(await kinds(bot.db))
    wear(bot, timed)
    await cog.on_member_update(bare, timed)
    assert not await sky_is_ours(bot, marathon) and len(await kinds(bot.db)) == rows


async def test_a_role_move_that_is_not_about_membership_rematches_nothing(bot, cog, monkeypatch):
    marathon, _post = await member_rule_ready(bot, cog, MEMBER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    before = sky_wearing(MEMBER_R)
    after = sky_wearing(MEMBER_R, (1, "Events"))
    rematched = []
    real = announce.role_rematch

    async def counted(*args, **kwargs):
        rematched.append(1)
        return await real(*args, **kwargs)

    monkeypatch.setattr(announce, "role_rematch", counted)
    wear(bot, after)
    await cog.on_member_update(before, after)
    assert rematched == []

    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    rematched.clear()
    wear(bot, sky_wearing())
    await cog.on_member_update(after, sky_wearing())

    assert rematched == [] and await sky_is_ours(bot, marathon)
    assert SKY in await announce.baf_overrides(bot.db)


async def test_the_member_rule_preview_names_the_matched_and_paired_against_the_rule(bot, cog):
    marathon, _post = await member_rule_ready(bot, cog)
    await pair_runner(bot, bot.guild, FakeActor(), marathon, "Nobody Here", 4242)

    off = await announce.member_rule_state(bot, bot.guild)
    assert off["on"] is False and off["loaded"] is True and off["member_role_ids"] == []
    assert {one["user_id"] for one in off["people"]} == {str(SKY), "4242"}
    assert not any(one["left_out"] for one in off["people"])

    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    on = await announce.member_rule_state(bot, bot.guild)
    by_id = {one["user_id"]: one for one in on["people"]}
    assert on["on"] is True and on["member_role_ids"] == [str(MEMBER_ROLE)]
    assert by_id[str(SKY)]["in_server"] is True and by_id[str(SKY)]["matched"] is True
    assert by_id[str(SKY)]["has_member_role"] is False and by_id[str(SKY)]["left_out"] is True
    assert by_id["4242"]["in_server"] is False and by_id["4242"]["paired"] is True
    assert by_id["4242"]["left_out"] is True and by_id["4242"]["username"] is None

    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    state = await announce.member_rule_state(bot, bot.guild)
    kept = {one["user_id"]: one for one in state["people"]}
    assert kept[str(SKY)]["override"] is True and kept[str(SKY)]["left_out"] is False

    bot.guild.chunked = False
    cold = await announce.member_rule_state(bot, bot.guild)
    assert cold["loaded"] is False and not any(one["left_out"] for one in cold["people"])
    assert {one["user_id"]: one["in_server"] for one in cold["people"]}["4242"] is None


# --- the opt-out roles give way to a higher role (optout-except, 2026-12-03) -------------------

AUNTIES_ROLE = 6400
AUNTIES_R = (AUNTIES_ROLE, "Aunties / Uncles")


async def except_ready(bot, cog, *roles):
    from functools import partial

    marathon, post = await member_rule_ready(bot, cog, *roles)
    bot.store.on_change(EXCEPT_KEY, partial(announce.roles_changed, bot))
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    return marathon, post


async def test_with_the_except_key_blank_a_staff_holder_with_the_higher_role_stays_out(bot, cog):
    marathon, post = await except_ready(bot, cog, STAFF_R, AUNTIES_R)

    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    assert announce.baf_rule(bot, bot.guild, held=SKY)["said"] == "not BaF (Staff)"


async def test_setting_the_except_key_counts_the_higher_role_in_and_clearing_it_leaves_them_out(
    bot, cog
):
    marathon, post = await except_ready(bot, cog, STAFF_R, AUNTIES_R)

    await bot.store.set(GUILD, EXCEPT_KEY, [AUNTIES_ROLE], by=FakeActor.id)

    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "web.marathon.role_opted_in"))["members"] == [SKY]
    assert announce.baf_rule(bot, bot.guild, user_id=SKY, overrides=()) is None
    await bot.store.clear(GUILD, EXCEPT_KEY)
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content


async def test_a_staff_holder_without_the_higher_role_is_still_left_out(bot, cog):
    marathon, _post = await except_ready(bot, cog, STAFF_R)

    await bot.store.set(GUILD, EXCEPT_KEY, [AUNTIES_ROLE])

    assert not await sky_is_ours(bot, marathon)


async def test_the_member_rule_still_leaves_out_an_excused_holder_in_its_own_words(bot, cog):
    marathon, _post = await except_ready(bot, cog, STAFF_R, AUNTIES_R, RUNNER_R)
    await bot.store.set(GUILD, EXCEPT_KEY, [AUNTIES_ROLE])
    assert await sky_is_ours(bot, marathon)

    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])

    assert not await sky_is_ours(bot, marathon)
    assert announce.baf_rule(bot, bot.guild, held=SKY)["said"] == "not BaF (no Member role)"


async def test_putting_on_or_taking_off_the_higher_role_rematches_at_once(bot, cog):
    marathon, _post = await except_ready(bot, cog, STAFF_R)
    await bot.store.set(GUILD, EXCEPT_KEY, [AUNTIES_ROLE])
    staff, higher = sky_wearing(STAFF_R), sky_wearing(STAFF_R, AUNTIES_R)
    assert not await sky_is_ours(bot, marathon)

    wear(bot, higher)
    await cog.on_member_update(staff, higher)
    assert await sky_is_ours(bot, marathon)
    assert (await details_of(bot.db, "marathon.role_opted_in"))["via"] == "discord"

    wear(bot, staff)
    await cog.on_member_update(higher, staff)
    assert not await sky_is_ours(bot, marathon)
    assert (await details_of(bot.db, "marathon.role_opted_out"))["via"] == "discord"


async def test_putting_on_the_opt_out_role_under_the_higher_role_changes_nothing(bot, cog):
    marathon, _post = await except_ready(bot, cog, AUNTIES_R)
    await bot.store.set(GUILD, EXCEPT_KEY, [AUNTIES_ROLE])
    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    before, after = sky_wearing(AUNTIES_R), sky_wearing(AUNTIES_R, STAFF_R)

    wear(bot, after)
    await cog.on_member_update(before, after)

    assert await sky_is_ours(bot, marathon) and SKY in await announce.baf_overrides(bot.db)
    assert "marathon.override_cleared_by_optout" not in await kinds(bot.db)


async def test_losing_the_higher_role_keeps_a_staff_override_and_gaining_staff_clears_it(bot, cog):
    marathon, _post = await except_ready(bot, cog, STAFF_R, AUNTIES_R)
    await bot.store.set(GUILD, EXCEPT_KEY, [AUNTIES_ROLE])
    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    higher, staff, bare = sky_wearing(STAFF_R, AUNTIES_R), sky_wearing(STAFF_R), sky_wearing()

    wear(bot, staff)
    await cog.on_member_update(higher, staff)
    assert await sky_is_ours(bot, marathon) and SKY in await announce.baf_overrides(bot.db)

    wear(bot, bare)
    await cog.on_member_update(staff, bare)
    wear(bot, staff)
    await cog.on_member_update(bare, staff)
    assert SKY not in await announce.baf_overrides(bot.db)
    assert not await sky_is_ours(bot, marathon)
    assert "marathon.override_cleared_by_optout" in await kinds(bot.db)


# --- one opt-out (one-optout, 2026-10-20) -----------------------------------------------------


async def test_a_public_post_leaves_out_someone_who_stopped_every_announcement(bot, cog):
    from black_bloc import optouts
    from tests.cogs.content.test_marathon_public import ready

    marathon = await ready(bot, cog)
    row, _ = await sky_on(bot, marathon)
    assert SKY in [one["user_id"] for one in announce.people_for(bot, bot.guild, marathon, row)]

    await optouts.set_out(bot.db, GUILD, SKY, optouts.ANNOUNCE)

    assert announce.people_for(bot, bot.guild, marathon, row) == []
    said = announce.person_state(bot, bot.guild, marathon, row, SKY)
    assert said["announced"] is False and said["why"] == ma.WHY_ANNOUNCE
    assert said["said"].endswith("asked not to be announced anywhere")


async def test_a_run_answer_of_in_does_not_announce_someone_who_stopped_every_announcement(
    bot, cog
):
    from black_bloc import optouts
    from tests.cogs.content.test_marathon_public import ready

    marathon = await ready(bot, cog)
    row, _ = await sky_on(bot, marathon)
    await announce.set_run_answer(bot, bot.guild, FakeActor(), marathon, row["id"], SKY, "in")
    await optouts.set_out(bot.db, GUILD, SKY, optouts.ANNOUNCE)
    row, _ = await sky_on(bot, marathon)

    assert announce.people_for(bot, bot.guild, marathon, row) == []


async def overridden_then_worn(bot, cog):
    from tests.cogs.content.test_marathon_public import ready

    marathon = await ready(bot, cog)
    plain, staff = Holder(SKY, []), Holder(SKY, [STAFF_ROLE])
    wear(bot, plain)
    await bot.store.set(GUILD, "log_channel_id", 222)
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    said = await announce.set_baf_override(
        bot, bot.guild, FakeActor(), SKY, True, reason="runs with us"
    )
    assert said.ok
    wear(bot, staff)
    await cog.on_member_update(plain, staff)
    return marathon, plain, staff


async def test_taking_the_opt_out_role_after_an_override_clears_it_latest_act_wins(bot, cog):
    marathon, _plain, _staff = await overridden_then_worn(bot, cog)

    assert SKY not in await announce.baf_overrides(bot.db)
    assert not mt.is_ours((await sky_on(bot, marathon))[0])
    cur = await bot.db.conn.execute(
        "SELECT target_id, reason, details FROM action_log WHERE kind = ?",
        ("marathon.override_cleared_by_optout",),
    )
    (row,) = await cur.fetchall()
    assert row["target_id"] == SKY
    assert row["reason"] == (
        "**Sky** put on Staff, so staff no longer count them as BaF. Count them in again on the "
        "Members page if that was wrong."
    )
    assert json.loads(row["details"])["member"] == SKY
    assert "marathon.role_opted_out" in await kinds(bot.db)


async def test_clearing_by_the_role_happens_once_however_often_the_event_arrives(bot, cog):
    _marathon, plain, staff = await overridden_then_worn(bot, cog)

    await cog.on_member_update(plain, staff)
    assert await announce.clear_by_optout(bot, bot.guild, staff) is False

    assert (await kinds(bot.db)).count("marathon.override_cleared_by_optout") == 1


async def test_taking_the_role_off_while_counted_in_changes_nothing(bot, cog):
    from tests.cogs.content.test_marathon_public import ready

    await ready(bot, cog)
    plain, staff = Holder(SKY, []), Holder(SKY, [STAFF_ROLE])
    wear(bot, staff)
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    wear(bot, plain)

    await cog.on_member_update(staff, plain)

    assert SKY in await announce.baf_overrides(bot.db)
    assert "marathon.override_cleared_by_optout" not in await kinds(bot.db)


# --- a couch is not a runner (request #16) --------------------------------------------------------

COUCH_ONLY = [a_run(1, 1500, game="Yakuza", people=(("Sky", "skyruns", "commentator"),), length=85)]
RUNNER_AND_COUCH = [
    a_run(
        1,
        1500,
        game="Yakuza",
        people=(("anarchy", "anarchyasf", "runner"), ("Sky", "skyruns", "commentator")),
        length=85,
    )
]
EVERY_MARK = [61, 1381, 1486, 1501, 1590]


def every_post(bot):
    return [one for channel in bot.guild.channels.values() for one in channel.messages]


async def loud_show(bot, cog, runs):
    from black_bloc import optouts
    from tests.cogs.content.test_marathon import FAN_ROLE

    await optouts.clear_out(bot.db, GUILD, SKY, optouts.ANNOUNCE)
    await bot.store.set(GUILD, "marathon_reminder_minutes", "1440, 120, 15")
    await bot.store.set(GUILD, "marathon_reminder_pings", True)
    await bot.store.set(GUILD, "marathon_live_pings", True)
    marathon = await show(bot, cog, runs, auto=True)
    await cogmod.update_marathon(bot.db, marathon["id"], ping_role=1)
    return marathon, FAN_ROLE


async def because_logged(bot, kind):
    cur = await bot.db.conn.execute(
        "SELECT details FROM action_log WHERE kind = ? ORDER BY id", (kind,)
    )
    return [json.loads(row["details"]).get("because") for row in await cur.fetchall()]


async def test_a_couch_only_run_posts_nothing_anywhere_at_any_mark_while_the_switch_is_off(
    bot, cog
):
    marathon, fan_role = await loud_show(bot, cog, COUCH_ONLY)
    assert not announce.policy_of(bot, GUILD, marathon).couch_on

    await walk(bot, cog, marathon, EVERY_MARK)

    said = " ".join(one.content or "" for one in every_post(bot))
    assert f"<@{SKY}>" not in said and "**Yakuza**" not in said and f"<@&{fan_role}>" not in said
    logged = await kinds(bot.db)
    for kind in (
        "marathon.reminded",
        "marathon.public_reminded",
        "marathon.shouted",
        "marathon.public_highlight_posted",
        "marathon.runner_post_posted",
        "marathon.run_event_made",
    ):
        assert kind not in logged, kind
    await walk(bot, cog, marathon, [1505, 1520])
    assert (await because_logged(bot, "marathon.shout_skipped")).count("couch") == 1
    row = await run_named(bot, marathon, "Yakuza")
    assert mt.marks_of(row) == [] and row["event_id"] is None and not row["shout_message_id"]
    assert mt.is_ours(row)


async def test_the_couch_switch_on_posts_the_couch_only_run_again(bot, cog):
    marathon, fan_role = await loud_show(bot, cog, COUCH_ONLY)
    await bot.store.set(GUILD, "marathon_couch_announcements", True)

    await walk(bot, cog, marathon, EVERY_MARK)

    assert "marathon.shouted" in await kinds(bot.db)
    text = " ".join(one.content or "" for one in every_post(bot))
    assert f"<@{SKY}>" in text and f"<@&{fan_role}>" in text


async def test_a_staff_answer_announces_a_couch_and_default_takes_it_back(bot, cog):
    marathon, _fan_role = await loud_show(bot, cog, COUCH_ONLY)
    row = await run_named(bot, marathon, "Yakuza")
    held = announce.person_state(bot, bot.guild, marathon, row, SKY)
    assert (held["role"], held["announced"], held["why"], held["move"]) == (
        ma.COUCH,
        False,
        ma.WHY_COUCH_OFF,
        ma.IN,
    )
    assert "couch announcements are off" in held["said"]
    assert (await answer(bot, marathon, "Yakuza", SKY, "in")).ok
    row = await run_named(bot, marathon, "Yakuza")
    fresh_marathon = await fresh(bot, marathon)
    assert announce.person_state(bot, bot.guild, fresh_marathon, row, SKY)["announced"]
    assert announce.posted_people(bot, GUILD, fresh_marathon, row)
    assert (await answer(bot, marathon, "Yakuza", SKY, "default")).ok
    row = await run_named(bot, marathon, "Yakuza")
    assert announce.posted_people(bot, GUILD, await fresh(bot, marathon), row) == []


async def test_a_runner_and_a_couch_post_for_the_runner_and_never_ping_the_couch(bot, cog):
    marathon, fan_role = await loud_show(bot, cog, RUNNER_AND_COUCH)

    await walk(bot, cog, marathon, EVERY_MARK)

    said = every_post(bot)
    assert any((one.content or "").startswith(f"<@{ANARCHY}> runs **Yakuza**") for one in said)
    assert "marathon.shouted" in await kinds(bot.db)
    text = " ".join(one.content or "" for one in said)
    assert f"<@{SKY}>" not in text and f"<@&{fan_role}>" not in text
    row = await run_named(bot, marathon, "Yakuza")
    assert sorted(mt.marks_of(row)) == [15, 120, 1440]


async def test_a_couch_only_runner_post_already_pinned_comes_off_when_the_switch_is_off(bot, cog):
    await bot.store.set(GUILD, "marathon_runner_posts", True)
    await bot.store.set(GUILD, "marathon_runner_posts_pinned", True)
    marathon, _fan_role = await loud_show(bot, cog, COUCH_ONLY)
    await bot.store.set(GUILD, "marathon_couch_announcements", True)
    await tick_at(bot, cog, marathon, 1)
    row = await run_named(bot, marathon, "Yakuza")
    assert row["post_message_id"] and row["post_pinned"]

    await bot.store.set(GUILD, "marathon_couch_announcements", False)
    await cog.tick_marathon(bot.guild, await fresh(bot, marathon))

    row = await run_named(bot, marathon, "Yakuza")
    assert not row["post_pinned"]
    assert "couch" in await because_logged(bot, "marathon.runner_post_unpinned")


async def test_at_ready_a_non_member_stored_as_baf_is_held_out_and_their_highlight_comes_down(
    bot, cog, monkeypatch
):
    marathon, post = await member_rule_ready(bot, cog)
    bot.guild.chunked = False
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon) and "took down" not in post.content

    async def no_tick():
        return None

    monkeypatch.setattr(cog, "tick_once", no_tick)
    bot.guilds = [bot.guild]
    bot.guild.chunked = True
    await cog.on_ready()

    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_out"))["members"] == [SKY]


async def test_a_member_who_leaves_is_held_out_at_once_and_a_non_member_leaving_changes_nothing(
    bot, cog
):
    marathon, post = await member_rule_ready(bot, cog, MEMBER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    leaving = sky_wearing(MEMBER_R)
    leaving.guild = bot.guild
    assert await sky_is_ours(bot, marathon)

    wear(bot)
    await cog.on_member_remove(leaving)

    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    rows = len(await kinds(bot.db))
    guest = sky_wearing()
    guest.guild = bot.guild
    await cog.on_member_remove(guest)
    assert len(await kinds(bot.db)) == rows


def test_a_schedule_change_carries_the_stored_hold_into_the_rematch():
    from black_bloc.marathon_sources import Person

    row = {"people": json.dumps([
        {"name": "Sky", "part": "runner", "user_id": None, mt.NOT_OURS: "role",
         mt.NOT_OURS_ID: SKY},
        {"name": "Mo", "part": "runner", "user_id": 8},
    ])}
    run = SimpleNamespace(people=(Person("Sky", "sky", "runner"), Person("Mo", None, "runner")))

    merged = cogmod._merged_people(row, run)

    assert merged[0]["user_id"] is None and merged[0][mt.NOT_OURS_ID] == SKY
    assert merged[1]["user_id"] == 8 and mt.NOT_OURS_ID not in merged[1]


# --- review fixes (member-role-universal, 2026-12-16) --------------------------------------------


def nobody_else(bot, *members):
    for one in members:
        one.guild = bot.guild
    bot.guild.members = list(members)
    bot.guild.chunked = True
    bot.guild.get_member = lambda user_id: next(
        (one for one in members if one.id == int(user_id)), None
    )
    bot.get_guild = lambda guild_id: bot.guild


@pytest.mark.parametrize("roles", [[MEMBER_ROLE], [999999], [MEMBER_ROLE, 999999]])
async def test_a_member_key_nobody_wears_takes_nobody_out(bot, cog, roles):
    marathon, post = await member_rule_ready(bot, cog)
    nobody_else(bot, sky_wearing(RUNNER_R))

    await bot.store.set(GUILD, MEMBER_KEY, roles)
    await announce.role_rematch(bot, bot.guild)

    assert await sky_is_ours(bot, marathon) and "took down" not in post.content
    assert not [one for one in await kinds(bot.db) if "role_opted" in one]


async def test_a_member_key_one_person_wears_applies_the_rule(bot, cog):
    marathon, post = await member_rule_ready(bot, cog)
    nobody_else(bot, sky_wearing(RUNNER_R), Holder(KEEPER, [MEMBER_ROLE], "Keeper"))

    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE, 999999])

    assert not await sky_is_ours(bot, marathon) and "took down" in post.content


def the_world(bot):
    return [
        (one.id, one.content, len(one.edits), one.pinned, one.deleted) for one in every_post(bot)
    ]


async def shadow_ready(bot, cog, *roles):
    from functools import partial

    marathon, post = await member_rule_ready(bot, cog, *roles)
    bot.store.on_change(RULE_MODE_KEY, partial(announce.roles_changed, bot))
    await bot.store.set(GUILD, RULE_MODE_KEY, "shadow")
    return marathon, post


def test_the_member_rule_mode_ships_in_shadow():
    from black_bloc import settings_store

    kind, default, _help = settings_store.MARATHON_SETTINGS["marathon_member_rule_mode"]
    assert (kind, default) == ("enum", "shadow")
    assert settings_store.KEY_CHOICES["marathon_member_rule_mode"] == ("off", "shadow", "on")


async def test_in_shadow_the_member_rule_changes_nobody_and_lists_who_it_would_hold(bot, cog):
    marathon, post = await shadow_ready(bot, cog)
    world = the_world(bot)
    runs = [dict(one) for one in await cogmod.runs_of(bot.db, marathon["id"])]

    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE], by=FakeActor.id)
    await announce.role_rematch(bot, bot.guild)
    bot.guilds = [bot.guild]
    await announce.members_loaded(bot)

    assert await sky_is_ours(bot, marathon) and the_world(bot) == world
    assert [dict(one) for one in await cogmod.runs_of(bot.db, marathon["id"])] == runs
    assert not [one for one in await kinds(bot.db) if "role_opted" in one]
    assert (await kinds(bot.db)).count("marathon.would_hold_out") == 1
    noted = await details_of(bot.db, "marathon.would_hold_out")
    assert noted["members"] == [SKY] and noted["new"] == [SKY]
    state = await announce.member_rule_state(bot, bot.guild)
    assert state["mode"] == "shadow"
    assert [one["held_now"] for one in state["people"] if one["user_id"] == str(SKY)] == [False]
    assert [one["user_id"] for one in state["people"] if one["left_out"]] == [str(SKY)]


async def test_in_shadow_a_new_row_only_when_the_would_be_list_changes(bot, cog):
    _marathon, _post = await shadow_ready(bot, cog)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])

    wear(bot, sky_wearing(MEMBER_R))
    await announce.role_rematch(bot, bot.guild)
    wear(bot, sky_wearing())
    await announce.role_rematch(bot, bot.guild)

    found = [one for one in await kinds(bot.db) if one == "marathon.would_hold_out"]
    assert len(found) == 3
    assert (await details_of(bot.db, "marathon.would_hold_out"))["members"] == [SKY]


async def test_on_holds_and_back_to_shadow_the_timed_rule_keeps_its_own_hold(bot, cog):
    marathon, post = await shadow_ready(bot, cog, RUNNER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content

    await bot.store.set(GUILD, RULE_MODE_KEY, "on", by=FakeActor.id)
    world = the_world(bot)
    rows = len(await kinds(bot.db))
    await bot.store.set(GUILD, RULE_MODE_KEY, "shadow", by=FakeActor.id)

    assert not await sky_is_ours(bot, marathon) and the_world(bot) == world
    assert not [one for one in (await kinds(bot.db))[rows:] if "role_opted" in one]
    state = await announce.member_rule_state(bot, bot.guild)
    (sky,) = [one for one in state["people"] if one["user_id"] == str(SKY)]
    assert sky["left_out"] is True and sky["held_now"] is True
    from black_bloc.api.tools.optouts import marathon_chips

    assert [one for one, _chip in await marathon_chips(bot, bot.guild)] == [SKY]

    await bot.store.set(GUILD, RULE_MODE_KEY, "off", by=FakeActor.id)

    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "web.marathon.role_opted_in"))["members"] == [SKY]


async def test_back_to_shadow_lets_back_someone_only_the_new_rule_held(bot, cog):
    marathon, post = await shadow_ready(bot, cog)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon)

    await bot.store.set(GUILD, RULE_MODE_KEY, "on", by=FakeActor.id)

    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    assert (await details_of(bot.db, "web.marathon.role_opted_out"))["members"] == [SKY]

    await bot.store.set(GUILD, RULE_MODE_KEY, "shadow", by=FakeActor.id)

    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "web.marathon.role_opted_in"))["members"] == [SKY]


async def test_in_shadow_an_override_lets_a_timed_hold_back_and_clearing_it_holds_again(
    bot, cog
):
    marathon, post = await shadow_ready(bot, cog, RUNNER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content

    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content

    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, False)
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content


async def test_off_ignores_the_rule_and_keeps_an_opt_out_role(bot, cog):
    marathon, post = await shadow_ready(bot, cog, STAFF_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    await bot.store.set(GUILD, RULE_MODE_KEY, "on")
    assert not await sky_is_ours(bot, marathon)

    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    noted = (await kinds(bot.db)).count("marathon.would_hold_out")
    await bot.store.set(GUILD, RULE_MODE_KEY, "off")

    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    assert (await kinds(bot.db)).count("marathon.would_hold_out") == noted
    await bot.store.clear(GUILD, OPTOUT_KEY)
    assert await sky_is_ours(bot, marathon)


async def test_no_mode_change_brings_back_a_highlight_staff_took_down_by_hand(bot, cog):
    marathon, post = await shadow_ready(bot, cog, MEMBER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    await bot.store.set(GUILD, RULE_MODE_KEY, "on")
    await announce.set_opt_out(bot, bot.guild, FakeActor(), marathon, [SKY], True)
    assert await sky_is_ours(bot, marathon) and "took down" in post.content
    bare = sky_wearing()
    wear(bot, bare)
    await cog.on_member_update(sky_wearing(MEMBER_R), bare)
    assert not await sky_is_ours(bot, marathon)

    for mode in ("shadow", "off", "on", "off", "shadow"):
        await bot.store.set(GUILD, RULE_MODE_KEY, mode)
        assert "took down" in post.content, mode

    assert ma.opted_out(await fresh(bot, marathon)) == {SKY}


async def test_the_first_boot_in_shadow_keeps_a_hold_the_old_rule_stored(bot, cog):
    marathon, post = await member_rule_ready(bot, cog, RUNNER_R)
    await bot.store.set(GUILD, RULE_MODE_KEY, "shadow")
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    await cog.tick_once()
    before = list(await kinds(bot.db))
    world = the_world(bot)
    await bot.store.clear(GUILD, RULE_MODE_KEY)
    await read_due(bot, cog, marathon)
    bot.guilds = [bot.guild]

    await cog.on_ready()

    new = (await kinds(bot.db))[len(before):]
    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] is None and sky[mt.NOT_OURS_ID] == SKY and not mt.is_ours(row)
    assert "took down" in post.content and the_world(bot) == world
    assert new.count("marathon.fetched") == 1
    assert "marathon.role_opted_in" not in new and "marathon.role_opted_out" not in new
    noted = await details_of(bot.db, "marathon.would_hold_out")
    assert noted["members"] == [SKY] and noted["new"] == []


async def read_due(bot, cog, marathon):
    await cogmod.update_marathon(
        bot.db, marathon["id"], last_fetched_at=(cog.clock() - timedelta(days=2)).isoformat()
    )


async def test_a_schedule_read_at_ready_holds_a_non_member_out_logged_with_posts_following(
    bot, cog
):
    marathon, post = await member_rule_ready(bot, cog)
    bot.guild.chunked = False
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon)
    fetched = (await kinds(bot.db)).count("marathon.fetched")
    await read_due(bot, cog, marathon)
    bot.guilds = [bot.guild]
    bot.guild.chunked = True

    await cog.on_ready()

    assert (await kinds(bot.db)).count("marathon.fetched") == fetched + 1
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_out"))["members"] == [SKY]
    assert (await kinds(bot.db)).count("marathon.role_opted_out") == 1


async def test_a_schedule_read_lets_back_a_member_whose_update_was_missed_highlight_too(bot, cog):
    marathon, post = await member_rule_ready(bot, cog)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    bot.guilds = [bot.guild]
    wear(bot, sky_wearing(MEMBER_R))
    bot.guild.chunked = False
    await cog.on_member_update(sky_wearing(), sky_wearing(MEMBER_R))
    assert not await sky_is_ours(bot, marathon)
    bot.guild.chunked = True
    await read_due(bot, cog, marathon)

    await cog.tick_once()

    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_in"))["members"] == [SKY]


async def test_a_ready_before_the_member_list_loads_applies_the_rule_at_the_first_loaded_tick(
    bot, cog
):
    marathon, post = await member_rule_ready(bot, cog)
    bot.guild.chunked = False
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    bot.guilds = [bot.guild]

    await cog.on_ready()

    assert await sky_is_ours(bot, marathon) and cog.member_rule_waiting == {GUILD}
    await cog.tick_once()
    assert await sky_is_ours(bot, marathon) and cog.member_rule_waiting == {GUILD}

    bot.guild.chunked = True
    await cog.tick_once()

    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_out"))["members"] == [SKY]
    assert cog.member_rule_waiting == set()


async def test_staff_count_a_linked_leaver_as_baf_and_it_survives_a_rematch(bot, cog):
    marathon, post = await member_rule_ready(bot, cog, MEMBER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    wear(bot)
    await announce.role_rematch(bot, bot.guild)
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content
    rule = announce.baf_rule(bot, bot.guild, held=SKY)
    assert rule["move"] == "set"

    said = await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")

    assert said.ok
    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_in"))["members"] == [SKY]
    await announce.role_rematch(bot, bot.guild)
    bot.guilds = [bot.guild]
    await announce.members_loaded(bot)
    assert await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content

    back = await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, False)
    assert back.ok and not await sky_is_ours(bot, marathon) and "took down" in post.content


async def test_staff_count_a_paired_leaver_as_baf_and_it_survives_a_rematch(bot, cog):
    from functools import partial

    from tests.cogs.content.test_marathon_public import highlighted, ready

    bot.guild.roles = [SimpleNamespace(id=one, name=name) for one, name in (MEMBER_R, RUNNER_R)]
    marathon = await ready(bot, cog)
    paired = Holder(77, [MEMBER_ROLE], "Paired")
    wear(bot, sky_wearing(MEMBER_R), paired)
    await bot.store.set(GUILD, RULE_MODE_KEY, "on")
    bot.store.on_change(MEMBER_KEY, partial(announce.roles_changed, bot))
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    await pair_runner(bot, bot.guild, FakeActor(), marathon, "Sky", 77)
    post = the_highlight(await highlighted(bot, cog, await fresh(bot, marathon)))
    assert (await sky_on(bot, marathon))[1]["user_id"] == 77 and "took down" not in post.content

    wear(bot, sky_wearing(MEMBER_R))
    await cog.on_member_remove(paired)
    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] is None and sky[mt.NOT_OURS_ID] == 77 and "took down" in post.content
    assert announce.baf_rule(bot, bot.guild, held=77)["move"] == "set"

    said = await announce.set_baf_override(bot, bot.guild, FakeActor(), 77, True, reason="r")

    assert said.ok
    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] == 77 and mt.is_ours(row) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "marathon.role_opted_in"))["members"] == [77]
    await announce.role_rematch(bot, bot.guild)
    assert (await sky_on(bot, marathon))[1]["user_id"] == 77 and "took down" not in post.content
    stranger = await announce.set_baf_override(bot, bot.guild, FakeActor(), 4242, True, reason="r")
    assert not stranger.ok and stranger.code == "not_a_member"


async def test_the_first_read_of_a_marathon_logs_who_a_rule_holds_on_it_once(bot, cog):
    from tests.cogs.content.test_marathon_public import ready

    wear(bot, Holder(SKY, [STAFF_ROLE]))
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])

    marathon = await ready(bot, cog)

    assert (await sky_on(bot, marathon))[1][mt.NOT_OURS_ID] == SKY
    assert (await kinds(bot.db)).count("marathon.role_opted_out") == 1
    assert (await details_of(bot.db, "marathon.role_opted_out"))["members"] == [SKY]


async def pair_ready(bot, cog, mode):
    marathon, post = await member_rule_ready(bot, cog, MEMBER_R)
    wear(bot, sky_wearing(MEMBER_R), Holder(77, [], "Guest"))
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    await bot.store.set(GUILD, RULE_MODE_KEY, mode)
    assert await sky_is_ours(bot, marathon) and "took down" not in post.content
    return marathon, post


async def test_pairing_a_non_member_with_the_rule_on_holds_them_and_the_post_follows(bot, cog):
    from black_bloc.cogs.content.marathon import unpair_runner

    marathon, post = await pair_ready(bot, cog, "on")
    rows = len(await kinds(bot.db))

    done = await pair_runner(bot, bot.guild, FakeActor(), marathon, "Sky", 77, via="website")

    assert done.ok
    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] is None and sky[mt.NOT_OURS_ID] == 77 and "took down" in post.content
    new = (await kinds(bot.db))[rows:]
    assert new.count("web.marathon.role_opted_out") == 1
    assert (await details_of(bot.db, "web.marathon.role_opted_out"))["members"] == [77]

    (pairing,) = await cogmod.pairings_of(bot.db, GUILD)
    back = await unpair_runner(bot, bot.guild, FakeActor(), marathon, pairing, via="website")

    assert back.ok and await sky_is_ours(bot, marathon) and "**Super Metroid**" in post.content
    assert (await details_of(bot.db, "web.marathon.role_opted_in"))["members"] == [77]


async def test_pairing_a_non_member_in_shadow_changes_nothing_by_the_rule(bot, cog):
    marathon, post = await pair_ready(bot, cog, "shadow")
    rows = len(await kinds(bot.db))

    done = await pair_runner(bot, bot.guild, FakeActor(), marathon, "Sky", 77)

    assert done.ok
    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] == 77 and mt.NOT_OURS_ID not in sky and mt.is_ours(row)
    assert not [one for one in (await kinds(bot.db))[rows:] if "role_opted" in one]
    assert "took down" not in post.content


@pytest.mark.parametrize("mode", ["on", "shadow"])
async def test_marking_a_baf_name_runs_the_rules_follow_up(bot, cog, mode):
    from black_bloc.cogs.content.marathon_baf_names import mark_baf_name

    marathon, post = await member_rule_ready(bot, cog)
    bot.guild.chunked = False
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    await bot.store.set(GUILD, RULE_MODE_KEY, mode)
    bot.guild.chunked = True
    assert await sky_is_ours(bot, marathon)
    world = the_world(bot)

    done = await mark_baf_name(bot, bot.guild, FakeActor(), marathon, "Nobody Here", via="website")

    assert done.ok
    if mode == "on":
        assert not await sky_is_ours(bot, marathon) and "took down" in post.content
        assert (await details_of(bot.db, "web.marathon.role_opted_out"))["members"] == [SKY]
    else:
        assert await sky_is_ours(bot, marathon) and the_world(bot) == world
        assert not [one for one in await kinds(bot.db) if "role_opted" in one]


# --- shadow is main's timed rule, person by person (member-role-universal, round three) -------

GUEST = 77
RAID_ROLE = 6500
RAID_R = (RAID_ROLE, "Raid")
MODES = ["shadow", "on"]


async def every_run(bot):
    found = []
    for listed in await cogmod.list_marathons(bot.db, GUILD):
        found.extend(dict(one) for one in await cogmod.runs_of(bot.db, listed["id"]))
    return found


async def footprint(bot):
    marathons = [dict(one) for one in await cogmod.list_marathons(bot.db, GUILD)]
    return the_world(bot), await every_run(bot), marathons


@pytest.fixture
def noted_only(bot, monkeypatch):
    """Every would-be note leaves every post, run and marathon exactly as it found them."""
    real = announce.note_would_hold
    calls = []

    async def checked(bot, guild):
        before = await footprint(bot)
        await real(bot, guild)
        assert await footprint(bot) == before
        calls.append(guild.id)

    monkeypatch.setattr(announce, "note_would_hold", checked)
    return calls


async def standing(bot):
    found = {}
    for row in await every_run(bot):
        for one in mt.people_of(row):
            spot = (row["game"], one["name"], one["part"])
            if one.get(mt.NOT_OURS_ID):
                found[spot] = ("held", int(one[mt.NOT_OURS_ID]))
            elif one.get("user_id") and not mt.is_generic(one["user_id"]):
                found[spot] = ("baf", int(one["user_id"]))
    return found


def wears(member, role_ids):
    return bool({int(role.id) for role in member.roles} & set(role_ids))


async def main_holds(bot, user_id):
    """main's rule written out: an opt-out role not excused, or a timed role and no Member role,
    for someone in the server staff do not count in."""
    from black_bloc import timed_roles

    member = bot.guild.get_member(user_id)
    if member is None or user_id in await announce.baf_overrides(bot.db):
        return False
    optout = bot.store.get(GUILD, OPTOUT_KEY) or []
    excused = bot.store.get(GUILD, EXCEPT_KEY) or []
    if wears(member, optout) and not wears(member, excused):
        return True
    members = bot.store.get(GUILD, MEMBER_KEY) or []
    timed = await timed_roles.role_ids(bot.db, GUILD)
    return bool(members) and wears(member, timed) and not wears(member, members)


async def on_holds(bot, user_id):
    """The new rule written out: not a Member, or gone, unless staff count them in."""
    member = bot.guild.get_member(user_id)
    if user_id in await announce.baf_overrides(bot.db):
        return False
    if member is None:
        return True
    optout = bot.store.get(GUILD, OPTOUT_KEY) or []
    excused = bot.store.get(GUILD, EXCEPT_KEY) or []
    if wears(member, optout) and not wears(member, excused):
        return True
    return not wears(member, bot.store.get(GUILD, MEMBER_KEY) or [])


async def agrees(bot, mode):
    rule = main_holds if mode == "shadow" else on_holds
    found = await standing(bot)
    wanted = {
        spot: ("held" if await rule(bot, user_id) else "baf", user_id)
        for spot, (_was, user_id) in found.items()
    }
    assert found == wanted
    return found


async def held_first(bot, cog, mode, *roles):
    """The Member rule acted with the mode on, then the mode under test took over."""
    from functools import partial

    marathon, post = await member_rule_ready(bot, cog, *roles)
    bot.store.on_change(RULE_MODE_KEY, partial(announce.roles_changed, bot))
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    await bot.store.set(GUILD, RULE_MODE_KEY, mode)
    await agrees(bot, mode)
    return marathon, post


def sky_spot(found):
    (one,) = [value for spot, value in found.items() if spot[0] == "Super Metroid"]
    return one


def shows(post, held):
    return ("took down" in post.content) is held


@pytest.mark.parametrize("mode", MODES)
async def test_main_rule_first_boot_with_a_due_read_changes_nobody(bot, cog, noted_only, mode):
    marathon, post = await held_first(bot, cog, mode, RUNNER_R)
    await cog.tick_once()
    world = the_world(bot)
    rows = len(await kinds(bot.db))
    await read_due(bot, cog, marathon)
    bot.guilds = [bot.guild]

    await cog.on_ready()

    assert sky_spot(await agrees(bot, mode)) == ("held", SKY)
    assert the_world(bot) == world and shows(post, True)
    new = (await kinds(bot.db))[rows:]
    assert "marathon.fetched" in new and not [one for one in new if "role_opted" in one]
    assert noted_only


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("roles", [(RUNNER_R,), ()])
async def test_main_rule_a_new_run_naming_a_held_person(bot, cog, noted_only, mode, roles):
    from tests.cogs.content.test_marathon import SCHEDULE

    marathon, post = await held_first(bot, cog, mode, *roles)
    cog.client.runs_given = [
        *SCHEDULE,
        a_run(9, 600, game="Brand New Game", people=(SKY_RUNS,)),
    ]
    await read_due(bot, cog, marathon)

    await cog.tick_once()

    found = await agrees(bot, mode)
    added = found[("Brand New Game", "Sky", "runner")]
    assert added == (("held" if roles or mode == "on" else "baf"), SKY)
    assert shows(post, added[0] == "held")


@pytest.mark.parametrize("mode", MODES)
async def test_main_rule_a_pairing_removed_and_made_again(bot, cog, noted_only, mode):
    from black_bloc.cogs.content.marathon import unpair_runner

    marathon, post = await held_first(bot, cog, "on", MEMBER_R)
    wear(bot, sky_wearing(MEMBER_R), Holder(GUEST, [TIMED_ROLE], "Guest"))
    await pair_runner(bot, bot.guild, FakeActor(), marathon, "Sky", GUEST)
    assert sky_spot(await agrees(bot, "on")) == ("held", GUEST)
    (pairing,) = await cogmod.pairings_of(bot.db, GUILD)
    await unpair_runner(bot, bot.guild, FakeActor(), marathon, pairing)
    assert sky_spot(await agrees(bot, "on")) == ("baf", SKY)
    await bot.store.set(GUILD, RULE_MODE_KEY, mode)

    await pair_runner(bot, bot.guild, FakeActor(), await fresh(bot, marathon), "Sky", GUEST)

    assert sky_spot(await agrees(bot, mode)) == ("held", GUEST)
    assert shows(post, True)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("roles", [(RUNNER_R,), (MEMBER_R,), ()])
async def test_main_rule_a_fresh_match_through_hotfix_and_the_runs_import(
    bot, cog, noted_only, mode, roles
):
    from datetime import date

    from black_bloc import baf_runs
    from black_bloc.cogs.content.marathon_feeds import people_on_blocks
    from black_bloc.marathon_hotfix import Block
    from black_bloc.marathon_sources import Person

    await held_first(bot, cog, mode, *roles)
    await bot.store.set(GUILD, "marathon_hotfix_track_people", True)
    day = date(2027, 1, 5)
    block = Block("Show", "show", day, day, (a_run(9, 600, game="Fresh", people=(SKY_RUNS,)),))
    wanted = await (main_holds if mode == "shadow" else on_holds)(bot, SKY)

    (hotfix,) = (await people_on_blocks(bot, bot.guild, [block]))[block.ref]
    (imported,) = (await baf_runs._matcher(bot, bot.guild))([Person(*SKY_RUNS)])

    for person in (hotfix, imported):
        assert (person["user_id"] is None) is wanted
        assert (person.get(mt.NOT_OURS_ID) == SKY) is wanted


@pytest.mark.parametrize("mode", MODES)
async def test_main_rule_the_first_read_of_a_new_marathon(bot, cog, noted_only, mode):
    from black_bloc import timed_roles
    from tests.cogs.content.test_marathon_public import ready

    bot.guild.roles = [SimpleNamespace(id=one, name=name) for one, name in (MEMBER_R, RUNNER_R)]
    await timed_roles.add(bot.db, GUILD, TIMED_ROLE, "Runner")
    wear(bot, sky_wearing(RUNNER_R))
    await bot.store.set(GUILD, RULE_MODE_KEY, mode)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])

    await ready(bot, cog)

    assert sky_spot(await agrees(bot, mode)) == ("held", SKY)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("person", [("Sky!", "skyruns", "runner"), ("Sky", "skyruns", "host")])
async def test_main_rule_a_respelled_name_or_a_changed_part(bot, cog, noted_only, mode, person):
    from tests.cogs.content.test_marathon import SCHEDULE

    marathon, post = await held_first(bot, cog, mode, RUNNER_R)
    await bot.store.set(GUILD, "marathon_match_hosts", True)
    cog.client.runs_given = [
        a_run(3, 30, game="Super Metroid", people=(person,)) if one is SCHEDULE[2] else one
        for one in SCHEDULE
    ]
    await read_due(bot, cog, marathon)

    await cog.tick_once()

    found = await agrees(bot, mode)
    assert found[("Super Metroid", person[0], person[2])] == ("held", SKY)


@pytest.mark.parametrize("mode", MODES)
async def test_main_rule_the_timed_list_and_a_timed_role_move(bot, cog, noted_only, mode):
    from black_bloc import timed_roles

    marathon, post = await held_first(bot, cog, mode, RAID_R)
    in_shadow = mode == "shadow"
    assert sky_spot(await agrees(bot, mode))[0] == ("baf" if in_shadow else "held")

    await timed_roles.add(bot.db, GUILD, RAID_ROLE, "Raid")
    await announce.timed_list_changed(bot, bot.guild, via="discord")
    assert sky_spot(await agrees(bot, mode))[0] == "held" and shows(post, True)

    await timed_roles.remove(bot.db, GUILD, RAID_ROLE)
    await announce.timed_list_changed(bot, bot.guild, via="discord")
    assert sky_spot(await agrees(bot, mode))[0] == ("baf" if in_shadow else "held")
    assert shows(post, not in_shadow)

    bare, timed = sky_wearing(), sky_wearing(RUNNER_R)
    wear(bot, timed)
    await cog.on_member_update(bare, timed)
    assert sky_spot(await agrees(bot, mode))[0] == "held" and shows(post, True)

    wear(bot, bare)
    await cog.on_member_update(timed, bare)
    assert sky_spot(await agrees(bot, mode))[0] == ("baf" if in_shadow else "held")
    assert shows(post, not in_shadow)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("roles", [(RUNNER_R,), ()])
async def test_main_rule_a_member_role_gained_and_lost(bot, cog, noted_only, mode, roles):
    marathon, post = await held_first(bot, cog, mode, *roles)
    was = sky_spot(await agrees(bot, mode))[0]
    without, member = sky_wearing(*roles), sky_wearing(*roles, MEMBER_R)

    wear(bot, member)
    await cog.on_member_update(without, member)
    assert sky_spot(await agrees(bot, mode))[0] == "baf" and shows(post, False)

    wear(bot, without)
    await cog.on_member_update(member, without)
    assert sky_spot(await agrees(bot, mode))[0] == was and shows(post, was == "held")


@pytest.mark.parametrize("mode", MODES)
async def test_main_rule_an_override_set_then_cleared(bot, cog, noted_only, mode):
    marathon, post = await held_first(bot, cog, mode, RUNNER_R)

    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, True, reason="r")
    assert sky_spot(await agrees(bot, mode)) == ("baf", SKY) and shows(post, False)

    await announce.set_baf_override(bot, bot.guild, FakeActor(), SKY, False)
    assert sky_spot(await agrees(bot, mode)) == ("held", SKY) and shows(post, True)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("roles", [(RUNNER_R,), ()])
async def test_main_rule_an_opt_out_holder_dropping_the_opt_out_role(
    bot, cog, noted_only, mode, roles
):
    marathon, post = await held_first(bot, cog, mode, STAFF_R, *roles)
    await bot.store.set(GUILD, OPTOUT_KEY, [STAFF_ROLE])
    assert sky_spot(await agrees(bot, mode))[0] == "held"
    before, after = sky_wearing(STAFF_R, *roles), sky_wearing(*roles)

    wear(bot, after)
    await cog.on_member_update(before, after)

    held = bool(roles) or mode == "on"
    assert sky_spot(await agrees(bot, mode))[0] == ("held" if held else "baf")
    assert shows(post, held)


@pytest.mark.parametrize("mode", MODES)
async def test_main_rule_a_paired_person_who_left(bot, cog, noted_only, mode):
    marathon, post = await held_first(bot, cog, mode, MEMBER_R)
    paired = Holder(GUEST, [MEMBER_ROLE], "Paired")
    wear(bot, sky_wearing(MEMBER_R), paired)
    await pair_runner(bot, bot.guild, FakeActor(), marathon, "Sky", GUEST)
    assert sky_spot(await agrees(bot, mode)) == ("baf", GUEST)

    wear(bot, sky_wearing(MEMBER_R))
    await cog.on_member_remove(paired)
    await read_due(bot, cog, marathon)
    await cog.tick_once()

    left = sky_spot(await agrees(bot, mode))
    assert left == (("baf" if mode == "shadow" else "held"), GUEST)
    assert shows(post, mode == "on")


@pytest.mark.parametrize("mode", MODES)
async def test_main_rule_an_unloaded_member_list_changes_nobody(bot, cog, noted_only, mode):
    marathon, post = await held_first(bot, cog, mode, RUNNER_R)
    await cog.tick_once()
    before = await standing(bot)
    world = the_world(bot)
    bot.guild.members = [one for one in bot.guild.members if one.id != SKY]
    bot.guild.chunked = False
    await read_due(bot, cog, marathon)
    bot.guilds = [bot.guild]

    await cog.on_ready()

    assert await standing(bot) == before and the_world(bot) == world
    assert sky_spot(before) == ("held", SKY)


async def test_a_read_completes_when_the_rules_follow_up_raises(bot, cog, monkeypatch):
    marathon, post = await member_rule_ready(bot, cog)
    bot.guild.chunked = False
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    assert await sky_is_ours(bot, marathon)
    fetched = (await kinds(bot.db)).count("marathon.fetched")

    async def broken(*args, **kwargs):
        raise RuntimeError("discord went away")

    monkeypatch.setattr(announce, "followed", broken)
    bot.guild.chunked = True
    await read_due(bot, cog, marathon)

    await cog.tick_once()

    assert (await kinds(bot.db)).count("marathon.fetched") == fetched + 1
    assert not await sky_is_ours(bot, marathon)
    assert (await details_of(bot.db, "marathon.role_opted_out"))["members"] == [SKY]
    assert (await fresh(bot, marathon))["last_fetch_ok"] == 1


async def test_in_shadow_unpairing_a_held_person_leaves_their_highlight_down_as_on_main(bot, cog):
    from black_bloc.cogs.content.marathon import unpair_runner

    marathon, post = await shadow_ready(bot, cog, MEMBER_R)
    wear(bot, sky_wearing(MEMBER_R), Holder(GUEST, [TIMED_ROLE], "Guest"))
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    rows = len(await kinds(bot.db))

    await pair_runner(bot, bot.guild, FakeActor(), marathon, "Sky", GUEST)
    assert sky_spot(await agrees(bot, "shadow")) == ("held", GUEST)
    assert "took down" in post.content
    (pairing,) = await cogmod.pairings_of(bot.db, GUILD)
    await unpair_runner(bot, bot.guild, FakeActor(), marathon, pairing)

    row, sky = await sky_on(bot, marathon)
    assert sky["user_id"] == SKY and mt.is_ours(row) and row["public_removed"] == 1
    assert "took down" in post.content
    new = (await kinds(bot.db))[rows:]
    assert not [one for one in new if "role_opted" in one or "highlight_restored" in one]


@pytest.fixture
def note_breaks(monkeypatch):
    tried = []

    async def broken(bot, guild):
        tried.append(guild.id)
        raise RuntimeError("the log went away")

    monkeypatch.setattr(announce, "note_would_hold", broken)
    return tried


async def test_a_read_and_the_next_marathon_go_on_when_the_would_be_note_raises(
    bot, cog, note_breaks
):
    from black_bloc.cogs.content.marathon import create_marathon
    from tests.cogs.content.test_marathon import tracked

    marathon, post = await shadow_ready(bot, cog, RUNNER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    made = await create_marathon(
        bot, bot.guild, FakeActor(), name="Second", url="https://gamesdonequick.com/schedule/75"
    )
    assert made.ok, made.message
    other = await tracked(bot, made.value)
    for one in (marathon, other):
        await read_due(bot, cog, one)
    fetched = (await kinds(bot.db)).count("marathon.fetched")
    note_breaks.clear()

    await cog.tick_once()

    assert note_breaks
    assert (await kinds(bot.db)).count("marathon.fetched") == fetched + 2
    for one in (marathon, other):
        assert (await fresh(bot, one))["last_fetched_at"] == NOW.isoformat()
    assert not await sky_is_ours(bot, marathon) and "took down" in post.content


@pytest.mark.parametrize("site", ["member_role_move", "member_left", "ready"])
async def test_every_other_would_be_note_is_guarded(bot, cog, note_breaks, site):
    marathon, _post = await shadow_ready(bot, cog, MEMBER_R)
    await bot.store.set(GUILD, MEMBER_KEY, [MEMBER_ROLE])
    note_breaks.clear()
    bot.guilds = [bot.guild]

    if site == "member_role_move":
        member, bare = sky_wearing(MEMBER_R), sky_wearing()
        wear(bot, bare)
        await cog.on_member_update(member, bare)
    elif site == "member_left":
        leaving = sky_wearing(MEMBER_R)
        leaving.guild = bot.guild
        wear(bot)
        await cog.on_member_remove(leaving)
    else:
        await announce.members_loaded(bot)

    assert note_breaks == [GUILD]
    assert await sky_is_ours(bot, marathon)
