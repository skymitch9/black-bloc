from datetime import UTC, datetime

import pytest

from black_bloc import role_audit_act as act
from black_bloc import role_audit_daily as daily
from black_bloc import role_audit_rules as rules
from tests.role_audit_fakes import GUILD, MEMBER, PRONOUN, STAFF, FakeMember, make_bot

LIVE = 204
BIRTHDAY = 205
MARATHON = 206


@pytest.fixture
async def bot(db):
    found = await make_bot(db)
    found.guild.role(MEMBER).name = "Member"
    found.guild.role(STAFF).name = "Staff"
    return found


async def test_off_and_a_blank_member_role_have_no_rules_to_post(bot):
    assert rules.refusal(bot, bot.guild) is None
    await bot.store.set(GUILD, "role_audit_member_role_ids", [])
    assert rules.refusal(bot, bot.guild) == "no_member_role"
    await bot.store.set(GUILD, "role_audit_member_role_ids", [MEMBER])
    await bot.store.set(GUILD, "role_audit_mode", "off")
    assert rules.refusal(bot, bot.guild) == act.OFF


async def test_the_member_sentence_names_the_member_roles_and_follows_the_key(bot):
    assert "does not wear **Member**, bots excepted" in rules.member_rule(bot, bot.guild)
    bot.guild.role(PRONOUN).name = "Friend"
    await bot.store.set(GUILD, "role_audit_member_role_ids", [MEMBER, PRONOUN])
    assert "does not wear **Member** or **Friend**" in rules.member_rule(bot, bot.guild)


async def test_the_member_sentence_matches_who_the_audit_lists(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    FakeMember(bot.guild, 2, MEMBER, PRONOUN)
    FakeMember(bot.guild, 3, PRONOUN).bot = True
    found = await act.run(bot, bot.guild)
    assert [one.user_id for one in found.people] == [1]


async def test_the_skip_sentence_names_the_skipped_roles_and_is_absent_when_blank(bot):
    assert rules.skip_rule(bot, bot.guild) == "Anyone who wears **Staff** is never on the audit."
    FakeMember(bot.guild, 1, STAFF, PRONOUN)
    assert (await act.run(bot, bot.guild)).people == []
    await bot.store.set(GUILD, "role_audit_skip_role_ids", [])
    assert rules.skip_rule(bot, bot.guild) is None
    assert not any("never on the audit" in one for one in rules.sentences(bot, bot.guild))


async def test_the_daily_sentence_follows_the_hour_and_the_time_zone(bot):
    await bot.store.set(GUILD, "default_timezone", "America/Phoenix")
    await bot.store.set(GUILD, "role_audit_hour", 7)
    said = rules.daily_rule(bot, bot.guild)
    assert "in the 07:00 hour (America/Phoenix)" in said
    assert "only when someone new is on the list" in said


async def test_the_daily_sentence_is_what_the_daily_run_does(bot):
    await bot.store.set(GUILD, "default_timezone", "UTC")
    await bot.store.set(GUILD, "role_audit_hour", 7)
    FakeMember(bot.guild, 1, PRONOUN)
    at = datetime(2026, 11, 29, 6, 5, tzinfo=UTC)
    assert await daily.run_daily(bot, bot.guild, at) == daily.NOT_YET
    assert await daily.run_daily(bot, bot.guild, at.replace(hour=7)) == daily.POSTED
    assert await daily.run_daily(bot, bot.guild, at.replace(day=30, hour=7)) == daily.QUIET


async def test_the_confirm_sentence_follows_the_stale_minutes(bot):
    await bot.store.set(GUILD, "role_audit_stale_minutes", 15)
    said = rules.confirm_rule(bot, bot.guild)
    assert "until a staff member ticks people on the list and confirms" in said
    assert "older than 15 minutes is run again first" in said


async def test_the_never_sentence_names_each_re_applied_role_from_its_key_and_not_marathon(bot):
    assert rules.never_rule(bot, bot.guild).endswith(
        "managed by Discord or an app, a role at or above Black Bloc's own."
    )
    bot.guild.role(LIVE).name = "Live"
    bot.guild.role(BIRTHDAY).name = "Birthday"
    bot.guild.role(MARATHON).name = "Marathon"
    await bot.store.set(GUILD, "golive_live_role_id", LIVE)
    await bot.store.set(GUILD, "birthday_role_id", BIRTHDAY)
    await bot.store.set(GUILD, "marathon_role_id", MARATHON)
    said = rules.never_rule(bot, bot.guild)
    assert "**Live**" in said and "**Birthday**" in said and "Marathon" not in said


async def test_the_never_sentence_is_what_the_rule_decides(bot):
    await bot.store.set(GUILD, "golive_live_role_id", LIVE)
    bot.guild.role(LIVE)
    bot.guild.role(301, managed=True)
    bot.guild.role(302, position=50)
    FakeMember(bot.guild, 1, LIVE, 301, 302, PRONOUN)
    [person] = (await act.run(bot, bot.guild)).people
    assert [v.role_id for v in person.removable] == [PRONOUN]


async def test_the_dm_sentence_flips_with_role_audit_dm(bot):
    assert rules.dm_rule(bot, bot.guild) == "Nobody is sent a DM when their roles are removed."
    await bot.store.set(GUILD, "role_audit_dm", True)
    assert rules.dm_rule(bot, bot.guild) == (
        "A person whose roles are removed is sent a DM naming them."
    )


async def test_the_dm_sentence_is_what_a_removal_does(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    found = await act.run(bot, bot.guild)
    await act.remove_checked(bot, bot.guild, 55, found.run_id, [1])
    assert one.dms == []
    await bot.store.set(GUILD, "role_audit_dm", True)
    two = FakeMember(bot.guild, 2, PRONOUN)
    found = await act.run(bot, bot.guild)
    await act.remove_checked(bot, bot.guild, 55, found.run_id, [2])
    assert len(two.dms) == 1


async def test_the_keep_sentence_is_what_keep_does(bot):
    assert "**Keep** a person" in rules.keep_rule(bot, bot.guild)
    FakeMember(bot.guild, 1, PRONOUN)
    await act.keep(bot, bot.guild, 55, [1])
    assert (await act.run(bot, bot.guild)).people == []
    await act.unkeep(bot, bot.guild, 55, [1])
    assert [p.user_id for p in (await act.run(bot, bot.guild)).people] == [1]


async def test_the_revert_sentence_is_what_revert_does(bot):
    assert "**Revert** puts back what it took, once" in rules.revert_rule(bot, bot.guild)
    one = FakeMember(bot.guild, 1, PRONOUN)
    found = await act.run(bot, bot.guild)
    done = await act.remove_checked(bot, bot.guild, 55, found.run_id, [1])
    assert (await act.revert(bot, bot.guild, 55, done.confirm_id)).ok and one.wears(PRONOUN)
    assert not (await act.revert(bot, bot.guild, 55, done.confirm_id)).ok


async def test_the_post_stays_inside_one_discord_message_however_many_roles(bot):
    many = list(range(1000, 1300))
    for role_id in many:
        bot.guild.role(role_id).name = "x" * 90
    await bot.store.set(GUILD, "role_audit_member_role_ids", many)
    await bot.store.set(GUILD, "role_audit_skip_role_ids", many)
    said = rules.text(bot, bot.guild)
    assert len(said) <= rules.LIMIT
    assert said.startswith(rules.TITLE) and "more" in said


async def test_a_role_name_cannot_break_out_of_its_bold(bot):
    bot.guild.role(MEMBER).name = "**@everyone**"
    assert "\\*\\*" in rules.member_rule(bot, bot.guild)
