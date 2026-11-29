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


class ClosedGuard:
    def allows_channel(self, _channel_id):
        return False

    def refusal_message(self):
        return "Test mode."


async def rules_of(bot, interaction):
    cog = RoleAudit(bot)
    await cog.roleaudit.callback(cog, interaction, rules=True)
    return interaction


async def test_rules_posts_publicly_in_the_channel_and_opens_no_panel(bot):
    interaction = await rules_of(bot, FakeInteraction(bot))
    [posted] = interaction.response.messages
    assert posted["content"].startswith("**Role audit rules**")
    assert posted.get("ephemeral") is not True
    assert posted["allowed_mentions"].everyone is False
    assert interaction.edits == []


async def test_rules_refuse_privately_while_the_member_role_is_unset(bot):
    await bot.store.set(bot.guild.id, "role_audit_member_role_ids", [])
    [said] = (await rules_of(bot, FakeInteraction(bot))).response.messages
    assert said["ephemeral"] is True and "role_audit_member_role_ids" in said["content"]


async def test_rules_refuse_privately_while_the_audit_is_off(bot):
    await bot.store.set(bot.guild.id, "role_audit_mode", "off")
    interaction = await rules_of(bot, FakeInteraction(bot))
    assert "The role audit is off" in interaction.said[0]


async def test_rules_are_staff_only(bot):
    interaction = await rules_of(bot, FakeInteraction(bot, staff=False))
    assert "staff only" in interaction.said[0]


async def test_rules_honour_the_test_mode_guard(bot):
    bot.guard = ClosedGuard()
    interaction = await rules_of(bot, FakeInteraction(bot))
    assert interaction.said == ["Test mode."]
