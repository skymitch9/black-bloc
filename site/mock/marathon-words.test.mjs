// The Events page's marathon words, proved without a browser: the drawer's five parts, the
// header's reading and counts, the full reading line, the table's Schedule cell and the Sources foldout's title.
//
//   node --test site/mock/marathon-words.test.mjs

import assert from 'node:assert/strict';
import test from 'node:test';

import {
  dayTitle,
  daysOf,
  datesWords,
  drawerParts,
  entryFor,
  feedSearchFields,
  runChip,
  runLength,
  slotMatches,
  slotPeople,
  slotTime,
  sourceCell,
  feedReading,
  headerCounts,
  headerReading,
  postsLine,
  readingLine,
  scheduleCell,
  sourcesTitle,
} from '../public/assets/marathon-words.js';

const NOW = Date.parse('2026-09-25T18:00:00Z');
const at = (minutes) => new Date(NOW + minutes * 60000).toISOString();
const CADENCE = { near: 30, far: 24 };

test('the drawer draws its parts in order, header first and the moves last', () => {
  assert.deepEqual(drawerParts(), ['the header', 'Spotlight', 'Pings', 'People', 'Settings for this marathon', 'the posts line', 'the moves', 'More…']);
});

test('the header reads short: when it was read, when next, and the counts', () => {
  assert.deepEqual(headerReading({ active: true, last_fetch_ok: true, last_fetched_at: at(-24), next_read_at: at(6) }, NOW), { text: 'read 24 min ago · next in 6 min', tone: null });
  assert.equal(headerReading({ active: false, last_fetched_at: at(-60) }, NOW).text, 'read 1 h ago · paused');
  assert.equal(headerReading({ active: true }, NOW).text, 'not read yet');
  const trouble = headerReading({ active: true, last_fetch_ok: false, last_fetched_at: at(-30), last_error: 'no schedule yet', next_read_at: at(10) }, NOW);
  assert.equal(trouble.tone, 'warn');
  assert.match(trouble.text, /^Could not be read since .+ — no schedule yet; read again in 10 min$/);
  assert.equal(headerCounts([{ state: 'done', ours: true }, { state: 'live', ours: false }, { state: 'upcoming', ours: true }, { state: 'dropped', ours: true }]), '3 runs · 2 BaF');
  assert.equal(headerCounts([{ state: 'upcoming', ours: false }]), '1 run · 0 BaF');
  assert.equal(headerCounts([]), 'no runs yet');
});

test('the header dates read in the guild zone, weekday first', () => {
  const row = { starts_at: '2026-09-25T19:59:00Z', ends_at: '2026-09-27T16:59:00Z' };
  assert.equal(datesWords(row, 'America/Phoenix'), 'Fri 25 Sep 12:59 – Sun 27 Sep 09:59');
  assert.equal(datesWords({}, 'America/Phoenix'), 'dates not published');
});

test('a healthy read says when it was, when it is next, and the cadence', () => {
  const found = readingLine({ active: true, last_fetch_ok: true, last_fetched_at: at(-20), next_read_at: at(10), poll_minutes: null }, CADENCE, NOW);
  assert.equal(found.text, 'Last read 20 min ago · next read in 10 min · every 30 min while it is near, every 24 h when it is far');
  assert.equal(found.tone, null);
  const own = readingLine({ active: true, last_fetched_at: at(-5), next_read_at: at(5), poll_minutes: 10 }, CADENCE, NOW);
  assert.match(own.text, /every 10 min while it is near/);
});

test('a failed read says why, in the warn tone, and when it is tried again', () => {
  const found = readingLine({ active: true, last_fetch_ok: false, last_fetched_at: at(-30), last_error: 'the GDQ tracker has the event but has not published its schedule yet', next_read_at: at(10) }, CADENCE, NOW);
  assert.equal(found.tone, 'warn');
  assert.match(found.text, /^Could not be read since .+ — the GDQ tracker has the event but has not published its schedule yet; read again in 10 min$/);
});

test('a paused marathon says it is paused, never a next read', () => {
  const found = readingLine({ active: false, last_fetched_at: at(-60), next_read_at: null }, CADENCE, NOW);
  assert.equal(found.text, 'Last read 1 h ago · paused — not read until it is resumed');
});

test('the table cell is short', () => {
  assert.equal(scheduleCell({ active: true, last_fetched_at: at(-19), runs: 11, next_read_at: at(11) }, NOW), 'read 19 min ago');
  assert.equal(scheduleCell({ active: true, last_fetched_at: at(-19), runs: 0, next_read_at: at(10) }, NOW), 'not published — again in 10 min');
  assert.equal(scheduleCell({ active: true, last_fetch_ok: false, last_fetched_at: at(-19), next_read_at: at(10) }, NOW), 'could not be read — again in 10 min');
  assert.equal(scheduleCell({ active: false }, NOW), 'paused');
});

test('a feed reads in the same shape, and the foldout title names the soonest check', () => {
  const feeds = [
    { active: true, hours: 6, last_checked_at: at(-19), last_ok: true },
    { active: true, hours: 6, last_checked_at: at(-300), last_ok: true },
    { active: false, hours: 6, last_checked_at: at(-10), last_ok: true },
  ];
  assert.equal(feedReading(feeds[0], NOW).text, 'every 6 h · last 19 min ago · next in 5 h 41 min');
  assert.equal(feedReading(feeds[2], NOW).text, 'every 6 h · last 10 min ago · paused');
  assert.equal(sourcesTitle(feeds, {}, NOW), 'Where marathons come from · 3 sources · next check in 1 h');
  assert.equal(sourcesTitle(feeds, { enabled: false }, NOW), 'Where marathons come from · 3 sources · checks are off');
});

test('the posts line counts the reminders and shoutouts from the runs, and says nothing of zero', () => {
  const found = postsLine({ board_message_id: '1', board_pinned: true, run_list: [{ reminders_sent: [120, 15], shouted: true }, { reminders_sent: [], shouted: false }] });
  assert.deepEqual(found, { board: 'Board pinned in', hasBoard: true, sent: '2 reminders · 1 shoutout' });
  assert.equal(postsLine({ board_message_id: '1', run_list: [] }).board, 'Board up in');
  assert.deepEqual(postsLine({ run_list: [] }), { board: 'No board yet', hasBoard: false, sent: '' });
});

test('the table names the source, and a feed-made row says so', () => {
  assert.equal(sourceCell({ source_word: 'GDQ tracker', feed_id: 1 }), 'GDQ tracker · feed');
  assert.equal(sourceCell({ source_word: 'horaro.net', feed_id: null }), 'horaro.net');
});

// 2027-01-12 is a Tuesday; 20:00 UTC is 13:00 in Phoenix (UTC-7, no DST).
const DAY_NOW = Date.parse('2027-01-12T20:00:00Z');
const t = (minutes) => new Date(DAY_NOW + minutes * 60000).toISOString();
const RUNS = [
  { id: 1, game: 'Halo 2', scheduled_at: t(-300), ends_at: t(-240), state: 'done', ours: true, people: [] },
  { id: 2, game: 'Super Mario 64', category: '16 Star', scheduled_at: t(-20), ends_at: t(23), state: 'live', ours: true, people: [
    { name: 'Moth', part: 'commentator', user_id: '4' },
    { name: 'Casey', login: 'caseyfast', part: 'runner', user_id: '2' },
    { name: 'TheKing', login: 'thekingspride', part: 'runner', user_id: null },
  ] },
  { id: 3, game: 'Celeste', scheduled_at: t(1500), ends_at: t(1560), state: 'upcoming', ours: false, people: [] },
  { id: 4, game: 'Kirby', scheduled_at: t(3000), ends_at: t(3060), state: 'upcoming', ours: true, people: [] },
  { id: 5, game: 'Dropped', scheduled_at: t(10), ends_at: t(70), state: 'dropped', ours: true, people: [] },
  { id: 6, game: 'Yesterday', scheduled_at: t(-1500), ends_at: t(-1440), state: 'done', ours: false, people: [] },
];

test('the schedule goes by day in the guild zone: today open, past shut, future shut unless BaF', () => {
  const days = daysOf(RUNS, 'America/Phoenix', DAY_NOW);
  assert.deepEqual(days.map((one) => one.label), ['Mon 11 Jan', 'Tue 12 Jan', 'Wed 13 Jan', 'Thu 14 Jan']);
  assert.deepEqual(days.map((one) => one.runs.length), [1, 2, 1, 1]);
  assert.deepEqual(days.map((one) => one.open), [false, true, false, true]);
  assert.equal(days[1].today, true);
  assert.equal(dayTitle(days[1]), 'Tue 12 Jan · 2 slots · 2 BaF');
  assert.equal(dayTitle(days[2]), 'Wed 13 Jan · 1 slot · 0 BaF');
});

test('a slot reads its time, its length, runners first, and a BaF run is a short chip', () => {
  assert.equal(slotTime(RUNS[1].scheduled_at, 'America/Phoenix'), '12:40');
  assert.equal(runLength(RUNS[1]), '0:43');
  assert.deepEqual(slotPeople(RUNS[1]).map((one) => one.name), ['Casey', 'TheKing', 'Moth']);
  assert.equal(runChip(RUNS[1], 'America/Phoenix'), 'Tue 12 Jan 12:40 Super Mario 64');
  assert.ok(slotMatches(RUNS[1], 'thekings'));
  assert.ok(slotMatches(RUNS[1], 'mario'));
  assert.ok(!slotMatches(RUNS[1], 'celeste'));
});

test('a person on a slot finds their line in the People answer', () => {
  const board = {
    baf: [{ name: 'Casey', runs: [{ id: 2, name: 'Casey', part: 'runner' }] }],
    others: [{ name: 'TheKing', runs: [{ id: 2, name: 'TheKing', part: 'runner' }] }],
  };
  assert.equal(entryFor(board, 2, RUNS[1].people[1]).name, 'Casey');
  assert.equal(entryFor(board, 2, RUNS[1].people[2]).name, 'TheKing');
  assert.equal(entryFor(board, 3, RUNS[1].people[2]), null);
});

test('the Archive foldout says Archive alone while empty, then its count', async () => {
  const { archiveTitle } = await import('../public/assets/marathon-words.js');
  assert.equal(archiveTitle(0), 'Archive');
  assert.equal(archiveTitle(undefined), 'Archive');
  assert.equal(archiveTitle(2), 'Archive · 2');
});

test('an archived row says who moved it: the sweep by its grace, staff by name', async () => {
  const { archivedStale, archivedWhen, archivedWho, archiveCounts } = await import('../public/assets/marathon-words.js');
  const now = Date.parse('2026-10-10T12:00:00Z');
  const swept = { archived_why: 'ended', archived_at: '2026-09-20T12:00:00Z', ends_at: '2026-09-13T08:00:00Z' };
  assert.equal(archivedWhen(swept, now), 'archived 20 days ago, 7 days after its last run');
  assert.equal(archivedWho(swept), 'moved here by the sweep 7 days after its last run');
  const staff = { archived_why: 'staff', archived_at: '2026-10-10T09:00:00Z', archived_by_name: 'Sky' };
  assert.equal(archivedWhen(staff, now), 'archived 3 h ago by Sky');
  assert.equal(archivedWho(staff), 'archived by Sky');
  const removed = { archived_why: 'removed', archived_at: '2026-10-10T11:59:30Z' };
  assert.equal(archivedWhen(removed, now), 'removed just now');
  assert.equal(archivedWho(removed), 'removed by staff');
  assert.equal(archivedWho({ archived_why: 'ended', archived_at: null }), 'moved here by the sweep');
  const stale = { archived_why: 'stale', archived_why_word: 'could not be read', archived_at: '2026-10-10T09:00:00Z', archived_by_name: null };
  assert.equal(archivedWhen(stale, now), 'archived 3 h ago');
  assert.equal(archivedWho(stale), 'could not be read');
  assert.equal(archivedStale(stale), 'could not be read');
  assert.equal(archivedStale({ ...stale, archived_why_word: 'schedule went away' }), 'schedule went away');
  for (const other of [swept, staff, removed, null]) assert.equal(archivedStale(other), '');
  assert.equal(archiveCounts({ runs: 1, ours: 0 }), '1 run · 0 BaF');
  assert.equal(archiveCounts({ runs: 3, ours: 1 }), '3 runs · 1 BaF');
});

test('the inbox state reads found, tracked or ignored, and draws only the valid moves', async () => {
  const { trackedCell, trackedLine, trackMoves } = await import('../public/assets/marathon-words.js');
  assert.deepEqual(trackedCell({ tracked_state: 'tracked' }), { text: 'tracked', tone: 'ok' });
  assert.deepEqual(trackedCell({ tracked_state: 'found' }), { text: 'found', tone: 'warn' });
  assert.deepEqual(trackedCell({ tracked_state: 'ignored' }), { text: 'ignored', tone: null });
  assert.deepEqual(trackedCell({}), { text: 'found', tone: 'warn' });
  assert.equal(trackedLine({ tracked_state: 'tracked', tracked_by_name: 'A Lead' }), 'tracked by A Lead');
  assert.equal(trackedLine({ tracked_state: 'tracked', tracked_by_name: null }), 'tracked by its feed');
  assert.equal(trackedLine({ tracked_state: 'ignored', ignored_by_name: 'Sky' }), 'ignored by Sky');
  assert.equal(trackedLine({ tracked_state: 'found' }), 'found · not tracked');
  assert.deepEqual(trackMoves({ tracked_state: 'found' }), ['track', 'ignore']);
  assert.deepEqual(trackMoves({ tracked_state: 'tracked' }), ['untrack']);
  assert.deepEqual(trackMoves({ tracked_state: 'ignored' }), ['anyway']);
  assert.deepEqual(trackMoves({ tracked_state: 'archived' }), []);
});

test('a horaro.net events feed draws an Owner and a Search words field; other feeds draw none', () => {
  const rgl = { source: 'horaro_events', owner: 'RGLtvMarathons', words: ['RGL', 'RGLtv', 'Retrothon'], searches: ['RGL', 'RGLtv', 'Retrothon'] };
  const fields = feedSearchFields(rgl);
  assert.deepEqual(fields.map((one) => [one.key, one.label, one.value]), [
    ['words', 'Search words', 'RGL, RGLtv, Retrothon'],
    ['owner', 'Owner', 'RGLtvMarathons'],
  ]);
  assert.ok(fields.every((one) => !('help' in one)));
  assert.equal(fields[0].max, 5);
  const blank = feedSearchFields({ source: 'horaro_events', owner: '', words: [], searches: ['Fast Pace'] });
  assert.deepEqual(blank.map((one) => [one.value, one.placeholder]), [['', 'Fast Pace'], ['', 'only events naming this channel']]);
  assert.deepEqual(feedSearchFields({ source: 'gdq', owner: null, words: null }), []);
  assert.deepEqual(feedSearchFields(null), []);
});

test('the bar is the tracking move, Read it now while active, Archive it and More…', async () => {
  const { barMoves, moreMoves } = await import('../public/assets/marathon-words.js');
  assert.deepEqual(barMoves({ tracked_state: 'tracked', active: true }), ['untrack', 'read', 'archive', 'more']);
  assert.deepEqual(barMoves({ tracked_state: 'found', active: false }), ['track', 'ignore', 'archive', 'more']);
  assert.deepEqual(barMoves({ tracked_state: 'ignored', active: true }), ['anyway', 'read', 'archive', 'more']);
  assert.deepEqual(moreMoves({ active: true, inbox_message_url: null, retimed_runs: 2 }), ['rename', 'pause', 'inbox', 'sheet_times']);
  assert.deepEqual(moreMoves({ active: false, inbox_message_url: 'https://x', retimed_runs: 0 }), ['rename', 'resume']);
  assert.ok(!barMoves({ tracked_state: 'tracked', active: true }).includes('remove'));
});

test('a slot draws the People view’s set in its order, and the tracker and Shout under it', async () => {
  const { slotMoves, runMoves } = await import('../public/assets/marathon-words.js');
  const baf = {
    user_id: '21', login: 'skyruns', member: true, matched_by: 'pairing', pairing_id: 4, opted_out: false,
    mention: { move: 'plain' },
  };
  const person = { user_id: '21', announce: { move: 'out' } };
  assert.deepEqual(slotMoves(baf, person), ['link', 'unlink', 'twitch', 'spotlight', 'opt_out', 'mention', 'run_answer']);
  assert.deepEqual(
    slotMoves({ ...baf, spotlight_id: 9, channel_id: 9, opted_out: true }, { ...person, announce: { move: null } }),
    ['link', 'unlink', 'twitch', 'unspotlight', 'opt_in', 'mention'],
  );
  assert.deepEqual(slotMoves({ login: 'x', channel_id: 3, looks_like: { user_id: '7', username: 'x' } }, { name: 'X' }), ['link', 'link_near', 'on_golive']);
  assert.deepEqual(slotMoves({}, { name: 'Nobody' }), ['link']);
  assert.deepEqual(slotMoves({ key: 'crew', name: 'Crew' }, { name: 'Crew' }), ['link', 'baf_name']);
  assert.deepEqual(
    slotMoves({ key: 'crew', name: 'Crew', generic: true, baf_name_id: 3, user_id: null, member: false }, { name: 'Crew', generic: true }),
    ['link', 'unbaf_name'],
  );
  assert.ok(!slotMoves(baf, person).includes('baf_name'));
  assert.ok(!slotMoves({ key: 'quietkid', login: 'q', baf_rule: { state: 'role' } }, { name: 'QuietKid' }).includes('baf_name'));
  assert.deepEqual(slotMoves(baf, person, { archived: true }), []);
  assert.deepEqual(slotMoves({ login: 'quietkid_tv', baf_rule: { state: 'role' } }, { name: 'QuietKid' }), ['baf_rule', 'spotlight']);
  assert.deepEqual(
    slotMoves({ ...baf, baf_rule: { state: 'override' } }, { ...person, announce: { move: null } }),
    ['link', 'unlink', 'twitch', 'spotlight', 'opt_out', 'mention', 'baf_rule'],
  );
  assert.deepEqual(runMoves({ shoutable: true }, { tracked: true }), ['tracker', 'shout']);
  assert.deepEqual(runMoves({ shoutable: true, can_mark_done: true, can_mark_live: true, can_mark_upcoming: true, ours: true }, { tracked: false }), ['tracker']);
  assert.deepEqual(runMoves({ event_id: 5 }, { tracked: true }), ['tracker', 'event']);
});

test('the tracker link for one run opens its row', async () => {
  const { trackerRunHash, trackerRunOf } = await import('../public/assets/marathon-words.js');
  assert.equal(trackerRunHash(4, 12), '#marathon-4-run-12');
  assert.deepEqual(trackerRunOf('#marathon-4-run-12'), { marathon: '4', run: '12' });
  assert.deepEqual(trackerRunOf('#marathon-4'), { marathon: '4', run: null });
  assert.equal(trackerRunOf('#nope'), null);
});

test('a switch with a server default says so, and offers the way back only when it has its own', async () => {
  const { switchDefault } = await import('../public/assets/marathon-words.js');
  assert.equal(switchDefault({ own: null, on: true, default: true }), 'default');
  assert.equal(switchDefault({ own: false, on: false, default: true }), 'own');
  assert.equal(switchDefault(null), null);
});

test('BaF run/host events moves only its half of the event mode', async () => {
  const { runsMode } = await import('../public/assets/marathon-words.js');
  assert.equal(runsMode('none', true), 'runs');
  assert.equal(runsMode('marathon', true), 'both');
  assert.equal(runsMode('both', false), 'marathon');
  assert.equal(runsMode('runs', false), 'none');
});

test('the drawer’s ask bodies and empty line say what happens, not how the drawer works', async () => {
  const words = await import('../public/assets/marathon-words.js');
  assert.equal(words.NO_BAF, 'Nobody from BaF is on this schedule yet.');
  assert.equal(words.LINK_NOTE, '**{name}** as {marathon}’s schedule writes it.');
  assert.equal(words.UNSPOTLIGHT_BODY, 'twitch.tv/{login} comes off the Go-live page; an announcement already out stays as posted.');
  for (const body of [words.SPOTLIGHT_BODY, words.SPOTLIGHT_SLOT_BODY]) {
    assert.ok(body.startsWith('A channel-only row for twitch.tv/{login} goes on the Go-live page'));
    assert.ok(!body.includes('Stop spotlighting'));
  }
  assert.ok(words.SPOTLIGHT_BODY.endsWith('to {slack} h after their last.'));
  assert.ok(words.SPOTLIGHT_SLOT_BODY.endsWith('to {slack} h after it.'));
});

test('someone who stopped every announcement is never offered Spotlight… (one-optout)', async () => {
  const { slotMoves } = await import('../public/assets/marathon-words.js');
  const quiet = { login: 'quietone', user_id: '21', member: true, opted_out: false, announce_optout: true };
  assert.ok(!slotMoves(quiet, { name: 'Quiet' }).includes('spotlight'));
  assert.ok(slotMoves({ ...quiet, announce_optout: false }, { name: 'Quiet' }).includes('spotlight'));
  assert.ok(slotMoves({ ...quiet, spotlight_id: 4 }, { name: 'Quiet' }).includes('unspotlight'));
});
