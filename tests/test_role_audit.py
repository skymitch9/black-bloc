from types import SimpleNamespace

from black_bloc import role_audit as ra

GUILD = 7
MEMBER = 100
STAFF = 101
PRONOUN = 200
PING = 201
TIMED = 202
LIVE = 203
HIGH = 300
BOOSTER = 301


def role(role_id, *, position=5, managed=False):
    return SimpleNamespace(id=role_id, position=position, managed=managed, is_default=lambda: False)


EVERYONE = SimpleNamespace(id=GUILD, position=0, managed=False, is_default=lambda: True)


def person(user_id, *roles, bot=False, name=None):
    return SimpleNamespace(
        id=user_id,
        bot=bot,
        display_name=name or f"m{user_id}",
        roles=[EVERYONE, *roles],
    )


def rule(**extra):
    base = dict(
        guild_id=GUILD,
        member_ids=frozenset({MEMBER}),
        skip_ids=frozenset({STAFF}),
        re_applied=frozenset({LIVE}),
        pings=frozenset({PING}),
        grants=frozenset({(1, TIMED)}),
        top_position=50,
    )
    base.update(extra)
    return ra.Rule(**base)


def test_a_person_without_member_wearing_a_plain_role_is_listed():
    found = ra.listed([person(1, role(PRONOUN))], rule())
    assert [one.user_id for one in found] == [1]
    assert found[0].removable == (ra.Verdict(PRONOUN, ra.REMOVABLE, how=ra.PLAIN),)


def test_a_member_a_skipped_role_a_kept_person_and_a_bot_are_never_listed():
    members = [
        person(1, role(MEMBER), role(PRONOUN)),
        person(2, role(STAFF), role(PRONOUN)),
        person(3, role(PRONOUN)),
        person(4, role(PRONOUN), bot=True),
    ]
    assert ra.listed(members, rule(kept=frozenset({3}))) == []


def test_a_blank_member_key_lists_nobody_and_refuses_with_its_own_reason():
    assert ra.listed([person(1, role(PRONOUN))], rule(member_ids=frozenset())) == []
    assert ra.refusal(SimpleNamespace(chunked=True), []) == ra.NO_MEMBER_ROLE


def test_a_member_cache_discord_has_not_finished_refuses():
    assert ra.refusal(SimpleNamespace(chunked=False), [MEMBER]) == ra.NOT_CHUNKED
    assert ra.refusal(SimpleNamespace(), [MEMBER]) == ra.NOT_CHUNKED
    assert ra.refusal(SimpleNamespace(chunked=True), [MEMBER]) is None


def test_each_role_gets_its_verdict_and_how_it_would_come_off():
    one = person(
        1,
        role(PRONOUN),
        role(PING),
        role(TIMED),
        role(LIVE),
        role(HIGH, position=50),
        role(BOOSTER, managed=True),
    )
    found = {v.role_id: v for v in ra.verdicts_of(one, rule())}
    assert GUILD not in found
    assert found[PRONOUN] == ra.Verdict(PRONOUN, ra.REMOVABLE, how=ra.PLAIN)
    assert found[PING] == ra.Verdict(PING, ra.REMOVABLE, how=ra.PINGS)
    assert found[TIMED] == ra.Verdict(TIMED, ra.REMOVABLE, how=ra.TIMED)
    assert found[LIVE] == ra.Verdict(LIVE, ra.EXCLUDED, ra.RE_APPLIED)
    assert found[HIGH] == ra.Verdict(HIGH, ra.CANT, ra.ABOVE)
    assert found[BOOSTER] == ra.Verdict(BOOSTER, ra.CANT, ra.MANAGED)


def test_a_timed_role_is_timed_only_for_the_person_whose_grant_it_is():
    found = ra.verdicts_of(person(2, role(TIMED)), rule())
    assert found == (ra.Verdict(TIMED, ra.REMOVABLE, how=ra.PLAIN),)


def test_a_person_with_nothing_removable_is_not_listed():
    one = person(1, role(LIVE), role(BOOSTER, managed=True))
    assert ra.listed([one], rule()) == []


def test_the_list_is_sorted_by_name_then_id():
    members = [person(3, role(PRONOUN), name="b"), person(2, role(PRONOUN), name="B"),
               person(1, role(PRONOUN), name="a")]
    assert [one.user_id for one in ra.listed(members, rule())] == [1, 2, 3]


def test_the_recheck_names_why_a_person_is_skipped_at_the_click():
    assert ra.recheck(None, [PRONOUN], rule()) == (ra.LEFT, [])
    assert ra.recheck(person(1, role(MEMBER), role(PRONOUN)), [PRONOUN], rule())[0] == ra.NOW_MEMBER
    assert ra.recheck(person(1, role(STAFF), role(PRONOUN)), [PRONOUN], rule())[0] == ra.SKIP_ROLE
    kept = rule(kept=frozenset({1}))
    assert ra.recheck(person(1, role(PRONOUN)), [PRONOUN], kept)[0] == ra.KEPT


def test_only_stored_roles_still_worn_and_still_removable_come_off():
    one = person(1, role(PRONOUN), role(PING), role(LIVE))
    why, taking = ra.recheck(one, [PRONOUN, LIVE, TIMED], rule())
    assert why is None
    assert [v.role_id for v in taking] == [PRONOUN]


def test_a_role_that_became_managed_or_too_high_after_the_run_is_not_taken():
    one = person(1, role(PRONOUN, position=60), role(PING, managed=True))
    assert ra.recheck(one, [PRONOUN, PING], rule()) == (ra.NOTHING_LEFT, [])


def test_top_position_reads_the_bots_own_top_role():
    guild = SimpleNamespace(me=SimpleNamespace(top_role=SimpleNamespace(position=42)))
    assert ra.top_position(guild) == 42
    assert ra.top_position(SimpleNamespace()) == 0
