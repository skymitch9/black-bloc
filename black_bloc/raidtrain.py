from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, NamedTuple

from .events import (
    DRAFT_NEEDED,
    DRAFT_NOTHING_YET,
    DRAFT_WHAT_LIMIT,
    DRAFT_WHEN,
    DRAFT_ZONE,
    DRAFT_ZONE_HINT,
    START_IN_THE_PAST,
    STILL_NEEDED,
    clamp,
    start_error,
)
from .golive import parse_ts, ping_prefix
from .panels import SELECT_OPTION_LIMIT, option_label
from .panels import panel_minutes as library_panel_minutes
from .settings_store import (
    RAIDTRAIN_RESIZE_BUTTON_KEY,
    RAIDTRAIN_RESIZE_BUTTON_LIMIT,
    RAIDTRAIN_RESIZE_DEFAULTS,
    RAIDTRAIN_WORD_DEFAULTS,
)
from .timezones import START_EXAMPLE, parse_start, unix
from .when_picker import WhenDraft, resolve, said_when

log = logging.getLogger(__name__)

TITLE_LIMIT = 100
DESCRIPTION_LIMIT = 500
SLOT_MINUTES_MIN = 15
SLOT_MINUTES_MAX = 12 * 60
SLOT_COUNT_MIN = 1
SLOT_COUNT_MAX = 24
CHECKIN_EARLY_MINUTES = 15
REMINDER_LATE_MINUTES = 15
TWITCH_URL = "https://twitch.tv/{login}"

OPEN = "open"
LOCKED = "locked"
LIVE = "live"
DONE = "done"
CANCELLED = "cancelled"
STATUSES = (OPEN, LOCKED, LIVE, DONE, CANCELLED)
OPEN_STATUSES = (OPEN, LOCKED, LIVE)
RESIZE_STATUSES = (OPEN, LOCKED, LIVE)
LINEUP_STATUSES = (OPEN, LOCKED)
ASSIGN_STATUSES = (OPEN, LOCKED, LIVE)
CLOCK_STATUSES = (LIVE, DONE)

TRANSITIONS: dict[str, tuple[str, ...]] = {
    OPEN: (LOCKED, LIVE, CANCELLED),
    LOCKED: (OPEN, LIVE, CANCELLED),
    LIVE: (DONE,),
    DONE: (),
    CANCELLED: (),
}

TERMINAL_STATUSES = tuple(status for status, moves in TRANSITIONS.items() if not moves)

STATUS_WORDS: dict[str, str] = {
    OPEN: "open for sign-ups",
    LOCKED: "locked — the lineup is set",
    LIVE: "running now",
    DONE: "finished",
    CANCELLED: "cancelled",
}

NOWHERE_TO_MOVE = "**{status}** is the end of the line for a raid train, so nothing was changed."
CANNOT_MOVE = (
    "A raid train that is **{status}** cannot be marked **{to}**, so nothing was changed. From "
    "here it can only become {allowed}."
)
NEEDS_LINK = (
    "Black Bloc needs to know your Twitch channel before you can take a slot, because the "
    "streamer before you raids the name on the lineup. Run `/golive`, press **Link my Twitch "
    "channel**, and claim the slot again — nothing was taken in the meantime."
)
SLOT_TAKEN = (
    "Slot **#{position}** already belongs to someone else, so nothing was changed. The lineup "
    "above says which slots are still open — press **Refresh** to see it as it is now."
)
SLOT_UNKNOWN = (
    "This train has no slot **#{position}**, so nothing was changed. It runs from #1 to "
    "#{last}, and the lineup lists every one of them."
)
TRAIN_FULL = "Every slot on **{title}** is taken, so there was nothing to claim."
CAP_REACHED = (
    "You already hold {held} slot(s) on **{title}**, which is as many as this server allows one "
    "person. Give one back on the train's card if you would rather take a different hour, or "
    "ask an organizer to assign you another."
)
TRAIN_LOCKED = (
    "**{title}** is locked, so its lineup cannot be changed. An organizer opens it again with "
    "**Open it for sign-ups**, and a train locks itself when it starts."
)
NOT_YOURS = (
    "Slot **#{position}** is not yours, so nothing was released. **My slots…** on `/raidtrain` "
    "lists the slots you hold."
)
CLAIM_HERE = (
    "Take an hour with `/raidtrain` — pick this train, then **Take an hour…**. Link your Twitch "
    "channel on `/golive` first."
)

PANEL_MINUTES_KEY = "raidtrain_panel_minutes"
EVENT_DEFAULT_KEY = "raidtrain_event_default"
PANEL_TITLE = "Raid trains"
PANEL_TIMEOUT_FOOTER = "This panel has gone quiet — run /raidtrain again"

MODE_OFF = "off"

TRAIN_SELECT = "train"
MODE_SELECT = "mode"
CLAIM_SELECT = "claim"
TAKE_OFF_SELECT = "take_off"

OPEN_SLOTS = "open"
TAKEN_SLOTS = "taken"
ALL_SLOTS = "all"

START_TRAIN = "start_train"
MINE = "mine"
SETUP = "setup"
LOGS = "logs"
REFRESH = "refresh"
BACK = "back"
GIVE_BACK = "give_back"
GIVE_BACK_MANY = "give_back_many"
PUT_IN = "put_in"
SWAP = "swap"
MOVE_TRAIN = "move_train"
CALL_OFF = "call_off"
PUT_THEM_IN = "put_them_in"
SWAP_THEM = "swap_them"
SAVE = "save"
MAKE_EVENT = "make_event"
RESIZE = "resize"

GIVE_BACK_LABEL = "Give back slot #{position}"

EVENT_TOGGLE_LABEL = "Also make an event: {state}"
EVENT_TOGGLE_ON = "yes"
EVENT_TOGGLE_OFF = "no"
EVENT_DRAFT_LINE = "**Also make an event** — {state}"
EVENT_DRAFT_YES = (
    "yes — it goes to the events review the way a proposal does, and a Lead approves it"
)
EVENT_DRAFT_NO = "no — this is a raid train and nothing else"
LINKED_EVENT_LINE = "**Event #{event_id}** — {status}"
NO_EVENT_YET = (
    "No event is tied to this train yet. **Make an event** raises one and sends it to the "
    "events review."
)
EVENT_ALREADY = (
    "**{title}** already has event **#{event_id}**, so nothing was made. One train carries one "
    "event; call that event off on the Events page if it is the wrong one."
)
EVENT_NOT_NOW = (
    "**{title}** is **{status}**, so no event was made for it. Only a train that is open or "
    "locked can raise one."
)
EVENT_MADE = "Event **#{event_id}** for **{title}** is with the events review now."
EVENT_UNREADABLE = (
    "**{title}** has a start Black Bloc cannot read, so no event was made for it. Tell a Lead — "
    "the train itself is fine."
)
EVENT_REFUSED = "The train is up, but no event was made for it: {why}"

DRAFT_TITLE = "Start a raid train — draft"
START_BUTTON = "Start"
NO_TRAIN_TITLE = (
    "A raid train needs a name, so nothing was made. Put something in the Title box — it is the "
    "heading on the lineup post everybody reads."
)
BAD_NUMBER = (
    "**{given}** is not a whole number, so no train was made. Slots are {min}-{max} minutes "
    "long, and a train runs {count_min}-{count_max} of them."
)
OUT_OF_RANGE = (
    "A raid train runs {count_min} to {count_max} slots of {min} to {max} minutes each, so "
    "nothing was made. Discord will not carry a longer lineup in one message."
)


class RaidMove(NamedTuple):
    action: str
    label: str
    style: str = "secondary"
    row: int = 2


START_MOVE = RaidMove(START_TRAIN, "Start a raid train", "primary", 2)
MINE_MOVE = RaidMove(MINE, "My slots…", row=2)
SETUP_MOVE = RaidMove(SETUP, "Setup…", row=2)
LOGS_MOVE = RaidMove(LOGS, "Logs", row=2)
REFRESH_MOVE = RaidMove(REFRESH, "Refresh", row=2)
BACK_MOVE = RaidMove(BACK, "Back", row=3)
CARD_REFRESH_MOVE = RaidMove(REFRESH, "Refresh", row=3)
GIVE_BACK_MOVE = RaidMove(GIVE_BACK, GIVE_BACK_LABEL, row=2)
GIVE_BACK_MANY_MOVE = RaidMove(GIVE_BACK_MANY, "Give an hour back…", row=2)
PUT_IN_MOVE = RaidMove(PUT_IN, "Put somebody in…", row=2)
SWAP_MOVE = RaidMove(SWAP, "Change two slots round…", row=2)
RESIZE_MOVE = RaidMove(RESIZE, RAIDTRAIN_RESIZE_DEFAULTS[RAIDTRAIN_RESIZE_BUTTON_KEY], row=2)
LOCK_MOVE = RaidMove(MOVE_TRAIN, "Lock the lineup", row=2)
UNLOCK_MOVE = RaidMove(MOVE_TRAIN, "Open it for sign-ups", row=2)
MAKE_EVENT_MOVE = RaidMove(MAKE_EVENT, "Make an event", "primary", 3)
CALL_OFF_MOVE = RaidMove(CALL_OFF, "Call it off…", "danger", 3)
PUT_THEM_IN_MOVE = RaidMove(PUT_THEM_IN, "Put them in", "primary", 2)
SWAP_THEM_MOVE = RaidMove(SWAP_THEM, "Swap them", "primary", 2)
SAVE_MOVE = RaidMove(SAVE, "Save", "primary", 4)

CARD_MOVES: tuple[RaidMove, ...] = (
    GIVE_BACK_MOVE,
    GIVE_BACK_MANY_MOVE,
    PUT_IN_MOVE,
    SWAP_MOVE,
    RESIZE_MOVE,
    LOCK_MOVE,
    UNLOCK_MOVE,
    MAKE_EVENT_MOVE,
    CALL_OFF_MOVE,
    BACK_MOVE,
    CARD_REFRESH_MOVE,
)


def _value(row: Any, key: str, fallback: Any = None) -> Any:
    """One reader for a sqlite Row, a dict or an object, so the helpers stay testable."""
    if row is None:
        return fallback
    if isinstance(row, dict):
        return row.get(key, fallback)
    try:
        return row[key]
    except (IndexError, KeyError, TypeError):
        return getattr(row, key, fallback)


def slot_times(
    starts_at: datetime, slot_minutes: int, slot_count: int
) -> list[tuple[datetime, datetime]]:
    """Consecutive slots from the start, so a swap never has to rewrite a time."""
    length = timedelta(minutes=int(slot_minutes))
    return [
        (starts_at + length * index, starts_at + length * (index + 1))
        for index in range(int(slot_count))
    ]


def ends_at(train: Any, slots: Any = None) -> datetime | None:
    """When the last slot finishes; the row's own times win over the arithmetic."""
    latest = None
    for slot in slots or ():
        finish = parse_ts(_value(slot, "ends_at"))
        if finish is not None and (latest is None or finish > latest):
            latest = finish
    if latest is not None:
        return latest
    starts = parse_ts(_value(train, "starts_at"))
    if starts is None:
        return None
    minutes = int(_value(train, "slot_minutes") or 0) * int(_value(train, "slot_count") or 0)
    return starts + timedelta(minutes=minutes)


def may_move(status: Any, to: Any) -> bool:
    return str(to) in TRANSITIONS.get(str(status), ())


def allowed_moves(status: Any) -> str:
    """What a refusal is allowed to say next, in words rather than a status list."""
    moves = TRANSITIONS.get(str(status), ())
    if not moves:
        return "nothing"
    if len(moves) == 1:
        return f"**{moves[0]}**"
    return ", ".join(f"**{one}**" for one in moves[:-1]) + f" or **{moves[-1]}**"


def move_refusal(status: Any, to: Any) -> str:
    if not TRANSITIONS.get(str(status), ()):
        return NOWHERE_TO_MOVE.format(status=status)
    return CANNOT_MOVE.format(status=status, to=to, allowed=allowed_moves(status))


def slots_held(slots: Any, user_id: Any) -> list[Any]:
    wanted = int(user_id)
    return [slot for slot in slots or () if _value(slot, "user_id") == wanted]


def caps_ok(slots: Any, user_id: Any, max_per_member: Any) -> bool:
    """0 means no ceiling; anything else counts what this member already holds here."""
    ceiling = int(max_per_member or 0)
    if ceiling <= 0:
        return True
    return len(slots_held(slots, user_id)) < ceiling


def open_positions(slots: Any) -> list[int]:
    return [
        int(_value(slot, "position"))
        for slot in slots or ()
        if _value(slot, "user_id") is None
    ]


def next_open_position(slots: Any) -> int | None:
    found = open_positions(slots)
    return min(found) if found else None


def slot_at(slots: Any, position: Any) -> Any:
    for slot in slots or ():
        if int(_value(slot, "position") or 0) == int(position):
            return slot
    return None


def neighbours(slots: Any, position: Any) -> tuple[Any, Any]:
    """Who raids into this slot and who it raids on to; either may be None."""
    wanted = int(position)
    return (slot_at(slots, wanted - 1), slot_at(slots, wanted + 1))


def filled(slots: Any) -> int:
    return len([slot for slot in slots or () if _value(slot, "user_id") is not None])


def twitch_url(login: Any) -> str:
    return TWITCH_URL.format(login=str(login or "").strip().lstrip("@"))


def _who(slot: Any) -> str:
    user_id = _value(slot, "user_id")
    if user_id is None:
        return "_open_"
    login = str(_value(slot, "twitch_login") or "").strip()
    named = f"<@{int(user_id)}>"
    return f"{named} ({twitch_url(login)})" if login else named


def _slot_line(slot: Any) -> str:
    start = parse_ts(_value(slot, "starts_at"))
    finish = parse_ts(_value(slot, "ends_at"))
    when = (
        f"<t:{unix(start)}:t>–<t:{unix(finish)}:t>"
        if start is not None and finish is not None
        else "time unreadable"
    )
    mark = " ✅" if _value(slot, "checked_in_at") else ""
    return f"`#{int(_value(slot, 'position') or 0):>2}` {when} — {_who(slot)}{mark}"


def render_lineup(train: Any, slots: Any, *, ping_role_id: Any = None) -> str:
    """The lineup post, edited in place on every change rather than posted again."""
    rows = sorted(slots or (), key=lambda one: int(_value(one, "position") or 0))
    starts = parse_ts(_value(train, "starts_at"))
    status = str(_value(train, "status") or OPEN)
    head = f"**{clamp(_value(train, 'title'), TITLE_LIMIT)}** — raid train"
    lines = [ping_prefix(ping_role_id) + head]
    if starts is not None:
        lines.append(f"Starts <t:{unix(starts)}:F> (<t:{unix(starts)}:R>)")
    lines.append(
        f"{filled(rows)}/{len(rows)} slot(s) filled · "
        f"{int(_value(train, 'slot_minutes') or 0)} minutes each · "
        f"{STATUS_WORDS.get(status, status)}"
    )
    description = clamp(_value(train, "description"), DESCRIPTION_LIMIT)
    if description:
        lines.append(description)
    if status == CANCELLED:
        reason = clamp(_value(train, "cancel_reason"), DESCRIPTION_LIMIT)
        lines.append(f"**This train is cancelled.** {reason}".strip())
    lines.append("")
    lines.extend(_slot_line(slot) for slot in rows)
    if status == OPEN:
        lines.append("")
        lines.append(CLAIM_HERE)
    return "\n".join(lines)


def _neighbour_words(slot: Any, *, before: bool) -> str:
    if slot is None or _value(slot, "user_id") is None:
        return (
            "Nobody is booked into the slot before yours, so you open the train."
            if before
            else "Nobody is booked after you, so you close the train — no raid to send on."
        )
    login = str(_value(slot, "twitch_login") or "").strip()
    where = f" ({twitch_url(login)})" if login else ""
    if before:
        return f"<@{int(_value(slot, 'user_id'))}>{where} raids into you."
    return f"When you finish, raid <@{int(_value(slot, 'user_id'))}>{where}."


def reminder_text(train: Any, slot: Any, previous: Any, upcoming: Any, link: Any = None) -> str:
    """The DM a slot holder is owed: when, who raids in, who to raid on to."""
    start = parse_ts(_value(slot, "starts_at"))
    when = (
        f"<t:{unix(start)}:t> (<t:{unix(start)}:R>)" if start is not None else "soon"
    )
    lines = [
        f"Your slot on **{clamp(_value(train, 'title'), TITLE_LIMIT)}** starts {when}.",
        f"You are slot **#{int(_value(slot, 'position') or 0)}**.",
        _neighbour_words(previous, before=True),
        _neighbour_words(upcoming, before=False),
    ]
    if link:
        lines.append(f"The lineup: {link}")
    return "\n".join(lines)


def cancelled_text(train: Any, reason: Any = None) -> str:
    said = clamp(reason, DESCRIPTION_LIMIT)
    tail = f" The organizer said: {said}" if said else ""
    return (
        f"**{clamp(_value(train, 'title'), TITLE_LIMIT)}** has been called off, so the slot you "
        f"held on it is no longer happening.{tail}"
    )


def due_reminders(
    now: datetime,
    lead_minutes: Any,
    slots: Any,
    *,
    late_minutes: int = REMINDER_LATE_MINUTES,
) -> list[Any]:
    """Claimed slots inside the lead window whose start has not already gone by."""
    lead = timedelta(minutes=max(0, int(lead_minutes or 0)))
    floor = now - timedelta(minutes=int(late_minutes))
    found = []
    for slot in slots or ():
        if _value(slot, "user_id") is None or _value(slot, "reminded_at"):
            continue
        start = parse_ts(_value(slot, "starts_at"))
        if start is None or start > now + lead or start <= floor:
            continue
        found.append(slot)
    return sorted(found, key=lambda one: int(_value(one, "position") or 0))


def missed_reminders(
    now: datetime, slots: Any, *, late_minutes: int = REMINDER_LATE_MINUTES
) -> list[Any]:
    """Slots whose reminder is now pointless: stamped so the sweep never carries them again."""
    floor = now - timedelta(minutes=int(late_minutes))
    found = []
    for slot in slots or ():
        if _value(slot, "user_id") is None or _value(slot, "reminded_at"):
            continue
        start = parse_ts(_value(slot, "starts_at"))
        if start is not None and start <= floor:
            found.append(slot)
    return sorted(found, key=lambda one: int(_value(one, "position") or 0))


def due_checkins(
    now: datetime,
    slots: Any,
    live_user_ids: Any,
    *,
    early_minutes: int = CHECKIN_EARLY_MINUTES,
) -> list[Any]:
    """A slot holder who is already streaming inside their own window, not yet checked in."""
    live = {int(one) for one in live_user_ids or ()}
    early = timedelta(minutes=int(early_minutes))
    found = []
    for slot in slots or ():
        user_id = _value(slot, "user_id")
        if user_id is None or int(user_id) not in live or _value(slot, "checked_in_at"):
            continue
        start = parse_ts(_value(slot, "starts_at"))
        finish = parse_ts(_value(slot, "ends_at"))
        if start is None or finish is None:
            continue
        if start - early <= now < finish:
            found.append(slot)
    return sorted(found, key=lambda one: int(_value(one, "position") or 0))


def moved_mentions(fan_role_id: Any = None, raid_role_id: Any = None) -> list[int]:
    """C3: the on-air streamer's fan role and the raid-train opt-in role, each ONCE."""
    found: list[int] = []
    for role_id in (fan_role_id, raid_role_id):
        if role_id and int(role_id) not in found:
            found.append(int(role_id))
    return found


def live_post_text(
    train: Any,
    slot: Any,
    upcoming: Any,
    *,
    fan_role_id: Any = None,
    raid_role_id: Any = None,
) -> str:
    """The `the train moves` line: who is on air, who is up next, and who that pings."""
    login = str(_value(slot, "twitch_login") or "").strip()
    who = f"**{login}**" if login else f"<@{int(_value(slot, 'user_id') or 0)}>"
    where = f" — {twitch_url(login)}" if login else ""
    if upcoming is None or _value(upcoming, "user_id") is None:
        said = f"{who} is live{where}. That is the last booked slot on this train."
    else:
        start = parse_ts(_value(upcoming, "starts_at"))
        when = f" at <t:{unix(start)}:t>" if start is not None else ""
        next_login = str(_value(upcoming, "twitch_login") or "").strip()
        next_who = f"**{next_login}**" if next_login else f"<@{int(_value(upcoming, 'user_id'))}>"
        said = f"{who} is live{where}. Next up {next_who}{when}."
    pinged = moved_mentions(fan_role_id, raid_role_id)
    if pinged:
        said += " " + " ".join(f"<@&{one}>" for one in pinged)
    return said


def positions_word(slots: Any) -> str:
    found = open_positions(slots)
    if not found:
        return "none"
    return ", ".join(f"#{one}" for one in sorted(found))


def taken_positions(slots: Any) -> list[int]:
    return [
        int(_value(slot, "position"))
        for slot in slots or ()
        if _value(slot, "user_id") is not None
    ]


def may_claim(
    train: Any,
    slots: Any,
    user_id: Any,
    *,
    ceiling: Any = 0,
    linked: bool = True,
    require_link: bool = True,
) -> bool:
    """The four conditions the claim select renders on, so button and refusal read one source."""
    if str(_value(train, "status") or OPEN) != OPEN:
        return False
    if not open_positions(slots):
        return False
    if not caps_ok(slots, user_id, ceiling):
        return False
    return bool(linked) or not require_link


def root_selects(*, staff: bool, has_trains: bool) -> tuple[str, ...]:
    found = []
    if has_trains:
        found.append(TRAIN_SELECT)
    if staff:
        found.append(MODE_SELECT)
    return tuple(found)


def root_buttons(
    *, organizer: bool, staff: bool, holds_any: bool, mode: Any
) -> tuple[RaidMove, ...]:
    """§B's root table as data; the mode gate stops a Start button the cog would refuse."""
    found = []
    if organizer and str(mode) != MODE_OFF:
        found.append(START_MOVE)
    if holds_any:
        found.append(MINE_MOVE)
    if staff:
        found.append(SETUP_MOVE)
        found.append(LOGS_MOVE)
    found.append(REFRESH_MOVE)
    return tuple(found)


def card_selects(
    status: Any, *, organizer: bool, claimable: bool, has_taken: bool
) -> tuple[str, ...]:
    found = []
    if str(status) == OPEN and claimable:
        found.append(CLAIM_SELECT)
    if organizer and has_taken and str(status) in ASSIGN_STATUSES:
        found.append(TAKE_OFF_SELECT)
    return tuple(found)


def slot_started(status: Any, slot: Any, now: datetime) -> bool:
    """Only once the clock runs the train; an open or locked one is all ahead by definition."""
    if str(status) not in CLOCK_STATUSES:
        return False
    start = parse_ts(_value(slot, "starts_at"))
    return start is not None and start <= now


def slot_over(status: Any, slot: Any, now: datetime) -> bool:
    if str(status) not in CLOCK_STATUSES:
        return False
    finish = parse_ts(_value(slot, "ends_at"))
    return finish is not None and finish <= now


def still_ahead(status: Any, slots: Any, now: datetime) -> list[Any]:
    return [slot for slot in slots or () if not slot_over(status, slot, now)]


def card_buttons(
    status: Any,
    *,
    organizer: bool,
    held: Any = (),
    slot_count: int = 0,
    staff: bool = False,
    has_event: bool = False,
    resizer: bool = False,
    resize_label: str = RESIZE_MOVE.label,
    fillable: bool = True,
) -> tuple[RaidMove, ...]:
    """§C's card table as data — one spelling of each move, and never two doors onto one."""
    mine = sorted(int(one) for one in held or ())
    said = str(status)
    found: list[RaidMove] = []
    if said == OPEN and len(mine) == 1:
        found.append(GIVE_BACK_MOVE._replace(label=GIVE_BACK_LABEL.format(position=mine[0])))
    elif said == OPEN and len(mine) > 1:
        found.append(GIVE_BACK_MANY_MOVE)
    if organizer and said in ASSIGN_STATUSES and fillable:
        found.append(PUT_IN_MOVE)
    if organizer and said in LINEUP_STATUSES and int(slot_count) >= 2:
        found.append(SWAP_MOVE)
    if resizer and may_resize_now(said):
        found.append(RESIZE_MOVE._replace(label=resize_label or RESIZE_MOVE.label))
    if organizer and said in LINEUP_STATUSES:
        if may_move(said, LOCKED):
            found.append(LOCK_MOVE)
        elif may_move(said, OPEN):
            found.append(UNLOCK_MOVE)
    if may_event(said, staff=staff, has_event=has_event):
        found.append(MAKE_EVENT_MOVE)
    if organizer and may_move(said, CANCELLED):
        found.append(CALL_OFF_MOVE)
    return (*found, BACK_MOVE, CARD_REFRESH_MOVE)


def may_event(status: Any, *, staff: bool, has_event: bool) -> bool:
    """Staff, no event on it yet, and a train still open enough to be worth announcing."""
    return bool(staff) and not has_event and str(status) in (OPEN, LOCKED)


def may_resize_now(status: Any) -> bool:
    return str(status) in RESIZE_STATUSES


def may_resize_as(*, staff: bool, member_id: Any, organizer_id: Any) -> bool:
    """Staff and organizers (the caller folds both into `staff`), or whoever started THIS train."""
    if staff:
        return True
    if member_id is None or organizer_id is None:
        return False
    return int(member_id) == int(organizer_id)


def statuses_word(statuses: Any) -> str:
    said = [f"**{one}**" for one in statuses or ()]
    if len(said) <= 1:
        return "".join(said) or "nothing"
    return ", ".join(said[:-1]) + f" or {said[-1]}"


def read_count(given: Any) -> int | None:
    try:
        count = int(str(given).strip())
    except (TypeError, ValueError):
        return None
    return count if SLOT_COUNT_MIN <= count <= SLOT_COUNT_MAX else None


class ResizePlan(NamedTuple):
    before: int
    after: int
    added: tuple[tuple[int, datetime, datetime], ...] = ()
    removed: tuple[int, ...] = ()
    taken: tuple[int, ...] = ()
    started: tuple[int, ...] = ()


def resize_plan(
    train: Any, slots: Any, wanted: int, now: datetime | None = None
) -> ResizePlan | None:
    """Grow at the tail from the last slot's own end; shrink from the tail only."""
    rows = sorted(slots or (), key=lambda one: int(_value(one, "position") or 0))
    before = len(rows)
    if wanted > before:
        start = ends_at(train, rows)
        if start is None:
            return None
        length = timedelta(minutes=int(_value(train, "slot_minutes") or 0))
        last = max((int(_value(one, "position") or 0) for one in rows), default=0)
        added = tuple(
            (last + index + 1, start + length * index, start + length * (index + 1))
            for index in range(wanted - before)
        )
        return ResizePlan(before, wanted, added=added)
    gone = rows[wanted:]
    status = _value(train, "status")
    return ResizePlan(
        before,
        wanted,
        removed=tuple(int(_value(one, "position") or 0) for one in gone),
        taken=tuple(
            int(_value(one, "position") or 0)
            for one in gone
            if _value(one, "user_id") is not None
        ),
        started=tuple(
            int(_value(one, "position") or 0)
            for one in gone
            if now is not None and slot_started(status, one, now)
        ),
    )


def positions_list(positions: Any) -> str:
    return ", ".join(f"#{int(one)}" for one in sorted(positions or ()))


def resize_word(
    store: Any, guild_id: int, key: str, limit: int | None = None, **fields: Any
) -> str:
    """Checklist 17: staff words that will not fill fall back to the shipped ones."""
    shipped = RAIDTRAIN_WORD_DEFAULTS[key]
    try:
        text = (str(store.get(guild_id, key) or "").strip() or shipped).format_map(fields)
    except Exception as exc:
        log.warning("raidtrain: %s would not fill (%s); the shipped wording was used", key, exc)
        text = shipped.format_map(fields)
    return text[:limit] if limit else text


def resize_label(store: Any, guild_id: int) -> str:
    return resize_word(store, guild_id, RAIDTRAIN_RESIZE_BUTTON_KEY, RAIDTRAIN_RESIZE_BUTTON_LIMIT)


def event_default(store: Any, guild_id: int) -> bool:
    return bool(store.get(guild_id, EVENT_DEFAULT_KEY))


def event_toggle_label(wanted: Any) -> str:
    return EVENT_TOGGLE_LABEL.format(state=EVENT_TOGGLE_ON if wanted else EVENT_TOGGLE_OFF)


def linked_event_line(event_id: Any, status: Any) -> str:
    return LINKED_EVENT_LINE.format(event_id=int(event_id), status=status)


def train_options(rows: Any) -> tuple[tuple[str, str], ...]:
    return tuple(
        (
            str(_value(row, "id")),
            option_label(
                _value(row, "id"),
                STATUS_WORDS.get(str(_value(row, "status")), _value(row, "status")),
                _value(row, "title"),
            ),
        )
        for row in rows or ()
    )


def mine_options(rows: Any) -> tuple[tuple[str, str], ...]:
    """One option per TRAIN a member holds an hour on, however many hours that is."""
    seen: dict[str, str] = {}
    for row in rows or ():
        train_id = str(_value(row, "train_id"))
        if train_id in seen:
            continue
        seen[train_id] = option_label(
            train_id,
            STATUS_WORDS.get(str(_value(row, "train_status")), _value(row, "train_status")),
            _value(row, "train_title"),
        )
    return tuple(seen.items())


def slot_label(slot: Any, names: Any = None) -> str:
    """Discord renders no markdown inside an option, so the window is plain UTC, not `<t:…>`."""
    position = int(_value(slot, "position") or 0)
    start = parse_ts(_value(slot, "starts_at"))
    when = start.strftime("%H:%M UTC") if start is not None else "time unreadable"
    user_id = _value(slot, "user_id")
    if user_id is None:
        return f"#{position} · {when}"[:SELECT_OPTION_LIMIT]
    named = (names or {}).get(int(user_id)) or str(_value(slot, "twitch_login") or "").strip()
    who = named or f"member {int(user_id)}"
    return f"#{position} · {when} · {who}"[:SELECT_OPTION_LIMIT]


def slot_options(
    slots: Any, kind: str = ALL_SLOTS, *, names: Any = None
) -> tuple[tuple[str, str], ...]:
    rows = sorted(slots or (), key=lambda one: int(_value(one, "position") or 0))
    found = []
    for slot in rows:
        taken = _value(slot, "user_id") is not None
        if kind == OPEN_SLOTS and taken:
            continue
        if kind == TAKEN_SLOTS and not taken:
            continue
        found.append((str(int(_value(slot, "position") or 0)), slot_label(slot, names)))
    return tuple(found)


def panel_minutes(store: Any, guild_id: int) -> int:
    return library_panel_minutes(store, guild_id, PANEL_MINUTES_KEY)


class TrainFields(NamedTuple):
    title: str
    description: str
    starts: datetime
    slot_minutes: int
    slot_count: int


@dataclass
class TrainDraft:
    """What the Start panel holds between renders; the numbers are kept as they were typed."""

    when: WhenDraft = field(default_factory=WhenDraft)
    title: str = ""
    description: str = ""
    slot_minutes: str = ""
    slot_count: str = ""
    make_event: bool = False


def read_numbers(slot_minutes: Any, slot_count: Any) -> tuple[int, int] | str:
    """A modal has no `app_commands.Range`, so the bounds are re-asked here."""
    try:
        minutes = int(str(slot_minutes).strip())
        count = int(str(slot_count).strip())
    except ValueError:
        return BAD_NUMBER.format(
            given=clamp(f"{slot_minutes} / {slot_count}", 60),
            min=SLOT_MINUTES_MIN,
            max=SLOT_MINUTES_MAX,
            count_min=SLOT_COUNT_MIN,
            count_max=SLOT_COUNT_MAX,
        )
    if not (SLOT_MINUTES_MIN <= minutes <= SLOT_MINUTES_MAX) or not (
        SLOT_COUNT_MIN <= count <= SLOT_COUNT_MAX
    ):
        return OUT_OF_RANGE.format(
            min=SLOT_MINUTES_MIN,
            max=SLOT_MINUTES_MAX,
            count_min=SLOT_COUNT_MIN,
            count_max=SLOT_COUNT_MAX,
        )
    return (minutes, count)


def draft_check(draft: TrainDraft, now: datetime) -> tuple[TrainFields | None, str]:
    """Everything `run_create` checked, said one at a time so Start can wait for the last."""
    title = clamp(draft.title, TITLE_LIMIT)
    if not title:
        return None, NO_TRAIN_TITLE
    start, trouble = resolve(draft.when, now)
    if start is None:
        return None, trouble
    starts = parse_start(start, draft.when.zone)
    if starts is None:
        return None, start_error(start, draft.when.zone, START_EXAMPLE)
    if starts <= now:
        return None, START_IN_THE_PAST.format(given=clamp(start, 80), tz=draft.when.zone)
    numbers = read_numbers(draft.slot_minutes, draft.slot_count)
    if isinstance(numbers, str):
        return None, numbers
    minutes, count = numbers
    return (
        TrainFields(title, clamp(draft.description, DESCRIPTION_LIMIT), starts, minutes, count),
        "",
    )


def draft_when_line(draft: TrainDraft, now: datetime) -> str:
    said = said_when(draft.when)
    if said:
        return DRAFT_WHEN.format(when=said, tz=draft.when.zone)
    return resolve(draft.when, now)[1]


def draft_lines(draft: TrainDraft, now: datetime, *, chosen: bool, why: str = "") -> list[str]:
    """The draft card, with the two numbers shown exactly as they were typed."""
    when = draft_when_line(draft, now)
    lines = [
        f"**Title** — {clamp(draft.title, TITLE_LIMIT) or DRAFT_NEEDED}",
        f"**Starts** — {when}",
        f"**Minutes per slot** — {clamp(draft.slot_minutes, 40) or DRAFT_NEEDED}",
        f"**How many slots** — {clamp(draft.slot_count, 40) or DRAFT_NEEDED}",
        f"**What** — {clamp(draft.description, DRAFT_WHAT_LIMIT) or DRAFT_NOTHING_YET}",
        EVENT_DRAFT_LINE.format(
            state=EVENT_DRAFT_YES if draft.make_event else EVENT_DRAFT_NO
        ),
        (DRAFT_ZONE if chosen else DRAFT_ZONE_HINT).format(tz=draft.when.zone),
    ]
    if why and why != when:
        lines.append(STILL_NEEDED.format(why=why))
    return lines


__all__ = [
    "ALL_SLOTS",
    "BACK",
    "BAD_NUMBER",
    "EVENT_ALREADY",
    "EVENT_DEFAULT_KEY",
    "EVENT_MADE",
    "EVENT_NOT_NOW",
    "EVENT_REFUSED",
    "EVENT_UNREADABLE",
    "LINKED_EVENT_LINE",
    "MAKE_EVENT",
    "MAKE_EVENT_MOVE",
    "NO_EVENT_YET",
    "RESIZE",
    "RESIZE_MOVE",
    "RESIZE_STATUSES",
    "ASSIGN_STATUSES",
    "CLOCK_STATUSES",
    "LINEUP_STATUSES",
    "slot_over",
    "slot_started",
    "still_ahead",
    "ResizePlan",
    "may_resize_as",
    "may_resize_now",
    "positions_list",
    "read_count",
    "resize_label",
    "resize_plan",
    "resize_word",
    "statuses_word",
    "event_default",
    "event_toggle_label",
    "linked_event_line",
    "may_event",
    "DRAFT_TITLE",
    "NO_TRAIN_TITLE",
    "OUT_OF_RANGE",
    "START_BUTTON",
    "TrainDraft",
    "TrainFields",
    "draft_check",
    "draft_lines",
    "read_numbers",
    "CALL_OFF",
    "CANCELLED",
    "CAP_REACHED",
    "CARD_MOVES",
    "CLAIM_HERE",
    "CLAIM_SELECT",
    "DESCRIPTION_LIMIT",
    "DONE",
    "GIVE_BACK",
    "GIVE_BACK_LABEL",
    "GIVE_BACK_MANY",
    "LIVE",
    "LOCKED",
    "LOGS",
    "MINE",
    "MODE_OFF",
    "MODE_SELECT",
    "MOVE_TRAIN",
    "NEEDS_LINK",
    "NOT_YOURS",
    "OPEN",
    "OPEN_SLOTS",
    "OPEN_STATUSES",
    "PANEL_MINUTES_KEY",
    "PANEL_TIMEOUT_FOOTER",
    "PANEL_TITLE",
    "PUT_IN",
    "PUT_THEM_IN",
    "REFRESH",
    "SAVE",
    "SETUP",
    "SLOT_COUNT_MAX",
    "START_TRAIN",
    "SWAP",
    "SWAP_THEM",
    "TAKEN_SLOTS",
    "TAKE_OFF_SELECT",
    "TRAIN_SELECT",
    "RaidMove",
    "SLOT_COUNT_MIN",
    "SLOT_MINUTES_MAX",
    "SLOT_MINUTES_MIN",
    "SLOT_TAKEN",
    "SLOT_UNKNOWN",
    "STATUSES",
    "STATUS_WORDS",
    "TERMINAL_STATUSES",
    "TITLE_LIMIT",
    "TRAIN_FULL",
    "TRAIN_LOCKED",
    "TRANSITIONS",
    "allowed_moves",
    "caps_ok",
    "cancelled_text",
    "card_buttons",
    "card_selects",
    "due_checkins",
    "due_reminders",
    "ends_at",
    "filled",
    "live_post_text",
    "may_claim",
    "may_move",
    "mine_options",
    "missed_reminders",
    "move_refusal",
    "neighbours",
    "next_open_position",
    "open_positions",
    "panel_minutes",
    "positions_word",
    "reminder_text",
    "render_lineup",
    "root_buttons",
    "root_selects",
    "slot_at",
    "slot_label",
    "slot_options",
    "slot_times",
    "slots_held",
    "taken_positions",
    "train_options",
    "twitch_url",
]
