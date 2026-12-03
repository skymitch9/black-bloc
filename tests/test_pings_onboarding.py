"""C5: every path here is proved with fakes — no Community guild was available to the build."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from black_bloc import pings
from black_bloc import pings_members as members
from black_bloc import pings_onboarding as onboarding
from black_bloc.cogs.community.role_menus import get_menu, set_message
from black_bloc.config import load_settings
from black_bloc.settings_store import PINGS_ONBOARDING_TITLE, SettingsStore

GUILD = 7
LOG_CHANNEL = 222
STREAMER = 900
FAN = 901
STAFF = 5


class FakeRole:
    def __init__(self, role_id, name):
        self.id = role_id
        self.name = name
        self.members = []
        self.deleted = False

    def is_assignable(self):
        return True

    async def delete(self, reason=None):
        self.deleted = True


class FakeMember:
    def __init__(self, guild, user_id, display_name="Alice"):
        self.id = user_id
        self.guild = guild
        self.display_name = display_name
        self.name = display_name
        self.bot = False
        self.roles = []
        guild.members[user_id] = self

    async def add_roles(self, *roles, reason=None):
        self.roles += [role for role in roles if role not in self.roles]

    async def remove_roles(self, *roles, reason=None):
        self.roles = [role for role in self.roles if role not in roles]


class FakeChannel:
    def __init__(self, channel_id=LOG_CHANNEL):
        self.id = channel_id
        self.messages = []
        self.deleted = []

    async def send(self, content=None, **kwargs):
        found = SimpleNamespace(id=9000 + len(self.messages), content=content)
        self.messages.append(found)
        return found

    def get_partial_message(self, message_id):
        channel = self

        class Partial:
            async def delete(self_inner):
                channel.deleted.append(message_id)

        return Partial()


class FakeGuild:
    """Onboarding as discord.py hands it over: prompts in, prompts out, nothing else touched."""

    def __init__(self, features=("COMMUNITY",)):
        self.id = GUILD
        self.features = list(features)
        self.roles = []
        self.members = {}
        self.channel = FakeChannel()
        self.prompts: list = []
        self.default_channel_ids = {55, 66}
        self.enabled = True
        self.writes: list = []
        self.refuse = None

    def get_role(self, role_id):
        return next((role for role in self.roles if role.id == int(role_id)), None)

    def get_member(self, user_id):
        return self.members.get(int(user_id))

    def get_channel(self, channel_id):
        return self.channel if channel_id == self.channel.id else None

    def add_role(self, role):
        self.roles.append(role)
        return role

    async def create_role(self, name=None, mentionable=False, reason=None):
        return self.add_role(FakeRole(1000 + len(self.roles), name))

    async def onboarding(self):
        return SimpleNamespace(
            prompts=list(self.prompts),
            default_channel_ids=set(self.default_channel_ids),
            enabled=self.enabled,
        )

    async def edit_onboarding(self, *, prompts=None, reason=None, **rest):
        if self.refuse is not None:
            raise self.refuse
        self.writes.append(list(prompts or []))
        self.prompts = list(prompts or [])
        return await self.onboarding()


class FakeBot:
    def __init__(self, db, store, settings, guild):
        self.db = db
        self.store = store
        self.settings = settings
        self.guild = guild
        self.guilds = [guild]
        self.guard = None

    def get_channel(self, channel_id):
        return self.guild.get_channel(channel_id)

    def get_guild(self, guild_id):
        return self.guild if self.guild.id == guild_id else None

    def add_view(self, view, message_id=None):
        return None


def a_foreign_prompt(title="Where are you from?"):
    return SimpleNamespace(
        id=99,
        title=title,
        options=[SimpleNamespace(id=1, title="Here", role_ids={4242}, description=None)],
        single_select=True,
        required=True,
        in_onboarding=True,
    )


@pytest.fixture
async def bot(db, monkeypatch):
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    settings = load_settings(_env_file=None, test_mode=True, test_channel_id=LOG_CHANNEL)
    store = SettingsStore(db, settings)
    await store.load()
    await store.set(GUILD, "log_channel_id", LOG_CHANNEL)
    await store.set(GUILD, "pings_mode", "on")
    return FakeBot(db, store, settings, FakeGuild())


@pytest.fixture
def streamer(bot):
    return FakeMember(bot.guild, STREAMER, "SuperNamu")


async def kinds(db):
    cur = await db.conn.execute("SELECT kind FROM action_log ORDER BY id")
    return [row["kind"] for row in await cur.fetchall()]


async def details(db, kind):
    cur = await db.conn.execute(
        "SELECT details FROM action_log WHERE kind = ? ORDER BY id DESC LIMIT 1", (kind,)
    )
    row = await cur.fetchone()
    return json.loads(row["details"]) if row and row["details"] else None


async def a_followed_streamer(bot, streamer, fan_id=FAN):
    await pings.saw_streaming(bot, bot.guild, streamer, "twitch", None)
    made = await pings.ensure_fan_role(bot, bot.guild, streamer, by=STAFF, staff=True)
    role = bot.guild.get_role(made.role_id)
    role.members.append(FakeMember(bot.guild, fan_id, f"fan{fan_id}"))
    return role


# --- the gate ------------------------------------------------------------------------------------


async def test_without_the_community_feature_every_move_refuses_in_words(bot, streamer):
    bot.guild.features = []
    await pings.setup_events_role(bot, bot.guild, by=STAFF)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.ok is False and result.reason == onboarding.NO_COMMUNITY_REASON
    assert "not a Community server" in result.message
    assert bot.guild.writes == []
    assert not [one for one in await kinds(bot.db) if one.startswith("pings.onboarding")]


async def test_the_managed_switch_off_stops_every_write(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await bot.store.set(GUILD, pings.ONBOARDING_MANAGED_KEY, False)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.reason == onboarding.NOT_MANAGED_REASON
    assert bot.guild.writes == []


async def test_nothing_worth_saying_writes_nothing_rather_than_an_empty_prompt(bot):
    """Discord will not take a prompt with no options on it, so Black Bloc never asks."""
    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.reason == onboarding.NOTHING_REASON
    assert bot.guild.writes == []


# --- what it writes ------------------------------------------------------------------------------


async def test_the_first_sync_writes_both_prompts_and_a_second_writes_nothing(bot, streamer):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await pings.setup_raidtrain_role(bot, bot.guild, by=STAFF)
    role = await a_followed_streamer(bot, streamer)

    first = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert first.ok and first.wrote and len(bot.guild.writes) == 1
    written = bot.guild.writes[0]
    assert [one.title for one in written] == [
        PINGS_ONBOARDING_TITLE,
        onboarding.STREAMER_PROMPT_TITLE,
    ]
    assert [one.title for one in written[0].options] == [
        onboarding.BOTH_OPTION,
        onboarding.RAID_OPTION,
    ]
    assert written[1].options[0].role_ids == {role.id}
    assert all(one.single_select is False and one.required is False for one in written)
    assert "pings.onboarding_synced" in await kinds(bot.db)

    again = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert again.ok and again.wrote is False
    assert again.reason == onboarding.UNCHANGED_REASON
    assert len(bot.guild.writes) == 1


async def test_a_foreign_prompt_is_carried_through_untouched(bot, streamer):
    foreign = a_foreign_prompt()
    bot.guild.prompts = [foreign]
    await pings.setup_events_role(bot, bot.guild, by=STAFF)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    written = bot.guild.writes[0]
    assert written[0] is foreign
    assert [one.title for one in written[1:]] == [PINGS_ONBOARDING_TITLE]
    assert result.foreign == 1
    assert (await details(bot.db, "pings.onboarding_synced"))["foreign_kept"] == 1

    unchanged = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)
    assert unchanged.wrote is False and len(bot.guild.writes) == 1


async def test_the_default_channels_and_the_enabled_flag_are_never_passed(bot):
    """`edit_onboarding` only sends what it is given, so passing prompts alone leaves the
    default channels and `enabled` exactly as Discord had them (measured in discord/http.py)."""
    await pings.setup_events_role(bot, bot.guild, by=STAFF)

    await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert bot.guild.default_channel_ids == {55, 66}
    assert bot.guild.enabled is True


async def test_discord_refusing_the_write_is_a_sentence_and_one_log_row(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    bot.guild.refuse = RuntimeError("Missing Permissions")

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.ok is False and result.reason == onboarding.REFUSED_REASON
    assert "Missing Permissions" in result.message
    assert "Manage Server" in result.message
    assert (await kinds(bot.db)).count("pings.onboarding_failed") == 1


async def test_a_read_discord_refuses_never_writes_anything(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)

    async def boom():
        raise RuntimeError("Missing Access")

    bot.guild.onboarding = boom

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.reason == onboarding.REFUSED_REASON and bot.guild.writes == []


# --- the streamer prompt -------------------------------------------------------------------------


async def test_the_streamer_prompt_is_most_followed_first_and_capped(bot):
    await bot.store.set(GUILD, pings.ONBOARDING_CAP_KEY, 2)
    for spot, followers in enumerate([1, 5, 3]):
        member = FakeMember(bot.guild, 800 + spot, f"streamer{spot}")
        role = await a_followed_streamer(bot, member, fan_id=7000 + spot)
        for extra in range(followers - 1):
            role.members.append(FakeMember(bot.guild, 7500 + spot * 10 + extra, "x"))

    options, more = await onboarding.streamer_options(bot, bot.guild)

    assert [title for title, _roles, _note in options] == ["streamer1 pings", "streamer2 pings"]
    assert more == 1


async def test_a_hidden_streamer_is_left_off_the_onboarding_prompt(bot, streamer):
    await a_followed_streamer(bot, streamer)
    await pings.hide_streamer(bot, bot.guild, STREAMER, by=STAFF)

    options, more = await onboarding.streamer_options(bot, bot.guild)

    assert options == () and more == 0


# --- taking over ---------------------------------------------------------------------------------


async def test_the_first_sync_takes_a_legacy_notifications_post_down(bot):
    from black_bloc.cogs.community.role_menus import create_menu

    setup = await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await create_menu(
        bot.db, GUILD, onboarding.NOTIFICATIONS_MENU, "Notifications", None, "multiple"
    )
    menu = await get_menu(bot.db, GUILD, onboarding.NOTIFICATIONS_MENU)
    await set_message(bot.db, menu["id"], LOG_CHANNEL, 4242)

    await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert bot.guild.channel.deleted == [4242]
    assert "pings.onboarding_took_over" in await kinds(bot.db)
    assert setup.role_id is not None

    await bot.store.set(GUILD, pings.ONBOARDING_TITLE_KEY, "Pings?")
    await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert (await kinds(bot.db)).count("pings.onboarding_took_over") == 1


# --- the staff card ------------------------------------------------------------------------------


async def test_the_card_says_what_the_prompts_hold_and_what_is_not_black_blocs(bot, streamer):
    bot.guild.prompts = [a_foreign_prompt()]
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await a_followed_streamer(bot, streamer)
    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    lines = onboarding.card_lines(bot.guild, result, managed_now=True, last="2026-09-17")

    said = "\n".join(lines)
    assert PINGS_ONBOARDING_TITLE in said and onboarding.STREAMER_PROMPT_TITLE in said
    assert "SuperNamu pings" in said
    assert "belong to somebody else" in said
    assert "Last written: 2026-09-17" in said


async def test_the_card_says_the_two_reasons_there_is_nothing_to_show(bot):
    """Both reasons stand on their own and both are said when both apply — a card that named
    only the Community half would read as if the managed switch were still on."""
    empty = onboarding.Result(True, onboarding.UNCHANGED_REASON, "")
    assert onboarding.card_lines(bot.guild, empty, managed_now=False) == [
        onboarding.CARD_NOT_MANAGED
    ]

    bot.guild.features = []
    assert onboarding.card_lines(bot.guild, empty, managed_now=True) == [
        onboarding.CARD_NO_COMMUNITY
    ]
    assert onboarding.card_lines(bot.guild, empty, managed_now=False) == [
        onboarding.CARD_NOT_MANAGED,
        onboarding.CARD_NO_COMMUNITY,
    ]


async def test_the_last_sync_comes_off_the_log_and_never_a_second_timestamp_key(bot):
    assert await onboarding.last_sync(bot, GUILD) is None

    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert await onboarding.last_sync(bot, GUILD) is not None


def test_the_no_community_refusal_says_the_fix_and_no_how_to_aside():
    assert onboarding.NO_COMMUNITY.endswith("Enable Community** first.")
    assert "is how" not in onboarding.NO_COMMUNITY


# --- member-only picking (pings_member_only) -----------------------------------------------------


async def a_synced_screen(bot, streamer):
    bot.guild.prompts = [a_foreign_prompt()]
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await a_followed_streamer(bot, streamer)
    await onboarding.reconcile(bot, bot.guild, by=STAFF)
    assert len(bot.guild.prompts) == 3


async def test_members_only_takes_black_blocs_prompts_off_and_leaves_the_rest(bot, streamer):
    await a_synced_screen(bot, streamer)
    foreign = bot.guild.prompts[0]
    await bot.store.set(GUILD, "pings_member_only", True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.ok and result.wrote and result.reason == onboarding.MEMBER_ONLY_REASON
    assert bot.guild.writes[-1] == [foreign]
    assert "off Discord's onboarding screen" in result.message
    found = await details(bot.db, "pings.onboarding_synced")
    assert found["member_only"] is True and found["prompts"] == []
    assert found["removed"] == [PINGS_ONBOARDING_TITLE, onboarding.STREAMER_PROMPT_TITLE]

    writes = len(bot.guild.writes)
    again = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)
    assert again.ok and again.wrote is False and len(bot.guild.writes) == writes


async def test_members_only_switched_back_off_puts_the_prompts_back(bot, streamer):
    await a_synced_screen(bot, streamer)
    await bot.store.set(GUILD, "pings_member_only", True)
    await onboarding.reconcile(bot, bot.guild, by=STAFF)

    await bot.store.set(GUILD, "pings_member_only", False)
    back = await onboarding.reconcile(bot, bot.guild, by=STAFF)

    assert back.wrote and [one.title for one in bot.guild.prompts[1:]] == [
        PINGS_ONBOARDING_TITLE,
        onboarding.STREAMER_PROMPT_TITLE,
    ]


async def test_members_only_never_writes_to_onboarding_black_bloc_does_not_manage(bot, streamer):
    await a_synced_screen(bot, streamer)
    writes = len(bot.guild.writes)
    await bot.store.set(GUILD, pings.ONBOARDING_MANAGED_KEY, False)
    await bot.store.set(GUILD, "pings_member_only", True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.reason == onboarding.NOT_MANAGED_REASON
    assert len(bot.guild.writes) == writes and len(bot.guild.prompts) == 3


async def test_members_only_with_nothing_of_ours_on_the_screen_writes_nothing(bot):
    bot.guild.prompts = [a_foreign_prompt()]
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await bot.store.set(GUILD, "pings_member_only", True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.ok and result.wrote is False and bot.guild.writes == []
    assert result.reason == onboarding.MEMBER_ONLY_REASON and result.foreign == 1


async def test_a_refused_member_only_write_is_a_sentence_and_one_log_row(bot, streamer):
    await a_synced_screen(bot, streamer)
    await bot.store.set(GUILD, "pings_member_only", True)
    bot.guild.refuse = RuntimeError("Missing Permissions")

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.ok is False and result.reason == onboarding.REFUSED_REASON
    assert (await kinds(bot.db)).count("pings.onboarding_failed") == 1


async def test_two_syncs_at_once_take_the_prompts_off_once(bot, streamer):
    import asyncio

    await a_synced_screen(bot, streamer)
    writes = len(bot.guild.writes)
    synced = (await kinds(bot.db)).count("pings.onboarding_synced")
    await bot.store.set(GUILD, "pings_member_only", True)
    read = bot.guild.onboarding

    async def slow_read():
        found = await read()
        await asyncio.sleep(0)
        return found

    bot.guild.onboarding = slow_read

    await asyncio.gather(
        onboarding.reconcile(bot, bot.guild), onboarding.reconcile(bot, bot.guild)
    )

    assert len(bot.guild.writes) == writes + 1
    assert (await kinds(bot.db)).count("pings.onboarding_synced") == synced + 1


async def test_members_only_offers_nothing_for_the_screen_and_the_card_says_why(bot, streamer):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await a_followed_streamer(bot, streamer)
    await bot.store.set(GUILD, "pings_member_only", True)

    wanted, more = await onboarding.wanted_prompts(bot, bot.guild)
    empty = onboarding.Result(True, onboarding.UNCHANGED_REASON, "", wanted=wanted, more=more)
    lines = onboarding.card_lines(
        bot.guild, empty, managed_now=True, member_only="Members only is on."
    )

    assert (wanted, more) == ([], 0)
    assert lines == ["Members only is on.", onboarding.CARD_NEVER_SYNCED]


# --- a refusal the sweep keeps meeting is said once ----------------------------------------------


async def failed_rows(db):
    return (await kinds(db)).count("pings.onboarding_failed")


async def test_a_refusal_the_sweep_meets_again_and_again_is_one_row(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    bot.guild.refuse = RuntimeError("Missing Permissions")

    said = [await onboarding.reconcile(bot, bot.guild) for _ in range(3)]

    assert await failed_rows(bot.db) == 1
    assert all(one.reason == onboarding.REFUSED_REASON for one in said)
    assert len({one.message for one in said}) == 1
    assert len(bot.guild.channel.messages) <= 1


async def test_a_new_reason_or_a_pass_that_gets_through_says_it_again(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    bot.guild.refuse = RuntimeError("Missing Permissions")
    await onboarding.reconcile(bot, bot.guild)

    bot.guild.refuse = RuntimeError("Missing Access")
    await onboarding.reconcile(bot, bot.guild)
    assert await failed_rows(bot.db) == 2

    bot.guild.refuse = None
    assert (await onboarding.reconcile(bot, bot.guild)).wrote
    bot.guild.refuse = RuntimeError("Missing Access")
    await bot.store.set(GUILD, pings.ONBOARDING_TITLE_KEY, "Pings?")
    await onboarding.reconcile(bot, bot.guild)
    assert await failed_rows(bot.db) == 3


async def test_a_restart_repeats_a_standing_refusal_at_most_once(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    bot.guild.refuse = RuntimeError("Missing Permissions")
    await onboarding.reconcile(bot, bot.guild)

    delattr(bot, onboarding.REFUSALS_ATTR)
    await onboarding.reconcile(bot, bot.guild)
    await onboarding.reconcile(bot, bot.guild)

    assert await failed_rows(bot.db) == 2


async def test_staff_pressing_sync_now_always_hear_the_refusal(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    bot.guild.refuse = RuntimeError("Missing Permissions")
    await onboarding.reconcile(bot, bot.guild)

    asked = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert "Missing Permissions" in asked.message and await failed_rows(bot.db) == 2


async def test_a_refused_write_that_would_empty_the_screen_says_so_truly(bot, streamer):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await a_followed_streamer(bot, streamer)
    await onboarding.reconcile(bot, bot.guild, by=STAFF)
    await bot.store.set(GUILD, "pings_member_only", True)
    bot.guild.refuse = RuntimeError("Invalid Form Body")

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.reason == onboarding.REFUSED_REASON
    assert "no prompts at all" in result.message and "Invalid Form Body" in result.message
    assert "prompt with no options" not in result.message
    assert (await details(bot.db, "pings.onboarding_failed"))["empty"] is True


async def test_with_the_switch_off_the_first_refusal_reads_exactly_as_before(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    bot.guild.refuse = RuntimeError("Missing Permissions")

    result = await onboarding.reconcile(bot, bot.guild)

    assert result.message == onboarding.REFUSED.format(why="RuntimeError: Missing Permissions")
    assert await details(bot.db, "pings.onboarding_failed") == {
        **await details(bot.db, "pings.onboarding_failed"),
        "reason": "RuntimeError: Missing Permissions",
    }
    assert "empty" not in await details(bot.db, "pings.onboarding_failed")


async def test_flipping_members_only_on_under_a_standing_refusal_says_it_once_more(bot, streamer):
    await a_synced_screen(bot, streamer)
    bot.guild.refuse = RuntimeError("Missing Permissions")
    await bot.store.set(GUILD, pings.ONBOARDING_TITLE_KEY, "Pings?")
    await onboarding.reconcile(bot, bot.guild)
    await onboarding.reconcile(bot, bot.guild)
    rows, messages = await failed_rows(bot.db), len(bot.guild.channel.messages)

    await bot.store.set(GUILD, "pings_member_only", True)
    flipped = await onboarding.reconcile(bot, bot.guild)
    await onboarding.reconcile(bot, bot.guild)
    await onboarding.reconcile(bot, bot.guild)

    assert rows == 1 and flipped.reason == onboarding.REFUSED_REASON
    assert await failed_rows(bot.db) == rows + 1
    assert len(bot.guild.channel.messages) == messages + 1


# --- a prompt is Black Bloc's because Black Bloc wrote it ----------------------------------------


def titles_on(guild):
    return [str(one.title) for one in guild.prompts]


async def test_a_renamed_prompt_title_replaces_the_old_prompt_instead_of_orphaning_it(
    bot, streamer
):
    await a_synced_screen(bot, streamer)
    await bot.store.set(GUILD, pings.ONBOARDING_TITLE_KEY, "Pings?")

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF)

    assert result.wrote
    assert titles_on(bot.guild) == [
        "Where are you from?",
        "Pings?",
        onboarding.STREAMER_PROMPT_TITLE,
    ]


async def test_members_only_takes_off_a_prompt_written_under_an_old_title(bot, streamer):
    await a_synced_screen(bot, streamer)
    await bot.store.set(GUILD, pings.ONBOARDING_TITLE_KEY, "Pings?")
    await bot.store.set(GUILD, "pings_member_only", True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF)

    assert result.wrote and titles_on(bot.guild) == ["Where are you from?"]


async def test_members_only_never_deletes_a_staff_prompt_black_bloc_never_wrote(bot):
    bot.guild.prompts = [a_foreign_prompt(PINGS_ONBOARDING_TITLE)]
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await bot.store.set(GUILD, "pings_member_only", True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.wrote is False and bot.guild.writes == []
    assert titles_on(bot.guild) == [PINGS_ONBOARDING_TITLE] and result.foreign == 1


async def test_what_black_bloc_last_wrote_comes_off_its_own_log_row(bot, streamer):
    assert await onboarding.written(bot, GUILD) is None

    await a_synced_screen(bot, streamer)
    assert await onboarding.written(bot, GUILD) == (
        PINGS_ONBOARDING_TITLE,
        onboarding.STREAMER_PROMPT_TITLE,
    )

    await bot.store.set(GUILD, "pings_member_only", True)
    await onboarding.reconcile(bot, bot.guild, by=STAFF)
    assert await onboarding.written(bot, GUILD) == ()


@pytest.mark.parametrize(
    ("given", "found"),
    [("null", None), ("[1]", None), ("{}", ()), ('{"prompts": "Pings?"}', ())],
)
async def test_a_sync_row_whose_details_are_not_a_record_of_titles_reads_as_none(
    bot, given, found
):
    await bot.db.conn.execute(
        "INSERT INTO action_log(guild_id, at, kind, details) VALUES (?, ?, ?, ?)",
        (GUILD, "2026-12-03T00:00:00+00:00", "pings.onboarding_synced", given),
    )
    await bot.db.conn.commit()

    assert await onboarding.written(bot, GUILD) == found


async def test_the_newest_sync_row_is_read_from_either_door_and_nothing_merely_ending_alike(bot):
    assert onboarding.SYNC_KINDS == ("pings.onboarding_synced", "web.pings.onboarding_synced")
    for at, kind, prompts in (
        ("2026-12-01", "web.pings.onboarding_synced", ["From the site"]),
        ("2026-12-02", "other.pings.onboarding_synced", ["Not a sync"]),
    ):
        await bot.db.conn.execute(
            "INSERT INTO action_log(guild_id, at, kind, details) VALUES (?, ?, ?, ?)",
            (GUILD, at, kind, json.dumps({"prompts": prompts})),
        )
    await bot.db.conn.commit()

    assert await onboarding.written(bot, GUILD) == ("From the site",)
    assert await onboarding.last_sync(bot, GUILD) == "2026-12-01"


async def test_with_the_switch_off_and_no_rename_ownership_is_exactly_as_before(bot):
    bot.guild.prompts = [a_foreign_prompt(PINGS_ONBOARDING_TITLE)]
    await pings.setup_events_role(bot, bot.guild, by=STAFF)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF)

    assert result.wrote and result.foreign == 0
    assert titles_on(bot.guild) == [PINGS_ONBOARDING_TITLE]


# --- a prompt staff re-purposed is theirs, whatever title it carries -----------------------------


def a_staff_option(title, role_id):
    return SimpleNamespace(
        id=2, title=title, role_ids={role_id}, channel_ids=set(), description=None
    )


async def a_logged_sync(bot, prompts):
    await bot.db.conn.execute(
        "INSERT INTO action_log(guild_id, at, kind, details) VALUES (?, ?, ?, ?)",
        (
            GUILD,
            "2026-12-03T00:00:00+00:00",
            "pings.onboarding_synced",
            json.dumps({"prompts": prompts}),
        ),
    )
    await bot.db.conn.commit()


async def test_a_prompt_staff_re_purposed_while_unmanaged_survives_a_rename_and_managing_again(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await onboarding.reconcile(bot, bot.guild, by=STAFF)
    await bot.store.set(GUILD, pings.ONBOARDING_MANAGED_KEY, False)
    staffs = a_foreign_prompt(PINGS_ONBOARDING_TITLE)
    staffs.options = [a_staff_option("Red", 111), a_staff_option("Blue", 222)]
    bot.guild.prompts = [staffs]
    await bot.store.set(GUILD, pings.ONBOARDING_TITLE_KEY, "Pings?")
    await bot.store.set(GUILD, pings.ONBOARDING_MANAGED_KEY, True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF)

    assert result.wrote and result.foreign == 1
    assert bot.guild.prompts[0] is staffs and titles_on(bot.guild) == [
        PINGS_ONBOARDING_TITLE,
        "Pings?",
    ]


async def test_an_old_titled_prompt_with_a_role_that_is_not_a_ping_role_is_never_written_over(bot):
    await pings.setup_events_role(bot, bot.guild, by=STAFF)
    await onboarding.reconcile(bot, bot.guild, by=STAFF)
    await a_logged_sync(bot, ["Old title"])
    bot.guild.prompts = [a_foreign_prompt("Old title"), *bot.guild.prompts]
    writes = len(bot.guild.writes)

    result = await onboarding.reconcile(bot, bot.guild)

    assert result.reason == onboarding.UNCHANGED_REASON and result.foreign == 1
    assert len(bot.guild.writes) == writes
    assert titles_on(bot.guild) == ["Old title", PINGS_ONBOARDING_TITLE]


async def test_members_only_leaves_a_prompt_staff_re_purposed_and_tells_staff(bot, streamer):
    await a_synced_screen(bot, streamer)
    events = bot.guild.prompts[1]
    events.options = [*events.options, a_staff_option("Pronouns", 4343)]
    await bot.store.set(GUILD, "pings_member_only", True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF, asked=True)

    assert result.wrote
    assert titles_on(bot.guild) == ["Where are you from?", PINGS_ONBOARDING_TITLE]
    assert "staff have put options of their own" in result.message
    assert f"**{PINGS_ONBOARDING_TITLE}**" in result.message
    found = await details(bot.db, "pings.onboarding_synced")
    assert found["prompts"] == [PINGS_ONBOARDING_TITLE]
    assert found["removed"] == [onboarding.STREAMER_PROMPT_TITLE]
    assert any("staff have put options" in one for one in members.left_lines(bot, GUILD))

    again = await onboarding.reconcile(bot, bot.guild)
    assert again.wrote is False and "staff have put options" in again.message

    events.options = [events.options[-1]]
    await onboarding.reconcile(bot, bot.guild)
    assert members.left_lines(bot, GUILD) == []
    assert titles_on(bot.guild) == ["Where are you from?", PINGS_ONBOARDING_TITLE]


async def test_members_only_still_takes_off_a_prompt_of_nothing_but_ping_roles(bot, streamer):
    await a_synced_screen(bot, streamer)
    await bot.store.set(GUILD, "pings_member_only", True)

    result = await onboarding.reconcile(bot, bot.guild, by=STAFF)

    assert result.wrote and titles_on(bot.guild) == ["Where are you from?"]
    assert members.left_lines(bot, GUILD) == []
    assert "staff have put options" not in result.message
