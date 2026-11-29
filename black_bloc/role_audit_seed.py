"""The role audit's two role keys are seeded from the marathon ones, once per guild, at boot."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

import discord

from .actionlog import log_action
from .settings_store import (
    MARATHON_MEMBER_ROLE_IDS_KEY,
    MARATHON_OPTOUT_ROLE_IDS_KEY,
    ROLE_AUDIT_MEMBER_ROLES_KEY,
    ROLE_AUDIT_SKIP_ROLES_KEY,
)

log = logging.getLogger(__name__)

PAIRS: tuple[tuple[str, str], ...] = (
    (ROLE_AUDIT_SKIP_ROLES_KEY, MARATHON_OPTOUT_ROLE_IDS_KEY),
    (ROLE_AUDIT_MEMBER_ROLES_KEY, MARATHON_MEMBER_ROLE_IDS_KEY),
)
BUILD = "role-audit-seed"
MIGRATED_KIND = "settings.migrated"


async def guild_ids(db: Any) -> list[int]:
    cur = await db.conn.execute(
        "SELECT DISTINCT guild_id FROM settings WHERE guild_id NOT IN "
        "(SELECT guild_id FROM role_audit_seeds) ORDER BY 1"
    )
    return [int(row[0]) for row in await cur.fetchall()]


def plan(store: Any, guild_id: int) -> dict[str, Any]:
    """What one guild's seed would copy: only into a key never stored, only a non-blank value."""
    found: dict[str, Any] = {}
    for key, source in PAIRS:
        if store.is_stored(guild_id, key) or not store.is_stored(guild_id, source):
            continue
        value = store.get(guild_id, source)
        if value:
            found[key] = {"from": source, "value": value}
    return found


async def mark(db: Any, guild_id: int, copied: dict[str, Any]) -> None:
    await db.conn.execute(
        "INSERT OR IGNORE INTO role_audit_seeds(guild_id, seeded_at, copied) VALUES (?, ?, ?)",
        (int(guild_id), datetime.now(UTC).isoformat(), json.dumps(copied)),
    )
    await db.conn.commit()


async def seeded(db: Any, guild_id: int) -> bool:
    cur = await db.conn.execute(
        "SELECT 1 FROM role_audit_seeds WHERE guild_id = ?", (int(guild_id),)
    )
    return await cur.fetchone() is not None


async def seed_guild(bot: Any, guild_id: int) -> dict[str, Any]:
    copied = plan(bot.store, guild_id)
    for key, _source in PAIRS:
        if key in copied:
            await bot.store.set(guild_id, key, copied[key]["value"])
    await mark(bot.db, guild_id, copied)
    if copied:
        try:
            await log_action(
                bot,
                discord.Object(id=int(guild_id)),
                "settings.migrated",
                details={"build": BUILD, "copied": copied},
            )
        except Exception as exc:
            log.warning("role audit seed: the log row was not written — %s: %s",
                        type(exc).__name__, exc)
    return copied


async def apply(bot: Any) -> dict[int, dict[str, Any]]:
    """Idempotent: a guild is marked the first time it is looked at and never seeded again."""
    done = {guild_id: await seed_guild(bot, guild_id) for guild_id in await guild_ids(bot.db)}
    copied = {guild_id: one for guild_id, one in done.items() if one}
    if copied:
        log.info("role audit seed: %d guild(s) seeded", len(copied))
    return done


__all__ = ["BUILD", "PAIRS", "apply", "guild_ids", "mark", "plan", "seed_guild", "seeded"]
