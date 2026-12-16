# Review checklist — traced to real findings in this repo

> **Audience:** every build agent (read BEFORE building) and every review
> agent (score against it). **Status:** TRACKED (owner, 2026-08-31 — was
> local-only until then). **Last verified: 2026-12-16** — item **58** added by the `member-role-universal` third round (a shadow mode keeps the OLD rule acting, it does not reconstruct it from stored marks), and item 57's "freezes holds" clause corrected to point at it; nothing else on this page was re-checked. Before that, item **57** added by the `member-role-universal` review fixes (a rule that changes who counts reaches every re-match path through one follow-up, and ships shadow-first); nothing else on this page was re-checked. Before that, item **56** added by the `member-role-universal` build (a rule that needs a positive fact about a person must tell "not loaded yet" from "no"); nothing else on this page was re-checked. Before that, 2026-12-01 — item **52** added by the `backup-fresh` build (a success check on an output file must prove THIS run wrote it). Before that, 2026-11-29 — item **51** added by the `role-audit` build (a role edit made outside `role_menus.change_roles` must mark itself ours, or the role listener reads it as by hand). Before that, 2026-11-14 — item **50** added by the `pick-later` build (a new reason to keep a role is read by EVERY remover, not only the one named "the one"). Before that, 2026-11-13 — item **49** added by the `temp-roles-menu` dispatch-2 build (a mock aggregate must be read where the seed keeps its data). Before that, item **48** added by the `couch-parts` build (reclassifying who a part IS sweeps every gate that reads the old aggregate). Before that, 2026-10-20 — item **47** added by the `runs-demo` build (paging a table moves its search off the DOM). Before that, 2026-10-20 — item **46** added by the `runs-renamed-collapse` build (a count over rows keyed by a name that can change must fold the renames). Before that, 2026-10-20 — item **45** added by the `runs-loose-search` build (a typed search is word-based, not one substring). Before that, 2026-10-20 — item **44** added by the `runs-genre` build (removing a control must not strand a state only it reached). Before that, 2026-10-12 — item **43** added by the `stale-archive` build (a failures-and-hours rule needs its own stored clock; an empty one starts now). Before that, 2026-10-10 — item **42** added by the `move-damping` build (a live correction can itself be corrected; a far-off run's public posts do not follow the first one), **42 items**; nothing else on this page was re-checked at that pass. Before that, **2026-10-09** — item **41** added by the `ff-actual-durations` fix (a schedule that publishes live corrections is walked by them), **41 items**; nothing else on this page was re-checked at that pass. Before that, **2026-10-09** — item **40** added by the `snippet-radio` fix (Discord's modal option counts), **40 items**; nothing else on this page was re-checked at that pass. Before that, **2026-10-09** — item **39** added by the `modal-labels` fix (Discord's modal length limits), **39 items**; nothing else on this page was re-checked at that pass. Before that, **2026-09-22** — item **38** added by the `spotlight-dates` build (a new precondition on a sweep gates the START of an effect, never the whole tick), **38 items**; nothing else on this page was re-checked at that pass. Before that, **2026-09-19** — the item COUNT was re-counted
> (**37**, 1–37 with none missing) and one standing instruction to builders changed, because
> `TEST_MODE` went off 2026-09-18 16:08:
>
> 🔴 **A BRIEF MUST NO LONGER TELL A BUILD AGENT "TEST_MODE WILL CATCH IT".** Until the lift,
> every brief carried a line saying the guard confined the bot to `#blackbloc-logs`, and a
> builder could reason that a stray post was harmless. It is not: `bot.guard` is `None` on Fly,
> **events, requests and modmail are live to members**, and a feature's own `*_mode` is the only
> brake. ⚠️ **Anything a build makes that POSTS ships `shadow` unless the owner says otherwise**,
> and a `shadow` copy goes to `shadow_channel_id` (`#welcome-test`). Item **37** is the sharpest
> case and is not a coincidence — it was traced to the boot that followed the lift itself.
> ⚠️ **NOT re-checked 2026-09-19:** no item's wording was re-measured against the code, and no
> item's named trace was re-verified; the last such sweep was 2026-09-11 and covered items 1–34.
> ⚠️ **`CLAUDE.md` says "35 items" and is two behind — this file owns the count**, and editing
> `CLAUDE.md` was out of scope for that pass.
> Before that, **2026-09-18** — item **37** added (a reconcile that POSTS
> runs under a lock and re-reads its stored id after taking it), **37 items**, traced to the
> 2026-09-18 16:08 Phoenix boot that posted the front door and the ticket button twice. ⚠️ **Nothing
> else on this page was re-checked at that pass** and no other item's wording was re-measured against
> the code. Before that, **2026-09-17** — item **36** added (every surface a
> member can be on has a `render_again`, and every failure is an `error.*` row), **36 items**; nothing
> else on this page was re-checked at that pass. Before that, **2026-09-11 11:00** — item **35** added (a reversal edits the DECIDED bullet), **35 items**; 08:50 — docs-wide staleness pass.
> **Counted:** the file holds **34** numbered items, 1–34 with none missing (items are NOT
> in numeric order on the page — they are grouped by subject, and that is deliberate; do not
> renumber). **Every item's named trace was checked to still exist on `main` at `1d090e5`:**
> `command_errors.py` (items 8, 29), `settings_store.KEY_TYPES`/`KEY_HELP`/`KEY_CHOICES`
> (33), `logkinds.kind_via` / `bare` / `VIA_WEBSITE` and all three guarding tests in
> `tests/test_logkinds.py` — `test_a_route_never_notes_an_event_its_shared_path_already_logged:439`,
> `test_a_shared_logger_stays_discord_unless_a_route_says_otherwise:549`,
> `test_no_module_builds_the_web_head_for_itself:585` (34), `settings_store.GOLIVE_MODES` and
> `cogs/community/role_menus.py:36 MODES` (15). **Two FIXED:** item 33 told a person to run
> `/settings set-value`, a subcommand retired at the v84 landing (**zero hits in
> `black_bloc/`** today) — it now names the panel; item 20's cost band was the 2026-08 figure
> and is replaced with what builds in this repo actually measured. ⚠️ **NOT re-checked:** the
> *wording* of items 1–32 was not re-traced to the incident that produced it, and no item was
> exercised against Discord or a browser.
> ⚠️ **`CLAUDE.md` says "33 items" — it is one behind; this file owns the count.**
> Before that, **2026-09-03** — items 1–20 are CONFIRMED findings from the Phase 2
> adversarial review (`phase2-design.md` build, commit `ece5e3b`) or an
> incident earlier the same day; 21–33 were added by later phases, and **34**
> (one web write leaves one log row) was added that day from the owner's
> 2026-09-03 double-post report. Generic advice is deliberately absent.

## Test policy and rollout

1. **Every side effect the HTTP guard cannot see** (role add/remove, ban,
   kick, channel create/delete/rename, member move, scheduled event) checks
   `bot.guard` explicitly and, in `shadow`, is logged as `would_…` and NOT
   done. The guard patches `send_message` and `edit_message` only.
2. **A failed action must never share a log kind with a dry run.** `on`-mode
   failure → `<feature>.<action>_failed` with the reason; `shadow` →
   `<feature>.would_<action>`. The owner's verification method is "read the
   log", so these must be distinguishable at a glance.
3. **Reversal must not depend on the mode at reversal time.** If a role was
   added / a channel created / a member moved, record that fact on the row
   and undo it unconditionally later. (Finding: Live role stranded by a mode
   flip mid-stream.)

## State and restarts

4. **Reconcile on `cog_load`.** Any "open" row (session, ticket, temp
   channel, pending event) is re-checked against reality on startup and
   closed/aged out if stale. A deploy can land inside any grace window.
5. **No infinite blocking on a bad row.** Unparseable timestamps and open
   rows older than a sane maximum are treated as ended, never as "still
   open forever".
6. **Read-decide-write races between two triggers** (listener + poller,
   two clicks) get a per-key `asyncio.Lock` AND a DB uniqueness constraint
   (partial unique index on the open state).

## Failure visibility

7. **Wrap transport errors at the client boundary.** `aiohttp.ClientError`,
   `asyncio.TimeoutError`, `OSError` become the client's own error type;
   set an explicit `ClientTimeout`. Callers catch one type.
8. **A slash command must never end in "The application did not respond".**
   The tree error handler (`command_errors.py`) answers with a sentence and
   logs the traceback; commands that touch the DB check `is_connected`.
9. **Status commands show health, not liveness.** `is_running()` is not
   health; show last success time and last error.
10. **Claiming a check that was skipped is a lie.** If validation could not
    run (upstream down), say "could not be checked", not "linked".

## Discord specifics

11. **`allowed_mentions` on every send/edit of interpolated text.** Display
    names, stream titles, event titles, modal fields are attacker-controlled;
    `@everyone` in a nickname must not ping. Allow only the configured ping
    role.
12. **Do the irreversible/important thing first, cosmetics last.** Role
    change and action log before the message edit; a cosmetic failure must
    not abort the state change.
13. **Test/preview commands are ephemeral and never ping.**
14. **Custom emoji are stored as `<:name:id>` strings** and converted with
    `PartialEmoji.from_str` at render time.

## Permissions and Discord limits (Phase 3 review)

21. **"Who can see the staff channel" means COMPUTED permissions**
    (`channel.permissions_for(role).view_channel`), never explicit
    overwrites alone — category inheritance is how most roles see it. An
    empty resolved staff set must refuse to arm any punishing mode, and
    status commands print the resolved count, not "staff only".
22. **Clamp every value that Discord bounds** at the settings validator
    (ban purge 0–7 days, user limit 0–99, timeouts ≤28 d, name lengths) —
    and use the non-deprecated API parameter.
23. **Filter `message.type`** before treating a message as user content;
    system messages (thread created, pins) carry the member as author.
    Trap/gate channels deny thread creation in their overwrites.
24. **Defer before any Discord edit that can be rate-limited** (channel
    name/topic: 2 per 10 min) — discord.py sleeps through 429s and the
    3-second interaction window expires.
25. **Anything that only reconciles on startup also reconciles on a loop**
    (5 min) — a long-lived process never restarts on its own.
26. **Every list-typed setting has a way to remove an entry** (`forget`
    command + `on_guild_channel_delete` listener); setup refuses to append
    a duplicate and says how to forget the old one.
27. **Emptiness/occupancy from `channel.voice_states`, not
    `channel.members`** (the cache can be incomplete).

## Loops and library exceptions (Phase 4 review)

28. **Every `tasks.loop` has an `@loop.error` handler that logs and
    restarts it**, and records `last_ok_at` / `last_error` shown by the
    feature's status command. discord.py re-raises non-HTTP exceptions
    out of a loop and the loop stops for the life of the process.
29. **discord.py raises bare `ValueError`/`TypeError` for state and
    argument errors** (e.g. `ScheduledEvent.cancel()` on a live event) —
    catch the shared tuple in `command_errors.py`, not `HTTPException`
    alone. Check the installed library source, not memory.
30. **Components and modals do not use `tree.on_error`** — every
    `View`/`DynamicItem`/`Modal` that defers gets an `on_error` that
    answers with a sentence (the shared mixin), or the user sees a
    permanent spinner.
31. **Due-row sweeps age out** — a row whose window has fully passed is
    finished without acting; late actions have a maximum lateness.
32. **Reconcile skips `guild.unavailable`** and needs two consecutive
    misses before an irreversible cancel.

## Code shape

15. **One fact, one home** — a constant that exists in two modules is a bug
    (dead `MODES` vs `GOLIVE_MODES`).
16. **Two members must not be able to claim the same external identity**
    (Twitch login, etc.) silently; refuse with a sentence.
17. **Template rendering from staff-editable text** catches `Exception` and
    falls back to the default template with a log line.

## Process (from the day's incidents)

18. Bash tool commands that are long/heredoc-heavy trip Windows Defender's
    ClickFix signature — use script files + PowerShell.
19. A directory/Docker deploy ships the working tree: never deploy while a
    builder has uncommitted files; never run two builders in one tree.
20. Subagent cost is invisible until it lands — read usage before dispatch
    and after landing. ⚠️ **Measured in THIS repo, not estimated:** a
    one-subsystem build 279k; the panel builds 370k (`automod`), 441k
    (`chat`), 473k (`raidtrain`), 529k (`role-menus`) — several of them
    **over their own 300–500k estimates**. **2026-09-16, six builds in one day, every one over its band:** guides G1 core 478k (est. 200–280k), G2 pages 469k (220–320k), posts base 569k (300–420k), posts shadow 367k (100–160k), modmail doors 508k (180–260k), guides mark-all-stale 223k (80–140k) — **1.7–2.8× the estimate, every time**; a web research agent was 141k. Estimate by the measured shape, then double it. A multi-layer build is the
    expensive shape; a research or lookup agent is not.

33. **Is every decision this change introduces configurable from BOTH the dashboard and the bot?** (owner rule 2026-08-27: "all decisions we make here can be configured in dashboard and with bot"). A decided default is a registry key (`KEY_TYPES`/`KEY_HELP`/`KEY_CHOICES`), which gives the dashboard's Settings page + the `/settings` panel's own key card for free (⚠️ `/settings set-value` was retired at the v84 landing — do not tell anyone to run it); a per-item choice (menu approval, poll anonymity, request status) needs a slash subcommand AND a dashboard control. Traced to: Phase 12 log levels, Phase 9 approval fields, Phase 10 per-poll flags — all built that way; the rule stops the next one from being a constant.

34. **A web route that calls a shared path which already logs passes `via=VIA_WEBSITE` and never `note()`s the same event again.** One write leaves ONE `action_log` row and ONE Discord embed. The shared function takes a keyword-only `via: str = VIA_DISCORD`, builds its kind with `logkinds.kind_via(kind, via)` — the single inverse of `bare()`, never a hand-rolled `f"{WEB}."` — and records `details["via"] = via`; the route passes `via=VIA_WEBSITE` and deletes its own `note()`. `note()` stays ONLY where the route is the sole logger (`web.request.filed`, `web.request.updated`, comments, withdraw, the raid-train and role-menu CRUD). Consequential rows the bot emits on its own (`request.dm_failed`, `request.notify_failed`, `modmail.place_kept`) keep their bare kind — only the actor's action row takes the head. Traced to: owner, 2026-09-03, "The app double posted all messages with a web.request and a request" — `apply_decision` logged `request.done` and the route noted `web.request.done` on top of it, in 8 route files. Guarded by `tests/test_logkinds.py::test_a_route_never_notes_an_event_its_shared_path_already_logged` (an AST walk of `api/tools/*.py`), `::test_no_module_builds_the_web_head_for_itself` and `::test_a_shared_logger_stays_discord_unless_a_route_says_otherwise`.

35. **A change that REVERSES a decision edits the DECIDED bullet that recorded it, in the same commit.** A design doc's `DECIDED` / ✅ bullet is the doc a later session reads first; a reversal that lives only in a commit message or a `DONE.md` entry leaves the bullet asserting the opposite of what runs. Strike the old text (`~~…~~`), write the new decision beside it with the date and the commit that reversed it, and leave the reasoning — a bullet that says *why* it flipped is the only thing that stops the third session flipping it back. Traced to: the 2026-09-11 docs pass found fork **I-A2** and the automod / chat / birthdays / role-menus *"does not vanish when off"* bullets still DECIDED the pre-v78 way, eight days after `3429233` (v78, `HIDDEN_WHEN_OFF`) reversed all of them with the reversal recorded only in its commit message; slices D and F annotated them by hand. Not machine-guarded — a reviewer reads the design doc's DECIDED bullets against the diff.

36. **Every surface a member can be on has a `render_again`, so an error offers Try again — and every failure is an `error.*` action-log row.** A panel is built with `Panel(..., again=<a `Move`: (interaction, previous)>)`, a modal borrows its `previous`'s, and `command_errors.render_again_of` finds it; without one the member gets today's plain sentence and a stale card with nothing to press. The re-render goes through the interaction the member was ALREADY on (so `edit_original_response` reaches the card they were looking at, not the error message), which is why `error_retry_minutes` defaults to 10 and is capped at 30 — Discord closes that token at 15. The row half: `record()` writes `error.command` / `error.panel` / `error.modal` / `error.button` with `where` / `error` / `message` / `step` / `interaction`, all four IMPORTANT and headed `core`, and ⚠️ **never a member's words** — no modal field values, no message content, and an `HTTPException` reduced to Discord's own code and text. `record` must never raise; the Python traceback stays as the floor. Traced to: the zone-picker crash of 2026-09-17 17:15 (`panels.opened` deferred twice — fixed in v130), which fired for **every** member whose first Propose had to ask for a time zone: their zone WAS stored and a second Propose would have worked, nobody could know that, most started over, and there was **no row anywhere** for staff to see. Guarded by `tests/test_command_errors.py` and `tests/cogs/community/test_events.py::test_a_zone_picker_crash_offers_try_again_and_the_draft_comes_back_with_the_title`.

37. **A reconcile that POSTS runs under a lock, and re-reads its stored id AFTER taking it — `on_ready` and the loop's first tick must not both post.** A boot starts up to THREE of them (`cog_load` calls `reconcile()` then `_reconcile_loop.start()`; `on_ready` calls it again; the loop's own first tick is a third), so "it re-reads the stored message id before posting" is not enough — two runs can both read *nothing is posted* before either writes. Use `black_bloc/loops.py:Reconciler`: one `asyncio.Lock` per cog, the state read INSIDE it, `skip_if_recent=True` on the `on_ready` path only (the sweep's own tick never skips), and `stamp=False` for a single-guild re-post so it does not close the window on a sweep that never ran. The same rule covers a reconcile that WRITES rather than posts — a doubled row is the same bug with a cheaper symptom. Traced to: **2026-09-18 16:08 Phoenix**, the boot that followed the TEST_MODE lift — `frontdoor.posted` at 23:08:28.529Z *and* 23:08:29.352Z, `modmail.panel_posted` at 23:08:28.110Z *and* 23:08:28.589Z, one `frontdoor.ticket_button_hidden` for the first button only, and **two front doors plus an orphaned ticket button in `#welcome`** that the owner's conductor deleted by hand; the events reconcile was writing two `event.room_forgotten` rows per event from the same race. Guarded by `tests/test_loops.py` (the helper), and by `tests/cogs/community/test_frontdoor.py::test_two_reconciles_at_boot_post_exactly_one_door`, `tests/cogs/moderation/test_modmail.py::test_two_reconciles_at_boot_post_exactly_one_ticket_button` and `tests/cogs/community/test_events.py::test_two_reconciles_at_boot_forget_a_gone_room_once` — each fails with the incident's own doubled rows when the lock is removed. Design: [`front-door-design.md`](front-door-design.md) ▸ Deviations ▸ **14**.

38. **A new precondition on a sweep gates the START of an effect, never the whole tick — an effect already in flight must still be carried to its end.** Adding *"skip this row while X"* to a poll loop is one line and reads obviously correct; what it silently also skips is every LATER stage of something the loop already began — the end, the unpin, the past-tense edit, the cleanup. The row then holds an open session for ever and the post stays pinned in a public channel with nobody to close it. **The rule: put the guard after the state is read, and condition it on there being nothing in flight** (`if session is None and <new condition>: return`), so a row that is mid-effect is carried exactly as it was. Traced to: the `spotlight-dates` build, 2026-09-22 — a scheduled spotlight (its start still ahead) must not be ANNOUNCED, but staff can set a future start on a channel that is live right now, and the first draft's row-level skip would have stranded that announcement posted, pinned and never edited. Guarded by `tests/cogs/content/test_spotlight.py::test_a_start_set_mid_stream_never_strands_the_announcement_that_is_out`. The same shape is waiting in every other sweep that grew a condition: an opt-out, a mode going `off`, a pause switch. Item 3 is its cousin — *reversal must not depend on the mode at reversal time* — and this is the version for a loop rather than a stored flag.

39. **Every word in a modal fits Discord's length limits: a Label `text`, a TextInput `label` and the modal `title` at most 45 characters; a Label `description`, a TextInput `placeholder` and an option label or description at most 100 (a select placeholder 150).** Discord refuses the WHOLE modal with `400 (50035) Invalid Form Body … Must be between 1 and 45 in length`, and discord.py does not check any of it, so a too-long label passes every unit test and breaks the form only against real Discord. Guidance that will not fit goes in the Label's `description=` or the input's `placeholder=`, not the label. Traced to: `/poll` ▸ New poll refused on Fly at 13:35:05Z, 13:35:24Z and 13:36:52Z on 2026-10-09 (`polls.py` `NewPollModal`, `"How many hours? (blank for the server default)"`, 46 characters since `6dcb7e54`, 2026-09-03); the sweep that followed found nine more over the cap in events, chat notes and modmail. Guarded by `tests/test_modal_limits.py::test_every_modal_that_builds_fits_discords_length_limits` (builds every modal and walks its payload) and `::test_every_literal_modal_word_fits_discords_length_limits` (static scan of every modal call site, for branches and constructors the first cannot reach).

40. **A modal option group built from data stays inside Discord's option COUNTS: a `RadioGroup` 2-10 options, a `CheckboxGroup` 1-10, a string `Select` 1-25.** Item 39's twin — Discord refuses the WHOLE modal with `400 (50035) Invalid Form Body … options: Must be between 2 and 10 in length`, discord.py checks none of it, and the fault only shows at a row count tests rarely build (exactly one saved reply, exactly one option). A picker built from rows picks its shape from the COUNT: the `RadioGroup` only inside 2-10, a `Select` outside it, and no picker row at all for zero. Traced to: **Reply on practice ticket #6 refused on Fly at 15:24:44Z 2026-10-09** with exactly one saved reply (`form-test`) — `modmail.py` `snippet_picker` returned a one-option `RadioGroup` for 1-10 replies, so every Reply / Reply as Staff form broke while a server had one saved reply. Guarded by `tests/test_modal_limits.py::test_every_modal_that_builds_fits_discords_length_limits` (now also counts every built group's options), `tests/cogs/moderation/test_modmail.py::test_the_saved_reply_picker_stays_inside_discords_option_counts` (0, 1, 2, 10, 11, 26 rows) and `tests/cogs/community/test_polls.py::test_a_single_option_vote_never_builds_a_one_option_radio_group`.

41. **A schedule source that publishes live corrections is walked by them, and read often enough while live to use them.** If the organiser writes what really happened (Fastest Furs `actualDuration` on each finished item), a walk of the PLANNED lengths posts every later run at the planned time however early or late the event runs, and a 30-minute read cannot catch a run that started 40 minutes early: use the correction where present and give the source a live cadence (`marathon_sources.PUBLISHES_ACTUALS`, `marathon_live_poll_minutes`). Traced to: Mathcat's run, Fastest Furs Fall Fest 2026, posted live 22:20:59Z on 2026-10-09 while it started ~21:40Z. Guarded by `tests/test_marathon_fastestfurs.py::test_a_finished_item_moves_the_clock_by_its_actual_duration_not_the_plan` and `tests/test_marathon.py::test_a_live_marathon_whose_schedule_writes_actuals_reads_at_the_live_cadence`.

42. **A live correction from the source can itself be corrected minutes later; a public post about a run hours away does not follow the first one.** A source that writes actuals by hand or by a button writes wrong ones and fixes them (Fastest Furs: `actualDuration` 0 then 3,600; 18,262 then 15,262, each fixed within 3 minutes), and a 1-minute read publishes both. Traced to: run 63, Fastest Furs Fall Fest 2026, four reminder edits 00:04–01:05Z on 2026-10-11. Guarded by `tests/cogs/content/test_marathon_damping.py::test_a_wrong_start_put_right_on_the_next_read_edits_nothing_and_logs_no_move` and `::test_read_every_minute_the_hour_as_it_stood_is_quiet_only_from_four_reads` (the rule is `black_bloc/marathon_damping.py`; anything new that prints a run's start reads `shown_start`, never `scheduled_at`).

43. **A rule that waits N failures AND T hours needs a stored time its own failure path does not overwrite, and an empty value from before the column means "the clock starts now", never "long ago".** `last_fetched_at` is rewritten by every failed read, so it cannot be the start of an unreadable stretch; and falling back to `added_at` on a row that predates the new column would have archived a marathon at the first tick after the deploy. Traced to: the `stale-archive` build, 2026-10-12 (marathon 17 already stood at 3 failures on the live server). Guard: `tests/cogs/content/test_marathon_stale.py::test_a_row_from_before_the_column_is_not_archived_at_the_first_tick`. Design: [`marathon-stale-archive-design.md`](marathon-stale-archive-design.md).

44. **Removing a filter, tab or view must not strand a state only it reached.** Before a control is dropped, list what it was the ONLY way to see; a stored decision staff can no longer see is one they can no longer reverse. Traced to: the `runs-genre` build, 2026-10-20 — the owner's *"The how category seems useless"* removed the How chip row, whose *Removed* chip was the only way to show a removed tracked run and so the only way to its Restore; the build kept a *Removed (N)* chip (`site/public/assets/page-runs.js` `paintFilters`). Not machine-guarded; the reviewer asks "what could only be reached through this?" of every removed control.

45. **A search a person types is word-based, never one substring of the whole text.** A box or `/command` that answers "nothing matches" unless the typed text appears verbatim fails the person who half-remembers the name: words in another order, an abbreviation (*DKC2*), a typo, a series or a runner. Match each typed word on its own (prefix, one edit for longer words, initials), against ONE haystack built in one place and shipped to every surface that searches it, and offer the nearest names when nothing matches. Traced to: the owner, 2026-10-20 08:1x — *"if you dont know the exact name it doesnt work"* — about `/runs`, whose `lookup` and the runs page's `?q=` were substring tests. Guarded by `tests/test_runs_search.py` and `site/mock/listfilter.test.mjs` on the shared `tests/fixtures/runs/search.json`, and `tests/test_baf_runs.py::test_lookup_finds_a_game_by_initials_words_in_any_order_runner_and_event`. Rule: `black_bloc/runs_search.py` (`listfilter.js:runsMatches`); design: [`baf-runs-design.md`](baf-runs-design.md) *Loose search*.

46. **A count over rows keyed by a name that can change must fold the renames.** When a source keys its rows by a mutable label (a Hotfix run's `external_id` is `game/category`), one real thing can become several rows after a rename. Any view that COUNTS those rows ("times featured", "seen N times") will count it twice unless it folds them. Fold them in ONE place that every surface reads, never once per surface. Keep a staff exclusion visible and restorable, and make sure Remove on the surviving row does not bring an older rename back. Traced to: the owner, 2026-10-20 08:5x — *"fix the duplicate"* (Game Masters' Donkey Kong Country 2 counted twice after the sheet renamed its category mid-show; runs 171–173). Guard: `tests/test_baf_runs.py` `test_a_run_the_sheet_renamed_mid_show_is_one_row_and_the_newest_id_wins` and the fold tests after it; `baf_runs.fold`; [`baf-runs-design.md`](baf-runs-design.md) *Folding renamed tracked runs*.

47. **Paging a table moves its search off the DOM.** The shared `table()` search box hides rows that are already drawn, so once a view draws only one page, that box searches only the page on screen and answers *nothing matches* for a row on page 3. A paged view filters its DATA (state, in the hash) before it slices the page, and every filter, search, sort or view change goes back to page 1. Traced to: the `runs-demo` build, 2026-10-20 — the Games view's `table(..., { search: true })` would have searched 100 of ~120 games once `runs_page_size` paged it; it now searches through `state.gamesQuery` (`gq=`) in `page-runs.js` `paintGames`. Guarded by `site/mock/runs-state.test.mjs` (every filter change resets the page). Design: [`baf-runs-design.md`](baf-runs-design.md) *Demo mode and pagination*.

48. **Reclassifying who a part IS must sweep every gate that reads the old aggregate, not only the tests that name the part.** Request #16's design named three "not a host, so a runner" tests (`role_of`, `is_runner_run`, the overlay), but every posting path — thread reminders, shoutouts, runner thread posts, fan-role pings — was gated on `mt.is_ours(row)`, which a matched commentator satisfied; fixing the three named sites alone would still have reminded and shouted run 297's couch. Before building, grep every consumer of the aggregate (`is_ours`, `ours(`, `member_ids`) and say per consumer whether it LISTS (leave it) or POSTS (gate it); give the posting gates one helper (`marathon_announce.posted`) instead of a check per site, and test the end-to-end walk (every mark, live, done) for the reclassified part, not just the predicate. Traced to the `couch-parts` build, 2026-11-13.

49. **A mock count must be read where the mock's seed actually keeps the data, and a seed must reach every state the page draws.** 1b's mock counted a role menu's wearers from `MEMBERS[].roles`, a field no seed row has (roles live on `ROSTER.role_ids`), so `wearing` was 0 for every menu: every confirm said *0 people*, Delete's *still ends … people wear its roles* refusal was unreachable, and no seeded menu was bound, held or ended — the page would have "passed" by eye while never drawing the states it exists for. `check.mjs` cannot catch it (the KEY is present; only its value is wrong). Before verifying a page on the mock, read each aggregate the page shows against the seed (one curl of the route) and seed one row per state. Traced to: the `temp-roles-menu` dispatch-2 build, 2026-11-13 (`site/mock/server.mjs` `menuWearers`, the `btb-2027` / `volunteers` / `fall-fest-crew` / `halo-fest-crew` seeds).

50. **A new reason to KEEP something is read by every path that removes it, not only by the function the design calls "the one".** "`end_plan` is the ONE function that decides what an end takes" was true of event ENDS, and adding waiting pairs there made the end pass, both confirms and the API's questions agree — while *Take roles off…*, the site list's take-off (`take_event_role`, deciding with its own `keepers` set) and ending one ad-hoc grant (`revoke_grant`, with `kept_elsewhere`) would still have stripped a role somebody was waiting on. Before shipping a new "keep" rule, grep every caller of `change_roles(…, to_remove)` (and every route that reaches one) and name which keep-set each reads; a remover that reads a different set is either brought onto the shared one or written down as deliberately different. Traced to: the `pick-later` build, 2026-11-14 (caught at planning by review, not in production; `role_menus.take_event_role`, `revoke_grant`, `held_elsewhere`).

51. **A role edit Black Bloc makes outside `role_menus.change_roles` writes `rolegrants.remember_change` first (and `forget_change` when Discord refuses), or `RoleMenus.on_member_update` reads it as a change made by hand.** That listener logs `role.changed_by_hand`, closes the person's open grants as `by_hand` (overwriting the remover's own end reason), ends their waits and, for a timed-list role that came BACK, posts the "which event?" prompt. A bare `member.remove_roles` / `add_roles` / `pings.wear` does none of the marking. Traced to: the `role-audit` build, 2026-11-29 (caught at planning; the audit's removals and Revert's re-adds now mark themselves — `role_audit_act._remove`, `_put_back`). ⚠️ `pings.wear` itself still does not mark, so an ordinary `/pings` follow or unfollow is read as by hand today (not fixed by that build). Guarded by `tests/test_role_audit_act.py::test_the_audits_own_removal_is_not_read_as_a_change_made_by_hand`, which drives the real listener with the before/after member.

52. **A success check that tests for an output file must prove THIS run wrote it.** `scripts/backup_db.ps1` pulled straight onto `backup-<date>.sqlite3` and called "the file exists and is over 10,000 bytes" success, so a run that pulled nothing after an earlier same-day run logged `ok` for the old file (measured 2026-10-03; the same held for the `guides-<date>.tar` *shots* line, and a stale remote snapshot could be fetched as fresh). Write to a unique temporary name, verify that file (size, format header, an integrity read), and only then move it onto the final name; a rejected pull deletes its temp file, keeps the earlier one and says so. Ask of every "it exists, so it worked" check: would it still pass if this run did nothing? Traced to: the `backup-fresh` build, 2026-12-01. Guarded by `tests/scripts/test_backup_db.py::test_b_an_empty_pull_never_reports_the_earlier_file_as_ok`, which fails against the old script.

53. **A connection to a database that must already exist opens it read-only by URI (`Path(p).resolve().as_uri()` + `?mode=ro`, `uri=True`), never a plain `sqlite3.connect(p)`, which creates an empty database at a wrong or vanished path and lets the caller report success on it.** Not `immutable=1` on a database something else is writing. Do not build the URI by hand: a `#` or `?` in the path cuts off `mode=ro` and opens or creates a different file. A read-only open of a WAL database nobody else has open leaves an empty `-wal` and a `-shm` behind until the next writer closes. Traced to: the `snapshot-ro` fix, 2026-12-03 (`black_bloc/dbsnapshot.py` `snapshot`). Guarded by `tests/test_dbsnapshot.py::test_a_missing_source_raises_and_creates_nothing`, which fails against the old code.

54. **A rule that excuses people from another rule is applied inside the same computation and BEFORE any rule added after it, and every listener that compared raw roles is changed to compare the person's real standing.** Otherwise a role change that only flips the excuse never re-matches. Traced to: `optout-except`, 2026-12-03 (`black_bloc/marathon_announce.py` `left_by_optout`). Guarded by `tests/cogs/content/test_marathon_announce.py::test_putting_on_or_taking_off_the_higher_role_rematches_at_once`.

55. **A site script's every name resolves: `node site/mock/undef.mjs` is green, and a new page-defined global goes into its `PAGE` allowlist, never by loosening the check.** A gate step that found nothing to check, or whose own process did not finish, is RED and says it did not run - a green that checked nothing is the one unacceptable outcome. Traced to: the v160 `foldout` page that parsed, passed the gate and died at render (2026-09-23), and the `gate-undef` review, 2026-12-03 (an empty target exited 0). Guarded by `site/mock/undef.test.mjs`.

56. **A rule that now needs a POSITIVE fact about a person (wears a role, is in the server) must tell "Discord has not sent the member list yet" apart from "they are not here / not wearing it", and while it cannot tell it changes nobody's standing in either direction.** A left-out SET built from `guild.members` fails open on a cold cache (nobody in it), which was harmless while the rule only excluded wearers of a role; flip the rule to "only wearers count" and the same cold cache fails CLOSED — a reconcile at boot before chunking would un-BaF everyone, take down the public posts, stop runner posts and untrack shows, then put them all back minutes later. Gate on `membership.loaded(guild)` (`guild.chunked` and not `guild.unavailable`), carry each stored answer while it is false (`NotOurs.holds(user_id, was_held)`), and make the match a positive test where it is made, so someone who has LEFT is not waved through by being absent from an exclusion set. Traced to: the `member-role-universal` build, 2026-12-16 (caught at planning; `black_bloc/membership.py` `Roster.standing`, `black_bloc/marathon_announce.py` `NotOurs`). Guarded by `tests/cogs/content/test_marathon_announce.py::test_an_unloaded_member_list_takes_nobody_out_and_lets_nobody_back`, `tests/test_marathon.py::test_an_unloaded_member_list_keeps_each_stored_answer_and_takes_nobody_new_out` and `::test_a_paired_person_who_has_left_the_server_is_held_out_though_no_set_lists_them`.

57. **A rule that changes who counts reaches people through EVERY path that re-matches, and each path runs the same follow-up (posts follow, one log row) — and a rule change that can take posts down ships shadow-first.** The Member rule was first wired only into `role_rematch` (key change, role update, leave, ready). A schedule read rematched on its own (`apply` → `self.rematch`): it held a non-Member out and edited and unpinned the runner post, the highlight stayed up and nothing was logged; the `role_rematch` that ran after it at ready saw no difference and skipped. Grep every caller of the matcher's writer (`cog.rematch`) and name which follow-up each runs; one helper owns the before/after diff, `followed()` and the log row (`cogs/content/marathon_announce.rule_rematch`), and on a schedule read it passes only the people the rule MOVED (`held ^ now_held`) so a schedule change cannot undo a staff hand removal; staff moves (pairing, unpairing, BaF names) go through it too. Swapping the order of two calls at ready is not a fix: the ticker's first tick also starts at ready. And because the live key was already set, the first boot would have acted on everyone unseen: a new exclusion goes off → shadow (lists who it would hold, logs once per change, acts on nothing new — and keeps the OLD rule acting whole, item 58; round two's "freeze the stored holds" leaked) → on, flipped by staff. Traced to: the `member-role-universal` review, 2026-12-16 (`marathon_member_rule_mode`, `rule_rematch`). Guarded by `tests/cogs/content/test_marathon_announce.py::test_a_schedule_read_at_ready_holds_a_non_member_out_logged_with_posts_following` (real tick, fails against the old `apply`), `::test_a_schedule_read_lets_back_a_member_whose_update_was_missed_highlight_too` and `::test_in_shadow_the_member_rule_changes_nobody_and_lists_who_it_would_hold`.

58. **A shadow mode for a rule that REPLACES an older rule keeps the older rule ACTING, whole — its predicate and every trigger — and only computes the new one; it never reconstructs the old answers from stored marks.** Round two of the Member rule "froze" stored holds (a hold stands while the person is still not a Member, nobody new is held). A stored mark exists only where a row was already matched, so every path that makes a FRESH answer leaked a person the live rule holds back to BaF, with posts going up: a schedule that adds a run, a pairing removed and made again, a fresh match outside the stored rows (Hotfix `people_on_blocks`, the runs import `baf_runs._matcher`), the first read of a new marathon, a respelled name or changed part, a Twitch relink, a cleared override. Restore the old predicate and its triggers from `main` (`git show main:<path>`, not re-derived), read the shared inputs through the new single home, and prove it DIFFERENTIALLY: each scenario's standing compared with the old predicate written out in the test, over both modes, and run against the leaking commit to see it fail. Triggers the old release did not have (ready, leave) must not act in shadow either. And a migration that retires the old rule's setting COPIES it rather than moving it, or a rollback silently turns the old rule off. Traced to: the `member-role-universal` second review, 2026-12-16 (`black_bloc/marathon_announce.py` `not_ours`, `storage/db.py` `_fold_the_member_roles`). Guarded by `tests/cogs/content/test_marathon_announce.py::test_main_rule_a_new_run_naming_a_held_person`, `::test_main_rule_a_pairing_removed_and_made_again` and `::test_main_rule_a_fresh_match_through_hotfix_and_the_runs_import` (each fails on `9fff7a97`), and `tests/storage/test_db.py::test_schema_115_copies_once_even_after_a_rollback_stamps_the_file_114`.
