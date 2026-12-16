# The role audit — a person without Member has their roles listed for staff to remove

> **Audience:** the conductor, the build agents, reviewers. **Status:** TRACKED. **Last verified: 2026-11-29** —
> the owner's six answers (chat, Sun 2026-11-29 09:19–09:27 Phoenix) and a read-only dry run of the live server at
> 00:49 the same day. ⚠️ **NOT checked:** what Discord changed in onboarding, how Member is granted today, the 64
> members whose Member status the top-5 API read could not show, anything in Discord. Secret NAMES only.
> **State: part 1 (core + Discord) merged to `main` (`24e08fdc`), NOT deployed. Part 2 (items A–E: seed, rules
> post, site nudge, Marathon role removable, API + site) 🔨 BUILT on branch `role-audit-site`, NOT merged, NOT
> deployed** — 2026-11-29. What each build decided, found and did NOT verify:
> [§ Built — part 1](#built--part-1-branch-role-audit-2026-11-29) and
> [§ Built — part 2](#built--part-2-branch-role-audit-site-2026-11-29) at the foot.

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
| one the bot re-applies by itself (go-live live role, birthday role; ~~marathon role~~ — removable since part 2 D, 2026-11-29, `role-audit-site`: it is a member-pressed button role, not bot-re-applied) | excluded — the feature would put it back; the build finds each from its settings key and lists them in this doc |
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
`1335035657730523219` on the live server). ~~The build must NOT reuse `marathon_member_role_ids` /
`marathon_optout_role_ids` as the audit's keys — different decisions that happen to hold the same roles today.~~
⚠️ **Reversed for the Member half 2026-12-16** (branch `member-role-universal`, owner: *"make it a universal function
so we only need to update it in one place"*): the Member role is ONE decision now — marathons read
`role_audit_member_role_ids` through `black_bloc/membership.py` and `marathon_member_role_ids` is retired (schema 115
copies it in; schema 116 deletes the row, branch `timed-rule-removal`). `marathon_member_rule_mode` is `on` (the
default) or `off`; the timed rule is gone ([`member-rule-design.md`](member-rule-design.md)). The skip roles and `marathon_optout_role_ids` stay two keys.

## Known interactions the build must check and report

- ⚠️ **Superseded 2026-12-16** (branch `member-role-universal`): marathons now read THIS audit's key
  (`role_audit_member_role_ids`, through `black_bloc/membership.py`) and leave out every non-Member, timed role or
  not, so an audit removal never changes anyone's BaF standing; `marathon_member_role_ids` is retired (schema 115).
  The two bullets below about the timed rule are history.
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
| ~~`marathon_role_id`~~ | ~~⚠️ NOT the bot: the Marathon role block is a button the MEMBER presses (`cogs/content/marathon_role.py`). Excluded as the design says, but it means a non-Member keeps the Marathon role and can press it back on. Owner's call whether it leaves this list~~ — **REMOVED from this list by part 2 D** (owner, 2026-11-29: `marathon_role_id` is REMOVABLE; branch `role-audit-site` `ae709da6`). It comes off plainly; see Built — part 2 |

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

- **Member rule** (⚠️ history — superseded 2026-12-16, see above; `left_by_member_rule` no longer exists). After the audit takes a person's last timed role, `left_by_member_rule` is False for them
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

## Built — part 2, branch `role-audit-site` (2026-11-29)

Off `main` `9bcff356` (part 1 merged). Items A–E above. Code notes: `code-notes.md` ▸ *The role audit, part 2*.

**A — the seed.** `role_audit_seed.py`, called from `bot.py` `_seed_role_audit` after the boot migrations and
before `_load_cogs` (so before the audit cog's first daily tick); a failure logs and never stops the boot.
Schema **112** adds `role_audit_seeds(guild_id, seeded_at, copied)`. Every guild with any settings row not yet in
that table is looked at once: `role_audit_skip_role_ids` ← `marathon_optout_role_ids`, then
`role_audit_member_role_ids` ← `marathon_member_role_ids` (⚠️ this pair was removed 2026-12-16 with the retired key),
each only when the audit key was never stored and the
marathon value is non-blank; the guild is marked whatever was copied, and one `settings.migrated` row
(`build: role-audit-seed`) names what was copied. Live, the next boot should copy Member and Staff (NOT verified:
the live settings were not read).

**The re-applied roles now** (read at every run, and named in the rules post):

| Key | Who puts it back |
|---|---|
| `golive_live_role_id` | go-live, every time the person goes live |
| `birthday_role_id` | birthdays, on the person's day |

**D — the Marathon role.** Removable. Its owning path records nothing besides a `marathon.role_joined/left` log
row (no table holds a press), so it comes off and goes back through the plain path (`remember_change`, one
`remove_roles`, Revert `add_roles`). Nothing else has to stay consistent.

**B — the rules post: `/roleaudit rules:True`.** An optional boolean on the one command, not a subcommand: the repo
pins ZERO command groups (`tests/test_bot.py`), and a group would make bare `/roleaudit` stop working. Staff gate
first; refuses privately (the audit's own off / no-member-role words) while the audit is off or the member key is
blank; asks the TEST_MODE guard; then posts publicly in that channel with no mentions. ⚠️ **The text is not a
settings key and has no site editor** (owner order, quoted above). Sentences, each built from live state and
each tied to a test in `tests/test_role_audit_rules.py`: who is looked at (member roles by name, bots excepted) ·
who is never on it (skip roles by name; absent when blank) · the daily hour and time zone, posting only when
someone new is listed · nothing removed until staff tick and confirm, only the shown roles, only from someone
still without a member role, a list older than `role_audit_stale_minutes` run again first · the roles that never
come off (managed, at or above the bot, the re-applied roles above by name) · Keep · Revert (once; a timed role
only while its time and event have not run out) · DM on / off. Long role lists shrink to "N more" to stay inside
2000 characters.

**C — the nudge.** `role_audit_site_nudge_over` (int, 25, 0–1000): a list of MORE than that many people shows
`role_audit_site_nudge_line` (`{people}`) under the run line and a link button `role_audit_site_button` to
`<SITE_ORIGIN>/members.html#audit`. A blank origin draws no button. The panel still pages and works.

**E — API** (`black_bloc/api/tools/role_audit.py`, all under `staff_dependency`; reads add the read bucket,
writes go through `writer_dependency` and pass `via=website` to the shared act, so each write leaves ONE
`web.role_audit.*` row and the route `note()`s nothing):

| Method | Path | Answers |
|---|---|---|
| GET | `/api/role-audit` | `mode`, `refusal` (`{code, message}` or null, read without writing or asking Discord), `run` (id, ran_at, ran_by(_name), source, stale, people, roles; null before any run), `people` (user_id, name, here, avatar, `remove` [role_id, role_name, color, how], `cant` [… why, why_said], can't and excluded both) |
| GET | `/api/role-audit/kept` | user_id, name, here, avatar, reason, kept_by(_name), kept_at |
| GET | `/api/role-audit/history` | per confirm that took anything, newest 50: confirm_id, run_id, confirmed_by(_name), confirmed_at, via, people, roles, reverted_at, reverted_by_name, `removals` [person, role, how, returned] |
| POST | `/api/role-audit/run` | a new stored run (source `site`), answered as the GET |
| POST | `/api/role-audit/remove` | `{run_id, user_ids}` → `remove_checked` → ok, message, confirm_id, people, roles |
| POST | `/api/role-audit/keep` | `{user_ids, reason?}` (a reason over 300 characters, the site box's size, is refused in words: 400 `reason_too_long`) |
| POST | `/api/role-audit/unkeep` | `{user_ids}` |
| POST | `/api/role-audit/history/{confirm_id}/revert` | `revert` |

Refusals in words: off / no member role / stale run / already reverted / TEST_MODE guard → 409, nobody ticked →
400, the member list still arriving → **503** (an outage, never a permission word), a Revert Discord refused whole
→ 502. A press that skipped everyone is a 200 with `ok: false` and its lines.

**E — site.** A **Role audit** chip on the Members page, deep link **`members.html#audit`** (the Members page
already switches whole views by chip, Opted out and Counted in, so a fourth view fits; no new page). Three cards:
the list (run time and by whom, counts, a *stale* badge, the refusal sentence; a Tick-everyone box and one real
checkbox per person; roles that come off and roles that can't with the why; *Remove all checked*, drawn only
while on, unrefused and fresh, behind a confirm naming the role and people counts and the names; *Keep* with an
optional reason; *Run again*), **Kept** (reason, by, when, *Stop keeping*), **Removed by the audit** (when, Discord
or website, by, each person × role with what became of it, *Revert* behind a confirm, or who reverted it). Every
move is followed by a fresh run, as the panel does. Mock: its own guests, one per drawn state, the member and skip
keys set, a stale daily run under a fresh panel run (the badge is drawn by setting `role_audit_stale_minutes` to 1 and waiting a minute), a reverted and an unreverted confirm.

**Decisions the design left to this build:**

1. The rules post is a `rules` option, not a subcommand (zero-groups rule, and bare `/roleaudit` keeps working).
2. The seed marks every guild it looks at, even when it copied nothing, so it is truly once per guild.
3. The seed's marker is a table (schema 112) rather than a settings key, so nothing appears on the Settings page.
4. Nudge = strictly more than N; N = 0 always nudges; the line shows even without an origin, the button does not.
5. A new word `role_audit_re_applied_word` names why a go-live / birthday role is left; the site shows excluded
   roles among the can't ones (the Discord panel still shows only managed / above).
6. The site section lives on the Members page as a chip view (`#audit`), not its own page.
7. Every site move runs the audit again afterwards; a Revert does too. A Remove refused as stale runs it again as well, so the refusal's "This one is fresh" is true on the site as it is in the panel.
8. History lists the newest 50 confirms that took at least one role.
9. A keep reason over 300 characters (the site box's own limit) is refused in words, never cut.

**Known edges, not fixed:**

- The rules post's daily sentence says "once a day"; a bot that is down for the whole hour skips that day (part 1
  decision 1).
- `GET /api/role-audit` reports `not_chunked` only after a Run again (the read never asks Discord).
- The site's history shows 50 confirms; older ones are not reachable from the page.
- The contract's `POST /api/role-audit/run` entry checks keys only: the API test fake has no `guild.me`, so its
  real run lists nobody.

**NOT verified:** anything against Discord or the live server (the seed on the live database, the rules post as
the client draws it, the link button, the 2000-character cut against real role names); the site was rendered
against the mock only, at desktop width (phone width not looked at): the list, Tick everyone, the confirm, the guard refusal, Remove, Revert, Keep with a reason, Stop keeping, the stale badge, the stale refusal and its fresh run, the off refusal, and a non-staff session.
