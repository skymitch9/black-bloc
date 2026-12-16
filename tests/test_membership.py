from types import SimpleNamespace

from black_bloc import membership

MEMBER = 90
OTHER = 91


class Store:
    def __init__(self, value):
        self.value = value

    def get(self, guild_id, key):
        assert key == "role_audit_member_role_ids" == membership.KEY
        return self.value


def person(user_id, *role_ids, bot=False):
    return SimpleNamespace(id=user_id, bot=bot, roles=[SimpleNamespace(id=one) for one in role_ids])


def guild(*members, chunked=True, unavailable=False):
    return SimpleNamespace(id=1, members=list(members), chunked=chunked, unavailable=unavailable)


def test_the_role_list_keeps_its_order_drops_junk_and_reads_a_json_string():
    assert membership.role_list(Store(["92", 91, 92, "x"]), 1) == [92, 91]
    assert membership.role_list(Store('[5, "6"]'), 1) == [5, 6]
    assert membership.role_list(Store("not json"), 1) == []
    assert membership.role_list(Store(None), 1) == []
    assert membership.role_ids(Store([MEMBER, OTHER]), 1) == {MEMBER, OTHER}


def test_a_member_wears_one_of_the_roles_and_a_missing_person_never_is():
    assert membership.is_member(person(1, MEMBER), [MEMBER])
    assert membership.is_member(person(1, 5, OTHER), {MEMBER, OTHER})
    assert not membership.is_member(person(1, 5), [MEMBER])
    assert not membership.is_member(None, [MEMBER])
    assert not membership.is_member(person(1, MEMBER), [])


def test_the_member_list_is_loaded_only_when_chunked_and_available():
    assert membership.loaded(guild())
    assert not membership.loaded(guild(chunked=False))
    assert not membership.loaded(guild(unavailable=True))
    assert not membership.loaded(SimpleNamespace(id=1))


def test_the_roster_tells_off_unknown_member_and_not_a_member_apart():
    crowd = guild(person(1, MEMBER), person(2), person(3, MEMBER, bot=True))

    on = membership.roster(crowd, Store([MEMBER]))
    assert on.on and on.members == {1, 3}
    assert on.standing(1) is True and on.standing(2) is False and on.standing(99) is False

    off = membership.roster(crowd, Store([]))
    assert not off.on and off.standing(2) is True and off.standing(99) is True

    cold = membership.roster(guild(person(1, MEMBER), chunked=False), Store([MEMBER]))
    assert cold.on and cold.members is None
    assert cold.standing(1) is None and cold.standing(99) is None


def test_the_roster_reads_a_members_map_as_well_as_a_list():
    crowd = SimpleNamespace(id=1, chunked=True, members={1: person(1, MEMBER), 2: person(2)})
    assert membership.roster(crowd, Store([MEMBER])).members == {1}


def test_a_member_key_nobody_wears_cannot_tell_and_warns_once(caplog):
    caplog.set_level("WARNING", logger="black_bloc.membership")
    membership._unworn.clear()
    deleted = guild(person(1, 5), person(2), person(3, MEMBER, bot=True))

    for _ in range(3):
        found = membership.roster(deleted, Store([MEMBER]))
        assert found.on and found.members is None and found.standing(2) is None
    assert len([one for one in caplog.records if "nobody" in one.message]) == 1

    assert membership.roster(deleted, Store([12345])).members is None
    assert len([one for one in caplog.records if "nobody" in one.message]) == 2


def test_one_wearer_turns_the_rule_back_on_and_a_later_empty_key_warns_again(caplog):
    caplog.set_level("WARNING", logger="black_bloc.membership")
    membership._unworn.clear()
    empty = guild(person(1), person(2))
    membership.roster(empty, Store([OTHER]))
    worn = membership.roster(guild(person(1, OTHER), person(2)), Store([OTHER]))

    assert worn.members == {1} and worn.standing(2) is False
    membership.roster(empty, Store([OTHER]))
    assert len([one for one in caplog.records if "nobody" in one.message]) == 2
