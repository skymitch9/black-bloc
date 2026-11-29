import json

import pytest

from black_bloc import role_audit_seed as seed
from black_bloc.config import load_settings
from black_bloc.settings_store import SettingsStore

GUILD = 7
MEMBER = 100
STAFF = 101


class Bot:
    def __init__(self, db, store):
        self.db = db
        self.store = store


@pytest.fixture
async def bot(db):
    store = SettingsStore(db, load_settings(_env_file=None))
    await store.load()
    return Bot(db, store)


async def marathon_keys(bot, member=(MEMBER,), optout=(STAFF,)):
    await bot.store.set(GUILD, "marathon_member_role_ids", list(member))
    await bot.store.set(GUILD, "marathon_optout_role_ids", list(optout))


async def migrated(bot):
    cur = await bot.db.conn.execute(
        "SELECT details FROM action_log WHERE kind = 'settings.migrated' ORDER BY id"
    )
    return [json.loads(row["details"]) for row in await cur.fetchall()]


async def test_a_fresh_guild_gets_both_keys_copied_skip_key_first(bot):
    await marathon_keys(bot)
    written = []
    real = bot.store.set

    async def watched(guild_id, key, value, **kwargs):
        written.append(key)
        return await real(guild_id, key, value, **kwargs)

    bot.store.set = watched
    await seed.apply(bot)
    assert bot.store.get(GUILD, "role_audit_member_role_ids") == [MEMBER]
    assert bot.store.get(GUILD, "role_audit_skip_role_ids") == [STAFF]
    assert written == ["role_audit_skip_role_ids", "role_audit_member_role_ids"]
    [row] = await migrated(bot)
    assert row["build"] == seed.BUILD
    assert set(row["copied"]) == {"role_audit_member_role_ids", "role_audit_skip_role_ids"}


@pytest.mark.parametrize("stored", [[], [555]])
async def test_an_audit_key_already_stored_even_blank_is_never_overwritten(bot, stored):
    await marathon_keys(bot)
    await bot.store.set(GUILD, "role_audit_member_role_ids", stored)
    await seed.apply(bot)
    assert bot.store.get(GUILD, "role_audit_member_role_ids") == stored
    assert bot.store.get(GUILD, "role_audit_skip_role_ids") == [STAFF]


async def test_a_second_boot_does_nothing_and_a_later_deliberate_blank_stays_blank(bot):
    await marathon_keys(bot)
    await seed.apply(bot)
    await bot.store.clear(GUILD, "role_audit_member_role_ids")
    await bot.store.clear(GUILD, "role_audit_skip_role_ids")
    assert await seed.apply(bot) == {}
    assert bot.store.get(GUILD, "role_audit_member_role_ids") == []
    assert bot.store.get(GUILD, "role_audit_skip_role_ids") == []
    assert len(await migrated(bot)) == 1


async def test_blank_marathon_keys_leave_the_audit_keys_blank_and_mark_the_guild(bot):
    await marathon_keys(bot, member=(), optout=())
    assert await seed.apply(bot) == {GUILD: {}}
    assert not bot.store.is_stored(GUILD, "role_audit_member_role_ids")
    assert not bot.store.is_stored(GUILD, "role_audit_skip_role_ids")
    assert await seed.seeded(bot.db, GUILD)
    assert await migrated(bot) == []


async def test_a_guild_with_no_marathon_keys_is_marked_so_a_later_marathon_key_never_seeds(bot):
    await bot.store.set(GUILD, "role_audit_hour", 9)
    await seed.apply(bot)
    await marathon_keys(bot)
    await seed.apply(bot)
    assert not bot.store.is_stored(GUILD, "role_audit_member_role_ids")
