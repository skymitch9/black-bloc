"""Marathon announcements: Runner and Host announcements, who is opted out of the marathon,
each run's own answer and who is written without an @."""

from __future__ import annotations

import json
import logging
from contextlib import nullcontext
from typing import Any

import discord

from ... import marathon as mt
from ... import marathon_announce as ma
from ... import membership, optouts
from ... import spotlight as spot
from ...actionlog import log_action
from ...golive import now_iso
from ...logkinds import VIA_DISCORD, VIA_WEBSITE, kind_via
from ...panels import Outcome, refusal
from ...pb_feed import plain as unlinked
from ...settings_store import (
    MARATHON_ANNOUNCE_BUTTON_MENTION_KEY,
    MARATHON_ANNOUNCE_BUTTON_PLAIN_KEY,
    MARATHON_ANNOUNCE_BUTTON_RUN_DEFAULT_KEY,
    MARATHON_ANNOUNCE_BUTTON_RUN_IN_KEY,
    MARATHON_ANNOUNCE_BUTTON_RUN_OUT_KEY,
    MARATHON_ANNOUNCE_OPTED_IN_SAID_KEY,
    MARATHON_ANNOUNCE_OPTED_OUT_SAID_KEY,
    MARATHON_ANNOUNCE_PICK_KEY,
    MARATHON_ANNOUNCE_RUN_DEFAULT_SAID_KEY,
    MARATHON_ANNOUNCE_RUN_IN_SAID_KEY,
    MARATHON_ANNOUNCE_RUN_OUT_SAID_KEY,
    MARATHON_ANNOUNCE_STATE_LINE_KEY,
    MARATHON_ANNOUNCE_STATE_NO_KEY,
    MARATHON_ANNOUNCE_STATE_PLAIN_KEY,
    MARATHON_ANNOUNCE_STATE_YES_KEY,
    MARATHON_ANNOUNCE_WHY_COUCH_OFF_KEY,
    MARATHON_ANNOUNCE_WHY_DEFAULT_KEY,
    MARATHON_ANNOUNCE_WHY_HOSTS_OFF_KEY,
    MARATHON_ANNOUNCE_WHY_MARATHON_KEY,
    MARATHON_ANNOUNCE_WHY_OFF_KEY,
    MARATHON_ANNOUNCE_WHY_OPTOUT_KEY,
    MARATHON_ANNOUNCE_WHY_RUN_KEY,
    MARATHON_ANNOUNCEMENTS_DEFAULT_KEY,
    MARATHON_BAF_OVERRIDE_BUTTON_KEY,
    MARATHON_BAF_OVERRIDE_CLEAR_BUTTON_KEY,
    MARATHON_BAF_OVERRIDE_CLEARED_SAID_KEY,
    MARATHON_BAF_OVERRIDE_NEEDS_REASON_KEY,
    MARATHON_BAF_OVERRIDE_NO_REASON_KEY,
    MARATHON_BAF_OVERRIDE_REASON_LABEL_KEY,
    MARATHON_BAF_OVERRIDE_REASON_TITLE_KEY,
    MARATHON_BAF_OVERRIDE_SET_SAID_KEY,
    MARATHON_BAF_OVERRIDE_WORD_KEY,
    MARATHON_COUCH_ANNOUNCEMENTS_KEY,
    MARATHON_HOST_ANNOUNCEMENTS_DEFAULT_KEY,
    MARATHON_MENTION_ON_SAID_KEY,
    MARATHON_MENTION_PEOPLE_KEY,
    MARATHON_MENTION_PLAIN_SAID_KEY,
    MARATHON_NOT_BAF_MEMBER_WORD_KEY,
    MARATHON_NOT_BAF_ROLE_WORD_KEY,
    MARATHON_OVERRIDE_CLEARED_BY_OPTOUT_KEY,
)
from .marathon import (
    NO_SUCH,
    NO_SUCH_RUN_CODE,
    baf_overrides,
    cog_of,
    get_marathon,
    list_marathons,
    member_rule_timed,
    pairings_of,
    run_by_id,
    runs_of,
    said_default,
    sync_runs,
    update_marathon,
    update_run,
)

log = logging.getLogger(__name__)

LABEL_KEYS = {
    ma.IN: MARATHON_ANNOUNCE_BUTTON_RUN_IN_KEY,
    ma.OUT: MARATHON_ANNOUNCE_BUTTON_RUN_OUT_KEY,
    ma.DEFAULT: MARATHON_ANNOUNCE_BUTTON_RUN_DEFAULT_KEY,
    ma.PLAIN: MARATHON_ANNOUNCE_BUTTON_PLAIN_KEY,
    ma.MENTION: MARATHON_ANNOUNCE_BUTTON_MENTION_KEY,
}
STATE_KEYS = {
    "line": MARATHON_ANNOUNCE_STATE_LINE_KEY,
    "yes": MARATHON_ANNOUNCE_STATE_YES_KEY,
    "no": MARATHON_ANNOUNCE_STATE_NO_KEY,
    ma.PLAIN: MARATHON_ANNOUNCE_STATE_PLAIN_KEY,
    ma.WHY_DEFAULT: MARATHON_ANNOUNCE_WHY_DEFAULT_KEY,
    ma.WHY_RUN: MARATHON_ANNOUNCE_WHY_RUN_KEY,
    ma.WHY_MARATHON: MARATHON_ANNOUNCE_WHY_MARATHON_KEY,
    ma.WHY_ANNOUNCE: MARATHON_ANNOUNCE_WHY_OPTOUT_KEY,
    ma.WHY_RUNNERS_OFF: MARATHON_ANNOUNCE_WHY_OFF_KEY,
    ma.WHY_HOSTS_OFF: MARATHON_ANNOUNCE_WHY_HOSTS_OFF_KEY,
    ma.WHY_COUCH_OFF: MARATHON_ANNOUNCE_WHY_COUCH_OFF_KEY,
}
RUN_SAID = {
    ma.IN: MARATHON_ANNOUNCE_RUN_IN_SAID_KEY,
    ma.OUT: MARATHON_ANNOUNCE_RUN_OUT_SAID_KEY,
    None: MARATHON_ANNOUNCE_RUN_DEFAULT_SAID_KEY,
}
MENTION_SAID = {
    ma.PLAIN: MARATHON_MENTION_PLAIN_SAID_KEY,
    ma.MENTION: MARATHON_MENTION_ON_SAID_KEY,
}
OVERRIDE_SAID = {
    True: MARATHON_BAF_OVERRIDE_SET_SAID_KEY,
    False: MARATHON_BAF_OVERRIDE_CLEARED_SAID_KEY,
}
NOT_A_MEMBER = "Nobody with the id **{given}** is in the server, so nothing was changed."
NOT_A_MEMBER_CODE = "not_a_member"
NEEDS_REASON_CODE = "reason_needed"
REASON_MAX = 300
CLEARED_BY_OPTOUT = "marathon.override_cleared_by_optout"
WOULD_HOLD = "marathon.would_hold_out"


def announces(bot: Any, guild_id: int, marathon: Any) -> bool:
    return ma.announces(marathon, bot.store.get(guild_id, MARATHON_ANNOUNCEMENTS_DEFAULT_KEY))


def anyone_announced(bot: Any, guild_id: int, marathon: Any) -> bool:
    found = policy_of(bot, guild_id, marathon)
    return found.runners_on or found.hosts_on


def policy_of(bot: Any, guild_id: int, marathon: Any) -> ma.Policy:
    return ma.policy(
        marathon,
        runners_default=bot.store.get(guild_id, MARATHON_ANNOUNCEMENTS_DEFAULT_KEY),
        hosts_default=bot.store.get(guild_id, MARATHON_HOST_ANNOUNCEMENTS_DEFAULT_KEY),
        mention_default=bot.store.get(guild_id, MARATHON_MENTION_PEOPLE_KEY),
        silent=optouts.silenced(getattr(bot, "db", None), guild_id),
        couch_default=bot.store.get(guild_id, MARATHON_COUCH_ANNOUNCEMENTS_KEY),
    )


def posted_people(bot: Any, guild_id: int, marathon: Any, row: Any) -> list[dict[str, Any]]:
    return ma.posted(row, policy_of(bot, guild_id, marathon))


def words(bot: Any, guild_id: int, key: str, **fields: Any) -> str:
    return mt.render(bot.store.get(guild_id, key), said_default(key), **fields).text


def display_name(guild: Any, user_id: int, fallback: str) -> str:
    getter = getattr(guild, "get_member", None)
    member = getter(int(user_id)) if getter is not None else None
    return str(getattr(member, "display_name", "") or fallback)


def plain_name(person: dict[str, Any]) -> str:
    """A person's name as plain text, the one a highlight's {runner} shows: no markdown, no
    mention, no address that links."""
    return discord.utils.escape_mentions(unlinked(person.get("name") or person["user_id"]))


def named(found: ma.Policy, people: Any, frozen: Any = None) -> list[dict[str, Any]]:
    """The people as a public post writes them: `plain` on whoever is written without an @.
    `frozen` is how a finished post already wrote each of them."""
    kept = []
    for one in people or ():
        member = int(one["user_id"])
        plain = (frozen or {}).get(member)
        if plain is None:
            plain = found.plain(member)
        person = {key: value for key, value in dict(one).items() if key != "plain"}
        kept.append(person | {"plain": plain_name(person)} if plain else person)
    return kept


def as_written(recorded: Any) -> list[dict[str, Any]]:
    """A post's own record of who it names, as the post wrote them."""
    return named(
        ma.Policy(), recorded, {int(one["user_id"]): bool(one["plain"]) for one in recorded or ()}
    )


def frozen_of(recorded: Any, done: bool) -> dict[int, bool]:
    if not done:
        return {}
    return {
        int(one["user_id"]): bool(one["plain"]) for one in recorded or () if isinstance(one, dict)
    }


def recorded_ids(recorded: Any) -> list[int] | None:
    if recorded is None:
        return None
    return [int(one["user_id"] if isinstance(one, dict) else one) for one in recorded]


def people_for(
    bot: Any,
    guild: Any,
    marathon: Any,
    row: Any,
    *,
    standing: bool = False,
    recorded: Any = None,
    moved: Any = (),
) -> list[dict[str, Any]]:
    """Everyone of ours a run's public post names. `standing` is a post already up, weighed
    against its own record of who it names (`recorded`) and who a move was aimed at."""
    found = policy_of(bot, guild.id, marathon)
    if not standing:
        return named(found, ma.run_people(row, found))
    people = ma.run_standing(row, found, recorded_ids(recorded), moved)
    return named(found, people, frozen_of(recorded, mt._cell(row, "state") == mt.DONE))


def speaking(
    bot: Any,
    guild: Any,
    marathon: Any,
    block: Any,
    *,
    standing: bool = False,
    recorded: Any = None,
    moved: Any = (),
    done: bool = False,
) -> list[dict[str, Any]]:
    """The hosts a block's public posts name; `standing`, `recorded` and `moved` as for a run."""
    found = policy_of(bot, guild.id, marathon)
    if not standing:
        return named(found, ma.block_people(block, found))
    people = ma.block_standing(block, found, recorded_ids(recorded), moved)
    return named(found, people, frozen_of(recorded, done))


def labels_of(bot: Any, guild_id: int) -> dict[str, str]:
    return {to: str(bot.store.get(guild_id, key)) for to, key in LABEL_KEYS.items()}


def controls_of(bot: Any, guild: Any, marathon: Any, row: Any) -> tuple:
    """The per-person moves a run's post carries, as buttons or as one menu."""
    made = ma.moves(
        marathon["id"], row, policy_of(bot, guild.id, marathon), labels_of(bot, guild.id)
    )
    return ma.laid_out(marathon["id"], row, made, words(bot, guild.id, MARATHON_ANNOUNCE_PICK_KEY))


def state_lines(bot: Any, guild: Any, marathon: Any, row: Any, *, only: Any = None) -> list[str]:
    said = {name: str(bot.store.get(guild.id, key)) for name, key in STATE_KEYS.items()}
    return ma.state_lines(row, policy_of(bot, guild.id, marathon), said, only=only)


def person_state(
    bot: Any, guild: Any, marathon: Any, row: Any, user_id: Any
) -> dict[str, Any] | None:
    """One BaF person on one run as the site draws them: announced or not, why, in the state
    line's own words, and the one move their answer can take."""
    found = policy_of(bot, guild.id, marathon)
    person = next((one for one in ma.baf_on(row) if str(one["user_id"]) == str(user_id)), None)
    if person is None:
        return None
    said = ma.verdict(found, row, person["user_id"], person["role"])
    move = ma.run_move(found, row, person)
    name = str(person.get("name") or person["user_id"])
    lines = state_lines(bot, guild, marathon, row, only=person["user_id"])
    return {
        "role": person["role"],
        "answer": ma.run_answers(row).get(int(person["user_id"])),
        "announced": said.yes,
        "why": said.why,
        "said": lines[0] if lines else None,
        "move": move if ma.shown(row) else None,
        "move_label": mt.render(labels_of(bot, guild.id)[move], "{name}", name=name).text,
    }


def mention_state(bot: Any, guild: Any, marathon: Any, user_id: Any, name: str) -> dict[str, Any]:
    """How a BaF person's name is written on this marathon, and the move that changes it."""
    found = policy_of(bot, guild.id, marathon)
    plain = found.plain(user_id)
    move = ma.MENTION if plain else ma.PLAIN
    return {
        "plain": plain,
        "own": (found.mentions or {}).get(int(user_id)),
        "move": move,
        "move_label": mt.render(labels_of(bot, guild.id)[move], "{name}", name=name).text,
    }


async def baf_people(bot: Any, guild: Any, marathon: Any) -> dict[int, str]:
    """Everyone the marathon could announce: its BaF runners and its BaF hosts."""
    from .marathon_host_highlights import hosts_of

    found: dict[int, str] = {}
    for row in await runs_of(bot.db, marathon["id"]):
        for one in mt.ours(mt.people_of(row)):
            if not mt.is_generic(one):
                found.setdefault(int(one["user_id"]), str(one.get("name") or one["user_id"]))
    for user_id, name in (await hosts_of(bot, guild, marathon)).items():
        if not mt.is_generic(user_id):
            found.setdefault(int(user_id), name)
    return found


async def followed(cog: Any, guild: Any, marathon: Any, ids: Any, *, actor: Any, via: str) -> None:
    from .marathon_host_highlights import follow_opt as hosts_follow
    from .marathon_public import follow_opt as runners_follow
    from .marathon_reminder_posts import follow_opt as reminders_follow

    await runners_follow(cog, guild, marathon, ids, actor=actor, via=via)
    await hosts_follow(cog, guild, marathon, ids, actor=actor, via=via)
    await reminders_follow(cog, guild, marathon, ids)


async def set_opt_out(
    bot: Any,
    guild: Any,
    actor: Any,
    marathon: Any,
    user_ids: Any,
    out: Any,
    *,
    via: str = VIA_DISCORD,
) -> Outcome:
    """The one writer of a marathon's opt-outs: the runner post's button, the People slot view
    and the site all come here. It posts nothing; a highlight that names nobody any more is
    taken down, and one taken down comes back in place on opting back in."""
    wanted = ma.clean_opt(out)
    if wanted is None:
        return refusal(ma.BAD_OPT, ma.BAD_OPT_CODE, 422)
    cog = cog_of(bot)
    async with cog.lock(marathon["id"]):
        fresh = await get_marathon(bot.db, guild.id, marathon["id"])
        if fresh is None:
            return refusal(mt.NO_SUCH_MARATHON.format(given=marathon["id"]), NO_SUCH, 404)
        known = await baf_people(bot, guild, fresh)
        ids = [one for one in dict.fromkeys(int(one) for one in user_ids) if one in known]
        if not ids:
            return refusal(ma.NOT_BAF.format(marathon=fresh["name"]), ma.NOT_BAF_CODE, 404)
        was = ma.opted_out(fresh)
        now = ma.toggled(was, ids, wanted)
        if now != was:
            await update_marathon(bot.db, fresh["id"], **{ma.OPTED: ma.dump(now)})
            fresh = await get_marathon(bot.db, guild.id, fresh["id"])
            await log_action(
                bot,
                guild,
                kind_via(
                    "marathon.announce_opted_out" if wanted else "marathon.announce_opted_in", via
                ),
                actor=actor,
                details={
                    "marathon_id": fresh["id"],
                    "name": fresh["name"],
                    "members": ids,
                    "via": via,
                },
            )
            await followed(cog, guild, fresh, ids, actor=actor, via=via)
        await cog.sync_board(guild, fresh)
    names = ", ".join(display_name(guild, one, known[one]) for one in ids)
    key = MARATHON_ANNOUNCE_OPTED_OUT_SAID_KEY if wanted else MARATHON_ANNOUNCE_OPTED_IN_SAID_KEY
    return Outcome(True, words(bot, guild.id, key, name=names, marathon=fresh["name"]))


async def set_run_answer(
    bot: Any,
    guild: Any,
    actor: Any,
    marathon: Any,
    run_id: Any,
    user_id: Any,
    to: Any,
    *,
    via: str = VIA_DISCORD,
) -> Outcome:
    """The one writer of a run's own answer for a person: announce them for this run, do not,
    or back to the default. It posts nothing; the highlights follow as for an opt-out. A run
    that is over takes no answer."""
    understood, wanted = ma.clean_run(to)
    if not understood:
        return refusal(ma.BAD_RUN, ma.BAD_RUN_CODE, 422)
    cog = cog_of(bot)
    async with cog.lock(marathon["id"]):
        fresh = await get_marathon(bot.db, guild.id, marathon["id"])
        if fresh is None:
            return refusal(mt.NO_SUCH_MARATHON.format(given=marathon["id"]), NO_SUCH, 404)
        row = await run_by_id(bot.db, fresh["id"], run_id)
        if row is None:
            return refusal(mt.NO_SUCH_RUN.format(name=fresh["name"]), NO_SUCH_RUN_CODE, 404)
        person = next(
            (one for one in ma.baf_on(row) if str(one["user_id"]) == str(user_id).strip()), None
        )
        if person is None or mt.is_generic(person):
            return refusal(ma.NOT_ON_RUN.format(game=row["game"]), ma.NOT_ON_RUN_CODE, 404)
        over = ma.over(row)
        if over is not None:
            return refusal(over, ma.RUN_OVER_CODE, 409)
        member = int(person["user_id"])
        answers = ma.run_answers(row)
        was = answers.get(member)
        if was != wanted:
            await update_run(
                bot.db,
                row["id"],
                **{ma.RUN_ANSWERS: ma.dump_answers(ma.answered(answers, member, wanted))},
            )
            await log_action(
                bot,
                guild,
                kind_via("marathon.announce_run_set", via),
                actor=actor,
                target=member,
                details={
                    "marathon_id": fresh["id"],
                    "name": fresh["name"],
                    "run_id": row["id"],
                    "game": row["game"],
                    "member": member,
                    "from": was or ma.DEFAULT,
                    "to": wanted or ma.DEFAULT,
                    "via": via,
                },
            )
            await followed(cog, guild, fresh, [member], actor=actor, via=via)
        await cog.sync_board(guild, fresh)
    name = display_name(guild, member, str(person.get("name") or member))
    return Outcome(
        True,
        words(bot, guild.id, RUN_SAID[wanted], name=name, game=row["game"], marathon=fresh["name"]),
    )


async def set_mention(
    bot: Any,
    guild: Any,
    actor: Any,
    marathon: Any,
    user_id: Any,
    to: Any,
    *,
    via: str = VIA_DISCORD,
) -> Outcome:
    """The one writer of how a person's name is written in a marathon's public posts: as an @,
    or as plain text. Posts already up are rewritten in place; nothing new is posted."""
    from .marathon_host_highlights import sync_host_highlights
    from .marathon_public import sync_highlights
    from .marathon_reminder_posts import sync_reminders

    wanted = ma.clean_mention(to)
    if wanted is None:
        return refusal(ma.BAD_MENTION, ma.BAD_MENTION_CODE, 422)
    cog = cog_of(bot)
    async with cog.lock(marathon["id"]):
        fresh = await get_marathon(bot.db, guild.id, marathon["id"])
        if fresh is None:
            return refusal(mt.NO_SUCH_MARATHON.format(given=marathon["id"]), NO_SUCH, 404)
        known = await baf_people(bot, guild, fresh)
        member = next((one for one in known if str(one) == str(user_id).strip()), None)
        if member is None:
            return refusal(ma.NOT_BAF.format(marathon=fresh["name"]), ma.NOT_BAF_CODE, 404)
        found = policy_of(bot, guild.id, fresh)
        was = ma.PLAIN if found.plain(member) else ma.MENTION
        stored = ma.answered(
            ma.mentions(fresh), member, ma.mention_stored(wanted, found.mention_default)
        )
        if stored != ma.mentions(fresh):
            await update_marathon(bot.db, fresh["id"], **{ma.MENTIONS: ma.dump_answers(stored)})
            fresh = await get_marathon(bot.db, guild.id, fresh["id"])
        if was != wanted:
            await log_action(
                bot,
                guild,
                kind_via("marathon.mention_set", via),
                actor=actor,
                target=member,
                details={
                    "marathon_id": fresh["id"],
                    "name": fresh["name"],
                    "member": member,
                    "from": was,
                    "to": wanted,
                    "via": via,
                },
            )
            await sync_highlights(cog, guild, fresh)
            await sync_host_highlights(cog, guild, fresh)
            await sync_reminders(cog, guild, fresh)
        await cog.sync_board(guild, fresh)
    name = display_name(guild, member, known[member])
    return Outcome(
        True, words(bot, guild.id, MENTION_SAID[wanted], name=name, marathon=fresh["name"])
    )


def ours_and_held(rows: Any) -> tuple[set[int], set[int]]:
    """Who is of ours on a marathon's runs, and who a role keeps out of it."""
    ours: set[int] = set()
    held: set[int] = set()
    for row in rows:
        people = mt.people_of(row)
        ours |= {int(one["user_id"]) for one in mt.ours(people)}
        held |= {int(one[mt.NOT_OURS_ID]) for one in people if one.get(mt.NOT_OURS_ID)}
    return (ours, held)


async def role_rematch(
    bot: Any, guild: Any, *, actor: Any = None, via: str = VIA_DISCORD
) -> dict[str, list[int]]:
    """Every marathon still ahead is matched again once who is not BaF changed."""
    cog = cog_of(bot)
    if cog is None or not bot.db.is_connected:
        return {"out": [], "in": [], "marathons": []}
    now = cog.clock()
    ahead = [
        listed
        for listed in await list_marathons(bot.db, guild.id)
        if listed["active"] and not mt.is_over(listed, now)
    ]
    found = await rule_rematch(bot, guild, ahead, actor=actor, via=via)
    return {key: found[key] for key in ("out", "in", "marathons")}


async def rule_rematch(
    bot: Any,
    guild: Any,
    marathons: Any,
    *,
    actor: Any = None,
    via: str = VIA_DISCORD,
    read: bool = False,
    locked: bool = False,
) -> dict[str, Any]:
    """The one follow-up of a rematch: whoever a rule now holds out or lets back has their public
    posts follow the opt-out's own path, logged once. `locked`: the caller holds the marathon's
    lock and syncs its runs; `read`: a schedule read, where only the rules' moves are followed.
    In shadow it is main's: a read or a staff move only re-matches, the rest follows `ours`."""
    cog = cog_of(bot)
    locked = locked or read
    as_main = ma.acting_mode(bot.store, guild.id) == ma.RULE_SHADOW
    found: dict[str, Any] = {"out": [], "in": [], "marathons": [], "matched": 0}
    went_out: set[int] = set()
    came_in: set[int] = set()
    for listed in marathons:
        async with nullcontext() if locked else cog.lock(listed["id"]):
            fresh = await get_marathon(bot.db, guild.id, listed["id"])
            if fresh is None:
                continue
            ours, held = ours_and_held(await runs_of(bot.db, fresh["id"]))
            found["matched"] += await cog.rematch(guild, fresh)
            if as_main and locked:
                continue
            now_ours, now_held = ours_and_held(await runs_of(bot.db, fresh["id"]))
            moved = (ours ^ now_ours) if as_main else held ^ now_held
            if ours == now_ours and held == now_held:
                continue
            found["marathons"].append(int(fresh["id"]))
            went_out |= now_held - held
            came_in |= held - now_held
            if moved and not read and not as_main:
                moved |= ours ^ now_ours
            fresh = await get_marathon(bot.db, guild.id, fresh["id"])
            if not locked:
                await sync_runs(bot, guild, fresh, actor=actor)
            if moved:
                try:
                    await followed(cog, guild, fresh, moved, actor=actor, via=via)
                except Exception as exc:
                    log.warning(
                        "marathon: the rules' follow-up on marathon %s did not finish - %s",
                        fresh["id"],
                        spot.reason_of(exc),
                    )
            if not locked:
                await cog.sync_board(guild, fresh)
    found["out"] = sorted(went_out)
    found["in"] = sorted(came_in)
    for out, members in ((True, went_out), (False, came_in)):
        if not members:
            continue
        await log_action(
            bot,
            guild,
            kind_via("marathon.role_opted_out" if out else "marathon.role_opted_in", via),
            actor=actor,
            details={"members": sorted(members), "marathons": found["marathons"], "via": via},
        )
    await noted(bot, guild)
    return found


async def noted(bot: Any, guild: Any) -> None:
    """`note_would_hold`, never in the way of whatever called it."""
    try:
        await note_would_hold(bot, guild)
    except Exception as exc:
        log.warning(
            "marathon: the would-hold note for %s did not finish - %s",
            guild.id,
            spot.reason_of(exc),
        )


async def note_would_hold(bot: Any, guild: Any) -> None:
    """In shadow, one log row each time the people the Member rule would hold out change."""
    if ma.rule_mode(bot.store, guild.id) != ma.RULE_SHADOW:
        return
    if membership.roster(guild, bot.store).members is None:
        return
    state = await member_rule_state(bot, guild)
    would = [one for one in state["people"] if one["left_out"]]
    members = sorted(int(one["user_id"]) for one in would)
    last = await last_would_hold(bot.db, guild.id)
    if last == members or (last is None and not members):
        return
    await log_action(
        bot,
        guild,
        "marathon.would_hold_out",
        details={
            "members": members,
            "new": sorted(int(one["user_id"]) for one in would if not one["held_now"]),
            "names": [one["member_name"] for one in would],
        },
    )


async def last_would_hold(db: Any, guild_id: int) -> list[int] | None:
    cur = await db.conn.execute(
        "SELECT details FROM action_log WHERE guild_id = ? AND kind = ? ORDER BY id DESC LIMIT 1",
        (int(guild_id), WOULD_HOLD),
    )
    row = await cur.fetchone()
    if row is None:
        return None
    try:
        return sorted(int(one) for one in json.loads(row["details"] or "{}").get("members") or ())
    except (TypeError, ValueError, AttributeError):
        return []


async def roles_changed(bot: Any, guild_id: Any, key: str, value: Any, by: Any) -> None:
    """marathon_optout_role_ids, marathon_optout_except_role_ids, the Member roles or
    marathon_member_rule_mode were changed."""
    guild = bot.get_guild(int(guild_id))
    if guild is None:
        return
    actor = guild.get_member(int(by)) if by else None
    await role_rematch(bot, guild, actor=actor or by, via=VIA_WEBSITE)


async def member_roles_changed(bot: Any, before: Any, after: Any) -> None:
    """A member's standing under marathon_optout_role_ids (less the except roles) or as a Member
    flipped."""
    guild = getattr(after, "guild", None)
    if guild is None or getattr(after, "bot", False) or not bot.db.is_connected:
        return
    wanted = ma.optout_roles(guild, bot.store)
    excepted = ma.except_roles(guild, bot.store)
    was = ma.left_by_optout(before, wanted, excepted)
    now = ma.left_by_optout(after, wanted, excepted)
    if not wanted or was == now:
        await member_rule_flipped(bot, guild, before, after)
        return
    if int(after.id) in await baf_overrides(bot.db):
        gained = (membership.worn(after) - membership.worn(before)) & wanted
        if not now or not gained or not await clear_by_optout(bot, guild, after):
            return
    await role_rematch(bot, guild, via=VIA_DISCORD)


async def member_rule_flipped(bot: Any, guild: Any, before: Any, after: Any) -> None:
    """Their standing under the acting rule flipped; nothing for someone staff count as BaF
    anyway. In shadow a Member-role move alone only notes the would-be list."""
    mode = ma.acting_mode(bot.store, guild.id)
    roles = membership.role_ids(bot.store, guild.id)
    if mode is None or membership.worn(before) == membership.worn(after):
        return
    member_moved = membership.is_member(before, roles) != membership.is_member(after, roles)
    if mode == ma.RULE_SHADOW:
        timed = await member_rule_timed(bot, guild)
        if ma.left_by_member_rule(before, roles, timed) == ma.left_by_member_rule(
            after, roles, timed
        ):
            if member_moved:
                await noted(bot, guild)
            return
    elif not member_moved:
        return
    if int(after.id) in await baf_overrides(bot.db):
        if mode == ma.RULE_SHADOW and member_moved:
            await noted(bot, guild)
        return
    await role_rematch(bot, guild, via=VIA_DISCORD)


async def timed_list_changed(bot: Any, guild: Any, *, actor: Any = None, via: str) -> None:
    """The timed list gained or lost a role; only the shadow rule reads it."""
    if ma.acting_mode(bot.store, guild.id) == ma.RULE_SHADOW:
        await role_rematch(bot, guild, actor=actor, via=via)


async def member_left(bot: Any, member: Any) -> None:
    """A Member left the server: they are not BaF any more."""
    guild = getattr(member, "guild", None)
    if guild is None or getattr(member, "bot", False) or not bot.db.is_connected:
        return
    mode = ma.acting_mode(bot.store, guild.id)
    if mode is None or not membership.is_member(member, membership.role_ids(bot.store, guild.id)):
        return
    if int(member.id) in await baf_overrides(bot.db):
        return
    if mode == ma.RULE_SHADOW:
        await noted(bot, guild)
        return
    await role_rematch(bot, guild, via=VIA_DISCORD)


async def members_loaded(bot: Any, guilds: Any = None) -> None:
    """At ready, and at the first tick that finds a guild's member list loaded: with the mode on
    the Member rule is applied to everyone; in shadow the would-be list is noted."""
    cog = cog_of(bot)
    waiting = getattr(cog, "member_rule_waiting", set())
    for guild in list(getattr(bot, "guilds", None) or () if guilds is None else guilds):
        mode = ma.acting_mode(bot.store, guild.id)
        if mode is None:
            waiting.discard(int(guild.id))
            continue
        if not membership.loaded(guild):
            waiting.add(int(guild.id))
            continue
        waiting.discard(int(guild.id))
        try:
            if mode == ma.RULE_SHADOW:
                await noted(bot, guild)
            else:
                await role_rematch(bot, guild, via=VIA_DISCORD)
        except Exception as exc:
            log.warning(
                "marathon member rule: the ready rematch of %s failed - %s: %s",
                guild.id,
                type(exc).__name__,
                exc,
            )


async def clear_by_optout(bot: Any, guild: Any, member: Any) -> bool:
    """Latest act wins: the person put the opt-out role on after staff counted them in."""
    cur = await bot.db.conn.execute(
        "DELETE FROM marathon_baf_overrides WHERE user_id = ?", (int(member.id),)
    )
    await bot.db.conn.commit()
    if not cur.rowcount:
        return False
    role = ma.optout_role_of(member, guild, bot.store)
    name = display_name(guild, int(member.id), str(member.id))
    await log_action(
        bot,
        guild,
        "marathon.override_cleared_by_optout",
        target=member,
        reason=words(
            bot,
            guild.id,
            MARATHON_OVERRIDE_CLEARED_BY_OPTOUT_KEY,
            name=name,
            role=getattr(role, "name", ""),
        ),
        details={"member": int(member.id), "role_id": getattr(role, "id", None)},
        notify=True,
    )
    return True


RULE_ROLE = "role"
RULE_OVERRIDE = "override"
MOVE_SET = "set"
MOVE_CLEAR = "clear"


def baf_rule(
    bot: Any, guild: Any, *, held: Any = None, user_id: Any = None, overrides: Any = ()
) -> dict[str, Any] | None:
    """How the site draws the role rule on one person: left out by a role (`held`), or counted
    as BaF anyway, with the one move that changes it; None when the rule is not about them."""
    if held:
        member = guild.get_member(int(held))
        role = ma.optout_role_of(member, guild, bot.store)
        return {
            "state": RULE_ROLE,
            "user_id": str(int(held)),
            "member_name": display_name(guild, int(held), str(held)),
            "said": held_said(bot, guild, member, role),
            "move": MOVE_SET,
            "move_label": words(bot, guild.id, MARATHON_BAF_OVERRIDE_BUTTON_KEY),
            "reason_title": words(bot, guild.id, MARATHON_BAF_OVERRIDE_REASON_TITLE_KEY),
            "reason_label": words(bot, guild.id, MARATHON_BAF_OVERRIDE_REASON_LABEL_KEY),
        }
    if user_id and int(user_id) in {int(one) for one in overrides or ()}:
        return {
            "state": RULE_OVERRIDE,
            "user_id": str(int(user_id)),
            "member_name": display_name(guild, int(user_id), str(user_id)),
            "said": words(bot, guild.id, MARATHON_BAF_OVERRIDE_WORD_KEY),
            "move": MOVE_CLEAR,
            "move_label": words(bot, guild.id, MARATHON_BAF_OVERRIDE_CLEAR_BUTTON_KEY),
        }
    return None


def held_said(bot: Any, guild: Any, member: Any, role: Any) -> str:
    """The opt-out role's reason wins; otherwise not a Member, or no longer in the server."""
    members = membership.role_list(bot.store, guild.id)
    if role is None and members:
        named = guild.get_role(members[0]) if hasattr(guild, "get_role") else None
        return words(
            bot, guild.id, MARATHON_NOT_BAF_MEMBER_WORD_KEY, role=getattr(named, "name", "")
        )
    return words(bot, guild.id, MARATHON_NOT_BAF_ROLE_WORD_KEY, role=getattr(role, "name", ""))


def override_reason(bot: Any, guild: Any, row: Any) -> str:
    reason = str(mt._cell(row, "reason") or "").strip()
    return reason or words(bot, guild.id, MARATHON_BAF_OVERRIDE_NO_REASON_KEY)


async def known_ids(
    bot: Any, guild: Any, *, active_only: bool = True
) -> tuple[set[int], set[int]]:
    """(matched, paired): who a marathon's runs name and who a pairing names."""
    paired = {int(row["user_id"]) for row in await pairings_of(bot.db, guild.id)}
    return (await matched_ids(bot, guild, active_only=active_only), paired)


async def matched_ids(bot: Any, guild: Any, *, active_only: bool = True) -> set[int]:
    """Every real person on a run of a marathon, matched or held out; active ones by default."""
    found: set[int] = set()
    for listed in await list_marathons(bot.db, guild.id):
        if active_only and not listed["active"]:
            continue
        for row in await runs_of(bot.db, listed["id"]):
            for person in mt.people_of(row):
                for one in (person.get("user_id"), person.get(mt.NOT_OURS_ID)):
                    if one and not mt.is_generic(one):
                        found.add(int(one))
    return found


async def held_ids(bot: Any, guild: Any) -> set[int]:
    """Everyone a run of an active marathon holds out today."""
    found: set[int] = set()
    for listed in await list_marathons(bot.db, guild.id):
        if listed["active"]:
            found |= ours_and_held(await runs_of(bot.db, listed["id"]))[1]
    return found


async def member_rule_state(bot: Any, guild: Any) -> dict[str, Any]:
    """Everyone a marathon matched or pairs, and everyone staff count as BaF anyway, against the
    Member rule; read even while it is off."""
    roster = membership.roster(guild, bot.store)
    overrides = await baf_overrides(bot.db)
    matched, paired = await known_ids(bot, guild)
    held = await held_ids(bot, guild)
    loaded = membership.loaded(guild)
    people = []
    for member_id in sorted(matched | paired | set(overrides)):
        member = guild.get_member(member_id)
        if getattr(member, "bot", False):
            continue
        standing = roster.standing(member_id)
        people.append(
            {
                "user_id": str(member_id),
                "username": str(getattr(member, "name", "") or "") or None,
                "member_name": display_name(guild, member_id, str(member_id)),
                "in_server": True if member is not None else (False if loaded else None),
                "has_member_role": membership.is_member(member, roster.roles),
                "matched": member_id in matched,
                "paired": member_id in paired,
                "override": member_id in overrides,
                "left_out": standing is False and member_id not in overrides,
                "held_now": member_id in held,
            }
        )
    people.sort(key=lambda one: (one["member_name"].lower(), one["user_id"]))
    return {
        "member_role_ids": [str(one) for one in membership.role_list(bot.store, guild.id)],
        "on": roster.on,
        "mode": ma.rule_mode(bot.store, guild.id),
        "loaded": loaded,
        "people": people,
    }


async def optout_except_state(bot: Any, guild: Any) -> dict[str, Any]:
    """Every opt-out role wearer and what the except roles do to them, read even while off."""
    wanted = ma.optout_roles(guild, bot.store)
    excepted = ma.except_roles(guild, bot.store)
    overrides = await baf_overrides(bot.db)
    holders = []
    for member in membership.everyone(guild):
        held = membership.worn(member)
        if getattr(member, "bot", False) or not held & wanted:
            continue
        member_id = int(member.id)
        top = ma.held_role(member, wanted)
        floor = int(getattr(top, "position", 0) or 0)
        above = [
            role
            for role in getattr(member, "roles", ()) or ()
            if int(getattr(role, "position", 0) or 0) > floor
        ]
        above.sort(key=lambda role: -int(getattr(role, "position", 0) or 0))
        holders.append(
            {
                "user_id": str(member_id),
                "username": str(getattr(member, "name", "") or ""),
                "member_name": display_name(guild, member_id, str(member_id)),
                "optout_roles": [str(role.name) for role in member.roles if int(role.id) in wanted],
                "except_roles": [
                    str(role.name) for role in member.roles if int(role.id) in excepted
                ],
                "roles_above": [str(role.name) for role in above],
                "override": member_id in overrides,
                "left_out": ma.left_by_optout(member, wanted, excepted)
                and member_id not in overrides,
            }
        )
    holders.sort(key=lambda one: (one["member_name"].lower(), one["user_id"]))
    return {
        "except_role_ids": [str(one) for one in sorted(excepted)],
        "optout_role_ids": [str(one) for one in sorted(wanted)],
        "on": bool(excepted),
        "holders": holders,
    }


async def set_baf_override(
    bot: Any,
    guild: Any,
    actor: Any,
    user_id: Any,
    on: bool,
    *,
    reason: Any = None,
    via: str = VIA_DISCORD,
) -> Outcome:
    """The one writer of who counts as BaF anyway, on every marathon; the marathons still ahead
    are matched again at once. Counting someone in needs a reason."""
    member_id = int(user_id)
    member = guild.get_member(member_id)
    if on and member is None and member_id not in set().union(
        *await known_ids(bot, guild, active_only=False)
    ):
        return refusal(NOT_A_MEMBER.format(given=member_id), NOT_A_MEMBER_CODE, 404)
    why = str(reason or "").strip()[:REASON_MAX]
    was = member_id in await baf_overrides(bot.db)
    if on and not was and not why:
        name = display_name(guild, member_id, str(member_id))
        said = words(bot, guild.id, MARATHON_BAF_OVERRIDE_NEEDS_REASON_KEY, name=name)
        return refusal(said, NEEDS_REASON_CODE, 422)
    if was != bool(on):
        if on:
            await bot.db.conn.execute(
                "INSERT OR REPLACE INTO marathon_baf_overrides(user_id, by, at, reason) "
                "VALUES (?, ?, ?, ?)",
                (member_id, int(getattr(actor, "id", 0) or 0) or None, now_iso(), why),
            )
        else:
            await bot.db.conn.execute(
                "DELETE FROM marathon_baf_overrides WHERE user_id = ?", (member_id,)
            )
        await bot.db.conn.commit()
        await log_action(
            bot,
            guild,
            kind_via("marathon.baf_override_set" if on else "marathon.baf_override_cleared", via),
            actor=actor,
            target=member_id,
            reason=why if on else None,
            details={"member": member_id, "via": via},
        )
        await role_rematch(bot, guild, actor=actor, via=via)
    name = display_name(guild, member_id, str(member_id))
    return Outcome(True, words(bot, guild.id, OVERRIDE_SAID[bool(on)], name=name))


async def press(
    bot: Any,
    guild: Any,
    actor: Any,
    marathon_id: Any,
    run_id: Any,
    user_id: Any,
    to: str,
    *,
    via: str = VIA_DISCORD,
) -> Outcome:
    """A per-person move from a run's post: the run's own answer, or the person's @."""
    marathon = await get_marathon(bot.db, guild.id, marathon_id)
    if marathon is None or cog_of(bot) is None:
        return refusal(mt.NO_SUCH_MARATHON.format(given=marathon_id), NO_SUCH, 404)
    if to in (ma.PLAIN, ma.MENTION):
        return await set_mention(bot, guild, actor, marathon, user_id, to, via=via)
    return await set_run_answer(bot, guild, actor, marathon, run_id, user_id, to, via=via)


__all__ = [
    "NOT_A_MEMBER",
    "NOT_A_MEMBER_CODE",
    "baf_rule",
    "clear_by_optout",
    "override_reason",
    "ours_and_held",
    "held_said",
    "known_ids",
    "member_left",
    "member_roles_changed",
    "members_loaded",
    "member_rule_flipped",
    "timed_list_changed",
    "member_rule_state",
    "optout_except_state",
    "held_ids",
    "note_would_hold",
    "noted",
    "role_rematch",
    "roles_changed",
    "rule_rematch",
    "set_baf_override",
    "announces",
    "anyone_announced",
    "as_written",
    "baf_people",
    "named",
    "controls_of",
    "mention_state",
    "people_for",
    "person_state",
    "policy_of",
    "posted_people",
    "press",
    "set_mention",
    "set_opt_out",
    "set_run_answer",
    "speaking",
    "state_lines",
]
