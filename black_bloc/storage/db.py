from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiosqlite

log = logging.getLogger(__name__)

SCHEMA_VERSION = 116

APPLICATION_FORMS_COLUMNS = """    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id          INTEGER NOT NULL,
    name              TEXT    NOT NULL,
    title             TEXT    NOT NULL,
    description       TEXT,
    role_id           INTEGER,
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
    UNIQUE (guild_id, name)"""

APPLICATION_FORMS_LOOSENED = "application_forms_loosened"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS schema_meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    guild_id   INTEGER NOT NULL,
    key        TEXT    NOT NULL,
    value      TEXT    NOT NULL,
    updated_by INTEGER,
    updated_at TEXT    NOT NULL,
    PRIMARY KEY (guild_id, key)
);

CREATE TABLE IF NOT EXISTS action_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    at         TEXT    NOT NULL,
    kind       TEXT    NOT NULL,
    actor_id   INTEGER,
    target_id  INTEGER,
    reason     TEXT,
    details    TEXT
);

CREATE TABLE IF NOT EXISTS role_menus (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    name        TEXT    NOT NULL,
    title       TEXT    NOT NULL,
    description TEXT,
    mode        TEXT    NOT NULL DEFAULT 'multiple',
    message_id  INTEGER,
    channel_id  INTEGER,
    approval     INTEGER NOT NULL DEFAULT 0,
    expires_days INTEGER,
    retry_days   INTEGER NOT NULL DEFAULT 7,
    ends_source      TEXT    NOT NULL DEFAULT 'none',
    ends_marathon_id INTEGER,
    buffer_days      INTEGER,
    ends_at          TEXT,
    ends_told_at     TEXT,
    ends_set_by      INTEGER,
    ends_set_at      TEXT,
    ended_at         TEXT,
    end_passes       INTEGER NOT NULL DEFAULT 0,
    end_members      INTEGER NOT NULL DEFAULT 0,
    end_failures     TEXT,
    ends_held_at     TEXT,
    UNIQUE (guild_id, name)
);

CREATE TABLE IF NOT EXISTS role_requests (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id     INTEGER NOT NULL,
    menu_id      INTEGER NOT NULL,
    user_id      INTEGER NOT NULL,
    role_id      INTEGER NOT NULL,
    requested_at TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'pending',
    decided_by   INTEGER,
    decided_at   TEXT,
    deny_reason  TEXT,
    message_id   INTEGER,
    channel_id   INTEGER
);

CREATE UNIQUE INDEX IF NOT EXISTS role_requests_one_open
    ON role_requests(menu_id, user_id, role_id) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS role_requests_by_status
    ON role_requests(guild_id, status, id);

CREATE TABLE IF NOT EXISTS role_grants (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id       INTEGER NOT NULL,
    user_id        INTEGER NOT NULL,
    role_id        INTEGER NOT NULL,
    source         TEXT    NOT NULL,
    granted_by     INTEGER,
    granted_at     TEXT    NOT NULL,
    expires_at     TEXT,
    removed_at     TEXT,
    removed_reason TEXT,
    menu_id        INTEGER
);

CREATE INDEX IF NOT EXISTS role_grants_due ON role_grants(expires_at, removed_at);
CREATE INDEX IF NOT EXISTS role_grants_by_member ON role_grants(guild_id, user_id, role_id);

CREATE TABLE IF NOT EXISTS role_menu_options (
    menu_id  INTEGER NOT NULL REFERENCES role_menus(id) ON DELETE CASCADE,
    role_id  INTEGER NOT NULL,
    label    TEXT    NOT NULL,
    emoji    TEXT,
    position INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (menu_id, role_id)
);

CREATE TABLE IF NOT EXISTS timed_roles (
    guild_id INTEGER NOT NULL,
    role_id  INTEGER NOT NULL,
    label    TEXT    NOT NULL,
    emoji    TEXT,
    position INTEGER NOT NULL DEFAULT 0,
    added_by INTEGER,
    added_at TEXT    NOT NULL,
    PRIMARY KEY (guild_id, role_id)
);

CREATE TABLE IF NOT EXISTS timed_role_prompts (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id         INTEGER NOT NULL,
    user_id          INTEGER NOT NULL,
    role_ids         TEXT    NOT NULL,
    added_by         INTEGER,
    audit            TEXT    NOT NULL,
    channel_id       INTEGER,
    message_id       INTEGER,
    posted_at        TEXT    NOT NULL,
    attached_menu_id INTEGER,
    attached_by      INTEGER,
    attached_at      TEXT
);
CREATE INDEX IF NOT EXISTS timed_role_prompts_by_member
    ON timed_role_prompts(guild_id, user_id, attached_at);

CREATE TABLE IF NOT EXISTS timed_role_waits (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id          INTEGER NOT NULL,
    user_id           INTEGER NOT NULL,
    role_id           INTEGER NOT NULL,
    prompt_id         INTEGER,
    assigner_id       INTEGER,
    until             TEXT    NOT NULL,
    set_by            INTEGER,
    set_at            TEXT    NOT NULL,
    stage             INTEGER NOT NULL DEFAULT 0,
    reminded_at       TEXT,
    state             TEXT    NOT NULL DEFAULT 'waiting',
    ended_at          TEXT,
    ended_by          INTEGER,
    menu_id           INTEGER,
    notice_channel_id INTEGER,
    notice_message_id INTEGER,
    remove_failures   INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS timed_role_waits_one_open
    ON timed_role_waits(guild_id, user_id, role_id) WHERE state = 'waiting';
CREATE INDEX IF NOT EXISTS timed_role_waits_by_state ON timed_role_waits(guild_id, state, until);

CREATE TABLE IF NOT EXISTS role_audit_runs (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER NOT NULL,
    ran_at   TEXT    NOT NULL,
    ran_by   INTEGER,
    source   TEXT    NOT NULL,
    people   INTEGER NOT NULL DEFAULT 0,
    roles    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS role_audit_runs_by_guild ON role_audit_runs(guild_id, id);

CREATE TABLE IF NOT EXISTS role_audit_run_rows (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id   INTEGER NOT NULL,
    guild_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    name     TEXT,
    role_id  INTEGER NOT NULL,
    verdict  TEXT    NOT NULL,
    why      TEXT,
    how      TEXT,
    UNIQUE (run_id, user_id, role_id)
);

CREATE TABLE IF NOT EXISTS role_audit_confirms (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id          INTEGER NOT NULL,
    run_id            INTEGER NOT NULL,
    confirmed_by      INTEGER,
    confirmed_at      TEXT    NOT NULL,
    via               TEXT,
    people            INTEGER NOT NULL DEFAULT 0,
    roles             INTEGER NOT NULL DEFAULT 0,
    notice_channel_id INTEGER,
    notice_message_id INTEGER,
    reverted_at       TEXT,
    reverted_by       INTEGER
);
CREATE INDEX IF NOT EXISTS role_audit_confirms_by_guild ON role_audit_confirms(guild_id, id);

CREATE TABLE IF NOT EXISTS role_audit_removals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    confirm_id  INTEGER NOT NULL,
    run_id      INTEGER NOT NULL,
    guild_id    INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    role_id     INTEGER NOT NULL,
    how         TEXT    NOT NULL,
    grants      TEXT,
    removed_at  TEXT    NOT NULL,
    removed_by  INTEGER,
    returned    TEXT,
    returned_at TEXT,
    UNIQUE (run_id, user_id, role_id)
);
CREATE INDEX IF NOT EXISTS role_audit_removals_by_confirm ON role_audit_removals(confirm_id);

CREATE TABLE IF NOT EXISTS role_audit_keeps (
    guild_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    reason   TEXT,
    kept_by  INTEGER,
    kept_at  TEXT    NOT NULL,
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS role_audit_announced (
    guild_id     INTEGER NOT NULL,
    user_id      INTEGER NOT NULL,
    announced_at TEXT    NOT NULL,
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS role_audit_days (
    guild_id INTEGER PRIMARY KEY,
    last_day TEXT    NOT NULL,
    ran_at   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS role_audit_seeds (
    guild_id  INTEGER PRIMARY KEY,
    seeded_at TEXT    NOT NULL,
    copied    TEXT
);

CREATE TABLE IF NOT EXISTS golive_links (
    user_id        INTEGER PRIMARY KEY,
    twitch_login   TEXT    NOT NULL,
    twitch_user_id TEXT,
    linked_at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS golive_optout (
    user_id INTEGER PRIMARY KEY,
    at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS golive_sessions (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id              INTEGER NOT NULL,
    user_id               INTEGER NOT NULL,
    source                TEXT    NOT NULL,
    url                   TEXT,
    game                  TEXT,
    title                 TEXT,
    platform              TEXT,
    started_at            TEXT    NOT NULL,
    ended_at              TEXT,
    announced_message_id  INTEGER,
    mode                  TEXT    NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS golive_open_session
    ON golive_sessions(guild_id, user_id) WHERE ended_at IS NULL;

CREATE TABLE IF NOT EXISTS golive_fan_roles (
    guild_id     INTEGER NOT NULL,
    user_id      INTEGER,
    role_id      INTEGER NOT NULL,
    created_at   TEXT    NOT NULL,
    created_by   INTEGER,
    unworn_since TEXT,
    spotlight_id INTEGER
);

CREATE UNIQUE INDEX IF NOT EXISTS golive_fan_roles_one_member
    ON golive_fan_roles(guild_id, user_id) WHERE user_id IS NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS golive_fan_roles_one_spotlight
    ON golive_fan_roles(guild_id, spotlight_id) WHERE spotlight_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS streamers (
    guild_id      INTEGER NOT NULL,
    user_id       INTEGER NOT NULL,
    first_live_at TEXT    NOT NULL,
    last_live_at  TEXT    NOT NULL,
    live_count    INTEGER NOT NULL DEFAULT 1,
    platform      TEXT,
    login         TEXT,
    listed        INTEGER NOT NULL DEFAULT 1,
    hidden_by     INTEGER,
    hidden_at     TEXT,
    PRIMARY KEY (guild_id, user_id)
);

CREATE INDEX IF NOT EXISTS streamers_by_last_live
    ON streamers(guild_id, listed, last_live_at);

CREATE TABLE IF NOT EXISTS youtube_links (
    user_id     INTEGER PRIMARY KEY,
    channel_id  TEXT    NOT NULL,
    handle      TEXT,
    title       TEXT,
    linked_at   TEXT    NOT NULL,
    etag        TEXT,
    seeded      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS youtube_videos (
    video_id             TEXT PRIMARY KEY,
    user_id              INTEGER NOT NULL,
    channel_id           TEXT    NOT NULL,
    title                TEXT,
    published_at         TEXT    NOT NULL,
    seen_at              TEXT    NOT NULL,
    kind                 TEXT    NOT NULL DEFAULT 'video',
    announced_at         TEXT,
    announced_message_id INTEGER,
    mode                 TEXT
);

CREATE INDEX IF NOT EXISTS youtube_videos_user ON youtube_videos(user_id, published_at);

CREATE TABLE IF NOT EXISTS tempvoice_channels (
    channel_id       INTEGER PRIMARY KEY,
    guild_id         INTEGER NOT NULL,
    owner_id         INTEGER NOT NULL,
    creator_id       INTEGER NOT NULL,
    created_at       TEXT    NOT NULL,
    panel_message_id INTEGER,
    panel_channel_id INTEGER
);

CREATE TABLE IF NOT EXISTS tempvoice_prefs (
    user_id       INTEGER PRIMARY KEY,
    name          TEXT,
    user_limit    INTEGER,
    locked        INTEGER DEFAULT 0,
    hidden        INTEGER DEFAULT 0,
    bitrate       INTEGER,
    region        TEXT,
    permitted_ids TEXT,
    banned_ids    TEXT
);

CREATE TABLE IF NOT EXISTS honeypot_hits (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    message_id INTEGER,
    content    TEXT,
    at         TEXT    NOT NULL,
    mode       TEXT    NOT NULL,
    action     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS user_timezones (
    user_id INTEGER PRIMARY KEY,
    tz      TEXT NOT NULL,
    set_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id           INTEGER NOT NULL,
    requester_id       INTEGER NOT NULL,
    title              TEXT    NOT NULL,
    description        TEXT,
    location           TEXT,
    where_kind         TEXT,
    where_channel_id   INTEGER,
    starts_at          TEXT    NOT NULL,
    ends_at            TEXT,
    status             TEXT    NOT NULL DEFAULT 'pending',
    review_channel_id  INTEGER,
    review_message_id  INTEGER,
    scheduled_event_id INTEGER,
    announce_message_id INTEGER,
    decided_by         INTEGER,
    decided_at         TEXT,
    deny_reason        TEXT,
    created_at         TEXT    NOT NULL,
    moved_to           TEXT,
    review_kind        TEXT
);

CREATE INDEX IF NOT EXISTS events_by_status ON events(guild_id, status, starts_at);

CREATE TABLE IF NOT EXISTS birthdays (
    user_id           INTEGER PRIMARY KEY,
    guild_id          INTEGER NOT NULL,
    month             INTEGER NOT NULL,
    day               INTEGER NOT NULL,
    year              INTEGER,
    opted_in          INTEGER NOT NULL DEFAULT 1,
    source            TEXT    NOT NULL,
    set_at            TEXT    NOT NULL,
    last_announced_on TEXT,
    role_added        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS modmail_tickets (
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
    log_message_id INTEGER,
    card_message_id INTEGER,
    practice       INTEGER NOT NULL DEFAULT 0,
    source         TEXT    NOT NULL DEFAULT 'dm',
    opened_by      INTEGER,
    moved_to       TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS modmail_open_ticket
    ON modmail_tickets(guild_id, user_id) WHERE status = 'open';

CREATE TABLE IF NOT EXISTS modmail_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id   INTEGER NOT NULL REFERENCES modmail_tickets(id),
    at          TEXT    NOT NULL,
    author_id   INTEGER NOT NULL,
    direction   TEXT    NOT NULL,
    anonymous   INTEGER NOT NULL DEFAULT 0,
    content     TEXT,
    attachments TEXT
);

CREATE INDEX IF NOT EXISTS modmail_messages_by_ticket ON modmail_messages(ticket_id, id);

CREATE TABLE IF NOT EXISTS modmail_blocks (
    user_id INTEGER PRIMARY KEY,
    by      INTEGER,
    reason  TEXT,
    at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS modmail_snippets (
    name    TEXT PRIMARY KEY,
    content TEXT NOT NULL,
    by      INTEGER,
    at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mod_cases (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id       INTEGER NOT NULL,
    user_id        INTEGER,
    kind           TEXT    NOT NULL,
    moderator_id   INTEGER,
    reason         TEXT,
    duration_s     INTEGER,
    at             TEXT    NOT NULL,
    mode           TEXT    NOT NULL,
    applied        INTEGER NOT NULL,
    log_message_id INTEGER,
    note           TEXT,
    note_by        INTEGER,
    note_at        TEXT,
    voided_at      TEXT,
    voided_by      INTEGER,
    void_reason    TEXT
);

CREATE INDEX IF NOT EXISTS mod_cases_by_user ON mod_cases(guild_id, user_id, id);
CREATE INDEX IF NOT EXISTS mod_cases_by_kind ON mod_cases(guild_id, kind, at);

CREATE TABLE IF NOT EXISTS polls (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id          INTEGER NOT NULL,
    creator_id        INTEGER NOT NULL,
    question          TEXT    NOT NULL,
    kind              TEXT    NOT NULL DEFAULT 'single',
    surface           TEXT    NOT NULL DEFAULT 'native',
    multi             INTEGER NOT NULL DEFAULT 0,
    anonymous         INTEGER NOT NULL DEFAULT 0,
    results           TEXT    NOT NULL DEFAULT 'live',
    hours             INTEGER NOT NULL DEFAULT 24,
    auto_thread       INTEGER NOT NULL DEFAULT 0,
    channel_id        INTEGER,
    message_id        INTEGER,
    shadow_message_id INTEGER,
    thread_id         INTEGER,
    ping_role_id      INTEGER,
    status            TEXT    NOT NULL DEFAULT 'draft',
    opens_at          TEXT,
    closes_at         TEXT,
    reminded_at       TEXT,
    closed_at         TEXT,
    archived_at       TEXT,
    total_votes       INTEGER,
    recurrence        TEXT,
    recur_at          TEXT,
    recur_tz          TEXT,
    recur_next_at     TEXT,
    schedule_id       INTEGER,
    review_channel_id INTEGER,
    review_message_id INTEGER,
    decided_by        INTEGER,
    decided_at        TEXT,
    deny_reason       TEXT,
    vote_scheme       TEXT,
    created_at        TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS polls_by_status ON polls(guild_id, status, closes_at);

CREATE TABLE IF NOT EXISTS poll_options (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    poll_id     INTEGER NOT NULL,
    position    INTEGER NOT NULL,
    answer_id   INTEGER,
    label       TEXT    NOT NULL,
    emoji       TEXT,
    value       TEXT,
    final_votes INTEGER
);

CREATE UNIQUE INDEX IF NOT EXISTS poll_options_slot ON poll_options(poll_id, position);

CREATE TABLE IF NOT EXISTS poll_votes (
    poll_id   INTEGER NOT NULL,
    option_id INTEGER,
    user_id   INTEGER NOT NULL,
    answer    TEXT,
    at        TEXT    NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS poll_votes_one ON poll_votes(poll_id, option_id, user_id);

CREATE TABLE IF NOT EXISTS poll_results (
    poll_id         INTEGER PRIMARY KEY,
    closed_at       TEXT    NOT NULL,
    total_votes     INTEGER NOT NULL DEFAULT 0,
    winner_position INTEGER,
    counts          TEXT    NOT NULL,
    votes_dropped   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS poll_drafts (
    guild_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    payload  TEXT    NOT NULL,
    saved_at TEXT    NOT NULL,
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS chat_intents (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    name       TEXT    NOT NULL,
    triggers   TEXT    NOT NULL DEFAULT '[]',
    kind       TEXT    NOT NULL DEFAULT 'canned'
               CHECK (kind IN ('canned', 'data', 'route')),
    enabled    INTEGER NOT NULL DEFAULT 1,
    sort       INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER,
    updated_at TEXT    NOT NULL,
    UNIQUE (guild_id, name)
);

CREATE TABLE IF NOT EXISTS chat_lines (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    intent_id  INTEGER NOT NULL REFERENCES chat_intents(id) ON DELETE CASCADE,
    text       TEXT    NOT NULL,
    slot       TEXT    NOT NULL DEFAULT 'filled'
               CHECK (slot IN ('filled', 'empty', 'attendee')),
    enabled    INTEGER NOT NULL DEFAULT 1,
    created_by INTEGER,
    updated_at TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS chat_lines_by_intent ON chat_lines(intent_id, id);

CREATE TABLE IF NOT EXISTS knowledge_sections (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    title      TEXT    NOT NULL,
    body       TEXT    NOT NULL,
    source     TEXT    NOT NULL DEFAULT 'staff'
               CHECK (source IN ('staff', 'server')),
    tag        TEXT,
    updated_at TEXT    NOT NULL,
    updated_by INTEGER
);

CREATE INDEX IF NOT EXISTS knowledge_sections_by_source
    ON knowledge_sections(guild_id, source, id);

CREATE UNIQUE INDEX IF NOT EXISTS knowledge_sections_one_title
    ON knowledge_sections(guild_id, source, title);

CREATE TABLE IF NOT EXISTS personality_tropes (
    name       TEXT    PRIMARY KEY,
    label      TEXT    NOT NULL,
    voice      TEXT    NOT NULL,
    neighbours TEXT    NOT NULL DEFAULT '[]',
    enabled    INTEGER NOT NULL DEFAULT 1,
    sort       INTEGER NOT NULL DEFAULT 0,
    source     TEXT    NOT NULL DEFAULT 'gabi',
    updated_at TEXT    NOT NULL,
    updated_by INTEGER,
    voice_edited_by INTEGER,
    voice_edited_at TEXT
);

CREATE TABLE IF NOT EXISTS chat_window (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER,
    channel_id INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    at         TEXT    NOT NULL,
    speaker    TEXT    NOT NULL CHECK (speaker IN ('member', 'bot')),
    content    TEXT    NOT NULL,
    tier       TEXT
);

CREATE INDEX IF NOT EXISTS chat_window_by_place ON chat_window(channel_id, user_id, id);
CREATE INDEX IF NOT EXISTS chat_window_by_age ON chat_window(at);

CREATE TABLE IF NOT EXISTS chat_profiles (
    user_id    INTEGER NOT NULL,
    guild_id   INTEGER NOT NULL,
    call_me    TEXT,
    notes      TEXT    NOT NULL DEFAULT '[]',
    threads    TEXT    NOT NULL DEFAULT '[]',
    turns_seen INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL,
    updated_at TEXT    NOT NULL,
    PRIMARY KEY (user_id, guild_id)
);

CREATE INDEX IF NOT EXISTS chat_profiles_by_age ON chat_profiles(updated_at);

CREATE TABLE IF NOT EXISTS chat_memory_optout (
    user_id  INTEGER NOT NULL,
    guild_id INTEGER NOT NULL,
    at       TEXT    NOT NULL,
    PRIMARY KEY (user_id, guild_id)
);

CREATE TABLE IF NOT EXISTS llm_ledger (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    at                 TEXT    NOT NULL,
    guild_id           INTEGER,
    user_id            INTEGER,
    turn               TEXT    NOT NULL,
    provider           TEXT    NOT NULL,
    model              TEXT    NOT NULL,
    tier               TEXT    NOT NULL,
    outcome            TEXT    NOT NULL DEFAULT 'ok'
                       CHECK (outcome IN ('ok', 'error')),
    input_tokens       INTEGER NOT NULL DEFAULT 0,
    output_tokens      INTEGER NOT NULL DEFAULT 0,
    cache_read_tokens  INTEGER NOT NULL DEFAULT 0,
    cache_write_tokens INTEGER NOT NULL DEFAULT 0,
    cost_microdollars  INTEGER NOT NULL DEFAULT 0,
    trope              TEXT
);

CREATE INDEX IF NOT EXISTS llm_ledger_by_at ON llm_ledger(at);
CREATE INDEX IF NOT EXISTS llm_ledger_by_person ON llm_ledger(user_id, at);

CREATE TABLE IF NOT EXISTS requests (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id       INTEGER NOT NULL,
    user_id        INTEGER NOT NULL,
    what           TEXT    NOT NULL,
    why            TEXT    NOT NULL,
    due_on         TEXT,
    status         TEXT    NOT NULL DEFAULT 'open',
    priority       INTEGER,
    held_from      TEXT,
    built          TEXT,
    how_to_test    TEXT,
    ready_by       INTEGER,
    sent_back_reason TEXT,
    check_asked_by INTEGER,
    check_asked_at TEXT,
    assignee_id    INTEGER,
    notes          TEXT,
    created_at     TEXT    NOT NULL,
    decided_by     INTEGER,
    decided_at     TEXT,
    decline_reason TEXT,
    done_at        TEXT,
    message_id     INTEGER,
    thread_id      INTEGER,
    source         TEXT    NOT NULL DEFAULT 'panel',
    moved_to       TEXT
);

CREATE INDEX IF NOT EXISTS requests_by_status ON requests(guild_id, status, id);

CREATE TABLE IF NOT EXISTS request_comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE,
    author_id  INTEGER NOT NULL,
    text       TEXT    NOT NULL,
    at         TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS request_comments_by_request ON request_comments(request_id, id);

CREATE TABLE IF NOT EXISTS sessions (
    id         TEXT    PRIMARY KEY,
    user_id    INTEGER NOT NULL,
    created_at TEXT    NOT NULL,
    expires_at TEXT    NOT NULL,
    revoked_at TEXT
);

CREATE INDEX IF NOT EXISTS sessions_by_user ON sessions(user_id, created_at);

CREATE TABLE IF NOT EXISTS raid_trains (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id           INTEGER NOT NULL,
    organizer_id       INTEGER NOT NULL,
    title              TEXT    NOT NULL,
    description        TEXT,
    starts_at          TEXT    NOT NULL,
    slot_minutes       INTEGER NOT NULL,
    slot_count         INTEGER NOT NULL,
    status             TEXT    NOT NULL DEFAULT 'open',
    channel_id         INTEGER,
    lineup_message_id  INTEGER,
    thread_id          INTEGER,
    scheduled_event_id INTEGER,
    cancel_reason      TEXT,
    event_id           INTEGER,
    created_at         TEXT    NOT NULL,
    updated_at         TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS raid_trains_by_status ON raid_trains(guild_id, status, starts_at);

CREATE TABLE IF NOT EXISTS raid_slots (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    train_id       INTEGER NOT NULL REFERENCES raid_trains(id) ON DELETE CASCADE,
    position       INTEGER NOT NULL,
    starts_at      TEXT    NOT NULL,
    ends_at        TEXT    NOT NULL,
    user_id        INTEGER,
    twitch_login   TEXT,
    claimed_at     TEXT,
    assigned_by    INTEGER,
    locked         INTEGER NOT NULL DEFAULT 0,
    reminded_at    TEXT,
    checked_in_at  TEXT,
    live_posted_at TEXT,
    UNIQUE (train_id, position)
);

CREATE INDEX IF NOT EXISTS raid_slots_due ON raid_slots(starts_at, reminded_at);
CREATE INDEX IF NOT EXISTS raid_slots_by_member ON raid_slots(user_id, starts_at);
CREATE TABLE IF NOT EXISTS application_forms (
{APPLICATION_FORMS_COLUMNS}
);

CREATE TABLE IF NOT EXISTS application_questions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    form_id     INTEGER NOT NULL REFERENCES application_forms(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    label       TEXT    NOT NULL,
    style       TEXT    NOT NULL DEFAULT 'short',
    required    INTEGER NOT NULL DEFAULT 1,
    placeholder TEXT,
    UNIQUE (form_id, position)
);

CREATE TABLE IF NOT EXISTS applications (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id        INTEGER NOT NULL,
    form_id         INTEGER NOT NULL,
    user_id         INTEGER NOT NULL,
    answers         TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'pending',
    submitted_at    TEXT    NOT NULL,
    decided_by      INTEGER,
    decided_at      TEXT,
    deny_reason     TEXT,
    grant_id        INTEGER,
    card_channel_id INTEGER,
    card_message_id INTEGER
);

CREATE UNIQUE INDEX IF NOT EXISTS applications_one_open
    ON applications(form_id, user_id) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS applications_by_status
    ON applications(guild_id, status, id);

CREATE TABLE IF NOT EXISTS selftest_runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    started_at  TEXT    NOT NULL,
    finished_at TEXT,
    ok          INTEGER NOT NULL DEFAULT 0,
    failed      INTEGER NOT NULL DEFAULT 0,
    posted      INTEGER NOT NULL DEFAULT 0,
    purged_at   TEXT,
    via         TEXT    NOT NULL,
    actor_id    INTEGER,
    keep_minutes INTEGER
);

CREATE INDEX IF NOT EXISTS selftest_runs_by_guild
    ON selftest_runs(guild_id, id);

CREATE TABLE IF NOT EXISTS selftest_messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id     INTEGER NOT NULL,
    guild_id   INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    posted_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS selftest_messages_by_run
    ON selftest_messages(run_id, id);

CREATE INDEX IF NOT EXISTS action_log_by_kind
    ON action_log(guild_id, kind, id);

CREATE TABLE IF NOT EXISTS guides (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    slug       TEXT    NOT NULL,
    title      TEXT    NOT NULL,
    goal       TEXT    NOT NULL,
    audience   TEXT    NOT NULL DEFAULT 'member'
               CHECK (audience IN ('member', 'staff')),
    feature    TEXT    NOT NULL,
    command    TEXT,
    sort       INTEGER NOT NULL DEFAULT 0,
    published  INTEGER NOT NULL DEFAULT 1,
    seed_hash  TEXT,
    updated_at TEXT    NOT NULL,
    updated_by INTEGER,
    UNIQUE (guild_id, slug)
);

CREATE INDEX IF NOT EXISTS guides_by_command ON guides(guild_id, command, audience);
CREATE INDEX IF NOT EXISTS guides_by_guild ON guides(guild_id, sort, id);

CREATE TABLE IF NOT EXISTS guide_steps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guide_id    INTEGER NOT NULL REFERENCES guides(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,
    do_text     TEXT    NOT NULL,
    expect_text TEXT,
    media_id    INTEGER,
    seed_do     TEXT,
    seed_expect TEXT
);

CREATE INDEX IF NOT EXISTS guide_steps_by_guide ON guide_steps(guide_id, position, id);

CREATE TABLE IF NOT EXISTS guide_faults (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    guide_id INTEGER NOT NULL REFERENCES guides(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    symptom  TEXT    NOT NULL,
    answer   TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS guide_faults_by_guide ON guide_faults(guide_id, position, id);

CREATE TABLE IF NOT EXISTS guide_facts (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    guide_id INTEGER NOT NULL REFERENCES guides(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    kind     TEXT    NOT NULL CHECK (kind IN ('setting', 'probe')),
    ref      TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS guide_facts_by_guide ON guide_facts(guide_id, position, id);

CREATE TABLE IF NOT EXISTS guide_media (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id     INTEGER NOT NULL,
    guide_id     INTEGER NOT NULL REFERENCES guides(id) ON DELETE CASCADE,
    step_id      INTEGER,
    file         TEXT    NOT NULL,
    sha256       TEXT    NOT NULL,
    width        INTEGER,
    height       INTEGER,
    bytes        INTEGER NOT NULL DEFAULT 0,
    source       TEXT    NOT NULL DEFAULT 'capture'
                 CHECK (source IN ('capture', 'mock')),
    surface      TEXT    NOT NULL DEFAULT 'discord'
                 CHECK (surface IN ('discord', 'website')),
    shot_release TEXT,
    shot_by      INTEGER,
    shot_at      TEXT    NOT NULL,
    caption      TEXT,
    stale        INTEGER NOT NULL DEFAULT 0,
    stale_since  TEXT
);

CREATE INDEX IF NOT EXISTS guide_media_by_guide ON guide_media(guide_id, id);
CREATE INDEX IF NOT EXISTS guide_media_stale ON guide_media(guild_id, stale, id);

CREATE TABLE IF NOT EXISTS guide_releases (
    release          TEXT PRIMARY KEY,
    "commit"         TEXT,
    shipped_at       TEXT NOT NULL,
    changed_features TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS posts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    slug        TEXT    NOT NULL,
    title       TEXT    NOT NULL,
    channel_id  INTEGER,
    body        TEXT    NOT NULL DEFAULT '',
    style       TEXT    NOT NULL DEFAULT 'plain'
                CHECK (style IN ('plain', 'embed')),
    pin         INTEGER NOT NULL DEFAULT 1,
    message_id  INTEGER,
    shadow_message_id INTEGER,
    carries_door INTEGER NOT NULL DEFAULT 0,
    door_hash   TEXT,
    posted_hash TEXT,
    posted_at   TEXT,
    posted_by   INTEGER,
    seed_hash   TEXT,
    updated_at  TEXT    NOT NULL,
    updated_by  INTEGER,
    UNIQUE (guild_id, slug)
);

CREATE INDEX IF NOT EXISTS posts_by_guild ON posts(guild_id, id);

CREATE TABLE IF NOT EXISTS post_versions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    post_id    INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    n          INTEGER NOT NULL,
    title      TEXT    NOT NULL,
    body       TEXT    NOT NULL DEFAULT '',
    style      TEXT    NOT NULL DEFAULT 'plain'
               CHECK (style IN ('plain', 'embed')),
    channel_id INTEGER,
    pin        INTEGER NOT NULL DEFAULT 1,
    saved_at   TEXT    NOT NULL,
    saved_by   INTEGER,
    via        TEXT    NOT NULL DEFAULT 'discord',
    because    TEXT    NOT NULL DEFAULT 'saved',
    UNIQUE (post_id, n)
);

CREATE INDEX IF NOT EXISTS post_versions_by_post ON post_versions(post_id, n);

CREATE TABLE IF NOT EXISTS post_blocks (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id  INTEGER NOT NULL,
    post_id   INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
    kind      TEXT    NOT NULL,
    position  INTEGER NOT NULL DEFAULT 0,
    exclusive INTEGER NOT NULL DEFAULT 0,
    added_at  TEXT    NOT NULL,
    added_by  INTEGER,
    drawn_hash TEXT,
    UNIQUE (post_id, kind)
);

CREATE INDEX IF NOT EXISTS post_blocks_by_post ON post_blocks(post_id, position);
CREATE UNIQUE INDEX IF NOT EXISTS post_blocks_one_holder
    ON post_blocks(guild_id, kind) WHERE exclusive = 1;

CREATE TABLE IF NOT EXISTS meetings (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id         INTEGER NOT NULL,
    channel_id       INTEGER NOT NULL,
    started_by       INTEGER NOT NULL,
    started_at       TEXT    NOT NULL,
    ended_at         TEXT,
    ended_reason     TEXT,
    notes            TEXT,
    notes_channel_id INTEGER,
    notes_message_id INTEGER,
    status           TEXT    NOT NULL DEFAULT 'recording'
                     CHECK (status IN ('recording', 'writing', 'done', 'failed'))
);

CREATE UNIQUE INDEX IF NOT EXISTS meetings_one_open
    ON meetings(guild_id) WHERE ended_at IS NULL;
CREATE INDEX IF NOT EXISTS meetings_by_guild ON meetings(guild_id, id);

CREATE TABLE IF NOT EXISTS meeting_lines (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    meeting_id INTEGER NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
    speaker_id INTEGER NOT NULL,
    speaker    TEXT    NOT NULL,
    started_at TEXT    NOT NULL,
    text       TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS meeting_lines_by_meeting
    ON meeting_lines(meeting_id, started_at, id);

CREATE TABLE IF NOT EXISTS spotlight_channels (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id       INTEGER NOT NULL,
    twitch_login   TEXT    NOT NULL,
    twitch_user_id TEXT,
    display_name   TEXT,
    note           TEXT,
    added_by       INTEGER,
    added_at       TEXT    NOT NULL,
    starts_at      TEXT,
    expires_at     TEXT,
    bump_hours     INTEGER,
    pin            INTEGER NOT NULL DEFAULT 1,
    event_id       INTEGER,
    spotlight          INTEGER NOT NULL DEFAULT 1,
    announce           INTEGER NOT NULL DEFAULT 1,
    youtube_channel_id TEXT,
    youtube_handle     TEXT,
    ping_mode          TEXT    NOT NULL DEFAULT 'always',
    UNIQUE (guild_id, twitch_login)
);

CREATE TABLE IF NOT EXISTS spotlight_sessions (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id             INTEGER NOT NULL,
    spotlight_id         INTEGER NOT NULL,
    started_at           TEXT    NOT NULL,
    ended_at             TEXT,
    title                TEXT,
    game                 TEXT,
    game_id              TEXT,
    url                  TEXT,
    mode                 TEXT    NOT NULL,
    announced_message_id INTEGER,
    last_bump_at         TEXT,
    bump_count           INTEGER NOT NULL DEFAULT 0,
    pinging_last         INTEGER,
    replay_reason        TEXT,
    replay_action        TEXT,
    replay_cleared       TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS spotlight_open_session
    ON spotlight_sessions(spotlight_id) WHERE ended_at IS NULL;

CREATE INDEX IF NOT EXISTS spotlight_sessions_by_guild
    ON spotlight_sessions(guild_id, id);

CREATE TABLE IF NOT EXISTS spotlight_bumps (
    session_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    at         TEXT    NOT NULL,
    PRIMARY KEY (session_id, message_id)
);

CREATE TABLE IF NOT EXISTS spotlight_ping_windows (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id     INTEGER NOT NULL,
    spotlight_id INTEGER NOT NULL,
    starts_at    TEXT    NOT NULL,
    ends_at      TEXT    NOT NULL,
    note         TEXT,
    source       TEXT    NOT NULL DEFAULT 'staff',
    source_id    INTEGER,
    added_by     INTEGER,
    added_at     TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS spotlight_ping_windows_by_channel
    ON spotlight_ping_windows(spotlight_id, starts_at);

CREATE TABLE IF NOT EXISTS channel_notes (
    guild_id   INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    note       TEXT    NOT NULL,
    set_by     INTEGER,
    set_at     TEXT    NOT NULL,
    PRIMARY KEY (guild_id, channel_id)
);

CREATE TABLE IF NOT EXISTS chat_voice (
    guild_id   INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    trope      TEXT,
    turns      INTEGER NOT NULL DEFAULT 0,
    since      TEXT,
    pinned     TEXT,
    pinned_by  INTEGER,
    pinned_at  TEXT,
    tone       TEXT,
    how        TEXT,
    settled    INTEGER NOT NULL DEFAULT 0,
    heard      INTEGER NOT NULL DEFAULT 0,
    set_by     INTEGER,
    moved_at   TEXT,
    moved_from TEXT,
    moved_why  TEXT,
    fed_since  TEXT,
    avoid      TEXT,
    avoid_left INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (guild_id, user_id)
);

CREATE TABLE IF NOT EXISTS chat_voice_rolls (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id  INTEGER NOT NULL,
    role_id   INTEGER NOT NULL,
    role      TEXT    NOT NULL,
    everyone  INTEGER NOT NULL DEFAULT 0,
    rolled_by INTEGER,
    at        TEXT    NOT NULL,
    undone_at TEXT,
    undone_by INTEGER,
    moves     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS channel_drafts (
    guild_id   INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    draft      TEXT    NOT NULL,
    status     TEXT    NOT NULL DEFAULT 'draft',
    decided_by INTEGER,
    decided_at TEXT,
    PRIMARY KEY (guild_id, channel_id)
);

CREATE TABLE IF NOT EXISTS channel_reach (
    guild_id   INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    shown      INTEGER NOT NULL,
    set_by     INTEGER,
    set_at     TEXT    NOT NULL,
    PRIMARY KEY (guild_id, channel_id)
);

CREATE TABLE IF NOT EXISTS chat_review (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id            INTEGER NOT NULL,
    channel_id          INTEGER NOT NULL,
    user_id             INTEGER NOT NULL,
    asked               TEXT    NOT NULL,
    answered            TEXT    NOT NULL,
    tier                TEXT,
    trope               TEXT,
    intent              TEXT,
    reason              TEXT    NOT NULL,
    message_id          INTEGER,
    reply_id            INTEGER,
    at                  TEXT    NOT NULL,
    suggested_intent_id INTEGER,
    suggested_intent    TEXT,
    suggested_phrase    TEXT,
    suggested_kind      TEXT
                        CHECK (suggested_kind IN ('intent', 'phrase', 'knowledge', 'none')),
    suggested_line      TEXT,
    suggested_section   TEXT,
    suggested_why       TEXT,
    tagged_at           TEXT,
    status              TEXT    NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open', 'approved', 'changed', 'dismissed')),
    decided_by          INTEGER,
    decided_at          TEXT
);

CREATE INDEX IF NOT EXISTS chat_review_by_status ON chat_review(guild_id, status, id);
CREATE UNIQUE INDEX IF NOT EXISTS chat_review_one_per_reply ON chat_review(reply_id);

CREATE TABLE IF NOT EXISTS marathons (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id         INTEGER NOT NULL,
    name             TEXT    NOT NULL,
    schedule_url     TEXT    NOT NULL,
    source           TEXT    NOT NULL,
    source_ref       TEXT    NOT NULL,
    spotlight_id     INTEGER,
    starts_at        TEXT,
    ends_at          TEXT,
    active           INTEGER NOT NULL DEFAULT 1,
    poll_minutes     INTEGER,
    board_channel_id INTEGER,
    board_message_id INTEGER,
    board_pinned     INTEGER NOT NULL DEFAULT 0,
    last_fetched_at  TEXT,
    last_fetch_ok    INTEGER,
    last_error       TEXT,
    fetch_failures   INTEGER NOT NULL DEFAULT 0,
    fetch_hash       TEXT,
    added_by         INTEGER,
    added_at         TEXT    NOT NULL,
    stale_clock_at   TEXT,
    untracked_alert_at TEXT,
    UNIQUE (guild_id, schedule_url)
);

CREATE TABLE IF NOT EXISTS marathon_runs (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    marathon_id           INTEGER NOT NULL,
    external_id           TEXT    NOT NULL,
    order_no              INTEGER,
    game                  TEXT    NOT NULL,
    display_name          TEXT,
    twitch_game           TEXT,
    category              TEXT,
    runners_text          TEXT,
    people                TEXT    NOT NULL DEFAULT '[]',
    scheduled_at          TEXT,
    ends_at               TEXT,
    run_seconds           INTEGER,
    previous_scheduled_at TEXT,
    moved_at              TEXT,
    state                 TEXT    NOT NULL DEFAULT 'upcoming',
    live_at               TEXT,
    live_because          TEXT,
    done_at               TEXT,
    shout_message_id      INTEGER,
    shout_channel_id      INTEGER,
    reminders_sent        TEXT    NOT NULL DEFAULT '[]',
    first_seen_at         TEXT    NOT NULL,
    last_seen_at          TEXT    NOT NULL,
    sheet_at              TEXT,
    sheet_ends_at         TEXT,
    actual_started_at     TEXT,
    actual_ended_at       TEXT,
    twitch_game_id        TEXT,
    twitch_category       TEXT,
    twitch_looked_at      TEXT,
    staff_start_at        TEXT,
    staff_start_by        INTEGER,
    staff_start_set_at    TEXT,
    published_at          TEXT,
    published_ends_at     TEXT,
    pending_at            TEXT,
    pending_reads         INTEGER,
    UNIQUE (marathon_id, external_id)
);

CREATE INDEX IF NOT EXISTS marathon_runs_by_time
    ON marathon_runs(marathon_id, scheduled_at);

CREATE TABLE IF NOT EXISTS marathon_people (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    marathon_id INTEGER,
    runner_name TEXT    NOT NULL,
    user_id     INTEGER NOT NULL,
    added_by    INTEGER,
    added_at    TEXT    NOT NULL,
    UNIQUE (guild_id, marathon_id, runner_name)
);

CREATE UNIQUE INDEX IF NOT EXISTS marathon_people_everywhere
    ON marathon_people(guild_id, runner_name) WHERE marathon_id IS NULL;

CREATE TABLE IF NOT EXISTS marathon_baf_names (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    runner_name TEXT    NOT NULL,
    added_by    INTEGER,
    added_at    TEXT    NOT NULL,
    removed_at  TEXT,
    removed_by  INTEGER,
    UNIQUE (guild_id, runner_name)
);

CREATE TABLE IF NOT EXISTS marathon_feeds (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id        INTEGER NOT NULL,
    source          TEXT    NOT NULL,
    feed_ref        TEXT    NOT NULL,
    spotlight_id    INTEGER NOT NULL,
    name            TEXT    NOT NULL,
    action          TEXT    NOT NULL DEFAULT 'add',
    active          INTEGER NOT NULL DEFAULT 1,
    last_checked_at TEXT,
    last_ok         INTEGER,
    last_error      TEXT,
    checks_failed   INTEGER NOT NULL DEFAULT 0,
    suggested       TEXT    NOT NULL DEFAULT '[]',
    ignored         TEXT    NOT NULL DEFAULT '[]',
    added_by        INTEGER,
    added_at        TEXT    NOT NULL,
    UNIQUE (guild_id, source, feed_ref)
);

CREATE UNIQUE INDEX IF NOT EXISTS marathon_feeds_one_per_channel_source
    ON marathon_feeds(guild_id, spotlight_id, source);

CREATE TABLE IF NOT EXISTS marathon_feed_seeds (
    guild_id     INTEGER NOT NULL,
    twitch_login TEXT    NOT NULL,
    seeded_at    TEXT    NOT NULL,
    PRIMARY KEY (guild_id, twitch_login)
);

CREATE TABLE IF NOT EXISTS marathon_spotlights (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    marathon_id  INTEGER NOT NULL,
    login        TEXT    NOT NULL,
    spotlight_id INTEGER NOT NULL,
    run_id       INTEGER,
    added_by     INTEGER,
    added_at     TEXT    NOT NULL,
    UNIQUE (marathon_id, login)
);

CREATE TABLE IF NOT EXISTS marathon_inbox (
    guild_id   INTEGER NOT NULL,
    home       TEXT    NOT NULL,
    channel_id INTEGER NOT NULL,
    thread_id  INTEGER NOT NULL,
    made_at    TEXT    NOT NULL,
    PRIMARY KEY (guild_id, home)
);

CREATE TABLE IF NOT EXISTS marathon_baf_overrides (
    user_id INTEGER PRIMARY KEY,
    by      INTEGER,
    at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS person_optouts (
    guild_id INTEGER NOT NULL,
    user_id  INTEGER NOT NULL,
    kind     TEXT    NOT NULL,
    by       INTEGER,
    reason   TEXT,
    at       TEXT    NOT NULL,
    PRIMARY KEY (guild_id, user_id, kind)
);
CREATE INDEX IF NOT EXISTS person_optouts_by_kind ON person_optouts(guild_id, kind);

CREATE TABLE IF NOT EXISTS weekly_questions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    position    INTEGER NOT NULL,
    body        TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'queued',
    slot_at     TEXT,
    posted_by   TEXT,
    channel_id  INTEGER,
    message_id  INTEGER,
    added_by    INTEGER,
    added_at    TEXT    NOT NULL,
    resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS weekly_questions_queue ON weekly_questions(guild_id, status, position);
CREATE INDEX IF NOT EXISTS weekly_questions_by_message ON weekly_questions(guild_id, message_id);

CREATE TABLE IF NOT EXISTS weekly_question_slots (
    guild_id    INTEGER NOT NULL,
    slot_at     TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'pending',
    question_id INTEGER,
    warned_at   TEXT,
    note        TEXT,
    seen_at     TEXT    NOT NULL,
    resolved_at TEXT,
    PRIMARY KEY (guild_id, slot_at)
);

CREATE TABLE IF NOT EXISTS ninja_marks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id      INTEGER NOT NULL,
    user_id       INTEGER NOT NULL,
    channel_id    INTEGER NOT NULL,
    emoji         TEXT    NOT NULL,
    posts_left    INTEGER,
    until         TEXT,
    made_by       INTEGER,
    made_at       TEXT    NOT NULL,
    ended_at      TEXT,
    ended_because TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS ninja_marks_one_active
    ON ninja_marks(guild_id, user_id, channel_id) WHERE ended_at IS NULL;
CREATE INDEX IF NOT EXISTS ninja_marks_by_guild ON ninja_marks(guild_id, ended_at);

CREATE TABLE IF NOT EXISTS bluesky_posts (
    guild_id      INTEGER NOT NULL,
    uri           TEXT    NOT NULL,
    cid           TEXT,
    kind          TEXT    NOT NULL,
    author_handle TEXT,
    indexed_at    TEXT,
    text          TEXT,
    status        TEXT    NOT NULL,
    channel_id    INTEGER,
    message_id    INTEGER,
    seen_at       TEXT    NOT NULL,
    posted_at     TEXT,
    PRIMARY KEY (guild_id, uri)
);
CREATE INDEX IF NOT EXISTS bluesky_posts_by_seen ON bluesky_posts(guild_id, seen_at);

CREATE TABLE IF NOT EXISTS bluesky_reads (
    guild_id     INTEGER PRIMARY KEY,
    last_read_at TEXT,
    last_ok_at   TEXT,
    failures     INTEGER NOT NULL DEFAULT 0,
    last_error   TEXT
);

CREATE TABLE IF NOT EXISTS baf_runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id     INTEGER NOT NULL,
    how          TEXT    NOT NULL DEFAULT 'hand',
    event_name   TEXT    NOT NULL DEFAULT '',
    event_source TEXT,
    event_ref    TEXT,
    run_ref      TEXT,
    started_at   TEXT,
    game         TEXT    NOT NULL,
    category     TEXT    NOT NULL DEFAULT '',
    runners_text TEXT    NOT NULL DEFAULT '',
    people       TEXT    NOT NULL DEFAULT '[]',
    note         TEXT    NOT NULL DEFAULT '',
    added_by     INTEGER,
    added_at     TEXT    NOT NULL,
    edited_by    INTEGER,
    edited_at    TEXT
);
CREATE INDEX IF NOT EXISTS baf_runs_by_guild ON baf_runs(guild_id, started_at);
CREATE UNIQUE INDEX IF NOT EXISTS baf_runs_one_per_source_run
    ON baf_runs(guild_id, event_source, event_ref, run_ref) WHERE run_ref IS NOT NULL;

CREATE TABLE IF NOT EXISTS baf_run_edits (
    guild_id    INTEGER NOT NULL,
    marathon_id INTEGER NOT NULL,
    external_id TEXT    NOT NULL,
    field       TEXT    NOT NULL,
    value       TEXT,
    excluded    INTEGER NOT NULL DEFAULT 0,
    by          INTEGER,
    at          TEXT    NOT NULL,
    PRIMARY KEY (marathon_id, external_id, field)
);

CREATE TABLE IF NOT EXISTS baf_series (
    guild_id INTEGER NOT NULL,
    game_key TEXT    NOT NULL,
    series   TEXT    NOT NULL,
    genre    TEXT    NOT NULL DEFAULT '',
    developer TEXT   NOT NULL DEFAULT '',
    by       INTEGER,
    at       TEXT    NOT NULL,
    PRIMARY KEY (guild_id, game_key)
);

CREATE TABLE IF NOT EXISTS sticky_messages (
    guild_id          INTEGER NOT NULL,
    channel_id        INTEGER NOT NULL,
    text              TEXT    NOT NULL,
    paused            INTEGER NOT NULL DEFAULT 0,
    trouble           TEXT,
    message_id        INTEGER,
    posted_channel_id INTEGER,
    posted_at         TEXT,
    reposts           INTEGER NOT NULL DEFAULT 0,
    created_by        INTEGER,
    created_at        TEXT    NOT NULL,
    updated_by        INTEGER,
    updated_at        TEXT    NOT NULL,
    post_id           INTEGER,
    PRIMARY KEY (guild_id, channel_id)
);

CREATE TABLE IF NOT EXISTS structure_snapshots (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    taken_at   TEXT    NOT NULL,
    source     TEXT    NOT NULL,
    taken_by   INTEGER,
    digest     TEXT    NOT NULL,
    roles      INTEGER NOT NULL DEFAULT 0,
    categories INTEGER NOT NULL DEFAULT 0,
    channels   INTEGER NOT NULL DEFAULT 0,
    overwrites INTEGER NOT NULL DEFAULT 0,
    checked_at TEXT    NOT NULL,
    checks     INTEGER NOT NULL DEFAULT 0,
    body       TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS structure_snapshots_by_guild ON structure_snapshots(guild_id, id);

CREATE TABLE IF NOT EXISTS structure_looks (
    guild_id INTEGER PRIMARY KEY,
    last_at  TEXT    NOT NULL,
    last_day TEXT,
    outcome  TEXT    NOT NULL,
    reason   TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    noticed_id INTEGER
);

CREATE TABLE IF NOT EXISTS pb_matches (
    guild_id     INTEGER NOT NULL,
    user_id      INTEGER NOT NULL,
    twitch_login TEXT,
    src_user_id  TEXT,
    src_name     TEXT,
    src_weblink  TEXT,
    source       TEXT,
    state        TEXT    NOT NULL,
    state_by     TEXT    NOT NULL,
    set_by       INTEGER,
    reason       TEXT,
    checked_at   TEXT,
    matched_at   TEXT,
    baseline_at  TEXT,
    looked_at    TEXT,
    look_error   TEXT,
    last_pb_at   TEXT,
    updated_at   TEXT    NOT NULL,
    opted_out_at TEXT,
    misses       INTEGER NOT NULL DEFAULT 0,
    gone_src_user_id TEXT,
    quiet        TEXT,
    PRIMARY KEY (guild_id, user_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS pb_matches_one_member_per_runner
    ON pb_matches(guild_id, src_user_id) WHERE src_user_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS pb_runs (
    guild_id    INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    slot        TEXT    NOT NULL,
    run_id      TEXT    NOT NULL,
    seconds     REAL    NOT NULL,
    place       INTEGER,
    game        TEXT,
    category    TEXT,
    weblink     TEXT,
    verified_at TEXT,
    seen_at     TEXT    NOT NULL,
    PRIMARY KEY (guild_id, user_id, slot)
);

CREATE TABLE IF NOT EXISTS pb_posts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    run_id      TEXT    NOT NULL,
    src_name    TEXT,
    game        TEXT,
    category    TEXT,
    seconds     REAL    NOT NULL,
    place       INTEGER,
    weblink     TEXT,
    verified_at TEXT,
    outcome     TEXT    NOT NULL,
    reason      TEXT,
    channel_id  INTEGER,
    aimed_at    INTEGER,
    message_id  INTEGER,
    at          TEXT    NOT NULL,
    again_of    INTEGER,
    UNIQUE (guild_id, run_id)
);
CREATE INDEX IF NOT EXISTS pb_posts_by_guild ON pb_posts(guild_id, id);

CREATE TABLE IF NOT EXISTS pb_looks (
    guild_id      INTEGER PRIMARY KEY,
    last_at       TEXT,
    last_ok_at    TEXT,
    outcome       TEXT,
    reason        TEXT,
    failures      INTEGER NOT NULL DEFAULT 0,
    outage_since  TEXT,
    backoff_until TEXT,
    summary_at    TEXT,
    looks         INTEGER NOT NULL DEFAULT 0,
    found         INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS tournaments (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id           INTEGER NOT NULL,
    name               TEXT    NOT NULL,
    game               TEXT,
    format             TEXT    NOT NULL,
    third_place        INTEGER NOT NULL DEFAULT 0,
    grand_final_reset  INTEGER NOT NULL DEFAULT 1,
    swiss_rounds       INTEGER,
    best_of            INTEGER NOT NULL DEFAULT 3,
    best_of_from_round INTEGER,
    best_of_late       INTEGER NOT NULL DEFAULT 5,
    best_of_finals     INTEGER NOT NULL DEFAULT 5,
    entrant_cap        INTEGER,
    check_in_minutes   INTEGER NOT NULL DEFAULT 0,
    confirm_minutes    INTEGER NOT NULL DEFAULT 12,
    pools_format       TEXT    NOT NULL DEFAULT 'none',
    pool_count         INTEGER NOT NULL DEFAULT 2,
    advance_per_pool   INTEGER NOT NULL DEFAULT 2,
    advance_losers_from INTEGER,
    pools_swiss_rounds INTEGER,
    pools_best_of      INTEGER NOT NULL DEFAULT 3,
    rules_text         TEXT,
    starts_at          TEXT,
    state              TEXT    NOT NULL DEFAULT 'draft',
    state_before       TEXT,
    created_by         INTEGER NOT NULL,
    to_user_id         INTEGER,
    source             TEXT    NOT NULL DEFAULT 'own',
    source_ref         TEXT,
    kind               TEXT    NOT NULL DEFAULT 'fighters',
    decide_by          TEXT,
    vote_minutes       INTEGER,
    league             TEXT,
    season             TEXT,
    feed_ok_at         TEXT,
    feed_failed_at     TEXT,
    feed_failures      INTEGER NOT NULL DEFAULT 0,
    feed_error         TEXT,
    picks_lock_at      TEXT,
    picks_points       TEXT,
    picks_on           INTEGER NOT NULL DEFAULT 1,
    picks_locked_at    TEXT,
    channel_id         INTEGER,
    thread_id          INTEGER,
    message_id         INTEGER,
    shadow             INTEGER,
    check_in_opened_at TEXT,
    check_in_closes_at TEXT,
    started_at         TEXT,
    completed_at       TEXT,
    cancelled_at       TEXT,
    created_at         TEXT    NOT NULL,
    updated_at         TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS tournaments_by_guild ON tournaments(guild_id, state);

CREATE TABLE IF NOT EXISTS tournament_entrants (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    user_id       INTEGER,
    name          TEXT    NOT NULL,
    seed          INTEGER,
    checked_in    INTEGER NOT NULL DEFAULT 0,
    checked_in_at TEXT,
    dropped       INTEGER NOT NULL DEFAULT 0,
    dropped_why   TEXT,
    dropped_at    TEXT,
    dq            INTEGER NOT NULL DEFAULT 0,
    final_rank    INTEGER,
    placement     INTEGER,
    added_by      INTEGER,
    added_at      TEXT    NOT NULL,
    ext_source    TEXT,
    ext_id        TEXT,
    short         TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS tournament_entrants_one_member
    ON tournament_entrants(tournament_id, user_id) WHERE user_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS tournament_entrants_by_tournament
    ON tournament_entrants(tournament_id, seed);

CREATE TABLE IF NOT EXISTS tournament_sets (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_id    INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    key              TEXT    NOT NULL,
    side             TEXT    NOT NULL,
    round            INTEGER NOT NULL,
    position         INTEGER NOT NULL,
    best_of          INTEGER NOT NULL,
    state            TEXT    NOT NULL,
    slot_a           INTEGER,
    slot_b           INTEGER,
    winner_to        TEXT,
    winner_slot      TEXT,
    loser_to         TEXT,
    loser_slot       TEXT,
    reset_of         TEXT,
    alive            INTEGER NOT NULL DEFAULT 0,
    winner_place     INTEGER,
    loser_place      INTEGER,
    score_a          INTEGER,
    score_b          INTEGER,
    winner           INTEGER,
    loser            INTEGER,
    forfeit          TEXT,
    called_at        TEXT,
    called_by        INTEGER,
    reported_by      INTEGER,
    reported_side    TEXT,
    reported_at      TEXT,
    confirmed_by     INTEGER,
    confirmed_at     TEXT,
    confirmed_how    TEXT,
    disputed_by      INTEGER,
    disputed_at      TEXT,
    dispute_note     TEXT,
    completed_at     TEXT,
    placement_winner INTEGER,
    placement_loser  INTEGER,
    rematch          INTEGER NOT NULL DEFAULT 0,
    phase            TEXT,
    pool             INTEGER,
    message_id       INTEGER,
    card_at          TEXT,
    vote_opens_at    TEXT,
    vote_closes_at   TEXT,
    vote_closed_at   TEXT,
    source_key       TEXT,
    scheduled_at     TEXT,
    live_status      TEXT,
    period_words     TEXT,
    decided_by       TEXT,
    held             INTEGER NOT NULL DEFAULT 0,
    told             TEXT,
    UNIQUE (tournament_id, key)
);

CREATE TABLE IF NOT EXISTS tournament_votes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    key           TEXT    NOT NULL,
    user_id       INTEGER NOT NULL,
    slot          TEXT    NOT NULL,
    at            TEXT    NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS tournament_votes_one_each
    ON tournament_votes(tournament_id, key, user_id);

CREATE TABLE IF NOT EXISTS sports_names (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT    NOT NULL,
    league      TEXT    NOT NULL DEFAULT '',
    source      TEXT    NOT NULL,
    ext_id      TEXT    NOT NULL,
    name        TEXT    NOT NULL,
    short       TEXT,
    aliases     TEXT,
    team_ext_id TEXT,
    updated_at  TEXT    NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS sports_names_one_each
    ON sports_names(source, kind, league, ext_id);
CREATE INDEX IF NOT EXISTS sports_names_by_name ON sports_names(kind, league, name);

CREATE TABLE IF NOT EXISTS tournament_picks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    user_id       INTEGER NOT NULL,
    key           TEXT    NOT NULL,
    pick          INTEGER NOT NULL,
    at            TEXT    NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS tournament_picks_one_each
    ON tournament_picks(tournament_id, user_id, key);

CREATE TABLE IF NOT EXISTS tournament_sheets (
    tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
    user_id       INTEGER NOT NULL,
    tiebreak      INTEGER,
    points        INTEGER NOT NULL DEFAULT 0,
    correct       INTEGER NOT NULL DEFAULT 0,
    possible      INTEGER NOT NULL DEFAULT 0,
    rank          INTEGER,
    locked_at     TEXT,
    edited_by     INTEGER,
    edited_at     TEXT,
    updated_at    TEXT    NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS tournament_sheets_one_each
    ON tournament_sheets(tournament_id, user_id);

CREATE TABLE IF NOT EXISTS points_runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id     INTEGER NOT NULL,
    user_id      INTEGER NOT NULL,
    game         TEXT    NOT NULL,
    category     TEXT,
    seconds      REAL    NOT NULL,
    proof_url    TEXT    NOT NULL,
    submitted_at TEXT    NOT NULL,
    state        TEXT    NOT NULL DEFAULT 'pending',
    decided_by   INTEGER,
    decided_at   TEXT,
    reason       TEXT,
    xp           INTEGER NOT NULL DEFAULT 0,
    speedpoints  INTEGER NOT NULL DEFAULT 0,
    bounty_id    INTEGER,
    note         TEXT,
    ticket_id    INTEGER
);
CREATE INDEX IF NOT EXISTS points_runs_by_state ON points_runs(guild_id, state, id);
CREATE INDEX IF NOT EXISTS points_runs_by_member ON points_runs(guild_id, user_id, state);
CREATE UNIQUE INDEX IF NOT EXISTS points_runs_one_per_ticket
    ON points_runs(guild_id, ticket_id) WHERE ticket_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS points_bounties (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id   INTEGER NOT NULL,
    name       TEXT    NOT NULL,
    games      TEXT    NOT NULL,
    kind       TEXT    NOT NULL,
    amount     REAL    NOT NULL,
    event_id   INTEGER,
    starts_at  TEXT,
    ends_at    TEXT,
    created_by INTEGER NOT NULL,
    created_at TEXT    NOT NULL,
    active     INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS points_bounties_by_guild ON points_bounties(guild_id, active);
"""

ADDED_COLUMNS: tuple[tuple[str, str, str], ...] = (
    ("pb_matches", "opted_out_at", "TEXT"),
    ("pb_matches", "misses", "INTEGER NOT NULL DEFAULT 0"),
    ("pb_matches", "gone_src_user_id", "TEXT"),
    ("pb_matches", "quiet", "TEXT"),
    ("pb_posts", "again_of", "INTEGER"),
    ("structure_looks", "noticed_id", "INTEGER"),
    ("role_menus", "approval", "INTEGER NOT NULL DEFAULT 0"),
    ("role_menus", "expires_days", "INTEGER"),
    ("role_menus", "retry_days", "INTEGER NOT NULL DEFAULT 7"),
    ("golive_sessions", "live_role_added", "INTEGER NOT NULL DEFAULT 0"),
    ("golive_sessions", "platform", "TEXT"),
    ("golive_sessions", "live_role_id", "INTEGER"),
    ("events", "card_channel_id", "INTEGER"),
    ("events", "where_kind", "TEXT"),
    ("events", "where_channel_id", "INTEGER"),
    ("birthdays", "role_added_id", "INTEGER"),
    ("modmail_messages", "delivered", "INTEGER NOT NULL DEFAULT 1"),
    ("modmail_tickets", "card_message_id", "INTEGER"),
    ("modmail_tickets", "practice", "INTEGER NOT NULL DEFAULT 0"),
    ("modmail_tickets", "source", "TEXT NOT NULL DEFAULT 'dm'"),
    ("modmail_tickets", "opened_by", "INTEGER"),
    ("mod_cases", "actions", "TEXT"),
    ("mod_cases", "done", "TEXT"),
    ("mod_cases", "failed", "TEXT"),
    ("mod_cases", "message_id", "INTEGER"),
    ("mod_cases", "channel_id", "INTEGER"),
    ("mod_cases", "note", "TEXT"),
    ("mod_cases", "note_by", "INTEGER"),
    ("mod_cases", "note_at", "TEXT"),
    ("mod_cases", "voided_at", "TEXT"),
    ("mod_cases", "voided_by", "INTEGER"),
    ("mod_cases", "void_reason", "TEXT"),
    ("tempvoice_channels", "panel_channel_id", "INTEGER"),
    ("tempvoice_prefs", "bitrate", "INTEGER"),
    ("tempvoice_prefs", "region", "TEXT"),
    ("tempvoice_prefs", "permitted_ids", "TEXT"),
    ("tempvoice_prefs", "banned_ids", "TEXT"),
    ("polls", "vote_scheme", "TEXT"),
    ("polls", "shadow_message_id", "INTEGER"),
    ("requests", "held_from", "TEXT"),
    ("requests", "built", "TEXT"),
    ("requests", "how_to_test", "TEXT"),
    ("requests", "ready_by", "INTEGER"),
    ("requests", "sent_back_reason", "TEXT"),
    ("requests", "check_asked_by", "INTEGER"),
    ("requests", "check_asked_at", "TEXT"),
    ("requests", "thread_id", "INTEGER"),
    ("requests", "source", "TEXT NOT NULL DEFAULT 'panel'"),
    ("posts", "shadow_message_id", "INTEGER"),
    ("golive_fan_roles", "unworn_since", "TEXT"),
    ("requests", "moved_to", "TEXT"),
    ("events", "moved_to", "TEXT"),
    ("modmail_tickets", "moved_to", "TEXT"),
    ("events", "review_kind", "TEXT"),
    ("golive_sessions", "also_source", "TEXT"),
    ("golive_sessions", "also_url", "TEXT"),
    ("golive_sessions", "also_platform", "TEXT"),
    ("golive_sessions", "also_started_at", "TEXT"),
    ("selftest_runs", "keep_minutes", "INTEGER"),
    ("golive_fan_roles", "spotlight_id", "INTEGER"),
    ("raid_trains", "event_id", "INTEGER"),
    ("spotlight_channels", "spotlight", "INTEGER NOT NULL DEFAULT 1"),
    ("spotlight_channels", "announce", "INTEGER NOT NULL DEFAULT 1"),
    ("spotlight_channels", "youtube_channel_id", "TEXT"),
    ("spotlight_channels", "youtube_handle", "TEXT"),
    ("spotlight_channels", "starts_at", "TEXT"),
    ("spotlight_channels", "ping_mode", "TEXT NOT NULL DEFAULT 'always'"),
    ("spotlight_sessions", "pinging_last", "INTEGER"),
    ("personality_tropes", "voice_edited_by", "INTEGER"),
    ("personality_tropes", "voice_edited_at", "TEXT"),
    ("llm_ledger", "trope", "TEXT"),
    ("marathons", "suggested_next", "TEXT"),
    ("marathons", "event_id", "INTEGER"),
    ("marathons", "event_wanted", "INTEGER NOT NULL DEFAULT 0"),
    ("marathons", "feed_id", "INTEGER"),
    ("marathons", "event_mode", "TEXT NOT NULL DEFAULT 'none'"),
    ("marathons", "held_by_channel", "INTEGER NOT NULL DEFAULT 0"),
    ("marathons", "noticed_at", "TEXT"),
    ("marathon_runs", "event_id", "INTEGER"),
    ("marathon_feeds", "event_mode", "TEXT"),
    ("marathon_feeds", "held_by_channel", "INTEGER NOT NULL DEFAULT 0"),
    ("marathon_feeds", "seen", "TEXT"),
    ("spotlight_channels", "marathons", "INTEGER NOT NULL DEFAULT 1"),
    ("marathons", "spotlight_mode", "TEXT"),
    ("spotlight_channels", "spotlit_by_marathon", "INTEGER"),
    ("marathons", "inbox_message_id", "INTEGER"),
    ("marathons", "inbox_home", "TEXT"),
    ("marathons", "tracked_at", "TEXT"),
    ("marathons", "tracked_by", "INTEGER"),
    ("marathons", "thread_id", "INTEGER"),
    ("marathons", "thread_home", "TEXT"),
    ("marathons", "ignored_at", "TEXT"),
    ("marathons", "ignored_by", "INTEGER"),
    ("marathon_feeds", "auto_track", "INTEGER NOT NULL DEFAULT 0"),
    ("marathon_feeds", "sheet_url", "TEXT"),
    ("marathons", "ping_role", "INTEGER NOT NULL DEFAULT 0"),
    ("marathons", "controls_message_id", "INTEGER"),
    ("marathon_runs", "post_message_id", "INTEGER"),
    ("marathon_runs", "post_channel_id", "INTEGER"),
    ("marathon_runs", "post_pinned", "INTEGER NOT NULL DEFAULT 0"),
    ("marathons", "public_highlight", "INTEGER NOT NULL DEFAULT 0"),
    ("marathon_runs", "public_message_id", "INTEGER"),
    ("marathon_runs", "public_channel_id", "INTEGER"),
    ("marathon_runs", "public_removed", "INTEGER NOT NULL DEFAULT 0"),
    ("posts", "carries_door", "INTEGER NOT NULL DEFAULT 0"),
    ("posts", "door_hash", "TEXT"),
    ("post_blocks", "drawn_hash", "TEXT"),
    ("spotlight_sessions", "replay_reason", "TEXT"),
    ("spotlight_sessions", "replay_action", "TEXT"),
    ("spotlight_sessions", "replay_cleared", "TEXT"),
    ("spotlight_sessions", "game_id", "TEXT"),
    ("marathon_runs", "sheet_at", "TEXT"),
    ("marathon_runs", "sheet_ends_at", "TEXT"),
    ("marathon_runs", "actual_started_at", "TEXT"),
    ("marathon_runs", "actual_ended_at", "TEXT"),
    ("marathon_runs", "twitch_game_id", "TEXT"),
    ("marathon_runs", "twitch_category", "TEXT"),
    ("marathon_runs", "twitch_looked_at", "TEXT"),
    ("marathons", "scan_hosts", "INTEGER"),
    ("marathons", "host_events", "INTEGER"),
    ("marathons", "host_event_ids", "TEXT"),
    ("marathon_people", "twitch_login", "TEXT"),
    ("marathons", "host_highlight_posts", "TEXT"),
    ("marathons", "announcements", "INTEGER"),
    ("marathons", "announce_opt_out", "TEXT"),
    ("marathons", "overlay", "INTEGER"),
    ("marathons", "overlay_sheet", "TEXT"),
    ("marathon_runs", "reminder_posts", "TEXT"),
    ("marathons", "host_announcements", "INTEGER"),
    ("marathons", "mention_people", "TEXT"),
    ("marathon_runs", "announce_people", "TEXT"),
    ("marathon_runs", "public_people", "TEXT"),
    ("marathon_runs", "staff_start_at", "TEXT"),
    ("marathon_runs", "staff_start_by", "INTEGER"),
    ("marathon_runs", "staff_start_set_at", "TEXT"),
    ("marathon_runs", "published_at", "TEXT"),
    ("marathon_runs", "published_ends_at", "TEXT"),
    ("marathon_runs", "pending_at", "TEXT"),
    ("marathon_runs", "pending_reads", "INTEGER"),
    ("marathons", "baf_event", "INTEGER"),
    ("marathons", "baf_event_ask", "TEXT"),
    ("marathons", "baf_event_pings", "TEXT"),
    ("marathons", "late_shout_due", "INTEGER NOT NULL DEFAULT 0"),
    ("chat_voice", "tone", "TEXT"),
    ("chat_voice", "how", "TEXT"),
    ("chat_voice", "settled", "INTEGER NOT NULL DEFAULT 0"),
    ("chat_voice", "heard", "INTEGER NOT NULL DEFAULT 0"),
    ("chat_voice", "set_by", "INTEGER"),
    ("chat_voice", "moved_at", "TEXT"),
    ("chat_voice", "moved_from", "TEXT"),
    ("chat_voice", "moved_why", "TEXT"),
    ("chat_voice", "fed_since", "TEXT"),
    ("chat_voice", "avoid", "TEXT"),
    ("chat_voice", "avoid_left", "INTEGER NOT NULL DEFAULT 0"),
    ("tournaments", "pools_format", "TEXT NOT NULL DEFAULT 'none'"),
    ("tournaments", "pool_count", "INTEGER NOT NULL DEFAULT 2"),
    ("tournaments", "advance_per_pool", "INTEGER NOT NULL DEFAULT 2"),
    ("tournaments", "advance_losers_from", "INTEGER"),
    ("tournaments", "pools_swiss_rounds", "INTEGER"),
    ("tournaments", "pools_best_of", "INTEGER NOT NULL DEFAULT 3"),
    ("tournament_sets", "phase", "TEXT"),
    ("tournament_sets", "pool", "INTEGER"),
    ("sticky_messages", "post_id", "INTEGER"),
    ("marathons", "log_thread_id", "INTEGER"),
    ("marathons", "log_thread_channel_id", "INTEGER"),
    ("marathons", "stale_clock_at", "TEXT"),
    ("marathons", "untracked_alert_at", "TEXT"),
    ("marathon_baf_overrides", "reason", "TEXT"),
    ("baf_series", "genre", "TEXT NOT NULL DEFAULT ''"),
    ("baf_series", "developer", "TEXT NOT NULL DEFAULT ''"),
    ("tournaments", "kind", "TEXT NOT NULL DEFAULT 'fighters'"),
    ("tournaments", "decide_by", "TEXT"),
    ("tournaments", "vote_minutes", "INTEGER"),
    ("tournament_sets", "vote_opens_at", "TEXT"),
    ("tournament_sets", "vote_closes_at", "TEXT"),
    ("tournament_sets", "vote_closed_at", "TEXT"),
    ("tournament_entrants", "ext_source", "TEXT"),
    ("tournament_entrants", "ext_id", "TEXT"),
    ("tournament_entrants", "short", "TEXT"),
    ("tournaments", "league", "TEXT"),
    ("tournaments", "season", "TEXT"),
    ("tournaments", "feed_ok_at", "TEXT"),
    ("tournaments", "feed_failed_at", "TEXT"),
    ("tournaments", "feed_failures", "INTEGER NOT NULL DEFAULT 0"),
    ("tournaments", "feed_error", "TEXT"),
    ("tournament_sets", "source_key", "TEXT"),
    ("tournament_sets", "scheduled_at", "TEXT"),
    ("tournament_sets", "live_status", "TEXT"),
    ("tournament_sets", "period_words", "TEXT"),
    ("tournament_sets", "decided_by", "TEXT"),
    ("tournament_sets", "held", "INTEGER NOT NULL DEFAULT 0"),
    ("tournament_sets", "told", "TEXT"),
    ("tournaments", "picks_lock_at", "TEXT"),
    ("tournaments", "picks_points", "TEXT"),
    ("tournaments", "picks_on", "INTEGER NOT NULL DEFAULT 1"),
    ("tournaments", "picks_locked_at", "TEXT"),
    ("role_menus", "ends_source", "TEXT NOT NULL DEFAULT 'none'"),
    ("role_menus", "ends_marathon_id", "INTEGER"),
    ("role_menus", "buffer_days", "INTEGER"),
    ("role_menus", "ends_at", "TEXT"),
    ("role_menus", "ends_told_at", "TEXT"),
    ("role_menus", "ends_set_by", "INTEGER"),
    ("role_menus", "ends_set_at", "TEXT"),
    ("role_menus", "ended_at", "TEXT"),
    ("role_menus", "end_passes", "INTEGER NOT NULL DEFAULT 0"),
    ("role_menus", "end_members", "INTEGER NOT NULL DEFAULT 0"),
    ("role_menus", "end_failures", "TEXT"),
    ("role_menus", "ends_held_at", "TEXT"),
    ("role_grants", "menu_id", "INTEGER"),
)

ARCHIVED_TABLES: dict[str, str] = {
    "marathons": "marathons_archive",
    "marathon_runs": "marathon_runs_archive",
    "marathon_people": "marathon_people_archive",
}
ARCHIVE_EXTRAS: dict[str, tuple[tuple[str, str], ...]] = {
    "marathons_archive": (
        ("archived_at", "TEXT NOT NULL"),
        ("archived_by", "INTEGER"),
        ("archived_why", "TEXT NOT NULL"),
    ),
}
ARCHIVE_INDEXES = (
    "CREATE INDEX IF NOT EXISTS marathons_archive_by_guild ON marathons_archive(guild_id, ends_at)",
    "CREATE INDEX IF NOT EXISTS marathon_runs_archive_by_marathon "
    "ON marathon_runs_archive(marathon_id)",
    "CREATE INDEX IF NOT EXISTS marathon_people_archive_by_marathon "
    "ON marathon_people_archive(marathon_id)",
)

CARRIED_EVENT_WISH = (
    "UPDATE marathons SET event_mode = 'marathon' "
    "WHERE event_id IS NOT NULL OR event_wanted = 1"
)
STAFF_MADE_NOTICED = "UPDATE marathons SET noticed_at = added_at WHERE feed_id IS NULL"
DOOR_STAMP_ONTO_ITS_BLOCK = (
    "UPDATE post_blocks SET drawn_hash = (SELECT door_hash FROM posts "
    "WHERE posts.id = post_blocks.post_id) WHERE kind = 'frontdoor'"
)
RUNS_ON_THE_SHEET = "UPDATE marathon_runs SET sheet_at = scheduled_at WHERE sheet_at IS NULL"
RUNS_END_ON_THE_SHEET = (
    "UPDATE marathon_runs SET sheet_ends_at = ends_at WHERE sheet_ends_at IS NULL"
)
PB_OPT_OUTS_KEEP_THEIR_DATE = (
    "UPDATE pb_matches SET opted_out_at = updated_at WHERE state = 'opted_out'"
)

BACKFILLS: dict[tuple[str, str], str] = {
    ("pb_matches", "opted_out_at"): PB_OPT_OUTS_KEEP_THEIR_DATE,
    ("marathon_runs", "sheet_at"): RUNS_ON_THE_SHEET,
    ("marathon_runs", "sheet_ends_at"): RUNS_END_ON_THE_SHEET,
    ("marathons", "event_mode"): CARRIED_EVENT_WISH,
    ("marathons", "noticed_at"): STAFF_MADE_NOTICED,
    ("post_blocks", "drawn_hash"): DOOR_STAMP_ONTO_ITS_BLOCK,
}

RETIRED_REQUEST_STATUSES = ("pending", "approved", "planned")
OPEN_THE_RETIRED_STATUSES = (
    "UPDATE requests SET status = 'open' WHERE status IN "
    f"({', '.join('?' for _ in RETIRED_REQUEST_STATUSES)})"
)

BACKFILL_POST_VERSIONS = (
    "INSERT INTO post_versions(guild_id, post_id, n, title, body, style, channel_id, pin, "
    "saved_at, saved_by, via, because) "
    "SELECT guild_id, id, 1, title, body, style, channel_id, pin, "
    "COALESCE(updated_at, ?), updated_by, 'boot', 'backfill' FROM posts "
    "WHERE NOT EXISTS (SELECT 1 FROM post_versions WHERE post_versions.post_id = posts.id)"
)

BACKFILL_POST_BLOCKS = (
    "INSERT OR IGNORE INTO post_blocks(guild_id, post_id, kind, position, exclusive, added_at, "
    "added_by, drawn_hash) SELECT guild_id, id, 'frontdoor', 0, 1, COALESCE(updated_at, ?), "
    "updated_by, door_hash FROM posts WHERE carries_door = 1 AND NOT EXISTS (SELECT 1 FROM "
    "post_blocks WHERE post_blocks.post_id = posts.id AND post_blocks.kind = 'frontdoor')"
)
BLOCKS_SINCE = 78

TIMED_ROLES_SINCE = 109

MEMBER_ROLES_ONE_KEY_SINCE = 115
MEMBER_ROLES_KEY = "role_audit_member_role_ids"
MEMBER_ROLES_RETIRED = "marathon_member_role_ids"
MEMBER_ROLES_FOLDED = "member_roles_folded"
MEMBER_ROLES_RETIRED_DROPPED_SINCE = 116
EVENT_GRANT_INDEXES = (
    "CREATE UNIQUE INDEX IF NOT EXISTS role_grants_one_open_per_event "
    "ON role_grants(guild_id, user_id, role_id, menu_id) "
    "WHERE removed_at IS NULL AND menu_id IS NOT NULL",
    "CREATE INDEX IF NOT EXISTS role_grants_by_event ON role_grants(menu_id, removed_at)",
)

TONES_STORED_SINCE = 87
TONES_KEPT_FROM_THE_LAST_HEARD = (
    "UPDATE chat_voice SET tone = trope, how = 'rolled' WHERE tone IS NULL "
    "AND trope IS NOT NULL AND trope != 'cookout'"
)
PLACEHOLDER_PIN_DAY = "2026-10-05"
PLACEHOLDER_PINNED = (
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
PLACEHOLDER_PINS_TO_STARTING_TONES = (
    "UPDATE chat_voice SET tone = pinned, how = 'set', set_by = pinned_by, "
    "moved_at = pinned_at, moved_from = NULL, moved_why = NULL, settled = 0, heard = 0, "
    "since = NULL, turns = 0, trope = pinned, pinned = NULL, pinned_by = NULL, "
    "pinned_at = NULL WHERE pinned IS NOT NULL AND substr(pinned_at, 1, 10) = ? "
    f"AND user_id IN ({', '.join('?' for _ in PLACEHOLDER_PINNED)})"
)

MOD_CASES_CARRIED_OVER = (
    "id, guild_id, user_id, kind, moderator_id, reason, duration_s, at, mode, applied, "
    "log_message_id"
)
MOD_CASES_OLD = "mod_cases_before_null_user"

FAN_ROLES_OLD = "golive_fan_roles_before_spotlights"
FAN_ROLES_INDEXES = ("golive_fan_roles_one_member", "golive_fan_roles_one_spotlight")
RETIRED_INDEXES = ("guides_one_published_command", "marathon_feeds_one_per_channel")

CLOSE_DUPLICATE_OPEN_SESSIONS = """
UPDATE golive_sessions SET ended_at = ?
WHERE ended_at IS NULL AND id NOT IN (
    SELECT MAX(id) FROM golive_sessions WHERE ended_at IS NULL GROUP BY guild_id, user_id
)
"""


def role_id_list(raw: Any) -> list[int]:
    try:
        found = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    kept: list[int] = []
    for one in found if isinstance(found, list) else ():
        try:
            wanted = int(one)
        except (TypeError, ValueError):
            continue
        if wanted not in kept:
            kept.append(wanted)
    return kept


def archive_column(row: Any) -> tuple[str, str]:
    name = str(row["name"])
    parts = [name, str(row["type"] or "")]
    if row["pk"]:
        parts.append("PRIMARY KEY")
    elif row["dflt_value"] is not None:
        parts.append(f"DEFAULT {row['dflt_value']}")
    return (name, " ".join(part for part in parts if part))


class Database:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._conn: aiosqlite.Connection | None = None

    @property
    def is_connected(self) -> bool:
        return self._conn is not None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database.connect() has not been called")
        return self._conn

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._loosen_application_form_roles()
        before = await self._stored_schema()
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")
        await self._close_duplicate_open_sessions()
        await self._set_aside_mod_cases_with_a_required_user()
        await self._set_aside_fan_roles_that_require_a_member()
        await self._conn.executescript(SCHEMA)
        await self._drop_retired_indexes()
        await self._add_missing_columns()
        await self._index_event_grants()
        await self._copy_menu_roles_to_the_timed_list(before)
        await self._mirror_archived_tables()
        await self._restore_set_aside_mod_cases()
        await self._restore_set_aside_fan_roles()
        await self._open_the_retired_request_statuses()
        await self._backfill_post_versions()
        await self._backfill_post_blocks(before)
        await self._store_the_tones(before)
        await self._fold_the_member_roles(before)
        await self._drop_the_retired_member_key(before)
        await self._conn.execute(
            "INSERT OR REPLACE INTO schema_meta(key, value) VALUES ('schema_version', ?)",
            (str(SCHEMA_VERSION),),
        )
        await self._conn.commit()

    async def _drop_retired_indexes(self) -> None:
        for name in RETIRED_INDEXES:
            await self.conn.execute(f"DROP INDEX IF EXISTS {name}")

    async def _table_columns(self, table: str) -> set[str]:
        cur = await self.conn.execute(f"PRAGMA table_info({table})")
        return {str(row["name"]) for row in await cur.fetchall()}

    async def _close_duplicate_open_sessions(self) -> None:
        if not await self._table_columns("golive_sessions"):
            return
        cur = await self.conn.execute(
            CLOSE_DUPLICATE_OPEN_SESSIONS, (datetime.now(UTC).isoformat(),)
        )
        if cur.rowcount and cur.rowcount > 0:
            log.warning(
                "database: closed %d duplicate open go-live session(s) before indexing them",
                cur.rowcount,
            )

    async def _loosen_application_form_roles(self) -> None:
        """Schema 28: a form may keep a list instead of handing a role over."""
        cur = await self.conn.execute("PRAGMA table_info(application_forms)")
        rows = await cur.fetchall()
        if not any(row["name"] == "role_id" and row["notnull"] for row in rows):
            return
        await self.conn.execute(f"DROP TABLE IF EXISTS {APPLICATION_FORMS_LOOSENED}")
        await self.conn.execute(
            f"CREATE TABLE {APPLICATION_FORMS_LOOSENED} (\n{APPLICATION_FORMS_COLUMNS}\n)"
        )
        await self.conn.execute(
            f"INSERT INTO {APPLICATION_FORMS_LOOSENED} SELECT * FROM application_forms"
        )
        await self.conn.execute("DROP TABLE application_forms")
        await self.conn.execute(
            f"ALTER TABLE {APPLICATION_FORMS_LOOSENED} RENAME TO application_forms"
        )
        await self.conn.commit()
        log.warning("database: rebuilding application_forms so a form may have no role")

    async def _set_aside_mod_cases_with_a_required_user(self) -> None:
        cur = await self.conn.execute("PRAGMA table_info(mod_cases)")
        rows = await cur.fetchall()
        if not any(row["name"] == "user_id" and row["notnull"] for row in rows):
            return
        await self.conn.execute("DROP INDEX IF EXISTS mod_cases_by_user")
        await self.conn.execute("DROP INDEX IF EXISTS mod_cases_by_kind")
        await self.conn.execute(f"ALTER TABLE mod_cases RENAME TO {MOD_CASES_OLD}")
        log.warning("database: rebuilding mod_cases so a case may belong to a channel")

    async def _restore_set_aside_mod_cases(self) -> None:
        if not await self._table_columns(MOD_CASES_OLD):
            return
        await self.conn.execute(
            f"INSERT INTO mod_cases({MOD_CASES_CARRIED_OVER}) "
            f"SELECT {MOD_CASES_CARRIED_OVER} FROM {MOD_CASES_OLD}"
        )
        await self.conn.execute(f"DROP TABLE {MOD_CASES_OLD}")

    async def _set_aside_fan_roles_that_require_a_member(self) -> None:
        """Schema 50: a ping role may belong to a spotlight channel, which has no member."""
        cur = await self.conn.execute("PRAGMA table_info(golive_fan_roles)")
        rows = await cur.fetchall()
        if not any(row["name"] == "user_id" and row["notnull"] for row in rows):
            return
        for name in FAN_ROLES_INDEXES:
            await self.conn.execute(f"DROP INDEX IF EXISTS {name}")
        await self.conn.execute(f"ALTER TABLE golive_fan_roles RENAME TO {FAN_ROLES_OLD}")
        log.warning("database: rebuilding golive_fan_roles so a role may belong to a channel")

    async def _restore_set_aside_fan_roles(self) -> None:
        carried = await self._table_columns(FAN_ROLES_OLD)
        if not carried:
            return
        names = ", ".join(sorted(carried & await self._table_columns("golive_fan_roles")))
        await self.conn.execute(
            f"INSERT INTO golive_fan_roles({names}) SELECT {names} FROM {FAN_ROLES_OLD}"
        )
        await self.conn.execute(f"DROP TABLE {FAN_ROLES_OLD}")

    async def _open_the_retired_request_statuses(self) -> None:
        """Schema 23: pending, approved and planned all became `open`; nothing else moves."""
        cur = await self.conn.execute(
            OPEN_THE_RETIRED_STATUSES, RETIRED_REQUEST_STATUSES
        )
        if cur.rowcount and cur.rowcount > 0:
            log.warning("database: reopened %d request(s) into the new state machine", cur.rowcount)

    async def _backfill_post_versions(self) -> None:
        """Schema 49: every post that has no history gets version 1 from the row it is now."""
        cur = await self.conn.execute(
            BACKFILL_POST_VERSIONS, (datetime.now(UTC).isoformat(),)
        )
        if cur.rowcount and cur.rowcount > 0:
            log.info("database: gave %d post(s) a first saved version", cur.rowcount)

    async def _stored_schema(self) -> int:
        if not await self._table_columns("schema_meta"):
            return 0
        cur = await self.conn.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'")
        row = await cur.fetchone()
        try:
            return int(row["value"]) if row else 0
        except (TypeError, ValueError):
            return 0

    async def _backfill_post_blocks(self, before: int) -> None:
        """Schema 78: a post that carried the front door carries it as a block."""
        if before >= BLOCKS_SINCE:
            return
        cur = await self.conn.execute(BACKFILL_POST_BLOCKS, (datetime.now(UTC).isoformat(),))
        if cur.rowcount and cur.rowcount > 0:
            log.warning(
                "database: %d post(s) carrying the front door now carry it as a block", cur.rowcount
            )

    async def _store_the_tones(self, before: int) -> None:
        """Schema 87: the last tone heard is the stored one; the placeholder pins start, not fix."""
        if not 0 < before < TONES_STORED_SINCE:
            return
        await self.conn.execute(TONES_KEPT_FROM_THE_LAST_HEARD)
        cur = await self.conn.execute(
            PLACEHOLDER_PINS_TO_STARTING_TONES, (PLACEHOLDER_PIN_DAY, *PLACEHOLDER_PINNED)
        )
        if cur.rowcount and cur.rowcount > 0:
            log.warning(
                "database: %d pin(s) of %s are starting tones now",
                cur.rowcount,
                PLACEHOLDER_PIN_DAY,
            )

    async def _fold_the_member_roles(self, before: int) -> None:
        """Schema 115: one Member role key; the retired one is copied in and left in place."""
        if before >= MEMBER_ROLES_ONE_KEY_SINCE:
            return
        marked = await self.conn.execute(
            "SELECT 1 FROM schema_meta WHERE key = ?", (MEMBER_ROLES_FOLDED,)
        )
        if await marked.fetchone() is not None:
            return
        cur = await self.conn.execute(
            "SELECT guild_id, value, updated_by FROM settings WHERE key = ?",
            (MEMBER_ROLES_RETIRED,),
        )
        for row in await cur.fetchall():
            retired = role_id_list(row["value"])
            found = await self.conn.execute(
                "SELECT value FROM settings WHERE guild_id = ? AND key = ?",
                (row["guild_id"], MEMBER_ROLES_KEY),
            )
            kept = await found.fetchone()
            current = role_id_list(kept["value"]) if kept is not None else []
            folded = current + [one for one in retired if one not in current]
            if folded != current:
                await self.conn.execute(
                    "INSERT OR REPLACE INTO settings(guild_id, key, value, updated_by, updated_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        row["guild_id"],
                        MEMBER_ROLES_KEY,
                        json.dumps(folded),
                        row["updated_by"],
                        datetime.now(UTC).isoformat(),
                    ),
                )
                log.warning(
                    "database: guild %s's Member roles are now %s (folded from %s)",
                    row["guild_id"],
                    folded,
                    MEMBER_ROLES_RETIRED,
                )
        await self.conn.execute(
            "INSERT OR REPLACE INTO schema_meta(key, value) VALUES (?, ?)",
            (MEMBER_ROLES_FOLDED, datetime.now(UTC).isoformat()),
        )

    async def _drop_the_retired_member_key(self, before: int) -> None:
        """Schema 116: the retired Member key goes, only once the fold has copied it."""
        if before >= MEMBER_ROLES_RETIRED_DROPPED_SINCE:
            return
        marked = await self.conn.execute(
            "SELECT 1 FROM schema_meta WHERE key = ?", (MEMBER_ROLES_FOLDED,)
        )
        if await marked.fetchone() is None:
            return
        cur = await self.conn.execute("DELETE FROM settings WHERE key = ?", (MEMBER_ROLES_RETIRED,))
        if cur.rowcount and cur.rowcount > 0:
            log.warning("database: %d %s row(s) removed", cur.rowcount, MEMBER_ROLES_RETIRED)

    async def _index_event_grants(self) -> None:
        for sql in EVENT_GRANT_INDEXES:
            await self.conn.execute(sql)

    async def _copy_menu_roles_to_the_timed_list(self, before: int) -> None:
        """Schema 109: every role a menu held joins the one timed-role list, first label kept."""
        if before >= TIMED_ROLES_SINCE:
            return
        cur = await self.conn.execute(
            "SELECT m.guild_id, o.role_id, o.label, o.emoji FROM role_menu_options o "
            "JOIN role_menus m ON m.id = o.menu_id ORDER BY m.id, o.position, o.rowid"
        )
        copied = 0
        at = datetime.now(UTC).isoformat()
        for row in await cur.fetchall():
            count = await self.conn.execute(
                "SELECT COUNT(*) AS n FROM timed_roles WHERE guild_id = ?", (row["guild_id"],)
            )
            position = (await count.fetchone())["n"]
            done = await self.conn.execute(
                "INSERT OR IGNORE INTO timed_roles(guild_id, role_id, label, emoji, position, "
                "added_at) VALUES (?, ?, ?, ?, ?, ?)",
                (row["guild_id"], row["role_id"], row["label"], row["emoji"], position, at),
            )
            copied += max(done.rowcount, 0)
        if copied:
            log.warning("database: %d role menu option(s) joined the timed-role list", copied)

    async def _add_missing_columns(self) -> None:
        for table, column, declaration in ADDED_COLUMNS:
            present = await self._table_columns(table)
            if present and column not in present:
                await self.conn.execute(
                    f"ALTER TABLE {table} ADD COLUMN {column} {declaration}"
                )
                log.info("database: added %s.%s", table, column)
                backfill = BACKFILLS.get((table, column))
                if backfill is not None:
                    await self.conn.execute(backfill)

    async def _mirror_archived_tables(self) -> None:
        """Schema 70: each archive twin carries every column of its live table, added at boot."""
        for live, archive in ARCHIVED_TABLES.items():
            cur = await self.conn.execute(f"PRAGMA table_info({live})")
            columns = [archive_column(row) for row in await cur.fetchall()]
            present = await self._table_columns(archive)
            if not present:
                extras = [f"{name} {kind}" for name, kind in ARCHIVE_EXTRAS.get(archive, ())]
                body = ", ".join([declared for _, declared in columns] + extras)
                await self.conn.execute(f"CREATE TABLE {archive} ({body})")
                continue
            for name, declared in columns:
                if name not in present:
                    await self.conn.execute(f"ALTER TABLE {archive} ADD COLUMN {declared}")
                    log.info("database: added %s.%s", archive, name)
        for sql in ARCHIVE_INDEXES:
            await self.conn.execute(sql)

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None
