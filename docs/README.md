# Black Bloc — docs map

> **Audience:** Claude sessions first, the owner second. **Status:** TRACKED
> — `docs/` is in git and pushed (owner, 2026-08-31: "actually lets keep it
> tracked", commit `1eb8870`, which also dropped `docs/` from `.gitignore`).
> This retires the 2026-08-26 local-only rule, under which the tree was
> gitignored and purged from GitHub history. ⚠️ A clone now carries this tree,
> so: **secret NAMES only, never values.** See `access/RECOVERY.md`.
> Last verified: **2026-10-25 12:1x - seven dated lines (v235 to v255), the mode table and the counts**, at the owner's *"update all docs, dates look good"*: the bot is at **v255** (release `adc2cb7c`, 2026-10-23 17:20; [`deploys.log`](deploys.log) **254** lines by `grep -c .`); keys **1253** read live 12:0x; every `*_mode` read live 12:0x and the table re-written from that read; schema **100** (`storage/db.py:SCHEMA_VERSION`); measured `ls docs/info/*.md` **190**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **29**. ⚠️ NOT re-checked: the tree paragraph's older counts, every dated line before v235, anything in Discord or a browser. Before that, **2026-10-18 09:5x - seven dated lines (v228 to v234) and the counts**, at the owner's *"Update all docs"*: the bot is at **v234** (release `9505afe1`; [`deploys.log`](deploys.log) **233** lines by `grep -c .`); keys **1220** read live; modes read live and unchanged from the table below except that it does not list `brackets_mode`, `raidtrain_mode` and `structure_backup_mode` (all shadow) or `rolemenu_mode` and `minutes_mode` (off); measured `ls docs/info/*.md` **181**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **27**. ⚠️ NOT re-checked: the mode table's prose. Before that, **2026-10-10 15:3x - the whole mode table, the dated lines and the four counts**, at the owner's *"update all docs"* after v227: modes read live through the operator token 15:2x (`posts_mode` on, `frontdoor_mode` on, `points_mode` shadow, `sticky_mode` shadow, `honeypot_mode` shadow, `automod_mode` shadow, `pb_feed_mode` off, `golive_mode` / `poll_mode` / `birthday_mode` / `tempvoice_mode` / `marathon_mode` on); measured `ls docs/info/*.md` **177**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **27**, `grep -c . docs/deploys.log` **226** (v227 is the last line). ⚠️ **NOT re-checked:** the tree paragraph's other counts, schema and key counts (still 93 / 1184 by the v221 import), every older dated line. Before that, **2026-10-10 14:5x - one dated line only**, at the v226 ritual: `grep -c . docs/deploys.log` **225** (v226 is the last line); nothing else re-checked. Before that, **2026-10-10 14:3x - one dated line only**, at the v225 ritual: **224**; nothing else re-checked. Before that, **2026-10-10 13:4x - one dated line only**, at the v224 ritual: **223**; nothing else re-checked. Before that, **2026-10-10 12:5x - one dated line only**, at the v223 ritual: **222**; nothing else re-checked. Before that, **2026-10-10 12:4x - one dated line only**, at the v222 ritual: `grep -c . docs/deploys.log` **221**; nothing else re-checked. Before that, **2026-10-10 09:1x - the shadow row of the mode table and one dated line only**, at the #post-test rename: measured `ls docs/info/*.md` **176**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **27**, `grep -c . docs/deploys.log` **220** (still v221). ⚠️ **NOT re-checked:** every other row and figure. Before that, **2026-10-09 22:1x - the bot's version and four counts only**, at the v220 + v221 docs ritual: the bot is at **v221** (deployed 2026-10-09 21:58 Phoenix, release commit `c045acbc`, whose site footer reads **"Release 4a7c1f3a"** - see the deploy.md gotcha; v220 at 21:46, `386966bd`; [`deploys.log`](deploys.log) is the authority, **220** lines by `grep -c .`). Measured: `ls docs/info/*.md` **175**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **27**. Schema **93**, registry keys **1184**. Two dated lines added under *Where the bot stands* and the shadow row of the mode table. ⚠️ **NOT re-checked:** every other row of that block's mode table and every other figure; the sticky leaderboard and `/pb` Settings were exercised live by the conductor in shadow, the re-post cadence on real chatter was not.
> Before that, **2026-10-09 19:3x - the bot's version and four counts only**, at the v219 docs ritual: the bot is at **v219** (deployed 2026-10-09 19:24 Phoenix, release commit `3b7f65a1`; [`deploys.log`](deploys.log) is the authority, **218** lines by `grep -c .`). Measured: `ls docs/info/*.md` **175**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **27**. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** every other row of that block's mode table and every other figure; the live Leaderboard page and settings page were looked at by the conductor, Discord was not met. Before that: **2026-10-09 - the site page count only**, on branch `points-site` (merging `main` `8356bd0e`): `ls site/public/*.html` **27** (new: `leaderboard.html`, the BaF point system's layer 3, NOT merged, NOT deployed). Nothing else re-checked.
> Before that, **2026-10-09 18:4x — the bot's version and four counts only**, at the v218 docs ritual: the bot is at **v218** (deployed 2026-10-09 18:27 Phoenix, release commit `a41cb3d3`; [`deploys.log`](deploys.log) is the authority, **217** lines by `grep -c .`). Measured: `ls docs/info/*.md` **175**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **26**. One dated line added under *Where the bot stands* and the `shadow` row of its mode table now names `points_mode`. ⚠️ **NOT re-checked:** every other row of that table and every other figure; Discord was met by hand for the point system's layer 2 (submit, ticket, approve, remove; Reject, a non-staff verifier, the real channel post and the member DM were not).
> Before that, **2026-10-09 17:1x — the bot's version and four counts only**, at the v217 docs ritual: the bot is at **v217** (deployed 2026-10-09 17:05 Phoenix, release commit `729666dc`; [`deploys.log`](deploys.log) is the authority, **216** lines by `grep -c .`). Measured: `ls docs/info/*.md` **175**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **26**. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure; Discord was met only through the bot's action log (the Fastest Furs first tick).
> Before that, **2026-10-09 12:3x — the bot's version and four counts only**, at the v216 docs ritual: the bot is at **v216** (deployed 2026-10-09 12:13 Phoenix, release commit `fc7211c4`; [`deploys.log`](deploys.log) is the authority, **215** lines by `grep -c .`). Measured: `ls docs/info/*.md` **174** (new: `therun-research-2026-10-09.md`), `ls docs/access/*.md` **13**, `ls site/public/*.html` **26**. Two dated lines added under *Where the bot stands* and one row (the PB feed, now off) added to its mode table. ⚠️ **NOT re-checked:** every other row of that table and every other figure; Discord was met by hand only for the Reply-form proof recorded in the v216 line.
> Before that, **2026-10-09 07:1x — the bot's version and four counts only**, at the v215 docs ritual: the bot is at **v215** (deployed 2026-10-09 07:09 Phoenix, release commit `3f18d7a6`; [`deploys.log`](deploys.log) is the authority, **214** lines by `grep -c .`). Measured: `ls docs/info/*.md` **173**, `ls docs/access/*.md` **13**, `ls site/public/*.html` **26**. One dated line added under *Where the bot stands* (the v203 to v214 lines were not added at their own rituals). ⚠️ **NOT re-checked:** that block's mode table and every other figure; Discord was met by hand only for the `/poll` New poll form.
> Before that, **2026-10-04 18:3x — the bot's version and four counts only**, at the v202 docs ritual (v195 to v202): the bot is at **v202** (deployed 2026-10-04 09:10 Phoenix, release commit `37d8a6ec`; [`deploys.log`](deploys.log) is the authority, **201** lines by `grep -c .`). Measured: `ls docs/info/*.md` **164**, `ls docs/access/*.md` **12**, `ls site/public/*.html` **23**. Eight dated lines added under *Where the bot stands*, each taken from that version's `deploys.log` line. ⚠️ **NOT re-checked:** that block's mode table and every other figure; nothing met a browser or Discord.
> Before that, **2026-09-26 13:4x — the bot's version and three counts only**, at the v173 docs ritual: the bot is at **v173** (deployed 2026-09-26 13:35 Phoenix, release commit `5a66acd2`; [`deploys.log`](deploys.log) is the authority, **172** lines by `grep -c .`). `ls docs/info/*.md` now **130** (four new today: the marathon orgs research and the horaro-events, Fastest Furs and Lady Arcaders designs), `ls docs/access/*.md` still **12**, the site **22** pages. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure; nothing met Discord by hand.
> Before that, **2026-09-26 08:5x — the bot's version and three counts only**, at the v172 docs ritual: the bot is at **v172** (deployed 2026-09-26 08:50 Phoenix, release commit `4b6ce946`; [`deploys.log`](deploys.log) is the authority, **171** lines by `grep -c .`). `ls docs/info/*.md` still **126**, `ls docs/access/*.md` still **12**, the site **22** pages. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure; nothing met a browser or Discord.
> Before that, **2026-09-25 22:3x — the bot's version and three counts only**, at the v171 docs ritual: the bot is at **v171** (deployed 2026-09-25 22:29 Phoenix, release commit `329ea08e`; [`deploys.log`](deploys.log) is the authority, **170** lines by `grep -c .`). `ls docs/info/*.md` still **126**, `ls docs/access/*.md` still **12**, the site **22** pages. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure; the v167–v170 lines below were written at their own rituals; nothing met a browser or Discord.
> Before that, **2026-09-25 19:3x — the bot's version, four counts and one table cell only**, at the v166 docs ritual: the bot is at **v166** (deployed 2026-09-25 19:30 Phoenix, release commit `b06d4f1d`; [`deploys.log`](deploys.log) is the authority, **165** lines by `grep -c .`). `ls docs/info/*.md` now **126** (six new today: marathon-ux, shadow-home-per-feature, marathon-people, event-drawer, marathon-drawer-lite designs and the guides audit), `ls docs/access/*.md` still **12**, the site **22** pages (`ls site/public/*.html`). One dated line added under *Where the bot stands*; the mode table's `shadow` row now names the v166 rehearsal homes (the three keys the conductor set and read back at 19:3x — NOT re-read here). ⚠️ **NOT re-checked:** the rest of that block's mode table and every other figure (the tree paragraph's counts included); nothing met a browser or Discord.
> Before that, **2026-09-25 16:2x — the bot's version and four counts only**, at the v165 docs ritual: the bot is at **v165** (deployed 2026-09-25 16:15 Phoenix, release commit `2351311a`; [`deploys.log`](deploys.log) is the authority, **164** lines by `grep -c .`). `ls docs/info/*.md` now **120** (three new: marathon feeds, marathon event modes, the Linux CI hang), `ls docs/access/*.md` still **12**, the site **22** pages (`ls site/public/*.html`). One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure (the tree paragraph's counts included); nothing met a browser or Discord.
> Before that, **2026-09-25 14:2x — the bot's version and three counts only**, at the v164 docs ritual: the bot is at **v164** (deployed 2026-09-25 14:16 Phoenix, release commit `7787b10c`; [`deploys.log`](deploys.log) is the authority, 163 lines). `ls docs/info/*.md` now **117** (the four 2026-09-25 designs: spotlight ping windows, marathon schedule, marathon next event, marathon events page), `ls docs/access/*.md` still **12**, the site **22** pages (`ls site/public/*.html`; `marathons.html` gone, `channels.html` off the nav but on disk). One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure (the tree paragraph's counts included); nothing met a browser.
> Before that, **2026-09-23 18:3x — the bot's version and two counts only**, at the v163 docs ritual: the bot is at **v163** (deployed 2026-09-23 18:32 Phoenix, release commit `8acfcde2`; [`deploys.log`](deploys.log) is the authority, 162 lines). `ls docs/info/*.md` still **113**, `ls docs/access/*.md` still **12**, the site **22** pages. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure; nothing met a browser.
> Before that, **2026-09-23 16:2x — the bot's version and two counts only**, at the v162 docs ritual: the bot is at **v162** (deployed 2026-09-23 16:20 Phoenix, release commit `4e6e4e4c`; [`deploys.log`](deploys.log) is the authority, 161 lines). `ls docs/info/*.md` now **113** (`chat-review-loop-design.md`), `ls docs/access/*.md` still **12**, the site **22** pages. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure; nothing met a browser.
> Before that, **2026-09-23 15:1x — the bot's version and two counts only**, at the v160 + v161 docs ritual: the bot is at **v161** (deployed 2026-09-23 15:03 Phoenix, release commit `c8d2403d`; v160 the `foldout` hotfix at 14:20, `d7cda292`; [`deploys.log`](deploys.log) is the authority, 160 lines). `ls docs/info/*.md` still **112**, `ls docs/access/*.md` still **12**, the site **22** pages. One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:** that block's mode table and every other figure; nothing met a browser.
> Before that, **2026-09-23 14:1x — the bot's version and two counts only**, at the v158 + v159 docs ritual: the bot is at
> **v159** (deployed 2026-09-23 14:07 Phoenix, release commit `c54f14a8`; v158 at 12:51, `3dec2518`; [`deploys.log`](deploys.log) is the
> authority, 158 lines). `ls docs/info/*.md` now **112**, `ls docs/access/*.md` still **12**, the site **22** pages
> (`ls site/public/*.html`, `channels.html` new). One dated line added under *Where the bot stands*. ⚠️ **NOT re-checked:**
> that block's mode table and every other figure; nothing met a browser.
> Before that, **2026-09-23 — one count only**, at the loose-ends docs pass: `ls docs/info/*.md` still **108**; one dated
> line added under *Where the bot stands* (its mode table NOT re-read). Before that, **2026-09-23 04:3x — the bot's version and two counts only**, at the v157 docs ritual: the bot is at **v157**
> (deployed 2026-09-23 04:21 Phoenix, release commit `e9ecd0d0`; [`deploys.log`](deploys.log) is the authority, 156 lines).
> `ls docs/info/*.md` now **108** (`panels-orphaned-click-design.md` landed with v157), `ls docs/access/*.md` still **12**.
> ⚠️ **NOT re-checked:** the *Where the bot stands* block and every other figure; nothing met a browser.
> Before that, **2026-09-22 21:2x — the bot's version only**, at the v156 docs ritual: the bot is at **v156**
> (deployed 2026-09-22 21:18 Phoenix, release commit `4fb69e00`; [`deploys.log`](deploys.log) is the authority).
> `ls docs/info/*.md` still **107**, `ls docs/access/*.md` still **12**. ⚠️ **NOT re-checked:** the *Where the bot
> stands* block and every other figure; nothing met live Discord or a browser.
> Before that, **2026-09-22 — ONE number only**, at the v155 docs ritual: `ls docs/info/*.md`
> returns **107** (106 beside the index; the tree paragraph below said 105, counted 2026-09-21,
> before `spotlight-dates-design.md` landed). `ls docs/access/*.md` still returns **12** (11 beside
> its index), unchanged. ⚠️ **NOT re-checked at that pass:** the *Where the bot stands* block below,
> whose live mode values are still the conductor's 2026-09-18 report and which states no figure that
> v155 moved; nothing in the pass met live Discord or a browser. The bot itself is at **v155**
> (deployed 2026-09-22 13:35 Phoenix; [`deploys.log`](deploys.log) is the authority).
> Before that, **2026-09-19** — a docs-wide staleness pass after the TEST_MODE lift
> (owner: *"update all docs using opus and then im gonna swap"*), measured off `main`
> at `ffea17e`, which is **v141 LIVE**: `len(settings_store.KEY_TYPES)` (**277**),
> `storage/db.py:SCHEMA_VERSION` (**45**), `len(bot.COGS)` (**22**),
> `tests/test_bot.py:TOP_LEVEL_NOW` (**32**), `settings_store.namespace_of` over
> `KEY_TYPES` (**25** groups), `settings_store.FEATURES == logkinds.FEATURES`
> (**21**), `docs/deploys.log` (**140** lines, last = v141), `git ls-files docs`
> (**119** files), `ls docs/info/*.md` (**89** beside the index — this page said 88),
> `ls docs/access/*.md` (**11** beside the index — this page said 10),
> `ls site/public/*.html` (**20**). ⚠️ **NOT checked:** `pytest` was **not** run (the
> test figure below is the v141 deploy gate's, off `deploys.log`); `node
> site/mock/check.mjs` was **not** run (it needs a mock listening); nothing met live
> Discord, no browser rendered a page, and `python -m black_bloc` was not booted.
> Before that, **2026-09-11 08:32** — a docs-wide staleness pass (owner: "Update
> all docs"), re-measured off `main` at `1d090e5`, which is **v108 LIVE** (merge
> `73e2e44` of `where-smart`, deployed 2026-09-11 00:37): `pytest -n auto`
> (**5,546 passed**, 40 s), `SCHEMA_VERSION` (**34**), `len(settings_store.KEY_TYPES)`
> (**202** registry keys), `bot.py:COGS` (**19 cogs**), the command tree built the way
> `tests/test_bot.py` does (**29** top-level commands, **29** leaves, **zero**
> `app_commands.Group`s left), `site/mock/contract.json` (**17 pages / 150 routes /
> 115 action kinds**), `docs/deploys.log` (**107 lines**, last = v108),
> `git ls-files docs` (**94 files**), `ls site/public/*.html` (**17**).
> ⚠️ **NOT checked:** anything against the live bot or the live dashboard **in a
> browser**; no Discord button was pressed and `python -m black_bloc` was not booted
> (a worktree holds no token); the mock's *live* check (`node site/mock/check.mjs`
> needs `site/mock/server.mjs` running — the 17/150 figures were read out of
> `contract.json`, which is what both halves read); `info/code-notes.md`'s `path:line`
> keys; the `archive/` dumps' contents; and the per-item wording of
> `info/review-checklist.md`. Before that,
> **2026-09-02** — re-measured on the Phase 15 (F14) branch,
> which was then NOT merged and NOT deployed: `pytest` (**2714 tests**),
> `node site/mock/check.mjs` (**17 pages / 111 routes**),
> `ruff check black_bloc tests site` (clean), `SCHEMA_VERSION` (**21**),
> `bot.py:COGS` (**15 cogs**, **37** top-level slash commands). Before that,
> 2026-08-31 — a docs-wide staleness audit measured against
> the repo: `git log` / `deploys.log` (37 deploys, last `8036918` at 2026-08-27
> 20:15), `pytest --co` (**2158 tests**), `node site/mock/check.mjs` (**17
> pages / 89 routes**), `SCHEMA_VERSION` (**16**), `bot.py:COGS` (**14 cogs**).
>
> 📐 **The rules for this tree — filing, formatting, when to move things — live
> in [`DOCS_STANDARD.md`](DOCS_STANDARD.md) (§9 is the only project-specific
> part).** Read once; do not restate elsewhere.

**What this project is:** *Black Bloc*, a Discord **moderation and content**
bot. Python 3.12 + `discord.py` (gateway bot, one always-on process), SQLite
for state, and a FastAPI companion that serves both the API and the dashboard
from **one** hostname — https://blackbloc.heygabi.ai (`API_ENABLED=true` in
`fly.toml`; it was "optional, off by default" until Phase 8a). Separate from the
estate's other bot (GABI, in `catalog-platform`, which is a Cloudflare Worker
using the HTTP-interactions model — a different animal; see `info/hosting.md`
for why).

---

## The tree

| File | Question it answers | Read when |
|---|---|---|
| [`TODO.md`](TODO.md) | What is active, blocked, or waiting on the owner? | **Every session, first** |
| [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md) | Is this wrong on purpose? | **Before fixing anything** |
| [`DONE.md`](DONE.md) | Was this solved before, and why that way? | When something feels familiar |
| [`access/`](access/README.md) | How do I run / deploy / reach / recover it? | Operating it |
| [`info/`](info/README.md) | How does it work, and why built this way? | Changing it |
| [`archive/`](archive/README.md) | What did this look like before? | Rarely |
| [`DOCS_STANDARD.md`](DOCS_STANDARD.md) | What shape must this tree keep? | Before adding a doc |
| [`deploys.log`](deploys.log) | What is live, and when did it ship? | Before any deploy or rollback |

⚠️ **Everything under `docs/` is reachable from this table.** The eight rows above
are the *whole* top level (nothing else may live there — `DOCS_STANDARD.md` §1).
The individual files in `access/` (**11** beside its index) and `info/` (**106**
beside its index — re-counted **2026-09-22** at the v155 ritual, `ls docs/info/*.md` returns 107 including the index; it was 105 on 2026-09-21 at the v151 ritual, before `spotlight-dates-design.md` landed, and 89 on 2026-09-19. `access/` is unchanged at 11. The `mock-direction-a/` folder is beside them)
are listed by their own indexes, [`access/README.md`](access/README.md) and
[`info/README.md`](info/README.md), not here — this page does not duplicate an
index (§7). `archive/` holds the retired docs and the one-off `current-bots/`
dumps, indexed by [`archive/README.md`](archive/README.md).

## Where the bot stands right now (2026-09-19)

**2026-10-10 09:1x:** the rehearsal channel `#welcome-test` (`1550284332365783091`) is now **#post-test**; `frontdoor_`, `posts_`, `points_` and `sticky_shadow_channel_id` point there (the last two set this morning), `shadow_channel_id` stays `#blackbloc-logs`; the pinned leaderboard rehearsal copy lives in #post-test. No deploy.

**2026-12-02 21:56:** v282 live - holders of the raid-train organizer role may change a train's slot count too (owner: *"Yes, include them"*); the gate is staff, organizers or the train's starter. NOT verified in Discord. [`TODO.md`](TODO.md) Session 2026-12-01.

**2026-12-01 18:15:** v281 live - **a running raid train can be resized too** (owner: *"Live too"*): organizers fill or empty its hours that have not ended, a started hour cannot be removed; keys **1698**. NOT verified in Discord or a browser. [`TODO.md`](TODO.md) Session 2026-12-01.

**2026-12-01 17:01:** v280 live - **a raid train's slot count can be changed after it is made** while it is open or locked: *Change the slot count…* on the `/raidtrain` card for staff or the train's starter, a staff editor on `raidtrain.html`; keys **1696**, no schema change. NOT verified in Discord or a browser; a running train follows (owner: *"Live too"*). [`TODO.md`](TODO.md) Session 2026-12-01.

**2026-11-29 11:10:** v279 live - **the role audit, part 2**: the audit's Member and Staff keys seeded at boot (measured live), `/roleaudit rules:True`, the over-25 site nudge, the Members page *Role audit* view (`members.html#audit`), schema 112. NOT verified in Discord; owner sign-off open.

**2026-11-29 10:30:** v278 live - **the no-Member role audit, core + Discord** (`/roleaudit`, schema 111, registry 1680 keys, by `deploy.yml`); lists nobody until `role_audit_member_role_ids` is set; part 2 (seed, rules command, site page) in flight on `role-audit-site`. Design: [`info/role-audit-design.md`](info/role-audit-design.md). NOT verified in Discord.

**2026-11-25 00:17:** v277 live - **the member rule**: a timed-role holder without the Member role is not BaF in marathons (`marathon_member_role_ids`, on since 00:18; 13 people left out, none were BaF); 12 people linked as BaF on Back to Black 2027 (37) and AGDQ 2027 (6); keys **1621**. Not seen in Discord or a browser. [`TODO.md`](TODO.md) Session 2026-11-24.

**2026-11-14 13:43:** v276 live - **pick the event later**: a timed role given by hand can wait for an event (required rough date, protected from every event's end, reminders at days 0 / 7 / 13, off at day 14 with a staff notice pinging Leads and one-press Revert); **Waiting for an event** on `/rolemenu` and `rolemenus.html`; schema **110**, keys **1619**. Not yet seen in Discord. [`DONE.md`](DONE.md) 2026-11-14.

**2026-11-14 10:40:** v275 live - **timed roles per event**: one shared list of ten roles, events that overlap, the end takes a timed role from everyone not assigned on another open event, by-hand adds asked about in `#bot-control`, bulk giving three ways; `/rolemenu` and `rolemenus.html` read *Timed roles*; schema **109**, keys **1569**. Not yet seen in Discord. [`DONE.md`](DONE.md) 2026-11-14.

**2026-11-13 22:35:** v274 live - the staff guide `rolemenu-post` now reads *Give out temporary roles* (live copy replaced at the owner's word); `role_menu_channel_id` retired; keys **1469**. The owner asked the same hour for the control to be turned round into timed roles per event - design questions in [`TODO.md`](TODO.md). [`DONE.md`](DONE.md) 2026-11-13.

**2026-11-13 15:40:** v273 live - pings keeps no role-menu rows; a menu holding a `/pings` role is refused an end in words (owner Q2); the seven old self-pick menus were deleted at the owner's word (0 role menus live); keys 1470. [`DONE.md`](DONE.md) 2026-11-13.

**2026-11-13 14:43:** v272 live - request #17 complete: `/rolemenu` is the permanent staff control for temporary roles (Set the end, End it now, the earlier-end hold), member self-pick retired, the Role menus page reworked; schema **108**, keys 1469. Seen live in a browser; not verified in Discord. [`DONE.md`](DONE.md) 2026-11-13.

**2026-11-13 12:50:** v271 live - request #17 dispatch 1a of 3: a role menu carries its own end (schema **107**, the end pass, the marathon hooks; keys 1426). Nothing sets an end yet. [`DONE.md`](DONE.md) 2026-11-13.

**2026-11-13 12:03:** v270 live - a couch is not a runner (request #16): a matched commentator is listed everywhere and posted nowhere while `marathon_couch_announcements` is off; keys 1416. Verified through the operator token; not verified: Discord or a browser. [`DONE.md`](DONE.md) 2026-11-13.

**2026-11-11 23:54:** v269 live - a running poll names no winner (the mark, the tie line and the site's green bar only once a poll is closed); it also carries the v268 that `deploy.yml` shipped from GitHub on 2026-11-08 (page view roles, own pieces). The v256 to v268 lines were not added here; [`deploys.log`](deploys.log) has them. Not verified: Discord or a browser.

**2026-10-23 17:20:** v255 live - the weekly questions Queue shows a *Goes up* column - when each queued question posts as things stand (projected on every read, never stored). **Signed off by the owner 2026-10-25 11:36: *"dates look good"*.** Live dates Mon Oct 26 -> Mon Dec 28, 9:00 AM Phoenix.

**2026-10-23 10:53:** v254 live - a sign-in returns to the page and section it started from (Yatogaminl's deep links all landed on Overview). Proven by a real round trip in the owner's Chrome.

**2026-10-20 07:36-12:20:** v247-v253 live - the BaF runs database finished for request #13: genre + genre families, word search on `/runs`, the renamed-run fold, a developer per game (schema **100**), a 500-row demo at `runs.html#demo` with pages of 100, long tables fit the window. Keys 1253. Request #13 is *ready to check* on the owner's sign-off; see [`DONE.md`](DONE.md) 2026-10-20.

**2026-10-19 23:32 - 2026-10-20 04:25:** v241-v246 live - the switch proposal sheet, six builds: Post to test for weekly questions; ONE `posts_mode`; ONE test channel; shadow worded *test*; ONE per-person opt-out table `person_optouts`; Upcoming/Live now blocks only while their feature is on. See [`DONE.md`](DONE.md) 2026-10-20.

**2026-10-19 22:45:** v240 live - the BaF runs database (`runs.html`, `/runs`) for request #13.

**2026-10-19 17:19-18:42:** v237-v239 live - weekly questions: a bot-owned queue posted at a set day + time, then moved into the Posts page (`posts.html#sect-questions`), then This-week fixes and an override.

**2026-10-18 16:24-16:38:** v235-v236 live - opted-out roles (GDQ `Staff`) + a global opt-out list; every roles/channels setting picks with chips you can x out.

**2026-10-14 19:16:** v234 live - Next rank also gives the way into the top `points_top_n` when it is a second climb (the owner's Q4 answer); keys 1220. Not verified live: a press in Discord (`points_mode` is shadow).

**2026-10-14 14:45:** v233 live - the untracked alert names each BaF person and their part (*running* / *hosting*), without pinging them.

**2026-10-14 12:01:** v232 live - the untracked alert: a found, untracked marathon with a BaF runner or host gets one reply in its inbox thread mentioning Aunties / Uncles once it is within 36 hours. **Seen live 2026-10-15 11:00Z** (Hidden Heroes).

**2026-10-12 22:51:** v231 live - the stale archive: 3 failed reads in a row and 24 hours unreadable archives a marathon; a feed that lists it again gets one trial read. **Seen live 2026-10-15 04:25Z** (InfernaLAN).

**2026-10-10 22:02:** v230 live - move damping: a far-off run's move must read the same 4 times before anything public follows. **Seen live** (26 held moves by 2026-10-18).

**2026-10-10 18:14:** v229 live - *Set start…* and *Shift the day…* on the Marathon tracker's Edit… panel and the thread controls. Not verified live: no press yet.

**2026-10-10 17:58:** v228 live - a tracked marathon's log rows go to their own thread under `#blackbloc-logs`.

**2026-10-10 15:27:** v227 live - a mode flip never posts a real sticky copy: a copy the mode takes down leaves the sticky *waiting* until Post it / Resume / Pin the leaderboard here (owner: *"i only want that to happen once i say post for the first time"*), `22e6f0b8`. **Today's modes (owner, 15:1x):** `posts_mode` ON, `frontdoor_mode` ON, `points_mode` on then back to shadow after the sticky auto-posted. Welcome and rules waits for its first Post it. [`deploys.log`](deploys.log) v227; the open items are in [`TODO.md`](TODO.md) ▸ Session 2026-10-10.

**2026-10-10 12:35:** v222 live (POST TO TEST: a **Post to test** button on the Posts drawer and the `/posts` card sends a copy of a post to `#post-test` whatever `posts_mode` says above off - edited in place on a second press, taken down by the next real Post it / Update; a sticky's post gets one plain copy; hidden while posts are shadow; route `/api/posts/{slug}/rehearse`, routes 363, no key, no schema). Verified: gate + boot clean, release.json reads v222. Not verified: anything in Discord or a browser - posts are still shadow. [`deploys.log`](deploys.log) v222. **12:48:** v223 live - the sentence under the Post to test button dropped on the owner's word (no explaining blurbs), `ff4b86c5`; nothing else changed. [`deploys.log`](deploys.log) v223. **13:37:** v224 live - the speedrun.com… button leaves `/pb` while `pb_feed_mode` is off (owner's word; back by itself at shadow / on), `92b10511`. [`deploys.log`](deploys.log) v224; [`DONE.md`](DONE.md) 2026-10-10 v224. **14:33:** v225 live - a rehearsing sticky counts the talk where its copy sits, so the leaderboard moves in `#post-test` (it never had: the Desk watched only the real channel), `04aa8955`; live move not yet seen. [`deploys.log`](deploys.log) v225. **14:48:** v226 live - the sticky move is measured from the last posted message, boots included (`Desk.catch_up` reads the history after each copy at `on_ready`), `35ba4e94`; PROVED on its own boot: the leaderboard copy in `#post-test` moved at 21:48:50Z, `reposts` 1. [`deploys.log`](deploys.log) v226; [`DONE.md`](DONE.md) 2026-10-10 v225 + v226.

**2026-10-09 21:58:** v221 live (THE STICKY LEADERBOARD: the `leaderboard` post block drawn in the welcome-post embed box, a sticky can carry a post (`sticky_messages.post_id`, schema 92 -> 93), every copy pinned with the notice removed, the quieter rule for EVERY sticky - `sticky_quiet_seconds` 300, `sticky_max_buried_minutes` 60 - and `/pb` > Settings...; keys 1179 -> 1184, routes 362). Verified live in shadow: Pin the leaderboard here, a run approved from the site edited the pinned copy in place. Not verified: the re-post cadence on real chatter. ⚠️ The release is labelled `4a7c1f3a` (not v221) because the v220 deploys.log line was still a skeleton at deploy time; the footer shows that label until the next deploy. [`DONE.md`](DONE.md) 2026-10-09 v221.

**2026-10-09 21:46:** v220 live (a marathon tracked while a BaF run is already LIVE posts that run's highlight and thread shout on the first tick, once; `marathon_late_track_shout_minutes` 180; keys 1179). Not verified live: no late-tracked live run existed yet. [`DONE.md`](DONE.md) 2026-10-09 v220.

**2026-10-09 19:24:** v219 live (layer 3 of the BaF point system, which completes it - the Leaderboard page https://blackbloc.heygabi.ai/leaderboard.html: the board by speedpoints or XP, Full board, Submit a run, Your runs, Pending for staff and the verifier, Runs, a Bounties editor, Settings folded; the contract has **27** pages; plus a site-wide fix: a multi-line word key is now drawn as a textarea on the Settings page instead of a one-line input, so a fresh load no longer shows false pending changes and saving no longer flattens line breaks; `points_mode` still shadow). Verified live by the conductor: the page renders empty-state and the Settings page has no pending-change bar; NOT verified: any move on the live page (no runs exist), a real phone. See [`DONE.md`](DONE.md) 2026-10-09 (point system, v217 to v219) and [`TODO.md`](TODO.md).

**2026-10-09 18:27:** v218 live (layer 2 of the BaF point system: `/pb` is now the board - top N, By XP, Full board, Next rank, Submit a run, the speedrun.com panel one button down; a run goes through a modmail ticket (source `points`, silent on open) that staff or a verifier Approve / Reject, and an approval leaves a staff Take it off the board button; keys 1149 -> 1178, schema 92; `points_mode` shadow, so DMs and the top-N post go to the rehearsal home). Verified by hand in Discord: submit, ticket, approve, remove; Reject and a non-staff verifier not yet. KI-44 watches modmail's one-open-ticket rule. See [`DONE.md`](DONE.md) and [`TODO.md`](TODO.md) Session 2026-10-09.

**2026-10-09 17:05:** v217 live (Fastest Furs runs now follow the organisers' `actualDuration` and are polled every minute while live - the first tick re-timed 50 runs of marathon #7, run 36 moved 22:20:00 -> 21:27:42Z; plus layer 1 of the BaF point system: engine, storage, 14 routes under `/api/points`, 56 keys, posts nothing, `/pb` unchanged; schema 91 -> 92, keys 1149); a live Fastest Furs run announced on time is still unproven. See [`DONE.md`](DONE.md) 2026-10-09 v217 and [`TODO.md`](TODO.md) ▸ Session 2026-10-09.
**2026-10-09 12:1x:** `pb_feed_mode` set shadow -> **off** (owner, 12:0x PM: *"We turn off the speedrun.com api posting for now"*; read back `off` through the operator token) - nothing is looked at and nothing is posted; speedrun.com and The Run may be READ for data and link prefill, never auto-posted (owner Q9). See [`TODO.md`](TODO.md) ▸ Session 2026-10-09.
**2026-10-09 12:13:** v216 live (the modmail Reply form was refused by Discord when exactly one saved reply existed - a one-option RadioGroup; now a RadioGroup only for 2-10, a Select otherwise; same floor on polls' vote picker; `tests/test_modal_limits.py` counts options on every modal; review-checklist item 40; keys unchanged, schema 91); verified live in a real Discord client (Reply on a practice ticket opens with the saved-reply dropdown); see [`deploys.log`](deploys.log).
**2026-10-09 07:1x:** v215 live (the New poll form was refused by Discord for a label of 46 characters, so `/poll` ▸ Create had been broken since 2026-09-03; ten modal labels over the 45 cap shortened across polls, modmail, chat notes and events, guard test `tests/test_modal_limits.py` over every modal, keys and schema unchanged (schema 91); verified live: `/poll` ▸ Create ▸ Post it posted a native poll in #blackbloc-logs); see [`deploys.log`](deploys.log).
**2026-10-04 09:1x:** v202 live (hotfix: a show-day's first run cannot be confirmed by the stream earlier than `marathon_early_start_minutes` before its planned start, and an early start already taken is undone; schema 86, 737 keys); see [`deploys.log`](deploys.log).
**2026-10-04 06:5x:** v201 live (a live spotlight session whose title turns into a replay is downgraded after two looks and upgraded when the show returns; a replay tag in the title is certain; schema 86, 736 keys); see [`deploys.log`](deploys.log).
**2026-10-04 06:3x:** v200 live (no-blurbs sweep: the site's 22 subtitles and explanatory paragraphs removed, 64 files, no Python; schema 86, 732 keys); see [`deploys.log`](deploys.log).
**2026-10-04 03:3x:** v199 live (the Marathon tracker loses its subtitle and how-this-clock-works paragraph; two site files, no key, no schema; schema 86, 732 keys); see [`deploys.log`](deploys.log).
**2026-10-03 22:3x:** v198 live (the Marathon tracker at `/schedule.html#marathon-<id>`: read-only, staff sign-in, re-reads itself, Started now / Finished now; schema 86, 732 keys); see [`deploys.log`](deploys.log).
**2026-10-03 21:4x:** v197 live (a moved run's heads-up is edited in place, no second post, no second ping; schema 86, 730 keys); see [`deploys.log`](deploys.log).
**2026-10-03 21:3x:** v196 live (a Rename... button on the marathon drawer; the Twitch poll floor is 1 minute; the Hotfix organisers' viewer sheet lent as the source of per-run times and hosts; schema 85, 727 keys); see [`deploys.log`](deploys.log).
**2026-10-03 21:0x:** v195 live (a 7-minute setup buffer between Hotfix runs; the Marathon role on the public 15-minute heads-up; the machine raised to 512 MB; schema 84, 721 keys); see [`deploys.log`](deploys.log).
**2026-09-28 22:4x:** v194 live (runners and hosts share one set of controls — hosts always found, one BaF run/host events switch, one BaF announcements switch, per-person moves with a runs/hosts tag; 706 keys); see [`deploys.log`](deploys.log).
**2026-09-28 22:0x:** v193 live (Runner/Host Announcements per marathon, per-person opt-out, hosts announced per block at 24 h / 2 h / 15 min, hosts scanned automatically; schema 84, 716 keys); see [`deploys.log`](deploys.log).
**2026-09-28 21:1x:** v192 live (a BaF host is posted like a runner — the same heads-up wording, 15 min before each hosted run; schema 83, 715 keys); see [`deploys.log`](deploys.log).
**2026-09-28 16:1x:** v191 live (a BaF host is shown and spotlightable but never makes a run a BaF run; Hidden Heroes scans hosts — anarchy shows as BaF host; 714 keys); see [`deploys.log`](deploys.log).
**2026-09-28 15:5x:** v190 live (per-marathon Scan hosts, host Spotlight and host events; a linked person's Twitch name can be fixed — JR is junior_sm; schema 82, 713 keys); see [`deploys.log`](deploys.log).
**2026-09-28 15:2x:** v189 live (the Hotfix show picker + runner tracking, hosts optional; marathons confirm the live run by Twitch category and title, and Hotfix marathons keep their own clock; schema 81, 701 keys); see [`deploys.log`](deploys.log).
**2026-09-28 14:4x:** v188 live (GDQ Hotfix shows become marathons from GDQ's published sheet — GDQueer added, 24 runs, Sat 10:00 → Sun 20:09 Phoenix; schema 80, 695 keys); see [`deploys.log`](deploys.log) and the TODO Hotfix item (still open: picker + category tracker).
**2026-09-28 10:3x:** v187 live (a Google Doc import takes the doc's title, its first title line, or Untitled / Untitled-1 / …; 694 keys); see [`DONE.md`](DONE.md) 2026-09-28 v187.
**2026-09-28 09:3x:** v186 live (import a post from a public Google Doc — New post ▸ Import a Google Doc or Import in a post's drawer, lands in the embed box, the welcome post's own Doc converts to it exactly; Posts ▸ Blocks folds, searches and filters; one shared search module on every page; 693 keys); see [`DONE.md`](DONE.md) 2026-09-28 v186.
**2026-09-28 07:1x:** v185 live (the temp voice block hides while temp voice is in shadow; the birthday block opens the date form straight away and answers privately; the Marathon role is set to Marathons; 692 keys); see [`DONE.md`](DONE.md) 2026-09-28 v185.
**2026-09-28 01:5x:** v184 live (eight more block kinds on NO post — temp voice, Marathon role, ping me, birthday, propose an event, who's live, upcoming events, link buttons — plus a block preview in Posts ▸ Blocks; schema 79, 689 keys); see [`DONE.md`](DONE.md) 2026-09-28 v184.
**2026-09-28 00:2x:** v183 live (posts attach blocks; the front door is the first kind and the welcome post carries it as its one block; a Blocks section on the Posts page; schema 78, 645 keys); see [`DONE.md`](DONE.md) 2026-09-28 v183.
**2026-09-27 22:5x:** v182 live (a replay by stream title gets a plain post with no spotlight treatment; fuzzy counts as live; schema 77, 641 keys); see [`DONE.md`](DONE.md) 2026-09-27 v182.

**2026-09-27 21:0x:** v181 live (a formatting toolbar above the Posts editor); see [`DONE.md`](DONE.md) 2026-09-27 v181.

**2026-09-27 20:5x:** v180 live (the welcome rules post carries the front door in one message; the bot deletes its own pin notices; the thread Spotlight start waits for the marathon; schema 76, 631 keys); see [`DONE.md`](DONE.md) 2026-09-27 v180.

**2026-09-27 15:4x:** v179 live (near-miss prompts in the staff thread; a horaro events feed matches by owner and several words — RGL's N64 marathon found as #8; 626 keys); see [`DONE.md`](DONE.md) 2026-09-27 v179.

**2026-09-26 21:2x:** v178 live (each BaF runner gets their own pinned post in the staff thread; public highlights and reminders go to their own channel settings, go-live for now; the ping switch is on the thread; schema 75, 602 keys). The marathon threads are the STAFF control room; see [`DONE.md`](DONE.md) 2026-09-26 v178.

**2026-09-26 20:0x:** v177 live (marathon threads follow the channel setting; a pinned control message in each tracked thread — marathon event, BaF run events, spotlight start/stop; schema 73, 574 keys). The marathon inbox and threads live in **# events · BlackMail**; see [`DONE.md`](DONE.md) 2026-09-26 v177.

**2026-09-26 19:0x:** v176 live (three merges: the marathon inbox — a master thread in events and a thread per tracked marathon; per-marathon ping switch (off) and Spotlight card; the inbox waits for a live schedule; schema 72, 560 keys). **Marathon posts are ON** since 19:02, SS4C tracked; see [`DONE.md`](DONE.md) 2026-09-26 v176. The mode table below was NOT re-read.

**2026-09-26 16:4x:** v175 live (one merge: ended marathons move to an archive table; an expired row that carries a marathon or a feed is kept, not deleted; schema 70, 508 keys; see [`DONE.md`](DONE.md) 2026-09-26 v175). The mode table below was NOT re-read.

**2026-09-26 15:5x:** v174 live (one merge: the spotlight follows a running marathon and is lifted at its end; `events` ping mode needs the spotlight; schema 69, 497 keys; see [`DONE.md`](DONE.md) 2026-09-26 v174). The mode table below was NOT re-read.

**2026-09-26 13:4x:** v173 live (one fast-forward: three marathon sources — Fastest Furs' JSON API, a horaro.net feed that finds Fast Paced Events' events by channel, Lady Arcaders' ICS calendars; schema 68, 493 keys; rows 8/9/10 and feeds 5/6/7 added after the deploy, and the first check added *Fastest Furs Fall Fest 2026* as marathon #7 with two BaF runners, the notice to the shadow home; see [`DONE.md`](DONE.md) 2026-09-26 v173). The mode table below was NOT re-read.

**2026-09-26 08:5x:** v172 live (one merge: the Oengus feed — the bot finds Speed Stuff 4 Charity marathons on oengus.io by itself; schema 68, 492 keys; at first boot it found *Speed Stuff 4 LHS 2026*, read 17 runs, matched a BaF runner and posted the staff notice to the shadow home; see [`DONE.md`](DONE.md) 2026-09-26 v172). The mode table below was NOT re-read.

**2026-09-25 22:3x:** v171 live (one merge: a feed-found marathon is pre-loaded quietly and the staff notice posts once its schedule is out — `marathon_feed_notice_when`, default `published`; schema 67, 492 keys; the four live GDQ marathons each notice when their schedule publishes; see [`DONE.md`](DONE.md) 2026-09-25 v171). Earlier tonight v170 (22:07, the mode switch atop Marathons) and v169 (22:00, the Event column says the mode). The mode table below was NOT re-read.

**2026-09-25 21:5x:** v168 live (one merge: several guides per command; the marathon and ping-window guides carry `/event` and `/golive`; see [`DONE.md`](DONE.md) 2026-09-25 v168). The mode table below was NOT re-read.

**2026-09-25 20:2x:** v167 live (one merge: `/rolemenu` hides while role menus are off, the timed-grants console has a `/mod` ▸ Role grants… door; the guides seed sync rode along; see [`DONE.md`](DONE.md) 2026-09-25 v167). Earlier today v166 (19:30, six merges) and v165 (16:15, three merges). The mode table below was NOT re-read.

**2026-09-25 19:3x:** v166 live (six merges: the Events page made plain — three sections, *BaF* where it said *ours*; a marathon opens on its People — BaF on top, the schedule by day and slot, link or spotlight a runner; an event opens in a drawer with its Announced, Discord event and review post as links; the marathon drawer lightened; a rehearsal home per feature — `shadow_channel_id` is now #blackbloc-logs and only the front door and posts rehearse in #welcome-test; plus the go-live drawer trim and the two marathon waiting strips gone; `marathon_mode` still shadow; schema 65, 491 keys; see [`DONE.md`](DONE.md) 2026-09-25 v166); the mode table below was NOT re-read beyond its `shadow` row.

**2026-09-25 16:2x:** v165 live (three merges: marathon feeds — the bot reads the GDQ and RPG Limit Break trackers itself every 6 h and added four GDQ marathons at first boot, each waiting for its schedule; a marathon's event mode none / marathon / runs / both, default none, the staff notice a post in Events; any channel row can opt out of marathons and ESA is out; CI green again after the Linux test hang was fixed; `marathon_mode` still shadow; schema 64, 482 keys; see [`DONE.md`](DONE.md) 2026-09-25 v165); the mode table below was NOT re-read.

**2026-09-25 14:2x:** v164 live (four merges: a spotlit channel can ping always, never or only inside a ping window; GDQ marathon schedules — request #12 — read off the tracker every half hour with our members' runs boarded, reminded and shouted out, `marathon_mode` shadow; the next GDQ event suggested when a marathon ends; marathons live on the Events page and make an event, `/marathon` folded into `/event`; plus the Channels page off the main nav; schema 62, 469 keys; see [`DONE.md`](DONE.md) 2026-09-25 v164); the mode table below was NOT re-read.

**2026-09-23 18:3x:** v163 live (one merge: a hello is answered by the model on the short banter path in the member's tone unless the voice is cookout or `chat_greeting_via_model` is off — the wave still comes first, a model failure falls back to the canned line; schema 58, 419 keys; see [`DONE.md`](DONE.md) 2026-09-23 v163); the mode table below was NOT re-read.

**2026-09-23 16:2x:** v162 live (three merges: banter gets banter — small talk carries no notes; a popup-picked channel, role or member mention matches its note like the typed name; weak replies land in a review queue on the Chat page, tagged by the cheap model, approved by staff with one click — the queue empty at boot; schema 58, 418 keys; see [`DONE.md`](DONE.md) 2026-09-23 v162); the mode table below was NOT re-read.

**2026-09-23 15:1x:** v161 live (one merge: channel reach — a channel members reach through a role they pick is told to the bot, staff override per channel, The Basement on the ignore list; told 31 of 94, was 24), after the v160 hotfix at 14:20 that made the Chat page render again (see [`DONE.md`](DONE.md) 2026-09-23 v161 / v160); the mode table below was NOT re-read.

**2026-09-23 14:1x:** v159 live (four merges: channel catalog, post today's birthdays, the Channels page, personality tones; v158 at 12:51 was the Birthdays Change button) — the drafts seed and the tone bodies verified live at boot, and the chat voice is `cookout`, so no tone is heard yet (see [`DONE.md`](DONE.md) 2026-09-23 v159); the mode table below was NOT re-read.

**2026-09-23:** v157 live; spotlight + YouTube channel rows verified live at boot (see [`DONE.md`](DONE.md) 2026-09-23); the mode table below was NOT re-read.

✅ **`TEST_MODE` is OFF since 2026-09-18 16:08** — the owner ran
`flyctl secrets set TEST_MODE=false` (cutover step **P5**,
[`info/cutover-plan.md`](info/cutover-plan.md)). The 2026-08-26 test policy — *the bot
speaks only in `#blackbloc-logs` and DMs* — **is history**; `black_bloc/guard.py` is
still in the tree but is not installed in production. Any doc sentence below that reads
"while test mode is on" describes what WAS true; the dated notes say when it stopped.

**What holds the bot back now is per-feature modes, not the guard:**

| State | Features |
|---|---|
| **LIVE to members** (`on`, read live 2026-10-25 12:0x through the operator token) | `events_mode`, `request_mode`, `posts_mode` (since v242 the ONE switch for posts, every sticky and the weekly question — `sticky_mode` is retired), `frontdoor_mode`, `golive_mode`, `poll_mode`, `birthday_mode`, `tempvoice_mode`, `marathon_mode`, `pings_mode`, `applications_mode`, `guides_mode`, `bluesky_mode` (on since 2026-10-27 18:51, #bsky-feed), the chat keys (`chat_mode`, `chat_llm_mode`, `chat_memory_mode`, `chat_review_mode`, `chat_tone_feedback_mode`); `modmail_mode` and `events_review_mode` are `forum` |
| **`shadow`** — worded *test* on the site since v244; the copy goes to the ONE test channel `shadow_channel_id` (`1550284332365783091`, #post-test — the per-feature overrides were retired by v243; only `structure_backup_shadow_channel_id` remains, blank), nothing to the real channel | `points_mode`, `honeypot_mode`, `automod_mode`, `brackets_mode`, `raidtrain_mode`, `structure_backup_mode` (ships shadow; branch `bluesky-mirror`, not yet deployed — see [`info/bluesky-mirror-design.md`](info/bluesky-mirror-design.md)) |
| **`off`** (read live 2026-10-25 12:0x) | `pb_feed_mode` (the owner's 2026-10-09 order), `rolemenu_mode`, `minutes_mode`, `poll_review_mode` |

⚠️ **Never flip `TEST_MODE` yourself — it is the owner's switch, both ways.**
⚠️ **These live values were reported by the conductor on 2026-09-18, not re-read here** —
the Settings page needs a Discord sign-in. https://blackbloc.heygabi.ai/settings.html is
the one place they can be read for certain.

## Ten-second orientation

- **Run it:** [`access/setup.md`](access/setup.md) — venv, `.env`, Developer
  Portal steps, `python -m black_bloc`.
- **Host it:** [`info/hosting.md`](info/hosting.md) has the decision and the
  trade-off; [`access/deploy.md`](access/deploy.md) has the Fly.io runbook.
- **Extend it:** [`info/architecture.md`](info/architecture.md) — where a new
  feature goes (a cog under `black_bloc/cogs/moderation/` or `content/`).
- **Traps:** [`info/gotchas.md`](info/gotchas.md) — privileged intents,
  command-sync rate limits, SQLite inside a OneDrive folder.
