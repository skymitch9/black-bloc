"""A schedule name staff count as BaF with no member behind it, on every schedule."""

from __future__ import annotations

from typing import Any

from ... import marathon as mt
from ...actionlog import log_action
from ...logkinds import VIA_DISCORD, kind_via
from ...panels import Outcome, refusal
from .marathon import (
    actor_id,
    baf_name_by_id,
    baf_names_of,
    cog_of,
    delete_baf_name,
    insert_baf_name,
    list_marathons,
    pairings_of,
    rematched,
)

NO_NAME_CODE = "no_runner"
PAIRED_CODE = "baf_name_paired"
MATCHED_CODE = "baf_name_matched"
NO_SUCH_CODE = "no_such_baf_name"


def clean_name(given: Any) -> str:
    return " ".join(str(given or "").split())[:100]


async def named_row(db: Any, guild_id: int, name: Any) -> Any:
    key = mt.runner_key(name)
    return next(
        (row for row in await baf_names_of(db, guild_id) if row["runner_name"] == key), None
    )


async def clash_of(db: Any, guild_id: int, marathon: Any, name: str) -> Any:
    """The pairing that already decides this name here or everywhere, if any."""
    key = mt.runner_key(name)
    return next(
        (
            row
            for row in await pairings_of(db, guild_id)
            if row["runner_name"] == key and row["marathon_id"] in (None, marathon["id"])
        ),
        None,
    )


async def member_here(bot: Any, guild: Any, marathon: Any, name: str) -> int | None:
    """The real member this name matches on this marathon today, by any route, held or not."""
    key = mt.runner_key(name)
    for _row, _before, after in await cog_of(bot).matched_runs(guild, marathon):
        for person in after:
            if mt.runner_key(person.get("name")) != key:
                continue
            if person.get(mt.NOT_OURS_ID):
                return int(person[mt.NOT_OURS_ID])
            if person.get("user_id") and not mt.is_generic(person):
                return int(person["user_id"])
    return None


async def rematch_everywhere(bot: Any, guild: Any, marathon: Any, actor: Any) -> None:
    """This marathon as a pairing does, then every other active one still ahead."""
    cog = cog_of(bot)
    async with cog.lock(marathon["id"]):
        await rematched(bot, guild, marathon, actor)
    now = cog.clock()
    for other in await list_marathons(bot.db, guild.id):
        if int(other["id"]) == int(marathon["id"]) or not other["active"]:
            continue
        if mt.is_over(other, now):
            continue
        async with cog.lock(other["id"]):
            await rematched(bot, guild, other, actor)


async def mark_baf_name(
    bot: Any, guild: Any, actor: Any, marathon: Any, runner_name: Any, *, via: str = VIA_DISCORD
) -> Outcome:
    name = clean_name(runner_name)
    if not name:
        return refusal(mt.NO_BAF_NAME, NO_NAME_CODE, 422)
    clash = await clash_of(bot.db, guild.id, marathon, name)
    if clash is not None:
        said = mt.BAF_NAME_PAIRED.format(runner=name, member=f"<@{int(clash['user_id'])}>")
        return refusal(said, PAIRED_CODE, 409)
    member = await member_here(bot, guild, marathon, name)
    if member is not None:
        said = mt.BAF_NAME_MATCHED.format(runner=name, member=f"<@{member}>")
        return refusal(said, MATCHED_CODE, 409)
    if await named_row(bot.db, guild.id, name) is not None:
        return Outcome(True, mt.BAF_NAME_ALREADY.format(runner=name))
    name_id = await insert_baf_name(bot.db, guild.id, name, actor_id(actor))
    await log_action(
        bot,
        guild,
        kind_via("marathon.baf_name_marked", via),
        actor=actor,
        details={
            "marathon_id": marathon["id"],
            "baf_name_id": name_id,
            "runner": name,
            "everywhere": True,
            "via": via,
        },
    )
    await rematch_everywhere(bot, guild, marathon, actor)
    return Outcome(True, mt.BAF_NAME_MARKED.format(runner=name), value=name_id)


async def unmark_baf_name(
    bot: Any, guild: Any, actor: Any, marathon: Any, row: Any, *, via: str = VIA_DISCORD
) -> Outcome:
    if row is None or not await delete_baf_name(bot.db, row["id"]):
        return refusal(mt.NO_SUCH_BAF_NAME, NO_SUCH_CODE, 404)
    await log_action(
        bot,
        guild,
        kind_via("marathon.baf_name_unmarked", via),
        actor=actor,
        details={
            "marathon_id": marathon["id"],
            "baf_name_id": row["id"],
            "runner": row["runner_name"],
            "everywhere": True,
            "via": via,
        },
    )
    await rematch_everywhere(bot, guild, marathon, actor)
    return Outcome(True, mt.BAF_NAME_UNMARKED.format(runner=row["runner_name"]))


async def unmark_by_id(
    bot: Any, guild: Any, actor: Any, marathon: Any, name_id: Any, *, via: str = VIA_DISCORD
) -> Outcome:
    row = await baf_name_by_id(bot.db, guild.id, name_id)
    return await unmark_baf_name(bot, guild, actor, marathon, row, via=via)


async def unmark_by_name(
    bot: Any, guild: Any, actor: Any, marathon: Any, name: Any, *, via: str = VIA_DISCORD
) -> Outcome:
    row = await named_row(bot.db, guild.id, name)
    return await unmark_baf_name(bot, guild, actor, marathon, row, via=via)


__all__ = [
    "mark_baf_name",
    "rematch_everywhere",
    "unmark_baf_name",
    "unmark_by_id",
    "unmark_by_name",
]
