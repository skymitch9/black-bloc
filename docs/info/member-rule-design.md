# The Member rule — only someone wearing the Member role is BaF

> **Audience:** the conductor, the build agent, reviewers. **Status:** TRACKED. **Last verified: 2026-12-16** — against
> branch `member-role-universal` (off `main` `ab16f23f`) by the hermetic suite and the mock check. ⚠️ **NOT checked:**
> the live server, the live database, Discord, a browser. Secret NAMES only.
> **State: 🔨 BUILT on branch `member-role-universal`, NOT merged, NOT deployed.** It replaces the 2026-11-24 timed-role
> rule (kept below, struck, under *Superseded*). The review's four fixes (2026-12-16) are in: the rule ships in
> **shadow**, a key nobody wears cannot tell, one follow-up for every rematch path, and staff can count a leaver in. Follow-up 2026-12-16: shadow FREEZES stored
> holds (it no longer lets them go), and pairing / BaF-name moves use the same follow-up.

## The ask, verbatim (owner, Wed 2026-12-16)

*"for Black in a Flash marathon tracking, we're deeming black in a flash members by the member role correct? not just
in discord or not staff? if not lets change to that and make it a universal function so we only need to update it in
one place in the future"* — then *"someone has to have a member role to count as BaF"*.

## One function, one setting

| What | Where |
|---|---|
| The Member role list | ONE key, `role_audit_member_role_ids` (`membership.KEY`). `marathon_member_role_ids` is retired. |
| "Is this person a Member" | `black_bloc/membership.py`: `role_list` / `role_ids` (the key), `is_member(member, roles)`, `loaded(guild)`, `roster(guild, store)` → `Roster.standing(user_id)` = True (a Member, or the key is blank) · False (not a Member, or not in a loaded server) · None (cannot tell: member list not loaded). |
| Whether marathons act on it | `marathon_member_rule_mode`: `off` · `shadow` (**default**) · `on`. Read only by `marathon_announce.acting_roster` → `not_ours`. Pings and the role audit never read it. |
| Readers | marathons (`marathon_announce.not_ours`, while the mode is `on`), `pings_members` (`pings_member_only`), the role audit (`role_audit.skip_reason`, `role_audit_act.rule_for` / `refused`, `role_audit_rules`, `api/tools/role_audit.refusal_now`). |

**Why that key:** it already had seven readers (pings, the audit, the API) against the marathon key's two, and it is
the one the role audit's seed had already filled from the marathon key on 2026-11-29 — keeping it means pings and the
audit read exactly what they read before. The migration only touches marathons.

**Schema 115** (`storage/db.py:_fold_the_member_roles`, run at boot before settings load, once, for a file below 115):
per guild, the canonical key keeps its roles in order and gains any role only the marathon key listed (the union); a
blank or missing canonical key takes the marathon key's roles; the marathon key's row is deleted. Measured live
2026-12-16 (conductor, before this build): both keys held the same one role, so the union changes nothing there.

## The marathon rule

| Who | BaF in marathons? |
|---|---|
| `marathon_member_rule_mode` is `off` | the rule holds nobody; every hold it stored is let go |
| `marathon_member_rule_mode` is `shadow` | **frozen**: a stored hold stands while the person is still not a Member, and nobody new is held (shadow lists who `on` would hold — below) |
| Member key blank | the rule is OFF — nobody is left out by it (never "everyone") |
| Member key set, but no human wears any of its roles (a deleted or mistyped role id, or a role nobody has) | **unchanged** — treated like an unloaded list, logged once as a warning (`membership.roster`) |
| in the server, wears a Member role | yes, unless an opt-out role (not excused) leaves them out |
| in the server, wears no Member role (timed role or not) | **no** |
| matched or paired but no longer in the server (member list loaded) | **no** |
| member list NOT loaded (`guild.chunked` false, or `guild.unavailable`) | **unchanged**: whoever was stored held stays held, whoever was BaF stays BaF |
| has a `marathon_baf_overrides` row (*Count as BaF anyway*) | yes — staff final say wins over everything, someone who has left included (the route accepts a leaver a run or a pairing names; a stranger's id is refused, `not_a_member`) |
| a generic BaF name (`marathon_baf_names`, stand-in id `-row_id`) | yes — no member needed |

It lives in the ONE computation: `marathon_announce.not_ours` returns a `NotOurs` — a frozenset of the people in the
server left out (opt-out holders + non-Members, less overrides; what the Members page lists) that also carries the
`Roster`, so `NotOurs.holds(user_id, was_held)` gives the POSITIVE answer for anyone, someone who has left included.
`marathon.match_people` asks `holds` (through `left_out_by`), passing whether the stored person already carried
`not_ours_id`, which is how an unloaded list keeps each stored answer. Every consumer of `cogs/content/marathon.not_ours_of`
inherits it: the rematch, Hotfix (`marathon_feeds.people_on_blocks`), `baf_runs._matcher`, the Members page's Opted
out list (`api/tools/optouts.marathon_chips`, which lists only people in the server, and of those only opt-out holders
and people a marathon matched or pairs — not every guest who has never been on a schedule).

The opt-out role and its excuse (`marathon_optout_except_role_ids`) are applied first, inside the same computation
(checklist 54). The words: an opt-out holder reads `marathon_not_baf_role_word`; anyone else held (not a Member, or
gone) reads `marathon_not_baf_member_word`, `{role}` = the first Member role in stored order.

## The mode — off, shadow, on (review fix 1)

The live server already has the Member key set, so the rule as first built would have taken posts down at the first
ready after deploy with nobody having seen the list. The house rule for enforcement changes is off → shadow → on, so:

| Mode | What happens in marathons |
|---|---|
| `off` | The Member rule does nothing. The opt-out role and its excuse apply as before. |
| `shadow` (default) | **Frozen.** The Member rule changes nobody: a stored hold stays exactly as stored (`NotOurs.frozen`: held while still not a Member — the same carry-forward as an unloaded member list), nobody new is held, and no post, pin, event or reminder moves because of it. Staff *Count as BaF anyway* and the opt-out role act as on `main`. `GET /api/marathons/member-rule` lists who `on` **would** leave out (`left_out`), with `held_now` for whoever a run already holds today, plus `mode`; the log gets one `marathon.would_hold_out` row (`members`, `new` = not held today, `names`) each time that list changes — the last row is the memory, so a restart does not repeat it. |
| `on` | The rule as described above. |

Changing the mode goes through the same path as a key change (`roles_changed` → `role_rematch`, with its
`role_opted_out` / `role_opted_in` rows). To `on`: the rule is applied. To `shadow`: nothing moves (frozen). To `off`:
everyone held only by the Member rule is let back and their posts follow; anyone an opt-out role holds stays held. A
highlight staff took down by hand (the person's opt-out) comes back under no mode change.

**First boot after deploy, in shadow** (the live server had 22 people held by the RETIRED timed rule, measured
2026-12-16 by the conductor): those holds carry the same `not_ours_id` / "role" marks, and each of the 22 wears no
Member role, so the frozen rule keeps every one held — no post, pin or row changes for them, no `role_opted_*` row; one
`marathon.would_hold_out` row lists them (with `new` empty for them). ⚠️ A stored hold cannot say which rule made it:
in shadow, someone held by an opt-out role who takes that role off stays held while they wear no Member role (on
`main` they would be let back); once they wear a Member role they are let back.

## Re-match

All rematches the rules cause go through ONE follow-up, `cogs/content/marathon_announce.rule_rematch`: before/after
`ours_and_held`, `followed()` on the people a rule moved (`held ^ now_held`; outside a schedule read, when anyone moved,
also whoever stopped or started being BaF on it, so a pairing that hands a run to a held person takes their highlight
down), the `role_opted_out` / `role_opted_in` row, and, in shadow, the would-hold row. A schedule read follows only
`held ^ now_held`, so it cannot put back a highlight staff took down by hand for someone the rules did not move.
`role_rematch` (every marathon ahead), a schedule read's `apply()` (`read=True`) and the staff moves' `rematched`
(pairing, unpairing, a pairing's Twitch login, marking or unmarking a BaF name; `locked=True`) all call it. The first
read of a new schedule logs its holds once, as `role_opted_out`.

| Change | What runs |
|---|---|
| the Member key set or cleared (site or `/settings`) | `store.on_change(membership.KEY)` → `roles_changed` → `role_rematch` |
| `marathon_member_rule_mode` changed | `store.on_change` → `roles_changed` → `role_rematch` |
| a schedule read (tick or *Read now*) | `apply` → `rule_rematch(read=True)` — a hold or release found here is followed and logged like any other |
| pair, unpair, a pairing's Twitch login, mark or unmark a BaF name | `cogs/content/marathon.rematched` → `rule_rematch(locked=True)` |
| a person puts on or takes off a Member role | `on_member_update` → `member_roles_changed` → `member_rule_flipped` → `role_rematch`; nothing when their Member standing did not flip, nothing for someone with an override |
| a Member leaves the server | `on_member_remove` → `member_left` → `role_rematch` (not for someone with an override; a non-Member leaving changes nothing) |
| the bot is ready (boot, deploy, reconnect) | `on_ready` → `members_loaded` → `role_rematch` for every guild whose key is set and whose member list is loaded — this is what applies the rule on deploy, with the public posts following. A guild whose list is NOT loaded yet (discord.py can send ready after a chunk timeout) is remembered (`cog.member_rule_waiting`) and the first tick that finds it loaded runs the same `members_loaded` |
| a schedule read while the member list is not loaded | `_merged_people` carries each stored `not_ours_id` (`carried`), so the read's rematch keeps every stored answer |
| a role joins or leaves the timed list | nothing any more (the timed list is not read by marathons) |

## The preview — `GET /api/marathons/member-rule`

Read even while the key is blank: `member_role_ids` (stored order), `on`, `mode`, `loaded`, and `people` — everyone a run of an
active marathon matched or holds out, everyone a pairing names, and everyone staff count as BaF anyway — each with
`user_id`, `username` (null when not in the server), `member_name`, `in_server` (null while the list is not loaded),
`has_member_role`, `matched`, `paired`, `override`, `left_out` — whether the rule leaves them out with the mode `on`,
so in shadow it is "would be left out" — and `held_now` (a run of an active marathon holds them out today, by any rule). There is no site page for it; the conductor reads it
with the operator token.

## Known edges (not fixed)

- Hotfix tracking and the runs import match fresh schedule people with no stored answer, so with the member list not
  loaded they treat a non-Member as BaF for that read (the old behaviour), never the reverse.
- People held out by this rule reuse the `marathon.role_opted_out` / `role_opted_in` log kinds and `not_ours = "role"`.
- A deleted Member role left in the key is not pruned (no `on_guild_role_delete` prunes `roles` keys anywhere). Since
  review fix 2 that is harmless while another listed role is worn; if none is, the rule cannot tell and removes nobody.
- A paired or linked BOT that wears no Member role is held out (`Roster` counts a bot wearing a Member role as a
  Member; `non_members` never lists bots).
- Every Member-role gain or loss, and every Member leaving, runs a full `role_rematch` of every active marathon.
- A rollback to a release before schema 115 reads no `marathon_member_role_ids` (the row is deleted), so the old timed
  rule is OFF there — the less exclusive state.

## Superseded — the timed-role rule (2026-11-24 → 2026-12-16)

~~With `marathon_member_role_ids` set, a timed-role holder wearing none of those roles is not BaF; someone with no timed
role is not affected; a timed-list change rematches while the key is set (`left_by_member_rule`, `member_rule_timed`,
`timed_list_changed`).~~ Reversed 2026-12-16 by the owner's *"someone has to have a member role to count as BaF"*
(branch `member-role-universal`): the timed role was a proxy for "not really one of us", and it let every non-Member
with no timed role through.
