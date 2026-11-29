"""The role audit's tables: runs and their rows, confirms, removals, keeps, the announced set."""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from .logkinds import VIA_DISCORD
from .role_audit import Person

PANEL = "panel"
DAILY = "daily"
SITE = "site"
RETURNED = "returned"


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _id(value: Any) -> int | None:
    found = getattr(value, "id", value)
    return int(found) if isinstance(found, int) else None


async def save_run(
    db: Any, guild_id: int, people: Iterable[Person], *, ran_by: Any = None, source: str = PANEL
) -> int:
    listed = list(people)
    roles = sum(len(one.removable) for one in listed)
    cur = await db.conn.execute(
        "INSERT INTO role_audit_runs(guild_id, ran_at, ran_by, source, people, roles) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (int(guild_id), now_iso(), _id(ran_by), source, len(listed), roles),
    )
    run_id = int(cur.lastrowid)
    await db.conn.executemany(
        "INSERT INTO role_audit_run_rows(run_id, guild_id, user_id, name, role_id, verdict, why, "
        "how) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (run_id, int(guild_id), one.user_id, one.name, v.role_id, v.verdict, v.why, v.how)
            for one in listed
            for v in one.verdicts
        ],
    )
    await db.conn.commit()
    return run_id


async def get_run(db: Any, run_id: Any) -> Any:
    cur = await db.conn.execute("SELECT * FROM role_audit_runs WHERE id = ?", (int(run_id),))
    return await cur.fetchone()


async def latest_run(db: Any, guild_id: int) -> Any:
    cur = await db.conn.execute(
        "SELECT * FROM role_audit_runs WHERE guild_id = ? ORDER BY id DESC LIMIT 1",
        (int(guild_id),),
    )
    return await cur.fetchone()


async def run_rows(db: Any, run_id: Any) -> list[Any]:
    cur = await db.conn.execute(
        "SELECT * FROM role_audit_run_rows WHERE run_id = ? ORDER BY id", (int(run_id),)
    )
    return list(await cur.fetchall())


async def run_people(db: Any, run_id: Any) -> list[dict[str, Any]]:
    """The stored list, one entry per person in the order it was listed."""
    found: dict[int, dict[str, Any]] = {}
    for row in await run_rows(db, run_id):
        one = found.setdefault(
            int(row["user_id"]), {"user_id": int(row["user_id"]), "name": row["name"], "rows": []}
        )
        one["rows"].append(row)
    return list(found.values())


async def add_confirm(
    db: Any, guild_id: int, run_id: int, *, by: Any = None, via: str = VIA_DISCORD
) -> int:
    cur = await db.conn.execute(
        "INSERT INTO role_audit_confirms(guild_id, run_id, confirmed_by, confirmed_at, via) "
        "VALUES (?, ?, ?, ?, ?)",
        (int(guild_id), int(run_id), _id(by), now_iso(), via),
    )
    await db.conn.commit()
    return int(cur.lastrowid)


async def get_confirm(db: Any, confirm_id: Any) -> Any:
    cur = await db.conn.execute(
        "SELECT * FROM role_audit_confirms WHERE id = ?", (int(confirm_id),)
    )
    return await cur.fetchone()


async def set_counts(db: Any, confirm_id: int, people: int, roles: int) -> None:
    await db.conn.execute(
        "UPDATE role_audit_confirms SET people = ?, roles = ? WHERE id = ?",
        (int(people), int(roles), int(confirm_id)),
    )
    await db.conn.commit()


async def set_notice(db: Any, confirm_id: int, channel_id: int, message_id: int) -> None:
    await db.conn.execute(
        "UPDATE role_audit_confirms SET notice_channel_id = ?, notice_message_id = ? WHERE id = ?",
        (int(channel_id), int(message_id), int(confirm_id)),
    )
    await db.conn.commit()


async def claim_revert(db: Any, confirm_id: int, by: Any) -> bool:
    """One writer wins: a confirm is reverted once."""
    cur = await db.conn.execute(
        "UPDATE role_audit_confirms SET reverted_at = ?, reverted_by = ? "
        "WHERE id = ? AND reverted_at IS NULL",
        (now_iso(), _id(by), int(confirm_id)),
    )
    await db.conn.commit()
    return bool(cur.rowcount and cur.rowcount > 0)


async def release_revert(db: Any, confirm_id: int) -> None:
    """Discord refused every role, so the press is undone and Revert can be pressed again."""
    await db.conn.execute(
        "UPDATE role_audit_confirms SET reverted_at = NULL, reverted_by = NULL WHERE id = ?",
        (int(confirm_id),),
    )
    await db.conn.commit()


async def claim_removal(
    db: Any,
    *,
    confirm_id: int,
    run_id: int,
    guild_id: int,
    user_id: int,
    role_id: int,
    how: str,
    grants: Any = (),
    by: Any = None,
) -> int | None:
    """The durable row, written before the role comes off; None when that run already took it."""
    cur = await db.conn.execute(
        "INSERT OR IGNORE INTO role_audit_removals(confirm_id, run_id, guild_id, user_id, role_id, "
        "how, grants, removed_at, removed_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            int(confirm_id),
            int(run_id),
            int(guild_id),
            int(user_id),
            int(role_id),
            how,
            json.dumps(list(grants or ())),
            now_iso(),
            _id(by),
        ),
    )
    await db.conn.commit()
    return int(cur.lastrowid) if cur.rowcount and cur.rowcount > 0 else None


async def drop_removal(db: Any, removal_id: int) -> None:
    """Discord refused, so the record goes too: a removal row is a role that really came off."""
    await db.conn.execute("DELETE FROM role_audit_removals WHERE id = ?", (int(removal_id),))
    await db.conn.commit()


async def removed_in_run(db: Any, run_id: int, user_id: int) -> list[Any]:
    cur = await db.conn.execute(
        "SELECT * FROM role_audit_removals WHERE run_id = ? AND user_id = ? ORDER BY id",
        (int(run_id), int(user_id)),
    )
    return list(await cur.fetchall())


async def removals_of(db: Any, confirm_id: int) -> list[Any]:
    cur = await db.conn.execute(
        "SELECT * FROM role_audit_removals WHERE confirm_id = ? ORDER BY id", (int(confirm_id),)
    )
    return list(await cur.fetchall())


async def mark_returned(db: Any, removal_id: int, state: str) -> None:
    await db.conn.execute(
        "UPDATE role_audit_removals SET returned = ?, returned_at = ? WHERE id = ?",
        (state, now_iso(), int(removal_id)),
    )
    await db.conn.commit()


async def history(db: Any, guild_id: int, limit: int = 50) -> list[Any]:
    """Every confirm that took at least one role, newest first."""
    cur = await db.conn.execute(
        "SELECT * FROM role_audit_confirms WHERE guild_id = ? AND roles > 0 "
        "ORDER BY id DESC LIMIT ?",
        (int(guild_id), int(limit)),
    )
    return list(await cur.fetchall())


def grants_of(row: Any) -> list[dict[str, Any]]:
    try:
        found = json.loads(row["grants"] or "[]")
    except (TypeError, ValueError):
        return []
    return [one for one in found if isinstance(one, dict)]


async def keep(db: Any, guild_id: int, user_id: int, *, by: Any = None, reason: Any = None) -> bool:
    cur = await db.conn.execute(
        "INSERT OR IGNORE INTO role_audit_keeps(guild_id, user_id, reason, kept_by, kept_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (int(guild_id), int(user_id), (str(reason).strip() or None) if reason else None,
         _id(by), now_iso()),
    )
    await db.conn.commit()
    return bool(cur.rowcount and cur.rowcount > 0)


async def unkeep(db: Any, guild_id: int, user_id: int) -> bool:
    cur = await db.conn.execute(
        "DELETE FROM role_audit_keeps WHERE guild_id = ? AND user_id = ?",
        (int(guild_id), int(user_id)),
    )
    await db.conn.commit()
    return bool(cur.rowcount and cur.rowcount > 0)


async def kept(db: Any, guild_id: int) -> list[Any]:
    cur = await db.conn.execute(
        "SELECT * FROM role_audit_keeps WHERE guild_id = ? ORDER BY kept_at, user_id",
        (int(guild_id),),
    )
    return list(await cur.fetchall())


async def kept_ids(db: Any, guild_id: int) -> frozenset[int]:
    return frozenset(int(row["user_id"]) for row in await kept(db, guild_id))


async def announced_ids(db: Any, guild_id: int) -> set[int]:
    cur = await db.conn.execute(
        "SELECT user_id FROM role_audit_announced WHERE guild_id = ?", (int(guild_id),)
    )
    return {int(row["user_id"]) for row in await cur.fetchall()}


async def forget_announced(db: Any, guild_id: int, still_listed: Iterable[int]) -> int:
    """A person who left the list is forgotten, so a later return is new again."""
    listed = {int(one) for one in still_listed}
    gone = [one for one in await announced_ids(db, guild_id) if one not in listed]
    await db.conn.executemany(
        "DELETE FROM role_audit_announced WHERE guild_id = ? AND user_id = ?",
        [(int(guild_id), one) for one in gone],
    )
    await db.conn.commit()
    return len(gone)


async def add_announced(db: Any, guild_id: int, user_ids: Iterable[int]) -> None:
    at = now_iso()
    await db.conn.executemany(
        "INSERT OR IGNORE INTO role_audit_announced(guild_id, user_id, announced_at) "
        "VALUES (?, ?, ?)",
        [(int(guild_id), int(one), at) for one in user_ids],
    )
    await db.conn.commit()


async def last_day(db: Any, guild_id: int) -> str | None:
    cur = await db.conn.execute(
        "SELECT last_day FROM role_audit_days WHERE guild_id = ?", (int(guild_id),)
    )
    row = await cur.fetchone()
    return str(row["last_day"]) if row else None


async def set_day(db: Any, guild_id: int, day: str) -> None:
    await db.conn.execute(
        "INSERT OR REPLACE INTO role_audit_days(guild_id, last_day, ran_at) VALUES (?, ?, ?)",
        (int(guild_id), str(day), now_iso()),
    )
    await db.conn.commit()


__all__ = [
    "DAILY",
    "PANEL",
    "RETURNED",
    "SITE",
    "add_announced",
    "add_confirm",
    "announced_ids",
    "claim_removal",
    "claim_revert",
    "drop_removal",
    "forget_announced",
    "get_confirm",
    "get_run",
    "grants_of",
    "history",
    "keep",
    "kept",
    "kept_ids",
    "last_day",
    "latest_run",
    "mark_returned",
    "removals_of",
    "release_revert",
    "removed_in_run",
    "run_people",
    "run_rows",
    "save_run",
    "set_counts",
    "set_day",
    "set_notice",
    "unkeep",
]
