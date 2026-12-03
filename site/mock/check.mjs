// Checks a running mock against site/mock/contract.json: every page loads, and every
// route answers with the keys the pages read. The same table tests/api/test_contract.py
// runs against the real routers, so a shape can only be right in one half and wrong in
// the other if somebody edits one and not the file both read.
//
//   node site/mock/server.mjs &
//   node site/mock/check.mjs            (or MOCK_PORT=8788 node site/mock/check.mjs)
//
// Exits 0 when everything matched, 1 with a list of what did not.

import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const HERE = fileURLToPath(new URL('.', import.meta.url));
const PORT = Number(process.env.MOCK_PORT || 8788);
const BASE = `http://127.0.0.1:${PORT}`;

const contract = JSON.parse(await readFile(new URL('./contract.json', import.meta.url), 'utf8'));

// The mock's own fixture ids, so the {placeholders} in the table point at rows it has.
const IDS = {
  member_id: '700000000000000002',
  // §8: Quiet Kid waits for an event in the seed, so Change the date reaches a wait.
  waiting_member_id: '700000000000000006',
  case_id: '9',
  // A case the seed already has VOIDED, because /restore is only legal from there and every
  // contract entry runs against a fresh seed.
  voided_case_id: '8',
  event_id: '3',
  ticket_id: '5',
  hit_id: '7',
  // Sticky messages: #general carries a running one and the test channel a paused one,
  // so Pause, Remove and Resume each reach a row their move is legal on.
  sticky_channel_id: '800000000000000002',
  sticky_paused_channel_id: '800000000000000003',
  // The leaderboard is already the sticky post in #speed-and-pbs, so Pin answers "already".
  board_channel_id: '1076003845232148580',
  // The personal best feed: one member in each state a move is legal from.
  pb_matched_member_id: '700000000000000002',
  pb_free_member_id: '700000000000000003',
  pb_opted_out_member_id: '700000000000000006',
  pb_blocked_member_id: '700000000000000007',
  pb_post_id: '3',
  // Tournament brackets: one tournament in each state a route is legal from. 5 is running with
  // Nick (the staff session) on W1-1 against a guest whose side reported, so Confirm and Dispute
  // are his own moves; 6 is running with its only set final, so Complete and Reset reach it.
  bracket_draft_id: '1',
  bracket_signups_id: '2',
  bracket_checkin_id: '3',
  bracket_seeding_id: '4',
  bracket_running_id: '5',
  bracket_finished_id: '6',
  bracket_complete_id: '7',
  bracket_cancelled_id: '8',
  bracket_entrant_id: '11',
  bracket_removed_entrant_id: '13',
  bracket_checkin_entrant_id: '21',
  bracket_running_entrant_id: '42',
  // Move to #knuck-up: 12 is a rehearsal (its thread was made in shadow); the contract entry turns
  // brackets_mode on and points brackets_channel_id at #general for that one request.
  bracket_rehearsal_id: '12',
  bracket_forum_id: '800000000000000002',
  // Pools into a bracket: 17 is in pools with every pool finished, so Advance builds its final;
  // 18 has its final built with nothing played, so Back to pools takes it away.
  bracket_pooled_id: '17',
  bracket_final_id: '18',
  // A list bracket decided by votes: 19 runs with W1-1 and W1-2 open to vote.
  bracket_vote_id: '19',
  // A sports bracket in seeding with one matched entrant, the Celtics (ESPN 2).
  bracket_sports_id: '21',
  bracket_sports_entrant_id: '251',
  // Sports brackets live: 22 runs fed with a live set, 23 has its feed down and W1-1 held,
  // 24 is an empty fed bracket to Import into and 25 is run by hand with three teams to Build.
  bracket_sports_live_id: '22',
  // Pick sheets: 26 is the open NFL bracket; the member is the mock's own session, Nick.
  bracket_picks_id: '26',
  bracket_picks_member_id: '700000000000000001',
  bracket_sports_held_id: '23',
  bracket_sports_import_id: '24',
  bracket_sports_build_id: '25',
  // The point system: run 1 is pending, 2 approved, 3 rejected; bounty 1 is live.
  points_pending_id: '1',
  points_approved_id: '2',
  points_rejected_id: '3',
  points_bounty_id: '1',
  structure_old_id: '1',
  structure_new_id: '2',
  test_channel_id: '800000000000000003',
  lobby_channel_id: '800000000000000009',
  room_channel_id: '800000000000000010',
  plain_role_id: '900000000000000005',
  request_id: '4',
  grant_id: '5',
  poll_id: '3',
  poll_request_id: '2',
  poll_recurrence_id: '4',
  chat_intent_id: '1',
  chat_line_id: '1',
  // A STAFF-written knowledge note. The mock's third section is the one Black Bloc writes for
  // itself, and every write on that one refuses in words — see the contract's own note.
  chat_section_id: '1',
  // The review queue: 1, 2 and 3 are open with a phrase, a fact and a new intent suggested; 4 is
  // the dismissed one, the only kind Reopen takes.
  chat_review_id: '1',
  chat_review_change_id: '2',
  chat_review_dismiss_id: '3',
  chat_review_dismissed_id: '4',
  // The channel review: #welcome is one of the 94 channels the bot's seed drafted, so use,
  // none and reset all reach it; the fixture test channel has no draft and is refused.
  drafted_channel_id: '1285369365071527997',
  // Staff's per-channel reach word: #general, outside every ignored category, so both moves land
  // (the fixture test channel sits in the ticket category on the real router and is refused 409).
  reach_channel_id: '800000000000000002',
  // request_id above is a ROLE request; a feature request is a different table and gets its
  // own pair: 25 is the staff session's own pending row, 30 is somebody else's.
  feature_request_id: '25',
  member_request_id: '30',
  // A row the seed already has ON HOLD, because /resume is only legal from there and every
  // contract entry runs against a fresh seed.
  held_request_id: '20',
  // 13c: a row the seed already has READY TO CHECK, so /accept and /sendback reach it without
  // walking the machine first, and one already being worked on, which is where /ready is legal.
  review_request_id: '11',
  progress_request_id: '12',
  // F14: {member_id} already HAS a ping role in the seed, so the GET and the DELETE act on it
  // and the POST needs somebody who does not — otherwise it answers the 409 it should.
  ping_member_id: '700000000000000004',
  // Phase 18: train 1 is the upcoming one, still open, so lock/assign/swap all reach it.
  raid_train_id: '1',
  // Marathons: AGDQ 2027 is on now; run 9 is ours (Moth, on commentary through the every-
  // schedule pairing 1), still coming up and never shouted, so shout and done both reach it.
  marathon_id: '1',
  // Request #17: a role menu that ends with marathon 1 and holds an earlier end.
  held_menu: 'btb-2027',
  // The role audit: the fresh run (2), a guest on it, the kept guest, and the confirm Revert can reach.
  role_audit_run_id: '2',
  role_audit_member_id: '700000000000000901',
  role_audit_kept_id: '700000000000000904',
  role_audit_confirm_id: '2',
  // §7: Runner is on the seed's timed list; Committee is a plain role that is not; Volunteers
  // is the seed's dated event and GDQx 2026 (3) a marathon no event follows yet.
  timed_role_id: '900000000000000013',
  spare_role_id: '900000000000000012',
  dated_menu: 'volunteers',
  free_marathon_id: '3',
  marathon_run_id: '9',
  marathon_pairing_id: '1',
  // A schedule name counted as BaF with no member: Interview Crew, AGDQ 2027's pre-show runner.
  marathon_baf_name_id: '1',
  // Next up: Halo Fest (2) is over with Games Done Hitless suggested and still open; run 4 on
  // AGDQ 2027 is done, so Mark it upcoming reaches it.
  marathon_over_id: '2',
  marathon_done_run_id: '4',
  // The event link: GDQx 2026 (3) has no dates and no event, so Make an event now answers
  // "waiting for the schedule"; AGDQ 2027 (1) carries event 5, so Unlink reaches it.
  marathon_bare_id: '3',
  // marathon-category-track: GDQueer (50) keeps its own clock and is re-timed in the seed, so
  // Back to the sheet's times reaches it.
  marathon_retimed_id: '50',
  tracker_marathon_id: '60',
  // The tracker's two staff moves: GDQueer (50) keeps its own clock and Hamtaro (51) has not started.
  marathon_clock_id: '50',
  marathon_clock_run_id: '51',
  // The archive: SGDQ 2026 (40) was moved by the sweep with Rivet as BaF, so the Archive list,
  // the read-only drawer, its People card and Restore all reach it.
  marathon_archived_id: '40',
  marathon_waiting_id: '1',
  // marathon-inbox-when: Speed Stuff 4 LHS 2026 (5) has no schedule and no inbox message yet,
  // so Post it to the inbox now reaches it.
  marathon_unposted_id: '5',
  // Feeds: 1 is GDQ (add mode, one removed event remembered, so Forget ignored reaches it);
  // 2 is RPG Limit Break (suggest mode) with event 22 waiting. The ESA row (2) is opted out of
  // marathons (event modes §A2), so Add a feed starts on Frost Fatales (3), which has no feed.
  feed_id: '1',
  feed_suggest_id: '2',
  feed_event_ref: '22',
  feedless_spotlight_id: '3',
  // horaro-events-owner: 12 is Fast Pace, the horaro.net events feed, so its Owner and Search
  // words PATCH reaches a feed that takes them (any other kind answers 409 in words).
  feed_horaro_events_id: '12',
  feed_hotfix_id: '40',
  // Event modes: AGDQ 2027 makes both; runs 5 and 7 carry their own events, so Unlink reaches
  // 7 and Make it now reaches run 9 (ours through the pairing, no event of its own yet).
  marathon_linked_run_id: '7',
  // The People card: DECosmic has a Twitch login and no Go-live row, so Spotlight reaches them;
  // Flyingludicolo is spotlit FROM AGDQ 2027 (row 6), so Stop spotlighting reaches that one.
  marathon_person: 'decosmic',
  marathon_spotlit_person: 'flyingludicolo',
  // Opt-out: AGDQ 2027 scans its hosts and Rivet (a BaF host) hosts Kirby Air Riders, so both
  // opt-out moves reach a BaF person on it.
  marathon_host: '700000000000000003',
  // …and run 7 is Kirby Air Riders, the run Rivet hosts, so a run's own answer reaches them.
  marathon_host_run_id: '7',
  // Spotlight: 3 is Frost Fatales, the row with no open session, so the PATCH and the DELETE
  // reach it without ending a stream the other entries expect to still be live.
  spotlight_id: '3',
  // …and 1 is GamesDoneQuick, the only spotlighted channel whose ping role is a role the server
  // still HAS, so it is the one the rename PATCH can reach — 3's is "deleted by hand" on purpose.
  spotlight_role_id: '1',
  // Ping windows: GamesDoneQuick is the `events` row, and its window 1 (AGDQ 2027) is a STAFF
  // one, so the DELETE entry may take it; a marathon window would be refused in words.
  window_spotlight_id: '1',
  window_id: '1',
  // Phase 19: form 1 is the Twitch Team form with three questions and people waiting on it;
  // form 2 is the closed one nobody has applied to, so the DELETE entry has something to remove.
  application_form_id: '1',
  empty_form_id: '2',
  application_id: '1',
  // The no-role pass: form 1 keeps a LIST rather than handing a role over, so its approved
  // rows are the roster and row 2 is the one the remove entry takes off it.
  listed_form_id: '1',
  listed_application_id: '2',
  // Wave 5: run 2 is the recent one whose cards are still in Discord, so the purge entry has
  // something to take down. Run 1 is already cleaned up.
  selftest_run_id: '2',
  // Guides (G1): golive-announce is one of the seventeen Black Bloc ships with, so it is
  // the one /reset takes and the one DELETE refuses; house-rules is written here, which
  // is the other way round.
  guide_slug: 'golive-announce',
  scratch_guide_slug: 'house-rules',
  // Posts (§C4): welcome is the one Black Bloc SHIPS with, so DELETE refuses it and its
  // version 1 wears the `shipped` chip; opening-hours already has a message in the test channel, which is the only
  // channel the guard lets a takedown reach; scratch-post is staff's own and unposted.
  post_slug: 'welcome',
  posted_post_slug: 'opening-hours',
  scratch_post_slug: 'scratch-post',
  // Version 1 everywhere: on welcome it is the backfilled `shipped` row View draws, and on
  // opening-hours it is the older of two, which is the only kind Use this version accepts —
  // restoring the CURRENT version is refused in words, and the seed runs before every entry.
  post_version_n: '1',
  // Meeting minutes: 1 is finished, written up and posted, with a three-line transcript, so
  // every notes move reaches it; 2 is still recording, which /write and /post refuse from.
  meeting_id: '1',
  recording_meeting_id: '2',
  // Bluesky: the one seen row the seed carries, so a per-row Post to test has a post.
  bluesky_uri: 'at://did:plc:4lijy65gdkw6gwwctvm6kxoc/app.bsky.feed.post/3mockown00002',
};

const failures = [];
const fail = (where, said) => failures.push(`${where}: ${said}`);

function fill(text) {
  let found = text;
  for (const [name, value] of Object.entries(IDS)) found = found.split(`{${name}}`).join(value);
  return found;
}

function missing(found, keys) {
  if (found === null || typeof found !== 'object') return keys;
  return keys.filter((key) => !(key in found));
}

function checkRows(where, rows, keys) {
  if (!Array.isArray(rows)) {
    fail(where, `is ${rows === null ? 'null' : typeof rows}, not a list`);
    return;
  }
  if (rows.length === 0) {
    fail(where, 'came back empty, so its row shape was never checked');
    return;
  }
  for (const row of rows) {
    const gone = missing(row, keys);
    if (gone.length) fail(where, `row is missing ${gone.join(', ')}`);
  }
}

function check(where, payload, spec) {
  const keys = spec.keys || [];
  if (spec.shape === 'list') {
    checkRows(where, payload, keys);
  } else if (spec.shape === 'map') {
    const entries = Object.values(payload || {});
    if (entries.length === 0) fail(where, 'came back empty');
    for (const value of entries) {
      const gone = missing(value, keys);
      if (gone.length) fail(where, `entry is missing ${gone.join(', ')}`);
    }
  } else if (spec.shape === 'namespaces') {
    for (const namespace of spec.namespaces) {
      if (!(namespace in (payload || {}))) fail(where, `has no ${namespace} namespace`);
      else checkRows(`${where}[${namespace}]`, payload[namespace], keys);
    }
    for (const namespace of spec.no_namespaces) {
      if (namespace in (payload || {})) {
        fail(where, `still groups ${namespace} on its own; it belongs in automod`);
      }
    }
  } else {
    const gone = missing(payload, keys);
    if (gone.length) fail(where, `is missing ${gone.join(', ')}`);
  }
  for (const [field, rowKeys] of Object.entries(spec.rows || {})) {
    if (spec.shape === 'list') {
      for (const row of Array.isArray(payload) ? payload : []) {
        checkRows(`${where}.${field}`, row[field], rowKeys);
      }
    } else {
      checkRows(`${where}.${field}`, (payload || {})[field], rowKeys);
    }
  }
  for (const [field, nestedKeys] of Object.entries(spec.nested || {})) {
    const found = (payload || {})[field];
    if (found === null || typeof found !== 'object' || Array.isArray(found)) {
      fail(`${where}.${field}`, 'is not an object');
      continue;
    }
    const gone = missing(found, nestedKeys);
    if (gone.length) fail(`${where}.${field}`, `is missing ${gone.join(', ')}`);
  }
}

async function checkPages() {
  for (const page of contract.pages) {
    const response = await fetch(`${BASE}${page}`);
    const html = await response.text();
    if (!response.ok) {
      fail(`GET ${page}`, `answered ${response.status}`);
      continue;
    }
    if (!html.includes('id="dash"')) fail(`GET ${page}`, 'has no #dash for a page module to fill');
    if (!html.includes('id="tabnav"')) fail(`GET ${page}`, 'has no #tabnav for the shared nav');
    if (/(?:href|src)="\/assets\/[^"?#]+"/.test(html)) {
      fail(`GET ${page}`, 'serves an /assets URL with no ?v= build id, so a deploy leaves it cached');
    }
    if (response.headers.get('cache-control') !== 'no-store') {
      fail(`GET ${page}`, `answered cache-control ${response.headers.get('cache-control')}, not no-store`);
    }
  }
  const asset = await fetch(`${BASE}/assets/site.css`);
  if (asset.headers.get('cache-control') !== 'no-cache') {
    fail('GET /assets/site.css', `answered cache-control ${asset.headers.get('cache-control')}, not no-cache`);
  }
}

async function post(path, body) {
  return send('POST', path, body || {});
}

function send(method, path, body) {
  const init = { method, headers: { cookie: 'mock_as=staff' } };
  if (body !== undefined) {
    init.headers['content-type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  return fetch(`${BASE}${path}`, init);
}

async function seed() {
  // The same fixture the pytest side builds: the mock is put back to its seed, then given
  // the one role menu the contract's PUT / post / DELETE entries act on.
  await post('/api/mock/reset');
  // posts_mode ships in SHADOW, where Post it goes to #blackbloc-logs and the guard allows it.
  // Every posts route and kind below is the `on` behaviour — including the GUARDED entry, which
  // only means anything when the post's own channel is the target — so the mode is turned on
  // here. The three modes are walked on their own in checkPostsModes().
  await send('PUT', '/api/settings/posts_mode', { value: 'on' });
  await post('/api/rolemenus', { title: 'Contract' });
  await post('/api/modmail/snippets', { name: 'contract', content: 'hello' });
  await post('/api/modmail/blocks', { user_id: IDS.member_id, reason: 'contract check' });
  // The opt-out the DELETE entry takes away again; the seed's own opt-out is somebody else.
  await post('/api/golive/optouts', { user_id: IDS.member_id });
}

// The routes the REAL API refuses while test mode is on, and the two it does not. A reply
// DMs the member and a warn only writes a case, so black_bloc's own guard never sees them.
const GUARDED = [
  // Request #17: End it now takes roles off everyone, so the real router refuses it in test mode.
  ['POST', '/api/rolemenus/contract/end-now', {}],
  // §7: Give from a list and Fill from the schedule change members' roles, so they ask the guard too.
  ['POST', '/api/rolemenus/contract/list', { role_id: IDS.timed_role_id, user_ids: [IDS.member_id] }],
  ['POST', '/api/rolemenus/{held_menu}/fill', {}],
  ['POST', '/api/tempvoice/setup', {}],
  ['POST', '/api/honeypot/setup', {}],
  ['POST', '/api/honeypot/hits/{hit_id}/ban', {}],
  ['POST', '/api/mod/cases/{case_id}/apply', {}],
  ['POST', '/api/modmail/tickets/{ticket_id}/close', {}],
  // The body is NOT run through fill(), so this one carries the id itself.
  ['POST', '/api/applications/forms/{application_form_id}/panel', { channel_id: IDS.test_channel_id }],
  // §C9: the seed post points at #welcome, which is not the test channel, so Post it under
  // the guard writes post.would_post and sends nothing.
  ['POST', '/api/posts/{post_slug}/publish', {}],
  // The role audit's two moves that change roles; Run again and Keep change none.
  ['POST', '/api/role-audit/remove', { run_id: '2', user_ids: ['700000000000000901'] }],
  ['POST', '/api/role-audit/history/{role_audit_confirm_id}/revert', {}],
];
const UNGUARDED = [
  // A room action is place-gated (tempvoice.py:may_act_in), not blanket-refused: a room
  // spawned from a lobby the guard placed sits in the test channel's own category, so it is
  // one of the ones a staffer may still change while test mode is on.
  ['POST', '/api/tempvoice/rooms/{room_channel_id}/rename', { name: 'guarded check' }],
  ['POST', '/api/modmail/tickets/{ticket_id}/reply', { text: 'hello' }],
  ['POST', '/api/mod/warn', { user_id: '{member_id}', reason: 'contract check' }],
  // Filing a request writes a row and DMs; only the one line in request_notify_channel_id
  // is a channel post, and that is guarded on its own inside the bot.
  ['POST', '/api/requests', { what: 'contract check', why: 'the guard list needs one' }],
  // Phase 18: making a train writes rows and then tries one lineup post; the post is guarded
  // inside the bot (it logs raidtrain.post_skipped_test_mode) rather than refusing the route.
  ['POST', '/api/raidtrains', { title: 'Guard check', start: '2099-09-14 19:30', tz: 'UTC', slot_minutes: 60, slot_count: 2 }],
];

// Retired routes: they answer in words with their status and change nothing; no page calls them.
const RETIRED = [
  ['DELETE', '/api/marathons/{marathon_id}', 410, 'remove_gone', 'Remove is retired'],
  // Request #17: member self-pick is retired; Discord's Channels & Roles owns it.
  ['POST', '/api/rolemenus/contract/post', 410, 'rolemenu_retired', 'Channels & Roles'],
  ['POST', '/api/rolemenus/contract/unpost', 410, 'rolemenu_retired', 'Channels & Roles'],
  ['POST', '/api/rolemenus/contract/assign', 410, 'rolemenu_retired', 'Give from a list'],
  ['POST', '/api/rolemenus/seed', 410, 'rolemenu_retired', 'Channels & Roles'],
  ['GET', '/api/rolemenus/requests', 410, 'rolemenu_retired', 'Channels & Roles'],
  ['POST', '/api/rolemenus/requests/1/approve', 410, 'rolemenu_retired', 'Channels & Roles'],
  ['POST', '/api/rolemenus/requests/1/deny', 410, 'rolemenu_retired', 'Channels & Roles'],
];

async function checkRetired() {
  await setGuard(false);
  for (const [method, path, status, error, words] of RETIRED) {
    await seed();
    const response = await send(method, fill(path), undefined);
    const body = await response.json().catch(() => ({}));
    if (response.status !== status || body.error !== error || !String(body.message || '').includes(words)) {
      fail(`${method} ${fill(path)}`, `answered ${response.status} ${JSON.stringify(body).slice(0, 200)}, not ${status} ${error} in words`);
    }
  }
}

async function setGuard(on) {
  await post('/api/mock/guard', { on });
}

async function checkGuard() {
  await setGuard(true);
  for (const [method, path, body] of GUARDED) {
    await seed();
    const response = await send(method, fill(path), body);
    if (response.status !== 409) {
      fail(`${method} ${fill(path)}`, `answered ${response.status}, not the guard's 409`);
    }
  }
  for (const [method, path, body] of UNGUARDED) {
    await seed();
    const response = await send(method, fill(path), body);
    if (response.status === 409) {
      fail(`${method} ${fill(path)}`, 'refused with 409; the real API allows this in test mode');
    }
  }
}

async function settingValues(keys) {
  const response = await fetch(`${BASE}/api/settings`, { headers: { cookie: 'mock_as=staff' } });
  const grouped = await response.json();
  const rows = Object.values(grouped).flat();
  return new Map(keys.map((key) => [key, (rows.find((row) => row.key === key) || {}).value ?? null]));
}

async function checkRoutes() {
  // The guard is off for this pass: every route has to answer so its shape can be read.
  await setGuard(false);
  for (const spec of contract.routes) {
    await seed();
    const path = fill(spec.path);
    const where = `${spec.method} ${path}`;
    const init = { method: spec.method, headers: { cookie: 'mock_as=staff' } };
    if (spec.body !== undefined) {
      init.headers['content-type'] = 'application/json';
      init.body = fill(JSON.stringify(spec.body));
    }
    const wanted = Object.entries(JSON.parse(fill(JSON.stringify(spec.settings || {}))));
    const before = wanted.length ? await settingValues(wanted.map(([key]) => key)) : new Map();
    for (const [key, value] of wanted) {
      const set = await send('PUT', `/api/settings/${key}`, { value });
      if (!set.ok) fail(where, `could not set ${key} first: ${set.status}`);
    }
    let response;
    try {
      response = await fetch(`${BASE}${path}`, init);
    } catch (e) {
      fail(where, `the mock did not answer: ${e.message}`);
      continue;
    } finally {
      for (const [key, value] of before) {
        const back = await send('PUT', `/api/settings/${key}`, { value });
        if (!back.ok) fail(where, `could not put ${key} back: ${back.status}`);
      }
    }
    const text = await response.text();
    if (response.status !== 200) {
      fail(where, `answered ${response.status}: ${text.slice(0, 200)}`);
      continue;
    }
    let payload;
    try {
      payload = JSON.parse(text);
    } catch (e) {
      fail(where, 'did not answer JSON');
      continue;
    }
    check(where, payload, spec);
    if (spec.then) {
      const back = await send(spec.then.method, fill(spec.then.path), {});
      if (!back.ok) fail(where, `putting the seed back answered ${back.status}`);
    }
  }
}

async function checkActionKinds() {
  await seed();
  await post('/api/tempvoice/setup');
  await post('/api/honeypot/setup');
  // The five web.sticky.* kinds: set on a channel with none, then one row walked through.
  await send('PUT', '/api/sticky/800000000000000001', { text: 'contract check' });
  await send('PUT', `/api/sticky/${IDS.sticky_channel_id}`, { text: 'contract check, edited' });
  await post(`/api/sticky/${IDS.sticky_channel_id}/pause`, {});
  await post(`/api/sticky/${IDS.sticky_channel_id}/resume`, {});
  await send('DELETE', `/api/sticky/${IDS.sticky_channel_id}`, undefined);
  // The six web.pbfeed.* kinds, each on a member its move is legal for.
  await send('PUT', `/api/pbs/${IDS.pb_free_member_id}`, { runner: 'zfg' });
  await post(`/api/pbs/${IDS.pb_matched_member_id}/look`, {});
  await send('DELETE', `/api/pbs/${IDS.pb_matched_member_id}`, undefined);
  await post(`/api/pbs/${IDS.pb_matched_member_id}/block`, {});
  await post(`/api/pbs/${IDS.pb_blocked_member_id}/unblock`, {});
  await post(`/api/pbs/${IDS.pb_opted_out_member_id}/optin`, {});
  await post(`/api/pbs/posts/${IDS.pb_post_id}/again`, {});
  await post('/api/modmail/snippets', { name: 'contract', content: 'hello' });
  await post(`/api/rolemenus/requests/${IDS.request_id}/deny`, { reason: 'contract check' });
  await send('DELETE', `/api/roles/grants/${IDS.grant_id}`, undefined);
  // The six web.tempvoice.* room kinds, each left by the write that spells it: lock and unlock
  // are two kinds off one route, and so are hide and show.
  await post(`/api/tempvoice/rooms/${IDS.room_channel_id}/rename`, { name: 'contract room' });
  await post(`/api/tempvoice/rooms/${IDS.room_channel_id}/limit`, { limit: 4 });
  await post(`/api/tempvoice/rooms/${IDS.room_channel_id}/lock`, { locked: true });
  await post(`/api/tempvoice/rooms/${IDS.room_channel_id}/lock`, { locked: false });
  await post(`/api/tempvoice/rooms/${IDS.room_channel_id}/hide`, { hidden: true });
  await post(`/api/tempvoice/rooms/${IDS.room_channel_id}/hide`, { hidden: false });
  await post('/api/rolemenus/contract/unpost', {});
  await post('/api/rolemenus/seed', {});
  await post('/api/rolemenus/contract/list', { role_id: IDS.timed_role_id, user_ids: [IDS.member_id] });
  await post('/api/rolemenus/contract/list', { role_id: IDS.timed_role_id, user_ids: [IDS.member_id], remove: true });
  await post('/api/rolemenus/timed-roles', { role_id: IDS.spare_role_id });
  await send('DELETE', `/api/rolemenus/timed-roles/${IDS.spare_role_id}`, undefined);
  await send('PUT', `/api/events/${IDS.event_id}`, { title: 'Contract night', start: '2099-09-14 19:30', duration: '2h' });
  // §H: the forum has to exist before a room can move into it, so both kinds land here.
  await post('/api/events/forum', {});
  await post(`/api/events/${IDS.event_id}/forum`, {});
  // F3's two web.youtube.* kinds. The member already holds that channel in the seed, so the
  // POST re-links rather than tripping the 409 a second owner would get.
  await post('/api/youtube/links', { member_id: IDS.member_id, channel: 'UCsXVk37bltHxD1rDPwtNM8Q' });
  await send('DELETE', `/api/youtube/links/${IDS.member_id}`, undefined);
  // The seven web.pings.* kinds, each left by the write that spells it. `ping_member_id` is
  // seeded HIDDEN, so restoring first and hiding after leaves the list as it found it.
  await post('/api/pings/setup', {});
  await post('/api/pings/streamers', { member_id: IDS.ping_member_id });
  await send('PATCH', `/api/pings/streamers/${IDS.ping_member_id}`, { name: 'Contract crew' });
  await send('DELETE', `/api/pings/streamers/${IDS.ping_member_id}`, undefined);
  await post('/api/pings/raidtrain-role', {});
  await post(`/api/pings/list/${IDS.ping_member_id}`, { listed: true });
  await post(`/api/pings/list/${IDS.ping_member_id}`, { listed: false });
  // The six web.chat.* kinds, each left by the write that spells it rather than merely listed.
  await post('/api/chat/intents', { name: 'contract_check', triggers: ['contract check'], lines: ['Hello {name}.'] });
  await send('PUT', `/api/chat/intents/${IDS.chat_intent_id}`, { enabled: true });
  await post(`/api/chat/intents/${IDS.chat_intent_id}/lines`, { text: 'Another contract line.' });
  await send('PUT', `/api/chat/lines/${IDS.chat_line_id}`, { text: 'An edited contract line.' });
  await send('DELETE', `/api/chat/lines/${IDS.chat_line_id}`, undefined);
  await send('DELETE', `/api/chat/intents/${IDS.chat_intent_id}`, undefined);
  // The six web.chat.* kinds 14b adds, each left by the write that spells it. The trope pair is
  // two kinds off one route, the way tempvoice's lock/unlock is.
  await post('/api/chat/knowledge', { title: 'Contract note', body: 'Written on the contract run.' });
  await send('PUT', `/api/chat/knowledge/${IDS.chat_section_id}`, { body: 'Edited on the contract run.' });
  await send('DELETE', `/api/chat/knowledge/${IDS.chat_section_id}`, undefined);
  await send('PUT', '/api/chat/personality', { mode: 'pool' });
  await send('PUT', '/api/chat/personality/tsundere', { enabled: false });
  await send('PUT', '/api/chat/personality/tsundere', { enabled: true });
  // Phase 17: the one web.chat.memory_* kind the website can leave.
  await send('DELETE', `/api/chat/memory/${IDS.member_id}`, undefined);
  // The ten web.request.* kinds. Hold then resume walks the state machine both ways off one
  // row, and ready → check → sendback → ready → accept walks the review pass off another.
  // Withdraw is the member's own, so it is the one call here that goes in as somebody who is
  // not staff.
  await post('/api/requests', { what: 'contract check', why: 'so web.request.filed is left' });
  await post(`/api/requests/${IDS.feature_request_id}/comments`, { text: 'contract check' });
  await post(`/api/requests/${IDS.feature_request_id}/status`, { priority: 2 });
  await post(`/api/requests/${IDS.feature_request_id}/hold`, { reason: 'contract check' });
  await post(`/api/requests/${IDS.feature_request_id}/resume`, {});
  await post(`/api/requests/${IDS.progress_request_id}/ready`, { built: 'contract check', how_to_test: 'press it' });
  await post(`/api/requests/${IDS.review_request_id}/check`, {});
  await post(`/api/requests/${IDS.review_request_id}/sendback`, { reason: 'contract check' });
  await post(`/api/requests/${IDS.review_request_id}/ready`, { built: 'contract check' });
  await post(`/api/requests/${IDS.review_request_id}/accept`, {});
  await post('/api/requests/26/decline', { reason: 'contract check' });
  await fetch(`${BASE}/api/requests/${IDS.member_request_id}/withdraw`, {
    method: 'POST',
    headers: { cookie: 'mock_as=member', 'content-type': 'application/json' },
    body: '{}',
  });
  // The ten web.raidtrain.* kinds, each left by the write that spells it. Lock and unlock are
  // two kinds off one route, the way tempvoice's lock/unlock is; event_made and event_cancelled
  // are the pair the cancel below cascades through, so the order here matters.
  await post('/api/raidtrains', { title: 'Contract train', start: '2099-09-14 19:30', tz: 'UTC', slot_minutes: 60, slot_count: 2 });
  await post(`/api/raidtrains/${IDS.raid_train_id}/event`, {});
  await post(`/api/raidtrains/${IDS.raid_train_id}/slots/3`, { member_id: IDS.member_id });
  await post(`/api/raidtrains/${IDS.raid_train_id}/slots/3`, { member_id: null });
  await post(`/api/raidtrains/${IDS.raid_train_id}/swap`, { a: 1, b: 2 });
  await post(`/api/raidtrains/${IDS.raid_train_id}/size`, { slot_count: 3 });
  await post(`/api/raidtrains/${IDS.raid_train_id}/status`, { status: 'locked' });
  await post(`/api/raidtrains/${IDS.raid_train_id}/status`, { status: 'open' });
  await post(`/api/raidtrains/${IDS.raid_train_id}/status`, { status: 'cancelled', reason: 'contract check' });
  // The seven web.application.* kinds, each left by the write that spells it.
  await post('/api/applications/forms', { name: 'contract-form-kinds', title: 'Contract form', role_id: IDS.plain_role_id });
  await send('PATCH', `/api/applications/forms/${IDS.application_form_id}`, { title: 'Twitch Team' });
  await send('PUT', `/api/applications/forms/${IDS.application_form_id}/questions`, { questions: [{ label: 'Twitch handle' }] });
  await post(`/api/applications/forms/${IDS.application_form_id}/panel`, { channel_id: IDS.test_channel_id });
  await send('DELETE', `/api/applications/forms/${IDS.empty_form_id}`, undefined);
  await post(`/api/applications/${IDS.application_id}/decide`, { status: 'denied', reason: 'contract check' });
  await post('/api/applications/4/decide', { status: 'approved' });
  await post(`/api/applications/${IDS.listed_application_id}/remove`, { reason: 'contract check' });
  // The web.post.* kinds. Publishing twice off one row is the whole point of the feature — the
  // second press is an edit, not a second copy — so both spellings are left. A Post to test copy
  // goes first, so the first real press takes it down (posts-one-switch-design.md).
  await post('/api/posts', { title: 'Contract post' });
  await send('PUT', `/api/posts/${IDS.post_slug}`, { title: 'Welcome and rules', body: 'A contract line.', channel_id: IDS.test_channel_id });
  await send('PUT', '/api/settings/posts_mode', { value: 'on' });
  await post(`/api/posts/${IDS.post_slug}/rehearse`, {});
  await post(`/api/posts/${IDS.post_slug}/publish`, {});
  await post(`/api/posts/${IDS.post_slug}/publish`, {});
  // Post to test beside the real copy: the first press sends, the second edits in place.
  await post(`/api/posts/${IDS.post_slug}/rehearse`, {});
  await post(`/api/posts/${IDS.post_slug}/rehearse`, {});
  await post(`/api/posts/${IDS.post_slug}/takedown`, {});
  await post(`/api/posts/${IDS.posted_post_slug}/versions/${IDS.post_version_n}/restore`, {});
  await send('DELETE', `/api/posts/${IDS.scratch_post_slug}`, undefined);
  await post('/api/posts/import-doc', {
    url: 'https://docs.google.com/document/d/1MockPublicDocAbcdefghijklmnopqrstuvwxyz0123/edit',
    slug: IDS.post_slug,
  });
  // The four web.minutes.* kinds a staff move can leave. The meeting is deleted last, so the
  // other three act on a row that is still there.
  await post('/api/birthdays/post-today', { again: false });
  await post(`/api/minutes/${IDS.meeting_id}/write`, {});
  await send('PUT', `/api/minutes/${IDS.meeting_id}`, { notes: 'Staff wrote this line.' });
  await post(`/api/minutes/${IDS.meeting_id}/post`, {});
  await send('DELETE', `/api/minutes/${IDS.meeting_id}`, undefined);
  await post('/api/runs', { game: 'Contract run', event: 'BtB 2025' });
  // The three web.bluesky.* kinds: Read now, Post to test and Post the latest… to the channel.
  await post('/api/bluesky/read', {});
  await post('/api/bluesky/rehearse', {});
  await send('PUT', '/api/settings/bluesky_channel_id', { value: IDS.sticky_channel_id });
  await post('/api/bluesky/post-latest', { count: 1, where: 'channel' });
  const response = await fetch(`${BASE}/api/actions?limit=200`, { headers: { cookie: 'mock_as=staff' } });
  const payload = await response.json();
  const known = new Set(contract.action_kinds);
  const web = (payload.actions || []).map((row) => row.kind).filter((kind) => String(kind).startsWith('web'));
  if (web.length === 0) fail('GET /api/actions', 'the mock logged no web.* line at all');
  for (const kind of new Set(web)) {
    if (!known.has(kind)) fail('GET /api/actions', `unlisted action kind ${kind}`);
  }
}

// The settings registry has ONE home, black_bloc/settings_store.py, and contract.json's
// `settings` block is the table both halves read: tests/api/test_contract.py checks it against
// the registry, this checks the mock against it. It exists because the mock had invented a
// max of 1440 for sixteen *_panel_minutes keys the registry does not bound, was missing sixteen
// keys altogether, and kept a shorter second copy of CORE_KEYS.
async function checkSettings() {
  await setGuard(false);
  await seed();
  const wanted = contract.settings;
  const response = await send('GET', '/api/settings', undefined);
  if (response.status !== 200) {
    fail('GET /api/settings', `answered ${response.status}`);
    return;
  }
  const body = await response.json();
  const rows = new Map();
  for (const [namespace, list] of Object.entries(body)) {
    for (const row of list) rows.set(row.key, { ...row, namespace });
  }
  const core = [...rows.values()].filter((row) => row.namespace === 'core').map((row) => row.key);
  const wantedCore = [...wanted.core_keys, 'core_log_level'].sort();
  if (core.sort().join(',') !== wantedCore.join(',')) {
    fail('GET /api/settings[core]', `holds ${core.join(', ')}, not ${wantedCore.join(', ')}`);
  }
  for (const [key, bound] of Object.entries(wanted.max)) {
    const row = rows.get(key);
    if (!row) fail('GET /api/settings', `has no ${key} row at all`);
    else if (row.max !== bound) fail(`GET /api/settings[${key}]`, `max is ${row.max}, not ${bound}`);
  }
  for (const [key, bound] of Object.entries(wanted.min)) {
    const row = rows.get(key);
    if (!row) fail('GET /api/settings', `has no ${key} row at all`);
    else if (row.min !== bound) fail(`GET /api/settings[${key}]`, `min is ${row.min}, not ${bound}`);
  }
  for (const [key, row] of rows) {
    if ('max' in row && !(key in wanted.max)) {
      fail(`GET /api/settings[${key}]`, `claims max ${row.max}; the registry bounds no such thing`);
    }
    if ('min' in row && !(key in wanted.min)) {
      fail(`GET /api/settings[${key}]`, `claims min ${row.min}; the registry bounds no such thing`);
    }
  }
  // The WORDS, the same way. The owner read the Go-live page on 2026-09-21 and could not tell
  // what the settings did; the plain sentences went into KEY_HELP, and the mock's own copy had
  // already drifted on ten of these keys, so one text is pinned here rather than two.
  for (const [key, said] of Object.entries(wanted.help)) {
    const row = rows.get(key);
    if (!row) fail('GET /api/settings', `has no ${key} row at all`);
    else if (row.help !== said) {
      fail(`GET /api/settings[${key}]`, `help is ${JSON.stringify(row.help)}, not the registry's ${JSON.stringify(said)}`);
    }
  }
}

// The roster foldout's walk, without a DOM: the list a no-role form keeps, one member taken
// off it with a reason, and the row that leaves showing as `removed` in the Decided table.
async function checkRoster() {
  await setGuard(false);
  await seed();
  const roster = async () => (await (await send('GET', `/api/applications/roster?form=${IDS.listed_form_id}`, undefined)).json());
  const before = await roster();
  if (before.length !== 3) fail('GET /api/applications/roster', `listed ${before.length} row(s), not 3`);
  if (!before.some((row) => row.twitch_login)) fail('GET /api/applications/roster', 'no row carries a twitch_login');
  if (!before.some((row) => row.in_server === false)) fail('GET /api/applications/roster', 'no row is flagged as having left');

  const off = await post(`/api/applications/${IDS.listed_application_id}/remove`, { reason: 'stopped streaming' });
  if (off.status !== 200) fail('POST remove', `answered ${off.status}`);
  const blank = await post(`/api/applications/${IDS.listed_application_id}/remove`, { reason: '  ' });
  if (blank.status !== 400) fail('POST remove (no reason)', `answered ${blank.status}, not 400`);

  const after = await roster();
  if (after.length !== 2) fail('GET /api/applications/roster', `listed ${after.length} row(s) after a removal, not 2`);
  const decided = await (await send('GET', '/api/applications?status=removed', undefined)).json();
  if (!decided.some((row) => String(row.id) === IDS.listed_application_id)) {
    fail('GET /api/applications?status=removed', 'the removed row is not in the Decided list');
  }
}

// §H Move to the forum. NOT a contract row: `checkRoutes` reseeds before every entry, and a
// fresh seed has no forum — giving one to the seed would make the entry that MAKES the forum
// refuse as already-there. So the pass makes the forum first and then walks the move and its
// two refusals.
async function checkEventsMove() {
  await setGuard(false);
  await seed();
  const where = `/api/events/${IDS.event_id}/forum`;
  const blank = await post(where, {});
  if (blank.status !== 409) fail('POST move [no forum]', `answered ${blank.status}, not 409`);
  await post('/api/events/forum', {});
  const moved = await post(where, {});
  if (moved.status !== 200) {
    fail('POST move', `answered ${moved.status}: ${(await moved.text()).slice(0, 200)}`);
  } else {
    const found = (await moved.json()).event;
    const gone = missing(found, ['id', 'status', 'review_channel_id', 'review_kind']);
    if (gone.length) fail('POST move', `event is missing ${gone.join(', ')}`);
    if (found.review_kind !== 'post') fail('POST move', `review_kind is ${found.review_kind}`);
    if (found.status !== 'pending') fail('POST move', `settled the event to ${found.status}`);
    if (found.review_channel_id === '800000000000000005') {
      fail('POST move', 'still points at the old room');
    }
  }
  const again = await post(where, {});
  if (again.status !== 409) fail('POST move [twice]', `answered ${again.status}, not 409`);
  const settled = await post('/api/events/1/forum', {});
  if (settled.status !== 409) {
    fail('POST move [settled]', `answered ${settled.status}, not 409`);
  }
}

// The one switch (posts-one-switch-design.md): off refuses, on posts where the post points, and
// Post to test is the rehearsal. The seed's `welcome` post names #welcome, which is NOT the
// channel the guard allows, so a real press is refused and the test copy has to survive it.
async function checkPostsModes() {
  await setGuard(true);
  await seed();
  const where = `/api/posts/${IDS.post_slug}/publish`;
  const mode = (value) => send('PUT', '/api/settings/posts_mode', { value });
  const read = async () => (await (await send('GET', `/api/posts/${IDS.post_slug}`, undefined)).json());

  await mode('off');
  const off = await post(where, {});
  if (off.status !== 409) fail('POST publish [off]', `answered ${off.status}, not 409`);
  else if ((await off.json()).error !== 'posts_off') fail('POST publish [off]', 'did not name posts_off');

  const shadowMode = await mode('shadow');
  if (shadowMode.status !== 400) fail('PUT posts_mode [shadow]', `answered ${shadowMode.status}, not 400 — shadow is retired`);

  await mode('on');
  const testing = `/api/posts/${IDS.post_slug}/rehearse`;
  const first = await post(testing, {});
  let rehearsal = null;
  if (first.status !== 200) {
    fail('POST rehearse [on]', `answered ${first.status}, not 200 — the test channel is one the guard allows`);
  } else {
    const found = (await first.json()).post;
    rehearsal = found.shadow_message_id;
    if (found.message_id !== null) fail('POST rehearse [on]', 'put a message in the post\u2019s own channel');
    if (!rehearsal) fail('POST rehearse [on]', 'left no shadow_message_id');
  }
  const again = await post(testing, {});
  if (again.status !== 200) fail('POST rehearse [twice]', `answered ${again.status}, not 200`);
  else if ((await again.json()).post.shadow_message_id !== rehearsal) {
    fail('POST rehearse [twice]', 'the second press left a second copy instead of editing the first');
  }

  // `on` with the guard up and #welcome as the target is the refusal the GUARDED pass asserts.
  // The test copy has to survive it: nothing replaced it.
  const refused = await post(where, {});
  if (refused.status !== 409) fail('POST publish [on, guarded]', `answered ${refused.status}, not 409`);
  if ((await read()).post.shadow_message_id !== rehearsal) {
    fail('POST publish [on, guarded]', 'a refused real post dropped the shadow copy');
  }

  // Aim it at the one channel the guard allows and the go-live works: a real message, and the
  // rehearsal taken down with it.
  await send('PUT', `/api/posts/${IDS.post_slug}`, { channel_id: IDS.test_channel_id });
  const live = await post(where, {});
  if (live.status !== 200) fail('POST publish [on]', `answered ${live.status}, not 200`);
  else {
    const found = (await live.json()).post;
    if (!found.message_id) fail('POST publish [on]', 'left no message_id');
    if (found.shadow_message_id !== null) fail('POST publish [on]', 'kept the shadow copy after the first real post');
    if (found.posted_where !== 'channel') fail('POST publish [on]', `posted_where is ${found.posted_where}`);
    if (!found.status.includes('posted')) fail('POST publish [on]', `pills read ${found.status.join(', ')}`);
  }
}

// The Bluesky mirror (bluesky-mirror-design.md): test mode reads into the test channel, Post the
// latest… needs the channel only for a real press and never posts one twice, and every refusal
// is words with its status.
async function checkBluesky() {
  await setGuard(false);
  await seed();
  const mode = (value) => send('PUT', '/api/settings/bluesky_mode', { value });
  const status = async () => (await (await send('GET', '/api/bluesky', undefined)).json());
  const said = async (response) => String((await response.json()).message || '');

  const read = await post('/api/bluesky/read', {});
  if (read.status !== 200) fail('POST /api/bluesky/read [test]', `answered ${read.status}`);
  const rows = (await status()).recent;
  if (!rows.some((row) => row.status === 'would_post')) fail('POST /api/bluesky/read [test]', 'left no would_post row');
  if (rows.some((row) => row.status === 'posted')) fail('POST /api/bluesky/read [test]', 'posted for real in test mode');

  const nowhere = await post('/api/bluesky/post-latest', { count: 2, where: 'channel' });
  if (nowhere.status !== 409) fail('POST post-latest [no channel]', `answered ${nowhere.status}, not 409`);
  else if (!(await said(nowhere)).includes('bluesky_channel_id is blank')) fail('POST post-latest [no channel]', 'did not say why in words');

  await send('PUT', '/api/settings/bluesky_channel_id', { value: IDS.sticky_channel_id });
  const first = await post('/api/bluesky/post-latest', { count: 2, where: 'channel' });
  if (first.status !== 200) fail('POST post-latest [channel]', `answered ${first.status}`);
  else {
    const body = await first.json();
    if (body.value.posted !== 2) fail('POST post-latest [channel]', `posted ${body.value.posted}, not 2`);
  }
  const again = await post('/api/bluesky/post-latest', { count: 2, where: 'channel' });
  if (again.status !== 200 || (await again.json()).value.skipped !== 2) {
    fail('POST post-latest [twice]', 'a second press posted what was already up');
  }
  const test = await post('/api/bluesky/rehearse', {});
  if (test.status !== 200 || (await test.json()).value.where !== 'test') fail('POST /api/bluesky/rehearse', 'was not one copy to the test channel');
  const row = (await status()).recent[0];
  const one = await post('/api/bluesky/rehearse', { uri: row.uri });
  if (one.status !== 200) fail('POST /api/bluesky/rehearse [uri]', `answered ${one.status}`);
  else if ((await one.json()).value.uri !== row.uri) fail('POST /api/bluesky/rehearse [uri]', 'sent another post than the row pressed');
  const unseen = await post('/api/bluesky/rehearse', { uri: 'at://nobody/app.bsky.feed.post/x' });
  if (unseen.status !== 404) fail('POST /api/bluesky/rehearse [unseen]', `answered ${unseen.status}, not 404`);
  else if (!(await said(unseen)).includes('has not seen that post')) fail('POST /api/bluesky/rehearse [unseen]', 'did not say why in words');

  const tooMany = await post('/api/bluesky/post-latest', { count: 11, where: 'test' });
  if (tooMany.status !== 400) fail('POST post-latest [11]', `answered ${tooMany.status}, not 400`);
  await mode('off');
  const off = await post('/api/bluesky/read', {});
  if (off.status !== 409) fail('POST /api/bluesky/read [off]', `answered ${off.status}, not 409`);
  if ((await status()).next_read_at !== null) fail('GET /api/bluesky [off]', 'still names a next read');
}

function refusedConnection(error) {
  const code = error?.cause?.code || error?.code;
  return ['ECONNREFUSED', 'ECONNRESET', 'EHOSTUNREACH', 'ETIMEDOUT'].includes(code);
}

function die(error) {
  if (refusedConnection(error)) {
    process.stderr.write(`check: no mock is answering at ${BASE} - start node site/mock/server.mjs (or set MOCK_PORT) and run again\n`);
  }
  process.stderr.write(`${error.stack}\n`);
  if (error.cause?.stack) process.stderr.write(`cause: ${error.cause.stack}\n`);
  process.exit(1);
}

process.on('uncaughtException', die);
await fetch(`${BASE}/api/mock/whoami`).catch(die);

process.stdout.write(`check: ${BASE} against ${HERE}contract.json\n`);
await checkPages();
await checkGuard();
await checkRetired();
await checkPostsModes();
await checkBluesky();
await checkEventsMove();
await checkRoutes();
await checkSettings();
await checkRoster();
await checkActionKinds();
await setGuard(true);

if (failures.length) {
  process.stdout.write(`check: ${failures.length} problem(s)\n`);
  for (const said of failures) process.stdout.write(`  - ${said}\n`);
  process.exit(1);
}
process.stdout.write(
  `check: ok - ${contract.pages.length} pages, ${contract.routes.length} routes, `
    + `${contract.settings.core_keys.length} core settings, all keys present\n`,
);
