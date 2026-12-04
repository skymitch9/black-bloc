/* The Events page's marathon words and lines. PURE — no DOM, no fetch — so
   site/mock/marathon-words.test.mjs proves them under plain node.
   See docs/info/code-notes.md § site/public/assets/marathon-words.js. */

import { matches } from './listfilter.js';

export const BAF = 'BaF';

export const CARD_PEOPLE = 'People';
export const SETTINGS_FOLD = 'Settings for this marathon';
export const MORE = 'More…';
export const NO_BAF = `Nobody from ${BAF} is on this schedule yet.`;
export const LINK_NOTE = '**{name}** as {marathon}’s schedule writes it.';
export const SPOTLIGHT_BODY = 'A channel-only row for twitch.tv/{login} goes on the Go-live page — spotlit '
  + 'and announced while they stream, from {lead} h before their first run on {marathon} to {slack} h '
  + 'after their last.';
export const SPOTLIGHT_SLOT_BODY = 'A channel-only row for twitch.tv/{login} goes on the Go-live page — '
  + 'spotlit and announced while they stream, from {lead} h before this run to {slack} h after it.';
export const UNSPOTLIGHT_BODY = 'twitch.tv/{login} comes off the Go-live page; an announcement already out stays as posted.';
export const DRAWER_PARTS = ['the header', 'Spotlight', 'Pings', CARD_PEOPLE, SETTINGS_FOLD, 'the posts line', 'the moves', MORE];

const LAST_READ = 'Last read {ago}';
const NOT_READ = 'Not read yet';
const NEXT_READ = 'next read {in}';
const NEXT_READ_NOW = 'next read any minute now';
const CADENCE = 'every {near} min while it is near, every {far} h when it is far';
const PAUSED_READ = 'paused — not read until it is resumed';
const TROUBLE = 'Could not be read since {when} — {reason}; read again {in}';
const TROUBLE_PAUSED = 'Could not be read since {when} — {reason}; paused, so not read again until it is resumed';
const CELL_READ = 'read {ago}';
const CELL_NOT_READ = 'not read yet';
const CELL_PAUSED = 'paused';
const CELL_UNPUBLISHED = 'not published — again {in}';
const CELL_TROUBLE = 'could not be read — again {in}';
const FEED_EVERY = 'every {hours} h';
const FEED_LAST = 'last {ago}';
const FEED_NEXT = 'next {in}';
const FEED_NEVER = 'not checked yet';
const FEED_PAUSED = 'paused';
const FEED_TROUBLE = 'Could not be checked since {when} — {reason}; checked again {in}';
const SOURCES_TITLE = 'Where marathons come from · {count} source{s}';
const SOURCES_NEXT = 'next check {in}';
const SOURCES_OFF = 'checks are off';
const FEED_MARK = ' · feed';
const HEAD_READ = 'read {ago}';
const HEAD_NOT_READ = 'not read yet';
const HEAD_NEXT = 'next {in}';
const HEAD_PAUSED = 'paused';
const HEAD_RUNS = '{runs} run{s} · {baf} ' + BAF;
const HEAD_NO_RUNS = 'no runs yet';
const POSTS_PINNED = 'Board pinned in';
const POSTS_UP = 'Board up in';
const POSTS_NONE = 'No board yet';
const DATES_UNPUBLISHED = 'dates not published';
const DAY_TITLE = '{day} · {slots} slot{s} · {baf} ' + BAF;

export function said(text, values) {
  let out = String(text);
  for (const [key, value] of Object.entries(values)) out = out.replaceAll(`{${key}}`, String(value));
  return out;
}

function stamp(iso) {
  const at = new Date(iso || '');
  return Number.isNaN(at.getTime()) ? null : at.getTime();
}

export function span(seconds) {
  const total = Math.max(0, Math.round(Number(seconds) || 0));
  if (total < 60) return 'under a minute';
  const minutes = Math.round(total / 60);
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`;
  const days = Math.floor(hours / 24);
  return hours % 24 ? `${days} d ${hours % 24} h` : `${days} d`;
}

export function agoWords(iso, now = Date.now()) {
  const at = stamp(iso);
  if (at === null) return '—';
  const seconds = (now - at) / 1000;
  return seconds < 60 ? 'just now' : `${span(seconds)} ago`;
}

export function inWords(iso, now = Date.now()) {
  const at = stamp(iso);
  if (at === null) return null;
  const seconds = (at - now) / 1000;
  return seconds < 60 ? 'any minute now' : `in ${span(seconds)}`;
}

export function whenWords(iso) {
  const at = stamp(iso);
  if (at === null) return '—';
  return new Date(at).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
}

/** The full reading line (the header uses its warn-tone reason): `{ text, tone }`, tone `warn` when the last read failed. */
export function readingLine(row, cadence = {}, now = Date.now()) {
  const next = inWords(row.next_read_at, now);
  if (row.last_fetch_ok === false) {
    const values = { when: whenWords(row.last_fetched_at), reason: row.last_error || 'no reason given', in: next || 'soon' };
    return { text: said(row.active === false ? TROUBLE_PAUSED : TROUBLE, values), tone: 'warn' };
  }
  const bits = [row.last_fetched_at ? said(LAST_READ, { ago: agoWords(row.last_fetched_at, now) }) : NOT_READ];
  if (row.active === false) {
    bits.push(PAUSED_READ);
    return { text: bits.join(' · '), tone: null };
  }
  if (next) bits.push(next === 'any minute now' ? NEXT_READ_NOW : said(NEXT_READ, { in: next }));
  if (cadence.near || row.poll_minutes) {
    bits.push(said(CADENCE, { near: row.poll_minutes || cadence.near, far: cadence.far ?? '—' }));
  }
  return { text: bits.join(' · '), tone: null };
}

/** The table's short Schedule cell; the full reason is in the drawer. */
export function scheduleCell(row, now = Date.now()) {
  if (row.active === false) return CELL_PAUSED;
  const next = inWords(row.next_read_at, now) || 'soon';
  if (row.last_fetch_ok === false) return said(CELL_TROUBLE, { in: next });
  if (!row.last_fetched_at) return CELL_NOT_READ;
  if (!Number(row.runs)) return said(CELL_UNPUBLISHED, { in: next });
  return said(CELL_READ, { ago: agoWords(row.last_fetched_at, now) });
}

/** The header's quiet reading: `read 24 min ago · next in 6 min`, or the warn-tone reason. */
export function headerReading(row, now = Date.now()) {
  if (row.last_fetch_ok === false) return readingLine(row, {}, now);
  const bits = [row.last_fetched_at ? said(HEAD_READ, { ago: agoWords(row.last_fetched_at, now) }) : HEAD_NOT_READ];
  if (row.active === false) bits.push(HEAD_PAUSED);
  else {
    const next = inWords(row.next_read_at, now);
    if (next) bits.push(said(HEAD_NEXT, { in: next }));
  }
  return { text: bits.join(' · '), tone: null };
}

/** The header's counts: `16 runs · 5 BaF`. */
export function headerCounts(runList) {
  const runs = (runList || []).filter((one) => one.state !== 'dropped');
  if (!runs.length) return HEAD_NO_RUNS;
  return said(HEAD_RUNS, { runs: runs.length, s: runs.length === 1 ? '' : 's', baf: runs.filter((one) => one.ours).length });
}

export function feedNextAt(feed) {
  const last = stamp(feed.last_checked_at);
  if (last === null || !feed.active) return null;
  return new Date(last + Number(feed.hours || 0) * 3600000).toISOString();
}

/** A feed row's reading: `{ text, tone }` in the same shape as a marathon's. */
export function feedReading(feed, now = Date.now()) {
  const next = inWords(feedNextAt(feed), now);
  if (feed.last_ok === false) {
    const values = { when: whenWords(feed.last_checked_at), reason: feed.last_error || 'no reason given', in: next || 'soon' };
    return { text: said(FEED_TROUBLE, values), tone: 'warn' };
  }
  const bits = [said(FEED_EVERY, { hours: feed.hours })];
  bits.push(feed.last_checked_at ? said(FEED_LAST, { ago: agoWords(feed.last_checked_at, now) }) : FEED_NEVER);
  if (!feed.active) bits.push(FEED_PAUSED);
  else if (next) bits.push(said(FEED_NEXT, { in: next }));
  return { text: bits.join(' · '), tone: null };
}

export const FEED_WORDS_FIELD = 'Search words';
export const FEED_OWNER_FIELD = 'Owner';
export const FEED_WORDS_MAX = 5;
export const FEED_OWNER_BLANK = 'only events naming this channel';

/** A horaro.net events feed's two drawer fields, `{ key, label, value, placeholder, max? }`; none for other kinds. */
export function feedSearchFields(feed) {
  if (!feed || feed.source !== 'horaro_events') return [];
  return [
    { key: 'words', label: FEED_WORDS_FIELD, value: (feed.words || []).join(', '), placeholder: (feed.searches || []).join(', '), max: FEED_WORDS_MAX },
    { key: 'owner', label: FEED_OWNER_FIELD, value: feed.owner || '', placeholder: FEED_OWNER_BLANK },
  ];
}

export function sourcesTitle(feeds, { enabled = true } = {}, now = Date.now()) {
  const rows = feeds || [];
  const head = said(SOURCES_TITLE, { count: rows.length, s: rows.length === 1 ? '' : 's' });
  if (enabled === false) return `${head} · ${SOURCES_OFF}`;
  const soonest = rows.map(feedNextAt).filter(Boolean).sort()[0];
  return soonest ? `${head} · ${said(SOURCES_NEXT, { in: inWords(soonest, now) })}` : head;
}

/** The drawer's parts, top to bottom (Spotlight and Pings only with a channel). */
export function drawerParts() {
  return [...DRAWER_PARTS];
}

/** The one Posts line: `{ board, sent, hasBoard }` — `Board pinned in` (channel drawn beside it), `2 reminders · 1 shoutout`. */
export function postsLine(row) {
  const runs = row.run_list || [];
  const reminders = runs.reduce((total, one) => total + (Array.isArray(one.reminders_sent) ? one.reminders_sent.length : 0), 0);
  const shouts = runs.filter((one) => one.shouted).length;
  const hasBoard = Boolean(row.board_message_id);
  const board = hasBoard ? (row.board_pinned ? POSTS_PINNED : POSTS_UP) : POSTS_NONE;
  const sent = [
    reminders ? `${reminders} reminder${reminders === 1 ? '' : 's'}` : null,
    shouts ? `${shouts} shoutout${shouts === 1 ? '' : 's'}` : null,
  ].filter(Boolean).join(' · ');
  return { board, hasBoard, sent };
}

/** The marathon table's Source cell: the source words, and `· feed` when a feed made the row. */
export function sourceCell(row) {
  return `${row.source_word || row.source || '—'}${row.feed_id ? FEED_MARK : ''}`;
}

function zoned(iso, timeZone) {
  const at = stamp(iso);
  if (at === null) return null;
  const parts = {};
  const format = new Intl.DateTimeFormat('en-GB', {
    timeZone: timeZone || undefined,
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  });
  for (const one of format.formatToParts(new Date(at))) parts[one.type] = one.value;
  const months = { Jan: '01', Feb: '02', Mar: '03', Apr: '04', May: '05', Jun: '06', Jul: '07', Aug: '08', Sep: '09', Sept: '09', Oct: '10', Nov: '11', Dec: '12' };
  return {
    key: `${parts.year}-${months[parts.month] || '00'}-${String(parts.day).padStart(2, '0')}`,
    day: `${parts.weekday} ${Number(parts.day)} ${parts.month === 'Sept' ? 'Sep' : parts.month}`,
    time: `${parts.hour}:${parts.minute}`,
  };
}

/** The header's dates in the guild's zone: `Fri 25 Sep 12:59 – Sat 27 Sep 09:59`. */
export function datesWords(row, timeZone) {
  const start = zoned(row.starts_at, timeZone);
  if (!start) return DATES_UNPUBLISHED;
  const end = zoned(row.ends_at, timeZone);
  return end ? `${start.day} ${start.time} – ${end.day} ${end.time}` : `${start.day} ${start.time}`;
}

/** `15:15` in the guild's zone. */
export function slotTime(iso, timeZone) {
  const found = zoned(iso, timeZone);
  return found ? found.time : '—';
}

/** How long a run is booked for, as `0:43`. */
export function runLength(run) {
  const start = stamp(run.scheduled_at);
  const end = stamp(run.ends_at);
  if (start === null || end === null || end < start) return '';
  const minutes = Math.round((end - start) / 60000);
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`;
}

/** A BaF person's run as a short chip: `Sun 12 Jan 15:15 Super Metroid`. */
export function runChip(run, timeZone) {
  const found = zoned(run.scheduled_at, timeZone);
  return found ? `${found.day} ${found.time} ${run.game}` : String(run.game || '');
}

/**
 * The schedule by day in the guild's zone: `[{ key, label, runs, baf, today, past, open }]`.
 * A slot is one run, so a race shares its row. Today is open, a past day shut, a future day
 * shut unless it holds a BaF run.
 */
export function daysOf(runList, timeZone, now = Date.now()) {
  const today = zoned(new Date(now).toISOString(), timeZone).key;
  const days = new Map();
  const runs = (runList || [])
    .filter((one) => one.state !== 'dropped' && stamp(one.scheduled_at) !== null)
    .sort((a, b) => stamp(a.scheduled_at) - stamp(b.scheduled_at) || (a.order_no || 0) - (b.order_no || 0));
  for (const run of runs) {
    const found = zoned(run.scheduled_at, timeZone);
    if (!days.has(found.key)) days.set(found.key, { key: found.key, label: found.day, runs: [] });
    days.get(found.key).runs.push(run);
  }
  return [...days.values()].map((day) => {
    const baf = day.runs.filter((one) => one.ours).length;
    const isToday = day.key === today;
    const past = day.key < today;
    return { ...day, baf, today: isToday, past, open: isToday || (!past && baf > 0) };
  });
}

export function dayTitle(day) {
  const slots = day.runs.length;
  return said(DAY_TITLE, { day: day.label, slots, s: slots === 1 ? '' : 's', baf: day.baf });
}

/** The People answer's entry a person on a run belongs to. */
export function entryFor(board, runId, person) {
  const all = [...((board && board.baf) || []), ...((board && board.others) || [])];
  return all.find((entry) => (entry.runs || []).some((one) => String(one.id) === String(runId)
    && one.name === person.name && one.part === person.part)) || null;
}

/** Runner chips first, then hosts and commentators, each once. */
export function slotPeople(run) {
  const people = run.people || [];
  return [...people.filter((one) => one.part === 'runner'), ...people.filter((one) => one.part !== 'runner')];
}

/** The schedule filter's haystack: names, Twitch logins and games. */
export function slotText(run) {
  return [run.game, run.category, ...(run.people || []).flatMap((one) => [one.name, one.login, one.member_name])]
    .filter(Boolean)
    .join(' ');
}

export function slotMatches(run, query) {
  return matches(slotText(run), query);
}

const ARCHIVE_TITLE = 'Archive';
const ARCHIVE_TITLE_COUNT = 'Archive · {count}';
const ARCHIVE_WHY = { ended: 'archived', staff: 'archived', removed: 'removed', stale: 'archived' };
const STALE_WHY = 'stale';
const ARCHIVED_AGO = '{why} {ago}';
const ARCHIVED_AGO_BY = '{why} {ago} by {who}';
const ARCHIVED_AFTER = '{ago}, {days} after its last run';
const ARCHIVED_BY_SWEEP = 'moved here by the sweep {days} after its last run';
const ARCHIVED_BY_STAFF = '{why} by {who}';
const ARCHIVED_BY_NOBODY = '{why} by staff';
const ARCHIVE_LINE_COUNTS = '{runs} run{s} · {baf} ' + BAF;
const DAY = 86400;

/** Whole days once it is two days or more, so an old row does not read `81 d 22 h`. */
function roughly(seconds) {
  const days = Math.round(seconds / DAY);
  return seconds >= 2 * DAY ? `${days} days` : span(seconds);
}

function sinceEnd(row) {
  const moved = stamp(row.archived_at);
  const ended = stamp(row.ends_at);
  return moved !== null && ended !== null && moved >= ended ? roughly((moved - ended) / 1000) : null;
}

/** The Archive foldout's title: the word alone while it is empty, then its count. */
export function archiveTitle(total) {
  const count = Number(total) || 0;
  return count ? said(ARCHIVE_TITLE_COUNT, { count }) : ARCHIVE_TITLE;
}

/** One archive line's when: how long ago, and by whom when staff moved it. */
export function archivedWhen(row, now = Date.now()) {
  const at = stamp(row.archived_at);
  const ago = at === null ? '—' : (now - at < 60000 ? 'just now' : `${roughly((now - at) / 1000)} ago`);
  const why = ARCHIVE_WHY[row.archived_why] || 'archived';
  if (row.archived_why === 'ended') {
    const days = sinceEnd(row);
    return said(ARCHIVED_AGO, { why, ago: days ? said(ARCHIVED_AFTER, { ago, days }) : ago });
  }
  return row.archived_by_name ? said(ARCHIVED_AGO_BY, { why, ago, who: row.archived_by_name }) : said(ARCHIVED_AGO, { why, ago });
}

/** The state word of a marathon archived as unreadable, from its setting; '' for any other. */
export function archivedStale(row) {
  return row && row.archived_why === STALE_WHY ? String(row.archived_why_word || STALE_WHY) : '';
}

/** The archived drawer's who: the sweep and its grace, the stale word, or who moved it. */
export function archivedWho(row) {
  const why = ARCHIVE_WHY[row.archived_why] || 'archived';
  if (archivedStale(row)) return archivedStale(row);
  if (row.archived_why === 'ended') {
    const days = sinceEnd(row);
    return days ? said(ARCHIVED_BY_SWEEP, { days }) : 'moved here by the sweep';
  }
  return row.archived_by_name ? said(ARCHIVED_BY_STAFF, { why, who: row.archived_by_name }) : said(ARCHIVED_BY_NOBODY, { why });
}

/** One archived marathon's counts, in the same words as the live header. */
export function archiveCounts(row) {
  const runs = Number(row.runs) || 0;
  return said(ARCHIVE_LINE_COUNTS, { runs, s: runs === 1 ? '' : 's', baf: Number(row.ours) || 0 });
}

const TRACKED_WORDS = { tracked: 'tracked', ignored: 'ignored', found: 'found', archived: 'archived' };
const TRACKED_TONES = { tracked: 'ok', ignored: null, found: 'warn', archived: null };
const TRACKED_BY = 'tracked by {who}';
const TRACKED_SELF = 'tracked by its feed';
const IGNORED_BY = 'ignored by {who}';
const FOUND_LINE = 'found · not tracked';

/** The Tracked column and the drawer's state: found, tracked or ignored, with its tone. */
export function trackedCell(row) {
  const state = TRACKED_WORDS[row.tracked_state] ? row.tracked_state : 'found';
  return { text: TRACKED_WORDS[state], tone: TRACKED_TONES[state] };
}

/** The drawer header's state line, in the words the inbox message uses. */
export function trackedLine(row) {
  if (row.tracked_state === 'tracked') {
    return row.tracked_by_name ? said(TRACKED_BY, { who: row.tracked_by_name }) : TRACKED_SELF;
  }
  if (row.tracked_state === 'ignored') {
    return row.ignored_by_name ? said(IGNORED_BY, { who: row.ignored_by_name }) : 'ignored';
  }
  if (row.tracked_state === 'archived') return 'archived';
  return FOUND_LINE;
}

/** Only the moves that change something: Track and Ignore, Untrack, or Track anyway. */
export function trackMoves(row) {
  return {
    found: ['track', 'ignore'],
    tracked: ['untrack'],
    ignored: ['anyway'],
  }[row.tracked_state] || [];
}

/** The bar: the tracking move, Read it now while it is read, Archive it, More…. */
export function barMoves(row) {
  return [...trackMoves(row), row.active ? 'read' : null, 'archive', 'more'].filter(Boolean);
}

/** Under More…: the rare moves, each only where it changes something. */
export function moreMoves(row) {
  return [
    'rename',
    row.active ? 'pause' : 'resume',
    row.inbox_message_url ? null : 'inbox',
    row.retimed_runs ? 'sheet_times' : null,
  ].filter(Boolean);
}

/** A person on a slot: the Discord People view's moves in its order. */
export function slotMoves(entry, person, { archived = false } = {}) {
  if (archived) return [];
  const found = entry || {};
  const held = found.baf_rule && found.baf_rule.state === 'role';
  const moves = held ? ['baf_rule'] : ['link'];
  if (!found.member && found.looks_like) moves.push('link_near');
  if (found.member && found.matched_by === 'pairing' && found.pairing_id) moves.push('unlink', 'twitch');
  if (found.generic && found.baf_name_id) moves.push('unbaf_name');
  else if (!found.member && !held && !found.baf_rule && (found.key || found.name)) moves.push('baf_name');
  const channelMove = found.spotlight_id ? 'unspotlight' : (found.channel_id ? 'on_golive' : 'spotlight');
  if (found.login && !(channelMove === 'spotlight' && found.announce_optout)) moves.push(channelMove);
  if (found.user_id && found.opted_out !== null && found.opted_out !== undefined) moves.push(found.opted_out ? 'opt_in' : 'opt_out');
  if (found.user_id && found.mention) moves.push('mention');
  if (!held && found.baf_rule) moves.push('baf_rule');
  if (person && person.user_id && person.announce && person.announce.move) moves.push('run_answer');
  return moves;
}

/** Under a slot's people: the run on the tracker, its shoutout, its event link. */
export function runMoves(run, marathon, { archived = false } = {}) {
  if (archived) return [];
  return ['tracker', run.shoutable && marathon.tracked ? 'shout' : null, run.event_id ? 'event' : null].filter(Boolean);
}

const RUN_HASH = /^#?marathon-(\d+)(?:-run-(\d+))?$/;

export function trackerRunHash(marathonId, runId) {
  return `#marathon-${marathonId}-run-${runId}`;
}

export function trackerRunOf(hash) {
  const found = RUN_HASH.exec(String(hash || '').trim());
  return found ? { marathon: found[1], run: found[2] || null } : null;
}

/** A switch with a server default: `default` while it follows it, `own` once it has its own. */
export function switchDefault(state) {
  if (!state || state.default === undefined) return null;
  return state.own === null || state.own === undefined ? 'default' : 'own';
}

/** The event mode with only the BaF run/host half moved (marathon_thread_controls.wanted_mode's other half). */
export function runsMode(mode, on) {
  const marathon = ['marathon', 'both'].includes(mode);
  if (on) return marathon ? 'both' : 'runs';
  return marathon ? 'marathon' : 'none';
}
