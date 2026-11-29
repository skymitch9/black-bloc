import pytest

from black_bloc import role_audit_panel as rp
from black_bloc import role_audit_store as store
from tests.role_audit_fakes import (
    GUILD,
    HIGH,
    NOTICES,
    OTHER,
    PRONOUN,
    FakeInteraction,
    FakeMember,
    make_bot,
)


@pytest.fixture
async def bot(db):
    return await make_bot(db)


def labels(view):
    return [getattr(item, "label", None) for item in view.children if hasattr(item, "label")]


def pickers(view):
    return [item for item in view.children if hasattr(item, "options")]


def button(view, label):
    return next(item for item in view.children if getattr(item, "label", None) == label)


async def opened(bot):
    interaction = FakeInteraction(bot)
    await rp.open_panel(interaction)
    return interaction, interaction.edits[-1]["view"]


async def test_the_panel_lists_the_stored_run_and_draws_only_valid_moves(bot):
    FakeMember(bot.guild, 1, PRONOUN, HIGH)
    interaction, view = await opened(bot)
    shown = interaction.edits[-1]["embed"].description
    assert "<@1>: <@&200>" in shown
    assert "can't remove <@&300> (above Black Bloc's own role)" in shown
    assert labels(view) == ["Remove all checked", "Keep", "Run again"]
    [people] = pickers(view)
    assert [one.value for one in people.options] == ["1"]
    assert view.run_id == (await store.latest_run(bot.db, GUILD))["id"]


async def test_an_empty_list_draws_no_picker_and_no_remove(bot):
    interaction, view = await opened(bot)
    assert "Nobody without a member role" in interaction.edits[-1]["embed"].description
    assert pickers(view) == [] and labels(view) == ["Run again"]


async def test_a_refusal_is_said_and_no_panel_is_drawn(bot):
    await bot.store.set(GUILD, "role_audit_member_role_ids", [])
    interaction = FakeInteraction(bot)
    await rp.open_panel(interaction)
    assert interaction.edits == [] and "role_audit_member_role_ids" in interaction.said[0]


async def test_a_long_list_pages_at_25_with_one_picker_per_page(bot):
    for user_id in range(1, 31):
        FakeMember(bot.guild, user_id, PRONOUN)
    _, view = await opened(bot)
    assert len(pickers(view)[0].options) == 25 and "Next" in labels(view)
    interaction = FakeInteraction(bot)
    await button(view, "Next").callback(interaction)
    second = interaction.edits[-1]["view"]
    assert len(pickers(second)[0].options) == 5 and "Previous" in labels(second)
    assert "Next" not in labels(second)


async def test_remove_all_checked_asks_then_removes_only_the_ticked(bot):
    one = FakeMember(bot.guild, 1, PRONOUN)
    two = FakeMember(bot.guild, 2, OTHER)
    _, view = await opened(bot)
    view.picked = [1]
    interaction = FakeInteraction(bot)
    await button(view, "Remove all checked").callback(interaction)
    card = interaction.edits[-1]["view"]
    assert "Remove 1 roles from 1 people?" in interaction.edits[-1]["embed"].fields[0].value
    assert one.wears(PRONOUN)
    yes = FakeInteraction(bot)
    await button(card, "Remove them").callback(yes)
    assert not one.wears(PRONOUN) and two.wears(OTHER)
    assert "Removed 1 roles from 1 people." in yes.edits[-1]["content"]
    assert len(bot.channels[NOTICES].sent) == 1


async def test_remove_with_nobody_ticked_is_refused_in_words(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    _, view = await opened(bot)
    interaction = FakeInteraction(bot)
    await button(view, "Remove all checked").callback(interaction)
    assert interaction.said == ["Tick at least one person first."]


async def test_not_now_goes_back_to_the_panel_with_the_ticks(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    _, view = await opened(bot)
    view.picked = [1]
    asked = FakeInteraction(bot)
    await button(view, "Remove all checked").callback(asked)
    back = FakeInteraction(bot)
    await button(asked.edits[-1]["view"], "Not now").callback(back)
    assert back.edits[-1]["view"].picked == [1]


async def test_keep_then_stop_keeping_from_the_panel(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    _, view = await opened(bot)
    view.picked = [1]
    kept = FakeInteraction(bot)
    await button(view, "Keep").callback(kept)
    after = kept.edits[-1]["view"]
    assert "Kept: <@1>" in kept.edits[-1]["embed"].description
    assert "Stop keeping" in labels(after) and "Remove all checked" not in labels(after)
    after.kept_picked = [1]
    lifted = FakeInteraction(bot)
    await button(after, "Stop keeping").callback(lifted)
    assert [one.value for one in pickers(lifted.edits[-1]["view"])[0].options] == ["1"]


async def test_off_draws_no_remove_button(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    _, view = await opened(bot)
    await bot.store.set(GUILD, "role_audit_mode", "off")
    view.draw(bot, bot.guild)
    assert "Remove all checked" not in labels(view)


async def test_a_move_by_someone_no_longer_staff_is_refused(bot):
    FakeMember(bot.guild, 1, PRONOUN)
    _, view = await opened(bot)
    interaction = FakeInteraction(bot, staff=False)
    await button(view, "Run again").callback(interaction)
    assert interaction.edits == [] and "staff only" in interaction.said[0]


class Origin:
    origin = "https://site.example"


def links(view):
    return [item for item in view.children if getattr(item, "url", None)]


async def test_a_list_longer_than_the_nudge_says_so_and_links_to_the_audit_on_the_site(bot):
    bot.settings = Origin()
    await bot.store.set(GUILD, "role_audit_site_nudge_over", 2)
    for user_id in (1, 2, 3):
        FakeMember(bot.guild, user_id, PRONOUN)
    interaction, view = await opened(bot)
    lines = interaction.edits[-1]["embed"].description.splitlines()
    assert lines[1] == "3 people are on this list — finish it on the website."
    [link] = links(view)
    assert link.url == "https://site.example/members.html#audit"
    assert link.label == "Finish on the website"
    assert "Remove all checked" in labels(view)


async def test_a_list_at_the_nudge_or_under_draws_neither(bot):
    bot.settings = Origin()
    await bot.store.set(GUILD, "role_audit_site_nudge_over", 2)
    for user_id in (1, 2):
        FakeMember(bot.guild, user_id, PRONOUN)
    interaction, view = await opened(bot)
    assert "website" not in interaction.edits[-1]["embed"].description
    assert links(view) == []


async def test_the_nudge_words_are_settings_and_a_blank_origin_draws_no_link(bot):
    bot.settings = type("Blank", (), {"origin": ""})()
    await bot.store.set(GUILD, "role_audit_site_nudge_over", 0)
    await bot.store.set(GUILD, "role_audit_site_nudge_line", "Go to the site ({people})")
    FakeMember(bot.guild, 1, PRONOUN)
    interaction, view = await opened(bot)
    assert "Go to the site (1)" in interaction.edits[-1]["embed"].description
    assert links(view) == []
    assert rp.site_url(bot) is None


async def test_the_default_nudge_is_25_so_the_30_person_list_carries_the_link(bot):
    bot.settings = Origin()
    for user_id in range(1, 31):
        FakeMember(bot.guild, user_id, PRONOUN)
    _, view = await opened(bot)
    assert len(links(view)) == 1 and len(pickers(view)[0].options) == 25
