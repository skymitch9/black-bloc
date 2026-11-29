import re

import pytest

from black_bloc import role_audit_act as act
from black_bloc import role_audit_buttons as buttons
from tests.role_audit_fakes import GUILD, PRONOUN, FakeInteraction, FakeMember, make_bot


@pytest.fixture
async def bot(db):
    return await make_bot(db)


def test_the_custom_ids_round_trip_through_their_templates():
    assert re.fullmatch(buttons.REVERT_TEMPLATE, buttons.revert_id(12))["confirm_id"] == "12"
    assert re.fullmatch(buttons.OPEN_TEMPLATE, buttons.OPEN_ID)


async def test_the_views_carry_the_staff_editable_labels(bot):
    await bot.store.set(GUILD, "role_audit_revert_button", "Undo")
    [revert] = buttons.revert_view(bot, GUILD, 3).children
    [opener] = buttons.open_view(bot, GUILD).children
    assert (revert.item.label, revert.custom_id) == ("Undo", "raudit:revert:3")
    assert (opener.item.label, opener.custom_id) == ("Open the audit", "raudit:open")


async def test_revert_on_the_notice_puts_the_roles_back(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    found = await act.run(bot, bot.guild)
    done = await act.remove_checked(bot, bot.guild, 55, found.run_id, [1])
    interaction = FakeInteraction(bot)
    await buttons.RevertButton(done.confirm_id).callback(interaction)
    assert one.wears(PRONOUN) and "Put back 1 roles on 1 people." in interaction.said[0]


async def test_revert_and_open_refuse_someone_who_is_not_staff(bot):
    for item in (buttons.RevertButton(1), buttons.OpenButton()):
        interaction = FakeInteraction(bot, staff=False)
        await item.callback(interaction)
        assert "staff only" in interaction.said[0]


async def test_open_on_the_daily_post_opens_the_panel(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    interaction = FakeInteraction(bot)
    await buttons.OpenButton().callback(interaction)
    assert "<@1>" in interaction.edits[-1]["embed"].description
