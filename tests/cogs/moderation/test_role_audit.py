from datetime import UTC, datetime

import pytest

from black_bloc import role_audit_buttons as buttons
from black_bloc.cogs.moderation.role_audit import RoleAudit
from black_bloc.settings_store import DB_UNAVAILABLE
from tests.role_audit_fakes import PRONOUN, FakeInteraction, FakeMember, make_bot


@pytest.fixture
async def bot(db):
    found = await make_bot(db)
    found.guilds = [found.guild]
    found.added = []
    found.add_dynamic_items = lambda *items: found.added.extend(items)
    return found


async def test_the_command_opens_the_panel_for_staff(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    interaction = FakeInteraction(bot)
    await RoleAudit(bot).roleaudit.callback(RoleAudit(bot), interaction)
    assert "<@1>" in interaction.edits[-1]["embed"].description


async def test_the_command_refuses_someone_who_is_not_staff(bot):
    interaction = FakeInteraction(bot, staff=False)
    await RoleAudit(bot).roleaudit.callback(RoleAudit(bot), interaction)
    assert interaction.edits == [] and "staff only" in interaction.said[0]


async def test_the_command_says_so_when_the_database_is_down(bot):
    cog = RoleAudit(bot)
    interaction = FakeInteraction(bot)
    bot.db = type("Down", (), {"is_connected": False})()
    await cog.roleaudit.callback(cog, interaction)
    assert interaction.said == [DB_UNAVAILABLE]


async def test_the_buttons_survive_a_restart(bot):
    cog = RoleAudit(bot)
    await cog.cog_load()
    cog._daily.cancel()
    assert set(bot.added) == set(buttons.DYNAMIC_ITEMS)


async def test_one_tick_runs_every_guild_and_the_loop_reports_its_health(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    await bot.store.set(bot.guild.id, "default_timezone", "UTC")
    cog = RoleAudit(bot)
    assert cog.loop_health("_daily") == (None, None)
    await cog.run_once(datetime(2026, 11, 29, 10, 5, tzinfo=UTC))
    assert len(bot.channels[900].sent) == 1
    assert cog.loop_health("elsewhere") == (None, None)
