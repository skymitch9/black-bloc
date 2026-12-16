import sqlite3

import aiosqlite
import pytest

from black_bloc.storage.db import ARCHIVE_EXTRAS, ARCHIVED_TABLES, SCHEMA_VERSION, Database


async def test_connect_bootstraps_schema(tmp_path):
    db = Database(tmp_path / "nested" / "t.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        row = await cur.fetchone()
        assert row is not None and row["value"] == str(SCHEMA_VERSION)
        assert SCHEMA_VERSION == 116
        cur = await db.conn.execute("PRAGMA table_info(spotlight_channels)")
        assert {
            "spotlight",
            "youtube_channel_id",
            "youtube_handle",
        } <= {r["name"] for r in await cur.fetchall()}
        cur = await db.conn.execute("PRAGMA table_info(raid_trains)")
        assert "event_id" in {r["name"] for r in await cur.fetchall()}
        cur = await db.conn.execute("PRAGMA table_info(requests)")
        assert {
            "built",
            "how_to_test",
            "ready_by",
            "sent_back_reason",
            "check_asked_by",
            "check_asked_at",
            "thread_id",
            "source",
        } <= {r["name"] for r in await cur.fetchall()}
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {r["name"] for r in await cur.fetchall()}
        assert {"settings", "action_log", "role_menus", "role_menu_options"} <= tables
        assert {"role_requests", "role_grants"} <= tables
        assert {"application_forms", "application_questions", "applications"} <= tables
        assert {"golive_links", "golive_optout", "golive_sessions"} <= tables
        cur = await db.conn.execute("PRAGMA table_info(golive_sessions)")
        assert {
            "also_source",
            "also_url",
            "also_platform",
            "also_started_at",
        } <= {r["name"] for r in await cur.fetchall()}
        assert "golive_fan_roles" in tables
        cur = await db.conn.execute("PRAGMA table_info(golive_fan_roles)")
        columns = {r["name"] for r in await cur.fetchall()}
        assert {
            "guild_id",
            "user_id",
            "role_id",
            "created_at",
            "created_by",
            "unworn_since",
            "spotlight_id",
        } == columns
        assert "streamers" in tables
        assert {"youtube_links", "youtube_videos"} <= tables
        cur = await db.conn.execute("PRAGMA table_info(youtube_links)")
        assert {
            "user_id",
            "channel_id",
            "handle",
            "title",
            "linked_at",
            "etag",
            "seeded",
        } == {r["name"] for r in await cur.fetchall()}
        cur = await db.conn.execute("PRAGMA table_info(youtube_videos)")
        assert {
            "video_id",
            "user_id",
            "channel_id",
            "title",
            "published_at",
            "seen_at",
            "kind",
            "announced_at",
            "announced_message_id",
            "mode",
        } == {r["name"] for r in await cur.fetchall()}
        assert {"tempvoice_channels", "tempvoice_prefs", "honeypot_hits"} <= tables
        assert {"user_timezones", "events", "mod_cases"} <= tables
        cur = await db.conn.execute("PRAGMA table_info(mod_cases)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"kind", "moderator_id", "duration_s", "mode", "applied"} <= columns
        assert "log_message_id" in columns
        assert {"note", "note_by", "note_at", "voided_at", "voided_by", "void_reason"} <= columns
        assert "birthdays" in tables
        cur = await db.conn.execute("PRAGMA table_info(birthdays)")
        columns = {r["name"] for r in await cur.fetchall()}
        assert {"user_id", "month", "day", "year", "opted_in", "source"} <= columns
        assert {"set_at", "last_announced_on", "role_added"} <= columns
        assert {
            "modmail_tickets",
            "modmail_messages",
            "modmail_blocks",
            "modmail_snippets",
        } <= tables
        assert {"polls", "poll_options", "poll_votes", "poll_results"} <= tables
        assert "poll_drafts" in tables
        assert {"chat_intents", "chat_lines"} <= tables
        assert {"knowledge_sections", "personality_tropes"} <= tables
        assert {"chat_window", "llm_ledger"} <= tables
        assert {"requests", "request_comments"} <= tables
        assert "sessions" in tables
        cur = await db.conn.execute("PRAGMA table_info(sessions)")
        columns = {r["name"] for r in await cur.fetchall()}
        assert {"id", "user_id", "created_at", "expires_at", "revoked_at"} == columns
    finally:
        await db.close()


async def test_a_request_and_its_comments_carry_what_the_requests_page_shows(tmp_path):
    db = Database(tmp_path / "r.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(requests)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"id", "guild_id", "user_id", "what", "why", "due_on", "status"} <= columns
        assert {"priority", "assignee_id", "notes", "created_at", "message_id"} <= columns
        assert {"decided_by", "decided_at", "decline_reason", "done_at"} <= columns
        cur = await db.conn.execute("PRAGMA table_info(request_comments)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"id", "request_id", "author_id", "text", "at"} <= columns
        cur = await db.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='requests'"
        )
        assert "requests_by_status" in {row["name"] for row in await cur.fetchall()}
    finally:
        await db.close()


async def test_a_requests_comments_go_when_the_request_does(tmp_path):
    db = Database(tmp_path / "r.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at) "
            "VALUES (1, 7, 9, 'a bot', 'because', 'pending', '2026-08-27T00:00:00+00:00')"
        )
        await db.conn.execute(
            "INSERT INTO request_comments(request_id, author_id, text, at) "
            "VALUES (1, 9, 'any news?', '2026-08-27T00:00:00+00:00')"
        )
        await db.conn.commit()
        await db.conn.execute("DELETE FROM requests WHERE id = 1")
        await db.conn.commit()
        cur = await db.conn.execute("SELECT COUNT(*) AS found FROM request_comments")

        assert (await cur.fetchone())["found"] == 0
    finally:
        await db.close()


async def test_a_chat_intent_and_its_lines_carry_what_the_chat_page_edits(tmp_path):
    db = Database(tmp_path / "c.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(chat_intents)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"id", "guild_id", "name", "triggers", "kind"} <= columns
        assert {"enabled", "sort", "created_by", "updated_at"} <= columns
        cur = await db.conn.execute("PRAGMA table_info(chat_lines)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"id", "intent_id", "text", "slot", "enabled", "created_by", "updated_at"} <= columns
    finally:
        await db.close()


async def test_one_guild_cannot_hold_two_intents_of_the_same_name(tmp_path):
    db = Database(tmp_path / "c.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO chat_intents(guild_id, name, triggers, kind, updated_at) "
            "VALUES (7, 'greeting', '[]', 'canned', 'now')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO chat_intents(guild_id, name, triggers, kind, updated_at) "
                "VALUES (7, 'greeting', '[]', 'canned', 'now')"
            )
    finally:
        await db.close()


async def test_a_deleted_intent_takes_its_lines_with_it(tmp_path):
    """The lines are a child table, so a delete cannot leave orphans behind."""
    db = Database(tmp_path / "c.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute(
            "INSERT INTO chat_intents(guild_id, name, triggers, kind, updated_at) "
            "VALUES (7, 'cookout', '[]', 'canned', 'now')"
        )
        intent_id = cur.lastrowid
        await db.conn.execute(
            "INSERT INTO chat_lines(intent_id, text, updated_at) VALUES (?, 'hi', 'now')",
            (intent_id,),
        )
        await db.conn.execute("DELETE FROM chat_intents WHERE id = ?", (intent_id,))
        cur = await db.conn.execute("SELECT COUNT(*) AS n FROM chat_lines")
        assert (await cur.fetchone())["n"] == 0
    finally:
        await db.close()


async def test_a_knowledge_section_carries_what_the_search_and_the_page_need(tmp_path):
    db = Database(tmp_path / "k.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(knowledge_sections)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"id", "guild_id", "title", "body", "source", "tag"} <= columns
        assert {"updated_at", "updated_by"} <= columns
        cur = await db.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' "
            "AND tbl_name='knowledge_sections'"
        )
        assert "knowledge_sections_by_source" in {row["name"] for row in await cur.fetchall()}
    finally:
        await db.close()


async def test_a_knowledge_section_is_written_by_staff_or_by_the_server_and_nothing_else(tmp_path):
    db = Database(tmp_path / "k.sqlite3")
    await db.connect()
    try:
        for source in ("staff", "server"):
            await db.conn.execute(
                "INSERT INTO knowledge_sections(guild_id, title, body, source, updated_at) "
                "VALUES (7, 'Rules', 'Be kind.', ?, 'now')",
                (source,),
            )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO knowledge_sections(guild_id, title, body, source, updated_at) "
                "VALUES (7, 'Rules', 'Be kind.', 'somebody_else', 'now')"
            )
    finally:
        await db.close()


async def test_the_trope_pool_is_keyed_by_name_so_a_reseed_cannot_double_it(tmp_path):
    db = Database(tmp_path / "t.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(personality_tropes)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"name", "label", "voice", "neighbours", "enabled", "sort"} <= columns
        assert {"source", "updated_at", "updated_by"} <= columns
        await db.conn.execute(
            "INSERT INTO personality_tropes(name, label, voice, updated_at) "
            "VALUES ('warm', 'warm', 'You are WARM today.', 'now')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO personality_tropes(name, label, voice, updated_at) "
                "VALUES ('warm', 'warm', 'again', 'now')"
            )
    finally:
        await db.close()


async def test_a_window_turn_belongs_to_a_member_or_to_the_bot_and_nothing_else(tmp_path):
    db = Database(tmp_path / "w.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(chat_window)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"id", "guild_id", "channel_id", "user_id", "at"} <= columns
        assert {"speaker", "content", "tier"} <= columns
        for speaker in ("member", "bot"):
            await db.conn.execute(
                "INSERT INTO chat_window(guild_id, channel_id, user_id, at, speaker, content) "
                "VALUES (7, 11, 900, 'now', ?, 'hello')",
                (speaker,),
            )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO chat_window(guild_id, channel_id, user_id, at, speaker, content) "
                "VALUES (7, 11, 900, 'now', 'moderator', 'hello')"
            )
    finally:
        await db.close()


async def test_the_ledger_records_a_call_that_failed_as_well_as_one_that_answered(tmp_path):
    """A failed call still spends a turn, so the fuses can only count what is written here."""
    db = Database(tmp_path / "l.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(llm_ledger)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"id", "at", "guild_id", "user_id", "turn", "provider", "model"} <= columns
        assert {"tier", "outcome", "input_tokens", "output_tokens"} <= columns
        assert {"cache_read_tokens", "cache_write_tokens", "cost_microdollars"} <= columns
        for outcome in ("ok", "error"):
            await db.conn.execute(
                "INSERT INTO llm_ledger(at, guild_id, user_id, turn, provider, model, tier, "
                "outcome) VALUES ('now', 7, 900, 'abc', 'anthropic', 'claude-haiku-4-5', "
                "'important', ?)",
                (outcome,),
            )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO llm_ledger(at, guild_id, user_id, turn, provider, model, tier, "
                "outcome) VALUES ('now', 7, 900, 'abc', 'anthropic', 'claude-haiku-4-5', "
                "'important', 'maybe')"
            )
    finally:
        await db.close()


async def test_a_poll_row_carries_every_column_phase_10_stores(tmp_path):
    db = Database(tmp_path / "p.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(polls)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"guild_id", "creator_id", "question", "kind", "surface", "multi"} <= columns
        assert {"anonymous", "results", "hours", "auto_thread", "ping_role_id"} <= columns
        assert "status" in columns
        assert {"channel_id", "message_id", "thread_id", "closes_at", "reminded_at"} <= columns
        assert {"closed_at", "archived_at", "total_votes"} <= columns
        assert {"recurrence", "recur_at", "recur_tz", "recur_next_at", "schedule_id"} <= columns
        assert {"review_channel_id", "review_message_id", "decided_by", "decided_at"} <= columns
        assert {"deny_reason", "created_at"} <= columns
    finally:
        await db.close()


async def add_poll_option(db, poll_id, position, label="Yes"):
    await db.conn.execute(
        "INSERT INTO poll_options(poll_id, position, label) VALUES (?, ?, ?)",
        (poll_id, position, label),
    )
    await db.conn.commit()


async def test_two_options_cannot_share_one_slot_on_a_poll(tmp_path):
    db = Database(tmp_path / "p.sqlite3")
    await db.connect()
    try:
        await add_poll_option(db, 1, 0)
        await add_poll_option(db, 2, 0)
        with pytest.raises(sqlite3.IntegrityError):
            await add_poll_option(db, 1, 0, label="No")
    finally:
        await db.close()


async def add_poll_vote(db, poll_id, option_id, user_id):
    await db.conn.execute(
        "INSERT INTO poll_votes(poll_id, option_id, user_id, at) VALUES (?, ?, ?, ?)",
        (poll_id, option_id, user_id, "2026-08-27T00:00:00+00:00"),
    )
    await db.conn.commit()


async def test_one_member_votes_once_per_option(tmp_path):
    db = Database(tmp_path / "p.sqlite3")
    await db.connect()
    try:
        await add_poll_vote(db, 1, 1, 900)
        await add_poll_vote(db, 1, 2, 900)
        await add_poll_vote(db, 2, 1, 900)
        with pytest.raises(sqlite3.IntegrityError):
            await add_poll_vote(db, 1, 1, 900)
    finally:
        await db.close()


async def test_a_poll_keeps_one_result_row_forever(tmp_path):
    db = Database(tmp_path / "p.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO poll_results(poll_id, closed_at, total_votes, counts) "
            "VALUES (1, '2026-08-27T00:00:00+00:00', 3, '[]')"
        )
        await db.conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO poll_results(poll_id, closed_at, total_votes, counts) "
                "VALUES (1, '2026-08-28T00:00:00+00:00', 4, '[]')"
            )
    finally:
        await db.close()


async def open_ticket(db, user_id, channel_id):
    await db.conn.execute(
        "INSERT INTO modmail_tickets(guild_id, user_id, mode, channel_id, status, opened_at) "
        "VALUES (1, ?, 'channel', ?, 'open', '2026-08-26T00:00:00+00:00')",
        (user_id, channel_id),
    )
    await db.conn.commit()


async def test_only_one_modmail_ticket_per_member_may_be_open(tmp_path):
    db = Database(tmp_path / "t.sqlite3")
    await db.connect()
    try:
        await open_ticket(db, 900, 10)
        with pytest.raises(sqlite3.IntegrityError):
            await open_ticket(db, 900, 11)
        await db.conn.execute("UPDATE modmail_tickets SET status = 'closed'")
        await db.conn.commit()
        await open_ticket(db, 900, 12)
    finally:
        await db.close()


SCHEMA_29_TICKETS = """CREATE TABLE modmail_tickets (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id       INTEGER NOT NULL,
    user_id        INTEGER NOT NULL,
    mode           TEXT    NOT NULL,
    channel_id     INTEGER NOT NULL,
    thread_id      INTEGER,
    status         TEXT    NOT NULL DEFAULT 'open',
    opened_at      TEXT    NOT NULL,
    closed_at      TEXT,
    closed_by      INTEGER,
    close_reason   TEXT,
    log_message_id INTEGER
)"""


async def test_the_sticky_card_and_practice_columns_arrive_on_a_schema_29_database(tmp_path):
    """29 → 30: both columns are added by ALTER, and a row written before them still reads."""
    path = tmp_path / "old.sqlite3"
    old = await aiosqlite.connect(path)
    old.row_factory = aiosqlite.Row
    await old.execute(SCHEMA_29_TICKETS)
    await old.execute(
        "INSERT INTO modmail_tickets(guild_id, user_id, mode, channel_id, status, opened_at) "
        "VALUES (1, 900, 'channel', 10, 'open', '2026-08-26T00:00:00+00:00')"
    )
    await old.commit()
    await old.close()

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(modmail_tickets)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {"card_message_id", "practice", "source", "opened_by"} <= columns
        cur = await db.conn.execute("SELECT * FROM modmail_tickets WHERE id = 1")
        row = await cur.fetchone()
        assert row["card_message_id"] is None
        assert row["practice"] == 0
        # 37 -> 38: a ticket older than the doors came in the only way there was.
        assert row["source"] == "dm" and row["opened_by"] is None
        cur = await db.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await db.close()


async def test_the_streamer_list_arrives_on_a_database_that_never_had_it(tmp_path):
    """38 → 39: one CREATE-IF-NOT-EXISTS table and its index, so an old database gains the
    streamer list on connect with nobody on it and nothing else touched."""
    path = tmp_path / "old39.sqlite3"
    old = await aiosqlite.connect(path)
    await old.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    await old.execute("INSERT INTO schema_meta(key, value) VALUES ('schema_version', '38')")
    await old.execute(
        "CREATE TABLE golive_fan_roles (guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, "
        "role_id INTEGER NOT NULL, created_at TEXT NOT NULL, created_by INTEGER, "
        "PRIMARY KEY (guild_id, user_id))"
    )
    await old.execute(
        "INSERT INTO golive_fan_roles VALUES (1, 2, 3, '2026-09-01T00:00:00+00:00', NULL)"
    )
    await old.commit()
    await old.close()

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(streamers)")
        assert {row["name"] for row in await cur.fetchall()} == {
            "guild_id",
            "user_id",
            "first_live_at",
            "last_live_at",
            "live_count",
            "platform",
            "login",
            "listed",
            "hidden_by",
            "hidden_at",
        }
        cur = await db.conn.execute("SELECT COUNT(*) AS n FROM streamers")
        assert (await cur.fetchone())["n"] == 0
        cur = await db.conn.execute("SELECT COUNT(*) AS n FROM golive_fan_roles")
        assert (await cur.fetchone())["n"] == 1
        cur = await db.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='streamers_by_last_live'"
        )
        assert await cur.fetchone() is not None
        cur = await db.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await db.close()


async def test_the_self_test_tables_arrive_on_a_database_that_never_had_them(tmp_path):
    """30 → 31: two CREATE-IF-NOT-EXISTS tables, so an old database gains them on connect."""
    path = tmp_path / "old31.sqlite3"
    old = await aiosqlite.connect(path)
    await old.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    await old.execute("INSERT INTO schema_meta(key, value) VALUES ('schema_version', '30')")
    await old.commit()
    await old.close()

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(selftest_runs)")
        assert {row["name"] for row in await cur.fetchall()} == {
            "id",
            "guild_id",
            "started_at",
            "finished_at",
            "ok",
            "failed",
            "posted",
            "purged_at",
            "via",
            "actor_id",
            "keep_minutes",
        }
        cur = await db.conn.execute("PRAGMA table_info(selftest_messages)")
        assert {row["name"] for row in await cur.fetchall()} == {
            "id",
            "run_id",
            "guild_id",
            "channel_id",
            "message_id",
            "posted_at",
        }
        cur = await db.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await db.close()


async def test_the_action_log_index_arrives_on_a_database_that_never_had_it(tmp_path):
    """31 → 32: the self-test's run detail reads one run's check rows out of the action log."""
    path = tmp_path / "old32.sqlite3"
    old = await aiosqlite.connect(path)
    await old.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    await old.execute("INSERT INTO schema_meta(key, value) VALUES ('schema_version', '31')")
    await old.commit()
    await old.close()

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA index_info(action_log_by_kind)")
        assert [row["name"] for row in await cur.fetchall()] == ["guild_id", "kind", "id"]
        cur = await db.conn.execute(
            "EXPLAIN QUERY PLAN SELECT at, kind, details FROM action_log WHERE guild_id = ? "
            "AND kind IN (?, ?) AND json_extract(details, '$.run_id') = ? ORDER BY id",
            (1, "selftest.check", "web.selftest.check", 1),
        )
        assert any("action_log_by_kind" in row["detail"] for row in await cur.fetchall())
    finally:
        await db.close()


async def test_a_fresh_database_carries_the_sticky_card_and_practice_columns(tmp_path):
    db = Database(tmp_path / "fresh.sqlite3")
    await db.connect()
    try:
        await open_ticket(db, 901, 20)
        cur = await db.conn.execute("SELECT * FROM modmail_tickets WHERE user_id = 901")
        row = await cur.fetchone()
        assert row["card_message_id"] is None
        assert row["practice"] == 0
        await db.conn.execute(
            "UPDATE modmail_tickets SET card_message_id = 55, practice = 1 WHERE user_id = 901"
        )
        await db.conn.commit()
        cur = await db.conn.execute("SELECT * FROM modmail_tickets WHERE user_id = 901")
        row = await cur.fetchone()
        assert row["card_message_id"] == 55
        assert row["practice"] == 1
    finally:
        await db.close()


async def open_session(db, user_id, source="presence"):
    await db.conn.execute(
        "INSERT INTO golive_sessions(guild_id, user_id, source, started_at, mode) "
        "VALUES (1, ?, ?, '2026-08-26T00:00:00+00:00', 'on')",
        (user_id, source),
    )
    await db.conn.commit()


async def test_the_live_role_column_and_the_open_session_index_are_added(tmp_path):
    db = Database(tmp_path / "t.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(golive_sessions)")
        names = {row["name"] for row in await cur.fetchall()}
        assert {"live_role_added", "live_role_id"} <= names
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type='index'")
        assert "golive_open_session" in {row["name"] for row in await cur.fetchall()}
    finally:
        await db.close()


async def test_the_migration_step_is_idempotent(tmp_path):
    path = tmp_path / "t.sqlite3"
    for _ in range(3):
        db = Database(path)
        await db.connect()
        await db.close()
    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(golive_sessions)")
        names = [row["name"] for row in await cur.fetchall()]
        assert names.count("live_role_added") == 1
        assert names.count("live_role_id") == 1
        assert names.count("platform") == 1
    finally:
        await db.close()


async def test_a_session_row_gains_a_platform_column_on_an_older_file(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await open_session(db, 5)
    await db.conn.execute("ALTER TABLE golive_sessions DROP COLUMN platform")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(golive_sessions)")
        assert "platform" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT platform FROM golive_sessions WHERE user_id = 5")
        assert (await cur.fetchone())["platform"] is None
    finally:
        await again.close()


async def test_a_schema_20_file_gains_the_fan_role_table_and_keeps_its_rows(tmp_path):
    """Schema 21 is additive: the file that ships without ping roles gets the table on the
    next boot and nothing already in it is rewritten."""
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await open_session(db, 5)
    await db.conn.execute("DROP TABLE golive_fan_roles")
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '20')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert "golive_fan_roles" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        cur = await again.conn.execute("SELECT user_id FROM golive_sessions")
        assert [row["user_id"] for row in await cur.fetchall()] == [5]
        await again.conn.execute(
            "INSERT INTO golive_fan_roles(guild_id, user_id, role_id, created_at, created_by) "
            "VALUES (7, 5, 99, '2026-09-02T00:00:00+00:00', 3)"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO golive_fan_roles(guild_id, user_id, role_id, created_at) "
                "VALUES (7, 5, 100, '2026-09-02T00:00:00+00:00')"
            )
    finally:
        await again.close()


async def test_a_schema_21_file_gains_the_youtube_tables_and_keeps_its_rows(tmp_path):
    """Schema 22 is additive: the file that ships without upload posts gets the two tables on
    the next boot and nothing already in it is rewritten."""
    path = tmp_path / "old21.sqlite3"
    db = Database(path)
    await db.connect()
    await open_session(db, 5)
    await db.conn.execute("DROP TABLE youtube_links")
    await db.conn.execute("DROP TABLE youtube_videos")
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '21')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert {"youtube_links", "youtube_videos"} <= {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        cur = await again.conn.execute("SELECT user_id FROM golive_sessions")
        assert [row["user_id"] for row in await cur.fetchall()] == [5]
        await again.conn.execute(
            "INSERT INTO youtube_links(user_id, channel_id, linked_at) "
            "VALUES (5, 'UCsXVk37bltHxD1rDPwtNM8Q', '2026-09-02T00:00:00+00:00')"
        )
        cur = await again.conn.execute("SELECT seeded FROM youtube_links WHERE user_id = 5")
        assert (await cur.fetchone())["seeded"] == 0
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO youtube_links(user_id, channel_id, linked_at) "
                "VALUES (5, 'UCother', '2026-09-02T00:00:00+00:00')"
            )
    finally:
        await again.close()


async def test_a_video_is_recorded_once_however_often_the_feed_repeats_it(tmp_path):
    """`youtube_videos.video_id` is the primary key, so a re-poll cannot announce twice."""
    db = Database(tmp_path / "v.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO youtube_videos(video_id, user_id, channel_id, published_at, seen_at) "
            "VALUES ('abc', 5, 'UC1', '2026-09-01T00:00:00+00:00', '2026-09-02T00:00:00+00:00')"
        )
        cur = await db.conn.execute("SELECT kind, announced_at, mode FROM youtube_videos")
        row = await cur.fetchone()
        assert (row["kind"], row["announced_at"], row["mode"]) == ("video", None, None)
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO youtube_videos(video_id, user_id, channel_id, published_at, "
                "seen_at) VALUES ('abc', 6, 'UC2', '2026-09-01T00:00:00+00:00', "
                "'2026-09-02T00:00:00+00:00')"
            )
    finally:
        await db.close()


async def test_only_one_session_per_member_may_be_open(tmp_path):
    db = Database(tmp_path / "t.sqlite3")
    await db.connect()
    try:
        await open_session(db, 5)
        with pytest.raises(sqlite3.IntegrityError):
            await open_session(db, 5, "twitch")
    finally:
        await db.close()


async def test_duplicate_open_sessions_are_closed_before_the_index_is_built(tmp_path):
    path = tmp_path / "t.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP INDEX golive_open_session")
    await open_session(db, 5)
    await open_session(db, 5, "twitch")
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT COUNT(*) AS n FROM golive_sessions WHERE ended_at IS NULL"
        )
        assert (await cur.fetchone())["n"] == 1
    finally:
        await again.close()


async def open_role_request(db, user_id, menu_id=3, role_id=10):
    await db.conn.execute(
        "INSERT INTO role_requests(guild_id, menu_id, user_id, role_id, requested_at, status) "
        "VALUES (1, ?, ?, ?, '2026-08-27T00:00:00+00:00', 'pending')",
        (menu_id, user_id, role_id),
    )
    await db.conn.commit()


async def test_only_one_role_request_per_member_and_role_may_be_open(tmp_path):
    db = Database(tmp_path / "t.sqlite3")
    await db.connect()
    try:
        await open_role_request(db, 900)
        with pytest.raises(sqlite3.IntegrityError):
            await open_role_request(db, 900)
        await open_role_request(db, 900, role_id=11)
        await db.conn.execute("UPDATE role_requests SET status = 'denied' WHERE role_id = 10")
        await db.conn.commit()
        await open_role_request(db, 900)
    finally:
        await db.close()


async def test_a_role_menu_gains_the_approval_columns_on_an_older_file(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO role_menus(guild_id, name, title, mode) "
        "VALUES (1, 'runner', 'Runner', 'staff')"
    )
    for column in ("approval", "expires_days", "retry_days"):
        await db.conn.execute(f"ALTER TABLE role_menus DROP COLUMN {column}")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(role_menus)")
        names = [row["name"] for row in await cur.fetchall()]
        assert {"approval", "expires_days", "retry_days"} <= set(names)
        assert names.count("approval") == 1
        cur = await again.conn.execute("SELECT * FROM role_menus WHERE name = 'runner'")
        row = await cur.fetchone()
        assert (row["approval"], row["expires_days"], row["retry_days"]) == (0, None, 7)
    finally:
        await again.close()


ROLE_MENU_END_COLUMNS = (
    "ends_source",
    "ends_marathon_id",
    "buffer_days",
    "ends_at",
    "ends_told_at",
    "ends_set_by",
    "ends_set_at",
    "ended_at",
    "end_passes",
    "end_members",
    "end_failures",
    "ends_held_at",
)


async def test_a_role_menu_from_before_schema_107_gains_an_end_that_is_no_end(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO role_menus(guild_id, name, title, mode) "
        "VALUES (1, 'pronouns', 'P', 'multiple')"
    )
    for column in ROLE_MENU_END_COLUMNS:
        await db.conn.execute(f"ALTER TABLE role_menus DROP COLUMN {column}")
    await db.conn.execute("UPDATE schema_meta SET value = '106' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(role_menus)")
        names = [row["name"] for row in await cur.fetchall()]
        assert all(names.count(column) == 1 for column in ROLE_MENU_END_COLUMNS)
        cur = await again.conn.execute("SELECT * FROM role_menus WHERE name = 'pronouns'")
        row = await cur.fetchone()
        assert (row["ends_source"], row["end_passes"], row["end_members"]) == ("none", 0, 0)
        assert all(
            row[column] is None
            for column in ROLE_MENU_END_COLUMNS
            if column not in ("ends_source", "end_passes", "end_members")
        )
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def shaped_like_live_108(path):
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO role_menus(guild_id, name, title, mode) VALUES (1, 'BtB', 'BtB 2027', 'staff')"
    )
    await db.conn.execute("DROP INDEX role_grants_one_open_per_event")
    await db.conn.execute("DROP INDEX role_grants_by_event")
    await db.conn.execute("ALTER TABLE role_grants DROP COLUMN menu_id")
    await db.conn.execute("DROP TABLE timed_roles")
    await db.conn.execute("UPDATE schema_meta SET value = '108' WHERE key = 'schema_version'")
    await db.conn.commit()
    return db


async def test_the_live_btb_row_comes_through_schema_109_as_an_open_event_with_no_end(tmp_path):
    path = tmp_path / "live.sqlite3"
    db = await shaped_like_live_108(path)
    await db.conn.execute(
        "INSERT INTO role_grants(guild_id, user_id, role_id, source, granted_at) "
        "VALUES (1, 5, 9, 'staff', '2026-11-01T00:00:00+00:00')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT * FROM role_menus")
        rows = list(await cur.fetchall())
        assert [(row["name"], row["title"]) for row in rows] == [("BtB", "BtB 2027")]
        assert rows[0]["ends_source"] == "none"
        assert rows[0]["ends_at"] is None and rows[0]["ended_at"] is None
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM timed_roles")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT menu_id FROM role_grants")
        assert [row["menu_id"] for row in await cur.fetchall()] == [None]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


async def test_schema_109_copies_menu_roles_onto_the_list_once_first_label_kept(tmp_path):
    path = tmp_path / "menus.sqlite3"
    db = await shaped_like_live_108(path)
    await db.conn.execute(
        "INSERT INTO role_menus(guild_id, name, title, mode) VALUES (1, 'crew', 'Crew', 'staff')"
    )
    for menu, role, label, position in (
        ("BtB", 10, "Runner", 0),
        ("BtB", 11, "Host", 1),
        ("crew", 10, "Speedrunner", 0),
        ("crew", 12, "Tech Check", 1),
    ):
        await db.conn.execute(
            "INSERT INTO role_menu_options(menu_id, role_id, label, position) "
            "SELECT id, ?, ?, ? FROM role_menus WHERE name = ?",
            (role, label, position, menu),
        )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT role_id, label, position FROM timed_roles WHERE guild_id = 1 ORDER BY position"
        )
        assert [tuple(row) for row in await cur.fetchall()] == [
            (10, "Runner", 0),
            (11, "Host", 1),
            (12, "Tech Check", 2),
        ]
        await again.conn.execute("DELETE FROM timed_roles WHERE role_id = 11")
        await again.conn.commit()
    finally:
        await again.close()

    third = Database(path)
    await third.connect()
    try:
        cur = await third.conn.execute("SELECT role_id FROM timed_roles ORDER BY role_id")
        assert [row["role_id"] for row in await cur.fetchall()] == [10, 12]
    finally:
        await third.close()


async def test_one_open_grant_per_member_role_and_event(tmp_path):
    db = Database(tmp_path / "fresh.sqlite3")
    await db.connect()
    try:
        insert = (
            "INSERT INTO role_grants(guild_id, user_id, role_id, source, granted_at, menu_id) "
            "VALUES (1, 5, 9, 'staff', '2026-11-01T00:00:00+00:00', ?)"
        )
        await db.conn.execute(insert, (1,))
        await db.conn.execute(insert, (2,))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, (1,))
        await db.conn.execute(
            "UPDATE role_grants SET removed_at = 'x' WHERE menu_id = 1"
        )
        await db.conn.execute(insert, (1,))
        await db.conn.execute(
            "INSERT INTO role_grants(guild_id, user_id, role_id, source, granted_at) "
            "VALUES (1, 5, 9, 'staff', 'y'), (1, 5, 9, 'staff', 'z')"
        )
    finally:
        await db.close()


async def test_a_bracket_set_from_before_schema_113_gains_an_empty_told(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO tournaments(guild_id, name, format, state, created_by, created_at, "
        "updated_at) VALUES (1, 'Knuck Up', 'single', 'running', 5, 'x', 'x')"
    )
    await db.conn.execute(
        "INSERT INTO tournament_sets(tournament_id, key, side, round, position, best_of, state, "
        "score_a, score_b) VALUES (1, 'W1-1', 'winners', 1, 1, 3, 'complete', 2, 1)"
    )
    await db.conn.execute("ALTER TABLE tournament_sets DROP COLUMN told")
    await db.conn.execute("UPDATE schema_meta SET value = '112' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT * FROM tournament_sets WHERE key = 'W1-1'")
        row = await cur.fetchone()
        assert row["told"] is None
        assert (row["state"], row["score_a"], row["score_b"]) == ("complete", 2, 1)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def test_a_role_menu_from_before_schema_108_gains_an_empty_held_end(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO role_menus(guild_id, name, title, mode, ends_source, ends_at) "
        "VALUES (1, 'btb', 'B', 'staff', 'date', '2027-03-01T06:59:00+00:00')"
    )
    await db.conn.execute("ALTER TABLE role_menus DROP COLUMN ends_held_at")
    await db.conn.execute("UPDATE schema_meta SET value = '107' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT * FROM role_menus WHERE name = 'btb'")
        row = await cur.fetchone()
        assert row["ends_held_at"] is None
        assert row["ends_at"] == "2027-03-01T06:59:00+00:00"
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def test_an_open_poll_gains_a_vote_scheme_column_and_keeps_its_old_scheme(tmp_path):
    """KI-9: a poll written before the column stays NULL, which reads as the old hash."""
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE polls DROP COLUMN vote_scheme")
    await db.conn.execute(
        "INSERT INTO polls(id, guild_id, creator_id, question, anonymous, status, created_at) "
        "VALUES (1, 7, 9, 'now?', 1, 'open', '2026-08-27T00:00:00+00:00')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(polls)")
        assert "vote_scheme" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT vote_scheme FROM polls WHERE id = 1")
        assert (await cur.fetchone())["vote_scheme"] is None
    finally:
        await again.close()


async def test_a_self_test_run_gains_its_keep_minutes_column_on_an_older_file(tmp_path):
    """46 → 47: `/test keep:` is on the ROW, so a run outlives the restart that forgets it."""
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE selftest_runs DROP COLUMN keep_minutes")
    await db.conn.execute(
        "INSERT INTO selftest_runs(id, guild_id, started_at, via) "
        "VALUES (1, 7, '2026-09-20T00:00:00+00:00', 'discord')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(selftest_runs)")
        assert "keep_minutes" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT keep_minutes FROM selftest_runs WHERE id = 1")
        assert (await cur.fetchone())["keep_minutes"] is None
    finally:
        await again.close()


async def test_an_events_row_gains_a_card_channel_column_on_an_older_file(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE events DROP COLUMN card_channel_id")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(events)")
        names = {row["name"] for row in await cur.fetchall()}
        assert "card_channel_id" in names
    finally:
        await again.close()


async def test_an_events_row_gains_the_two_where_columns_on_an_older_file(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE events DROP COLUMN where_kind")
    await db.conn.execute("ALTER TABLE events DROP COLUMN where_channel_id")
    await db.conn.execute(
        "INSERT INTO events(id, guild_id, requester_id, title, location, starts_at, status, "
        "created_at) VALUES (1, 7, 9, 'Block Party', 'the park', '2026-09-14T19:30:00+00:00', "
        "'pending', '2026-09-10T00:00:00+00:00')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(events)")
        names = {row["name"] for row in await cur.fetchall()}
        assert {"where_kind", "where_channel_id"} <= names
        cur = await again.conn.execute("SELECT * FROM events WHERE id = 1")
        row = await cur.fetchone()
        assert row["where_kind"] is None and row["where_channel_id"] is None
        assert row["location"] == "the park"
    finally:
        await again.close()

    third = Database(path)
    await third.connect()
    try:
        cur = await third.conn.execute("PRAGMA table_info(events)")
        names = [row["name"] for row in await cur.fetchall()]
        assert names.count("where_kind") == 1 and names.count("where_channel_id") == 1
        cur = await third.conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await third.close()


async def test_a_profile_and_an_optout_carry_what_the_memory_reads(tmp_path):
    db = Database(tmp_path / "m.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert {"chat_profiles", "chat_memory_optout"} <= {
            row["name"] for row in await cur.fetchall()
        }
        cur = await db.conn.execute("PRAGMA table_info(chat_profiles)")
        assert {
            "user_id",
            "guild_id",
            "call_me",
            "notes",
            "threads",
            "turns_seen",
            "created_at",
            "updated_at",
        } == {row["name"] for row in await cur.fetchall()}
        await db.conn.execute(
            "INSERT INTO chat_profiles(user_id, guild_id, created_at, updated_at) "
            "VALUES (9, 7, '2026-09-02T00:00:00+00:00', '2026-09-02T00:00:00+00:00')"
        )
        cur = await db.conn.execute("SELECT notes, threads, turns_seen FROM chat_profiles")
        row = await cur.fetchone()
        assert (row["notes"], row["threads"], row["turns_seen"]) == ("[]", "[]", 0)
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO chat_profiles(user_id, guild_id, created_at, updated_at) "
                "VALUES (9, 7, '2026-09-02T00:00:00+00:00', '2026-09-02T00:00:00+00:00')"
            )
    finally:
        await db.close()


async def test_a_schema_22_file_gains_the_memory_tables_and_the_held_from_column(tmp_path):
    """Schema 23 is additive: the file that ships before long-term memory gets the two tables,
    requests gain held_from, and nothing already in it is rewritten."""
    path = tmp_path / "old22.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE chat_profiles")
    await db.conn.execute("DROP TABLE chat_memory_optout")
    await db.conn.execute("ALTER TABLE requests DROP COLUMN held_from")
    await db.conn.execute(
        "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at) "
        "VALUES (1, 7, 9, 'a bot', 'because', 'in_progress', '2026-08-27T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '22')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert {"chat_profiles", "chat_memory_optout"} <= {
            row["name"] for row in await cur.fetchall()
        }
        cur = await again.conn.execute("PRAGMA table_info(requests)")
        assert "held_from" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT status, held_from FROM requests WHERE id = 1")
        row = await cur.fetchone()
        assert (row["status"], row["held_from"]) == ("in_progress", None)
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_25_file_gains_the_four_review_columns_and_keeps_its_rows(tmp_path):
    """Schema 26 is additive and backfills nothing: a done row from before the review state
    keeps its status, and the four new columns read as nothing rather than crashing."""
    path = tmp_path / "old25.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("built", "how_to_test", "ready_by", "sent_back_reason"):
        await db.conn.execute(f"ALTER TABLE requests DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at, done_at) "
        "VALUES (1, 7, 9, 'raid trains', 'because', 'done', '2026-09-01T00:00:00+00:00', "
        "'2026-09-02T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '25')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(requests)")
        assert {"built", "how_to_test", "ready_by", "sent_back_reason"} <= {
            row["name"] for row in await cur.fetchall()
        }
        cur = await again.conn.execute(
            "SELECT status, built, how_to_test, ready_by, sent_back_reason, done_at "
            "FROM requests WHERE id = 1"
        )
        row = await cur.fetchone()
        assert row["status"] == "done" and row["done_at"] == "2026-09-02T00:00:00+00:00"
        assert (row["built"], row["how_to_test"]) == (None, None)
        assert (row["ready_by"], row["sent_back_reason"]) == (None, None)
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_26_file_gains_the_two_check_asked_columns_and_keeps_its_rows(tmp_path):
    """Schema 27 is additive: a review row from before Ask-them-to-check keeps its status and
    reads both new columns as nothing."""
    path = tmp_path / "old26.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("check_asked_by", "check_asked_at"):
        await db.conn.execute(f"ALTER TABLE requests DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at, ready_by) "
        "VALUES (1, 7, 9, 'a request board', 'because', 'review', "
        "'2026-09-03T00:00:00+00:00', 5)"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '26')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(requests)")
        assert {"check_asked_by", "check_asked_at"} <= {
            row["name"] for row in await cur.fetchall()
        }
        cur = await again.conn.execute(
            "SELECT status, ready_by, check_asked_by, check_asked_at FROM requests WHERE id = 1"
        )
        row = await cur.fetchone()
        assert (row["status"], row["ready_by"]) == ("review", 5)
        assert (row["check_asked_by"], row["check_asked_at"]) == (None, None)
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_28_file_gains_the_six_case_columns_and_keeps_its_rows(tmp_path):
    """Schema 29 is additive: a case written before notes and voiding keeps every value it had
    and reads all six new columns as nothing."""
    path = tmp_path / "old28.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("note", "note_by", "note_at", "voided_at", "voided_by", "void_reason"):
        await db.conn.execute(f"ALTER TABLE mod_cases DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO mod_cases(id, guild_id, user_id, kind, moderator_id, reason, at, mode, "
        "applied, log_message_id) VALUES (1, 7, 900, 'warn', 3, 'spamming', "
        "'2026-09-04T00:00:00+00:00', 'on', 1, 55)"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '28')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(mod_cases)")
        names = [row["name"] for row in await cur.fetchall()]
        assert {"note", "note_by", "note_at", "voided_at", "voided_by", "void_reason"} <= set(names)
        assert names.count("note") == 1 and names.count("voided_at") == 1
        cur = await again.conn.execute("SELECT * FROM mod_cases WHERE id = 1")
        row = await cur.fetchone()
        assert (row["kind"], row["reason"], row["applied"]) == ("warn", "spamming", 1)
        assert (row["user_id"], row["moderator_id"], row["log_message_id"]) == (900, 3, 55)
        assert (row["note"], row["note_by"], row["note_at"]) == (None, None, None)
        assert (row["voided_at"], row["voided_by"], row["void_reason"]) == (None, None, None)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_22_file_gains_the_raid_train_tables_and_keeps_its_rows(tmp_path):
    """Schema 24 is additive: a file that shipped without raid trains gets both tables on the
    next boot, and nothing already in it is rewritten."""
    path = tmp_path / "old22.sqlite3"
    db = Database(path)
    await db.connect()
    await open_session(db, 5)
    await db.conn.execute("DROP TABLE raid_slots")
    await db.conn.execute("DROP TABLE raid_trains")
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '22')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert {"raid_trains", "raid_slots"} <= {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        cur = await again.conn.execute("SELECT user_id FROM golive_sessions")
        assert [row["user_id"] for row in await cur.fetchall()] == [5]
    finally:
        await again.close()


async def test_the_retired_request_statuses_become_open_once_and_nothing_else_moves(tmp_path):
    """pending, approved and planned are gone; a second boot finds nothing left to move."""
    path = tmp_path / "states.sqlite3"
    db = Database(path)
    await db.connect()
    for request_id, status in (
        (1, "pending"),
        (2, "approved"),
        (3, "planned"),
        (4, "in_progress"),
        (5, "done"),
        (6, "declined"),
        (7, "withdrawn"),
    ):
        await db.conn.execute(
            "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at) "
            "VALUES (?, 7, 9, 'a bot', 'because', ?, '2026-08-27T00:00:00+00:00')",
            (request_id, status),
        )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT id, status FROM requests ORDER BY id")
        assert [row["status"] for row in await cur.fetchall()] == [
            "open",
            "open",
            "open",
            "in_progress",
            "done",
            "declined",
            "withdrawn",
        ]
    finally:
        await again.close()

    third = Database(path)
    await third.connect()
    try:
        cur = await third.conn.execute(
            "SELECT COUNT(*) AS found FROM requests WHERE status = ?", ("open",)
        )
        assert (await cur.fetchone())["found"] == 3
    finally:
        await third.close()


async def test_a_new_request_row_defaults_to_open(tmp_path):
    db = Database(tmp_path / "d.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO requests(id, guild_id, user_id, what, why, created_at) "
            "VALUES (1, 7, 9, 'a bot', 'because', '2026-09-02T00:00:00+00:00')"
        )
        cur = await db.conn.execute("SELECT status FROM requests WHERE id = 1")
        assert (await cur.fetchone())["status"] == "open"
    finally:
        await db.close()


async def test_two_slots_cannot_share_one_position_on_a_train(tmp_path):
    db = Database(tmp_path / "trains.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO raid_trains(id, guild_id, organizer_id, title, starts_at, "
            "slot_minutes, slot_count, created_at, updated_at) "
            "VALUES (1, 7, 3, 'Saturday', '2026-09-14T19:00:00+00:00', 60, 2, 'now', 'now')"
        )
        await db.conn.execute(
            "INSERT INTO raid_slots(train_id, position, starts_at, ends_at) "
            "VALUES (1, 1, '2026-09-14T19:00:00+00:00', '2026-09-14T20:00:00+00:00')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO raid_slots(train_id, position, starts_at, ends_at) "
                "VALUES (1, 1, '2026-09-14T19:00:00+00:00', '2026-09-14T20:00:00+00:00')"
            )
        cur = await db.conn.execute("SELECT status FROM raid_trains")
        assert (await cur.fetchone())["status"] == "open"
        cur = await db.conn.execute("SELECT locked FROM raid_slots")
        assert (await cur.fetchone())["locked"] == 0
    finally:
        await db.close()


APPLICATION_FORMS_AT_26 = """
CREATE TABLE application_forms (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id          INTEGER NOT NULL,
    name              TEXT    NOT NULL,
    title             TEXT    NOT NULL,
    description       TEXT,
    role_id           INTEGER NOT NULL,
    review_channel_id INTEGER,
    approver_role_id  INTEGER,
    owner_user_id     INTEGER,
    next_step         TEXT,
    approved_text     TEXT,
    expires_days      INTEGER,
    retry_days        INTEGER,
    open              INTEGER NOT NULL DEFAULT 1,
    panel_channel_id  INTEGER,
    panel_message_id  INTEGER,
    created_by        INTEGER NOT NULL,
    created_at        TEXT    NOT NULL,
    updated_at        TEXT    NOT NULL,
    UNIQUE (guild_id, name)
)
"""


async def _a_schema_26_applications_file(path):
    db = Database(path)
    await db.connect()
    await db.conn.execute("PRAGMA foreign_keys=OFF")
    await db.conn.execute("DROP TABLE application_forms")
    await db.conn.execute(APPLICATION_FORMS_AT_26)
    for form_id, name in ((1, "twitch-team"), (2, "mod-team")):
        await db.conn.execute(
            "INSERT INTO application_forms(id, guild_id, name, title, role_id, created_by, "
            "created_at, updated_at) VALUES (?, 7, ?, ?, 4242, 1, 'then', 'then')",
            (form_id, name, name.title()),
        )
    for form_id, position, label in ((1, 1, "Twitch handle"), (1, 2, "How long"), (2, 1, "Why")):
        await db.conn.execute(
            "INSERT INTO application_questions(form_id, position, label) VALUES (?, ?, ?)",
            (form_id, position, label),
        )
    await db.conn.execute(
        "INSERT INTO applications(id, guild_id, form_id, user_id, answers, status, submitted_at) "
        "VALUES (1, 7, 1, 900, '[]', 'approved', 'then')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '26')"
    )
    await db.conn.commit()
    await db.close()


async def test_a_schema_26_file_lets_a_form_drop_its_role_and_keeps_every_question(tmp_path):
    """Schema 28 rebuilds application_forms BEFORE foreign_keys goes on, because the drop
    would otherwise cascade every application_questions row away with it."""
    path = tmp_path / "old26.sqlite3"
    await _a_schema_26_applications_file(path)

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(application_forms)")
        role = next(row for row in await cur.fetchall() if row["name"] == "role_id")
        assert role["notnull"] == 0
        cur = await again.conn.execute(
            "SELECT id, name, role_id FROM application_forms ORDER BY id"
        )
        assert [tuple(row) for row in await cur.fetchall()] == [
            (1, "twitch-team", 4242),
            (2, "mod-team", 4242),
        ]
        cur = await again.conn.execute(
            "SELECT form_id, position, label FROM application_questions ORDER BY form_id, position"
        )
        assert [tuple(row) for row in await cur.fetchall()] == [
            (1, 1, "Twitch handle"),
            (1, 2, "How long"),
            (2, 1, "Why"),
        ]
        cur = await again.conn.execute("SELECT status FROM applications WHERE id = 1")
        assert (await cur.fetchone())["status"] == "approved"
        cur = await again.conn.execute("PRAGMA foreign_keys")
        assert (await cur.fetchone())[0] == 1
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert "application_forms_loosened" not in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        await again.conn.execute(
            "INSERT INTO application_forms(guild_id, name, title, role_id, created_by, "
            "created_at, updated_at) VALUES (7, 'no-role', 'No role', NULL, 1, 'now', 'now')"
        )
    finally:
        await again.close()


async def test_the_application_forms_rebuild_runs_once_and_is_quiet_the_second_time(
    tmp_path, caplog
):
    path = tmp_path / "twice.sqlite3"
    await _a_schema_26_applications_file(path)

    caplog.clear()
    with caplog.at_level("WARNING"):
        first = Database(path)
        await first.connect()
        await first.close()
    assert any("rebuilding application_forms" in one.message for one in caplog.records)

    caplog.clear()
    with caplog.at_level("WARNING"):
        second = Database(path)
        await second.connect()
        try:
            cur = await second.conn.execute("SELECT COUNT(*) AS n FROM application_questions")
            assert (await cur.fetchone())["n"] == 3
        finally:
            await second.close()
    assert not any("rebuilding application_forms" in one.message for one in caplog.records)


async def test_a_schema_32_file_gains_the_draft_table_and_keeps_its_polls(tmp_path):
    """Schema 33 is additive: a poll written before saved drafts is untouched, and the new
    table arrives empty with one row per person per guild."""
    path = tmp_path / "old32.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE poll_drafts")
    await db.conn.execute(
        "INSERT INTO polls(id, guild_id, creator_id, question, status, created_at) "
        "VALUES (1, 7, 9, 'Pizza or tacos?', 'open', '2026-09-06T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '32')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert "poll_drafts" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM poll_drafts")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT question, status FROM polls WHERE id = 1")
        row = await cur.fetchone()
        assert (row["question"], row["status"]) == ("Pizza or tacos?", "open")
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)

        await again.conn.execute(
            "INSERT INTO poll_drafts(guild_id, user_id, payload, saved_at) "
            "VALUES (7, 9, '{}', 'now')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO poll_drafts(guild_id, user_id, payload, saved_at) "
                "VALUES (7, 9, '{}', 'later')"
            )
    finally:
        await again.close()


GUIDE_TABLES = (
    "guides",
    "guide_steps",
    "guide_faults",
    "guide_facts",
    "guide_media",
    "guide_releases",
)


async def a_schema_34_file(path):
    """What the code at `main` leaves behind: everything but the six guides tables."""
    db = Database(path)
    await db.connect()
    for name in GUIDE_TABLES:
        await db.conn.execute(f"DROP TABLE IF EXISTS {name}")
    await db.conn.execute("DROP INDEX IF EXISTS guides_one_published_command")
    await db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_at) VALUES (1, 'golive_mode', "
        "'\"on\"', '2026-09-16T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '34')"
    )
    await db.conn.commit()
    await db.close()


async def test_a_schema_34_file_gains_the_six_guides_tables_and_keeps_its_rows(tmp_path):
    """Schema 35 is additive: the file that ships before guides gets the six tables and the
    partial unique index, and nothing already in it is rewritten."""
    path = tmp_path / "old34.sqlite3"
    await a_schema_34_file(path)

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert set(GUIDE_TABLES) <= {row["name"] for row in await cur.fetchall()}
        cur = await db.conn.execute("SELECT key, value FROM settings")
        assert [tuple(row) for row in await cur.fetchall()] == [("golive_mode", '"on"')]
        cur = await db.conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(guides)")
        assert {row["name"] for row in await cur.fetchall()} == {
            "id",
            "guild_id",
            "slug",
            "title",
            "goal",
            "audience",
            "feature",
            "command",
            "sort",
            "published",
            "seed_hash",
            "updated_at",
            "updated_by",
        }
    finally:
        await again.close()


async def test_a_schema_79_file_gives_a_channel_one_feed_per_source_and_gains_sheet_url(tmp_path):
    """Schema 80: the GDQ row keeps its tracker feed and may take a Hotfix feed beside it."""
    path = tmp_path / "old79.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP INDEX marathon_feeds_one_per_channel_source")
    await db.conn.execute("ALTER TABLE marathon_feeds DROP COLUMN sheet_url")
    await db.conn.execute(
        "CREATE UNIQUE INDEX marathon_feeds_one_per_channel ON marathon_feeds(guild_id, "
        "spotlight_id)"
    )
    await db.conn.execute(
        "INSERT INTO marathon_feeds(guild_id, source, feed_ref, spotlight_id, name, added_at) "
        "VALUES (1, 'tracker', 'https://x', 3, 'GDQ', '2026-09-25')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        await db.conn.execute(
            "INSERT INTO marathon_feeds(guild_id, source, feed_ref, spotlight_id, name, "
            "added_at) VALUES (1, 'gdq_hotfix', 'https://h', 3, 'GDQ Hotfix', '2026-09-28')"
        )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '79')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        names = {row["name"] for row in await cur.fetchall()}
        assert "marathon_feeds_one_per_channel" not in names
        assert "marathon_feeds_one_per_channel_source" in names
        insert = (
            "INSERT INTO marathon_feeds(guild_id, source, feed_ref, spotlight_id, name, "
            "added_at) VALUES (1, ?, ?, 3, 'x', '2026-09-28')"
        )
        await again.conn.execute(insert, ("gdq_hotfix", "https://h"))
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(insert, ("tracker", "https://y"))
        cur = await again.conn.execute("SELECT name, sheet_url FROM marathon_feeds ORDER BY id")
        assert [tuple(row) for row in await cur.fetchall()] == [("GDQ", None), ("x", None)]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_80_file_keeps_its_runs_on_the_sheet_and_gains_the_stream_columns(tmp_path):
    """Schema 81: a run's sheet times start as its scheduled times; a session keeps its game id."""
    path = tmp_path / "old80.sqlite3"
    db = Database(path)
    await db.connect()
    for column in (
        "sheet_at",
        "sheet_ends_at",
        "actual_started_at",
        "actual_ended_at",
        "twitch_game_id",
        "twitch_category",
        "twitch_looked_at",
    ):
        await db.conn.execute(f"ALTER TABLE marathon_runs DROP COLUMN {column}")
        await db.conn.execute(f"ALTER TABLE marathon_runs_archive DROP COLUMN {column}")
    await db.conn.execute("ALTER TABLE spotlight_sessions DROP COLUMN game_id")
    await db.conn.execute(
        "INSERT INTO marathon_runs(marathon_id, external_id, game, scheduled_at, ends_at, "
        "first_seen_at, last_seen_at) VALUES (1, 'a', 'Spyro', '2026-10-03T17:00:00+00:00', "
        "'2026-10-03T18:08:00+00:00', 'x', 'x')"
    )
    await db.conn.execute(
        "INSERT INTO spotlight_sessions(guild_id, spotlight_id, started_at, title, game, mode) "
        "VALUES (1, 3, 'x', 'GDQueer', 'Retro', 'on')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '80')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT sheet_at, sheet_ends_at, actual_started_at, twitch_game_id, twitch_looked_at "
            "FROM marathon_runs"
        )
        assert tuple(await cur.fetchone()) == (
            "2026-10-03T17:00:00+00:00",
            "2026-10-03T18:08:00+00:00",
            None,
            None,
            None,
        )
        cur = await again.conn.execute("SELECT game, game_id FROM spotlight_sessions")
        assert tuple(await cur.fetchone()) == ("Retro", None)
        cur = await again.conn.execute("PRAGMA table_info(marathon_runs_archive)")
        assert "actual_started_at" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_65_file_loses_the_one_published_guide_index(tmp_path):
    """Schema 66: several published guides may share a command; the rows are kept."""
    path = tmp_path / "old65.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "CREATE UNIQUE INDEX guides_one_published_command ON guides(guild_id, command, "
        "audience) WHERE published = 1 AND command IS NOT NULL"
    )
    await db.conn.execute(
        "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, command, "
        "published, updated_at) VALUES (1, 'a', 'A', 'g', 'member', 'events', '/event', "
        "1, '2026-09-25T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '65')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        names = {row["name"] for row in await cur.fetchall()}
        assert "guides_one_published_command" not in names
        assert "guides_by_command" in names
        await again.conn.execute(
            "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, command, "
            "published, updated_at) VALUES (1, 'b', 'B', 'g', 'member', 'marathon', '/event', "
            "1, '2026-09-25T00:00:00+00:00')"
        )
        cur = await again.conn.execute("SELECT slug FROM guides ORDER BY slug")
        assert [row["slug"] for row in await cur.fetchall()] == ["a", "b"]
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_66_file_gains_noticed_at_stamped_only_for_staff_made_marathons(tmp_path):
    """Schema 67: a feed-made marathon waits for its notice; a staff-made one never had one."""
    path = tmp_path / "old66.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN noticed_at")
    for name, feed_id in (("staff", None), ("feed", 3)):
        await db.conn.execute(
            "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, "
            "added_at, feed_id) VALUES (1, ?, ?, 'gdq', ?, '2026-09-25T16:15:00+00:00', ?)",
            (name, f"https://x/{name}", name, feed_id),
        )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '66')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, noticed_at FROM marathons ORDER BY name")
        found = {row["name"]: row["noticed_at"] for row in await cur.fetchall()}
        assert found == {"feed": None, "staff": "2026-09-25T16:15:00+00:00"}
    finally:
        await again.close()


async def test_a_schema_67_file_gains_marathon_feeds_seen_empty_and_its_rows_kept(tmp_path):
    """Schema 68: an Oengus feed remembers which marathon records it read; nothing is backfilled."""
    path = tmp_path / "old67.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathon_feeds DROP COLUMN seen")
    await db.conn.execute(
        "INSERT INTO marathon_feeds(guild_id, source, feed_ref, spotlight_id, name, ignored, "
        "added_at) VALUES (1, 'tracker', 'https://x', 3, 'GDQ', '[\"74\"]', '2026-09-25')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '67')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, ignored, seen FROM marathon_feeds")
        row = await cur.fetchone()
        assert (row["name"], row["ignored"], row["seen"]) == ("GDQ", '["74"]', None)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_68_file_gains_the_marathon_spotlight_columns_empty_and_keeps_its_rows(
    tmp_path,
):
    """Schema 69: a marathon's spotlight_mode and a channel's spotlit_by_marathon, both NULL."""
    path = tmp_path / "old68.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN spotlight_mode")
    await db.conn.execute("ALTER TABLE spotlight_channels DROP COLUMN spotlit_by_marathon")
    await db.conn.execute(
        "INSERT INTO spotlight_channels(guild_id, twitch_login, added_at, pin, spotlight) "
        "VALUES (1, 'gamesdonequick', '2026-09-25', 1, 1)"
    )
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, spotlight_id, "
        "added_at) VALUES (1, 'AGDQ 2027', 'https://x', 'gdq', '74', 1, '2026-09-25')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '68')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, spotlight_mode FROM marathons")
        row = await cur.fetchone()
        assert (row["name"], row["spotlight_mode"]) == ("AGDQ 2027", None)
        cur = await again.conn.execute(
            "SELECT twitch_login, spotlight, expires_at, spotlit_by_marathon "
            "FROM spotlight_channels"
        )
        row = await cur.fetchone()
        assert tuple(row) == ("gamesdonequick", 1, None, None)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_guide_keeps_one_slug_and_many_published_guides_per_command(tmp_path):
    db = Database(tmp_path / "guides.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, command, "
            "published, updated_at) VALUES (1, 'a', 'A', 'g', 'member', 'golive', '/golive', "
            "1, '2026-09-16T00:00:00+00:00')"
        )
        await db.conn.commit()

        await db.conn.execute(
            "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, command, "
            "published, updated_at) VALUES (1, 'b', 'B', 'g', 'member', 'golive', "
            "'/golive', 1, '2026-09-16T00:00:00+00:00')"
        )
        # Unpublished, a staff one, and another guild are all allowed beside it too.
        await db.conn.execute(
            "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, command, "
            "published, updated_at) VALUES (1, 'c', 'C', 'g', 'member', 'golive', '/golive', "
            "0, '2026-09-16T00:00:00+00:00')"
        )
        await db.conn.execute(
            "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, command, "
            "published, updated_at) VALUES (1, 'd', 'D', 'g', 'staff', 'golive', '/golive', "
            "1, '2026-09-16T00:00:00+00:00')"
        )
        await db.conn.execute(
            "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, command, "
            "published, updated_at) VALUES (2, 'a', 'A', 'g', 'member', 'golive', '/golive', "
            "1, '2026-09-16T00:00:00+00:00')"
        )
        await db.conn.commit()

        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, "
                "updated_at) VALUES (1, 'a', 'Again', 'g', 'member', 'golive', "
                "'2026-09-16T00:00:00+00:00')"
            )
    finally:
        await db.close()


async def test_a_deleted_guide_takes_its_steps_faults_facts_and_pictures_with_it(tmp_path):
    db = Database(tmp_path / "guides.sqlite3")
    await db.connect()
    try:
        cur = await db.conn.execute(
            "INSERT INTO guides(guild_id, slug, title, goal, audience, feature, updated_at) "
            "VALUES (1, 'a', 'A', 'g', 'member', 'golive', '2026-09-16T00:00:00+00:00')"
        )
        guide_id = cur.lastrowid
        await db.conn.execute(
            "INSERT INTO guide_steps(guide_id, position, do_text) VALUES (?, 1, 'Press **A**.')",
            (guide_id,),
        )
        await db.conn.execute(
            "INSERT INTO guide_faults(guide_id, position, symptom, answer) "
            "VALUES (?, 1, 'no', 'yes')",
            (guide_id,),
        )
        await db.conn.execute(
            "INSERT INTO guide_facts(guide_id, position, kind, ref) "
            "VALUES (?, 1, 'setting', 'golive_mode')",
            (guide_id,),
        )
        await db.conn.execute(
            "INSERT INTO guide_media(guild_id, guide_id, file, sha256, shot_at) "
            "VALUES (1, ?, '1.png', 'abc', '2026-09-16T00:00:00+00:00')",
            (guide_id,),
        )
        await db.conn.commit()

        await db.conn.execute("DELETE FROM guides WHERE id = ?", (guide_id,))
        await db.conn.commit()

        for table in ("guide_steps", "guide_faults", "guide_facts", "guide_media"):
            cur = await db.conn.execute(f"SELECT COUNT(*) AS n FROM {table}")
            assert (await cur.fetchone())["n"] == 0, table
    finally:
        await db.close()


async def a_schema_35_file(path):
    """What the code at `main` leaves behind: everything but the posts table."""
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP INDEX IF EXISTS posts_by_guild")
    await db.conn.execute("DROP TABLE IF EXISTS posts")
    await db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_at) VALUES (1, 'guides_mode', "
        "'\"on\"', '2026-09-16T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT INTO guides(guild_id, slug, title, goal, feature, updated_at) "
        "VALUES (1, 'kept', 'Kept', 'Nothing here moves.', 'core', '2026-09-16T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '35')"
    )
    await db.conn.commit()
    await db.close()


async def test_a_schema_35_file_gains_the_posts_table_and_keeps_its_rows(tmp_path):
    """Schema 36 is additive: the file that ships before posts gets the table and its index,
    and nothing already in it is rewritten."""
    path = tmp_path / "old35.sqlite3"
    await a_schema_35_file(path)

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        assert "posts" in {row["name"] for row in await cur.fetchall()}
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type='index'")
        assert "posts_by_guild" in {row["name"] for row in await cur.fetchall()}
        cur = await db.conn.execute("SELECT key, value FROM settings")
        assert [tuple(row) for row in await cur.fetchall()] == [("guides_mode", '"on"')]
        cur = await db.conn.execute("SELECT slug FROM guides")
        assert [row["slug"] for row in await cur.fetchall()] == ["kept"]
        cur = await db.conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        cur = await db.conn.execute("SELECT COUNT(*) AS n FROM posts")
        assert (await cur.fetchone())["n"] == 0
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(posts)")
        assert {row["name"] for row in await cur.fetchall()} == {
            "id",
            "guild_id",
            "slug",
            "title",
            "channel_id",
            "body",
            "style",
            "pin",
            "message_id",
            "shadow_message_id",
            "carries_door",
            "door_hash",
            "posted_hash",
            "posted_at",
            "posted_by",
            "seed_hash",
            "updated_at",
            "updated_by",
        }
    finally:
        await again.close()


async def a_schema_36_file(path):
    """What the code at `main` leaves behind: posts, with no shadow copy to track."""
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE posts DROP COLUMN shadow_message_id")
    await db.conn.execute(
        "INSERT INTO posts(guild_id, slug, title, channel_id, body, style, pin, message_id, "
        "posted_hash, updated_at) VALUES (1, 'welcome', 'Welcome and rules', 5, 'Hello.', "
        "'plain', 1, 99, 'a-hash', '2026-09-16T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '36')"
    )
    await db.conn.commit()
    await db.close()


async def test_a_schema_36_file_gains_shadow_message_id_and_keeps_every_post(tmp_path):
    """Schema 37 is one nullable column: the posts already written keep every word, every id
    and their posted hash, and the new column arrives empty."""
    path = tmp_path / "old36.sqlite3"
    await a_schema_36_file(path)

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(posts)")
        assert "shadow_message_id" in {row["name"] for row in await cur.fetchall()}
        cur = await db.conn.execute("SELECT * FROM posts WHERE guild_id = 1")
        row = await cur.fetchone()
        assert row["slug"] == "welcome" and row["body"] == "Hello."
        assert row["message_id"] == 99 and row["posted_hash"] == "a-hash"
        assert row["shadow_message_id"] is None
        cur = await db.conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await db.close()


async def test_two_posts_cannot_share_a_slug_and_only_the_two_styles_are_storable(tmp_path):
    db = Database(tmp_path / "posts.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO posts(guild_id, slug, title, body, style, updated_at) "
            "VALUES (1, 'welcome', 'Welcome', '', 'plain', 'now')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO posts(guild_id, slug, title, body, style, updated_at) "
                "VALUES (1, 'welcome', 'Again', '', 'plain', 'now')"
            )
        # The same slug in another server is a different post, and that is allowed.
        await db.conn.execute(
            "INSERT INTO posts(guild_id, slug, title, body, style, updated_at) "
            "VALUES (2, 'welcome', 'Welcome', '', 'embed', 'now')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO posts(guild_id, slug, title, body, style, updated_at) "
                "VALUES (3, 'welcome', 'Welcome', '', 'markdown', 'now')"
            )
        cur = await db.conn.execute("SELECT pin, message_id FROM posts WHERE guild_id = 1")
        row = await cur.fetchone()
        assert row["pin"] == 1 and row["message_id"] is None
    finally:
        await db.close()


async def test_a_schema_40_file_gains_requests_thread_id_and_keeps_its_rows(tmp_path):
    """Schema 41 is additive: a request filed before the forum keeps its card and reads the
    new column as nothing, so the old status channel goes on carrying it."""
    path = tmp_path / "old40.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE requests DROP COLUMN thread_id")
    await db.conn.execute(
        "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at, message_id) "
        "VALUES (1, 7, 9, 'a request forum', 'so it stops scrolling', 'open', "
        "'2026-09-17T00:00:00+00:00', 4242)"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '40')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(requests)")
        assert "thread_id" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute(
            "SELECT status, message_id, thread_id FROM requests WHERE id = 1"
        )
        row = await cur.fetchone()
        assert (row["status"], row["message_id"], row["thread_id"]) == ("open", 4242, None)
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_41_file_gains_requests_source_and_reads_old_rows_as_panel(tmp_path):
    """Schema 42 is additive: a request filed before the forum could adopt a post reads as
    `panel`, which is where every one of them actually came from."""
    path = tmp_path / "old41.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE requests DROP COLUMN source")
    await db.conn.execute(
        "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at) "
        "VALUES (1, 7, 9, 'a request board', 'the doc is a mess', 'open', "
        "'2026-09-17T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '41')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(requests)")
        assert "source" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT status, source FROM requests WHERE id = 1")
        row = await cur.fetchone()
        assert (row["status"], row["source"]) == ("open", "panel")
        await again.conn.execute(
            "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at, source) "
            "VALUES (2, 7, 9, 'a post', 'by hand', 'open', '2026-09-17T00:00:00+00:00', 'forum')"
        )
        cur = await again.conn.execute("SELECT source FROM requests WHERE id = 2")
        assert (await cur.fetchone())["source"] == "forum"
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_42_file_gains_the_three_moved_to_columns_all_empty(tmp_path):
    """42 → 43: the hand-off trail is three additive columns, NULL on every row that predates it.

    `info/send-to-design.md` §A — one cell each on requests, events and modmail_tickets, so a
    thing that has been sent somewhere says where, both ways, without a table of its own."""
    path = tmp_path / "old43.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO requests(id, guild_id, user_id, what, why, status, created_at) "
        "VALUES (1, 7, 9, 'a games night', 'nothing to do', 'open', "
        "'2026-09-17T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT INTO events(id, guild_id, requester_id, title, starts_at, status, created_at) "
        "VALUES (1, 7, 9, 'Block Party', '2026-09-18T00:00:00+00:00', 'pending', "
        "'2026-09-17T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT INTO modmail_tickets(id, guild_id, user_id, mode, channel_id, status, opened_at) "
        "VALUES (1, 7, 9, 'channel', 10, 'open', '2026-09-17T00:00:00+00:00')"
    )
    for table in ("requests", "events", "modmail_tickets"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN moved_to")
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '42')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        for table in ("requests", "events", "modmail_tickets"):
            cur = await again.conn.execute(f"PRAGMA table_info({table})")
            assert "moved_to" in {row["name"] for row in await cur.fetchall()}, table
            cur = await again.conn.execute(f"SELECT moved_to FROM {table} WHERE id = 1")
            assert (await cur.fetchone())["moved_to"] is None, table
        await again.conn.execute("UPDATE requests SET moved_to = 'event:2' WHERE id = 1")
        cur = await again.conn.execute("SELECT moved_to FROM requests WHERE id = 1")
        assert (await cur.fetchone())["moved_to"] == "event:2"
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_every_post_that_predates_versions_gets_version_one_and_only_once(tmp_path):
    """48 → 49: the backfill is what stops View meeting an empty list on a post written
    before the table existed, and running it twice must not write a second row."""
    path = tmp_path / "posts49.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO posts(id, guild_id, slug, title, channel_id, body, style, pin, "
        "updated_at, updated_by) VALUES "
        "(1, 7, 'welcome', 'Welcome and rules', 500, 'The words.', 'plain', 1, "
        "'2026-09-01T00:00:00+00:00', 42)"
    )
    await db.conn.execute("DELETE FROM post_versions")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT * FROM post_versions ORDER BY n")
        rows = [dict(row) for row in await cur.fetchall()]
        assert len(rows) == 1
        one = rows[0]
        assert one["post_id"] == 1 and one["n"] == 1 and one["guild_id"] == 7
        assert one["title"] == "Welcome and rules" and one["body"] == "The words."
        assert one["style"] == "plain" and one["channel_id"] == 500 and one["pin"] == 1
        assert one["because"] == "backfill" and one["via"] == "boot"
        assert one["saved_at"] == "2026-09-01T00:00:00+00:00" and one["saved_by"] == 42
    finally:
        await again.close()

    third = Database(path)
    await third.connect()
    try:
        cur = await third.conn.execute("SELECT COUNT(*) AS n FROM post_versions")
        assert (await cur.fetchone())["n"] == 1, "the backfill is idempotent"
        cur = await third.conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        )
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await third.close()


SCHEMA_49_FAN_ROLES = (
    "CREATE TABLE golive_fan_roles (guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, "
    "role_id INTEGER NOT NULL, created_at TEXT NOT NULL, created_by INTEGER, "
    "unworn_since TEXT, PRIMARY KEY (guild_id, user_id))"
)


async def test_a_schema_49_file_lets_a_ping_role_belong_to_a_channel_and_keeps_its_rows(tmp_path):
    """49 → 50: `user_id` was NOT NULL and part of the key, so a spotlight could not hold a
    role at all. The rebuild keeps every member's row and its `unworn_since` stamp."""
    path = tmp_path / "fanroles50.sqlite3"
    old = await aiosqlite.connect(path)
    await old.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    await old.execute("INSERT INTO schema_meta(key, value) VALUES ('schema_version', '49')")
    await old.execute(SCHEMA_49_FAN_ROLES)
    await old.execute(
        "INSERT INTO golive_fan_roles(guild_id, user_id, role_id, created_at, created_by, "
        "unworn_since) VALUES (7, 900, 5000, '2026-09-01T00:00:00+00:00', 42, "
        "'2026-09-10T00:00:00+00:00')"
    )
    await old.commit()
    await old.close()

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(golive_fan_roles)")
        columns = {row["name"]: row for row in await cur.fetchall()}
        assert "spotlight_id" in columns
        assert not columns["user_id"]["notnull"]

        cur = await db.conn.execute("SELECT * FROM golive_fan_roles")
        rows = [dict(row) for row in await cur.fetchall()]
        assert len(rows) == 1
        assert rows[0]["user_id"] == 900 and rows[0]["role_id"] == 5000
        assert rows[0]["created_by"] == 42 and rows[0]["spotlight_id"] is None
        assert rows[0]["unworn_since"] == "2026-09-10T00:00:00+00:00"

        await db.conn.execute(
            "INSERT INTO golive_fan_roles(guild_id, user_id, role_id, created_at, created_by, "
            "spotlight_id) VALUES (7, NULL, 6000, '2026-09-20T00:00:00+00:00', 42, 1)"
        )
        await db.conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO golive_fan_roles(guild_id, user_id, role_id, created_at, "
                "created_by, spotlight_id) VALUES (7, NULL, 6001, "
                "'2026-09-20T00:00:00+00:00', 42, 1)"
            )
        await db.conn.rollback()
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO golive_fan_roles(guild_id, user_id, role_id, created_at, "
                "created_by) VALUES (7, 900, 6002, '2026-09-20T00:00:00+00:00', 42)"
            )
        await db.conn.rollback()

        cur = await db.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM golive_fan_roles")
        assert (await cur.fetchone())["n"] == 2, "the rebuild is not run a second time"
        cur = await again.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'golive_fan%'"
        )
        assert {row["name"] for row in await cur.fetchall()} == {"golive_fan_roles"}
    finally:
        await again.close()


SCHEMA_50_RAID_TRAINS = (
    "CREATE TABLE raid_trains (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL, "
    "organizer_id INTEGER NOT NULL, title TEXT NOT NULL, description TEXT, "
    "starts_at TEXT NOT NULL, slot_minutes INTEGER NOT NULL, slot_count INTEGER NOT NULL, "
    "status TEXT NOT NULL DEFAULT 'open', channel_id INTEGER, lineup_message_id INTEGER, "
    "thread_id INTEGER, scheduled_event_id INTEGER, cancel_reason TEXT, "
    "created_at TEXT NOT NULL, updated_at TEXT NOT NULL)"
)


async def test_a_schema_50_file_gains_the_trains_event_column_and_keeps_its_rows(tmp_path):
    """50 -> 51: a train made before the link reads back with `event_id` NULL, not missing."""
    path = tmp_path / "trains51.sqlite3"
    old = await aiosqlite.connect(path)
    await old.execute("CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    await old.execute("INSERT INTO schema_meta(key, value) VALUES ('schema_version', '50')")
    await old.execute(SCHEMA_50_RAID_TRAINS)
    await old.execute(
        "INSERT INTO raid_trains(guild_id, organizer_id, title, starts_at, slot_minutes, "
        "slot_count, status, created_at, updated_at) VALUES (7, 42, 'Saturday', "
        "'2026-10-01T18:00:00+00:00', 60, 4, 'open', '2026-09-01T00:00:00+00:00', "
        "'2026-09-01T00:00:00+00:00')"
    )
    await old.commit()
    await old.close()

    db = Database(path)
    await db.connect()
    try:
        cur = await db.conn.execute("PRAGMA table_info(raid_trains)")
        assert "event_id" in {row["name"] for row in await cur.fetchall()}
        cur = await db.conn.execute("SELECT * FROM raid_trains")
        rows = [dict(row) for row in await cur.fetchall()]
        assert len(rows) == 1
        assert rows[0]["title"] == "Saturday" and rows[0]["event_id"] is None
        cur = await db.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await db.close()


async def test_a_spotlight_row_gains_its_starts_at_column_on_an_older_file(tmp_path):
    """52 → 53: the owner's date range. A row written before it keeps a NULL start, which
    everywhere means *started already*, so nothing on an existing list goes quiet."""
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE spotlight_channels DROP COLUMN starts_at")
    await db.conn.execute(
        "INSERT INTO spotlight_channels(id, guild_id, twitch_login, added_at, pin) "
        "VALUES (1, 7, 'gamesdonequick', '2026-09-20T00:00:00+00:00', 1)"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(spotlight_channels)")
        assert "starts_at" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT starts_at FROM spotlight_channels WHERE id = 1")
        assert (await cur.fetchone())["starts_at"] is None
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_53_file_gains_the_channel_notes_table_and_keeps_its_rows(tmp_path):
    """53 → 54 is additive: an older file keeps its rows and gains an empty notes table."""
    path = tmp_path / "old53.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE channel_notes")
    await db.conn.execute(
        "INSERT INTO spotlight_channels(id, guild_id, twitch_login, added_at, pin) "
        "VALUES (1, 7, 'gamesdonequick', '2026-09-20T00:00:00+00:00', 1)"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '53')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(channel_notes)")
        assert {r["name"] for r in await cur.fetchall()} == {
            "guild_id",
            "channel_id",
            "note",
            "set_by",
            "set_at",
        }
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM channel_notes")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT twitch_login FROM spotlight_channels WHERE id = 1")
        assert (await cur.fetchone())["twitch_login"] == "gamesdonequick"
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        await again.conn.execute(
            "INSERT INTO channel_notes(guild_id, channel_id, note, set_at) VALUES (7, 1, 'a', 'x')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO channel_notes(guild_id, channel_id, note, set_at) "
                "VALUES (7, 1, 'b', 'y')"
            )
    finally:
        await again.close()


async def test_a_schema_54_file_gains_the_channel_drafts_table_and_keeps_its_notes(tmp_path):
    """54 → 56 is additive: an older file keeps its notes and gains an empty drafts table."""
    path = tmp_path / "old54.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE channel_drafts")
    await db.conn.execute(
        "INSERT INTO channel_notes(guild_id, channel_id, note, set_at) VALUES (7, 1, 'a', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '54')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(channel_drafts)")
        assert {r["name"] for r in await cur.fetchall()} == {
            "guild_id",
            "channel_id",
            "draft",
            "status",
            "decided_by",
            "decided_at",
        }
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM channel_drafts")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT note FROM channel_notes WHERE channel_id = 1")
        assert (await cur.fetchone())["note"] == "a"
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        await again.conn.execute(
            "INSERT INTO channel_drafts(guild_id, channel_id, draft) VALUES (7, 1, 'd')"
        )
        cur = await again.conn.execute("SELECT status FROM channel_drafts WHERE channel_id = 1")
        assert (await cur.fetchone())["status"] == "draft"
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO channel_drafts(guild_id, channel_id, draft) VALUES (7, 1, 'e')"
            )
    finally:
        await again.close()


async def test_a_schema_56_file_gains_the_channel_reach_table_and_keeps_its_drafts(tmp_path):
    """56 → 57 is additive: an older file keeps its drafts and gains an empty reach table."""
    path = tmp_path / "old56.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE channel_reach")
    await db.conn.execute(
        "INSERT INTO channel_drafts(guild_id, channel_id, draft) VALUES (7, 1, 'kept')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '56')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(channel_reach)")
        assert {r["name"] for r in await cur.fetchall()} == {
            "guild_id",
            "channel_id",
            "shown",
            "set_by",
            "set_at",
        }
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM channel_reach")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT draft FROM channel_drafts WHERE channel_id = 1")
        assert (await cur.fetchone())["draft"] == "kept"
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        await again.conn.execute(
            "INSERT INTO channel_reach(guild_id, channel_id, shown, set_at) VALUES (7, 1, 1, 'x')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO channel_reach(guild_id, channel_id, shown, set_at) "
                "VALUES (7, 1, 0, 'y')"
            )
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO channel_reach(guild_id, channel_id, set_at) VALUES (7, 2, 'z')"
            )
    finally:
        await again.close()


async def test_a_schema_57_file_gains_the_chat_review_table_and_keeps_its_rows(tmp_path):
    """57 → 58 is additive: an older file keeps its reach rows and gains an empty review queue."""
    path = tmp_path / "old57.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE chat_review")
    await db.conn.execute(
        "INSERT INTO channel_reach(guild_id, channel_id, shown, set_at) VALUES (7, 1, 1, 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '57')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(chat_review)")
        assert {
            "guild_id",
            "asked",
            "answered",
            "reason",
            "reply_id",
            "suggested_intent_id",
            "suggested_kind",
            "suggested_line",
            "status",
            "decided_by",
            "decided_at",
        } <= {r["name"] for r in await cur.fetchall()}
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM chat_review")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT shown FROM channel_reach WHERE channel_id = 1")
        assert (await cur.fetchone())["shown"] == 1
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        row = (
            "INSERT INTO chat_review(guild_id, channel_id, user_id, asked, answered, reason, "
            "reply_id, at, status) VALUES (7, 1, 2, 'q', 'a', 'reask', ?, 'x', ?)"
        )
        await again.conn.execute(row, (10, "open"))
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(row, (10, "open"))
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(row, (11, "maybe"))
    finally:
        await again.close()


async def test_a_schema_54_file_gains_chat_voice_and_three_columns_and_keeps_its_rows(tmp_path):
    """54 → 55 (56 once channels-page merged) is additive: the tone table, the ledger's trope,
    a staff-written body."""
    path = tmp_path / "old54.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE chat_voice")
    await db.conn.execute("DROP TABLE llm_ledger")
    await db.conn.execute(
        "CREATE TABLE llm_ledger (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, "
        "guild_id INTEGER, user_id INTEGER, turn TEXT NOT NULL, provider TEXT NOT NULL, "
        "model TEXT NOT NULL, tier TEXT NOT NULL, outcome TEXT NOT NULL DEFAULT 'ok', "
        "input_tokens INTEGER NOT NULL DEFAULT 0, output_tokens INTEGER NOT NULL DEFAULT 0, "
        "cache_read_tokens INTEGER NOT NULL DEFAULT 0, cache_write_tokens INTEGER NOT NULL "
        "DEFAULT 0, cost_microdollars INTEGER NOT NULL DEFAULT 0)"
    )
    await db.conn.execute(
        "INSERT INTO llm_ledger(at, turn, provider, model, tier) VALUES ('x', 't', 'p', 'm', 's')"
    )
    await db.conn.execute("DROP TABLE personality_tropes")
    await db.conn.execute(
        "CREATE TABLE personality_tropes (name TEXT PRIMARY KEY, label TEXT NOT NULL, voice TEXT "
        "NOT NULL, neighbours TEXT NOT NULL DEFAULT '[]', enabled INTEGER NOT NULL DEFAULT 1, "
        "sort INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL DEFAULT 'gabi', updated_at TEXT "
        "NOT NULL, updated_by INTEGER)"
    )
    await db.conn.execute(
        "INSERT INTO personality_tropes(name, label, voice, updated_at) "
        "VALUES ('noir', 'noir', 'old', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '54')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(chat_voice)")
        assert {r["name"] for r in await cur.fetchall()} >= {
            "guild_id",
            "user_id",
            "trope",
            "turns",
            "since",
            "pinned",
            "pinned_by",
            "pinned_at",
        }
        cur = await again.conn.execute("SELECT trope, turn FROM llm_ledger")
        row = await cur.fetchone()
        assert row["turn"] == "t" and row["trope"] is None
        cur = await again.conn.execute(
            "SELECT voice, voice_edited_by, voice_edited_at FROM personality_tropes"
        )
        row = await cur.fetchone()
        assert row["voice"] == "old" and row["voice_edited_at"] is None
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        await again.conn.execute("INSERT INTO chat_voice(guild_id, user_id) VALUES (7, 1)")
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute("INSERT INTO chat_voice(guild_id, user_id) VALUES (7, 1)")
    finally:
        await again.close()


async def test_a_schema_58_file_gains_ping_mode_windows_and_the_session_gate(tmp_path):
    """58 → 59: a row written before keeps pinging always, and its open session has no
    remembered gate answer yet, so the boot reconcile writes one without posting."""
    path = tmp_path / "old58.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE spotlight_ping_windows")
    await db.conn.execute("ALTER TABLE spotlight_channels DROP COLUMN ping_mode")
    await db.conn.execute("ALTER TABLE spotlight_sessions DROP COLUMN pinging_last")
    await db.conn.execute(
        "INSERT INTO spotlight_channels(id, guild_id, twitch_login, added_at, pin) "
        "VALUES (1, 7, 'gamesdonequick', '2026-09-20T00:00:00+00:00', 1)"
    )
    await db.conn.execute(
        "INSERT INTO spotlight_sessions(id, guild_id, spotlight_id, started_at, mode) "
        "VALUES (1, 7, 1, '2026-09-24T00:00:00+00:00', 'on')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '58')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT ping_mode FROM spotlight_channels WHERE id = 1")
        assert (await cur.fetchone())["ping_mode"] == "always"
        cur = await again.conn.execute("SELECT pinging_last FROM spotlight_sessions WHERE id = 1")
        assert (await cur.fetchone())["pinging_last"] is None
        cur = await again.conn.execute("PRAGMA table_info(spotlight_ping_windows)")
        assert {r["name"] for r in await cur.fetchall()} == {
            "id",
            "guild_id",
            "spotlight_id",
            "starts_at",
            "ends_at",
            "note",
            "source",
            "source_id",
            "added_by",
            "added_at",
        }
        cur = await again.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' "
            "AND name='spotlight_ping_windows_by_channel'"
        )
        assert await cur.fetchone() is not None
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_59_file_gains_the_three_marathon_tables_and_keeps_its_windows(tmp_path):
    """59 → 60 is additive: the marathon tables arrive through the bootstrap and a ping window
    written before is untouched."""
    path = tmp_path / "old59.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathon_people", "marathon_runs", "marathons"):
        await db.conn.execute(f"DROP TABLE {table}")
    await db.conn.execute(
        "INSERT INTO spotlight_ping_windows(guild_id, spotlight_id, starts_at, ends_at, added_at) "
        "VALUES (7, 3, '2027-01-04T00:00:00+00:00', '2027-01-11T00:00:00+00:00', "
        "'2026-09-25T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '59')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'marathon%'"
        )
        assert {r["name"] for r in await cur.fetchall()} >= {
            "marathons",
            "marathon_runs",
            "marathon_people",
        }
        cur = await again.conn.execute("PRAGMA table_info(marathon_runs)")
        assert {"external_id", "people", "reminders_sent", "shout_message_id", "live_because"} <= {
            r["name"] for r in await cur.fetchall()
        }
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM spotlight_ping_windows")
        assert (await cur.fetchone())["n"] == 1
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_run_is_unique_per_marathon_and_an_everywhere_pairing_is_unique_per_name(tmp_path):
    """The diff leans on (marathon_id, external_id); a NULL marathon_id pairing is still one per
    name, which the three-column UNIQUE alone would not give (NULLs are distinct in SQLite)."""
    db = Database(tmp_path / "t.sqlite3")
    await db.connect()
    try:
        insert_run = (
            "INSERT INTO marathon_runs(marathon_id, external_id, game, first_seen_at, "
            "last_seen_at) "
            "VALUES (1, '42', 'Blaster Master', 'x', 'x')"
        )
        await db.conn.execute(insert_run)
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert_run)
        pair = (
            "INSERT INTO marathon_people(guild_id, marathon_id, runner_name, user_id, added_at) "
            "VALUES (7, NULL, 'kungfufruitcup', 9, 'x')"
        )
        await db.conn.execute(pair)
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(pair)
    finally:
        await db.close()


async def test_schema_61_adds_the_next_event_suggestion_to_a_marathon_and_keeps_its_rows(tmp_path):
    path = tmp_path / "t.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN suggested_next")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (7, 'Halo Fest', 'https://gamesdonequick.com/schedule/73', 'gdq', '73', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '60')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, suggested_next FROM marathons")
        row = await cur.fetchone()
        assert row["name"] == "Halo Fest" and row["suggested_next"] is None
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_schema_62_links_a_marathon_to_its_event_and_keeps_its_rows(tmp_path):
    path = tmp_path / "t.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN event_id")
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN event_wanted")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (7, 'AGDQ 2027', 'https://gamesdonequick.com/schedule/74', 'gdq', '74', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '61')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, event_id, event_wanted FROM marathons")
        row = await cur.fetchone()
        assert row["name"] == "AGDQ 2027"
        assert row["event_id"] is None and row["event_wanted"] == 0
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_schema_63_adds_the_feeds_and_a_marathons_feed_and_keeps_its_rows(tmp_path):
    path = tmp_path / "t.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE marathon_feeds")
    await db.conn.execute("DROP TABLE marathon_feed_seeds")
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN feed_id")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (7, 'AGDQ 2027', 'https://gamesdonequick.com/schedule/74', 'gdq', '74', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '62')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, feed_id FROM marathons")
        row = await cur.fetchone()
        assert row["name"] == "AGDQ 2027" and row["feed_id"] is None
        cur = await again.conn.execute("PRAGMA table_info(marathon_feeds)")
        assert {"source", "feed_ref", "spotlight_id", "action", "suggested", "ignored"} <= {
            r["name"] for r in await cur.fetchall()
        }
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_feed_needs_a_channel_and_a_channel_has_one_feed_per_source(tmp_path):
    db = Database(tmp_path / "t.sqlite3")
    await db.connect()
    try:
        insert = (
            "INSERT INTO marathon_feeds(guild_id, source, feed_ref, spotlight_id, name, added_at) "
            "VALUES (7, ?, ?, ?, 'GDQ', 'x')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, ("tracker", "https://a", None))
        await db.conn.execute(insert, ("tracker", "https://a", 3))
        await db.conn.execute(insert, ("horaro", "esa", 3))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, ("tracker", "https://b", 3))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, ("tracker", "https://a", 4))
    finally:
        await db.close()


async def test_schema_64_adds_the_event_modes_and_the_channel_opt_out_and_carries_the_wish(
    tmp_path,
):
    path = tmp_path / "t.sqlite3"
    db = Database(path)
    await db.connect()
    for table, column in (
        ("marathons", "event_mode"),
        ("marathons", "held_by_channel"),
        ("marathon_runs", "event_id"),
        ("marathon_feeds", "event_mode"),
        ("marathon_feeds", "held_by_channel"),
        ("spotlight_channels", "marathons"),
    ):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    insert = (
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, event_id, "
        "event_wanted, added_at) VALUES (7, ?, ?, 'gdq', ?, ?, ?, 'x')"
    )
    await db.conn.execute(insert, ("Linked", "https://g/1", "1", 5, 0))
    await db.conn.execute(insert, ("Waiting", "https://g/2", "2", None, 1))
    await db.conn.execute(insert, ("Bare", "https://g/3", "3", None, 0))
    await db.conn.execute(
        "INSERT INTO spotlight_channels(guild_id, twitch_login, added_at) VALUES (7, 'esa', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '63')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, event_mode, held_by_channel FROM marathons")
        modes = {row["name"]: row["event_mode"] for row in await cur.fetchall()}
        assert modes == {"Linked": "marathon", "Waiting": "marathon", "Bare": "none"}
        cur = await again.conn.execute("SELECT marathons FROM spotlight_channels")
        assert (await cur.fetchone())["marathons"] == 1
        cur = await again.conn.execute("PRAGMA table_info(marathon_runs)")
        assert "event_id" in {r["name"] for r in await cur.fetchall()}
        cur = await again.conn.execute("PRAGMA table_info(marathon_feeds)")
        assert {"event_mode", "held_by_channel"} <= {r["name"] for r in await cur.fetchall()}
        await again.conn.execute("UPDATE marathons SET event_mode = 'none'")
        await again.conn.commit()
    finally:
        await again.close()

    third = Database(path)
    await third.connect()
    try:
        cur = await third.conn.execute("SELECT DISTINCT event_mode FROM marathons")
        assert [row["event_mode"] for row in await cur.fetchall()] == ["none"]
    finally:
        await third.close()


async def test_schema_65_adds_the_marathon_spotlights_and_keeps_its_rows(tmp_path):
    """64 → 65 is additive: the small table a marathon remembers its spotlit runners in."""
    path = tmp_path / "old64.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE marathon_spotlights")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (7, 'AGDQ 2027', 'https://gamesdonequick.com/schedule/74', 'gdq', '74', "
        "'2026-09-25T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '64')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(marathon_spotlights)")
        assert {"marathon_id", "login", "spotlight_id", "run_id", "added_at"} <= {
            r["name"] for r in await cur.fetchall()
        }
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM marathons")
        assert (await cur.fetchone())["n"] == 1
        await again.conn.execute(
            "INSERT INTO marathon_spotlights(marathon_id, login, spotlight_id, added_at) "
            "VALUES (1, 'caseyfast', 3, '2026-09-25T00:00:00+00:00')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(
                "INSERT INTO marathon_spotlights(marathon_id, login, spotlight_id, added_at) "
                "VALUES (1, 'caseyfast', 4, '2026-09-25T00:00:00+00:00')"
            )
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def _columns(db, table):
    cur = await db.conn.execute(f"PRAGMA table_info({table})")
    return [row["name"] for row in await cur.fetchall()]


async def test_every_archive_twin_carries_every_column_of_its_live_table(tmp_path):
    db = Database(tmp_path / "twins.sqlite3")
    await db.connect()
    try:
        for live, archive in ARCHIVED_TABLES.items():
            extras = [name for name, _ in ARCHIVE_EXTRAS.get(archive, ())]
            assert await _columns(db, archive) == await _columns(db, live) + extras
        cur = await db.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND name = ?",
            ("marathons_archive_by_guild",),
        )
        assert await cur.fetchone() is not None
    finally:
        await db.close()


async def test_a_column_added_to_a_live_table_reaches_its_archive_twin_at_the_next_boot(
    tmp_path,
):
    path = tmp_path / "grown.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons ADD COLUMN later TEXT DEFAULT 'x'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert "later" in await _columns(again, "marathons_archive")
    finally:
        await again.close()


async def test_a_schema_69_file_gains_the_archive_tables_and_keeps_its_marathons(tmp_path):
    """Schema 70: the three archive twins arrive empty; nothing live moves at boot."""
    path = tmp_path / "old69.sqlite3"
    db = Database(path)
    await db.connect()
    for archive in ARCHIVED_TABLES.values():
        await db.conn.execute(f"DROP TABLE {archive}")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "ends_at) VALUES (1, 'AGDQ 2020', 'https://x', 'gdq', '30', '2020-01-01', '2020-01-12')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '69')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM marathons")
        assert [row["name"] for row in await cur.fetchall()] == ["AGDQ 2020"]
        for archive in ARCHIVED_TABLES.values():
            cur = await again.conn.execute(f"SELECT COUNT(*) FROM {archive}")
            assert (await cur.fetchone())[0] == 0
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_68_file_takes_69_and_70_on_one_boot(tmp_path):
    path = tmp_path / "old68.sqlite3"
    db = Database(path)
    await db.connect()
    for archive in ARCHIVED_TABLES.values():
        await db.conn.execute(f"DROP TABLE {archive}")
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN spotlight_mode")
    await db.conn.execute("ALTER TABLE spotlight_channels DROP COLUMN spotlit_by_marathon")
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '68')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert "spotlight_mode" in await _columns(again, "marathons")
        assert "spotlight_mode" in await _columns(again, "marathons_archive")
        assert "spotlit_by_marathon" in await _columns(again, "spotlight_channels")
    finally:
        await again.close()


INBOX_COLUMNS = (
    "inbox_message_id",
    "inbox_home",
    "tracked_at",
    "tracked_by",
    "thread_id",
    "thread_home",
    "ignored_at",
    "ignored_by",
)


async def test_a_schema_70_file_gains_the_inbox_and_every_marathon_and_feed_starts_untracked(
    tmp_path,
):
    """Schema 71: the inbox table, the tracking columns (live and archive) and the feed's
    auto-track switch; no marathon is tracked and no feed tracks by itself (owner D1, D3)."""
    path = tmp_path / "old70.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE marathon_inbox")
    for column in INBOX_COLUMNS:
        await db.conn.execute(f"ALTER TABLE marathons DROP COLUMN {column}")
        await db.conn.execute(f"ALTER TABLE marathons_archive DROP COLUMN {column}")
    await db.conn.execute("ALTER TABLE marathon_feeds DROP COLUMN auto_track")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "board_channel_id, board_message_id) VALUES (1, 'SS4C', 'https://x', 'oengus', "
        "'ss4lhs26', '2026-09-26', 10, 11)"
    )
    await db.conn.execute(
        "INSERT INTO marathon_feeds(guild_id, source, feed_ref, spotlight_id, name, added_at) "
        "VALUES (1, 'tracker', 'https://tracker.gamesdonequick.com/tracker', 3, 'GDQ', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '70')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert set(INBOX_COLUMNS) <= set(await _columns(again, "marathons"))
        assert set(INBOX_COLUMNS) <= set(await _columns(again, "marathons_archive"))
        assert await _columns(again, "marathon_inbox") == [
            "guild_id",
            "home",
            "channel_id",
            "thread_id",
            "made_at",
        ]
        cur = await again.conn.execute("SELECT * FROM marathons")
        row = await cur.fetchone()
        assert row["name"] == "SS4C" and row["board_message_id"] == 11
        assert all(row[column] is None for column in INBOX_COLUMNS)
        cur = await again.conn.execute("SELECT auto_track FROM marathon_feeds")
        assert (await cur.fetchone())["auto_track"] == 0
    finally:
        await again.close()


async def test_an_inbox_is_one_row_per_guild_and_home(tmp_path):
    db = Database(tmp_path / "inbox.sqlite3")
    await db.connect()
    try:
        sql = (
            "INSERT INTO marathon_inbox(guild_id, home, channel_id, thread_id, made_at) "
            "VALUES (1, ?, 2, ?, 'x')"
        )
        await db.conn.execute(sql, ("on", 3))
        await db.conn.execute(sql, ("shadow", 4))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(sql, ("on", 5))
    finally:
        await db.close()


async def test_a_schema_71_file_gains_the_ping_switch_off_for_every_marathon(tmp_path):
    """Schema 72: marathons.ping_role, live and archive; every existing marathon starts off."""
    path = tmp_path / "old71.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN ping_role")
    await db.conn.execute("ALTER TABLE marathons_archive DROP COLUMN ping_role")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'SS4C', 'https://x', 'oengus', 'ss4lhs26', '2026-09-26')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '71')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert "ping_role" in await _columns(again, "marathons")
        assert "ping_role" in await _columns(again, "marathons_archive")
        cur = await again.conn.execute("SELECT name, ping_role FROM marathons")
        row = await cur.fetchone()
        assert (row["name"], row["ping_role"]) == ("SS4C", 0)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_72_file_gains_the_thread_controls_message_id_empty(tmp_path):
    """Schema 73: marathons.controls_message_id, live and archive; NULL until the tick posts."""
    path = tmp_path / "old72.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN controls_message_id")
    await db.conn.execute("ALTER TABLE marathons_archive DROP COLUMN controls_message_id")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'SS4C', 'https://x', 'oengus', 'ss4lhs26', '2026-09-26')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '72')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert "controls_message_id" in await _columns(again, "marathons")
        assert "controls_message_id" in await _columns(again, "marathons_archive")
        cur = await again.conn.execute("SELECT name, controls_message_id FROM marathons")
        row = await cur.fetchone()
        assert (row["name"], row["controls_message_id"]) == ("SS4C", None)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_73_file_gains_the_runner_post_columns_empty(tmp_path):
    """Schema 74: marathon_runs.post_message_id / post_channel_id / post_pinned, live and
    archive; empty until the tick posts."""
    path = tmp_path / "old73.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("post_message_id", "post_channel_id", "post_pinned"):
        await db.conn.execute(f"ALTER TABLE marathon_runs DROP COLUMN {column}")
        await db.conn.execute(f"ALTER TABLE marathon_runs_archive DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'SS4C', 'https://x', 'oengus', 'ss4lhs26', '2026-09-26')"
    )
    await db.conn.execute(
        "INSERT INTO marathon_runs(marathon_id, external_id, order_no, game, first_seen_at, "
        "last_seen_at) VALUES (1, '6', 6, 'Super Mario Sunshine', '2026-09-26', '2026-09-26')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '73')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        for column in ("post_message_id", "post_channel_id", "post_pinned"):
            assert column in await _columns(again, "marathon_runs")
            assert column in await _columns(again, "marathon_runs_archive")
        cur = await again.conn.execute(
            "SELECT game, post_message_id, post_channel_id, post_pinned FROM marathon_runs"
        )
        row = await cur.fetchone()
        assert tuple(row) == ("Super Mario Sunshine", None, None, 0)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_74_file_gains_the_public_highlight_columns_empty_and_off(tmp_path):
    """Schema 75: marathons.public_highlight (off) and marathon_runs.public_message_id /
    public_channel_id / public_removed, live and archive; an existing marathon stays off."""
    path = tmp_path / "old74.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN public_highlight")
    await db.conn.execute("ALTER TABLE marathons_archive DROP COLUMN public_highlight")
    for column in ("public_message_id", "public_channel_id", "public_removed"):
        await db.conn.execute(f"ALTER TABLE marathon_runs DROP COLUMN {column}")
        await db.conn.execute(f"ALTER TABLE marathon_runs_archive DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'SS4C', 'https://x', 'oengus', 'ss4lhs26', '2026-09-26')"
    )
    await db.conn.execute(
        "INSERT INTO marathon_runs(marathon_id, external_id, order_no, game, first_seen_at, "
        "last_seen_at) VALUES (1, '6', 6, 'Super Mario Sunshine', '2026-09-26', '2026-09-26')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '74')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert "public_highlight" in await _columns(again, "marathons")
        assert "public_highlight" in await _columns(again, "marathons_archive")
        for column in ("public_message_id", "public_channel_id", "public_removed"):
            assert column in await _columns(again, "marathon_runs")
            assert column in await _columns(again, "marathon_runs_archive")
        cur = await again.conn.execute("SELECT name, public_highlight FROM marathons")
        assert tuple(await cur.fetchone()) == ("SS4C", 0)
        cur = await again.conn.execute(
            "SELECT game, public_message_id, public_channel_id, public_removed FROM marathon_runs"
        )
        assert tuple(await cur.fetchone()) == ("Super Mario Sunshine", None, None, 0)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_75_file_gains_the_carry_the_door_columns_off_and_empty(tmp_path):
    """Schema 76: posts.carries_door (off) and posts.door_hash (empty); an existing post keeps
    its words and does not start carrying the front door."""
    path = tmp_path / "old75.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE posts DROP COLUMN carries_door")
    await db.conn.execute("ALTER TABLE posts DROP COLUMN door_hash")
    await db.conn.execute(
        "INSERT INTO posts(guild_id, slug, title, body, pin, updated_at) "
        "VALUES (1, 'welcome', 'Welcome and rules', 'be nice', 0, '2026-09-27')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '75')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert {"carries_door", "door_hash"} <= set(await _columns(again, "posts"))
        cur = await again.conn.execute("SELECT slug, body, pin, carries_door, door_hash FROM posts")
        assert tuple(await cur.fetchone()) == ("welcome", "be nice", 0, 0, None)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_76_file_gains_the_replay_columns_empty(tmp_path):
    """Schema 77: spotlight_sessions.replay_reason / replay_action / replay_cleared, all empty,
    so an open session from before reads as live."""
    path = tmp_path / "old76.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("replay_reason", "replay_action", "replay_cleared"):
        await db.conn.execute(f"ALTER TABLE spotlight_sessions DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO spotlight_sessions(guild_id, spotlight_id, started_at, title, mode) "
        "VALUES (1, 1, '2026-09-27', 'AGDQ', 'on')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '76')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT title, replay_reason, replay_action, replay_cleared FROM spotlight_sessions"
        )
        assert tuple(await cur.fetchone()) == ("AGDQ", None, None, None)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_77_post_carrying_the_door_gains_a_front_door_block(tmp_path):
    """Schema 78: every post with carries_door = 1 gets one `frontdoor` block row, once; the
    column stays and still reads 1, so nothing live loses its door."""
    path = tmp_path / "old77.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE post_blocks")
    await db.conn.execute(
        "INSERT INTO posts(guild_id, slug, title, body, pin, carries_door, updated_at, "
        "updated_by) VALUES (1, 'welcome', 'Welcome and rules', 'be nice', 0, 1, "
        "'2026-09-27', 42), (1, 'hours', 'Hours', '', 1, 0, '2026-09-27', NULL)"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '77')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT posts.slug, kind, position, exclusive, added_by FROM post_blocks "
            "JOIN posts ON posts.id = post_blocks.post_id"
        )
        assert [tuple(row) for row in await cur.fetchall()] == [("welcome", "frontdoor", 0, 1, 42)]
        cur = await again.conn.execute("SELECT slug, carries_door FROM posts ORDER BY id")
        assert [tuple(row) for row in await cur.fetchall()] == [("welcome", 1), ("hours", 0)]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
        await again.conn.execute("DELETE FROM post_blocks")
        await again.conn.commit()
    finally:
        await again.close()

    third = Database(path)
    await third.connect()
    try:
        cur = await third.conn.execute("SELECT COUNT(*) AS n FROM post_blocks")
        assert (await cur.fetchone())["n"] == 0, "the backfill runs once, at 77 -> 78, never again"
    finally:
        await third.close()


async def test_a_schema_77_door_stamp_lands_on_its_new_block_row_too(tmp_path):
    path = tmp_path / "old77stamp.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE post_blocks")
    await db.conn.execute(
        "INSERT INTO posts(guild_id, slug, title, carries_door, door_hash, updated_at) "
        "VALUES (1, 'welcome', 'Welcome and rules', 1, 'door-stamp', '2026-09-27')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '77')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT kind, drawn_hash FROM post_blocks")
        assert [tuple(row) for row in await cur.fetchall()] == [("frontdoor", "door-stamp")]
    finally:
        await again.close()


async def test_a_schema_78_file_gains_drawn_hash_with_the_door_s_stamp_carried_over(tmp_path):
    """Schema 79: each block row keeps its own drawn stamp; the front door's starts as the
    stamp posts.door_hash already held, so the welcome post is not re-edited on upgrade."""
    path = tmp_path / "old78.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE post_blocks")
    await db.conn.execute(
        "CREATE TABLE post_blocks (id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT "
        "NULL, post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE, kind TEXT NOT "
        "NULL, position INTEGER NOT NULL DEFAULT 0, exclusive INTEGER NOT NULL DEFAULT 0, "
        "added_at TEXT NOT NULL, added_by INTEGER, UNIQUE (post_id, kind))"
    )
    await db.conn.execute(
        "INSERT INTO posts(guild_id, slug, title, carries_door, door_hash, updated_at) VALUES "
        "(1, 'welcome', 'Welcome and rules', 1, 'door-stamp', '2026-09-27'), "
        "(1, 'hours', 'Hours', 0, NULL, '2026-09-27')"
    )
    await db.conn.execute(
        "INSERT INTO post_blocks(guild_id, post_id, kind, position, exclusive, added_at) "
        "VALUES (1, 1, 'frontdoor', 0, 1, '2026-09-27')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '78')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT post_id, kind, drawn_hash FROM post_blocks")
        assert [tuple(row) for row in await cur.fetchall()] == [(1, "frontdoor", "door-stamp")]
        cur = await again.conn.execute("SELECT slug, carries_door, door_hash FROM posts")
        assert [tuple(row) for row in await cur.fetchall()] == [
            ("welcome", 1, "door-stamp"),
            ("hours", 0, None),
        ]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_one_exclusive_block_per_guild_is_held_by_the_database_too(tmp_path):
    db = Database(tmp_path / "blocks.sqlite3")
    await db.connect()
    try:
        for slug in ("one", "two"):
            await db.conn.execute(
                "INSERT INTO posts(guild_id, slug, title, updated_at) VALUES (1, ?, ?, 'now')",
                (slug, slug),
            )
        await db.conn.execute(
            "INSERT INTO post_blocks(guild_id, post_id, kind, exclusive, added_at) "
            "VALUES (1, 1, 'frontdoor', 1, 'now')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO post_blocks(guild_id, post_id, kind, exclusive, added_at) "
                "VALUES (1, 2, 'frontdoor', 1, 'now')"
            )
    finally:
        await db.close()


async def test_a_schema_81_file_gains_the_host_switches_and_the_pairing_login(tmp_path):
    """Schema 82: two per-marathon host switches (NULL = follow the setting), the host events'
    ids, and a pairing's Twitch login fix — all NULL for what was already there."""
    path = tmp_path / "old81.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("scan_hosts", "host_events", "host_event_ids"):
        await db.conn.execute(f"ALTER TABLE marathons DROP COLUMN {column}")
        await db.conn.execute(f"ALTER TABLE marathons_archive DROP COLUMN {column}")
    await db.conn.execute("ALTER TABLE marathon_people DROP COLUMN twitch_login")
    await db.conn.execute("ALTER TABLE marathon_people_archive DROP COLUMN twitch_login")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'GDQueer', 'https://x', 'hotfix', 'gdqueer', 'x')"
    )
    await db.conn.execute(
        "INSERT INTO marathon_people(guild_id, marathon_id, runner_name, user_id, added_at) "
        "VALUES (1, 1, 'jr', 125393218408939520, 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '81')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name, scan_hosts, host_events, host_event_ids FROM marathons"
        )
        assert tuple(await cur.fetchone()) == ("GDQueer", None, None, None)
        cur = await again.conn.execute("SELECT runner_name, twitch_login FROM marathon_people")
        assert tuple(await cur.fetchone()) == ("jr", None)
        for table, column in (
            ("marathons_archive", "scan_hosts"),
            ("marathon_people_archive", "twitch_login"),
        ):
            cur = await again.conn.execute(f"PRAGMA table_info({table})")
            assert column in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_82_file_gains_the_host_highlight_bookkeeping(tmp_path):
    """Schema 83: each marathon's host highlights and heads-ups, NULL for what was there."""
    path = tmp_path / "old82.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE marathons DROP COLUMN host_highlight_posts")
    await db.conn.execute("ALTER TABLE marathons_archive DROP COLUMN host_highlight_posts")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "scan_hosts) VALUES (1, 'Hidden Heroes', 'https://x', 'hotfix', 'hh', 'x', 1)"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '82')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name, scan_hosts, host_highlight_posts FROM marathons"
        )
        assert tuple(await cur.fetchone()) == ("Hidden Heroes", 1, None)
        cur = await again.conn.execute("PRAGMA table_info(marathons_archive)")
        assert "host_highlight_posts" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_83_file_gains_the_announcements_switch_and_the_opt_outs(tmp_path):
    """Schema 84: each marathon's Runner/Host announcements switch and opt-outs, NULL for what
    was there (NULL follows marathon_announcements_default, on)."""
    path = tmp_path / "old83.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathons", "marathons_archive"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN announcements")
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN announce_opt_out")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "scan_hosts, host_highlight_posts) VALUES (1, 'Hidden Heroes', 'https://x', 'hotfix', "
        "'hh', 'x', 1, '[]')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '83')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name, scan_hosts, host_highlight_posts, announcements, announce_opt_out "
            "FROM marathons"
        )
        assert tuple(await cur.fetchone()) == ("Hidden Heroes", 1, "[]", None, None)
        cur = await again.conn.execute("PRAGMA table_info(marathons_archive)")
        found = {row["name"] for row in await cur.fetchall()}
        assert {"announcements", "announce_opt_out"} <= found
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_84_file_gains_the_event_schedule_switch_and_what_it_reads(tmp_path):
    """Schema 85: each marathon's Event schedule switch (NULL follows
    marathon_hotfix_overlay_default) and the sheet it was last laid over with (NULL = none)."""
    path = tmp_path / "old84.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathons", "marathons_archive"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN overlay")
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN overlay_sheet")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "announcements) VALUES (1, 'GDQueer', 'https://x', 'gdq_hotfix', 'gdqueer', 'x', 1)"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '84')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name, announcements, overlay, overlay_sheet FROM marathons"
        )
        assert tuple(await cur.fetchone()) == ("GDQueer", 1, None, None)
        cur = await again.conn.execute("PRAGMA table_info(marathons_archive)")
        found = {row["name"] for row in await cur.fetchall()}
        assert {"overlay", "overlay_sheet"} <= found
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_schema_85_file_gains_the_posted_reminders_of_each_run(tmp_path):
    """Schema 86: where each reminder of a run was posted, NULL for every run that was there —
    a mark already sent with nothing remembered is never sent again and never edited."""
    path = tmp_path / "old85.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathon_runs", "marathon_runs_archive"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN reminder_posts")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'GDQueer', 'https://x', 'gdq_hotfix', 'q', 'x')"
    )
    await db.conn.execute(
        "INSERT INTO marathon_runs(marathon_id, external_id, game, reminders_sent, "
        "first_seen_at, last_seen_at) VALUES (1, 'a', 'Spyro', '[15, 120]', 'x', 'x')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '85')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT game, reminders_sent, reminder_posts FROM marathon_runs"
        )
        assert tuple(await cur.fetchone()) == ("Spyro", "[15, 120]", None)
        cur = await again.conn.execute("PRAGMA table_info(marathon_runs_archive)")
        assert "reminder_posts" in {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_file_from_before_move_damping_gains_four_empty_columns_on_each_run(tmp_path):
    """No version step: ADDED_COLUMNS runs at every boot. Empty reads as nothing waiting, so
    the first tick after the deploy edits no post."""
    columns = ("published_at", "published_ends_at", "pending_at", "pending_reads")
    path = tmp_path / "before_damping.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathon_runs", "marathon_runs_archive"):
        for column in columns:
            await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'Fall Fest', 'https://x', 'fastestfurs', 'q', 'x')"
    )
    await db.conn.execute(
        "INSERT INTO marathon_runs(marathon_id, external_id, game, scheduled_at, "
        "first_seen_at, last_seen_at) VALUES (1, '858', 'Kirby', '2026-10-11T14:54:06Z', 'x', 'x')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            f"SELECT game, scheduled_at, {', '.join(columns)} FROM marathon_runs"
        )
        assert tuple(await cur.fetchone()) == (
            "Kirby",
            "2026-10-11T14:54:06Z",
            None,
            None,
            None,
            None,
        )
        cur = await again.conn.execute("PRAGMA table_info(marathon_runs_archive)")
        assert set(columns) <= {row["name"] for row in await cur.fetchall()}
    finally:
        await again.close()


PLACEHOLDER_PINS = (
    112357806396416000,
    213475085145604096,
    165189391583674368,
    1313381494441377844,
    103560267496960000,
    909587042609025034,
    483851858700533761,
    346066999727620097,
    221707047182401536,
)
TONE_COLUMNS = (
    "tone", "how", "settled", "heard", "set_by", "moved_at", "moved_from", "moved_why",
    "fed_since", "avoid", "avoid_left",
)


async def a_schema_86_file(path):
    db = Database(path)
    await db.connect()
    for column in TONE_COLUMNS:
        await db.conn.execute(f"ALTER TABLE chat_voice DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '86')"
    )
    return db


async def test_a_schema_86_file_gains_the_stored_tone_and_keeps_what_each_member_last_heard(
    tmp_path,
):
    """Schema 87: the tone last heard is the stored one; a cookout or an empty row has none."""
    path = tmp_path / "old86.sqlite3"
    db = await a_schema_86_file(path)
    await db.conn.executemany(
        "INSERT INTO chat_voice(guild_id, user_id, trope, turns, since) VALUES (7, ?, ?, ?, ?)",
        [(1, "noir", 5, "2026-10-01T10:00:00+00:00"), (2, "cookout", 0, None), (3, None, 0, None)],
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT user_id, trope, turns, since, tone, how, settled, heard FROM chat_voice "
            "ORDER BY user_id"
        )
        assert [tuple(row) for row in await cur.fetchall()] == [
            (1, "noir", 5, "2026-10-01T10:00:00+00:00", "noir", "rolled", 0, 0),
            (2, "cookout", 0, None, None, None, 0, 0),
            (3, None, 0, None, None, None, 0, 0),
        ]
        cur = await again.conn.execute("PRAGMA table_info(chat_voice)")
        assert set(TONE_COLUMNS) <= {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def test_the_nine_placeholder_pins_become_starting_tones_once_and_no_other_pin_moves(
    tmp_path,
):
    """Schema 87: exactly the nine pins of 2026-10-05 UTC start a tone; the rest stay pinned."""
    path = tmp_path / "pins86.sqlite3"
    db = await a_schema_86_file(path)
    day = "2026-10-05T18:52:10.123456+00:00"
    tones = ("warm", "cozy", "shy", "peppy", "scholar", "noir", "deadpan", "flirty", "dramatic")
    await db.conn.executemany(
        "INSERT INTO chat_voice(guild_id, user_id, trope, turns, since, pinned, pinned_by, "
        "pinned_at) VALUES (7, ?, ?, 3, '2026-10-05T19:00:00+00:00', ?, 42, ?)",
        [(user, tone, tone, day) for user, tone in zip(PLACEHOLDER_PINS, tones, strict=True)],
    )
    await db.conn.executemany(
        "INSERT INTO chat_voice(guild_id, user_id, trope, pinned, pinned_by, pinned_at) "
        "VALUES (7, ?, ?, ?, 42, ?)",
        [
            (500, "warm", "noir", "2026-09-28T09:00:00+00:00"),
            (501, None, "shy", day),
            (PLACEHOLDER_PINS[0] + 1, None, "peppy", "2026-10-06T00:00:01+00:00"),
        ],
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT user_id, tone, how, set_by, moved_at, pinned, pinned_by, pinned_at, since, "
            "turns, trope, settled FROM chat_voice WHERE user_id IN "
            f"({', '.join('?' for _ in PLACEHOLDER_PINS)})",
            PLACEHOLDER_PINS,
        )
        found = {row["user_id"]: tuple(row)[1:] for row in await cur.fetchall()}
        assert found == {
            user: (tone, "set", 42, day, None, None, None, None, 0, tone, 0)
            for user, tone in zip(PLACEHOLDER_PINS, tones, strict=True)
        }
        cur = await again.conn.execute(
            "SELECT user_id, pinned, pinned_at, tone, how FROM chat_voice WHERE user_id NOT IN "
            f"({', '.join('?' for _ in PLACEHOLDER_PINS)}) ORDER BY user_id",
            PLACEHOLDER_PINS,
        )
        assert [tuple(row) for row in await cur.fetchall()] == [
            (500, "noir", "2026-09-28T09:00:00+00:00", "warm", "rolled"),
            (501, "shy", day, None, None),
            (PLACEHOLDER_PINS[0] + 1, "peppy", "2026-10-06T00:00:01+00:00", None, None),
        ]
        await again.conn.execute(
            "UPDATE chat_voice SET pinned = 'noir', pinned_by = 42, pinned_at = ? "
            "WHERE user_id = ?",
            (day, PLACEHOLDER_PINS[0]),
        )
        await again.conn.commit()
    finally:
        await again.close()

    third = Database(path)
    await third.connect()
    try:
        cur = await third.conn.execute(
            "SELECT pinned, tone FROM chat_voice WHERE user_id = ?", (PLACEHOLDER_PINS[0],)
        )
        assert tuple(await cur.fetchone()) == ("noir", "warm")
    finally:
        await third.close()


async def test_a_new_database_stores_no_tone_and_converts_nothing(tmp_path):
    db = Database(tmp_path / "new.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO chat_voice(guild_id, user_id, trope, pinned, pinned_at) "
            "VALUES (7, ?, 'warm', 'warm', '2026-10-05T18:00:00+00:00')",
            (PLACEHOLDER_PINS[0],),
        )
        await db.conn.commit()
        await db._store_the_tones(0)
        await db._store_the_tones(SCHEMA_VERSION)
        cur = await db.conn.execute("SELECT pinned, tone FROM chat_voice")
        assert tuple(await cur.fetchone()) == ("warm", None)
    finally:
        await db.close()


async def test_schema_88_keeps_one_sticky_message_per_channel(tmp_path):
    db = Database(tmp_path / "sticky.sqlite3")
    await db.connect()
    insert = (
        "INSERT INTO sticky_messages(guild_id, channel_id, text, created_at, updated_at) "
        "VALUES (7, ?, 'words', '2026-10-05', '2026-10-05')"
    )
    try:
        await db.conn.execute(insert, (333,))
        await db.conn.execute(insert, (334,))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, (333,))
        cur = await db.conn.execute(
            "SELECT paused, trouble, message_id, reposts FROM sticky_messages WHERE channel_id=333"
        )
        assert tuple(await cur.fetchone()) == (0, None, None, 0)
    finally:
        await db.close()


STRUCTURE_SNAPSHOT_COLUMNS = {
    "id",
    "guild_id",
    "taken_at",
    "source",
    "taken_by",
    "digest",
    "roles",
    "categories",
    "channels",
    "overwrites",
    "checked_at",
    "checks",
    "body",
}
STRUCTURE_LOOK_COLUMNS = {
    "guild_id",
    "last_at",
    "last_day",
    "outcome",
    "reason",
    "attempts",
    "noticed_id",
}


async def structure_columns(db: Database) -> tuple[set[str], set[str]]:
    cur = await db.conn.execute("PRAGMA table_info(structure_snapshots)")
    snapshots = {row["name"] for row in await cur.fetchall()}
    cur = await db.conn.execute("PRAGMA table_info(structure_looks)")
    return snapshots, {row["name"] for row in await cur.fetchall()}


async def test_a_fresh_database_carries_the_two_structure_tables(tmp_path):
    db = Database(tmp_path / "structure.sqlite3")
    await db.connect()
    try:
        assert await structure_columns(db) == (STRUCTURE_SNAPSHOT_COLUMNS, STRUCTURE_LOOK_COLUMNS)
    finally:
        await db.close()


async def test_a_schema_87_file_gains_the_structure_tables_and_loses_nothing(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        await db.conn.execute("DROP TABLE structure_snapshots")
        await db.conn.execute("DROP TABLE structure_looks")
        await db.conn.execute(
            "INSERT INTO birthdays(guild_id, user_id, month, day, source, set_at) "
            "VALUES (7, 900, 10, 5, 'self', '2026-10-05T00:00:00+00:00')"
        )
        await db.conn.execute("UPDATE schema_meta SET value = '87' WHERE key = 'schema_version'")
        await db.conn.commit()
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert await structure_columns(again) == (
            STRUCTURE_SNAPSHOT_COLUMNS,
            STRUCTURE_LOOK_COLUMNS,
        )
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM structure_snapshots")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT user_id FROM birthdays")
        assert [row["user_id"] for row in await cur.fetchall()] == [900]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


PB_TABLES = {
    "pb_matches": {
        "guild_id",
        "user_id",
        "twitch_login",
        "src_user_id",
        "src_name",
        "src_weblink",
        "source",
        "state",
        "state_by",
        "set_by",
        "reason",
        "checked_at",
        "matched_at",
        "baseline_at",
        "looked_at",
        "look_error",
        "last_pb_at",
        "updated_at",
        "opted_out_at",
        "misses",
        "gone_src_user_id",
        "quiet",
    },
    "pb_runs": {
        "guild_id",
        "user_id",
        "slot",
        "run_id",
        "seconds",
        "place",
        "game",
        "category",
        "weblink",
        "verified_at",
        "seen_at",
    },
    "pb_posts": {
        "id",
        "guild_id",
        "user_id",
        "run_id",
        "src_name",
        "game",
        "category",
        "seconds",
        "place",
        "weblink",
        "verified_at",
        "outcome",
        "reason",
        "channel_id",
        "aimed_at",
        "message_id",
        "at",
        "again_of",
    },
    "pb_looks": {
        "guild_id",
        "last_at",
        "last_ok_at",
        "outcome",
        "reason",
        "failures",
        "outage_since",
        "backoff_until",
        "summary_at",
        "looks",
        "found",
    },
}


async def pb_columns(db: Database) -> dict[str, set[str]]:
    found = {}
    for table in PB_TABLES:
        cur = await db.conn.execute(f"PRAGMA table_info({table})")
        found[table] = {row["name"] for row in await cur.fetchall()}
    return found


async def test_a_fresh_database_carries_the_four_pb_feed_tables(tmp_path):
    db = Database(tmp_path / "pb.sqlite3")
    await db.connect()
    try:
        assert await pb_columns(db) == PB_TABLES
        insert = (
            "INSERT INTO pb_matches(guild_id, user_id, src_user_id, state, state_by, updated_at) "
            "VALUES (7, ?, ?, 'matched', 'auto', '2026-10-05')"
        )
        await db.conn.execute(insert, (900, "e8e5v680"))
        await db.conn.execute(insert, (901, None))
        await db.conn.execute(insert, (902, None))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, (903, "e8e5v680"))
        post = (
            "INSERT INTO pb_posts(guild_id, user_id, run_id, seconds, outcome, at) "
            "VALUES (7, 900, ?, 1.5, 'posted', '2026-10-05')"
        )
        await db.conn.execute(post, ("r1",))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(post, ("r1",))
    finally:
        await db.close()


async def test_a_schema_88_file_gains_the_pb_feed_tables_and_loses_nothing(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        for table in PB_TABLES:
            await db.conn.execute(f"DROP TABLE {table}")
        await db.conn.execute(
            "INSERT INTO golive_links(user_id, twitch_login, linked_at) "
            "VALUES (900, 'zfg1', '2026-10-05T00:00:00+00:00')"
        )
        await db.conn.execute(
            "INSERT INTO sticky_messages(guild_id, channel_id, text, created_at, updated_at) "
            "VALUES (7, 333, 'words', '2026-10-05', '2026-10-05')"
        )
        await db.conn.execute(
            "INSERT INTO structure_looks(guild_id, last_at, outcome) "
            "VALUES (7, '2026-10-05', 'saved')"
        )
        await db.conn.execute("UPDATE schema_meta SET value = '88' WHERE key = 'schema_version'")
        await db.conn.commit()
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        before = {row["name"] for row in await cur.fetchall()}
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert await pb_columns(again) == PB_TABLES
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        assert {row["name"] for row in await cur.fetchall()} == before | set(PB_TABLES)
        for table in PB_TABLES:
            cur = await again.conn.execute(f"SELECT COUNT(*) AS n FROM {table}")
            assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT user_id, twitch_login FROM golive_links")
        assert [tuple(row) for row in await cur.fetchall()] == [(900, "zfg1")]
        cur = await again.conn.execute("SELECT channel_id, text FROM sticky_messages")
        assert [tuple(row) for row in await cur.fetchall()] == [(333, "words")]
        cur = await again.conn.execute("SELECT outcome FROM structure_looks")
        assert [row["outcome"] for row in await cur.fetchall()] == ["saved"]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def test_a_looks_table_from_before_the_notice_mark_gains_it_and_keeps_its_row(tmp_path):
    from black_bloc.storage.db import ADDED_COLUMNS

    path = tmp_path / "looks.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        await db.conn.execute("ALTER TABLE structure_looks DROP COLUMN noticed_id")
        await db.conn.execute(
            "INSERT INTO structure_looks(guild_id, last_at, last_day, outcome, attempts) "
            "VALUES (7, '2026-10-05T11:00:00+00:00', '2026-10-05', 'saved', 0)"
        )
        await db.conn.commit()
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert ("structure_looks", "noticed_id", "INTEGER") in ADDED_COLUMNS
        assert (await structure_columns(again))[1] == STRUCTURE_LOOK_COLUMNS
        cur = await again.conn.execute("SELECT last_day, noticed_id FROM structure_looks")
        row = await cur.fetchone()
        assert (row["last_day"], row["noticed_id"]) == ("2026-10-05", None)
    finally:
        await again.close()


PB_ADDED = ("opted_out_at", "misses", "gone_src_user_id", "quiet")


async def test_a_pb_matches_table_from_the_first_build_gains_the_review_columns(tmp_path):
    path = tmp_path / "pb-added.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        for column in PB_ADDED:
            await db.conn.execute(f"ALTER TABLE pb_matches DROP COLUMN {column}")
        await db.conn.execute(
            "INSERT INTO pb_matches(guild_id, user_id, state, state_by, updated_at) "
            "VALUES (1, 2, 'opted_out', 'member', '2026-10-05T00:00:00+00:00'), "
            "(1, 3, 'matched', 'auto', '2026-10-05T00:00:00+00:00')"
        )
        await db.conn.commit()
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        from black_bloc.storage.db import ADDED_COLUMNS

        assert SCHEMA_VERSION == 116
        for column in PB_ADDED:
            assert any(row[:2] == ("pb_matches", column) for row in ADDED_COLUMNS), column
        assert (await pb_columns(again))["pb_matches"] == PB_TABLES["pb_matches"]
        cur = await again.conn.execute(
            "SELECT user_id, opted_out_at, misses FROM pb_matches ORDER BY user_id"
        )
        rows = [tuple(row) for row in await cur.fetchall()]
        assert rows == [(2, "2026-10-05T00:00:00+00:00", 0), (3, None, 0)]
    finally:
        await again.close()


async def test_a_pb_posts_table_from_before_post_again_gains_again_of_and_keeps_its_rows(
    tmp_path,
):
    path = tmp_path / "pb-again.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        await db.conn.execute("ALTER TABLE pb_posts DROP COLUMN again_of")
        await db.conn.execute(
            "INSERT INTO pb_posts(guild_id, user_id, run_id, seconds, outcome, at) "
            "VALUES (1, 2, 'r1', 10.0, 'rehearsed', '2026-10-07T00:00:00+00:00')"
        )
        await db.conn.commit()
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert SCHEMA_VERSION == 116
        assert (await pb_columns(again))["pb_posts"] == PB_TABLES["pb_posts"]
        cur = await again.conn.execute("SELECT run_id, outcome, again_of FROM pb_posts")
        assert [tuple(row) for row in await cur.fetchall()] == [("r1", "rehearsed", None)]
    finally:
        await again.close()


async def test_a_file_from_before_the_announce_overrides_gains_their_four_columns(tmp_path):
    """No schema step: the Host announcements switch (NULL follows
    marathon_host_announcements_default, off), who is written without an @, each run's own
    answers and who a run's highlight names arrive through ADDED_COLUMNS, NULL for what was
    there."""
    path = tmp_path / "before_overrides.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathons", "marathons_archive"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN host_announcements")
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN mention_people")
    for table in ("marathon_runs", "marathon_runs_archive"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN announce_people")
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN public_people")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "announcements, announce_opt_out) VALUES (1, 'Hidden Heroes', 'https://x', 'hotfix', "
        "'hh', 'x', 1, '[8101]')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name, announcements, announce_opt_out, host_announcements, mention_people "
            "FROM marathons"
        )
        assert tuple(await cur.fetchone()) == ("Hidden Heroes", 1, "[8101]", None, None)
        for table, wanted in (
            ("marathons_archive", {"host_announcements", "mention_people"}),
            ("marathon_runs", {"announce_people", "public_people"}),
            ("marathon_runs_archive", {"announce_people", "public_people"}),
        ):
            cur = await again.conn.execute(f"PRAGMA table_info({table})")
            assert wanted <= {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


async def test_a_file_from_before_baf_events_gains_the_answer_the_question_and_the_pings(tmp_path):
    """No schema bump: three nullable marathon columns, added when missing and mirrored to the
    archive. NULL = follow what the bot works out, never asked, no day pinged."""
    path = tmp_path / "before.sqlite3"
    db = Database(path)
    await db.connect()
    columns = ("baf_event", "baf_event_ask", "baf_event_pings")
    for table in ("marathons", "marathons_archive"):
        for column in columns:
            await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "ping_role) VALUES (1, 'Black in a Flash', 'https://x', 'gdq_hotfix', 'q', 'x', 1)"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name, ping_role, baf_event, baf_event_ask, baf_event_pings FROM marathons"
        )
        assert tuple(await cur.fetchone()) == ("Black in a Flash", 1, None, None, None)
        cur = await again.conn.execute("PRAGMA table_info(marathons_archive)")
        assert set(columns) <= {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION)
    finally:
        await again.close()


BRACKET_TABLES = ("tournaments", "tournament_entrants", "tournament_sets")


async def test_a_schema_89_file_gains_the_bracket_tables_and_loses_nothing(tmp_path):
    path = tmp_path / "before-brackets.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        for table in reversed(BRACKET_TABLES):
            await db.conn.execute(f"DROP TABLE {table}")
        await db.conn.execute(
            "INSERT INTO sticky_messages(guild_id, channel_id, text, created_at, updated_at) "
            "VALUES (7, 333, 'words', '2026-10-07', '2026-10-07')"
        )
        await db.conn.execute(
            "INSERT INTO golive_links(user_id, twitch_login, linked_at) "
            "VALUES (900, 'zfg1', '2026-10-07T00:00:00+00:00')"
        )
        await db.conn.execute("UPDATE schema_meta SET value = '89' WHERE key = 'schema_version'")
        await db.conn.commit()
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        before = {row["name"] for row in await cur.fetchall()}
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        assert {row["name"] for row in await cur.fetchall()} == before | set(BRACKET_TABLES)
        cur = await again.conn.execute("SELECT channel_id, text FROM sticky_messages")
        assert [tuple(row) for row in await cur.fetchall()] == [(333, "words")]
        cur = await again.conn.execute("SELECT user_id, twitch_login FROM golive_links")
        assert [tuple(row) for row in await cur.fetchall()] == [(900, "zfg1")]
        cur = await again.conn.execute("PRAGMA table_info(tournaments)")
        columns = {row["name"] for row in await cur.fetchall()}
        assert {
            "third_place",
            "grand_final_reset",
            "swiss_rounds",
            "best_of",
            "best_of_from_round",
            "best_of_finals",
            "entrant_cap",
            "check_in_minutes",
            "confirm_minutes",
            "rules_text",
            "starts_at",
            "state",
            "created_by",
            "to_user_id",
            "source",
            "thread_id",
            "channel_id",
            "message_id",
        } <= columns
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


POOL_COLUMNS = {
    "tournaments": (
        "pools_format",
        "pool_count",
        "advance_per_pool",
        "advance_losers_from",
        "pools_swiss_rounds",
        "pools_best_of",
    ),
    "tournament_sets": ("phase", "pool"),
}


async def test_a_schema_90_file_gains_the_pool_columns_and_loses_nothing(tmp_path):
    path = tmp_path / "before-pools.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        for table, columns in POOL_COLUMNS.items():
            for column in columns:
                await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
        await db.conn.execute(
            "INSERT INTO tournaments(guild_id, name, format, created_by, created_at, updated_at) "
            "VALUES (7, 'Knuck Up', 'double', 1, '2026-10-07', '2026-10-07')"
        )
        await db.conn.execute(
            "INSERT INTO tournament_sets(tournament_id, key, side, round, position, best_of, "
            "state, slot_a, slot_b) VALUES (1, 'W1-1', 'winners', 1, 1, 3, 'ready', 4, 5)"
        )
        await db.conn.execute("UPDATE schema_meta SET value = '90' WHERE key = 'schema_version'")
        await db.conn.commit()
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        before = {row["name"] for row in await cur.fetchall()}
    finally:
        await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        assert {row["name"] for row in await cur.fetchall()} == before
        for table, columns in POOL_COLUMNS.items():
            cur = await again.conn.execute(f"PRAGMA table_info({table})")
            assert set(columns) <= {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute(
            "SELECT name, format, pools_format, pool_count, advance_per_pool, "
            "advance_losers_from, pools_best_of FROM tournaments"
        )
        assert [tuple(row) for row in await cur.fetchall()] == [
            ("Knuck Up", "double", "none", 2, 2, None, 3)
        ]
        cur = await again.conn.execute(
            "SELECT key, slot_a, slot_b, phase, pool FROM tournament_sets"
        )
        assert [tuple(row) for row in await cur.fetchall()] == [("W1-1", 4, 5, None, None)]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


async def test_a_set_key_is_unique_inside_its_tournament_and_a_member_enters_once(tmp_path):
    db = Database(tmp_path / "brackets.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO tournaments(id, guild_id, name, format, created_by, created_at, "
            "updated_at) VALUES (1, 7, 'x', 'single', 1, 'now', 'now')"
        )
        enter = (
            "INSERT INTO tournament_entrants(tournament_id, user_id, name, added_at) "
            "VALUES (1, ?, 'p', 'now')"
        )
        await db.conn.execute(enter, (5,))
        await db.conn.execute(enter, (None,))
        await db.conn.execute(enter, (None,))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(enter, (5,))
        put_set = (
            "INSERT INTO tournament_sets(tournament_id, key, side, round, position, best_of, "
            "state) VALUES (1, 'W1-1', 'winners', 1, 1, 3, 'ready')"
        )
        await db.conn.execute(put_set)
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(put_set)
    finally:
        await db.close()


POINTS_TABLES = {
    "points_runs": (
        "id",
        "guild_id",
        "user_id",
        "game",
        "category",
        "seconds",
        "proof_url",
        "submitted_at",
        "state",
        "decided_by",
        "decided_at",
        "reason",
        "xp",
        "speedpoints",
        "bounty_id",
        "note",
        "ticket_id",
    ),
    "points_bounties": (
        "id",
        "guild_id",
        "name",
        "games",
        "kind",
        "amount",
        "event_id",
        "starts_at",
        "ends_at",
        "created_by",
        "created_at",
        "active",
    ),
}


async def test_a_schema_91_file_gains_the_point_tables_and_loses_nothing(tmp_path):
    path = tmp_path / "before-points.sqlite3"
    db = Database(path)
    await db.connect()
    try:
        for table in POINTS_TABLES:
            await db.conn.execute(f"DROP TABLE {table}")
        await db.conn.execute(
            "INSERT INTO tournaments(guild_id, name, format, created_by, created_at, updated_at) "
            "VALUES (7, 'Knuck Up', 'double', 1, 'now', 'now')"
        )
        await db.conn.execute(
            "INSERT INTO golive_links(user_id, twitch_login, linked_at) "
            "VALUES (900, 'zfg1', '2026-10-09T00:00:00+00:00')"
        )
        await db.conn.execute("UPDATE schema_meta SET value = '91' WHERE key = 'schema_version'")
        await db.conn.commit()
        cur = await db.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        before = {row["name"] for row in await cur.fetchall()}
    finally:
        await db.close()
    assert not set(POINTS_TABLES) & before

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        assert {row["name"] for row in await cur.fetchall()} == before | set(POINTS_TABLES)
        for table, columns in POINTS_TABLES.items():
            cur = await again.conn.execute(f"PRAGMA table_info({table})")
            assert tuple(row["name"] for row in await cur.fetchall()) == columns
        cur = await again.conn.execute("SELECT name, format FROM tournaments")
        assert [tuple(row) for row in await cur.fetchall()] == [("Knuck Up", "double")]
        cur = await again.conn.execute("SELECT user_id, twitch_login FROM golive_links")
        assert [tuple(row) for row in await cur.fetchall()] == [(900, "zfg1")]
        await again.conn.execute(
            "INSERT INTO points_runs(guild_id, user_id, game, seconds, proof_url, submitted_at) "
            "VALUES (7, 21, 'Celeste', 1800, 'https://youtu.be/x', 'now')"
        )
        cur = await again.conn.execute("SELECT state, xp, speedpoints FROM points_runs")
        assert tuple(await cur.fetchone()) == ("pending", 0, 0)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


async def test_a_schema_92_file_gains_a_post_for_its_stickies_and_keeps_every_one(tmp_path):
    """Schema 93 is one nullable column on sticky_messages: a text sticky stays a text sticky."""
    path = tmp_path / "old92.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("ALTER TABLE sticky_messages DROP COLUMN post_id")
    await db.conn.execute(
        "INSERT INTO sticky_messages(guild_id, channel_id, text, message_id, posted_channel_id, "
        "created_at, updated_at) VALUES (1, 5, 'How to submit a run', 99, 5, "
        "'2026-10-05T00:00:00+00:00', '2026-10-05T00:00:00+00:00')"
    )
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '92')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT * FROM sticky_messages WHERE channel_id = 5")
        row = await cur.fetchone()
        assert row["text"] == "How to submit a run" and row["message_id"] == 99
        assert row["post_id"] is None
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        )
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


async def test_a_schema_93_file_gains_the_marathon_log_thread_columns(tmp_path):
    """Schema 94 is two nullable columns on marathons, mirrored on its archive twin."""
    path = tmp_path / "old93.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathons", "marathons_archive"):
        for column in ("log_thread_id", "log_thread_channel_id"):
            await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', '93')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        for table in ("marathons", "marathons_archive"):
            present = await again._table_columns(table)
            assert {"log_thread_id", "log_thread_channel_id"} <= present, table
        cur = await again.conn.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        )
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


async def test_a_file_from_before_the_untracked_alert_gains_one_empty_column(tmp_path):
    """No version step: ADDED_COLUMNS runs at every boot, and the archive twin follows."""
    path = tmp_path / "before_untracked_alert.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathons", "marathons_archive"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN untracked_alert_at")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at) "
        "VALUES (1, 'AGDQ 2027', 'https://x', 'gdq', '74', 'x')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("SELECT name, untracked_alert_at FROM marathons")
        assert tuple(await cur.fetchone()) == ("AGDQ 2027", None)
        cur = await again.conn.execute("PRAGMA table_info(marathons_archive)")
        assert "untracked_alert_at" in [row["name"] for row in await cur.fetchall()]
        assert SCHEMA_VERSION == 116
    finally:
        await again.close()


async def test_a_file_from_before_the_stale_archive_gains_one_empty_clock_column(tmp_path):
    """No version step: ADDED_COLUMNS runs at every boot. An empty clock archives nothing, so a
    marathon already at three failed reads is kept at the first tick after the deploy."""
    path = tmp_path / "before_stale.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("marathons", "marathons_archive"):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN stale_clock_at")
    await db.conn.execute(
        "INSERT INTO marathons(guild_id, name, schedule_url, source, source_ref, added_at, "
        "fetch_failures, last_error) VALUES (1, 'Speed Stuff', 'https://x', 'oengus', 'q', 'x', "
        "3, 'oengus.io answered 401')"
    )
    await db.conn.execute(
        "INSERT INTO marathons_archive(id, guild_id, name, schedule_url, source, source_ref, "
        "added_at, archived_at, archived_why) VALUES (9, 1, 'Old', 'https://y', 'gdq', '1', "
        "'x', 'x', 'staff')"
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT name, fetch_failures, last_error, stale_clock_at FROM marathons"
        )
        assert tuple(await cur.fetchone()) == ("Speed Stuff", 3, "oengus.io answered 401", None)
        cur = await again.conn.execute(
            "SELECT name, archived_why, stale_clock_at FROM marathons_archive"
        )
        assert tuple(await cur.fetchone()) == ("Old", "staff", None)
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def test_a_schema_95_file_gains_the_weekly_question_tables_and_loses_nothing(tmp_path):
    path = tmp_path / "before_questions.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE weekly_questions")
    await db.conn.execute("DROP TABLE weekly_question_slots")
    await db.conn.execute(
        "INSERT INTO marathon_baf_overrides(user_id, by, at) VALUES (5, 6, 'x')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '95' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(weekly_questions)")
        assert {
            "id",
            "guild_id",
            "position",
            "body",
            "status",
            "slot_at",
            "posted_by",
            "channel_id",
            "message_id",
            "added_by",
            "added_at",
            "resolved_at",
        } == {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("PRAGMA table_info(weekly_question_slots)")
        assert {"guild_id", "slot_at", "status", "question_id", "warned_at", "note"} <= {
            row["name"] for row in await cur.fetchall()
        }
        cur = await again.conn.execute("SELECT user_id FROM marathon_baf_overrides")
        assert [row["user_id"] for row in await cur.fetchall()] == [5]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def test_one_slot_row_per_server_and_week(tmp_path):
    db = Database(tmp_path / "slots.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO weekly_question_slots(guild_id, slot_at, seen_at) VALUES (1, 's', 'x')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(
                "INSERT INTO weekly_question_slots(guild_id, slot_at, seen_at) "
                "VALUES (1, 's', 'y')"
            )
    finally:
        await db.close()


async def test_a_schema_96_file_gains_the_baf_run_tables_and_loses_nothing(tmp_path):
    path = tmp_path / "before_runs.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("baf_runs", "baf_run_edits", "baf_series"):
        await db.conn.execute(f"DROP TABLE {table}")
    await db.conn.execute(
        "INSERT INTO weekly_questions(guild_id, position, body, added_at) VALUES (1, 1, 'q', 'x')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '96' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute("PRAGMA table_info(baf_runs)")
        assert {
            "id",
            "guild_id",
            "how",
            "event_name",
            "event_source",
            "event_ref",
            "run_ref",
            "started_at",
            "game",
            "category",
            "runners_text",
            "people",
            "note",
            "added_by",
            "added_at",
            "edited_by",
            "edited_at",
        } == {row["name"] for row in await cur.fetchall()}
        cur = await again.conn.execute("PRAGMA table_info(baf_run_edits)")
        assert {"guild_id", "marathon_id", "external_id", "field", "value", "excluded"} <= {
            row["name"] for row in await cur.fetchall()
        }
        cur = await again.conn.execute("PRAGMA table_info(baf_series)")
        assert {"guild_id", "game_key", "series", "genre", "developer", "by", "at"} == {
            row["name"] for row in await cur.fetchall()
        }
        cur = await again.conn.execute("SELECT body FROM weekly_questions")
        assert [row["body"] for row in await cur.fetchall()] == ["q"]
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
    finally:
        await again.close()


async def test_a_schema_98_file_gains_genre_and_keeps_every_series_row(tmp_path):
    path = tmp_path / "before_genre.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE baf_series")
    await db.conn.execute(
        "CREATE TABLE baf_series (guild_id INTEGER NOT NULL, game_key TEXT NOT NULL, "
        "series TEXT NOT NULL, by INTEGER, at TEXT NOT NULL, PRIMARY KEY (guild_id, game_key))"
    )
    await db.conn.execute(
        "INSERT INTO baf_series(guild_id, game_key, series, by, at) "
        "VALUES (1, 'celeste', 'Celeste', 5, 'x'), (1, 'super metroid', 'Metroid', NULL, 'y')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '98' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute(
                "SELECT game_key, series, genre, by, at FROM baf_series ORDER BY game_key"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("celeste", "Celeste", "", 5, "x"),
                ("super metroid", "Metroid", "", None, "y"),
            ]
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_a_schema_99_file_gains_developer_and_keeps_every_series_and_genre(tmp_path):
    path = tmp_path / "before_developer.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE baf_series")
    await db.conn.execute(
        "CREATE TABLE baf_series (guild_id INTEGER NOT NULL, game_key TEXT NOT NULL, "
        "series TEXT NOT NULL, genre TEXT NOT NULL DEFAULT '', by INTEGER, at TEXT NOT NULL, "
        "PRIMARY KEY (guild_id, game_key))"
    )
    await db.conn.execute(
        "INSERT INTO baf_series(guild_id, game_key, series, genre, by, at) "
        "VALUES (1, 'celeste', 'Celeste', '2D platformer', 5, 'x'), "
        "(1, 'hades', '', 'Action roguelike', NULL, 'y')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '99' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute(
                "SELECT game_key, series, genre, developer, by, at FROM baf_series "
                "ORDER BY game_key"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("celeste", "Celeste", "2D platformer", "", 5, "x"),
                ("hades", "", "Action roguelike", "", None, "y"),
            ]
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_one_imported_row_per_source_run_and_hand_rows_never_collide(tmp_path):
    db = Database(tmp_path / "runs.sqlite3")
    await db.connect()
    try:
        insert = (
            "INSERT INTO baf_runs(guild_id, how, event_source, event_ref, run_ref, game, added_at) "
            "VALUES (1, ?, ?, ?, ?, 'g', 'x')"
        )
        await db.conn.execute(insert, ("imported", "gdq", "50", "7"))
        await db.conn.execute(insert, ("hand", None, None, None))
        await db.conn.execute(insert, ("hand", None, None, None))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, ("imported", "gdq", "50", "7"))
    finally:
        await db.close()


async def test_a_schema_100_file_gains_the_bluesky_tables_and_loses_nothing(tmp_path):
    path = tmp_path / "before_bluesky.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ("bluesky_posts", "bluesky_reads"):
        await db.conn.execute(f"DROP TABLE {table}")
    await db.conn.execute(
        "INSERT INTO weekly_questions(guild_id, position, body, added_at) VALUES (1, 1, 'q', 'x')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '100' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute("PRAGMA table_info(bluesky_posts)")
            assert {
                "guild_id",
                "uri",
                "cid",
                "kind",
                "author_handle",
                "indexed_at",
                "text",
                "status",
                "channel_id",
                "message_id",
                "seen_at",
                "posted_at",
            } == {row["name"] for row in await cur.fetchall()}
            cur = await again.conn.execute("PRAGMA table_info(bluesky_reads)")
            assert {"guild_id", "last_read_at", "last_ok_at", "failures", "last_error"} == {
                row["name"] for row in await cur.fetchall()
            }
            cur = await again.conn.execute("SELECT body FROM weekly_questions")
            assert [row["body"] for row in await cur.fetchall()] == ["q"]
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_a_schema_101_file_gains_the_ninja_marks_table_and_loses_nothing(tmp_path):
    path = tmp_path / "before_ninja.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE ninja_marks")
    await db.conn.execute(
        "INSERT INTO weekly_questions(guild_id, position, body, added_at) VALUES (1, 1, 'q', 'x')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '101' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute("PRAGMA table_info(ninja_marks)")
            assert {
                "id",
                "guild_id",
                "user_id",
                "channel_id",
                "emoji",
                "posts_left",
                "until",
                "made_by",
                "made_at",
                "ended_at",
                "ended_because",
            } == {row["name"] for row in await cur.fetchall()}
            cur = await again.conn.execute("SELECT body FROM weekly_questions")
            assert [row["body"] for row in await cur.fetchall()] == ["q"]
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_one_active_ninja_mark_per_member_and_channel_is_the_databases_rule(tmp_path):
    db = Database(tmp_path / "ninja.sqlite3")
    await db.connect()
    try:
        insert = (
            "INSERT INTO ninja_marks(guild_id, user_id, channel_id, emoji, made_at, ended_at) "
            "VALUES (1, 2, 3, 'x', 'now', ?)"
        )
        await db.conn.execute(insert, ("then",))
        await db.conn.execute(insert, (None,))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, (None,))
    finally:
        await db.close()


async def test_a_schema_102_file_gains_bracket_kinds_and_votes_and_loses_nothing(tmp_path):
    path = tmp_path / "before_kinds.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE tournament_votes")
    for table, column in (
        ("tournaments", "kind"),
        ("tournaments", "decide_by"),
        ("tournaments", "vote_minutes"),
        ("tournament_sets", "vote_opens_at"),
        ("tournament_sets", "vote_closes_at"),
        ("tournament_sets", "vote_closed_at"),
    ):
        await db.conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO tournaments(id, guild_id, name, format, state, created_by, created_at, "
        "updated_at) VALUES (5, 1, 'Knuck Up', 'double', 'running', 7, 'x', 'y')"
    )
    await db.conn.execute(
        "INSERT INTO tournament_sets(tournament_id, key, side, round, position, best_of, state, "
        "score_a, score_b) VALUES (5, 'W1-1', 'winners', 1, 1, 3, 'complete', 2, 1)"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '102' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute(
                "SELECT name, format, state, kind, decide_by, vote_minutes FROM tournaments"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("Knuck Up", "double", "running", "fighters", None, None)
            ]
            cur = await again.conn.execute(
                "SELECT key, state, score_a, score_b, vote_opens_at, vote_closes_at, "
                "vote_closed_at FROM tournament_sets"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("W1-1", "complete", 2, 1, None, None, None)
            ]
            cur = await again.conn.execute("PRAGMA table_info(tournament_votes)")
            assert {"id", "tournament_id", "key", "user_id", "slot", "at"} == {
                row["name"] for row in await cur.fetchall()
            }
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_one_vote_per_member_and_set_is_the_databases_rule(tmp_path):
    db = Database(tmp_path / "votes.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO tournaments(id, guild_id, name, format, created_by, created_at, "
            "updated_at) VALUES (1, 1, 'Candy', 'single', 7, 'x', 'y')"
        )
        insert = (
            "INSERT INTO tournament_votes(tournament_id, key, user_id, slot, at) "
            "VALUES (1, 'W1-1', 9, ?, 'now')"
        )
        await db.conn.execute(insert, ("a",))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, ("b",))
    finally:
        await db.close()


async def test_a_schema_103_file_gains_sports_names_and_entrant_ext_ids_and_loses_nothing(
    tmp_path,
):
    path = tmp_path / "before_sports.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE sports_names")
    for column in ("ext_source", "ext_id", "short"):
        await db.conn.execute(f"ALTER TABLE tournament_entrants DROP COLUMN {column}")
    await db.conn.execute(
        "INSERT INTO tournaments(id, guild_id, name, format, state, kind, created_by, "
        "created_at, updated_at) VALUES (5, 1, 'Candy', 'single', 'running', 'list', 7, 'x', 'y')"
    )
    await db.conn.execute(
        "INSERT INTO tournament_entrants(tournament_id, name, seed, added_at) "
        "VALUES (5, 'Snickers', 1, 'z')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '103' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute(
                "SELECT name, seed, ext_source, ext_id, short FROM tournament_entrants"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("Snickers", 1, None, None, None)
            ]
            cur = await again.conn.execute("SELECT name, kind, state FROM tournaments")
            assert [tuple(row) for row in await cur.fetchall()] == [("Candy", "list", "running")]
            cur = await again.conn.execute("PRAGMA table_info(sports_names)")
            assert {
                "id",
                "kind",
                "league",
                "source",
                "ext_id",
                "name",
                "short",
                "aliases",
                "team_ext_id",
                "updated_at",
            } == {row["name"] for row in await cur.fetchall()}
            cur = await again.conn.execute("PRAGMA index_list(sports_names)")
            assert {"sports_names_one_each", "sports_names_by_name"} <= {
                row["name"] for row in await cur.fetchall()
            }
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_one_name_per_source_kind_league_and_id_is_the_databases_rule(tmp_path):
    db = Database(tmp_path / "names.sqlite3")
    await db.connect()
    try:
        insert = (
            "INSERT INTO sports_names(kind, league, source, ext_id, name, updated_at) "
            "VALUES ('team', 'nba', 'espn', '2', ?, 'now')"
        )
        await db.conn.execute(insert, ("Boston Celtics",))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, ("Celtics",))
    finally:
        await db.close()


async def test_a_schema_104_file_gains_the_sports_live_columns_and_loses_nothing(tmp_path):
    path = tmp_path / "before_live.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("league", "season", "feed_ok_at", "feed_failed_at", "feed_failures"):
        await db.conn.execute(f"ALTER TABLE tournaments DROP COLUMN {column}")
    await db.conn.execute("ALTER TABLE tournaments DROP COLUMN feed_error")
    for column in ("source_key", "scheduled_at", "live_status", "period_words", "decided_by"):
        await db.conn.execute(f"ALTER TABLE tournament_sets DROP COLUMN {column}")
    await db.conn.execute("ALTER TABLE tournament_sets DROP COLUMN held")
    await db.conn.execute(
        "INSERT INTO tournaments(id, guild_id, name, format, state, kind, created_by, "
        "created_at, updated_at) VALUES (6, 1, 'Evo', 'double', 'running', 'fighters', 7, 'x', "
        "'y')"
    )
    await db.conn.execute(
        "INSERT INTO tournament_sets(tournament_id, key, side, round, position, best_of, state, "
        "score_a, score_b) VALUES (6, 'W1-1', 'winners', 1, 1, 3, 'complete', 2, 1)"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '104' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute(
                "SELECT name, source, league, season, feed_failures, feed_error FROM tournaments"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("Evo", "own", None, None, 0, None)
            ]
            cur = await again.conn.execute(
                "SELECT key, state, score_a, score_b, source_key, scheduled_at, live_status, "
                "period_words, decided_by, held FROM tournament_sets"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("W1-1", "complete", 2, 1, None, None, None, None, None, 0)
            ]
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_a_schema_105_file_gains_the_picks_tables_and_columns_and_loses_nothing(tmp_path):
    path = tmp_path / "before_picks.sqlite3"
    db = Database(path)
    await db.connect()
    for column in ("picks_lock_at", "picks_points", "picks_on", "picks_locked_at"):
        await db.conn.execute(f"ALTER TABLE tournaments DROP COLUMN {column}")
    await db.conn.execute("DROP TABLE tournament_picks")
    await db.conn.execute("DROP TABLE tournament_sheets")
    await db.conn.execute(
        "INSERT INTO tournaments(id, guild_id, name, format, state, kind, league, created_by, "
        "created_at, updated_at) VALUES (8, 1, 'March', 'single', 'running', 'sports', 'ncaam', "
        "7, 'x', 'y')"
    )
    await db.conn.execute(
        "INSERT INTO tournament_sets(tournament_id, key, side, round, position, best_of, state, "
        "score_a, score_b, live_status) VALUES (8, 'W1-1', 'winners', 1, 1, 1, 'complete', 78, "
        "71, 'final')"
    )
    await db.conn.execute("UPDATE schema_meta SET value = '105' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    for _ in range(2):
        again = Database(path)
        await again.connect()
        try:
            cur = await again.conn.execute(
                "SELECT name, kind, league, picks_lock_at, picks_points, picks_on, "
                "picks_locked_at FROM tournaments"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("March", "sports", "ncaam", None, None, 1, None)
            ]
            cur = await again.conn.execute(
                "SELECT key, state, score_a, score_b, live_status FROM tournament_sets"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [
                ("W1-1", "complete", 78, 71, "final")
            ]
            await again.conn.execute(
                "INSERT OR IGNORE INTO tournament_picks(tournament_id, user_id, key, pick, at) "
                "VALUES (8, 5, 'W1-1', 3, 'z')"
            )
            await again.conn.execute(
                "INSERT OR IGNORE INTO tournament_sheets(tournament_id, user_id, updated_at) "
                "VALUES (8, 5, 'z')"
            )
            cur = await again.conn.execute("SELECT COUNT(*) AS n FROM tournament_picks")
            assert (await cur.fetchone())["n"] == 1
            cur = await again.conn.execute(
                "SELECT points, correct, possible, rank FROM tournament_sheets"
            )
            assert [tuple(row) for row in await cur.fetchall()] == [(0, 0, 0, None)]
            cur = await again.conn.execute(
                "SELECT value FROM schema_meta WHERE key='schema_version'"
            )
            assert (await cur.fetchone())["value"] == str(SCHEMA_VERSION) == "116"
        finally:
            await again.close()


async def test_one_pick_per_member_and_set_and_one_sheet_per_member_are_the_databases_rule(
    tmp_path,
):
    db = Database(tmp_path / "picks.sqlite3")
    await db.connect()
    try:
        await db.conn.execute(
            "INSERT INTO tournaments(id, guild_id, name, format, state, created_by, created_at, "
            "updated_at) VALUES (9, 1, 'B', 'single', 'draft', 7, 'x', 'y')"
        )
        insert = (
            "INSERT INTO tournament_picks(tournament_id, user_id, key, pick, at) "
            "VALUES (9, 5, 'W1-1', ?, 'z')"
        )
        await db.conn.execute(insert, (1,))
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(insert, (2,))
        sheet = (
            "INSERT INTO tournament_sheets(tournament_id, user_id, updated_at) "
            "VALUES (9, 5, 'z')"
        )
        await db.conn.execute(sheet)
        with pytest.raises(sqlite3.IntegrityError):
            await db.conn.execute(sheet)
    finally:
        await db.close()


async def test_schema_110_gives_an_older_file_the_waits_table_with_one_open_wait_per_pair(tmp_path):
    path = tmp_path / "live-older.sqlite3"
    db = await shaped_like_live_108(path)
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        insert = (
            "INSERT INTO timed_role_waits(guild_id, user_id, role_id, until, set_at, state) "
            "VALUES (1, 5, 9, '2099-01-01T00:00:00+00:00', '2026-11-14T00:00:00+00:00', ?)"
        )
        await again.conn.execute(insert, ("waiting",))
        await again.conn.execute(insert, ("removed",))
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(insert, ("waiting",))
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


ROLE_AUDIT_TABLES = (
    "role_audit_runs",
    "role_audit_run_rows",
    "role_audit_confirms",
    "role_audit_removals",
    "role_audit_keeps",
    "role_audit_announced",
    "role_audit_days",
)


async def test_schema_111_gives_a_fresh_file_the_role_audit_tables(tmp_path):
    db = Database(tmp_path / "fresh.sqlite3")
    await db.connect()
    try:
        for table in ROLE_AUDIT_TABLES:
            assert await db._table_columns(table), table
    finally:
        await db.close()


async def test_schema_111_gives_a_schema_110_file_the_role_audit_tables_and_one_row_per_take(
    tmp_path,
):
    path = tmp_path / "at-110.sqlite3"
    db = Database(path)
    await db.connect()
    for table in ROLE_AUDIT_TABLES:
        await db.conn.execute(f"DROP TABLE {table}")
    await db.conn.execute("UPDATE schema_meta SET value = '110' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        for table in ROLE_AUDIT_TABLES:
            assert await again._table_columns(table), table
        insert = (
            "INSERT INTO role_audit_removals(confirm_id, run_id, guild_id, user_id, role_id, how, "
            "removed_at) VALUES (?, 3, 1, 5, 9, 'plain', '2026-11-29T00:00:00+00:00')"
        )
        await again.conn.execute(insert, (1,))
        with pytest.raises(sqlite3.IntegrityError):
            await again.conn.execute(insert, (2,))
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


async def test_schema_112_gives_a_schema_111_file_the_role_audit_seed_marks(tmp_path):
    path = tmp_path / "at-111.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute("DROP TABLE role_audit_seeds")
    await db.conn.execute("UPDATE schema_meta SET value = '111' WHERE key = 'schema_version'")
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert await again._table_columns("role_audit_seeds") == {
            "guild_id",
            "seeded_at",
            "copied",
        }
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


@pytest.mark.parametrize("stamped", ["112", "113"])
async def test_schema_114_gives_an_older_file_the_baf_names_and_keeps_its_pairings(
    tmp_path, stamped
):
    path = tmp_path / f"at-{stamped}.sqlite3"
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO marathon_people(guild_id, marathon_id, runner_name, user_id, added_at) "
        "VALUES (1, NULL, 'casey', 5, '2026-12-01T00:00:00+00:00')"
    )
    await db.conn.execute("DROP TABLE marathon_baf_names")
    if stamped == "112":
        await db.conn.execute("ALTER TABLE tournament_sets DROP COLUMN told")
    await db.conn.execute(
        "UPDATE schema_meta SET value = ? WHERE key = 'schema_version'", (stamped,)
    )
    await db.conn.commit()
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        assert await again._table_columns("marathon_baf_names") == {
            "id",
            "guild_id",
            "runner_name",
            "added_by",
            "added_at",
            "removed_at",
            "removed_by",
        }
        assert "told" in await again._table_columns("tournament_sets")
        cur = await again.conn.execute("SELECT runner_name, user_id FROM marathon_people")
        assert [tuple(row) for row in await cur.fetchall()] == [("casey", 5)]
        cur = await again.conn.execute("SELECT COUNT(*) AS n FROM marathon_baf_names")
        assert (await cur.fetchone())["n"] == 0
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


MEMBER_KEY = "role_audit_member_role_ids"
RETIRED_MEMBER_KEY = "marathon_member_role_ids"


async def at_schema_114_with(path, canonical, retired, guild=1):
    db = Database(path)
    await db.connect()
    for key, value in ((MEMBER_KEY, canonical), (RETIRED_MEMBER_KEY, retired)):
        if value is not None:
            await db.conn.execute(
                "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) "
                "VALUES (?, ?, ?, 7, '2026-12-01T00:00:00+00:00')",
                (guild, key, value),
            )
    await stamped_114(db)
    await db.close()


async def stamped_114(db):
    await db.conn.execute("UPDATE schema_meta SET value = '114' WHERE key = 'schema_version'")
    await db.conn.execute("DELETE FROM schema_meta WHERE key = 'member_roles_folded'")
    await db.conn.commit()


async def member_settings(db):
    cur = await db.conn.execute("SELECT guild_id, key, value FROM settings ORDER BY key")
    return {row["key"]: row["value"] for row in await cur.fetchall()}


@pytest.mark.parametrize(
    ("canonical", "retired", "wanted"),
    [
        (None, "[11]", "[11]"),
        ("[11]", None, "[11]"),
        ("[11, 12]", "[13, 11]", "[11, 12, 13]"),
        ("[11]", "[11]", "[11]"),
        ("[]", "[11]", "[11]"),
        ("[11]", "[]", "[11]"),
        (None, "[]", None),
        (None, None, None),
    ],
)
async def test_schema_115_copies_the_marathon_member_key_in_and_116_drops_it(
    tmp_path, canonical, retired, wanted
):
    path = tmp_path / "members.sqlite3"
    await at_schema_114_with(path, canonical, retired)

    again = Database(path)
    await again.connect()
    try:
        stored = await member_settings(again)
        assert RETIRED_MEMBER_KEY not in stored
        assert stored.get(MEMBER_KEY) == wanted
        cur = await again.conn.execute("SELECT value FROM schema_meta WHERE key='schema_version'")
        assert (await cur.fetchone())["value"] == "116"
    finally:
        await again.close()


async def test_a_backup_from_before_v291_keeps_its_member_roles_on_the_one_key(tmp_path):
    path = tmp_path / "restored.sqlite3"
    await at_schema_114_with(path, None, "[11, 12]")

    again = Database(path)
    await again.connect()
    try:
        assert await member_settings(again) == {MEMBER_KEY: "[11, 12]"}
        cur = await again.conn.execute(
            "SELECT 1 FROM schema_meta WHERE key = 'member_roles_folded'"
        )
        assert await cur.fetchone() is not None
    finally:
        await again.close()


async def a_file_at(path, version, *, folded):
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) VALUES "
        "(1, ?, '[11]', 7, 'x'), (1, ?, '[99]', 7, 'x')",
        (MEMBER_KEY, RETIRED_MEMBER_KEY),
    )
    await db.conn.execute(
        "UPDATE schema_meta SET value = ? WHERE key = 'schema_version'", (str(version),)
    )
    if not folded:
        await db.conn.execute("DELETE FROM schema_meta WHERE key = 'member_roles_folded'")
    await db.conn.commit()
    await db.close()


async def test_a_v291_file_loses_the_retired_row_and_its_member_roles_stay(tmp_path):
    path = tmp_path / "v291.sqlite3"
    await a_file_at(path, 115, folded=True)

    again = Database(path)
    await again.connect()
    try:
        assert await member_settings(again) == {MEMBER_KEY: "[11]"}
    finally:
        await again.close()


async def test_schema_116_never_drops_the_retired_row_before_the_fold_has_copied_it(tmp_path):
    path = tmp_path / "unfolded.sqlite3"
    await a_file_at(path, 115, folded=False)

    again = Database(path)
    await again.connect()
    try:
        assert await member_settings(again) == {MEMBER_KEY: "[11]", RETIRED_MEMBER_KEY: "[99]"}
    finally:
        await again.close()


async def test_schema_115_folds_once_and_a_retired_row_written_later_is_dropped_unread(tmp_path):
    path = tmp_path / "once.sqlite3"
    await at_schema_114_with(path, None, "[11]")
    first = Database(path)
    await first.connect()
    await first.conn.execute("UPDATE settings SET value = '[]' WHERE key = ?", (MEMBER_KEY,))
    await first.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) "
        "VALUES (1, ?, '[99]', 7, 'x')",
        (RETIRED_MEMBER_KEY,),
    )
    await first.conn.execute("UPDATE schema_meta SET value = '115' WHERE key = 'schema_version'")
    await first.conn.commit()
    await first.close()

    again = Database(path)
    await again.connect()
    try:
        assert await member_settings(again) == {MEMBER_KEY: "[]"}
    finally:
        await again.close()


async def test_schema_115_keeps_each_guilds_member_roles_apart(tmp_path):
    path = tmp_path / "guilds.sqlite3"
    await at_schema_114_with(path, None, "[11]", guild=1)
    db = Database(path)
    await db.connect()
    await db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) VALUES "
        "(2, ?, '[21]', 7, 'x'), (2, ?, '[22]', 7, 'x')",
        (MEMBER_KEY, RETIRED_MEMBER_KEY),
    )
    await stamped_114(db)
    await db.close()

    again = Database(path)
    await again.connect()
    try:
        cur = await again.conn.execute(
            "SELECT guild_id, value FROM settings WHERE key = ? ORDER BY guild_id", (MEMBER_KEY,)
        )
        assert [tuple(row) for row in await cur.fetchall()] == [(1, "[11]"), (2, "[21, 22]")]
        cur = await again.conn.execute(
            "SELECT COUNT(*) AS n FROM settings WHERE key = ?", (RETIRED_MEMBER_KEY,)
        )
        assert (await cur.fetchone())["n"] == 0
    finally:
        await again.close()


async def test_schema_115_copies_once_even_after_a_rollback_stamps_the_file_114(tmp_path):
    path = tmp_path / "rollback.sqlite3"
    await at_schema_114_with(path, None, "[11]")
    first = Database(path)
    await first.connect()
    await first.conn.execute("UPDATE settings SET value = '[12]' WHERE key = ?", (MEMBER_KEY,))
    await first.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) "
        "VALUES (1, ?, '[11, 13]', 7, 'x')",
        (RETIRED_MEMBER_KEY,),
    )
    await first.conn.execute("UPDATE schema_meta SET value = '114' WHERE key = 'schema_version'")
    await first.conn.commit()
    await first.close()

    again = Database(path)
    await again.connect()
    try:
        assert await member_settings(again) == {MEMBER_KEY: "[12]"}
    finally:
        await again.close()


async def test_the_settings_store_reads_the_folded_member_roles_after_a_restore(
    tmp_path, monkeypatch
):
    from black_bloc.config import load_settings
    from black_bloc.settings_store import SettingsStore

    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    path = tmp_path / "load.sqlite3"
    await at_schema_114_with(path, None, "[11]")
    db = Database(path)
    await db.connect()
    try:
        store = SettingsStore(db, load_settings(_env_file=None, test_mode=False))
        await store.load()
        assert store.get(1, MEMBER_KEY) == [11]
        assert RETIRED_MEMBER_KEY not in await member_settings(db)
    finally:
        await db.close()
