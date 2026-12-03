"""Whether an organiser's Report tells both players, decided once under the tournament's lock."""

from __future__ import annotations

import json
import logging
from typing import Any

from . import brackets_store as store_
from .brackets.model import COMPLETE
from .brackets_cards import player_ids
from .settings_store import BRACKETS_REPORT_DM

log = logging.getLogger(__name__)

REPORTED = "brackets_dm_reported"
CHANGED = "brackets_dm_report_changed"


def result_of(match: Any) -> list[Any]:
    return [match.winner, match.score_a, match.score_b, match.forfeit]


def seats_of(match: Any) -> list[Any]:
    return [match.slot_a, match.slot_b]


def mark_of(match: Any, said: str) -> str:
    return json.dumps({"result": result_of(match), "said": said, "seats": seats_of(match)})


def by_name(actor: Any) -> str:
    found = getattr(actor, "display_name", None) or getattr(actor, "name", None)
    return str(found) if found else f"<@{getattr(actor, 'id', '')}>"


def stored(text: Any) -> dict[str, Any]:
    try:
        found = json.loads(text) if text else {}
    except ValueError:
        log.warning("brackets: an unreadable told mark was ignored")
        return {}
    return found if isinstance(found, dict) else {}


async def claimed(
    bot: Any,
    guild: Any,
    row: Any,
    before: Any,
    after: Any,
    was_said: str | None,
    said: str,
    actor: Any,
    people: dict[int, Any],
) -> dict[str, Any] | None:
    """The DM owed for this decision, marked as told before anyone is sent it; else None."""
    if not bot.store.get(guild.id, BRACKETS_REPORT_DM) or after.state != COMPLETE:
        return None
    now = result_of(after)
    if before.state == COMPLETE and result_of(before) == now:
        return None
    last = stored(await store_.told(bot.db, row["id"], after.key))
    if last.get("seats") != seats_of(after):
        last = {}
    if before.state == COMPLETE:
        was = was_said
    elif last and last.get("result") != now:
        was = last.get("said")
    else:
        was = None
    await store_.set_told(bot.db, row["id"], after.key, mark_of(after, said))
    fields = {"set": after.key, "result": said, "by": by_name(actor)}
    if was:
        return {"dm": CHANGED, "users": player_ids(after, people), **fields, "was": was}
    return {"dm": REPORTED, "users": player_ids(after, people), **fields}


async def wiped(bot: Any, guild: Any, row: Any, match: Any, said: str) -> None:
    """A Reset of a complete set remembers the result it clears, whoever decided it."""
    if not bot.store.get(guild.id, BRACKETS_REPORT_DM) or match.state != COMPLETE:
        return
    await store_.set_told(bot.db, row["id"], match.key, mark_of(match, said))


__all__ = ["CHANGED", "REPORTED", "claimed", "mark_of", "wiped"]
