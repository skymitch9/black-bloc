# ruff: noqa: F401, F811
from __future__ import annotations

import asyncio

from black_bloc import brackets_moves as moves
from black_bloc import brackets_people as people
from black_bloc import brackets_sets as sets
from black_bloc import brackets_store as store_
from black_bloc import brackets_thread as thread_
from black_bloc import brackets_told as told_
from tests.test_brackets_moves import ADA, BEA, CY, GUILD, TO, entrant_id, rows, who
from tests.test_brackets_thread import bot, created, guild, mode, moved, running

RECORDED = (
    "Tess recorded W1-1 in **Knuck Up 12**: W1-1 is final: {winner} wins {score}. Think it is "
    "wrong? Ask an organiser: they can reset or correct it from the set's card in the tournament "
    "thread or on the Brackets page."
)
CHANGED = (
    "Tess changed W1-1 in **Knuck Up 12**: W1-1 is final: {winner} wins {score}. Before that: "
    "W1-1 is final: {was} Think it is wrong? Ask an organiser: they can reset or correct it from "
    "the set's card in the tournament thread or on the Brackets page."
)


async def live_set(bot, guild):
    await mode(bot, "on")
    return await running(bot, guild, ADA, BEA, format="single", best_of_finals=3)


async def reported(bot, guild, tid, a, b, actor=TO):
    outcome = await sets.report(bot, guild, who(guild, actor), tid, "W1-1", a, b)
    assert outcome.ok, outcome.message
    await thread_.tell_report(bot, guild, outcome, who(guild, actor))
    return outcome


def dms(guild, user_id):
    return guild.get_member(user_id).dms


async def test_an_organisers_report_tells_both_players_who_recorded_what_and_how_to_dispute(
    bot, guild
):
    tid = await live_set(bot, guild)

    await reported(bot, guild, tid, 2, 1)

    wanted = RECORDED.format(winner="Ada", score="2–1")
    assert dms(guild, ADA) == [wanted]
    assert dms(guild, BEA) == [wanted]
    assert dms(guild, TO) == []


async def test_the_same_result_reported_twice_is_told_once(bot, guild):
    tid = await live_set(bot, guild)

    await reported(bot, guild, tid, 2, 1)
    again = await reported(bot, guild, tid, 2, 1)

    assert again.notice is None
    assert len(dms(guild, ADA)) == 1 and len(dms(guild, BEA)) == 1


async def test_two_identical_reports_at_once_are_told_once(bot, guild):
    tid = await live_set(bot, guild)

    await asyncio.gather(reported(bot, guild, tid, 2, 1), reported(bot, guild, tid, 2, 1))

    assert len(dms(guild, ADA)) == 1 and len(dms(guild, BEA)) == 1


async def test_an_undo_then_a_different_result_says_it_changed(bot, guild):
    tid = await live_set(bot, guild)
    await reported(bot, guild, tid, 2, 1)
    await moved(bot, guild, tid, sets.reset, "W1-1")

    await reported(bot, guild, tid, 0, 2)

    changed = CHANGED.format(winner="Bea", score="2–0", was="Ada wins 2–1.")
    assert dms(guild, ADA)[-1] == changed
    assert dms(guild, BEA)[-1] == changed
    assert len(dms(guild, ADA)) == 2


async def test_an_undo_then_the_same_result_is_a_new_decision_told_once_more(bot, guild):
    tid = await live_set(bot, guild)
    await reported(bot, guild, tid, 2, 1)
    await moved(bot, guild, tid, sets.reset, "W1-1")

    await reported(bot, guild, tid, 2, 1)
    await reported(bot, guild, tid, 2, 1)

    wanted = RECORDED.format(winner="Ada", score="2–1")
    assert dms(guild, ADA) == [wanted, wanted]


async def test_a_report_that_flips_a_reported_result_says_what_it_was(bot, guild):
    tid = await live_set(bot, guild)
    await reported(bot, guild, tid, 2, 1)

    await reported(bot, guild, tid, 1, 2)

    assert dms(guild, BEA)[-1] == CHANGED.format(winner="Bea", score="2–1", was="Ada wins 2–1.")


async def test_a_report_over_a_result_the_players_confirmed_says_what_it_was(bot, guild):
    tid = await live_set(bot, guild)
    await moved(bot, guild, tid, sets.report, "W1-1", 2, 0, actor=ADA)
    await moved(bot, guild, tid, sets.confirm_report, "W1-1", actor=BEA)

    await reported(bot, guild, tid, 0, 2)

    assert dms(guild, ADA) == [CHANGED.format(winner="Bea", score="2–0", was="Ada wins 2–0.")]


async def test_a_player_reporting_their_own_set_is_never_told_about_it(bot, guild):
    tid = await live_set(bot, guild)

    outcome = await reported(bot, guild, tid, 2, 1, actor=ADA)
    await moved(bot, guild, tid, sets.confirm_report, "W1-1", actor=BEA)

    assert outcome.notice is None
    assert dms(guild, ADA) == [] and dms(guild, BEA) == []


async def test_switched_off_nobody_is_told_and_nothing_is_marked(bot, guild):
    tid = await live_set(bot, guild)
    await bot.store.set(GUILD, "brackets_report_dm", False)

    outcome = await reported(bot, guild, tid, 2, 1)

    assert outcome.notice is None
    assert dms(guild, ADA) == [] and dms(guild, BEA) == []
    assert await store_.told(bot.db, tid, "W1-1") is None


async def test_in_shadow_the_dm_is_only_logged_and_still_counts_as_told(bot, guild):
    tid = await running(bot, guild, ADA, BEA, format="single", best_of_finals=3)

    await reported(bot, guild, tid, 2, 1)
    await reported(bot, guild, tid, 2, 1)

    assert dms(guild, ADA) == [] and dms(guild, BEA) == []
    would = [
        (target, details["dm"])
        for kind, _, target, details in await rows(bot.db)
        if kind == "brackets.would_dm"
    ]
    assert would == [(ADA, told_.REPORTED), (BEA, told_.REPORTED)]


async def test_shut_dms_are_one_row_each_and_a_retry_of_the_same_result_sends_nothing(bot, guild):
    tid = await live_set(bot, guild)
    guild.get_member(BEA).closed = True

    await reported(bot, guild, tid, 2, 1)
    await reported(bot, guild, tid, 2, 1)

    failed = [
        (target, details["dm"])
        for kind, _, target, details in await rows(bot.db)
        if kind == "brackets.dm_failed"
    ]
    assert failed == [(BEA, told_.REPORTED)]
    assert len(dms(guild, ADA)) == 1


async def test_a_guest_is_never_told_and_the_member_beside_them_is(bot, guild):
    await mode(bot, "on")
    tid = await created(bot, guild, format="single", best_of_finals=3)
    await moved(bot, guild, tid, moves.open_signups)
    await moved(bot, guild, tid, people.join, actor=ADA)
    await moved(bot, guild, tid, people.add_entrant, name="Remy")
    await moved(bot, guild, tid, moves.close_signups)
    await moved(bot, guild, tid, moves.start)

    outcome = await reported(bot, guild, tid, 2, 0)

    assert outcome.notice["users"] == [ADA]
    assert len(dms(guild, ADA)) == 1


async def test_an_unreadable_mark_is_read_as_never_told(bot, guild):
    tid = await live_set(bot, guild)
    await store_.set_told(bot.db, tid, "W1-1", "{not json")

    outcome = await reported(bot, guild, tid, 2, 1)

    assert outcome.notice["dm"] == told_.REPORTED


async def test_a_dm_that_cannot_be_worked_out_never_undoes_the_result(bot, guild, monkeypatch):
    tid = await live_set(bot, guild)

    async def broken(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(told_, "claimed", broken)
    outcome = await reported(bot, guild, tid, 2, 1)

    assert outcome.ok and outcome.notice is None
    current = await store_.bracket(bot.db, await store_.tournament(bot.db, GUILD, tid))
    assert current.matches["W1-1"].state == "complete"
    assert dms(guild, ADA) == []


def said_for(template, key, **parts):
    return template.replace("W1-1", key).format(**parts)


async def reported_set(bot, guild, tid, key, a, b, actor=TO):
    outcome = await sets.report(bot, guild, who(guild, actor), tid, key, a, b)
    assert outcome.ok, outcome.message
    await thread_.tell_report(bot, guild, outcome, who(guild, actor))
    return outcome


async def test_a_correction_that_reseats_a_later_set_never_tells_its_new_players_about_the_old_game(
    bot, guild
):
    await mode(bot, "on")
    tid = await running(bot, guild, ADA, BEA, CY, 40, format="single", best_of=3, best_of_finals=5)
    current = await store_.bracket(bot.db, await store_.tournament(bot.db, GUILD, tid))
    seats = {key: (one.slot_a, one.slot_b) for key, one in current.matches.items()}
    ada, bea = (await entrant_id(bot, tid, ADA)), (await entrant_id(bot, tid, BEA))
    cy, p40 = (await entrant_id(bot, tid, CY)), (await entrant_id(bot, tid, 40))
    assert set(seats["W1-1"]) == {ada, p40} and set(seats["W1-2"]) == {bea, cy}

    await reported_set(bot, guild, tid, "W1-1", *score_for(seats["W1-1"], ada, 2, 0))
    await reported_set(bot, guild, tid, "W1-2", *score_for(seats["W1-2"], bea, 2, 0))
    final = await store_.bracket(bot.db, await store_.tournament(bot.db, GUILD, tid))
    w21 = (final.matches["W2-1"].slot_a, final.matches["W2-1"].slot_b)
    await reported_set(bot, guild, tid, "W2-1", *score_for(w21, ada, 3, 1))
    await reported_set(bot, guild, tid, "W1-1", *score_for(seats["W1-1"], p40, 2, 0))
    reseated = await store_.bracket(bot.db, await store_.tournament(bot.db, GUILD, tid))
    w21 = (reseated.matches["W2-1"].slot_a, reseated.matches["W2-1"].slot_b)
    assert set(w21) == {p40, bea}
    ada_before = list(dms(guild, ADA))

    await reported_set(bot, guild, tid, "W2-1", *score_for(w21, bea, 3, 0))

    wanted = said_for(RECORDED, "W2-1", winner="Bea", score="3–0")
    assert dms(guild, 40)[-1] == wanted
    assert dms(guild, BEA)[-1] == wanted
    assert dms(guild, ADA) == ada_before


def score_for(seats, winner, high, low):
    return (high, low) if seats[0] == winner else (low, high)


async def test_a_result_the_players_confirmed_between_two_resets_is_what_it_changed_from(
    bot, guild
):
    tid = await live_set(bot, guild)
    await reported(bot, guild, tid, 2, 1)
    await moved(bot, guild, tid, sets.reset, "W1-1")
    await moved(bot, guild, tid, sets.report, "W1-1", 0, 2, actor=BEA)
    await moved(bot, guild, tid, sets.confirm_report, "W1-1", actor=ADA)
    await moved(bot, guild, tid, sets.reset, "W1-1")

    await reported(bot, guild, tid, 2, 0)

    changed = CHANGED.format(winner="Ada", score="2–0", was="Bea wins 2–0.")
    assert dms(guild, ADA)[-1] == changed
    assert dms(guild, BEA)[-1] == changed


async def test_a_decide_then_a_reset_then_the_same_result_is_one_more_recorded(bot, guild):
    tid = await live_set(bot, guild)
    await reported(bot, guild, tid, 2, 1)
    await moved(bot, guild, tid, sets.override, "W1-1", winner="b", score_a=0, score_b=2)
    await moved(bot, guild, tid, sets.reset, "W1-1")

    await reported(bot, guild, tid, 0, 2)

    wanted = RECORDED.format(winner="Bea", score="2–0")
    assert dms(guild, ADA)[-1] == wanted
    assert dms(guild, BEA)[-1] == wanted
    assert len(dms(guild, ADA)) == 2
