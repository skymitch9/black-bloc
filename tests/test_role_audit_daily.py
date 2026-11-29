import json
from datetime import UTC, datetime

import pytest

from black_bloc import role_audit_daily as daily
from black_bloc import role_audit_store as store
from tests.role_audit_fakes import GUILD, MEMBER, NOTICES, OTHER, PRONOUN, FakeMember, make_bot

IN_THE_HOUR = datetime(2026, 11, 29, 17, 5, tzinfo=UTC)
LATER_THAT_HOUR = datetime(2026, 11, 29, 17, 40, tzinfo=UTC)
BEFORE = datetime(2026, 11, 29, 16, 59, tzinfo=UTC)
NEXT_DAY = datetime(2026, 11, 30, 17, 5, tzinfo=UTC)
DAY_AFTER = datetime(2026, 12, 1, 17, 5, tzinfo=UTC)


@pytest.fixture
async def bot(db):
    found = await make_bot(db)
    await found.store.set(GUILD, "default_timezone", "America/Phoenix")
    return found


def posts(bot):
    return bot.channels[NOTICES].sent


async def rows(bot, kind):
    cur = await bot.db.conn.execute(
        "SELECT details FROM action_log WHERE kind = ? ORDER BY id", (kind,)
    )
    return [json.loads(row["details"]) for row in await cur.fetchall()]


async def test_it_runs_only_in_its_hour_in_the_guild_time_zone(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    assert await daily.run_daily(bot, bot.guild, BEFORE) == daily.NOT_YET
    assert await store.latest_run(bot.db, GUILD) is None
    assert await daily.run_daily(bot, bot.guild, IN_THE_HOUR) == daily.POSTED
    assert (await store.latest_run(bot.db, GUILD))["source"] == store.DAILY


async def test_it_runs_once_a_day(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    await daily.run_daily(bot, bot.guild, IN_THE_HOUR)
    assert await daily.run_daily(bot, bot.guild, LATER_THAT_HOUR) == daily.DONE_TODAY
    assert len(posts(bot)) == 1


async def test_the_post_names_the_new_people_and_carries_the_open_button(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    await daily.run_daily(bot, bot.guild, IN_THE_HOUR)
    [post] = posts(bot)
    assert "<@1>" in post.content and "<@&200>" in post.content
    assert post.view.children[0].custom_id == "raudit:open"
    assert (await rows(bot, "role_audit.posted"))[0]["users"] == [1]


async def test_nobody_new_is_silent_and_a_new_person_is_named_alone(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    await daily.run_daily(bot, bot.guild, IN_THE_HOUR)
    assert await daily.run_daily(bot, bot.guild, NEXT_DAY) == daily.QUIET
    assert len(posts(bot)) == 1
    FakeMember(bot.guild, 2, OTHER)
    assert await daily.run_daily(bot, bot.guild, DAY_AFTER) == daily.POSTED
    assert "<@2>" in posts(bot)[1].content and "<@1>" not in posts(bot)[1].content


async def test_nobody_at_all_posts_nothing(bot):
    assert await daily.run_daily(bot, bot.guild, IN_THE_HOUR) == daily.QUIET
    assert posts(bot) == [] and await rows(bot, "role_audit.posted") == []


async def test_a_person_who_left_the_list_is_new_again_when_they_return(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    await daily.run_daily(bot, bot.guild, IN_THE_HOUR)
    one.roles.append(bot.guild.role(MEMBER))
    await daily.run_daily(bot, bot.guild, NEXT_DAY)
    assert await store.announced_ids(bot.db, GUILD) == set()
    one.roles = [r for r in one.roles if r.id != MEMBER]
    assert await daily.run_daily(bot, bot.guild, DAY_AFTER) == daily.POSTED
    assert len(posts(bot)) == 2


async def test_a_refusal_is_silent_and_leaves_the_day_to_try_again(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    bot.guild.chunked = False
    assert await daily.run_daily(bot, bot.guild, IN_THE_HOUR) == "not_chunked"
    assert await store.last_day(bot.db, GUILD) is None and posts(bot) == []
    bot.guild.chunked = True
    assert await daily.run_daily(bot, bot.guild, LATER_THAT_HOUR) == daily.POSTED


async def test_off_does_nothing(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    await bot.store.set(GUILD, "role_audit_mode", "off")
    assert await daily.run_daily(bot, bot.guild, IN_THE_HOUR) is None
    assert await store.latest_run(bot.db, GUILD) is None


async def test_a_post_that_fails_announces_nobody(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    await bot.store.set(GUILD, "role_audit_channel_id", 12345)
    assert await daily.run_daily(bot, bot.guild, IN_THE_HOUR) == daily.FAILED
    assert await store.announced_ids(bot.db, GUILD) == set()
    assert await rows(bot, "role_audit.post_failed")
