# The role audit — a person without Member has their roles listed for staff to remove

> **Audience:** the conductor, the build agents, reviewers. **Status:** TRACKED. **Last verified: 2026-11-29** —
> the owner's six answers (chat, Sun 2026-11-29 09:19–09:27 Phoenix) and a read-only dry run of the live server at
> 00:49 the same day. ⚠️ **NOT checked:** what Discord changed in onboarding, how Member is granted today, the 64
> members whose Member status the top-5 API read could not show, anything in Discord. Secret NAMES only.
> **State: 🔨 BUILT on branch `role-audit` (part 1, core + Discord), NOT merged, NOT deployed** — 2026-11-29.
> Part 2 (API + site) is not started. What the build decided, what it found and what it did NOT verify:
> [§ Built](#built--part-1-branch-role-audit-2026-11-29) at the foot.

## The ask

Pop (a Lead), 2026-11-28: *"We'd need the bot to also audit / So anyone without a Member role gets the other roles
removed"*, *"Excluded audit role should be GDQ Staff"*. Started by PT's report that a non-BaF guest walked into the
roles channel and picked roles. The owner promised Pop she verifies the rules before any removal happens.

## The owner's decisions (verbatim, Sun 2026-11-29)

| # | Answer | Meaning |
|---|---|---|
| 1 | "B but it should dry run first then show the action with staff confirmation" | every role a non-Member wears is in scope; nothing is removed without a staff confirm of a shown list |
| 2 | "B but if audit finds nothing don't make a notification" | runs on demand AND once a day; the daily run is silent when it finds nobody |
| 3 | "Can we do a checkbox list maybe and a remove all checked?" | staff tick people, one *Remove all checked* |
| 4 | "The volunteers don't stay forever / The 2gdq side accounts probably need a keep. / Can we just make an exception for staff" | *Keep* per person; wearers of the Discord role Staff are skipped; no standing exception for volunteers |
| 5 | "B" | the daily post goes out only when someone NEW is on the list, and names the new people |
| 6 | "B" | no DM to the person by default; a setting can turn one on |

## Two different "staff" — never conflate

- **Skipped roles** (`role_audit_skip_role_ids`): Discord roles whose wearers the audit never looks at. Ships as the
  Discord role named Staff (GDQ side).
- **Who may act**: the bot's own staff/approver gate, exactly as every other staff panel and staff API route.

## The rule

A person is **on the list** when ALL hold: not a bot · wears none of `role_audit_member_role_ids` · wears none of
`role_audit_skip_role_ids` · has no *Keep* row · wears at least one role that is **removable** (below).
`role_audit_member_role_ids` blank ⇒ the audit lists nobody and says the member role is not set (never "everyone").

Per role a listed person wears:

| Role is… | In the audit |
|---|---|
| `@everyone` | ignored |
| managed (bot, booster, integration) | shown as *can't remove*, never attempted |
| at or above the bot's top role | shown as *can't remove*, never attempted |
| one the bot re-applies by itself (go-live live role, birthday role, marathon role) | excluded — the feature would put it back; the build finds each from its settings key and lists them in this doc |
| a pings role | removable, through the pings path (`pings.wear(..., add=False)`) so the pings ledger agrees |
| a timed-roles grant (`rolegrants`) | removable, through the grant's own end path (`grants.end_grant`, a new end reason for the audit) so the grant is closed, not left "held" |
| any other role | removable, plain `member.remove_roles` with an audit reason |

The audit refuses to run (and says so) while the guild's member cache is not complete (`guild.chunked` false):
a partial cache would list people as roleless or miss them.

## Modes — `role_audit_mode` (`off` / `on`), ships `on`

Owner, Sun 2026-11-29 09:3x, verbatim: *"I don't think we need a test mode if it requires a staff confirmation"*
(logged on `main` in `docs/TODO.md`, `71955b4f`). There is no `shadow` value, no *test* reading and no rehearsal
copy: the staff confirm of a shown list is the safeguard.

| Mode | List (panel, site) | Daily post | Remove all checked |
|---|---|---|---|
| off | refuses: the audit is off | none | not rendered |
| on | shown | to `role_audit_channel_id` (blank ⇒ `staff_channel_id`) when someone new is listed | removes, after the confirm |

The repo-wide guard (`bot.guard`, `TEST_MODE`) keeps its meaning: under it nothing is removed or put back, as in
`handed_roles.take_back`; the act writes `role_audit.would_remove` / `role_audit.would_revert` and says so. The
audit still lists nobody until `role_audit_member_role_ids` is set, so shipping `on` with that key blank lists and
posts nothing.

## The action taken equals the action shown

1. A dry run computes the list and STORES it: one run row, one row per (person, role) with its verdict
   (removable / can't remove + why).
2. The panel and the site show that stored run, with its time.
3. *Remove all checked* names the run and the ticked people. For each ticked person, at the moment of the click:
   re-check they still lack Member, still wear no skip role, still have no Keep. A person who fails a re-check is
   skipped and reported (*now a Member*, *kept*, …). For the rest, remove **only the roles stored for them in that
   run that they still wear** — never a role that appeared after the run.
4. A run older than `role_audit_stale_minutes` (default 60) cannot be acted on: the panel re-runs first.
5. Two staff pressing at once must not double-act (one lock per guild; the second sees the first's result).

## Record and Revert

Every removal is a durable row (a table, not only log details): who, which role, when, by whom, how it was removed
(plain / pings / timed grant + the grant's original end). One staff notice per confirm, to the audit channel, saying
how many people and roles, with a **Revert** button (staff gate) that puts back what that confirm took:

- plain and pings roles come back through the same path that removed them;
- a timed role comes back as a grant with its ORIGINAL end; if that end has passed it is not returned and the
  result says so;
- a role that no longer exists, or a person who left, is reported, not an error;
- Revert is itself recorded; a confirm can be reverted once.

## Keep

`Keep` per person (staff gate), reason optional, stored with who and when. A kept person is never listed and is
skipped at confirm. Staff can lift it (*Stop keeping*). The site and the panel both show the kept people. No expiry.

## The daily run

Once a day at `role_audit_hour` (guild time zone, the repo's usual time-zone source), not at boot. It stores a run
like any other. It posts ONLY when at least one listed person was not in the set already announced (store the
announced user ids; a person who leaves the list is forgotten, so a later return is new again). The post names the
new people and their roles and carries one button that opens the audit panel. Nobody new ⇒ no post, no log notice.
Nobody at all ⇒ nothing.

## Surfaces

- **Discord:** ONE command (follow the repo's panel pattern, staff-only, ephemeral): the stored/fresh list, paged;
  a multi-select of the people on the page (max 25 per page) as the checkbox list; *Remove all checked*; *Keep*
  and *Stop keeping* for the selection; *Run again*. Buttons render only when valid (no remove button when the
  mode is off).
- **Site:** a section on the Members page (or its own page if the Members page pattern does not fit — the build
  decides and records why): real checkboxes, one row per person with the roles that would come off and the ones
  that can't, *Remove all checked*, *Keep*, the kept list, the removal history with *Revert*.
- Every refusal says what happened, what it needs and how to get it. No explaining blurbs.

## Settings (registry + mock row + label; Settings page AND `/settings`)

| Key | Type | Default |
|---|---|---|
| `role_audit_mode` | enum off/on | `on` (owner, 2026-11-29: no test mode) |
| `role_audit_member_role_ids` | roles | blank at ship ⚠️ (see below) |
| `role_audit_skip_role_ids` | roles | blank at ship ⚠️ |
| `role_audit_channel_id` | channel | blank ⇒ the repo's usual staff-notice home |
| `role_audit_hour` | int 0–23 | 10 |
| `role_audit_stale_minutes` | int | 60 |
| `role_audit_dm` | bool | false |
| every posted word (daily post title/line, button labels, the confirm notice, the guard line, the DM text, each refusal) | text | sensible, short |

⚠️ Role ids cannot be hard-coded defaults for every guild. If the registry has a per-guild seeding pattern the
build uses it to seed Member / Staff by the conductor's migration note; otherwise the keys ship blank and the
conductor reports that the owner sets two keys on the site (Member `1073741054563602532`, Staff
`1335035657730523219` on the live server). The build must NOT reuse `marathon_member_role_ids` /
`marathon_optout_role_ids` as the audit's keys — different decisions that happen to hold the same roles today.

## Known interactions the build must check and report

- **Member rule** ([`member-rule-design.md`](member-rule-design.md)): a non-Member wearing a timed role is *not
  BaF* in marathons; once the audit removes that timed role they wear no timed role and the rule no longer applies
  to them. Report what `not_ours` then says, and whether N removals cause N full rematches
  (`member_roles_changed` → `role_rematch`); if so, batch or note it as a known edge.
- **`timed_roles_by_hand.py`**: a removal made by the audit must not be read as a by-hand change.
- **`handed_roles.py`**: the pings take-back and the audit must not both claim one removal.

## Build split

1. **Core + Discord** (branch `role-audit`): rule, storage, migration, mode, daily run, panel, settings, logs.
   Shippable alone.
2. **API + site** (branch `role-audit-site`, after 1 merges): routes, contract, mock, the Members section.

## Built — part 1, branch `role-audit` (2026-11-29)

Off `main` `f270600b`. Core + Discord only; no API route, no site page (part 2). Code notes: `code-notes.md` ▸
*The role audit*.

**Modules.** `role_audit.py` (the pure rule) · `role_audit_store.py` (schema **111** tables) · `role_audit_act.py`
(run, confirm, revert, keep, stop keeping) · `role_audit_daily.py` · `role_audit_buttons.py` (Revert, Open — restart
safe) · `role_audit_panel.py` · `cogs/moderation/role_audit.py` (`/roleaudit`, the daily loop). Log head
`role_audit.*`, filed under the `rolemenu` feature (Role menus logs, `rolemenu_log_level`).

**Schema 111.** `role_audit_runs`, `role_audit_run_rows` (one per person × role, with verdict / why / how),
`role_audit_confirms` (one per press; notice ids; `reverted_at` claimed once), `role_audit_removals` (UNIQUE run ×
person × role, so one run takes a role once however many presses; the grants it closed as JSON; `returned` state),
`role_audit_keeps`, `role_audit_announced`, `role_audit_days`. All `CREATE TABLE IF NOT EXISTS`: a schema-110 file
gains them at boot.

**The roles the audit excludes because the bot puts them back** (from their keys, read at every run):

| Key | Who puts it back |
|---|---|
| `golive_live_role_id` | go-live, every time the person goes live |
| `birthday_role_id` | birthdays, on the person's day |
| `marathon_role_id` | ⚠️ NOT the bot: the Marathon role block is a button the MEMBER presses (`cogs/content/marathon_role.py`). Excluded as the design says, but it means a non-Member keeps the Marathon role and can press it back on. Owner's call whether it leaves this list |

**How each removable role comes off** — every edit is first written into `rolegrants.remember_change`, so
`RoleMenus.on_member_update` reads it as ours and never logs `role.changed_by_hand` or closes grants as `by_hand`:

| Role | Off | Revert |
|---|---|---|
| in `pings.owned_role_ids` (fan roles, Events, raid train) | `pings.wear(..., add=False)`, one per role | `pings.wear(..., add=True)` |
| an open `role_grants` row for that person × role | `member.remove_roles(role)`, one call per role; EVERY open grant for the pair closed with the new end reason `role_audit`; open waits end (`wait_came_off`), unattached by-hand posts retire | the role back, and a grant per closed one with its ORIGINAL source, giver, end and event; a grant whose end has passed, or whose event has ended, is not returned and the answer says so |
| anything else | `member.remove_roles(role)`, one call per role (discord.py 2.7.1's `remove_roles(*roles)` is one HTTP request PER role anyway, so a batch could half-succeed), reason `role_audit_reason`; each role claimed, marked and dropped on its own | `member.add_roles(role)`, one per role |

**Keep-sets this new remover reads (checklist 50, inverted).** Honoured: `role_audit_skip_role_ids`, Keep rows,
the member role, managed / above-the-bot roles, the re-applied keys. Deliberately NOT honoured, because the owner's
Q1 is *every role a non-Member wears*: `timed.keepers` (an open event still holding the role), `waits.pairs` (a
role waiting for an event — the wait is ENDED instead), `held_elsewhere`. A Member is never touched by any of this.

**Decisions the design left to the build:**

1. The daily run fires only while the guild-local hour EQUALS `role_audit_hour`, once a day (`role_audit_days`);
   a bot that is down for that whole hour skips that day. Reason: the design says *at* the hour, *not at boot*.
2. A refused daily run (no member role, member list not complete) is silent and does NOT stamp the day, so the next
   tick in the same hour tries again.
3. Only the DAILY run reads and writes the announced set; a panel run never does.
4. A not-chunked guild gets one `guild.chunk()` before the refusal.
5. *Remove all checked* shows a Yes / Keep it card on the panel (the count of people and roles) before acting.
6. *Keep* from Discord takes no reason (no modal); the store and `act.keep(reason=…)` carry one for the site.
7. The panel's timeout reads `rolemenu_panel_minutes`; no new minutes key.
8. A Discord refusal deletes the claimed removal row: a removal row is a role that really came off.
9. Keys are filed in the `rolemenu` settings namespace (the namespace count is pinned at 25).
10. One staff notice per confirm with at least one removal; a press that removed nothing posts nothing.
11. A Revert Discord refuses WHOLE (nothing came back) releases its claim and logs `role_audit.revert_failed`,
    so the notice's Revert can be pressed again (no terminal state staff cannot leave).
12. Revert opens no second event-less grant when one was given meanwhile.

**Known edges, not fixed:**

- A timed role that was WAITING for an event: the removal ends the wait; Revert returns the role with no wait,
  no grant and no prompt, so it comes back untracked.
- Ticks are per page: Previous / Next drops them (the confirm card's counts show what will be acted on).
- The kept picker lists the first 25 kept people only (the panel's *Kept:* line names them all).
- Revert of a partly refused confirm is not retryable for the refused roles (the claim stands once anything
  came back).

**Known interactions, checked:**

- **Member rule.** After the audit takes a person's last timed role, `left_by_member_rule` is False for them
  (tested), so `not_ours` no longer lists them: a marathon run that matches them would count them as BaF again
  unless another rule (an opt-out role) still holds. Every role is its own edit, so one `on_member_update` per
  role; the member rule flips only when the LAST timed role goes, so `member_rule_flipped` → one full
  `role_rematch` PER PERSON whose standing flipped (plus one per person who loses a `marathon_optout_role_ids`
  role). NOT batched: the events arrive from the gateway after the act returns. Known edge, cost = N rematches
  for N people.
- **`timed_roles_by_hand.py` / `on_member_update`.** The audit's removals and Revert's re-adds are remembered as
  ours. Both tested by driving `RoleMenus.on_member_update` with the before/after member: no
  `role.changed_by_hand`, and a reverted timed-list role posts no "which event?" prompt.
- **`handed_roles.py`.** The audit writes no pings-ledger row; `handed_roles.held` requires the role to be worn, so
  after the audit takes a pings role it is no longer held, and after Revert it is held again (tested). The two do
  not share a lock: a pings-off take-back running in the same second as a confirm could both act on one pair (the
  second remove is a no-op at Discord; both could log it). Known edge, not fixed.

**NOT built:** the API routes, the Members section and every site surface (part 2); a `/settings` mode-list entry
(`FEATURE_MODES`) — the keys are reachable through the rolemenu group; `/roleaudit` is not hidden when off (it
answers the off refusal). **NOT verified:** anything against Discord (a real member cache, `guild.chunked` on the
live gateway, a real `remove_roles` with several roles, the 25-option select and button rows as the client draws
them), the mock's page (no page reads these keys yet), modal limits (there is no modal).

## Part 2 — owner additions after part 1 was dispatched (Sun 2026-11-29 09:4x Phoenix)

Verbatim: *"Set member role in the settings, also give me a /command in the audit that post the rules. / When the
list is greater than 25 people we should encourage them to head to the website to finish the audit since the discord
user experience might be annoying"* and, of the rules post: *"The rules can only be editable on the site if the audit
will follow them which it won't. Make the list unable to be edited or that'll be annoying when they desync"*.

| # | What | Detail |
|---|---|---|
| A | The audit's two role keys are SET, not blank | a one-time seed per guild at boot: when `role_audit_member_role_ids` was never stored, copy `marathon_member_role_ids` into it; when `role_audit_skip_role_ids` was never stored, copy `marathon_optout_role_ids` into it. Skip key FIRST, both before the cog's first run. A stored value (even blank) is never overwritten; record that the seed ran so a later deliberate blank is not re-seeded. After the seed the keys are independent. Live those hold Member and Staff |
| B | A slash command of the audit that posts the rules | staff gate; posts in the channel it is run in. ⚠️ **The text is NOT a settings key** — a deliberate, owner-ordered exception to the every-word-is-editable rule. It is BUILT from what the audit does at that moment: the member roles and skipped roles by name, the daily hour, whether a DM is sent, Keep, Revert, the staff confirm. No rule sentence may state something the code does not do; a test ties each sentence to the setting or behaviour it describes |
| C | A long list sends staff to the site | when the list is longer than `role_audit_site_nudge_over` (int, default 25) the Discord panel says so and carries a LINK button to the audit on the site. The words are settings keys. The panel still works |
| D | `marathon_role_id` is REMOVABLE | part 1 excluded it because this doc wrongly named it as bot-re-applied; it is a member-pressed button role. Q1 is every role. It comes off through its owning path if it has one. `golive_live_role_id` and `birthday_role_id` stay excluded |
| E | API + site | staff-gated routes for: the current/stored run, run again, remove checked, keep / stop keeping, the kept list, the removal history, revert. Site: real checkboxes, one row per person with the roles that come off and the ones that can't, *Remove all checked* with a confirm, *Keep*, the kept list, the history with *Revert*. Contract + mock + labels |
