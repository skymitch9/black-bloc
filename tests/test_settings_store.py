import json
import pathlib
import re

import pytest

from black_bloc import settings_store
from black_bloc.api.status import mode_keys
from black_bloc.automod import validate_rules
from black_bloc.config import load_settings
from black_bloc.emoji import SKIN_TONE_DEFAULT, SKIN_TONE_NAMES
from black_bloc.logkinds import FEATURES, LEVELS
from black_bloc.mode_words import mode_word
from black_bloc.settings_store import (
    BIRTHDAY_CHANNEL_ID,
    BIRTHDAY_COLOR,
    BIRTHDAY_TEMPLATE,
    CHANNEL_MODE,
    DEFAULT_TIMEZONE_KEY,
    EVENTS_DEFAULT_MINUTES,
    EVENTS_LATE_CEILING_MINUTES,
    EVENTS_MAX_LATE_MINUTES,
    EVENTS_MOVED_LINE,
    EVENTS_MOVED_LINE_KEY,
    EVENTS_RETENTION_DAYS,
    EVENTS_RETENTION_MAX_DAYS,
    EVENTS_RETENTION_MIN_DAYS,
    EVENTS_SCHEDULED_NAME_KEY,
    EVENTS_SCHEDULED_NAME_TEMPLATE,
    EVENTS_TEST_RETENTION_KEY,
    EVENTS_TEST_RETENTION_MAX_MINUTES,
    EVENTS_TEST_RETENTION_MIN_MINUTES,
    EVENTS_TEST_RETENTION_MINUTES,
    GOLIVE_COSTREAM_AUTHOR,
    GOLIVE_COSTREAM_AUTHOR_KEY,
    GOLIVE_COSTREAM_TEMPLATE,
    GOLIVE_COSTREAM_TEMPLATE_KEY,
    GOLIVE_END_TEMPLATE,
    GOLIVE_LIVE_AUTHOR,
    GOLIVE_LIVE_AUTHOR_KEY,
    GOLIVE_LIVE_FIELD,
    GOLIVE_TEMPLATE,
    HONEYPOT_PURGE_MAX_DAYS,
    KEY_CHOICES,
    KEY_HELP,
    KEY_TYPES,
    LIVE_NOW_CHANNEL_ID,
    LOGS_DEFAULT,
    LOGS_MAX,
    LOGS_MIN,
    MEMBER_ROLE_ID,
    MODMAIL_CATEGORY_ID,
    MODMAIL_LOG_CHANNEL_ID,
    MODMAIL_OPEN_WITH_BUTTON,
    POLL_ARCHIVE_DAYS,
    POLL_ARCHIVE_MAX_DAYS,
    POLL_DEFAULT_HOURS,
    POLL_DRAFT_DAYS,
    POLL_DRAFT_MAX_DAYS,
    POLL_MAX_HOURS,
    POLL_MIN_HOURS,
    POLL_REMINDER_MAX_MINUTES,
    POLL_REMINDER_MINUTES,
    RAIDTRAIN_SCHEDULED_NAME_KEY,
    RAIDTRAIN_SCHEDULED_NAME_TEMPLATE,
    REQUEST_CARD_MOVES,
    REQUEST_FILED,
    REQUEST_FILED_KEY,
    TEMPVOICE_MODES,
    TEMPVOICE_NAME_TEMPLATE,
    TEXT_MAY_BE_BLANK,
    THREAD_MODE,
    TIME_STEP_KEY,
    TIME_STEP_MINUTES,
    TIMEZONE_CHOICES,
    TIMEZONE_CHOICES_KEY,
    TIMEZONE_CHOICES_MAX,
    WHERE_ALIAS_MAX,
    WHERE_ALIASES,
    WHERE_ALIASES_KEY,
    WHERE_CHECK_KEY,
    WHERE_CHECK_MAX_SECONDS,
    WHERE_CHECK_MIN_SECONDS,
    WHERE_CHECK_MODE,
    WHERE_CHECK_MODES,
    WHERE_CHECK_SECONDS,
    WHERE_CHECK_SECONDS_KEY,
    WHERE_HINT,
    WHERE_HINT_KEY,
    SettingError,
    SettingsStore,
    carry_end_wording,
    coerce_value,
    display_value,
    is_staff_command,
    member_is_staff,
    namespace_of,
    parse_value,
    require_staff,
    resolved_staff_roles,
    staff_roles_sentence,
    where_alias_table,
)
from black_bloc.storage.db import Database
from black_bloc.timezones import is_known

TEST_CH = 111
STAFF_ROLE = 555


@pytest.fixture
async def store(tmp_path, monkeypatch):
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    settings = load_settings(_env_file=None, test_mode=True, test_channel_id=TEST_CH)
    db = Database(tmp_path / "s.sqlite3")
    await db.connect()
    s = SettingsStore(db, settings)
    await s.load()
    try:
        yield s
    finally:
        await db.close()


class _Role:
    def __init__(self, id, default=False, bot_managed=False):
        self.id = id
        self.name = f"role-{id}"
        self._default = default
        self._bot_managed = bot_managed

    def is_default(self):
        return self._default

    def is_bot_managed(self):
        return self._bot_managed


class _Channel:
    """A staff channel that answers `permissions_for`, overwrites or not."""

    def __init__(self, channel_id, visible_to):
        self.id = channel_id
        self.overwrites = {}
        self._visible = set(visible_to)

    def permissions_for(self, role):
        return _Perms(view_channel=role.id in self._visible)


class _Guild:
    def __init__(self, roles, channels=()):
        self.id = 1
        self.roles = list(roles)
        self.channels = {c.id: c for c in channels}

    def get_channel(self, channel_id):
        return self.channels.get(channel_id)


class _Perms:
    def __init__(self, view_channel=None, manage_guild=False):
        self.view_channel = view_channel
        self.manage_guild = manage_guild


class _Member:
    def __init__(self, roles=(), manage_guild=False, guild=None):
        self.roles = roles
        self.guild = guild
        self.guild_permissions = _Perms(manage_guild=manage_guild)


@pytest.mark.parametrize(
    ("key", "wanted"),
    [
        ("staff_channel_id", TEST_CH),
        ("log_channel_id", TEST_CH),
        ("rolemenu_approval_channel_id", None),
        ("poll_channel_id", TEST_CH),
        ("request_notify_channel_id", TEST_CH),
    ],
)
async def test_defaults_follow_test_mode(store, key, wanted):
    assert store.get(1, key) == wanted


@pytest.mark.parametrize(
    ("key", "wanted"),
    [
        ("golive_channel_id", LIVE_NOW_CHANNEL_ID),
        ("events_announce_channel_id", LIVE_NOW_CHANNEL_ID),
        ("birthday_channel_id", BIRTHDAY_CHANNEL_ID),
        ("modmail_category_id", MODMAIL_CATEGORY_ID),
        ("modmail_log_channel_id", MODMAIL_LOG_CHANNEL_ID),
        ("request_notify_channel_id", None),
    ],
)
async def test_a_place_becomes_the_real_one_once_test_mode_is_off(
    tmp_path, monkeypatch, key, wanted
):
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    settings = load_settings(_env_file=None, test_mode=False, test_channel_id=TEST_CH)
    db = Database(tmp_path / "live.sqlite3")
    await db.connect()
    try:
        live = SettingsStore(db, settings)
        await live.load()
        assert live.get(1, key) == wanted
    finally:
        await db.close()


async def test_set_get_round_trip_survives_reload(store):
    await store.set(1, "log_channel_id", 999, by=42)
    assert store.get(1, "log_channel_id") == 999
    assert store.get(2, "log_channel_id") == TEST_CH
    await store.load()
    assert store.get(1, "log_channel_id") == 999


async def test_a_row_for_a_retired_key_is_ignored_rather_than_fatal(store, caplog):
    await store.db.conn.execute(
        "INSERT OR REPLACE INTO settings(guild_id, key, value, updated_at) VALUES (?, ?, ?, '')",
        (1, "carl_modlog_channel_id", "12345"),
    )
    await store.db.conn.execute(
        "INSERT OR REPLACE INTO settings(guild_id, key, value, updated_at) VALUES (?, ?, ?, '')",
        (1, "log_channel_id", "999"),
    )
    await store.db.conn.commit()

    with caplog.at_level("WARNING"):
        await store.load()

    assert store.get(1, "log_channel_id") == 999
    assert "carl_modlog_channel_id" in caplog.text
    assert "carl_modlog_channel_id" not in store.all(1)
    with pytest.raises(SettingError):
        store.get(1, "carl_modlog_channel_id")


async def test_all_lists_every_known_key(store):
    await store.set(1, "rolemenu_approval_channel_id", 777)
    values = store.all(1)
    assert set(values) == set(KEY_TYPES)
    assert values["log_channel_id"] == TEST_CH
    assert values["staff_channel_id"] == TEST_CH
    assert values["rolemenu_approval_channel_id"] == 777


async def test_unknown_key_is_refused(store):
    with pytest.raises(SettingError, match="not a Black Bloc setting"):
        await store.set(1, "nope", 1)
    with pytest.raises(SettingError):
        store.get(1, "nope")


def test_channel_values_are_type_checked():
    assert coerce_value("log_channel_id", 5) == 5
    assert coerce_value("log_channel_id", _Role(6)) == 6
    with pytest.raises(SettingError, match="takes a channel"):
        coerce_value("log_channel_id", "general")
    with pytest.raises(SettingError, match="takes a channel"):
        coerce_value("log_channel_id", True)


def test_staff_roles_are_computed_not_read_off_the_overwrites():
    everyone = _Role(1, default=True)
    mods = _Role(STAFF_ROLE)
    members = _Role(2)
    a_bot = _Role(3, bot_managed=True)
    channel = _Channel(9, visible_to={everyone.id, STAFF_ROLE, a_bot.id})
    guild = _Guild([everyone, mods, members, a_bot], [channel])

    assert channel.overwrites == {}
    assert [role.id for role in resolved_staff_roles(guild, channel)] == [STAFF_ROLE]
    assert resolved_staff_roles(guild, None) == []


def test_a_role_that_can_only_see_the_channel_by_inheritance_still_counts():
    mods = _Role(STAFF_ROLE)
    guild = _Guild([mods])
    inherited = {STAFF_ROLE}

    resolved = resolved_staff_roles(
        guild,
        _Channel(9, visible_to=set()),
        perms_for=lambda role: _Perms(view_channel=role.id in inherited),
    )

    assert [role.id for role in resolved] == [STAFF_ROLE]


def test_a_role_whose_permissions_cannot_be_worked_out_is_skipped():
    def boom(role):
        raise RuntimeError("no idea")

    guild = _Guild([_Role(STAFF_ROLE)])
    assert resolved_staff_roles(guild, _Channel(9, visible_to=set()), perms_for=boom) == []


def test_the_staff_sentence_names_the_roles_or_says_there_are_none():
    assert staff_roles_sentence([]) == "no roles at all"
    assert "1 role(s)" in staff_roles_sentence([_Role(STAFF_ROLE)])
    assert f"role-{STAFF_ROLE}" in staff_roles_sentence([_Role(STAFF_ROLE)])


async def test_the_store_resolves_staff_from_the_staff_channel(store):
    mods = _Role(STAFF_ROLE)
    guild = _Guild([mods], [_Channel(TEST_CH, visible_to={STAFF_ROLE})])

    assert store.staff_role_ids(guild) == {STAFF_ROLE}
    assert store.is_staff(_Member(roles=[mods], guild=guild))


async def test_a_staff_channel_black_bloc_cannot_see_resolves_to_nobody(store):
    guild = _Guild([_Role(STAFF_ROLE)])

    assert store.staff_role_ids(guild) == set()
    assert store.staff_roles(guild) == []


def test_member_is_staff_by_role_or_manage_guild():
    assert member_is_staff(_Member(roles=[_Role(STAFF_ROLE)]), {STAFF_ROLE})
    assert member_is_staff(_Member(manage_guild=True), set())
    assert not member_is_staff(_Member(roles=[_Role(9)]), {STAFF_ROLE})


async def test_golive_defaults(store):
    assert store.get(1, "golive_mode") == "shadow"
    assert store.get(1, "golive_channel_id") == TEST_CH
    assert store.get(1, "golive_template") == GOLIVE_TEMPLATE
    assert store.get(1, "golive_cooldown_minutes") == 60
    assert store.get(1, "golive_live_role_id") is None
    assert store.get(1, "golive_ping_role_id") is None


async def test_the_end_wording_is_one_key_and_v149s_default_is_untouched(store):
    """The two boxes became one, 2026-09-20: no mode, no suffix, {live} in the template.

    ⚠️ The DEFAULT deliberately did not move (conductor, 2026-09-20 — Deviation 1): nobody's
    ended announcement may change at the deploy, so it stays v149's rewrite, which has no
    {live} in it and therefore still rewrites the whole post.
    """
    assert store.get(1, "golive_end_template") == GOLIVE_END_TEMPLATE
    assert GOLIVE_END_TEMPLATE == (
        "**{name}** was streaming **{game}** — the stream has ended. {url}"
    )
    assert GOLIVE_LIVE_FIELD not in GOLIVE_END_TEMPLATE
    assert KEY_TYPES["golive_end_template"] == "text"
    assert GOLIVE_LIVE_FIELD in KEY_HELP["golive_end_template"]
    assert await store.set(1, "golive_end_template", "{live} (over)") == "{live} (over)"
    assert await store.set(1, "golive_end_template", "   ") == ""


async def _store_retired(store, guild_id, key, value):
    await store.db.conn.execute(
        "INSERT OR REPLACE INTO settings(guild_id, key, value, updated_by, updated_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (guild_id, key, json.dumps(value), None, "2026-09-01T00:00:00+00:00"),
    )
    await store.db.conn.commit()


async def _rows(store, guild_id):
    cur = await store.db.conn.execute(
        "SELECT key FROM settings WHERE guild_id = ?", (guild_id,)
    )
    return {row["key"] for row in await cur.fetchall()}


async def test_a_custom_suffix_with_no_template_becomes_the_template(store):
    await _store_retired(store, 1, "golive_end_suffix", " (that's a wrap)")
    await _store_retired(store, 1, "golive_end_mode", "edit")

    said = await carry_end_wording(store, 1)

    assert said == {"carried_suffix": True, "dropped_mode": "edit"}
    assert store.get(1, "golive_end_template") == "{live} (that's a wrap)"
    assert await _rows(store, 1) == {"golive_end_template"}


async def test_a_guild_with_a_template_keeps_it_because_the_suffix_was_never_used(store):
    await store.set(1, "golive_end_template", "{name} was live")
    await _store_retired(store, 1, "golive_end_suffix", " (over)")

    said = await carry_end_wording(store, 1)

    assert said == {"carried_suffix": False, "dropped_mode": None}
    assert store.get(1, "golive_end_template") == "{name} was live"
    assert await _rows(store, 1) == {"golive_end_template"}


async def test_a_guild_that_had_only_the_off_mode_loses_it_and_gets_the_default_wording(store):
    await _store_retired(store, 1, "golive_end_mode", "off")

    said = await carry_end_wording(store, 1)

    assert said == {"carried_suffix": False, "dropped_mode": "off"}
    assert store.get(1, "golive_end_template") == GOLIVE_END_TEMPLATE
    assert await _rows(store, 1) == set()


async def test_a_second_boot_finds_nothing_to_carry_and_says_so(store):
    await _store_retired(store, 1, "golive_end_suffix", " (over)")

    assert await carry_end_wording(store, 1) is not None
    assert await carry_end_wording(store, 1) is None
    assert await carry_end_wording(store, 2) is None


async def test_the_carry_only_touches_the_guild_it_was_asked_about(store):
    await _store_retired(store, 1, "golive_end_suffix", " (one)")
    await _store_retired(store, 2, "golive_end_suffix", " (two)")

    await carry_end_wording(store, 1)

    assert store.get(1, "golive_end_template") == "{live} (one)"
    assert await _rows(store, 2) == {"golive_end_suffix"}


async def test_the_retired_end_keys_are_gone_from_the_registry(store):
    """A stored row is harmless and the boot pass drops it; a key is not."""
    gone = {"golive_end_mode", "golive_end_suffix"}

    assert gone & set(KEY_TYPES) == set()
    assert gone & set(KEY_HELP) == set()
    with pytest.raises(SettingError):
        coerce_value("golive_end_mode", "edit")


async def test_the_emoji_skin_tone_defaults_to_dark_and_takes_only_the_six_tones(store):
    assert store.get(1, "emoji_skin_tone") == SKIN_TONE_DEFAULT == "dark"
    assert KEY_TYPES["emoji_skin_tone"] == "enum"
    assert coerce_value("emoji_skin_tone", "medium-dark") == "medium-dark"
    for name in SKIN_TONE_NAMES:
        assert await store.set(1, "emoji_skin_tone", name) == name
        assert store.get(1, "emoji_skin_tone") == name
    with pytest.raises(SettingError):
        coerce_value("emoji_skin_tone", "teal")


async def test_golive_settings_round_trip(store):
    assert await store.set(1, "golive_mode", "on") == "on"
    assert await store.set(1, "golive_cooldown_minutes", 15) == 15
    assert await store.set(1, "golive_template", "{name} live: {url}") == "{name} live: {url}"
    assert await store.set(1, "golive_live_role_id", 42) == 42
    await store.load()
    assert store.get(1, "golive_mode") == "on"
    assert store.get(1, "golive_cooldown_minutes") == 15
    assert store.get(1, "golive_live_role_id") == 42


def test_the_new_value_types_are_checked():
    assert coerce_value("golive_mode", "shadow") == "shadow"
    with pytest.raises(SettingError, match="off, test, on"):
        coerce_value("golive_mode", "maybe")
    assert coerce_value("golive_live_role_id", _Role(6)) == 6
    with pytest.raises(SettingError, match="takes a role"):
        coerce_value("golive_live_role_id", "mods")
    assert coerce_value("golive_cooldown_minutes", 5) == 5
    with pytest.raises(SettingError, match="whole number"):
        coerce_value("golive_cooldown_minutes", "5")
    with pytest.raises(SettingError, match="cannot be negative"):
        coerce_value("golive_cooldown_minutes", -1)
    assert coerce_value("golive_template", "hi") == "hi"
    with pytest.raises(SettingError, match="takes some text"):
        coerce_value("golive_template", "   ")


def test_typed_in_values_are_parsed_by_type():
    assert parse_value("golive_cooldown_minutes", " 30 ") == 30
    assert parse_value("golive_live_role_id", "<@&123>") == 123
    assert parse_value("log_channel_id", "<#456>") == 456
    assert parse_value("golive_mode", "on") == "on"
    assert parse_value("golive_template", " {name} ") == "{name}"
    with pytest.raises(SettingError, match="whole number"):
        parse_value("golive_cooldown_minutes", "soon")


def test_display_value_renders_by_type():
    assert display_value("log_channel_id", 5) == "<#5>"
    assert display_value("golive_live_role_id", 5) == "<@&5>"
    assert display_value("golive_cooldown_minutes", 60) == "60"
    assert display_value("golive_live_role_id", None) == "not set"


async def test_tempvoice_defaults(store):
    assert store.get(1, "tempvoice_mode") == "on"
    assert store.get(1, "tempvoice_name_template") == TEMPVOICE_NAME_TEMPLATE
    assert store.get(1, "tempvoice_allowed_role_id") == MEMBER_ROLE_ID
    assert store.get(1, "tempvoice_creator_ids") == []


async def test_tempvoice_has_a_shadow_between_off_and_on(store):
    """The lobby is staff-only in shadow, so the enum has to carry all three."""
    assert TEMPVOICE_MODES == ("off", "shadow", "on")
    assert await store.set(1, "tempvoice_mode", "shadow") == "shadow"
    with pytest.raises(SettingError, match="off, staff only, on"):
        coerce_value("tempvoice_mode", "sideways")
    assert coerce_value("tempvoice_mode", "staff only") == "shadow"


async def test_member_self_pick_is_retired_and_its_keys_are_kept_but_not_read(store):
    """Request #17: Discord's Channels & Roles owns self-pick; the five keys of the panels and the
    off switch leave the registry the `golive_end_*_RETIRED` way, and a stored row is ignored."""
    retired = (
        settings_store.ROLEMENU_MODE_RETIRED,
        settings_store.ROLEMENU_OFF_CONFIRM_RETIRED,
        settings_store.ROLEMENU_OFF_BUTTON_RETIRED,
        settings_store.ROLEMENU_OFF_DM_RETIRED,
        settings_store.ROLEMENU_OFF_TAKES_RETIRED,
    )
    for key in retired:
        assert key not in settings_store.KEY_TYPES, key
        with pytest.raises(SettingError, match="not a Black Bloc setting"):
            store.get(1, key)
    await store.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_at) "
        "VALUES (1, 'rolemenu_mode', '\"on\"', '2026-11-13')"
    )
    await store.db.conn.commit()
    await store.load()
    cur = await store.db.conn.execute("SELECT value FROM settings WHERE key = 'rolemenu_mode'")
    assert (await cur.fetchone())["value"] == '"on"'


async def test_the_role_menu_channel_is_retired_and_a_stored_row_is_kept(store):
    """Owner Q5 (2026-11-13): nothing posts a role menu any more, so the channel menus were posted
    in leaves the registry, Settings and /settings ▸ Roles & channels; a stored row stays."""
    from black_bloc.settings_panel import CORE_CHANNEL_KEYS, KEY_PURPOSE

    key = settings_store.ROLE_MENU_CHANNEL_RETIRED
    assert key not in settings_store.KEY_TYPES
    assert key not in settings_store.KEY_HELP
    assert key not in settings_store.CORE_KEYS
    assert key not in CORE_CHANNEL_KEYS and key not in KEY_PURPOSE
    with pytest.raises(SettingError, match="not a Black Bloc setting"):
        store.get(1, key)
    await store.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_at) "
        "VALUES (1, 'role_menu_channel_id', '777', '2026-11-13')"
    )
    await store.db.conn.commit()
    await store.load()
    assert key not in store.all(1)
    cur = await store.db.conn.execute(
        "SELECT value FROM settings WHERE key = 'role_menu_channel_id'"
    )
    assert (await cur.fetchone())["value"] == "777"


def test_the_purge_window_is_clamped_to_discord_s_maximum():
    assert coerce_value("honeypot_purge_days", HONEYPOT_PURGE_MAX_DAYS) == HONEYPOT_PURGE_MAX_DAYS
    assert coerce_value("honeypot_purge_days", 0) == 0
    with pytest.raises(SettingError, match=f"cannot be more than {HONEYPOT_PURGE_MAX_DAYS}"):
        coerce_value("honeypot_purge_days", HONEYPOT_PURGE_MAX_DAYS + 1)
    with pytest.raises(SettingError, match="cannot be negative"):
        coerce_value("honeypot_purge_days", -1)
    assert coerce_value("golive_cooldown_minutes", 9999) == 9999


async def test_honeypot_defaults(store):
    assert store.get(1, "honeypot_mode") == "shadow"
    assert store.get(1, "honeypot_purge_days") == 1
    assert store.get(1, "honeypot_channel_ids") == []
    assert store.get(1, "honeypot_exempt_role_ids") == []


def test_role_list_settings_render_as_roles():
    assert coerce_value("honeypot_exempt_role_ids", [_Role(5), 6]) == [5, 6]
    with pytest.raises(SettingError, match="list of roles"):
        coerce_value("honeypot_exempt_role_ids", "mods")
    assert display_value("honeypot_exempt_role_ids", [5]) == "<@&5>"


async def test_a_list_setting_round_trips_and_is_not_shared(store):
    assert await store.set(1, "tempvoice_creator_ids", [5, 6, 5]) == [5, 6]
    await store.load()
    assert store.get(1, "tempvoice_creator_ids") == [5, 6]
    fresh = store.get(2, "tempvoice_creator_ids")
    fresh.append(99)
    assert store.get(2, "tempvoice_creator_ids") == []


def test_list_settings_are_type_checked():
    assert coerce_value("tempvoice_creator_ids", [_Role(5)]) == [5]
    with pytest.raises(SettingError, match="list of channels"):
        coerce_value("tempvoice_creator_ids", 5)
    with pytest.raises(SettingError, match="list of channels"):
        coerce_value("tempvoice_creator_ids", "5,6")
    with pytest.raises(SettingError, match="list of channels"):
        coerce_value("tempvoice_creator_ids", [True])


def test_list_settings_parse_and_display():
    assert parse_value("tempvoice_creator_ids", "<#5>, 6") == [5, 6]
    assert parse_value("tempvoice_creator_ids", "") == []
    with pytest.raises(SettingError, match="ids separated by commas"):
        parse_value("tempvoice_creator_ids", "general")
    assert display_value("tempvoice_creator_ids", [5, 6]) == "<#5>, <#6>"
    assert display_value("tempvoice_creator_ids", []) == "not set"


async def test_clearing_a_scalar_setting_puts_the_default_back(store):
    await store.set(1, "events_ping_role_id", 42)
    assert store.get(1, "events_ping_role_id") == 42

    await store.clear(1, "events_ping_role_id")
    assert store.get(1, "events_ping_role_id") is None

    await store.load()
    assert store.get(1, "events_ping_role_id") is None
    await store.clear(1, "events_ping_role_id")
    with pytest.raises(SettingError, match="not a Black Bloc setting"):
        await store.clear(1, "events_ping_role")


async def test_events_defaults(store):
    assert store.get(1, "events_mode") == "on"
    assert store.get(1, "events_announce_channel_id") == TEST_CH
    assert store.get(1, "events_create_scheduled") is True
    assert store.get(1, "events_where_link_in_description") is True
    assert store.get(1, "events_channel_retention_days") == EVENTS_RETENTION_DAYS
    assert store.get(1, "events_max_late_minutes") == EVENTS_MAX_LATE_MINUTES
    assert store.get(1, "events_category_id") is None
    assert store.get(1, "events_ping_role_id") is None


async def test_birthday_defaults(store):
    assert store.get(1, "birthday_mode") == "shadow"
    assert store.get(1, "birthday_channel_id") == TEST_CH
    assert store.get(1, "birthday_template") == BIRTHDAY_TEMPLATE
    assert store.get(1, "birthday_color") == BIRTHDAY_COLOR
    assert store.get(1, "birthday_role_id") is None
    assert store.get(1, "birthday_show_age") is False


def test_the_create_scheduled_toggle_is_a_real_boolean():
    assert coerce_value("events_create_scheduled", False) is False
    assert parse_value("events_create_scheduled", "off") is False
    assert parse_value("events_create_scheduled", "yes") is True
    with pytest.raises(SettingError, match="true or false"):
        coerce_value("events_create_scheduled", 1)
    with pytest.raises(SettingError, match="true or false"):
        parse_value("events_create_scheduled", "sometimes")


def test_retention_is_capped_with_its_own_sentence_not_the_ban_one():
    assert coerce_value("events_channel_retention_days", EVENTS_RETENTION_MIN_DAYS) == 1
    with pytest.raises(SettingError, match="tidy up") as caught:
        coerce_value("events_channel_retention_days", EVENTS_RETENTION_MAX_DAYS + 1)
    assert "banned account" not in str(caught.value)


def test_a_retention_of_zero_days_is_refused_because_it_deletes_an_unread_record():
    with pytest.raises(SettingError, match="cannot be less than 1") as caught:
        coerce_value("events_channel_retention_days", 0)
    assert "before anybody has read it" in str(caught.value)


def test_the_member_optout_post_key_is_an_enum_of_three_with_end_as_the_default(store):
    """A member's opt-out ends the announcement that is out; this says what becomes of it."""
    key = settings_store.MEMBER_OPTOUT_POST_KEY
    assert key == "golive_member_optout_post"
    assert KEY_TYPES[key] == "enum"
    assert KEY_CHOICES[key] == ("end", "delete", "leave")
    assert store.get(1, key) == settings_store.MEMBER_OPTOUT_END == "end"
    assert "opts out of" in KEY_HELP[key] and "live role" in KEY_HELP[key]
    assert settings_store.namespace_of(key) == "golive"


def test_the_member_and_channel_optout_posts_are_two_keys_over_one_set_of_words(store):
    """One fact, one home (checklist 15): the member names point AT the channel's values."""
    assert settings_store.MEMBER_OPTOUT_POSTS is settings_store.CHANNEL_OPTOUT_POSTS
    assert settings_store.MEMBER_OPTOUT_DELETE == settings_store.CHANNEL_OPTOUT_DELETE
    assert settings_store.MEMBER_OPTOUT_LEAVE == settings_store.CHANNEL_OPTOUT_LEAVE
    assert settings_store.MEMBER_OPTOUT_POST_KEY != settings_store.CHANNEL_OPTOUT_POST_KEY
    assert store.get(1, settings_store.CHANNEL_OPTOUT_POST_KEY) == "end"


def test_the_test_mode_retention_is_its_own_key_in_minutes(store):
    """Follow-up 3: seven days of test rooms is clutter, so test mode counts in minutes."""
    assert KEY_TYPES[EVENTS_TEST_RETENTION_KEY] == "int"
    assert KEY_HELP[EVENTS_TEST_RETENTION_KEY]
    assert store.get(1, EVENTS_TEST_RETENTION_KEY) == EVENTS_TEST_RETENTION_MINUTES == 5
    assert coerce_value(EVENTS_TEST_RETENTION_KEY, EVENTS_TEST_RETENTION_MIN_MINUTES) == 1
    assert coerce_value(EVENTS_TEST_RETENTION_KEY, EVENTS_TEST_RETENTION_MAX_MINUTES) == 1440


def test_the_test_mode_retention_refuses_both_ends_in_words():
    with pytest.raises(SettingError, match="cannot be less than 1") as too_small:
        coerce_value(EVENTS_TEST_RETENTION_KEY, 0)
    assert "every five minutes" in str(too_small.value)

    with pytest.raises(SettingError, match="cannot be more than 1440") as too_big:
        coerce_value(EVENTS_TEST_RETENTION_KEY, EVENTS_TEST_RETENTION_MAX_MINUTES + 1)
    assert "events_channel_retention_days" in str(too_big.value)


def test_the_shorthand_table_is_a_staff_editable_key(store):
    """Follow-up 4: `ttv/skyaiva` is a decision, so it is a setting and not a hard-coded list."""
    assert KEY_TYPES[WHERE_ALIASES_KEY] == "text"
    assert KEY_HELP[WHERE_ALIASES_KEY]
    assert namespace_of(WHERE_ALIASES_KEY) == "events"
    assert store.get(1, WHERE_ALIASES_KEY) == WHERE_ALIASES
    assert where_alias_table(WHERE_ALIASES)["ttv"] == "https://twitch.tv/{handle}"
    assert where_alias_table(WHERE_ALIASES)["yt"] == "https://youtube.com/@{handle}"


def test_the_shorthand_table_drops_an_entry_it_cannot_read_and_keeps_the_first_spelling():
    kept = coerce_value(
        WHERE_ALIASES_KEY,
        "ttv=https://twitch.tv/{handle}, nonsense, sp ace=https://a.com/{handle}, "
        "http=http://a.com/{handle}, none=https://a.com/there, two=https://a.com/{handle}{handle}, "
        "stray=https://a.com/{who}, ttv=https://nope.example/{handle}",
    )

    assert kept == "ttv=https://twitch.tv/{handle}"


def test_a_shorthand_table_with_nothing_readable_in_it_is_refused_in_words():
    with pytest.raises(SettingError, match="shorthand Black Bloc can read") as caught:
        coerce_value(WHERE_ALIASES_KEY, "nonsense, also nonsense")
    said = str(caught.value)

    assert "{handle}" in said and "ttv=https://twitch.tv/" in said
    assert str(WHERE_ALIAS_MAX) in said


def test_the_shorthand_table_stops_at_thirty_two_entries():
    said = coerce_value(
        WHERE_ALIASES_KEY,
        ", ".join(f"a{one}=https://a.com/{{handle}}" for one in range(WHERE_ALIAS_MAX + 5)),
    )

    assert len(where_alias_table(said)) == WHERE_ALIAS_MAX == 32


def test_whether_a_link_is_tried_first_is_a_three_way_key(store):
    assert KEY_TYPES[WHERE_CHECK_KEY] == "enum"
    assert KEY_HELP[WHERE_CHECK_KEY]
    assert namespace_of(WHERE_CHECK_KEY) == "events"
    assert store.get(1, WHERE_CHECK_KEY) == WHERE_CHECK_MODE == "warn"
    for mode in WHERE_CHECK_MODES:
        assert coerce_value(WHERE_CHECK_KEY, mode) == mode
    with pytest.raises(SettingError, match="off, warn, refuse"):
        coerce_value(WHERE_CHECK_KEY, "maybe")


def test_how_long_the_link_check_waits_is_bounded_by_what_a_modal_has(store):
    assert KEY_TYPES[WHERE_CHECK_SECONDS_KEY] == "int"
    assert KEY_HELP[WHERE_CHECK_SECONDS_KEY]
    assert store.get(1, WHERE_CHECK_SECONDS_KEY) == WHERE_CHECK_SECONDS == 2
    assert coerce_value(WHERE_CHECK_SECONDS_KEY, WHERE_CHECK_MIN_SECONDS) == 1
    assert coerce_value(WHERE_CHECK_SECONDS_KEY, WHERE_CHECK_MAX_SECONDS) == 3

    with pytest.raises(SettingError, match="cannot be less than 1") as too_small:
        coerce_value(WHERE_CHECK_SECONDS_KEY, 0)
    assert "called unreachable" in str(too_small.value)

    with pytest.raises(SettingError, match="cannot be more than 3") as too_big:
        coerce_value(WHERE_CHECK_SECONDS_KEY, WHERE_CHECK_MAX_SECONDS + 1)
    assert "three seconds" in str(too_big.value)


async def test_the_sentence_above_the_channel_picker_is_a_key_both_doors_reach(store):
    """Follow-up 5: every word the bot posts is editable on the site, this one included."""
    assert KEY_TYPES[WHERE_HINT_KEY] == "text"
    assert KEY_HELP[WHERE_HINT_KEY]
    assert namespace_of(WHERE_HINT_KEY) == "events"
    assert store.get(1, WHERE_HINT_KEY) == WHERE_HINT
    assert WHERE_HINT == (
        "If you do not see your channel, start typing the channel name and it should appear."
    )

    await store.set(1, WHERE_HINT_KEY, "Start typing, it is in there.")
    assert store.get(1, WHERE_HINT_KEY) == "Start typing, it is in there."


def test_the_sentence_above_the_channel_picker_may_be_emptied_to_hide_it():
    assert WHERE_HINT_KEY in TEXT_MAY_BE_BLANK
    assert coerce_value(WHERE_HINT_KEY, "") == ""
    assert coerce_value(WHERE_HINT_KEY, "   ") == ""


def test_how_late_an_announcement_may_be_is_a_capped_whole_number():
    assert coerce_value("events_max_late_minutes", 0) == 0
    assert coerce_value("events_max_late_minutes", EVENTS_LATE_CEILING_MINUTES) == 24 * 60
    with pytest.raises(SettingError, match="already half over"):
        coerce_value("events_max_late_minutes", EVENTS_LATE_CEILING_MINUTES + 1)


def test_the_birthday_values_are_checked_and_parsed():
    assert coerce_value("birthday_mode", "on") == "on"
    with pytest.raises(SettingError, match="off, test, on"):
        coerce_value("birthday_mode", "someday")
    assert coerce_value("birthday_show_age", True) is True
    with pytest.raises(SettingError, match="true or false"):
        coerce_value("birthday_show_age", "yes")
    assert parse_value("birthday_show_age", "yes") is True
    assert parse_value("birthday_color", " #4eefff ") == "#4eefff"
    assert coerce_value("birthday_role_id", _Role(6)) == 6


def test_a_colour_that_is_not_a_hex_code_is_refused_with_a_sentence():
    assert coerce_value("birthday_color", "#4EEFFF") == "#4eefff"
    assert coerce_value("birthday_color", " 4eefff ") == "#4eefff"
    for bad in ("blue", "#4eeff", "#4eefffff", "", "#nothex", 4):
        with pytest.raises(SettingError, match="hex colour"):
            coerce_value("birthday_color", bad)


async def test_a_setting_can_be_unset_again(store):
    await store.set(1, "birthday_role_id", 42)
    assert store.get(1, "birthday_role_id") == 42

    assert await store.clear(1, "birthday_role_id", by=9) is True
    assert store.get(1, "birthday_role_id") is None
    assert await store.clear(1, "birthday_role_id") is False

    await store.load()
    assert store.get(1, "birthday_role_id") is None
    with pytest.raises(SettingError, match="not a Black Bloc setting"):
        await store.clear(1, "nonsense_id")


async def test_a_change_hook_hears_every_set_and_clear_of_its_own_key(store):
    heard = []
    store.on_change("pings_mode", lambda *seen: heard.append(seen))

    await store.set(1, "pings_mode", "on", by=9)
    await store.set(1, "birthday_role_id", 42)
    await store.clear(1, "pings_mode", by=9)
    await store.clear(1, "pings_mode")

    assert heard == [(1, "pings_mode", "on", 9), (1, "pings_mode", "off", 9)]


async def test_a_change_hook_may_be_async_and_a_broken_one_does_not_stop_the_write(store):
    heard = []

    async def slow(guild_id, key, value, by):
        heard.append(value)

    def broken(guild_id, key, value, by):
        raise RuntimeError("no")

    store.on_change("pings_mode", broken)
    store.on_change("pings_mode", slow)

    await store.set(1, "pings_mode", "on")

    assert heard == ["on"]
    assert store.get(1, "pings_mode") == "on"
    with pytest.raises(SettingError, match="not a Black Bloc setting"):
        store.on_change("nonsense_mode", broken)


async def test_modmail_defaults_point_nowhere_real_while_test_mode_is_on(store):
    assert "modmail_enabled" not in KEY_TYPES
    assert store.get(1, "modmail_mode") == CHANNEL_MODE
    assert store.get(1, "modmail_category_id") is None
    assert store.get(1, "modmail_staff_channel_id") is None
    assert store.get(1, "modmail_log_channel_id") == TEST_CH


def test_the_modmail_keys_are_typed_and_the_mode_is_an_enum():
    assert coerce_value("modmail_mode", THREAD_MODE) == THREAD_MODE
    assert coerce_value("modmail_category_id", _Role(5)) == 5
    with pytest.raises(SettingError, match="channel"):
        coerce_value("modmail_log_channel_id", "the log")
    with pytest.raises(SettingError, match="channel, thread"):
        coerce_value("modmail_mode", "email")
    assert display_value("modmail_staff_channel_id", 7) == "<#7>"
    assert {
        "modmail_mode",
        "modmail_category_id",
        "modmail_staff_channel_id",
        "modmail_log_channel_id",
    } <= set(KEY_TYPES)


async def test_the_open_a_ticket_with_door_ships_hidden_and_is_a_key_both_doors_reach(store):
    """The owner asked for the door kept but hidden, so the key is a bool defaulting to false
    and the help says which way round it reads."""
    assert KEY_TYPES[MODMAIL_OPEN_WITH_BUTTON] == "bool"
    assert store.get(1, MODMAIL_OPEN_WITH_BUTTON) is False
    assert settings_store.namespace_of(MODMAIL_OPEN_WITH_BUTTON) == "modmail"
    assert "Open a ticket with" in KEY_HELP[MODMAIL_OPEN_WITH_BUTTON]
    with pytest.raises(SettingError, match="true or false"):
        coerce_value(MODMAIL_OPEN_WITH_BUTTON, "sometimes")

    await store.set(1, MODMAIL_OPEN_WITH_BUTTON, True)

    assert store.get(1, MODMAIL_OPEN_WITH_BUTTON) is True


async def test_the_seven_upload_keys_are_gone_from_the_registry_altogether(store):
    """The uploads half was removed 2026-09-18; a stored row is harmless, a key is not."""
    gone = {
        "youtube_mode",
        "youtube_channel_id",
        "youtube_ping_role_id",
        "youtube_ping_fan_roles",
        "youtube_announce_shorts",
        "youtube_template",
        "youtube_poll_minutes",
    }

    assert gone & set(KEY_TYPES) == set()
    assert gone & set(KEY_HELP) == set()
    assert store.get(1, "youtube_log_level") == "important"


def test_staff_refusal_names_the_channel(tmp_path, monkeypatch):
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    settings = load_settings(_env_file=None, test_mode=True, test_channel_id=TEST_CH)
    s = SettingsStore(Database(tmp_path / "s.sqlite3"), settings)
    message = s.staff_refusal(1)
    assert f"<#{TEST_CH}>" in message and "Manage Server" in message


async def test_the_automod_keys_default_to_the_incumbents_config_in_shadow(store):
    assert store.get(1, "automod_mode") == "shadow"
    assert store.get(1, "mod_dm_on_action") == "server_action_reason"
    assert store.get(1, "automod_warn_threshold") == 8
    assert store.get(1, "modlog_channel_id") == TEST_CH
    assert store.get(1, "automod_exempt_role_ids") == []
    book = store.get(1, "automod_rules")
    assert book["mention_spam"]["threshold"] == 5
    book["mention_spam"]["threshold"] = 99
    assert store.get(1, "automod_rules")["mention_spam"]["threshold"] == 5


async def test_the_rule_book_is_validated_on_the_way_in(store):
    await store.set(1, "automod_rules", {"mention_spam": {"threshold": 3}})
    assert store.get(1, "automod_rules")["mention_spam"]["threshold"] == 3
    assert store.get(1, "automod_rules")["slowmode"]["window_s"] == 4
    with pytest.raises(SettingError, match="automod rules"):
        await store.set(1, "automod_rules", {"nonsense": {}})
    with pytest.raises(SettingError, match="28 days|between"):
        await store.set(1, "automod_rules", {"mention_spam": {"timeout_s": 99999999}})


def test_a_rule_book_reads_back_as_a_summary_not_as_json():
    shown = display_value("automod_rules", validate_rules({}))
    assert "mention_spam 5/30s delete+warn+timeout" in shown
    assert "{" not in shown


async def gate_in_the_body(interaction):
    if not await require_staff(interaction):
        return


async def no_gate_at_all(interaction):
    await interaction.response.send_message("hello")


class Cog:
    async def _ready(self, interaction):
        return await require_staff(interaction)

    async def _two_hops(self, interaction):
        return await self._ready(interaction)


async def gate_one_call_away(self, interaction):
    if not await self._ready(interaction):
        return


async def gate_two_calls_away(self, interaction):
    if not await self._two_hops(interaction):
        return


class FakeCommand:
    def __init__(self, callback, binding=None, extras=None):
        self.callback = callback
        self.binding = binding
        self.extras = extras or {}


def test_a_command_is_staff_when_its_body_or_the_helper_it_calls_asks_require_staff():
    assert is_staff_command(FakeCommand(gate_in_the_body)) is True
    assert is_staff_command(FakeCommand(gate_one_call_away, binding=Cog())) is True
    assert is_staff_command(FakeCommand(no_gate_at_all)) is False


def test_a_gate_further_away_is_left_unmarked_rather_than_guessed_at():
    assert is_staff_command(FakeCommand(gate_two_calls_away, binding=Cog())) is False


def test_an_explicit_staff_only_extra_beats_reading_the_body():
    assert is_staff_command(FakeCommand(no_gate_at_all, extras={"staff_only": True})) is True
    assert is_staff_command(FakeCommand(gate_in_the_body, extras={"staff_only": False})) is False


async def test_polls_ship_on_with_staff_creating_them_and_no_review(store):
    assert store.get(1, "poll_mode") == "on"
    assert store.get(1, "poll_who_can_create") == "staff"
    assert store.get(1, "poll_review_mode") == "off"
    assert store.get(1, "poll_default_hours") == POLL_DEFAULT_HOURS
    assert store.get(1, "poll_reminder_minutes") == POLL_REMINDER_MINUTES
    assert store.get(1, "poll_auto_thread") is False
    assert store.get(1, "poll_archive_days") == POLL_ARCHIVE_DAYS
    assert store.get(1, "poll_archive_drop_votes") is True
    assert store.get(1, "poll_ping_role_id") is None


def test_a_poll_length_discord_cannot_express_is_refused_at_the_validator():
    assert coerce_value("poll_default_hours", POLL_MIN_HOURS) == POLL_MIN_HOURS
    assert coerce_value("poll_default_hours", POLL_MAX_HOURS) == POLL_MAX_HOURS
    with pytest.raises(SettingError) as caught:
        coerce_value("poll_default_hours", POLL_MAX_HOURS + 1)
    assert "32 days" in str(caught.value)
    with pytest.raises(SettingError):
        coerce_value("poll_default_hours", 0)


def test_a_poll_reminder_may_be_off_but_not_a_fortnight_out():
    assert coerce_value("poll_reminder_minutes", 0) == 0
    with pytest.raises(SettingError):
        coerce_value("poll_reminder_minutes", POLL_REMINDER_MAX_MINUTES + 1)


def test_an_archive_that_fires_the_same_day_is_refused_with_the_reason():
    with pytest.raises(SettingError) as caught:
        coerce_value("poll_archive_days", 0)
    assert "before anybody has read it" in str(caught.value)
    with pytest.raises(SettingError):
        coerce_value("poll_archive_days", POLL_ARCHIVE_MAX_DAYS + 1)


def test_the_poll_switches_only_take_the_words_they_document():
    assert coerce_value("poll_mode", "on") == "on"
    assert coerce_value("poll_review_mode", "on") == "on"
    assert coerce_value("poll_who_can_create", "everyone") == "everyone"
    for key, bad in (
        ("poll_mode", "rehearsal"),
        ("poll_mode", "shadow"),
        ("poll_review_mode", "shadow"),
        ("poll_who_can_create", "role"),
    ):
        with pytest.raises(SettingError):
            coerce_value(key, bad)


def test_every_poll_key_is_typed_so_the_dashboard_can_render_it():
    for key in (
        "poll_mode",
        "poll_who_can_create",
        "poll_review_mode",
        "poll_default_hours",
        "poll_channel_id",
        "poll_ping_role_id",
        "poll_reminder_minutes",
        "poll_auto_thread",
        "poll_archive_days",
        "poll_archive_drop_votes",
        "poll_pin",
    ):
        assert key in KEY_TYPES


async def test_the_chat_manners_keys_are_typed_explained_and_defaulted(store):
    """None of them ends in _mode, so none of them shows up as a feature switch."""
    for key in (
        "chat_ignore_channels",
        "chat_greeting_reaction",
        "chat_reply_in_threads",
        "chat_route_ping_staff",
    ):
        assert key in KEY_TYPES and KEY_HELP.get(key)
        assert not key.endswith("_mode")
    assert store.get(7, "chat_ignore_channels") == []
    assert store.get(7, "chat_greeting_reaction") is False
    assert store.get(7, "chat_reply_in_threads") is True
    assert store.get(7, "chat_route_ping_staff") is False


def test_the_chat_manners_keys_refuse_the_wrong_shape():
    assert coerce_value("chat_ignore_channels", [12, 12, 13]) == [12, 13]
    assert coerce_value("chat_greeting_reaction", True) is True
    for key, bad in (
        ("chat_ignore_channels", "12"),
        ("chat_greeting_reaction", "on"),
        ("chat_reply_in_threads", 1),
        ("chat_route_ping_staff", "yes"),
    ):
        with pytest.raises(SettingError):
            coerce_value(key, bad)


async def test_every_ping_role_decision_is_a_key_the_dashboard_and_the_bot_both_reach(store):
    """F14 D1-D6: none of these is a constant, so every one of them is editable both ways."""
    for key in (
        "pings_mode",
        "pings_events_role_name",
        "pings_fan_role_creation",
        "pings_fan_role_template",
        "pings_fan_role_on_unlink",
        "pings_fan_role_delete",
        "pings_log_level",
        "pings_streamer_stale_days",
        "pings_empty_role_days",
        "pings_onboarding_managed",
        "pings_onboarding_prompt_title",
        "pings_onboarding_option_cap",
    ):
        assert key in KEY_TYPES and KEY_HELP.get(key)
    assert store.get(7, "pings_mode") == "off"
    assert store.get(7, "pings_events_role_name") == "Events"
    # The pings remake made `follow` the default: a role exists only where somebody wants it.
    assert store.get(7, "pings_fan_role_creation") == "follow"
    assert store.get(7, "pings_fan_role_template") == "{name} pings"
    assert store.get(7, "pings_fan_role_on_unlink") == "keep"
    assert store.get(7, "pings_fan_role_delete") is True
    assert store.get(7, "pings_streamer_stale_days") == 90
    assert store.get(7, "pings_empty_role_days") == 30
    assert store.get(7, "pings_onboarding_managed") is True
    assert store.get(7, "pings_onboarding_prompt_title") == "What should ping you?"
    assert store.get(7, "pings_onboarding_option_cap") == 25


async def test_members_only_ping_picking_ships_off_with_its_words_editable(store):
    assert KEY_TYPES["pings_member_only"] == "bool"
    assert store.get(7, "pings_member_only") is False
    for key in (
        "pings_member_only_said",
        "pings_member_only_onboarding_said",
        "pings_member_only_unset_said",
        "pings_member_only_unmanaged_said",
        "pings_member_only_repurposed_said",
        "pings_member_only_marathon_said",
    ):
        assert KEY_TYPES[key] == "text" and KEY_HELP[key]
        assert store.get(7, key) == settings_store.PINGS_MEMBER_ONLY_DEFAULTS[key]
    assert "{role}" in store.get(7, "pings_member_only_said")
    assert "while pings_onboarding_managed is on" in KEY_HELP["pings_member_only"]
    assert "{role}" in store.get(7, "pings_member_only_marathon_said")
    assert "Marathon role button" in KEY_HELP["pings_member_only"]
    for key in ("pings_member_only_said", "pings_member_only_marathon_said"):
        with pytest.raises(settings_store.SettingError):
            settings_store.TEXT_CHECKS[key]("Not for you, {nobody}.")


def test_the_ping_role_choices_refuse_anything_else():
    assert coerce_value("pings_mode", "on") == "on"
    assert coerce_value("pings_fan_role_creation", "auto") == "auto"
    assert coerce_value("pings_fan_role_on_unlink", "delete") == "delete"
    assert coerce_value("pings_fan_role_delete", False) is False
    assert coerce_value("pings_fan_role_template", "fans of {name}") == "fans of {name}"
    for key, bad in (
        ("pings_mode", "shadow"),
        ("pings_fan_role_creation", "anybody"),
        ("pings_fan_role_on_unlink", "forget"),
        ("pings_fan_role_delete", "yes"),
        ("pings_fan_role_template", ""),
        ("pings_events_role_name", 5),
    ):
        with pytest.raises(SettingError):
            coerce_value(key, bad)


async def test_every_feature_has_a_log_level_key_defaulting_to_important(store):
    keys = [f"{feature}_log_level" for feature in FEATURES]
    assert len(keys) == 22
    assert "request_log_level" in keys
    assert "pings_log_level" in keys
    assert "raidtrain_log_level" in keys
    for key in keys:
        assert KEY_TYPES[key] == "enum"
        assert KEY_CHOICES[key] == LEVELS
        assert KEY_HELP.get(key)
    # The self-test is the one exception, and it is deliberate: the rows are kept on the
    # dashboard under Test, and none of them is repeated into Discord unless staff ask.
    for key in [one for one in keys if one != "selftest_log_level"]:
        assert store.get(7, key) == "important"
        assert store.default(key) == "important"
    assert store.default("selftest_log_level") == "off"
    assert store.get(7, "selftest_log_level") == "off"


def test_a_log_level_takes_only_the_three_levels():
    assert coerce_value("golive_log_level", "off") == "off"
    assert coerce_value("mod_log_level", "all") == "all"
    for bad in ("quiet", "IMPORTANT", "on", 1, None):
        with pytest.raises(SettingError):
            coerce_value("chat_log_level", bad)


def test_no_log_level_key_is_read_as_a_feature_switch():
    """`api/status.py` calls every key ending in `_mode` a feature; none of these does."""
    assert not [key for key in mode_keys() if key.endswith("_log_level")]
    assert all(not key.endswith("_mode") for key in KEY_TYPES if key.endswith("_log_level"))
async def test_requests_ship_on_and_open_to_everyone_with_nothing_auto_approved(store):
    """Nothing approves itself any more (owner, 2026-09-02: 'Even a staff request can be bad')."""
    assert store.get(7, "request_mode") == "on"
    assert store.get(7, "request_who_can_file") == "everyone"
    assert store.get(7, "request_dm_on_decision") is True
    assert "request_auto_approve_staff" not in KEY_TYPES
    for key in (
        "request_mode",
        "request_who_can_file",
        "request_notify_channel_id",
        "request_status_channel_id",
        "request_dm_on_decision",
        "request_channel_moves",
        "request_review_by_other",
        "request_panel_minutes",
        "request_panel_own_list",
        "request_check_fallback_channel",
        "request_check_on_ready",
        "request_post_buttons",
        "request_forum_adopts_posts",
    ):
        assert key in KEY_TYPES and KEY_HELP.get(key)


async def test_every_card_but_done_posts_and_one_pair_of_eyes_is_enough_until_a_lead_says_otherwise(
    store,
):
    """Owner, 2026-09-03: the done card is the site log's business; a second pair of eyes is off."""
    assert store.get(7, "request_channel_moves") == [
        "filed",
        "in_progress",
        "review",
        "sent_back",
        "hold",
        "declined",
    ]
    assert "done" in REQUEST_CARD_MOVES and "check_asked" in REQUEST_CARD_MOVES
    assert len(REQUEST_CARD_MOVES) == 8
    assert store.get(7, "request_review_by_other") is False
    assert KEY_TYPES["request_channel_moves"] == "enums"
    assert KEY_CHOICES["request_channel_moves"] == REQUEST_CARD_MOVES


async def test_the_two_ask_them_to_check_decisions_are_keys_both_ways(store):
    """Checklist 33 — the fallback ping and the auto-ask are settings, never constants."""
    from black_bloc.settings_panel import reachable_on_the_panel

    assert store.get(7, "request_check_fallback_channel") is True
    assert store.get(7, "request_check_on_ready") is False
    for key in ("request_check_fallback_channel", "request_check_on_ready"):
        assert KEY_TYPES[key] == "bool"
        assert reachable_on_the_panel(key)
        with pytest.raises(SettingError):
            coerce_value(key, "true")
    assert "closed DMs" in KEY_HELP["request_check_fallback_channel"]
    assert "ready to check" in KEY_HELP["request_check_on_ready"]
    await store.set(7, "request_check_on_ready", True)
    assert store.get(7, "request_check_on_ready") is True


async def test_the_two_send_to_decisions_are_keys_both_doors_reach(store):
    """Checklist 33 — send-to-design §A: the move itself and the member's answer window.

    Both are filed under `request` through NAMESPACE_OVERRIDE, because `/settings` groups
    select is at Discord's cap of 25 and a 26th namespace would drop one off it silently."""
    from black_bloc.settings_panel import namespace_of, reachable_on_the_panel
    from black_bloc.settings_store import (
        HANDOFF_CONFIRM_HOURS,
        HANDOFF_CONFIRM_HOURS_MAX,
        HANDOFF_CONFIRM_HOURS_MIN,
    )

    assert HANDOFF_CONFIRM_HOURS == "handoff_confirm_hours"
    assert "handoff_mode" not in KEY_TYPES
    assert KEY_TYPES[HANDOFF_CONFIRM_HOURS] == "int"
    assert store.get(7, HANDOFF_CONFIRM_HOURS) == 24
    assert reachable_on_the_panel(HANDOFF_CONFIRM_HOURS)
    assert namespace_of(HANDOFF_CONFIRM_HOURS) == "request"
    assert KEY_HELP.get(HANDOFF_CONFIRM_HOURS)
    with pytest.raises(SettingError):
        coerce_value(HANDOFF_CONFIRM_HOURS, HANDOFF_CONFIRM_HOURS_MAX + 1)
    with pytest.raises(SettingError):
        coerce_value(HANDOFF_CONFIRM_HOURS, HANDOFF_CONFIRM_HOURS_MIN - 1)
    await store.set(7, HANDOFF_CONFIRM_HOURS, 48)
    assert store.get(7, HANDOFF_CONFIRM_HOURS) == 48


def test_the_card_moves_key_takes_any_of_the_eight_and_nothing_else():
    assert coerce_value("request_channel_moves", []) == []
    assert coerce_value("request_channel_moves", ["done"]) == ["done"]
    assert coerce_value("request_channel_moves", ["done", "done"]) == ["done"]
    assert coerce_value("request_channel_moves", ["done", "filed"]) == ["filed", "done"]
    assert coerce_value("request_review_by_other", True) is True
    for bad in ("done", ["shipped"], ["done", "shipped"], 1, None):
        with pytest.raises(SettingError):
            coerce_value("request_channel_moves", bad)
    with pytest.raises(SettingError):
        coerce_value("request_review_by_other", "true")


def test_the_card_moves_key_is_typed_in_as_a_comma_list_and_read_back_as_words():
    assert parse_value("request_channel_moves", " done , hold ") == ["done", "hold"]
    assert parse_value("request_channel_moves", "") == []
    assert display_value("request_channel_moves", ["done", "hold"]) == "done, hold"
    assert display_value("request_channel_moves", []) == "none of them"


def test_every_registry_key_is_reachable_from_the_panel_as_well_as_the_dashboard():
    """Checklist 33 — a key `/settings` cannot open is a dashboard-only key. `automod_rules` is
    the one deliberate exception: `/automod` ▸ **A rule…** owns the rule book. The opted-out
    roles are the other, website only by the owner's word (2026-10-18)."""
    from black_bloc.settings_panel import groups, has_editor, keys_in

    opened = {key for group in groups() for key in keys_in(group)}

    assert settings_store.SITE_ONLY_KEYS == {
        "marathon_optout_role_ids",
        "marathon_optout_except_role_ids",
    }
    assert opened == set(KEY_TYPES) - settings_store.SITE_ONLY_KEYS
    assert {key for key in opened if not has_editor(key)} == {"automod_rules"}
    assert "request_channel_moves" in opened and "request_review_by_other" in opened


async def test_is_stored_answers_what_clear_would_find_without_deleting_it(store):
    """`Put the default back` renders only on a key with a row, so it must be askable."""
    assert store.get(7, "birthday_role_id") is None
    assert store.is_stored(7, "birthday_role_id") is False

    await store.set(7, "birthday_role_id", 555)
    assert store.is_stored(7, "birthday_role_id") is True
    assert store.is_stored(8, "birthday_role_id") is False

    await store.set(7, "poll_panel_minutes", 10)
    assert store.get(7, "poll_panel_minutes") == store.default("poll_panel_minutes")
    assert store.is_stored(7, "poll_panel_minutes") is True

    assert await store.clear(7, "birthday_role_id") is True
    assert store.is_stored(7, "birthday_role_id") is False
    with pytest.raises(SettingError):
        store.is_stored(7, "not_a_setting")


async def test_both_new_settings_keys_file_under_core_not_a_group_of_their_own(store):
    """Their `settings_` prefix would make a group of their own; CORE_KEYS is what stops it.

    The count is 23 because `logs_count` / `logs_important_only` opened a `logs` group on
    purpose — they belong to every feature's Logs button, not to `/settings`.
    """
    assert namespace_of("settings_panel_minutes") == "core"
    assert namespace_of("settings_core_keys_admin_only") == "core"
    assert len({namespace_of(key) for key in KEY_TYPES}) == 25


async def test_the_live_half_ships_off_and_is_reachable_from_both_doors(store):
    """Checklist 33: the three decisions youtube-live adds are registry keys, not constants."""
    from black_bloc.settings_panel import reachable_on_the_panel

    assert "youtube_live_mode" not in KEY_TYPES
    assert store.get(7, "golive_youtube") is False
    assert KEY_TYPES["golive_youtube"] == "bool" and namespace_of("golive_youtube") == "golive"
    assert KEY_HELP["golive_youtube"] and reachable_on_the_panel("golive_youtube")
    assert store.get(7, "youtube_live_poll_minutes") == 5
    assert store.get(7, "youtube_live_end_misses") == 2
    for key in ("youtube_live_poll_minutes", "youtube_live_end_misses"):
        assert KEY_HELP[key] and reachable_on_the_panel(key)
        assert namespace_of(key) == "youtube"


async def test_the_live_probe_gap_and_the_quiet_probe_count_are_both_bounded(store):
    """A one-minute probe fetches the same page twice; one quiet probe ends a live stream."""
    for key, low, high in (
        ("youtube_live_poll_minutes", 2, 60),
        ("youtube_live_end_misses", 1, 5),
    ):
        assert coerce_value(key, low) == low and coerce_value(key, high) == high
        with pytest.raises(SettingError):
            coerce_value(key, low - 1)
        with pytest.raises(SettingError):
            coerce_value(key, high + 1)
    with pytest.raises(SettingError):
        coerce_value("youtube_live_mode", "sometimes")


async def test_a_saved_draft_is_kept_a_fortnight_and_zero_days_keeps_it_for_ever(store):
    from black_bloc.settings_panel import reachable_on_the_panel

    assert store.get(7, "poll_draft_days") == POLL_DRAFT_DAYS == 14
    assert KEY_TYPES["poll_draft_days"] == "int"
    assert "0 keeps it for ever" in KEY_HELP["poll_draft_days"]
    assert reachable_on_the_panel("poll_draft_days")
    await store.set(7, "poll_draft_days", 0)
    assert store.get(7, "poll_draft_days") == 0
    await store.set(7, "poll_draft_days", POLL_DRAFT_MAX_DAYS)
    with pytest.raises(SettingError):
        coerce_value("poll_draft_days", POLL_DRAFT_MAX_DAYS + 1)
    with pytest.raises(SettingError):
        coerce_value("poll_draft_days", -1)
    with pytest.raises(SettingError):
        coerce_value("poll_draft_days", "14")
    assert parse_value("poll_draft_days", "30") == 30


async def test_a_logs_button_opens_on_ten_lines_and_the_bounds_are_the_embeds_room(store):
    """The step Show more adds is the same number, so one setting decides both."""
    from black_bloc.settings_panel import reachable_on_the_panel

    assert store.get(7, "logs_count") == LOGS_DEFAULT == 10
    assert KEY_TYPES["logs_count"] == "int"
    assert f"from {LOGS_MIN} to {LOGS_MAX}" in KEY_HELP["logs_count"]
    assert "Show more" in KEY_HELP["logs_count"]
    assert reachable_on_the_panel("logs_count")
    await store.set(7, "logs_count", LOGS_MAX)
    assert store.get(7, "logs_count") == LOGS_MAX
    await store.set(7, "logs_count", LOGS_MIN)
    with pytest.raises(SettingError):
        coerce_value("logs_count", LOGS_MAX + 1)
    with pytest.raises(SettingError):
        coerce_value("logs_count", LOGS_MIN - 1)
    with pytest.raises(SettingError):
        coerce_value("logs_count", "10")
    assert parse_value("logs_count", "25") == 25


async def test_the_status_channel_is_blank_so_one_channel_carries_both_kinds_of_line(store):
    assert store.get(7, "request_status_channel_id") is None


def test_the_request_switches_only_take_the_words_they_document():
    assert coerce_value("request_mode", "off") == "off"
    assert coerce_value("request_who_can_file", "staff") == "staff"
    assert coerce_value("request_notify_channel_id", 12) == 12
    assert coerce_value("request_status_channel_id", 13) == 13
    for key, bad in (
        ("request_mode", "shadow"),
        ("request_who_can_file", "mods"),
        ("request_status_channel_id", "13"),
        ("request_notify_channel_id", "12"),
        ("request_dm_on_decision", 1),
    ):
        with pytest.raises(SettingError):
            coerce_value(key, bad)


async def test_every_memory_decision_is_a_key_the_dashboard_and_the_bot_both_reach(store):
    """Phase 17 D1-D5 plus the three the Fable session settled: none of them is a constant."""
    for key in (
        "chat_memory_mode",
        "chat_memory_consent",
        "chat_memory_retention_days",
        "chat_memory_dm_scope",
        "chat_memory_staff_view",
        "chat_memory_notes_max",
        "chat_memory_threads_max",
        "chat_memory_model",
    ):
        assert key in KEY_TYPES and KEY_HELP.get(key)
    assert store.get(7, "chat_memory_mode") == "off"
    assert store.get(7, "chat_memory_consent") == "optout"
    assert store.get(7, "chat_memory_retention_days") == 180
    assert store.get(7, "chat_memory_dm_scope") == "separate"
    assert store.get(7, "chat_memory_staff_view") == "counts"
    assert store.get(7, "chat_memory_notes_max") == 6
    assert store.get(7, "chat_memory_threads_max") == 5
    assert store.get(7, "chat_memory_model") == ""
    for key in ("chat_memory_consent", "chat_memory_staff_view"):
        assert "/chat memory" not in KEY_HELP[key]
        assert "/memory" in KEY_HELP[key]


async def test_memory_that_works_and_how_we_talk_are_three_keys_both_doors_reach(store):
    from black_bloc.chat_memory import RAPPORT_LINE

    assert KEY_TYPES["chat_memory_min_turns"] == "int"
    assert KEY_TYPES["chat_memory_rapport_max"] == "int"
    assert KEY_TYPES["chat_memory_rapport_line"] == "text"
    assert store.get(7, "chat_memory_min_turns") == 1
    assert store.get(7, "chat_memory_rapport_max") == 4
    assert store.get(7, "chat_memory_rapport_line") == RAPPORT_LINE
    for key in ("chat_memory_min_turns", "chat_memory_rapport_max", "chat_memory_rapport_line"):
        assert KEY_HELP.get(key) and settings_store.namespace_of(key) == "chat"
    assert KEY_TYPES["chat_memory_sweep_hours"] == "int"
    assert store.get(7, "chat_memory_sweep_hours") == 1
    assert settings_store.namespace_of("chat_memory_sweep_hours") == "chat"
    assert "chat_daily_turns" in KEY_HELP["chat_memory_sweep_hours"]
    assert coerce_value("chat_memory_sweep_hours", 24) == 24
    for bad in (0, 25):
        with pytest.raises(SettingError):
            coerce_value("chat_memory_sweep_hours", bad)
    assert coerce_value("chat_memory_min_turns", 10) == 10
    assert coerce_value("chat_memory_rapport_max", 0) == 0
    assert coerce_value("chat_memory_rapport_line", "{number}. {text}") == "{number}. {text}"
    for key, bad in (
        ("chat_memory_min_turns", 0),
        ("chat_memory_min_turns", 11),
        ("chat_memory_rapport_max", 21),
        ("chat_memory_rapport_line", "no placeholders at all"),
        ("chat_memory_rapport_line", "{number} {text} {secret}"),
        ("chat_memory_rapport_line", "{number} {text} " + "x" * 200),
    ):
        with pytest.raises(SettingError):
            coerce_value(key, bad)


def test_the_memory_choices_refuse_anything_else():
    assert coerce_value("chat_memory_mode", "on") == "on"
    assert coerce_value("chat_memory_consent", "optin") == "optin"
    assert coerce_value("chat_memory_dm_scope", "shared") == "shared"
    assert coerce_value("chat_memory_staff_view", "full") == "full"
    assert coerce_value("chat_memory_retention_days", 0) == 0
    assert coerce_value("chat_memory_notes_max", 20) == 20
    for key, bad in (
        ("chat_memory_mode", "shadow"),
        ("chat_memory_consent", "always"),
        ("chat_memory_dm_scope", "both"),
        ("chat_memory_staff_view", "some"),
        ("chat_memory_retention_days", "180"),
        ("chat_memory_notes_max", 21),
        ("chat_memory_threads_max", 21),
        ("chat_memory_model", ""),
    ):
        with pytest.raises(SettingError):
            coerce_value(key, bad)


def test_the_memory_switch_is_a_part_of_chat_rather_than_a_feature_of_its_own():
    """`api/status.py` would otherwise offer a `chat_memory` feature with no page behind it."""
    assert "chat_memory_mode" in KEY_TYPES
    assert "chat_memory_mode" not in mode_keys()

async def test_every_raid_train_decision_is_a_key_both_the_dashboard_and_the_bot_reach(store):
    """Phase 18 D1-D14: not one of them is a constant in the cog."""
    for key in (
        "raidtrain_mode",
        "raidtrain_organizer_role_id",
        "raidtrain_channel_id",
        "raidtrain_ping_role_id",
        "raidtrain_slot_minutes",
        "raidtrain_reminder_minutes",
        "raidtrain_poll_minutes",
        "raidtrain_require_link",
        "raidtrain_thread",
        "raidtrain_live_posts",
        "raidtrain_max_slots_per_member",
        "raidtrain_scheduled_event",
        RAIDTRAIN_SCHEDULED_NAME_KEY,
        "raidtrain_log_level",
    ):
        assert key in KEY_TYPES and KEY_HELP.get(key)
    assert store.get(7, "raidtrain_mode") == "off"
    assert store.get(7, "raidtrain_slot_minutes") == 60
    assert store.get(7, "raidtrain_reminder_minutes") == 30
    assert store.get(7, "raidtrain_poll_minutes") == 5
    assert store.get(7, "raidtrain_require_link") is True
    assert store.get(7, "raidtrain_thread") is True
    assert store.get(7, "raidtrain_live_posts") is True
    assert store.get(7, "raidtrain_max_slots_per_member") == 1
    assert store.get(7, "raidtrain_scheduled_event") is False
    assert store.get(7, RAIDTRAIN_SCHEDULED_NAME_KEY) == RAIDTRAIN_SCHEDULED_NAME_TEMPLATE
    assert store.get(7, "raidtrain_channel_id") is None
    assert store.get(7, "raidtrain_organizer_role_id") is None


def test_a_raid_trains_calendar_name_is_the_plain_title_until_staff_change_it():
    """Owner 2026-09-10: "Leave raid train as it is now but let it be changeable"."""
    assert RAIDTRAIN_SCHEDULED_NAME_TEMPLATE == "{title}"
    assert KEY_TYPES[RAIDTRAIN_SCHEDULED_NAME_KEY] == "text"
    assert namespace_of(RAIDTRAIN_SCHEDULED_NAME_KEY) == "raidtrain"


def test_the_raid_train_calendar_name_is_held_to_the_same_rules_as_an_events():
    assert coerce_value(RAIDTRAIN_SCHEDULED_NAME_KEY, "  BaF: {title}  ") == "BaF: {title}"
    assert (
        coerce_value(RAIDTRAIN_SCHEDULED_NAME_KEY, EVENTS_SCHEDULED_NAME_TEMPLATE)
        == EVENTS_SCHEDULED_NAME_TEMPLATE
    )

    with pytest.raises(SettingError) as caught:
        coerce_value(RAIDTRAIN_SCHEDULED_NAME_KEY, "Feat. BaF")

    assert "{title}" in str(caught.value) and "Nothing was changed" in str(caught.value)

    with pytest.raises(SettingError) as caught:
        coerce_value(RAIDTRAIN_SCHEDULED_NAME_KEY, "{title} on {date}")

    assert "{date}" in str(caught.value) and "{title}" in str(caught.value)


def test_the_raid_train_numbers_refuse_a_figure_that_would_break_the_sweep():
    assert coerce_value("raidtrain_slot_minutes", 15) == 15
    assert coerce_value("raidtrain_max_slots_per_member", 0) == 0
    for key, bad, said in (
        ("raidtrain_slot_minutes", 14, "start a stream"),
        ("raidtrain_slot_minutes", 721, "half a day"),
        ("raidtrain_reminder_minutes", 4, "enough notice"),
        ("raidtrain_reminder_minutes", 1441, "day before"),
        ("raidtrain_poll_minutes", 0, "once every"),
        ("raidtrain_poll_minutes", 61, "miss its own reminder"),
        ("raidtrain_max_slots_per_member", 25, "set it to 0"),
    ):
        with pytest.raises(SettingError) as caught:
            coerce_value(key, bad)
        assert said in str(caught.value)


def test_the_spotlight_poll_takes_one_minute_and_refuses_none_in_words():
    assert coerce_value("spotlight_poll_minutes", 1) == 1
    assert coerce_value("spotlight_poll_minutes", 30) == 30
    with pytest.raises(SettingError) as caught:
        coerce_value("spotlight_poll_minutes", 0)
    assert "shorter than 1 minute" in str(caught.value)
    with pytest.raises(SettingError):
        coerce_value("spotlight_poll_minutes", 31)


def test_the_raid_train_switches_only_take_the_words_they_document():
    assert coerce_value("raidtrain_mode", "shadow") == "shadow"
    assert coerce_value("raidtrain_require_link", False) is False
    for key, bad in (
        ("raidtrain_mode", "sometimes"),
        ("raidtrain_thread", "yes"),
        ("raidtrain_live_posts", 1),
        ("raidtrain_scheduled_event", "on"),
        ("raidtrain_channel_id", "12"),
        ("raidtrain_organizer_role_id", "12"),
    ):
        with pytest.raises(SettingError):
            coerce_value(key, bad)

async def test_applications_ship_off_with_a_thirty_day_wait_and_decision_dms_on(store):
    assert store.get(1, "applications_mode") == "off"
    assert store.get(1, "applications_retry_days") == 30
    assert store.get(1, "applications_dm_on_decision") is True
    assert store.get(1, "applications_channel_id") is None
    assert store.get(1, "applications_approver_role_id") is None
    assert store.get(1, "applications_ping_role_id") is None
    assert store.get(1, "applications_log_level") == "important"


async def test_the_application_keys_are_typed_and_the_mode_is_the_three_way_one(store):
    assert KEY_TYPES["applications_mode"] == "enum"
    assert KEY_TYPES["applications_channel_id"] == "channel"
    assert KEY_TYPES["applications_approver_role_id"] == "role"
    assert KEY_TYPES["applications_ping_role_id"] == "role"
    assert KEY_TYPES["applications_retry_days"] == "int"
    assert KEY_TYPES["applications_dm_on_decision"] == "bool"
    for name in ("off", "shadow", "on"):
        assert await store.set(1, "applications_mode", name) == name
    with pytest.raises(SettingError):
        await store.set(1, "applications_mode", "maybe")


async def test_a_wait_longer_than_ten_years_is_refused_with_its_own_sentence(store):
    assert await store.set(1, "applications_retry_days", 0) == 0
    with pytest.raises(SettingError) as caught:
        await store.set(1, "applications_retry_days", 3651)
    assert "permanent no with extra steps" in str(caught.value)


async def test_the_eleven_golive_keys_the_site_owns_are_untouched(store):
    """The panel WRITES only golive_mode; the rest stay the Go-live page's to edit."""
    wanted = {
        "golive_mode": "shadow",
        "golive_channel_id": None,
        "golive_template": None,
        "golive_end_template": GOLIVE_END_TEMPLATE,
        "golive_live_role_id": None,
        "golive_require_role_id": None,
        "golive_ignore_role_id": None,
        "golive_cooldown_minutes": 60,
        "golive_ping_role_id": None,
        "golive_max_session_hours": 12,
        "golive_embed": True,
    }
    for key, value in wanted.items():
        assert key in KEY_TYPES, key
        assert KEY_HELP[key], key
        if value is not None:
            assert store.get(7, key) == value, key


async def test_the_reply_style_defaults_to_both_and_refuses_a_fourth_word(store):
    """Checklist 33: the Settings page and `/settings` ▸ **A setting group…** both reach it."""
    from black_bloc.settings_panel import reachable_on_the_panel
    from black_bloc.settings_store import MODMAIL_REPLY_STYLES

    assert MODMAIL_REPLY_STYLES == ("buttons", "typing", "both")
    assert store.get(7, "modmail_reply_style") == "both"
    assert KEY_TYPES["modmail_reply_style"] == "enum"
    assert KEY_CHOICES["modmail_reply_style"] == MODMAIL_REPLY_STYLES
    assert reachable_on_the_panel("modmail_reply_style")
    for style in MODMAIL_REPLY_STYLES:
        await store.set(7, "modmail_reply_style", style)
        assert store.get(7, "modmail_reply_style") == style
    with pytest.raises(SettingError):
        coerce_value("modmail_reply_style", "shouting")


async def test_the_three_self_test_keys_are_core_keys_reachable_from_both_doors(store):
    """Checklist 33: every decision the self-test makes is a registry key, so the Settings
    page and `/settings` ▸ **A setting group…** ▸ **core** both reach it."""
    from black_bloc.settings_panel import reachable_on_the_panel
    from black_bloc.settings_store import (
        SELFTEST_CHANNEL_ID,
        SELFTEST_LOG_LEVEL,
        SELFTEST_ON_BOOT,
        SELFTEST_PURGE_MINUTES,
        namespace_of,
    )

    keys = (SELFTEST_ON_BOOT, SELFTEST_CHANNEL_ID, SELFTEST_PURGE_MINUTES, SELFTEST_LOG_LEVEL)
    for key in keys:
        assert namespace_of(key) == "core", key
        assert reachable_on_the_panel(key), key
        assert KEY_HELP.get(key), key
    assert KEY_TYPES[SELFTEST_ON_BOOT] == "bool"
    assert KEY_TYPES[SELFTEST_CHANNEL_ID] == "channel"
    assert KEY_TYPES[SELFTEST_PURGE_MINUTES] == "int"


async def test_the_self_test_runs_at_boot_posts_to_the_test_channel_and_purges_in_a_minute(store):
    """Owner 2026-09-05: 'after 5 minutes purge'; a minute since 2026-09-10 ('last 60s instead')."""
    from black_bloc.settings_store import (
        SELFTEST_CHANNEL_ID,
        SELFTEST_ON_BOOT,
        SELFTEST_PURGE_MINUTES,
    )

    assert store.get(7, SELFTEST_ON_BOOT) is True
    assert store.get(7, SELFTEST_PURGE_MINUTES) == 1
    assert store.get(7, SELFTEST_CHANNEL_ID) == store.settings.test_channel_id
    assert store.default(SELFTEST_CHANNEL_ID) == store.settings.test_channel_id

    await store.set(7, SELFTEST_PURGE_MINUTES, 60)
    assert store.get(7, SELFTEST_PURGE_MINUTES) == 60
    # Zero would delete the cards before anybody could look; a day is the ceiling.
    with pytest.raises(SettingError):
        coerce_value(SELFTEST_PURGE_MINUTES, 0)
    with pytest.raises(SettingError):
        coerce_value(SELFTEST_PURGE_MINUTES, 1441)
    assert parse_value(SELFTEST_PURGE_MINUTES, "15") == 15


async def test_the_boot_run_is_on_by_default_only_while_test_mode_is_on(tmp_path, monkeypatch):
    """Owner 2026-09-20: 'now that we're no longer in test mode, we don't need to have black
    bloc post every panel in logs. Let's leave that as a default when in test mode'."""
    from black_bloc.settings_store import SELFTEST_ON_BOOT

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    db = Database(tmp_path / "boot.sqlite3")
    await db.connect()
    try:
        rehearsing = SettingsStore(
            db, load_settings(_env_file=None, test_mode=True, test_channel_id=TEST_CH)
        )
        live = SettingsStore(db, load_settings(_env_file=None, test_mode=False))
        await rehearsing.load()
        await live.load()

        assert rehearsing.default(SELFTEST_ON_BOOT) is True
        assert live.default(SELFTEST_ON_BOOT) is False
        assert rehearsing.get(7, SELFTEST_ON_BOOT) is True
        assert live.get(7, SELFTEST_ON_BOOT) is False

        # Either way it is one bool in group core, so staff can say otherwise from both doors.
        await live.set(7, SELFTEST_ON_BOOT, True)
        assert live.get(7, SELFTEST_ON_BOOT) is True
        await live.clear(7, SELFTEST_ON_BOOT)
        assert live.get(7, SELFTEST_ON_BOOT) is False
    finally:
        await db.close()


# `site/public/assets/labels.js` is what the Settings page prints under a key's name. The
# thirteen keys that had no line there were given one on 2026-09-05, so the list is EMPTY and
# the guard below is total: a registry key added without a sentence now fails by name.
NO_LABEL_YET = ()


def test_every_registry_key_the_site_shows_has_a_label():
    """The four `*_panel_minutes` keys the panel waves added sat unlabelled for two days.

    An unlabelled key is not a crash, which is why nobody notices: the Settings page just
    prints `request_panel_minutes` at somebody instead of saying what it does.
    """
    root = pathlib.Path(settings_store.__file__).resolve().parent.parent
    text = (root / "site" / "public" / "assets" / "labels.js").read_text(encoding="utf-8")
    labelled = {found.group(1) for found in re.finditer(r"^\s{2}([a-z_0-9]+):", text, re.M)}
    assert sorted(set(KEY_TYPES) - labelled) == sorted(NO_LABEL_YET)


# The "When?" picker's five keys (`docs/info/when-picker-design.md` §5 and §5b). Every decision
# the draft panels make is here rather than in a cog, so the Settings page and `/settings
# set-value` both reach it — checklist 33.


async def test_every_when_picker_decision_is_a_key_both_doors_reach(store):
    for key in (
        DEFAULT_TIMEZONE_KEY,
        TIMEZONE_CHOICES_KEY,
        TIME_STEP_KEY,
        "events_default_minutes",
        EVENTS_SCHEDULED_NAME_KEY,
    ):
        assert key in KEY_TYPES and KEY_HELP.get(key)
    assert KEY_TYPES[DEFAULT_TIMEZONE_KEY] == "text"
    assert KEY_TYPES[TIMEZONE_CHOICES_KEY] == "text"
    assert KEY_TYPES[EVENTS_SCHEDULED_NAME_KEY] == "text"
    assert KEY_TYPES[TIME_STEP_KEY] == "int"
    assert KEY_TYPES["events_default_minutes"] == "int"
    assert store.get(7, DEFAULT_TIMEZONE_KEY) == "America/Phoenix"
    assert store.get(7, TIME_STEP_KEY) == TIME_STEP_MINUTES == 15
    assert store.get(7, "events_default_minutes") == EVENTS_DEFAULT_MINUTES == 120
    assert store.get(7, EVENTS_SCHEDULED_NAME_KEY) == "{title} Feat. BaF"


async def test_the_where_link_decision_is_a_key_both_doors_reach(store):
    """Checklist 33: the owner said append the link, so both doors can say otherwise."""
    key = "events_where_link_in_description"

    assert KEY_TYPES[key] == "bool" and KEY_HELP.get(key)
    assert namespace_of(key) == "events"
    assert store.get(7, key) is True
    assert parse_value(key, "off") is False


def test_the_three_timezone_keys_are_filed_under_events_and_make_no_group_of_their_own():
    for key in (DEFAULT_TIMEZONE_KEY, TIMEZONE_CHOICES_KEY, TIME_STEP_KEY):
        assert namespace_of(key) == "events"
    assert namespace_of("events_default_minutes") == "events"
    assert namespace_of(EVENTS_SCHEDULED_NAME_KEY) == "events"


async def test_the_zone_dropdown_ships_the_twenty_four_the_design_names(store):
    stored = store.get(7, TIMEZONE_CHOICES_KEY)
    names = [one.strip() for one in stored.split(",")]

    assert len(TIMEZONE_CHOICES) == TIMEZONE_CHOICES_MAX == 24
    assert names == list(TIMEZONE_CHOICES)
    assert names[0] == "America/Phoenix"
    assert all(is_known(one) for one in names)


def test_a_default_timezone_black_bloc_cannot_resolve_is_refused_by_name():
    assert coerce_value(DEFAULT_TIMEZONE_KEY, " Europe/London ") == "Europe/London"

    with pytest.raises(SettingError) as caught:
        coerce_value(DEFAULT_TIMEZONE_KEY, "Phoenix")

    assert "Phoenix" in str(caught.value)
    assert "Did you mean" in str(caught.value)
    assert "America/Phoenix" in str(caught.value)


def test_a_default_timezone_nothing_resembles_is_refused_without_a_guess():
    with pytest.raises(SettingError) as caught:
        coerce_value(DEFAULT_TIMEZONE_KEY, "Middle/Earth")

    assert "Middle/Earth" in str(caught.value)
    assert "Did you mean" not in str(caught.value)


def test_the_zone_list_drops_what_this_machine_cannot_resolve_and_keeps_the_rest():
    kept = coerce_value(TIMEZONE_CHOICES_KEY, "America/Phoenix, Middle/Earth, Europe/London")

    assert kept == "America/Phoenix, Europe/London"


def test_the_zone_list_is_cut_to_the_twenty_four_the_dropdown_can_hold():
    """The 25th slot belongs to `Other — type it…`, which is how the rest are reached."""
    typed = ", ".join([*TIMEZONE_CHOICES, "Europe/Lisbon", "Asia/Manila"])

    kept = coerce_value(TIMEZONE_CHOICES_KEY, typed).split(", ")

    assert len(kept) == TIMEZONE_CHOICES_MAX
    assert "Asia/Manila" not in kept


def test_the_zone_list_never_keeps_the_same_name_twice():
    kept = coerce_value(TIMEZONE_CHOICES_KEY, "Asia/Tokyo, Asia/Tokyo, Europe/London")

    assert kept == "Asia/Tokyo, Europe/London"


def test_a_zone_list_with_nothing_known_in_it_is_refused_rather_than_emptied():
    with pytest.raises(SettingError) as caught:
        coerce_value(TIMEZONE_CHOICES_KEY, "Middle/Earth, Narnia")

    assert "Region/City" in str(caught.value) and "24" in str(caught.value)


def test_the_calendar_name_must_say_which_event_it_is():
    assert coerce_value(EVENTS_SCHEDULED_NAME_KEY, "{title} Feat. BaF") == "{title} Feat. BaF"
    assert coerce_value(EVENTS_SCHEDULED_NAME_KEY, "  BaF: {title}  ") == "BaF: {title}"

    with pytest.raises(SettingError) as caught:
        coerce_value(EVENTS_SCHEDULED_NAME_KEY, "Feat. BaF")

    assert "{title}" in str(caught.value)


def test_a_calendar_name_with_a_placeholder_nothing_can_fill_is_refused_by_name():
    with pytest.raises(SettingError) as caught:
        coerce_value(EVENTS_SCHEDULED_NAME_KEY, "{title} on {date}")

    assert "{date}" in str(caught.value)
    assert "{title}" in str(caught.value)


def test_the_minute_step_and_the_default_length_refuse_a_figure_the_pickers_cannot_render():
    assert coerce_value(TIME_STEP_KEY, 5) == 5
    assert coerce_value(TIME_STEP_KEY, 60) == 60
    assert coerce_value("events_default_minutes", 30) == 30
    for key, bad, said in (
        (TIME_STEP_KEY, 4, "twelve options"),
        (TIME_STEP_KEY, 61, "one option"),
        ("events_default_minutes", 4, "over before"),
        ("events_default_minutes", 10081, "a week"),
    ):
        with pytest.raises(SettingError) as caught:
            coerce_value(key, bad)
        assert said in str(caught.value), key


async def test_a_lead_can_change_all_five_through_the_store_the_settings_page_writes_to(store):
    await store.set(7, DEFAULT_TIMEZONE_KEY, "Europe/London")
    await store.set(7, TIMEZONE_CHOICES_KEY, "Europe/London, Asia/Tokyo")
    await store.set(7, TIME_STEP_KEY, parse_value(TIME_STEP_KEY, "30"))
    await store.set(7, "events_default_minutes", parse_value("events_default_minutes", "90"))
    await store.set(7, EVENTS_SCHEDULED_NAME_KEY, "{title} — Black in a Flash")

    assert store.get(7, DEFAULT_TIMEZONE_KEY) == "Europe/London"
    assert store.get(7, TIMEZONE_CHOICES_KEY) == "Europe/London, Asia/Tokyo"
    assert store.get(7, TIME_STEP_KEY) == 30
    assert store.get(7, "events_default_minutes") == 90
    assert store.get(7, EVENTS_SCHEDULED_NAME_KEY) == "{title} — Black in a Flash"


async def test_the_pin_key_is_typed_explained_and_defaulted_and_the_shadow_note_is_gone(store):
    """Checklist 33: it reaches the Settings page and the /settings panel from the registry."""
    assert KEY_TYPES["poll_pin"] == "bool" and KEY_HELP.get("poll_pin")
    assert store.get(7, "poll_pin") is True
    assert "poll_shadow_note" not in KEY_TYPES


def test_the_poll_mode_help_names_both_words_and_post_to_test():
    said = KEY_HELP["poll_mode"]

    assert all(word in said for word in ("off", "on", "Post to test"))
    assert KEY_CHOICES["poll_mode"] == ("off", "on")


def test_the_front_door_mode_takes_off_and_on_and_its_help_names_post_to_test():
    said = KEY_HELP[settings_store.FRONTDOOR_MODE]

    assert KEY_CHOICES[settings_store.FRONTDOOR_MODE] == ("off", "on")
    assert settings_store.FRONTDOOR_MODES == ("off", "on")
    assert all(word in said for word in ("off", "on", "Post to test"))
    assert "shadow" not in said


async def test_the_front_door_still_ships_on_and_stays_in_the_modmail_group(store):
    assert store.get(7, settings_store.FRONTDOOR_MODE) == "on"
    assert settings_store.FRONTDOOR_MODE_DEFAULT == "on"
    assert namespace_of(settings_store.FRONTDOOR_MODE) == "modmail"

    with pytest.raises(SettingError):
        await store.set(7, settings_store.FRONTDOOR_MODE, "shadow")


async def test_the_rehearsal_home_is_a_core_key_reachable_from_both_doors(store):
    """Checklist 33, and the 25-group cap: `shadow_` would have been a group of its own."""
    key = settings_store.SHADOW_CHANNEL
    assert key in KEY_TYPES and KEY_HELP.get(key)
    assert key in settings_store.CORE_KEYS
    assert namespace_of(key) == "core"
    assert KEY_TYPES[key] == "channel"
    assert "rehearsal_note" not in KEY_TYPES


def test_the_test_channel_help_says_it_widens_test_mode_and_serves_every_feature():
    said = KEY_HELP[settings_store.SHADOW_CHANNEL]

    assert said.startswith("the test channel") and "every feature" in said
    assert "test mode" in said and "one channel" in said
    assert "wins over this" not in said


async def test_the_rehearsal_home_ships_blank(store):
    assert store.get(7, settings_store.SHADOW_CHANNEL) is None


def test_no_feature_has_a_test_channel_of_its_own_but_the_structure_notice():
    """One test channel (one-test-channel-design.md); the structure notice never falls back."""
    own = sorted(key for key in KEY_TYPES if key.endswith("_shadow_channel_id"))

    assert own == ["structure_backup_shadow_channel_id"]


async def test_the_two_boot_status_keys_are_core_and_reachable_from_both_doors(store):
    """Checklist 33, and the 25-group cap: `boot_` and `shutdown_` would each be a group."""
    assert "boot_status_mode" not in KEY_TYPES
    for key in (
        settings_store.BOOT_STATUS_TEXT_KEY,
        settings_store.SHUTDOWN_STATUS_TEXT_KEY,
    ):
        assert key in KEY_TYPES and KEY_HELP.get(key)
        assert key in settings_store.CORE_KEYS
        assert namespace_of(key) == "core"
    assert KEY_TYPES[settings_store.BOOT_STATUS_TEXT_KEY] == "text"
    assert KEY_TYPES[settings_store.SHUTDOWN_STATUS_TEXT_KEY] == "text"


async def test_the_boot_status_ships_with_both_sentences_written(store):
    assert store.get(7, settings_store.BOOT_STATUS_TEXT_KEY) == settings_store.BOOT_STATUS_TEXT
    assert (
        store.get(7, settings_store.SHUTDOWN_STATUS_TEXT_KEY)
        == settings_store.SHUTDOWN_STATUS_TEXT
    )
    assert len(settings_store.CORE_KEYS) == 501


async def test_stored_values_finds_every_guild_that_set_a_key(store):
    assert store.stored_values(settings_store.SHADOW_CHANNEL) == {}

    await store.set(7, settings_store.SHADOW_CHANNEL, 4242)
    await store.set(8, settings_store.SHADOW_CHANNEL, 99)

    assert store.stored_values(settings_store.SHADOW_CHANNEL) == {7: 4242, 8: 99}

    await store.clear(7, settings_store.SHADOW_CHANNEL)
    assert store.stored_values(settings_store.SHADOW_CHANNEL) == {8: 99}


async def test_stored_values_refuses_a_key_that_is_not_a_setting(store):
    with pytest.raises(settings_store.SettingError):
        store.stored_values("never_heard_of_it")


def test_the_moved_line_is_a_text_key_in_the_events_namespace_with_a_default():
    """§H: the words the old room hears are a setting, not a constant only the code knows."""
    assert KEY_TYPES[EVENTS_MOVED_LINE_KEY] == "text"
    assert namespace_of(EVENTS_MOVED_LINE_KEY) == "events"
    assert "{post}" in EVENTS_MOVED_LINE
    assert "{post}" in KEY_HELP[EVENTS_MOVED_LINE_KEY]


def test_the_moved_line_takes_post_and_refuses_any_other_placeholder():
    assert coerce_value(EVENTS_MOVED_LINE_KEY, "  Over in {post} now.  ") == "Over in {post} now."
    assert coerce_value(EVENTS_MOVED_LINE_KEY, "This room is closing.") == "This room is closing."

    with pytest.raises(SettingError) as caught:
        coerce_value(EVENTS_MOVED_LINE_KEY, "Off to {nowhere} we go.")

    assert "{nowhere}" in str(caught.value) and "{post}" in str(caught.value)


# --- the live card's top line (end-wording-design §C2) -----------------------------------------


def test_the_live_author_is_a_golive_text_key_with_help_and_the_words_the_card_reads_today():
    assert KEY_TYPES[GOLIVE_LIVE_AUTHOR_KEY] == "text"
    assert namespace_of(GOLIVE_LIVE_AUTHOR_KEY) == "golive"
    assert "{name}" in KEY_HELP[GOLIVE_LIVE_AUTHOR_KEY]
    assert "{platform}" in KEY_HELP[GOLIVE_LIVE_AUTHOR_KEY]
    assert "{duration}" not in KEY_HELP[GOLIVE_LIVE_AUTHOR_KEY]


async def test_the_live_author_ships_the_line_the_card_already_drew(store):
    assert store.get(7, GOLIVE_LIVE_AUTHOR_KEY) == GOLIVE_LIVE_AUTHOR
    assert GOLIVE_LIVE_AUTHOR == "{name} is now live on {platform}!"


def test_the_live_author_takes_name_and_platform_and_refuses_duration():
    assert coerce_value(GOLIVE_LIVE_AUTHOR_KEY, "  {name} on {platform}  ") == (
        "{name} on {platform}"
    )

    with pytest.raises(SettingError) as caught:
        coerce_value(GOLIVE_LIVE_AUTHOR_KEY, "{name} has streamed {duration}")

    assert "{duration}" in str(caught.value) and "{platform}" in str(caught.value)


def test_the_live_author_may_be_left_blank_so_the_card_keeps_its_own_line():
    assert coerce_value(GOLIVE_LIVE_AUTHOR_KEY, "") == ""
    assert coerce_value(GOLIVE_LIVE_AUTHOR_KEY, GOLIVE_LIVE_AUTHOR) == GOLIVE_LIVE_AUTHOR


# --- co-streaming: the switch and the two wordings (costream-design §B) ------------------------


def test_the_two_co_stream_wordings_sit_in_the_golive_namespace_with_help_and_a_default():
    assert "golive_costream_mode" not in KEY_TYPES
    for key in (
        GOLIVE_COSTREAM_TEMPLATE_KEY,
        GOLIVE_COSTREAM_AUTHOR_KEY,
    ):
        assert namespace_of(key) == "golive" and KEY_HELP[key]
    assert KEY_TYPES[GOLIVE_COSTREAM_TEMPLATE_KEY] == "text"
    assert KEY_TYPES[GOLIVE_COSTREAM_AUTHOR_KEY] == "text"


async def test_co_streaming_wordings_ship_with_their_defaults(store):
    assert store.get(7, GOLIVE_COSTREAM_TEMPLATE_KEY) == GOLIVE_COSTREAM_TEMPLATE
    assert store.get(7, GOLIVE_COSTREAM_AUTHOR_KEY) == GOLIVE_COSTREAM_AUTHOR


def test_both_co_stream_wordings_take_the_same_seven_placeholders_and_no_others():
    for key in (GOLIVE_COSTREAM_TEMPLATE_KEY, GOLIVE_COSTREAM_AUTHOR_KEY):
        assert coerce_value(key, "  {name} {game} {title} {url} ") == "{name} {game} {title} {url}"
        assert coerce_value(key, "{platform} {also_url} {also_platform}") == (
            "{platform} {also_url} {also_platform}"
        )

        with pytest.raises(SettingError) as caught:
            coerce_value(key, "and on {duration} too")

        assert "{duration}" in str(caught.value) and "{also_url}" in str(caught.value)


def test_the_shipped_co_stream_wordings_pass_their_own_validator():
    assert coerce_value(GOLIVE_COSTREAM_TEMPLATE_KEY, GOLIVE_COSTREAM_TEMPLATE)
    assert coerce_value(GOLIVE_COSTREAM_AUTHOR_KEY, GOLIVE_COSTREAM_AUTHOR)


def test_the_filed_line_is_a_text_key_in_the_request_namespace_with_the_owners_sentence():
    """Owner, 2026-09-20: no cryptic site — received, and a DM on every status change."""
    assert KEY_TYPES[REQUEST_FILED_KEY] == "text"
    assert namespace_of(REQUEST_FILED_KEY) == "request"
    assert "Request has been received" in REQUEST_FILED
    assert "the site" not in REQUEST_FILED
    assert "{request_id}" in REQUEST_FILED and "{request_id}" in KEY_HELP[REQUEST_FILED_KEY]


def test_the_filed_line_takes_request_id_and_refuses_any_other_placeholder():
    assert coerce_value(REQUEST_FILED_KEY, "  Got it, #{request_id}.  ") == "Got it, #{request_id}."
    assert coerce_value(REQUEST_FILED_KEY, "Got it.") == "Got it."

    with pytest.raises(SettingError) as caught:
        coerce_value(REQUEST_FILED_KEY, "Got it, {who}.")

    assert "{who}" in str(caught.value) and "{request_id}" in str(caught.value)


def test_whether_a_new_raid_train_also_makes_an_event_is_a_key_and_not_a_constant(store):
    """Checklist 33: the default is decided on the Settings page, never in the code."""
    key = settings_store.RAIDTRAIN_EVENT_DEFAULT_KEY
    assert key == "raidtrain_event_default"
    assert KEY_TYPES[key] == "bool"
    assert KEY_HELP[key]
    assert store.get(1, key) is False
    assert coerce_value(key, True) is True
    assert settings_store.namespace_of(key) == "raidtrain"


def test_whether_a_youtube_video_link_is_looked_up_is_a_key_that_ships_off(store):
    """Owner, 2026-09-21: "Let's build it but keep it off for now" — checklist 33."""
    key = settings_store.GOLIVE_AUTOLINK_VIDEO_KEY
    assert key == "golive_autolink_youtube_video"
    assert KEY_TYPES[key] == "bool"
    assert store.get(1, key) is False
    assert settings_store.GOLIVE_AUTOLINK_VIDEO_DEFAULT is False
    assert coerce_value(key, True) is True
    assert settings_store.namespace_of(key) == "golive"


def test_the_video_lookup_key_says_in_words_why_it_is_off():
    said = KEY_HELP[settings_store.GOLIVE_AUTOLINK_VIDEO_KEY]
    assert "Off by default" in said
    assert "reads YouTube's page" in said
    assert "not always the streamer's own" in said


# ⚠️ Owner, 2026-09-21 17:3x: "in the everything else section of golive there are duplicate
# settings it seems, also what each of the settings does isnt clear". The second half is this:
# every key the Go-live page draws must say in plain words what it does. The Settings page,
# `/settings` and the Go-live drawers all read KEY_HELP, so this one guard covers three doors.
GOLIVE_PAGE_NAMESPACES = ("golive", "pings", "youtube")
GOLIVE_PAGE_HELP_MIN_WORDS = 10


def golive_page_keys() -> list[str]:
    return sorted(
        key
        for key in KEY_TYPES
        if settings_store.namespace_of(key) in GOLIVE_PAGE_NAMESPACES
    )


def test_the_golive_page_still_draws_ninety_two_keys():
    """The number the placement fixture in site/mock/golive-join.test.mjs is written against.
    A key added to one of these namespaces has to be added there too, or it lands in the
    Everything else catch-all with nobody noticing."""
    assert len(golive_page_keys()) == 99


def test_every_golive_page_key_says_in_words_what_it_does():
    thin = {
        key: KEY_HELP.get(key, "")
        for key in golive_page_keys()
        if len(KEY_HELP.get(key, "").split()) < GOLIVE_PAGE_HELP_MIN_WORDS
    }
    assert thin == {}


def test_no_golive_page_help_line_is_just_the_key_name_again():
    lazy = [
        key
        for key in golive_page_keys()
        if KEY_HELP[key].strip().lower().rstrip(".") in {key, key.replace("_", " ")}
    ]
    assert lazy == []


def test_every_golive_page_choice_is_named_in_its_own_help():
    """An enum whose help does not name its own options is the row the owner could not read:
    the select shows `end / delete / leave` and nothing says what any of them do."""
    unsaid = {}
    for key in golive_page_keys():
        choices = KEY_CHOICES.get(key)
        if not choices:
            continue
        said = KEY_HELP[key].lower()
        missing = [one for one in choices if mode_word(key, one).lower() not in said]
        if missing:
            unsaid[key] = missing
    assert unsaid == {}


# The owner's date-range ask, 2026-09-22. Standing rule: every word the bot posts or the site
# shows is a key, and every decision is configurable both ways (checklist 33).
SPOTLIGHT_DATE_KEYS = (
    "spotlight_range_template",
    "spotlight_range_kept_template",
    "spotlight_scheduled_word",
    "spotlight_dates_button",
    "spotlight_starts_label",
    "spotlight_ends_label",
    "spotlight_end_before_start",
    "spotlight_bad_date",
)


def test_every_word_the_date_range_shows_is_a_key_both_doors_reach():
    for key in SPOTLIGHT_DATE_KEYS:
        assert KEY_TYPES[key] == "text"
        assert len(KEY_HELP[key].split()) >= GOLIVE_PAGE_HELP_MIN_WORDS
        assert settings_store.namespace_of(key) == "golive"


async def test_the_range_templates_refuse_a_placeholder_nobody_can_fill(store):
    for key in ("spotlight_range_template", "spotlight_range_kept_template"):
        with pytest.raises(SettingError) as trouble:
            await store.set(1, key, "from {start} to {nonsense}")
        assert "nonsense" in str(trouble.value)
        await store.set(1, key, "{start} — {end}")


async def test_a_label_or_a_state_word_may_not_carry_a_placeholder_at_all(store):
    for key in (
        "spotlight_scheduled_word",
        "spotlight_dates_button",
        "spotlight_starts_label",
        "spotlight_ends_label",
    ):
        with pytest.raises(SettingError):
            await store.set(1, key, "{start}")
        await store.set(1, key, "Dates")


async def test_the_bad_date_refusal_may_only_name_what_was_typed(store):
    with pytest.raises(SettingError):
        await store.set(1, "spotlight_bad_date", "{start} is no good")
    await store.set(1, "spotlight_bad_date", "{given} is no good")


# The owner's ping-windows ask, 2026-09-25: a spotlight split from its ping.
SPOTLIGHT_PING_KEYS = (
    "spotlight_ping_mode_default",
    "spotlight_window_open_reminder",
    "spotlight_window_keep_days",
    "spotlight_pings_always_words",
    "spotlight_pings_never_words",
    "spotlight_pings_events_words",
    "spotlight_window_open_words",
    "spotlight_window_next_words",
    "spotlight_window_none_words",
)


def test_every_ping_window_decision_and_word_is_a_golive_key_with_plain_help():
    for key in SPOTLIGHT_PING_KEYS:
        assert len(KEY_HELP[key].split()) >= GOLIVE_PAGE_HELP_MIN_WORDS
        assert settings_store.namespace_of(key) == "golive"
    assert KEY_CHOICES["spotlight_ping_mode_default"] == ("always", "never", "events")
    assert KEY_TYPES["spotlight_window_open_reminder"] == "bool"
    assert KEY_TYPES["spotlight_window_keep_days"] == "int"


async def test_the_ping_defaults_leave_every_live_row_pinging_as_it_did(store):
    assert store.get(1, "spotlight_ping_mode_default") == "always"
    assert store.get(1, "spotlight_window_open_reminder") is True
    assert store.get(1, "spotlight_window_keep_days") == 30
    assert store.get(1, "spotlight_pings_events_words") == "Pings: during events — {window}"


async def test_an_unknown_ping_mode_is_refused_in_words(store):
    with pytest.raises(SettingError) as trouble:
        await store.set(1, "spotlight_ping_mode_default", "sometimes")
    assert "always" in str(trouble.value)
    await store.set(1, "spotlight_ping_mode_default", "events")


async def test_the_ping_state_words_only_take_the_fields_they_can_fill(store):
    with pytest.raises(SettingError):
        await store.set(1, "spotlight_pings_events_words", "Pings: {end}")
    await store.set(1, "spotlight_pings_events_words", "Events only — {window}")
    with pytest.raises(SettingError):
        await store.set(1, "spotlight_window_open_words", "open from {start}")
    await store.set(1, "spotlight_window_open_words", "on until {end}")
    with pytest.raises(SettingError):
        await store.set(1, "spotlight_window_next_words", "next {window}")
    await store.set(1, "spotlight_window_next_words", "{start} to {end}")
    for key in (
        "spotlight_pings_always_words",
        "spotlight_pings_never_words",
        "spotlight_window_none_words",
    ):
        with pytest.raises(SettingError):
            await store.set(1, key, "{window}")
        await store.set(1, key, "Quiet")


async def test_the_window_keep_days_are_clamped(store):
    with pytest.raises(SettingError):
        await store.set(1, "spotlight_window_keep_days", 0)
    with pytest.raises(SettingError):
        await store.set(1, "spotlight_window_keep_days", 366)
    await store.set(1, "spotlight_window_keep_days", 365)


async def test_the_birthday_post_words_only_take_the_fields_they_can_fill(store):
    with pytest.raises(SettingError):
        await store.set(1, "birthday_post_posted", "{n} to {where}")
    await store.set(1, "birthday_post_posted", "{n} to {channel}")
    with pytest.raises(SettingError):
        await store.set(1, "birthday_post_skipped", "{n} in {channel}")
    await store.set(1, "birthday_post_skipped", "{n} left alone")
    with pytest.raises(SettingError):
        await store.set(1, "birthday_post_button", "Post {n}")
    with pytest.raises(SettingError):
        await store.set(1, "birthday_post_off", "   ")
    assert store.get(1, "birthday_post_off").startswith("Birthday wishes are **off**")


def test_the_banter_hint_and_the_notes_header_are_two_chat_text_keys_with_shipped_defaults(store):
    from black_bloc.knowledge import GROUNDING_NOTE, GROUNDING_NOTE_KEY
    from black_bloc.personas import BANTER_STYLE, BANTER_STYLE_KEY

    for key, shipped in ((BANTER_STYLE_KEY, BANTER_STYLE), (GROUNDING_NOTE_KEY, GROUNDING_NOTE)):
        assert settings_store.KEY_TYPES[key] == "text"
        assert settings_store.namespace_of(key) == "chat"
        assert settings_store.PROMPT_WORDS[key][0] == shipped
        assert store.default(key) == shipped
        with pytest.raises(settings_store.SettingError):
            settings_store.TEXT_CHECKS[key]("x" * 601)
    assert list(settings_store.KEY_TYPES).count(BANTER_STYLE_KEY) == 1
    assert len(settings_store.KEY_TYPES) == 1714


async def test_marathon_feed_notice_when_is_a_marathon_enum_defaulting_to_published(store):
    key = settings_store.MARATHON_FEED_NOTICE_WHEN_KEY
    assert key == "marathon_feed_notice_when"
    assert settings_store.KEY_TYPES[key] == "enum"
    assert settings_store.KEY_CHOICES[key] == ("published", "added")
    assert settings_store.namespace_of(key) == "marathon"
    assert store.get(1, key) == "published"
    await store.set(1, key, "added")
    assert store.get(1, key) == "added"
    with pytest.raises(settings_store.SettingError):
        await store.set(1, key, "never")


# --- blocks-live keys ----------------------------------------------------------------------------


def test_link_buttons_are_stored_as_one_checked_list():
    stored = settings_store.coerce_value(
        "posts_block_links_rows", '[{"label": " Site ", "url": "https://example.org/a?b=1"}]'
    )

    assert json.loads(stored) == [{"label": "Site", "url": "https://example.org/a?b=1"}]
    assert settings_store.coerce_value("posts_block_links_rows", "  ") == ""


@pytest.mark.parametrize(
    ("given", "said"),
    [
        ("not json", "is not one"),
        ('{"label": "x"}', "it is not a list"),
        ('[{"label": "x", "url": "http://example.org"}]', "must start with `https://`"),
        ('[{"label": "x", "url": "https://nohost"}]', "must start with `https://`"),
        ('[{"label": "x", "url": "https://a.b/has space"}]', "must start with `https://`"),
        ('[{"label": "", "url": "https://a.b"}]', "has no label"),
        ('[{"label": "' + "x" * 81 + '", "url": "https://a.b"}]', "81 characters"),
        ('[{"label": "x", "url": "https://a.b", "emoji": "y"}]', "exactly a `label`"),
        ("[" + ",".join(['{"label": "x", "url": "https://a.b"}'] * 11) + "]", "at most 10"),
    ],
)
def test_a_bad_link_button_is_refused_in_words_and_never_stripped(given, said):
    with pytest.raises(settings_store.SettingError) as refused:
        settings_store.coerce_value("posts_block_links_rows", given)

    assert said in str(refused.value)


def test_the_live_block_lines_accept_only_their_own_placeholders():
    assert settings_store.coerce_value("golive_block_line", "{name} · {title}")
    assert settings_store.coerce_value("events_upcoming_line", "{title} {when} {relative}")
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value("golive_block_line", "{name} {game}")
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value("golive_block_max", 26)


def test_the_live_words_sit_with_the_posts_and_the_upcoming_words_with_events():
    assert settings_store.namespace_of("golive_block_title") == "posts"
    assert settings_store.namespace_of("events_upcoming_title") == "events"
    assert settings_store.namespace_of("posts_block_links_rows") == "posts"


PANEL_MINUTES_KEYS = [
    pytest.param("request_panel_minutes", None, id="request"),
    pytest.param("poll_panel_minutes", None, id="poll"),
    pytest.param("mod_panel_minutes", None, id="mod"),
    pytest.param("memory_panel_minutes", None, id="memory"),
    pytest.param("youtube_panel_minutes", None, id="youtube"),
    pytest.param("voice_panel_minutes", None, id="voice"),
    pytest.param("pings_panel_minutes", None, id="pings"),
    pytest.param("honeypot_panel_minutes", None, id="honeypot"),
    pytest.param("settings_panel_minutes", None, id="settings"),
    pytest.param("automod_panel_minutes", None, id="automod"),
    pytest.param("chat_panel_minutes", "/chat panel", id="chat"),
    pytest.param("raidtrain_panel_minutes", "/raidtrain panel", id="raidtrain"),
    pytest.param("rolemenu_panel_minutes", "/rolemenu panel", id="rolemenu"),
    pytest.param("birthday_panel_minutes", None, id="birthday"),
    pytest.param("event_panel_minutes", None, id="event"),
    pytest.param("golive_panel_minutes", "/golive panel", id="golive"),
    pytest.param("modmail_panel_minutes", None, id="modmail"),
    pytest.param("applications_panel_minutes", "/apply panel", id="applications"),
]


@pytest.mark.parametrize(("key", "command"), PANEL_MINUTES_KEYS)
async def test_a_panel_stays_up_ten_minutes_by_default_so_discords_window_is_still_open(
    store, key, command
):
    """Ten, not fifteen: the gone-quiet footer needs Discord's 15-minute interaction window."""
    from black_bloc.settings_panel import reachable_on_the_panel

    assert store.get(7, key) == 10
    assert "15" in KEY_HELP[key]
    assert command is None or command in KEY_HELP[key]
    assert KEY_TYPES[key] == "int"
    assert reachable_on_the_panel(key)
    await store.set(7, key, 25)
    assert store.get(7, key) == 25
    with pytest.raises(SettingError):
        coerce_value(key, -1)
    with pytest.raises(SettingError):
        coerce_value(key, "15")
    assert parse_value(key, "45") == 45


def test_the_chat_panel_key_is_picked_up_by_the_prefix_scan_with_no_second_edit():
    from black_bloc.cogs.content.chat import CHAT_KEYS

    assert "chat_panel_minutes" in CHAT_KEYS


def test_the_event_panel_keys_are_filed_under_events():
    assert namespace_of("event_panel_minutes") == "events"
    assert namespace_of("event_panel_own_list") == "events"


BOOL_DECISION_KEYS = [
    pytest.param("settings_core_keys_admin_only", True, ("Manage Server",), id="F-S3-admin-only"),
    pytest.param("automod_arm_needs_confirm", True, (), id="F-A1-arm-confirm"),
    pytest.param("request_post_buttons", True, ("forum post",), id="post-move-buttons"),
    pytest.param("request_forum_adopts_posts", True, ("by hand",), id="forum-adopts-posts"),
    pytest.param("youtube_unlink_dms_them", True, (), id="unlink-dms"),
    pytest.param("poll_creator_may_end", True, ("staff can",), id="I-2-creator-may-end"),
    pytest.param(
        "poll_drafts", True, ("Save for later", "kept, not deleted"), id="poll-drafts"
    ),
    pytest.param("logs_important_only", False, ("Show everything",), id="logs-everything"),
    pytest.param(
        "request_panel_own_list", False, ("staff always see them",), id="request-own-list"
    ),
    pytest.param("event_panel_own_list", False, ("staff always",), id="event-own-list"),
    pytest.param(
        "birthday_panel_next_for_members", True, ("staff always see them",), id="F-B1-next"
    ),
    pytest.param("birthday_panel_lookup", True, ("staff always can",), id="F-B1-lookup"),
    pytest.param("hide_commands_when_off", True, ("test does not",), id="hide-when-off"),
    pytest.param(
        "applications_roster_shows_left", True, ("marked as gone",), id="roster-shows-left"
    ),
    pytest.param("applications_panel_own_list", True, ("staff-only",), id="apply-own-list"),
]


@pytest.mark.parametrize(("key", "default", "help_says"), BOOL_DECISION_KEYS)
async def test_a_decided_switch_is_a_bool_key_both_doors_reach_until_a_lead_says_otherwise(
    store, key, default, help_says
):
    """Checklist 33: each is an owner decision shipped as today's behaviour, never a constant."""
    from black_bloc.settings_panel import reachable_on_the_panel

    assert store.get(7, key) is default
    assert KEY_TYPES[key] == "bool"
    assert KEY_HELP.get(key)
    assert all(phrase in KEY_HELP[key] for phrase in help_says)
    assert reachable_on_the_panel(key)
    await store.set(7, key, not default)
    assert store.get(7, key) is (not default)
    assert coerce_value(key, default) is default
    with pytest.raises(SettingError):
        coerce_value(key, "true")
    assert parse_value(key, "true") is True
    assert parse_value(key, "off") is False


@pytest.mark.parametrize("key", ["pings_mode", "raidtrain_mode"])
def test_a_feature_mode_is_read_as_a_feature_switch_on_the_health_page(key):
    assert key in mode_keys()



def test_the_hotfix_shows_are_a_list_of_names_each_once_and_never_empty():
    key = settings_store.MARATHON_HOTFIX_SHOWS_KEY
    assert settings_store.KEY_TYPES[key] == "text"
    assert settings_store.MARATHON_DEFAULTS[key] == "GDQueer"
    assert settings_store.coerce_value(key, " GDQueer, gdqueer ,Fast  Travel") == (
        "GDQueer, Fast Travel"
    )
    for bad in (" , ", ",".join(f"s{n}" for n in range(21)), "x" * 61):
        with pytest.raises(settings_store.SettingError, match="names no Hotfix show"):
            settings_store.coerce_value(key, bad)


def test_the_hotfix_tracker_is_a_bool_on_by_default_and_its_notice_lines_are_words():
    key = settings_store.MARATHON_HOTFIX_TRACK_PEOPLE_KEY
    assert (settings_store.KEY_TYPES[key], settings_store.MARATHON_DEFAULTS[key]) == ("bool", True)
    hosts = settings_store.MARATHON_HOTFIX_HOSTS_TEMPLATE_KEY
    runs = settings_store.MARATHON_HOTFIX_RUNS_TEMPLATE_KEY
    for key, said in (
        (hosts, "Tracked because **{people}** hosts it."),
        (runs, "Tracked because **{people}** runs in it."),
    ):
        assert settings_store.MARATHON_DEFAULTS[key] == said
        assert settings_store.coerce_value(key, "{people} on {show}") == "{people} on {show}"
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, "{member}")


def test_the_setup_buffer_is_a_marathon_int_from_0_to_30_and_7_by_default(store):
    key = settings_store.MARATHON_SETUP_MINUTES_KEY
    assert key == "marathon_setup_minutes"
    assert settings_store.KEY_TYPES[key] == "int"
    assert settings_store.namespace_of(key) == "marathon"
    assert settings_store.MARATHON_DEFAULTS[key] == store.default(key) == 7
    assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (0, 30)
    assert settings_store.MARATHON_SETUP_MAX == 30
    assert [settings_store.coerce_value(key, one) for one in (0, 7, 30)] == [0, 7, 30]
    assert settings_store.parse_value(key, " 12 ") == 12
    for bad in (-1, 31, True, "7"):
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, bad)
    assert "0 stacks the estimates" in settings_store.KEY_HELP[key]


def test_what_a_moved_runs_reminder_does_is_a_marathon_enum_defaulting_to_edit(store):
    key = settings_store.MARATHON_REMINDER_ON_MOVE_KEY
    assert key == "marathon_reminder_on_move"
    assert settings_store.KEY_TYPES[key] == "enum"
    assert settings_store.namespace_of(key) == "marathon"
    assert settings_store.KEY_CHOICES[key] == ("edit", "repost")
    assert settings_store.MARATHON_DEFAULTS[key] == store.default(key) == "edit"
    assert settings_store.coerce_value(key, "repost") == "repost"
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value(key, "delete")
    assert "pings nobody" in settings_store.KEY_HELP[key]


def test_the_reminder_edit_limit_is_a_marathon_int_from_1_to_50_and_10_by_default(store):
    key = settings_store.MARATHON_REMINDER_EDIT_LIMIT_KEY
    assert key == "marathon_reminder_edit_limit"
    assert settings_store.KEY_TYPES[key] == "int"
    assert settings_store.namespace_of(key) == "marathon"
    assert settings_store.MARATHON_DEFAULTS[key] == store.default(key) == 10
    assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (1, 50)
    for bad in (0, 51, True, "10"):
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, bad)


def test_move_damping_is_two_marathon_ints_60_minutes_and_4_reads_by_default(store):
    minutes = settings_store.MARATHON_MOVE_DAMPING_MINUTES_KEY
    reads = settings_store.MARATHON_MOVE_DAMPING_READS_KEY
    assert (minutes, reads) == ("marathon_move_damping_minutes", "marathon_move_damping_reads")
    for key, default, least, most in ((minutes, 60, 0, 1440), (reads, 4, 2, 10)):
        assert settings_store.KEY_TYPES[key] == "int"
        assert settings_store.namespace_of(key) == "marathon"
        assert settings_store.MARATHON_DEFAULTS[key] == store.default(key) == default
        assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (least, most)
        assert settings_store.KEY_HELP[key]
        for bad in (least - 1, most + 1, True, "2"):
            with pytest.raises(settings_store.SettingError):
                settings_store.coerce_value(key, bad)
    assert settings_store.coerce_value(minutes, 0) == 0


def test_the_untracked_alert_is_36_hours_a_blank_role_and_one_template(store):
    hours = settings_store.MARATHON_UNTRACKED_ALERT_HOURS_KEY
    role = settings_store.MARATHON_UNTRACKED_ALERT_ROLE_KEY
    words = settings_store.MARATHON_UNTRACKED_ALERT_TEMPLATE_KEY
    assert (hours, role, words) == (
        "marathon_untracked_alert_hours",
        "marathon_untracked_alert_role_id",
        "marathon_untracked_alert_template",
    )
    for key, kind, default in ((hours, "int", 36), (role, "role", None), (words, "text", None)):
        assert settings_store.KEY_TYPES[key] == kind
        assert settings_store.namespace_of(key) == "marathon"
        assert settings_store.KEY_HELP[key]
        if default is not None or kind == "role":
            assert store.default(key) == default
    assert (settings_store.KEY_MIN[hours], settings_store.KEY_MAX[hours]) == (0, 336)
    assert settings_store.coerce_value(hours, 0) == 0
    for bad in (-1, 337, True, "2"):
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(hours, bad)
    assert store.default(words).startswith("{role} **{name}** starts {when}")
    assert set(settings_store.MARATHON_WORDS[words][1]) == {
        "role", "name", "when", "relative", "hours", "baf", "runners", "hosts", "who"
    }  # fmt: skip
    assert store.default(words).endswith("and is not tracked. {who}.")
    for key, said in (
        (settings_store.MARATHON_UNTRACKED_ALERT_RUNNER_KEY, "{who} running"),
        (settings_store.MARATHON_UNTRACKED_ALERT_HOST_KEY, "{who} hosting"),
    ):
        assert settings_store.KEY_TYPES[key] == "text" and settings_store.KEY_HELP[key]
        assert store.default(key) == said
        assert settings_store.MARATHON_WORDS[key][1] == ("who",)


def test_the_stale_archive_is_two_marathon_ints_3_reads_and_24_hours_and_one_word(store):
    reads = settings_store.MARATHON_STALE_ARCHIVE_READS_KEY
    hours = settings_store.MARATHON_STALE_ARCHIVE_HOURS_KEY
    word = settings_store.MARATHON_ARCHIVED_STALE_WORD_KEY
    assert (reads, hours) == ("marathon_stale_archive_reads", "marathon_stale_archive_hours")
    for key, default, least, most in ((reads, 3, 0, 20), (hours, 24, 0, 720)):
        assert settings_store.KEY_TYPES[key] == "int"
        assert settings_store.namespace_of(key) == "marathon"
        assert settings_store.MARATHON_DEFAULTS[key] == store.default(key) == default
        assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (least, most)
        assert settings_store.KEY_HELP[key]
        assert settings_store.coerce_value(key, 0) == 0
        for bad in (least - 1, most + 1, True, "2"):
            with pytest.raises(settings_store.SettingError):
                settings_store.coerce_value(key, bad)
    assert word == "marathon_archived_stale_word"
    assert settings_store.KEY_TYPES[word] == "text"
    assert settings_store.namespace_of(word) == "marathon"
    assert store.default(word) == "could not be read"
    assert settings_store.MARATHON_WORDS[word][1] == ()


def test_the_dropped_reminder_is_a_marathon_template_that_takes_the_reminder_fields_and_state(
    store,
):
    key = settings_store.MARATHON_REMINDER_DROPPED_TEMPLATE_KEY
    assert key == "marathon_reminder_dropped_template"
    assert settings_store.KEY_TYPES[key] == "text"
    assert settings_store.namespace_of(key) == "marathon"
    assert store.default(key) == (
        "{member} {part} **{game}** ({category}) on **{marathon}** — {state}."
    )
    assert settings_store.MARATHON_WORDS[key][1] == (
        *settings_store.MARATHON_REMINDER_FIELDS,
        "state",
    )
    assert settings_store.coerce_value(key, "{game} is {state} {in}") == "{game} is {state} {in}"
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value(key, "{runner}")


def test_the_category_signal_is_a_bool_and_the_retro_category_a_name_never_blank():
    assert settings_store.KEY_TYPES[settings_store.MARATHON_CATEGORY_CONFIRMS_KEY] == "bool"
    assert settings_store.MARATHON_DEFAULTS[settings_store.MARATHON_CATEGORY_CONFIRMS_KEY] is True
    key = settings_store.MARATHON_RETRO_CATEGORY_KEY
    assert settings_store.KEY_TYPES[key] == "text"
    assert settings_store.MARATHON_DEFAULTS[key] == "Retro"
    assert settings_store.coerce_value(key, "  Retro   Games ") == "Retro Games"
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value(key, "  ")
    with pytest.raises(settings_store.SettingError, match="not a Twitch category name"):
        settings_store.coerce_value(key, "x" * 61)


def test_the_hotfix_viewer_link_is_one_public_https_page_or_blank_for_off():
    key = settings_store.MARATHON_HOTFIX_VIEWER_URL_KEY
    page = "https://ogndrahcir.github.io/ScheduleViewer/"
    assert (settings_store.KEY_TYPES[key], settings_store.MARATHON_DEFAULTS[key]) == ("text", page)
    assert settings_store.namespace_of(key) == "marathon"
    assert settings_store.coerce_value(key, f"  {page} ") == page
    assert settings_store.coerce_value(key, "   ") == ""
    for bad in (
        "http://ogndrahcir.github.io/ScheduleViewer/",
        "https://10.0.0.7/",
        "https://[fdaa::3]/",
        "https://localhost/",
        "https://db.internal/",
        "https://a.example:8443/",
        "https://user@a.example/",
        "https://a.example/ x",
        "https://a.example/" + "x" * 300,
        "ScheduleViewer",
    ):
        with pytest.raises(settings_store.SettingError, match="not a page Black Bloc can read"):
            settings_store.coerce_value(key, bad)


def test_the_event_schedule_default_is_on_and_its_answers_are_words():
    key = settings_store.MARATHON_HOTFIX_OVERLAY_DEFAULT_KEY
    assert (settings_store.KEY_TYPES[key], settings_store.MARATHON_DEFAULTS[key]) == ("bool", True)
    for key in (
        settings_store.MARATHON_OVERLAY_ON_SAID_KEY,
        settings_store.MARATHON_OVERLAY_OFF_SAID_KEY,
    ):
        assert "{marathon}" in settings_store.MARATHON_DEFAULTS[key]
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, "{member}")


def test_the_tracker_refresh_is_a_marathon_int_from_10_to_300_and_30_by_default(store):
    key = settings_store.MARATHON_TRACKER_REFRESH_KEY
    assert key == "marathon_tracker_refresh_seconds"
    assert settings_store.KEY_TYPES[key] == "int"
    assert settings_store.namespace_of(key) == "marathon"
    assert settings_store.MARATHON_DEFAULTS[key] == store.default(key) == 30
    assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (10, 300)
    for bad in (9, 301, True, "30"):
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, bad)


def test_the_thread_controls_tracker_link_is_a_label_that_fits_a_button():
    key = settings_store.MARATHON_CONTROLS_TRACKER_KEY
    assert key == "marathon_controls_tracker"
    assert settings_store.KEY_TYPES[key] == "text"
    assert settings_store.MARATHON_DEFAULTS[key] == "Marathon tracker ↗"
    assert len(settings_store.MARATHON_DEFAULTS[key]) <= 80


async def test_the_structure_role_follows_the_config_until_a_lead_stores_one(tmp_path):
    db = Database(tmp_path / "role.sqlite3")
    await db.connect()
    try:
        plain = SettingsStore(db, load_settings(_env_file=None, test_mode=False))
        await plain.load()
        assert plain.get(7, "structure_backup_role_id") is None

        seeded = SettingsStore(
            db, load_settings(_env_file=None, test_mode=False, structure_backup_role_id=555)
        )
        await seeded.load()
        assert seeded.get(7, "structure_backup_role_id") == 555
        await seeded.set(7, "structure_backup_role_id", 777, by=1)
        assert seeded.get(7, "structure_backup_role_id") == 777
    finally:
        await db.close()


def test_the_baf_event_decisions_are_five_marathon_keys_with_the_owners_defaults(store):
    wanted = {
        "marathon_baf_event_names": ("text", "Black in a Flash"),
        "marathon_baf_event_min_runs": ("int", 2),
        "marathon_baf_event_ask_percent": ("int", 75),
        "marathon_baf_event_ping_minutes": ("int", 120),
        "marathon_baf_event_ask_role_id": ("role", None),
    }
    for key, (kind, default) in wanted.items():
        assert settings_store.KEY_TYPES[key] == kind
        assert settings_store.namespace_of(key) == "marathon"
        assert settings_store.MARATHON_DEFAULTS[key] == store.default(key) == default
        assert list(settings_store.KEY_TYPES).count(key) == 1
    bounds = {key: (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) for key in wanted
              if settings_store.KEY_TYPES[key] == "int"}  # fmt: skip
    assert bounds == {
        "marathon_baf_event_min_runs": (1, 50),
        "marathon_baf_event_ask_percent": (1, 100),
        "marathon_baf_event_ping_minutes": (1, 1440),
    }
    for key, bad in (
        ("marathon_baf_event_min_runs", 0),
        ("marathon_baf_event_ask_percent", 101),
        ("marathon_baf_event_ping_minutes", 0),
    ):
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, bad)


def test_the_baf_event_names_are_a_trimmed_list_and_a_blank_one_is_refused_in_words():
    check = settings_store.TEXT_CHECKS["marathon_baf_event_names"]
    assert check(" Black in a Flash ,  black  in a flash, Soul Train") == (
        "Black in a Flash, Soul Train"
    )
    for bad in ("", " , ", "x" * 61, ", ".join(f"Show {index}" for index in range(21))):
        with pytest.raises(settings_store.SettingError) as refused:
            check(bad)
        assert "is not a list of show names" in str(refused.value)


def test_every_word_the_baf_event_posts_is_a_marathon_text_key_with_its_fields(store):
    words = [
        key
        for key in settings_store.MARATHON_WORDS
        if key.startswith(("marathon_baf_event_", "marathon_controls_baf_"))
    ]
    assert len(words) == 44
    for key in words:
        assert settings_store.KEY_TYPES[key] == "text"
        assert settings_store.namespace_of(key) == "marathon"
        assert store.default(key) == settings_store.MARATHON_WORDS[key][0]
    ask = settings_store.TEXT_CHECKS["marathon_baf_event_question"]
    assert ask("{marathon}: {baf}/{runs}?") == "{marathon}: {baf}/{runs}?"
    for stale in ("Is {show} ours?", "Is {day} of {marathon} ours?"):
        with pytest.raises(settings_store.SettingError):
            ask(stale)
    assert not {"marathon_baf_event_day_set_said", "marathon_baf_event_day_same_said"} & set(
        settings_store.KEY_TYPES
    )
    line = settings_store.TEXT_CHECKS["marathon_baf_event_answer_line"]
    assert line("{marathon}: {answer} ({reason})") == "{marathon}: {answer} ({reason})"
    with pytest.raises(settings_store.SettingError):
        line("{day}: {answer} — {reason}.")
    assert settings_store.MARATHON_WORDS["marathon_baf_event_day_line"][1] == ("day", "ping")


RETIRED_CONTROLS = (
    "marathon_controls_help",
    "marathon_controls_runs_on",
    "marathon_controls_runs_off",
    "marathon_controls_spotlight_on",
    "marathon_controls_spotlight_off",
    "marathon_controls_spotlight_kept",
    "marathon_controls_spotlight_none",
    "marathon_controls_spotlight_waiting",
    "marathon_controls_highlight_on",
    "marathon_controls_highlight_off",
    "marathon_controls_overlay_on",
    "marathon_controls_overlay_off",
    "marathon_controls_baf_follow",
    "marathon_controls_baf_follow_answer",
    "marathon_controls_baf_clear",
    "marathon_controls_baf_yes",
    "marathon_controls_baf_no",
)


async def test_the_retired_thread_controls_keys_are_gone_and_a_stored_value_is_ignored(store):
    assert not set(RETIRED_CONTROLS) & set(settings_store.KEY_TYPES)
    for key in RETIRED_CONTROLS:
        await store.db.conn.execute(
            "INSERT INTO settings(guild_id, key, value, updated_at) VALUES (?, ?, ?, ?)",
            (1, key, '"old"', "2026-10-08T00:00:00+00:00"),
        )
    await store.db.conn.commit()
    await store.load()
    assert not any(key in RETIRED_CONTROLS for _guild, key in store._cache)


def test_every_thread_controls_button_label_fits_a_button():
    from black_bloc.cogs.content import marathon_thread_controls as controls

    keys = [*controls.LABEL_KEYS.values(), *controls.BAF_LABEL_KEYS.values()]
    assert len(keys) == 21
    for key in keys:
        assert len(settings_store.MARATHON_WORDS[key][0]) <= 80, key


async def test_the_marathon_channel_ping_line_says_when_during_events_pings(store):
    key = settings_store.MARATHON_CHANNEL_PING_HELP_KEY
    assert store.default(key) == "During events pings while one of its marathons runs."
    await store.set(1, key, "Only while it runs.")
    assert store.get(1, key) == "Only while it runs."


# The BaF point system (docs/info/points-design.md §D): every decision of the owner's eleven is a
# key both doors reach, all under core, and the tier table refuses what the engine cannot read.


async def test_the_point_systems_decisions_are_keys_with_the_owners_defaults(store):
    from black_bloc.settings_store import POINTS_KEYS

    assert store.get(7, "points_mode") == "shadow"
    assert store.get(7, "points_channel_id") == 1076003845232148580
    assert store.get(7, "points_ping_role_id") is None
    assert store.get(7, "points_verifier_role_id") is None
    assert store.get(7, "points_xp_tiers") == "1:00=5, 10:00=25, 15:00=50, 30:00=100"
    assert (store.get(7, "points_xp_min"), store.get(7, "points_xp_max")) == (5, 100)
    assert (store.get(7, "points_per_run"), store.get(7, "points_top_n")) == (10, 10)
    assert store.get(7, "points_board_order") == "points"
    assert store.get(7, "points_bounty_clock") == "approved"
    assert {settings_store.namespace_of(key) for key in POINTS_KEYS} == {"core"}
    assert all(KEY_HELP.get(key) for key in POINTS_KEYS)
    assert settings_store.KEY_MAX["points_top_n"] == 25


async def test_the_xp_tiers_are_stored_in_one_spelling_and_junk_is_refused(store):
    await store.set(7, "points_xp_tiers", "30m=200,  1m=10")
    assert store.get(7, "points_xp_tiers") == "1:00=10, 30:00=200"

    with pytest.raises(settings_store.SettingError) as refused:
        await store.set(7, "points_xp_tiers", "lots of xp")
    assert "is not a tier list Black Bloc can read" in str(refused.value)
    assert store.get(7, "points_xp_tiers") == "1:00=10, 30:00=200"


async def test_a_point_system_word_takes_only_its_own_placeholders(store):
    await store.set(7, "points_announce_up", "{name} climbs to #{place}!")
    with pytest.raises(settings_store.SettingError):
        await store.set(7, "points_announce_up", "{name} climbs to {rank}")


def test_the_runs_keys_sit_under_marathons_with_the_sources_the_marathon_feature_reads():
    from black_bloc.marathon_sources import SOURCES

    assert settings_store.RUNS_KEYS == (
        "runs_sources",
        "runs_parts",
        "runs_lookup_title",
        "runs_lookup_line",
        "runs_lookup_none",
        "runs_lookup_seen",
        "runs_lookup_tags",
        "runs_lookup_more",
        "runs_lookup_count",
        "runs_lookup_no_date",
        "runs_genre_qualifiers",
        "runs_genre_families",
        "runs_same_run_minutes",
        "runs_genre_max",
        "runs_genre_upper",
        "runs_developer_aliases",
        "runs_page_size",
        "runs_demo_refused",
    )
    assert {settings_store.namespace_of(key) for key in settings_store.RUNS_KEYS} == {"marathon"}
    assert set(settings_store.RUNS_SOURCE_CHOICES) == set(SOURCES)
    assert settings_store.coerce_value("runs_sources", ["gdq_hotfix", "gdq"]) == [
        "gdq",
        "gdq_hotfix",
    ]
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value("runs_lookup_line", "{date} {nope}")


async def test_the_runs_keys_ship_their_decided_defaults(store):
    assert store.get(7, "runs_sources") == ["gdq", "gdq_hotfix"]
    assert store.get(7, "runs_parts") == ["runner"]
    assert store.get(7, "runs_lookup_title") == "{game}"
    assert store.get(7, "runs_lookup_seen") == "seen {n} time(s), last {date} at {event}"
    assert store.get(7, "runs_lookup_tags") == "{tags}"
    assert store.get(7, "runs_lookup_more") == "… and {more} more"
    assert store.get(7, "runs_lookup_count") == "{runs} run(s) · {games} game(s)"
    assert store.get(7, "runs_lookup_no_date") == "no date"
    assert store.get(7, "runs_genre_qualifiers") == (
        "action, 2d, 3d, kart, third-person, first-person"
    )
    assert store.get(7, "runs_genre_families").splitlines()[0] == (
        "racing: racer, racers, race, kart racer, kart racing"
    )


async def test_runs_genre_max_is_a_marathon_int_from_1_to_5_defaulting_to_2(store):
    key = settings_store.RUNS_GENRE_MAX
    assert key == "runs_genre_max"
    assert settings_store.KEY_TYPES[key] == "int"
    assert settings_store.namespace_of(key) == "marathon"
    assert store.get(7, key) == 2
    await store.set(7, key, 5, by=1)
    assert store.get(7, key) == 5
    for wrong in (0, 6):
        with pytest.raises(settings_store.SettingError):
            await store.set(7, key, wrong, by=1)
    assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (1, 5)


async def test_runs_genre_upper_ships_the_capitals_words_and_may_be_blank(store):
    key = settings_store.RUNS_GENRE_UPPER
    assert key == "runs_genre_upper"
    assert settings_store.KEY_TYPES[key] == "text"
    assert store.get(7, key) == "2d, 3d, fps, tps, rpg, jrpg, mmo, rts"
    await store.set(7, key, "", by=1)
    assert store.get(7, key) == ""


async def test_runs_developer_aliases_ship_fromsoftware_and_refuse_a_line_with_no_name(store):
    key = settings_store.RUNS_DEVELOPER_ALIASES
    assert key == "runs_developer_aliases"
    assert settings_store.KEY_TYPES[key] == "text"
    assert store.get(7, key) == (
        "FromSoftware: fromsoft, from software\nNintendo: nintendo ead, nintendo epd"
    )
    with pytest.raises(settings_store.SettingError, match="Line 2 of the developer aliases"):
        await store.set(7, key, "Capcom: crapcom\nno colon here", by=1)
    await store.set(7, key, "", by=1)
    assert store.get(7, key) == ""


async def test_the_genre_families_default_names_soulslike(store):
    assert store.get(7, "runs_genre_families").splitlines()[-1] == (
        "soulslike: souls, soulsborne, dark souls, souls-like, souls like"
    )


async def test_runs_same_run_minutes_is_a_marathon_int_from_0_to_1440_defaulting_to_90(store):
    key = settings_store.RUNS_SAME_RUN_MINUTES
    assert key == "runs_same_run_minutes"
    assert settings_store.KEY_TYPES[key] == "int"
    assert settings_store.namespace_of(key) == "marathon"
    assert store.get(7, key) == 90
    await store.set(7, key, 0, by=1)
    assert store.get(7, key) == 0
    for wrong in (-1, 1441):
        with pytest.raises(settings_store.SettingError):
            await store.set(7, key, wrong, by=1)


async def test_runs_page_size_is_a_marathon_int_from_25_to_500_defaulting_to_100(store):
    key = settings_store.RUNS_PAGE_SIZE
    assert key == "runs_page_size"
    assert settings_store.KEY_TYPES[key] == "int"
    assert settings_store.namespace_of(key) == "marathon"
    assert store.get(7, key) == 100
    await store.set(7, key, 25, by=1)
    assert store.get(7, key) == 25
    for wrong in (24, 501):
        with pytest.raises(settings_store.SettingError):
            await store.set(7, key, wrong, by=1)
    assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (25, 500)


async def test_runs_demo_refused_ships_its_sentence_and_takes_no_placeholders(store):
    key = settings_store.RUNS_DEMO_REFUSED
    assert key == "runs_demo_refused"
    assert settings_store.KEY_TYPES[key] == "text"
    assert settings_store.namespace_of(key) == "marathon"
    assert store.get(7, key) == (
        "This is test data, so nothing is saved. Open the real sheet to change a run."
    )
    with pytest.raises(settings_store.SettingError):
        await store.set(7, key, "Nope {game}", by=1)
    await store.set(7, key, "Test rows only. Go back.", by=1)
    assert store.get(7, key) == "Test rows only. Go back."


def test_the_genre_families_refuse_a_line_they_cannot_read_by_its_number():
    with pytest.raises(settings_store.SettingError, match=r"Line 3 .*`racer kart`"):
        settings_store.coerce_value("runs_genre_families", "a: b\n\nracer kart\nc:")
    assert settings_store.coerce_value("runs_genre_families", " a: b \n\n c:\n") == "a: b\nc:"
    assert settings_store.coerce_value("runs_genre_qualifiers", "") == ""
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value("runs_lookup_more", "{nope}")


async def test_answers_to_the_weekly_question_get_a_music_note_by_default(store):
    assert store.get(7, settings_store.QUESTION_ANSWER_REACTION) == "\U0001f3b5"
    assert store.get(7, settings_store.QUESTION_ANSWER_REACT) is True
    for key in (settings_store.QUESTION_ANSWER_REACTION, settings_store.QUESTION_ANSWER_REACT):
        assert key in settings_store.CORE_KEYS and settings_store.KEY_HELP.get(key)
    assert settings_store.KEY_TYPES[settings_store.QUESTION_ANSWER_REACT] == "bool"
    assert not settings_store.QUESTION_ANSWER_REACT.endswith("_mode")


async def test_the_answer_reaction_takes_one_emoji_a_server_emoji_or_blank(store):
    key = settings_store.QUESTION_ANSWER_REACTION
    custom = ("<:bloc:123456789012345678>", "<a:spin:123456789012345678>")
    for given in ("\U0001f525", "1\ufe0f\u20e3", *custom):
        assert settings_store.coerce_value(key, given) == given
    await store.set(7, key, "  ")
    assert store.get(7, key) == ""
    for wrong in ("music", "\U0001f3b5 \U0001f525", "<:bloc:12>"):
        with pytest.raises(settings_store.SettingError, match="not an emoji"):
            settings_store.coerce_value(key, wrong)


async def test_ninja_marks_are_on_with_the_dark_skinned_ninja_and_one_post_by_default(store):
    assert store.get(7, settings_store.NINJA_MODE) == "on"
    assert store.get(7, settings_store.NINJA_EMOJI) == "🥷🏿"
    assert store.get(7, settings_store.NINJA_DEFAULT_POSTS) == 1
    assert store.get(7, settings_store.NINJA_DEFAULT_MINUTES) == 0
    assert settings_store.KEY_CHOICES[settings_store.NINJA_MODE] == ("off", "on")
    for key in settings_store.NINJA_KEYS:
        assert key in settings_store.CORE_KEYS and settings_store.KEY_HELP.get(key), key
        assert settings_store.namespace_of(key) == "core", key
    assert settings_store.NINJA_MODE in mode_keys()


async def test_the_ninja_emote_takes_one_emoji_or_a_server_emoji_and_never_blank(store):
    key = settings_store.NINJA_EMOJI
    for given in ("🔥", "<:bloc:123456789012345678>", "<a:spin:123456789012345678>"):
        assert settings_store.coerce_value(key, given) == given
    for wrong in ("ninja", "🥷 🔥", "<:bloc:12>", "  "):
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, wrong)
    assert settings_store.checked_emoji is settings_store.TEXT_CHECKS[
        settings_store.QUESTION_ANSWER_REACTION
    ]


async def test_every_ninja_word_takes_only_its_own_placeholders(store):
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value("ninja_left_posts", "{minutes} left")
    assert settings_store.coerce_value("ninja_left_posts", "{posts} to go") == "{posts} to go"
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value("ninja_ended_said", "")
    for key in ("ninja_default_posts", "ninja_default_minutes"):
        with pytest.raises(settings_store.SettingError):
            settings_store.coerce_value(key, -1)


async def test_every_temporary_role_decision_is_a_rolemenu_key_both_doors_reach(store):
    """Request #17: the buffer, the notice floor, both notices and every sentence are keys."""
    numbers = {
        settings_store.ROLEMENU_END_BUFFER_KEY: (1, 0, 365),
        settings_store.ROLEMENU_END_MOVED_MINUTES_KEY: (60, 0, 10080),
    }
    for key, (default, floor, ceiling) in numbers.items():
        assert settings_store.KEY_TYPES[key] == "int" and store.get(7, key) == default
        assert (settings_store.KEY_MIN[key], settings_store.KEY_MAX[key]) == (floor, ceiling)
    switches = settings_store.ROLEMENU_END_SWITCHES
    for key in switches:
        assert settings_store.KEY_TYPES[key] == "bool" and store.get(7, key) is True
    for key, (default, _, _) in settings_store.ROLEMENU_END_WORDS.items():
        assert settings_store.KEY_TYPES[key] == "text" and store.get(7, key) == default
    every = [*numbers, *settings_store.ROLEMENU_END_SWITCHES, *settings_store.ROLEMENU_END_WORDS]
    for key in every:
        assert settings_store.namespace_of(key) == "rolemenu", key
        assert settings_store.KEY_HELP.get(key), key


async def test_a_temporary_role_sentence_takes_only_its_own_placeholders(store):
    key = settings_store.ROLEMENU_ENDED_DM_KEY
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value(key, "{roles} ended {when}")
    assert settings_store.coerce_value(key, "{roles} are gone") == "{roles} are gone"
    with pytest.raises(settings_store.SettingError):
        settings_store.coerce_value(settings_store.ROLEMENU_END_BUFFER_KEY, -1)


async def test_every_word_of_the_staff_control_is_a_rolemenu_key_with_its_own_placeholders(store):
    """Request #17 1b: Set the end, End it now, the hold and the retired doors are all keys."""
    for key, (default, fields, _) in settings_store.ROLEMENU_STAFF_WORDS.items():
        assert settings_store.KEY_TYPES[key] == "text" and store.get(7, key) == default, key
        assert settings_store.namespace_of(key) == "rolemenu", key
        assert settings_store.KEY_HELP.get(key), key
        for field in fields:
            assert "{" + field + "}" in default, (key, field)
    holds = settings_store.ROLEMENU_END_EARLIER_HOLDS_KEY
    assert settings_store.KEY_TYPES[holds] == "bool" and store.get(7, holds) is True
    with pytest.raises(SettingError):
        coerce_value(settings_store.ROLEMENU_PUSH_BACK_REFUSED_KEY, "{role} ends {when}")


def test_the_member_roles_live_in_one_key_and_the_marathon_one_is_retired():
    assert settings_store.KEY_TYPES["role_audit_member_role_ids"] == "roles"
    assert settings_store.ROLE_AUDIT_SETTINGS["role_audit_member_role_ids"][1] == []
    assert "role_audit_member_role_ids" not in settings_store.SITE_ONLY_KEYS
    assert "marathon_member_role_ids" not in settings_store.KEY_TYPES
    assert not hasattr(settings_store, "MARATHON_MEMBER_ROLE_IDS_KEY")
    default, takes, _help = settings_store.MARATHON_WORDS["marathon_not_baf_member_word"]
    assert default == "not BaF (no {role} role)" and takes == ("role",)


async def test_a_stored_shadow_member_rule_mode_reads_as_on_and_cannot_be_set_again(store):
    key = settings_store.MARATHON_MEMBER_RULE_MODE_KEY
    assert store.get(7, key) == "on"
    await store.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) "
        "VALUES (7, ?, '\"shadow\"', 1, 'x'), (8, ?, '\"off\"', 1, 'x')",
        (key, key),
    )
    await store.db.conn.commit()

    await store.load()

    assert store.get(7, key) == "on" and store.get(8, key) == "off"
    assert store.stored_values(key) == {7: "on", 8: "off"}
    for refused in ("shadow", "test"):
        with pytest.raises(SettingError):
            coerce_value(key, refused)


def test_the_except_key_is_a_blank_roles_list_on_the_website_only():
    key = settings_store.MARATHON_OPTOUT_EXCEPT_ROLE_IDS_KEY
    assert key == "marathon_optout_except_role_ids"
    assert settings_store.KEY_TYPES[key] == "roles" and settings_store.KEY_HELP.get(key)
    assert settings_store.MARATHON_SETTINGS[key][1] == []
    assert key in settings_store.SITE_ONLY_KEYS


async def test_every_word_of_the_raid_train_resize_is_a_text_key_with_its_own_checks(store):
    words = settings_store.RAIDTRAIN_RESIZE_WORDS
    assert set(words) == {
        "raidtrain_resize_button",
        "raidtrain_resize_title",
        "raidtrain_resize_label",
        "raidtrain_resize_done",
        "raidtrain_resize_same",
        "raidtrain_resize_range",
        "raidtrain_resize_not_now",
        "raidtrain_resize_taken",
        "raidtrain_resize_raced",
        "raidtrain_resize_unreadable",
        "raidtrain_resize_not_allowed",
        "raidtrain_resize_event_kept",
        "raidtrain_resize_started",
    }
    assert set(settings_store.RAIDTRAIN_SLOT_WORDS) == {"raidtrain_slot_over"}
    for key, (default, fields, said) in settings_store.RAIDTRAIN_WORDS.items():
        assert KEY_TYPES[key] == "text" and KEY_HELP[key] == said
        assert namespace_of(key) == "raidtrain"
        assert store.get(7, key) == default
        assert settings_store.TEXT_CHECKS[key](default) == default
        with pytest.raises(settings_store.SettingError):
            settings_store.TEXT_CHECKS[key]("{nope}")
        for name in fields:
            assert "{" + name + "}" in default
    with pytest.raises(settings_store.SettingError):
        settings_store.TEXT_CHECKS["raidtrain_resize_title"]("x" * 46)
    with pytest.raises(settings_store.SettingError):
        settings_store.TEXT_CHECKS["raidtrain_resize_label"]("x" * 46)
    with pytest.raises(settings_store.SettingError):
        settings_store.TEXT_CHECKS["raidtrain_resize_button"]("x" * 81)
    assert settings_store.TEXT_CHECKS["raidtrain_resize_done"]("x" * 300) == "x" * 300


async def test_a_running_train_has_its_own_two_refusals_with_the_words_staff_can_change(store):
    started = store.get(7, "raidtrain_resize_started")
    assert started.format(positions="#3", title="T", count=4).startswith("Slot(s) #3 on **T**")
    over = store.get(7, "raidtrain_slot_over").format(position=2, title="T")
    assert over.startswith("Slot **#2** on **T** is already over")
    await store.set(7, "raidtrain_slot_over", "#{position} of {title} is done.")
    assert store.get(7, "raidtrain_slot_over") == "#{position} of {title} is done."
