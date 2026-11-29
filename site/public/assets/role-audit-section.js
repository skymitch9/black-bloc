import { api, listOf, send } from './api.js';
import {
  ask,
  askReason,
  avatar,
  badge,
  button,
  card,
  el,
  keepSaying,
  notice,
  roleChip,
  run,
  sayAgain,
  sayNothing,
  shortWhen,
} from './ui.js';

export const AUDIT_ANCHOR = 'audit';
const SAID = 'members.role-audit';
const TITLE = 'Role audit';
const KEPT_TITLE = 'Kept';
const HISTORY_TITLE = 'Removed by the audit';
const COLUMNS = ['', 'Member', 'Comes off', "Can't come off"];
const KEPT_COLUMNS = ['Member', 'Why', 'By', ''];
const HISTORY_COLUMNS = ['When', 'By', 'Removed', ''];
const NO_RUN = 'The audit has not run yet.';
const NOBODY = 'Nobody without a member role wears a role Black Bloc could remove.';
const NOBODY_KEPT = 'Nobody is kept.';
const NO_HISTORY = 'Nothing has been removed by the audit.';
const STALE = 'Older than the audit acts on — run it again';
const RETURN_WORDS = { returned: 'back', left: 'left the server', role_gone: 'role deleted', passed: 'time ran out', ended: 'event ended', refused: 'Discord refused' };

let reload = async () => {};

function plural(count, one, many) {
  return `${count} ${count === 1 ? one : many}`;
}

function memberCell(row) {
  const who = String(row.name || row.user_id);
  return el('span', { class: 'cell-member' }, [
    avatar(who, row.avatar),
    el('span', { class: 'cell-member-text' }, [
      el('span', { class: 'cell-member-name', text: who }),
      el('span', { class: 'cell-member-tag', text: row.here ? String(row.user_id) : 'left the server' }),
    ]),
  ]);
}

function stamp(iso, by) {
  const at = iso ? shortWhen(iso) : null;
  return el('span', {
    class: 'cell-quiet',
    title: at ? at.title : '',
    text: [by || '', at ? at.text : ''].filter(Boolean).join(' · ') || '—',
  });
}

function chips(rows, note) {
  if (!rows.length) return el('span', { class: 'cell-quiet', text: '—' });
  return el('span', { class: 'cell-roles' }, rows.map((one) => roleChip(one.role_name, {
    color: one.color,
    note: note ? note(one) : null,
    title: note ? `${one.role_name} — ${note(one)}` : one.role_name,
  })));
}

function cantList(rows) {
  if (!rows.length) return el('span', { class: 'cell-quiet', text: '—' });
  return el('div', {}, rows.map((one) => el('div', { class: 'cell-roles' }, [
    roleChip(one.role_name, { color: one.color }),
    el('span', { class: 'cell-quiet', text: one.why_said }),
  ])));
}

function tableOf(columns, rows) {
  const head = el('tr', {}, columns.map((label) => el('th', { text: label })));
  return el('div', { class: 'table-scroll' }, [el('table', { class: 'log-table' }, [el('thead', {}, [head]), el('tbody', {}, rows)])]);
}

/** Like the Discord panel, a move is followed by a fresh run, so the list shows what is left. */
async function thenRun(work) {
  const found = await work();
  await send('/api/role-audit/run', 'POST').catch(() => null);
  return found;
}

async function after(say, work, okText) {
  const done = await run(say, work, okText);
  if (!done.ok) return done;
  keepSaying(SAID, say);
  await reload();
  return done;
}

function listCard(current, say) {
  const people = listOf(current, 'people');
  const ran = current.run;
  const ticked = new Set();
  const live = current.mode === 'on' && !current.refusal;
  const removable = live && ran && !ran.stale && people.length > 0;
  const boxes = people.map((row) => el('input', {
    type: 'checkbox',
    'aria-label': `Tick ${row.name}`,
    on: { change: (event) => { if (event.target.checked) ticked.add(row.user_id); else ticked.delete(row.user_id); sync(); } },
  }));
  const all = el('input', {
    type: 'checkbox',
    'aria-label': 'Tick everyone',
    on: { change: (event) => { boxes.forEach((box, at) => { box.checked = event.target.checked; if (box.checked) ticked.add(people[at].user_id); else ticked.delete(people[at].user_id); }); sync(); } },
  });
  const removeButton = removable ? button('Remove all checked', () => removeTicked(), { tone: 'danger', disabled: true }) : null;
  const keepButton = people.length ? button('Keep', () => keepTicked(), { tone: 'quiet', disabled: true }) : null;
  const again = live ? button('Run again', () => after(say, () => send('/api/role-audit/run', 'POST'), 'Ran the audit again.'), { tone: removable ? 'quiet' : null }) : null;

  function sync() {
    const count = ticked.size;
    if (removeButton) removeButton.disabled = count === 0;
    if (keepButton) keepButton.disabled = count === 0;
    all.checked = count > 0 && count === people.length;
    all.indeterminate = count > 0 && count < people.length;
  }

  function picked() {
    return people.filter((row) => ticked.has(row.user_id));
  }

  async function removeTicked() {
    const chosen = picked();
    const roles = chosen.reduce((sum, row) => sum + row.remove.length, 0);
    const yes = await ask({
      title: 'Remove all checked?',
      body: [`Remove ${plural(roles, 'role', 'roles')} from ${plural(chosen.length, 'person', 'people')}?`, chosen.map((row) => row.name).join(', ')],
      confirmLabel: 'Remove them',
    });
    if (!yes) return;
    let stale = false;
    const done = await after(say, async () => {
      try {
        return await thenRun(() => send('/api/role-audit/remove', 'POST', { run_id: ran.id, user_ids: chosen.map((row) => row.user_id) }));
      } catch (error) {
        stale = error.code === 'stale_run';
        if (stale) await send('/api/role-audit/run', 'POST').catch(() => null);
        throw error;
      }
    }, (found) => found?.message);
    if (done.ok || !stale) return;
    keepSaying(SAID, say);
    await reload();
  }

  async function keepTicked() {
    const chosen = picked();
    const found = await askReason({
      title: `Keep ${plural(chosen.length, 'person', 'people')}?`,
      label: 'Why (optional)',
      confirmLabel: 'Keep',
      sendIt: (reason) => thenRun(() => send('/api/role-audit/keep', 'POST', { user_ids: chosen.map((row) => row.user_id), reason })),
    });
    if (!found) return;
    say.say(found.message || '', 'ok');
    keepSaying(SAID, say);
    await reload();
  }

  const head = ran
    ? [
      stamp(ran.ran_at, ran.ran_by_name),
      el('span', { class: 'cell-quiet', text: `${plural(ran.people, 'person', 'people')} · ${plural(ran.roles, 'role', 'roles')} to remove` }),
      ran.stale ? badge(STALE, 'warn') : null,
    ]
    : [];
  const refusal = current.refusal ? notice(current.refusal.message, 'warn') : null;
  const rows = people.map((row, at) => el('tr', { title: `Discord id ${row.user_id}` }, [
    el('td', { 'data-label': 'Tick' }, [boxes[at]]),
    el('td', { 'data-label': COLUMNS[1] }, [memberCell(row)]),
    el('td', { class: 'wrap', 'data-label': COLUMNS[2] }, [chips(row.remove)]),
    el('td', { class: 'wrap', 'data-label': COLUMNS[3] }, [cantList(row.cant)]),
  ]));
  const columns = [el('span', {}, [all]), ...COLUMNS.slice(1)];
  const headRow = el('tr', {}, columns.map((label) => el('th', {}, [label instanceof Node ? label : el('span', { text: label })])));
  let body;
  if (!ran) body = sayNothing(NO_RUN);
  else if (!people.length) body = sayNothing(NOBODY);
  else body = el('div', { class: 'table-scroll' }, [el('table', { class: 'log-table' }, [el('thead', {}, [headRow]), el('tbody', {}, rows)])]);
  return el('div', { class: 'card', id: AUDIT_ANCHOR }, [
    el('div', { class: 'card-head' }, [
      el('h3', { text: TITLE }),
      ...head,
      el('div', { class: 'bar card-bar' }, [removeButton, keepButton, again].filter(Boolean)),
    ]),
    el('div', { class: 'card-body' }, [refusal, say, body].filter(Boolean)),
  ]);
}

function keptCard(kept, say) {
  const rows = kept.map((row) => el('tr', { title: `Discord id ${row.user_id}` }, [
    el('td', { 'data-label': KEPT_COLUMNS[0] }, [memberCell(row)]),
    el('td', { class: 'wrap', 'data-label': KEPT_COLUMNS[1], text: row.reason || '—' }),
    el('td', { 'data-label': KEPT_COLUMNS[2] }, [stamp(row.kept_at, row.kept_by_name)]),
    el('td', { 'data-label': KEPT_COLUMNS[3] }, [
      button('Stop keeping', () => after(say, () => thenRun(() => send('/api/role-audit/unkeep', 'POST', { user_ids: [row.user_id] })), (found) => found?.message), { tone: 'quiet' }),
    ]),
  ]));
  return card(KEPT_TITLE, [rows.length ? tableOf(KEPT_COLUMNS, rows) : sayNothing(NOBODY_KEPT)], { count: kept.length });
}

function removedCell(row) {
  return el('span', { class: 'cell-roles' }, row.removals.map((one) => roleChip(`${one.name}: ${one.role_name}`, {
    color: one.color,
    note: one.returned ? (RETURN_WORDS[one.returned] || one.returned) : null,
    title: `${one.name} — ${one.role_name}${one.returned ? ` (${RETURN_WORDS[one.returned] || one.returned})` : ''}`,
  })));
}

function historyCard(history, say) {
  const rows = history.map((row) => el('tr', {}, [
    el('td', { 'data-label': HISTORY_COLUMNS[0] }, [stamp(row.confirmed_at, row.via === 'website' ? 'website' : 'Discord')]),
    el('td', { 'data-label': HISTORY_COLUMNS[1], text: row.confirmed_by_name || '—' }),
    el('td', { class: 'wrap', 'data-label': HISTORY_COLUMNS[2] }, [
      el('span', { class: 'cell-quiet', text: `${plural(row.roles, 'role', 'roles')} from ${plural(row.people, 'person', 'people')}` }),
      removedCell(row),
    ]),
    el('td', { 'data-label': HISTORY_COLUMNS[3] }, [
      row.reverted_at
        ? stamp(row.reverted_at, `Reverted${row.reverted_by_name ? ` by ${row.reverted_by_name}` : ''}`)
        : button('Revert', async () => {
          const yes = await ask({
            title: 'Revert this removal?',
            body: [`Put back ${plural(row.roles, 'role', 'roles')} on ${plural(row.people, 'person', 'people')}?`],
            confirmLabel: 'Revert',
            tone: 'warn',
          });
          if (!yes) return;
          await after(say, () => thenRun(() => send(`/api/role-audit/history/${encodeURIComponent(row.confirm_id)}/revert`, 'POST')), (found) => found?.message);
        }, { tone: 'quiet' }),
    ]),
  ]));
  return card(HISTORY_TITLE, [rows.length ? tableOf(HISTORY_COLUMNS, rows) : sayNothing(NO_HISTORY)], { count: history.length });
}

export async function roleAuditSection(refresh) {
  reload = refresh;
  const [current, kept, history] = await Promise.all([
    api('/api/role-audit'),
    api('/api/role-audit/kept'),
    api('/api/role-audit/history'),
  ]);
  const say = sayAgain(SAID, notice());
  return el('div', {}, [
    listCard(current, say),
    keptCard(Array.isArray(kept) ? kept : [], say),
    historyCard(Array.isArray(history) ? history : [], say),
  ]);
}
