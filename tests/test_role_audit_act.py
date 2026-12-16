import asyncio
import json
from datetime import UTC, datetime, timedelta

import pytest

from black_bloc import handed_roles
from black_bloc import role_audit_act as act
from black_bloc import role_audit_store as store
from black_bloc import rolegrants as grants
from black_bloc.actionlog import log_action
from black_bloc.cogs.community.role_menus import RoleMenus
from tests.role_audit_fakes import (
    FAN,
    GUILD,
    HIGH,
    LIVE,
    MEMBER,
    NOTICES,
    OTHER,
    PRONOUN,
    STAFF,
    STAFF_ID,
    TIMED,
    FakeMember,
    Guard,
    make_bot,
)


@pytest.fixture
async def bot(db):
    return await make_bot(db)


def notices(bot):
    return bot.channels[NOTICES].sent


async def rows(bot, kind):
    cur = await bot.db.conn.execute(
        "SELECT details FROM action_log WHERE kind = ? ORDER BY id", (kind,)
    )
    return [json.loads(row["details"]) for row in await cur.fetchall()]


async def ran(bot):
    found = await act.run(bot, bot.guild, by=STAFF_ID)
    assert found.code is None
    return found.run_id


# --- the dry run ---------------------------------------------------------------------------------


async def test_a_run_stores_the_list_it_shows(bot):
    FakeMember(bot.guild, 1, PRONOUN, HIGH)
    FakeMember(bot.guild, 2, MEMBER, PRONOUN)
    found = await act.run(bot, bot.guild, by=STAFF_ID)
    assert [one.user_id for one in found.people] == [1]
    people = await store.run_people(bot.db, found.run_id)
    assert {(row["role_id"], row["verdict"]) for row in people[0]["rows"]} == {
        (PRONOUN, "removable"),
        (HIGH, "cant"),
    }
    assert (await rows(bot, "role_audit.ran"))[0]["people"] == 1


@pytest.mark.parametrize(
    ("setup", "code"),
    [
        (lambda bot: bot.store.set(GUILD, "role_audit_mode", "off"), act.OFF),
        (lambda bot: bot.store.set(GUILD, "role_audit_member_role_ids", []), "no_member_role"),
    ],
)
async def test_off_and_a_blank_member_role_refuse_in_words_and_store_nothing(bot, setup, code):
    FakeMember(bot.guild, 1, PRONOUN)
    await setup(bot)
    found = await act.run(bot, bot.guild)
    assert (found.run_id, found.code) == (None, code)
    assert await store.latest_run(bot.db, GUILD) is None
    assert act.refusal_said(bot, GUILD, code)


async def test_a_member_cache_discord_has_not_finished_refuses_after_one_chunk(bot):
    asked = []

    async def chunk():
        asked.append(True)

    bot.guild.chunked = False
    bot.guild.chunk = chunk
    found = await act.run(bot, bot.guild)
    assert found.code == "not_chunked" and asked == [True]


# --- the act -------------------------------------------------------------------------------------


async def test_remove_all_checked_takes_the_stored_roles_and_posts_one_notice_with_revert(bot):
    one = FakeMember(bot.guild, 1, PRONOUN, OTHER, HIGH)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert done.ok and (done.people, done.roles) == (1, 2)
    assert not one.wears(PRONOUN) and not one.wears(OTHER) and one.wears(HIGH)
    assert one.edits == 2
    removed = await store.removals_of(bot.db, done.confirm_id)
    assert {(r["user_id"], r["role_id"], r["how"], r["removed_by"]) for r in removed} == {
        (1, PRONOUN, "plain", STAFF_ID),
        (1, OTHER, "plain", STAFF_ID),
    }
    [notice] = notices(bot)
    assert notice.view.children[0].custom_id == f"raudit:revert:{done.confirm_id}"
    assert "<@1>" in notice.content
    [logged] = await rows(bot, "role_audit.removed")
    assert logged["roles"] == 2 and logged["run_id"] == run_id
    assert one.dms == []


async def test_a_person_who_became_a_member_between_run_and_click_is_skipped(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    one.roles.append(bot.guild.role(MEMBER))
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert not done.ok and one.wears(PRONOUN)
    assert "now a member" in done.said
    assert notices(bot) == [] and await rows(bot, "role_audit.removed") == []


async def test_a_role_put_on_after_the_run_is_not_taken(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    one.roles.append(bot.guild.role(OTHER))
    await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert not one.wears(PRONOUN) and one.wears(OTHER)


async def test_a_kept_or_skip_role_person_is_skipped_at_the_click(bot):
    kept = FakeMember(bot.guild, 1, PRONOUN)
    staff = FakeMember(bot.guild, 2, PRONOUN)
    run_id = await ran(bot)
    await act.keep(bot, bot.guild, STAFF_ID, [1])
    staff.roles.append(bot.guild.role(STAFF))
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1, 2])
    assert kept.wears(PRONOUN) and staff.wears(PRONOUN)
    assert "kept" in done.said and "skipped role" in done.said


async def test_two_confirms_at_once_take_each_role_once_and_the_second_says_so(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    first, second = await asyncio.gather(
        act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1]),
        act.remove_checked(bot, bot.guild, STAFF_ID + 1, run_id, [1]),
    )
    assert first.roles + second.roles == 1
    assert "already removed by <@55>" in second.said
    assert len(notices(bot)) == 1 and one.edits == 1


async def test_a_run_older_than_the_stale_minutes_cannot_be_acted_on(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    old = (datetime.now(UTC) - timedelta(minutes=61)).isoformat()
    await bot.db.conn.execute("UPDATE role_audit_runs SET ran_at = ? WHERE id = ?", (old, run_id))
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert done.code == act.STALE and one.wears(PRONOUN)


async def test_the_guard_removes_nothing_and_logs_what_it_would_take(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    bot.guard = Guard()
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert done.code == act.GUARDED and one.wears(PRONOUN)
    assert (await rows(bot, "role_audit.would_remove"))[0]["would_take"] == [[1, PRONOUN, "plain"]]
    assert await rows(bot, "role_audit.removed") == [] and notices(bot) == []


async def test_off_at_the_click_removes_nothing(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    await bot.store.set(GUILD, "role_audit_mode", "off")
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert done.code == act.OFF and one.wears(PRONOUN)


async def test_a_refusal_by_discord_leaves_no_removal_row_and_is_its_own_kind(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    one.refuses = True
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert not done.ok and "Discord refused" in done.said
    assert await store.removed_in_run(bot.db, run_id, 1) == []
    assert await rows(bot, "role_audit.remove_failed")
    assert notices(bot) == []


async def test_a_dm_goes_only_while_the_switch_is_on(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    await bot.store.set(GUILD, "role_audit_dm", True)
    run_id = await ran(bot)
    await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert len(one.dms) == 1 and "role-200" in one.dms[0]


async def test_the_audits_own_removal_is_not_read_as_a_change_made_by_hand(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    before = list(one.roles)
    run_id = await ran(bot)
    await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    after = type("After", (), {"id": 1, "guild": bot.guild, "roles": list(one.roles)})()
    was = type("Before", (), {"id": 1, "guild": bot.guild, "roles": before})()
    await RoleMenus(bot).on_member_update(was, after)
    assert await rows(bot, "role.changed_by_hand") == []


# --- pings and timed roles -----------------------------------------------------------------------


async def test_a_pings_role_comes_off_through_pings_and_handed_roles_no_longer_claims_it(bot):
    await bot.store.set(GUILD, "pings_mode", "on")
    await bot.store.set(GUILD, "events_ping_role_id", FAN)
    one = FakeMember(bot.guild, 1, FAN)
    await log_action(bot, bot.guild, "pings.events_on", actor=1, target=1,
                     details={"role_id": FAN})
    assert await handed_roles.held(bot, bot.guild, handed_roles.PINGS)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    [row] = await store.removals_of(bot.db, done.confirm_id)
    assert row["how"] == "pings" and not one.wears(FAN)
    assert await handed_roles.held(bot, bot.guild, handed_roles.PINGS) == []
    await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    assert one.wears(FAN)
    assert await handed_roles.held(bot, bot.guild, handed_roles.PINGS)


async def test_a_timed_role_closes_its_grants_and_revert_returns_them_with_the_original_end(bot):
    one = FakeMember(bot.guild, 1, TIMED)
    end = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    grant_id = await grants.add_grant(bot.db, GUILD, 1, TIMED, grants.STAFF, granted_by=9,
                                      until=end)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert (await grants.get_grant(bot.db, grant_id))["removed_reason"] == grants.ROLE_AUDIT
    assert not one.wears(TIMED)
    reverted = await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    assert reverted.ok and one.wears(TIMED)
    fresh = await grants.open_grant(bot.db, GUILD, 1, TIMED)
    assert fresh["expires_at"] == end and fresh["granted_by"] == 9


async def test_a_timed_role_whose_end_has_passed_is_not_returned_and_the_result_says_so(bot):
    one = FakeMember(bot.guild, 1, TIMED)
    end = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    await grants.add_grant(bot.db, GUILD, 1, TIMED, grants.STAFF, until=end)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    [row] = await store.removals_of(bot.db, done.confirm_id)
    gone = json.dumps([{"id": 1, "source": "staff", "expires_at": "2020-01-01T00:00:00+00:00",
                        "menu_id": None, "granted_by": None}])
    await bot.db.conn.execute("UPDATE role_audit_removals SET grants = ? WHERE id = ?",
                              (gone, row["id"]))
    reverted = await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    assert not one.wears(TIMED) and "has passed" in reverted.said
    assert (await store.removals_of(bot.db, done.confirm_id))[0]["returned"] == act.PASSED


# --- revert --------------------------------------------------------------------------------------


async def test_revert_puts_back_once_edits_the_notice_and_is_recorded(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    first = await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    second = await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    assert first.ok and not second.ok and one.wears(PRONOUN)
    assert "already reverted" in second.said
    [notice] = notices(bot)
    assert notice.view is None and "reverted" in notice.content
    assert (await rows(bot, "role_audit.reverted"))[0]["returned"] == [[1, PRONOUN]]


async def test_revert_reports_a_person_who_left_and_a_role_that_is_gone(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    FakeMember(bot.guild, 2, OTHER)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1, 2])
    del bot.guild.members[1]
    del bot.guild.roles[OTHER]
    reverted = await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    assert "left the server" in reverted.said and "not on the server" in reverted.said
    states = {r["user_id"]: r["returned"] for r in await store.removals_of(bot.db, done.confirm_id)}
    assert states == {1: act.LEFT, 2: act.ROLE_GONE}


async def test_the_guard_reverts_nothing(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    bot.guard = Guard()
    reverted = await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    assert reverted.code == act.GUARDED
    assert (await store.get_confirm(bot.db, done.confirm_id))["reverted_at"] is None


# --- keep ----------------------------------------------------------------------------------------


async def test_keep_takes_a_person_off_the_list_and_stop_keeping_puts_them_back(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    kept = await act.keep(bot, bot.guild, STAFF_ID, [1], reason="side account")
    assert kept.ok and (await act.run(bot, bot.guild)).people == []
    assert (await rows(bot, "role_audit.kept"))[0]["users"] == [1]
    lifted = await act.unkeep(bot, bot.guild, STAFF_ID, [1])
    assert lifted.ok and [p.user_id for p in (await act.run(bot, bot.guild)).people] == [1]
    assert (await rows(bot, "role_audit.unkept"))[0]["users"] == [1]


async def test_nobody_ticked_is_refused_in_words(bot):
    assert (await act.keep(bot, bot.guild, STAFF_ID, [])).code == "nobody"
    assert (await act.remove_checked(bot, bot.guild, STAFF_ID, 1, [])).code == "nobody"


async def test_a_re_applied_role_is_excluded_by_its_key(bot):
    await bot.store.set(GUILD, "golive_live_role_id", LIVE)
    one = FakeMember(bot.guild, 1, LIVE, PRONOUN)
    run_id = await ran(bot)
    await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert one.wears(LIVE) and not one.wears(PRONOUN)


async def test_the_marathon_role_comes_off_plainly_and_revert_puts_it_back(bot):
    await bot.store.set(GUILD, "marathon_role_id", FAN)
    one = FakeMember(bot.guild, 1, FAN)
    run_id = await ran(bot)
    [stored] = (await store.run_people(bot.db, run_id))[0]["rows"]
    assert (stored["verdict"], stored["how"]) == ("removable", "plain")
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert not one.wears(FAN)
    assert [r["how"] for r in await store.removals_of(bot.db, done.confirm_id)] == ["plain"]
    assert (await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)).ok
    assert one.wears(FAN)
    assert [r["returned"] for r in await store.removals_of(bot.db, done.confirm_id)] == [
        store.RETURNED
    ]


async def test_the_go_live_and_birthday_roles_stay_excluded_and_the_marathon_role_does_not():
    assert act.RE_APPLIED_KEYS == ("golive_live_role_id", "birthday_role_id")


async def test_the_audit_taking_a_timed_role_never_makes_someone_a_member(bot):
    from black_bloc import membership

    one = FakeMember(bot.guild, 1, TIMED, PRONOUN)
    await grants.add_grant(bot.db, GUILD, 1, TIMED, grants.STAFF)
    assert membership.is_member(one, membership.role_ids(bot.store, GUILD)) is False
    run_id = await ran(bot)
    await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert one.edits == 2
    assert membership.is_member(one, membership.role_ids(bot.store, GUILD)) is False
    assert membership.role_ids(bot.store, GUILD) == {MEMBER}


async def test_a_refusal_of_one_role_keeps_the_record_of_the_role_that_did_come_off(bot):
    one = FakeMember(bot.guild, 1, PRONOUN, OTHER)
    run_id = await ran(bot)
    one.refuse_ids = {OTHER}
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    assert not one.wears(PRONOUN) and one.wears(OTHER)
    assert [r["role_id"] for r in await store.removals_of(bot.db, done.confirm_id)] == [PRONOUN]
    assert (done.people, done.roles) == (1, 1) and "Discord refused <@&201>" in done.said


async def test_a_revert_discord_refuses_whole_can_be_pressed_again(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    one.refuses = True
    failed = await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    assert failed.code == act.REFUSED and not one.wears(PRONOUN)
    assert (await store.get_confirm(bot.db, done.confirm_id))["reverted_at"] is None
    assert await rows(bot, "role_audit.revert_failed")
    one.refuses = False
    assert (await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)).ok
    assert one.wears(PRONOUN)


async def test_reverting_a_timed_list_role_is_not_read_as_by_hand_and_asks_no_event(bot):
    from black_bloc import timed_roles as timed

    await timed.add(bot.db, GUILD, TIMED, "Runner")
    one = FakeMember(bot.guild, 1, TIMED)
    await grants.add_grant(bot.db, GUILD, 1, TIMED, grants.STAFF)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    was = type("Before", (), {"id": 1, "guild": bot.guild, "roles": list(one.roles)})()
    await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    after = type("After", (), {"id": 1, "guild": bot.guild, "roles": list(one.roles)})()
    await RoleMenus(bot).on_member_update(was, after)
    assert await rows(bot, "role.changed_by_hand") == []
    cur = await bot.db.conn.execute("SELECT COUNT(*) AS n FROM timed_role_prompts")
    assert (await cur.fetchone())["n"] == 0


async def test_revert_opens_no_second_grant_when_one_was_given_meanwhile(bot):
    FakeMember(bot.guild, 1, TIMED)
    await grants.add_grant(bot.db, GUILD, 1, TIMED, grants.STAFF)
    run_id = await ran(bot)
    done = await act.remove_checked(bot, bot.guild, STAFF_ID, run_id, [1])
    await grants.add_grant(bot.db, GUILD, 1, TIMED, grants.MANUAL)
    await act.revert(bot, bot.guild, STAFF_ID, done.confirm_id)
    cur = await bot.db.conn.execute(
        "SELECT COUNT(*) AS n FROM role_grants WHERE removed_at IS NULL AND role_id = ?", (TIMED,)
    )
    assert (await cur.fetchone())["n"] == 1


async def test_a_run_from_the_website_logs_once_under_the_web_head(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    found = await act.run(bot, bot.guild, by=STAFF_ID, source=store.SITE, via="website")
    assert (await store.get_run(bot.db, found.run_id))["source"] == "site"
    [logged] = await rows(bot, "web.role_audit.ran")
    assert logged["via"] == "website" and await rows(bot, "role_audit.ran") == []
