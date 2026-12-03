# Deploying to Fly.io

> **Audience:** Claude sessions and the owner. **Status:** TRACKED (owner,
> 2026-08-31 — was local-only until then; secret NAMES only).
> Last verified: **2026-12-03 — the undefined-name check added to the three gate descriptions only** (branch `gate-undef`: `deploy.ps1`, `deploy.yml`, the order table; read against those files at that branch). ⚠️ No gate has run it through `deploy.ps1` or `deploy.yml` yet; nothing else re-read.
> Last verified: **2026-12-03 — ONE section added only**, *Changing a pinned version* (branch `lockfile`, not merged or deployed when written). ⚠️ Nothing else on this page re-read.
> Before that, **2026-10-09 22:1x — ONE gotcha added only**, at the v221 docs ritual: *a release named by a hash*, above the stale-mock gotcha (from the v221 deploy; `release.json` at `c045acbc` read). ⚠️ Nothing else re-read.
> Before that, **2026-09-25 19:3x — ONE gotcha added only**, at the v166 docs ritual: *flyctl can lose its login mid-day*, above *Every later deploy* (from `deploys.log`'s v166 line and the conductor's 19:1x `flyctl auth whoami` read recorded in `TODO.md` at `9b84b06e`). ⚠️ NOT known: why the token vanished; nothing else re-read.
> Before that, **2026-09-23 16:2x — ONE gotcha added only**, at the v162 docs ritual: the dirty-tree refusal of the first v162 launch, under *Where `release.json` is written* (from `deploys.log`'s v162 line). ⚠️ Nothing else re-read.
> Before that, **2026-09-23 04:3x — the gate's pytest step only**, at the v157 docs ritual: the step shipped with `gate-names`
> (merge `01309d43`) and **v157 was the first real deploy gate to run it** — green on the first run, `deploys.log` line 156; its junit
> file, read at the ritual, says `tests=7382 failures=0 errors=0 skipped=3`, 44.8 s. ⚠️ No RED gate has run it yet, so the
> `FAILED TESTS:` block has printed only against synthetic files. Before that, **2026-09-22 23:2x — the gate's pytest step only** (branch `gate-names`, not merged or deployed):
> `-n 16`, `-rfE`, the junit file, `FAILED TESTS:` and the 120 s timeout, measured in
> [*The gate's pytest step*](#the-gates-pytest-step----n-16--rfe-a-junit-file-and-a-120-s-timeout-2026-09-22). ⚠️ No real deploy
> gate has run the new script yet. Before that, **2026-09-22 — the deploys.log COUNT row and the node-fixture COUNT only, at the
> v155 ritual.** [`../deploys.log`](../deploys.log) now records **154 deploys** (counted
> 2026-09-22 with `grep -c .`), the last **v155** `a285afc7` at **2026-09-22 13:35** — this page had
> said *107 / v108*, forty-six releases ago. The gate's node half is **six** fixture files, not the
> "five" this page said in one place and "three" in another: `discordmd`, `labels`, `clipmd`,
> `golive-join`, `layout` and **`discordmock`** (read off `scripts/deploy.ps1` and confirmed by the
> v155 run's own output). ⚠️ **NOTHING else on this page was re-checked at that pass** — no command
> body below was re-run by hand, the `fly.toml` block was not re-read, and the *5,546 tests in 40 s*
> figure below is still the 2026-09-11 reading (the v155 gate ran **7,316 passed + 3 skipped in
> 45 s**). The v155 deploy itself ran through `.\scripts\deploy.ps1` DETACHED exactly as described
> below and behaved as described: gate green on the FIRST run, `release.json` written and committed
> after the gate, push, `flyctl deploy`, skeleton line appended.
> Before that, **2026-09-21 — the *move the live mirror* step only, which is RETIRED**
> (owner, 12:2x, verbatim: *"We don't need the preview pages anymore"*). The mock's `LIVE_ROOT`
> live mirror and its `/preview/` door are **deleted from `site/mock/server.mjs`** (branch
> `no-previews`, merge `4dd9f649`), ✅ **shipped as part of v154 (2026-09-21 20:08)** — so there is
> nothing to move after a deploy and the mock's start line is
> `MOCK_PORT=8797 node site/mock/server.mjs`. ⚠️ **Nothing else on this page was re-checked at
> that pass** — no deploy was run, no command body below was re-run, and nothing touched Fly,
> Discord or a browser. Before that, **2026-09-20 (evening), the ORDER of `scripts/deploy.ps1` only** — the
> `release.json` write and its `Release vN: release.json` commit have MOVED to after every gate,
> immediately before `git push` (branch `small-fixes`, fix 3 of 4; see *Where `release.json` is
> written* below). ⚠️ **Nothing else on this page was re-checked at that pass.** ✅ **2026-09-20 23:32 — the new order SHIPPED v150** (`575dde2`); the measurement is under *Where `release.json` is written* below. Before that,
> **2026-09-11 08:35** — re-read against `fly.toml` and
> `scripts/deploy.ps1`. 🔴 **One real error fixed:** this file said *"`fly.toml` has no
> `[http_service]` on purpose"*, which has been false since the dashboard went live —
> `fly.toml` **has** an `[http_service]` block, and the three settings in it
> (`auto_stop_machines = false`, `auto_start_machines = false`,
> `min_machines_running = 1`) are what keep Fly from stopping the machine that holds the
> gateway websocket. The old sentence would have led someone to *delete* the block. The
> **redeploy** path is now heavily exercised: [`../deploys.log`](../deploys.log) records
> **154 deploys** (counted 2026-09-22; 107 on 2026-09-11, 37 on 2026-08-31), the last **v155**
> `a285afc7` at **2026-09-22 13:35**. The gate in `scripts/deploy.ps1` was re-read line by line and
> matches what is described below (`ruff check .` → `pytest -q -n auto` → an ES-module
> `node --check` of every `site/public/assets/*.js` → `site/mock/server.mjs` +
> `check.mjs` → `git push` through `cmd /c` → `flyctl deploy --ha=false --remote-only
> --yes` → the `deploys.log` skeleton line; escape hatch `BLACKBLOC_SKIP_GATE=1`).
> The suite it runs is **5,546 tests in 40 s** (measured today, `-n auto`).
> **2026-09-18, gate step only:** the chain above also runs **three** node fixture files after
> `check.mjs`, each with its own `REFUSED` line — `discordmd.test.mjs`, `labels.test.mjs` and
> (new, branch `posts-paste`) **`clipmd.test.mjs`**, the post editor's paste converter. ⚠️ Nothing
> else on this page was re-checked at that pass and no deploy was run.
> ⚠️ **NOT re-run today:** every command body below — first launch, rotate, SFTP, scale
> — and nothing in this pass touched the live Fly app, Discord or a browser. The
> first-launch sequence was RUN on 2026-08-26, in this order, and the bot logged in from
> Fly (machine `85e744c4d959d8`, region `lax`). Before that, **2026-09-03** — "Every
> later deploy" rewritten around `scripts/deploy.ps1` (the only path since 2026-09-01)
> and the detached-run gotcha added from that morning's killed deploy.
> Hosting decision: Fly.io (owner, 2026-08-26). Rationale:
> [`../info/hosting.md`](../info/hosting.md). Every deploy appends a line to
> [`../deploys.log`](../deploys.log).

## Why Fly

One always-on container running `python -m black_bloc`, holding the Discord
gateway websocket 24/7, with a small persistent disk for SQLite. The owner does
not need to be at a machine. Cost class: `shared-cpu-1x` / 512 MB since 2026-10-03 (was 256 MB ≈ $2–4/month; the 512 MB price is NOT looked up)
(Fly bills by usage; check the current pricing page, do not trust this number).

## First launch (once)

```powershell
# 1. CLI + login. The winget id is Fly-io.flyctl (NOT flyio.flyctl). New shells
#    have it on PATH as `flyctl`; a shell opened before the install does not.
#    ⚠️ The Claude session shell (Bash tool and `!`) never has it: spell out
#    "$LOCALAPPDATA/Microsoft/WinGet/Packages/Fly-io.flyctl_Microsoft.Winget.Source_8wekyb3d8bbwe/flyctl.exe".
#    Owner authorised Claude to run the deploy itself (2026-08-27).
winget install --id Fly-io.flyctl
flyctl auth login        # needs a REAL terminal window - it refuses Claude's
                         # shell and the `!` prompt ("requires an interactive
                         # terminal"). Open PowerShell and run it there.

# 2. Create the app (deterministic; `fly launch` would rewrite fly.toml)
flyctl apps create black-bloc --org personal

# 3. Persistent disk for /data (SQLite). Must be a real Fly region - there is
#    no `phx`; `lax` is the nearest to Phoenix.
flyctl volumes create black_bloc_data --app black-bloc --region lax --size 1 --yes

# 4. Secrets - NEVER into fly.toml or the image. `secrets import` reads KEY=VALUE
#    lines from stdin, so values never appear on a command line or in a log.
#    From the repo root, feed the four needed lines from .env:
# From PowerShell, DO NOT pipe python straight into flyctl: the pipeline prepends a
# UTF-8 BOM to the first key ("\ufeffDISCORD_TOKEN is not a valid secret name").
# Write an ASCII temp file and redirect it through cmd instead:
python -c "import re;open('secrets.tmp','w',encoding='ascii',newline='\n').write(''.join(l for l in open('.env',encoding='utf-8') if re.match(r'^(DISCORD_TOKEN|DEV_GUILD_ID|TEST_MODE|TEST_CHANNEL_ID|TWITCH_CLIENT_ID|TWITCH_CLIENT_SECRET)=.+',l)))"
cmd /c "flyctl secrets import --app black-bloc --stage < secrets.tmp"; Remove-Item secrets.tmp

# 5. Ship it. --ha=false is REQUIRED: the default creates two machines, which
#    is two bots answering every command twice.
flyctl deploy --app black-bloc --ha=false --remote-only --yes
flyctl logs --app black-bloc --no-tail      # expect "logged in as Black_Bloc#..."
```

🔴 **`fly.toml` DOES have an `[http_service]` — and its three settings are
load-bearing, not tuning.** (This file said the opposite until 2026-09-11; it was true
only before the dashboard went live on the same app.) The machine answering HTTP is the
machine holding the outbound gateway websocket, so Fly's default auto-stop-on-idle would
kill the bot — an idle HTTP service is not an idle bot. All three must survive every
edit:

```toml
[http_service]
  internal_port = 8080
  force_https = true
  auto_stop_machines = false
  auto_start_machines = false
  min_machines_running = 1
```

Keep `[mounts]` too (`black_bloc_data` → `/data`, where the SQLite file lives), and
never run `fly launch` — it rewrites the file.

> ⚠️ **`git pull --rebase` FLATTENS a local merge commit (2026-09-25 11:5x).** After `git merge --no-ff <branch>` on
> `main`, a `git pull --rebase --autostash` before the push replayed the branch's nine commits linearly onto `main` and
> DROPPED the merge commit `f25561ee` — even though `origin/main` had nothing new. Content was identical; only the
> history shape changed, and `git branch --merged main` no longer lists the branch (its hashes differ). To keep a merge
> commit: `git fetch origin && git merge --ff-only origin/main` (or `git pull --rebase=merges`) before pushing, and
> only fall back to a plain rebase when there are no local merges. Recorded here because the deploy runbook is where
> the next session will look when a merge hash cited in `DONE.md` cannot be found.

> ⚠️ **flyctl must be signed in to the account that OWNS black-bloc (2026-10-27).** `flyctl auth whoami` answering an email is not enough: nbaslamking@gmail.com signs in fine but has no apps (`Could not find App "black-bloc"`); the app lives on **mitchlandtv@gmail.com**. Check `flyctl apps list` shows black-bloc before the snapshot. Claude's shell cannot run the login, but it can open a real window for it: `Start-Process powershell -ArgumentList "-NoExit","-Command","& '<flyctl.exe>' auth login"`.

> ⚠️ **"Where does the nightly backup run?" - since 2026-12-02 08:10 ONLY on the home server's Docker VM (the main PC's task is disabled, kept as the rollback: `Enable-ScheduledTask -TaskName "BlackBloc DB backup"`):** the VM (`ssh docker1`; systemd timer `black-bloc-backup.timer`, 04:00; log `/srv/blackbloc-backup/data/backup.log`; `systemctl status black-bloc-backup.service`) and the main PC's scheduled task. Everything about the VM job - layout, token, rebuild, drills - is in [`RECOVERY.md`](RECOVERY.md) (machine state, custody, drill log). A failed run there shows as a failed unit, a `FAILED` line in that log and `ok:false` in `/srv/status/blackbloc-backup/status.json`.
>
> ⚠️ **"`flyctl ssh console -C ...` says *Error: The handle is invalid.* and exits 1, but the command ran" - Windows, no console window (a scheduled task started hidden, a tool, a pipe).** Measured 2026-12-02: the remote command runs and prints, then flyctl fails on its own console handle; `< NUL`, an empty pipe and `--pty=false` do not help. A real remote failure reads *"ssh shell: Process exited with status N"* instead. So never branch on that exit code on Windows: read the command's own output (`backup_db.ps1` waits for `snapshot written to`). Linux flyctl in the VM's container does not do this.
>
> ⚠️ **"The nightly backup says FAILED (missing or tiny file) for days" - flyctl's login expired (2026-11-27..29).** Three 04:00 runs failed silently; `last_login` in `~/.fly/config.yml` was 2026-10-27, thirty days before the first failure (inferred cause). `flyctl auth whoami` is the check; `backup_db.ps1` now logs `flyctl is not signed in` itself. **Fixed 2026-11-30:** the backup has its own app token file (`RECOVERY.md` custody table) and its `ok` line says `by token`; a lapsed login now stops only `deploy.ps1` (use `deploy.yml`, or sign in again).
>
> ⚠️ **flyctl can lose its login mid-day (2026-09-25 19:14, the v166 launch).** `flyctl auth whoami` began answering *no access token available* at 19:14:49, when `~/.fly/config.yml` was rewritten during the pre-deploy snapshot's `flyctl ssh console` (the 16:12 v165 deploy had worked). Run `flyctl auth whoami` before launching. The owner's `flyctl auth login` needs a real window, and a token from the Fly page works when the terminal callback does not — never paste a token into a Claude session.

## Deploying from GitHub — `.github/workflows/deploy.yml` (2026-11-08)

Owner, 2026-11-08 18:43: *"If we can't deploy then we need a GitHub action for it"* (a cloud session has no flyctl and cannot reach fly.io). **Actions → deploy → Run workflow** on `main` (GitHub mobile works too), with an optional *What ships* line. Same order as `deploy.ps1`:

1. **gate** job: ruff, pytest, every `site/public/assets/*.js` as an ES module, `site/mock/undef.mjs` (no undefined name, no import of a name its module does not export; added 2026-12-03), the mock + `check.mjs`, every `site/mock/*.test.mjs`.
2. **deploy** job (needs gate, `environment: production`, one at a time via `concurrency`): records the started machine's image as the **rollback target**; takes a **pre-deploy snapshot ON the volume** (`/data/pre-deploy-<stamp>.sqlite3`, last five kept) — never as a workflow artifact, the repo is public; writes and commits `release.json` and pushes it; `flyctl deploy --ha=false --remote-only`; **verifies** for up to 5 minutes that `https://black-bloc.fly.dev/assets/release.json` serves the NEW release name AND `/health` says `ready: true` with a guild (the first live run, #2 2026-11-08, read Fly logs instead, never verified and rolled back; logs are no longer read except to print on failure); on any failure after the deploy **redeploys the rollback image** and fails the run; on success commits `release.json` and the `deploys.log` line (`by=deploy.yml`) rebased onto the current `main`, so a push to `main` mid-run no longer stops it (run #1, 2026-11-08).

One-time setup (owner): `flyctl tokens create deploy --app black-bloc` from the account that owns the app, then GitHub → repo **Settings → Secrets and variables → Actions → New repository secret** `FLY_API_TOKEN`. Without it the deploy job refuses by name. `main` is unprotected, so the job's own pushes (release.json, deploys.log) go through `GITHUB_TOKEN`; protecting `main` later needs a bypass for `github-actions[bot]`.

### Pruning merged branches — `.github/workflows/prune-branches.yml` (2026-11-08)

A cloud session's git proxy refuses branch deletions (HTTP 403 on `push --delete`), so **Actions → prune-branches → Run workflow** deletes every remote branch already merged into `main` (never `main`, never an unmerged one; *dry_run* lists only). Owner, 2026-11-08 18:55: *"Go ahead and clean up GitHub"*.

## Every later deploy — `scripts/deploy.ps1`, nothing else

Before pushing to `main`, [`ci-mirror.md`](ci-mirror.md) runs GitHub's `ci.yml` in a Linux container (the deploy gate below stays the native one).

```powershell
# From the repo root, tree committed-clean (the script REFUSES a dirty tree, and a
# Dockerfile build ships what is on disk). It runs ruff -> the full test suite (-n 16, -rfE,
# a junit file; a red run prints FAILED TESTS: one nodeid per line - 2026-09-22)
# -> an ES-module parse of every site/public/assets/*.js (the labels.js incident: plain
# `node --check` parses a .js file as CommonJS and PASSED the file that blanked every
# dashboard page) -> site/mock/undef.mjs + undef.test.mjs (a name no script defines, or an import
# its module does not export: the v160 foldout incident, a page that parsed and died at render;
# added 2026-12-03) -> scripts/site-gate.ps1 (its own mock, nonce-proved, then
# node site/mock/check.mjs - see the stale-mock gotcha below) -> the five node fixture files, each its own
# REFUSED line: site/mock/discordmd.test.mjs (the preview renderer), labels.test.mjs (what a
# key and a channel are CALLED), clipmd.test.mjs (the post editor's paste converter),
# golive-join.test.mjs (the go-live streamers join) and layout.test.mjs (which dashboard
# column a section lands in) -> WRITES AND COMMITS site/public/assets/release.json
# -> git push origin main -> flyctl deploy, then appends a
# SKELETON line to docs/deploys.log that you must EDIT (what shipped; verified: what
# was checked) and commit. Escape hatch BLACKBLOC_SKIP_GATE=1 - emergencies only.
# BLACKBLOC_GATE_WORKERS=4 shrinks the gate's pytest workers from 16 (added 2026-11-07: a 16-worker
# run was killed twice for memory while another project's job held 10 GB; 4 fits beside it).
.\scripts\deploy.ps1
.\scripts\deploy.ps1 -GateOnly                 # every gate, then stop: no release.json, no push, no flyctl
.\scripts\site-gate.ps1                        # only the mock + check.mjs section
flyctl logs --app black-bloc --no-tail        # boot log: cogs loaded, "commands synced"
flyctl releases --app black-bloc              # a NEW version number = it landed
```

### ⚠️ "deploy.ps1 died at `git add -- release.json` with a CRLF warning" — the run's output was redirected (incident 2026-10-19 17:0x)

Symptom: every gate green, then `NativeCommandError` on `git add -- $releaseFile` (*CRLF will be replaced by LF*), release.json left staged, nothing pushed or launched. Cause: running `.\scripts\deploy.ps1 *> file` in PowerShell 5.1 turns git's stderr warning into an error record. Fix: `git restore --staged --worktree site/public/assets/release.json` (it is the script's own write) and re-run WITHOUT redirecting; a backgrounded run captures output by itself.

### ⚠️ "The release is named by a hash (Release 4a7c1f3a), not v221" — the previous deploys.log line was still unfilled (incident 2026-10-09 21:58)

Symptom: `site/public/assets/release.json` and the release commit read `Release 4a7c1f3a` (changed_features ["posts"]) and the site footer shows that label. Cause: `scripts/deploy.ps1` derives the next version number from the text `vNNN:` of the LAST `deploys.log` line, and the v220 line had been committed as an unfilled `<EDIT>` skeleton. Rule: fill the previous deploy's line (and commit it) BEFORE launching the next deploy. The label corrects itself at the next deploy.

### ⚠️ "The gate's site check fails on a tree the mirror passed" — a stale mock on 8788 (incident 2026-10-07 22:36, fixed on branch `deploy-gate-mock`)

v213's gate failed `check.mjs` with 32 *row is missing pools_format* on a tree whose Docker mirror was green: six old `node site/mock/server.mjs` processes (Oct 3 to Oct 7) were still running, one held 8788, `Get-NetTCPConnection` did not list it, the gate's own mock died on EADDRINUSE into an unread log, and `check.mjs` tested the stale one. `scripts/site-gate.ps1` now finds holders with `netstat -ano` (IPv4 + IPv6) as well, stops them **by name** (pid, start time, command line), WARNS about any other `site/mock/server.mjs` it sees without stopping it, starts its mock with a fresh `MOCK_NONCE`, and runs `check.mjs` only after `/api/mock/whoami` answers with that nonce. Otherwise it REFUSES in words: *port 8788 is answered by a process that is not this gate's mock — pid … started …* plus the mock's log tail (EADDRINUSE). `-LeaveHolders` refuses instead of stopping a holder. No KNOWN_ISSUES entry: the gate now refuses by name. The Docker mirror is immune — its mock runs inside the container (no `-p` publish), where a host process cannot answer.

### ⚠️ A pre-deploy snapshot needs a UNIQUE name — `backup_db.ps1` can log "ok" and keep the old file (measured 2026-10-03 21:31)

`scripts/backup_db.ps1` writes `backup-<date>.sqlite3`. Measured 2026-10-03 21:31, before v196: it logged "ok" but did NOT replace the 04:00 file of the same name. For a pre-deploy snapshot use a unique name: run `python3 -m black_bloc.dbsnapshot` over `flyctl ssh console -C`, then `flyctl ssh sftp get /data/black_bloc-nightly-snapshot.sqlite3 <unique path>` (v196 and v197 used `~/black-bloc-backups/backup-<date>-pre-vNNN.sqlite3`), and check the file's size and timestamp BEFORE launching the deploy.

Since 2026-12-02 (merged, PR 1; built 2026-12-01): the script pulls to a temporary `.part` name and only a verified pull (size, SQLite header, `PRAGMA integrity_check`) replaces the day's file; a run that pulled nothing logs `FAILED (…; the earlier copy for today was kept)` and exits 1. The unique-name rule above still applies to pre-deploy snapshots (a nightly run the same day would replace a same-named file).

### Where `release.json` is written — LAST, after every gate (changed 2026-09-20)

The order inside `scripts/deploy.ps1` is now:

| # | Step | Why there |
|---|---|---|
| 1 | Read the last `docs/deploys.log` line, check its commit exists, diff `<that commit>..HEAD` | A refusal that costs nothing, so it comes before the 40-second suite. It only READS. |
| 2 | **Refuse a dirty tree** | A Dockerfile build ships what is on disk. |
| 3 | **The gate** — ruff, `pytest -n 16` (was `-n auto` until 2026-09-22), the ES-module parse, the undefined-name check (`undef.mjs`, 2026-12-03), `check.mjs`, the five node fixture files | Nothing here reads `release.json`. |
| 4 | **Write `site/public/assets/release.json` and commit it** as `Release vN: release.json` | Every gate has passed, so this is the last thing that can add a commit. |
| 5 | `git push origin main` → `flyctl deploy` → the `deploys.log` skeleton line | The push carries the release commit, so the file ships inside the image exactly as before. |

🔴 **It used to be step 0**, written and committed before the check-clean and the gate — so a
refused gate left a `Release vN: release.json` commit sitting on `main`'s branch tip that had to
be dropped before the retry, and a second refusal left a second one. **Three of them were dropped
by hand landing v111.** Now a refused gate leaves the tree exactly as it found it and the retry is
just `.\scripts\deploy.ps1` again.

⚠️ **Do not touch the tree between launching `deploy.ps1` and its check-clean (step 2) — the check-clean reads the tree LIVE.** 2026-09-23, v162: the first launch was REFUSED dirty-tree because the conductor edited `docs/TODO.md` seconds after starting the script; nothing reached Fly and the re-launch was green on the first run. Commit every edit BEFORE launching and leave the tree alone until the `deploys.log` line is written — an edit that lands AFTER the check-clean is worse than a refusal, since the image is built from disk (step 2's reason). In a shared tree another agent's edit trips it too.

⚠️ **What this does NOT change:** the file's contents, the commit message, the escape hatch, and
the fact that the deploy pushes one more commit than you wrote. ⚠️ **What could still go wrong:**
`release_json.py` failing now costs a full gate run before you hear about it (it refuses in words
and nothing is pushed). ✅ **MEASURED 2026-09-20 23:32, v150.** The release commit `575dde2` (*Release v150: release.json*, 23:31:16) is the branch tip — written AFTER the gate (`7118 passed, 3 skipped`) and after the last content commit (`3d65025`, 23:29:32) — and `git push` carried it; the `deploys.log` line is 23:32:23. This was the **second** run of the new order. ⚠️ **Still NOT measured: a gate REFUSAL under the new order** — nothing has been refused since the move, and a refusal leaving the tree clean is the whole point of the change.

### ~~After every deploy: move the live mirror~~ — RETIRED 2026-09-21, there is no mirror

⚠️ **Nothing happens to the mock after a deploy any more.** It serves the WORKING TREE at the normal
URLs, always: `MOCK_PORT=8797 node site/mock/server.mjs`. Owner, 2026-09-21 12:2x: *"We don't need
the preview pages anymore"* — `LIVE_ROOT`, `realChanged`, `whereFrom`, the `/preview/` route and the
`/preview/assets/` rewrite are **deleted** from `site/mock/server.mjs` (branch `no-previews`), so a
branch is reviewed at its normal URL and `/preview/<page>.html` is a 404.

~~`site/mock/server.mjs` with `LIVE_ROOT=C:/lcw/bb-live` serves the deployed release at normal URLs
and the working tree under `/preview/` (adopted 2026-09-20, the owner's "the pages that are live now
should be under the normal url"). `C:/lcw/bb-live` is a DETACHED worktree; after each deploy move it
to the release the log line names, then restart the mock: `git -C C:/lcw/bb-live checkout --detach
<release>`.~~ The `C:/lcw/bb-live` worktree itself is the conductor's to remove
(`git worktree remove C:/lcw/bb-live`) — it was left in place by this change.

### ⚠️ "Nine *no key* tests fail in the gate, and only in the gate" — the shell is carrying `.env`

Measured 2026-09-20 17:3x: the v144 gate failed `test_the_inventory_says_set_or_unset_and_never_a_value`, four polls
"no key" tests, two chat, one minutes and one costs test — **nine, all of the shape "when the key is absent, say so"** — while
the same tree had passed 6800 green an hour earlier. The tool shell had inherited every name in `.env` (`ANTHROPIC_API_KEY`,
`GROQ_API_KEY`, `DISCORD_TOKEN`, all nineteen), so pydantic-settings found keys the tests assume are unset. A hand-written
regex of "bot-shaped" names had missed the AI keys. **Clear every name `config.py` declares, mechanically, before the gate:**

```powershell
$names = Select-String -Path black_bloc\config.py -Pattern '^\s+([a-z_]+)\s*:' -AllMatches |
  ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value.ToUpper() } | Sort-Object -Unique
Get-ChildItem env: | Where-Object { $names -contains $_.Name } | ForEach-Object { Remove-Item "env:$($_.Name)" }
powershell -NoProfile -File scripts\deploy.ps1 *> deploy.log
```

The gate refuses before `git push`, so a red run of this shape costs one re-run and nothing else. (Never print the values —
`Get-ChildItem env:` alone would; select the names.)

**2026-09-22: the suite now clears its own environment** — an autouse session fixture in `tests/conftest.py` pops every name
`config.py` declares (plus `DEV_GUILD_ID`, `TEST_MODE`, `TEST_CHANNEL_ID`, `BLACK_BLOC_*`) and stops `Settings` reading `.env`
(`docs/info/code-notes.md` ▸ `tests/conftest.py`). Measured that day: the full suite is green with all of those names SET to dummy
values in the shell and green with them unset. The hand-clearing block above is now belt-and-braces, not required.

### The gate's pytest step — `-n 16`, `-rfE`, a junit file and a 120 s timeout (2026-09-22)

Changed on branch `gate-names` (KI-26 / KI-32 / KI-35 / KI-37); ✅ **LIVE from v157** (merge `01309d43`, 2026-09-23 04:21), whose gate
was the first real run: green first time, 7379 passed / 3 skipped, junit 44.8 s. The step is now:

```powershell
& .venv/Scripts/python -m pytest -q -n 16 -rfE "--junitxml=$env:TEMP\black-bloc-gate\gate-junit.xml"
```

- **`-rfE`** puts every failed and errored nodeid in pytest's short summary.
- **The junit file** is deleted before the run and rewritten by it. On a non-zero exit the script prints
  `FAILED TESTS:` with one nodeid per line read from the file, then `(junit: <path>)`, and only THEN refuses —
  the refusal itself is unchanged. No file at all means pytest itself was killed (KI-37); the block says so.
  Reading it by hand is in [`testing.md`](testing.md).
- **`pytest-timeout`** (`timeout = 120`, `timeout_method = "thread"` in `pyproject.toml`) kills any test that runs
  120 s. Under xdist that ends as `worker 'gwN' crashed while running '<nodeid>'`, a named failure with exit 1,
  instead of idle workers for ever. `thread` is the only method that works on Windows (`signal` needs `SIGALRM`);
  measured with a sync `time.sleep` and an async `asyncio.sleep` hang, both named, run 7.6 s at `timeout=5`.
- **`-n 16`**, not `-n auto` (32 workers on this 32-logical-core machine). Measured 2026-09-22 22:2x–23:2x from the
  worktree, `-p no:cacheprovider`, the shell's `.env` names scrubbed, output to a file, 4–5 other agents' suites on
  the machine throughout. "Hung" = every worker (or one) blocked until the 120 s timeout named it.

| Tree | `-n auto` | `-n 16` | `-n 8` |
|---|---|---|---|
| Before the loopback fix (`920de1c8`) | **2 of 6 green**: 52 s, 41 s; hung 361 s (3.9 GB free at start), 173 s, 183 s, 168 s | **3 of 3 green**: 41, 62, 61 s | **11 of 14 green**: 91, 86 s + 9 hang-watch runs 68–102 s; hung 210, 206, 229 s |
| After the loopback fix (`f10b1553`) | **3 of 3 green**: 46, 46, 42 s | **5 of 5 green**: 61, 45, 56, 45, 46 s (the last two are the final configuration, no hang-watch) | **2 of 3 green**: 76, 72 s; one worker hung 177 s (a different shape — KI-26 note) |
| After merging `main` (`fa35b9f0`, 7,358 tests, real shell environment) | — | **9 of 10 green**: 42–65 s; one worker hung 150 s (the same single test as the `-n 8` hang) | — |

  Why 16: with the port leak fixed, `-n 8` is ~60 % slower than auto (over the 25 % bar set for this change), `-n 16` is ~13 %
  slower (mean 51 s against 45 s) and halves the processes the OS must hold (KI-37; ⚠️ the RAM saved was not
  measured), and it does not change with the machine.
- **The loopback fix** (`tests/loopback.py`, loaded by `-p tests.loopback` in `addopts`) is what the old hangs were:
  see KI-26's 2026-09-22 note. It is why the "before" row hangs and the "after" row does not.

### ⚠️ "The deploy printed nothing after *Waiting for depot builder*" — run it DETACHED

> **2026-09-22 (branch `gate-names`):** the pytest step is now `-n 16 -rfE --junitxml=…` with a 120 s per-test
> timeout, **45–61 s** wall on the fixed tree (table above) — the whole script is still ~3–4 minutes and this
> gotcha's detach rule is unchanged. A red gate now prints `FAILED TESTS:` in the detached log before `REFUSED`, so
> `Get-Content $log -Tail 20` shows the names.


The script USED to take **~10 minutes** end to end (measured 2026-09-03 morning: pytest
alone 8:27 for 3345 tests, single process). Since the same afternoon it runs pytest under
`pytest-xdist` (`-n auto`): 3371 tests in 54 s wall on the 32-logical-core machine, and the
suite has since grown to **5,546 tests — still 40 s wall** (measured 2026-09-11 08:28), so
the whole script is ~3–4 minutes and most of that is the Fly build. The
ceiling gotcha still stands — a slow builder can push it past ten. A Claude tool call has a
**10-minute ceiling**: when it kills
the wrapper mid-`flyctl deploy`, the orphaned flyctl keeps running with a dead stdout pipe,
sits at "Waiting for depot builder" indefinitely and **makes no release** — the push has
already happened, so `main` is ahead of the machine and nothing says so. Seen 2026-09-03
(pid 34312, ten minutes of silence, `flyctl releases` still on the old version).

From a Claude session, never run the script inside a tool call. Detach it and watch the pid:

```powershell
$log = "<scratchpad>\deploy.log"
$p = Start-Process powershell -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File .\scripts\deploy.ps1" `
       -WorkingDirectory (Get-Location) -RedirectStandardOutput $log -RedirectStandardError "$log.err" `
       -PassThru -WindowStyle Hidden
$p.Id                     # watch this with the Monitor tool; peek with Get-Content $log -Tail 5
```

If a run was already killed: `Stop-Process` the orphaned `flyctl` (`Get-Process flyctl`),
confirm `flyctl releases` shows no new version, and relaunch detached — the tree is still
clean and the push is idempotent. A bare `flyctl deploy` by hand is NOT the fallback; it
skips the gate.

**Never run the bot locally while the Fly machine is up** - two instances
answer every command twice. Pause Fly first: `flyctl machine stop 85e744c4d959d8
--app black-bloc`, then `... start` after.

## Changing a pinned version — `constraints.txt` (2026-12-03)

**The rule a bump must end on:** every line `pip freeze --all` prints in the runtime image, except `black-bloc` and `pip`, is in `constraints.txt` at the same version; run the same freeze in the mirror image (`docker run --rm black-bloc-ci:<tag> python -m pip freeze --all`) for the dev lines. The lock was taken from the live machine on 2026-12-03 after v284 (45 runtime packages).

`pyproject.toml` says which versions the code is compatible with (ranges); `constraints.txt` says which ones
are INSTALLED (exact `==` pins, 60 lines). The `Dockerfile` installs with `-c constraints.txt` on a base image
pinned by digest; `ci.yml`, `deploy.yml`'s gate and `Dockerfile.ci` (the CI mirror) install
`pip install -e ".[dev]" -c constraints.txt`, and `deploy.yml`'s deploy job `pip install -e . -c constraints.txt`. A deploy of unchanged pins ships the same Python packages as the
release before it; nothing moves until this file does. Versions only, no hashes (`--require-hashes` cannot
cover the local `.` / `-e .` install in the same command).

Not in the file: `pip` itself (fixed by the base image digest — 25.0.1 today — a constraint would not change it), the `setuptools` that builds the bot's own
wheel (pip's build isolation does not read `-c`; it is not in the running image), and the apt package
`libopus0` (follows Debian's point releases).

**Change one version on purpose**

1. Edit its `name==version` line (and the range in `pyproject.toml` if the new version is outside it).
2. Build and resolve on Linux, never by hand-editing the transitive lines: the CI mirror rebuilds its image by
   itself when `constraints.txt` changes (its tag hashes the file). If pip refuses with *ResolutionImpossible*,
   the new version needs a newer dependency — bump that line too, or regenerate (below).
3. Test: the CI mirror green (`docs/access/ci-mirror.md`), then `pip check` and `pip freeze --all` inside a build
   of the runtime `Dockerfile`; the freeze must equal `constraints.txt`'s runtime lines plus `black-bloc` and
   `pip`. A dependency that appears in the freeze and not in the file was not pinned: add it.
4. Deploy the usual way. Afterwards, `flyctl ssh console --app black-bloc -C "python3 -m pip freeze --all"`
   and compare with the file — same rule as step 3.

**Regenerate the whole file** (a deliberate upgrade of everything): in a container of the `Dockerfile`'s base
digest, from a `git archive` of the branch, run `pip install -e ".[dev]"` WITHOUT `-c`, then
`pip freeze --all --exclude-editable --exclude pip`. That output plus the `colorama` line (Windows-only, a
`pytest` dependency the Linux resolve never shows) and the header line is the new file. Then steps 3–4.

**Bump the base image**: `docker buildx imagetools inspect python:3.12-slim` prints the index digest; put it
in the `Dockerfile`'s `FROM`. Stay on 3.12 — `KNOWN_ISSUES.md` KI-31 (`audioop` is gone in 3.13).

## Useful

| Need | Command |
|---|---|
| Is it up? | `fly status` |
| Live log tail | `fly logs` |
| Rotate the token | Portal → Reset Token → `fly secrets set DISCORD_TOKEN=...` (redeploys automatically) |
| Shell into the machine | `fly ssh console` |
| Copy the DB out | `fly ssh sftp get /data/black_bloc.sqlite3 .\backup.sqlite3` |
| Pause the bot | `flyctl machine stop <id> --app black-bloc` / `start` |
| Stop paying | `fly scale count 0` (keeps the app + volume), `fly apps destroy black-bloc` (does not) |

## Alternatives considered

See [`../info/hosting.md`](../info/hosting.md). Short version: Railway is
equivalent; a $4–6/mo VPS is fine but adds patching duty; Cloudflare Workers
cannot host this bot at all.
