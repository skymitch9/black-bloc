import json
import re
from types import SimpleNamespace

import pytest

from black_bloc import marathon_announce as ma

SKY = {"name": "Sky", "user_id": 9001, "login": "skyruns", "part": "runner"}
RIVET = {"name": "Rivet", "user_id": 9002, "login": None, "part": "runner"}


def test_the_switch_follows_the_setting_until_the_marathon_says_otherwise():
    assert ma.announces({"announcements": None}, True)
    assert not ma.announces({"announcements": None}, False)
    assert not ma.announces({"announcements": 0}, True)
    assert ma.announces({"announcements": 1}, False)
    assert ma.announces({}, True)


def test_the_opt_outs_read_back_as_ids_and_a_bad_column_reads_as_nobody():
    assert ma.opted_out({ma.OPTED: ma.dump([9002, "9001", 9001])}) == {9001, 9002}
    assert ma.opted_out({ma.OPTED: "not json"}) == set()
    assert ma.opted_out({ma.OPTED: json.dumps(["x", 5])}) == {5}
    assert ma.opted_out({}) == set()


def test_toggling_adds_or_takes_away_only_the_people_named():
    assert ma.toggled({1}, [2, 3], True) == {1, 2, 3}
    assert ma.toggled({1, 2}, [2], False) == {1}


def out(*ids):
    return ma.Policy(opted=frozenset(ids))


def test_a_runs_public_names_leave_out_whoever_opted_out():
    row = {"people": json.dumps([SKY, RIVET, {"name": "Nobody", "part": "runner"}])}
    assert [one["user_id"] for one in ma.run_people(row, ma.Policy())] == [9001, 9002]
    assert [one["user_id"] for one in ma.run_people(row, out(9001))] == [9002]
    assert ma.run_people(row, out(9001, 9002)) == []
    assert ma.all_out([9001, 9002], {9001, 9002}) and not ma.all_out([9001, 9002], {9001})
    assert not ma.all_out([], {9001})


@pytest.mark.parametrize(
    ("given", "wanted"),
    [
        (True, True),
        ("out", True),
        ("optout", True),
        ("remove", True),
        (False, False),
        ("in", False),
        ("optin", False),
        ("post", False),
        ("maybe", None),
        (None, None),
    ],
)
def test_a_move_word_is_out_or_in(given, wanted):
    assert ma.clean_opt(given) is wanted


# --- announce overrides: the decision, one run at a time ----------------------------------------

HOSTING = {"name": "anarchy", "user_id": 8101, "login": "anarchyasf", "part": "host"}
QUIET_HOST = HOSTING | {"counts": False}
LABELS = {
    ma.IN: "Announce {name}",
    ma.OUT: "Don't announce {name}",
    ma.DEFAULT: "{name}: back to the default",
    ma.PLAIN: "No @ for {name}",
    ma.MENTION: "@ {name} again",
}
STATE_WORDS = {
    "line": "{name}: {state} — {why}{plain}",
    "yes": "announced",
    "no": "not announced",
    ma.PLAIN: " · no @",
    ma.WHY_DEFAULT: "the default",
    ma.WHY_RUN: "set for this run",
    ma.WHY_MARATHON: "opted out of the marathon",
    ma.WHY_RUNNERS_OFF: "runners are off",
    ma.WHY_HOSTS_OFF: "hosts are off",
}

# the part, Runner announcements, Host announcements, opted out, the run's answer -> (yes, why)
TRUTH = [
    (ma.RUNNER, False, False, False, None, (False, ma.WHY_RUNNERS_OFF)),
    (ma.RUNNER, False, False, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, False, False, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.RUNNER, False, False, True, None, (False, ma.WHY_MARATHON)),
    (ma.RUNNER, False, False, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, False, False, True, ma.OUT, (False, ma.WHY_RUN)),
    (ma.RUNNER, False, True, False, None, (False, ma.WHY_RUNNERS_OFF)),
    (ma.RUNNER, False, True, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, False, True, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.RUNNER, False, True, True, None, (False, ma.WHY_MARATHON)),
    (ma.RUNNER, False, True, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, False, True, True, ma.OUT, (False, ma.WHY_RUN)),
    (ma.RUNNER, True, False, False, None, (True, ma.WHY_DEFAULT)),
    (ma.RUNNER, True, False, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, True, False, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.RUNNER, True, False, True, None, (False, ma.WHY_MARATHON)),
    (ma.RUNNER, True, False, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, True, False, True, ma.OUT, (False, ma.WHY_RUN)),
    (ma.RUNNER, True, True, False, None, (True, ma.WHY_DEFAULT)),
    (ma.RUNNER, True, True, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, True, True, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.RUNNER, True, True, True, None, (False, ma.WHY_MARATHON)),
    (ma.RUNNER, True, True, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.RUNNER, True, True, True, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, False, False, False, None, (False, ma.WHY_HOSTS_OFF)),
    (ma.HOST, False, False, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, False, False, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, False, False, True, None, (False, ma.WHY_MARATHON)),
    (ma.HOST, False, False, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, False, False, True, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, False, True, False, None, (True, ma.WHY_DEFAULT)),
    (ma.HOST, False, True, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, False, True, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, False, True, True, None, (False, ma.WHY_MARATHON)),
    (ma.HOST, False, True, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, False, True, True, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, True, False, False, None, (False, ma.WHY_HOSTS_OFF)),
    (ma.HOST, True, False, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, True, False, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, True, False, True, None, (False, ma.WHY_MARATHON)),
    (ma.HOST, True, False, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, True, False, True, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, True, True, False, None, (True, ma.WHY_DEFAULT)),
    (ma.HOST, True, True, False, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, True, True, False, ma.OUT, (False, ma.WHY_RUN)),
    (ma.HOST, True, True, True, None, (False, ma.WHY_MARATHON)),
    (ma.HOST, True, True, True, ma.IN, (True, ma.WHY_RUN)),
    (ma.HOST, True, True, True, ma.OUT, (False, ma.WHY_RUN)),
]


@pytest.mark.parametrize(("role", "runners_on", "hosts_on", "opted", "answer", "wanted"), TRUTH)
def test_every_row_of_the_truth_table(role, runners_on, hosts_on, opted, answer, wanted):
    said = ma.decide(
        runners_on=runners_on, opted_out=opted, answer=answer, role=role, hosts_on=hosts_on
    )
    assert (said.yes, said.why) == wanted


def test_the_truth_table_is_every_combination_once():
    assert len(TRUTH) == 2 * 2 * 2 * 2 * 3 == len({one[:5] for one in TRUTH})


def a_run(ident, people, answers=None, state="upcoming"):
    return {
        "id": ident,
        "state": state,
        "people": json.dumps(people),
        ma.RUN_ANSWERS: ma.dump_answers(answers or {}),
    }


def ids(people):
    return [one["user_id"] for one in people]


def test_a_host_is_not_named_by_default_and_a_runner_is():
    row = a_run(1, [SKY, HOSTING])
    assert ids(ma.run_people(row, ma.Policy())) == [9001]
    assert ids(ma.run_people(row, ma.Policy(hosts_on=True))) == [9001, 8101]
    assert ids(ma.run_people(a_run(1, [SKY, HOSTING], {8101: ma.IN}), ma.Policy())) == [9001, 8101]
    assert ids(ma.run_people(row, ma.Policy(runners_on=False, hosts_on=True))) == [8101]
    assert ma.run_people(row, ma.Policy(runners_on=False)) == []


def test_someone_who_runs_and_hosts_a_run_is_a_runner_for_it():
    both = [SKY, SKY | {"part": "host"}]
    (person,) = ma.baf_on(a_run(1, both))
    assert person["role"] == ma.RUNNER
    assert ids(ma.run_people(a_run(1, both), ma.Policy())) == [9001]


def test_a_host_who_does_not_make_the_run_ours_is_still_someone_the_run_can_announce():
    found = ma.baf_on(a_run(1, [SKY, QUIET_HOST, {"name": "Nobody", "part": "runner"}]))
    assert [(one["user_id"], one["role"]) for one in found] == [
        (9001, ma.RUNNER),
        (8101, ma.HOST),
    ]
    assert ids(ma.run_people(a_run(1, [SKY, QUIET_HOST]), ma.Policy(hosts_on=True))) == [9001]


def a_block(rows):
    return SimpleNamespace(runs=rows, hosts=[dict(HOSTING)])


def test_a_block_is_announced_when_its_host_is_announced_for_any_run_of_it():
    four = [a_run(one, [HOSTING]) for one in (1, 2, 3, 4)]
    assert ma.block_people(a_block(four), ma.Policy()) == []
    assert ids(ma.block_people(a_block(four), ma.Policy(hosts_on=True))) == [8101]
    third = [a_run(one, [HOSTING], {8101: ma.IN} if one == 3 else None) for one in (1, 2, 3, 4)]
    assert ids(ma.block_people(a_block(third), ma.Policy())) == [8101]
    hosts_only = ma.Policy(runners_on=False, hosts_on=True)
    assert ids(ma.block_people(a_block(third), hosts_only)) == [8101]
    most = [a_run(one, [HOSTING], {8101: ma.OUT} if one != 2 else None) for one in (1, 2, 3, 4)]
    assert ids(ma.block_people(a_block(most), ma.Policy(hosts_on=True))) == [8101]
    every = [a_run(one, [HOSTING], {8101: ma.OUT}) for one in (1, 2, 3, 4)]
    assert ma.block_people(a_block(every), ma.Policy(hosts_on=True)) == []


def test_a_host_who_also_runs_one_run_of_their_block_does_not_announce_the_block_by_default():
    rows = [a_run(1, [HOSTING]), a_run(2, [HOSTING, HOSTING | {"part": "runner"}])]
    assert ma.block_people(a_block(rows), ma.Policy()) == []
    assert ids(ma.run_people(rows[1], ma.Policy())) == [8101]


def test_a_run_s_own_answer_beats_the_marathon_wide_opt_out_and_the_switch_for_their_part():
    row = a_run(1, [SKY, RIVET], {9001: ma.IN})
    assert ids(ma.run_people(row, out(9001, 9002))) == [9001]
    assert ids(ma.run_people(row, ma.Policy(runners_on=False))) == [9001]
    assert ids(ma.run_people(a_run(1, [SKY], {9001: ma.OUT}), ma.Policy())) == []
    hosted = a_run(1, [HOSTING], {8101: ma.IN})
    assert ids(ma.run_people(hosted, out(8101))) == [8101]
    assert ids(ma.run_people(a_run(1, [HOSTING]), ma.Policy(runners_on=False, hosts_on=True))) == [
        8101
    ]


def test_the_answers_read_back_and_a_bad_column_reads_as_no_answer():
    assert ma.run_answers({ma.RUN_ANSWERS: '{"9001": "in", "x": "out", "9002": "maybe"}'}) == {
        9001: ma.IN
    }
    assert ma.run_answers({ma.RUN_ANSWERS: "not json"}) == {} == ma.run_answers({})
    assert ma.dump_answers({}) is None
    assert ma.answered({9001: ma.IN}, 9001, None) == {}
    assert ma.answered({}, "9001", ma.OUT) == {9001: ma.OUT}
    assert ma.mentions({ma.MENTIONS: '{"9001": "plain", "9002": "loud"}'}) == {9001: ma.PLAIN}


@pytest.mark.parametrize(
    ("given", "wanted"),
    [
        ("in", (True, ma.IN)),
        (True, (True, ma.IN)),
        ("OUT", (True, ma.OUT)),
        (False, (True, ma.OUT)),
        ("default", (True, None)),
        (None, (True, None)),
        ("follow", (True, None)),
        ("maybe", (False, None)),
    ],
)
def test_a_runs_answer_is_in_out_or_the_default(given, wanted):
    assert ma.clean_run(given) == wanted


def test_how_a_name_is_written_follows_the_server_until_the_person_has_their_own():
    assert ma.clean_mention("plain") == ma.PLAIN and ma.clean_mention("@") == ma.MENTION
    assert ma.clean_mention(False) == ma.PLAIN and ma.clean_mention("maybe") is None
    assert not ma.Policy().plain(9001) and ma.Policy(mention_default=False).plain(9001)
    assert ma.Policy(mentions={9001: ma.PLAIN}).plain(9001)
    assert not ma.Policy(mentions={9001: ma.MENTION}, mention_default=False).plain(9001)
    assert ma.mention_stored(ma.PLAIN, True) == ma.PLAIN
    assert ma.mention_stored(ma.MENTION, True) is None
    assert ma.mention_stored(ma.PLAIN, False) is None
    assert ma.mention_stored(ma.MENTION, False) == ma.MENTION


def moves_of(row, found=None):
    return [
        (one.user_id, one.to, one.label) for one in ma.moves(7, row, found or ma.Policy(), LABELS)
    ]


def test_each_person_gets_one_button_the_move_their_state_allows():
    row = a_run(3, [SKY, QUIET_HOST])
    assert moves_of(row) == [
        (9001, ma.OUT, "Don't announce Sky"),
        (8101, ma.IN, "Announce anarchy"),
    ]
    answered = a_run(3, [SKY, QUIET_HOST], {9001: ma.OUT, 8101: ma.IN})
    found = ma.Policy(mentions={9001: ma.PLAIN})
    assert moves_of(answered, found) == [
        (9001, ma.DEFAULT, "Sky: back to the default"),
        (8101, ma.DEFAULT, "anarchy: back to the default"),
    ]
    assert moves_of(row, out(9001))[0] == (9001, ma.IN, "Announce Sky")
    assert moves_of(row, ma.Policy(runners_on=False))[0][1] == ma.IN
    made = ma.moves(7, row, ma.Policy(), LABELS)
    assert made[0].custom_id == "marathon:announce:7:3:9001:out"
    assert re.fullmatch(ma.MOVE_TEMPLATE, made[0].custom_id)["to"] == "out"
    assert not {one.to for one in made} & {ma.PLAIN, ma.MENTION}


def test_a_run_that_is_over_carries_no_moves_and_no_state():
    for state in ("done", "dropped"):
        row = a_run(3, [SKY], state=state)
        assert ma.moves(7, row, ma.Policy(), LABELS) == ()
        assert ma.state_lines(row, ma.Policy(), STATE_WORDS) == []


def crowd(count):
    return [
        {"name": f"Runner {one}", "user_id": 9100 + one, "login": None, "part": "runner"}
        for one in range(count)
    ]


def test_five_people_fit_as_one_row_of_buttons_and_more_become_one_menu():
    five = a_run(3, crowd(5))
    made = ma.laid_out(7, five, ma.moves(7, five, ma.Policy(), LABELS), "Pick…")
    assert len(made) == 5 and all(isinstance(one, ma.Move) for one in made)
    six = a_run(3, crowd(6))
    (pick,) = ma.laid_out(7, six, ma.moves(7, six, ma.Policy(), LABELS), "Pick…")
    assert isinstance(pick, ma.Pick) and pick.custom_id == "marathon:announce:7:3:pick"
    assert re.fullmatch(ma.PICK_TEMPLATE, pick.custom_id) and pick.label == "Pick…"
    assert len(pick.options) == 6
    assert pick.options[0] == ("9100:out", "Don't announce Runner 0")
    assert ma.option_of(pick.options[1][0]) == (9101, ma.OUT)
    assert ma.option_of("x:out") is None and ma.option_of("9100:shout") is None


def picked(count):
    row = a_run(3, crowd(count))
    made = ma.moves(7, row, ma.Policy(), LABELS)
    return made, ma.laid_out(7, row, made, "x" * 300)


@pytest.mark.parametrize(("count", "sizes"), [(12, [12]), (13, [12, 1]), (20, [12, 8])])
def test_past_twelve_people_the_menu_splits_and_nobody_loses_a_move(count, sizes):
    made, picks = picked(count)
    assert [len(one.options) for one in picks] == sizes
    assert all(len(one.options) <= ma.OPTION_LIMIT and len(one.label) == 100 for one in picks)
    offered = [value for one in picks for value, _ in one.options]
    assert offered == [f"{one.user_id}:{one.to}" for one in made]
    assert len(offered) == count and len(set(offered)) == len(offered)
    assert [one.custom_id for one in picks] == [
        "marathon:announce:7:3:pick",
        "marathon:announce:7:3:pick2",
    ][: len(picks)]
    assert [one.row for one in picks] == [1, 2][: len(picks)]
    assert all(re.fullmatch(ma.PICK_TEMPLATE, one.custom_id) for one in picks)


def test_a_long_name_is_cut_to_what_a_button_takes():
    long = a_run(3, [SKY | {"name": "S" * 200}])
    (move,) = ma.moves(7, long, ma.Policy(), LABELS)
    assert len(move.label) == 80


def test_a_runs_own_answer_where_the_host_runs_is_about_their_run_only():
    runner = HOSTING | {"part": "runner"}
    rows = [
        a_run(1, [HOSTING]),
        a_run(2, [HOSTING, runner], {8101: ma.IN}),
        a_run(3, [HOSTING]),
    ]
    assert ma.runs_it(rows[1], 8101) and not ma.runs_it(rows[0], 8101)
    assert ma.block_people(a_block(rows), out(8101)) == []
    assert ma.block_people(a_block(rows), ma.Policy()) == []
    assert ids(ma.run_people(rows[1], out(8101))) == [8101]
    left_out = [a_run(1, [HOSTING]), a_run(2, [HOSTING, runner], {8101: ma.OUT})]
    assert ids(ma.block_people(a_block(left_out), ma.Policy(hosts_on=True))) == [8101]
    assert ma.run_people(left_out[1], ma.Policy(hosts_on=True)) == []


def test_a_runs_own_answer_where_the_host_only_hosts_is_about_their_block():
    rows = [a_run(1, [HOSTING]), a_run(2, [HOSTING], {8101: ma.IN}), a_run(3, [HOSTING])]
    assert ids(ma.block_people(a_block(rows), out(8101))) == [8101]
    assert ids(ma.block_people(a_block(rows), ma.Policy())) == [8101]


def test_a_post_already_up_keeps_or_loses_names_and_gains_only_who_is_announced():
    row = a_run(1, [SKY, HOSTING])
    off = ma.Policy()
    assert ids(ma.run_standing(row, off, [9001])) == [9001]
    assert ids(ma.run_standing(row, off, [9001, 8101])) == [9001, 8101]
    assert ids(ma.run_standing(row, off, None)) == [9001, 8101]
    assert ids(ma.run_standing(row, off, [])) == [9001]
    assert ids(ma.run_standing(row, ma.Policy(hosts_on=True), [9001])) == [9001, 8101]
    assert ids(ma.run_standing(row, off._replace(runners_on=False), [9001, 8101])) == [9001, 8101]
    assert ma.run_standing(row, off._replace(runners_on=False), []) == []
    assert ids(ma.run_standing(row, off, [9001, 8101], moved=[8101])) == [9001]
    left = a_run(1, [SKY, HOSTING], {9001: ma.OUT})
    assert ids(ma.run_standing(left, off, [9001, 8101])) == [8101]
    assert ma.run_standing(left, off, [9001]) == []
    assert ids(ma.run_standing(row, out(9001), [9001, 8101])) == [8101]
    gone = a_run(1, [HOSTING])
    assert ma.run_standing(gone, off, [9001]) == []


def test_a_block_post_already_up_weighs_only_the_host_a_move_was_aimed_at():
    other = {"name": "bee", "user_id": 8103, "login": None, "part": "host"}
    rows = [a_run(1, [HOSTING, other]), a_run(2, [HOSTING, other])]
    block = SimpleNamespace(runs=rows, hosts=[dict(HOSTING), dict(other)])
    off = ma.Policy()
    assert ids(ma.block_standing(block, off, [8101, 8103])) == [8101, 8103]
    assert ids(ma.block_standing(block, off, [8101, 8103], moved=[8101])) == [8103]
    assert ids(ma.block_standing(block, off, [8103])) == [8103]
    assert ma.block_standing(block, off, []) == []


def test_the_record_of_who_a_post_names_reads_back_and_a_bad_one_reads_as_none():
    kept = ma.named_of(ma.dump_named([SKY | {"plain": "Sky"}, HOSTING]))
    assert [(one["user_id"], one["plain"]) for one in kept] == [(9001, True), (8101, False)]
    assert ma.ids_of(kept) == [9001, 8101] and ma.ids_of(None) is None
    for bad in (None, "", "{", '{"a": 1}', '[{"name": "x"}]'):
        assert ma.named_of(bad) is None
    assert ma.named_of("[]") == []


def test_the_log_names_the_decision_that_emptied_a_post():
    row = a_run(1, [SKY, HOSTING])
    named = ma.as_named([SKY])
    assert ma.run_because(row, out(9001), named) == "opted_out"
    assert ma.run_because(a_run(1, [SKY], {9001: ma.OUT}), ma.Policy(), named) == "run_answer"
    assert ma.run_because(a_run(1, [HOSTING]), ma.Policy(), named) == "not_on_run"
    assert ma.run_because(row, ma.Policy(), ma.as_named([HOSTING]), [8101]) == "hosts_off"
    assert ma.run_because(row, ma.Policy(runners_on=False), []) == "runners_off"
    rows = [a_run(1, [HOSTING]), a_run(2, [HOSTING], {8101: ma.OUT})]
    host = ma.as_named([HOSTING])
    block = SimpleNamespace(runs=rows, hosts=[dict(HOSTING)])
    assert ma.block_because(block, ma.Policy(), host) == "hosts_off"
    assert ma.block_because(block, out(8101), host) == "opted_out"
    assert ma.block_because(block, ma.Policy(runners_on=False, hosts_on=True), []) == "not_on_run"
    every = SimpleNamespace(
        runs=[a_run(one, [HOSTING], {8101: ma.OUT}) for one in (1, 2)], hosts=[dict(HOSTING)]
    )
    assert ma.block_because(every, ma.Policy(hosts_on=True), host) == "run_answer"
    assert ma.block_because(every, ma.Policy(), ma.as_named([SKY])) == "not_on_run"


def test_a_run_that_is_over_says_so_in_words():
    assert ma.over(a_run(1, [SKY]) | {"game": "Alpha"}) is None
    assert ma.over(a_run(1, [SKY], state="live") | {"game": "Alpha"}) is None
    done = ma.over(a_run(1, [SKY], state="done") | {"game": "Alpha"})
    assert done == "**Alpha** is over, so nothing was changed."
    dropped = ma.over(a_run(1, [SKY], state="dropped") | {"game": "Alpha"})
    assert dropped == "**Alpha** is off the schedule, so nothing was changed."


def test_the_state_lines_name_only_the_exceptions_and_why():
    usual = a_run(3, [SKY, RIVET])
    assert ma.state_lines(usual, ma.Policy(), STATE_WORDS) == []
    assert ma.state_lines(usual, ma.Policy(), STATE_WORDS, only=9001) == [
        "Sky: announced — the default"
    ]
    row = a_run(3, [SKY, RIVET, QUIET_HOST], {9002: ma.OUT})
    found = ma.Policy(opted=frozenset({9001}), mentions={9002: ma.PLAIN})
    assert ma.state_lines(row, found, STATE_WORDS) == [
        "Sky: not announced — opted out of the marathon",
        "Rivet: not announced — set for this run · no @",
        "anarchy: not announced — hosts are off",
    ]
    assert ma.state_lines(row, ma.Policy(hosts_on=True), STATE_WORDS, only=8101) == [
        "anarchy: announced — the default"
    ]
    assert ma.state_lines(a_run(3, [SKY]), ma.Policy(runners_on=False), STATE_WORDS) == [
        "Sky: not announced — runners are off"
    ]
    assert ma.state_lines(a_run(3, [SKY], {9001: ma.IN}), out(9001), STATE_WORDS) == [
        "Sky: announced — set for this run"
    ]


def test_host_announcements_follow_their_own_setting():
    assert not ma.announces_hosts({ma.HOSTS: None}, False)
    assert ma.announces_hosts({ma.HOSTS: None}, True)
    assert ma.announces_hosts({ma.HOSTS: 1}, False) and not ma.announces_hosts({ma.HOSTS: 0}, True)
    found = ma.policy(
        {ma.HOSTS: 1, ma.OPTED: "[9001]", ma.MENTIONS: '{"9002": "plain"}'},
        runners_default=True,
        hosts_default=False,
        mention_default=True,
    )
    assert (found.runners_on, found.hosts_on, found.opted) == (True, True, frozenset({9001}))
    assert found.plain(9002) and not found.plain(9001)


def test_a_long_name_is_shortened_in_a_button_label_and_the_move_word_is_kept():
    name = "Somebody With A Very Long Display Name That Goes On And On For Ages XY"
    assert len(name) == 70

    said = ma.named_label("Don't announce {name}", name)

    assert len(said) == 80 and said.startswith("Don't announce Somebody") and said.endswith("…")
    assert ma.named_label("{name}: back to the default", name).endswith("…: back to the default")
    assert ma.named_label("Announce {name}", "Sky") == "Announce Sky"
    assert ma.named_label("Announce {name}", name) == f"Announce {name}"


def member(user_id, *role_ids, bot=False):
    roles = [SimpleNamespace(id=one, name=f"role {one}", position=one) for one in role_ids]
    return SimpleNamespace(id=user_id, roles=roles, bot=bot)


class Roles:
    def __init__(self, ids):
        self.ids = ids

    def get(self, guild_id, key):
        if key in ("marathon_optout_except_role_ids", "role_audit_member_role_ids"):
            return []
        assert key == "marathon_optout_role_ids"
        return self.ids


def test_not_ours_is_everyone_wearing_a_listed_role_less_the_overrides():
    guild = SimpleNamespace(
        id=1,
        members=[member(1, 50), member(2, 60), member(3, 50, 60), member(4, 50, bot=True)],
    )
    assert ma.not_ours(guild, Roles([50]), ()) == frozenset({1, 3})
    assert ma.not_ours(guild, Roles(["50", 60]), {3}) == frozenset({1, 2})
    assert ma.not_ours(guild, Roles([]), ()) == frozenset()
    assert ma.not_ours(SimpleNamespace(id=1), Roles([50]), ()) == frozenset()


def test_the_role_a_holder_is_named_by_is_the_highest_listed_one_they_wear():
    assert ma.held_role(member(1, 50, 60, 70), {50, 60}).id == 60
    assert ma.held_role(member(1, 70), {50}) is None


# --- the Member rule (member-role-universal, 2026-12-16) ---------------------------------------

RUNNER = 80
MEMBER = 90
LEFT = 7


class Keys:
    def __init__(self, optout=(), members=(), excepted=(), mode="on"):
        self.values = {
            "marathon_optout_role_ids": list(optout),
            "role_audit_member_role_ids": list(members),
            "marathon_optout_except_role_ids": list(excepted),
            "marathon_member_rule_mode": mode,
        }

    def get(self, guild_id, key):
        return self.values[key]


def member_crowd(chunked=True):
    return SimpleNamespace(
        id=1,
        chunked=chunked,
        members=[
            member(1, RUNNER),
            member(2, RUNNER, MEMBER),
            member(3, MEMBER),
            member(4),
            member(5, RUNNER, 50),
            member(6, RUNNER, bot=True),
        ],
    )


def test_a_blank_member_key_turns_the_rule_off_and_never_leaves_out_everyone():
    found = ma.not_ours(member_crowd(), Keys([50]), ())

    assert found == frozenset({5})
    assert not found.holds(1) and not found.holds(4) and not found.holds(LEFT)


def test_everyone_in_the_server_without_a_member_role_is_not_ours_timed_role_or_not():
    found = ma.not_ours(member_crowd(), Keys([], [MEMBER]), ())

    assert found == frozenset({1, 4, 5})
    assert not found.holds(2) and not found.holds(3)
    assert ma.not_ours(member_crowd(), Keys([50], [MEMBER]), ()) == frozenset({1, 4, 5})
    assert ma.not_ours(member_crowd(), Keys([], [MEMBER, 50]), ()) == frozenset({1, 4})


def test_someone_who_has_left_a_loaded_server_is_not_ours_though_never_listed():
    found = ma.not_ours(member_crowd(), Keys([], [MEMBER]), ())

    assert LEFT not in set(found)
    assert found.holds(LEFT) and LEFT not in found


def test_an_unloaded_member_list_removes_nobody_and_keeps_each_stored_answer():
    found = ma.not_ours(member_crowd(chunked=False), Keys([], [MEMBER]), ())

    assert found == frozenset()
    for user_id in (1, 4, LEFT):
        assert not found.holds(user_id) and found.holds(user_id, was_held=True)
    assert not found.holds(2, was_held=False)
    unavailable = member_crowd()
    unavailable.unavailable = True
    assert ma.not_ours(unavailable, Keys([], [MEMBER]), ()).holds(LEFT) is False


def test_an_override_wins_over_the_member_rule_even_for_someone_who_left():
    found = ma.not_ours(member_crowd(), Keys([], [MEMBER]), {1, LEFT})

    assert found == frozenset({4, 5})
    assert not found.holds(1) and not found.holds(LEFT) and not found.holds(1, was_held=True)


def test_the_opt_out_role_still_leaves_out_a_member():
    found = ma.not_ours(member_crowd(), Keys([MEMBER], [MEMBER]), ())

    assert found == frozenset({1, 2, 3, 4, 5})
    assert found.holds(2) and found.holds(3)


# --- the opt-out roles give way to a higher role (optout-except, 2026-12-03) ---------------------

STAFF = 53
AUNTIES = 54


def staff_crowd():
    return SimpleNamespace(
        id=1,
        chunked=True,
        members=[
            member(1, STAFF),
            member(2, STAFF, AUNTIES),
            member(3, AUNTIES),
            member(4, STAFF, AUNTIES, RUNNER),
            member(5, STAFF, AUNTIES, bot=True),
            member(6, MEMBER),
        ],
    )


def test_a_blank_except_key_leaves_every_opt_out_wearer_out_as_before():
    assert ma.not_ours(staff_crowd(), Keys([STAFF]), ()) == frozenset({1, 2, 4})
    assert ma.not_ours(staff_crowd(), Keys([STAFF], [], ["x"]), ()) == frozenset({1, 2, 4})


def test_a_wearer_of_an_except_role_is_not_left_out_by_the_opt_out_roles():
    assert ma.not_ours(staff_crowd(), Keys([STAFF], [], [AUNTIES]), ()) == frozenset({1})
    assert ma.not_ours(staff_crowd(), Keys([], [], [AUNTIES]), ()) == frozenset()
    assert ma.optout_holders(staff_crowd(), Keys([STAFF], [], [str(AUNTIES)])) == {1}


def test_the_member_rule_still_leaves_out_an_excused_holder_without_a_member_role():
    keys = Keys([STAFF], [MEMBER], [AUNTIES])

    assert ma.not_ours(staff_crowd(), keys, ()) == frozenset({1, 2, 3, 4})
    assert ma.not_ours(staff_crowd(), keys, {4}) == frozenset({1, 2, 3})


def test_left_by_optout_and_the_role_it_is_named_by_follow_the_except_roles():
    guild = SimpleNamespace(id=1)
    keys = Keys([STAFF], [], [AUNTIES])

    assert ma.left_by_optout(member(1, STAFF), [STAFF], [AUNTIES])
    assert not ma.left_by_optout(member(1, STAFF, AUNTIES), [STAFF], [AUNTIES])
    assert ma.left_by_optout(member(1, STAFF, AUNTIES), [STAFF], [])
    assert not ma.left_by_optout(member(1, STAFF, bot=True), [STAFF], [])
    assert not ma.left_by_optout(None, [STAFF], [])
    assert ma.optout_role_of(member(1, STAFF), guild, keys).id == STAFF
    assert ma.optout_role_of(member(1, STAFF, AUNTIES), guild, keys) is None
    assert ma.optout_role_of(member(1, STAFF, AUNTIES), guild, Keys([STAFF])).id == STAFF


# --- one opt-out (one-optout, 2026-10-20) -----------------------------------------------------


@pytest.mark.parametrize(("role", "runners_on", "hosts_on", "opted", "answer", "wanted"), TRUTH)
def test_nobody_silent_before_the_one_opt_out_is_announced_after_it(
    role, runners_on, hosts_on, opted, answer, wanted
):
    """Every combination: the new layer only ever turns a yes into a no, never a no into a yes."""
    for silent in (False, True):
        said = ma.decide(
            runners_on=runners_on,
            opted_out=opted,
            answer=answer,
            role=role,
            hosts_on=hosts_on,
            silent=silent,
        )
        if not wanted[0]:
            assert said.yes is False
        if silent:
            assert (said.yes, said.why) == (False, ma.WHY_ANNOUNCE)
        else:
            assert (said.yes, said.why) == wanted


def test_a_person_who_stopped_every_announcement_is_named_by_no_run_or_block():
    row = a_run(1, [SKY, HOSTING], {9001: ma.IN, 8101: ma.IN})
    silent = ma.Policy(hosts_on=True, silent=frozenset({9001, 8101}))
    assert ma.run_people(row, silent) == []
    assert ma.block_people(a_block([row]), silent) == []
    assert ids(ma.run_people(row, ma.Policy(hosts_on=True))) == [9001, 8101]


def test_the_policy_carries_the_silenced_people_and_the_runner_post_skip_reads_them():
    found = ma.policy(
        {"id": 1},
        runners_default=True,
        hosts_default=False,
        mention_default=True,
        silent={"9001"},
    )
    assert found.silent == frozenset({9001})
    assert ma.all_silent(a_run(1, [SKY]), found.silent) is True
    assert ma.all_silent(a_run(1, [SKY, HOSTING]), found.silent) is False
    assert ma.all_silent(a_run(1, [{"name": "Nobody", "part": "runner"}]), found.silent) is False


def test_a_post_that_names_nobody_because_of_the_opt_out_says_why():
    row = a_run(1, [SKY])
    assert ma.run_because(row, ma.Policy(silent=frozenset({9001})), [SKY]) == "announce_optout"


# --- a couch is not a runner (request #16) --------------------------------------------------------

COUCH = {"name": "PopNoTarts", "user_id": 9301, "login": None, "part": "commentator"}


def test_role_of_maps_each_part_to_its_own_role_and_a_couch_is_never_a_runner():
    assert ma.role_of(SKY) == ma.RUNNER
    assert ma.role_of(HOSTING) == ma.HOST
    assert ma.role_of(COUCH) == ma.COUCH
    assert ma.role_of({"part": "interviewer"}) == ma.COUCH


@pytest.mark.parametrize(
    ("couch_on", "opted", "answer", "wanted"),
    [
        (False, False, None, (False, ma.WHY_COUCH_OFF)),
        (True, False, None, (True, ma.WHY_DEFAULT)),
        (False, False, ma.IN, (True, ma.WHY_RUN)),
        (True, False, ma.OUT, (False, ma.WHY_RUN)),
        (True, True, None, (False, ma.WHY_MARATHON)),
    ],
)
def test_decide_answers_the_couch_switch_for_a_couch(couch_on, opted, answer, wanted):
    said = ma.decide(
        runners_on=True,
        opted_out=opted,
        answer=answer,
        role=ma.COUCH,
        hosts_on=True,
        couch_on=couch_on,
    )
    assert (said.yes, said.why) == wanted


def test_a_couch_only_run_is_posted_for_nobody_until_the_couch_switch_or_its_answer_says_so():
    row = a_run(297, [COUCH])
    assert ma.posted(row, ma.Policy()) == []
    assert ma.run_people(row, ma.Policy()) == []
    assert [one["role"] for one in ma.baf_on(row)] == [ma.COUCH]
    assert not ma.runs_it(row, 9301)
    assert [one["user_id"] for one in ma.posted(row, ma.Policy(couch_on=True))] == [9301]
    answered = a_run(297, [COUCH], {9301: ma.IN})
    assert [one["user_id"] for one in ma.posted(answered, ma.Policy())] == [9301]
    assert ma.run_because(row, ma.Policy(), [COUCH]) == "couch"


def test_a_runner_and_a_couch_post_for_the_runner_only():
    row = a_run(8, [SKY, COUCH])
    assert [one["user_id"] for one in ma.posted(row, ma.Policy())] == [9001]
    assert [one["user_id"] for one in ma.run_people(row, ma.Policy())] == [9001]


def test_the_couch_state_line_says_couch_announcements_are_off():
    words = STATE_WORDS | {ma.WHY_COUCH_OFF: "couch is off"}
    assert ma.state_lines(a_run(3, [COUCH]), ma.Policy(), words) == [
        "PopNoTarts: not announced — couch is off"
    ]


def test_the_policy_carries_the_couch_default():
    found = ma.policy({}, runners_default=True, hosts_default=False, mention_default=True)
    assert found.couch_on is False
    found = ma.policy(
        {}, runners_default=True, hosts_default=False, mention_default=True, couch_default=True
    )
    assert found.couch_on is True


CREW = {"name": "Back to Black Crew", "user_id": -4, "login": None, "part": "runner"}


def test_a_baf_name_is_announced_by_the_defaults_always_plain_and_carries_no_move_or_line():
    row = a_run(3, [CREW, SKY])
    assert [one["user_id"] for one in ma.run_people(row, ma.Policy())] == [-4, 9001]
    assert ma.run_people(row, ma.Policy(runners_on=False)) == []
    assert ma.Policy(mention_default=True).plain(-4)
    assert ma.Policy(mention_default=True, mentions={-4: ma.MENTION}).plain(-4)
    assert not ma.Policy(mention_default=True).plain(9001)
    made = ma.moves(1, row, ma.Policy(), LABELS)
    assert [one.user_id for one in made] == [9001]
    assert "-4" not in " ".join(one.custom_id for one in made)
    assert ma.state_lines(row, ma.Policy(runners_on=False), STATE_WORDS) == [
        "Sky: not announced — runners are off"
    ]
    assert ma.state_lines(row, ma.Policy(), STATE_WORDS, only=-4) == []


def test_in_shadow_the_timed_rule_acts_and_the_opt_out_role_with_it():
    found = ma.not_ours(member_crowd(), Keys([50], [MEMBER], mode="shadow"), {4}, [RUNNER])

    assert found == frozenset({1, 5})
    assert found.holds(1) and found.holds(5)
    assert not found.holds(4, was_held=True) and not found.holds(3, was_held=True)
    assert not found.holds(LEFT, was_held=True) and not found.holds(LEFT)


def test_in_shadow_with_no_timed_list_only_the_opt_out_role_acts():
    found = ma.not_ours(member_crowd(), Keys([50], [MEMBER], mode="shadow"), ())

    assert found == frozenset({5})
    assert not found.holds(1, was_held=True) and not found.holds(4)


def test_in_shadow_an_unloaded_member_list_keeps_each_stored_answer():
    found = ma.not_ours(
        member_crowd(chunked=False), Keys([], [MEMBER], mode="shadow"), (), [RUNNER]
    )

    assert found == frozenset({1, 5})
    assert found.holds(LEFT, was_held=True) and not found.holds(LEFT)
    assert found.holds(3, was_held=True) and not found.holds(4)


def test_the_timed_list_is_read_by_no_mode_but_shadow():
    for mode in ("on", "off"):
        keys = Keys([], [MEMBER], mode=mode)
        on = ma.not_ours(member_crowd(), keys, (), [RUNNER])
        assert on == ma.not_ours(member_crowd(), keys, ())


def test_left_by_member_rule_needs_both_lists_a_timed_role_and_no_member_role():
    assert ma.left_by_member_rule(member(1, RUNNER), [MEMBER], [RUNNER])
    assert not ma.left_by_member_rule(member(1, RUNNER, MEMBER), [MEMBER], [RUNNER])
    assert not ma.left_by_member_rule(member(1, 70), [MEMBER], [RUNNER])
    assert not ma.left_by_member_rule(member(1, RUNNER), [], [RUNNER])
    assert not ma.left_by_member_rule(member(1, RUNNER), [MEMBER], [])
    assert not ma.left_by_member_rule(member(1, RUNNER, bot=True), [MEMBER], [RUNNER])
    assert ma.member_rule_holders(member_crowd(), [MEMBER], [RUNNER]) == {1, 5}


def test_off_lets_every_member_rule_hold_go():
    found = ma.not_ours(member_crowd(), Keys([], [MEMBER], mode="off"), ())

    assert found == frozenset()
    assert not found.holds(1, was_held=True) and not found.holds(LEFT, was_held=True)
