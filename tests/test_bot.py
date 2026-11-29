from types import SimpleNamespace

import discord
from discord import app_commands

from black_bloc import bot as bot_module
from black_bloc import settings_store
from black_bloc.bot import COGS, BlackBlocBot
from black_bloc.logkinds import FEATURES

TOP_LEVEL_MAX = 100
CHILDREN_MAX = 25


STAFF_COMMANDS = {
    "automod",
    "ban",
    "chat",
    "honeypot",
    "kick",
    "minutes",
    "mod",
    "ninja",
    "posts",
    "questions",
    "runs",
    "purge",
    "reply",
    "roleaudit",
    "rolemenu",
    "settings",
    "sticky",
    "structure",
    "test",
    "timeout",
    "unban",
    "untimeout",
    "warn",
}
MEMBER_COMMANDS = {
    "about",
    "apply",
    "ask",
    "birthday",
    "bracket",
    "event",
    "golive",
    "help",
    "memory",
    "modmail",
    "pb",
    "ping",
    "pings",
    "poll",
    "raidtrain",
    "request",
    "voice",
    "youtube",
}
GATE_IS_TWO_HOPS_AWAY = {"/reply"}


def leaves(command, path):
    if isinstance(command, app_commands.Group):
        for child in command.commands:
            yield from leaves(child, f"{path} {child.name}")
    else:
        yield path, command


async def test_a_command_only_staff_can_run_is_only_shown_to_staff(settings):
    """Measured 2026-09-01: among human roles only Leads and Aunties/Uncles hold
    manage_messages, so it is the permission that hides a command below them."""
    from black_bloc.command_visibility import STAFF_ONLY

    bot = BlackBlocBot(settings)
    for name in COGS:
        await bot.load_extension(name)

    top = bot.tree.get_commands()
    locked = {one.name for one in top if one.default_permissions is not None}
    visible = {one.name for one in top if one.default_permissions is None}

    assert locked == STAFF_COMMANDS
    assert visible == MEMBER_COMMANDS
    assert all(
        one.default_permissions == STAFF_ONLY for one in top if one.default_permissions is not None
    )
    await bot.close()


async def test_nothing_a_member_can_run_is_hidden_behind_the_lock(settings):
    """The lock is UX; the runtime gate is the enforcement, and it is untouched."""
    from black_bloc.settings_store import is_staff_command

    bot = BlackBlocBot(settings)
    for name in COGS:
        await bot.load_extension(name)

    for one in bot.tree.get_commands():
        if one.default_permissions is None:
            continue
        for path, command in leaves(one, f"/{one.name}"):
            if path in GATE_IS_TWO_HOPS_AWAY:
                continue
            assert is_staff_command(command), path
    await bot.close()


async def test_bot_builds_and_cogs_load(settings):
    bot = BlackBlocBot(settings)
    assert bot.intents.members and bot.intents.message_content and bot.intents.presences
    for name in COGS:
        await bot.load_extension(name)
    names = {cmd.name for cmd in bot.tree.get_commands()}
    assert {"ping", "about"} <= names
    await bot.close()


async def test_the_very_first_thing_discord_sees_is_red_and_says_it_is_restarting(settings):
    """IDENTIFY carries it, so there is no moment where a booting bot reads as green."""
    bot = BlackBlocBot(settings)

    said = bot.activity
    assert bot.status is discord.Status.dnd
    assert isinstance(said, discord.CustomActivity)
    assert said.name == settings_store.BOOT_STATUS_TEXT
    await bot.close()


async def test_the_stored_sentence_is_the_one_identify_carries(tmp_path, monkeypatch):
    """The database is shut at construct time, so `setup_hook` re-reads it before it connects."""
    from black_bloc.config import load_settings

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    bot = BlackBlocBot(
        load_settings(_env_file=None, database_path=tmp_path / "boot.sqlite3", dev_guild_id=7)
    )
    await bot.db.connect()
    await bot.store.set(7, settings_store.BOOT_STATUS_TEXT_KEY, "Back in five")

    bot._apply_boot_presence()

    said = bot.activity
    assert bot.status is discord.Status.dnd
    assert said.name == "Back in five"
    await bot.close()


async def test_a_planned_shutdown_goes_red_before_the_connection_closes(settings):
    said = []
    bot = BlackBlocBot(settings)

    async def recorder(**kwargs):
        said.append((kwargs, bot.is_closed()))

    bot.change_presence = recorder
    await bot.close()

    assert len(said) == 1
    assert said[0][0]["status"] is discord.Status.dnd
    assert said[0][0]["activity"].name == settings_store.SHUTDOWN_STATUS_TEXT
    assert said[0][1] is False
    assert bot.is_closed()


async def test_a_shutdown_status_discord_refuses_never_delays_the_close(settings, caplog):
    bot = BlackBlocBot(settings)

    async def refuses(**kwargs):
        raise RuntimeError("the gateway went away")

    bot.change_presence = refuses
    with caplog.at_level("DEBUG", logger="black_bloc.bot"):
        await bot.close()

    assert bot.is_closed()
    assert "the shutdown status was not set" in caplog.text


async def test_an_at_mention_is_never_read_as_a_prefix_command(settings, caplog):
    """`@Black Bloc hi` used to reach the log as CommandNotFound: Command "hi" is not found."""
    bot = BlackBlocBot(settings)
    bot._connection.user = SimpleNamespace(id=1)
    dispatched = []
    bot.dispatch = lambda name, *args, **kwargs: dispatched.append(name)
    message = SimpleNamespace(
        author=SimpleNamespace(id=2, bot=False),
        content="<@1> hi",
        _state=bot._connection,
    )

    caplog.clear()
    with caplog.at_level("WARNING"):
        await bot.process_commands(message)

    assert dispatched == []
    assert caplog.records == []
    await bot.close()


async def test_the_bot_has_no_prefix_commands_to_dispatch(settings):
    bot = BlackBlocBot(settings)
    for name in COGS:
        await bot.load_extension(name)
    assert bot.commands == set()
    assert await bot.get_prefix(SimpleNamespace(content="anything")) == []
    await bot.close()


async def test_every_features_logs_is_a_panel_button_and_no_group_is_left_to_hold_one(settings):
    """The guarantee this once made — every feature group carries a `logs` child — could not
    survive the panels program, which retired every group. It is re-expressed against what
    replaced it: no group is left at all, every feature in `FEATURES` has a panel whose Logs
    button calls `send_logs` with that feature's name, and nothing reaches `send_logs` from a
    slash command any more. The feature set is checked for EQUALITY, so a Logs button deleted
    by the next wave fails here, and so does a `send_logs("typo")` nobody can reach."""
    import ast
    import pathlib

    import black_bloc

    bot = BlackBlocBot(settings)
    for name in COGS:
        await bot.load_extension(name)
    groups = [
        command.name
        for command in bot.tree.get_commands()
        if isinstance(command, app_commands.Group)
    ]
    await bot.close()

    def strings(tree):
        found = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                for target in node.targets:
                    if isinstance(target, ast.Name) and isinstance(node.value.value, str):
                        found[target.id] = node.value.value
        return found

    def holders(tree):
        """Each node's nearest enclosing function, so a call's decorators can be read."""
        found = {}

        def walk(node, holder):
            for child in ast.iter_child_nodes(node):
                mine = child if isinstance(child, FUNCTIONS) else holder
                if holder is not None:
                    found[child] = holder
                walk(child, mine)

        walk(tree, None)
        return found

    FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
    root = pathlib.Path(black_bloc.__file__).resolve().parent
    shared = strings(ast.parse((root / "logkinds.py").read_text(encoding="utf-8")))
    logged = set()
    from_a_command = []
    labels = 0
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        labels += text.count('"Logs"') + text.count("'Logs'")
        tree = ast.parse(text)
        known = {**shared, **strings(tree)}
        holder = holders(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "send_logs"):
                continue
            feature = node.args[1] if len(node.args) > 1 else None
            if isinstance(feature, ast.Constant):
                logged.add(feature.value)
            elif isinstance(feature, ast.Name):
                logged.add(known.get(feature.id, feature.id))
            owner = holder.get(node)
            decorators = getattr(owner, "decorator_list", []) if owner is not None else []
            if any("app_commands" in ast.unparse(one) for one in decorators):
                from_a_command.append(f"{path.name}::{getattr(owner, 'name', '?')}")

    from black_bloc.logkinds import FEATURES_WITHOUT_A_COMMAND

    assert groups == []
    # F-G1: guides are edited on the website only, so the one feature with no Discord door
    # has no panel and therefore no Logs button to find.
    assert logged == set(FEATURES) - set(FEATURES_WITHOUT_A_COMMAND)
    assert not from_a_command, (
        "Logs is a panel button now, not a subcommand — these reach send_logs from a slash "
        f"command callback: {sorted(from_a_command)}"
    )
    wanted = len(FEATURES) - len(FEATURES_WITHOUT_A_COMMAND)
    assert labels >= wanted, f"only {labels} controls are labelled Logs for {wanted} features"


async def test_the_command_tree_stays_inside_discords_limits(settings):
    """Every top-level command is a staff or member one, and ZERO groups."""
    bot = BlackBlocBot(settings)
    for name in COGS:
        await bot.load_extension(name)

    top = bot.tree.get_commands()
    assert len(top) <= TOP_LEVEL_MAX
    assert len(top) == len(STAFF_COMMANDS | MEMBER_COMMANDS)
    assert [one.name for one in top if isinstance(one, app_commands.Group)] == []
    await bot.close()


async def test_every_log_level_names_a_command_that_still_exists(settings):
    """`LOG_LEVEL_COMMANDS` writes the help text a person reads on the Settings page and on
    `/settings` — "`/<command>` ▸ **Logs**". It went stale eight times over the panels program,
    each wave renaming a command under it, and nothing failed. This is what fails now."""
    from black_bloc.logkinds import FEATURES, FEATURES_WITHOUT_A_COMMAND
    from black_bloc.settings_store import LOG_LEVEL_COMMANDS, log_level_help

    bot = BlackBlocBot(settings)
    for name in COGS:
        await bot.load_extension(name)
    names = {one.name for one in bot.tree.get_commands()}
    await bot.close()

    assert set(LOG_LEVEL_COMMANDS) == set(FEATURES) - set(FEATURES_WITHOUT_A_COMMAND)
    gone = sorted(
        f"{feature} -> /{command}"
        for feature, command in LOG_LEVEL_COMMANDS.items()
        if command not in names
    )
    assert not gone, f"these log levels name a command that no longer exists: {gone}"
    for feature in FEATURES:
        said = log_level_help(feature)
        if feature in FEATURES_WITHOUT_A_COMMAND:
            assert "▸ **Logs**" not in said, feature
            continue
        assert f"`/{LOG_LEVEL_COMMANDS[feature]}` ▸ **Logs**" in said, feature
        assert "logs`" not in said, feature


async def test_a_features_logs_is_staff_only_wherever_the_panel_button_reaches_it(settings):
    """`send_logs` is the whole body every Logs button calls, and it gates itself."""
    from black_bloc.actionlog import send_logs
    from black_bloc.settings_store import called_names, require_staff

    assert require_staff.__name__ in called_names(send_logs)


async def test_on_ready_runs_the_self_test_and_no_longer_touches_role_menu_panels(monkeypatch):
    """The deploy proves itself; since request #17 retired self-pick, nothing on boot takes a
    posted role menu panel down or puts one up."""
    seen = []

    async def fake_selftest(bot):
        seen.append(("selftest", bot))

    monkeypatch.setattr(bot_module, "selftest_on_boot", fake_selftest)
    stand_in = SimpleNamespace(user=SimpleNamespace(id=1), guilds=[])

    await BlackBlocBot.on_ready(stand_in)

    assert seen == [("selftest", stand_in)]
    assert not hasattr(bot_module, "panels_on_boot")


async def test_dispatch_marks_an_orphaned_click_before_any_handler_is_scheduled(settings):
    """`docs/info/panels-orphaned-click-design.md`: the mark rides the synchronous dispatch."""
    from black_bloc import orphaned

    bot = BlackBlocBot(settings)
    await bot._async_setup_hook()
    click = SimpleNamespace(
        type=discord.InteractionType.component,
        data={"custom_id": "gone", "component_type": 2},
        message=SimpleNamespace(id=1),
        extras={},
    )

    bot.dispatch("interaction", click)

    assert click.extras == {orphaned.ORPHANED: True}


async def test_the_posts_switch_migration_runs_before_the_cogs_and_the_store_rereads(
    tmp_path, monkeypatch
):
    """A rehearsing sticky is paused before any Desk can read it as live (checklist 37)."""
    import json

    from black_bloc.config import load_settings

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    bot = BlackBlocBot(load_settings(_env_file=None, database_path=tmp_path / "boot.sqlite3"))
    await bot.db.connect()
    await bot.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) VALUES (?, ?, ?, ?, ?)",
        (7, "posts_mode", json.dumps("shadow"), None, "2026-10-10T00:00:00+00:00"),
    )
    await bot.db.conn.commit()
    await bot.store.load()

    await bot._migrate_posts_switch()

    assert bot.store.get(7, "posts_mode") == "on"
    order = bot_module.BlackBlocBot.setup_hook.__code__.co_names
    assert order.index("_migrate_posts_switch") < order.index("_load_cogs")
    await bot.close()


async def test_a_failed_posts_switch_migration_never_stops_the_boot(settings, monkeypatch, caplog):
    async def broken(_bot):
        raise RuntimeError("disk")

    monkeypatch.setattr(bot_module, "migrate_posts_switch", broken)
    bot = BlackBlocBot(settings)

    await bot._migrate_posts_switch()

    assert "posts switch: the boot migration failed" in caplog.text
    await bot.close()


async def test_the_test_channel_migration_runs_before_the_guard_learns_the_key(
    tmp_path, monkeypatch
):
    import json

    from black_bloc.config import load_settings

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    bot = BlackBlocBot(load_settings(_env_file=None, database_path=tmp_path / "boot.sqlite3"))
    await bot.db.connect()
    await bot.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) VALUES (?, ?, ?, ?, ?)",
        (7, "posts_shadow_channel_id", json.dumps(55), None, "2026-10-10T00:00:00+00:00"),
    )
    await bot.db.conn.commit()
    await bot.store.load()

    await bot._migrate_test_channel()

    assert bot.store.get(7, "shadow_channel_id") == 55
    order = bot_module.BlackBlocBot.setup_hook.__code__.co_names
    assert order.index("_migrate_test_channel") < order.index("install_rehearsal_home")
    await bot.close()


async def test_a_failed_test_channel_migration_never_stops_the_boot(settings, monkeypatch, caplog):
    async def broken(_bot):
        raise RuntimeError("disk")

    monkeypatch.setattr(bot_module, "migrate_test_channel", broken)
    bot = BlackBlocBot(settings)

    await bot._migrate_test_channel()

    assert "one test channel: the boot migration failed" in caplog.text
    await bot.close()


async def test_the_shadow_one_meaning_migration_runs_after_the_test_channel_and_before_cogs(
    tmp_path, monkeypatch
):
    import json

    from black_bloc.config import load_settings

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    bot = BlackBlocBot(load_settings(_env_file=None, database_path=tmp_path / "boot.sqlite3"))
    await bot.db.connect()
    await bot.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) VALUES (?, ?, ?, ?, ?)",
        (7, "youtube_live_mode", json.dumps("on"), None, "2026-10-10T00:00:00+00:00"),
    )
    await bot.db.conn.commit()
    await bot.store.load()

    await bot._migrate_shadow_one_meaning()

    assert bot.store.get(7, "golive_youtube") is True
    order = bot_module.BlackBlocBot.setup_hook.__code__.co_names
    assert order.index("_migrate_test_channel") < order.index("_migrate_shadow_one_meaning")
    assert order.index("_migrate_shadow_one_meaning") < order.index("_load_cogs")
    await bot.close()


async def test_a_failed_shadow_one_meaning_migration_never_stops_the_boot(
    settings, monkeypatch, caplog
):
    async def broken(_bot):
        raise RuntimeError("disk")

    monkeypatch.setattr(bot_module, "migrate_shadow_one_meaning", broken)
    bot = BlackBlocBot(settings)

    await bot._migrate_shadow_one_meaning()

    assert "shadow one meaning: the boot migration failed" in caplog.text
    await bot.close()


async def test_the_one_optout_migration_runs_after_shadow_one_meaning_and_before_cogs(
    tmp_path, monkeypatch
):
    from black_bloc import optouts
    from black_bloc.config import load_settings

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    bot = BlackBlocBot(
        load_settings(_env_file=None, database_path=tmp_path / "boot.sqlite3", dev_guild_id=7)
    )
    await bot.db.connect()
    await bot.db.conn.execute(
        "INSERT INTO golive_optout(user_id, at) VALUES (21, '2026-10-10T00:00:00+00:00')"
    )
    await bot.db.conn.commit()

    await bot._migrate_one_optout()

    assert await optouts.is_out(bot.db, 7, 21, optouts.ANNOUNCE) is True
    assert optouts.silenced(bot.db, 7) == frozenset({21})
    order = bot_module.BlackBlocBot.setup_hook.__code__.co_names
    assert order.index("_migrate_shadow_one_meaning") < order.index("_migrate_one_optout")
    assert order.index("_migrate_one_optout") < order.index("_load_cogs")
    await bot.close()


async def test_a_failed_one_optout_migration_never_stops_the_boot(settings, monkeypatch, caplog):
    async def broken(_bot):
        raise RuntimeError("disk")

    monkeypatch.setattr(bot_module, "migrate_one_optout", broken)
    bot = BlackBlocBot(settings)

    await bot._migrate_one_optout()

    assert "one opt-out: the boot migration failed" in caplog.text
    await bot.close()


async def test_the_runs_genre_format_migration_runs_after_one_optout_and_before_cogs(
    tmp_path, monkeypatch
):
    from black_bloc.config import load_settings

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    bot = BlackBlocBot(
        load_settings(_env_file=None, database_path=tmp_path / "boot.sqlite3", dev_guild_id=7)
    )
    await bot.db.connect()
    await bot.store.load()
    await bot.db.conn.execute(
        "INSERT INTO baf_series(guild_id, game_key, series, genre, by, at) "
        "VALUES (7, 'sekiro', '', 'Action-adventure', NULL, 'x')"
    )
    await bot.db.conn.commit()

    await bot._migrate_runs_genre_format()

    cur = await bot.db.conn.execute("SELECT genre FROM baf_series")
    assert (await cur.fetchone())["genre"] == "Action adventure"
    order = bot_module.BlackBlocBot.setup_hook.__code__.co_names
    assert order.index("_migrate_one_optout") < order.index("_migrate_runs_genre_format")
    assert order.index("_migrate_runs_genre_format") < order.index("_load_cogs")
    await bot.close()


async def test_a_failed_runs_genre_format_migration_never_stops_the_boot(
    settings, monkeypatch, caplog
):
    async def broken(_bot):
        raise RuntimeError("disk")

    monkeypatch.setattr(bot_module, "migrate_runs_genre_format", broken)
    bot = BlackBlocBot(settings)

    await bot._migrate_runs_genre_format()

    assert "runs genre format: the boot migration failed" in caplog.text
    await bot.close()


async def test_the_role_audit_seed_runs_after_the_migrations_and_before_cogs(tmp_path, monkeypatch):
    from black_bloc.config import load_settings

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    bot = BlackBlocBot(
        load_settings(_env_file=None, database_path=tmp_path / "boot.sqlite3", dev_guild_id=7)
    )
    await bot.db.connect()
    await bot.store.load()
    await bot.store.set(7, "marathon_member_role_ids", [11])

    await bot._seed_role_audit()

    assert bot.store.get(7, "role_audit_member_role_ids") == [11]
    order = bot_module.BlackBlocBot.setup_hook.__code__.co_names
    assert order.index("_migrate_runs_genre_format") < order.index("_seed_role_audit")
    assert order.index("_seed_role_audit") < order.index("_load_cogs")
    await bot.close()


async def test_a_failed_role_audit_seed_never_stops_the_boot(settings, monkeypatch, caplog):
    async def broken(_bot):
        raise RuntimeError("disk")

    monkeypatch.setattr(bot_module, "seed_role_audit", broken)
    bot = BlackBlocBot(settings)

    await bot._seed_role_audit()

    assert "role audit seed: the boot seed failed" in caplog.text
    await bot.close()
