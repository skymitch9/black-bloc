# The Member rule — only someone wearing the Member role is BaF

> **Audience:** the conductor, the build agent, reviewers. **Status:** TRACKED. **Last verified: 2026-12-16** — against
> branch `timed-rule-removal` (off `main` `fc4bd173`) by the hermetic suite, the mock check and a differential run
> against `fc4bd173` (below). ⚠️ **NOT checked:** the live server, the live database, Discord, a browser. Secret NAMES only.
> **State:** the rule shipped in v291 in shadow; the owner turned it **`on`** and signed off on 2026-12-16. Branch
> `timed-rule-removal` (NOT merged, NOT deployed when written) deletes the earlier timed rule and the shadow mode:
> the mode is now **`on` (default) or `off`**. The sections marked *history* describe v291 and are kept for the why.

## The ask, verbatim (owner, Wed 2026-12-16)

*"for Black in a Flash marathon tracking, we're deeming black in a flash members by the member role correct? not just
in discord or not staff? if not lets change to that and make it a universal function so we only need to update it in
one place in the future"* — then *"someone has to have a member role to count as BaF"*.

## One function, one setting

| What | Where |
|---|---|
| The Member role list | ONE key, `role_audit_member_role_ids` (`membership.KEY`). `marathon_member_role_ids` is retired: copied in once by schema 115, its row deleted by schema 116. |
| "Is this person a Member" | `black_bloc/membership.py`: `role_list` / `role_ids` (the key), `is_member(member, roles)`, `loaded(guild)`, `roster(guild, store)` → `Roster.standing(user_id)` = True (a Member, or the key is blank) · False (not a Member, or not in a loaded server) · None (cannot tell: member list not loaded). |
| Whether marathons act on it | `marathon_member_rule_mode`: `on` (**default**) · `off`. Read only by `marathon_announce.acting_mode` → `not_ours`. Pings and the role audit never read it. A stored `shadow` (a v291-era backup) reads as `on` (`settings_store.READ_AS`, applied in `SettingsStore.load`; the row is not rewritten). |
| Readers | marathons (`marathon_announce.not_ours`, while the mode is `on`), `pings_members` (`pings_member_only`), the role audit (`role_audit.skip_reason`, `role_audit_act.rule_for` / `refused`, `role_audit_rules`, `api/tools/role_audit.refusal_now`). |

**Why that key:** it already had seven readers (pings, the audit, the API) against the marathon key's two, and it is
the one the role audit's seed had already filled from the marathon key on 2026-11-29 — keeping it means pings and the
audit read exactly what they read before. The migration only touches marathons.

**Schema 115** (`storage/db.py:_fold_the_member_roles`, run at boot before settings load, once, for a file below 115
that has no `schema_meta` row `member_roles_folded`): per guild, the canonical key keeps its roles in order and gains
any role only the marathon key listed (the union); a blank or missing canonical key takes the marathon key's roles.
**It is a COPY** (v291 left the `marathon_member_role_ids` row so v290 could still boot on the file). The marker row is what makes it run once: v290 re-stamps `schema_version` to 114 (it
writes its own version on every boot and does not refuse a newer file — read from `main`'s `connect`, NOT drilled), so
without the marker a redeploy after a rollback would fold again and re-add a role staff had since removed.
`SettingsStore.load` skips the retired row with one `settings ignored: marathon_member_role_ids` warning per boot; the
site's settings audit (`api/settings_api.audit_rows`) lists only registry keys, so it never shows. Measured live
2026-12-16 (conductor, before this build): both keys held the same one role, so the union changes nothing there.

**Schema 116** (`storage/db.py:_drop_the_retired_member_key`, branch `timed-rule-removal`): deletes every
`marathon_member_role_ids` row, called right after the fold and only when the `member_roles_folded` marker exists, so
it can never delete a row the fold has not copied. A backup from before v291 restored onto this code: 115 copies, 116
deletes, the Member list ends in `role_audit_member_role_ids` (`tests/storage/test_db.py`). Before 116 nothing on `main`
read the old key at runtime outside the fold (grep of `black_bloc/`, `site/`, `scripts/`, 2026-12-16). **After 116 v290
is no longer a rollback target; v291 is, with no setting change first.**

## The marathon rule

| Who | BaF in marathons? |
|---|---|
| `marathon_member_rule_mode` is `off` | the Member rule holds nobody; every hold it made is let go. The rest of this table is the `on` rule |
| Member key blank | the rule is OFF — nobody is left out by it (never "everyone") |
| Member key set, but no human wears any of its roles (a deleted or mistyped role id, or a role nobody has) | **unchanged** — treated like an unloaded list, logged once as a warning (`membership.roster`) |
| in the server, wears a Member role | yes, unless an opt-out role (not excused) leaves them out |
| in the server, wears no Member role (timed role or not) | **no** |
| matched or paired but no longer in the server (member list loaded) | **no** |
| member list NOT loaded (`guild.chunked` false, or `guild.unavailable`) | **unchanged**: whoever was stored held stays held, whoever was BaF stays BaF |
| has a `marathon_baf_overrides` row (*Count as BaF anyway*) | yes — staff final say wins over everything, someone who has left included (the route accepts a leaver a run or a pairing names; a stranger's id is refused, `not_a_member`) |
| a generic BaF name (`marathon_baf_names`, stand-in id `-row_id`) | yes — no member needed |

It lives in the ONE computation: `marathon_announce.not_ours(guild, store, overrides)` returns a `NotOurs` — a
frozenset of the people in the server left out (opt-out holders + whoever the rule leaves out, less overrides;
what the Members page lists). `acting_mode` is `on` only while the Member key is set and the mode is `on`; then
`not_ours` adds `non_members` and carries the `Roster`. `NotOurs.holds(user_id, was_held)` gives the POSITIVE answer
for anyone, someone who has left included.
`marathon.match_people` asks `holds` (through `left_out_by`), passing whether the stored person already carried
`not_ours_id`, which is how an unloaded list keeps each stored answer. Every consumer of `cogs/content/marathon.not_ours_of`
inherits it: the rematch, Hotfix (`marathon_feeds.people_on_blocks`), `baf_runs._matcher`, the Members page's Opted
out list (`api/tools/optouts.marathon_chips`, which lists only people in the server, and of those only opt-out holders
and people a marathon matched or pairs — not every guest who has never been on a schedule).

The opt-out role and its excuse (`marathon_optout_except_role_ids`) are applied first, inside the same computation
(checklist 54). The words: an opt-out holder reads `marathon_not_baf_role_word`; anyone else held (not a Member, or
gone) reads `marathon_not_baf_member_word`, `{role}` = the first Member role in stored order.

## The mode — on, off (review fix 1 shipped it three-way; history below)

Review fix 1 (v291): the live server already had the Member key set, so the rule as first built would have taken posts
down at the first ready after deploy with nobody having seen the list. The house rule for enforcement changes is
off → shadow → on, so it shipped in shadow (history below); the owner turned it on 2026-12-16.

| Mode | What happens in marathons |
|---|---|
| `on` (default) | The rule as described above. |
| `off` | The Member rule does nothing. The opt-out role and its excuse apply as before. |

Changing the mode goes through the same path as a key change (`roles_changed` → `role_rematch`, with its
`role_opted_out` / `role_opted_in` rows). To `off`: everyone held only by the Member rule is let back; anyone an
opt-out role holds stays held. To `on`: the rule is applied, posts follow. A highlight staff took down by hand (the
person's opt-out) comes back under no mode change.

**Removing the timed rule** (`timed-rule-removal`, 2026-12-16): `left_by_member_rule`, `member_rule_holders`,
`member_rule_timed`, `timed_list_changed`, the role_menus hooks, the `as_main` gate, the would-be note
(`note_would_hold`, `marathon.would_hold_out`), the shadow branch of the Opted out list and the mock's copies are
deleted. Old `marathon.would_hold_out` rows still list on the Logs page (the generic `.would_` path; it never had its
own entry). **Measured against `fc4bd173`** with a throwaway differential (outside the repo): 150 random scenarios ×
`on`/`off` (10 random steps each: pairings, unpairings, overrides incl. leavers, role moves, leaving, list
loaded/unloaded, rematches, schedule reads, mode and key flips, a timed-list change, ready, a tick) plus 150 × `on`/`off`
that start from run rows holding the timed rule's people — **600 scenarios, 6,900 snapshots of every run's people,
the preview payload, the Opted out list, new log rows and the highlight posts: identical.** The one intended
difference is the default: a guild with no stored mode moves from `shadow` to `on`.

### History — the three-way mode in v291

| Mode | What happened in marathons |
|---|---|
| `off` | Neither member rule did anything. |
| `shadow` (v291 default) | **Main's timed rule ACTS, kept whole** (round three, 2026-12-16): a timed-role holder wearing no Member role is held, with main's triggers — the timed-list hooks in `cogs/community/role_menus.py` (`marathon_member_rule` → `timed_list_changed`) and main's listener test in `member_rule_flipped` (their timed standing flipped). Every person's standing and every post, pin, event and reminder is what `main` gives. The new rule only computes: `GET /api/marathons/member-rule` lists who `on` **would** leave out (`left_out`), with `held_now` for whoever a run actually holds today, plus `mode`; the log gets one `marathon.would_hold_out` row (`members`, `new` = not held today, `names`) each time that list changes — the last row is the memory, so a restart does not repeat it. Triggers `main` does not have (ready, a Member leaving, a Member-role move that leaves timed standing alone) only note that row in shadow; they never rematch. |
| `on` | The rule as described above. |

In v291 a mode change went through the same path. `shadow` → `on`: the new rule is applied, posts follow. `on` → `shadow`: the
timed rule takes back over — someone held only by the new rule is let back (rows and posts follow), someone the timed
rule holds stays held. To `off`: everyone held only by a member rule is let back; anyone an opt-out role holds stays
held. A highlight staff took down by hand (the person's opt-out) comes back under no mode change.

**First boot after deploy, in shadow** (the live server had 22 people held by the timed rule, measured 2026-12-16 by
the conductor): the timed rule is the one acting, so each of the 22 is held for the same reason main holds them — no
post, pin or row changes for them, no `role_opted_*` row; `on_ready` → `members_loaded` only notes one
`marathon.would_hold_out` row (with `new` empty for those 22, and naming anyone else `on` would hold). No rematch runs
at ready in shadow, as on main; the first schedule read rematches by the timed rule, as on main.

**Why not "freeze the stored holds"** (round two): a stored mark does not exist for a new run row, a re-made pairing,
a fresh match (Hotfix `people_on_blocks`, the runs import `baf_runs._matcher`), the first read of a new marathon, a
respelled name or a changed part, a Twitch relink, or a cleared override — in each the frozen rule made a held person
BaF and posts went up. Keeping the old rule ACTING has no such gap. Pinned by the `test_main_rule_*` tests in
`tests/cogs/content/test_marathon_announce.py` (each scenario over `shadow` and `on`, standing compared with main's
predicate written out in the test, and every would-be note checked to leave every post, run and marathon untouched);
the leaking ones were run against `9fff7a97` and fail there.

**Shadow measured against `main` itself** (2026-12-16, a scratch test run unchanged on a `main` checkout and on the
branch at shadow, comparing every run's people, every post's content / edit count / pin / deletion, and the log kinds
less `marathon.would_hold_out`): boot with a due read; a new run naming a timed holder; a pairing to a timed holder
made, removed and made again; a Member role gained and lost; a paired Member who left, then a read; a timed role gained
and lost; a missed role change then a read (both ways); the first read of a new marathon; an override set and cleared —
**19 steps, all identical.** That needed one more gate: in shadow `rule_rematch` is main's — a schedule read or a staff
move (`read` / `locked`) only re-matches (no `followed`, no `role_opted_*` row), and a rule change follows `ours ^
now_ours` as main's `role_rematch` did. Before that gate the first run showed the branch restoring a highlight on
unpair and logging `role_opted_*` rows for pairings; that is now `on`/`off` behaviour only, pinned by
`test_in_shadow_unpairing_a_held_person_leaves_their_highlight_down_as_on_main`. NOT compared: Discord scheduled
events (the fixture makes none) and anything outside the marathon cog.

**Removing the old code** came after the owner turned the mode `on` and signed off: branch `timed-rule-removal`
(above). It deleted the shadow legs of the `test_main_rule_*` tests, `main_holds`, `noted_only` and
`test_in_shadow_unpairing_a_held_person_leaves_their_highlight_down_as_on_main`; the `on` legs stay.

## Re-match

All rematches the rules cause go through ONE follow-up, `cogs/content/marathon_announce.rule_rematch`: before/after
`ours_and_held`, `followed()` on the people a rule moved (`held ^ now_held`; outside a schedule read, when anyone moved,
also whoever stopped or started being BaF on it, so a pairing that hands a run to a held person takes their highlight
down), and the `role_opted_out` / `role_opted_in` row. A schedule read follows only
`held ^ now_held`, so it cannot put back a highlight staff took down by hand for someone the rules did not move.
`role_rematch` (every marathon ahead), a schedule read's `apply()` (`read=True`) and the staff moves' `rematched`
(pairing, unpairing, a pairing's Twitch login, marking or unmarking a BaF name; `locked=True`) all call it. The first
read of a new schedule logs its holds once, as `role_opted_out`.

| Change | What runs |
|---|---|
| the Member key set or cleared (site or `/settings`) | `store.on_change(membership.KEY)` → `roles_changed` → `role_rematch` |
| `marathon_member_rule_mode` changed | `store.on_change` → `roles_changed` → `role_rematch` |
| a schedule read (tick or *Read now*) | `apply` → `rule_rematch(read=True)`: a hold or release found here is followed and logged like any other |
| pair, unpair, a pairing's Twitch login, mark or unmark a BaF name | `cogs/content/marathon.rematched` → `rule_rematch(locked=True)` |
| a person's roles change | `on_member_update` → `member_roles_changed` → `member_rule_flipped`: `role_rematch` when their Member standing flipped (mode `on`). Nothing for someone with an override |
| a Member leaves the server | `on_member_remove` → `member_left` → `role_rematch` (mode `on`; not for someone with an override; a non-Member leaving changes nothing) |
| the bot is ready (boot, deploy, reconnect) | `on_ready` → `members_loaded`: `role_rematch` for every guild whose key is set, mode `on` and member list loaded — this is what applies the rule on deploy, with the public posts following. A guild whose list is NOT loaded yet (discord.py can send ready after a chunk timeout) is remembered (`cog.member_rule_waiting`) and the first tick that finds it loaded runs the same `members_loaded` |
| a schedule read while the member list is not loaded | `_merged_people` carries each stored `not_ours_id` (`carried`), so the read's rematch keeps every stored answer (both modes) |
| a role joins or leaves the timed list | nothing — no mode reads the timed list (since `timed-rule-removal`) |
| the rules' follow-up raises (a Discord edit failed) | `rule_rematch` logs a warning and carries on, so a schedule read still writes its runs, rows and `marathon.fetched` |

## The preview — `GET /api/marathons/member-rule`

Read even while the key is blank: `member_role_ids` (stored order), `on`, `mode`, `loaded`, and `people` — everyone a run of an
active marathon matched or holds out, everyone a pairing names, and everyone staff count as BaF anyway — each with
`user_id`, `username` (null when not in the server), `member_name`, `in_server` (null while the list is not loaded),
`has_member_role`, `matched`, `paired`, `override`, `left_out` — whether the rule leaves them out with the mode `on`
(with `off`, "would be left out") — and `held_now` (a run of an active marathon holds them out today, by any rule). There is no site page for it; the conductor reads it
with the operator token.

## Known edges (not fixed)

- Hotfix tracking and the runs import match fresh schedule people with no stored answer, so with the member list not
  loaded they treat a non-Member as BaF for that read (the old behaviour), never the reverse.
- People held out by this rule reuse the `marathon.role_opted_out` / `role_opted_in` log kinds and `not_ours = "role"`.
- A deleted Member role left in the key is not pruned (no `on_guild_role_delete` prunes `roles` keys anywhere). Since
  review fix 2 that is harmless while another listed role is worn; if none is, the rule cannot tell and removes nobody.
- A paired or linked BOT that wears no Member role is held out (`Roster` counts a bot wearing a Member role as a
  Member; `non_members` never lists bots).
- With the mode `on`, every Member-role gain or loss, and every Member leaving, runs a full `role_rematch` of every
  active marathon.
- After schema 116 a rollback to v290 finds no `marathon_member_role_ids` row, so its timed rule holds nobody: v290 is
  no longer a rollback target. v291 is (it reads the one key; a STORED `on`/`off` means the same there, but a guild
  with no stored mode, or a restored `shadow` row, is back in v291's `shadow`). Read from the code, NOT drilled.
- The settings audit reads rows raw, so a past change of the mode to `shadow` still shows as `shadow` there (history);
  the value itself reads as `on`.

## History — the timed-role rule (2026-11-24), deleted by `timed-rule-removal`

A timed-role holder wearing none of the Member roles is not BaF; someone with no timed role is not affected; a
timed-list change rematches while the key is set (`left_by_member_rule`, `member_rule_holders`, `member_rule_timed`,
`timed_list_changed`). Reversed by the owner's *"someone has to have a member role to count as BaF"* (2026-12-16) for
the mode `on`: the timed role was a proxy for "not really one of us", and it let every non-Member with no timed role
through. It was the acting rule in v291's `shadow` until the owner turned the mode `on` and signed off (2026-12-16); its code is
deleted by `timed-rule-removal`.
