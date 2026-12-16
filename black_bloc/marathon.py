from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from difflib import SequenceMatcher
from typing import Any, NamedTuple

from discord.utils import escape_mentions

from .golive import parse_ts
from .marathon_sources import (
    COMMENTATOR,
    GDQ,
    HOST,
    RUNNER,
    Run,
    event_url,
    publishes_actuals,
    unlinked,
    utc_iso,
)
from .settings_store import (
    MARATHON_PART_COMMENTATOR_KEY,
    MARATHON_PART_HOST_KEY,
    MARATHON_PART_RUNNER_KEY,
    MARATHON_STATE_DONE_KEY,
    MARATHON_STATE_DROPPED_KEY,
    MARATHON_STATE_LIVE_KEY,
    MARATHON_STATE_UPCOMING_KEY,
    marathon_marks,
)
from .timezones import unix

BAF = "BaF"

UPCOMING = "upcoming"
LIVE = "live"
DONE = "done"
DROPPED = "dropped"
RUN_STATES = (UPCOMING, LIVE, DONE, DROPPED)
BY_TITLE = "title"
BY_CATEGORY = "category"
BY_BOTH = "title+category"
BY_SCHEDULE = "schedule"
BY_STAFF = "staff"
BY_STREAM = (BY_TITLE, BY_CATEGORY, BY_BOTH)

FAR = "far"
NEAR = "near"
ON = "live"
OVER = "over"
PAUSED = "paused"
PHASES = (FAR, NEAR, ON, OVER, PAUSED)
PHASE_WORDS = {
    FAR: "far off",
    NEAR: "coming up",
    ON: "on now",
    OVER: "over",
    PAUSED: "paused",
}
AFTER_END = timedelta(days=1)
TITLE_REACH = timedelta(hours=12)
NAME_FLOOR = 3
SAME_DAY_HOURS = 12
SAME_TITLE = 0.8
SAME_WORDS = 0.93
REPEAT = re.compile(r"#\d+$")

PART_KEYS = {
    RUNNER: MARATHON_PART_RUNNER_KEY,
    HOST: MARATHON_PART_HOST_KEY,
    COMMENTATOR: MARATHON_PART_COMMENTATOR_KEY,
}
STATE_KEYS = {
    UPCOMING: MARATHON_STATE_UPCOMING_KEY,
    LIVE: MARATHON_STATE_LIVE_KEY,
    DONE: MARATHON_STATE_DONE_KEY,
    DROPPED: MARATHON_STATE_DROPPED_KEY,
}
PART_ORDER = (RUNNER, HOST, COMMENTATOR)
NOT_OURS = "not_ours"
NOT_OURS_ID = "not_ours_id"
NOT_OURS_ROLE = "role"
BAF_NAME = "baf_name"
MESSAGE_LIMIT = 2000
TWITCH_URL = "https://twitch.tv/{login}"

PANEL_TITLE = "Marathons"
PANEL_TIMEOUT_FOOTER = "This panel has gone quiet — run /event again"
OURS_NEXT = f"**{BAF} next**"
MY_RUNS = "**My runs**"
NOTHING_NEXT = f"Nobody from {BAF} is on a schedule that is coming up."
NOTHING_MINE = "You are not on any schedule Black Bloc follows."
NEXT_LINE = "<t:{unix}:R> · **{game}** — {member} {part} · {marathon}"
MARATHON_LINE = "**{name}** · {phase} · {dates} · {ours} " + BAF + " of {runs} · {read}"
NO_DATES = "dates not published"
CARD_HEAD = "{phase} · {dates} · [{source}]({url})"
CARD_POLL = "every {minutes} min"
NEXT_READ = "next read <t:{unix}:R>"
NEXT_READ_PAUSED = "paused — not read until it is resumed"
CARD_COUNTS = "{runs} run(s), {ours} " + BAF
CARD_CHANNEL = "twitch.tv/{login}"
CARD_POSTS = "**Posts:** {board}"
CARD_BOARD_UP = "the board is up in <#{channel}>"
CARD_BOARD_NONE = "no board yet"
READ_AGO = "last read <t:{unix}:R>"
NEVER_READ = "not read yet"
FETCH_TROUBLE = "could not be read since <t:{unix}:f> — {why}"
MODE_LINE = "Marathon posts are **{mode}**."
NO_MARATHONS = (
    "Black Bloc follows no marathon schedule yet. Staff add one with **Add a marathon…**."
)
PICK_MARATHON = "Pick a marathon to manage…"
ADD_TITLE = "Add a marathon"
ADD_NAME = "Name"
ADD_URL = "Schedule link (GDQ)"
ADD_LOGIN = "Twitch channel it airs on — blank for none"
ADD_NAME_HINT = "AGDQ 2027"
ADD_URL_HINT = "https://gamesdonequick.com/schedule/74"
ADD_LOGIN_HINT = "gamesdonequick"
ADDED = "**{name}** is on the list. {read}"
READ_NOW = "Its schedule has {runs} run(s), {ours} of them " + BAF + "."
PAUSED_NOW = "**{name}** is paused — nothing is read or posted until it is resumed."
RESUMED_NOW = "**{name}** is being read again."
REFRESHED = "**{name}** was read just now: {runs} run(s), {ours} of them " + BAF + "."
REFRESH_FAILED = "**{name}** could not be read just now — {why}. Every run is kept as it was."
BOARD_POSTED = "The board for **{name}** is up to date."
BOARD_NOT_POSTED = "The board for **{name}** was not posted — {why}."
PAIRED = "**{runner}** on this schedule is {member} from now on."
PAIRED_EVERYWHERE = "**{runner}** on every schedule is {member} from now on."
UNPAIRED = "**{runner}** is no longer paired — the automatic match decides again."
BAF_NAME_MARKED = (
    "**{runner}** counts as " + BAF + " on every schedule from now on, with no member."
)
BAF_NAME_UNMARKED = (
    "**{runner}** no longer counts as " + BAF + " — the automatic match decides again."
)
BAF_NAME_ALREADY = (
    "**{runner}** already counts as " + BAF + " on every schedule, so nothing was changed."
)
BAF_NAME_PAIRED = (
    "**{runner}** is linked to {member}, so it was not marked. Unlink it first, then mark it as "
    + BAF
    + "."
)
BAF_NAME_MATCHED = (
    "**{runner}** already matches {member} on this schedule, so it was not marked. To make the "
    "name a person, use Link."
)
PAIRED_MARK_STAYS = (
    " **{runner}** stays on the list of names counted as "
    + BAF
    + " with no member, and counts wherever no member matches it."
)
UNPAIRED_MARK_BACK = (
    " **{runner}** counts as " + BAF + " with no member again wherever no member matches it."
)
NO_BAF_NAME = "Pick or type the name as the schedule writes it, so nothing was marked."
NO_SUCH_BAF_NAME = "That name does not count as " + BAF + " any more, so nothing was changed."
SHOUTED = "The shoutout for **{game}** is out."
SHOUT_NOT_POSTED = "The shoutout for **{game}** was not posted — {why}."
MARKED_DONE = "**{game}** is marked done."
NO_SUCH_MARATHON = "Black Bloc follows no marathon **{given}** here, so nothing was done."
NO_SUCH_RUN = "That run is not on **{name}**'s schedule any more, so nothing was done."
NO_SUCH_PAIRING = "That pairing is gone already, so nothing was changed."
NOT_SHOUTABLE = (
    "**{game}** is {state} or has its shoutout already, so nothing was posted. Only a "
    + BAF
    + " run that is coming up or on now without a shoutout can be shouted by hand."
)
NOT_OURS = (
    "Nobody from " + BAF + " is on **{game}**, so there is nobody to shout. Pair a name first."
)
ALREADY_DONE = "**{game}** is already {state}, so nothing was changed."
NO_NAME = "A marathon needs a name, so nothing was added."
NO_RENAME = "A marathon needs a name, so nothing was changed."
NO_RUNNER = "Pick or type the name as the schedule writes it, so nothing was paired."
NO_MEMBER = "Pick the member that name is, so nothing was paired."
NO_SUCH_CHANNEL = (
    "**{login}** is not one of the channels on the Go-live page, so nothing was changed. Add the "
    "channel there first, or leave it blank."
)
BAD_POLL = "A marathon's own read gap is 10 to 120 minutes, or blank for the setting's."
SITE_BUTTON = "Open the Events page"
NEXT_ADDED_LINE = "Added — see **{name}** on the list."
NEXT_NOT_YET = (
    "Black Bloc has not looked up the next GDQ event for this one yet. **Look again** asks the "
    "tracker now."
)
NEXT_DISMISSED_LINE = "Dismissed — **Look again** asks the tracker once more."
NEXT_ALREADY = "**{next}** is already on the list as **{name}**, so there is nothing to add."
NOT_GDQ = "**{name}** is not a GDQ marathon, so there is no next GDQ event to look up."
NOT_OVER = (
    "**{name}** is not over yet, so nothing was looked up. The next GDQ event is suggested once "
    "it ends."
)
NOTHING_SUGGESTED = (
    "**{name}** has no next event waiting, so nothing was changed. **Look again** asks the "
    "tracker."
)
SUGGESTION_MOVED = (
    "That is not the suggestion waiting on **{name}** any more, so nothing was changed. Open "
    "/event ▸ Marathons… or the Events page for the current one."
)
LOOK_FAILED = (
    "The GDQ tracker could not be read just now — {why}. The suggestion is kept as it was."
)
NEXT_DISMISSED = (
    "**{next}** is dismissed for **{name}**. **Look again** asks the tracker once more."
)
RUN_RESET = "**{game}** is coming up again. Reminders already sent stay sent."
RUN_MARKED_LIVE = "**{game}** is on now, marked by staff."
NOT_RESETTABLE = (
    "**{game}** is {state}, so nothing was changed. Only a done run can be marked coming up again."
)
NOT_LIVEABLE = (
    "**{game}** is {state}, so nothing was changed. Only a run coming up or done can be marked "
    "live."
)
RENAME_SAID = (
    "**{old}** is now called **{name}**. The pinned controls, the board and the inbox post take "
    "the new name on the next check; a linked event and the thread's title keep the old one."
)
PICK_RUN = "Pick a run to move…"
NEXT_BUTTON_ADD = "Add it"
NEXT_BUTTON_DISMISS = "Not this one"
NEXT_BUTTON_LOOK = "Look again"
MOVED_WORDS = "moved from <t:{unix}:t>"
EVENT_LINE = "Event **#{event_id}** — {status}"
EVENT_WAITING_LINE = "Event: waiting for the schedule — made the moment it has dates"
EVENT_NONE_LINE = "Event: none — **Make an event now** puts one into the events review"
EVENT_GONE = "gone"
EVENT_MADE = "**{name}** is in the events review as event **#{event_id}**."
EVENT_WAITING = (
    "**{name}** has no dates yet, so its event waits for the schedule — it goes into the events "
    "review the moment GDQ publishes one."
)
EVENT_ALREADY = (
    "**{name}** already carries event **#{event_id}**, so nothing was made. **Unlink** it first "
    "to make another."
)
EVENT_NOT_MADE = "The event was not made: {why}"
EVENT_NOBODY = (
    "nobody is left to propose it as — whoever added the marathon is not on the server. Press "
    "**Make an event now** yourself."
)
EVENT_UNLINKED = (
    "**{name}** no longer carries event **#{event_id}**. The event itself was not touched."
)
EVENT_STOPPED_WAITING = "**{name}** no longer waits to make an event."
NO_EVENT = "**{name}** carries no event, so there was nothing to unlink."
MARATHON_OF_EVENT = "Marathon: **{name}** — {ours} " + BAF + " run(s)"
RUN_OF_EVENT = "Marathon run: **{game}** on **{name}**"
EVENT_MODES_WITH_ONE = ("marathon", "both")
BAD_ADD_EVENT = (
    "Say none, marathon, runs or both for what it makes in the events, so nothing was added."
)

ADD = "add"
REFRESH = "refresh"
PAUSE = "pause"
RESUME = "resume"
BOARD = "board"
REMOVE = "remove"
PAIR = "pair"
LOGS = "logs"
BACK = "back"
EVENTS = "events"
MINE = "mine"
NEXT = "next"
POLL = "poll"
RENAME = "rename"
SCHEDULE = "schedule"
ADD_NEXT = "add_next"
DISMISS_NEXT = "dismiss_next"
LOOK_AGAIN = "look_again"
SHOUT = "shout"
MARK_DONE = "mark_done"
MARK_UPCOMING = "mark_upcoming"
MARK_LIVE = "mark_live"
MAKE_EVENT = "make_event"
UNLINK_EVENT = "unlink_event"
FEEDS = "feeds"
PEOPLE = "people"


class MarathonMove(NamedTuple):
    action: str
    label: str
    style: str = "secondary"
    row: int = 2


ADD_MOVE = MarathonMove(ADD, "Add a marathon…", "primary", 2)
MINE_MOVE = MarathonMove(MINE, "My runs", row=2)
REFRESH_ROOT_MOVE = MarathonMove(REFRESH, "Refresh", row=2)
LOGS_MOVE = MarathonMove(LOGS, "Logs", row=2)
READ_MOVE = MarathonMove(REFRESH, "Read it now", "primary", 2)
BACK_MOVE = MarathonMove(BACK, "Back", row=4)
EVENTS_MOVE = MarathonMove(EVENTS, "Back", row=4)
SHOUT_MOVE = MarathonMove(SHOUT, "Shout it now", "primary", 2)
MARK_DONE_MOVE = MarathonMove(MARK_DONE, "Mark done", row=2)
MARK_UPCOMING_MOVE = MarathonMove(MARK_UPCOMING, "Mark it upcoming", row=2)
MARK_LIVE_MOVE = MarathonMove(MARK_LIVE, "Mark it live", row=2)
FEEDS_MOVE = MarathonMove(FEEDS, "Feeds…", row=3)
PEOPLE_MOVE = MarathonMove(PEOPLE, "People…", "primary", 2)


def root_moves(*, staff: bool) -> tuple[MarathonMove, ...]:
    return (
        (ADD_MOVE, MINE_MOVE, REFRESH_ROOT_MOVE, LOGS_MOVE, FEEDS_MOVE, EVENTS_MOVE)
        if staff
        else (MINE_MOVE, REFRESH_ROOT_MOVE, EVENTS_MOVE)
    )


def card_moves(marathon: Any, tracking: Any = ()) -> tuple[MarathonMove, ...]:
    """People…, the inbox's Track or Untrack, Read it now while active, then Back; the two
    links sit between them."""
    read = (READ_MOVE,) if bool(_cell(marathon, "active", 1)) else ()
    return (PEOPLE_MOVE, *tracking, *read)


def wants_its_event(marathon: Any) -> bool:
    return str(_cell(marathon, "event_mode") or "none") in EVENT_MODES_WITH_ONE


def event_line(marathon: Any, status: Any) -> str:
    event_id = _cell(marathon, "event_id")
    if event_id:
        return EVENT_LINE.format(event_id=int(event_id), status=status or EVENT_GONE)
    if wants_its_event(marathon):
        return EVENT_WAITING_LINE
    return EVENT_NONE_LINE


def run_moves(row: Any) -> tuple[MarathonMove, ...]:
    state = _cell(row, "state")
    found: list[MarathonMove] = []
    if is_ours(row) and state in (UPCOMING, LIVE) and not _cell(row, "shout_message_id"):
        found.append(SHOUT_MOVE)
    if can_mark_live(row):
        found.append(MARK_LIVE_MOVE)
    if state in (UPCOMING, LIVE):
        found.append(MARK_DONE_MOVE)
    if can_mark_upcoming(row):
        found.append(MARK_UPCOMING_MOVE)
    found.append(BACK_MOVE)
    return tuple(found)


def can_mark_upcoming(row: Any) -> bool:
    return _cell(row, "state") == DONE


def can_mark_live(row: Any) -> bool:
    return _cell(row, "state") in (UPCOMING, DONE)


def held(row: Any) -> bool:
    """Staff put this run where it is: the title never moves it, only the clock's end does."""
    return _cell(row, "live_because") == BY_STAFF and _cell(row, "state") in (UPCOMING, LIVE)


def _cell(row: Any, key: str, fallback: Any = None) -> Any:
    if row is None:
        return fallback
    if isinstance(row, dict):
        return row.get(key, fallback)
    try:
        return row[key]
    except (IndexError, KeyError):
        return fallback


def people_of(row: Any) -> list[dict[str, Any]]:
    raw = _cell(row, "people")
    if isinstance(raw, list):
        return [dict(one) for one in raw if isinstance(one, dict)]
    try:
        found = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return [one for one in found if isinstance(one, dict)] if isinstance(found, list) else []


def marks_of(row: Any) -> list[int]:
    raw = _cell(row, "reminders_sent")
    try:
        found = json.loads(raw or "[]") if not isinstance(raw, list) else raw
    except (TypeError, ValueError):
        return []
    return sorted({int(one) for one in found if isinstance(one, int)}) if found else []


# --- matching ---------------------------------------------------------------------------------


def runner_key(name: Any) -> str:
    return " ".join(str(name or "").split()).lower()


def generic_id(row_id: Any) -> int:
    return -int(row_id)


def baf_name_id(value: Any) -> int | None:
    """The marathon_baf_names row behind a generic person, or None for anyone else."""
    if not is_generic(value):
        return None
    return -int(value.get("user_id") if isinstance(value, dict) else value)


def is_generic(value: Any) -> bool:
    """A schedule name staff count as BaF with no member: a person dict or its stand-in id."""
    found = value.get("user_id") if isinstance(value, dict) else value
    try:
        return int(found) < 0
    except (TypeError, ValueError):
        return False


def baf_name_text(person: Any) -> str:
    return escape_mentions(unlinked(_person(person, "name") or ""))


def match_people(
    people: Any,
    links: dict[str, int],
    pairings: Any,
    *,
    marathon_id: Any = None,
    match_hosts: bool = True,
    usernames: dict[str, int] | None = None,
    scan_hosts: bool = True,
    hosts_count: bool = True,
    commentators_count: bool = True,
    not_ours: Any = frozenset(),
    named_baf: Any = (),
) -> list[dict[str, Any]]:
    """Staff pairings first, then the member's Twitch link, then — only for a name the schedule
    gave no link for — a member whose Discord username is exactly that name, and last a name
    staff count as BaF with no member (`named_baf`). A member `not_ours` holds is left unmatched
    and carries why."""
    holds = left_out_by(not_ours)
    generic = {
        runner_key(_cell(row, "runner_name")): generic_id(_cell(row, "id"))
        for row in named_baf or ()
    }
    here: dict[str, Any] = {}
    everywhere: dict[str, Any] = {}
    for row in pairings or ():
        name = runner_key(_cell(row, "runner_name"))
        owner = _cell(row, "marathon_id")
        target = everywhere if owner is None else here
        if owner is None or marathon_id is None or int(owner) == int(marathon_id):
            target[name] = row
    lowered = {str(login).lower(): int(user) for login, user in (links or {}).items()}
    named = {runner_key(name): int(user) for name, user in (usernames or {}).items()}
    found: list[dict[str, Any]] = []
    for person in people or ():
        name = str(_person(person, "name"))
        sheet = _person(person, "sheet_login") or _person(person, "login")
        part = str(_person(person, "part"))
        lent = str(_person(person, "login_from") or "")
        key = runner_key(name)
        pairing = here.get(key) or everywhere.get(key)
        fixed = pairing_login(pairing)
        login = fixed or sheet
        user_id: int | None = None
        if part == RUNNER or (match_hosts and (part != HOST or scan_hosts)):
            user_id = int(_cell(pairing, "user_id")) if pairing is not None else None
            borrowed = bool(lent) and not fixed
            if user_id is None and login and not borrowed:
                user_id = lowered.get(str(login).lower())
            if user_id is None and (not login or borrowed):
                user_id = named.get(key)
            if user_id is None:
                user_id = generic.get(key)
        member = user_id is not None and not is_generic(user_id)
        held = user_id if member and holds(user_id, was_held(person, user_id)) else None
        if held is not None:
            user_id = None
        one = {"name": name, "login": login, "part": part, "user_id": user_id}
        if is_generic(user_id):
            one[BAF_NAME] = True
        if held is not None:
            one[NOT_OURS] = NOT_OURS_ROLE
            one[NOT_OURS_ID] = int(held)
        if fixed and fixed != sheet:
            one["sheet_login"] = sheet
        if lent:
            one["login_from"] = lent
        if user_id is not None and part == HOST and not hosts_count:
            one["counts"] = False
        if user_id is not None and part == COMMENTATOR and not commentators_count:
            one["counts"] = False
        found.append(one)
    return found


def left_out_by(not_ours: Any) -> Any:
    """`(user_id, was_held) -> bool`: a rule's own answer, else plain membership of the set."""
    holds = getattr(not_ours, "holds", None)
    if callable(holds):
        return holds
    excluded = {int(one) for one in not_ours or ()}
    return lambda user_id, was_held=False: int(user_id) in excluded


def was_held(person: Any, user_id: Any) -> bool:
    try:
        return int(_person(person, NOT_OURS_ID) or 0) == int(user_id)
    except (TypeError, ValueError):
        return False


def _person(person: Any, key: str) -> Any:
    if isinstance(person, dict):
        return person.get(key)
    return getattr(person, key, None)


def pairing_login(pairing: Any) -> str | None:
    """A staff-fixed Twitch login on a pairing; it replaces the schedule's everywhere."""
    login = str(_cell(pairing, "twitch_login") or "").strip().lower()
    return login or None


def ours(people: Any) -> list[dict[str, Any]]:
    """The people of ours on a run, one line per member, the runner part first."""
    kept: dict[int, dict[str, Any]] = {}
    for person in sorted(
        (one for one in people or () if one.get("user_id") and one.get("counts") is not False),
        key=lambda one: PART_ORDER.index(one["part"]) if one["part"] in PART_ORDER else 9,
    ):
        kept.setdefault(int(person["user_id"]), person)
    return list(kept.values())


def is_ours(row: Any) -> bool:
    return bool(ours(people_of(row)))


def unmatched_names(runs: Any) -> list[str]:
    seen: dict[str, str] = {}
    for run in runs or ():
        for person in people_of(run):
            if not person.get("user_id") and not person.get(NOT_OURS):
                seen.setdefault(runner_key(person.get("name")), str(person.get("name") or ""))
    return sorted((name for name in seen.values() if name), key=str.lower)


# --- the diff ---------------------------------------------------------------------------------


@dataclass
class Plan:
    inserts: list[Run] = field(default_factory=list)
    updates: list[tuple[Any, Run, bool]] = field(default_factory=list)
    dropped: list[Any] = field(default_factory=list)
    reappeared: list[Any] = field(default_factory=list)
    renamed: list[tuple[Any, Run]] = field(default_factory=list)
    rekeyed: list[tuple[Any, str]] = field(default_factory=list)

    @property
    def moved(self) -> list[tuple[Any, Run, bool]]:
        return [one for one in self.updates if one[2]]


def moved_by(before: Any, after: Any) -> float | None:
    old, new = parse_ts(before), parse_ts(after)
    if old is None or new is None:
        return None
    return abs((new - old).total_seconds()) / 60


def runner_set(people: Any) -> frozenset[str]:
    names = {
        runner_key(_person(one, "name")) for one in people or () if _person(one, "part") == RUNNER
    }
    return frozenset(names - {""})


def similar_titles(one: Any, other: Any) -> bool:
    mine, theirs = normalise(one), normalise(other)
    if not mine or not theirs:
        return False
    return mine == theirs or SequenceMatcher(None, mine, theirs).ratio() >= SAME_TITLE


def same_slot(row: Any, run: Run, *, minutes: int) -> bool:
    """A stored row and a fresh run in one slot: the same planned start, or the same place in
    the order within one show-day, and the same runners (a similar title when neither has any)."""
    shift = moved_by(_cell(row, "sheet_at") or _cell(row, "scheduled_at"), run.starts_at)
    order = _cell(row, "order_no")
    placed = order is not None and run.order is not None and int(order) == int(run.order)
    if shift is None:
        near = placed
    else:
        near = shift < max(1, int(minutes)) or (placed and shift < SAME_DAY_HOURS * 60)
    if not near:
        return False
    mine, theirs = runner_set(people_of(row)), runner_set(run.people)
    if mine != theirs:
        return False
    return bool(mine) or similar_titles(_cell(row, "game"), run.game)


def same_words(row: Any, run: Run) -> bool:
    mine = normalise(f"{_cell(row, 'game') or ''} {_cell(row, 'category') or ''}")
    theirs = normalise(f"{run.game} {run.category}")
    if not mine or not theirs:
        return False
    return mine == theirs or SequenceMatcher(None, mine, theirs).ratio() >= SAME_WORDS


def _candidates(rows: list[Any], run: Run) -> list[Any]:
    """The rows a run may pair with: any, unless several lost rows share its runners — then
    only the one whose game and category read alike, and none when that is not exactly one."""
    people = runner_set(run.people)
    peers = [row for row in rows if runner_set(people_of(row)) == people]
    if len(peers) < 2:
        return rows
    alike = [row for row in peers if same_words(row, run)]
    return alike if len(alike) == 1 else []


def _only_pairs(
    rows: list[Any], runs: list[Run], minutes: int, *, worded: bool = True
) -> list[tuple[Any, Run]]:
    open_to = [
        {id(row) for row in (_candidates(rows, run) if worded else rows)} for run in runs
    ]
    fits = [
        [
            at
            for at, run in enumerate(runs)
            if id(row) in open_to[at] and same_slot(row, run, minutes=minutes)
        ]
        for row in rows
    ]
    wanted = Counter(at for one in fits for at in one)
    return [
        (row, runs[one[0]])
        for row, one in zip(rows, fits, strict=True)
        if len(one) == 1 and wanted[one[0]] == 1
    ]


def _family(external_id: Any) -> str:
    return REPEAT.sub("", str(external_id or ""))


def renames(rows: Any, runs: list[Run], *, minutes: int) -> list[tuple[Any, Run]]:
    """The stored rows a read would lose, each with the fresh run that is the same slot under a
    new id. A row or a run that fits more than one is paired with nothing."""
    known = {str(_cell(row, "external_id")): row for row in rows or ()}
    read = {run.external_id for run in runs}
    gone = [row for key, row in known.items() if key not in read and _cell(row, "state") != DROPPED]
    if not gone:
        return []
    free = [
        run
        for run in runs
        if run.external_id not in known or _cell(known[run.external_id], "state") == DROPPED
    ]
    direct = _only_pairs(gone, free, minutes)
    settled = {id(row) for row, _ in direct}
    families = {_family(_cell(row, "external_id")) for row in gone if id(row) not in settled} - {""}
    loose = [
        (known[run.external_id], run)
        for run in runs
        if run.external_id in known
        and _cell(known[run.external_id], "state") != DROPPED
        and _family(run.external_id) in families
        and not same_slot(known[run.external_id], run, minutes=minutes)
    ]
    if not loose:
        return direct
    wider = _only_pairs(
        gone + [row for row, _ in loose],
        free + [run for _, run in loose],
        minutes,
        worded=False,
    )
    rows_in = {id(row) for row, _ in wider}
    runs_in = {run.external_id for _, run in wider}
    whole = all(id(row) in rows_in and run.external_id in runs_in for row, run in loose)
    kept = all(any(row is one and run is other for one, other in wider) for row, run in direct)
    return wider if whole and kept else direct


def rekeys(rows: Any, pairs: list[tuple[Any, Run]]) -> list[tuple[Any, str]]:
    """Every external id a rename writes: the renamed rows take the fresh ids, and a dropped
    row that held one takes an id the renames left free."""
    known = {str(_cell(row, "external_id")): row for row in rows or ()}
    taken = {run.external_id for _, run in pairs}
    renamed = {id(row) for row, _ in pairs}
    free = sorted({str(_cell(row, "external_id")) for row, _ in pairs} - taken)
    found = [(row, run.external_id) for row, run in pairs]
    for row, run in pairs:
        holder = known.get(run.external_id)
        if holder is None or id(holder) in renamed:
            continue
        mine = str(_cell(row, "external_id"))
        found.append((holder, free.pop(free.index(mine) if mine in free else 0)))
    return found


def diff(rows: Any, runs: list[Run], *, move_minutes: int) -> Plan:
    """By external id: new rows in, moved ones flagged, missing ones dropped, never deleted; a
    row that would be dropped beside its own slot's new id is the same run, renamed."""
    known = {str(_cell(row, "external_id")): row for row in rows or ()}
    plan = Plan()
    plan.renamed = renames(rows, runs, minutes=int(move_minutes))
    plan.rekeyed = rekeys(rows, plan.renamed)
    owner = known | {run.external_id: row for row, run in plan.renamed}
    held: set[int] = set()
    for run in runs:
        row = owner.get(run.external_id)
        if row is None:
            plan.inserts.append(run)
            continue
        held.add(id(row))
        shift = moved_by(_cell(row, "sheet_at") or _cell(row, "scheduled_at"), run.starts_at)
        plan.updates.append((row, run, shift is not None and shift >= int(move_minutes)))
        if _cell(row, "state") == DROPPED:
            plan.reappeared.append(row)
    for row in known.values():
        if id(row) not in held and _cell(row, "state") not in (DROPPED, DONE):
            plan.dropped.append(row)
    return plan


def schedule_hash(runs: list[Run]) -> str:
    shape = [
        [one.external_id, one.order, one.game, one.category, one.starts_at, one.ends_at]
        + [[p.name, p.login, p.part] for p in one.people]
        for one in runs
    ]
    return hashlib.sha256(
        json.dumps(shape, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def span(runs: list[Run]) -> tuple[str | None, str | None]:
    starts = sorted(one.starts_at for one in runs if one.starts_at)
    ends = sorted(one.ends_at or one.starts_at for one in runs if one.ends_at or one.starts_at)
    return (starts[0] if starts else None, ends[-1] if ends else None)


# --- when a marathon is read ------------------------------------------------------------------


def phase(marathon: Any, now: datetime, *, lead_days: int) -> str:
    if not bool(_cell(marathon, "active", 1)):
        return PAUSED
    starts = parse_ts(_cell(marathon, "starts_at"))
    ends = parse_ts(_cell(marathon, "ends_at")) or starts
    if starts is None:
        return FAR
    if now < starts - timedelta(days=int(lead_days)):
        return FAR
    if now < starts:
        return NEAR
    if ends is not None and now > ends:
        return OVER
    return ON


def is_near(marathon: Any, now: datetime, *, lead_days: int) -> bool:
    found = phase(marathon, now, lead_days=lead_days)
    if found in (NEAR, ON):
        return True
    if found != OVER:
        return False
    ends = parse_ts(_cell(marathon, "ends_at")) or parse_ts(_cell(marathon, "starts_at"))
    return ends is not None and now <= ends + AFTER_END


LIVE_READ_FAILURES = 3


def live_minutes(marathon: Any, now: datetime, minutes: Any) -> int | None:
    """The quick cadence for a marathon that is on and whose schedule writes real run lengths;
    None for every other marathon, and after LIVE_READ_FAILURES failed reads in a row."""
    if not publishes_actuals(_cell(marathon, "source")):
        return None
    if phase(marathon, now, lead_days=0) != ON:
        return None
    if int(_cell(marathon, "fetch_failures") or 0) >= LIVE_READ_FAILURES:
        return None
    return max(1, int(minutes))


def next_read_at(
    marathon: Any,
    now: datetime,
    *,
    poll_minutes: int,
    far_hours: int,
    lead_days: int,
    live: int | None = None,
) -> datetime | None:
    if not bool(_cell(marathon, "active", 1)):
        return None
    last = parse_ts(_cell(marathon, "last_fetched_at"))
    if last is None:
        return now
    if live is not None:
        return last + timedelta(minutes=int(live))
    if is_near(marathon, now, lead_days=lead_days):
        return last + timedelta(minutes=int(_cell(marathon, "poll_minutes") or poll_minutes))
    return last + timedelta(hours=int(far_hours))


def fetch_due(
    marathon: Any,
    now: datetime,
    *,
    poll_minutes: int,
    far_hours: int,
    lead_days: int,
    live: int | None = None,
) -> bool:
    at = next_read_at(
        marathon,
        now,
        poll_minutes=poll_minutes,
        far_hours=far_hours,
        lead_days=lead_days,
        live=live,
    )
    return at is not None and now >= at


def board_due_off(marathon: Any, now: datetime) -> bool:
    ends = parse_ts(_cell(marathon, "ends_at"))
    return ends is not None and now > ends + AFTER_END


def window_bounds(marathon: Any, slack_hours: int) -> tuple[str, str] | None:
    starts = parse_ts(_cell(marathon, "starts_at"))
    ends = parse_ts(_cell(marathon, "ends_at")) or starts
    if starts is None or ends is None:
        return None
    slack = timedelta(hours=int(slack_hours))
    return ((starts - slack).isoformat(), (ends + slack).isoformat())


# --- the live title ---------------------------------------------------------------------------

PUNCTUATION = re.compile(r"[^\w\s]+", re.UNICODE)


def normalise(text: Any) -> str:
    return " ".join(PUNCTUATION.sub(" ", str(text or "").lower()).split())


def _contains(haystack: str, needle: str) -> bool:
    return bool(needle) and len(needle) >= NAME_FLOOR and f" {needle} " in f" {haystack} "


def title_hit(title: Any, game: Any, runs: Any, now: datetime) -> Any:
    """The run the stream is showing: a game name in the title, or the stream's category equal
    to the run's Twitch game; a runner's name breaks a tie, then the nearest scheduled time."""
    said = normalise(title)
    category = normalise(game)
    best: tuple[int, float] | None = None
    found = None
    for row in runs or ():
        if _cell(row, "state") in (DONE, DROPPED):
            continue
        at = parse_ts(_cell(row, "scheduled_at"))
        if at is None or abs(at - now) > TITLE_REACH:
            continue
        names = {
            normalise(_cell(row, "game")),
            normalise(_cell(row, "display_name")),
            normalise(_cell(row, "twitch_game")),
        }
        named = any(_contains(said, one) for one in names)
        same_game = bool(category) and category == normalise(_cell(row, "twitch_game"))
        if not (named or same_game):
            continue
        runner = any(
            _contains(said, normalise(person.get("name")))
            for person in people_of(row)
            if person.get("part") == RUNNER
        )
        score = (int(named) * 2 + int(runner), -abs((at - now).total_seconds()))
        if best is None or score > best:
            best, found = score, row
    return found


# --- states -----------------------------------------------------------------------------------


class Change(NamedTuple):
    row: Any
    to: str
    because: str
    skipped: bool = False
    confirmed: bool = False


def _when(row: Any) -> tuple[datetime, int]:
    at = parse_ts(_cell(row, "scheduled_at")) or datetime.max.replace(tzinfo=UTC)
    return (at, int(_cell(row, "order_no") or 0))


def confirms(row: Any, because: str) -> bool:
    """A run already live is re-recorded only when the stream is a stronger reason than the one
    it went live by: the schedule's clock, or one signal where both now agree."""
    was = _cell(row, "live_because")
    if was == BY_STAFF or was == because:
        return False
    return was not in BY_STREAM or because == BY_BOTH


def advance(
    runs: Any,
    now: datetime,
    *,
    hit: Any = None,
    watching: bool,
    grace_minutes: int,
    because: str = BY_TITLE,
) -> list[Change]:
    """Every state move one tick makes. `watching` means the stream can confirm runs, so the
    schedule alone waits out the grace; without it the schedule decides at the start time."""
    grace = timedelta(minutes=int(grace_minutes))
    rows = sorted((one for one in runs or () if _cell(one, "state") != DROPPED), key=_when)
    changes: list[Change] = []
    live_now = [one for one in rows if _cell(one, "state") == LIVE]
    if hit is not None:
        hit_at = _when(hit)
        if _cell(hit, "state") != LIVE:
            changes.append(Change(hit, LIVE, because))
        elif confirms(hit, because):
            changes.append(Change(hit, LIVE, because, confirmed=True))
        for row in rows:
            if row is hit or _cell(row, "id") == _cell(hit, "id") or held(row):
                continue
            if _cell(row, "state") == LIVE:
                changes.append(Change(row, DONE, because))
            elif _cell(row, "state") == UPCOMING and _when(row) < hit_at:
                changes.append(Change(row, DONE, because, skipped=True))
        return changes
    next_live = None
    for row in rows:
        if _cell(row, "state") != UPCOMING:
            continue
        at = parse_ts(_cell(row, "scheduled_at"))
        ends = parse_ts(_cell(row, "ends_at")) or at
        if at is None or at > now:
            continue
        if ends is not None and now > ends + grace:
            changes.append(Change(row, DONE, BY_SCHEDULE, skipped=True))
            continue
        if watching and now < at + grace:
            continue
        next_live = row
    if next_live is not None:
        changes.append(Change(next_live, LIVE, BY_SCHEDULE))
        for row in rows:
            if row is next_live or held(row):
                continue
            if _cell(row, "state") == LIVE or (
                _cell(row, "state") == UPCOMING
                and _when(row) < _when(next_live)
                and not any(one.row is row for one in changes)
            ):
                changes.append(Change(row, DONE, BY_SCHEDULE, skipped=_cell(row, "state") != LIVE))
        return changes
    for row in live_now:
        ends = parse_ts(_cell(row, "ends_at")) or parse_ts(_cell(row, "scheduled_at"))
        if ends is not None and now > ends + grace:
            changes.append(Change(row, DONE, BY_SCHEDULE))
    return changes


# --- reminders --------------------------------------------------------------------------------


def reminder_marks(text: Any, ping_minutes: int) -> tuple[int, ...]:
    found = set(marathon_marks(text) or ())
    found.add(int(ping_minutes))
    return tuple(sorted(found, reverse=True))


def due_marks(
    row: Any, marks: Any, now: datetime, *, stale_minutes: int
) -> tuple[int | None, list[int]]:
    """(the one mark to post now, the marks to skip): the latest due mark wins, anything older
    than `stale_minutes` past its moment is skipped and never posted late."""
    if _cell(row, "state") != UPCOMING:
        return (None, [])
    at = parse_ts(_cell(row, "scheduled_at"))
    if at is None:
        return (None, [])
    sent = set(marks_of(row))
    due: list[int] = []
    stale: list[int] = []
    for mark in sorted(set(int(one) for one in marks or ())):
        if mark in sent:
            continue
        moment = at - timedelta(minutes=mark)
        if now < moment:
            continue
        if now - moment > timedelta(minutes=int(stale_minutes)):
            stale.append(mark)
        else:
            due.append(mark)
    if not due:
        return (None, stale)
    return (due[0], stale + due[1:])


def rearmed(sent: Any, new_start: Any, now: datetime) -> list[int]:
    """A run that moved later forgets every mark whose moment is in the future again."""
    at = parse_ts(new_start)
    if at is None:
        return sorted(set(int(one) for one in sent or ()))
    return sorted({int(one) for one in sent or () if at - timedelta(minutes=int(one)) <= now})


# --- the next GDQ event ----------------------------------------------------------------------

NEXT_OPEN = "open"
NEXT_DISMISSED = "dismissed"
NEXT_ADDED = "added"
NEXT_NONE = "none"


def suggestion_of(marathon: Any) -> dict[str, Any] | None:
    raw = _cell(marathon, "suggested_next")
    if isinstance(raw, dict):
        return dict(raw)
    try:
        found = json.loads(raw) if raw else None
    except (TypeError, ValueError):
        return None
    return found if isinstance(found, dict) else None


def next_state(record: Any) -> str | None:
    if not isinstance(record, dict):
        return None
    if record.get("event_id") is None:
        return NEXT_NONE
    if record.get("added_marathon_id"):
        return NEXT_ADDED
    if record.get("dismissed_at"):
        return NEXT_DISMISSED
    return NEXT_OPEN


def suggestion_record(event: dict[str, Any], now: datetime) -> dict[str, Any]:
    return {
        "event_id": str(event["id"]),
        "short": str(event.get("short") or ""),
        "name": " ".join(str(event.get("name") or event.get("short") or event["id"]).split()),
        "datetime": utc_iso(event.get("datetime")),
        "url": event_url(event["id"]),
        "found_at": now.isoformat(),
        "dismissed_at": None,
        "added_marathon_id": None,
    }


def none_record(now: datetime) -> dict[str, Any]:
    return {"event_id": None, "found_at": now.isoformat()}


def is_over(marathon: Any, now: datetime) -> bool:
    ends = parse_ts(_cell(marathon, "ends_at")) or parse_ts(_cell(marathon, "starts_at"))
    return ends is not None and now > ends


def suggests(marathon: Any) -> bool:
    return _cell(marathon, "source") == GDQ


def wants_suggestion(marathon: Any, now: datetime) -> bool:
    """Once per marathon: a GDQ one, active, over, with no record yet — a NULL is the only retry."""
    return (
        suggests(marathon)
        and bool(_cell(marathon, "active", 1))
        and is_over(marathon, now)
        and not _cell(marathon, "suggested_next")
    )


def next_fields(marathon: Any, record: Any) -> dict[str, Any]:
    record = record or {}
    return {
        "marathon": _cell(marathon, "name") or "",
        "next": record.get("name") or "",
        "when": stamp_of(record.get("datetime"), "D"),
        "relative": stamp_of(record.get("datetime"), "R"),
        "url": record.get("url") or "",
    }


# --- words ------------------------------------------------------------------------------------


class Rendered(NamedTuple):
    text: str
    fell_back: bool


def render(template: Any, default: str, **fields: Any) -> Rendered:
    """Checklist 17: a staff template that will not fill falls back to the shipped words."""
    try:
        return Rendered(str(template).format_map(fields), False)
    except Exception:
        return Rendered(default.format_map(fields), True)


def stamp_of(value: Any, style: str) -> str:
    at = parse_ts(value)
    return f"<t:{unix(at)}:{style}>" if at is not None else "—"


def written(person: dict[str, Any]) -> str:
    if person.get("plain"):
        return str(person["plain"])
    if is_generic(person):
        return baf_name_text(person)
    return f"<@{int(person['user_id'])}>"


def mention_line(people: list[dict[str, Any]]) -> str:
    return ", ".join(written(one) for one in people)


def ours_ids(row: Any) -> list[int]:
    return [int(one["user_id"]) for one in ours(people_of(row))]


def member_ids(row: Any) -> list[int]:
    return [one for one in ours_ids(row) if not is_generic(one)]


def run_url(row: Any, channel_login: Any, fallback: str = "", *, people: Any = None) -> str:
    """The marathon's channel when it has one, else the first of ours with a Twitch login."""
    if channel_login:
        return TWITCH_URL.format(login=channel_login)
    for person in ours(people_of(row)) if people is None else people:
        if person.get("login"):
            return TWITCH_URL.format(login=person["login"])
    return fallback


def run_fields(
    row: Any, marathon: Any, words: dict[str, str], *, url: str, people: Any = None
) -> dict[str, Any]:
    from .marathon_damping import shown_start

    people = ours(people_of(row)) if people is None else list(people)
    part = people[0]["part"] if people else RUNNER
    at = shown_start(row)
    return {
        "member": mention_line(people),
        "game": _cell(row, "game") or "",
        "category": _cell(row, "category") or "",
        "url": url,
        "marathon": _cell(marathon, "name") or "",
        "part": words.get(PART_KEYS.get(part, MARATHON_PART_RUNNER_KEY), part),
        "when": stamp_of(at, "f"),
        "relative": stamp_of(at, "R"),
        "in": stamp_of(at, "R"),
        "state": words.get(STATE_KEYS.get(str(_cell(row, "state")), ""), _cell(row, "state")),
    }


def board_text(
    marathon: Any,
    rows: Any,
    words: dict[str, str],
    *,
    head: Any,
    head_default: str,
    line: Any,
    line_default: str,
    empty: str,
    url: str,
    lines: bool = True,
) -> Rendered:
    mine = sorted((one for one in rows or () if is_ours(one)), key=_when)
    top = render(
        head,
        head_default,
        marathon=_cell(marathon, "name") or "",
        count=len(mine),
        starts=stamp_of(_cell(marathon, "starts_at"), "f"),
        ends=stamp_of(_cell(marathon, "ends_at"), "f"),
        url=url,
    )
    fell_back = top.fell_back
    said = [top.text]
    for row in mine if lines else ():
        one = render(line, line_default, **run_fields(row, marathon, words, url=url))
        fell_back = fell_back or one.fell_back
        said.append(one.text)
    if not mine:
        said.append(empty)
    kept: list[str] = []
    spent = 0
    for text in said:
        if spent + len(text) + 1 > MESSAGE_LIMIT:
            break
        kept.append(text)
        spent += len(text) + 1
    return Rendered("\n".join(kept), fell_back)


def next_runs(rows: Any, now: datetime, limit: int = 5) -> list[Any]:
    return sorted(
        (
            one
            for one in rows or ()
            if _cell(one, "state") in (UPCOMING, LIVE)
            and is_ours(one)
            and (parse_ts(_cell(one, "ends_at")) or now) >= now
        ),
        key=_when,
    )[:limit]
