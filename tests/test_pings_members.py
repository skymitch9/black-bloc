"""Member-only ping picking: who the switch refuses, read with the role audit's own rule."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from black_bloc import pings_members as members
from black_bloc import role_audit_store as audit_store
from black_bloc.config import load_settings
from black_bloc.settings_store import (
    PINGS_MEMBER_ONLY_KEY,
    PINGS_MEMBER_ONLY_SAID_KEY,
    ROLE_AUDIT_MEMBER_ROLES_KEY,
    ROLE_AUDIT_SKIP_ROLES_KEY,
    SettingsStore,
)

GUILD = 7
MEMBER_ROLE = 61
STAFF_ROLE = 62
OTHER_ROLE = 63


def a_role(role_id, name):
    return SimpleNamespace(id=role_id, name=name, position=1, managed=False)


class FakeGuild:
    def __init__(self):
        self.id = GUILD
        self.roles = [
            a_role(MEMBER_ROLE, "Member"),
            a_role(STAFF_ROLE, "Staff"),
            a_role(OTHER_ROLE, "Pronouns"),
        ]

    def get_role(self, role_id):
        return next((role for role in self.roles if role.id == int(role_id)), None)


def a_person(user_id, *role_ids, bot=False):
    guild = FakeGuild()
    return SimpleNamespace(
        id=user_id, bot=bot, roles=[guild.get_role(one) for one in role_ids]
    )


@pytest.fixture
async def bot(db, monkeypatch):
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    settings = load_settings(_env_file=None, test_mode=True, test_channel_id=222)
    store = SettingsStore(db, settings)
    await store.load()
    await store.set(GUILD, ROLE_AUDIT_MEMBER_ROLES_KEY, [MEMBER_ROLE])
    await store.set(GUILD, ROLE_AUDIT_SKIP_ROLES_KEY, [STAFF_ROLE])
    return SimpleNamespace(db=db, store=store, settings=settings)


async def test_the_switch_ships_off_and_refuses_nobody(bot):
    guest = a_person(900, OTHER_ROLE)

    assert bot.store.get(GUILD, PINGS_MEMBER_ONLY_KEY) is False
    assert await members.is_guest(bot, FakeGuild(), guest) is False
    assert await members.refusal(bot, FakeGuild(), guest) is None
    assert members.staff_line(bot, GUILD) is None


async def test_on_it_refuses_exactly_who_the_role_audit_would_list(bot):
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_KEY, True)
    await audit_store.keep(bot.db, GUILD, 904, by=5)
    guild = FakeGuild()

    assert await members.is_guest(bot, guild, a_person(900)) is True
    assert await members.is_guest(bot, guild, a_person(901, OTHER_ROLE)) is True
    assert await members.is_guest(bot, guild, a_person(902, MEMBER_ROLE)) is False
    assert await members.is_guest(bot, guild, a_person(903, STAFF_ROLE)) is False
    assert await members.is_guest(bot, guild, a_person(904)) is False
    assert await members.is_guest(bot, guild, a_person(905, bot=True)) is False


async def test_the_refusal_says_what_happened_names_the_role_and_how_to_get_it(bot):
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_KEY, True)

    said = await members.refusal(bot, FakeGuild(), a_person(900))

    assert "nothing was changed" in said
    assert "**Member**" in said
    assert "ask staff" in said


async def test_a_blank_member_role_refuses_nobody_and_staff_are_told(bot):
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_KEY, True)
    await bot.store.set(GUILD, ROLE_AUDIT_MEMBER_ROLES_KEY, [])

    assert await members.refusal(bot, FakeGuild(), a_person(900)) is None
    assert "nobody is refused" in members.staff_line(bot, GUILD)


async def test_staff_words_that_will_not_fill_fall_back_to_the_shipped_ones(bot):
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_KEY, True)
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_SAID_KEY, "No pings for you, {role}.")

    assert await members.refusal(bot, FakeGuild(), a_person(900)) == "No pings for you, Member."


def test_a_broken_template_falls_back_instead_of_raising():
    store = SimpleNamespace(get=lambda _guild, _key: "{nope}")
    said = members.word(SimpleNamespace(store=store), GUILD, PINGS_MEMBER_ONLY_SAID_KEY, role="M")

    assert "**M**" in said


async def test_on_with_onboarding_unmanaged_staff_are_told_the_old_prompts_stay(bot):
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_KEY, True)
    assert members.staff_lines(bot, GUILD) == []

    await bot.store.set(GUILD, "pings_onboarding_managed", False)

    said = members.staff_lines(bot, GUILD)
    assert len(said) == 1 and "pings_onboarding_managed is off" in said[0]
    assert "still there" in said[0] and "Server Settings ▸ Onboarding" in said[0]


async def test_the_switch_off_says_nothing_whatever_onboarding_is(bot):
    await bot.store.set(GUILD, "pings_onboarding_managed", False)
    await bot.store.set(GUILD, ROLE_AUDIT_MEMBER_ROLES_KEY, [])

    assert members.staff_lines(bot, GUILD) == []
    assert members.unmanaged(bot, GUILD) is False


async def test_a_prompt_members_only_had_to_leave_is_named_to_staff_until_it_goes(bot):
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_KEY, True)
    members.note_left(bot, GUILD, ["What_should ping you?"])

    said = members.staff_lines(bot, GUILD)
    assert len(said) == 1 and r"**What\_should ping you?**" in said[0]
    assert "Server Settings ▸ Onboarding" in said[0]

    await bot.store.set(GUILD, "pings_onboarding_managed", False)
    assert not any("staff have put options" in one for one in members.staff_lines(bot, GUILD))
    await bot.store.set(GUILD, "pings_onboarding_managed", True)

    members.note_left(bot, GUILD, ())
    assert members.staff_lines(bot, GUILD) == []
    members.note_left(bot, GUILD, ["Pings?"])
    await bot.store.set(GUILD, PINGS_MEMBER_ONLY_KEY, False)
    assert members.staff_lines(bot, GUILD) == []
