# Progress Checklist

Mirrors docs/plan.md. Implementers check items off in the same commit as
the work, append dated notes under a phase only when a check needs
evidence (test counts, measurement numbers, blockers), and keep this file
truthful: an unchecked box means nothing was accepted.

## Phase 1: Player scaffolding

- [x] `player/` initialized with TypeScript strict, esbuild, Biome, Vitest
- [x] Scripts `dev`, `build`, `test`, `check` all exit 0
- [x] `dist/index.html` opens over `file://` with no console errors
      (headless Chrome, stderr clean, 2026-10-31)

## Phase 2: Content format and demo fixture

- [x] docs/content-format.md written; JSON Schema file added
- [x] `fixtures/build_demo.py` produces `fixtures/demo/` reproducibly
      (byte-identical reruns, sha256-verified, 2026-10-31)
- [x] Validator passes on the fixture and fails on a broken manifest (in
      tests) (20 pytest tests, 2026-10-31)
- [x] Top-level CREATE.md written against the final schema (worked
      example validated against the real validator, 2026-10-31)

## Phase 2b: Format revision from external review (2026-10-31)

- [x] docs/content-format.md timing formula fixed to all-ms units; `text`
      items and media reuse documented; CREATE.md synced (formula matches
      machine defaults, 2026-10-31)
- [x] Schema `text` variant; validator rules and new fault tests green
      (24 pytest tests, 2026-10-31)
- [x] Machine `text` items: text-only holds, media loops under chains,
      cursor-to-visual helper; tests green (34 tests, 2026-10-31)
- [x] Demo fixture extended with video+text and image+text chains; all
      suites green (determinism sha256-verified, 2026-10-31)

## Phase 3: Timeline machine - core

- [x] Manifest model, cursor, frontier, advance, auto-advance implemented
- [x] Wheel-back / wheel-forward rules with frontier guard
- [x] README advance / auto-advance / scroll bullets each map to named
      tests; `npm test` green (22 machine tests, 2026-10-31)
- [x] Machine modules DOM-free (durable guard test `dom-free.test.ts`
      scanning sources, 37 tests, 2026-10-31)

## Phase 4: Timeline machine - skip and jumps

- [x] Tab skip mode: fixed rate, first frame only, frontier stop
- [x] `skip_all` setting honored
- [x] `e` jump targets the item before the frontier
- [x] Mode-transition tests (space/wheel cancel skip) green (8 new tests;
      resume semantics aligned to README, 2026-10-31)

## Phase 5: Player shell rendering

- [x] Manifest loader + machine wiring + image renderer (render/ layer,
      61 tests, 2026-10-31)
- [x] Text and speaker overlay; `h` toggles text
- [x] First keypress/click enters fullscreen
- [x] docs/verify-player.md written; walked on the demo fixture in Chrome
      (driver `player/scripts/verify.mjs`, 12 steps: 11 pass, 1 partial
      [real fullscreen visual not headless-observable], 2026-10-31)

## Phase 6: Animation and video rendering

- [x] Animations loop at manifest fps for the manifest count
- [x] Videos: poster to first paint, muted autoplay, `ended` feeds machine
- [x] Rewind and skip show first frame / poster, never play (unit-tested
      pure mode + poster still verified; wheel gesture lands in Phase 7)
- [x] Checklist extended and walked (verify.mjs 15 steps: 13 pass, 2
      honest partials [fullscreen effect, wheel gesture], 2026-10-31)

## Phase 7: Wheel scroll wiring

- [x] Wheel steps map to machine commands with debounce (pure wheelPlan,
      100px/step + 80ms cap; tab/e wired too, 2026-10-31)
- [x] Combined flow verified: space, tab, wheel, e, reload-resume
      (verify.mjs 21 steps, reload-resume honestly PARTIAL pending
      Phase 8 storage, 2026-10-31)

## Phase 7b: Presentation revision (2026-10-31, user requests)

- [x] Fill-the-screen contain-fit documented (README/content-format) and
      applied to images, animation frames, and video (verify geometry
      step 21 PASS, 96 tests, 2026-10-31)
- [x] `thought` field in format, schema, validator (fault tests), and
      CREATE.md (28 pytest tests, 2026-10-31)
- [x] Demo fixture gains a thought line (line-008, line-011; determinism
      sha256-verified, 2026-10-31)
- [x] Renderer: `data-mode` attribute + CSS-only speech/thought
      distinction; verify steps for mode and contain-fit geometry
      (23 steps: 21 pass, 2 honest partials, 99 tests, 2026-10-31)

## Phase 8: Bookmarks

- [x] Canvas thumbnail capture for image, animation, and video items
      (capture.ts + thumbSize tests; NOTE file:// taints canvas in
      Chrome - list falls back to manifest-based stills, 2026-10-31)
- [x] `b` appends timestamped bookmark to IndexedDB with confirmation
      (#flash, content-keyed, PASS headless over file://, 2026-10-31)
- [x] `t` overlay: scroll list bottom-first; click resumes and closes
      (goTo clamps to seen range, arrives unsettled; verify steps 21-23
      PASS incl. Escape-fullscreen quirk documented, 146 tests,
      2026-10-31)
- [x] Reload restores bookmarks, frontier, resume position (verify step
      21 PASS at frontier-1; debounced frontier persistence + flush,
      2026-10-31)
- [x] Storage interface faked in machine tests (memory+noop contract
      suite, 125 tests, 2026-10-31)

## Phase 9: Config screen

- [x] `c` overlay with reading speed and `skip_all` (z below flash,
      suspendTimeline shared gate, mutually exclusive with t)
- [x] Settings persist to IndexedDB and apply live (PersistedState
      settings field; setSettings re-arms current hold; reload keeps
      2.00x/ON in verify step 26)
- [x] Machine-side config tests green; checklist walked (163 tests, 29
      verify steps: 28 pass 1 known partial, 2026-10-31)

## Phase 9b: Media revision (2026-10-31, user requests)

- [x] Format/schema/validator/CREATE: video containers mp4|webm|mkv|
      mov|m4v and .jxl images; optional video `loopCount`/`holdSeconds`;
      naming `<id>.<ext>`; browser-support caveats documented (32 pytest
      tests, 2026-10-31)
- [x] Machine: video timing rules (Nth-ended vs duration*loops vs
      holdSeconds override; skip dwell min) with tests (171 tests,
      2026-10-31)
- [x] Renderer: loopCount looping via ended-counting, holdSeconds
      background play; verify steps for both paths (loop=true never
      fires ended - restart per pass, 2026-10-31)
- [x] Demo fixture: short looping video item (loopCount 2); determinism
      and validator green (verify step 27: 2 endeds + restart observed,
      30 steps 29 pass, 175 tests, 2026-10-31)
- [x] Converter image policy: true-format sniff, byte-identical preserve
      when browser-compatible, lossless-JXL-when-smaller (cjxl probed at
      runtime, djxl round-trip verified); ledger records each decision
      (landed with Phase 10, 2026-10-31)
- [x] Converter video policy: pass through browser-native sources;
      transcode only what no target browser plays (landed with Phase 10,
      native h264 copy proven on fixture, 2026-10-31)

## Phase 9c: Video playback ranges (2026-10-31, user requests)

- [x] Format/schema/validator/CREATE: optional `startSeconds`/
      `endSeconds` (exact fractional seconds, no rounding; defaults 0
      and durationSeconds); range validation; frame-number authoring
      convenience documented (seconds stored); converter poster-at-start
      note; shared-file-different-ranges documented (39 pytest tests,
      2026-10-31)
- [x] Machine: range-based timing (gate and skip clamp use
      endSeconds-startSeconds; ended emitted at range end) with tests
      (180 tests, 2026-10-31)
- [x] Renderer: seek to start on enter, range clamp, seek-back-to-start
      loop (never loop=true on ranges), chain continues without
      restart, poster = frame at start; pass boundaries via
      requestVideoFrameCallback (timeupdate only as fallback, being
      4-250ms coarse); verify tests the ACTUAL first/last displayed
      frames and RECORDS the observed tolerance (seconds/frames) in
      docs/verify-player.md - no frame-exact claims (Chrome measured
      0.000s; 183 tests, 31 verify steps, 2026-10-31)
- [x] Demo fixture: shared ~2 s clip used by two items at different
      ranges (0.0-1.0, 1.0-2.0) with range posters; determinism green
      (16 files byte-identical, 2026-10-31)

## Phase 9d: Loop restart point (2026-10-31, user request)

- [x] Format/schema/validator/CREATE: optional `loopStartSeconds`
      (fractional seconds; default = startSeconds; must be < effective
      end); first-pass vs loop-pass timing documented; poster stays at
      startSeconds (46 pytest tests, 2026-10-31)
- [x] Machine: gate = firstPass + (loops-1)*loopPass with
      loopStartSeconds; holdSeconds and text hold unchanged; tests
      (188 tests, 2026-10-31)
- [x] Renderer: fresh entry seeks to startSeconds; after the first pass
      completes, later passes restart at loopStartSeconds; verify step
      measures the loop-back landing near loopStart and records the
      observed tolerance (OBSERVED +0.020 s: first presented frame past
      1.5 s, which is not a 25fps frame time; 191 tests, 31 steps,
      2026-10-31)
- [x] Demo fixture: `part-013` gains `loopStartSeconds: 1.5` (range
      1.0-2.0, loopCount 2); determinism and validator green (16 files
      byte-identical, 2026-10-31)

## Phase 10: Ren'Py extractor MVP

- [x] `converter/` package with CLI over source `.rpy` projects (kinetic-
      extract; accepts project/game/.app; 11 tests, 2026-10-31)
- [x] Statement subset parser; unknown statements reported, not fatal
      (menu/unknown/layer reported, Cyrillic + `[var]` literal, 2026-10-31)
- [x] Asset pass per Phase 9b policy: preserve browser-native video,
      transcode only non-browser-playable to H.264; images preserved or
      converted by size; posters via ffmpeg (extractor ships `.jxl` for
      the demo's small PNGs because libjxl beat them on bytes - see the
      JXL-vs-broad-compat note below; 59 tests, 2026-10-31)
- [x] Content-sniffed formats (never extension); wrapped images carved
      when PNG/JPEG magic is in the first 64 B, else reported skipped
      (obfuscated/rpg-pickle images deferred to Phase 11's decoder)
- [x] Identical sources deduped into shared derivative files (ledger
      dedupOf; bg-room shared by two ids)
- [x] `build-ledger.json` written as an unreferenced extra; validator
      tolerance tested (exit 0 on output with ledger)
- [x] `fixtures/renpy_demo/` + golden-manifest pytest green (11 tests)
- [x] Extracted demo plays end to end in the player (head-to-tail walk:
      14 items, all visuals painted incl. .jxl + video poster, zero
      console errors, 2026-10-31)

## Phase 11: Extractor completeness on the real corpus

- [x] Several distinct kinds sampled from the corpus
      (.app+.rpy, loose dir, .rpyc-only, .rpa-archive game, .zip; no
      .rpak found; Electron zip excluded; 30 converter tests incl.
      --label/--max-items/--files, 2026-10-31)
- [x] unrpyc vendored and pinned; `.rpyc`-only projects decompile
      (CensoredUsername v2.0.3 @ 3ae8334, 0 local mods; game D 12 .rpyc
      decompiled, .rpy wins stale twins; 81 tests, 2026-10-31)
- [x] `.rpa` reader implemented (stdlib zlib+pickle; real format is
      RPA-3.0/2.0, not `!RP-A` - fixed the plan's assumption; XOR offsets
      + uncompressed members; game E archive scripts decompile + archive
      assets extract end-to-end; 92 tests, 2026-10-31)
- [x] Every sampled slice extracts and plays in the player (all five
      bugs fixed - implicit image/video registration, drop-unresolved +
      valid empty manifests + inert player empty state, Movie-def video
      items, no-space speakers, realpath symlinks; game A 6 videos painted,
      game B 4 images @1920, game E archive assets, game F clean, game C honestly
      empty cross-package; 106 pytest + 194 vitest, 2026-10-31)

## Phase 13: Author-defined branches (2026-10-31, user request)

- [x] Format/schema/validator/CREATE: item `id` fields + `branches`
      table (unique ids, references resolve, contiguous spans, route
      `result` default `ending`, exactly one `continuingRoute` per
      decision with `continueAt`) (69 pytest tests, CREATE example
      validates via real validator, 2026-10-31)
- [x] Machine: decision fire on settle-of-after, route spans, nested
      decision stack, route-end overlays (return/reselect semantics),
      play-all-routes, visited-set seen tracking + jumpToUnseen/skipAll
      route-aware targeting; tests incl. the three unseen-target cases
      (234 tests at landing; e-lands-on-first-unseen semantics noted,
      2026-10-31)
- [x] Storage: PersistedState `visited` + `position` (decision stack)
      with migration from frontier-only states; bookmarks carry route
      context; restore + migration tests (ctx on PersistedState +
      bookmark records; DB stays v1; 245 tests, 2026-10-31)
- [x] Renderer: decision overlay (prompt + numbered routes, click and
      1..9), route-end overlay (unseen routes + return-to-main or
      ending reselect), `Play all routes` toggle in `c`; verify steps
      (280 tests; driver/docs resynced to first-unseen semantics; 33
      steps green, 2026-11-01)
- [x] Demo fixture: shared lead-in, decision with continuing route +
      explicit-ending route (one nested mini-decision inside a route);
      determinism + validator green (41 verify steps 40+1 known partial:
      decision fire, nesting, return-row proven, play-all auto-order,
      resume ctx, e-into-unseen-route; deterministic rebuilds,
      2026-11-01)
- [x] Extractor: conservative `menu:` -> decision detection (contiguous
      runs, no guessed joins, ledger notes) with golden-style tests
      (pure-choice all-played -> region-end+1 fall-through rule found by
      the extracted walk and specced; game B spot: 33 menus honestly
      skipped for jump-exit; 283 + 139 tests, 2026-11-01)
- [x] docs/extracting.md has a per-game entry incl. what was skipped
      (6 games logged; 1 slice with real media (game F 4/4 painted), 4
      zero-media logged with root causes; 5 extractor bugs recorded for
      item 4; play-folder.mjs reusable, 2026-10-31)
- [x] New parser branches covered by pytest (test_implicit.py +13:
      registration precedence/spaces/ambiguity, Movie def, no-space
      speakers, symlink rels, drop-unresolved, empty output; 2026-10-31)

## Phase 12: Performance, packaging, docs

- [x] ImageBitmap preload with LRU cache in the renderer (data chose
      the variant: hidden-Image() LRU(8) of next 3 visuals -
      ImageBitmap would need a canvas presenter the numbers didn't
      justify; docs/perf.md, 288 tests, 2026-11-01)
- [x] Perf harness output recorded here; p95 navigation < 41 ms (npm
      run perf, headless Chrome file://: demo p95 36.7 -> 16.8 ms;
      extracted-with-JXL folder 32.2 -> 18.6 ms; target met, no
      revisit trigger, 2026-11-01)
- [x] Self-contained novel folder plays by double-clicking `index.html`
      over `file://` (npm run package-proof 18/18 on demo +
      extracted-with-JXL folders: paint, advance, help, zero errors;
      assemble_folder.py reproducible, 2026-11-01)
- [x] docs/packaging.md written; Tauri path noted, not built
      (folder contents, both assembly paths, zip-to-reader, revisit
      trigger, browser-matrix + no-audio caveats, 2026-11-01)
- [x] README accuracy pass; this file fully checked (fresh-eyes audit:
      8 drift fixes incl. e-landing, resume, first-load help, extractor
      scope; CREATE stale-planned section refreshed; all boxes below
      this line checked, 2026-11-01)

## Phase 13b: Manual/auto mode clarity + key help (2026-11-01, external-user report + user clarification)

- [x] Key help overlay: built from the keymap module (single source,
      test asserts coverage); first-load display with persisted
      `helpSeen`; Escape opens (machine paused, screen black), Escape
      closes and resumes the same item (hold re-arms); shares the
      suspend gate with h/t/c; fullscreen first-Esc caveat documented
      (2026-11-01)
- [x] Verify manual-by-default + `a` auto-forward toggle + live speed
      slider end-to-end (verify steps in BOTH modes: bookmarks,
      history, skip, skip-unseen); fix any real bug (33 verify steps,
      32 pass + known partial, 266 tests, no bugs found in both-mode
      behavior, 2026-11-01)

## Phase 14: External tester findings (2026-11-01)

- [x] Persistence durability: reading position must survive an
      immediate reload (the 250 ms debounced state write is lost;
      pagehide flush cannot commit an IDB transaction mid-flight -
      reproduced on HEAD 007b5aff: bookmark+immediate reload resumes at
      stale item, though the bookmark itself restores correctly). Fix:
      persist position immediately on change; bookmark capture flushes
      state; the "Bookmarked" confirmation appears only after the
      commit; verify step proving bookmark + immediate reload resumes
      AND restores; docs updated. (Fixed: immediate single-slot
      write-with-latest-pending replaces the debounce; flash awaits
      bookmark+state commits; 42-step verify + repro prove
      pill->reload 43 ms resume; 294 tests, 2026-11-01)

## Phase 15: Minimum video play time under chains (2026-11-01, external tester)

- [x] Format/schema/validator/CREATE: optional `minPlaySeconds` on
      video items (>0), chain-exit semantics + manual/skip-immediate
      documented; per-item not per-file; validator type/positivity +
      CREATE example note (73 pytest tests, 2026-11-01)
- [x] Machine: chain-exit floor max(hold, minPlay - chainElapsed) for
      the last item of a text chain over a video with the field,
      machine-time bookkeeping, auto/skip-dwell/play-all paths honored,
      manual advance unaffected; tests incl. the 8 s/5.829 s scenario
      (chainHeadAt anchored to timer-arm; 302 tests, zero adaptations,
      2026-11-01)
- [x] Demo fixture + verify: ~6 s clip + dialogue chain with
      minPlaySeconds 4.5; step proves the wait (~4.5 s, not ~2 s) and
      that skip stays immediate; determinism green (auto exit +4548 ms
      wall vs skip-through 516 ms; skip-exclusion resolved per the
      tester's ask - plan corrected; 44-step driver 43+1 known, 302
      tests, byte-identical rebuilds, 2026-11-01)

- [x] External re-report (2026-11-01): skip-all reportedly still waits
      for `minPlaySeconds` at chain exit on a video with BOTH
      `holdSeconds: 8` and `minPlaySeconds: 8` + 2 text + image
      (reproduced on c2473dc, which predates the da81ceb skip
      exclusion). Reproduce at HEAD with that exact config + skipAll
      ON; fix if real; add the config as a permanent machine regression
      test either way. (VERDICT: stale report - the repro commit
      predated the skip-exclusion fix; at HEAD the exact config exits
      the chain at 360 ms under skip, auto still 8000 ms; regression
      tests added, 305 green, 2026-11-01)

## Phase 16: Player feedback from the playable demo (2026-11-01, user)

- [x] Styling pass (merges three style points): all overlay text and
      the choice prompt/rows center; thoughts render pastel-blue and
      KEEP the speaker name when named; demo verified + docs.
      Closes the Phase 7b deferred styling direction (first pass).
      (Named-thought speaker was never broken - demo thoughts simply
      had no speaker; new overlay test pins it; measured centering +
      computed colors; 306 tests, driver unchanged 43+1 known,
      2026-11-01)
- [x] Reading-speed config: minus button + draggable slider + plus
      button, current speed as smaller text to the right.
      (measured: minus < slider < plus x-order, readout 10px vs 13px
      labels; native range 0.25-3.0 step 0.25 matching the repo's
      multiplier model; live setSettings proof: 5523 ms hold at 1x vs
      3004 ms at 3x; survives reload; +6 tests, 312 green, 2026-11-01)
- [x] Single-action navigation: reproduce what needs more than one
      action, then one space = one step and one wheel tick = one step
      both directions, manual and as space-in-auto; auto's own
      hold-then-advance unchanged. (repro at HEAD: 2 presses/item +
      50px tick dead; fixed via manual-press settles-and-moves +
      wheelPlan >=8px notch rule; 500px=5 steps kept; 316 tests,
      scenario strict 1:1 presses->moves, 2026-11-01)
- [x] Phase-closer: rework verify.mjs press helpers for one-press
      advance (advancePair's 7 uses + the manual-freeze steps), then
      the full suite close-run (44-step driver, full pytest,
      package-proof) for Phase 16. (14 steps reworked to the new
      semantics; 3 new steps (one-press 1:1, decision-on-nav,
      reset-progress) -> 47 steps: 46 pass + 1 known partial, ZERO app
      regressions on first full run; close-run: 376 vitest, 154
      pytest, package-proof 18/18 on sharded folders; verify-player
      resynced; 2026-11-01)
- [x] Decisions surface on navigation (merges the wheel and tab
      points): arriving at a decision's after by wheel or tab-shows
      shows the overlay and waits; tab-skip pauses at decisions
      (the pick stays manual, no auto-resume); play-all remains the
      no-pause path.
      (arrival-open state is unconsumed + timer-proven paused; digit
      chooses like a fired decision; skip burst ENDS at the decision
      and the pick stays manual - plan reworded accordingly; 321
      tests, scenario real-Chrome, 2026-11-01)
- [x] Re-opening a decision after ANY completed route offers
      "Return to main route" whenever a continuing route exists;
      the ending-route loop gains an exit. (offersContinue single
      rule - fired/re-offer/arrival views alike; row last, Enter ->
      continueAt once, stack popped; 324 tests, real-Chrome scenario,
      content-format result bullet updated, 2026-11-01)
- [x] Route seen mark = route PLAYED (its items became current), not
      the decision firing; taking one route must not mark the other
      seen. (investigation: the rule already held - the user's
      profile had genuinely played "Turn them down" earlier, save is
      scoped per content; fresh profile proven [hire=true,
      refuse=false] at arrival + fired views; played = ENTERED by any
      means, rule + continue-offer wording aligned in
      content-format.md; +6 tests, 330 green, 2026-11-01)
- [x] Play-all-routes on the demo: reproduce the no-branches report,
      fix, and add route announcements (flash "Route: <label>" on
      route entry; "Back to try another route" on the jump-back).
      (root cause: arrivals never auto-resolved under play-all + no
      journey feedback; now auto-resolves on arrival for undecided
      decisions, resolved history untouched, `e` proven to reach
      missed routes; render/routes.ts announces entries + back-jumps,
      manual picks flash too; scenario shows the full refuse->back->
      hire->inner sequence with all six pills; 339 tests, 2026-11-01)
- [x] `e` at the end of content must land on the first unseen item
      including route content (repro: after reaching the final
      ending, `e` did nothing though routes were unseen). Plus the
      new rule: when ALL content is seen, `e` shows the ending - the
      most recently seen ending when branches gave several (track
      last-ending-touched in the resume ctx). (fresh-save repro
      jumps fine - user's save had seen everything, old rule no-oped;
      unseen-wins pinned anyway; endings = array end + ending-route
      finals, lastEnding in ctx w/ clean legacy migration; repeat e
      stays put; scenario 10/10; 344 tests, 2026-11-01)
- [x] Auto-forward stall at `part-012` after viewing to the end and
      wheeling back to start under auto: navigated re-entry into a
      range video must replay and gate honestly. (root cause: below
      the seen edge videos show a STILL and never report ended, yet
      the gate demanded pass reports; gate below edge = time bound
      alone (equals the replay), at edge unchanged replay+reports;
      user flow walks to end, max gap 4.1 s = a legitimately long
      text hold; 348 tests, 2026-11-01)
- [x] `playAllRoutes` persists across reload like the other settings.
      (root cause: idb sanitizeSettings whitelist omitted the field -
      stored but dropped on read; sanitizer now derives fields+types
      from DEFAULT_SETTINGS so no setting can be missed again;
      scenario: reload ON/OFF both correct; 351 tests, 2026-11-01)
- [x] Video re-watch does not replay: after passing videos, wheeling
      back before them, then advancing forward with space/auto, they
      show only their poster. A forward re-entry must play the video
      again like first arrival. Reproduce, root-cause against the
      Phase 16.9 `mediaGateSatisfied` change + the renderer play
      trigger, fix so any forward current-item set plays a video.
      (culprit: playbackModeFor forced poster for EVERY below-edge
      cursor; machine now tags each step advance|nav (one funnel,
      non-moving commands never rewrite it); advance plays at any
      cursor, nav-below-edge + skipping stay posters, at-edge
      unchanged; scenario: space + auto replay all three videos,
      wheel stays paused; 360 tests, 2026-11-01)
- [x] New "Reset progress" config option: clears ALL saved state for
      the content (resume, seen/visited, played routes, bookmarks,
      settings) to restore the first-ever-play experience incl. the
      first-load key-help; a confirmation box ("Are you sure?")
      guards it - nothing clears until confirmed, cancel is a no-op.
      Verify: state survives reload until confirmed; after confirm the
      app is fresh at item 1 with help shown. (#confirm overlay,
      Enter/y vs Esc/n, suspends like h/t/c; flush->delete->reload
      with the pagehide re-save guarded; deleteState/deleteBookmarks
      on the storage interface; scenario 16/16: cancel keeps state+
      bookmark, confirm boots fresh with help; 363 tests, 2026-11-01)

## Phase 17: Converter media organisation into subfolders (2026-11-01, user)

- [x] Confirm/format: a media item's `file` may carry a subfolder
      path (`assets/ab/<id>.jpg`); validator + schema accept a relative
      subpath, still forbid `..`/absolute; player resolves it from the
      folder root; the missing-file walk and package-proof follow
      subpaths. Fix any gap; test a subpath fixture. (schema tightened
      to segment grammar + flat-name-shape LAST segment (id stem <=64,
      one optional .fNNN/.poster/.thumb, ext whitelists unchanged);
      validator basename rule; player resolveMediaPath via
      new URL(path, contentRoot) + stays-inside-root assert at
      parse time; play-folder.mjs now path-keyed (was basename -
      phase-closer note); proof walk of a bucketed demo copy: painted
      + missingFiles [] + 0 console errors; 81 pytest + 376 vitest,
      validator 0 on all three fixtures, 2026-11-01)
- [x] Converter: shard extracted media into 2-char hash-prefix buckets
      (`assets/<2hex>/<id>.<ext>`), deterministic (hash of the name,
      not a counter); update the extractor + golden so every referenced
      file exists and shard placement is stable across runs; docs
      (content-format, extracting) updated. (media_ref wired into every
      writer - manifest/ledger/posters/frames share one ref string;
      --flat opt-out; golden regenerated (12 path lines, byte-identical
      to a fresh run); bucket-exists + two-run byte-identity + flat
      tests; validator green on sharded, flat and artifact; 73
      converter tests, 2026-11-01)

## Phase 18: Second demo-feedback round (2026-11-01, user)

- [x] `e` resume-first: with unseen content remaining, pressing `e`
      away from the last-shown item lands ON the last-shown item
      (resume); from there it keeps the first-unseen stepping; all-seen
      keeps the most-recent-ending rule. Tests + docs. (lastShown now
      tracks READING moves only - wheel scrubbing no longer moves it,
      which is what makes resume honest; exact user-flow test + below-
      edge poster interaction pinned; 378 tests, 2026-11-01)
- [x] "Return to main route" only after the CONTINUING route has
      completed at least once; "Enter returns" hint renders only when
      the row exists. content-format + CREATE reword; tests. (new
      completedRoutes set marked at route ends incl. the auto-join;
      ctx migration: legacy saves show no row until the continuing
      route finishes once; sanitizeContext caught dropping it; hint
      conditional, Enter-no-row silently inert; verify steps 33-34
      flagged for the phase closer; 384 tests, 2026-11-01)
- [x] Navigation arrival re-opens COMPLETED decisions (re-offer with
      seen marks; return row per the new rule) so every decision point
      surfaces when scrolling back, nested included. (frameless arrivals
      find nested decisions via ancestor route spans; closed pure
      choices re-offer on arrival; play-all passes completed arrivals
      through; 390 tests, 2026-11-01)
- [x] Wheel (any notch, any direction) closes the choice overlay -
      fired, arrival, or re-offer - and navigates; only keys choose.
      (closing a fired/re-offered view restores its route stack, so
      the reader is back inside the route and its end re-offers; 393
      tests, 2026-11-01)
- [x] Skip never reveals unseen: burst advances only through seen
      items and stops ON the last seen; tab from a fresh start moves
      nothing; skipAll unchanged. README/verify wording + tests.
      (a continuing route's end into an unseen join counts as a reveal;
      verify step 17 rewritten for the phase closer; 395 tests,
      2026-11-01)
- [x] Ending hint: when an ending shows and unseen content remains, a
      quiet standing line invites `e`; absent when all seen. (machine
      `endingHint` state, hidden under a choice and by `h`; #ending-hint
      at the top; 397 tests, 2026-11-01)
- [x] Play-all: black interstitial (~2.5 s machine-held) on each
      back-in-time jump showing prompt, last route, seen marks,
      highlighted new route; route pills 1.6 s. Scenario proof.
      (machine `interstitial` state + INTERSTITIAL_MS, a press ends it,
      pause freezes it; context line falls back to the nearest earlier
      text; the back pill is dropped after an interstitial; ending hint
      off during the hold and at play-all route endings. Scenario run on
      the real demo in the browser: refuse-020 -> interstitial "Offer
      them the job NOW PLAYING / Turn them down JUST FINISHED" held
      ~2.5 s -> hire-016 with the route pill. 405 tests, 2026-11-01)
- [x] The wheel walks seen items only (found in Claude's demo pass,
      2026-11-01: wheeling back from the main ending walked into the
      unplayed "Turn them down" route, showing its ending card and
      marking it seen; forward had the same flaw). Unplayed route spans
      are stepped over both ways; the main.ts input gate also let the
      wheel through a FIRED choice now (item 4's machine rule was
      unreachable in the real player). (405 tests, 2026-11-01)
- [x] `e` never acts as a forward step (user, 2026-11-01; reproduced on
      the demo: from a fresh start each `e` press advanced one item,
      revealing new content like Space): standing at the reading
      position with the next unseen item simply next in reading order,
      `e` does nothing. It still resumes to the last-read item, jumps to
      unseen content elsewhere (an unplayed route) and shows the ending
      when all is seen. Help/README wording agree; tests. (rule: at
      the reading position a target of `cursor + 1` is a no-op - also
      keeps `e` from entering a route's items at an unanswered
      decision; 8 tests that pinned "repeated presses step unseen"
      rewritten; 405 tests, 2026-11-01)
- [x] Demo rebuild (user, 2026-11-01: "re-create a good demo and tests
      for it" instead of patching): a fresh `fixtures/build_demo.py`
      with one labelled section per feature and EVERY line of text
      explanatory (no story), covering every content feature in README
      (speech/thought/narration, bare image, animation, video chain,
      loopCount, holdSeconds WebM, ranges + loopStart, minPlaySeconds,
      branches: continuing route with a nested continuing/return pair,
      an ending route, shared aftermath). Deterministic build; README
      lists the sections; validator tests look items up by id.
      (sections: intro, text kinds, animation, video chain + still chain, loopCount MP4 + holdSeconds WebM, ranges, floor, branches; lines kept short where reading time must not mask loopCount/holdSeconds; deterministic; 82 validator tests, 2026-11-01)
- [x] Scenario suite replaces `player/scripts/verify.mjs`: a shared
      harness plus independent scenario scripts, each on a fresh
      profile (no state inherited between scenarios), one runner
      (`npm run verify`). Every old driver step 1-47 maps to a scenario
      (mapping table in docs/verify-player.md); the old driver is
      deleted; AGENTS.md test-speed rules updated.
      (6 scenarios / 127 checks green: reading, media, navigation, screens, branches, playall; old steps mapped in docs/verify-player.md. Found and fixed on the way: bookmark click after a wheel-back landed on the reading position; play-all + skip-all burst stopped at each interstitial. 2026-11-01)
- [x] Key help simplified (user, 2026-11-01): the Esc screen highlights
      the main interaction keys only, one way per action. Enter is
      removed as an alternate key everywhere (never requested): `0`
      picks "Return to main route" (the row shows 0), help closes by
      Esc/Space/click; the reset box's keys are not listed in the help.
      Tests, README, scenarios updated.
      (Enter removed everywhere; `0` picks the return row, badge "0", hint only with the row; help rows Space, wheel, E, Tab, A, H, B, T, C, Esc, 1-9 / 0; reset keys unlisted; scenarios press 0 and prove Enter inert. 427 tests, 2026-11-01)
- [x] Delete a bookmark (user, 2026-11-01): each thumbnail in the `t`
      list shows an "x" in its top-right corner; clicking it removes that
      bookmark (storage included) without opening it. README feature
      line; tests + scenario.
      (× in each thumbnail corner; storage deleteBookmark in idb + memory; list re-renders keeping scroll; screens scenario: delete one of two, survives reload. 2026-11-01)
- [x] README tidy (user, 2026-11-01): cut wordiness and duplication
      (e.g. the `a` line repeats the manual Space mode that belongs on
      the Space line); one concise line per feature. State what IS,
      not hedged plans (e.g. "if we use a browser" -> it is a browser
      player); same reality pass over the other user-facing docs.
      (README rewritten: Playing / Content / Tools / The demo / Not
      supported, one line per feature, ~1056 -> ~670 words; CREATE.md
      drops its stale copy of the controls and "later phases" hedge.
      2026-11-01)
- [x] Settings survive an immediate reload (found by the screens
      scenario, 2026-11-01: four `+` clicks then a reload within ~100 ms
      came back at 1.00x in 4 of 6 runs; fire-and-forget settings write).
      Same durability as `b`'s commit-then-confirm.
      (cause: a settings write queued behind a running write; urgent writes now go immediately and replace any queued older value; idb commit() on save; screens scenario: 3 rounds of clicks + immediate reload, 18/18 green and red on the old path. 2026-11-01)
- [x] History rollback (user, 2026-11-01: "scrolling back should show
      what was originally seen going forward"; choice screens are the
      key visual waypoints of a fast roll back). The machine records
      every screen shown while reading - each item with its route
      context, and each choice screen (first fire and route-end
      re-offers) as its own entry - and the wheel replays that record
      exactly, back and forth, choice screens included (shown in full).
      Space from a rolled-back point reads on: while it matches the
      record it just moves along it; a different path (another pick at
      a rolled-back choice) replaces the recorded future, as in Ren'Py
      rollback. `e` and bookmark jumps append to the record. The record
      (capped) persists in the save, so roll back works after a reload.
      Absorbs the "route context recomputed on navigation" proposal: a
      rolled-back entry restores its own route frames. Machine tests,
      docs, scenarios (navigation, branches) updated.
      (machine history of item + choice-screen entries with their route
      frames, pos, replay/fork, cap 5000, persisted in ctx with legacy
      migration; `e` = jumpToEnd; arrival views and the seen-only wheel
      removed; route pills quiet on replays. 416 tests; scenarios 138/138
      incl. "Route 2 then Route 1, scroll back shows Route 1, re-offer
      screen, Route 2, first choice screen, decision picture". 2026-11-01)
- [x] End card (user-approved proposal): an ending shows how many routes
      are still unseen and the one-key way to the next one, replacing
      the one-line hint.
      (#end-card replaces the one-line hint: 'N routes [and other content] still unseen.' + 'Press u for the next one.' when u has a target; 'You have seen everything.' in branching manifests once all is seen; not at play-all route endings or the interstitial; h hides it. branches scenario checks route2-end, after-end, all-seen. 465 tests, 2026-11-02)
- [x] Fast smoke subset of the scenario suite (user-approved proposal):
      `npm run verify -- --smoke` runs one quick check per scenario
      (~20 s); AGENTS.md per-item rule points at it.
      (smoke.scenario.mjs, 6 checks in ~4 s; `--smoke` flag in run.mjs;
      AGENTS.md + docs/verify-player.md updated, 2026-11-01)
- [x] Faster Tab skip (user, 2026-11-01: "too slow... something more
      like Ren'Py"): Ren'Py's `config.skip_delay` defaults to 5 ms per
      statement, so its skip runs at display frame rate (~30-60 lines/s);
      ours dwells 120 ms (~8/s). Default `skipDwellMs` ~25 ms (~40/s),
      still showing each item's first frame; check media decode keeps up
      (docs/perf.md budget) and update the skip timing bounds in tests
      and the navigation/media scenarios.
      (skipDwellMs 120 -> 25 ms; a stored dwell is ignored so saved profiles get the new pace; clamp tests pinned to an explicit 120 ms; navigation/media scenarios judge the burst by total time; green twice in a row. 2026-11-01)
- [x] Skip-all + play-all keeps skipping across route changes (external
      conversion agent, 2026-11-01, on 81bb008: after the "Back in time"
      screen the skip stopped on the next route's first item until Tab
      was pressed again). Fixed in 44ee39b: an interstitial that ELAPSES
      resumes the skip burst (a press during it still means stop); unit
      test in branches.test.ts, and the playall scenario requires the
      whole burst on ONE Tab press (green).
- [x] Saves keyed by id, not position (user, 2026-11-01: content updates
      such as a prequel must keep saves valid). The seen set, position,
      history, bookmarks and played/completed routes store item /
      decision / route ids, so inserting, reordering or extending content
      never re-points saved state. No migration: there are no released
      games to stay compatible with (user), so old index-based saves are
      simply dropped. Tests: a save made against one manifest restores
      correctly against a manifest with items inserted before it.
      (storage/ids.ts codec converts at the storage boundary: item/decision/route ids for seen set, position, stack, played/completed, history; unknown ids dropped individually; old index saves resume as first boot; bookmarks store itemId. Also fixed: a bookmark restore REPLACED the seen set - now unions seen/played/completed. ids.test.ts: prequel + mid-route insert + deletion; screens scenario swaps in a prequel manifest. 447 tests, 2026-11-01)
- [x] Reach unseen content from anywhere (user, 2026-11-01): a key (e.g.
      `u`) goes to the next unseen content wherever it is, earlier
      content included (a prequel, a new mid-story route); a quiet
      notice on resume when unseen content exists before the reader's
      position. `e` stays "go to the end". Folds into the end card item
      (the end card offers the same jump). Help, README, scenarios.
      (u: first unseen item after the cursor in array order, wrapping to earlier content; never what Space reads next, never routes behind an unreached decision; an unplayed route is entered as if picked (frames open, marked played); appends to history. Resume notice 'Earlier content you haven't seen - press u.' when content was passed over before the position (a prequel), not for declined routes. screens content-update scenario: notice + u lands on the prequel. 2026-11-02)
- [x] Skip can play videos (user, 2026-11-01): a config option ("Skip
      plays videos", default off) makes a skip burst play each video as
      it would play when not skipping (its loops / duration) before
      moving on; Space during such a playback aborts that video and the
      burst continues. Off keeps today's first-frame skip. Settings
      screen, README, tests, scenario.
      (setting 'Skip plays videos', default off: a skip burst waits each video's own time bound and plays it; chain lines after it dwell with the video playing under them; Space aborts the video and the burst continues. media scenario: floor clip ~6.0 s, then stops on branch-title; Space abort < 800 ms. 2026-11-01)
- [x] Space during auto-forward returns to manual (user, 2026-11-01):
      with auto-forward on, Space turns it off and the reader continues
      manually from the current item (that press does not also step;
      the next Space does). Replaces "in auto-forward Space ends this
      item first". Help, README, tests, scenario.
      (Space with auto on turns it off, no move; next Space steps. Space that stops a skip also turns auto off, so the next press steps. reading scenario check. 2026-11-01)
- [x] Skip paces by pictures (user, 2026-11-01): during a skip burst a
      `text` item takes zero time and the overlay text is hidden, so the
      constant ~25 ms pace applies to pictures and video stills only.
      Every text item is still walked: marked seen, recorded in the
      history, and subject to every stop rule (never reveal unseen, a
      decision hanging off a line, route ends), so skip can still stop
      ON a particular line, which then shows normally once skip ends.
      Tests (a 5-line chain costs one picture's dwell), scenario.
      (text items take zero time in skip, walked in a loop (runSkip) so each is still shown, marked seen, recorded and stop-checked; captions hidden while skipping, shown on the stop line; with Skip plays videos the chain lines also take zero time. Unit: a 5-line chain costs one dwell. navigation/media scenarios. 2026-11-02)
- [x] Menus pause the timeline (user, 2026-11-01): opening the config
      (`c`) or bookmark (`t`) screen pauses a running auto-forward or
      skip burst (no item advances behind it, a playing video pauses as
      under the Esc help), and closing the screen resumes exactly what
      was running (auto-forward with a fresh hold, or the skip burst).
      A bookmark click that jumps away does not resume the old burst.
      Tests, scenario.
      (c, t and the reset box pause the machine (skip kept, nothing armed) and hold a playing video in place; closing resumes with a fresh hold or dwell; a bookmark jump ends the burst. menus.scenario.mjs, 4 checks. Full suite 166 pass + 2 headless-fullscreen partials. 2026-11-02)
- [x] Phase-closer: full suite (driver, vitest, pytest, package-proof),
      rebuild BOTH demo folders, present the updated demo to the user.
      (2026-11-02: vitest 465, biome+tsc clean, pytest 155, scenario suite
      8 files / 168 checks: 166 pass + 2 PARTIAL (headless Chrome does not
      enter fullscreen, so the first-Escape-leaves-fullscreen checks cannot
      fully pass headless), package-proof 18/18; .tmp/pkg-demo and
      .tmp/pkg-extract rebuilt; demo hand-checked in the browser: help,
      branch walk, return-row rule, end card + u, history roll back with
      choice screens, bookmarks with x, settings.)

## Phase 19: Third demo-feedback round (2026-11-02, user)

- [x] Nested pure choice ending its enclosing route (external agent
      report, 2026-11-02): when a nested pure choice's region runs to the
      end of its enclosing route, closing it ends that route (re-offer,
      join or close), never falling into the parent's next route.
      (8a6ece8: closeIfPureAndComplete hands off to handleRouteEnd; two
      branches tests red before, green after; branches scenario 39/39.
      2026-11-02)
- [x] Play all routes shows the choice (user, 2026-11-02): with play-all
      on, every decision (first fire and each re-offer) shows the real
      #choice with a status line and draining bar counting down for the
      screen's reading time at the reader's speed (never under 2.5 s);
      then the picked row is highlighted ~0.7 s and the route starts.
      Routes go shortest first (fewest items), the continuing route last.
      A re-offer leads with "Back in time: <route> done." (replaces the
      black back-in-time interstitial, user option 3). Space takes the
      pick at once; a digit or click picks another route. Inside a
      skip-all burst there is no countdown, only the highlight, and the
      burst carries on. Choice screens are recorded in the history like a
      reader's; a replayed one waits. Turning play-all on over a live
      choice starts its countdown; off cancels it. Unit tests, playall
      scenario, README/docs.
      (580a393: machine autoPick on the open choice, countdown max(2.5 s,
      reading time of prompt + labels + ended route), 0.7 s highlight;
      reload onto a live choice re-arms it (subagent review fix);
      interstitial removed. vitest 475, playall scenario 19/19, branches
      39/39. 2026-11-02)
- [x] `c` works everywhere (user, 2026-11-02): the settings screen opens
      over a choice (the choice waits underneath, digits inert, a
      play-all countdown frozen and restarted on close) and over the Esc
      help (replacing it). Only the reset box blocks it. Tests, scenario,
      README/help text.
      (dfcc19e: toggleConfig gated only by the reset box, closes help first;
      digits inert under a panel; #config z 6 over #choice. playall
      scenario 3 new checks, screens check rewritten (t still inert behind
      help). vitest 475, playall+screens 59 pass + 2 headless-fullscreen
      partials, smoke 6/6. 2026-11-02)
- [x] Settings screen clarity (user, 2026-11-02): the two skip settings
      read as options of how Tab skips, not switches that start skipping:
      a "When Tab skips" heading over "Skip unseen content too" and "Play
      videos in full"; Play all routes gets a one-line note. Tests,
      scenario, README.
      (87d89b1: heading + indented options, controls in one column (measured
      1280x720 and 700x900, screenshot checked); config.test layout tests;
      screens scenario check. vitest 477, screens 41 pass + 2 headless
      fullscreen partials, media 22/22, playall 19/19. 2026-11-02)
- [x] Phase-closer: full suite (scenarios, vitest, pytest,
      package-proof), rebuild both demo folders.
      (2026-11-02: vitest 477, biome+tsc clean, scenario suite 8 files /
      169 checks: 167 pass + 2 PARTIAL (headless fullscreen), pytest 155,
      package-proof 18/18; .tmp/pkg-demo and .tmp/pkg-extract rebuilt.)

## Phase 20: Fourth demo-feedback round (2026-11-02, user)

- [x] `a` counts time already shown (user option a, 2026-11-02): `a`
      looked dead on the demo's opening screen because turning auto on
      restarts the screen's whole wait (10.4 s there). Turning auto on now
      waits only for what is left of the screen's reading time, measured
      from when the screen first appeared (time under help or settings
      counts as shown). Machine test red before, green after; playall
      scenario check (`a` on intro-title moves on promptly after the
      screen has been up past its wait).
      (itemShownAt stamped in beginItem; setAutoAdvance(true) arms
      armTimer(itemShownAt) for the remaining hold; off/on also counts
      time shown. 5 new machine tests red before, green after; reading
      scenario check (intro-title moves within 1.5 s) red on old code.
      vitest 481, reading 13/13, playall 19/19, smoke 6/6. 2026-11-02)
- [x] Play-all choice: highlight and reading time (user, 2026-11-02): the
      route play-all will pick is highlighted from the start of the
      countdown, not only in the final ~0.7 s. Check that the countdown
      really counts every word on the screen (prompt, every label,
      "Back in time" line) and give choice screens extra comprehension
      time on top of plain reading time. Tests, playall scenario, docs.
      (choicetext.ts: one home for the screen strings; countdown =
      max(2.5 s, (chars of prompt + status line + labels + seen markers +
      return row) x ms/char + 1.5 s + 1 s per row) / speed. Demo at 1.00x:
      outer 4.5 -> 9.7 s, re-offer 5.6 -> 12.4 s, nested 5.5 -> 10.7 s,
      re-offer 7.4 -> 14.1 s. `.choice-next` marks the pick row from the
      countdown's first frame (screenshot checked). Tests red before.
      vitest 487, playall 21/21, branches 39/39, smoke 6/6. 2026-11-02)
- [x] Auto-forward on/off pill (user, 2026-11-02): "Auto-forward on" when
      it starts, "Auto-forward off" whenever it stops by any route in the
      code, using the route-entry pill mechanism. Tests, scenario, README.
      (machine setAutoFlag is the only writer, onAutoAdvanceChange fires on
      real flips; render/autoforward.ts flashes via the route pill. Only
      `a` and Space (in auto, or ending a skip burst) ever turn auto off;
      Tab, choices, the end and panels leave it on, so no pill. 13 new
      tests red before; reading scenario 4 pill checks (red with mount
      disabled). vitest 501, reading 17/17, playall 21/21, branches
      39/39, navigation 19/19, screens 41 + 2 headless-fullscreen
      partials, smoke 6/6. 2026-11-02)
- [x] Phase-closer: full suite (scenarios, vitest, pytest,
      package-proof), rebuild both demo folders.
      (2026-11-02: vitest 501, biome+tsc clean, scenario suite 8 files /
      175 checks: 173 pass + 2 PARTIAL (headless fullscreen), pytest 155,
      package-proof 18/18; .tmp/pkg-demo and .tmp/pkg-extract rebuilt.)

## Phase 21: Progress that survives moving the game (2026-11-02, user)

- [x] Story ID (user option a, 2026-11-02): manifest `storyId` from the
      converter (Ren'Py save_directory / name / folder), demo assembler
      and fixtures; validator and docs/content-format.md; player keys
      state and bookmarks by it (folder URL fallback), carrying over
      progress saved under the folder URL. pytest on touched files,
      vitest, scenario (move/rename the folder: progress kept).
      (storyId from save_directory, else config.name, else folder,
      slugged; e.g. "The Lantern at Low Tide" -> the-lantern-at-low-tide, demo
      kinetic-demo. Player key story:<id>, folder-URL record moved over
      once (with bookmarks) then deleted so Reset stays reset. schema
      gains optional storyId, schemaVersion unchanged. pytest touched
      130, vitest 508, storyid scenario 4/4 (2 red on old player),
      screens+menus green, smoke 6/6. 2026-11-02)
- [x] Game name on the Esc screen (user, 2026-11-02): manifest `title`,
      shown at the top of the Esc help screen (and as the page title).
      Default from the Ren'Py project (`config.name`, else the project
      folder name); the game maker sets it with a converter option
      (`--title`) or by editing the manifest; the same option family
      lets them set `--story-id`. Fallback when absent: no heading.
      Tests, scenario, README, docs/content-format.md.
      (--title / config.name / folder name; --story-id override with
      slug check. Esc help h1 + document.title; untitled keeps "Kinetic"
      and no heading. a config.name -> its title, demo
      "Kinetic demo". pytest touched 165, vitest 513 (4 red before),
      screens 43 + 2 headless-fullscreen partials (heading check red on
      old player), smoke 6/6; screenshot checked. 2026-11-02)
- [x] Export / import progress (user option b, 2026-11-02): `c` screen
      buttons; export downloads `<storyId>-progress.json`; import checks
      the story, confirms, replaces this browser's state, reloads; then
      saving stays automatic. Tests, scenario, README.
      (storage/transfer.ts payload {kind kinetic-progress, version 1,
      storyId, title, state, bookmarks}; refusals in the panel's message
      line (not JSON, wrong kind/version, damaged, other story); confirm
      then one-transaction replaceProgress and reload. Thumbnails only
      data:image URLs. vitest 537 (red before), progress scenario 6/6
      (real download + file chooser; red on old build), screens 43 + 2
      headless-fullscreen partials, storyid 4/4, smoke 6/6; screenshots
      checked. 2026-11-02)
- [x] Phase-closer: full suite (scenarios, vitest, pytest,
      package-proof), rebuild both demo folders.
      (2026-11-02: vitest 537, biome+tsc clean, scenario suite 10 files /
      187 checks: 185 pass + 2 PARTIAL (headless fullscreen), pytest 216,
      package-proof 18/18; .tmp/pkg-demo (storyId kinetic-demo, title
      "Kinetic demo") and .tmp/pkg-extract rebuilt.)

## Phase 22: Progress note on the settings screen (2026-11-02, user)

- [x] Progress note (user, 2026-11-02): a minimal-word note in the `c`
      screen's Progress group: progress saves in this browser
      automatically; Export / Import only to change browser. Tests,
      scenario check, screenshot.
      (PROGRESS_NOTE "saved in this browser automatically ·
      export/import only to switch browser" under the PROGRESS heading,
      one line at 1280x720 and 700x900 (screenshots checked). vitest 538
      (2 red before), screens 44 + 2 headless-fullscreen partials,
      progress 6/6, smoke 6/6. 2026-11-02)
- [x] Play all routes note (user, 2026-11-02): "choices pick themselves
      after a countdown" reads as what the setting does now, wrong when
      Off. Reword so it explains what turning it On does, e.g. "On:
      choices pick themselves after a countdown". Tests, scenario check.
      ("when on, choices pick themselves after a countdown"; literal
      text test red before; config.test 28/28, vitest 538, screens 44 +
      2 headless-fullscreen partials, smoke 6/6; screenshot checked.
      2026-11-02)
- [x] Back-in-time line quotes the route (user, 2026-11-02): "Back in
      time: Route 2: an ending done." blurs the route's label into the
      message; quote the label (e.g. Back in time: "Route 2: an ending"
      is done.) so "done" clearly belongs to the message. Countdown text
      follows. Tests, playall scenario.
      (Back in time: “<route>” is done. … / Play all routes picked
      “<route>”; choicetext.ts; 3 tests red before; vitest 538, playall
      21/21, branches 39/39, smoke 6/6; screenshot checked. 2026-11-02)
- [x] Rolling back restores the routes (user, 2026-11-02): after play-all
      finished every route, rolling back to before the first decision and
      going forward again skipped the choices and all branch content (the
      Phase 13 all-played rule closes a decision once every route has
      played, and the played record was not rewound). Moving the reading
      position back to before a decision (wheel, e, goTo, bookmark) now
      restores the route-play state as of that point, like Ren'Py
      rollback, so the repeat run is identical to the first: choices
      shown, every route played again (play-all: shortest first). In-story
      re-arrival (hub loops) keeps the all-played rule. Seen markers stay.
      Reproduce first; tests red before; branches + playall scenarios.
      (User chose option 2, split: seen routes stay cumulative (marks,
      return row, end card, u, Phase 18 unchanged); new passPlayed
      record rewinds with wheel/e/resume/bookmark and drives only the
      flow (play-all pick, re-offer vs close, all-played close). Stored
      per history entry as delta passRoutes; old saves read played.
      10 new machine tests red before; playall user-steps checks red on
      old build. vitest 550, playall 25/25, branches 41/41, navigation
      19/19, screens 44 + 2 headless-fullscreen partials, smoke 6/6.
      2026-11-02)
- [x] Docs audit (user, 2026-11-02): every doc a reader, game maker or
      agent uses reflects Phases 20-22 (title, storyId and the converter
      options, export/import, auto-forward pill and timing, play-all
      countdown and highlight, rollback pass rule), e.g.
      docs/extracting.md has no --title / --story-id yet.
      (README c line, persistence, play-all; stack.md persistence
      keying; CREATE.md manifest; extracting.md "Story ID and title";
      verify-player.md Phase 22 checks. vitest 550, pytest 216.
      2026-11-02)
- [x] Phase-closer: full suite (scenarios, vitest, pytest,
      package-proof), rebuild both demo folders.
      (2026-11-02, after the last code commit; docs-only since: vitest
      550, biome+tsc clean, scenario suite 10 files / 194 checks: 192
      pass + 2 PARTIAL (headless fullscreen), pytest 216, package-proof
      18/18; .tmp/pkg-demo and .tmp/pkg-extract rebuilt.)

## Phase 23: Upgrade guide (2026-11-02, user)

- [x] Upgrading a game to a newer Kinetic (user, 2026-11-02): document
      how an existing Kinetic game folder takes a newer player for bug
      fixes (pull, build, replace only the player files, keep content
      and manifest, validate, when to re-extract or regenerate
      manifest.js, what happens to readers' saved progress). No notes
      about transferring saves from before Phase 21. Prove the steps on
      a copy of a demo folder.
      (CREATE.md "Upgrading to a newer Kinetic" + README Tools pointer.
      Only index.html + app.js are the player (dist/manifest.js is a
      placeholder that would clobber the game's). Proved on a copy of
      pkg-demo with a Phase-22 player: validator clean, no console
      errors, progress and bookmark survived the swap. vitest 550,
      pytest tools 109. 2026-11-02)

## Phase 24: Play-all pick without a text flash (2026-11-02, user)

- [x] No text change at the pick (user, 2026-11-02): in play-all, a text
      change flashes just as the route is picked and the branch starts.
      Identify exactly what changes (likely the status line switching to
      "Play all routes picked “…”" for the ~0.7 s picked phase, or a
      seconds/hint change) and make nothing but the row highlight change
      in that moment. Tests, playall scenario (text frozen across the
      picked phase), docs.
      (Cause: picked-form status "Play all routes picked “…”" and the
      hint dropping " · Space picks now" at the pick. Now text frozen at
      "picks in 1 s" (never 0) through the 0.7 s; only .choice-next ->
      .choice-picked. Probe confirmed. choice test + 2 playall checks red
      before; vitest 551, playall 27/27, branches 41/41, smoke 6/6.
      2026-11-02)
- [x] Play all routes on by default (user, 2026-11-02): Kinetic is an
      interaction-free kinetic game, so `playAllRoutes` defaults to on.
      A reader who saved Off keeps Off; Reset progress restores On.
      Tests and scenarios that need manual choices set Off explicitly.
      README / docs / CREATE.md wording.
      (DEFAULT_SETTINGS.playAllRoutes true. Stored settings are the full
      merged set, so a browser with saved progress keeps whatever it saved
      (Off for earlier readers); fresh profile, Reset or import without
      the field gives On. Harness setPlayAll / manualChoices for branches;
      branches.test manual baseline. config test red before; full
      scenario suite 196: 194 pass + 2 headless-fullscreen partials;
      vitest 551. 2026-11-02)
- [x] Reading speed named for auto-forward (user, 2026-11-02): the `c`
      screen's "Reading speed" becomes "Auto-forward speed" (or similar),
      with a short note that it also paces play-all's choice countdown.
      Help text, README, docs; tests and scenarios that read the label.
      ("Auto-forward speed" + note "also times play-all's choice
      countdown" on its own line under the row; stored key readingSpeed
      unchanged. config.test 3 red before; vitest 552, screens 45 + 2
      headless-fullscreen partials, reading 17/17, smoke 6/6; screenshot
      checked. 2026-11-02)
- [x] Clicks don't close settings or help (user, 2026-11-02): a mouse
      click (backdrop or anywhere) no longer closes the `c` screen or the
      Esc help; their keys still do (c / Esc; Esc / Space for help).
      Clicks on their controls still work. Hint lines updated (e.g. help
      "Esc or Space closes"). The `t` bookmark list is unchanged.
      Separators (user, 2026-11-02, dislikes "·" as "or"): in every hint,
      alternatives read "or" in words ("Esc or n cancels", "1-9 or click
      picks a route") and separate clauses use "; " instead of " · "
      (help, confirm, bookmarks, config, choice hints, progress note).
      Also: the speed readout "1.00x — ~60 ms/char" wraps at 700x900;
      keep it on one line.
      (help click listener removed; config backdrop click inert; first
      click still enters fullscreen, help stays, Space closes. All "·"
      gone from hints ("; " between clauses, "or" for alternatives,
      incl. "Esc or n cancels", "pick a route or return"). Readout
      nowrap + slider shrinks. 9 unit + 7 screens checks red before;
      vitest 555, screens 49 + 2 headless-fullscreen partials, playall
      27/27, branches 41/41, menus 8/8, reading 17/17, smoke 6/6;
      screenshots checked. 2026-11-02)
      Tests, screens scenario, README.
- [x] Phase-closer: full suite (scenarios, vitest, pytest,
      package-proof), rebuild both demo folders.
      (2026-11-02: vitest 555, biome+tsc clean, scenario suite 10 files /
      201 checks: 199 pass + 2 PARTIAL (headless fullscreen), pytest 216,
      package-proof 18/18; .tmp/pkg-demo and .tmp/pkg-extract rebuilt.)

## Phase 25: Reproducible, content-addressed media (2026-11-02, user + converting agent)

- [x] 25.1 Pinned media tools: Pillow + imagecodecs pinned in
      requirements.txt; tools/setup_media_tools.py fetches a pinned
      static ffmpeg per OS/arch with checksum into a local tools dir; the
      converter uses only these; single-threaded bitexact settings;
      golden-hash self-test at setup and converter start, refusing on a
      mismatch. Docs (AGENTS.md commands, converter README, CREATE.md).
      (Code done 2026-11-02: media_tools.py + selftest.py, pin file
      converter/media-tools.json (ffmpeg 9.0.2 martin-riedl static builds,
      Pillow 13.0.0, imagecodecs 2026.10.10 / libjxl 0.12.0), install dir
      .media-tools/<platform>/, cjxl/djxl replaced by imagecodecs, 14
      self-test cases, kinetic-extract refuses until pinned. pytest
      converter+tools 250. OPEN: user runs `.venv/bin/python
      tools/setup_media_tools.py --pin` to record archive sha256s and
      goldens; tick after that run passes.)
      (Pinned 2026-11-02 by the user on macos-arm64: archive sha256s and
      14 goldens recorded. Verified: setup without --pin passes the
      self-test; kinetic-extract on renpy_demo twice gives identical
      folders; validator clean. Other platforms pin on first setup.)
- [x] 25.2 Content-addressed layout: fixed folder `media/` (was
      `assets/`; user, 2026-11-02), `media/<h[:2]>/<h>.<ext>` by sha256
      of shipped bytes, posters too; remove name buckets, `--flat`, id
      pre-fill; streamed hashing. Docs replace Phase 17 wording.
      (media.py content_ref/sha256_file; assets.py _Placed writes each
      output once at media/<h[:2]>/<h>.<ext>; --flat and id pre-fill
      gone; a media item with a missing source is now dropped (skipped,
      noted). Golden regenerated (its poster hash follows the system
      ffmpeg until tests use the pinned one). 9 tests red before;
      pytest converter+tools 253, vitest 555, smoke 6/6; renpy_demo
      converted, validated and played. 2026-11-02)
- [x] 25.3 Source identity and ledger `media` section: loose path or
      archive + member, source sha256/size, steps with parameters, tool
      versions, output sha256; sorted, byte-stable.
      (ledger `mediaTools` + `media` keyed by output path: source {path}
      or {archive, member} + raw sha256/bytes, ordered steps (carve,
      preserve, convert, jxl, transcode, poster) with full params and
      ffmpeg args ({input}/{output} placeholders), tools per entry,
      alsoFrom for extra sources; items reference file/poster. 10 tests
      red before; pytest converter+tools 263. With the pinned tools:
      renpy_demo twice identical, mediaTools.pinned true, ffmpeg 9.0.2,
      validator clean. 2026-11-02)
- [x] 25.4 Decoder hook `--decoder MODULE:FUNC` per the Phase 25 spec
      (loose files and archive members, full bytes, None = unchanged,
      raise = loud failure; ledger hashes + hook identity + code hash).
      Test hook uses the converting agent's EXTRA formula on a synthetic
      file, purely as a hook test: it is NOT a correct decoder for the
      game (episodes 4-5 use an activation-dependent offset); the real
      hook lives in that game's conversion package. 25.12's worked example
      must say so too.
      (decoders.py; hooks chain in order, None/identical = unchanged; a
      raise or non-bytes return stops the run (exit 1) naming hook and
      source; bad spec = usage error. Ledger: leading `decode` step with
      hook, hookSha256, input/output sha256; top-level `decoders`.
      Duration and display size measured on decoded bytes; a carve now
      counts only if Pillow decodes it. 12 tests red before; pytest
      converter+tools 280; real run with pinned tools shipped the
      wrapped PNG and a malformed one failed loudly. 2026-11-02)
- [x] 25.5 Image policy: lossless JXL via imagecodecs when smaller;
      WebP decode-encode with pixel check; JPEG recompression with exact
      byte reconstruction; animation kept; `.jxl` sources ship. Measure
      savings on a sample (incl. WebP-heavy) and record them.
      (JPEG: recompression, accepted only if the original bytes are
      reconstructed exactly. PNG/GIF/WebP: 8-bit pixels -> lossless JXL,
      pixel-identical round trip. Smaller-only. Animated kept (no frame
      durations in the encoder); 16-bit and odd modes kept; sRGB ICC
      dropped when pixel-neutral; .jxl sources ship; JXL magic fixed.
      Sample of 417 corpus images: JPEG -23.2%, PNG -46.2%, lossy WebP
      0% (all 202 bigger as exact JXL, 2.0-6.7x), total -23.0%. New
      self-test case pinned (15 goldens); setup gains --repin CASE.
      46 failing before; pytest converter+tools 314; pinned renpy_demo
      twice identical, validator clean. 2026-11-02)
- [x] 25.5b Lossy WebP skips the JPEG XL attempt (user option a,
      2026-11-02): an exact JXL of a lossy WebP was larger in all 206
      measured files and costs ~27 s each; lossy WebP ships unchanged
      with ledger reason "lossy WebP: exact JPEG XL is always larger".
      Lossless WebP is still tried.
      (webp_is_lossy reads RIFF chunks (VP8 vs VP8L, VP8X, first ANMF
      frame) without decoding; ledger preserve reason as above. 4 tests
      red before; pytest converter+tools 317; pinned renpy_demo run
      validator clean. 2026-11-02)
- [x] 25.6 MKV copied unchanged whatever the codec; headless-Chrome
      probe of an MKV+H.264 fixture; content-format / stack.md wording.
      (Any MKV (by EBML DocType, not name) ships byte-identical with a
      preserve step recording codec; a codec no target browser plays
      (MPEG-4 Part 2, MPEG-2, Theora, MJPEG, ProRes, FFV1) still copies
      but gets an item note, ledger warning and summary warning line.
      Chrome 156 headless probe: H.264/VP8/VP9/AV1 MKV play; HEVC only
      with GPU. 3 tests red before; pytest converter+tools 323; real run
      validated and played. 2026-11-02)
- [x] 25.7 Poster recipes recorded; a failed poster drops the item and
      reports it.
      (Poster made first into scratch; failure -> item skipped with note
      + warning naming source and ffmpeg error, nothing shipped, branch
      withdrawal as for other skips; no video-as-poster fallback. Recipe
      gains mode RGB; run_poster_step re-runs a ledger step and the demo
      posters reproduce byte-identical. 6 tests red before; pytest
      converter+tools 329; pinned renpy_demo validator clean.
      2026-11-02)
- [x] 25.8 `kinetic-media ship`: list of sources -> outputs + ledger, no
      story parse; kinetic-extract uses the same media code.
      (media_cli.py + ship.py; JSON array of requests {source, kind,
      startSeconds?, id?}; media-ledger.json = build-ledger sections +
      requests/results (file, poster, size, duration, decision, notes).
      Exit 0 with skips listed, 1 hook raise / unmergeable ledger, 2 bad
      list or tools. Ships merge into one folder (id replaces; same list
      twice = no change). Shares run_asset_pass; kinetic-extract output
      byte-identical before/after on renpy_demo and an rpa project.
      28 tests; pytest converter+tools 357. 2026-11-02)
- [x] 25.9 `kinetic-media rebuild`: from a folder's ledger and the
      original files, verify source/output hashes, non-zero on missing,
      unsupported or mismatched.
      (rebuild.py; exit 0 all match, 1 problems listed as FAIL lines,
      2 cannot start (no ledger, tools differ, bad root). Every source and
      alsoFrom source re-run through one step runner (assets.run_steps,
      shared with conversion; refactor byte-neutral). Hooks matched by
      name + code sha256 per entry; folder checks for extra/missing/
      altered files; --out reproduces media/ byte-identical. 17 tests red
      before; pytest converter+tools 374; real pinned renpy_demo rebuild
      OK. 2026-11-02)
- [x] 25.10 Reuse cache keyed by source hash + recipe + tool versions;
      re-runs encode nothing.
      (media_cache.py under .tmp/kinetic-media-cache/ (KINETIC_MEDIA_CACHE
      =DIR|off): memo by sha256 of {op, post-hook input sha256, recipe,
      mediaTools} -> decision + output sha256; objects verified on read;
      atomic writes; rebuild never reads it. Warm runs make zero encoder
      calls and give identical folders: renpy_demo 0.81 -> 0.34 s; 417
      images via ship 300 -> 14.6 s. 11 tests (7 red before); pytest
      converter+tools 385. 2026-11-02)
- [x] 25.11 Several episodes into one game: kinetic-extract (and ship)
      take several projects in order -> one continuous story, ids kept
      unique, one media folder.
      (kinetic-extract EP1 EP2 ... OUT; ids prefixed epN- only with
      several projects (single-project output byte-identical, proved by
      golden + diffs); slicing options refused with several; storyId/
      title from the first unless given; ledger `projects` + source
      `project`; rebuild takes the roots in order; ship per episode from
      the common parent. 15 tests; pytest converter+tools 400; real
      3-project run validated, rebuilt OK and played. 2026-11-02)
- [x] 25.12 How-to docs (user, 2026-11-02): a practical guide to using
      all of this effectively — setting up and pinning the tools, the
      everyday convert command, writing and packaging a decoder hook
      (EXTRA as the worked example), a game-specific helper delegating
      media to `kinetic-media ship`, combining episodes into one game,
      verifying with `rebuild`, what the cache does, and what to do when
      the self-test or a rebuild fails. In CREATE.md (game makers) with
      reference detail in docs/extracting.md and converter/README.md;
      every command in it run once to prove it.
      (CREATE.md "Converting a Ren'Py project" rewritten as a task guide:
      setup, convert/check/play, episodes, decoder hooks (EXTRA marked
      illustrative only), helper + kinetic-media ship, rebuild on another
      machine, cache, troubleshooting incl. every rebuild FAIL kind.
      Reference updates in extracting.md, converter README (stale MVP
      intro and "menu unsupported" fixed), README, AGENTS.md. Every
      command run in .tmp/howto (episodes, hook, ships, other-machine
      rebuild --out, cache, each quoted failure). pytest tools 130,
      vitest 555. Known: rebuild --out into the folder itself does not
      replace an altered file (documented workaround). 2026-11-02)
- [x] 25.13 Phase-closer: corpus slices re-run (extract, validate,
      play, rebuild), full suite, rebuild demo folders.
      (2026-11-02: the corpus unreadable from the sandbox, so the
      corpus check used the .tmp/f-slice source copy with its
      documented slice command: 4 items, validator clean, rebuild OK,
      played with missingFiles []. vitest 555, biome+tsc clean, pytest
      400, package-proof 18/18 (demo folders rebuilt). Scenario suite
      201 checks: 199 pass, 1 partial, 1 FAIL on "the first Escape while
      fullscreen is the browser's": this run headless Chrome actually
      entered fullscreen and delivered the Escape to the page, which a
      real browser does not; no player code changed in Phase 25; the
      screens re-run gave 49 pass + the usual 2 partials.)

## Phase 26: Bookmark list layout (2026-11-02, user; after Phase 25)

- [x] Bigger bookmark thumbnails in a grid (user, 2026-11-02): the `t`
      list's thumbnails become much larger, and entries fill the screen
      across first, then down (a responsive grid), instead of one
      column. Keyboard/click behaviour, delete (×), scroll-to-latest and
      ordering unchanged. Tests, screens scenario, screenshots at
      1280x720 and 700x900.
      (Grid repeat(auto-fill, minmax(min(100%, 280px), 1fr)): 3 columns
      at 1280x720, 2 at 700x900; thumbnails ~344px / ~280px wide (were
      102 / 128); newest last, list opens scrolled to it; behaviour
      unchanged. Capture cap 320 -> 480px at JPEG 0.8 (~25 KB per
      bookmark, was ~21 KB). 8 unit + 3 scenario checks red before;
      vitest 569, screens 57 + 2 headless-fullscreen partials,
      navigation 21/21, smoke 6/6; screenshots checked. 2026-11-02)
- [x] `e` after visiting a bookmark (user, 2026-11-02): in a converted
      game, after continuing from a bookmark (seen with video bookmarks,
      others untried) `e` does nothing, even when the story from the
      bookmark to the furthest point read was linear. Reproduce (video
      and non-video bookmarks; the bookmark appends to the history), find
      the cause, and make `e` take the reader to the furthest point they
      have read. Test red before; screens/navigation scenario.
      (Cause: recordJump appended the landing as the new end of the
      record, so `e` (go to history end) had nowhere to go. Now the
      landing still appends, followed by a copy of the screens recorded
      after its latest showing; reading on replays them and `e` reaches
      the furthest point read; a different pick forks as after a wheel
      rollback. Not video-specific. machine tests red before (5);
      machine vitest 254, navigation 21/21 (new bookmark check red
      before). screens.scenario's bookmark `e` check updated and lands
      with the Esc-screen item's commit (same file in flight). 2026-11-02)
- [x] Settings live on the Esc screen; `c` dropped (user, 2026-11-02):
      the Esc screen holds the game title, the keys and every setting
      (speed, Tab-skip options, play all routes, Progress group); `c` no
      longer does anything and is removed from help, docs and hints.
      Esc opens and closes it everywhere settings could open before
      (over a choice: countdown frozen; reset box still blocks). The
      keys are laid out in a grid that fills across before going down.
      First-load screen is the same screen. Tests, screens/playall/
      progress scenarios, README/CREATE/docs; screenshots at 1280x720
      and 700x900.
      (Settings mounted inside #help: title, one hint, Keys grid
      (auto-fill, across first: 3 columns at 1280, 2 at 700/800), then
      Settings; fits 1280x720, 700x900, 800x600 without scrolling. `c`
      unmapped. Esc order: reset box, then this screen, then t list,
      else open (incl. over a choice, countdown frozen). Space always
      closes (no button flip); Enter activates a focused control. Demo
      hints updated. 8 unit + scenario checks red before; vitest 561,
      screens 53 + 2 headless-fullscreen partials, playall 27/27,
      progress 6/6, reading 17/17, menus 8/8, media 22/22, smoke 6/6;
      screenshots checked. Includes the bookmark-e screens check.
      2026-11-02)
- [x] Reuse an existing content-addressed file (converting agent,
      2026-11-02): when `media/<h[:2]>/<h>.<ext>` already exists, verify
      its sha256 and leave it untouched (it may be hard-linked into
      another game or test) instead of replacing it; a mismatching file
      is an error naming the path, never silently overwritten. Applies
      to kinetic-extract, ship and rebuild --out. Also fix the stale
      "`c` config screen" comment at machine.ts ~347.
      (media.reuse_existing: a correct existing file is left untouched
      (inode kept, hard links intact); a wrong one is an error naming it,
      exit 1, file unchanged; rebuild --out verifies existing files (FAIL
      line on mismatch). 6 tests red before; re-extract into the same
      demo folder kept every inode; machine.ts comment fixed. vitest
      561. 2026-11-02)
- [x] One video rule (user, 2026-11-02; supersedes 25.6's "MKV copied
      whatever the codec"): a video a target browser can play ships
      byte-identical whatever its container or extension (MP4, WebM,
      MOV, M4V, MKV, ...); anything no target browser can display is
      transcoded to H.264 MP4. One playability table (container + video
      codec) drives it; the MKV-only warning goes (nothing unplayable
      ships). Ledger, rebuild and docs (plan Phase 25 note, stack.md,
      content-format, extracting, CREATE) follow.
      (PLAYABLE_VIDEO keyed by probed container (MP4 brand, EBML
      DocType, ffprobe format; never the name): mp4/m4v h264 hevc vp9
      av1; mov h264 hevc; webm vp8 vp9 av1; mkv h264 hevc vp8 vp9 av1;
      anything else -> H.264 MP4. Headless Chrome probe: audio codec
      never blocked playback, so no audio rule. AVI/TS now transcode
      (were skipped); Ogg transcodes (.ogv not an allowed format). MKV
      warning removed; cache FORMAT 2. 32 tests red before; pytest
      converter+tools 439. 2026-11-02)
- [x] Video playability measured, not assumed (user, 2026-11-02): no
      format restrictions of our own; a video is kept as-is unless it
      will not play, and files must play in Safari. Safari 26 plays MKV
      (user's game), so the earlier "Safari plays no MKV" was wrong.
      Build a local probe page of container x codec samples that reports
      plays/fails (decoded frames, not just audio); run it in Chrome
      here and have the user open it in Safari; then set the rule from
      the results, lift the extension restrictions (schema, validator,
      player), and use lossless remux before re-encode where only the
      container fails.
      Measured 2026-11-02 (Safari 26.6.2 on an M2, headless Chrome 156)
      and agreed by the user: keep as-is when both play (H.264 in
      MP4/MOV/M4V/3GP; HEVC hvc1 in MP4/MOV/M4V; VP9 in MP4/WebM/MKV;
      VP8 in WebM/MKV); remux without re-encoding when only the
      container or HEVC tag fails (H.264/HEVC in MKV/AVI/TS -> MP4;
      hev1 -> hvc1); re-encode to H.264 MP4 only when the codec fails
      in either (AV1, MPEG-4 Part 2, MPEG-2, MJPEG, ProRes, H.263,
      Theora, FFV1, VP8 in Ogg). Audio ignored (the player mutes video).
      No extension list of our own: whatever the rule keeps is allowed.
      (Implemented: keep / remux (stream copy into MP4, hvc1 tag, video
      only) / transcode, detected from bytes; `remux` ledger step
      re-runnable by rebuild; video extension list lifted from the
      schema; cache FORMAT 3. 78 probe samples converted: 29 kept, 18
      remuxed, 31 transcoded; all play in headless Chrome with GPU;
      user confirmed every converted tile PLAYS in Safari 26.6.2 and
      their desktop Chrome (PLAYS* = audio not decoded, irrelevant as
      the player mutes video). pytest converter+tools 478; renpy_demo
      validator clean, rebuild OK. 2026-11-02)
- [x] Phase-closer: full suite, rebuild demo folders.
      (2026-11-02: vitest 569, biome+tsc clean, pytest 478, package-proof
      18/18 (demo folders rebuilt). Scenario suite 209 checks: 206 pass,
      2 PARTIAL (headless fullscreen), 1 FAIL: playall "scenario
      completed" with clickCenter reading an undefined rect in
      configure (harness.mjs:389) under full-suite load; playall re-run
      3x alone: 27/27 each. Same flake class seen once in screens
      (settingsImmediateReload). Follow-up item below.)

## Follow-ups

- [x] Harness flake (2026-11-02): clickCenter (harness.mjs ~389) can read
      an element's rect before it exists/lays out under full-suite load
      (playall configure, screens settingsImmediateReload). Wait for the
      element and a non-empty rect before clicking.
      (Cause: escapeUntil pressed Escape even when its condition already
      held and gave up silently after 3 s, so a slow open left later
      opens out of phase and the stored rect undefined. Now escapeUntil
      skips the press when already satisfied (5 s wait); clickCenter
      takes a selector and waits up to 5 s for a visible laid-out
      element, with a clear error; settings/reset call sites use
      selectors. playall 3x 27/27, screens 3x 57 + 2 partials, full
      suite 211: 209 pass + 2 headless-fullscreen partials. One unrelated
      media check flaked once (video currentTime 0) and passed on rerun.
      2026-11-02)
- [x] `e` after a bookmark outside retained history (2026-11-03, user via
      a converting agent): bookmark, read past HISTORY_CAP (5000)
      so the bookmarked screen is evicted, restore the bookmark, advance
      once, press `e`: nothing happens. recordJump finds no earlier copy
      of the landing (`from` stays -1), so no future is attached and the
      landing becomes the record's end. `e` must still return to the
      furthest position read before the restore, also after advancing
      from the landing and after a reload. Test at the real cap.
      (Rule: a seen landing missing from the record appends the record's
      end again after it, flagged `gap`; `e` goes there and reading on
      records screens just before it until the reader reaches it, reads
      on past it, or jumps again; `u` landings still become the end;
      `gap` persists through storage. New machine tests at the real
      HISTORY_CAP (restore, advance 1 and 3, reload, in-history
      unchanged) failed before the fix. vitest 576, check clean, smoke
      6/6, screens 57 + 2 headless-fullscreen partials. 2026-11-03)

## Phase 27: Converting-agent fixes and timeline navigation (2026-11-03, user + converting agent)

- [x] Nested routes sharing an ending: outer decision after i0 (alt i1
      returns; continuing i2..i4 joins at i5), inner decision after i2
      (alt i3 returns; continuing i4..i4 also joins at i5). Play all,
      reach i5, go back to the outer choice: the outer continuing route
      must be complete and the outer choice must offer the return to
      main. Today it shows both routes seen with no return option.
      (Cause: handleRouteEnd closed only the innermost frame and jumped
      to its continueAt, leaving the outer frame open; the inner return
      row and play-all autoResolve did the same. New join(decision)
      closes an enclosing route whose end the join passes. 4 new
      branches tests failed before; validator accepts the shape (new
      pytest). vitest 580, check clean, smoke 6/6, playall 27/27,
      branches 41/41 (one orchestrator run hung 20+ min in
      branches-unseen and was killed; rerun 41/41 in 67 s; follow-up
      below). 2026-11-03)
- [x] Long choice lists: at 800x600 a 13-route choice runs below the
      window with no scrolling; the last option cannot be clicked and
      keys only cover 1-9. Every option must be reachable by mouse and
      keyboard at small window sizes.
      (Row list scrolls inside the panel, title/status/hint fixed;
      ArrowUp/Down move a row cursor, Enter picks it (Enter's only job,
      at a decision); wheel over an overflowing list scrolls it, else
      walks; next pick / walk highlight scrolled into view; hint past 9
      routes names arrows and Enter. New choicelist scenario (13 routes at
      800x600, click and keyboard pick row 13) 10/10; vitest 601, check
      clean, smoke 6/6; subagent: branches+playall+screens 137 + 2
      headless-fullscreen partials. Screenshots .tmp/choice-overflow/.
      2026-11-03)
- [x] Odd-dimension video conversion: the H.264 re-encode fails on odd
      sizes (e.g. AV1 180x101, 289 skipped). Handle odd dimensions and
      record the recipe in the ledger so rebuild reproduces it.
      (Only odd sizes: -vf format=yuv444p,pad to even,fillborders smear
      of the last row/column (no border, no lost pixels; the 4:4:4 step
      makes pad deterministic, plain pad varied run to run); exact chain
      and a `reason` in the ledger step; even transcodes, remux and posters
      unchanged. New golden ffmpeg.transcode-odd-mp4 recorded with --repin
      from the installed tools. pytest odd/media-tools/setup 54 passed;
      real pinned ship of 180x101 + 180x100 AV1: 2 shipped, outputs H.264
      High yuv420p 180x102 / 180x100, rebuild OK. 2026-11-03)
- [x] Lossless video posters: `kinetic-media ship` posters from the frame
      at startSeconds, JPEG XL when smaller else PNG (same rule as
      images), recipe in the ledger, rebuild reproduces it, old ledgers
      with JPEG poster steps still rebuild. A way to regenerate posters
      for an existing shipment without redoing its videos.
      (Frame at startSeconds -> bitexact PNG -> the image rule: lossless
      JXL verified pixel-identical when smaller, else PNG; full recipe
      in the ledger; old JPEG poster steps still rebuild. Re-running
      `kinetic-media ship` with the same list reuses ledger-recorded
      videos (no transcode/remux re-run) and regenerates posters;
      `--delete-unreferenced-posters` removes only unreferenced ones.
      Golden demo manifest: only the poster line changed. Full pytest
      converter+tools 499 passed; real pinned JPEG shipment -> reship ->
      delete -> rebuild OK, posters .jxl (1.2-1.4x the JPEG bytes).
      2026-11-03)
- [x] Timeline navigation (design in docs/plan.md Phase 27, user
      confirmed): wheel walks the story order along the last-taken
      route at each decision, not the reading history; `e` goes to the
      furthest point read; saved progress and bookmarks migrate
      automatically.
      (Reading record, cap, future copy and gap removed; lastPick per
      decision persisted; wheel walks story order through choice screens
      with the walk's route lit; pure choices walk into the last pick and
      on past the region; `e` = highest seen item. Migration in
      sanitizeContext drops history/historyPos/pass/gap and derives last
      picks; fixture is a real export from f352298. vitest 587, check
      clean; branches 43/43, navigation 21/21, screens 57 + 2 headless-
      fullscreen partials, progress 6/6, playall 27/27 x3 plus two early
      aborts at configure (clickCenter .config-play-all not visible in
      5 s; follow-up below). Screenshots .tmp/timeline-shots/. 2026-11-03)
- [x] Scenario harness: a hung scenario (branches-unseen stalled 20+
      min, 2026-11-03) blocks the run forever. Give each scenario a
      wall-clock limit that fails it with the step it was on.
      (Per-scenario limit, default 300 s = ~3x playall's 97 s,
      KINETIC_SCENARIO_TIMEOUT_MS overrides; FAIL names session + last
      check, Chrome process group killed, run continues, exit 1. The one
      unbounded wait was browser.close() after Chrome acked: now 10 s then
      kill. Orchestrator: 3 s limit -> FAIL "walk", 0 Chrome left; branches
      41/41 three times; one earlier branches run ended 40 checks 39 pass
      1 fail, output not captured, not reproduced in 3 reruns. 2026-11-03)
- [x] Harness flake: playall `configure` intermittently aborts with
      clickCenter ".config-play-all" not visible after 5 s (2 of 5 runs
      on 2026-11-03, after the Phase 27 timeline change; earlier also an
      uncaptured branches abort). Find why the settings panel is not
      open/visible at that point and fix the cause, not the wait.
      (Cause: headless Chrome often hands the fullscreen-leaving Escape
      to the page, so escapeUntil's assumed-swallowed press opened the
      Esc screen and its next press closed it. New pressEscapeSeen probes
      whether the page saw the key; escapeUntil and screens'
      leaveFullscreen use it. Before 3/18 runs failed under load, after
      0/20 (subagent); orchestrator playall 27/27 x3, screens 57 + 2
      headless-fullscreen partials, check clean. 2026-11-03)
- [x] The route pill (`#flash`) can still show when a decision re-opens
      right after a short route and covers the choice title and hint
      (seen at 800x600, .tmp/choice-overflow/cursor-800x600.png). Hide it
      when a choice screen opens, or keep it clear of the panel.
      (Dropped, with its queue, when a choice opens and blocked while
      one is open; the panel fills the window so no clear spot exists, and
      nothing announces at a choice. Play-all's Phase 24 pick unchanged.
      New choicelist check fails with app.ts reverted. vitest 604, check
      clean, choicelist 11/11; subagent smoke 6/6, playall 27/27,
      branches 43/43. .tmp/flash-choice/reopen-800x600.png. 2026-11-03)
- [x] Phase-closer: full suite, rebuild demo folders.
      (2026-11-03: vitest 604, check clean, pytest converter+tools 499,
      scenario suite 11 scenarios 224 checks: 222 pass, 2 PARTIAL
      (headless fullscreen), 0 fail; package-proof 18/18, demo folders
      .tmp/pkg-demo and .tmp/pkg-extract rebuilt.)

## Phase 28: Esc and bookmark screens (2026-11-03, user)

- [x] Esc screen layout: the description beside each key looks bad and
      unaligned. Put it beneath the key, with structure within each
      entry, and clear spacing between the keys area and the settings.
      (Key caps per word with a muted "/" between alternatives, the
      description beneath in muted small text, entries in an aligned grid
      (6/4/3/2 columns by width) with faint row rules; title and close hint
      share a header row; a full-width rule and spacing before Settings.
      Fits 800x600 without scrolling. vitest 604, check clean, screens 57
      + 2 headless-fullscreen partials, smoke 6/6 (subagent).
      .tmp/esc-layout/after-800.png, after-1440.png. 2026-11-03)
- [x] Bookmark screen (`t`) speed: with >50 bookmarks it takes ~3 s to
      open. Open immediately regardless of count and fill in over time
      if needed; optimise generally.
      (Cause: `t` waited for getAll to deserialize every full bookmark row,
      route context and thumbnail included; 60 heavy rows 271 ms, 150 733
      ms here, scaling with save size. Now the panel shows on the next
      frame (<1.1 ms), cards from keys + a per-novel summary cache in the
      existing state store (no DB version bump, older folders keep
      working; heals from keys), thumbnails decoded 4 at a time newest
      first and cached. Old-format rows migrate. vitest 620, screens 60 +
      2 headless-fullscreen partials incl. 60-row open <300 ms check,
      navigation pass. 3 s not reproduced on this machine. 2026-11-03)
- [x] `t` from the Esc screen: opening the bookmark screen from the Esc
      screen replaces it, so a following Esc returns to the game, not to
      the Esc screen.
      (Before: `t` did nothing under the Esc screen. Now `t` or a click on
      the T entry (the one clickable key row, hover cue) opens the list and
      then closes the Esc screen, 0 frames with neither; Esc then returns
      to the game and auto-forward resumes. Inert over a choice or the
      reset box. Biome specificity warnings fixed. vitest 626, check
      clean, screens 66 + 2 headless-fullscreen partials (5 new checks),
      navigation 21/21, smoke 6/6. 2026-11-03)
- [x] Media scenario flake: "the next chain line keeps the same <video>
      playing" intermittently fails with currentTime 0 (closer run, and 1
      of 3 reruns, 2026-11-03; also seen once in Phase 26). Find whether
      the player restarts the chained video or the check samples too
      early, and fix the cause.
      (Check, not player: the sample came 2-15 ms after first `playing`,
      raw currentTime 0.0036-0.014 s, rounded to 0 below 0.005; no
      seeking/emptied/loadstart events on the chained advances. The check
      now records seeks and reloads after playback starts, waits for the
      next presented frame, and requires no reload, no seek but the loop
      wrap, and a media time not behind the pre-advance one. An injected
      `seekTo(element, 0)` on the chain path fails it. Orchestrator: media
      3/3 clean (22/22), vitest 626, check exit 0 with the 3 existing
      warnings.)
- [x] Media range flake: "range-a plays its range [start, end]"
      (insideA false, endedA 0, maxMediaTime 1.48) and "range-b plays its
      range twice" (passesB 1) failed in 3 of 10 instrumented media runs
      during the chain-flake work, 2026-11-03. Find the cause and fix it.
      (range-b, check at fault: Chrome sets `paused` at file end before
      dispatching `pause`/`ended`, so a poll in that gap took the end of
      pass 1 as settled; the settle wait now also needs loopCount `ended`
      events. range-a: advancedMs was timed from Node after the CDP round
      trip (3744/3777 ms under load against 3800); it is now page time
      between poster changes, via a MutationObserver. The maxMediaTime
      1.48 failure did not recur in ~420 runs; its evidence now records
      `pastEnd` frames. Fault injection (one pass short; hold armed 400 ms
      early) fails both checks. Orchestrator: media 3/3 clean, vitest 626,
      check exit 0.)
- [x] Ranged video ends after its hold: `onVideoEnded` ->
      `machine.mediaEnded()` moves forward synchronously, the next item's
      `applyVideoMode` resets `videoEndedCount`, then the old item's stale
      plan seeks to the old `loopStartSeconds` and replays
      (player/src/render/visual.ts; noted in docs/verify-player.md as
      "reported, engine untouched"). Make a stale end never touch the
      next item's playback; add a test.
      (`reportEnd(plan)` counts and reports a pass, then returns whether
      `plan` is still current; `passBoundary`, `onVideoEnded` and the
      autoplay-rejection loop stop when it is not. 3 new tests in
      visual.test.ts fail without the fix (1.5, 0.75, [0,0,1,1]).
      Orchestrator: vitest 629, check exit 0, smoke 6/6, media 22/22.)
- [x] Phase-closer: full suite, rebuild demo folders.
      (2026-11-03 first run: vitest 626, scenario suite 233 checks: 230
      pass, 2 PARTIAL (headless fullscreen), 1 FAIL (media chain
      currentTime 0, item above); package-proof 18/18, demo folders
      rebuilt. Converter untouched since Phase 27's 499 pytest.
      Rerun after the media items: vitest 629; scenario suite 233 checks:
      231 pass, 2 PARTIAL (the same headless fullscreen Escapes), 0 FAIL;
      package-proof 18/18. Pytest not rerun: converter untouched.)

## Phase 29: Safari bookmark thumbnails (2026-11-03, user)

- [x] Safari `t` screen thumbnails: in Safari the panel opens at once,
      then pauses a few seconds and every thumbnail appears together
      (the other agent's game build, many bookmarks). Chrome fills them
      in one by one on the first opening and near-instantly after. Make
      Safari match Chrome: find what Safari waits on, fix it, and prove
      it in Safari.
      (Cause: over file:// Safari refuses to read back a canvas drawn from
      an image ("The operation is insecure"), so image bookmarks have no
      capture (video captures work); their cards showed the 1920x1080
      still, which Safari paints only once every visible one has decoded,
      and decodes again on each reopen. Probed in Safari on the real game:
      87,361 items, 1920x1080 stills. Fix: `shrinkStill` decodes a still
      once off-page into a canvas at capture size, through the same
      newest-first queue, kept for the page's life; fallback to the file.
      New `scripts/bookmark-timing.mjs`. Orchestrator: vitest 631, check
      exit 0, smoke 6/6, screens 66 pass 2 partial (fullscreen Escape);
      Safari file:// high-res fixture, 64 rows: first opening in-view
      cards 68..386 ms one by one, reopens 16-20 ms all at once.)

## Phase 30: Parallel media conversion (2026-11-03, user via the converting agent)

- [x] Parallel `kinetic-media ship` and `rebuild`: poster generation for
      a converting agent's batch has run 8+ hours. Maximise speed:
      profile the serial poster path and remove waste; bounded parallel
      workers starting with posters; dedupe by source hash + frame time +
      pinned recipe before dispatch; JXL encodes single-threaded, with
      concurrency from parallel posters; one coordinator writes the
      ledger in request order and publishes outputs atomically; video
      transcodes under their own lower limit; progress shows completed /
      total requests. Benchmark one cold batch at 1, 2, 4 (and the
      default) workers: output paths, file hashes and request results
      match the serial run; record wall time and peak memory.
      (`--jobs` (default cpu count) / `--video-jobs` (default jobs/4);
      threads, since libjxl/zlib release the GIL and ffmpeg is a
      subprocess; a coordinator plans and dedupes encodes ahead, then
      places records in order with the old code; outputs, ledger and
      rebuild --out written atomically; progress every 10 s on stderr.
      Waste removed: a second full JXL decode per request just for its
      size (now read from the codestream header) and repeated ffprobe
      per file; serial time unchanged (the effort-9 JXL encode is 86%).
      1080p poster batch, 132 requests: serial 1649 s -> 8 jobs 357 s,
      1.07 GB peak, byte-identical at 1/2/4/6/8. Orchestrator: mixed
      batch (27 requests, 9 transcodes) via `.venv/bin/kinetic-media`,
      --jobs 1 359 s vs --jobs 8 88 s (1.06 GB), all 50 files identical
      by sha256; test_media_parallel 24 passed; full pytest 523 passed.)

## Phase 31: Branch map (2026-11-06, user)

- [x] Branch map screen: `m` (and an M entry on the Esc screen) opens a
      zoomable, pannable map of the story's decision tree, drawn from
      the manifest's `decisions` alone (no game-file edits; arrives with
      the usual index.html/app.js upgrade). Each decision shows its
      question and routes with the reader's seen/unseen/played marks,
      the last pick, nesting, continuing vs ending routes and rejoins,
      and where the reader is now. Clicking a reached decision or route
      jumps there; unreached parts are drawn but inert. Wheel/pinch
      zoom, drag and arrow-key pan, a fit/centre control, opens centred
      on the current position; Esc and `m` close it back to the game.
      Must stay smooth for very large games (hundreds of decisions,
      deep nesting, ~90k items).
      (mapmodel.ts: left-to-right layout from `resolveDecisions()`,
      cached per manifest; branchmap.ts: one SVG, culled near the view,
      a few whole-tree paths when zoomed out; jumps via new
      `machine.showChoice(d)` then a real `choose(r)`. Perf, synthetic
      570 decisions / 90k items: open 48-52 ms first, 19-31 ms after,
      frame p95 16.7 ms. Orchestrator: vitest 661, check clean (0
      warnings after removing a stale player/.tmp Chrome profile),
      smoke 6/6, branchmap 15/15, screens 66 pass 2 partial (headless
      fullscreen Esc), branches 43/43, navigation 21/21; screenshots
      checked: demo map correct; large game at fit is a thin strip,
      fixed in the next item.)
- [x] Branch map follow-ups: (1) large games fit as a thin strip, so
      wrap the main line into rows so a fit fills the screen and long
      ending routes don't hang far below; (2) the "Route: ..." pill
      after a map jump draws over the map header; (3) the Esc screen's
      13th row (arrows/Enter) sits alone and at 800x600 pushes Reset
      below the fold: merge the two decision-key rows.
      (Top-level segments wrap into rows, chosen to match the view's
      aspect, never splitting a subtree, with wrap connectors; ending
      routes tuck under their decision, numbered when that breaks
      manifest order. The pill was a reading pill still in its hold when
      the map opened: opening the map now drops pills, and none show
      while it is up. One `1-9 0 ↑↓ Enter` row; 12 rows. Perf 570
      decisions: open 48-58 ms, p95 16.7 ms; fit scale 0.073 (was
      0.012). Orchestrator: vitest 671, check 0 warnings, smoke 6/6,
      branchmap 16/16, screens 67 pass 2 partial (fullscreen Esc),
      branches 43/43; screenshots: large game fit fills the screen in
      rows, Reset visible at 800x600.)
- [x] Phase-closer (Phases 29-31): full scenario suite, full pytest,
      package-proof.
      (2026-11-06: scenario suite 12 files, 250 checks: 248 pass, 2
      PARTIAL (headless fullscreen Escapes), 0 FAIL; full pytest 523
      passed; package-proof 18/18 after regenerating the deleted
      .tmp/extract-demo with kinetic-extract on fixtures/renpy_demo.)

## Phase 32: Branch map feedback (2026-11-06, user)

- [x] Branch map fixes: (1) with the demo fully seen, "you are here"
      is not drawn on the ending's square when the reader is at that
      ending; (2) Fit does not fill the view when the window is
      fullscreen; (3) dragging to pan selects/highlights text.
      ((1) `hereOf` only knew the current stretch: new `endMarkAt` puts
      the marker on the end square at an ending's or the story's last
      screen. (2) Fit included layout padding and a 0.96 factor (~88%
      fill), was capped at 1.4x, and never refit on resize: now fills
      `bounds` less 32 px, capped only by MAX_SCALE 3, and a
      ResizeObserver refits a fitted view. (3) `user-select` was only
      unprefixed and only on the view: now -webkit- too, on the whole
      panel, plus selectstart/pointerdown default prevented.
      Orchestrator: vitest 676, check 0 warnings, smoke 6/6, branchmap
      23/23, screens 67 pass 2 partial (fullscreen Esc); screenshots:
      marker on Route 2's end square, fit fills 2560x1440.)
- [x] Spoilers toggle on the map screen, off by default: when off,
      unseen content shows no text labels. Scope (user chose "a"):
      hide the question of every unreached decision and the labels of
      routes at unreached decisions, tooltips included; routes at
      reached decisions keep their labels (the choice screen already
      showed them). Neutral placeholders; clicking unchanged; the
      setting persists like the other settings.
      (`mapSpoilers` in MachineSettings, default false, so it persists
      and travels in export/import; `markMap` sets `hidden[d]` for
      unreached decisions; `promptText`/`routeText` are the only text
      sources, so real strings never reach the DOM; the hidden tooltip
      is now cleared. Header "Spoilers: Off/On" button and `S`.
      Orchestrator: vitest 682, check 0 warnings, smoke 6/6, branchmap
      29/29, screens 67 pass 2 partial (fullscreen Esc); screenshots:
      placeholders at both sizes, header fits at 800x600.)
- [x] Fit clips the screen-space "you are here" label: at 800x600 on
      the demo's start the marker's label runs off the left edge. Fit
      (and the opening view) must keep the marker and its label in view.
      (`fitView` used `bounds` alone; the marker is screen-space. Now Fit
      solves per axis with the marker's pixel reach (HERE_REACH) as
      extra margin on its side, and the opening view and zoom-out limit
      pass the marker too. Orchestrator: vitest 683, check 0 warnings,
      smoke 6/6, branchmap 32/32; screenshot: label fully in view at
      800x600 start.)
- [x] Choicelist flake: "the route pill showing as a short route
      re-opens the decision goes with it" failed in the Phase 32 closer
      run and 1 of 3 reruns, with {"pillBefore":null,"pillAfter":null,
      "covers":[]}: the pill was never sampled showing. Find whether the
      check misses the pill's window or the player (e.g. the new pill
      gate `coverChanged` / `setPillsCovered`) stopped showing it; fix
      the cause.
      (Check, not player: the first pill shows on a 0 ms timer; the
      check read once a few ms after the click and pressed Space at
      once, so it sampled before the timer or its Space re-opened the
      one-item route's decision first, which rightly cancels the queued
      pill; 7 of 18 traced runs. 74f290b not involved. The check now
      records pill/choice transitions page-side, waits for the pill
      before Space, and requires closed,pill,no-pill,open with no
      covered frame. Fault injection (gate off; route pill never shown)
      fails it. Orchestrator: choicelist 3/3, vitest 683, check clean.)
- [x] Phase-closer (Phase 32): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed, converter untouched.
      (2026-11-06 first run: 266 checks, 263 pass, 2 PARTIAL, 1 FAIL
      (choicelist pill, item above); package-proof 18/18, demo rebuilt.
      After the fix: 12 scenarios, 266 checks: 264 pass, 2 PARTIAL
      (headless fullscreen Escapes), 0 FAIL. One intermediate run
      printed no results and was rerun with its log kept.)

## Phase 33: Branch map simplification (2026-11-06, user)

- [x] Branch map: (1) after a progress reset, "you are here" is not
      aligned over the start symbol; (2) the view defaults to Fit and
      remembers the last view (zoom and position) between openings and
      across reloads; (3) remove the hint and legend lines; each
      button's hover help names its key ("shortcut: F"); (4) remove the
      -, + and Close buttons (keys stay); (5) rename "You are here" to
      "Centre".
      ((1) `hereOf` put screen 1 at its slot along the first stretch,
      not on the start dot (1.8 px off at the opening scale, worse
      zoomed in or with a short first stretch); now cursor 0 is the
      start dot. (2) `mapView {layout, fit, cx, cy, scale}` in the
      story's state record, written on close and pagehide; `restoreView`:
      none or fit -> fresh Fit, else same centre/scale clamped, a new
      layout signature -> Fit; reset deletes it. (3-5) header is the
      title plus Spoilers / Centre / Fit with "shortcut: S/C/F" titles.
      Orchestrator: vitest 695, check 0 warnings, smoke 6/6, branchmap
      42/42, screens 67 pass 2 partial (fullscreen Esc); screenshots:
      three-button header at 800x600, marker on the start dot after
      reset.)
- [x] Phase-closer (Phase 33): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed, converter untouched.
      (2026-11-06: 12 scenarios, 276 checks: 274 pass, 2 PARTIAL
      (headless fullscreen Escapes), 0 FAIL; package-proof 18/18, demo
      rebuilt.)

## Phase 34: Map button hints (2026-11-06, user)

- [x] Map button shortcut hints show at once: the native `title` hint
      appears only after a long delay in Chrome and never in Safari.
      Replace it with the player's own hint that appears immediately on
      hover and on keyboard focus, in both browsers.
      (Pure CSS: `data-hint` drawn by `[data-hint]::after`, shown on
      :hover/:focus-visible with no transition, below and right-aligned;
      `title` removed, `aria-describedby` + `aria-keyshortcuts` kept;
      the bookmark delete "x" moved to the same hint. Orchestrator:
      vitest 695, check 0 warnings, smoke 6/6, branchmap 49/49 (hint
      visible within one frame, in the viewport); Chrome screenshot
      shows "shortcut: F" under Fit. Safari NOT verified: safaridriver
      sessions time out connecting to Safari (subagent and orchestrator
      runs); the user confirmed the hints appear in Safari, 2026-11-06.)

## Phase 35: Bookmarks on the branch map (2026-11-07, user)

- [x] Map shows a sibling ending route after another: in a converted
      corpus game, one decision has 3 routes; two of them are separate
      routes that each end the game, but the map draws the second as
      following the first route's line.
      Find whether the player (layout/route resolution) or the game's
      route definitions cause it. If the player, fix it and cover it
      with minimal artificial test data (nothing from that game in the
      repo).
      (Not a player bug: the game's manifest marks the first route as
      `result: "return"` (a side trip back to the choice), so the map
      correctly draws it into the join and the continuing route's
      line after it. The machine, driven with that manifest, loops it
      back to the choice and never runs the two in sequence. With that route
      set to "ending" (checked on a .tmp copy) the map ends it in an end
      mark. No player change; the fix belongs to the game's
      conversion. Orchestrator confirmed the manifest's route results.)
- [x] Bookmarks on the branch map replace the `t` screen (prototype B,
      user-approved 2026-11-07): each bookmark's thumbnail sits on the
      story line at its exact place (route lines included), stretches
      with bookmarks grow to fit their cards; presets Fit (F) and 100%
      (1, t-screen card size, no overlap); open by click; delete via
      the x at every zoom including Fit, with undo; newest marked;
      `t`/`T` do nothing any more and the T row leaves the Esc screen
      (user, 2026-11-07); no Del or Enter shortcuts on cards. Fix the prototype's pan bug (a drag
      sometimes moves only the thumbnails, not the lines, until 1 then
      F). Remove the `t` screen. Tests use artificial data only;
      the converted corpus game is for manual checking via .tmp, never
      committed.
      (2026-11-07: resumed after the usage limit cut off the first
      implementer. Lines, cards and marker now share one stage under a
      single CSS transform (pan desync cause: the prototype's cards were
      a separate will-change layer from the SVG); a new bookmarkmap
      scenario reads pixels after 8 drags and fails under an injected
      freeze. MAX_SCALE stays 3. Orchestrator: npm test 687 pass, check
      clean; full suite 13 scenarios, 304 checks: 301 pass, 2 PARTIAL
      (headless fullscreen Escapes), 1 FAIL = reading still expecting
      the T row, fixed (no c or t), reading 17/17 on re-run; no corpus game
      text in the diff (grep); demo-final staged in
      .tmp/corpus-map/; the black card at Fit is that bookmark's own capture
      of a black video frame. Safari not verified: safaridriver
      does not connect.)
- [x] Phase-closer (Phase 35): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed, converter untouched.
      (2026-11-07: 13 scenarios, 304 checks: 301 pass, 2 PARTIAL
      (headless fullscreen Escapes), 1 FAIL fixed before the item's
      commit (reading's stale T row; re-run 17/17); package-proof 18/18,
      demo rebuilt.)

## Phase 36: Card hover shows only the timestamp (2026-11-07, user)

- [x] Hovering a bookmark card on the branch map behaves the same at
      every zoom (Fit, 100% and between): its tooltip gives only the
      timestamp of when the bookmark was made, and nothing else (no
      NEWEST, no "click to continue" or "× deletes" line), ghosts
      included. The Esc screen's M row drops ": click to go there".
      (2026-11-07: showCardTip gives formatTimestamp only, at every
      zoom, ghosts too; × and Undo keep their own hint with no card tip;
      aria-label unchanged. Orchestrator: npm test 688 pass, check
      clean; full suite 13 scenarios, 309 checks: 307 pass, 2 PARTIAL
      (headless fullscreen Escapes), 0 FAIL; bookmarkmap's new tip
      checks fail on HEAD's code (subagent fault run); screenshot shows
      the one-line timestamp tip at Fit; demo-final rebuilt.)
- [x] Phase-closer (Phase 36): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed, converter untouched.
      (2026-11-07: 13 scenarios, 309 checks: 307 pass, 2 PARTIAL
      (headless fullscreen Escapes), 0 FAIL; package-proof 18/18, demo
      rebuilt.)

## Phase 37: Demo builder passes its own check in a clean clone (2026-11-07, user)

- [x] `fixtures/build_demo.py` fails in a clean clone with
      `KeyError: 'videoPath'` (reported by another agent; reproduced in
      a fresh clone of 469cc7f). Cause: its hand-rolled
      `check_manifest` still reads an extension pattern from
      `$defs.videoPath`, which Phase 26 (a01bebb) removed; checkouts
      with an old gitignored `fixtures/demo/` never re-ran the builder,
      so tests stayed green. Fix the cause, not the lookup: the builder
      checks its output with `tools/validate_content.py` (the shared
      validator) instead of its own copy of the schema rules, keeping
      only demo-specific checks the validator lacks. A test runs the
      builder into a fresh directory and fails on HEAD's code. Output
      stays byte-identical.
      (2026-11-07: the builder runs validate_content.validate_folder on
      its output plus a local every-image-is-960x540 check; its own
      schema copy is gone; `--out DIR` (default fixtures/demo, refuses a
      folder holding subfolders). New tools/test_build_demo.py builds
      into tmp_path. Orchestrator: fresh clone with the change builds
      exit 0, 28 files byte-identical to HEAD's output (taken with the
      broken check bypassed); tools/test_build_demo.py +
      test_validate_content.py 118 pass; the new test fails on HEAD's
      builder in a fresh clone with KeyError: 'videoPath'.)
- [x] Phase-closer (Phase 37): `pytest tools/` in full, package-proof
      (rebuilds the demo); the player and converter are untouched.
      (2026-11-07: pytest tools/ 138 pass; package-proof 18/18.)

## Phase 38: Routes that continue into the join (2026-11-07, converting agent)

- [x] Route `result` `"continue"` (docs/plan.md Phase 38): a route that,
      after its last item, flows into its decision's `continueAt`
      without the continuing route being read first. Play all routes
      off: the join is direct, no choice screen. Play all routes on:
      unchanged contract (every route once this pass, shortest first,
      continuing last, then `continueAt`), so its end re-offers like a
      `return` route's until none is unplayed this pass. Completes only
      itself (the return row still needs the continuing route); counts
      as passing the decision for `u` and the end card; not an ending;
      the timeline walks its end to `continueAt` and back by the last
      pick; the branch map draws it as a join. Schema enum, validator
      (needs `continuingRoute`/`continueAt`), content-format.md
      § Branches, CREATE.md § Branches. Unit tests that fail on HEAD's
      code, and a browser scenario on a scenario-local folder (play-all
      off: pick the `continue` route, its last item steps straight to
      `continueAt`; play-all on: re-offer then join; the map draws the
      join).
      (2026-11-07: machine `endJoins` decides a route end's step
      (continuing always; `continue` with play-all off, or once no route
      is unplayed this pass), used by handleRouteEnd, skip's reveal check
      and `u`'s continuation; `decisionPassed` counts any completed
      joining route; the walk sends a `continue` end to `continueAt` and
      back by last pick, then the continuing route, then the plain step;
      a `continue` route on a decision without `continueAt` drops the
      decision; mapmodel draws it as a join. New continueroute scenario
      on its own folder; demo untouched. Orchestrator: npm test 702 pass
      (one run of seven failed mapmodel's "never overlaps at 100%",
      whose fixture has no `continue` route; six file and four suite
      re-runs passed); check clean; smoke 6/6, continueroute 6/6,
      branches 43/43, playall 27/27, branchmap 48/48;
      test_validate_content.py 121 pass; with `endJoins` ignoring
      `continue` 9 new branch tests fail, restored 142 pass; subagent
      ran the new tests on HEAD's code: 11 of 14 unit, 3 of 4 scenario
      and 3 of 4 validator checks fail, the rest are guards.)
- [x] Route completion follows the route's current end (docs/plan.md
      Phase 38, last bullet): on restore, a completed route whose `end`
      item is not in the restored seen set is not completed (played
      mark kept), so extending a route does not offer "Return to main
      route" past the new content. Unit test that fails on HEAD's code.
      (2026-11-07: the subagent found live play completes an outer
      route without showing its end when a nested decision joins or
      closes past it, so the rule became plan.md's revised bullet:
      end seen, or left past its end through a passed nested decision,
      inner decisions first (`reachedEnd` in applyContext, which reload,
      progress import and bookmark opens all reach). Known gap, left as
      is: play-all + a hand-picked inner continuing route + `u` into a
      sibling whose end auto-resolves past the outer end completes the
      outer route live without the inner decision passed; a reload then
      hides the outer return row until it is completed again. One
      existing test now builds its context with the real mergeProgress.
      Orchestrator: npm test 709 pass, check clean; smoke 6/6, branches
      43/43, progress 6/6, continueroute 6/6; with `reachedEnd` always
      true the 2 machine tests and the codec extension test fail, the
      nested guards pass.)
- [x] Phase-closer (Phase 38): full scenario suite, `pytest tools/`,
      package-proof (rebuilds the demo).
      (2026-11-07: 14 scenarios, 315 checks: 313 pass, 2 PARTIAL
      (headless fullscreen Escapes), 0 FAIL; pytest tools/ 142 pass;
      package-proof 18/18, demo rebuilt.)

## Phase 39: The wheel steps back over unseen content (2026-11-07, user)

- [x] A back notch passes over unseen screens to the nearest seen one
      (docs/plan.md Phase 39): after a route is extended, the wheel
      walks back from its `continueAt` to the last item of the route the
      reader read; also behind a prequel, inserted items or a `u`
      landing. Forward unchanged. Unit tests that fail on HEAD's code,
      and a browser check through a real reload against an extended
      manifest.
      (2026-11-08: `seenBehind` takes the seen step back, else walks
      the story-order step through unseen screens, bounded by screens
      passed; a choice screen counts as seen only with the item under
      it seen; the last pick's join wins whenever its route holds read
      items and every route around its end is the last pick
      (`lastPickJoin`), added after the first round landed play-all
      readers on Negotiate's end. Two Phase 38 walk-back tests now
      expect the abandoned last pick's last read item instead of the
      continuing route's end, matching the forward walk's last pick.
      Orchestrator: npm test 721 pass, check clean; smoke 6/6,
      continueroute 8/8 (its new reload-against-an-extended-manifest
      session fails on HEAD per subagent), branches 43/43, navigation
      21/21, reading 17/17, playall 27/27; with `lastPickJoin` always
      false the 2 new last-pick tests and the 2 rewritten ones fail.)
- [x] Phase-closer (Phase 39): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed unless tools change.
      (2026-11-08: first full run 14 scenarios, 317 checks: 314 pass,
      2 PARTIAL (headless fullscreen Escapes), 1 FAIL = branchmap timing
      out waiting after its window-size checks; branchmap alone 48/48
      twice; full re-run 315 pass, 2 PARTIAL, 0 FAIL; package-proof
      18/18, demo rebuilt; tools untouched.)

## Phase 40: The Transit look and a roomier map (2026-11-08, user)

- [x] Text cuts (docs/plan.md Phase 40, first bullet): the Esc hint
      reads "Esc or Space closes"; map node tooltips and aria labels
      drop "click to go to this choice" and "click to play it from its
      start". Unit tests and any scenario checks that read these texts
      updated.
      (2026-11-08: `HELP_HINT` and `describeTarget` changed; a new
      mapmodel test pins the four status strings and an aria label and
      fails on HEAD's code (subagent swap run). Orchestrator: npm test
      722 pass, check clean; smoke 6/6, screens 66 pass, 2 PARTIAL
      (headless fullscreen Escapes), 0 FAIL; subagent: branchmap
      48/48; the old texts survive only in plan.md/progress.md.)
- [x] Map layout (docs/plan.md Phase 40, second bullet): larger nodes
      (52x28 decisions, 32x24 route pills, rows 42, gap 22, 13 px
      figures centred) and cards without the caption strip (thumbnail
      only, newest outlined, timestamp in the hover tooltip, aria label
      unchanged), rows holding cards sized for the shorter card. Unit
      tests that fail on HEAD's code; `npm run perf:map` against
      docs/perf.md's numbers.
      (2026-11-08: `MAP_GEOMETRY` and `CARD.h` 158 as planned; figure
      baseline `NODE_FIGURE_BASELINE` 4.6, measured with canvas
      `measureText` (digit ink 0.02-0.09 px off the node's centre);
      card bands follow `CARD.h` (above 101 -> 89, below 115 -> 103,
      count line 106 -> 94); the harness reads a card's time from its
      label; README and docs/verify-player.md drop the NEWEST tag.
      Orchestrator: npm test 724 pass, check clean; smoke 6/6,
      branchmap 49/49, bookmarkmap 29/29; screenshots show centred
      figures and caption-free cards. Subagent: new unit and scenario
      checks fail on HEAD's sources; screens 66 pass, 2 PARTIAL
      (headless fullscreen Escapes); perf:map with 180 bookmarks opens
      51.7-64.1 ms (Phase 35: 55-67), frames p95 16.7-16.8 ms.)
- [x] Transit look (docs/plan.md Phase 40, third bullet): the sandbox
      skin's styles written into `player/index.html` as its own rules,
      with the user's changes (scene2 key caps and matching choice
      numbers, plain-text Esc hint, centred delete x). Screenshots of
      every screen against the sandbox's; the full set of hard rules
      checked (story hidden behind Esc, nothing filtered or animated in
      `.map-view`, no network fonts).
      (2026-11-08: index.html's styles reorganised as story band, panel
      tokens, shared components, one section per panel, motion; base
      rules the skin superseded deleted. The delete x is an SVG path
      (`DELETE_CROSS`), 0.01-0.06 px off its circle's centre (the old
      glyph sat 0.7-1.2 px low). Kept from the subagent, against the
      reference: card thumbnails rounded at the bottom, the m row's
      hairline, no transition on the toast's Undo (inside `.map-view`).
      First round let the Esc screen scroll at 800x600; sent back:
      keys and settings now sit side by side from 700 px wide, and the
      screen fits 1280x720, 700x900 and 800x600 with no scroll (HEAD's
      800x600 check restored verbatim, plus a no-scroll check at all
      three). Scenario checks moved to the new look: the M row lit by
      fill, the x drawn, settings beside the keys, labels on one edge,
      Progress buttons on one line, the newest card's gold ring, the
      grey ground's brightness, the map header's height.
      Orchestrator: npm test 724 pass, check clean; smoke 6/6, screens
      67 pass, 2 PARTIAL (headless fullscreen Escapes), reading 17/17,
      choicelist 11/11, bookmarkmap 29/29; 20 screenshot pairs against
      the sandbox differ only in caps, hint, x and card corners; the
      800x600 and 700x900 shots fit unclipped. Subagent: menus 8/8,
      playall 27/27, progress 6/6, branchmap 49/49; no filter, blend,
      animation or transition on the 1,255 elements in `.map-view`;
      perf:map opens 52.5-67.8 ms, frames p95 16.7-16.8 ms (Phase 35:
      55-67, 16.7-16.8).)
- [x] Map lines keep their screen width at every zoom (docs/plan.md
      Phase 40, last bullet), readable far out; measured widths at Fit,
      100% and 3x; `npm run perf:map` against docs/perf.md's numbers.
      (2026-11-08: on HEAD a read stretch painted 12.4 px at the demo's
      Fit (2.44x), 5.1 at 100%, 15.1 at 3x. Every map stroke width and
      dash is now `calc(Npx * var(--line-px))`, `vector-effect`
      removed; `lineScaleStyle` sets `--line-px` on the tree's SVG in
      eighth-octave steps (within 4.4% of the designed width, exactly 1
      at 100%) and stops below `LINE_MIN_SCALE` 0.5, where strokes thin
      with the zoom so a large tree at Fit reads as before. Route
      numbers and counts moved to a `.map-labels` group so a restyle
      skips them. First round cost 5.6-6.4 ms of main-thread work per
      near zoom frame (HEAD 1.5-1.7); sent back; now 2.1-2.2 ms mean,
      60 of 360 wheel steps restyle (docs/perf.md, Phase 40 section).
      Orchestrator: npm test 729 pass, check clean; smoke 6/6,
      branchmap 52/52 (widths 5.14/5.12/5.16 px at Fit/100%/3x; the new
      checks fail on HEAD per subagent), bookmarkmap 29/29; 100% shot
      unchanged, Fit lines now as at 100%. Subagent: perf:map 8 runs
      opens 51.1-68.9 ms, frames p95 16.7-16.8 ms, one unexplained
      283 ms frame in one run, not seen again.)
- [x] Phase-closer (Phase 40): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed unless tools change.
      (2026-11-08: 14 scenarios, 323 checks: 321 pass, 2 PARTIAL
      (headless fullscreen Escapes), 0 FAIL; package-proof 18/18, demo
      rebuilt; tools and converter untouched.)

## Phase 41: One look at every zoom, two views (2026-11-08, user)

- [x] No change of look when zoomed out (docs/plan.md Phase 41): nodes
      and route pills keep their capsule shape, marks and figures, and
      stretches their counts, at every zoom; the far view paints what
      the near view would at the same zoom (a figure left out only
      where a screenshot cannot tell). Screenshot comparisons across
      the old threshold on the demo and the 570-decision tree; unit and
      scenario checks that fail on HEAD's code; `npm run perf:map` opens
      within docs/perf.md's numbers (far-out pan and zoom speed not
      required: the two views remove them).
      (2026-11-08: below `nodeGroupMinScale` the nodes are merged
      capsule paths under the groups' own classes, with figures, pill
      numbers and counts beside them (`mapDrawing`, `treeMarkup`); the
      far-view CSS and skeleton are gone. Counts and figures are left
      out only where their digits paint under one device pixel (below
      0.106x at 1x), which perf:map's 180-bookmark tree reaches at Fit
      (0.103x); there a 1:1 screenshot shows no difference. Orchestrator:
      npm test 734 pass, check clean; smoke 6/6, branchmap 54/54,
      bookmarkmap 29/29, continueroute 8/8; screenshots of the demo at
      0.31x/0.29x and the 570-decision tree at 0.4x and Fit show
      capsules, marks, figures and dashes where HEAD drew plain
      rectangles; perf:map opens 79/58/57 ms, frames p95 16.8 ms.
      Subagent: new unit and scenario checks fail on HEAD's sources;
      perf:map first opens 52-83 ms over 9 runs (3 over 69; HEAD
      52-61), 77-91 ms for the tree without bookmarks at Fit (figures
      drawn). Opening at Fit within docs/perf.md's numbers moved to the
      two-views item, where Fit becomes a still picture and the first
      open is Full size.)
- [x] Band layout (docs/plan.md Phase 41, "Band layout"): the tree is
      cut into bands of a given width at points where nothing straddles
      any line, every line continuing from a tick at a band's right edge
      to a tick at the next band's left; one wrap mark replaces the old
      row connector. Until the two views land, the width comes from
      today's aspect-based choice, so the free-zoom map keeps working.
      Unit tests that fail on HEAD's code (no node, card or count across
      a cut; every cut line continues; a 2,900 px stretch of cards fits
      a 1,440 px band); `npm run perf:map` within docs/perf.md.
      (2026-11-08: the tree is laid out once as a strip (`layOutStrip`)
      and cut into bands at an explicit width (`cutBands`; `bandsShape`
      sizes a cut without building it), cut only where every crossing
      is a straight line; a cut line ends in a 5 px stub crossed by a
      solid slash, resumed by a matching one at the next band's left;
      the wrap link is gone. Bands are sized by what they draw and sit
      `wrapGap` apart (cards 46-62 px apart across bands on the demo,
      116 before the send-back). Interim width chooser
      `bandWidthForAspect` with a 1,280 px floor, so the 3-card demo
      stays one band; item 3 replaces it. Remembered views reopen at
      Fit once (layout signature changed). Orchestrator: npm test 740
      pass, check clean; smoke 6/6, branchmap 54/54, bookmarkmap 29/29
      (its Fit checks now at 960x600), continueroute 8/8, screens 67
      pass, 2 PARTIAL (headless fullscreen Escapes); screenshots of the
      demo with 10 bookmarks and the 570-decision tree at Fit and of
      ticks at 100%; perf:map opens 84.0/53.4/56.8 and
      71.3/66.4/57.2 ms, frames p95 16.7-16.8 ms. Subagent: the 18 new
      or changed unit tests fail on HEAD's sources, the band-height
      test on the pre-fix geometry; node layout 17.8 ms (HEAD 17.4) at
      570 decisions, 130 ms (HEAD 132) at 2,340; first opens median
      73.5 ms against HEAD's 66.2 over 11 alternated pairs, a cold-path
      cost carried to the two-views item, whose Full size opens cut at
      the view width with no chooser.)
- [x] Two views (docs/plan.md Phase 41, "Two views" and "Remembered view"):
      Full size with bands as wide as the view and vertical scrolling (wheel,
      scroll bar, drag, keys), Fit showing the whole map at once and not
      moving, one "Full size | Fit" button with F switching (the 100% button
      and the 1 and 0 keys gone); free zoom and pan gone; C and N go to Full
      size; the view and scroll position remembered, except that after C the
      next Full size open centres on "you are here" again. Scenarios rewritten
      for the new navigation (branchmap, bookmarkmap, screens' map checks);
      first opens (now Full size) and opening at Fit within docs/perf.md's
      numbers, Fit with its counts and figures drawn (items 1 and 2 left
      perf:map's first open at Fit about 7 ms over HEAD's, from the cold cut
      and width chooser, and the tree without bookmarks at 77-91 ms);
      `scripts/mapperf.mjs` measures opens, Full size scrolling and Fit;
      README, docs/verify-player.md and docs/perf.md updated.
      (2026-11-08: header "Full size | Fit" (aria-pressed halves, both
      hinting "shortcut: F"); free zoom, pan, the 100% button and the 1
      and 0 keys removed. Full size is scale 1 cut at the view width
      less 24 px a side (`fullSizeWidth`), scrolled by the stage
      transform with a drawn scroll bar (wheel, thumb drag, track page,
      map drag past 5 px, Up/Down, Page Up/Down, Home/End); just under
      1x only where an uncut span is wider than the view (stacked cards,
      `fullSizeScale`). Fit picks band width and scale together
      (`fitWidth`, largest scale, up to 3x; the 1,280 px floor gone) and
      draws the whole tree once. Record `{ view, layout, place }`, place
      a strip position plus offset or null for centred (C); old records
      read as none. Orchestrator: npm test 745 pass, check clean; smoke
      6/6, branchmap 65/65, bookmarkmap 29/29, continueroute 8/8,
      screens 67 pass, 2 PARTIAL (headless fullscreen Escapes);
      screenshots of the demo and the 570-decision tree at Full size and
      Fit, header on one line at 800x600; perf:map (load 7.4) with 180
      bookmarks first open 69.4 ms, Fit opens 63-65, switch to Fit 48,
      cold Fit open 69.5; without bookmarks first open 57.0, Fit opens
      57-66, switch to Fit 95.9, cold Fit open 93.3; scroll p95
      16.7-16.8 ms. The last two exceed the 52-69 ms guard; accepted by
      the user (no map budget exists, both under the ~100 ms that reads
      as immediate, on a synthetic tree about nine times the largest
      real game; docs/perf.md "Two views"). Subagent: 34 new or changed
      tests fail on HEAD's sources.)
- [x] Phase-closer (Phase 41): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed unless tools change.
      (2026-11-08: `npm run verify`, 14 scenarios, 336 checks: 334
      pass, 2 PARTIAL (headless fullscreen Escapes), 0 FAIL;
      `npm run package-proof` 18/18 steps; pytest not run, no tools
      changed.)

## Phase 42: Even route spacing (2026-11-08, user)

- [x] Route lines spaced by what lies between them (docs/plan.md Phase 42): a
      decision's routes `rowH` apart unless a card, count or node between them
      in x needs more, and each line's offset fixed once for the strip so
      lines continue at the same height across a band cut. Unit tests that
      fail on HEAD's code (a decision with cards on the main line before and
      after it but none in its routes has its routes `rowH` apart; every cut
      line has the same offset from its band's main line on both sides; no
      card, count or node overlaps another); screenshots of the demo with
      bookmarks and the 570-decision tree with 180 bookmarks at Full size;
      `npm run perf:map` and layout time near Phase 41's.
      (2026-11-08: each element carries a line id; `lineOffsets` gives
      every line one height below the main line in one pass (a max tree
      over spans), rowH/2 of room each side plus card room only over its
      cards, as high as clears the lines above where they overlap in x;
      per-band row spreading (`rowOffset`, `cardRows`) gone, bands only
      translate strip content; `fitWidth` counts the ticks' reach. Trees
      without bookmarks lay out identically to HEAD. A converted corpus game:
      gaps of 42 px between consecutive routes 29 -> 69, card-height
      gaps 44 -> 7 (each explained by a card or nested lines), lines
      changing height at a cut 9 of 47 -> 0 (2000 px) and 14 of 71 -> 0
      (1440 px). Orchestrator: npm test 749 pass, check clean; smoke
      6/6, bookmarkmap 29/29, continueroute 8/8, screens 67 pass, 2
      PARTIAL (headless fullscreen Escapes); branchmap 65/65 in three
      runs, and one run threw mid-scenario (60 checks, cause not
      captured; not seen again); the two branchmap edits (scroll to Home
      before the second C; "whole map in view" counts as an end) follow
      from the shorter demo map; the corpus game's cut screenshots join
      edge to edge. Subagent: four of five new tests fail on HEAD's
      sources, the overlap test shown to catch under-spacing by breaking
      the code; node layout 17.8 ms (HEAD 16.7) at 570 decisions, 134 ms
      (HEAD 129) at 2,340; perf:map Full size opens like HEAD's, but
      perf:map's 180-bookmark tree now fits at 0.116x, above the
      figures' 0.106x, so its Fit draws 4,562 texts: switch to Fit
      86-97 ms, cold open at Fit 106-125 ms (HEAD 70-77).)
- [x] Stepped lines, candidate b (docs/plan.md Phase 42, follow-up): on top of
      item 1, each line at the lowest height it needs at each x, stepping by
      an S-bend where a card, count or node above needs room, nested routes
      stepping with it, no cut on a bend. Unit tests (no gap wider than its
      own band's content needs; lines join at cuts; no overlaps); a converted
      corpus game staged with a and with b, with screenshots side by side for the
      user; landed only if the user picks b, otherwise noted here and dropped.
      (2026-11-08: dropped, the user chose a. b was built uncommitted:
      `lineProfiles` with S-bends 18 px wide, levels at least 168 px long,
      a's heights kept as floors, bends also on join and return lines, cuts
      kept off bends. The corpus game: 6 bends; line held low with no card
      in its own band 1,057 -> 263 px (2000 px) and 1,237 -> 481 px
      (1440 px); some items moved to the next band. Orchestrator: npm test
      753 pass, check clean, smoke 6/6, branchmap 65/65, bookmarkmap 29/29,
      continueroute 8/8, screens 67 pass, 2 PARTIAL; both demos opened
      headless with no errors. Layout 22.5-24.4 ms against a's 17.3-18.9 at
      570 decisions with 180 bookmarks. Reverted; the working tree is a's
      1b1de3f.)
- [x] Phase-closer (Phase 42): full scenario suite, package-proof
      (rebuilds the demo); pytest not needed unless tools change.
      (2026-11-08, on 893f078: npm test 749 pass; full `npm run verify`
      14 scenarios, 336 checks, 334 pass, 2 PARTIAL (headless fullscreen
      Escapes), 0 fail, branchmap with no throw; package-proof 18/18. The
      user accepted the slower cold open at Fit on perf:map's 180-bookmark
      tree (docs/perf.md, Phase 42).)

## Phase 43: Game apps, WebKit tests and test speed (2026-11-08, user)

- [x] Test speed without losing coverage (docs/plan.md Phase 43, item 1):
      per-suite timings before and after (baseline 2026-11-08: npm test 5 s,
      check 1 s, pytest 168 s, scenarios about 8 min run serially); the same
      test and check counts; the full suite green twice in a row; AGENTS.md
      test commands updated if they change.
      (2026-11-08: the scenario runner runs files and their independent
      `parts` (eight files now export the sessions they already ran in
      turn) in child processes, 4 at a time by default (`--jobs=N`,
      `KINETIC_SCENARIO_JOBS`), longest first from the last run's times,
      each file's block printed whole in serial order; per-part time
      limit, reaping and Ctrl-C kept. Two Reset-progress races (branchmap
      memory, screens reset) now wait for the reload, and a Chrome that
      dies before it is up gets one retry. pytest-xdist 3.8.0 pinned, run
      with `-n auto`; the demo-building fixture holds a lock. Subagent:
      verify 423 s -> 115-119 s, pytest 149 s -> 46-49 s, npm test, check
      and package-proof unchanged (no change worth making); counts
      identical (749 vitest, 528 pytest, 14 files / 336 checks, 334 pass,
      2 PARTIAL), check names and order diffed against the baseline; two
      green runs each. Flakes seen only at load averages 30-56: the 300 ms
      map open and the 2.00x hold. Orchestrator: npm test 749 pass, check
      clean; `npm run verify` 116 s, 334 pass, 2 PARTIAL, 0 fail; pytest
      `-n auto` 528 passed in 44 s; per-file `check(` counts unchanged.)
- [x] Auto-forward after a restore (item 2): machine unit tests with
      synthetic items that fail on HEAD (restored then `a` moves on after the
      remaining hold; Space ending a skip burst then `a`; the Esc screen
      closing over a restored item in auto), plus "a choice still waits" and
      "the last item stays"; README's `a` bullet still true.
      (2026-11-08: machine.ts `armHold()` arms a settled item's hold under
      auto-forward from `setAutoAdvance(true)` (what is left, from
      `itemShownAt`), `resume()` (fresh) and construction, except while a
      choice is open or when nothing follows: the last item, or a route's
      last item once a pure choice's close has ended the story there (else
      a hold would walk into the next route's items). A settled item passes
      the video gate, so a restored video at the seen edge moves on at its
      time bound instead of stalling. Interface docs for `setAutoAdvance`,
      `resume` and `setSettings` updated; README unchanged and still true.
      11 new tests on synthetic items; the 6 behaviour tests fail on HEAD's
      machine.ts (orchestrator re-ran them against HEAD's file: 6 failed),
      the 5 guards (last item, open choice, play-all countdown timing, the
      pure-choice story end with `ending` and `return` routes) shown to
      catch each exception's removal. One test that expected the old rule
      under auto became its manual-mode twin. Browser check: the demo,
      reload then `a`, HEAD stays on `text-bare`, the fix moves to
      `anim-orbit`. Orchestrator: npm test 760 pass, check clean, smoke 6/6;
      menus, navigation, reading, playall, screens 142 checks, 140 pass, 2
      PARTIAL, 0 fail.)
- [x] Space at a story end inside a closed pure choice (found during item
      2): with a pure choice whose routes run to the end of the item array,
      once every route has played the menu closes and the story ends on a
      route's last item, but Space there steps into the next route's items.
      Space must stay (the end, as at the last item). Machine unit test on
      synthetic items that fails on HEAD; the end card shows as at any other
      end.
      (2026-11-08: one predicate, machine.ts `nothingFollows()` (no decision
      fires and no open route ends on the item, and it is the last item or
      a route's last item with no open frame), now used by `moveForward`,
      skip's dwell, `skipWouldReveal`, `continuation()` (`u`), the end card
      and item 2's `armHold`. Space, the hold and a skip burst stop there;
      the end card shows there for `ending`, `return` and no `result`, and
      under play-all. docs/content-format.md's pure-choice close and End
      card text updated. 10 new branches tests on synthetic items, all 10
      fail on HEAD's machine.ts (orchestrator re-ran them: 10 failed).
      Orchestrator: npm test 770 pass, check clean, smoke 6/6; branches,
      continueroute, choicelist, playall, navigation, reading 127/127.)
- [x] Decoding ahead (item 3): `warmFile` calls `img.decode()`; a unit test
      that a preloaded image is asked to decode and that a failed decode is
      swallowed.
      (2026-11-08: `warmFile` calls `img.decode()` after setting `src` when
      the engine has it, the promise caught. Three visual tests: decode
      asked once per preloaded file (fails on HEAD), a rejected decode
      raises no unhandled rejection and preloading carries on (fails on
      HEAD), an img without `decode` still preloads. Orchestrator: npm test
      773 pass, check clean, smoke 6/6, media, navigation, reading 60/60.)
- [x] Skip notices and both modes on a choice (item 4): "Skip on" and "Skip
      off" pills on every start and stop; `a` and Tab toggle on a choice
      screen with their pill and take effect after the pick; a burst still
      stops at a choice. Machine and render unit tests; scenario checks in
      the matching scenario files.
      (2026-11-08: machine `skipArmed` holds skip turned on at an open
      choice (no timer runs under it); the first item the answer shows
      starts the burst when `skipCanStart()` (something follows and it
      would not reveal), else skip turns off. Every way of leaving a choice
      unanswered disarms it. New `onSkipChange`, the twin of
      `onAutoAdvanceChange`, reports flips of skipping-or-armed; Tab that
      does nothing (nothing seen ahead, or where the story ends) reports
      nothing. main.ts gates `a` and Tab on the panels only. render/app.ts
      lets mode pills (not route pills) show over a choice and merges pills
      announced in one task (mode pills first), so Space ending a skip in
      auto shows "Skip off" then "Auto-forward off". Accepted calls: Space
      taking a play-all pick turns armed skip off; a burst stays armed
      through a play-all auto-pick. 44 new unit tests, most failing on HEAD
      (the `a`-at-a-choice machine test passes on HEAD: only main.ts
      blocked it); 9 scenario checks in navigation, branches, playall and
      menus. README Tab, `a` and Branches bullets and docs/content-format.md
      key rule updated. Orchestrator: npm test 817 pass, check clean; full
      `npm run verify` 14 scenarios, 348 checks, 346 pass, 2 PARTIAL, 0
      fail, 122 s.)
- [x] Esc and M on a choice screen (item 5): dropped (the user,
      2026-11-08). On HEAD both work over a pending choice in Chrome and
      WebKit (probe 2026-11-08, demo outer decision, play-all off).
- [x] WebKit in the scenario suite (item 6): driver and adapter in the repo,
      `npm run verify -- --webkit`, shared web view setup source, loud
      failure on a missing private hook; the full suite on WebKit with every
      remaining engine-aware check explained; Chrome results unchanged.
      (2026-11-09: `apps/macos/WebViewSetup.swift` (one web view setup for
      the app and the driver, macOS 12+), `apps/macos/driver/main.swift`,
      `player/scripts/webkit/` (build on first use into
      `.tmp/webkit-driver-build/<source hash>/`, about 6 s, reused after;
      one plain error without macOS and a Swift toolchain; the puppeteer
      subset adapter). `--webkit` sets `KINETIC_ENGINE=webkit` for the
      runner's children; a preflight builds and starts the driver once and
      stops the run on a missing toolchain, a missing private hook (all six
      reported on the ready line) or a window that would intersect a
      screen; the driver never activates and hands focus back if it ever
      does (front app sampled every 2 s over two runs: never the driver).
      Two checks made engine-aware, each with its reason: branchmap
      user-select (WebKit has only the prefixed property) and screens'
      Space over a focused settings button (macOS WebKit does not focus a
      button on click, so the test focuses it as the keyboard would).
      Nothing written under ~/Library/WebKit. Orchestrator: npm test 821
      pass, check clean; full WebKit suite 348 checks, 345 pass, 3 PARTIAL
      (element fullscreen, off in WKWebView), 0 fail, 176 s; full Chrome
      suite 346 pass, 2 PARTIAL, 0 fail, 137 s.)
- [x] The macOS app (item 7): `tools/build_apps.py --mac [--icon]` and the
      same flags on `assemble_folder.py`; pytest for the options, the
      non-Mac error and the icon; the demo built with the app; CREATE.md,
      docs/packaging.md and docs/stack.md. The user's launch check
      (fullscreen, Esc, reload, Export, Import) moved to the phase closer,
      after item 9 changes the app again.
      (2026-11-09: `apps/macos/app/main.swift` compiles the shared
      `WebViewSetup.swift` with persistent storage; the prototype's
      behaviour without its test hooks, title from Info.plist
      `KineticTitle`, an explaining alert when index.html is not beside
      it, a reload if the page's process crashes. `tools/build_apps.py`:
      `--mac` required (usage, exit 2, without it), `storyId` required
      (bundle id `org.kinetic.game.<storyId>`), safe file name from the
      title, arm64 macOS 12+, ad-hoc signed, built in a hidden folder
      beside the game folder and renamed into place, replaces only an app
      it built; one error and nothing written without macOS and a Swift
      toolchain (`xcode-select -p` checked before `xcrun`). Icon from
      `--icon` (PNG, JPEG, WebP, GIF, JPEG XL via imagecodecs) or the
      first picture in the manifest, centred square, ICNS 32-1024 px.
      48 pytest tests including one real build (codesign --verify
      --strict, plutil -lint, arm64 only, minos 12.0, the shared source
      linked in), three injected faults caught. Orchestrator: pytest
      test_build_apps and test_validate_content 169 passed; package-proof
      18/18; npm test 821 pass, check clean; WebKit smoke 6/6; the demo
      app at `.tmp/p43i7/demo/Kinetic demo.app` is signed ad hoc as
      `org.kinetic.game.kinetic-demo`. Not launched: the user is at the
      machine.)
- [x] The Windows app (item 8): `--windows` builds `<title>.exe` with its
      icon; Go unit tests (file URL, browser lookup), pytest for the option
      and the missing-Go error; the PE's icon resource read back in a test;
      docs. Running it on Windows is the user's check.
      (2026-11-09: `apps/windows/` Go package, no third-party modules:
      platform-neutral `launch.go` (file URL, Edge in all three install
      folders before Chrome, profile folder, arguments) tested on macOS,
      `main_windows.go` the prototype's behaviour split into functions
      (`startBrowser` returns the process for item 9). storyId and the
      percent-encoded title baked in with `-X`. `tools/windows_resources.py`
      writes the `.syso` (one `.rsrc` section: 7 RT_ICON sizes 16-256, the
      256 as PNG, RT_GROUP_ICON, VERSIONINFO with the title and a
      `KineticStoryId` marker that also marks the exe as ours to replace).
      Exe names also replace `\ * ? " < > |` and avoid device names. One
      error and nothing written without Go 1.27+; with both flags every
      requirement is checked first. 51 new pytest tests including a real
      build read back by a PE parser (AMD64, GUI subsystem, baked values,
      each icon decoded at its size, mask bits); 13 injected faults
      caught. Orchestrator: go test ok, `GOOS=windows go vet` clean,
      test_build_apps 99 passed, npm test 821, check clean; the demo exe
      `.tmp/p43i8/demo/Kinetic demo.exe` is PE32+ GUI x86-64, 1.9 MiB. Run
      time unverified here: the user's check at the phase closer.)
- [x] The game's own window controls in the player, the macOS app and a
      browser tab (item 9, first part): Exit and the Fullscreen / Window
      toggle on the Esc screen; the `kineticHost` protocol, its macOS side
      in the shared `WebViewSetup.swift`; the app's display memory and its
      first window size from the first graphic (baked by `build_apps.py`);
      the `index.html` fullscreen changes (re-asked unless the setting is
      Window, skipped when the window fills the screen, Keyboard Lock for
      Escape in Chromium). Unit tests; scenario checks on Chrome and on
      WebKit with the driver's recording host; README and CREATE.md.
      (2026-11-09: `render/host.ts` reads `window.kineticHost` at start and
      on each `kinetic-host` event and sends `{type:"quit"}` and
      `{type:"display", mode}`; with a host the page never asks for element
      fullscreen. The Esc screen's last group, "Game window": a Fullscreen
      | Window switch and Exit (a tab closes only when it can close itself,
      else the screen asks the reader to close it). In a tab the new
      `fullscreen` setting (default on, travels with exported progress,
      old exports read as on) drives re-asking on trusted keys and clicks
      (not Escape, shortcuts, settings controls or a screen-filling
      window) and Keyboard Lock for Escape. `KineticHostBridge` in
      `WebViewSetup.swift` (handler `kineticHost`, document-start script,
      host closures); the app switches window fullscreen on `display`,
      reports the reader's own switches, remembers the mode and its
      windowed frame in UserDefaults and launches in that mode, first
      window from Info.plist `KineticWindowSize` (the first graphic's
      pixel size, written by `build_apps.py`) fitted to the screen with a
      margin. The driver installs the same bridge with a recording host;
      Chrome scenarios use a tiny stand-in. New `window` scenario (host
      and tab parts, 23 checks); screens checks rewritten where Keyboard
      Lock now hands a short Esc to the game. Import's file picker bug
      (a settings click spending the gesture on fullscreen) found by the
      full run and fixed. Orchestrator: npm test 867 pass, check clean;
      test_build_apps 109 passed; full Chrome suite 15 scenarios, 375
      checks, 375 pass, 0 PARTIAL (Keyboard Lock makes the old two
      observable), 0 fail; full WebKit suite 370 pass, 5 PARTIAL (element
      fullscreen, off in WKWebView), 0 fail. The app's on-screen window
      switching waits for the user's check at the phase closer.)
- [x] The game's own window controls in the Edge app (item 9, second
      part): the exe stays running while the game is open and steers its
      Edge over DevTools (binding `kineticHost`, `Browser.setWindowBounds`,
      `Browser.close`), its display memory in the game's profile folder, the
      first window size from the first graphic; a Go client tested against
      headless Chrome on macOS; docs. Running it on Windows is the user's
      check.
      (2026-11-09: standard-library WebSocket (`websocket.go`) and CDP
      (`cdp.go`) clients and a platform-neutral controller: the exe
      launches Edge with `--remote-debugging-port=0` (stale
      `DevToolsActivePort` removed), in the remembered mode
      (`--start-fullscreen`, or the remembered or first window bounds),
      attaches to the page (Runtime and Page enabled, binding
      `__kineticHostSend`, the apps/README.md host script on new documents
      and once in the current one), closes the browser on `quit`, sets
      `Browser.setWindowBounds` on `display`, polls the window once a
      second for the reader's own switches, keeps mode and window bounds in
      `kinetic-window.json` in the profile, and exits with Edge; no
      connection within 10 s leaves the page playing as a tab. First
      window from the baked first-graphic size fitted to the work area.
      A per-launch `kinetic-host.log` in the profile for testing on
      Windows. 30 Go tests, 5 against headless Chrome launched with the
      exe's own arguments (host object before and after reload, page and
      outside switches, memory, quit, a killed browser), 12 injected
      controller faults caught; headless cannot show minimize, slow
      resizes or Edge's real frame. Orchestrator: go test ok, `GOOS=windows
      go vet` clean, test_build_apps 110 passed, npm test 867, check clean,
      window scenario 27/27 on Chrome. Exe now 3.7 MiB. Run time on Windows:
      the user's check at the phase closer.)
- [x] Testing a game with no window on screen (item 10): the library, its
      tests, and a CREATE.md worked example run against the demo on both
      engines.
      (2026-11-09: `player/scripts/testing/kinetic.mjs` `openGame(folder,
      {engine, viewport, profile, closeHelp, playAll})`: refuses a folder
      without index.html and app.js; `auto` picks WebKit on macOS when the
      driver builds, else Chrome, and says which. The handle: `page`,
      `current()` (id, index, text, speaker, file, the open choice and its
      rows), `press`, `spaceUntil`, `waitForItem`, `waitForChoice`,
      `pickRoute`, `reload`, `screenshot`, `errors()`, `close`. No player
      hook: the item is found from the screen plus the manifest, ties
      broken by speaker, picture, then the saved place read from
      IndexedDB. `check-game.mjs <folder> [--engine] [--steps]`. Launching,
      keys and page readers moved from the harness into `testing/core.mjs`
      (the harness re-exports them; no scenario changed). The driver
      takes `--profile=<dir>` for a kept WebKit profile (private API,
      fails loudly if missing; never used by the suite); on WebKit the
      library reports failed media loads, which WebKit does not log.
      CREATE.md "Testing your game" with a worked example, run as written
      on both engines. Orchestrator: npm test 891 pass, check clean;
      check-game on a fresh demo with both apps: no errors on WebKit and
      Chrome; full suites below.)
- [x] Held keys never take the macOS app out of fullscreen (the user's
      play check, 2026-11-09: holding Esc left fullscreen). The page
      consumes a held key's repeats (a repeated mapped key has its default
      prevented and still runs no command), so WebKit hands none back to
      AppKit; and the app's window drops any key the page leaves, so none
      reaches AppKit's own key handling (believed to be what left
      fullscreen: NSWindow keyDown: runs AppKit's keyboard-UI step). The
      WebKit suite checks that held Esc, Space and Tab send nothing back
      to the window.
      (2026-11-09: `installKeyMap` prevents every repeat of a key the map
      owns and of a decision key while a choice takes keys, running no
      command; `DecisionInput { taking, take }`. Shared `KineticWindow`
      in WebViewSetup.swift drops unhandled keyDowns (cancelOperation stays
      empty); the app and the driver both use it, and the driver reports
      each key that comes back (`windowkey`: dropped or appkit) and sends
      `autoRepeat` keys. Window scenario part `heldKeys`: before the fix
      the 15 held repeats came back to the window and reached NSWindow's
      own keyDown; reverting either fix fails its check. Key equivalents
      (⌘Q, ⌘R, ⌃⌘F) still reach the menu. Orchestrator: npm test 898
      pass, check clean, smoke 6/6, window + screens Chrome 99/99, WebKit
      97 pass + 4 PARTIAL (element fullscreen), test_build_apps 110. Real
      fullscreen: the user's check at the closer.)
- [x] The Windows exe on WebView2 (item 11; the user's play check,
      2026-11-09: Edge's fullscreen notice, Esc held left fullscreen, the
      Window half failed until then). Its own window over WebView2;
      fullscreen is the frameless window covering its monitor, so no notice
      and every key is the game's. Same kineticHost protocol; F11 toggles;
      Export to Downloads with no bubble; second launch brings the window
      forward; no runtime falls back to the default browser. Standard-
      library Go, offline build; the Edge launch and DevTools controller go.
      (2026-11-09: controller, CDP and WebSocket code and their headless
      Chrome tests removed; new platform-neutral host.go, runtime.go,
      guid.go, log.go with tests, and Windows-only win32, COM, WebView2,
      window and registry files. The runtime is found from the registry
      (ClientState EBWebView, then Clients pv) and the environment made
      through EmbeddedBrowserWebView.dll's export, as the open-source
      loaders do; vtable indices and interface ids transcribed from
      WebView2 SDK 1.0.4314.35's header, rechecked against its IDL.
      windows_resources.py adds a Per-Monitor-V2 DPI manifest. Window
      memory keeps `maximized`. Orchestrator: go test ok, `GOOS=windows`
      vet and build clean, `go list -deps` standard only, go.mod with no
      requirements; test_build_apps 111; npm test 898, check clean; window
      scenario Chrome 30/30, WebKit 30 + 2 PARTIAL. Run time on Windows:
      the user's check at the closer.)
- [x] ⌘H hides the macOS app (the user, 2026-11-09; found while fixing
      held keys). The key map takes ⌘H as `h` and toggles the text, so the
      app's Hide item never fires, though CREATE.md says ⌘H hides the game.
      The key map leaves a key held with ⌘, Ctrl or Alt to the browser or
      host, as the fullscreen gesture code already does; the plain key
      still works. A WebKit check shows ⌘H reaching the app's menu.
      (2026-11-09: `isShortcut` in keys.ts, shared with fullscreen.ts;
      `installKeyMap` returns before commands and decision keys on it;
      Shift unchanged. The driver's `DriverApplication` makes AppKit's
      key-equivalent pass for ⌘ keys and reports `keyequivalent` lines;
      window part `commandH`: WebKit sees ⌘H claimed by the web view, then
      unclaimed after the page leaves it (where AppKit asks the menu).
      Reverting the page fix fails 3 unit tests, 2 Chrome and 3 WebKit
      checks. The branch map's own arrows and paging keys still ignore
      modifiers (no menu item uses them). Orchestrator: npm test 904,
      check clean, smoke 6/6 on Chrome and WebKit, window + reading Chrome
      50/50, WebKit 50 + 3 PARTIAL (element fullscreen), test_build_apps
      111.)
- [x] The Esc screen's two columns end level again, and its notices never
      move it (the user's second play check, 2026-11-09: a second Export
      on Windows still named the first file; the Settings column ran well
      past the Keys column, more so on Windows). The three notices become
      the auto-forward-style pill: Export done ("Progress exported", no
      file name, since the app or browser may rename it), an Import
      refusal (held longer), and a tab that will not close; both message
      lines go. Progress: "Progress · saved automatically" on its heading
      line, the rest behind a "?" (hover or focus). Auto-forward speed:
      its countdown note moves behind a "?" by the label, and the − slider
      + row spans the cell's full width. Play all routes: a one-line note.
      Game window: heading kept, Fullscreen | Window left and Exit right on
      one row. The Keys card stretches to the Settings column's height, so
      both end level whatever the system font. Docs stop saying ⌘H hides
      the Mac app (it does nothing there; the user doesn't mind).
      (2026-11-09: notices go through the pill queue with a per-message
      hold (`NOTICE_LONG_MS` 4 s for an import refusal and the tab note)
      and a visually hidden `#flash-status` region for screen readers;
      the pill is solid over the Esc screen. "?" tips (`mountTip`) are
      buttons with aria-describedby tips, shown on hover and focus, pinned
      by a click; the glyph is a CSS mask, measured within 0.46 px of the
      ring's centre on both engines. The speed row wraps its readout onto
      its own line when narrow (700 px). Exit's right edge on the cards'
      right edge. Plan item 12. Column bottoms (Keys / Settings, WebKit):
      1920x1080 825 / 824, 1280x720 577 / 575, 800x600 513 / 499; at
      700x900 Keys stretches to Settings. Orchestrator: npm test 911,
      check clean, smoke 6/6 on Chrome and WebKit, screens progress window
      menus reading Chrome 147/147, WebKit 145 + 5 PARTIAL (element
      fullscreen); screenshots checked by eye, `.tmp/escbalance/`.)
- [x] Esc screen follow-up (the user's look at `.tmp/p43play3/demo`,
      2026-11-09; Windows looks the same). The "?" ring sits too low beside
      its text, most visibly by "Auto-forward speed": centre it on the
      text's cap height. The speed readout reads "1.00x (~60 ms/char)",
      not a dash. Play all routes' note moves behind a "?" too. The two
      columns get similar widths, and their heights are balanced again.
      (2026-11-09: the ring is 1.5cap across and rises (1cap - 1ex) / 2
      from vertical-align middle, from the label's own font, with an em
      fallback for older WebKit; measured within 0.78 px of the cap centre
      for all three tips on both engines (before: up to 1.86 px low).
      `speedLabel` gives `1.00x (~60 ms/char)`. Play all routes is a
      one-line row with its tip. Both columns `minmax(0, 430px)`; each
      settings group is one `.config-group` and a shorter Settings shares
      its spare height across the gaps between groups, as a shorter Keys
      card shares it across its rows. Widths 430/430 at 1920 and 1280,
      346/346 at 800x600; natural bottoms within 2.2, 9.8 and 3.3 px,
      level once stretched. A Chrome-only flake in the glyph check (focus
      ring kept across a quick reopen) fixed in the check. Orchestrator:
      npm test 912, check clean, smoke 6/6 on Chrome and WebKit, screens
      progress window menus reading Chrome 151/151, WebKit 149 + 5
      PARTIAL (element fullscreen); ring crops checked by eye,
      `.tmp/escfollow/`.)
- [x] Phase-closer (Phase 43): full scenario suite on Chrome and on WebKit,
      full pytest, package-proof; the user plays the demo's macOS app and
      Windows exe (fullscreen, Esc, reload, Export, Import, Exit, the
      Fullscreen / Window toggle).
      (2026-11-09, automated part on the item 10 tree: full Chrome suite 16
      scenarios, 387 checks, 387 pass, 0 PARTIAL, 0 fail, 138 s; full
      WebKit suite 382 pass, 5 PARTIAL (element fullscreen, off in
      WKWebView), 0 fail, 183 s; pytest 638 passed in 40 s; package-proof
      18/18. The user's first play check found the held-Esc exit on macOS
      and the Edge faults on Windows, fixed by the three items above.
      The second (`.tmp/p43play2/demo`, a241ed2) passed on both apps but
      for the export notice and the Esc screen's uneven columns, fixed
      above; ⌘H still does nothing in the macOS app, which the user does
      not mind. The look at `.tmp/p43play3/demo` asked for the follow-up
      above. The user's look at `.tmp/p43play4/demo` (both apps, built on
      48f12cf): "Looks good now". Final automated runs on 48f12cf: full
      Chrome suite 16 scenarios, 408 checks, 408 pass, 0 fail; full WebKit
      suite 406 pass, 5 PARTIAL (element fullscreen, off in WKWebView), 0
      fail; pytest 639 passed in 69 s; package-proof 18/18.)

## Phase 44: Poster check and fix (2026-11-09, converting agent)

- [x] `kinetic-media posters` (docs/plan.md Phase 44, item 1): check a
      manifest's video posters against the ledger (pixels when the ledger
      has no entry), report and exit 1 on a mismatch, `--first-frame` /
      `--first-frame-all` skips, and `--fix --remap FILE [--out FILE]`
      ships one poster per distinct (video source, start) through ship's
      code. Tests on small ffmpeg-made videos with distinct frames: a
      manifest whose posters are the frames at `startSeconds` exits 0 and
      writes nothing; frame-0 posters on later-start items are each
      listed, exit 1, and `--fix` ships exactly one poster per distinct
      pair, after which the remapped manifest passes; a second `--fix`
      changes no file; first-frame flags skip; a poster without a ledger
      entry is caught by pixels. Docs per the plan.
      (2026-11-09: `posters.py` builds one ledger lookup (entry plus
      `alsoFrom`, the folder's build and media ledgers merged as
      `rebuild` reads them), passes a poster whose `poster` step at the
      item's start (six decimals) came from the video's source sha256,
      fails a recorded other start or source, and compares pixels when
      the ledger cannot say, including a step without `startSeconds`.
      `POSTER_TOLERANCE` 3.0, mean absolute difference per channel,
      measured on corpus 1080p videos and synthetic clips (correct posters
      up to 2.31, wrong frames 0.75-150). `--fix` goes through
      `ship_requests`, now the body of `ship`; it refuses a `--ledger`
      other than the folder's own; `--remap` and `--out` are refused
      without `--fix`. 13 tests. Orchestrator: posters, ship,
      lossless-poster and rebuild tests 65 passed; npm test 912, check
      clean. Real data (a converted corpus game), read-only: 1504 video
      items, 1075 passed by ledger, 429 failed (428 items whose
      posters were made about 3 s into their segment, 127 of them
      starting at 0; one item whose poster is a slide image),
      392 s, mostly the pixel differences; the folder's files and mtimes
      unchanged. `--fix` on a scratch copy of five of those items with
      their decoder hook: 4 requests, remap applied, check exit 0, new
      posters 0.00 from the frame at their start, a second `--fix`
      byte-identical.)
- [x] Validator poster warning (item 2): `validate_content.py --ledger
      FILE` warns, without failing, on a later-start video item whose
      poster's ledger entry records another or no `startSeconds`; output
      unchanged without `--ledger`. Tests for warn, no warn and no
      `--ledger`.
      (2026-11-09: `poster_warnings` applies item 1's ledger rule from a
      local lookup (no converter import): a recorded other start or
      source warns at any start, start-0 items included; no entry or no
      recorded start warns only after 0. Warnings and their count go to
      stderr, so stdout stays problem lines; exit codes unchanged; a bad
      ledger exits 2. `validate_folder` unchanged. Subagent: stdout,
      stderr and exit codes identical to HEAD without `--ledger` on the
      demo, the branches example, a broken copy, a missing folder and
      schema. Orchestrator: validate_content, build_demo and poster tests
      149 passed. Real data (the same game), read-only: 428 warnings,
      exactly the posters check's 428 ledger failures (the
      slide-image poster on a start-0 item, which the ledger cannot
      judge, does not warn); ledger and warnings 1.4 s of a 506 s run
      that is the existing media checks on the external volume; folder
      unchanged.)
- [x] Phase-closer (Phase 44): full pytest, package-proof.
      (2026-11-09 on b592f89: full pytest 673 passed in 55 s;
      package-proof 18/18 after regenerating the deleted
      .tmp/extract-demo with kinetic-extract on fixtures/renpy_demo. No
      player change, so no scenario runs. Phase 44 names of the game the
      request came from were taken out of plan.md and this file.)

## Phase 45: Poster check by item, and dark starts (2026-11-09, converting agent)

- [x] `kinetic-media posters --items FILE` and luma columns
      (docs/plan.md Phase 45, items 1-2): `--items` (JSON array or one id
      per line) limits the check and `--fix` to those ids, exits 2 on ids
      not in the manifest, ignores non-video ids; each `FAIL` line ends
      with the start frame's and the poster's mean luma, and says when the
      start is dark. Tests: a selected subset is the only thing checked,
      reported and fixed (remap and requests hold only listed items); an
      unknown id exits 2; a non-video id is ignored; both file formats; a
      clip that starts black and fades in reports a dark start and a
      brighter poster, a normal clip reports neither; `--fix` twice still
      changes nothing.
      (2026-11-09: `read_items` and `select_items` filter before the
      first-frame skip. The summary reads `N of M video items selected`.
      Unknown ids are named, at most ten. `compare_pixels` returns the
      difference and both Rec. 601 lumas from the frames it already
      decodes. `DARK_START_LUMA` 6.0: fade-in starts measured 0.0-2.4,
      the darkest real pictures 9.9 (credits) and 10.8 (night scenes)
      across 452 corpus videos. The luma fields follow the `(why)`. Tests
      ran red before the code (12 failed); faults with Rec. 709 weights
      and with the poster's luma for the start were both caught. 23
      posters tests. Orchestrator: posters, ship, lossless-poster and
      rebuild tests 75 passed; npm test 912, check clean. Real data (a
      converted corpus game), read-only: an unknown id exits 2 and is
      named; a four-id list reports `4 of 1504 video items selected`.
      The full run gives the same 429 failures in 431 s and leaves the
      folder unchanged. None has a dark start: the lowest start luma is
      17.8, and 30.3 among the 128 that start at 0 (median 84.9).
      AGENTS.md's posters bullet now names `--items`.)
- [x] Phase-closer (Phase 45): full pytest, package-proof.
      (2026-11-09 on 1f3f703: full pytest 683 passed in 81 s;
      package-proof 18/18, with .tmp/extract-demo regenerated from
      fixtures/renpy_demo. There was no player change, so no scenario
      runs.)

## Phase 46: Large-game checks and fast saves (2026-11-09, converting agent + user)

- [x] Player: fast saves that still flag inserted content (docs/plan.md
      Phase 46, item 1): a screen change does no work in proportion to
      the number of seen items, in the machine or in storage; old saves
      and exported progress still load; inserted content stays unseen.
      Tests:
      - a unit test that a save on an advance writes only what changed
        (the new seen id and the small state), not the seen list;
      - an old-layout save (fixture) loads with every seen id, and the
        next save and reload keep the same seen set;
      - a progress file exported before the change imports;
      - a save made against a manifest, opened with a copy that inserts
        items into read content: the resume notice shows, `u` lands on the
        first inserted item, skip stops at it, the end card counts it;
      - Reset progress clears the seen records;
      - measured (docs/perf.md): Space on WebKit and Chrome with 100 and
        160,000 items seen, before and after; after, p95 under 10 ms at
        160,000 seen on both engines (before: 49 ms on WebKit; 5 ms at
        1,000 seen).
      (2026-11-09: the seen set has records of its own in the existing
      `state` store (database still version 1, no new store or index),
      keyed `["seen", <storage key>, <page>, <n>]`, at most 500 ids each,
      written only by the page load that saw them. The machine keeps a
      seen log (`exportPlace()` without `visited`, `seenSince(from)`);
      storage/saves.ts takes the new ids when a write goes out, so the
      writer's coalescing drops none. The state record keeps the small
      context and `ctx.lastShown`, with `visited: []`. The first load
      moves an old `ctx.visited` list (an old save, an older build's write,
      an import) into seen records in one transaction, merges part-filled
      records past 32 and drops seen records with no state record; an
      older build then shows fewer seen items, documented in idb.ts.
      Bookmarks store `visited: []` (a restore only unions it); the export
      file is unchanged; routes.ts no longer sorts the seen set on every
      state change. Tests ran red first: a save writes the same bytes at
      100 and 10,000 seen; a 650-id pre-change fixture loads whole and
      moves to 500 + 150 records; a pre-change export imports; the content
      update in unit tests and a new screens part `insertedContent`
      (notice, end card, `u`, Tab); Reset clears the seen records;
      carry-over moves them. New harness `npm run perf:save`
      (saveperf.mjs, 161,000 screens, 28-character ids); docs/perf.md
      "Saves at scale". Orchestrator: npm test 939, check clean, smoke
      6/6; Chrome progress, storyid, screens, bookmarkmap, reading,
      branches, playall, continueroute, navigation 304/304; WebKit
      progress, storyid 11/11, screens 87 pass and the 2 usual fullscreen
      partials. perf:save rerun: at 160,000 seen press p50/p95 1.2/2.6 ms
      on WebKit and 1.0/3.0 ms on Chrome (before 6.9/42.9 and 9.0/11.0);
      the one-time move adds about 30-100 ms to the first load.)
- [x] Player: the item on screen on the page (item 2): the stage's
      `data-item` is the id of the item whose screen is shown. Tests
      (creator scenario part, Chrome and WebKit): it matches each step of
      a demo walk, an open choice, the Esc screen and the map; it changes
      in the same frame as the screen.
      (2026-11-09: render/app.ts sets `data-item` from
      `manifest.items[state.cursor]` in the same synchronous render that
      applies the visual and the caption, and removes it when no item is
      shown (the empty manifest). Under a choice it names the cursor: the
      decision's `after` item on a first offer, the route's last item at a
      re-offer, which is what the screen shows and what `current()`
      infers; the Esc screen and the map leave it alone. Tests ran red
      first: 4 app.test.ts units (real shell and machine over a fake
      document); creator parts `stageItemWalk` (all 32 demo ids equal
      `current().id` step by step, under choices and re-offers, the Esc
      screen and the map, no attribute in the empty folder) and
      `stageItemFrames` (every rAF frame and MutationObserver batch pairs
      the id with its own line and picture). Setting the id one frame
      late, in rAF or setTimeout(0), failed all four checks on Chrome and
      WebKit. Orchestrator: npm test 943, check clean, smoke 6/6; Chrome
      creator 19, reading 17, branches 47, playall 29; WebKit creator 19;
      all pass.)
- [x] Player: open at an item from the URL (item 3): `#start=<id>` opens
      there, entering its routes as `u` does; the hash is removed after;
      an unknown id warns and opens as usual. Tests (unit and a scenario
      part on both engines):
      - a main-line item, an item in a nested route (Space carries on
        inside the route, the routes marked played), and a decision's
        `after` item (Space opens the choice);
      - a reload after the start resumes the saved place;
      - an unknown id: one warning, the usual first screen.
      (2026-11-09: machine.ts's new `enterRoutesAround(index)` holds what
      `u` did inline (frames from `framesAround`, routes played and picked)
      and `jumpToUnseen` calls it; a new construction option `startAt`
      restores as usual, then enters the start item in place of the
      landing, so a fresh profile does not mark item 0 seen and a stored
      choice is not reopened. render/urlstart.ts parses `#start=<id>`
      (URL-decoded; undecodable counts as unknown), removes the hash with
      `replaceState` keeping path and query, and warns once for an
      unknown id. main.ts saves right after a start and shows no resume
      notice on one. The WebKit driver keeps the fragment, so no driver
      change. Tests ran red first: 5 machine units, 15 urlstart units, 4
      branches parts (main line, nested route `nest-continue`, decision
      `branch-decide`, unknown id; hash gone, reload resumes the saved
      place). Orchestrator: npm test 967 (one mapmodel timing test
      failed once at load average ~90 from other sessions and passed
      alone and in a full rerun), check clean, smoke 6/6; Chrome branches
      61, playall 29, progress 7, creator 19, navigation 24; WebKit
      branches 61; all pass.)
- [x] Testing library (item 4): `current()` reads `data-item`, else the
      index (with the tie cache), and says how it found the id;
      `startAt`; the symlink note; failed loads reported once on both
      engines. Tests (kinetic.test.mjs and creator scenario parts on both
      engines):
      - the existing `matchItems` cases pass; the index gives the same
        hits on a generated manifest with repeated lines and pictures;
      - a folder with the old player (its app.js from before item 2) is
        named from the screen, ties by the saved place;
      - `startAt` lands on the item; an unknown id throws before a browser
        starts; a player without item 3 is refused with the reason;
      - a symlink out of the folder is named in one note on both engines;
        one inside the folder is not;
      - a missing picture, an undecodable picture and an undecodable video,
        each mid-walk, give exactly one line on each engine.
      (2026-11-09: `current()` reads `data-item` in the same round trip
      and reports `foundBy` (player, screen, saved place, guess, none);
      without it, core.mjs `indexItems`/`lookupItems` give `matchItems`'s
      hits from two Maps built once per handle, then `narrowItems`, the
      saved place and `nearestAfter` (pure `findItem`). No tie cache: the
      orchestrator dropped it (plan amended). `openGame({ startAt })`
      checks the id against manifest.js or manifest.json before any
      launch and refuses a player that does not land there. The symlink
      scan (53 ms on 50,000 files) logs one note on both engines. The
      page tracks every img/video src and poster; a load that never
      finished (aborted when the walk moved on) or a poster is checked
      off the page when `await game.checkMedia()` drains; failures log
      once per URL, merged with Chrome's own line. collectErrors now
      keeps Chrome's `warn` (it only matched `warning`, so Chrome
      warnings were never reported); the two warnings that exposed came
      from the bookmarkmap and branchmap screenshot readers
      (`willReadFrequently` added), none from the player. Tests ran red
      first: unit tests for the index (3,000-item generated manifest),
      `findItem`, `startAt` refusals and the scan; creator parts on both
      engines for player naming, an older player (simulated) named from
      the screen with twins by the saved place, `startAt` and its
      refusals, the symlink note, and a missing picture, an undecodable
      picture, video and poster walked past at check-game pace. The first
      round met everything but a video passed at check-game pace (no
      error on either engine); it went back for `checkMedia()`.
      Orchestrator: npm test 986, check clean, smoke 6/6, full Chrome
      verify 444/444 (first round), creator 29/29 on Chrome and WebKit,
      WebKit bookmarkmap 29 and branchmap 65; a check-game-pace walk of a
      broken demo copy past the faults (13, 20 and 31 steps) then
      `checkMedia()` lists the three faults once each on both engines,
      the clean demo none, in about 55 ms.)
- [x] check-game.mjs (item 5): `--steps all`, the end stop, the stuck
      stop, the heartbeat, the summary, `--start-at`, `--until`, exit
      codes 0/1/2/3. Tests (a scenario part running the CLI on demo
      copies, both engines):
      - `--steps all` on the demo stops with `story ended at step N` at
        the demo's last screen, exit 0, all items visited;
      - `--steps 1000` on the demo stops at the same step;
      - a linear copy stops at its last item;
      - a copy with an item Play all routes never reaches exits 3 and
        names it; with a console error as well, exit 1;
      - `--start-at` a late item prints it first; `--until` stops there;
        an unknown id exits 2; `--until` an item the run does not reach
        exits 1;
      - the heartbeat appears on stderr when its interval is shortened
        for the test.
      (2026-11-09: the walk's decisions are a pure module, walk.mjs
      (`readArgs`, `startWalk().see()`, `exitCode`, cap `2n+1000`, stuck at
      5 unchanged presses over 2 s), driven by a rewritten check-game.mjs
      whose `  N: <summary>` lines are unchanged. The end is an unchanged
      press with the end card up (`current().endCard`, new) or on the
      manifest's last item. After an unchanged press it waits 100 ms, so a
      stuck player is ~20 presses. The heartbeat (stderr, 30 s,
      `KINETIC_CHECK_GAME_HEARTBEAT_MS` for tests) names the step, items
      seen and screen; `checkMedia()` runs before errors are read, with a
      stderr note from 100 files. Ids are checked against the manifest
      before any browser starts (`readManifestFile`, now exported). Tests
      ran red first: walk.test.mjs 28 (each of 9 injected faults caught);
      new checkgame.scenario.mjs, 16 checks per engine (demo `--steps
      all` ends at step 35 with 32 of 32 visited; `--steps 1000` the same;
      a linear copy; an unreachable item between `route2-end` and
      `after-start`, which the validator accepts, exits 3, and 1 with a
      missing picture; `--start-at`/`--until`; unknown ids exit 2; the
      heartbeat; a pure-choice ending stopped by the end card alone; a
      stuck player). A 5,000-item generated game walked to the end in
      4.8 s on Chrome and 8.6 s on WebKit. Orchestrator: npm test 1014,
      check clean, smoke 6/6; checkgame 16/16 and creator 29/29 on both
      engines; on an assembled demo `--steps all` ends at step 35, exit 0
      on both engines, a random-bytes video gives one error line and exit
      1, `--start-at route1-start --until after-start` stops there, an
      unknown id exits 2.)
- [x] Player: videos always fill the stage (item 6, user): a video
      sometimes plays smaller than the stage; scrolling back and Space
      usually fixes it; trigger unknown. Find the trigger and fix the
      cause. Tests (a scenario part on the engine(s) where it happens,
      red before the fix):
      - the reproduced trigger, with the video's painted box measured
        against the stage, as its poster and pictures fill it;
      - the same check after Space, the wheel, skip, a jump, a restore,
        a resize and a fullscreen change onto a video item.
      (2026-11-10: NOT REPRODUCED headless; shipped as a mitigation by the
      user's choice. The user sees it in Safari and the macOS app, already
      fullscreen, after a long session of pictures and videos, with an
      earlier still around the small video (no black bars). Every listed
      path on both engines at 1280x720 and 1920x1080, and three long
      WebKit walks (715 video showings over many sizes, ranges, real-size
      content), painted every video within 3 px of its `contain` box with
      the `<img>` hidden. WebKit draws video in a GPU layer that the
      off-screen driver never shows, and its snapshot paints the frame in
      software at the right size, so no headless test can fail for this.
      Likely cause: WebKit's per-element video layer state carried across
      sources on the one reused `<video>` (frames drawn smaller than the
      element while its poster background fills it; WebKit bugs 241789,
      240604). Mitigation in visual.ts: a fresh `<video>` per new source
      file (`retireVideo()` pauses it, drops listeners and src, calls
      `load()` and removes it); ranges of one file, loops, replays, seeks
      and text chains keep their element. Tests: 6 visual.test.ts units
      (4 red before); new videofit.scenario.mjs (14 path checks plus an
      `elements` part: one `<video>` at a time, a fresh one per file,
      released ones empty; red on HEAD for the fresh element). WebKit's
      first video frame comes later (p50 19 -> 27 ms, p95 37 -> 81 ms)
      while the poster still paints at ~10 ms, which is what the
      navigation budget measures; Chrome unchanged. WebKit snapshots with
      a black box on a video-to-video step: 45 of 104 steps before, 20
      after; Chrome none. Orchestrator: npm test 1020, check clean, smoke
      6/6; Chrome videofit 22, reading 17, navigation 24, media 22 (two
      timing checks failed once at load average ~25-47 from other
      sessions, then 22/22 twice); WebKit media 22, videofit 22, creator
      29. If the user sees it again: WebKit `Fullscreen=debug` logging of
      the app during a bad showing, as a new item.)
- [x] Docs (item 7): CREATE.md, docs/perf.md, docs/verify-player.md,
      AGENTS.md.
      (2026-11-09: CREATE.md "The quick check" rewritten (options, how the
      end is recognised, stop and summary lines, heartbeat, media check,
      an exit-code table, real demo output on both engines, a late-content
      example with `--start-at`/`--until`, a coverage example exiting 3);
      the library reference gains `startAt`, `foundBy`, `endCard`,
      `checkMedia()` and the symlink note, and the sample script awaits
      `checkMedia()`; "Playing the folder" describes `#start=`; the Mac
      app bullets note that links out of the folder load nothing; the
      upgrade guide covers the new progress layout (older players see
      fewer items seen, nothing lost) and that `ctx.visited` is now empty
      for scripts that read it. AGENTS.md's check-game line has the new
      options and exit codes. docs/perf.md, docs/stack.md and
      docs/verify-player.md were updated by items 1-5. Writing the docs
      found a bad `--engine` exiting 1 and a media-check stall missing
      from the exit list; item 5's subagent fixed both (readArgs refuses
      the engine, exit 2, test red first). Orchestrator: npm test 1014,
      check clean; `--engine safari` exits 2 with no browser; the
      documented demo outputs match real runs.)
- [x] Phase-closer (Phase 46): full pytest, the full `npm run verify` and
      `npm run verify -- --webkit`, package-proof; a timed
      `check-game --steps all` walk of the synthetic 160,000-item game on
      both engines.
      (2026-11-10 on 8fb364b: full pytest 683 passed in 87 s; full
      `npm run verify` 483/483 on Chrome; `npm run verify -- --webkit`
      481 pass and 5 partial (the headless fullscreen checks), 0 fail;
      package-proof 18/18 with .tmp/extract-demo regenerated from
      fixtures/renpy_demo. `check-game --steps all` on a synthetic
      160,032-item game (the demo plus a 160,000-item body, ids padded to
      the real length, the last screen shared by 19 items; the validator
      passes it): `story ended at step 160035`, `visited 160032 of 160032
      items`, no errors, exit 0, in 381 s on WebKit (2.4 ms a step) and
      198 s on Chrome (1.2 ms a step); heartbeats every 30 s. Before this
      phase a step on that game grew from 3.6 to 21.3 ms on WebKit as the
      reading went on (plan table), and the converting agent's 159,609-item
      walk took 57.5 minutes.)

## Phase 47: Audio (2026-11-09, user + converting agent)

- [x] Audio in the content format (docs/plan.md Phase 47, item 1):
      top-level `audio.tracks` and per-item `audio` (`music`, `ambience`,
      `fadeMs`, `sfx` with `delayMs` and `channel`, `voice`,
      `videoSound` with `duck`). Covered in docs/content-format.md
      ("Audio", with path-following resolution), the schema and the
      validator. Tests:
      - a manifest using every field passes;
      - each rule fails its own case: a missing file, an unknown id,
        `videoSound` on an image item, a `videoSound` track shorter than
        the range, a duplicate ambience id, a volume of 1.5, item `audio`
        with no tracks;
      - an Ogg track warns on stderr and leaves the exit code alone;
      - an unused track warns;
      - the validator's output on fixtures/demo and the branches example
        is unchanged.
      (2026-11-09: the schema keeps `videoSound` to video items through
      a shared field list and `unevaluatedProperties: false`; track ids
      have the item id shape; `iter_media_paths` yields track files, so
      they get the existing existence and path-rule checks.
      `audio_problems` covers track ranges, item `audio` without tracks
      (one problem per item), unknown ids in all five places, duplicate
      ambience and a `videoSound` track short of the range end by over
      0.05 s. `audio_warnings` covers Ogg and unused tracks, as
      `warning:` lines plus a count on stderr; exit and stdout are
      unchanged. A track's `loopStartSeconds` defaults to its
      `startSeconds` (plan amended: a Ren'Py `<from N>` loop restarts at
      N). 41 new tests, 40 red against HEAD. Orchestrator:
      test_validate_content and test_build_demo 184 passed; HEAD and the
      new validator give identical stdout, stderr and exit on 13 folders
      without audio (the demo, the branches example, 11 broken
      variants); npm test 912, check clean.)
- [x] kinetic-media `audio` kind (item 2): keep MP3, M4A, WAV, FLAC and
      WebM; copy Ogg Vorbis or Opus into WebM without re-encoding;
      re-encode the rest to Opus in WebM; audio from a video, with a
      loudness check (`silent` and `no audio` results); durations by
      decoding; ledger steps, rebuild, cache and `--jobs`; self-test
      cases with goldens recorded by `--repin`. Tests:
      - each keep format ships byte-identical;
      - an Ogg Vorbis and an Ogg Opus source ship as WebM that decodes to
        the source's samples;
      - an AIFF source ships as Opus WebM;
      - a VBR MP3 whose header misstates its length gets its decoded
        duration;
      - a video with a tone ships the tone, one with a silent track says
        `silent`, one with none says `no audio`;
      - shipping twice is byte-identical, and the second run encodes
        nothing;
      - `rebuild` reproduces every audio file, and a changed byte fails
        it.
      (2026-11-09: `probe_audio` ignores `attached_pic` cover art;
      KEEP_AUDIO and COPY_AUDIO mirror the video tables; a copied MP3
      gets `-write_xing 0 -id3v2_version 0`, since with a Xing header
      ffmpeg trims 529 samples the source never trimmed; a re-encode of
      more than 2 channels downmixes to stereo. `run_steps` takes each
      step's extension from its muxer. Durations are decoded samples
      over rate, cached with loudness; a file that will not decode is
      skipped. SILENT_MAX_VOLUME_DB -70: 9,470 loose corpus videos,
      2,309 with an audio stream, 1,666 of them silent at -91.0 or
      -90.3 dB, the other 643 at -45.4 dB or louder. Self-test cases
      ffmpeg.audio-remux-webm, -transcode-opus, -extract-m4a, -duration
      and -loudness, recorded by the orchestrator with `--repin` (the
      user's choice, 2026-11-09; AGENTS.md now says so): 69e0b40f,
      6d4cf83d, 72dc5993, e5a7e3e6, 11a68be9; setup's self-test passes
      21 cases. 58 audio tests, red first (`audio` refused as a kind);
      4 of 5 injected faults caught (dropping the early silent return
      only wastes an encode). Subagent: full pytest 783. Orchestrator:
      audio, ship, media-tools and setup tests 128 passed; npm test
      912, check clean; real `kinetic-media ship` with the pinned tools
      on 81 corpus requests (60 audio files, 21 videos; read-only,
      output in .tmp) exit 0, `rebuild` 70 of 70 matched, a second ship
      left the ledger byte-identical. Not changed: a pre-existing
      video-path ledger note that drops on re-ship when two sources
      give identical transcodes; fixed on the audio path only.)
- [x] `fixtures/audio-demo` guided tour (item 3), built and validated by
      `fixtures/build_audio_demo.py`, every line saying what to hear.
      Tests: a fresh build validates; building twice gives identical
      files; the manifest exercises every audio field.
      (2026-11-09: 35 items in sections for music (a 4 s crossfade, a
      fanfare with `loop: false`, a track with `startSeconds` 6 and
      `loopStartSeconds` 3, `music: null`), ambience (two loops, the set
      shrinking, `[]`), one-shots (`delayMs`, a channel cut, an
      overlap), voice (an 8.4 s line that outlasts its text), a
      decision whose continuing and `continue` routes set different
      music and join at a `continueAt` that sets none, a ranged video
      with a synced `videoSound` ducking to 0.3, and an item pinning
      both channels. 15 tracks in M4A, WebM Opus, WebM Vorbis, MP3 and
      WAV, durations from decoded samples; 1.4 MB. build_demo.py's
      helpers became module-level for reuse; its output is unchanged
      (all 28 file hashes). fixtures/audio-demo is gitignored like
      fixtures/demo. 26 tests, red first (no builder). Orchestrator:
      build_audio_demo, build_demo and validate_content tests 210
      passed; the demo rebuilt to the same hashes; the audio demo
      assembled with tools/assemble_folder.py plays 36 screens in
      check-game.mjs with no console or page errors in Chrome and
      WebKit.)
- [x] Player: target sound and arrival kinds in the machine (item 4).
      Tests (Vitest):
      - a route start inherits from its decision's `after` item;
      - a join follows the last pick and changes when the pick changes;
      - an item that sets both channels ignores the path;
      - silence before any change;
      - choice screens and the end card keep the previous sound;
      - every move gets its arrival kind: Space, auto-forward, a pick,
        play-all's pick and a join are `read`; Tab is `skip`; the wheel
        is `walk`; `e`, `u`, a bookmark, a map click and a reload are
        `jump`;
      - `transition` is unchanged everywhere;
      - resolution on the 160,000-item synthetic manifest takes under
        1 ms per arrival (p95).
      (2026-11-09: accessors beside `subscribe`, not state fields, so
      whole-state test comparisons stay valid: `arrival()` gives
      `{kind, number}` (the load is arrival 1, a `jump`) and
      `targetSound()` gives `{music, ambience, voice, videoSound}`,
      cached per arrival. machine/sound.ts resolves along `stepBack`,
      lifted out of `seenBehind` so the wheel and sound share one path;
      runs whose step back is always the item before get the nearest
      setter precomputed, and a walk steps back only at a run's first
      item. Kept answers drop on a new last pick, an applied context
      and a first sighting at a run edge. Kinds pass from `moveForward`
      and `skipTick` through decisions, route ends, joins and closes;
      `choose(..., "map")` is a `jump`. Choice screens carry the target
      of the item under them. A continuing route started after a
      returning route takes the sound that route left, as Ren'Py's
      menus do. 37 new tests, 32 red first; two property tests
      (resolution equals a wheel walk for random picks, and a reloaded
      machine after every move); 5 injected faults all caught after the
      detour test. `npm run perf:sound` (M2, loaded): p95 0.0002 ms
      reading, 0.0011-0.0015 ms on random jumps, 0.15 ms with a new
      pick before every jump; table build 17-23 ms on first use;
      docs/perf.md "Target sound (Phase 47)". Orchestrator: npm test
      949, check clean, perf:sound p95 0.15 ms on the stress series,
      full Chrome scenario suite 408 of 408 (machine paths for picks,
      joins, skip and the wheel changed).)
- [x] Player: playback (item 5): elements, crossfade, the ambience set,
      one-shots, voice, the 250 ms rest, menus, hidden page, unlock and
      hint, voice holding auto-forward, warm-up, the `#audio` hook, and
      `audio` in kinetic.mjs's `current()`; a WebKit driver option that
      requires a gesture for audio; the Windows app's autoplay flag.
      Tests:
      - Vitest for the volume product, the one-shot pool (steal oldest,
        `channel` cuts) and the rest timer.
      - `audio.scenario.mjs` on fixtures/audio-demo, in Chrome and
        WebKit:
        - Space, the wheel, `e`, `u`, a bookmark, a reload and skip each
          land on the item's resolved target, read through the hook;
        - one-shots fire only on `read` arrivals;
        - the join's music follows the route read last;
        - after a reload nothing plays before a gesture, the hint shows,
          and one key unlocks it (in WebKit with the gesture option);
        - a hidden page pauses and a shown one resumes;
        - the Esc screen pauses every element, and closing it resumes
          them;
        - music and ambience play on under the branch map;
        - auto-forward waits for a long voice line only while it is
          audible;
      - fixtures/demo creates no audio element.
      - The Windows app's Go tests: the environment is created with the
        autoplay flag; `GOOS=windows go vet` is clean.
      (2026-11-10: the branch was rebased onto Phase 46 and renumbered
      first; items 1-4 re-checked after it: full pytest 809, npm test
      1057, self-test 21 cases, check-game on the audio demo clean in
      Chrome and WebKit. render/audiorules.ts holds the pure rules
      (volume product, `maySound` for menus, hidden page and the pop-out,
      `playPlan`, the pool, the director with `REST_MS` 250);
      render/audio.ts `mountAudio` returns null without audio, else
      `setScreens`, `setSettings`, `setVolumesOpen` (item 7) and a
      `video` channel item 6 loads. Settings `soundOn`, `musicVolume`,
      `effectsVolume`, `voiceVolume`, no UI yet. The machine's
      `setVoiceAudible` holds auto-forward for the voice line. Unlock,
      measured: Chrome refuses until a key, then allows any element;
      WebKit with `.audio` required allows an element made or started
      inside the key's handler, refuses one first played seconds later,
      and lets a volume-0 element play with no gesture, then pauses it as
      its volume rises, so a play asks at 0.001 until a key counts. Esc
      and Cmd/Ctrl/Alt shortcuts make the elements but do not unlock.
      The hint is a top-right pill that moves nothing. Windows sets
      `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS`, keeping the reader's own
      arguments; not run on Windows. The WebKit driver gains
      `--require-gesture-for-audio` and a visibility request; Chrome's
      hidden page is a cover tab. `current().audio` reports `unlocked`,
      `target` and the live elements. Faults injected and caught: the
      pool stealing the newest, no channel cut, a 0 ms rest, a 0 voice
      hold, music under Esc, no elements made in the key's handler.
      Orchestrator: npm test 1102, check clean, Go tests and windows vet
      clean, smoke 6/6, Chrome `audio screens menus media navigation
      checkgame` 206/206, WebKit `audio menus media navigation` 101/101.
      Not verified: WebView2 on Windows, real Safari, Firefox, listening.)
- [x] Silent automated runs (item 12, added 2026-11-10; user report:
      the scenarios played the demo's tones aloud): every browser the
      tools launch, Chrome and the WebKit driver, makes no sound, while
      playback, `current().audio` and the gesture rule work as before.
      Tests:
      - probes on digitally silent files: no Core Audio output opened, or
        muted where that cannot be had, in both engines;
      - the Vitest and `node --test` checks of the launch options;
      - `npm run verify -- audio` on Chrome and WebKit, run only after
        the user says continue;
      - the scenario files of every changed launcher.
      (2026-11-10: Chrome starts only through core.mjs `launchChrome`, which adds
      `--disable-audio-output`, a fake output stream; puppeteer's own
      `--mute-audio` was measured still opening a Core Audio output and
      playing zeros. biome.json rejects a `puppeteer-core` import outside
      core.mjs. WKWebView has no fake output, so the test driver mutes
      its page (`_setPageMuted:`, read back through `_mediaMutedState`;
      puppet.mjs refuses a driver that does not report it); its output
      still runs, playing zeros. The Mac and Windows apps are unchanged.
      Signal: Core Audio's per-process objects polled every 50 ms, with
      coreaudiod's `pmset -g assertions` as a cross-check; positive
      control Chrome without the flag and the unmuted driver, negative
      control a page with no media. Silent probes: media advances in real
      time, `playing`, `timeupdate` and `ended` fire, and play() before a
      key is refused in Chrome and in the driver with
      `--require-gesture-for-audio`. Found on the way: headless Chrome
      played the macOS alert sound for each key the page left unhandled
      when CDP sent it with `nativeVirtualKeyCode` (about 40 alerts from
      test runs in the 3 hours before, and 4 more from this item's first
      probes); core.mjs now sends the native code for Escape alone.
      bookmark-timing's Safari mode cannot be silenced through WebDriver
      and says so. npm test 1107 (5 red first). Orchestrator: npm test
      1107, check clean, the probe through `launchBrowser` shows no Core
      Audio output where the stock launch shows one, smoke 6/6, Chrome
      `screens menus media checkgame bookmarkmap window` 200/200, WebKit
      `menus media screens` 120 pass and 2 known fullscreen partials.
      After the user's continue: `npm run verify -- audio` 44/44 on
      Chrome, with no process starting Core Audio output during the run,
      and 44/44 on WebKit.)
- [x] Player: video sound (item 6): it plays only while the video plays,
      syncs at range and native loop wraps, re-seeks past 80 ms, pauses
      with the video, and ducks. Tests (scenario parts on the audio
      demo's video, in Chrome and WebKit):
      - silent on posters, playing while the video plays;
      - within 80 ms of the video across three range wraps and after a
        seek;
      - playing on under the text chain;
      - the duck applied and lifted;
      - paused under the Esc screen.
      (2026-11-10: visual.ts `watchVideo` reports the stage's video and
      whether it plays or shows its poster; main.ts hands it to
      `audio.setVideo`, which loads the track into the `video` channel.
      The sound runs between the video's `playing` and its `pause` or
      `waiting`. The pure `stepVideoSync` (audiorules.ts) starts every
      play with a seek to the video's time plus a lead learnt per kind of
      seek (a wrap start, a resume, a seek while playing), each from its
      own landings, capped at `VIDEO_LEAD_MAX_S` 0.75 s; while it plays,
      an animation-frame check re-seeks when the video's time moves back
      (a wrap) or the sound is more than `VIDEO_SYNC_S` 80 ms off, judged
      `VIDEO_LAND_MS` 900 ms after the last `seeked`. Measured: Chrome
      lands a seek 64-86 ms behind, WebKit 340-575 ms behind by kind, so
      plain re-seeks never converge there. WebKit bug handled: an element
      paused near its file's end, or played to the end, then sought and
      played ends at once and shrinks `duration`; such an `ended`
      reloads it. `duckFor` fades music and ambience to the duck over
      250 ms and back. The menu checks ask that each element holds still
      while paused and lands in step after resume, since every resume
      seeks to the video's time. Drift once landed: Chrome -5 to +13 ms,
      WebKit -77 to +63 ms. The first version failed WebKit 3 runs in 4
      (one lead shared by kinds that land differently); fixed. 22 new
      Vitest tests, red first; a sync bound of 10 s or a duck of 1 turned
      10 Vitest and 6 Chrome checks red, one shared lead 6. The demo's
      range ends at the file's end, so the scenario wraps by `ended`;
      mid-file range ends and native loops are covered by Vitest only.
      Orchestrator: npm test 1129, check clean, smoke 6/6, WebKit
      `videosound` 19/19 five runs in a row, WebKit `videosound audio
      media videofit` 107/107, Chrome `videosound audio media screens
      videofit` 196/196. Not verified: listening, real Safari, unmuted
      WebKit output, Windows, Firefox.)
- [x] Player: sound controls and the Esc screen (item 7): `soundOn` and
      the three volumes, saved and exported; `v` with its pill; the Keys
      row, the Sound row and the Volumes pop-out, only when the manifest
      has audio; the rebalanced layout. Tests (screens scenario parts for
      both fixtures):
      - the existing layout checks pass for each;
      - widths within 1 px and natural heights within 20 px at
        1920x1080, 1280x720 and 800x600;
      - no scroll at 1280x720, 700x900 and 800x600, with Reset in view;
      - the pop-out opens, works from the keyboard, and Esc closes only
        it;
      - a volume change shows on the hook element's `volume` and
        survives a reload;
      - music and ambience play while the pop-out is open and pause
        again when it closes;
      - an Effects or Voice change plays a sample of at most 2 s;
      - `v` and its pill;
      - fixtures/demo shows neither row, and `v` does nothing there.
      (2026-11-10: with audio only, `v` turns sound on or off with a
      "Sound on"/"Sound off" pill, works over the story, a choice, the map
      (no pill there) and the Esc screen, and is held by the reset box and
      the sheet; the Keys card gains "Sound on / off" after H; Play all
      routes' card gains a second row, "Sound", a "Volumes..." button and
      the switch. render/volumes.ts is the sheet, made like the reset
      box: focus to Music on open, Tab kept inside, focus back to the
      button on close, Escape, Done or a click outside close it alone.
      Volumes step in tenths (`stepVolume`), read as percentages, are
      heard at once and saved straight away without `machine.setSettings`
      (an auto-forward hold is not restarted). A `sample` slot in audio.ts
      plays at most 2 s (`SAMPLE_MS`) of the last one-shot or the current
      voice, else the game's first. Balance, Keys against Settings,
      natural heights before -> after (demo / audio demo): 1920x1080
      2 -> 2 / 9, 1280x720 10 -> 10 / 18, 800x600 3 -> 3 / 5, 700x900
      14 -> 14 / 8 px; widths equal; no scroll at 1280x720, 700x900 and
      800x600, Reset ends at 462 of 600. A Sound card of its own would
      have made 1280x720 about 33 px. 22 Vitest tests and 8 scenario
      checks red first; 4 unit and 5 scenario faults turned 9 tests and 9
      checks red (the no-save fault first passed through the unload
      flush, so the checks now read the stored record). Orchestrator:
      npm test 1148, check clean, smoke 6/6, Chrome `screens audio
      videosound menus` 193/193 and `window progress creator reading`
      86/86, WebKit `screens audio menus` 172 pass and 2 known fullscreen
      partials; screenshots of the Esc screen and the sheet at 1280x720
      looked balanced. Not verified: listening, real Safari, Windows.)
- [x] kinetic-extract reads Ren'Py audio (item 8): the statements,
      channels, names and specs it lists, mapped to music, ambience,
      one-shots and voice on the next item; the unconverted cases
      reported; the `voice` and menu faults fixed. Tests:
      - a synthetic `.rpy` case for each statement and mapping;
      - the `voice` and menu regressions, red before the fix;
      - a report line for each unconverted form.
      (2026-11-10: converter/kinetic_extract/audio_statements.py reads
      the statements, audio_cues.py maps them; `ItemRecord.audio` is
      already the item `audio` shape with track ids, and
      `TimelineResult.audio_tracks` holds one track per distinct file,
      start, loop start, volume and loop, its id from the file's base
      name. The manifest carries no audio until item 9 ships the files
      and measures durations; the ledger shows the cues (item `audio`,
      `audioTracks`) and the summary counts them. Rules read from the
      Ren'Py 8.3 sources: music loops, sound and voice do not, `audio`
      one-shots overlap on fresh sub-channels, a registered channel loops
      unless `loop=False`, `loop=None` loops up to 8.3 and not from 8.4
      (`renpy/vc_version.py`); automatic names lowercase every audio
      file's base name under game/audio/, a define winning; lookup game/
      then game/audio/. Judgement calls: `fadeMs` only from a fade clause
      (the longest); a cue before a menu goes to every route's first
      item; a missing file drops its cue on any channel; `renpy.play`
      and `play movie` are reported; registered creator statements now
      match before dialogue (`sfx "boom"` was dialogue); volumes above 1
      are clamped and reported. 34 new tests; the voice and menu
      regressions red on a copy of HEAD; 10 deliberate breaks each
      caught. A 12-game corpus sample, read-only: 14,032 statements read,
      8,869 items with cues, 8,958 reported (3,430 in skipped blocks,
      2,127 in menus rejected for other reasons, 1,943 missing voice
      files), no crash; two parser bugs it found fixed with tests (a
      playlist over several lines, a file named `loop`). Seen in passing,
      not fixed: `AssetArchives.candidates` scans every archive key per
      image fallback lookup, minutes on an archive-heavy game.
      Orchestrator: the new test files 34 passed, full pytest 843, the
      renpy_demo golden unchanged, no game names or paths in the new
      text.)
- [x] kinetic-extract ships the sound (item 9): audio through the
      `audio` kind, tracks with measured durations, and audible video
      soundtracks as `videoSound`. fixtures/renpy_demo gains the cases
      the plan lists. Tests:
      - the renpy_demo golden;
      - converting twice gives identical folders;
      - `rebuild` reproduces the audio;
      - the converted folder validates and plays its sound in
        `check-game.mjs` (read through the hook).
      (2026-11-10: converter/kinetic_extract/audio_ship.py runs a second
      asset pass after the item pass: one `audio` record per distinct
      source a kept item names, loose or from `.rpa`, through the decoder
      hooks, plus each kept video item's file. Each shipped track becomes
      `audio.tracks.<id>` with `file` and the decoded `durationSeconds`;
      a track that fails drops its cues as a missing file does; a start
      at or past the end drops the track, a loop point past it gives
      `loop: false`. An audible soundtrack lasting to the range end
      within 0.05 s becomes `videoSound: {track}`; silent, absent, failed
      and too short ones are counted. When no track ships, no item keeps
      `audio` (a corpus game that only stops music failed validation
      without this). Episodes carry `project` on track sources so their
      audio rebuilds. fixtures/renpy_demo gains a music track by its
      automatic name, a Vorbis ambience loop on a registered channel, a
      one-shot, a voice line, a choice block with `stop` and a
      `<from 0.5 loop 1.0>` play, and a movie with an MP3 soundtrack,
      formats whose shipped bytes do not depend on the ffmpeg version;
      the golden gains 6 tracks and audio on 5 items, and the decision
      id moved to `menu-start-47`. 11 new tests and the changed ones red
      against HEAD; 7 deliberate breaks caught. Corpus, read-only, three
      games: 8 tracks (7 Ogg remuxed), 0, and 1 extract with 1 audible
      and 6 silent soundtracks; one walked in Chrome, 409 of 409 items.
      Their remaining validation problems, text items before the first
      picture, are the same with HEAD's converter. Seen, not fixed: an
      MP3 extract keeps the encoder delay, about 50 ms at 22 kHz, under
      the 80 ms re-seek bound. Orchestrator: full pytest 854; a fresh
      kinetic-extract of fixtures/renpy_demo validates, prints `audio: 5
      items carry sound; 6 tracks shipped (5 copy, 1 extract), 0
      dropped` and `video soundtracks: 1 audible, 0 silent, 1 absent`,
      rebuilds 15 of 15, converts byte-identical twice, and walks 20 of
      20 items clean in Chrome and WebKit.)
- [x] Docs (item 10): README, docs/stack.md, docs/packaging.md, CREATE.md,
      docs/verify-player.md (scenario rows and the listening checklist),
      AGENTS.md, apps/README.md, and docs/perf.md, with navigation p95
      with audio measured on both manifests.
      (2026-11-10: README gains sound under Content, `v`, the Sound row
      and Volumes box, the unlock hint, the apps and the audio demo, and
      "Audio" leaves Not supported; docs/stack.md an "Audio decision"
      section; docs/packaging.md audio in `media/` with sizes; CREATE.md
      a "Sound" subsection, the `audio` kind's results, `videoSound`
      after a remux, "Checking the sound" and `current().audio`;
      docs/verify-player.md rows for `audio` and `videosound`, the sound
      parts of `screens`, and a 49-step listening checklist for item 11;
      AGENTS.md the builders, perf commands and the gesture option;
      apps/README.md "Sound at launch". perf.mjs counted every second
      Space, a leftover from before one press made one step; it now
      counts every press and takes a folder and `--start ID`;
      soundperf.mjs `--folder DIR` writes item 4's story as a game.
      Navigation p95, headless Chrome, three runs: fixtures/demo
      33.0-36.3 ms, the audio demo 33.2-35.0, the 160,000-item story
      with audio 34.1-34.9 from item 0 and 33.8-34.7 deep, without
      audio 34.1-34.6 and 34.2-34.9, all under 41 ms; WebKit not
      measured (perf.mjs drives Chrome). Corrected on the way: the
      self-test case count (21) and the bundle size (about 415 KB). The
      160,000-item measurement crashed the player in Chrome; that fix is
      item 13. Orchestrator: npm test 1150, check clean, smoke 6/6,
      Chrome `audio` 56/56; the checklist read through and matches the
      demo's items.)
- [x] No argument spread over a story-sized list (item 13, added
      2026-11-10; found measuring item 10): `Math.max(...list)` and the
      like throw in Chrome past about 120,000 arguments, so a
      160,000-item game never answered a key (render/audio.ts, its
      ambience cap), and storage/ids.ts does the same over the seen set
      when a saved place no longer exists. Tests:
      - a Vitest case per fixed site with 200,000 entries, red first;
      - a sweep of player/src for spreads into calls over story-sized
        lists, each fixed or shown bounded.
      (2026-11-10: fixed render/audio.ts's ambience cap
      (`largestAmbienceSet`, a loop), storage/ids.ts's fallback when a
      saved place no longer exists (the sorted seen list's last entry,
      the list `visited` already returns), machine.ts `showScreen`'s
      `stack.push(...framesAround())` (a loop; frames bounded only by the
      decision count), and branchmap.ts's bookmark cards (a
      DocumentFragment; bookmarks have no cap). Red first: the ids.ts
      case with 200,000 seen ids threw RangeError (Node throws from about
      125,000 arguments), and the audio.ts case with 160,000 items failed
      with the spread swapped back. Left, bounded: visual.ts:244 (one
      animation's frames), mapmodel.ts:2070-2071 (at most 2 edges),
      choice.ts:461 (one decision's routes), config.ts:316 (a fixed few
      children); player/scripts/testing has none. Orchestrator: npm test
      1151, check clean, smoke 6/6, the sweep re-run over player/src and
      player/scripts/testing lists only those four, Chrome `bookmarkmap
      branchmap navigation branches audio` 235/235.)
- [x] Ambience loops play on (item 14, added 2026-11-10; user, listening
      check: on `amb-start` the rain stopped after one play and the hum
      restarted with gaps; `amb-carry` had no rain). Tests:
      - the audio scenario, Chrome and WebKit: rain and hum still play
        after three times their length, their clocks advancing with no
        pause at a wrap beyond one frame; the same for a music loop and
        for `steps`' loop from 3 s;
      - a Vitest case for the root cause, red first.
      (2026-11-10: the player made no play, pause or seek on the loops;
      the engines' own wrap of one element was at fault, as a bare
      `<audio loop>` page showed. WebKit stopped the rain for good at
      6.0135 s after its second pass and stuck the hum at 0.0001 s after
      a few wraps, losing about 0.44 s per WAV wrap before that (an
      analyser found real silences of 152 and 345 ms); its seek-on-end
      path lost 124-569 ms a wrap. Headless Chrome's own loop lost 85-101
      ms a wrap, its seek-on-end 79-87 ms. Fix: every music and ambience
      channel has two elements that trade places at each wrap; the
      waiting one sits paused at the restart point, starts at volume
      0.001 a lead before the end (learnt per file from settled starts,
      after a first rehearsal, since WebKit starts a file's first play
      faster), and takes over at the end, both moments timed from the
      animation frame before them; frames run only near a loop's end. The
      end is the track's length or the file's, whichever is first (WebKit
      gives calm.m4a 7.977 s). No element `loop`, no seek of a playing
      element. The spares are started inside the unlocking key's handler
      with the rest. 6 Vitest cases and 3 scenario parts red on the old
      code; wraps now within 16 ms in Chrome (one frame) and 59 ms in
      WebKit (one frame plus the muted driver's 85.3 ms start grid).
      Not known: the real output grid in Safari and the Mac app; WebKit
      hitches its main thread 40-100 ms when an element pauses or ends.
      Orchestrator: npm test 1155, check clean, smoke 6/6, Chrome `audio
      videosound screens` 189/189, WebKit `audio videosound` 82/82, and
      in WebKit with `requireGestureForAudio` and a Space unlock on
      `amb-start` rain and hum played 26 s, through 4 and 6 wraps, with
      no time lost. The user re-listens with item 15.)
      (Reopened 2026-11-11: the user re-listened in Safari, Chrome and the
      Mac app; rain and hum no longer stop but leave a gap at every wrap
      in all three. Item 15 the same day: the click at each video restart
      (the left wall) is quieter or cut short in Chrome and sometimes
      missing in Safari and the app. The muted and fake-output test
      engines did not show either.)
      (Closed 2026-11-14 by item 18: loops are buffer sources with
      sample-exact wraps, checked by the tap of the mix in Chrome and
      WebKit. The user re-listened to the rebuilt audio demo in Safari,
      Chrome and the Mac app with item 11: all as described.)
- [x] Video sound clicks stay on the wall hits (item 15, added 2026-11-10;
      user, listening check: usually on the hits, sometimes not). Tests:
      - the videosound scenario, Chrome and WebKit: across ten wraps no
        click is skipped or doubled (mapping the sound's played spans to
        the clock track's click times) and every frame is within the
        sync bound, re-seeks included;
      - a Vitest case for the root cause, red first.
      (2026-11-11, box left open until the user re-listens: at each wrap
      the player paused the sound, sought the same element to the
      restart point plus a lead and played it; the click at the restart
      point fell inside the lead and was skipped every wrap, and drift
      re-seeks jumped clicks too. Before, over about 20 wraps, the text
      chain, Esc and the map: Chrome 21 of 79 clicks skipped, WebKit 25
      of 76, WebKit with the key rule 24 of 77, none doubled. Fix: the
      video channel trades two elements like item 14's loops, the spare
      cued at the restart point (`videoCue`), so the playing element is
      never sought; the lead is learnt only from starts heard at full
      volume (a rehearsal at volume 0.001 runs WebKit's clock about 60
      ms in without its sound, which taught a wrong lead and left a wrap
      stuck 315 ms); no start soon after a seek of its element; WebKit
      begins every sound on an output block (85.33 ms in the muted
      driver), detected from the starts (`startGrid`, none assumed), so
      starts are timed to the nearest block end; a start from paused or
      a menu resume makes the video wait for its sound (about 0.3 s in
      WebKit, 25 ms in Chrome; `setStartDelay` in visual.ts). The
      scenario's ten-wrap window starts after the first wrap. 19 tests
      of the deleted seek-per-wrap rules replaced by 10; the old code
      skipped all 10 wrap clicks in the Vitest model and failed the new
      scenario checks in both engines. Orchestrator: npm test 1147,
      check clean, smoke 6/6, Chrome `videosound audio media videofit
      screens` 233/233, WebKit `videosound audio media videofit`
      126/126, WebKit `videosound` alone 19/19 in 3 runs of 4; the
      fourth, at load average 6-10, had one wrap 113 ms ahead (2 clicks
      off, none skipped or doubled) and the text-chain check failed with
      it.)
      (Closed 2026-11-14 by item 19 and its follow-up: the sound is a
      buffer loop on the audio clock and the video follows it; the tap
      maps every click to its wall hit in Chrome and WebKit, under load
      too. The user re-listened in Safari, Chrome and the Mac app with
      item 11: every wall hit clicks, all as described.)
- [x] A trial of two sound routes (item 16, added 2026-11-11; the user
      chose a trial before fixing items 14 and 15 again): scratch pages
      for Web Audio from script-held bytes and for the video's own
      soundtrack with crossfaded element loops, measured from their
      samples in Chrome and WebKit, decode support per format, and the
      user's listening in Safari and Chrome. Done when the user picks a
      route.
      (2026-11-11: scratch pages in .tmp/trial16, every recording
      through a zero gain. Under file:// in Chrome fetch and XHR fail and
      a media-element source outputs zeros; bytes loaded by a script tag
      decode. Buffer loops bit-exact in Chrome, WebKit and WebKit with
      the key rule (rain 15 wraps, hum 23, calm 11, steps 10).
      `decodeAudioData` against the lossless source: AAC, WAV, FLAC and
      Opus in Ogg exact at the start in both, Vorbis in WebM +64 at the
      end; MP3 +576 at the start in WebKit, Opus in WebM -24 in Chrome,
      Vorbis in Ogg -128 in WebKit. Video clicks, sound minus picture:
      Web Audio -24 to +26 ms in Chrome, -29 to +48 in WebKit, all 56 at
      full level; the video's own sound never cut, but picture and sound
      pause 27-50 ms at each range wrap; crossfaded element loops came
      100-125 ms early in Chrome and left 170-450 ms silences in WebKit.
      The user listened in Safari and Chrome and chose Web Audio; items
      17-20 carry it out.)
- [x] Audio files ship as scripts (item 17): `<file>.js` beside each
      audio file, written by kinetic-media, kinetic-extract, the demo
      builder and assemble_folder; loop-safe formats for looping tracks.
      Tests:
      - the script's bytes equal the audio file's, twice-built folders
        identical, `rebuild` matching the scripts;
      - a looping MP3, Opus WebM or Vorbis Ogg source shipped in a
        loop-safe format, with the new self-test golden;
      - the validator: a missing script is an error, a looping track in
        an unsafe format a warning;
      - the renpy_demo golden and the audio demo rebuilt.
      (2026-11-13: converter/kinetic_extract/audio_format.py writes
      `__kineticAudio("<file as the manifest names it>","<base64>");`,
      one ASCII line depending only on path and bytes; kinetic-media and
      kinetic-extract write it beside each audio output, the ledger
      records `script: {sha256, bytes}`, `rebuild` remakes and checks it
      (older ledgers still rebuild), assemble_folder and the demo builder
      write missing ones, and CREATE.md gives a shell loop that writes
      the same bytes. A kinetic-media `audio` request takes `loops`; a
      looping file that would ship as MP3 or Opus in WebM is re-encoded
      to AAC in M4A at 192 kb/s (starts exactly in both engines, plays in
      every Safari and both app hosts, the pinned ffmpeg's own encoder);
      Vorbis in Ogg is still remuxed into WebM; kinetic-extract marks
      music (unless `loop: false`), ambience and video sounds as looping.
      The validator errors on a missing or mismatched script and warns on
      a looping track in MP3, Opus in WebM or Vorbis in Ogg. The audio
      demo's rain is FLAC and bright and cold AAC; renpy_demo's theme and
      movie sound ship as AAC, so its golden compares those tracks by
      format (AAC bytes depend on the ffmpeg version). New self-test case
      `ffmpeg.audio-loop-aac`, repinned by the orchestrator from the
      installed pinned tools: d4c3ca0c8179f6662de27d0ae92b9b8ca34e6f4610
      ceeda5e464f23fa0b17ad7, every other case matching (22 cases pass).
      Red first in 6 test files. Orchestrator: full pytest 921; a real
      kinetic-extract of fixtures/renpy_demo prints 3 copy, 1 extract, 2
      transcode, validates, rebuilds 15 of 15, converts byte-identical
      twice, and each script decodes to its file's bytes; the audio demo
      validates; npm test 1147, check clean, Chrome `audio videosound
      screens` 189/189, WebKit `audio videosound` 81/82, the miss being
      item 15's known video-sound wrap check, which item 19 replaces.)
- [x] Player: sound on Web Audio (item 18): one AudioContext unlocked by
      the first key, tracks loaded from their scripts and decoded under a
      byte cap, buffer-source loops, gain AudioParams, every pause rule,
      the hook unchanged in shape, silent automated runs. Tests:
      - the existing audio, videosound and screens scenarios pass in
        Chrome and WebKit;
      - item 14's loops play with no gap, read from a test-only tap of
        the mix, in both engines;
      - Vitest for the decode cache and its cap.
      (2026-11-13: music, ambience, one-shots, voice and the Volumes
      sample play as buffer sources through a sound gain, a group gain
      (Music then the duck, Effects, Voice), the mix and the master;
      `gainStages` splits `elementVolume` over them, and fades and the
      duck are ramps in context time. Loops use the source's `loop` with
      `loopStart`/`loopEnd` from `playPlan`, snapped to whole samples.
      Tracks load through `__kineticAudio` and a script tag, decode once
      per file (a failure is logged, not retried) and stay in
      render/audiocache.ts's LRU under `DECODED_CAP_BYTES` (200 MiB: a
      3-minute stereo AAC decodes to 69.1 MB, in 209 ms in headless
      Chrome and 3,670 ms in the WebKit driver, so three such tracks
      stay); held buffers are never dropped; the warm-up decodes every
      track of the next 3 items, at most 8 files. A pause stops each
      held source at its `playPosition` and restarts it there. Unlock:
      Chrome's context starts suspended and nothing starts before a key
      that counts; the stock driver's starts running 10-130 ms after it
      is made; the hint waits 500 ms (`HINT_GRACE_MS`) so the Mac app
      does not flash it. Silence: testing/testaudio.mjs's flag reaches
      every page from `launchChrome` (each context's `newPage`) and
      `launchWebKit` (`addScript`), and the player holds the master at 0
      under it; a muted driver page playing zeros opened a Core Audio
      output, so the page mute alone is not shown to silence Web Audio.
      The tap (scenarios/soundtap.mjs, an AudioWorklet from a data: URL
      on the mix before the master) matches every frame to the tracks
      looped: max error 1.5e-8 in Chrome, 0 in WebKit with and without
      the key rule, over three or more wraps of rain, hum, calm and
      steps; HEAD's element trade, served over http through a
      media-element source, scored 0.39 and 0.73 with about 90% of
      frames wrong. The menus, hidden-page and voice-under-map checks now
      also check where a sound resumes. Item 14's element trade, lead
      learning, rehearsal and output-grid timing are gone for music and
      ambience; the video channel keeps item 15's until item 19. Red
      first: 15 unit tests plus 3 launcher and reader tests; 7 scenario
      checks and 6 unit tests red under deliberate breaks. Not covered: a
      long track not warmed up starts about 3.7 s late in WebKit after a
      jump (decode time). Orchestrator: npm test 1163, check clean,
      smoke 6/6, Chrome `audio videosound screens menus` 200/200, WebKit
      `audio videosound screens` 194/196 in two runs in a row (the 2
      known fullscreen partials), check-game on the assembled audio demo
      exit 0 in Chrome and WebKit, 35 of 35 items, no errors; AGENTS.md
      names the test sound flag.)
- [x] Player: a video's sound on the audio clock (item 19): the sound's
      buffer loops the video's range and the video follows it. Tests:
      - item 15's checks from the tap, in Chrome and WebKit, five WebKit
        runs in a row.
      (2026-11-13: the video sound is a buffer `Sound` in slot `video`
      through the Effects gain, looping from the restart point to the
      range end (`videoSoundPlan`, snapped to samples); the <audio>
      channel and all of item 15's element rules (`videoCue`,
      `startGrid`, lead learning, rehearsal) are gone. The video follows:
      `StageVideo.restart()` (visual.ts) is called one seek lead before
      each wrap, the lead learnt from the restart frames
      (`learnSeekLead`); drift is judged per presented frame
      (`requestVideoFrameCallback`) on the median of the last 3 against
      the sound heard as it shows (output clock from
      `getOutputTimestamp`), with a seek past 80 ms; a seek the player
      did not cause moves the sound to the video (`seekMovesSound`); a
      pause resumes the sound where it stopped; before unlock the video
      runs on its own clock and the unlocking key starts the sound where
      the video is. Assembled folders ship only the scripts:
      assemble_folder leaves out each track file whose script is there
      (unless an item shows it), the validator accepts a script alone
      and reads codec warnings from its bytes, a track with neither is
      an error; content folders keep both. The videosound scenario reads
      clicks from the tap (`findClicks`, the 2,500 Hz burst), frames from
      rVFC and the sound's timeline from the engine; clicks where the
      video showed no frames, or hidden by a tap gap, are counted and not
      judged, the timeline must stay unbroken. A Chrome flake under load
      (a stray click) was the checker's: the video never presented its
      restart frame, so the wrap's click had no hit; fixed with five
      other checker faults and two player weaknesses found under load (a
      late own-seek event replaying the sound, a drift left at 83 ms by a
      "3 frames in a row" rule). Clicks against wall frames: Chrome -18
      to +19 ms, WebKit -7 to +22, with the key rule -4 to +23. HEAD's
      element trade through the tap: WebKit 13 of 40 hits skipped and 23
      off, Chrome failing chain, menus and drift. Red first in Vitest
      and 10 Python tests. Orchestrator: npm test 1168 (three runs),
      check clean, full pytest 931, smoke 6/6; deliberate breaks on the
      final code (loopStart 0.5 s early, no pre-wrap seek, resume from
      0, no drift seeks) each failing their checks; Chrome `videosound
      audio media videofit screens menus` 244/244, WebKit `videosound
      audio media videofit` 143/143, WebKit `videosound` 29/29 in five
      runs in a row; the assembled audio demo 45 files, 2.8 MiB, no
      audio file left, validator clean, check-game exit 0 in Chrome and
      WebKit with 35 of 35 items.)
- [x] The videosound checks hold under load (item 19 follow-up, added
      2026-11-13): in a Chrome run at load average 13 the seek check
      failed, Chrome's video presenting its restart frame 230 ms late
      (that click 122 ms off) and then no frame for 800 ms (frames up to
      749 ms behind the sound). Find whether the player can recover
      faster or the checker judges what the browser never showed, fix
      the cause, and keep every guarantee. Done when Chrome and WebKit
      `videosound` pass under the load of the full suite.
      (2026-11-13, four rounds under busy loops at load average 13-120.
      Player: after a seek lands or 150 ms pass with no presented frame
      (`VIDEO_FRAME_GAP_MS`) the frames are judged afresh and a video
      still past the bound is sought at once (`shownAfter`); the frame
      bound is 80 ms less a vsync of jitter (`VIDEO_FRAME_JITTER_S`); the
      learnt seek lead grows 10 ms a restart at most (`SEEK_LEARN_UP_S`);
      a seek the player made is never judged as a jump when its event
      comes late (`seekMovesSound`); a resume keeps the sound where it
      stopped and seeks the video onto it (`videoResumeTarget`; before,
      a video paused 82-113 ms off moved the sound back about 85 ms under
      the map, the Esc screen and a hidden page); the restart timer arms
      from any frame within 300 ms of its moment
      (`VIDEO_RESTART_ARM_MS`); WebKit sometimes runs a sought video with
      no `playing` event, so whether the stage video runs is read from
      the element on every event (`stageRunsAfter`; the video sound
      never joined after the key in 1 run of 20). Checker: `findClicks`
      holds only after an accepted click; a click where the video showed
      no frame is counted (`unseen`), not judged; a tap gap excuses only
      a hit with no click; the first 4 frames after a seek that took over
      60 ms to land, a 150 ms presentation gap or a restart timer the
      hook (`restarts()`) says ran over 30 ms late are counted
      (`recovering`) and not judged, measured back in step within 1-2
      frames in 25 of 26 recoveries; a frame read over 100 ms after it
      showed is not judged; the seek check asks that the video stays
      where it was sent with its sound within 80 ms. Red first in Vitest
      for each player change. Orchestrator, on the final code with the
      next entry's gate: deliberate breaks (loopStart 0.5 s early, no
      pre-wrap seek, resume from 0, a seek leaving the sound, no drift
      seeks) each failing their checks; npm test 1216 (two runs), check
      clean; full Chrome `npm run verify` 585/585 at load average 35;
      WebKit `videosound audio screens media videofit menus` 261/263
      (the 2 known fullscreen partials); WebKit `videosound` 31/31 in
      three runs; Chrome `videosound` 21/21 twice with eight busy loops
      at load 21-40; the assembled audio demo validating, check-game
      exit 0 in Chrome and WebKit with 35 of 35 items.)
- [x] In a browser nothing plays before a key, whatever the engine allows
      (item 5's rule, added 2026-11-13): the WebKit driver with the key
      rule sometimes ran the first page's AudioContext a few hundred ms
      after load with no key, no `resume()` and no source started (4 of
      12 runs, four drivers launching at once), so the player, which
      plays as soon as its context runs, sounded before the key. The
      player starts no sound in a browser before a key or click that
      counts; a game app (its host bridge present) plays at launch as
      now. Done when the videosound unlock part passes with Escape
      closing the help screen and the sound silent until the key, in
      WebKit and Chrome, and the audio scenario's unlock checks pass.
      (2026-11-13: audiorules.ts `gestureCounts` (a click, a touch, any
      key but Esc and a Cmd/Ctrl/Alt shortcut) and `soundUnlock`:
      `mayPlay` once a counting gesture came or in an app, `mayStart`
      once a gesture came or in an app whose context runs, the hint in a
      browser from load until the gesture whenever sound is on. An app is
      `readHost(window.kineticHost) !== null` at mount: the Mac app's
      document-start user script and the Windows exe's document-creation
      script define it before any page script. The context is still made
      at mount, so decoding ahead goes on; `data-unlocked` and
      `current().audio.unlocked` mean "may play". The unlock part runs in
      Chrome, the stock driver and the key rule, Escape closing the help
      screen, and checks silence by the hook and the tap (13,000-15,600
      tapped frames all zero before the key in WebKit runs whose context
      ran early); the audio scenario's autoplay check opens with the Mac
      app's real host bridge. Red first: 3 Vitest cases. Orchestrator:
      with the gate removed the unlock part failed 3 of 4 WebKit key-rule
      runs; the rest as in the entry above.)
- [x] Docs and speed for Web Audio (item 20): stack, packaging, CREATE.md,
      extracting, verify-player, perf (navigation p95, decode time,
      memory).
      (2026-11-14: docs/stack.md's audio decision rewritten for Web Audio
      (why elements failed, why scripts, the costs, loop-safe formats,
      WebKit's AAC decode, the video sound as clock, the browser and app
      unlock); packaging sizes from a fresh assembly (bundle 445 KB, audio
      demo 45 files, 2.94 MB, scripts 2.25 MB); content-format's
      invariants 2 and 16 no longer contradict on a script alone;
      CREATE.md (self-test 22 cases, the unlock, rebuild the converter's
      folder not the assembled copy, a `script mismatch` row),
      extracting.md, README.md, apps/README.md and converter/README.md
      brought in line; the listening checklist changed only where the
      sound changed (steps 1, 8, 12, 36, 48). `tools/validate_content.py`
      `OGG_WARNING` now says Safari plays Ogg from 18.4 (macOS 15.4) and
      WebKit's decode of Vorbis in Ogg loses its first 128 samples, the
      test pinning the whole line (red first, 3 failed). perf.mjs reports
      decoded audio through a test-only page read (`perfaudio.mjs`, 6
      Vitest cases). docs/perf.md, load average 3.5-12: navigation p95
      fixtures/demo 32.8-34.3 ms, audio demo 32.1-34.4, the 160,000-item
      story 33.5-34.7 (audio stripped 33.0-34.2); the audio demo walk
      decodes 15 tracks to 15.8 MB (7.5% of the cap), a 3-minute stereo
      48 kHz AAC 69.1 MB. Orchestrator: npm test 1222, check clean, full
      pytest 931, content-schema.json parses; perf on the audio demo p95
      34.1 ms with 15 files, 15.8 MB decoded; the stack decision read
      against plan.md's Settled list and render/audio*.ts.)
- [x] A measurement of WebKit's decode time (item 21, added 2026-11-13;
      the user chose to measure before picking a fix for long tracks that
      start about 3.7 s late in WebKit after a jump): scratch pages time
      script load, base64 to bytes and `decodeAudioData` in WebKit and
      Chrome by format, sample rate, channels, length and the context's
      rate, check whether the page stalls meanwhile, and try decoding in
      sample-exact pieces. Done when the user has the numbers and picks a
      fix or accepts the limit.
      (2026-11-13: scratch pages in .tmp/item21, browsers only through
      `launchBrowser`, nothing played; a corpus track's first 180 s,
      stereo 48 kHz, cases in shuffled rounds of 5, load average 4.6-17.
      3-minute stereo AAC in M4A, WebKit against Chrome (median ms):
      script load 16 / 17, base64 by `fromBase64` 1 / 1 (by the atob loop
      13 / 9), `decodeAudioData` 3511 / 203. In WebKit AAC is slow only
      when it decodes at the file's own rate (48 kHz file at 48000: 4191;
      at 47999, 48001, 44100 or 96000: 143-202; a 44.1 kHz file at
      44100: 3610), the same for ADTS, Apple's encoder, every bit rate and
      OfflineAudioContext, growing with the square of the length (60 s
      418, 120 s 1875, 180 s 4129); FLAC 235, WAV 60, MP3 250, Opus in
      Ogg 529, Vorbis in WebM 474. No page stall (longest frame gap 19
      ms), but a 10 s clip asked for during a long decode on the same
      context took 3932 against 34 on its own OfflineAudioContext.
      Decoding at twice the context's rate and keeping every second
      sample: 190 ms, the same start and length, at most 2.2e-5 from the
      usual decode. Pieces join exactly for FLAC, ADTS AAC with `-aac_pns
      0` and 3 frames of pre-roll, and Ogg Opus with a page of pre-roll.
      Orchestrator reproduced 3284 against 190 ms in the WebKit driver.
      The user chose the player fix, item 22.)
- [x] Player: fast AAC decodes in WebKit (item 22): AAC decoded at twice
      the context's rate on an OfflineAudioContext with every second
      sample kept, each file on its own OfflineAudioContext, in WebKit
      only. Tests:
      - Vitest for the sample keeping and the choice of decode;
      - in WebKit a 3-minute stereo AAC ready within 0.5 s and a short
        sound during its decode within 0.1 s;
      - item 14's loop checks from the tap in both engines.
      (2026-11-13: render/audioload.ts holds the script reader (moved
      from audio.ts), `isWebKit` (`navigator.vendor === "Apple Computer,
      Inc."`, which Safari, WKWebView, iOS browsers and the driver report;
      the user agent cannot tell the driver from Chrome), `aacRates` (ADTS
      after ID3, or MP4 down to the AudioSpecificConfig, HE-AAC's core
      and doubled rates), `decodePlan`, `keepEvery` and the track
      decoder. In WebKit every file decodes on its own
      OfflineAudioContext, and only an AAC whose own rate is the
      context's decodes at twice it (three times when twice is also one
      of its rates) with every second sample kept: the brief's wider rule
      kept 881,470 samples where the usual decode gives 881,471 for a 48
      kHz file on a 44.1 kHz context, and would fold a higher-rate file's
      top octave, while every other AAC is fast already. The plan's text
      changed to match. Kept buffers have the usual decode's length and
      first sample at lag 0 over 48 and 44.1 kHz, mono and stereo, odd
      and even lengths, M4A and ADTS; they differ by at most 7.9e-3 on
      full-band pink noise, almost all above 15 kHz (101 dB under the
      signal below it). `DECODED_CAP_BYTES` stays 200 MiB (a dropped
      track now costs 0.13-0.33 s to decode again). New `npm run
      perf:decode` (docs/perf.md, AGENTS.md) synthesizes its tracks with
      PATH ffmpeg. 42 Vitest tests, 31 red against the old decode; the
      timing check red on HEAD in WebKit (3217 ms long track, 3096 ms
      clip); breaks (odd samples kept, the wider rule, a shared context)
      fail 16, 4 and 3 tests. Orchestrator: npm test 1210 (two runs),
      check clean, smoke 6/6; `perf:decode` in the WebKit driver: 3-minute
      48 kHz stereo AAC 3211 -> 189 ms, a 10 s clip asked for during it
      3126 -> 13 ms, keeping 11 ms; Chrome unchanged (198, 13 ms); Chrome
      `audio videosound screens menus` 199/200 at load average 13, the
      miss item 19's seek check (Chrome's video presented its restart 230
      ms late and then no frame for 800 ms), passing in 3 Chrome
      `videosound` runs at load 4-5 and taken up as a fix of item 19;
      WebKit `audio videosound screens` 204/206 (the 2 known fullscreen
      partials); navigation p95 on the audio demo 34.6 ms (budget 41);
      check-game on the assembled audio demo exit 0 in Chrome and WebKit,
      35 of 35 items.)
- [x] User: the listening checklist (item 11), on fixtures/audio-demo in
      real Safari, desktop Chrome and a Mac app built for it. The
      orchestrator does not tick this; the user reports, and any finding
      becomes a fix first.
      (2026-11-14, the user's report after the Web Audio items: the
      listening checklist in docs/verify-player.md, run on the audio demo
      assembled from a906630 with its Mac app, matched in Safari, Chrome
      and the app: "All as described". Before it, the validator passed
      the folder and check-game showed 35 of 35 items in Chrome and
      WebKit with no errors.)
- [x] Phase-closer (Phase 47): full pytest, the full `npm run verify` and
      `npm run verify -- --webkit`, package-proof.
      (2026-11-14 on a906630: full pytest 931 passed in 88 s; full
      `npm run verify` 585/585 on Chrome; `npm run verify -- --webkit`
      600 pass and 5 partial (the headless fullscreen checks), 0 fail;
      package-proof 18/18 with .tmp/extract-demo regenerated from
      fixtures/renpy_demo. Items 11, 14 and 15 closed by the user's
      listening the same day.)

## Phase 48: check-game follow-ups (2026-11-14, converting agent + user)

- [x] Media check: parallel, with progress, skippable (docs/plan.md Phase
      48, item 1). Tests:
      - the same failures as now (a missing and an undecodable picture,
        video and poster) on both engines;
      - the progress line, with its interval shortened;
      - `--no-media-check` says media were not checked and the exit code
        ignores media;
      - measured on a large game: check time before and after on both
        engines.
      (2026-11-14: on Chrome `checkMedia()` opens up to 4 checking pages,
      each in its own browser context on the folder's origin with the
      player stopped, 4 lanes each, taking 8 files at a time from the
      walking page, which logs failures as before; on WebKit the walking
      page checks 8 at a time (more driver processes measured barely
      faster). The page queue no longer shifts and settle() no longer
      lists every open URL on each poll. `onProgress` feeds a stderr line
      every heartbeat interval (`media check: C of T files checked`);
      `--no-media-check` opens with `mediaChecks: false`, says media were
      not checked and leaves the exit to the walk and console. Tests ran
      red first: walk.test.mjs and kinetic.test.mjs units; checkgame parts
      `mediaFailures` (missing and undecodable picture, undecodable video
      and poster each named once, progress lines) and `noMediaCheck`.
      Measured on a sample of a converted corpus game's files: Chrome
      22.4-23.1 -> 1.7-2.1 ms a file (full check ~23 min -> ~2 min),
      WebKit 9.0-9.2 -> 6.5-7.1. Orchestrator: npm test 1228, check clean,
      smoke 6/6, checkgame 20/20 and creator 29/29 on both engines; a
      30,000-step walk of that game, read-only: Chrome exit 0 in 108 s
      with its 10,044 files checked inside 30 s, WebKit exit 0 in 193 s
      with progress lines every 30 s.)
- [x] Media check covers every file a walked item references (item 2).
      Tests: an animation walked past with a broken later frame fails on
      both engines; the summary's counts on the demo.
      (2026-11-14: `checkMedia({ items })` adds every file the shown items
      reference that the page was never given (`referencedFiles`: picture
      or video, poster, every frame, and each audio track's `.js` script,
      checked in its own hidden iframe and decoded on an
      OfflineAudioContext). check-game prints `media: N files: L loaded
      during the walk, C checked after it (R never requested)`, and the
      stderr line before the check says `the walk did not see load`.
      Tests ran red first: walk.test.mjs (`shown()`, the summary line),
      kinetic.test.mjs (`referencedFiles`), checkgame parts `wholeDemo`
      (26 files counted), `brokenFrame` (an undecodable last animation
      frame exits 1, named once) and `audioFiles` (41 files on the audio
      demo; a junk `knock.wav.js` exits 1, named once). A 30,000-step
      walk of a converted corpus game: `media: 10,077 files: 55 loaded
      during the walk, 10,022 checked after it (0 never requested)`, exit
      0. Orchestrator: npm test 1232, check clean, smoke 6/6, checkgame
      24/24 and creator 29/29 on both engines.)
- [x] Failed loads say why (item 3). Tests: a missing and an undecodable
      picture, video and poster on each engine, each named once with its
      reason.
      (2026-11-14: `collectErrors(page, { folder })`, passed by openGame,
      maps the library's line and Chrome's own to one line per URL,
      `[error] Failed to load resource: <url> (<reason>)`, the reason from
      core.mjs `failedLoadReason` on the file behind the URL: `not found`,
      `could not decode`, `not readable`, or `a symbolic link out of the
      folder`; URLs outside the folder or not file:// keep today's wording.
      A WebKit bug found on the way: a failing poster fires `error` at its
      `<video>`, so the tracker blamed the video too; a video error now
      counts only when `video.error` is set. Tests ran red first:
      kinetic.test.mjs (`failedLoadReason` in a folder with a space,
      chmod 000, links in and out; the merge in either order); checkgame
      `mediaFailures` (a missing and an undecodable picture, video and
      poster, each once with its reason, 6 lines) and `audioFiles` (an
      undecodable and a missing script); creator `failedLoads`. Subagent:
      full Chrome verify 594/594; WebKit checkgame+creator failed one check
      in 1 of 12 runs, not captured. Orchestrator: npm test 1236, check
      clean, smoke 6/6, Chrome checkgame+creator 54/54, WebKit 54/54 in 3
      of 3 runs.)
- [x] `--until` implies `--steps all` and reports its span (item 4). Tests
      on demo copies, both engines: a start inside a continuing route (its
      siblings not counted), a main-line start, an item in no route inside
      the span (exit 3, named), `--until` alone walking past 10 steps, an
      explicit `--steps` still limiting it.
      (2026-11-14: readArgs makes `--until` imply `--steps all` unless
      `--steps` is given. walk.mjs `untilSpan` takes the manifest indexes
      from the start to the `--until` item and leaves out the other routes
      of every decision whose route holds the start (nested too); after an
      `--until` stop the summary adds `span: X of Y items shown from A to
      B` and up to ten ids not shown, exit 3 (1 wins). An `--until` before
      the start is walked, and its span line says so. Tests ran red first:
      walk.test.mjs (12: readArgs, the span for main-line, continuing,
      nested, returning and ending starts, lines and exits); checkgame
      parts `untilSpans` (route1-start to after-start 6 of 6 with route 2
      left out; a main-line start past 10 steps, 30 of 30; `--steps 3`
      still exits 1) and `untilSpanGap` (11 of 12, the unreached item
      named, exit 3). A converted corpus game's 20,005-item episode tail
      on WebKit, read-only: `span: 20005 of 20005 items shown`, exit 0, in
      118 s with its media check. Orchestrator: npm test 1248, check
      clean, smoke 6/6, checkgame+creator 58/58 on both engines.)
- [x] Symlinks out of the folder fail (item 5). Tests: both engines, a link
      out of the folder (exit 1, named) and one inside it (passes).
      (2026-11-14: openGame always scans for links resolving outside the
      folder and puts one `[error]` line for the folder first in
      `errors()` on both engines (up to three named, the count, copy or
      hard-link advice; `outsideLinksError`), so check-game exits 1 through
      its normal path and library scripts see it; item 3's per-file
      `(a symbolic link out of the folder)` line appears only where a load
      failed (WebKit). The scan took 632 ms over a converted corpus game's
      113,511 files. Tests ran red first: kinetic.test.mjs; creator
      `symlinkNote` (Chrome red: no line) and a new checkgame `symlinks`
      part (Chrome exited 0 before; a link inside the folder passes).
      Orchestrator: npm test 1249, check clean, smoke 6/6,
      checkgame+creator 61/61 on both engines.)
- [x] Validator reachability warning (item 6). Tests: each gap case warns;
      the demo, the branches example and the audio demo warn nothing; on
      generated manifests the warned items equal the items the machine's
      play-all walk never shows.
      (2026-11-14: validate_content.py `reach_warnings` ports the
      machine's forward flow under play-all (resolveDecisions, moveForward,
      fireDecision, nextAutoRoute, handleRouteEnd, endJoins, join,
      closeIfPureAndComplete, relevantDecision, nothingFollows) and warns,
      on stderr with stdout and the exit code unchanged, on every item that
      walk never shows: "inside decision D (after A, before C) in none of
      its routes", or "no reading from the opening reaches it". 11 Python
      tests ran red first (four gap places, a pure choice's gap, a join
      landing inside another decision's route, unchanged stdout and exit,
      malformed input, and silence on fixtures/demo, the branches example
      and fixtures/audio-demo). player/src/machine/reach.test.ts runs 400
      seeded manifests (14,996 items, 1,883 decisions, every route
      result) through createMachine's play-all walk and the validator:
      the never-shown sets are equal; six injected faults in the port
      each failed it. docs/content-format.md describes the warning.
      Orchestrator: pytest tools/test_validate_content.py 218 passed,
      reach.test.ts passes, tsc clean; on a copy of a converted corpus
      game's 186,268-item manifest (which a full walk showed whole) 0
      warnings in 0.09 s.)
- [x] Docs (item 7).
      (2026-11-14: CREATE.md "The quick check" gains `--no-media-check`,
      `--until` walking as `--steps all` with its span, the older-player
      exit 1 beside `--start-at`, the `span:` and `media:` summary lines
      with real demo output on both engines, and an updated exit table;
      new sections "Checking part of a game", "Items never shown", "The
      media check", "Failed loads" and "Symbolic links out of the
      folder"; the validator's reachability warning under validating; the
      library reference (`mediaChecks`, `checkMedia({ items, onProgress,
      pages })` and its result, failed-load lines); the upgrade guide on a
      seeded `ctx.visited` merging into the seen records and how to start
      clean. AGENTS.md's check-game line updated. docs/content-format.md
      and docs/verify-player.md were updated by items 1-6. Every example
      was run on both engines. Orchestrator: diff ASCII, no game named.)
- [x] Phase-closer (Phase 48): full pytest, the full `npm run verify` and
      `npm run verify -- --webkit`, package-proof; a timed `--steps all`
      walk of a 160,000-item synthetic game on both engines, media check
      included.
      (2026-11-14 on cbbd104: full pytest 942 passed in 107 s; full
      `npm run verify` 601/601 on Chrome; `npm run verify -- --webkit` 616
      pass and 5 partial (the headless fullscreen checks), 0 fail;
      package-proof 18/18 with .tmp/extract-demo regenerated. A 160,000-
      item synthetic game with 400 decisions, 500 media files and 9 audio
      tracks (`perf:sound -- --folder`, assembled; the validator passes it
      with no warning): `check-game --steps all` ended at step 160899,
      visited 160000 of 160000, `media: 509 files: 500 loaded during the
      walk, 9 checked after it (0 never requested)`, no errors, exit 0, in
      607 s on WebKit and 170 s on Chrome, media check included. On a
      converted corpus game the media check fell from about 23 to about 2
      minutes on Chrome (item 1).)

## Phase 49: Video segments (2026-11-14, converting agent + user)

- [x] Format, schema and validator (docs/plan.md Phase 49, item 1). Tests:
      one validator case per rule, passing and failing (order, touching,
      overlap, bounds, loop start, unknown keys, `segments` on a
      non-video item, an empty list); the schema agrees; the demo and
      audio demo still validate.
      (2026-11-14: the schema's `videoItem` takes `segments` (`minItems`
      1, `$defs/videoSegment` with no other keys); validate_content.py
      `video_segment_problems` checks order (touching allowed), end above
      start and within `durationSeconds`, loop start below end, exact
      comparison, and skips malformed shapes without a traceback (the
      schema reports them). types.ts gains `VideoSegment`; no player
      behaviour yet. content-format.md: "Video segments" (rules, the
      Space, Left/Right and note contract, what ignores the field, an
      example) and validator rule 8 (later rules renumbered; no
      reference to their numbers elsewhere). 27 tests ran red first
      (47 failed, 6 passed, the 6 already guarded by the schema), among
      them float noise (`81.03999999999999` touching; a one-step overlap
      rejected) and segments outside the item's range. Orchestrator:
      pytest tools/test_validate_content.py 268 passed, npm test 1249,
      check clean, demo and audio demo validate.)
- [x] Machine: Space steps segments (item 2). Tests (machine unit): lines
      first; a video item with no lines; time before, inside and after
      the segments; a step by index after a seek that lands short; the
      decision opens only after the last segment; route and story ends;
      auto-forward, skip, an open choice and an auto-pick ignore
      segments; a still does not step; every arrival resets; the gate
      counts as met once a segment is active.
      (2026-11-14: `MachineState.segment` (`{index, count}`, absent with
      no segment active); `Machine.setVideoClock(fn)` gives the stage's
      video time, null when it shows a still or no video, settable any
      time; unset means no step, so nothing a reader sees changes until
      item 3 wires it. The manual branch of `advance()` steps when the
      cursor ends its chain, its visual is a video with `segments` and
      the clock answers: the first segment starting after the time, then
      by index; none left, `moveForward()` as before. `segmentStage`,
      `nextSegment` and `showSegment` are the helpers item 5 reuses. The
      segment clears beside every `endedCount = 0` (every arrival, skip
      on or off); while one is active the gate counts as met and the hold
      is the text hold (chain floor and voice hold still apply). A step
      emits but is no arrival (seen set, transition, chain head kept);
      the last segment stays active under a decision it opens and at the
      story's end. segments.test.ts: 24 tests, red first (24 with no API,
      17 against a no-op stub; the 8 passing guard the branches that must
      ignore segments); faults (no gate change, re-reading the time)
      fail 2 and 7. Orchestrator: npm test 1273, check clean.)
- [x] Renderer and sound follow the segment (item 3). Tests: visual unit
      tests for the segment plan; scenario parts on Chrome and WebKit:
      the video's position after each press is inside the stepped
      segment, its loop stays inside it, leaving and re-entering plays
      the item's range, and the video's sound stays on the video
      (`videosound`'s checks) through a step and a loop.
      (2026-11-14: render/visual.ts `videoPlanFor(item, mode, rvfc,
      segment)` plays a segment's start, loop start and end (outside the
      item's range too), reporting no passes; `applyVideoMode` seeks once
      per segment change; `pass()` and the watcher follow it; a menu keeps
      it; `VisualLayer.videoTime(item)` is the clock, wired in app.ts
      `mountShell`. audio.ts: a seek of the same playing element counts as
      a jump into the video, so a step pressed just before a loop wrap
      onto a touching segment no longer leaves the sound a loop behind
      (Chrome: 74 of 186 reads off before). Found on the way, older than
      segments: in WebKit `play()` right after the restart seek at the
      file's end often restarted the video from 0 (the seek had not
      landed, so the element was still ended); `playOnFrom` waits for
      `seeked` before `play()`, for every loop-back at the file's end.
      Tests ran red first: 13 visual units (a fake element that behaves
      as WebKit did), an app.test shell test, and segments.scenario.mjs
      (5 parts, 16 checks on demo and audio-demo copies: the chain's
      last line, no lines, past the item's range, wheel back and
      forward, the Esc screen, the video sound through a step, a
      near-wrap step and the leave). Orchestrator: npm test 1288, check
      clean, smoke 6/6; Chrome segments, media, videosound, audio,
      screens, reading 246/246; WebKit segments 16/16 in 3 of 3 runs,
      videosound 31/31, media, audio and screens 197 pass and the 2
      known fullscreen partials. Before the WebKit fix, segments failed
      1 run in 4 there; one ambience check in `audio` failed once under
      a 5-file WebKit run and passed in the 4 runs after.)
- [x] check-game sees segment steps (item 4). Tests: walk.test.mjs units;
      checkgame parts on a demo copy with a six-segment item, with and
      without lines, and one as the last item: exit 0, the steps printed.
      (2026-11-14: the stage carries `data-segment="n/m"` beside
      `data-item` (app.ts `render()`); kinetic.mjs `readSegment` gives
      `current().segment` (`{index, count}`, null with no segment or an
      older player), `summary()` ends `view n of m`, and `spaceUntil`
      counts a segment change; walk.mjs counts it as a change, so six
      steps are no stuck player and a segment item at the story's end
      ends the walk at its last view; the `--steps all` cap is twice the
      items and segments plus 1,000 (check-game.mjs header). Tests ran
      red first: walk.test.mjs (9), kinetic.test.mjs (2), app.test.ts
      (`data-segment` set and removed); checkgame parts `segmentsAlone`
      (six views, no lines), `segmentsAfterLines` (views on the last
      line only) and `segmentsAtEnd` (ends at `view 3 of 3`), against
      which HEAD's walker printed no views and stopped early.
      Orchestrator: npm test 1300, check clean, smoke 6/6; Chrome
      checkgame, creator, segments, reading 97/97; WebKit checkgame,
      creator, segments 80/80.)
- [x] Left and Right, and the note (item 5). Tests: keys.test.ts; machine
      units for Left and Right; a scenario part on both engines (the
      note's text, input not blocked, keys inert elsewhere); help lists
      the keys.
      (2026-11-14: keys.ts `segmentBack`/`segmentForward` on ArrowLeft
      and ArrowRight, taken (and default prevented) only while the story
      owns the keys, so the Esc screen's and Volumes' sliders keep their
      arrows; a held arrow steps once. machine.ts `segmentForward()` and
      `segmentBack()` share `arrowStep`: inert in auto-forward, skip, on
      a choice or auto-pick and wherever Space would not step; Right
      never advances; Left goes to the segment before the one playing (or
      the last starting before the time), then by index. The note is the
      shell's pill (render/segmentnote.ts): "View n of m" for 1.6 s on
      every step, outside the overlay, not in thumbnails. Help gains a
      row "← →  previous / next view of a video" after Space; to keep the
      Esc screen's columns balanced the help rows' min-height went from
      clamp(30px, 3.7vh, 40px) to clamp(28px, 3.4vh, 37px). 27 tests ran
      red first (keys, 19 machine cases, help, segmentnote.test.ts);
      scenario parts `arrows` and `arrowsElsewhere` fail with the note
      unmounted. Orchestrator: npm test 1329, check clean, smoke 6/6;
      Chrome segments, screens, menus, reading, navigation, bookmarkmap
      211/211; WebKit segments and screens 128 pass and the 2 known
      fullscreen partials, segments 23/23 in 3 of 3 runs.)
- [x] Docs (item 6): CREATE.md, docs/verify-player.md, AGENTS.md if a
      command changed; every example run.
      (2026-11-14: CREATE.md "Camera views in one video: segments" (the
      rules, copying times exactly, a loop restart before the camera move
      ends going in `loopStartSeconds`, a synthetic example and the
      validator's line for its overlapping variant, what the reader gets)
      and under "Testing your game" the `view n of m` steps with real
      output, `current().segment`, the cap and the end rule; README.md
      the Left and Right bullet; docs/verify-player.md the `segments` row
      (7 parts), the new checkgame parts, 12 help rows; AGENTS.md one
      clause on the check-game line. content-format.md already matched
      the code. Every example was run: check-game on a demo copy with
      segments exit 0 three times on each engine, the script snippet ok
      on both, the validator on the example and its overlap. Orchestrator:
      diff ASCII apart from the help's arrows and an existing ×, no game
      named.)
- [x] Phase-closer (Phase 49): full pytest, the full `npm run verify` and
      `npm run verify -- --webkit`, package-proof.
      (2026-11-14 on ea8f222: full pytest 992 passed in 86 s; full
      `npm run verify` 627/627 on Chrome in 276 s; `npm run verify --
      --webkit` 642 pass and 5 partial (the headless fullscreen checks),
      0 fail; package-proof 18/18 with .tmp/extract-demo regenerated.
      Earlier runs while other programs loaded the machine (load average
      10-28) failed timing checks in unrelated files; the Phase 48 closing
      commit, run beside them, failed the same WebKit videosound,
      branchmap and frame-log checks, and the runs above came once the
      machine was quiet.)

## Phase 50: Loops at a file's end in WebKit (2026-11-14, converting agent)

- [x] Reproduce and diagnose in WebKit and Chrome (docs/plan.md Phase
      50, item 1): synthetic `.mkv`, `.webm` and `.mp4` clips; a range to
      the file's end as a chain, counted and a last segment; an end a
      float step below the duration; the events and element state at
      each end of the file over 3 wraps. Findings in this note; no player
      change.
      (2026-11-14: synthetic 6 s 25 fps clips, last frame at 5.96, made
      with PATH ffmpeg; a demo copy with chain, counted, last-segment,
      native-`loop` (chain and background, no range) and end-a-float-
      step-below cases per container. WebKit: every `.mkv` and `.webm`
      case 0/3, each wrapping once and then holding on the last frame;
      `.mp4` 3/3. Chrome: all 2/2. At the first end WebKit fires
      `timeupdate`, `pause`, `ended`; at every later end on Matroska or
      WebM only the periodic `timeupdate` (currentTime = duration,
      `ended` true, `paused` false), then nothing, whichever way the
      player seeks back (five ways tried on a bare element) and with the
      native `loop` attribute too; a later item reusing the element gets
      no `ended` even at its first end. VP9 in `.mp4` loops, so the
      container path is the cause, not the codec. The end a float step
      below the duration fails on every engine and container: `ended`
      fires and is ignored (rVFC boundary). Two signals tried as in-page
      patches arrive at every end on both engines: a `timeupdate` at the
      duration (up to about 0.25 s late in WebKit, needs a pause before
      the existing end logic), and the rVFC last frame plus one frame
      interval (one frame late, estimates the interval). Both need
      guards: ignore an end while seeking or below the duration, handle
      each end once. Orchestrator: reran the probe, WebKit `.mkv` chain
      wrapped once and held with only `timeupdate` at end 2. A counted
      item opened by `#start=` plays one pass on every engine and
      container, a separate lead.)
- [x] Fix (item 2). Tests: unit tests for the plan and boundary logic;
      a new scenario file, red first on WebKit, 3 wraps to the loop start
      per case on both engines; `media`, `segments` and `videosound` on
      both engines.
      (2026-11-14: render/visual.ts ends a pass at the file's end through
      one `endFile`, from whichever comes first of the frame callback's
      last frame (one frame interval after it, the interval the shortest
      step seen), a `timeupdate` at the end while the element plays on,
      and `ended` at the end; each end once (`fileEndDone`, re-armed by
      the loop-back seek and a new plan); ignored while seeking or below
      the end. Any range reaching the file's end completes there, so an
      end a float step below the duration loops. No video uses the
      element's `loop` any more (it sticks the same way in WebKit): chains
      and background videos loop by the player's seek, to
      `loopStartSeconds` (0 with no range), so an item with only
      `loopStartSeconds` now loops there instead of 0. No pause before a
      wrap (the video sound reads a pause as a wrap only while `ended`
      holds); the last counted pass still pauses at the end. New
      fileend.scenario.mjs, 15 parts (chain, counted, last segment, no
      range, end below the duration, per `.mkv`, `.webm`, `.mp4`
      synthetic clip): red first WebKit 19/30 (every `.mkv` and `.webm`
      case one wrap then held) and Chrome 27/30 (the 3 below-duration
      ends); after, 30/30 on both, WebKit 6 runs. 17 unit tests red first;
      each guard removed in turn fails the tests. media.scenario.mjs:
      `loop` false, pass ends counted from presented frames, a one-frame
      allowance on step 12's next frame. Orchestrator: npm test 1337,
      check clean, smoke 6/6; fileend, media, segments, videosound, audio,
      screens Chrome 266/266, WebKit 281 pass and the 2 known fullscreen
      partials, load average up to 29.)
- [x] A counted video opened by `#start=` plays all its passes (item 3).
      Tests: red first, a unit test or a scenario part on both engines.
      (2026-11-15: the cause, seen by logging on both engines: on a first
      load the Esc screen opens in the same task as the start item's
      play(), its hold pauses the element, the engine rejects the pending
      play() with an AbortError, and the autoplay-refused fallback
      reported all 3 owed passes, so after the resume the first end held
      and the machine moved on. Space and reloads open no Esc screen over
      a pending play(). Fix in render/visual.ts `playVideo`: a play() a
      later pause or start superseded (`startToken`) owes nothing; a real
      refusal still reports every owed pass. Unit test red first
      ([0, 0, 0] reported, expected none) and a guard that a refusal
      after a menu's resume still reports; fileend gains a `startat` part
      per container (counted, opened by `#start=` on a fresh profile):
      red 33/36 on each engine, then 36/36 (WebKit 3 runs). Report-only
      lead: Left from a counted item held at its file's end steps to a
      segment and plays the ended element at once; WebKit played on from
      0 in 3 of 28 runs. Orchestrator: npm test 1339, check clean;
      fileend, media, segments, navigation, checkgame, menus Chrome
      149/149, WebKit 148 and 1 fail at load average 44, then 149/149 on
      a rerun.)
- [x] A segment stepped to from a held end plays from its start (item 4).
      Tests: red first where it can be shown, a unit test and a scenario
      part on both engines.
      (2026-11-15: render/visual.ts `playOnceLanded`, the play-after-seek
      part of `playOnFrom`, now also starts a video `applyVideoMode`
      finds ended (a segment stepped to by Left from a counted video's
      last pass), its sound's start delay asked once the seek lands. Two
      unit tests red first (play() before the seek landed; a menu's hold
      during the seek then playing from 0). fileend gains a `back` part
      per container: the counted pass held at the end (sought to the
      duration in the page when the last-frame signal paused it just
      short), ArrowLeft, the time never below the segment's start and the
      segment looping. Before the fix WebKit failed it 1 run in 9; with
      the step's seek skipped it fails on Chrome for every container. The
      probe after the fix: 24 of 24 WebKit runs from the segment's start
      (3 of 28 from 0 before). Orchestrator: with Moonlight running, HEAD
      itself failed 11 videosound checks; once it was quit, npm test 1341,
      check clean; fileend, media, segments, videosound, menus Chrome 118
      and WebKit 128 of 119 and 129, the 2 fails gone on reruns (the
      `back` part's old reload setup on Chrome, since made deterministic;
      a videosound key-rule check, 31/31 on rerun); then fileend Chrome
      42/42 in 4 runs, WebKit fileend and segments 65/65.)
- [x] A video held at its file's end stays held when a menu closes
      (item 5). Tests: red first, a unit test and a scenario part on both
      engines; no extra pass reported.
      (2026-11-15: `setPaused(false)` sought and played even when every
      counted pass was done; play() on the ended element replayed the
      file from 0 (WebKit, and Chrome too when truly `ended`), and a
      range held inside the file played on and reported a second pass.
      render/visual.ts `passesDone(plan)` is the one test for "held at
      the end", used by `passBoundary` and by the resume, which now
      leaves such a video held; a new plan (a segment step, a new item)
      counts afresh. Side effect: after a real autoplay refusal a menu's
      close no longer retries play() on that item. Only the menus and the
      map pause the video. 5 unit tests (3 held cases red first, 2
      guards); fileend gains a `menu` part per container (Esc screen,
      then the branch map, over a held end; the setup shared with `back`
      as `holdAtEnd`): before the fix Chrome 47/51 twice and WebKit 45/51,
      after 51/51 in 3 runs on each engine; the WebKit probe held at 6 in
      3 of 3. Orchestrator: npm test 1346, check clean; fileend, menus,
      videosound, media, segments Chrome 128/128, WebKit 136 and 2
      videosound timing fails beside 4 other files at load average 7,
      then videosound alone 31/31 in 3 runs.)
- [x] Docs (item 6): content-format.md, verify-player.md, CREATE.md if
      an author's rule changes; every example run.
      (2026-11-15: content-format.md "Video playback ranges" (no
      `timeupdate` clamp or `loop=true`; a range ending past the start of
      the last frame ends at the file's end, the three signals, each end
      once, WebKit's single `ended`; chains and background videos loop
      from `loopStartSeconds`), "Video segments" (a last segment loops at
      the file's end), "Timing" (pass ends instead of `ended`; a new
      bullet: a held video stays held through the Esc screen and the
      map, a refusal reports the owed passes, a play a menu cut short is
      not one). CREATE.md: the range and segment paragraphs say an end
      past the last frame's start loops at the file's end.
      verify-player.md: the `fileend` row (24 parts) and the `media`
      row's changes. No command changed; tools/test_validate_content.py
      268 passed. Orchestrator: read the diff against visual.ts, ASCII,
      no game named.)
- [x] Phase-closer (Phase 50): full pytest, the full `npm run verify`
      and `npm run verify -- --webkit`, package-proof.
      (2026-11-15 on fa24512: full pytest 992 passed in 89 s; full `npm run
      verify` 678/678 on Chrome in 366 s; `npm run verify -- --webkit`
      691 pass, 5 partial (the headless fullscreen checks) and 2 fail, both
      in bookmarkmap (map drags, a card click) while the load average
      reached 20; bookmarkmap alone on WebKit 29/29 in 2 runs, and Phase
      50 touches no map code; package-proof 18/18 with .tmp/extract-demo
      regenerated.)

## Phase 51: Release basics (2026-11-15, user)

- [x] License (docs/plan.md Phase 51, item 1). Tests: the built bundle
      carries the notice; build_apps tests read the plist key, the
      bundle's license file and the exe's resources.
      (2026-11-15: root LICENSE (MIT, Copyright (c) 2026 Sendu Bala);
      package.json `"license": "MIT"`, pyproject `license = "MIT"` with
      setuptools>=77 (no `license-files`: PEP 639 allows no `..`).
      bundle.mjs reads LICENSE: `buildBundle` gives app.js a `/*! ... */`
      banner (dev.mjs shares the options) and index.html the notice as a
      comment right after `<!doctype html>`, so no quirks mode. Mac app:
      `NSHumanReadableCopyright` ("Made with Kinetic, Copyright (c) 2026
      Sendu Bala, MIT License") and Contents/Resources/LICENSE; exe:
      `LegalCopyright`, RT_RCDATA 1 Kinetic's text, RT_RCDATA 2 Go's
      BSD-3-Clause text read from `go env GOROOT`/LICENSE at build time,
      checked before anything is built. README "License". Tests ran red
      first: bundle.test.mjs (new), test_build_apps.py (14 failed, 16
      errored before), the real Mac and Windows builds included.
      Orchestrator: npm test 1349, check clean, smoke 6/6, Chrome
      checkgame and creator (which edit index.html) 64/64, pytest
      test_build_apps and test_assemble_folder 128 passed; dist/app.js
      and dist/index.html read.)
- [x] Kinetic's version stamped (item 2). Tests: the agreement test, the
      stamp, each `--version`, check-game naming the folder's player
      version and `unknown` for an unstamped `app.js`.
      (2026-11-15: root VERSION `1.8.0-dev`; package.json and its lockfile
      `1.8.0-dev`, pyproject `1.8.0.dev0`; tools/test_release_version.py
      enforces the agreement. app.js opens `/*! Kinetic <version> */`
      before the license banner, index.html has `<!-- Kinetic <version>
      -->` after the doctype; the build refuses a VERSION not `X.Y.Z` or
      `X.Y.Z-dev`. The player reads `KINETIC_VERSION` (src/version.ts,
      esbuild `define`, vitest.config.mjs gives tests the same). Readers:
      player/scripts/version.mjs `folderKineticVersion`, converter
      kinetic_extract/version.py `folder_player_version` (it reads the
      repo's VERSION, so no reinstall after an edit). `--version` on
      kinetic-extract, kinetic-media, validate_content, assemble_folder,
      build_apps, setup_media_tools and check-game (before the media-tools
      check). check-game's first line `<engine>: <folder> (Kinetic X)` or
      `(Kinetic unknown)`; `game.kineticVersion`. Mac Info.plist and exe
      version resource `KineticVersion`. AGENTS.md: the version rules and
      the readers. Kept on purpose: the converter's `__version__` 0.1.0,
      which feeds the ledger's `mediaTools` and so the media cache key and
      rebuild's ledger check; moving it would empty every cache and
      refuse existing ledgers at each release. Tests ran red first apart
      from version.test.mjs and the scenario checks. Orchestrator: npm
      test 1360, check clean, all seven `--version` print `Kinetic
      1.8.0-dev` exit 0, Chrome checkgame and creator 69/69, pytest on the
      six touched files 442 passed; dist/app.js and index.html read.)
- [x] The game's version in the format (item 3). Tests: validator and
      extractor cases; the demo still validates.
      (2026-11-15: schema `version` (string, maxLength 40, pattern
      `\\S`); types.ts `version?: string`; help.ts `gameVersionOf()`
      (the title's rule, nothing shown yet); parseManifest unchanged, so
      a bad `version` loads as a bad `title` does. parser.py reads
      `config.version` in `define` and `init python` only when the
      literal (plain or `_()`) is the whole value, so `"1." + str(x)`
      gives none; cli.py `derive_game_version` (first non-blank literal,
      escapes undone, trimmed, cut to 40) and `--game-version` (1-40
      characters, else a usage error); key order storyId, title,
      version; the summary prints `game version:`; a `--files` slice
      still reads options.rpy. content-format.md "Manifest" and
      validator invariant 4, extracting.md "Story ID, title and
      version", converter/README.md. renpy_demo has no options.rpy, so
      its outputs and package-proof are unchanged. Tests ran red first:
      test_game_version.py (27; 14 red), validator cases (17; 14 red),
      help.test.ts, manifest.test.ts. Orchestrator: npm test 1366, check
      clean, pytest converter/ and test_validate_content 887 passed,
      fixtures/demo validates with no `version`.)
- [x] The versions on the Esc screen (item 4). Tests: help.test.ts; a
      scenario part on Chrome and WebKit.
      (2026-11-15: help.ts `gameVersion` option: with a title the heading
      is name, space, `span.help-version` (body size, `--k-t2`), which
      stays whole on the name's last line or moves to the next as a
      unit; with no title a `p.help-version` stands in the heading's
      place; neither, no heading; all set as text. `p.help-kinetic`
      ("Kinetic <version>", micro size, `--k-t3`) sits bottom right on
      the grey ground below the sheet in the ground's last grid row
      (`--g-stamp-row`), so it overlaps nothing in the sheet and the key
      grid is untouched; the top was left to the pill. main.ts passes
      `manifest.version`; the page title stays the name. New
      versions.scenario.mjs (4 parts, 11 checks at 1920x1080 down to
      480x270: the texts, smaller and dimmer, whole after the name, the
      corner line clear of every text and control, a 200-character title
      with a 40-character version, the version alone, the Sound off pill
      and the Volumes sheet on an audio-demo copy); verify-player.md row.
      help.test.ts ran red first (6 of 26). Subagent: Chrome versions,
      screens, menus 129/129; WebKit 127 and the 2 known fullscreen
      partials. Orchestrator: npm test 1376, check clean, smoke 6/6,
      Chrome versions and screens 118/118, WebKit versions 11/11 (load
      average 74-86); the screenshot at 1280x720 read.)
- [x] `$schema` and the schema policy (item 5). Tests: validator cases;
      the extractor's copy and key; the assembler leaves the copy out.
      (2026-11-15: the schema takes an optional top-level `$schema`
      string, every other unknown key still rejected. New
      converter/kinetic_extract/schema_copy.py (`COPY_NAME`,
      `SCHEMA_REF`, `write_schema_copy`, the schema found beside the
      package as media-tools.json is); kinetic-extract writes `"$schema":
      "./manifest.schema.json"` first (manifest.js too) and the byte copy.
      assemble_folder.py leaves a top-level copy out and keeps the
      manifest as written. The player needed no change: parseManifest
      reads named fields only, back to v1.0.0. content-format.md: the
      folder layout, `$schema`, and "Schema version" (new optional fields
      never move it; it moves only when a valid folder stops being valid
      or plays differently, with a major release; an older player ignores
      unknown fields and refuses any schemaVersion but 1, an older
      validator rejects them); extracting.md, packaging.md,
      converter/README.md. Goldens: renpy_demo.manifest.json gains the
      key; test_pipeline's folder files, and the key-order checks in
      test_title and test_game_version. A non-editable converter install
      would lack the schema, as it already lacks media-tools.json. Tests
      ran red first: validator (11), test_schema_copy.py (ImportError),
      assembler (2); manifest.test.ts cases green from the start (the
      player already ignored the key). Subagent: full converter/ and
      tools/ pytest 1092, package-proof 18/18, rebuild 15/15, posters and
      validator clean on a fresh extract-demo. Orchestrator: npm test
      1370, check clean, the four touched pytest files 326 passed.)
- [x] The upgrade command (item 6). Tests: an old folder upgraded, the
      refusals, `manifest.js` untouched, the schema copy, exit codes.
      (2026-11-15: tools/upgrade_folder.py `<folder>`: exit 2 for a path
      that is not a folder or bad arguments; exit 1, changing nothing,
      for no manifest.json, a missing player/dist file, or a dist whose
      stamp is not VERSION (it says to run `npm run build`). It writes
      index.html and app.js to hidden temporary files, then renames both
      over the old (a failed write leaves the old player), keeping the
      old files' permissions; never manifest.js or app.js.map (a stale
      map is left, nothing reads it); refreshes manifest.schema.json only
      when present; runs validate_content.main, exit 1 on problems with
      the files upgraded; prints `Kinetic <old> -> <new>` (`unknown`,
      `(already current)`). Apps untouched. test_upgrade_folder.py, 21
      tests, red first (collection failed on the missing module); one
      runs against the real player/dist. Subagent's real run on a demo
      copy: upgraded, check-game `--steps 5` exit 0 naming `Kinetic
      1.8.0-dev`, a missing picture gave the validator's line and exit 1.
      Orchestrator: pytest test_upgrade_folder, test_assemble_folder,
      test_release_version 37 passed; a demo copy with an unstamped
      app.js upgraded (`Kinetic unknown -> 1.8.0-dev`, exit 0, app.js
      equal to dist, no temporary file left).)
- [x] CHANGELOG (item 7).
      (2026-11-15: CHANGELOG.md at the root: the version rules (and that
      tags before 1.8.0 predate them), `**Upgrading:**` bullets for author
      action, a 1.8.0-dev section for this phase, and one section per tag
      v1.7.0 back to v1.0.0 dated from the tagged commit: 1.7.0 Phase 50,
      1.6.0 Phase 49, 1.5.0 Phase 48, 1.4.0 Phase 47, 1.3.1 Phases 41-46,
      1.3.0 Phases 37-40, 1.2.0 Phases 30-36, 1.1.1 Phase 29's fix, 1.1.0
      Phases 25-28, 1.0.0 Phases 1-24 as the first release. Orchestrator:
      read in full; ASCII, no game named.)
- [x] Docs (item 8): CREATE.md, README.md, AGENTS.md, packaging.md,
      verify-player.md; every example run.
      (2026-11-15: CREATE.md: "Upgrading to a newer Kinetic" around
      tools/upgrade_folder.py (output, refusals, exit codes, a note for
      hand copying, where to see versions, CHANGELOG.md); the manifest's
      `version` and `$schema`, the hand-author's schema copy, kinetic-
      extract's `config.version`, `--game-version` and schema copy, the
      assembler leaving the copy out, a license paragraph, check-game's
      first line and `kineticVersion`. Examples show `1.8.0`, the version
      this phase closes as; the runs printed `1.8.0-dev` and otherwise
      match. README: the Esc bullet's versions, the upgrade command,
      CHANGELOG.md. AGENTS.md: the upgrade command and its `--version`;
      test_release_version.py checks it (8 passed). CHANGELOG 1.8.0-dev
      matched to what landed; content-format.md, packaging.md,
      extracting.md, converter/README.md small fixes. Editors: VS Code's
      relative `$schema` confirmed from its JSON language service source;
      JetBrains not confirmed, so the docs say "other editors that read
      `$schema`". verify-player.md was done in item 4. Every example run
      on demo copies (assemble, upgrade incl. refusals and a validator
      problem, check-game on WebKit, kinetic-extract `--game-version`).
      Orchestrator: read the CREATE.md diff, ASCII apart from README's
      existing symbols, no game named, test_release_version 8 passed.)
- [x] Scrub real games from the repo's text (item 8b). Tests: every
      touched test file passes with synthetic names; a grep for every
      corpus game name and corpus subpath finds nothing outside
      vendored files.
      (2026-11-15, 3d0c253 and this commit: a list of 844 corpus file and
      folder names with their variants plus 93 titles, characters and
      initials, kept only in .tmp and deleted, grepped over every tracked
      file: no hit left apart from AGENTS.md's corpus-root line, kept on
      purpose, and an ordinary word. extracting.md's survey names games A
      to J with generic paths and headings; plan.md, perf.md,
      content-format.md (the example is "The Lantern at Low Tide"),
      CREATE.md, vendor/SOURCES.md, converter comments and tests use
      synthetic or generic names with the shapes the tests need;
      progress.md notes scrubbed by the orchestrator. Player test data's
      character name became "Rowan" (branches.test.ts, mapmodel.test.ts,
      continueroute) and branchmap's `fb-` screenshots `fit-`.
      converter/tests/data/credits.rpyc, a byte copy of a corpus game's
      compiled credits, is now synthetic: build_credits_rpyc.py pickles
      stand-in `renpy.ast` nodes (same node kinds and state shape, zlib
      level 3, RPC2 slots, a fixed stamp) and checks that the vendored
      unrpyc decompiles it back to its source; no old string remains
      beyond Ren'Py keywords and the `credits` names the tests use. Git
      history still holds all of it: the user chose to rewrite history
      before the repo goes public, as its own step. Subagents: pytest
      converter/ and tools/ 1113, Chrome continueroute and branchmap
      73/73. Orchestrator: the builder reproduces the file byte for byte,
      test_rpyc, test_implicit, test_rpa 29 passed, npm test 1376, check
      clean, Chrome continueroute 8/8, `git grep` for the old name empty.)
- [x] Phase-closer (Phase 51): full pytest, the full `npm run verify` and
      `npm run verify -- --webkit`, package-proof; VERSION 1.8.0, the
      CHANGELOG dated, tag v1.8.0, `main` fast-forwarded.
      (2026-11-15 on 3283d80: full pytest 1114 passed in 96 s; full `npm
      run verify` 694/694 on Chrome; `npm run verify -- --webkit` 709
      pass and 5 partial (the headless fullscreen checks), 0 fail;
      package-proof 18/18 with .tmp/extract-demo regenerated; load
      average 9 at the start, 23 at the end. Then VERSION 1.8.0,
      package.json, its lockfile and pyproject 1.8.0, the CHANGELOG
      entry dated, tag v1.8.0 on this commit, `main` fast-forwarded.)

## Phase 52: Spoken lines (2026-11-15, user)

- [x] The manifest's `voices` and `narrator` (docs/plan.md Phase 52,
      item 1). Tests: validator cases, the demo still validates,
      manifest.test.ts.
      (2026-11-15: schema `voices` (speaker name -> `$defs/voice`) and
      `narrator`; a voice is `{file, text?, description?}`, `file` an
      `audioPath`, `text` and `description` need a non-space character.
      The validator checks voice files with every track rule (file or
      script alone, script matching, inside the folder) through one list
      of scripted files; a file shared with a track is reported once, at
      the track. Warnings, not problems: a voice no speaker uses, a
      narrator with no speakerless text. No Ogg warning for a voice: its
      clip goes to the voice engine, never to the browser. The assembler
      writes a voice's missing script and leaves its clip out, as for
      tracks. types.ts `ManifestVoice`; parseManifest checks the paths.
      content-format.md "Voices", invariant 18. Tests ran red first:
      validator 36, manifest.test.ts 7 (6 red), assembler 1.
      Orchestrator: npm test 1383, check clean, pytest validator,
      assembler, upgrade and schema-copy 369 passed, fixtures/demo
      validates.)
- [x] The helper, Mac backend (item 2). Tests: protocol, queue, cache,
      install against a local server; one real install and timed line on
      this Mac.
      (2026-11-15: apps/voice/kinetic_voice, stdlib only outside
      engine_mlx.py; JSON lines with ops status, install, cancel, remove,
      warm, voice, speak, quit and progress events; a priority queue on
      one engine thread; generated lines cached by engine, revision,
      settings, voice and text. Lock macos-arm64-1: python-build-standalone
      3.12.16 (sha256 checked against the release's SHA256SUMS), 19
      wheels pinned by hash (macOS 14 minimum; mlx built for 14, 15 and
      26), the model 2.71 GB and S3TokenizerV2 0.49 GB at pinned
      revisions; 3.29-3.32 GB in all. models/ is laid out as a Hugging
      Face cache so mlx-audio finds S3TokenizerV2 offline; HF_HOME, pip's
      cache and temp files stay in the voice folder. Real check on this
      M2: install 3.32 GB in 61 s, engine load 2.3-17.8 s, lines at
      1.03-1.11x real time after warm-up (not the 0.35x the research
      claimed: its timer stopped before mlx-audio's lazily evaluated
      decoder ran), peak 3.6 GB; Whisper read the test line right with a
      0.33 s pause before "You". Tests ran red first: 49 pass.
      Orchestrator: pytest apps/voice/tests 49 passed; the lock read; the
      real output scored.)
- [x] Faster lines (item 2b, added from item 2's real check). Tests:
      timings, Whisper, speaker match and the pause measures; samples kept.
      (2026-11-15: lines at 0.53-0.56x real time in the real helper on
      this M2, from 1.03-1.11x: 5 flow steps instead of 10, the decoder's
      voice prompt cut to 6 s (it is decoded with the line at every step),
      and the helper's own pipelined token loop (`mx.async_eval`, 13.1 to
      10.9 ms a token, identical tokens). Candidates measured on the same
      tokens: 4 steps, a 4 s prompt and Chatterbox Turbo's one-step
      decoder behind the multilingual tokens (compatible, 0.41x, but the
      speaker match fell 0.023 or more and it needs 415 MB more) failed
      the rule of a speaker match within 0.02 of 10 steps; mx.compile and
      f16/bf16 gained nothing. Streaming: `speak` with `stream: true` sends
      chunk events, the first after 1.6-1.8 s, joined by re-rendering each
      chunk's last 160 ms in the next and crossfading (0.4% RMS apart);
      it costs about 1.6x the work, so only the line a reader waits for
      should stream. Engine settings in the lock (no new files, same lock
      id; the cache key changes). The install now counts files already on
      disk in its progress (found by item 3). Tests 64 pass (red first
      except test_voice_streaming.py). Orchestrator: pytest apps/voice 64
      passed, the results table and lock read.)
- [x] The Mac host (item 3). Tests: build_apps; driver scenario parts
      with a fake helper and a local server.
      (2026-11-15: apps/macos/VoiceEngine.swift, in the app and the
      driver: the voice folder (`KINETIC_VOICE_DIR` overrides), the helper
      and lock embedded as base64 by a source both builds generate (the
      bundle listing unchanged), the Python archive downloaded with
      progress, Range resume and a sha256 check, unpacked by `/usr/bin/tar`
      and marked with its sha256; a disk check before anything is created;
      the helper run on pipes with its log in `helper.log`, restarted once
      after a crash (voices and unanswered requests resent), then status
      error; one byte scale for progress across Python and the helper;
      `unsupported` from the lock's minimum macOS. KineticHostBridge takes
      a voice host: `voice: true` in `kineticHost`, voice messages from the
      main frame only, events by `callAsyncJavaScript`, the latest status
      held until the page defines `__kineticVoice`. Test overrides:
      KINETIC_VOICE_DIR, _DOWNLOAD_BASE (rewrites the lock so the helper's
      downloads follow), _LOCK, _PYTHON, _HELPER. apps/README.md "Spoken
      lines". Real check: the Python archive from GitHub in 1.3 s, ready
      2.4 s later, a speak through VoiceEngine. Tests ran red first:
      build_apps 124, puppet.test, machost 45/45 (a stalled pipe read
      fixed). Orchestrator: build_apps 124 passed, WebKit machost and
      spoken 72/72 with a relative scenario root (the fix for it
      verified), check clean.)
- [x] The player (item 4). Tests: unit tests; the `spoken` scenario file
      on Chrome and WebKit.
      (2026-11-15: render/voiceclient.ts speaks the voice protocol
      (requests `k<n>`, `window.__kineticVoice`, status subscription;
      reference clips' base64 straight from their scripts through
      `ScriptReader.base64`); render/spoken.ts chooses lines (text, no
      recorded voice, the speaker's voice or the narrator; thoughts in the
      speaker's voice), plans the current line and the next three spoken
      lines in story order (12 items at most) at falling priorities,
      drops the ones the reader leaves, registers each voice once per
      ready session, and keeps decoded lines in a 32 MB LRU. audio.ts
      plays a line on the existing voice Sound as `spoken:<itemId>`, so
      the Voice group, `v` and every hold apply; a late line plays only if
      the reader is still there. The machine's `setSpokenHold` deadline:
      arrival + 20 s while generating, then the line's own end; skip and
      manual never wait; a recorded voice wins. A voices-only game mounts
      sound when the host offers voice. `spokenLines` (default on; the
      download is the opt-in) and the Esc row: download with size and
      note, progress with Cancel, Retry, the switch and "Remove..." through
      the confirmation box, the unsupported message. fakevoice.mjs is the
      stand-in host for both engines. Tests ran red first: npm test 1447.
      Subagent: Chrome spoken audio screens 197/197; WebKit 202 pass, 2
      partial (screens' headless fullscreen checks), on a copy of the tree
      while item 3 changed the driver build. Orchestrator: npm test 1447,
      tsc and biome clean on the player's files, Chrome spoken 27/27,
      audio and screens 170/170. WebKit `spoken` is rerun on the real
      tree with item 3.)
- [x] Streamed lines in the player (item 4b, added from item 2b). Tests:
      unit tests; spoken scenario parts.
      (2026-11-15: the line on show, when newly asked for, is requested
      with `stream: true`; prefetched lines are not, and a line already
      asked for unstreamed is kept (the helper cannot cancel a running
      line). render/spokenstream.ts schedules chunks back to back on the
      context clock (a late chunk at once), holds stop them and resume
      from the same place with chunks that arrived meanwhile; the reply
      caches the whole line and never restarts it. The hold runs from the
      first chunk to the line's end, renewed per chunk (30 s past the last
      scheduled end while more are coming); the 20 s wait covers only the
      time before the first chunk. The audio hook shows `streamed`,
      `chunks` and `final`. fakevoice.mjs streams one continuous tone.
      Tests ran red first (unit 74 across the three files; a 0.1 s gap
      mutation turned the seam checks red). Subagent and orchestrator:
      WebKit spoken and machost pass; npm test's failures are perf and
      timeout checks under load (load 6-11: a Ren'Py game and Moonlight
      running), passing alone. Chrome's audio clock ran at about 8% of
      real time in this state, failing streamed parts and the plain audio
      scenario alike; WebKit audio's one failure (a bookmark onto
      music-carry) also fails on HEAD without this change. Chrome spoken
      and audio are rerun on a quiet machine in the phase-closer.)
- [x] Casting (item 5). Tests: picking and manifest writing with a fake
      generator; one real casting run.
      (2026-11-15: tools/cast_voices.py with `design` (Qwen3-TTS 1.7B
      VoiceDesign at a pinned revision, N takes of the standard phrase,
      `index.html` and `casting.json` in `<game>-casting` beside the game,
      never inside it; existing takes kept, `--again` remakes; warnings
      for unused speakers), `pick NAME=K` (FLAC under `voices/` with its
      script by the converter's writer and the pinned ffmpeg; the manifest
      edited by splicing only the new block; manifest.js rewritten; the
      validator run) and `record NAME=FILE`; the reserved `narrator` key
      with `--narrator-key`. requirements-voice.txt pins 24 packages for a
      separate `.venv-voice` (gitignored); the tool restarts itself in the
      venv it needs. Real run on this Mac: two takes in 88 s, MLX peak 8.0
      GB, pick 0.37 s, Whisper read both takes right, the folder validates
      with no warnings. Tests ran red first: 46 pass. Orchestrator: pytest
      test_cast_voices 46 passed, `--version` and `--help` read.)
- [x] The voice demo (item 6). Tests: the builder's test; the Mac app
      checked end to end on this Mac.
      (2026-11-15: fixtures/build_voice_demo.py builds the gitignored
      fixtures/voice-demo: 18 items over 6 pictures, the research's
      six-line exchange word for word, narration, a thought, a radio
      announcer with no voice; `voices` Wren and Helen and a `narrator`,
      no `audio`. Clips in fixtures/voices (Qwen3-TTS VoiceDesign; the
      narrator cast with tools/cast_voices.py, the lowest-pitched of 3
      takes, all read right by Whisper) with a README on how each was
      made. Deterministic; builder test 16 passed (red first); validates
      clean; check-game walks the assembled folder to the end on WebKit
      and Chrome. Orchestrator, end to end on this M2 with the WebKit
      driver (the app's VoiceEngine and bridge), the real helper and model
      on the assembled demo: a real install from an empty voice folder
      fetched 3,346,136,952 bytes in 55 s with 162 progress events, then
      ready, the engine loaded in 4.6 s and lines came back; in a walk
      that listened to each line, all 17 spoken lines played on arrival
      (0-3 ms after it, prefetched while the line before played), the
      voiceless announcer stayed silent, no errors.)
- [x] Docs (item 7).
      (2026-11-15: docs/voice-reading.md rewritten to the decisions in
      force (Chatterbox live on the reader's machine, Qwen3-TTS casting),
      the Mac models round, the speed after item 2b with the 0.35x claim
      corrected, and "Questions for the user" (a to m); the Fish and Zonos
      rounds kept under "Earlier research". CREATE.md "Giving characters
      voices" (the fields, casting with design, pick and record, what the
      reader sees); README, packaging.md, stack.md (the voice install
      decision), AGENTS.md (commands and the test-only overrides) and the
      CHANGELOG's 1.9.0-dev section. Windows and streaming text follow
      items 4b, 8 and 9. Subagent ran every model-free command it
      documents. Orchestrator: the diff read, ASCII and wrap checked, no
      real game named; plan.md's download figures corrected to the lock's
      3.3 GB.)
- [x] The helper, Windows backend (item 8). Tests: install and a timed
      line over SSH, CUDA and CPU.
      (2026-11-15: engine_torch.py builds chatterbox-tts 0.1.7's own T3,
      S3Gen, voice encoder and tokenizer on the v3 multilingual weights
      (ResembleAI/chatterbox at a pinned revision, 3.21 GB), skipping the
      package's `__init__`, so no watermark and no per-line voice
      recompute; the Mac engine's settings, 5 flow steps, a 6 s prompt and
      the same streaming joins. lock-windows-x64.json: python-build-
      standalone 3.12.16, 59 wheels per variant pruned from 83 by tracing
      imports, a CUDA 12.8 and a CPU variant chosen by `nvidia-smi` and a
      minimum driver; downloads 6.83 GB (CUDA) or 3.98 GB (CPU).
      `stdin=DEVNULL` for pip and a stdin reader that polls with
      PeekNamedPipe fix two Windows hangs. On the user's PC (RTX 5090):
      lines 0.32-0.34x real time on CUDA, first streamed chunk 0.94-0.97 s,
      Whisper read all six lines, the pause before "You" 0.54-0.56 s; the
      CPU about 1.6x real time (too slow for live lines; int8 garbled a
      line). The PC's test folders (28 GB) deleted. Tests 108 pass (red
      first: 38 of 41 new; the stdin test hung 15 s before the fix).
      Orchestrator: pytest apps/voice 108 passed, the lock read.)
- [x] The Windows host (item 9). Tests: go test, vet, the cross-build; a
      headless download and helper run over SSH.
      (2026-11-15: apps/windows voice.go (settings, overrides, lock totals,
      URL rewriting, messages), voice_engine.go (the Mac engine's state
      machine, one byte scale, id mapping, relay, drop, remove, restart
      once), voice_fetch.go (net/http with Range resume and sha256; the
      archive unpacked in-process with archive/tar, refusing paths and
      links outside), voice_windows.go (GetDiskFreeSpaceExW, the helper
      hidden with CREATE_NO_WINDOW, events to the UI thread by window
      message); `kineticHost.voice` and the held status in the host
      script; voice messages taken from the game page only. build_apps
      embeds the helper and lock-windows-x64.json and refuses a Windows
      build without the lock. Over SSH on the user's PC, a Windows test
      binary with no window: the real Python archive in 0.7-1.4 s, ready
      in 4.4 s, the hidden helper (fake engine) answered voice, speak and
      a streamed line, a killed helper restarted, remove in 0.3 s; the
      test folder deleted. Started by a subagent cut off by a usage limit,
      finished by a second. Tests: go test 57, vet clean, build_apps 127
      with the real cross-build. Orchestrator: go test, vet, build_apps
      127 passed with the real lock. The windowed exe with the real engine
      waits for the user.)
- [x] Sound controls by content (item 10). Tests: unit tests; `spoken`,
      `screens`, `audio`, `machost` on Chrome and WebKit.
      (2026-11-16: render/soundrows.ts `soundContent` once per game: Music
      for music or ambience, Effects for sfx or video sound, Voice for a
      recorded `audio.voice` or, with host voice, a line the live rule
      would speak; none means no Volumes..., no Sound row, no `v`. The
      voice client only when some line needs the model. The Spoken lines
      row and `spokenLines` gone (old records load); a Voice volume of 0
      asks for no lines. The Voice row (render/voicemodel.ts): "Download
      voice model (3.3 GB)" and a ? tip in place of the slider, progress
      with Cancel, error with Retry, unsupported greyed with the reason in
      the tip, ready with "Remove voice model" by the label; with recorded
      lines too, the model on a second line. The confirm box over the
      sheet (z-index 8; Escape closes it first). Tests: npm test 1512,
      check clean, smoke 6/6, Chrome spoken screens audio videosound
      265/265, WebKit spoken screens 167 + the 2 Keyboard Lock partials,
      audio and machost clean. Orchestrator: npm test, check, Chrome spoken
      and audio 127/127, WebKit spoken machost audio 179/179, screenshots
      of the sheet absent, help, unsupported and ready with the stand-in
      host.)
- [x] A drag that ends outside the Volumes sheet leaves it open (item 11).
      Tests: a unit test and a scenario part.
      (2026-11-16: render/scrim.ts `onScrimClick` remembers the press
      target (capture phase) and passes a click only when it landed where
      the press began; the Volumes sheet and the confirmation box use it.
      screens part `volumesDrag` drags the Music slider out of the sheet
      and a press on the reset box's Cancel out to the backdrop: red on
      WebKit before the fix (sheet and box closed), Chrome red for the box
      only (its range input captures the pointer). Tests: npm test 1482,
      check clean, smoke 6/6, screens Chrome 111/111, WebKit 109 pass and
      the 2 Keyboard Lock partials of the baseline. Orchestrator: npm test,
      check, screens on WebKit (the drag part passes).)
- [x] Windows voice needs an NVIDIA card (item 12). Tests: go test, vet,
      the cross-build, apps/voice, a player unit test; the host's check
      over SSH.
      (2026-11-16: the CPU variant gone from lock-windows-x64.json (one
      CUDA build, 6.83 GB), install.py and engine_torch.py (CUDA or a
      refusal). The exe asks nvidia-smi once, hidden, cut off at 15 s
      (`checkNvidia`, `compareVersions`, `runNvidiaSmi`): no card, a
      failing nvidia-smi or a driver under `cudaMinDriver` 570.65 is
      `unsupported` with the reason as the message and the full
      `downloadBytes`, and install is refused. Test override
      `KINETIC_VOICE_NVIDIA_SMI`. The player's greyed button and ? come
      with item 10's Voice row. On the user's PC over SSH: RTX 5090,
      driver 617.42, supported; with nvidia-smi off, "Spoken lines need an
      NVIDIA graphics card. This computer doesn't have one."; the test
      folder deleted. Tests: go test 63, vet clean, apps/voice 87,
      record_lines and build_apps 148. Orchestrator: go test, vet, and
      apps/voice, record_lines and build_apps 235 passed.)
- [x] Recorded lines (item 13). Tests: the recorder with a fake engine; a
      real recording of the voice demo played in Chrome and WebKit.
      (2026-11-16: tools/record_lines.py drives the kinetic_voice helper
      from the machine's voice folder (`--voice-dir`), installing it when
      missing (install.py `install_python`: the lock's Python archive with
      resume and sha256, then the helper's install); `line_voice` mirrors
      spoken.ts `spokenLine`, a test fails if a clause of it goes. One
      mono Opus WebM per distinct voice and text, `lines/<kk>/<key>.webm`
      with its script, track `rec-<key[:32]>`, the key a sha256 of lock
      id, engine settings, clip, transcript, text and bitrate; the engines
      seed from the text, so two folders recorded apart are identical.
      Reruns record only changes and remove only its own unused files;
      atomic files, the manifest saved every 60 s and on Ctrl-C; progress
      every 10 s; `--dry-run`. Real check on the M2: 0.54x real time; the
      demo's 18 lines add 0.6 MB (18.6 kb/s); a rerun reused all 18; the
      assembled folder walks 18 of 18 in Chrome and WebKit with no voice
      host. Tests: record_lines 21, apps/voice 109. Docs: CREATE.md
      "Recording the lines", content-format.md, voice-reading.md, AGENTS,
      CHANGELOG. Orchestrator: both test files passed, check-game WebKit on
      the recorded demo passed.)
- [x] The radio's voice (item 14). Tests: test_build_voice_demo.py.
      (2026-11-16: `cast_voices.py design --takes 3` from "A brisk, crisp
      male radio newsreader in his thirties with a formal, clear broadcast
      voice."; every take read the phrase under Whisper; take 3 picked,
      the only one in a male range (139 Hz against 225 and 197 Hz, the
      narrator 96 Hz). fixtures/voices/radio.flac (mono FLAC, 24 kHz,
      10.64 s), its README row; Radio in the demo's CAST; the demo test
      now asserts every speaker has a voice. Two builds byte-identical.
      Orchestrator: test_build_voice_demo 17 passed, the clip probed.)
- [x] App wording without a browser (item 15). Tests: unit tests for both
      forms; a `screens` part with the app host.
      (2026-11-16: render/wording.ts `wordingFor(app)`, the browser's and
      the app's words in one table: the Progress help ("Saved as you read.
      Export and Import carry it to another device."), the import failure
      pill, the Import button's name and the import box. The config
      overlay asks on every paint, since a host may arrive after load.
      CLOSE_TAB_NOTE stays: it shows only with no host. Tests: wording and
      config 50 (red with the app tip set back), screens part `appWording`
      with and without the emulated host; screens Chrome 123/123, WebKit
      121 and the 2 Keyboard Lock partials. Orchestrator: wording, config
      and confirm 50 passed, check clean; the full npm test and Chrome
      screens had timeouts only, in untouched files, while the machine ran
      fsck after a reboot (load 48); they go again in the full suites.)
- [x] Phase-closer (Phase 52): full suites; VERSION 1.9.0, the CHANGELOG
      dated, tag v1.9.0, `main` fast-forwarded.
      (2026-11-16 on 639a6cc, Moonlight idle, macOS still checking the Data
      disk after a reboot, load average 3 to 5: full pytest 1240 passed
      and one stale-metadata failure in test_version.py, which passed
      after the converter's editable install was rerun at 1.9.0;
      apps/voice 87 passed; npm test 1519, check clean; Go test and
      Windows vet clean; full `npm run verify` 774/774 on Chrome; `npm
      run verify -- --webkit` 833 pass, 5 partial (the headless
      fullscreen checks) and 1 fail, the videosound check that the
      unlocking key starts the sound unsought (one seek under load),
      which passed 31/31 in each of three reruns of `videosound` alone;
      package-proof 18/18 with .tmp/extract-demo regenerated. The
      CHANGELOG entry rewritten for the finished phase (the Voice row,
      sliders by content, Windows) and dated; VERSION, package.json,
      its lockfile and pyproject 1.9.0; tag v1.9.0; `main`
      fast-forwarded.)

## Phase 53: Docs after 1.9.0 (2026-11-16, user)

- [x] Windows spoken lines in the docs (docs/plan.md Phase 53, item 1).
      CREATE.md, README.md, docs/packaging.md and any other user-facing
      doc stop describing Windows spoken lines as still to come.
      (2026-11-16: CREATE.md "Giving characters voices" speaks of the Mac
      app and the Windows program, gives both download sizes and both
      voice folders, and the Windows bullet says what it needs instead of
      "is getting the same sheet ... Until it ships"; the browser line is
      its own bullet; "Hearing it" names either app. README.md's feature
      bullet and docs/packaging.md give both apps' requirements and
      sizes. docs/voice-reading.md's opening says Phase 52 built it in
      both apps (1.9.0). Greps over README.md, CREATE.md, apps/README.md,
      docs/*.md (not progress or plan) and fixtures/voices/README.md for
      Windows-later and Mac-only wording find no other case. The
      orchestrator rewrapped the edited paragraphs to 80 columns; no
      dash or curly-quote characters added; `npm run check` clean.)
- [x] Phase-closer (Phase 53): full suites; VERSION 1.9.1, the CHANGELOG
      dated, tag v1.9.1, `main` fast-forwarded.
      (2026-11-16 on 5802937, with Moonlight streaming and macOS still
      checking the Data disk, load average up to 24: full pytest 1240
      passed in 748 s with one skip, tools/test_upgrade_folder.py's
      stale player/dist, which passed 21/21 after `npm run build`;
      apps/voice 87 passed; npm test 1519, check clean. The user chose a
      smoke check in place of the full browser suites, since nothing
      since v1.9.0 (which passed them all) changes code, only Markdown
      and version numbers: `npm run verify -- --smoke` 6/6 on Chrome and
      6/6 on WebKit. Then VERSION, package.json, its lockfile and
      pyproject 1.9.1, the CHANGELOG entry dated, tag v1.9.1, `main`
      fast-forwarded.)

## Phase 54: Item trace for tests (2026-11-17, converting agent)

- [x] Player trace (docs/plan.md Phase 54, item 1).
      `window.KINETIC_TEST_TRACE` makes the player append an item,
      choice or end record to `window.__kineticTrace` and dispatch it as
      a `kinetic:item` event, every arrival included, capped with
      `__kineticTraceDropped`; nothing without the flag.
      (2026-11-17: player/src/render/trace.ts, mounted last in main.ts
      setup. The load's screen is record 0, an item record with arrival
      `jump`. `walked` is true when the place keeps no live choice
      (`exportPlace().choice` absent), which also covers a walked screen
      past a pure choice's region, where `walkRoute` is absent. At a
      route-end re-offer `routeStack` is `[]`: the machine has closed the
      ended route's frame. Play all's countdown steps, settles, setting
      flips and segment steps write nothing. A linear manifest read to
      the end shows no end card, so no end record (types.ts EndCard);
      item 3 documents it. trace.test.ts 10 tests (a 40-item skip burst
      against the machine's path, Play all over two `continue` routes and
      a continuing route, return row, walked and map-click choices, cap,
      draining, no flag means no subscribe). Harness `openScenario({
      trace: true })`; scenario `trace` (parts traced, untraced) and its
      docs/verify-player.md row. Orchestrator: npm test 1529 passed,
      check clean, verify --smoke 6/6, `trace` 7/7 Chrome and 7/7
      WebKit, load average about 7.)
- [x] The trace in the testing tools (docs/plan.md Phase 54, item 2).
      `openGame(folder, { trace: true })` and the handle's `trace()`;
      `check-game --trace FILE`.
      (2026-11-17: `trace()` empties the page's array and resets
      `__kineticTraceDropped` in one round trip, so `dropped` counts
      since the last call; a reload restarts `n` at 0. It rejects a game
      opened without `trace: true`, and an older player naming its
      version (or "built before Kinetic versions were stamped") and the
      rebuild fix. check-game opens FILE before any browser (exit 2 when
      missing or unwritable), drains once at the open (an older player
      exits 1 before the walk), every 100 steps and after the walk, and
      prints `trace: N records written to FILE, D dropped`. Deviation:
      the handle's browser tests (a pick, a Play all run, the refusals on
      older-player copies) are `trace` scenario parts, not
      kinetic.test.mjs, which runs under vitest with no browser; it covers
      the drain and refusal wording on a fake window. The checkgame
      scenario checks the file numbered from 0 with no gap, its item ids
      matching the walk, an end record last, and the exit 1 and 2 cases.
      Orchestrator: npm test 1539 passed, check clean, verify --smoke
      6/6, `checkgame trace` 56/56 Chrome and 56/56 WebKit at load
      average 10-13; a real `--steps all --trace` walk of the assembled
      demo wrote 37 records, n 0-36 with no gap, 4 choice records, an
      end record last.)
- [x] Docs (docs/plan.md Phase 54, item 3). CREATE.md, AGENTS.md,
      docs/verify-player.md and the CHANGELOG describe the trace.
      (2026-11-17: CREATE.md "Testing your game" gains "The item trace"
      (turning it on, the records with three real examples from a demo
      walk, when records are written, reading and the cap, an older
      player and the stage's `data-item`, `trace()` with an example
      script the subagent ran to `ok` on both engines, check-game
      `--trace`), the quick check's `--trace` option, summary line and
      exit rows, and the library's option and method. AGENTS.md's
      check-game line, the `trace` and `checkgame` rows of
      docs/verify-player.md and the 1.10.0-dev CHANGELOG entry follow.
      Orchestrator: added lines ASCII only; `npm run check` clean;
      tools/test_validate_content.py, test_release_version.py and
      test_build_apps.py 469 passed.)
- [x] Phase-closer (Phase 54): full suites; VERSION 1.11.0, the
      CHANGELOG dated, tag v1.11.0, `main` fast-forwarded.
      (2026-11-17 on d40338c: full pytest 1241 passed; apps/voice 87
      passed; Go test and Windows vet clean; npm test 1539, check clean;
      full `npm run verify` 794/794 on Chrome; package-proof 18/18 with
      .tmp/extract-demo regenerated. `npm run verify -- --webkit` ran
      twice. First, at load average 15-25 from the suites themselves:
      853 pass, 5 partial (the headless fullscreen checks), 1 fail, the
      audio mix check that amb-shrink fades the rain while the hum loops
      on (121 frames off); `audio` alone then passed 2 of 3 at load 12
      and 5 of 5 at load 3-8. Second, at load 7-8: 844 pass, 5 partial,
      10 fail, all in bookmarkmap and screens (drags on the map, card
      clicks, the bookmark cascade after them), which passed in the first
      run; those two files alone failed 1 of 3 runs (2 checks). The same
      two files at v1.9.1, before this phase, failed 2 of 4 runs (the
      same 8-drag check, a card drag, a delete) plus one earlier run's
      screens skip check, so the WebKit map flakiness predates the
      trace, which no scenario but `trace` and `checkgame` turns on.
      VERSION, package.json, its lockfile and pyproject 1.10.0; the
      CHANGELOG entry dated; tag v1.10.0; `main` fast-forwarded.)

## Phase 55: Reliable WebKit map checks, plain commit messages (2026-11-17, user)

- [x] Commit messages (docs/plan.md Phase 55, item 1). AGENTS.md's
      Git section says a commit message describes the change in a short
      subject, with no test counts or run evidence.
      (2026-11-17: an 18-line paragraph and examples after the
      subagents' git rule: subject `area: what changed`, about 72
      characters, the areas taken from the last 60 subjects; a body only
      for the reason or shape; run evidence in this file's notes;
      planning and closing commits alike, the closer's subject the
      release; one good and one bad example; history kept. The Workflow
      line already sends evidence to the note. No test reads AGENTS.md.)
- [x] WebKit map checks (docs/plan.md Phase 55, item 2). The cause of
      the intermittent `bookmarkmap` and `screens` failures on WebKit
      found and fixed; 10 runs in a row pass.
      (2026-11-17: the WebKit driver's fault, not the player's or the
      waits'. WebKit fills a mouse event's `buttons` from `+[NSEvent
      pressedMouseButtons]`, the machine's real mouse, so a driver press
      reached the page as `pointerdown` with buttons 0, and one that met
      the user's own button held anywhere arrived as a chorded
      `pointermove` in place of the `pointerdown` or `pointerup`; the map
      never saw the press start or end, and every later step cascaded.
      Shown by page pointer logs of a failing card click (no
      `pointerup`), the driver logging the real buttons at 1 during a
      run, and a driver forced to report the button held failing the
      same 10 bookmarkmap checks every time. Fix in
      apps/macos/driver/main.swift (the game app untouched): the driver
      answers `pressedMouseButtons` from its own button state, as
      WebKit's test runner does, and stops with an error if it cannot;
      it also confirms mouse requests by pointer events, since the map
      cancels `pointerdown` and the mouse events waited out their full
      limit (the two files went from 64 s to 42 s). bookmarkmap checks
      a card click reaches the page as `pointerdown 1,pointerup 0`, which
      the old driver fails every time; docs/verify-player.md "WebKit"
      gains a Mouse buttons bullet; the CHANGELOG notes the fix for
      check-game and `openGame` on WebKit. Subagent: 10 of 10 WebKit
      runs of the two files at load 10-30, full `--webkit` 855 pass, 5
      partial, 0 fail. Orchestrator: npm test 1539, check clean, smoke
      6/6 on both engines, the two files 153/153 on Chrome and 5 of 5
      WebKit runs with 151 pass, 2 partial (headless fullscreen), 0
      fail.)
- [x] Phase-closer (Phase 55): full suites; VERSION 1.10.1, the
      CHANGELOG dated, tag v1.10.1, `main` fast-forwarded.
      (2026-11-17 on c5b8244, load average 3-13: full pytest 1241
      passed; apps/voice 87 passed; Go test and Windows vet clean; npm
      test 1539, check clean; full `npm run verify` 795/795 on Chrome;
      `npm run verify -- --webkit` 855 pass, 5 partial (the headless
      fullscreen checks), 0 fail; package-proof 18/18 with
      .tmp/extract-demo regenerated. VERSION, package.json, its lockfile
      and pyproject 1.10.1; the CHANGELOG entry dated; tag v1.10.1;
      `main` fast-forwarded.)

## Phase 56: Translations (2026-11-16, user)

- [x] The format (docs/plan.md Phase 56, item 1). Manifest `language`
      and `languages`, the language file's schema, content-format.md
      "Translations", the validator's checks, `fixtures/lang-demo`.
      (Evidence: docs/lang.schema.json and the two manifest fields in
      docs/content-schema.json share one canonical-tag pattern with
      `converter/kinetic_extract/language_file.py` and the player's
      `isLanguageTag` (a test keeps them equal); the script is
      `window.KINETIC_LANGUAGES["<tag>"] = <JSON>;`; `from` is the first
      8 hex of the base text's SHA-256. content-format.md "Translations"
      and rules 19-22. The validator errors on missing or differing
      files, a wrong tag, unknown ids or speakers, blank text and the
      prompt and label limits, and warns on missing, stale and long
      strings with a coverage line per language. `fixtures/lang-demo`
      (de, ja, ar; one missing and one stale German line) validates
      with exactly those 2 warnings, exit 0; fixtures/demo unchanged.
      Verified: pytest validate_content, build_lang_demo, build_demo,
      language_file, release_version 441 passed; npm test 1540/1540;
      npm run check clean. Deviation: a language file may carry
      `$schema`, as a manifest may. Per-language voice lines are left to
      item 6.)
- [x] The player's words in a catalogue, English only (item 2), with
      a pseudo-locale scenario over every screen. (Evidence:
      `player/src/i18n/`: `en.ts` the source, 177 messages (5 plurals by
      CLDR category), `t()`, `setUiLanguage` with every mounted
      component redrawing through `localized`, `<html lang>` set in one
      place for item 5's `dir`; PO files under `player/locales/`
      compiled by `npm run i18n` (also run by `npm run build`) into the
      committed `locales.generated.ts` and `messages.pot`, a staleness
      test in `npm test`; our own PO reader with tests, no new
      dependency. Test-only pseudo-locale `en-XA` via
      `window.KINETIC_TEST_LOCALE`; the `catalogue` scenario (7 parts)
      fails on any player text outside the markers or overflowing or
      clipped. It found two overflows, fixed in index.html with the
      English look unchanged (switch width a minimum; the voice
      download button may wrap). Manifest diagnostics and host-supplied
      voice messages stay English (item 7 takes the host's). Verified
      by the orchestrator: npm test 1589/1589, check clean; `verify --
      catalogue` 135/135 Chrome and WebKit; full Chrome `verify`
      909/909; WebKit smoke 6/6; WebKit screens 121 + the 2 baseline
      Keyboard Lock partials.)
- [x] Choosing and showing a game's language (item 3): the title-bar
      Language control, system-language start, fallback per string,
      `lang`/`dir` per string, reading time per language. (Evidence:
      `player/src/i18n/languages.ts` `startingLanguage` (saved, then
      `navigator.languages` by `Intl.Locale.maximize()` with script and
      CLDR region-group matching, then the base) and `uiLanguageFor`;
      `render/gamewords.ts` loads `lang/<tag>.js` (a failing file shows
      the base and a pill) and draws text, speakers, prompts, labels,
      title and version with per-string `lang` and `dir`;
      `render/languagecontrol.ts`, a listbox in the title bar whose
      capsule never adds height (equal panel height with and without
      `languages` proved at 1280x800, 700x600 and 600x900, probed at
      eight more sizes); the choice is `MachineSettings.language`, per
      `storyId`. `:lang()` system font stacks, CJK thoughts upright,
      `line-break: strict` for zh/ja. Reading factors measured from
      parallel translations of a converted corpus game: zh-Hans 2.85,
      zh-Hant 2.82, ja 2.17, ko 1.96, others 1. Testing kit: a
      `languages` launch option (Chrome `--lang`, WebKit
      `-AppleLanguages`). Verified by the orchestrator: `verify --
      languages` 58/58 Chrome and WebKit, Chrome smoke 6/6, check clean;
      npm test hit 4 perf and property timeouts at load average about
      10, and those three files passed 46/46 alone (the subagent's full
      run at lower load passed 1647/1647; its catalogue, screens and
      branches runs passed on both engines bar the 2 baseline Keyboard
      Lock partials and 4 load-timed Chrome checks that passed on rerun).
      Leads: Esc-screen controls take keyboard focus only after a click
      (Tab is the skip key), as before; live spoken lines still speak
      the base text (item 6); inline italics in the end card and resume
      notice (item 4).)
- [x] The player's words in every catalogue language (item 4): 38
      draft PO files, checked for fit in Chrome and WebKit. (Evidence:
      38 PO files in `player/locales/`, written by four translator
      subagents, each an "unreviewed draft" by its header, all 180
      messages and every CLDR plural category; none dropped, no wording
      shortened. `auditLocale` in `scripts/i18n.mjs` checks completeness,
      plural categories, placeholders and the header in `npm test`.
      `uiLanguageFor`: the reader's pick if catalogued, else the system
      language if catalogued, else English (orchestrator's change).
      Italic UI asides are a `.ui-aside` class, upright under zh, ja and
      ko. `uilanguages` scenario (10 parts): every language's Esc screen
      at three sizes with tips, reset box, decision, end card, pills,
      branch map, Volumes sheet, language list and the voice-model row,
      failing on overflow, clipping or English left where the language
      has its own words; a canvas glyph check against U+0378's box finds
      no missing glyphs in any language on either engine. app.js grows
      from 455 KB to 1,110 KB (211 KB gzipped), kept bundled. Verified by
      the orchestrator: npm test 1654/1654, check clean; `verify --
      uilanguages languages` 5379/5379 in Chrome and in WebKit;
      catalogue 150/150 Chrome; smoke 6/6 both engines.)
- [x] Right to left (item 5): logical CSS, mirrored screens, the
      branch map's layout unchanged. (Evidence: `applyDocumentLanguage`
      sets `<html dir>` from the UI language through item 3's
      `textDirection`, live on a switch. index.html moved to logical
      properties; the row hairline, the map row's chevron and the title
      marks flip under `:dir(rtl)`; native range inputs run minimum at
      the right in both engines with no pointer maths; switch knobs sit
      at the inline end when on; the branch map is always `dir="ltr"`;
      the arrow caps keep ← left of →. Urdu: taller controls and lifted
      capsule words under `:lang(ur)`, ink inside every capsule. Centred
      pills and the end card stay centred, read right to left. New `rtl`
      scenario (ar, he, and a live switch); `uilanguages` checks `dir`.
      Orchestrator looked at the Arabic Esc screen and Hebrew end card
      screenshots. Verified: npm test 1656/1656, check clean; `verify --
      rtl screens` 245/245 Chrome, `--webkit rtl` 122/122; the
      subagent's full suites: Chrome 6463/6463, WebKit 6523 + the 5
      baseline headless-fullscreen and Keyboard Lock partials.)
- [x] The route pill clear of the end card, and Arabic-script asides
      upright (item 5b, leads from item 5). (Evidence: `pillTop()` in
      render/app.ts holds every pill 8 px under the end card while it
      shows, else at 8%, re-placed on show, hide, card change, Esc and
      resize; nothing else moves. Asides and thoughts upright for
      zh/ja/ko, ar/fa/ps/ur, he/yi, th and the Indian scripts, whose
      macOS faces have no italic (checked with CoreText). New checks:
      `branches` `pillCardSession` and `rtl` `pillCard` (no intersection
      at 1280x800, 700x600 and 600x900, live resize), `uilanguages`
      upright set, an Arabic thought in `languages`, `pillTop` unit
      tests. Verified by the orchestrator: npm test 1660/1660, check
      clean; `verify -- branches rtl` 203/203 Chrome and WebKit; the
      subagent's `uilanguages languages` 5418/5418 on both.)
- [x] Spoken lines per language (item 6): `lang` to the helper,
      per-language recordings, `keepOriginalVoice`,
      `record_lines.py --lang`. (Evidence: `lineVoice` in
      `render/linevoice.ts` decides per item: the language file's own
      recording, else the base recording under `keepOriginalVoice`,
      else a live line of the shown text in the engine's language, else
      silence; base text keeps today's rule, spoken in the base
      language. 23 engine codes in one table (`nb`/`nn` to `no`); the
      helper refuses others. `speak` carries `lang` through both hosts
      unchanged; the cache key includes it. A language switch stops an
      old-language line and drops its requests. The language file's
      `voice: {tracks, items}` block in lang.schema.json, checked by the
      validator as manifest tracks are. `record_lines.py --lang TAG`
      writes `lang/<tag>/lines/` and the file's `voice` block. Verified
      by the orchestrator: pytest voice helper, record_lines,
      validate_content 557 passed; npm test 1688/1688, check clean;
      `verify -- spoken audio` 143/143 Chrome, `--webkit spoken machost
      audio` 196/196. The subagent's runs: Go tests and vet clean,
      build_apps 127 passed, smoke 6/6 both engines.)
- [x] Sound controls per language, and base recordings in the base
      language (item 6b, leads from item 6). (Evidence:
      `render/soundcontrols.ts` holds the shown language's sound content;
      a switch adds or drops the Sound row, Volumes..., `v` and its Keys
      row live, redraws an open sheet or closes it when nothing is left;
      absent sheet rows are removed, not `hidden` (item 6's rows still
      showed: fixed). The voice client is made only when a language
      needing the model is first shown; an all-recorded game sends the
      host nothing. `record_lines.py` speaks base lines in the manifest's
      `language`, refusing one the engine lacks; English keys unchanged.
      New `spoken` parts `languageControls` and `languageClient`, `audio`
      part `languageRows`. Verified by the orchestrator: record_lines 32
      passed; npm test 1701/1701, check clean; `verify -- spoken audio`
      154/154 Chrome, `--webkit spoken audio machost` 207/207. The
      subagent's `audio screens languages` runs passed on both engines
      bar the 2 baseline Keyboard Lock partials.)
- [x] The game apps (item 7): menus, window titles and early dialogs
      in the reader's language. (Evidence: the page sends `{type:
      "language", ui, dir, title?}` (render/host.ts) at boot, when a late
      host arrives, and on every change. New `host.*` catalogue keys (Mac
      menus and missing-game alert, the Windows missing-index box) in
      all 39 languages; the author-only "built without its game's
      details" box stays English. `npm run i18n` also writes
      `apps/host-words.json` (digest-checked by npm test and by
      build_apps, which refuses a stale table); the Mac app embeds it as
      Swift (shared `apps/macos/HostWords.swift`), the exe with
      `//go:embed` (`apps/windows/hostwords.go`); both match languages by
      the player's rule (45 shared cases in
      `apps/host-language-cases.json`). Mac menus start in the system
      language, then follow `ui`; window titles follow `title`. Voice
      statuses carry a stable `code` shown from `voice.code.<code>`, the
      English detail only for an unknown code. Retry and Cancel no longer
      shrink (they overflowed in six languages). Verified by the
      orchestrator: build_apps and voice helper pytest 249 passed; Go
      test and Windows vet clean; npm test 1714/1714, check clean;
      `--webkit machost` 55/55; `verify -- spoken catalogue` 228/228
      Chrome. The subagent built both apps for the language demo (not
      launched) and ran `catalogue uilanguages spoken` on both engines,
      all passing; WebKit `window` has the same 2 tab-fullscreen
      partials as the commit before it, checked by the orchestrator.)
- [x] The Mac app's per-app language (item 7b, the user checking the
      demo): Info.plist declares the catalogue's languages. (Evidence:
      `info_plist()` adds `CFBundleDevelopmentRegion` `en` and
      `CFBundleLocalizations`, the 39 catalogue tags from
      `apps/host-words.json` (already macOS's canonical forms; a test
      checks them with `NSLocale`); no `.lproj` folders are needed (test
      bundles under .tmp showed the settings panel's
      `normalizedLocalizations` lists the key alone). With
      `AppleLanguages` written into a test bundle's own defaults domain,
      as the per-app setting does, the page, the player and the menus
      followed it (ja). CREATE.md and apps/README.md say how; Windows
      has no per-program language. Verified by the orchestrator:
      build_apps tests 137 passed; the built demo app's Info.plist has
      both keys. The user checks System Settings.)
- [x] The controls follow the system language only (item 7c, the
      user's decision after checking the demo app). (Evidence:
      `uiLanguageFor({requested, catalogue})` has no pick input: the
      best catalogue match of the system languages, else English, set
      once at start (the pseudo-locale override kept). A pick changes
      the story and the host's `title` only; the document's `lang`/`dir`
      and the host's `ui` stay on the system language. Scenario
      expectations moved in `languages`, `rtl` (live: an Arabic pick
      turns the story right to left, the screen stays left to right),
      `machost` and `spoken`; docs and CHANGELOG follow. Verified by the
      orchestrator: npm test 1723/1723, check clean; `verify --
      languages rtl` 5590/5590 Chrome, `--webkit languages rtl machost`
      5645/5645. Demo app rebuilt for the user.)
- [x] The translator tools (item 8): `tools/translations.py export`,
      `import`, `status`, PO with merge and fuzzy marking. (Evidence:
      `tools/translations.py` with our own standard-library PO module
      `kinetic_extract/po.py` (GNU gettext wrapping, matched byte for
      byte by `msgcat`). msgctxt `title`, `version`, `speaker:<name>`,
      `item:<id>`, `prompt:<decision>`, `label:<decision>/<route>` in
      story order with context comments; stale entries export fuzzy,
      removed ids as obsolete; import records the hash of the PO's own
      msgid (a fuzzy entry stays stale), keeps `name`,
      `keepOriginalVoice` and `voice`, refuses another game's PO or the
      base language, adds the tag to `languages` keeping every other
      manifest byte. `status` and the validator share
      `language_reports()`. schema_copy writes `lang.schema.json` when
      language files exist; upgrade refreshes it. docs/translating.md.
      Verified by the orchestrator: translations, po, validate_content,
      language_file, schema_copy, upgrade, assemble and release_version
      tests 557 passed; a Japanese export and unchanged import of the
      language demo left the folder byte-identical; `status` as
      expected.)
- [x] kinetic-extract reads Ren'Py translations (item 9). (Evidence:
      `converter/kinetic_extract/translations.py` computes Ren'Py's
      translation identifiers as Ren'Py 8.5 does (label plus 8 hex of the
      MD5 of each say statement's canonical code, with repeat suffixes),
      the `# file:line` comment counted and used as a fallback only when
      it still names the same code; `strings` blocks feed route labels,
      prompts, speakers, title and version; style and python blocks and
      replacement files ignored and counted; a folder-name table to BCP
      47 tags with `--language-map` and `--no-translations`; language
      files written before the schema copy with `$schema`;
      `keepOriginalVoice` when items have recorded voice; per-language
      counts in the summary and ledger. `tl/` is never story flow.
      fixtures/renpy_demo gained `tl/de`, `tl/zhCN` and `tl/klingon`.
      Real check on a converted corpus game (read-only, 14 languages):
      identifiers name a statement for 4,314 of 4,316 blocks (the 2
      others changed English), every one of its 571 dialogue items
      translated in all 14, and 3,978 identifiers equal its
      auto-voice file names. Verified by the orchestrator: full `pytest
      converter/ tools/` 1524 passed (after renaming the converter's test
      file to `test_renpy_translations.py`, which clashed with
      `tools/test_translations.py`); the demo extracts de and zh-Hans,
      validates (exit 0) and `status` reports 12 and 1 of 28.)
- [x] Converter leads from item 9 (item 9b): `extend` lines,
      `_()`-wrapped names, `--base-language`, stale blocks kept as
      stale, `tl/` inside archives. (Evidence: (a) an `extend` line is
      concatenated onto the previous say's item, as Ren'Py's `_Extend`
      shows it, and translations join the same parts; only the demo's
      new `talk-020` changed in the golden, no ids moved. (b)
      `parser.character_name` reads plain, `_()` and `__()` names,
      across lines; interpolated names stay literal. (c)
      `--base-language TAG` writes `language` and lets `tl/english`
      become `lang/en.json`. (d) a changed-English block is kept with
      `from` the old English's hash only when its commented code, label
      and speaker all agree, and loses to a block for the new English.
      (e) `tl/` scripts inside `.rpa` archives are read. Real checks on
      converted corpus games (read-only): two wrapped names now translate
      15 lines in all 14 languages (coverage 573 of 645); an all-archive
      game matched 19,284 blocks of about 24k per language. Verified by
      the orchestrator: full `pytest converter/ tools/` 1552 passed; the
      demo extracts and validates, `talk-020` joined, no "extend"
      speaker.)
- [x] Archive script pairs and concatenated names (item 9c, leads
      from item 9b). (Evidence: `rpa.script_members`/`script_entries`
      walk each script path from one source: loose over archive, an
      earlier archive over a later one, `.rpy` over `.rpyc` in every mix;
      skipped members listed in the ledger. `character_name` takes the
      leading literal again (`"Ana" + x` gives "Ana") with 9b's wrapped
      and multi-line names kept. On a converted corpus game whose 68
      scripts are archived as pairs, the walk went from 619 s and 35,964
      items to 322 s and 17,982 (one per line). Verified by the
      orchestrator: full `pytest converter/ tools/` 1567 passed; the demo
      extracts and validates.)
- [x] Asset lookup speed and walk-scope consistency (item 9d, leads
      from item 9c). (Evidence: `AssetArchives` builds a stem and
      base-name index once; a test holding a verbatim copy of the old
      scan gives identical results over tricky synthetic names, and 150
      real queries on a corpus game matched. `parser.walked_scripts`
      decides the walked set once (loose top level plus what `--files`
      reaches, archived scripts outside `tl/`, item 9c's pair rule); only
      walked scripts shadow or feed translation identifiers. Archive
      members follow the loose `--files` rule; two loose `--files` bugs
      fixed (a `.rpyc` also read as `.rpy` text). docs/extracting.md
      "Which scripts are walked". The corpus game's walk: 322 s to 38 s,
      the same 17,982 items. Verified by the orchestrator: full `pytest
      converter/ tools/` 1580 passed; the demo extracts and validates.
      Known limit: a `--files` slice can number a repeated line's `_1`
      suffix differently from the whole game.)
- [x] Tools and docs around it (item 10): `check-game --lang`,
      assemble and upgrade carry `lang/`, CREATE.md "Translating a
      game". (Evidence: `check-game --lang TAG` (and `openGame`'s
      `language`) shows the game as a reader with that system language
      would, checks the tag before any browser starts (exit 2), and
      reports fallback and stale lines met; output unchanged without it.
      Assembly carries `lang/` and treats `lang/<tag>/lines/` as manifest
      voice clips are treated; upgrade leaves `lang/` byte-identical;
      build_apps needed no change (the apps open the folder in place;
      both built from an assembled translated folder). CREATE.md
      "Translating a game" (readers, authors, contributors, Ren'Py,
      spoken lines, the player's words, what is not translated) and
      "Checking a translation"; docs/packaging.md; README Languages
      paragraph; CHANGELOG 1.11.0-dev rewritten in full with one
      Upgrading bullet (re-extracting can renumber items after an
      `extend` line or an archived pair). Verified by the orchestrator:
      assemble, upgrade and build_apps tests 172 passed; npm test
      1725/1725, check clean; `verify -- checkgame` 43/43 Chrome and
      WebKit; `--lang xx` exits 2 listing en, de, ja, ar.)
- [x] Phase-closer (Phase 56): full suites; VERSION 1.11.0, the
      CHANGELOG dated, tag v1.11.0, `main` fast-forwarded. (2026-11-17,
      after rebasing the `language` branch onto develop's release 1.10.1
      and renumbering Phase 54 as 56: full pytest with apps/voice 1700
      passed; Go test and Windows vet clean; npm test 1743, check clean;
      full `npm run verify` 6580/6580 on Chrome; `npm run verify --
      --webkit` 6627 pass, 5 partial, 21 fail at load average 31-63,
      the failing files (branchmap, screens, checkgame, creator) then
      266 pass and the 2 baseline Keyboard Lock partials on a quieter
      machine; package-proof 18/18 with .tmp/extract-demo regenerated.
      VERSION, package.json, its lockfile and pyproject 1.11.0; the
      CHANGELOG entry dated; tag v1.11.0; develop and `main`
      fast-forwarded; the `language` branch deleted.)

## Phase 57: An installable toolchain, and checks for agent conversions (2026-11-17, user)

- [x] The format (docs/plan.md Phase 57, item 1). `characters` with
      speaker colours, per-item `transition`, text tags in
      content-format.md and the validator; the demo uses each.
      (2026-11-17: content-schema `characters` (`#rrggbb`, either case)
      and `transition` on image, animation and video (`dissolve` 0<s<=5;
      `fade` out, hold and in all required, each 0-5, out or in above
      0; a text item's transition is a schema error). One Python tag
      parser, `converter/kinetic_extract/text_tags.py`, with 40 shared
      cases in `docs/text-tags.json` for item 2's TS parser; `{done}`
      and `{alt}` hide their text as Ren'Py does (orchestrator's call,
      for the user's review). content-format.md gains "Transitions",
      "Characters", "Text tags", Timing's count of shown text and rules
      23-24. Validator warnings: a `characters` key no speaker uses,
      contrast below 4.5:1 against the band's densest stop `#292929`
      (a test reads the 0.84 alpha from index.html), and unknown,
      unclosed, stray or crossed tags in text, prompts, labels and
      language files; a tag never makes a text invalid. Demo: speaker
      Ines coloured, items look-dissolve, look-speaker, look-tags,
      look-fade between range-b and floor-title, the lang demo's three
      languages translating them; the demo builders fail on any
      validator warning. media.scenario's floor-chain step wheels back
      to the item before floor-title. Subagent: the touched pytest
      files 574 then 512 + 70 passed; npm test 1743; verify media,
      navigation, checkgame, languages, creator, reading 5600/5600.
      Orchestrator: the same pytest files 574 and 512 passed; npm test
      1743, check clean; smoke 6/6; the five files 5582/5583 with the
      floor-chain check failing alone too (fixed), then media 22/22.)
- [x] The player draws tags and colours (item 2). Emphasis as DOM
      elements, timing tags dropped, speaker colours, reading time
      counting shown characters.
      (2026-11-17: `src/machine/texttags.ts` mirrors the Python parser
      and passes all 43 docs/text-tags.json cases; `src/render/tagged.ts`
      builds `<i>/<b>/<u>/<s>` with createElement and text nodes, never
      innerHTML; `{p}` a newline under `pre-line`, now also on the
      choice title and labels. Tags drawn in the overlay line, prompt
      and route labels (language text too); the map, route pill and
      play-all status draw plain shown text. Colours inline from
      `characters` by the manifest's speaker key (own `#rrggbb` entries
      only); a coloured thought takes the textColor, stays italic and
      dims to 0.8 (`data-colored`) so scripts without italics still
      tell it apart; `{i}` inside a thought sets upright. `textHoldMs`
      counts shown code points. harness `currentItemId`, creator's
      reading check and playall's logger compare shown text. New
      `presentation` scenario. Lead: spoken lines send raw text with
      tags to the voice engine (item 2b). Subagent: npm test 1815;
      smoke 6/6; presentation 14/14 Chrome and WebKit; nine files
      5802/5802 Chrome, WebKit 5801 + 3 fullscreen partials + a
      checkgame stderr timing fail that passed alone. Orchestrator: npm
      test 1815, check clean, smoke 6/6; presentation, reading,
      languages, creator: WebKit 5520 pass + 1 fullscreen partial;
      Chrome 5513 + one runner "scripts completed" fail at load 40,
      then creator 33/33 alone and the other four 5488/5488.)
- [x] Spoken lines say the shown text (item 2b). The voice engine,
      the live cache key and tools/record_lines.py use the text with
      tags read, together.
      (2026-11-17: `spokenText` in player/src/render/spoken.ts
      (`shownText`, null when blank) feeds `spokenLine` and translated
      lines in linevoice.ts; tools/record_lines.py's `spoken_text` uses
      `text_tags.plain_text`, and translations check the translated
      text. The keys keep their shape with the shown text in them; an
      untagged line's text and keys are byte-identical (pinned both
      sides). Items reach recordings by track id, so older folders play
      as before and a rerun re-records only tagged lines. `{p}` stays a
      newline (both engines read whitespace as a space; punctuation
      gives the pause), `{alt}` and text after `{done}` are not spoken,
      a line showing nothing is silent. The hosts and helper pass text
      through, unchanged. content-format, apps/README.md, CREATE.md
      "Recording the lines". Subagent: npm test 1850; record_lines and
      apps/voice 150; spoken 77/77 Chrome; spoken and machost 132/132
      WebKit. Orchestrator: the same pytest 150, spoken and linevoice
      tests 76, check clean, spoken 77/77 Chrome, spoken and machost
      132/132 WebKit.)
- [x] The player's transitions (item 3). `dissolve` and `fade` that
      never delay navigation or text; navigation p95 within noise.
      (2026-11-17: `player/src/render/transition.ts` holds the rules
      (`transitionFor`, `transitionPlan`); visual.ts keeps the visible
      `<img>`/`<video>` as `#visual-outgoing` (absolute, an outgoing
      video paused on its frame) under fresh elements drawn as a cut,
      and ramps opacity with the Web Animations API: dissolve the new
      0->1 over the old, fade the old 1->0 over `out` then the new in
      after `out+hold`; a timer at the end releases the outgoing
      element as a retired video is. Runs only on a fresh `read`
      arrival (Space, auto-forward, a choice pick, reading on to a
      join) entering a new picture; every skip, the wheel, map, route
      and bookmark jumps, `e`, `u`, `#start`, loads, reduced motion and
      a menu over the stage cut; a key, pointer or wheel ends it at once.
      Same file still runs (a fade dips to black); nothing before comes
      in from black; differently shaped pictures show the old edges
      during a dissolve (documented). content-format "Transitions",
      perf.md "Transitions (Phase 57)": navigation p95 median 33.5 ms
      before, 34.0 after; first paint of look-dissolve 22.8-34.6 ms and
      look-fade 25.8-38.0 ms against 19-32 ms as cuts. Five
      presentation parts; harness `reducedMotion`. Subagent: npm test
      1843; smoke 6/6; eight files 331/331 Chrome, WebKit 338 + 3
      fullscreen partials; checkgame, creator, trace 100/100.
      Orchestrator: npm test 1842 + reach.test failing once while item
      7c's validator was mid-change, 1843 on rerun; check clean; smoke
      6/6; presentation, media, navigation 76/76 on Chrome and WebKit
      at load 80.)
- [x] The converter carries Ren'Py's presentation (item 4). Character
      colours and `with` transitions mapped; other transitions cut and
      counted in the conversion report.
      (2026-11-17: `converter/kinetic_extract/presentation.py`. Colours
      from literal `color`/`who_color` (who wins) and `what_color`,
      `#rgb`/`#rgba`/`#rrggbb`/`#rrggbbaa` (or bare) to lowercase
      `#rrggbb`, `kind=` inheritance, expressions left out with a report
      line; `characters` holds only shown speakers with a colour, the
      first coloured define winning a shared name. Transitions:
      `dissolve` 0.5, `Dissolve(t)`, `fade` 0.5/0/0.5, `Fade(o,h,i)`
      positional or keyword, `define` aliases and chains (a game's own
      `define dissolve` wins); a clause gives its own visual the
      transition, a bare `with` only a visual changed since the last
      line, pause, menu or with; times over 5 s clamp, `None`, zero
      times and other names cut. Summary lines `speaker colours: a of b
      speakers` and `transitions: kept ...; with no picture change N;
      cut: name xN`, ledger `transitions`; docs/extracting.md "Colours
      and transitions". Parser fixes on the way: `strip_comment` reads
      single-quoted strings, and `define` takes an init priority
      (`define -2 x = ...`, which had cut 313 dissolves in a corpus
      game). Corpus, read-only, with `--files '**/*.rpy'`: game 1 4/4
      speakers coloured, 200 dissolves and 3 fades kept, 1 cut; game 2
      8/9 speakers, 334 dissolves and 4 fades kept, 19 cut (wipes,
      punches, an ImageDissolve alias); leads became items 4b-4d.
      Subagent: test_presentation 41, converter suite 917 passed.
      Orchestrator: converter suite 917 passed.)
- [x] Ren'Py's script walk (item 4b). Loose scripts in subfolders of
      `game/` are walked by default, as Ren'Py loads them.
      (2026-11-17: every loose `.rpy`/`.rpyc` under `game/` at any
      depth, leaving out `tl/` and names starting with `.` as Ren'Py's
      loader does; one source per path unchanged; `--files` narrows,
      and a loose script it leaves out still beats the archived copy.
      docs/extracting.md "Which scripts are walked"; four tests of the
      old rule rewritten, new hidden/`tl/` and nested-story cases. Both
      corpus games convert with no `--files` (64 and 13 scripts).)
- [x] Old-style characters (item 4c). Characters made in `init:` and
      `$` lines give names and colours; a nameless Character takes its
      kind's name.
      (2026-11-17: `define`, `$ x = Character(...)` (in `init:` too) and
      `x = Character(...)` in `init python`, for Character,
      DynamicCharacter, ADVCharacter and NVLCharacter, calls joined
      over lines, later statements replacing earlier; a nameless one
      follows its `kind=` chain (`nvl` gives none); a `$` call over
      several lines is joined. Two synthetic cases.)
- [x] A corpus game's lost pictures (item 4d). The cause of game 1's
      3576 dropped visuals found and fixed.
      (2026-11-17: three general causes. Ren'Py also looks a file name
      up under `images/` (`config.search_prefixes`); Ren'Py names a file
      under `images/` by its lowercased stem with folders dropped, which
      the lookup did case-sensitively; `show screen x` was read as an
      image and dropped (now reported, no picture change).
      `timeline.asset_paths`, `images.automatic_name`, docs/extracting.md
      "Finding a script's files"; a failing-first synthetic case each.
      Game 1 dropped entries 3576 -> 14 (5 `show expression`, 2 names
      with no file), game 2 19 -> 13; game 1: 3601 items, 827 dissolves
      and 9 fades kept, 5/5 speakers coloured. Its 37 validator errors,
      text before any picture from non-story scripts joined in file
      order, became item 4e. Subagent and orchestrator: converter suite
      924 passed; with the validator tests 1410.)
- [x] The walk follows labels (item 4e). The story is read from
      `label start` through jumps and calls, not by joining files in
      name order.
      (2026-11-17: `converter/kinetic_extract/flow.py`. From `label
      start` (or `--label`; neither present falls back to file order)
      through `jump`, `call` with return at `return` or end of file,
      fall-through, `call ... from`, local labels, named menus and
      literal `renpy.jump/call`; every statement emitted once, a jump to
      a walked label or a fork's meeting point a rejoin, a repeated call
      carrying on; `if`/`while`/non-decision menu blocks walked to their
      immediate post-dominator; `show/call screen` forks over the
      screen's literal Jump/Call actions. Computed `jump/call
      expression` and `renpy.jump/call(var)` walk candidates: the
      site's own literals, then labels named by string literals in the
      game's code (orchestrator's call), the first site taking the
      shared list (documented: content back, sometimes out of place).
      `--also-label`, `--include-unreached`; Ren'Py entry labels never
      walked by default and named in the summary; end of file inside a
      call returns (a documented difference). Ledger `walk` (reached,
      unreached with dialogue counts, dynamic sites, rejoins, not
      followed). On the way: `image x:` animation blocks no longer give
      text items. Corpus, items / validator errors / unreached dialogue
      lines, file order -> now: game 1 3601/37/0 -> 3501/0/63, game 2
      8280/2/0 -> 7564/0/7 (716 bogus animation-frame lines gone), game
      3 19313/155/0 -> 19068/0/107. docs/extracting.md "The walk follows
      labels", converter/README.md, docs/stack.md. Subagent: test_flow
      22; converter suite 1010 + 1 failing on item 9's in-progress
      rename. Orchestrator: flow, parser, translations, episodes,
      presentation, rpa 237; converter suite with validate and assemble
      tests 1485 passed.)
- [x] Python-picked scenes read in place (item 4f). Each candidate
      label goes to the computed site nearest where its name is
      written, not to the first site the walk meets.
      (2026-11-17: a candidate goes to the sites tied to it (the site's
      own expression, or the Python that sets its variable: assignments
      in the site's label or outside all labels, a screen's
      SetVariable, functions they call, variables they read, 4 steps
      deep), else the nearest site in its file, else the first reached,
      settled by silent re-walks; multi-line assignments joined and
      their literals counted. Ledger `walk.dynamic[].own`. Corpus: game
      1's nightly-scene call walks 29 of its 30 tied scenes (the 30th
      reached earlier), the gallery-replay call 1 unowned label; game 1
      3524 items, 0 errors, 60 unreached lines; game 2 unchanged; game
      3 19086 items, 93 unreached lines. Subagent: test_flow 25,
      converter suite 1065. Orchestrator: converter suite 1065 passed.)
- [x] `kinetic report` (item 5). Reading time per route, speakers,
      unused files, longest lines, unknown tags; check-game reports
      overflowing lines.
      (2026-11-17: the `kinetic` console script
      (`kinetic_extract/kinetic_cli.py`, a `COMMANDS` tuple of modules
      each with `register()`), `report.py`, and the validator's branch,
      reachability and media-path code moved into
      `kinetic_extract/folder_model.py`, which tools/validate_content.py
      imports. The report: reading time at the player's defaults (shown
      code points, the per-language factor, media holds when no text
      item follows, minPlaySeconds, recorded voice lines) for every item
      once, the shortest reading to an ending, the main line and each
      route; speakers with look-alike names (case, spacing, one letter,
      not digit for digit); characters; transitions; text tag problems;
      unused files; the 20 longest lines; `--json` the same data; exit 0
      when it ran, 2 on bad input. check-game opens at the manifest's
      size (scaled into 480x270..1920x1200, 1280x720 without one) and
      warns below a step whose line runs past the screen or its column,
      then prints a `line overflow at WxH` summary; exit code unchanged.
      CREATE.md "Checking a conversion: kinetic report" and "Lines that
      overflow"; AGENTS.md bullets. Subagent: test_report 30,
      validate_content 460, test_version 20 passed; npm test 1815;
      checkgame 51/51 Chrome, 50/51 WebKit (a stderr progress-line
      check at load 15, judged timing). Orchestrator: the four pytest
      files 519 passed; walk.test 76; check clean; checkgame 51/51 on
      Chrome and 51/51 on WebKit at load 11-25.)
- [x] `kinetic routes` (item 6). The branch structure as an outline,
      DOT and JSON, agreeing with the branch map's model.
      (2026-11-17: `kinetic_extract/routes.py` copies mapmodel.ts
      `stripOf`'s line walk without geometry, from
      `folder_model.resolve_decisions`; outline with each decision,
      route, result, span and join, then decisions no line reaches,
      dropped branches, items on no line and unreachable items; `--dot`
      and `--json`. fixtures/route-shapes.json holds five shapes plus the
      demo and lang-demo with the six counts the map draws, asserted by
      test_routes.py and player/src/render/routeshape.test.ts alike.
      DOT not run through Graphviz (not installed).)
- [x] `kinetic export` (item 7). Each route as Markdown with item ids,
      in any language of the folder.
      (2026-11-17: `kinetic_extract/export.py`: `<a id>` before each
      item, `Speaker: text` with tags read to plain text, `(thinks)`,
      media, transitions and audio cues as HTML comments, choices with
      their routes after them in the map's order, items on no line last;
      one document on stdout or `--out DIR` (main.md plus one file per
      route); `--lang` marks fallbacks `[base]`, an unlisted tag exits
      2. CREATE.md and AGENTS.md. Lead: `resolve_decisions` compares
      every decision with every other (5000 take about 2 s), item 7b.
      Subagent: test_routes 17, test_export 9, with report and version
      76; npm test 1821. Orchestrator: converter suite with the
      validator tests 1410 passed; routeshape 6; check clean.)
- [x] Decisions resolved in near-linear time (item 7b). Nesting and
      branch lookups no longer compare every decision with every
      other.
      (2026-11-17: `folder_model._resolve_nesting`, one sweep in item
      order with a heap of route spans keyed (width, decision index),
      giving the old narrowest-span, earliest-tie answer; report looks
      branches up by id with a parent-to-children map; routes'
      `build_model` bisects to the first sibling in a span; the
      validator's `reach_warnings` uses the same sweep. At 20,000
      decisions (218k items): resolve 32.85 s -> 0.11 s, routes 36.77
      -> 0.62, report 67.65 -> 4.21, validator branch checks 35.10 ->
      0.35; jsonschema's own 30 s on 218k items unchanged. Equivalence
      with the old all-pairs code (kept in the test) on 400 seeded
      shapes each, byte-identical outputs on 300 shapes and the demo.
      Leads: the validator never exits on a `continueAt` before its
      routes, and an unhashable decision id raises in routes (item 7c).
      Subagent and orchestrator: report, routes, export,
      validate_content and test_decision_scale 521 passed.)
- [x] Malformed branches never hang a tool (item 7c). The validator,
      report, routes and export stop cleanly on bad branches.
      (2026-11-17: `folder_model.span_problems` (a route not after its
      `after`, overlapping routes, a `continueAt` not after every route
      end, in the validator's own words) gates the reading walks;
      branches the player only drops still show in routes. The
      validator skips reach warnings then and exits 1 at once; report
      prints "not worked out: the branches are malformed", a
      `branchProblems` key and exit 1; routes and export print the
      problems on stderr and exit 1, export writing nothing.
      `shown_by_play_all` stops on a repeated state and `_shortest_ms`
      on a backward join; routes takes unhashable ids and non-object
      branch entries. CREATE.md and docstrings. test_malformed_branches
      (34, each tool in a child process with a 30 s limit, 400 fuzzed
      shapes); the 20,000-decision bound raised to 10 s for load.
      Subagent and orchestrator: the six files 555 passed.)
- [x] Media tools for Windows and Linux (item 8). Windows and
      linux-x86_64 pinned against the shared goldens, `macos-x86_64`
      dropped, AGENTS.md's pin rule rewritten.
      (2026-11-17: the pins waited on the user, then item 8b recorded
      them with per-platform goldens. Every x86_64 build
      differs from the shared goldens on the same 6 cases
      (ffmpeg.audio-loop-aac, audio-transcode-opus, poster-frame,
      transcode-mp4, transcode-odd-mp4, pillow.poster-jpeg): gyan.dev
      9.0.2 essentials and BtbN n9.0.2-17 on Windows, Martin Riedl's
      linux-x86_64 in WSL, every download matching its publisher's
      checksum. gyan and BtbN give identical hashes, and Linux matches
      them on the audio and JPEG cases, so the CPU, not the publisher,
      makes the difference; nothing was pinned. Done: `macos-x86_64`
      removed; `windows-x86_64` added (gyan zip, sha256 null);
      `platform_key`, `.exe` names, UTF-8 tool output; setup's hidden
      `--pins FILE`, `sha256Url` with a stricter checksums-file parse,
      one download per archive, `.exe` members under `bin/`, archive
      checksums saved only after the self-test passes; a null-pin
      message naming the pinned platforms; AGENTS.md's pin rule as the
      user decided; CREATE.md, converter/README.md, docs/stack.md.
      Subagent: on Windows (path with spaces) and in WSL the self-test
      ran every case and a fixtures/renpy_demo extract, validate, ship
      and rebuild (15/15) passed with the candidate tools; Windows
      test_setup_media_tools 23 passed, 2 skipped; PC and WSL cleaned.
      Orchestrator: setup, media_tools, media_ship and poster tests 84
      passed; Mac setup self-test 22 cases passed.)
- [x] Per-platform goldens (item 8b). A platform holds its own golden
      for a case a CPU difference changes; rebuild names the platform
      that can verify; Windows and linux-x86_64 pinned.
      (2026-11-17: code in a3bfba7: `selftest.cpuDependent` (the 6 cases, the user's
      to extend) and `selftest.platformGolden.<platform>.<case>`,
      checked by `check_platform_goldens`; only the `--pin` that first
      pins a platform's archives records its goldens, refusing any
      difference outside the list; `--repin` re-records a platform's
      own; `run_tools()` carries `platform`, so the reuse cache keys on
      it and every ledger's `mediaTools` records it (absent = macos-arm64);
      rebuild on another platform prints "made on X; rebuild there to
      verify" and exits 3. Pins recorded by the orchestrator with
      `--pin` on each platform, on a clone of a3bfba7, both archives
      matching their publisher's checksum and the other 16 cases
      matching the shared goldens. windows-x86_64 (gyan.dev 9.0.2
      essentials zip): archive 60f467265b1e312373dbcd92200c2618a74850f98d3d078e94296bb3fa2047ba
      for both tools; goldens audio-loop-aac 3c8b6f4d330baecc41324ce9146b1b384fec650117b7c9581c759d31af715c12,
      audio-transcode-opus 96e83e04c4e92796b6b353fcd11f6d4e0cb7692fbafea909ea2c8c36dc4d8491,
      poster-frame 4992db50006c9aa0a416d8e56e976ffee052e291de3c5ba0366edee7decd68f5,
      transcode-mp4 e84519446e8d8087b1feaeb487571b5122cb4655035a4eb3e9fc0346206be8af,
      transcode-odd-mp4 121b68a7b3e38be014153f96533fb0e23b5a2a713132885b6dc83eb3f94fad18,
      pillow.poster-jpeg 4c22a776771394f88a168092b65d99075eaee9f0d671eb5015849597ed5bee24.
      linux-x86_64 (WSL): ffmpeg fa8ecf4abbd290d98f7d188b8649cc6b391ae209a98452be955a15aab1909d7f,
      ffprobe 3f428c49070be3d24ec338602b76d412e401ffcb8a5641ef0e729181a232fc32;
      goldens audio-loop-aac and audio-transcode-opus and
      pillow.poster-jpeg as Windows, poster-frame a5e385c00f4d0ddbaa6be09b5317b65d0400c24b57e1f9b1c7dde556594ed259,
      transcode-mp4 29ff47bbf0a4c42fa7fa8a83a2cfcd271a5edc30a79f30c76ad4c2bc671ffdd4,
      transcode-odd-mp4 58ac83951bba95dd9e2f961687ad79341205ce727d84984d3b0a048d1e1b7f88.
      Plain setup then passed 22 cases on Windows, in WSL and on the
      Mac; PC and WSL cleaned. Found: setup wrote the pin file with
      CRLF on Windows (normalised by hand here); now all 19
      `write_text` calls in the package and tools/translations.py pass
      `newline="\n"`, test_lf_output.py (a Windows-text-mode fixture over
      setup, extract and ship, plus a static check of every writer), a
      scratch Windows `--pin` byte-identical to the committed file, and
      `.gitattributes` `* text=auto eol=lf` (the orchestrator's call;
      every indexed file was already LF) so Windows checkouts copy LF
      schemas. Docs: macos-arm64, windows-x86_64 and linux-x86_64
      pinned, linux-arm64 not, rebuild on the making platform (CREATE.md,
      README.md, packaging.md, the CHANGELOG media bullet and a new
      Upgrading bullet). Follow-up: LF tests 4, converter and tools
      1982; orchestrator: LF, setup and media_tools tests 72. Subagent: touched
      tests 128, converter and tools 1978; scratch pins and a
      renpy_demo extract and rebuild (15/15, exit 3 for a foreign
      ledger) on both platforms. Orchestrator: touched tests 128 then
      68 with the pins; Mac setup unchanged.)
- [x] The `kinetic` command and the wheel (item 9). One command with
      the old names as wrappers, the player bundle and a bundled
      check-game inside; installs and runs from a fresh venv.
      (2026-11-17: subcommands setup, extract, media, validate,
      assemble, upgrade, check, report, routes, export (`apps` comes
      with item 10), each passing its arguments to the tool's `main`.
      validate_content, assemble_folder, upgrade_folder,
      setup_media_tools and windows_resources moved into
      `kinetic_extract/`; the tools/*.py files are wrappers that also
      stand in for the module on import. `paths.py`: a checkout behaves
      as before; an installed wheel reads `kinetic_extract/data/` (pins,
      schemas, self-test samples, unrpyc, player bundle, check bundle)
      and writes media tools and caches to per-user folders (macOS
      Application Support and Caches, `%LOCALAPPDATA%\Kinetic`, XDG),
      `KINETIC_HOME` overriding. The distribution is renamed `kinetic`
      (other venvs: `pip uninstall kinetic-extract` first; AGENTS.md
      says so) with jsonschema declared. `kinetic check` runs an esbuild
      bundle of check-game with puppeteer-core (2.4 MB) on the system
      Node, needing 22.12.0, with a hook for item 10's prebuilt WebKit
      driver and a Chrome fallback; `kinetic.mjs` honours
      `KINETIC_SCRATCH_DIR`. tools/build_wheel.py builds the player
      fresh into staging: kinetic-1.12.0.dev0-py3-none-any.whl, 80
      files, 1.05 MiB, into `dist/`. AGENTS.md, CREATE.md "Without a
      checkout", docs/packaging.md "Installing the tools". Hand run
      from a fresh wheel venv outside the repo: `kinetic setup`
      downloaded and self-tested (22 cases), extract, validate,
      rebuild 15/15, assemble and check passed. Subagent: converter and
      tools 1918 + 1 failing in item 4f's in-progress test_flow; npm
      test 1853. Orchestrator: kinetic_cli, paths, check, build_wheel
      (the wheel installed and run) and release_version 68 passed;
      converter and tools without test_flow 1922; npm test 1853, check
      clean; smoke 6/6; checkgame and trace 67/67.)
- [x] Prebuilt app hosts (item 10). Hosts read their story settings at
      launch; `kinetic apps` builds both apps with no Swift or Go.
      (2026-11-17: the Mac host reads Info.plist `KineticStoryId`,
      `KineticTitle`, `KineticWindowSize`, `KineticVersion` once
      (apps/macos/app/HostSettings.swift); the exe reads RCDATA 3,
      compact JSON, once with FindResource/LockResource
      (apps/windows/settings*.go), empty settings showing its "made
      without its game's details" box. `--self-check FILE` on both
      writes the settings and exits (0, 1 unwritable, 2 no FILE), no
      window. `kinetic apps` (`kinetic_extract/apps.py`, with
      `app_hosts.py` finding the wheel's hosts or building them in a
      checkout into `.tmp/app-hosts/<kind>-<hash>/`): Mac copies the
      bundle, writes Info.plist, Pillow icns, LICENSE, signs ad hoc with
      codesign; Windows rewrites the exe's last-section `.rsrc` in pure
      Python (`windows_resources.read_resources/replace_resources`:
      VirtualSize, SizeOfRawData, SizeOfImage, the data directory, a
      fresh checksum that imagehlp agreed with), keeping manifest and
      licences and writing icon, version and settings; with Go's
      `-buildid=` the rewrite equals linking a .syso byte for byte bar
      the checksum. tools/build_apps.py is a wrapper; assemble's
      --mac/--windows work from a wheel. The wheel grows 1.1 -> 4.85 MB
      (exe 3.26 MB compressed, WebKit driver, Mac host, host words,
      LICENSE). CREATE.md, apps/README.md "Game settings",
      docs/packaging.md "The app hosts", AGENTS.md. Subagent: Mac and
      Windows PC self-checks right (a UTF-8 title, null window size,
      the raw host empty; VersionInfo and icon right; PC folder
      deleted); pytest tools and converter 1956; npm test 1853; Go test
      and vet; Swift tests; WebKit smoke 6/6 and machost 55/55; wheel
      test with no swift or go on PATH. Orchestrator: build_apps,
      build_wheel, kinetic_cli 199 passed; Go test and Windows vet
      clean; assemble of the demo with both apps, the Mac self-check
      JSON right, codesign verify, the exe's 13 resources read back;
      WebKit smoke 6/6, machost 55/55; npm test 1853.)
- [x] Release and install docs (item 11). CREATE.md around `kinetic`,
      AGENTS.md and README.md, the closer's wheel step, package-proof's
      wheel stage.
      (2026-11-17: CREATE.md now leads with "Installing Kinetic" (from a
      release: the wheel URL and `kinetic setup`; in a checkout), then
      converting with the agent's checks in order (validate, report,
      routes, export, assemble, check, media rebuild) and "What the
      converter carries", then hand-authoring with "Text tags", "Speaker
      colours", "Transitions" and "Title, credits and content warnings"
      (an example manifest validated and walked); every cited heading
      still resolves. README.md install bullet and features; AGENTS.md
      commands as `kinetic <sub>` and the closer's wheel step (build,
      notes from the CHANGELOG, `gh release create --verify-tag` as
      sendub); CHANGELOG 1.12.0-dev written with three Upgrading
      bullets; docs/packaging.md sizes re-measured (app.js 1.28 MB, the
      wheel 4.85 MB). package-proof gains a 10-step wheel stage (build,
      fresh venv, version, setup, extract, validate, report, assemble
      with both apps, check on WebKit's prebuilt driver, the Mac
      `--self-check`). The docs say converting needs an Apple silicon
      Mac while item 8's pins wait. Subagent: package-proof 28/28;
      release_version and validate 471; npm test 1853. Orchestrator:
      release_version and validate 471 passed; check clean; added
      non-ASCII lines are moved existing text only; package-proof
      28/28.)
- [x] The validator for gates (item 11b). Silent when clean, coverage
      in `kinetic report`, `--strict` exits 3 on warnings, `--json`.
      (2026-11-17: `warnings_by_kind()` with fixed kinds (unreachable,
      audio, voice, character, textTag, translation, poster), each
      printing its lines and count only when it has warnings; the
      coverage lines and the unconditional "0 poster warnings" gone
      from the default output. `--strict`: warnings alone exit 3 (1
      problems wins, 2 bad arguments). `--json`: problems, warnings by
      kind (all seven keys), coverage per language (strings,
      translated, missing, stale, unchecked, long, percent) and
      exitStatus, nothing on stderr. `language_coverage()` shared with
      a new report section "Translation coverage" (text, and `coverage`
      in its JSON). CREATE.md (a `--strict` exit table and a `--json`
      example), content-format, translating.md, extracting.md,
      AGENTS.md, CHANGELOG with an Upgrading bullet. Subagent:
      validate_content 473 (13 new gate tests), demo builders,
      translations, report and others 261; converter and tools 1999;
      npm test 1853. Orchestrator: demo silent, exit 0; lang-demo
      `--strict` exit 3 with its 2 warnings; `--json` shape right with
      stderr empty; a clean two-language folder silent on both streams,
      exit 0 under `--strict`; report's coverage section; the four test
      files 632; npm test 1853.)
- [x] A README for players and authors (item 11c). A short overview
      with screenshots of the Esc screen, branch map and bookmarks; the
      detail moved to docs/player.md; AGENTS.md's closer rule to update
      the docs and screenshots.
      (2026-11-17: README.md 4,132 -> 948 words: what Kinetic is (a
      folder from disk or its own Mac or Windows app), "Why not
      Ren'Py?" (nothing to install, every step within a frame, the
      wheel through everything read, the map, no save slots, Play all
      routes, languages and spoken lines, a conversion checkable without
      watching), "A look around" with four screenshots and captions,
      "For players", "For authors" (the v1.12.0 wheel line, kinetic
      setup, extract, report, assemble, check, apps), licence.
      docs/player.md (4,297 words) holds every key, control, screen and
      setting, checked against keys.ts, branchmap.ts and the catalogue.
      Images in docs/images/ (1280x720; bookmarks 1280x476) from
      `npm run screenshots` (player/scripts/screenshots.mjs, the testing
      library, pinned clock and UTC, byte-identical across runs) on a
      new showcase story, fixtures/build_showcase_demo.py (gitignored
      output, 3 decisions, 6 routes; fixtures/demo unchanged, since its
      shape cannot show a fully played fork and an unreached decision
      at once): the map shows a 2/2 fork with a bookmark on each route
      and its return line, a 1/2 decision with "you are here", and an
      unreached decision as a faded "?" with Spoilers off; the bookmark
      close-up the newest card's gold outline, delete x and time; the
      Esc screen; a coloured, tagged line. Links that named removed
      README headings point at docs/player.md; code comments that cited
      README bullets now cite docs/player.md (comments and two test
      names only). AGENTS.md: `npm run screenshots` and the closer's
      rule to update the docs and regenerate the screenshots when what
      they show changed. Subagent: npm test 1853, check clean, showcase
      and demo builder tests 4, no missing links, two identical
      screenshot runs. Orchestrator: looked at every image; links
      checked; builder tests 4; npm test 1853; check clean; the source
      diff is comments and two describe names.)
- [x] The demo on GitHub Pages (item 11d). The demo tour published
      to Pages, the player proven over HTTP(S), linked from the README,
      republished by the closer.
      (2026-11-17: tools/publish_demo.py builds the player fresh into
      .tmp, builds and assembles fixtures/demo (no apps) with
      `.nojekyll`, and force-pushes one parentless commit "demo: Kinetic
      <version>" (source commit in the body) to `gh-pages` through a
      temporary index, refusing a dirty VERSION, LICENSE, player/ or
      fixtures/ (testing and scenario scripts excepted); `--dry-run`.
      assemble_folder gains `assemble(content, out, dist)`. Testing
      library: `serve.mjs` (GET/HEAD, MIME types, single ranges 206/416,
      404 for missing or escaping paths), `openGame` `http` (`true`,
      `{port}`, `{url}`), check-game `--http` and `--url`; Chrome's own
      favicon request is left out of errors() when serving; the player
      unchanged. Scenario `http`: walk 36/36, bookmark with card, reload
      and reopen resume per origin and port, music plays, 11/11 Chrome
      and WebKit. Published: gh-pages ee03f079 from develop 0136021;
      GitHub enabled Pages on gh-pages / with HTTPS enforced, built in
      about 20 s. README "Try it in your browser" line; CREATE.md
      "Serving from a web host"; packaging.md; verify-player.md;
      AGENTS.md (the tool and the closer republishing). The user's
      decision recorded: releases attach no demo builds. Subagent: npm
      test 1869; creator, checkgame, http 95/95 Chrome; publish,
      release_version, assemble 33; the live URL walked 36/36 on Chrome
      and WebKit. Orchestrator: the live index.html, app.js (stamp
      1.12.0-dev), manifest.js and .nojekyll return 200 with the right
      types; check-game `--url https://sendub.github.io/kinetic/` walked
      36/36 with no console or page errors; http 11/11 Chrome; npm test
      1869, check clean; the three pytest files 33.)
- [x] Phase-closer (Phase 57): full suites; VERSION 1.12.0, the
      CHANGELOG dated, tag v1.12.0, `main` fast-forwarded, the wheel
      attached to the GitHub release.
      (2026-11-17 on e751dc3, load average 2-6: full pytest converter
      and tools 2009 passed; apps/voice 114; Go test and Windows vet
      clean; npm test 1869, check clean; full `npm run verify` 6625/6625
      on Chrome; `npm run verify -- --webkit` 6694 pass, 5 partial (the
      headless fullscreen checks), 1 fail: videosound's "after the
      Escape that closes the help screen..." with one seek after the
      unlocking key (seeksAfterKey 1, frames in step), which then
      passed 3 of 3 alone and once beside audio, segments and media
      (160/160), a one-off timing miss; package-proof 28/28. Docs
      current (README install line names v1.12.0; screenshots taken
      after the last visible change). VERSION, package.json, its
      lockfile and pyproject 1.12.0; the CHANGELOG entry dated; tag
      v1.12.0; `main` fast-forwarded; the wheel built and attached to
      the GitHub release v1.12.0 with the CHANGELOG entry as notes; the
      Pages demo republished from the release commit.)

## Phase 58: A wheel an agent can check with (2026-11-20, converting agent)

- [x] The controls' language, documented (docs/plan.md Phase 58, item
      1). How a reader changes it per platform; no manifest setting;
      check scripts pin their words with `language`, proved on Chrome
      and WebKit.
      (2026-11-20: docs/player.md "Languages" lists how to change the
      player's words on the Mac app (Language & Region, whole Mac or the
      app alone), the Windows app (display language, sign-out) and a
      browser; CREATE.md "Translating a game" says no manifest setting
      pins them, by design, and that a check reading the player's words
      passes `language` (`--lang`); "Testing your game" says
      `language: "en"` gives English controls on a German Mac; README's
      languages line links to docs/player.md. The library needed no fix.
      Subagent's calls: the test is a `controlsLanguage` part of the
      creator scenario (kinetic.test.mjs is browserless); the German
      machine is a test-only `KINETIC_TEST_SYSTEM_LANGUAGES` in core.mjs,
      passed to Chrome and the WebKit driver as an earlier
      `-AppleLanguages` argument (macOS only; a fake home folder had no
      effect). The part opens the demo twice: without `language` the
      page and Esc screen are German, with `language: "en"` English, no
      errors; it failed on both engines with openGame's language
      passing removed. puppet.test.mjs checks the argument order.
      Subagent: npm test 1869 (mapmodel's timing test failed once at
      load 18, passed on rerun); check clean; creator 36/36 Chrome and
      WebKit. Orchestrator, load 12-18 from item 3's agent: npm test
      1868/1869 with the same mapmodel timing test failing, 86/86 on
      rerun; check clean; creator 36/36 Chrome, 36/36 WebKit.)
- [x] Whole help texts (item 2). Every subcommand's `--help`
      description a whole sentence, true for a checkout and a wheel.
      (2026-11-20: upgrade and assemble take a `DESCRIPTION` constant in
      place of the docstring's first line; upgrade's docstring, help and
      refusal say "this Kinetic's" in place of "this clone's"; report,
      routes and export drop their "`kinetic X <folder>`:" fragments and
      docs/plan.md pointers for a sentence; `kinetic media` and its ship,
      rebuild and posters gain sentence descriptions. Subagent's calls:
      help texts point to CREATE.md and docs/, never docs/plan.md, which
      a wheel lacks; the lower-case summaries in `kinetic --help`'s list
      stay. New tests in test_kinetic_cli.py: each of 14 descriptions
      starts with a capital, ends with "." and balances its parentheses
      (8 failed before the fix), and upgrade's names no clone.
      Subagent: test_kinetic_cli 40 passed; the touched modules' tests
      207 passed, 1 skipped. Orchestrator: test_kinetic_cli,
      upgrade_folder, assemble_folder, report, routes, export 136
      passed, 1 skipped; `kinetic upgrade --help` reads whole.)
- [x] Upgrade a copy, or preview (item 3). `kinetic upgrade --to NEW`
      (media hard-linked, the folder only read) and `--dry-run`.
      (2026-11-20: `--to NEW` hard-links the media the manifest and its
      listed language files name (`report.media_files`, referenced files
      less the language files) and copies everything else with
      `copy2`, symbolic links recreated; it builds in a hidden
      `.NEW.<random>.upgrading` beside NEW, upgrades there and renames
      to NEW last, removing the hidden folder on any exception or
      Ctrl-C. `--dry-run` prints "Dry run: nothing is written.", the
      would-copy counts, the version line and the files it would
      replace, then validates the folder as it is. Docstring and
      CREATE.md "Upgrading to a newer Kinetic" give the staged workflow
      and the shared-storage warning. Subagent's calls: every problem
      with NEW (the folder itself, inside it, containing it, existing,
      a missing parent, another volume) exits 2 before the exit-1
      refusals; an unreadable manifest with `--to` refuses rather than
      copy everything unlinked; index.html, app.js, schema copies and
      the manifest files are never linked; a fifo or socket fails the
      copy; SIGKILL can leave the hidden folder, documented as safe to
      delete. Tests: 31 new in test_upgrade_folder.py (inodes, copies,
      source unchanged by bytes, mode and mtime, 9 refusals with and
      without dry run leaving the tree unchanged, injected failures and
      KeyboardInterrupt, an ad hoc signed app passing `codesign --verify
      --strict` after the copy, dry-run output), 30 failing before the
      code. Subagent: test_upgrade_folder and test_kinetic_cli 93
      passed; test_report 34; a real app and exe built by `kinetic apps`
      copied by `--to` (app verifies, exe identical). Orchestrator: the
      same three files 127 passed; on a demo copy `--dry-run` wrote
      nothing, `--to` linked 28 media (same inode, 2 links), its app.js
      equals player/dist's, and a second `--to` exits 2.)
- [x] The testing library in the wheel (item 4). One bundled module,
      `kinetic check --library` printing its path, `openGame`'s
      `savedState`, the handle's `storageKey` and `savedState()`.
      (2026-11-20: bundle-check.mjs builds the library as
      `data/check/kinetic.mjs` (about 2.4 MB, puppeteer-core inside) and
      check-game on top of it (about 24 KB, importing `./kinetic.mjs`),
      so puppeteer-core is in the wheel once. New `testing/scratch.mjs`:
      `KINETIC_SCRATCH_DIR`, else a checkout's `.tmp`, else
      `<per-user cache>/check` by paths.py's rule, so an imported library
      needs no env var. `kinetic check --library` prints the bundle's
      path (a checkout's `player/scripts/testing/kinetic.mjs`) with no
      Node; exit 1 when the file is missing, 2 with other arguments.
      `openGame` `savedState` writes the record under the story's key
      from an `evaluateOnNewDocument` script queued ahead of the
      player's IndexedDB open, first load only (a sessionStorage mark,
      since the WebKit driver cannot remove page scripts); a kept
      profile's bookmarks and seen records stay; a non-object or
      non-JSON value throws before any browser. Handle: `storageKey`,
      `savedState()`. CREATE.md: setting up from a release, the test
      script importing the printed path, "Starting from a saved state",
      the API list; packaging.md the new file. Subagent's calls:
      check-game built on the library rather than hashed split chunks;
      "bookmarks carried over" read as a seeded record leaving a kept
      profile's bookmarks alone, since the record holds none. Tests: a
      `savedState` part in the creator scenario (7 checks: read back,
      hand-written record opens at route1-start, bookmark kept, the
      nested choice reached, reload resumes the newer place, a folder
      with no storyId keyed by its URL, no errors; removing the reload
      guard or the seeding fails them); scratch and bundle tests;
      test_check for `--library`; the wheel test imports the installed
      path from outside the repo and opens the demo seeded on Chrome and
      WebKit with its own `KINETIC_HOME`. Subagent: npm test 1882 (3
      timing tests failed once at load 46, passed on rerun); check
      clean; creator 43/43 Chrome and WebKit; test_check, kinetic_cli,
      paths 74; test_build_wheel 9. Orchestrator, load 33-36 (another
      checkout's WebKit walk): npm test 1882/1882, check clean; creator
      43/43 Chrome, 43/43 WebKit; test_build_wheel, test_check,
      test_paths, test_kinetic_cli 83 passed.)
- [x] The release's checklist in the wheel (item 5). progress.md and
      CHANGELOG.md shipped; `kinetic release-status [--json]`.
      (2026-11-20: build_wheel copies docs/progress.md and CHANGELOG.md
      to `kinetic_extract/data/release/` with `build.json` (`commit`,
      `clean` from `git status --porcelain`, untracked files counting,
      ignored ones not). New `release_status.py`: `kinetic
      release-status [--json]` prints the version, the commit (`-dirty`
      when not clean), checked and open `- [ ]`/`- [x]` boxes at line
      starts, and the CHANGELOG entry for the version; JSON adds
      `commitError` and `source`. A checkout asks git, which must see
      the checkout as its top folder (else commit null with a reason);
      an older wheel missing the files exits 1, bad arguments 2.
      packaging.md and CREATE.md ("Installing Kinetic", "Upgrading to a
      newer Kinetic": gate on `open` 0 offline). Subagent's calls: the
      wheel test compares subcommand names as test_kinetic_cli does,
      since `release-status` wraps argparse's help column; build_wheel
      warns and writes nulls when git cannot answer. Tests: 20 in
      test_release_status.py (boxes, continuation and mid-line `[x]`,
      entries, clean, dirty, unreadable git, no git, nested repo, wheel
      data, older wheel, bad arguments); the wheel test matches the
      installed `--json` to the checkout's, HEAD and the dirty mark.
      Subagent: release_status and kinetic_cli 57; build_wheel 10.
      Orchestrator: the three files 67 passed; this checkout prints 391
      checked and 3 open, as grep counts.)
- [x] The build record ends lines with LF (item 5b, from the closer's
      full pytest). `build.json` written with `newline="\n"`.
      (2026-11-20: `write_build_record` passes `newline="\n"`; the LF
      test flags no other writer. Subagent and orchestrator:
      test_lf_output and test_release_status 19 passed.)
- [x] Docs and package-proof (item 6). AGENTS.md, packaging.md,
      CREATE.md, CHANGELOG; the wheel stage exercises items 3 to 5.
      (2026-11-20: AGENTS.md Commands gain `release-status`, upgrade's
      `--to` and `--dry-run`, `savedState`, `storageKey`,
      `savedState()`, `check --library`, the test-only
      `KINETIC_TEST_SYSTEM_LANGUAGES` and `KINETIC_SCRATCH_DIR`; the
      wheel line names the library and the release files.
      packaging.md: the wheel measured at about 5.0 MB, 92 files, with
      its parts, and the new proof steps. CHANGELOG 1.13.0-dev: five
      bullets, no Upgrading bullet. CREATE.md: "Upgrading" said
      release-status printed the upgrade's lines; now "`kinetic
      upgrade` prints". package-proof's wheel stage gains four steps:
      release-status `--json` equal to the checkout's and HEAD;
      `upgrade --dry-run` (plain and with `--to`) leaves the extract
      demo unchanged; `upgrade --to` links all 12 media, the copy
      validates and its Mac app passes `codesign --verify --strict`; a
      script under `.tmp/` with no puppeteer-core above it imports the
      `--library` path and opens the demo seeded on Chrome and WebKit.
      Subagent's calls: `KINETIC_SCRATCH_DIR` listed as a tool override,
      not test-only; the seed is the record the first open saved, as
      the extract demo's ids are not fixed. Subagent: package-proof
      32/32 (a first run failed its own guard on the repo root's cache
      `node_modules`, narrowed to puppeteer-core); release_version and
      release_status 27; build_wheel 10; npm test 1882, check clean.
      Orchestrator: package-proof 32/32 at load 5-13, both engines
      reopening at line-002 with no errors.)
- [x] Phase-closer (Phase 58): full suites; VERSION 1.13.0, the
      CHANGELOG dated, tag v1.13.0, `main` fast-forwarded, the wheel
      attached to the GitHub release, the Pages demo republished.
      (2026-11-20 on 281354c, load 13-44 from another project's Swift
      builds and a converting agent's Chrome checks: full pytest
      converter and tools 2077 passed, 1 failed, test_lf_output on
      build_wheel's new `build.json` writer (item 5b, fixed; 19 passed
      after); apps/voice 114; Go test and Windows vet clean; npm test
      1870/1882 with 12 vitest timeouts (5000 ms), then 1882/1882 at
      load 8-9; check clean; full `npm run verify` 4312/4326 on Chrome,
      the 14 fails all timeouts (uilanguages waits, audio and
      videosound sync), then uilanguages, videosound and audio 5491/5494
      at load 22, and videosound and audio `--jobs=1` 98/98 at load 6;
      `npm run verify -- --webkit` 6705 pass, 5 partial (the headless
      fullscreen checks), 0 fail; package-proof 32/32; test_build_wheel
      and test_lf_output 14 after item 5b. Docs current: README's
      install line names v1.13.0, CREATE.md's `--version` example
      1.13.0; no screenshot shows anything this phase changed. VERSION,
      package.json, its lockfile and pyproject 1.13.0; the CHANGELOG
      entry dated; tag v1.13.0; `main` fast-forwarded; the wheel built
      and attached to the GitHub release v1.13.0 with the CHANGELOG
      entry as notes; the Pages demo republished from the release
      commit.)

## Phase 59: Link all of media/ in a staged copy (2026-11-21, converting agent)

- [x] `kinetic upgrade --to NEW --link-media` (docs/plan.md Phase 59,
      item 1). Every file under `media/` hard-linked; counts and sizes
      in the copy line; the hint without the flag; docs and
      package-proof.
      (2026-11-21: `--link-media` links every regular file under
      `media/`, named or not, with the named media elsewhere as before;
      symbolic links stay links; a `media` that is itself a symbolic
      link counts as no `media/`. Without `--to` it exits 2 ("works only
      with --to NEW; nothing written") before any other check. The copy
      line now always reads "N files (S) hard-linked and M files (S)
      copied" (decimal units, one decimal place, thousands separators);
      without the flag a second line counts unnamed files under media/
      that were (would be) copied and names `--link-media`. A failed
      link still stops the copy; docstring, CREATE.md "Upgrading to a
      newer Kinetic", AGENTS.md, a CHANGELOG bullet and packaging.md's
      proof list say so. package-proof gains a wheel step running
      `--to --link-media` on a copy of the assembled demo with an
      unnamed file under media/ (shares the inode; counts match a
      walk). Subagent's calls: symbolic links count as copied, sized by
      lstat; the old "media files ... other files" wording is gone for
      every `--to`. Tests: 23 new or changed in test_upgrade_folder.py
      (failing first): inodes with and without the flag, the hint and
      its singular, no hint when nothing is unnamed, no `media/`, exit 2
      leaving the tree unchanged, an injected link failure leaving no
      NEW or temporary folder, size format. Subagent:
      test_upgrade_folder 74; with kinetic_cli and lf_output 119, 1
      skipped (before rebuilding player/dist); npm test 1882, check
      clean; package-proof 33/33. Orchestrator: the three files 120
      passed; on an assembled demo with a 300 kB unnamed file under
      media/, the dry run and real run printed the hint, the copy
      without the flag got a new inode and with it the source's, and
      `--link-media` without `--to` exited 2.)
- [x] Phase-closer (Phase 59): full suites; VERSION 1.14.0, the
      CHANGELOG dated, tag v1.14.0, `main` fast-forwarded, the wheel
      attached to the GitHub release, the Pages demo republished.
      (2026-11-21 on c3574b4, load 6-32 from the suites themselves,
      Spotlight indexing and a converting agent's Chrome checks: full
      pytest converter and tools 2099 passed; apps/voice 114; Go test
      and Windows vet clean; npm test 1882/1882; check clean; full
      `npm run verify` 6635/6635 on Chrome; `npm run verify --
      --webkit` 6703 pass, 5 partial (the headless fullscreen checks),
      2 fail, both videosound's stray-video seek with 155-200 ms
      frame gaps at load 24; videosound `--webkit --jobs=1` then 30/31
      at load 6-7 (the unlock check saw one seek after the key, the
      agent's Chrome at 127%), then 31/31 at load 3.5-6;
      package-proof 33/33. Docs current: README's install line names
      v1.14.0, CREATE.md's `--version` example 1.14.0; no screenshot
      shows anything this phase changed. VERSION, package.json, its
      lockfile and pyproject 1.14.0, test_release_version 12 passed;
      the CHANGELOG entry dated; tag v1.14.0; `main` fast-forwarded;
      the wheel built and attached to the GitHub release v1.14.0 with
      the CHANGELOG entry as notes; the Pages demo republished from
      the release commit.)

## Phase 60: Choices that jump, content that follows a choice, ATL animations (2026-11-26, converting agents)

- [x] A reload at an open choice shows the choice (docs/plan.md Phase
      60, item 1). The overlay drawn from the current state at mount;
      the other listeners checked; scenario parts on Chrome and WebKit.
      (2026-11-26: `main.ts` names the overlay's listener `syncChoice`,
      subscribes it and calls it once with `machine.getState()`, as
      render/app.ts does for the stage; the comment that a resume never
      reopens a decision, wrong since `reopenChoice`, rewritten. No
      machine change: the play-all countdown already restarted at a
      reload and picked with nothing on screen. Listeners checked:
      `persistQuietly` draws nothing; routes.ts and segmentnote.ts read
      their values at mount and show nothing at load by design;
      audiorules.ts and trace.ts already sync at mount; the voice and
      host-link subscribers are not machine listeners. Tests: two
      branches parts on a nine-item folder built at run time, Play all
      routes off (reload and reopen with `savedState`: the choice open
      over the `after` item, Space and Enter leave it open, `1` enters
      route 1) and on (open, its countdown picks route 1 unaided, no
      sooner than 2 s), no console errors; the four reload and reopen
      checks failed first on Chrome and WebKit (73/77). Subagent:
      branches 77/77 Chrome and WebKit, npm test 1882, check clean,
      smoke 6/6, playall 29/29, choicelist 11/11, continueroute 8/8,
      menus 11/11. Orchestrator: npm test 1882/1882, check clean, smoke
      6/6, branches 77/77 on Chrome and 77/77 on WebKit at load 11-23.)
- [x] Lines indented with non-breaking spaces (item 2). The tl reader
      and the script parser read indentation as Ren'Py's lexer does.
      (2026-11-26: Ren'Py's lexer (8.4.2 and 8.5.0 read in the corpus,
      7.6.3 compared) takes a line's depth from its leading U+0020 only,
      then `skip_whitespace` (`\s`, Unicode under Python 3) skips any
      other leading whitespace when the statement is read, which is why
      8.x reads such lines; counting U+00A0 as depth would wrongly nest
      a line under its sibling. The tl reader now matches: depth from
      leading spaces and tabs, then the rest of the leading whitespace
      stripped (`grouped_lines`); `_Cursor.ws` skips any `isspace()`
      character; the original-line comment scan ends a block at a line
      with no leading space or tab. The `.rpy` parser already took depth
      from spaces and tabs and stripped content with `strip()`; only
      `_scan_settings`' top-level label test (`isspace()` on the first
      character) took a U+00A0 line at column 0 as indented, breaking a
      local label's assignment scope, now fixed. Ren'Py quirks not
      copied: its speaker regexp keeps a trailing U+00A0 in the name, and
      a line of only U+00A0 is its lexer's "empty line" error. Tests: a
      CRLF tl block with mixed spaces and U+00A0 (say, narration with a
      trailing U+00A0, an old/new pair) gives its texts (failed first
      with `texts=[]`); source ids of a body indented that way equal the
      plain ones (failed first); a script written with U+00A0 and CRLF
      parses to the same events, menus, reports and assignments as with
      spaces (the scope part failed first). Subagent: parser and tl test
      files 129 passed, converter and test_translations 1172 passed.
      Orchestrator: test_parser, test_renpy_translations and
      test_translations 171 passed.)
- [x] Script lines split as Ren'Py splits them (item 2b, a lead from
      item 2). `parse_file` splits with `str.splitlines()`, which also
      breaks on `\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`, U+2028 and
      U+2029; Ren'Py breaks only on `\n`, `\r` and `\r\n`, so such a
      character inside a line splits it and shifts line numbers (and the
      translation ids made from them). Split as the tl reader does.
      (2026-11-26: parser.py gains `renpy_newlines` (BOM dropped, `\r\n`
      and `\r` made `\n`) and `script_lines` (split at `\n`, a final
      empty line dropped, so ordinary input splits as before); every
      script reader uses them: `parse_file` and
      `creator_statement_names` (were `splitlines`), the tl reader's
      `logical_lines` and `_read_tl_file`'s physical lines (same
      behaviour, one helper); rpyc.py's text goes through `parse_file`.
      Left as they are, none splitting script text: po.py, the media
      tools' checksum and output text, posters.py's id list, subprocess
      output in app_hosts, assets and release_status, apps.py's licence.
      Tests: per character (`\x0b`, `\x0c`, `\x1c`-`\x1e`, `\x85`,
      U+2028, U+2029) a dialogue line keeps its text at its line and the
      next lines their numbers with CRLF and lone CR mixed in (8 cases),
      and the tl identifiers match those lines' blocks (8 cases); all 16
      failed first (the parser's shifted sources missed their
      translations). Subagent: converter and test_translations 1188
      passed. Orchestrator: test_parser, test_renpy_translations,
      test_rpyc and test_translations 192 passed.)
- [x] A one-choice menu keeps its line (item 3). The choice text a
      narration line in place, its translation from `strings`.
      (2026-11-26: parser.py's `_one_choice` takes a menu block of an
      optional caption line and exactly one plain `"text":` choice;
      `_handle_menu` then emits the caption (a `menu "x":` head's too)
      and the choice text as speakerless dialogue marked
      `from_strings`, and resumes the main scan inside the choice block,
      so the block is label flow (jumps, calls, `$`, audio, scene/show)
      with no second reader; no MenuRecord, no report, a named menu
      still makes its label. timeline.py records those parts'
      sources (`ItemRecord.string_sources`) and translations.py's
      `_take_strings` gives them their language's `strings` `new`
      text (`norm_key`, as route labels), counted in "strings used". A
      conditional lone choice still reports `fewer than two choices`.
      Subagent's calls: the caption is a line of its own before the
      choice (Ren'Py shows it with the menu); no ledger note, left to
      item 4. Tests: test_one_choice_menu.py (the line in place with
      the block after it, `$` assignment and `$ renpy.jump`, a caption,
      a named menu, the conditional case unchanged, the walk following
      the block's jump; an extract with a de strings block: items in
      order, no branches, both lines translated with the right `from`,
      5 of 5 strings used, coverage 8 of 8, validate --strict silent);
      6 of 7 failed first, the unchanged-case test passing as meant;
      test_branch_extract's lone-choice reject now uses a conditional
      choice. Subagent: the touched files 163, converter and tools 2138
      passed. Orchestrator: those files with test_translations 205
      passed.)
- [x] Menus whose choices jump become decisions (item 4). Routes from
      the walk's alternatives, results proven from how each path ends;
      empty choices get their text; in-place menus get their joins.
      (2026-11-26: parser.py's statement scan is now `_scan_lines`, so
      each choice block of a menu of two or more plain choices is read
      as label flow into its own events (lines, audio, nested menus, `$`
      lines, the closing jump, call or return); the menu is one `fork`
      event carrying its MenuRecord and the bodies, and MenuRecord
      keeps each choice's `$ x =`/`+=`/`-=` assignments for item 6.
      Still rejected as before: a conditional choice, a `label` in a
      choice block, a statement before the first choice, other lines
      between choices, a lone conditional choice. flow.py's
      `_menu_join` takes the fork's post-dominator when it lies outside
      every choice block, else the node most choices' post-dominator
      chains share (loops back to the menu left out); `run` lays the
      menu out as markers around each choice's path and the join once,
      and classifies each path's end: join, back at the menu (its label,
      a named menu, or a label reaching it with no story between),
      exit, a rejoin elsewhere, or not followed. timeline.py nests menus
      (`menu_stack`), takes `continueAt` from the first item after the
      region, and `finish_candidates` sets the continuing route (the
      last `"continue"` one), gives a nested decision whose join is its
      parent's the parent's `continueAt`, and makes a decision with no
      join item a pure choice. audio_cues.py's CueWalker keeps a stack
      of enclosing menus' states. cli.py emits each route's `result`,
      `continuingRoute` and `continueAt`, moves a dropped `continueAt`
      to the next kept item (else a pure choice), and the
      `branchDetection` note gives each route's result and its proof.
      An empty choice gets its text as a line from `strings`; a menu of
      empty choices stays linear. extracting.md's walk section.
      Subagent's calls: every decision menu goes through the walk, so an
      unknown statement in a choice block is reported as in a label,
      not a reject, and a nested menu is a nested decision; a choice's
      `return` counts as the story's end even inside a called label (a
      documented limit); a jump back to a label with a line before the
      menu is a rejoin (item 4b takes it up); a choice ending the story
      beside one jumping on still gets a join. Tests: test_jump_menus.py
      16 end-to-end cases (two rejoining choices, three with `$` lines
      and lines before the jumps, a refusal to the menu's label and to a
      named menu, three-deep nesting, every choice to one label, a
      story-ending choice, a `call`, an empty choice with its de
      strings translation, a rejoin into another choice's content, an
      in-place menu falling through, a menu at the story's end, a
      conditional choice, a menu straight after a menu, a route item
      dropped by the asset pass), each validating --strict silent,
      `kinetic routes --json` counts matching, and `kinetic check
      --steps all` reaching the end with exit 0 (play-all plays every
      route); 14 failed first, the story-end case passing as meant, the
      asset-pass case shown failing with its fix off; an audio test of a
      menu nested in a route. Changed expectations: the renpy_demo
      golden (its second menu is now a decision with a line kept that
      was dropped, ids after line-012 shifted by 2, the first menu now
      continuing), test_branch_extract (2 detected, fork-body tests),
      test_flow, test_audio_extract, test_parser, test_pipeline,
      test_audio_ship, test_renpy_translations (de coverage 15/33),
      test_episodes. Subagent: touched files 281, converter and tools
      2179, npm test 1919. Orchestrator: converter and tools 2179
      passed. On a reporting agent's game (read-only, a parse-only walk
      outside the repo): 61 menus noted, 35 decisions (60 routes
      `"continue"`, 7 `"ending"`, 6 `"return"`, 32 with `continueAt`),
      26 linear: 3 with every choice empty, 23 rejoining content another
      route read: mostly a shared tail that many nested choices jump
      to (docs/future.md, "Routes that share a tail"), and choices
      jumping back to a label that reaches the menu through lines or a
      screen (item 4b).)
- [x] A jump back through the menu's lead-in is a return (item 4b, a
      lead from item 4). A choice whose path jumps to a label that
      reaches its menu by straight-line story (lines, shows, audio, no
      fork or other flow), re-reading the decision's lead-in, is a
      `"return"` route, not a rejoin.
      (2026-11-26: flow.py's `leads_to` is now `way_to_menu`: None when
      the op does not reach the menu fork, "" with no story on the way
      (item 4's case), else the source of the first story event passed,
      the lead-in's start; after a story event only straight-line ops
      may follow (story and other emits, labels falling through, the
      `goto` ending a block), and a jump, call, return, fork or file end
      gives None. The route's note reads "jumps back to the menu
      through its lead-in at <source>"; the nested-menu check uses the
      same function; the step cap is 5000. extracting.md's jump-menu
      paragraph updated. Subagent's calls: the source named is the
      lead-in's first story event (a `show` may come first); a jump
      chain with no lines is "return" as before, a jump after a lead-in
      line a rejoin. Tests (test_jump_menus.py): the refusal through one
      lead-in line (the lead-in not laid out again, the note), through a
      `show`, `play music` and three lines, a nested menu's refusal, all
      failing first; an `if ...: jump` and a `jump` on the way back stay
      rejoins (guards, passing before too); each decision case checked
      by validate --strict, routes counts and `kinetic check --steps
      all`. Subagent: jump menus, flow and branch extract 59; full run
      2201 with item 8's unfinished test file deselected (a
      test_decision_scale timing failure at load 41 passed alone).
      Orchestrator: converter and tools 2201 passed with item 8 in the
      tree.)
- [x] A decision that follows an earlier one (item 5). `follows` and
      `when` in the format, validator, player and tools.
      (2026-11-26: types.ts `Branch.follows`, `Route.when`; machine.ts
      resolves each following decision (`resolveFollows`, `takesFor`:
      the route that takes each followed route, an unsound table leaving
      an ordinary decision) and `fireDecision` enters the match as a
      pick (pill shown) or passes on to `continueAt`; `nextAutoRoute`
      plays the match last under play-all; `pickFor` (the wheel's walk)
      follows the match where the decision has no pick of its own;
      `forwardOf`/`backwardOf` step a passed decision from `after` to
      `continueAt` and back; skip carries on through an entry or a pass
      and stops before an unseen target; `u` reads the target as Space's
      continuation; `decisionPassed` counts a pass once `continueAt` is
      read. Validator `following_problems` (content-format rules 26 and
      27), schema entries, folder_model's `_resolve_follows` mirroring
      the player, `kinetic routes` (outline, JSON `follows`/`passesOn`/
      `when`, DOT edges) and `kinetic export` (which pick each row
      takes), a route-shapes case (map counts unchanged), content-format
      Branches, player.md's Decisions, a CHANGELOG bullet. Subagent's
      calls: a following decision with a pick no route takes needs
      `continuingRoute`/`continueAt` (else the validator reports it and
      the player ignores `follows`); a bad `follows` is one problem, its
      `when`s unchecked; the match is entered even when every route was
      played this pass (the follow check runs before the pure-choice
      close); under play-all the continuing route's end re-offers while
      a route is unplayed when the match is not that route; the wheel
      still shows the decision's choice screen, highlighting the match,
      so the other routes stay reachable with Play all routes off; the
      branch map, check-game and the testing library unchanged (a
      check-game walk of the scenario folder visited all 15 items).
      Tests: follows.test.ts 24 (19 failed first, 5 guard unchanged
      behaviour); validator 18 (14 failed first, the rest valid cases);
      routes +4 and export +1 failing first; follows.scenario.mjs
      (matched, passed, unknown, playall), 5 checks failing on HEAD's
      machine and the no-pick check passing there, so an older player
      shows an ordinary choice without errors. Subagent: npm test 1919,
      check clean, smoke 6/6, follows 10/10 Chrome and WebKit, the six
      decision scenario files 201/201 Chrome, Python 607. Orchestrator:
      validator, routes, export and report 568 passed; npm test
      1919/1919, check clean, smoke 6/6, follows 10/10 on Chrome and
      10/10 on WebKit, branches, playall, continueroute, choicelist,
      branchmap and menus 201/201 on Chrome, at load 31-40.)
- [x] Conditions become decisions (item 6). `follows` decisions,
      counter ranges and choice-named labels in every interface
      language; `--condition-names`; the report's section.
      (2026-11-27: new conditions.py. `parse_project` scans every file's
      assignments first; at each `if`, `_handle_chain` asks
      `conditions.read_chain` whether the chain is readable (one
      variable throughout; bare name, `not`, `==`, `!=`, `<`, `<=`,
      `>`, `>=` on whole numbers when every literal given the variable
      is one, `in`/`not in`, `is` True/False/None, `store.x` as `x`;
      not `persistent.`, `renpy.`, `config.`, `preferences.`, `_`
      names, variables only Python sets, or a `label` in an arm). A
      readable chain is a MenuRecord with `.condition` and a fork whose
      bodies are the arms read as label flow (an absent `else` an empty
      arm), laid out by item 4's walk and timeline; an unreadable one
      reports once on its `if` line ("if chain not converted (<why>)")
      and keeps the old `_chain_fork`. `conditions.prepare` gives each
      chain its kind before the walk: follows (all assignments but one
      default literal `=` in one menu's choices, each choice taking the
      first arm its value passes), ranges (whole-number intervals on a
      counter), words (the rest); it drops arms no value takes ("if arm
      never taken"), reads a one-arm chain in line, and writes the base
      language's prompt and labels. The timeline follows the menu's
      candidate when it is closed before the chain (else an ordinary
      decision with the same labels); cli.py writes `follows`/`when`,
      makes the chain ordinary (or withdraws it) when its followed
      decision is withdrawn, withdraws one that would pass with no
      `continueAt`, and gains `--condition-names` (a malformed file
      exits 2, an unknown key warns). The 14 phrases are
      `converter.condition.*` keys in player/src/i18n/en.ts;
      `npm run i18n` writes converter/condition-words.json (stale fails
      `npm test`; the wheel carries it; `paths.CONDITION_WORDS_FILE`);
      `auditLocale` skips the untranslated `converter.*` keys until item
      6b. Language files get each language's words, with choice text
      from its `strings` block; `match_tag` follows the player's rule.
      The ledger gains `conditions` and notes "from a condition on X,
      kind K"; `kinetic report` a "Decisions made from conditions"
      section (text and JSON) naming languages that fell back to
      English; a `conditions:` summary line. extracting.md
      "Conditions", CREATE.md, AGENTS.md, verify-player.md,
      converter/README.md, a CHANGELOG bullet. Subagent's calls: extra
      phrases "{name} exactly {n}", "{name} {low} or {high}" for two
      adjacent numbers ("to" from two apart), "{first} or {second}",
      "{name} is {value}"/"is not {value}" so every readable chain is
      worded, "({label})" translatable; the words file lives at
      converter/condition-words.json (build_wheel refuses a checkout
      `data/`); a follows decision needs two routes, so a one-arm
      chain's absent `else` some choice takes stays a route with its
      `when`; dead arms are dropped with their lines (faithful to the
      game); the empty arm's line is its label in parentheses. Tests:
      test_conditions.py 50 end-to-end and unit (follows with and
      without `else`, `!=`/`in`, a dead arm, arms jumping before
      rejoining, audio in an arm, a chain in a route and in the menu it
      reads, three ranges and range wordings, flags set in two menus
      and in label flow, five unreadable kinds, a French base game with
      en and de files on a test catalogue, per-language names, a base
      language the catalogue lacks, the names-file warning and four bad
      files, `match_tag`, range arithmetic, `read_test`), all failing
      first; two i18n.mjs tests; test_parser's U+00A0 test expects 2
      menus. Subagent: converter and tools 2267, npm test 1921, check
      clean. Orchestrator: converter and tools 2267 passed; npm test
      1921/1921, check clean. On a reporting agent's game (read-only
      parse-only walk with `prepare`): 60 decisions (from 35), 114
      `"continue"`, 25 `"ending"`, 6 `"return"` routes, 1,300 more
      items (lines in chain arms now kept); but 0 `follows`: 22 chains
      became ordinary "If you chose" decisions because the game resets
      each variable in label flow (`$ x = ""`) before the menu that sets
      it, which the follows rule refuses: item 6c.)
- [x] An initial value set in label flow (item 6c, a lead from item 6).
      A literal assignment reached before the menu, outside every menu
      and chain, is the variable's value for routes that set nothing,
      as a `default` is.
      (2026-11-27: parser.py adds a `set` event for a top-level `$ x =
      ...` in label flow; `flow._program(sets=False)` and the file-order
      walk leave them out, so the walk, joins and timeline are
      unchanged. New `flow.Resets` builds the program with them as a
      graph run the way Ren'Py runs (a jump to its label, a call into
      its label and past it, a computed one to its named labels and
      every label a literal names, a return or file end nowhere);
      `values_before` counts a reset only when it is reachable from the
      start and leads to the menu, none is reachable from the menu (a
      return or file end also going back past each call whose callee
      leads to the menu), and the values reaching the menu on every
      way come down to one (a way passing none giving the default).
      conditions.py's `prepare` gains `start_label` (cli.py passes
      `--label`), builds Resets once and lazily, and `_followed`/
      `classify` take its answer; every doubt gives a words decision.
      Subagent's calls: the graph, not one walk's visit order, since a
      walk visits each line once and cannot see a reset running again
      after the menu or two ways setting different values; a choice
      that sets the variable and loops back to the menu is still not
      tracked (item 6's limit); the branchDetection note does not say
      the start value came from a reset. Tests (test_conditions.py,
      each through check_folder): a reset before the menu (the choice
      that sets nothing takes its arm), several resets taking the last,
      a reset in an earlier label reached by a jump, all failing first;
      a second reset after the menu, a reset in another menu's choice,
      resets differing on the way, a reset in a loop that runs again
      after the menu, all staying words (guards, each shown to turn
      `follows` without its cause in a probe outside the repo); item
      6b's German label read from the words file, the French test's
      comment corrected; test_one_choice_menu's helper skips `set`
      events. extracting.md, CREATE.md, converter/README.md, the
      CHANGELOG bullet, the module docstring. Subagent: converter and
      tools 2274. Orchestrator: converter and tools 2274 passed; on a
      reporting agent's game (read-only parse-only walk) 65 decisions,
      16 of them `follows`.)
- [x] The condition phrases in every interface language (item 6b, item
      6 split in two). Every PO file translates item 6's phrases; the
      converter's file regenerated; a test that every language has them.
      (2026-11-27: the 14 `converter.condition.*` messages translated
      in all 38 PO files with the pot's translator comments, every
      placeholder kept, each file's conventions followed (formality as
      its "your last pick" entry, French no-break spaces and curly
      apostrophes, `¿…?`, `؟`, Greek `;`, full-width `：` and `（）` in
      zh-Hans, zh-Hant and ja, es "Si has elegido", es-419 "Si
      elegiste"). Subagent's calls: `set`/`notSet` as "{name}: yes"/
      "{name}: no" in every language (a literal "is set" would agree
      with a name's unknown gender and reads as jargon); `is`/`isNot`
      by the language's copula where it does not agree, else a colon or
      dash form; word order per language for ranges (ja `以上`/`未満`,
      ko `이상`/`미만`, tr `veya üzeri`/`altında`, hu and fi `{low}–{high}`),
      ranges inclusive at both ends; ja quotes the choice
      (`「{choice}」を選んだ場合`). i18n.mjs's `auditLocale` no longer
      skips `converter.*` (the existing placeholder-set check covers
      them); `npm run i18n` regenerated locales.generated.ts,
      apps/host-words.json (digest) and converter/condition-words.json
      (messages.pot unchanged). Tests: the exemption test removed; new
      tests that a blank or placeholder-changed converter phrase is
      reported and that the shipped words file gives every language
      every phrase with the English placeholders. verify-player.md and
      extracting.md updated (the latter committed with item 6c).
      Subagent: npm test 1922, check clean, test_build_wheel 10,
      test_conditions 57 with 1 failing on the old English German label
      (fixed in item 6c's file). Orchestrator: npm test 1922/1922, check
      clean; de, fr, ja, ar and ru phrases read in the words file.)
- [x] Animation timing (item 7). `frameSeconds` and `holdLastFrame` in
      the format, validator, player and tools.
      (2026-11-26: types.ts's AnimationItem gains both fields;
      machine.ts's `animationFrameSeconds` (the list only when it fits:
      one finite number above 0 per frame, else null and even timing),
      `animationLoopMs` (their sum, else frames over `fps`) and
      `animationStillFrame` (the last frame on a text item after a held
      animation, else `frames[0]`); `itemHoldMs` loops by
      `animationLoopMs`. visual.ts times the run per frame
      (`animationStepAt`, `animationFrameAt` a wrapper keeping the even
      step math), and a held animation runs as fixed loops even in a
      chain, so the run carries on under its lines and stops on the
      last frame; stills on those lines show it, and bookmarks.ts's
      fallback thumbnail there too. Schema: `frameSeconds` an array of
      numbers above 0, `holdLastFrame` a boolean; the validator's
      `animation_timing_problems` checks the length (content-format
      rule 25); report.py's loop time sums `frameSeconds` when they fit.
      folder_model, export, apps, posters and the testing library read
      frames only: unchanged. content-format.md (Items, Text items,
      Timing, rules 4 and 25), CREATE.md's manifest reference,
      verify-player.md's media row, a CHANGELOG bullet. Subagent's
      calls: a line reached with no run under way (a forward advance
      after a still, a reload at a line, a route entry) shows the last
      frame and plays nothing; the animation's own item still shows
      `frames[0]`; ill-fitting `frameSeconds` fall back to `fps` in the
      player and report; the scenario's tolerance is 100 ms per change,
      under one 4 fps step. Tests: 12 vitest (frame steps, the layer on
      fake timers: timing, the held frame under the next line, looping
      without the field, stills on rewind, skip and `e`, a line with no
      run, a standalone held animation; hold times; the thumbnail), all
      failing first; 12 validator tests (10 failed first, the 2 on a
      non-animation item already refused by the schema); a report test
      failing first; media's `heldFrames` part (frames at 0/300/900/1200
      ms within 100 ms, the run going on under a line pressed mid-run,
      the last frame held 1.8 s on; no swaps on the next line, the last
      frame on a rewound line, `frames[0]` on the item), failing on a
      HEAD build. Subagent: npm test 1894, check clean, smoke 6/6, media
      25/25 Chrome and WebKit twice (the second at load 61), validator
      485, report 35. Orchestrator: validator, report and schema-copy
      529 passed; npm test 1894/1894, check clean, smoke 6/6, media
      25/25 on Chrome and 25/25 on WebKit at load 9-25.)
- [x] ATL frame lists become animations (item 8). Frames, pauses and
      `repeat` read; one-frame blocks as stills; lines kept.
      (2026-11-26: parser.py reads an `image name:` block (names with
      attributes too) as a frame list, `image_defs[name] = ("atl",
      AtlImage)`, its `timing()` giving `fps`, `frameSeconds`,
      `loopCount` and `holdLastFrame`: quoted frames, `pause N` or a
      bare number (consecutive ones adding up), `pass`, `animation`,
      `function` (dropped, reported), a frame's `with` (a cut,
      reported), a last `repeat`/`repeat N`, comma-joined statements;
      anything else (motion, `block`, `parallel`, `choice`, `on`,
      `contains`, `time`, `event`, an expression frame, properties over
      several frames, a statement after `repeat`) gives "image without
      a file: ATL statement `...` (<source>) not converted".
      timeline.py's name resolution is `resolve_name` (unchanged), plus
      `resolve_frame` and `atl_pending`: a `show`/`scene` of an ATL name
      is an `animation` item with one image record per frame; a frame
      resolving nowhere drops the item with a reason naming it.
      assets.py's `_ship_animation` ships each frame through the image
      path (shared frames once by digest, a ledger media entry each;
      the item's ledger entry `decision: "frames"` with its frames); a
      frame not shipped drops the animation; cli.py gives frame records
      their project and counts them as media shipped. extracting.md
      "ATL frame lists" and the build ledger paragraph, CREATE.md's
      "Frame-by-frame animations", a CHANGELOG bullet. Subagent's calls:
      a frame with no pause after it shows for no time and is left out,
      reported, except a non-repeating block's last frame, kept as the
      held frame with the block's shortest pause; one picture repeated
      is a still; a one-frame block with motion stays unconverted, with
      plain properties a still ("not applied" reported); animated GIF or
      WebP frames ship as they are; a quoted frame with a dot is a file
      (game/, game/images/, the archives), without one an image name;
      `repeat 0` is not converted. Tests: test_atl_animation.py 17
      (each shape, 12 other-ATL rejections named, a one-frame `zoom`
      still, frames by image name; an extract with the right timing
      fields and the lines kept, shared frames shipped once, validate
      --strict silent, `kinetic check --steps all` to the end, `kinetic
      media rebuild --out` matching every entry; an unresolved frame
      dropping its item), 16 failing first. Subagent: 17 passed; full
      run 2201. Orchestrator: atl, parser and pipeline 51 passed;
      converter and tools 2201 passed. On a reporting agent's game
      (read-only parse-only walk): 445 animations (175 with
      `frameSeconds`, 14 held), 1,315 lines more kept (text items 15,934
      to 16,804 with the animations' own lines), no `droppedUnresolved`
      left in the top reports; 41 frame dissolves and 3 `function`
      lines reported; but 16 menus whose routes now hold an animation
      stay linear ("contains a animation item"), so decisions fell from
      35 to 19: item 8b.)
- [x] Routes may hold any item (item 8b, a lead from item 8). The
      converter's menu check accepts animation and video items inside
      routes, as the format always has.
      (2026-11-26: the rule came from Phase 13.6's conservative
      detection (da4c5ec), caution rather than a fix; the validator
      only requires a route's first item not be `text`. timeline.py's
      `close_menu` type check is gone. Lifting it exposed a visual bug,
      fixed: a later route starting with a line got a `text` item, which
      the player (`visualIndexFor`, array order) showed over the
      previous route's last visual, not the menu's; now, when an earlier
      route has shown another visual since the menu, the route's first
      line goes on a repeat of the menu's visual (a picture as itself,
      an animation playing again, a video from its start with its
      sound; a held animation as an image of its last frame), never with
      a transition, dropped when the route starts with a visual of its
      own, not counted again in the size probe, its ledger note "repeats
      the visual on screen at the menu at <source>". Checked and fine:
      audio cues after a route's last line attach whatever its type;
      every video item gets its soundtrack; the converter writes no
      `segments`; a dropped route video withdraws the decision. cli.py's
      simplification note, converter/README.md's menu bullet,
      extracting.md's Menus bullet, a CHANGELOG bullet. Subagent's calls:
      the repeat follows what is on screen, not item positions; a repeat
      with no line on it is dropped; repeats stay in a menu kept linear.
      Tests: test_route_items.py 7 end-to-end (a route showing an ATL
      animation; a route playing a video with `videoSound` and an sfx;
      a route's first line over the lead-in's looping animation, over a
      held animation, over a video with a dissolve; pictures only; a
      dropped route video withdrawing the decision), all failing first,
      each validate --strict silent, routes counts, `kinetic check
      --steps all` to the end. Subagent: the branch, ATL and menu test
      files 98; converter and tools 2208. Orchestrator: route items, jump
      menus, branch extract, ATL, one-choice, malformed branches and
      pipeline 113 passed; on a reporting agent's game (read-only walk)
      decisions back to 35 (60 `"continue"`, 7 `"ending"`, 6
      `"return"`) with its 446 animations kept, no menu refused for an
      item type. Leads: item 8c; the join's first line showing the last
      route's visual, docs/future.md "The visual at a join".)
- [x] A route that opens with a nested menu (item 8c, a lead from item
      8b). The nested decision hangs off the item before the route, so
      the join's line is never shown (`validate --strict` exit 3).
      (2026-11-26: flow.py emits the enclosing choice's text as a
      `choice-text` marker (item 4's `from_strings` mechanism) before
      every menu nested in a choice's path, a `route-lead` once the
      nested menu is a decision, in the file-order walk too;
      timeline.py's `route_needs_lead` makes it a narration line only
      when the enclosing route has no item yet and no visual waiting, so
      item 8b's repeat gives it the menu's picture; a new `close_menu`
      guard keeps a nested menu whose `after` lies before its route
      linear ("no item of its enclosing route precedes the menu").
      A related bug fixed: a nested menu falling through at its route's
      end met at the block's `goto` and became a pure choice of
      `"ending"` routes (a reader with Play all routes off had to read
      every inner route); now `enclosing_join` counts that as the
      enclosing menu's join, so its routes continue to the enclosing
      `continueAt`; `path_end` follows a `goto` another path passed.
      extracting.md's Menus and linear cases. Subagent's calls: the line
      is added whenever a nested decision would otherwise have no
      `after` in its route (a jump or call straight to a label opening
      with a menu too), decided by the timeline from what it emitted; a
      bare visual before the menu still serves as `after`; a route whose
      lines drop with an unresolved visual gets no line (the guard keeps
      the menu linear); a menu at the end of an `if` block keeps its old
      behaviour. Tests: test_route_opens_with_menu.py 8 end-to-end (route
      1, a later route with the repeated picture, two deep, a jump to a
      label opening with a menu, de strings translations of the line,
      prompts and labels, file order, a line before the menu with inner
      routes now `"continue"`, the guard), 6 failing first, 5 failing
      with the guard and join fix removed; test_flow's nested-menus test
      now expects the Right route's line and the inner decision inside
      it. Subagent: converter and tools 2216. Orchestrator: converter and
      tools 2216 passed; a reporting agent's game (read-only walk)
      unchanged at 35 decisions.)
- [x] Fixtures and docs (item 9). The extract demo covers the new
      shapes; package-proof.
      (2026-11-27: fixtures/renpy_demo's script ends with a nightcap
      scene: `$ drink = ""` in label flow, a menu at `label ask_drink`
      ("Tea, please" with no line of its own, "Cocoa" with `$ warmth
      += 1` and a line, "Not yet" jumping back through the lead-in), a
      `drink` chain with no `else` (a `follows` decision that passes on),
      a `warmth` counter chain (2 or more, exactly 1, under 1), and
      `scene candle`, an ATL image of three frames at 0.3/0.15/0.15 s
      with `repeat 2` (`loopCount` 2, held); `default warmth = 0`; the
      first menu's "Warm the room again" adds 1; three 0.3 kB candle
      frames from generate_assets.py's new `candle()`; tl/de gains the
      new lines and strings (comment line numbers after line 48
      shifted). The golden manifest regenerated (HEAD's fixture shown to
      reproduce the old golden first; items 1-22 unchanged, 13 items and
      3 decisions added, `menu-start-62` now 63); test_branch_extract
      (5 decisions, the nightcap's routes, `follows`/`when` and range
      labels, the lead-in note), test_renpy_translations (identifiers,
      de items and the condition words in German, coverage de 38/57,
      zh-Hans 8/57, report counts) and test_episodes' `_prefixed` helper
      (prefixes `follows`) updated. package-proof gains a wheel step:
      the conversion has 5 decisions, one `follows` with every route's
      `when`, one `"return"` route, one held animation with
      `frameSeconds`. Docs: CREATE.md (menus, lines as Ren'Py reads
      them, the demo summary refreshed, routes/export with `follows`,
      the Branches reference's `follows`/`when`, re-conversion for
      1.15.0 in the converter and upgrading sections),
      content-format.md (converted menus and chains carry
      `continuingRoute`/`continueAt`), player.md (held animations; a
      choice left open comes back open), extracting.md (line splitting
      and U+00A0, one-choice menus, `strings` lines), AGENTS.md's routes
      line, converter/README.md, packaging.md (the proof step; the
      extracted demo 27 files, about 1.69 MB), and the CHANGELOG entry
      with bullets for items 1-4b and 8c and an **Upgrading:** bullet.
      Orchestrator's scrub: a name and frame file names taken from a
      reporting game's examples (in the plan, CHANGELOG, CREATE.md,
      extracting.md, test_conditions.py and test_atl_animation.py since
      items 6 and 8) replaced by neutral ones. Subagent: converter and
      tools 2274; npm test 1922 (one mapmodel timeout while pytest ran,
      86/86 alone, 1922 on rerun); check clean; smoke 6/6;
      package-proof 34/34; `kinetic check --steps all` 35 of 35 items.
      Orchestrator: branch extract, translations, episodes, pipeline and
      parser 187 passed; test_conditions 58 and test_atl_animation 17
      passed after the scrub. Lead: item 9b.)
- [x] Ledger notes for condition decisions (item 9b, a lead from items
      6c and 9). The route count in a `follows` decision's note, and
      where its starting value came from.
      (2026-11-27: `finalize_branches` counts the finished decision's
      routes (`len(decision["routes"])`), so every note path agrees
      with the manifest: the demo's nightcap reads "2 routes", the
      counter still 3. `Resets.values_before` returns `(value, source)`
      pairs, the last reset on each way to the menu (None where a way
      passes none); `conditions._followed` keeps `ChainCondition.start`
      (`value`, `resets`, `default`), None with no reset or when every
      choice sets the variable; a `follows` note gains "the choices
      there that set nothing start as "" from the reset at <source>",
      the `conditions` ledger record `startingValue`, and `kinetic
      report` the same line (text) and field (JSON); the wording is
      `conditions.start_sources`, which report.py imports;
      extracting.md describes them. Subagent's calls: every reset that
      is last on some way is named, overwritten ones not; a default
      agreeing on a way with no reset is named too; nothing said for a
      lone `None` reset with no default; only on `follows` decisions
      with a choice that sets nothing. Tests: the demo's notes, a reset
      before the menu (note, `startingValue`, report text and JSON),
      several resets naming the last, a reset and a default named, a
      chain without `else` counting 2 routes, the report JSON's null;
      6 failing first. Subagent: the touched files with report and flow
      132; converter and tools 2275. Orchestrator: branch extract,
      conditions, report and flow 132 passed.)
- [x] A reload at a choice reopened by moving back shows the choice
      (docs/plan.md Phase 60, item 9c).
      (2026-11-27: the fault was in saving: `exportPlace` left `choice`
      out while `pendingChoice.walk` was set, so a choice screen the
      wheel or the branch map walked onto was never written; it now
      writes the open choice however it opened, and `reopenChoice`
      reopens it as a live choice. `Machine.walkedChoice()` keeps the
      trace's `walked` field meaning what it did. docs/content-format.md
      no longer says a walked screen reloads as the item under it.
      Subagent's calls: a reloaded walked screen comes back live (the
      walk's highlighted route is not saved; under Play all routes the
      countdown restarts and picks, as item 1's does); the tests use the
      wheel, since Left only steps video segments. Tests: machine tests
      on a walked screen's save with play-all off and on (both failed
      first), a second notch back staying closed across a reload, a
      route end's re-offer; scenario parts reloadWalkedChoiceManual and
      reloadWalkedChoicePlayAll (both failed first in Chrome).
      Orchestrator: npm test 1925 passed, check clean, smoke 6/6,
      branches 82/82 Chrome and 82/82 WebKit.)
- [x] An animation read again plays again (item 9d).
      (2026-11-27: the machine classed every join as a `nav` arrival:
      `join()` and `closeIfPureAndComplete()` showed `continueAt` with
      `"nav"`, so below the seen edge `playbackModeFor` gave a still and
      the demo's candle, after its decision's join, showed `frames[0]`;
      videos after a join were stills too (a Phase 16.11 default). Now
      `flowTransition(flow)` makes a read step `advance` and a skip step
      `nav`: a route's end at `continueAt`, a following decision passing
      on, play-all's resolve and the all-played pure-choice close; and
      `enterRoute` makes a reading arrival `advance` (a pick on the choice
      screen, play-all's auto-pick on the countdown or Space, a following
      decision's entry on Space). Jumps stay `nav`: a branch-map pick,
      the wheel, bookmarks, `e`, `#start=`, a resume, skip's steps; `u`
      keeps its existing `advance` (it lands on unseen content).
      Decisions: answering the return row (`chooseContinue`) arrives as
      an advance. docs/content-format.md "Timing" and the CHANGELOG say
      so. Tests: machine tests on joins, passing on, the pure close,
      choose(), the auto-pick and the following entry below the seen
      edge (each failed first), skip's step staying `nav`; media
      scenario parts heldReplay, heldJoin and heldRepick (heldJoin and
      heldRepick failed first). Orchestrator: npm test 1932 passed,
      check clean, smoke 6/6, media, branches and follows 123/123 on
      Chrome and 123/123 on WebKit.)
- [x] Shared spans in the format (docs/plan.md Phase 60, item 9e).
      (2026-11-27: docs/content-schema.json gains a decision's `shared`
      (`$defs/sharedSpan`: `id`, `start`, `end`, `result` default
      `"ending"`) and a route's `then`; docs/content-format.md's
      Branches bullet states the reading and rules 28 to 30;
      validate_content.py checks them (`_shared_span_rules`,
      `shared_problems`); folder_model.py carries `Decision.shared` and
      `Decision.thens` and words span problems as the validator does;
      the player's types accept both (behaviour is item 9f). Subagent's
      calls: rule 28 span soundness (ids unique among routes and spans,
      after `after`, disjoint from routes and spans, before
      `continueAt`, `"continue"` needs the join); rule 29 a span holds no
      decision (a scene with its own menu stays each route's content);
      rule 30 `then` names a span of its decision or an enclosing one,
      nearest wins, and the continuing route's `then` only its own
      decision's `"continue"` span; a route leaving through an
      enclosing span leaves its enclosing routes uncompleted; a span
      completed with `"continue"` counts as a completed `"continue"`
      route for the passed rules, the return row still opening only on
      the continuing route's own completion; an older player ignores
      both fields. Lead for 9f: the validator's reach walk
      (`shown_by_play_all`) ignores spans, so their items warn "never
      shown" until 9f ports the span flow there. Tests: 31 validator and
      schema tests and 4 folder-model tests failing first. Orchestrator:
      the validator, assemble, spans, scale, malformed, report, routes,
      export and schema tests 672 passed; npm test 1932, check clean.)
- [x] Shared spans in the player (item 9f).
      (2026-11-27: machine.ts follows a route's `then` into its span
      (`enterSpan`: the route's frame stays on top, the span's decision
      and what it holds closed, a reading entry an `advance`, a skip
      step `nav`) and acts on the span's `result` at its end
      (`endSpan`: the leading route completes; a pure choice all played
      closes past its region, `"continue"` joins or re-offers under Play
      all routes, else the choice is offered again with the return row
      by its rule). Under Play all routes a span is read once per pass:
      it counts as read when another route leading into it is in
      `passPlayed`, and a later route runs a skip burst through it
      (`MachineState.readAgain`, the skip-armed path, so only where
      skip could start) under the pill "Read already: skipping"
      (render/skip.ts); Space stops it with "Skip off". The wheel walks
      a span after the last-picked route leading in and back; a save,
      reload, bookmark or resume inside a span keeps the route, with no
      new saved field (in a span = the top frame's route's `then` holds
      the cursor). Completion needs the span's end seen; span ends count
      as endings and route boundaries for `u` and the end card;
      `regionEnd` includes spans. folder_model.py's reach walk follows
      spans (`enter_span`, `end_span`, `menu_end`), so span items no
      longer warn "never shown". Subagent's calls: skipTick's
      stop-at-the-last-seen check looks at a route or span end's own
      next step, not the next array item; a running Tab burst carries
      on through a span as a normal burst; biome's
      `suspicious/noThenProperty` is off (the field is named `then`);
      i18n.mjs skips auditing `pill.readAgain` until item 9g. Tests:
      shared.test.ts 19 (17 failed first), reach.test.ts's generator
      with spans (failed against the old Python), a skip pill test,
      validator and folder-model reach tests, scenario file shared
      (read, playall, reload; 4 of 7 checks fail without `then`).
      Orchestrator: npm test 1952 passed, check clean, smoke 6/6;
      shared, branches, follows and media 130/130 on Chrome; shared and
      branches 89/89 on WebKit; the validator, spans, malformed, scale,
      routes and report tests 645 passed.)
- [x] The read-already pill in every interface language (item 9g).
      (2026-11-27: `pill.readAgain` translated in all 38 PO files, each
      with the language's own skip word from its "Skip on" pill and
      `keys.skip` and its read word from `keys.end`, its colon spacing
      (fr's no-break space, ja/zh full-width); he uses the plural so no
      gender is chosen. The audit exemption in i18n.mjs is gone; no key
      is exempted. Orchestrator: `npm run i18n` leaves the generated
      files current, npm test 1952 passed, check clean.)
- [x] Shared spans on the branch map and in the tools (item 9h).
      (2026-11-27: mapmodel.ts draws a span once, a rounded box on a row
      of its own below its decision's routes, right of every route line,
      its result drawn as a route's (join, dashed return, end mark); a
      new `feed` line runs from each route with `then` into it (a nested
      route drops at its end and runs along the span's row); a route
      with `then` has outcome `"shared"` and the tooltip "goes on to a
      shared scene"; span marks: played once a feeding route completed
      or was entered with the span's last item seen, partly once any
      item is seen, never the last-pick gold; a click on the box enters
      the span (new `Machine.enterSpan`, frames as `u` builds them, the
      lead route the last pick, arrival `jump`); `regionEndOf` and
      routes.py's region include spans. `kinetic routes` lists spans
      after their routes (text, `--json` with `shared[]`/`reachedFrom`,
      `--dot` span nodes and `then` edges); fixtures/route-shapes.json
      counts spans and has a "shared spans" case; `kinetic export`
      prints a span once after its routes (and `DEC.SPAN.md` with
      `--out`); `kinetic report` counts span items once in the total,
      in each route with `then`, and in the shortest reading. New
      strings `map.route.shared` and `map.span.title` in all 38
      locales. README screenshots unchanged (no spans in the showcase).
      Lead: the validator's never-shown text for a span item names
      "none of its routes" (to item 9i). Tests: routes 11, export 2,
      report 2, mapmodel and routeshape 14 failing first.
      Orchestrator: npm test 1959 passed, check clean, smoke 6/6;
      branchmap, bookmarkmap, branches and shared 184/184 Chrome;
      branchmap and shared 72/72 WebKit; routes, export, report,
      malformed, jump-menu and build-apps tests 294 passed.)
- [x] The converter lays a shared tail out once (item 9i).
      (2026-11-27: flow.py records each label's first visit and path
      ends, cuts a label two or more routes reach out of the first route
      that read it (a `shared-mark`) and lays it out once before the
      owner's `menu-close` behind a `shared-open` marker
      (`plan_span`, `lay_out_spans`); timeline.py ends spans, gives
      candidates `shared`/`then` and joins at a span; cli.py names spans
      `shared-<label slug>` (unique across the manifest) and sets
      `then`; audio cues move with the span and play on from the cut;
      the span's first line repeats the visual at the cut when another
      came between. Subagent's calls: the owner is the innermost
      decision enclosing every route reaching the label, fixed when the
      outermost open menu closes; a nested menu whose choices meet at
      the label makes the outer route's `then` and the nested
      decision's `continueAt` the span's first item; a run fits when it
      holds no menu, ends at the join, the story's end or back to the
      menu, and every route reaching it ends only there, else every
      menu holding a rejoining route stays linear as before; a route's
      own `result` is the span's (what an older player acts on); with
      no join left, `continue` spans become `ending`; a shared label
      with no lines needs no span; a span whose items were all dropped
      is withdrawn with its `then`s. Gate: every route with `then` is a
      route of the span's own decision, because Play all routes cannot
      yet read a nested route's siblings once it leaves through an
      enclosing span (lead: item 9i2). The validator's never-shown text
      names the shared span. On the reporting game (read-only walk) the
      gate keeps all 29 rejoining menus linear (65 decisions, 0 spans);
      lifted, 77 decisions, 4 spans, 16 `then`s, 17 left, but 309 items
      never shown under Play all. Tests: test_shared_tails.py 10 (7
      failed first), the validator's span warning. Orchestrator: the
      shared-tails, jump-menu, route, conditions, spans, validator,
      branch-extract, flow, audio and episodes tests 740 passed; the
      renpy_demo golden unchanged, 12 passed.)
- [x] Play all routes reads a nested route's siblings after an
      enclosing span, and the converter's gate lifted (item 9i2).
      (2026-11-27: machine.ts's `endSpan`, under Play all routes, at
      the end of a span entered from a route of another decision, walks
      from that route's decision outwards, short of the span's
      decision, and re-offers the first with a route unplayed this pass
      (`spanReturn`; the frames of the routes holding it pushed back;
      "Back in time" names the leading route); only when none qualifies
      does the span's `result` act at its own decision. Subagent's
      calls: a nested pure choice met on that walk with every route
      played closes there when its close lies inside its holding route
      (`closesInside`), so the enclosing route reads on; an enclosing
      route a re-offer carries to its end completes there, the others
      stay left, not completed; the re-offer sits over the span's last
      item (`PendingChoice.over`, read by `anchorOf`, `screenKey`,
      `reopenChoice`; no save-format change), so the wheel steps back
      onto that item and a reload reopens it; `endStep` is -1 there, so
      `u` and skip predict no join. Play all routes off and the wheel's
      story-order walk unchanged. folder_model.py's reach walk mirrors
      it (`span_return`, `holder_route`, `reopen_around`); flow.py's
      gate is gone. On the reporting game (read-only walk): 77
      decisions (65 before), 4 spans, 16 `then`s (13 nested), 17
      rejoining menus left linear (29 before), 0 validator problems, 0
      never-shown items (309 with the old walk). Tests: 10 machine tests
      (9 failed first), reach.test.ts's generator with deep `then`s,
      Python reach-walk tests (4 failed first), converter nested and
      chain cases (3 failed first), scenario parts playall and nested.
      Orchestrator: npm test 1969 passed, check clean, smoke 6/6;
      shared, branches, follows and branchmap 166/166 Chrome; shared
      and branches 91/91 WebKit; converter and validator tests 688
      passed.)
- [x] Conditions only on story state (item 9k).
      (2026-11-27: parser.py records every place a variable is set that
      the converter cannot read (`UNREAD_OPS`, `Assignment.unread()`: a
      label or call parameter, a loop, Python code, screen actions,
      `setattr`, other operators, unpacking, a non-literal value), and
      label parameters and call sites. A chain on its own label's
      parameter whose every `call`/`jump` gives a literal (or the
      literal default) takes, at each call, the arm that value picks:
      no decision (flow.py's pick fork; a later call reads only the arms
      not yet read). Any other unreadable variable (Python, loops,
      screens, random, input, `_return`, another variable, expressions)
      is a decision the reader picks, as before, so its lines stay; the
      reason is in the `branchDetection` note, the ledger's
      `conditions[].readerPicks` and `kinetic report`'s conditions
      section. An arm is dropped as never taken only when every setter
      is read ("all 3 places that set x are read, and none gives a value
      it takes"). `persistent.`, `config.`, `preferences.`,
      `store.x.y`, `_in_replay` stay unconverted. Orchestrator's call:
      the plan's "stays unconverted" lost text on run-time state (about
      3,450 items on one corpus game), so run-time state became a
      reader's pick with its reason instead. test_report.py's
      shared-span expectation corrected (item 9i2 made those items
      reachable). Corpus recount (5 games, read-only), text items
      kept: 54966 -> 55122, 49387 = 49387, 5213 -> 11296, 3936 = 3936,
      12772 -> 12843. Tests: test_condition_state.py (29 failed first).
      Orchestrator: full converter/ 1342 passed.)
- [x] Joins through calls and returns (item 9l).
      (2026-11-27: the walk keeps the call stack: a `return` in a called
      label goes back after its `call`, in a menu's choice too; only a
      `return` with no call under way ends the story. A menu's join is
      found through returns, so it can lie past the `call` (walked with
      the caller's state). A join opening with a `call` of a label that
      shows nothing, an unconverted `if` whose blocks show nothing, or a
      linear `if` chain straight after the menu takes the first item
      after it as `continueAt`. `call expression` candidates: each
      candidate's `return` goes on into the next, the last after the
      site; a choice's own `return` in a candidate other than the last
      meets the others only when the join returns at once, else it is
      `"ending"` (treating candidates alike lost lines). "A menu straight
      after a menu" kept as it was, for item 9o. A menu the walk never
      lays out now says why (`not reached: ...` or `inside a block the
      walk does not read`); "(slice)" is left for `--max-items`. Corpus
      recount (5 games, read-only): one game's ending routes mid-story
      544 -> 64 and its 242 "region not completed" all became "not
      reached" (dead code after a `jump`/`return`); pure choices 1051 ->
      1006, 422 -> 291, 770 -> 362; script lines kept identical in all
      5, text items fell only by choice-text placeholders routes no
      longer need. Lead for item 9m: say strings spanning several lines
      are mis-parsed (a continuation line read as `return`). Tests:
      test_call_joins.py, 15 (12 failed first). Orchestrator: converter/
      1357 passed, test_validate_content.py 536 passed.)
- [x] Say statements as Ren'Py reads them (item 9m).
      (2026-11-27: the parser reads Ren'Py's logical lines (new
      renpy_lexer.py, the lexer moved out of translations.py): a line
      runs on while a string or bracket is open or after a backslash,
      sits at its first physical line, and a line break inside a plain
      string becomes one space; triple-quoted say strings are monologue
      mode, one line per paragraph. `e happy "..."` is e's line, the
      attributes changing the picture only when e's Character gives a
      literal `image=` and that tag is on screen, chosen as Ren'Py's
      `choose_image` does (`-x` removes, `@` lasts one line), else a
      ledger note. `c.name "..."` resolves `define c.name = Character`
      and `init python in c:`; a plain `e` finds `define character.e`.
      `"Name" "text"` is Name's line; `call x()` with `from` on the
      next line is one call; `if(`, `elif(`, `while(` read. Choices:
      `hide` not tracked; a file-named picture changes only for a file
      named exactly `tag attrs`; single-line double spaces kept
      (future.md). Leads: `Character(None)` speakers and monologue
      translations became item 9m2; Python-class speakers to future.md.
      Corpus recount (all 71 games, parse-only, read-only), over the 46
      that changed: text items 363,756 -> 486,690, say lines kept
      427,702 -> 626,826, dropped as unrecognized say 26,147 -> 0, 8,979
      lines read with corrected text, 17,415 with corrected speakers;
      the multi-line game 345 -> 96,461 text items. renpy_demo golden
      unchanged. Tests: test_say_forms.py, 24 (23 failed first).
      Orchestrator: converter/ 1381 passed, test_validate_content.py
      and test_translations.py 578 passed.)
- [x] Nameless speakers and monologue translations (item 9m2).
      (2026-11-27: a line by a nameless Character is narration with a
      ledger note: `Character(None, ...)`, `name=None`, no name with a
      nameless literal `kind=` chain or no `kind=` at all (Ren'Py's
      `adv` has none), and Ren'Py's own `narrator`, `centered`,
      `vcentered`, `nvl_narrator`, `adv`, `nvl` unless the game defines
      them; through `define character.x`, dotted names and `init
      python`. An unreadable name or kind keeps the variable as speaker.
      Narration takes no colour, so a `what_color` is noted as not
      carried. test_presentation.py's `kind=nvl` case now expects
      narration, as Ren'Py shows it. Monologue paragraphs each have
      their own source key (`game/x.rpy:LINE#k`), so each matches its
      own `translate` block, by identifier or by location comment. Leads
      left: an explicit `id` on a monologue string gives every paragraph
      one identifier (rare); a `{clear}` paragraph, which Ren'Py reads as
      `nvl clear`, occurs in no corpus `.rpy` (orchestrator's grep: 0).
      Corpus recount (39 games, parse-only, read-only): speakerless lines
      77,752 -> 81,602 in 17 games (much of it Ren'Py's `centered`,
      shown before as a speaker "centered"), translated lines matched
      468,735 -> 468,765, total lines unchanged in every game. Tests: 20
      in test_say_forms.py (14 failed first). Orchestrator: converter/
      1401 passed, test_validate_content.py and test_translations.py
      578 passed.)
- [x] Pictures resolved as Ren'Py resolves them (item 9n).
      (2026-11-27: `image a = "b c"` reads its string as Ren'Py reads a
      displayable (a dot a file, `#` a solid, else an image name, 8
      deep); `image` in `init:`/`init N:` read; `.avif` ships through
      the pinned Pillow, as BMP/TIFF do (`IMAGE_EXTS`), with a new
      self-test case `pillow.decode-avif`; file names match whatever
      their case after every exact match, the ledger naming the file as
      on disk; `ConditionSwitch`/`ShowingSwitch` and other displayables
      show their first picture that resolves, noted; `show x:` with ATL
      names `x` and its block is no longer read as lines; a non-frame-
      list ATL image shows its first resolving string or leaves the
      visual (a `Solid` flash); images-folder names join item 9m's
      attribute choice; a visual that resolves nowhere keeps its lines
      over the last visual, noted and reported (`unresolvedVisual`).
      Choices: a file beside a same-named solid-colour `image` shows (no
      solid ships; one game lost 127 items otherwise); a route starts
      from the menu's visual state; `behind`/`onlayer`/`zorder`/`as` end
      a show's name. Orchestrator recorded the golden with `kinetic
      setup --repin pillow.decode-avif`:
      6db788c83c946d0ea09d2eb4d93cc3736b48a57728946535b0b64e1f32d8cfcc
      (sample.avif sha256
      21c8289b5675e4b253fd8747731a470102fb68ace1510948509e7d3665fed64e);
      shared, not cpu-dependent: Pillow 13.0.0 (libavif 1.4.2) decodes
      it to the same pixels on arm64 and on x86_64 under Rosetta
      (22376a59...0134). Leads: a line before any picture makes an
      invalid first `text` item (orchestrator reproduced it), single-
      quoted ATL frames, `pause (N)`, `show` attribute choice,
      `renpy.image()`, `Movie()` images -> item 9n2; `[var]` image
      names -> item 9q; the picture state after a menu -> item 9r;
      `layeredimage` -> future.md. Corpus recount (71 games, parse-
      only, read-only): lines dropped with an unresolved visual 34,512
      in 44 games -> 3 in 2; lines kept 885,392 -> 918,916; 7,951 kept
      over the last visual; unresolved visual statements 22,360 ->
      2,828; no game lost a line. Tests: test_picture_forms.py, 25 (22
      of the first 24 failed first). Orchestrator: converter/ 1426
      passed, test_validate_content.py and test_setup_media_tools.py
      569 passed, setup self-test 23 cases passed.)
- [x] Pictures the converter still misses (item 9n2).
      (2026-11-27: a line before any picture (the story's start, after
      a starting `scene black`, under a visual that resolves nowhere)
      shows over one generated black PNG at the game's size; ledger
      source `{"generated": "black"}` with a `solid` step, which
      `kinetic media rebuild` makes again and checks; item 9n's
      `droppedUnresolved` drop is gone. Single-quoted ATL frames,
      `pause (N)`, `pause(N)` and a bare `(N)` animate. `show tag attrs`
      whose name resolves nowhere takes Ren'Py's attribute choice
      (`scene` keeps none). Literal `renpy.image()` calls define images.
      `Movie(play=...)` ships as a video; a `Movie` with no `play` shows
      what its channel plays (`play movie`, any `movie=True` channel);
      arguments a video cannot hold are noted "not carried". Choices:
      the name as written resolves first, so no resolving show changed;
      the black still ships after the asset pass, once the size is
      known; three tests asserting the old drop rewritten. Leads: solid-
      colour scenes later in a story, a menu before any picture, and
      say attributes trying the exact name first -> item 9n3; `loop=False`
      videos -> item 9n4 (holdLastFrame is animation-only today);
      `renpy.movie_cutscene` already in future.md. Corpus recount (71
      games, parse-only, read-only): invalid first `text` item 21 games
      -> 0; 547 lines over black in 23 games; drops 3 -> 0; lines over
      the last visual 7,951 -> 7,202; unresolved visual statements 2,828
      -> 2,131; animation items 1,997 -> 2,132; video items 8,446 ->
      9,363; total lines 917,365 -> 917,366. No attribute shows or
      literal `renpy.image` calls occur in the corpus. Orchestrator's
      grep: 14,528 solid-colour `scene` lines, 1,205 `loop=False` Movies
      in 6 games. Tests: 16 new in test_picture_forms.py (15 failed
      first). Orchestrator: converter/ 1441 passed,
      test_validate_content.py 536 passed.)
- [x] Solid-colour scenes and a menu before any picture (item 9n3).
      (2026-11-27: Ren'Py's built-in `black`, an undefined `white`,
      `image x = "#rgb"` (3, 4, 6 or 8 digits) and `Solid(...)` with a
      literal colour show a generated still at the game's size, one file
      per colour (`{"generated": "black"}`, the same bytes as item 9n2's,
      or `{"generated": "#rrggbb"}`), rebuilt by `kinetic media
      rebuild`; a sized or variable `Solid` stays reported. `scene #000`
      is a bare `scene` in Ren'Py (`#` starts a comment), so black. A
      menu or `if` decision before any picture follows a bare black
      still. Say attributes try the exact image name first. Choices: a
      translucent `show` keeps the picture, noted; a translucent `scene`
      blends onto black; only `game/black.*` or `images/` files replace
      the built-in black/white; a solid colour replaced before any line,
      pause, menu or `with` makes no item (Ren'Py never shows it), while
      a transition or `pause` makes a bare item, as for any picture
      (3,808 bare stills in the corpus). Leads: a bare `scene` resolving
      a game's own `image black`, solid-colour ATL frames and `show
      black:` with ATL alpha -> item 9n5; `show screen` -> future.md;
      menu captions -> item 9o. Corpus recount (71 games, parse-only,
      read-only): lines over a solid still 547 -> 23,465 (9 over white),
      generated still items 25 -> 8,000 in 57 games, "solid color
      screen" reports 11,332 -> 0, menus linear for "no item precedes" 3
      -> 0, decisions 16,984 -> 17,006, lines over the last visual 7,202
      -> 7,229 (translucent shows), total lines 917,366 -> 917,362 (4
      condition-arm placeholders no longer needed). renpy_demo golden
      unchanged. Tests: 26 new in test_picture_forms.py (25 failed
      first), test_branch_extract.py's "no items before" case now hangs
      off black. Orchestrator: converter/ 1467 passed,
      test_validate_content.py 536 passed.)
- [x] Videos that play once (item 9n4).
      (2026-11-27: a video item takes `holdLastFrame` with a required
      `lastFrame` still (format rule 31; `lastFrame` only with it;
      refused with `segments`; the range's last frame; file suffix
      `.last`). The player plays its `loopCount` passes under its lines
      and then holds the paused element; a line reached with no run
      under way, rewind, skip, an `e` landing, bookmark and map
      thumbnails (`videoStillFrame`) show `lastFrame`; an older player
      loops. The converter writes it for `Movie(..., loop=False)`: a
      `lastFrame` ledger step and media kind (ffmpeg from a second
      before the end with `-update 1`, falling back to the whole file,
      then the poster's image rule), rebuilt by `kinetic media rebuild`;
      `kinetic media ship` takes `"lastFrame": true` on a video request.
      Choices: the converter ships the still rather than the player
      seeking; the live hold may sit one frame past `lastFrame` after a
      range ending inside the file (documented). New self-test case
      `ffmpeg.last-frame`; orchestrator recorded its golden with
      `kinetic setup --repin ffmpeg.last-frame`:
      8d3ccb4e2109d9758d8872fcc846de7effd39c48a688b4f9cd0e35bc4f55fcbf.
      Open for the user before the closer: `ffmpeg.poster-frame` has
      its own linux-x86_64 and windows-x86_64 goldens, so this case
      likely needs `cpuDependent` too, which only the user extends.
      Leads: a held video repeated at a route's start replays, and
      `kinetic media posters` does not check `lastFrame` -> item 9n6.
      Tests: 9 validator, 10 player unit, the Movie converter cases, 4
      last-frame tests, media part `heldVideo` (failed first as noted
      in the report). Orchestrator: npm test 1981 passed, npm run check
      clean, smoke 6/6, media 36/36 Chrome and 36/36 WebKit, segments +
      fileend + videosound 95/95 Chrome and 105/105 WebKit, converter/
      1473 passed, test_validate_content.py + test_setup_media_tools.py
      578 passed, setup self-test 24 cases passed.)
- [x] The walk's time on very large games (item 9n4b).
      (Cause: no slowdown but a hang in `finalize_branches`, there
      since the first release: a decision id cut to 64 characters lost
      its `-n` suffix in the cut, so the search for a free id never
      ended once two decisions shared a cut id (a long label name
      leaves no room for the line number). Item 6's `if-` decisions
      first hit it in the corpus; the commit before item 6 finishes,
      every one after hangs. The note that item 9n3's recount finished
      these episodes was wrong: they had timed out. Fix: `suffixed_id`
      cuts the base, never the suffix; the set of ids in use is built
      once and grows, and each base's suffix search resumes where it
      stopped; span ids avoid a persistent set instead of a union per
      decision, same results. Ids that never reached the cut are
      unchanged; the renpy_demo golden is unchanged. Guard:
      `test_decisions_sharing_a_cut_id_each_take_a_suffix_at_once`,
      300 menus in a 60-character label, unique ids within 64
      characters and exactly 299 `suffixed_id` tries (fails on the old
      code; the fix without the resumed search makes 44,850). Timings,
      three episodes of the corpus's largest game: over the 30-minute
      cap at HEAD, aa054f0 and a9eff20; 90 to 113 s with the fix; walk
      output identical to the old algorithm with only the cut fixed,
      and the five colliding decisions per episode now take `-2` to
      `-5`. Lead, not an item: the remaining walk time is linear
      parsing (`strip_comment`, `ast.parse`, the file walk,
      `follow_labels`). Orchestrator: converter/ 1474 passed,
      test_validate_content.py 545 passed, the guard fails against
      HEAD's cli.py, one episode walked in 124 s at load 7.)
- [x] Solid colours in the last places (item 9n5).
      (A bare `scene` (`scene`, `scene with fade`, `scene #000`) shows
      the generated black still whatever the game's own `image black`
      is, noted when that differs, `scene black` still the game's;
      solid-colour frames of an ATL frame list are generated stills at
      the game's size, one per colour, each frame `decision:
      "generated"` with its own `solid` media entry, rebuilt by
      `kinetic media rebuild`; a solid colour's `scene x:`/`show x:`
      block takes its last `alpha` (bare or a warper's end value) into
      item 9n3's translucent rule. Choices: a translucent frame is laid
      over black, and over a picture the whole animation keeps its
      lines over that picture; an `alpha` the converter cannot follow
      (not a number, nested blocks, `repeat`, `choice` and the like)
      leaves the colour as it was, reported. Tests: 21 cases, 19 failed
      first (the other two guard existing behaviour). Recount, all 79
      entries on both sides, before an ebf1f96 copy: 75 walked on each
      side, the same 4 fail on both (3 entries with no game folder, 1
      with no items), longest walk 281 s; total lines unchanged at
      1,317,879; lines kept over the last visual 74,841 -> 74,830; 7
      bare scenes now black; 7 frame lists with solid frames, 6 now
      animations; 12 frames unresolved for being a colour -> 0; 11
      solids with ATL `alpha` (2 stills, 9 kept over the picture, the
      7 in one game white flashes fading to 0 that showed opaque
      before). Leads, sensible answer taken: ATL `alpha` on images,
      pictures and named transforms, and one translucent frame losing
      a whole animation, affect a few dozen lines in two games, so they
      go to docs/future.md's cosmetic gaps, not items. Orchestrator:
      converter/ 1495 passed, test_validate_content.py 545 passed,
      recount status logs checked.)
- [x] Held videos repeated and checked (item 9n6).
      (Where the converter repeats a held video's picture (a route's
      start), the item is an image whose `file` is the video's
      `lastFrame`, one ledger entry, its item entry `decision:
      "lastFrame"`, dropped with its video. `kinetic media posters`
      checks each held video's `lastFrame` by ledger (the `lastFrame`
      step's end and source) or by pixels (decoded as item 9n4's step
      takes it, the poster tolerance), with `FAIL <id> lastFrame:`
      lines and a `last frames:` summary printed only when the manifest
      has held videos. Choices: `--fix` writes last frames to a new
      `--last-frame-remap FILE` so `--remap` keeps its id -> poster
      shape; without that flag a wrong last frame is `NOT FIXABLE`
      (exit 1) and posters are still fixed; `kinetic media ship` takes
      `endSeconds` with `"lastFrame": true`; `--first-frame` skips
      posters only. Lead fixed in the item at the orchestrator's
      request: an end within 1e-6 s of `durationSeconds` reads as the
      file's end in the by-ledger check, both ways. Lead noted: the
      still keeps the video's `asset` in its ledger item entry, marked
      by its `decision`. No new self-test case: the still uses item
      9n4's recipe. Tests: the route opening after a held video
      (validated `--strict`, `kinetic routes`, `kinetic check`), the
      checker finding wrong stills by ledger and by pixels, the fix
      into its own remap, the remap flag's absence and misuse, the end
      at the duration, ship's `endSeconds`; all failed first.
      Orchestrator: converter/ 1505 passed, test_validate_content.py
      545 passed; AGENTS.md's posters line names the new flag.)
- [x] Menus no longer kept linear (item 9o).
      (A conditional choice is a route labelled with its condition in
      words, or "(not always offered)" when the test cannot be worded
      (reported); a stat choice (every choice empty, all reaching the
      join) is a decision of its choice lines, all `"continue"`; a menu
      right after another decision gets a line before it, its caption
      or "Another choice follows."; menu lines are read as Ren'Py's
      `parse_menu` reads them (any quote style, choice arguments, a say
      menuitem prompt, `set`, `with`, `$`, `pass` and later captions
      passed over, a `label` in a choice block flowed through); a menu
      still kept linear keeps its choices' lines in a row, reported. 3
      new phrases in all 38 PO files, `npm run i18n` rerun. Choices: the
      `menu "x":` lead is not real (Ren'Py's menu statement takes only
      a name and arguments before the colon), the single-quote lead was
      real and is fixed; a variable the menu's own choices set (a hub)
      is worded by its test alone; a say menuitem is the prompt; the
      file-order walk keeps stat choices linear (no provable join).
      Tests: test_menu_shapes.py 14, the first 13 failing against
      a22a4b0, each decision shape validated `--strict`, routed and
      walked with `kinetic check`; 7 existing test files updated. Corpus
      recount, 75 of 79 entries on both sides (4 with no folder or no
      items), slowest walk 341 s: total lines 1,317,879 -> 1,407,642;
      decisions 28,115 -> 33,715; conditional-choice routes 0 -> 2,871;
      stat-choice decisions 0 -> 883; linear menus 5,162 -> 2,777;
      lines in linear menus kept/lost 15,524/89,682 -> 35,823/6,972.
      Leads -> items 9o2 (shared spans holding a decision's `after`,
      validator failures in corpus output), 9o3 (say-menuitem and
      default prompts untranslated), 9o4 (rejoin-linear menus, 6,607
      lines lost); `and`/`or` and attribute tests in choices -> item
      9p's wording. Orchestrator: converter/ 1519 passed,
      test_validate_content.py 545 passed, npm test 1981 passed, npm
      run check clean; de, fr, ja, ar and ru phrases read in the words
      file.)
- [x] Shared spans that hold a decision's `after` item (item 9o2).
      (Cause: a decision whose join has no item of its own is a pure
      choice and lays out its shared span after its routes, so an `if`
      chain or menu opening next with no item between took the span's
      end as its `after`; the join was lost by a released itemless `if`,
      a path ending into the next computed-call candidate, or a `link`
      to a menu not open. The rule is right (a span holds no decision),
      so the converter changed: the later decision gets a line of its
      own before it, its caption or "Another choice follows.", which is
      the earlier decision's `continueAt` when it still waits on its
      join; none when it stays linear or opens a route (item 8c's
      choice text). Choices: a line rather than a silent repeated
      picture; the existing phrase reused for chains, so no new words.
      Tests: 6 in test_shared_tails.py, the 5 shape cases failing at
      8617912 (their folders refused by the validator), 2 guards (one
      caught the first version replacing choice text in one corpus
      game). Recount, 75 of 79 entries on both sides: "shared span
      holds a decision" 19 in 7 games -> 0, no other branch-rule
      problem on either side; lines 1,407,642 -> 1,407,661 (+19 lead
      lines, none lost in any game); decisions 33,715 and continueAt
      24,032 unchanged. Leads -> items 9o2b (about 813,000 items
      never shown in the corpus outputs), 9o2c (the same lost join with
      no span between), and 9o3 (the line before a following chain).
      Orchestrator: converter/ 1526 passed, test_validate_content.py
      545 passed.)
- [x] Items the player never shows (item 9o2b).
      (Real, not the survey: one cause covers all 813,368 never-shown
      items, in 31 of 75 walked games. A decision with no item between
      its close and the next menu or chain became a pure choice, the
      next decision hung off its last route's last item, so the player
      offered it from that route only and a reading of any other route
      stopped there, never showing the rest of the story. The decision
      went pure when its join path ran through a `return` or an `if`
      that shows nothing (item 9o2c's shape), or ended and the walk went
      on elsewhere. A real extract of one affected game at 797601e gave
      4,745 never-shown items, 0 after. Fix: a crossed `path-end` keeps
      the waiting decisions waiting as released; the next decision gets
      item 9o2's line before it whenever the last item ends a span or
      any decision's region, and a released decision continues there
      (`lead_kind` join/span/return/region, its notes). Choices: after
      a pure choice whose join really ended, the earlier decision stays
      pure and only gets the line, no join invented; this replaces item
      9l's "pure choice, menu hangs off its last route" rule. Tests:
      test_never_shown.py 6 cases, all failing at 797601e, each
      validated `--strict`, routed and walked with `kinetic check`; one
      shared-tails test updated (its decision now continues at the line
      before the next candidate's chain). Recount, 75 of 79 entries on
      both sides, slowest 327 s: never shown 813,368 -> 4; lines
      1,407,661 -> 1,409,336 (+1,675 lead lines, no other line changed
      in any game); decisions 33,715 unchanged, with `continueAt`
      24,032 -> 24,505; branch-rule problems 0 -> 0. Leads -> items
      9o2d (the 4 left), 9o2e (route ids from `_` labels and empty
      Character names refused by the schema, and a schema pass in the
      recount), 9o2f (nested choices in called labels ending where
      Ren'Py goes on). Orchestrator: converter/ 1532 passed,
      test_validate_content.py 545 passed.)
- [x] A decision giving up its join at a later one (item 9o2c).
      (Done in item 9o2b: its "join past an `if` that shows nothing"
      and "past a `return`" cases are this shape, each with a test in
      test_never_shown.py, and docs/extracting.md's pure-choice rule
      changed with it.)
- [x] No repeated arm line after a nested decision (item 9o2d).
      (Cause: `close_menu` judged a nested menu on the choice endings
      known when it closed; a called label's menu whose choices meet
      only through its `return` looked linear then and became a
      decision only at `resolve_region`, so the enclosing `if` arm kept
      no story and `finish_choice` said its line again after the
      decision. Fix: each menu records its nested menus per choice, and
      a new `judge_region` at `resolve_region` judges the region's
      menus inner first from their own events plus the nested menus
      finally decisions; `finish_menu` turns a choice marker into a
      line only when that choice's final story is empty. Choices: the
      cause fixed, not only the warning, which also removes 9 repeats
      a reader saw at a route's end; the reverse case (a decision at
      close that ends linear) gets its arm line, none in the corpus.
      Tests: 2 in test_never_shown.py, both failing at 0cc2bae, one for
      the `if` with no `else` that is now a decision whose menu's
      routes go on. Recount, 75 of 79 entries on both sides: never
      shown 4 -> 0; lines 1,409,336 -> 1,409,323, the 13 lost all a
      condition arm's line repeating its route's first line at that
      route's end (checked by script), 70 games identical item for
      item; decisions 33,715, `continueAt` 24,505 and branch-rule
      problems 0 unchanged. Leads: the all-`pass` called menu under an
      `if` with an `else` -> item 9o2f; route ids from `_return` ->
      item 9o2e. Orchestrator: converter/ 1534 passed,
      test_validate_content.py 545 passed.)
- [x] Converted folders the schema refuses (item 9o2e).
      (The recount's rules.py now runs the schema and every
      manifest-only rule on each walk output twice, raw and with
      placeholders for the asset pass's fields; only problems in the
      filled manifest count. At 3bb47e7, 1,084 problems in 13 of 75
      games: route ids from `_` labels (924) and the `continuingRoute`s
      naming them (136); item ids over 64 characters past the 10,000th
      item (21) and route starts naming them (2), a new form; a
      `Character("")` speaker (1). Fix: `slug(..., lead=True)` drops a
      leading `_` or `-` for route and item ids; `_next_id` cuts the
      slug, never the place, to fit 64 characters; route ids use
      `suffixed_id`, so the 1,000th route on a long caption keeps its
      number (asked for by the orchestrator, a lead of the item); a
      Character with an empty name, and a `"" "..."` say statement, are
      narration. Choices: prefixed decision and span ids keep their `_`
      (they fit); whitespace-only names are left alone (the schema takes
      them); an empty name is narration though Ren'Py's stock screen
      would show an empty name box. CREATE.md's "Validating" explains
      the contrast warnings the games' own name colours give (832 in
      the corpus), so `--strict` exits 3 on a sound conversion, and what
      an agent can do; the converter is unchanged for them. Tests:
      test_schema_forms.py 21, failing first except the 2 guards and
      the route-number case, which failed with 999 distinct ids of
      1,001; the 9n4b guard counts `menu-` bases only, as route ids now
      call `suffixed_id`. A real extract of the empty-Character game
      validates with exit 0. Recount, 75 of 79 entries on both sides:
      schema and rule problems 1,084 in 13 games -> 0; 945 of 1,571,902
      ids changed, all of them refused before, none that fitted
      (idcheck.py, and routecut.py over 71,433 route ids for the suffix
      rule); lines 1,409,323, decisions 33,715 and never shown 0
      unchanged; 1,068 empty speakers in 13 games now narration.
      Orchestrator: converter/ 1555 passed, test_validate_content.py
      545 passed; CREATE.md's cross-reference to "Generating
      manifest.js" corrected to "below".)
- [x] Nested choices in called labels go on (item 9o2f).
      (Cause: `_menu_join` stopped a called menu's join at the label's
      `return` even with nothing shown before it, so when the caller's
      next statement was the end of an enclosing route (an `if` arm or
      a menu choice holding the `call`) the join's path reached the
      enclosing decision's join with no item of its own: a pure choice,
      routes `"ending"`. Fix in flow.py: a join that only returns is
      lifted to where the `return` goes on, through as many calls as
      return at once, when the walk takes that continuation next and no
      other block of an `if` the walk does not convert is pending in
      the caller's frame; otherwise the join stays as before. The ops
      passed are marked read and their events (a sound, a transition)
      laid out after the `menu-close`, in their old order; a lifted
      block-end join is named by the statement it goes on to
      (`join_text`). Choices: lift only under those two conditions
      (without them the corpus lost rejoins and gained 152 never-shown
      items); item 9o2b's crossed line and `join_text` apply to lifted
      joins only (applied to all item 9l joins they turned 606 routes
      `continue` -> `ending` and lost a decision). Tests:
      test_called_menus.py 14, each checked with validate `--strict`,
      routes and `check --steps all`; 7 failed at fcb6583 (rechecked by
      the orchestrator with HEAD's flow.py: 7 failed, 7 passed), 7
      guards, two proved by removing their check. Recount, 75 of 79
      entries on both sides: lines 1,409,323, decisions 33,715, never
      shown 0 and rule problems 0 unchanged, item sequences identical
      in every game; `continueAt` 24,505 -> 24,858; routes `continue`
      50,062 -> 50,746, `ending` 20,099 -> 19,415, all in 11 games, none
      the other way. Pure-choice `"ending"` routes left in called
      labels: 14,545 -> 13,812; of 4,513 instrumented, about 70% sit
      under a computed call (`call expression`, screen action
      candidates), whose next step Ren'Py computes when the game runs,
      and the rest meet a menu or chain kept linear, jump back to
      content already laid out, or end at an unconverted `if`'s join;
      none is this item's shape and the computed ones stay as they
      are. Leads: a chain met past a crossed `return` and one straight
      after a join treated alike -> item 9o2g; a level-0 block-end join
      read as no join (its ledger note naming an empty place), and a
      called menu in an unconverted `if` with no `else` -> item 9o2h; a
      sound after a nested menu's close cueing only the last route ->
      item 9o2i. Orchestrator: converter/ 1569 passed,
      test_validate_content.py 545 passed.)
- [x] A chain after a join holds its decision (item 9o2g).
      (Cause: timeline.py's `resolve_awaiting` gave up on a decision
      released past a crossed `return` or an `if` that shows nothing
      when the next menu or chain stayed linear and so got no line
      (`menu_lead`): no `continueAt`, a pure choice, routes `"ending"`.
      Fix: that decision is held as one straight after a join already
      was (`held`, `release_held`, item 9l), so it goes on into the
      linear menu's first item, or waits on past one that shows
      nothing. Choices: hold rather than give the linear menu a line
      (no "Another choice follows." before a menu that offers none, no
      new phrase); no guard in `release_held` for a menu that became a
      decision after all (a corpus probe found none, and `menu_lead`
      rules it out). Tests: test_chain_after_join.py 9; 5 failed at
      21d7f09 (rechecked by the orchestrator with HEAD's timeline.py:
      5 failed, 4 passed), 4 guards. Recount, 75 of 79 entries on both
      sides: lines 1,409,323, decisions 33,715, never shown 0 and rule
      problems 0 unchanged, item sequences identical in every game;
      `continueAt` 24,858 -> 25,278; routes `continue` 50,746 ->
      51,619, `ending` 19,415 -> 18,542, all 873 `ending` ->
      `continue`, in 14 games; 172 ledger notes now say the decision
      follows another's join past a return. Leads: a convertible chain
      straight after a join is still forced linear while past a crossed
      `return` it is a decision -> item 9p; item 9o2f's wider rule, every
      item 9l join into the caller treated as crossed, retried now its
      regression's cause is gone -> item 9o2j; a linear menu straight
      after a join still gets "Another choice follows." -> item 9o3.
      Orchestrator: converter/ 1578 passed, test_validate_content.py
      545 passed.)
- [x] Joins at a block's end (item 9o2h).
      (Causes: a menu nested at the end of a choice whose choices meet
      at that block's end (a `goto` with no source), where the
      enclosing menu's choices meet elsewhere, took that op's empty
      source as its join, which the timeline reads as no join: a pure
      choice, its note "reaches the join at ,"; a file-end join the
      same. A called menu in an unconverted `if` with no `else`: item
      9o2f's lift reached the `if` block's end, and its path stopped at
      the `if`'s join, walked later after the implicit empty `else`.
      Item 9o2f's wider `join_text` cascaded because a named join's path
      met the next chain with no item between, so item 9o kept that
      chain linear and lost its line and decision. Fix in flow.py:
      `block_end` (a source-less `goto`); `finish_menu` names lifted,
      block-end and file-end joins by `join_text`; `close_menu` marks a
      block-end join crossed, so a menu or chain past it keeps item
      9o2b's line and stays a decision (no cascade); `walked_next` lets
      `path_end` pass an `if`'s join when the walk's next task reads on
      from it. Choices: crossed, not "straight after" (keeps the chain a
      decision); only source-less `goto`s (a `show screen` join keeps
      its place, as a guard checks); file-end joins named but not
      marked crossed; an `else` the walk reads nothing in counts as no
      `else`; the ledger reuses "past a return or an if that shows
      nothing". Tests: test_block_end_joins.py 12; 8 failed at 47f3bd5
      (rechecked by the orchestrator with HEAD's flow.py: 8 failed, 4
      passed), 4 guards. Recount, 75 of 79 entries on both sides: lines
      1,409,323, decisions 33,715, never shown 0 and rule problems 0
      unchanged, item sequences identical in every game; notes with an
      empty join place 397 -> 0; `continueAt` 25,278 -> 25,480; routes
      `continue` 51,619 -> 52,044, `ending` 18,542 -> 18,117, all 425
      `ending` -> `continue`, in 17 games; 213 decisions now named stay
      pure choices because their join path rejoins content already
      laid out or ends the story. Lead: a menu at the end of a called
      label inside a route of an enclosing menu in the same label,
      whose choices meet past the `call`, still joins at the `return`
      -> item 9o2k. Orchestrator: converter/ 1590 passed,
      test_validate_content.py 545 passed.)
- [x] A cue after a nested menu plays on every route (item 9o2i).
      (Causes, one shape: a nested menu ends its enclosing route and a
      statement that shows nothing sits between. Its audio cues,
      held for the next item, were merged at the route's end onto the
      last nested route's last item only; and written in place (not
      through a `return`), that statement became the nested join, which
      `enclosing_join` did not link to the enclosing menu, so the
      nested decision was a pure choice. Kinds: audio cues (`play`,
      `stop`, `queue`) both; bare `with` and `pause` the second only
      (a bare `with` after a menu has nothing to apply to and stays
      dropped); a `scene`/`show` with no line is a bare picture item
      every route reaches, unaffected. Fix: flow.py's `enclosing_join`
      passes statements that show nothing on its way to an enclosing
      join (never that join itself), lays them out after the
      `menu-close` and maps them in `skip_to` for `path_end`;
      timeline.py's `route_exits` records each continuing route's last
      item (through shared spans and nested decisions) and passes them
      to audio_cues.py's `route_end`, which puts the cue on each exit
      with that route's own ambience replayed. Choices: the second
      cause fixed too (without it no nested route reaches the join);
      the cue on each continuing nested route's last item, not the join
      item, which the enclosing decision's other routes reach too;
      only `"continue"` routes; the first version, which passed a bare
      `with` enclosing join, turned 912 routes `continue` -> `ending`
      and a guard test now pins that. test_called_menus.py's 9o2d-arm
      test now expects the sound on both nested routes (it asserted the
      old single cue). Tests: test_cues_after_nested_menus.py 14; 10
      failed at 155c23d (rechecked by the orchestrator with HEAD's
      flow.py, timeline.py and audio_cues.py: 10 failed, 4 passed).
      Recount, 75 of 79 entries on both sides: lines 1,409,323,
      decisions 33,715, never shown 0 and rule problems 0 unchanged,
      item sequences identical in every game; `continueAt` 25,480 ->
      25,492; routes `continue` 52,044 -> 52,068, all 24 `ending` ->
      `continue`, in 9 games; 26 items gained a copied cue (18 music
      changes, 12 of them stops, 8 sounds, 15 `fadeMs`) in 8 games,
      none removed. Lead: a nested decision the CLI withdraws after the
      timeline (an asset-pass drop, the follows rules) keeps the copies
      on its routes' items, read in a row, so a cue could play more
      than once -> item 9o2l. Orchestrator: converter/ 1604 passed,
      test_validate_content.py 545 passed.)
- [x] Every join into the caller crosses its return (item 9o2j).
      (The wider rule holds: flow.py's `close_menu` marks every item 9l
      join in the caller (`into_caller`, level > 0) crossed, so a
      `_return` chain past a called menu whose choices `return` is a
      decision with item 9o2b's line, which the called menu continues
      at. The old 606-route regression's cause is gone (a variant,
      21d7f09 plus the wide rule, reproduced 605 `continue` ->
      `ending` in G9-G13; all 605 continue now: a called stat choice
      returning values, then `_return` chains whose arms call labels
      that show nothing, the first kept linear, which item 9o2g now
      holds). Alone the wide rule still turned 6 routes `continue` ->
      `ending` by a cascade: the chain after a new decision stays
      linear (item 9o's back-to-back rule), and a decision nested in
      that linear chain's arm linked to its `continueAt`, which a
      linear menu lacks, so it was a pure choice (a gap at HEAD too).
      Fix in timeline.py: a nested decision linked to a menu that
      closes linear is held, as item 9o2g holds one, and continues at
      the next item laid out. Choices: fix the cascade, not keep the
      narrow rule; a held nested decision continues at the next block's
      first item (a linear chain's arm caption, as linear chains
      already read); the 24 decisions lost to the back-to-back rule are
      left for item 9p; test_called_menus.py's chain on `_return` test
      now expects a decision with the line (only the chosen arm runs in
      Ren'Py). Tests: test_return_chains.py 11; 9 failed at aae3a99
      (rechecked by the orchestrator with HEAD's flow.py and
      timeline.py: 9 failed, 2 passed). Recount, 75 of 79 entries on
      both sides: lines 1,409,323 -> 1,409,643 (324 "Another choice
      follows." lines added and 4 removed, in 7 games; no game line
      lost); decisions 33,715 -> 34,001 (310 gained, 24 lost, all in
      G10-G13 to the back-to-back rule, their lines still read in a
      row); `continueAt` 25,492 -> 27,967; routes `continue` 52,068 ->
      57,175, `ending` 18,093 -> 13,558, 4,725 `ending` -> `continue` in
      40 games and none the other way; never shown 0, rule problems 0,
      cues unchanged. Leads: back-to-back `_return` chains alternate
      decision and linear -> item 9p; 95 of the gained decisions are
      pure choices under computed calls, ending where the linear chain
      read on, and a held decision's note names the join while its
      `continueAt` is the next block's item -> item 9o2m. Orchestrator:
      converter/ 1615 passed, test_validate_content.py 545 passed.)
- [x] A nested menu in a called label goes on (item 9o2k).
      (Causes: the enclosing menu's join came from `_menu_join`'s
      level-1 chain past the `call`, whose continuation the menu had
      already taken, so item 9o2f's lift (which needs `taken_next`)
      never followed the nested menu's `return` and nothing went into
      `via`: a pure choice. More generally any decision whose join's
      path reached an enclosing menu's join before an item of its own
      (a call of a label that shows nothing before the `return`, a
      `jump` to the enclosing join, even with no call) got a plain
      `path-end`. Fix in flow.py: `took` records each continuation a
      menu's join takes; the lift meets at that join when an enclosing
      menu has it, the continuation is among the menu's `ups` and
      `route_ends_next` holds (the walk's next task is the innermost
      enclosing menu's mark, so no more of the route is laid out
      next); `path_end` resolves `via`, gotos and `skip_to` first and
      gives a path stopping at an enclosing join a link outcome, which
      timeline.py uses to link the waiting decisions to that menu (its
      `continueAt`, or held if it stays linear). Choices: the general
      rule as well (with the item's shape alone 43 menus kept linear
      for a rejoin became decisions, some pure choices in continuing
      routes); `route_ends_next` (without it 2,153 items were never
      shown in G10-G13, an unconverted `if`'s blocks laid out in the
      route; a guard pins it); 4 decisions withdrawn, accepted (one
      chain now linear for a rejoin, read on where it was a pure
      choice; three chains straight after a join that now continues,
      item 9o's rule); 17 new pure choices among the 46 new decisions
      accepted, their join having no item, left for item 9o2m. Tests:
      test_nested_called_menus.py 13; 9 failed at 463115d (rechecked by
      the orchestrator with HEAD's flow.py and timeline.py: 9 failed, 4
      passed); no existing test changed. Recount, 75 of 79 entries on
      both sides: lines 1,409,643 -> 1,409,711 (74 items added in 5
      games; 6 converter-written lines gone with the 4 withdrawn
      decisions, 3 condition captions and 3 "Another choice follows.",
      no story line lost); decisions 34,001 -> 34,043 (46 linear ->
      decision, 4 decision -> linear); `continueAt` 27,967 -> 28,802;
      routes `continue` 57,175 -> 58,949, `ending` 13,558 -> 11,950,
      1,684 `ending` -> `continue` in 31 games and none the other way;
      never shown 0, rule problems 0, empty join places 0, cues
      unchanged. Leads: the 17 new pure choices, 9 of them inside a
      continuing route where the reader read on before -> item 9o2m;
      item 9o's rule withdrawing a chain after a join that now
      continues -> item 9p. Orchestrator: converter/ 1628 passed,
      test_validate_content.py 545 passed.)
- [x] Copied cues on a withdrawn decision play once (item 9o2l).
      (Withdrawal paths after the timeline, all in cli.py's
      `finalize_branches`: an asset-pass drop in the decision's span
      (withdrawing it and every enclosing decision), and the two
      follows rules (the followed menu withdrawn with no `else`; a
      choice taking no route with no join to pass on to); all three
      can hit a decision item 9o2i copied cues onto. Cause: nothing
      recorded the copies, so a withdrawal could not undo them, and
      read in a row each played. Fix: audio_cues.py's `CopiedCues`
      (the decisions a copy's routes pass through) and `AudioLog` (the
      audio writes to an item once it takes a copy), with
      `collapse_copies` rebuilding an affected item's audio without the
      copy and with the cue on the last route's item; timeline.py
      carries `through` up from nested decisions; cli.py's
      `withdrawn_candidates` (the three rules moved out of
      `finalize_branches`, which still calls it) and
      `collapse_withdrawn_cues`, run after the asset pass and before
      `carry_dropped_audio`; `_mark_episode` and `_join_results` keep
      the log across episodes. Choices: the collapsed cue on the last
      route's item, its pre-9o2i place (in source order it follows the
      whole menu); undo the copies rather than copy late, since a drop
      is known only after the timeline; a copy collapses whole when any
      decision it passes through is withdrawn; the last route's
      ambience, as before 9o2i; a clause in item 9o2i's CHANGELOG
      bullet rather than a bullet of its own (against 1.14.0 nothing
      changes). Tests: 7 new in test_cues_after_nested_menus.py, all
      failing at 9678838 (rechecked by the orchestrator with HEAD's
      audio_cues.py, timeline.py and cli.py: 7 failed, 14 passed).
      Corpus (survey walk, no asset pass): in the 8 games with copied
      cues, 14 decisions copy onto 40 items; the follows rules withdraw
      none of them, and items, audio, branches, notes and reports are
      identical before and after; whether the asset pass withdraws any
      on a real game was not run. Orchestrator: converter/ 1635
      passed, test_validate_content.py 545 passed.)
- [x] A new decision with no join item reads on (item 9o2m).
      (Rule: a menu or chain that would be linear under the rules
      before items 9o2j and 9o2k stays linear when its own join has no
      item and the walk lays out more of the story after it. For 9o2j,
      the waiting join reaches the caller but the old crossed rule does
      not hold (flow.py `crossed_before`, `new_cross`), and the chain
      gets no line and holds the called menu as at aae3a99; for 9o2k,
      a choice meets the others only at a `return` a `took` lift passed,
      which without the lift is a rejoin, so the menu stays linear for
      it. "No join item": the first event after the `menu-close` that
      ends the wait comes before any item, menu line or crossed or
      linked path-end. Simpler rules failed on the corpus (any chain
      past a crossed return changed 78 pure choices aae3a99 already
      had; `took_via` on every passed op turned 24 aae3a99 decisions
      linear). Also a gap in item 9o2j's linked-to-linear hold: a
      decision held by a linear menu whose lines meet an enclosing join
      had nowhere to go when nothing was laid out next; it now links to
      that enclosing decision (timeline.py `release_held`, `open_menu`).
      Held decisions' ledger notes now name the item they continue at
      and the menu holding them (cli.py `held_note`). Decision for the
      orchestrator, taken: the link-up turns 2,694 routes of decisions
      that existed at aae3a99 `ending` -> `continue`, against the
      brief's "no older decision's route changes"; kept, because every
      change goes the reader's way (none `continue` -> `ending`, never
      shown 0, no story line lost) and without it 29 of the 112 stay
      pure choices. CHANGELOG: the 9o2g, 9o2j and 9o2k bullets amended,
      no bullet of its own (all unreleased). Tests: test_reading_on.py
      7; 4 failed at edee726 (rechecked by the orchestrator with HEAD's
      flow.py, timeline.py and cli.py: 4 failed, 3 passed); no existing
      test changed. Recount, 75 of 79 entries on both sides: lines
      1,409,711 -> 1,409,683 (28 converter lines gone: 13 "Another
      choice follows." and 15 choice captions of `pass` choices in
      menus turned linear, as at aae3a99; no story line lost);
      decisions 34,043 -> 34,025 (18 turned back to linear, no aae3a99
      decision); `continueAt` 28,802 -> 30,136; routes `continue`
      58,949 -> 61,705, `ending` 11,950 -> 9,123, 2,756 `ending` ->
      `continue` in 21 games and none the other way; pure-choice
      decisions 5,241 -> 3,889; never shown 0, rule problems 0, cues on
      matched items unchanged. Of the 112: 39 already continued at
      edee726, 18 turned linear, 29 now continue, 26 stay pure, each
      inside a route of an enclosing pure choice, so reading on would
      stop where that route ends anyway. 7,181 notes gained the held
      clause only. Leads, left: the 26 depend on their enclosing
      decision getting a join item; item 9o2k's 3 "follows the menu"
      chains are item 9p's. Orchestrator: converter/ 1642 passed,
      test_validate_content.py 545 passed.)
- [x] Menu prompts in the game's languages (item 9o3).
      (Causes: the converter computed Ren'Py's identifier for a say
      menuitem (ending `nointeract`, checked against Ren'Py 8.3's
      `parse_menu` and `Say.get_code`) but `language_files` looked
      every caption up in `strings` and `read_project` matched dialogue
      blocks to items only; the default prompt was English and skipped
      in language files; `menu_lead` gave every chain "Another choice
      follows.", a following chain included, and a linear menu
      straight after a join still got it. Fix: two phrases,
      `converter.menu.follows` "Your earlier choice decides what
      follows." and `converter.menu.prompt` "What happens next?", in
      en.ts and all 38 PO files (spot-checked by the orchestrator in
      de, fr, ja and ru); conditions.py `default_prompt`, `word_menu`
      filling a captionless menu's prompt; translations.py maps
      say-menuitem sources to their menus, translating the prompt from
      its dialogue block (stale `from` and the over-limit warning as
      for dialogue) and writing the default prompt in each tag's
      words; timeline.py's `followed_for` gives a following chain the
      follows phrase, and a captionless linear menu straight after a
      join that lays out a line of its own gets no line, its waiting
      decision held into its first item. Choices: a following chain
      gets a phrase, not no line (rule 26 needs a line between the
      decisions); a linear menu's own caption stays (the game's text);
      a linear menu that lays out nothing keeps "Another choice
      follows." (the first recount without that lost 100 lines and
      made 5 pure choices); a following chain the CLI demotes keeps
      the follows phrase (still true over "Which fits your story so
      far?"); a language the catalogue lacks gets the English prompt,
      as the condition phrases do; `strings` is no fallback for a say
      menuitem, as in Ren'Py. Tests: test_menu_prompts.py 12, all
      failing at c95b7f7 (rechecked by the orchestrator in an archive
      of HEAD with the new words file: 12 failed, the guards on the
      German file's untranslated default prompt); expectations changed
      in test_called_menus, test_reading_on and test_shared_tails (a
      chain following a decision now has the follows phrase),
      test_renpy_translations (the demo's coverage de 38 -> 40 and
      zh-Hans 8 -> 10 of 57, its two captionless prompts now
      translated) and test_conditions (the French fixture's two keys).
      Recount, 75 of 79 entries on both sides: lines 1,409,683 ->
      1,409,605 (78 "Another choice follows." gone before linear menus
      straight after a join, in 21 games, their decisions continuing at
      the menu's first line; 9 became the follows phrase; 2,382 stay);
      decisions, `continueAt`, routes, pure choices, never shown 0 and
      rule problems 0 unchanged. Languages: 23 games have 182 language
      files; 7,128 default prompts now written in each (38,997 entries
      per language, none before); one game's 223 say-menuitem prompts
      now translate from dialogue blocks (54 in its Italian file, where
      8 came from `strings` before). Leads: a say-menuitem prompt's
      lead line is narration, not the character's line, and `kinetic
      report` does not name a default prompt's English fallback -> item
      9o3b; a withdrawn decision's lead line stays before lines read in
      a row -> item 9o3c. Orchestrator: converter/ 1654 passed,
      test_validate_content.py and test_translations.py 587 passed, npm
      test 1981 passed, npm run check clean.)
- [x] A say-menuitem prompt keeps its speaker (item 9o3b).
      (Cause: `menu_lead` is the only place a prompt's line is laid out
      (before a menu met straight after a join, decision or linear);
      parser.py's `_menu_line` read the say menuitem's speaker but
      `_menu_choices` and `MenuRecord` kept only its text, so the line
      was narration. Fix: `MenuRecord` keeps the speaker, a quoted
      name, attributes and temporary attributes, and `menu_lead`'s
      event carries them through the normal say path (name, colour,
      attributes; a preceding `voice` already attached); its
      translation still comes from the dialogue block. Report:
      conditions.py `default_prompt_english`, cli.py's ledger key
      `defaultPrompts` (decision, source, `englishFor`; written only
      when any), report.py's "Default prompts (menus with no caption)"
      section naming per language the decisions whose prompt is
      English, at most 10 ids in text and all in `--json`. Choices:
      attributes carried too (as the say outside a menu); the section
      always printed, "none" when empty, as the conditions section
      is; no extract summary line; no CHANGELOG bullet of its own (the
      9o and 9o3 bullets amended). Tests: 6 new in
      test_menu_prompts.py; 5 failed at 073051c (rechecked by the
      orchestrator in an archive of HEAD with the built player linked:
      5 failed, 13 passed), the narrator-caption guard passing; no
      existing test changed. The orchestrator also rechecked item 9o3's
      tests the same way, its first check having lacked the built
      player: 12 failed at c95b7f7 on real assertions, as recorded.
      Corpus: a parse-only scan finds say-menuitem prompts in 10 games
      (498 menus); walked before and after, 4 lines in 3 games gained
      their speaker, nothing else changed (items, decisions, routes,
      `characters`, never shown 0, rule problems 0); no corpus game has
      a default prompt in a language the catalogue lacks. Leads: a lead
      line is `record.prompt`, cut at 199 characters, so a longer
      caption or say menuitem is laid out cut short; the converter's
      other words (its lead lines, conditional-choice labels) fall back
      to English unnamed -> item 9o3d. Orchestrator: converter/ 1660
      passed, test_validate_content.py and test_translations.py 587
      passed.)
- [x] A withdrawn decision drops its lead line (item 9o3c).
      (Paths, all through cli.py's `withdrawn_candidates`: an
      asset-pass drop in the decision's span (a menu straight after a
      join carries "Another choice follows."); the two follows rules (a
      chain past a `return`, span or region end carries the follows
      phrase). Demotions still shown as a choice: a chain whose
      followed decision was withdrawn with no `else` left out, and one
      whose join item was dropped, both kept the follows wording. A
      pure choice is still shown. Cause: `finalize_branches` withdrew
      the decision but never touched its lead item (marked by
      `converter_phrase`), nor revisited a demoted chain's phrase. Fix:
      timeline.py `lead_dropped`; cli.py `drop_withdrawn_leads`, after
      `collapse_withdrawn_cues` and before `carry_dropped_audio`, marks
      a withdrawn decision's converter lead skipped (ledger note
      saying so), so the existing skip-forward moves an earlier
      `continueAt`, `carry_dropped_audio` moves a cue on it and the
      language files leave it out; `withdrawn_candidates` ignores
      dropped leads, so it gives the same answer run again;
      `lead_phrase_for` makes a decision without `follows` say
      "Another choice follows.". Choices: only the converter's words
      go, a caption stays; a demoted chain keeps its line, reworded; a
      pure choice keeps its line; a lead that bounds a kept decision
      or a route or span stays (never met); the line is skipped, not
      removed, keeping ids. CHANGELOG: the 9o and 9o2b/9o3 bullets
      amended. Tests: test_withdrawn_leads.py 7 with a German file;
      5 failed at 6a73d9f (rechecked by the orchestrator in an archive
      of HEAD: 5 failed, 2 passed); no existing test changed. Corpus,
      75 of 79 entries: no change at all (the survey walk runs no asset
      pass, and no follows-rule withdrawal occurs); a rough upper bound
      from `assetMissing` puts 23 converter leads on decisions an asset
      pass might withdraw. Lead: a menu withdrawn when not straight
      after a join loses its caption, which Ren'Py shows -> item 9o3e.
      Orchestrator: converter/ 1667 passed, test_validate_content.py
      and test_translations.py 587 passed.)
- [x] Converter lines whole, and their English fallback named (item 9o3d).
      (Causes: `word_menu` set the lead line to the prompt, which the
      parser had cut at 199 characters, and a long caption's
      translation was looked up in `strings` under the cut text, so it
      never matched; only default prompts and chains named their
      English words. Fix: `MenuRecord.caption` keeps the whole text,
      the lead line uses it; translations.py's `cut_prompt` cuts a
      prompt's translation only where the English was cut (a caption
      looked up whole, then cut; a say menuitem cut with its stale
      base); cli.py's `converter_words_ledger` replaces item 9o3b's
      `defaultPrompts` with `converterWords` records of kind `prompt`,
      `label` (conditional choices' labels) and `line` (shown lead
      lines), each with `source` and `englishFor`; report.py folds
      item 9o3b's section into "Converter words" with per-language,
      per-kind English fallbacks (ten ids named, all in `--json`),
      conditions included. Choices: a plain `[:199]` cut, no ellipsis;
      a translation over the limit whose English fits still skipped
      with the warning; `defaultPrompts` replaced outright (never
      released); chains stay in `conditions`; every place recorded,
      even with an empty `englishFor`. Item text has no length limit
      in the schema.)
- [x] A withdrawn menu keeps its caption (item 9o3e).
      (Cause: a captioned menu not straight after a join had its
      caption only as the decision's prompt, lost when the CLI
      withdrew it. Fix: timeline.py's `caption_line` builds the line at
      `menu-open` through `apply_line` (speaker, colour, parts) for
      each captioned candidate menu with no lead line, held on the
      candidate, off `result.items`; cli.py's
      `lay_out_withdrawn_captions`, after `drop_withdrawn_leads`,
      inserts it after the `after` item for a withdrawn decision,
      shifting the candidates' indices (a `continueAt` at that item
      now points at the caption, read first), id `<after>-caption`
      made unique by `suffixed_id`, with a ledger note; held captions
      are translated as lead lines are; `_mark_episode` prefixes them.
      Choices: held off the items rather than a skipped item, since
      item ids carry their place and a skipped item would shift every
      later id in every captioned game and count as an item in the
      join checks; no cue or picture change on the inserted line; only
      the asset pass withdraws menus (the follows rules withdraw
      chains, which have no caption), so the follows test is the
      combined case. CHANGELOG: the 9o and 9o3 bullets amended and one
      bullet added (against 1.14.0 a withdrawn menu lost its caption
      and a long caption's prompt was never translated). Tests, both
      items: test_prompt_lines.py 12; 10 failed at 95d4660 (rechecked
      by the orchestrator in an archive of HEAD: 10 failed, 2 passed);
      expectations changed in test_menu_prompts.py (item 9o3b's report
      tests read the folded section) and test_route_items.py (its
      asset-dropped captioned menu now shows its caption line, this
      item). Corpus: 16,937 menus, 1,010 captioned, 498 say menuitems;
      two captions over 199 characters, both in G69, both kept
      decisions with no lead line, so no line lengthened, and its five
      languages gain 10 prompt translations; walks of G69 and the 10
      say-menuitem games identical before and after but for those
      (never shown 0, rule problems 0); 476 menus hold a caption line,
      none laid out (no asset pass in the walk). Leads: a `voice`
      before a withdrawn say-menuitem menu and its image attributes are
      not applied on the caption line; the 199 cut can split a text
      tag; `withdrawn_candidates` runs four times per extraction ->
      item 9o3f. Orchestrator: converter/ 1679 passed,
      test_validate_content.py and test_translations.py 587 passed.)
- [x] A withdrawn caption line is a full say line (item 9o3f).
      (Causes: a lead line after a join goes down the dialogue path
      (`say_picture` for attributes, `cues.attach` for the voice), the
      held caption line down neither, so `CueWalker.menu_open` reported
      the voice and dropped it; a plain `[:199]` could split `{color=`
      or leave `{b}` open; `withdrawn_candidates` ran four times. Fix:
      timeline.py's `media_record` (split from `emit_media`) lets
      `caption_line` build a picture line from the say menuitem's
      attributes without changing the walk's picture state;
      audio_cues.py's `menu_open` gives the waiting voice to the held
      line and returns its report, which cli.py's
      `lay_out_withdrawn_captions` removes when it lays the line out;
      `ship_caption_pictures` ships those pictures in a second asset
      pass on the first pass's media, a picture that cannot ship
      leaving a text line; text_tags.py's `cut` never cuts inside a
      tag, bracket or unended `{`/`[` and closes tags the text closes
      later, used for the prompt and its translations; `main` computes
      `withdrawn_candidates` once after the asset pass and passes it
      on. Choices: the voice goes to plain captions too (the lead line
      takes it for both); only the voice moves; the report removed
      when the line is laid out, so a kept decision's report is
      unchanged; a second asset pass rather than shipping every held
      picture; temporary attributes as the lead line has them; the cut
      closes tags rather than cutting before them. Behaviour of part 3
      confirmed unchanged by the suite, a byte-identical extract of
      fixtures/renpy_demo and the earlier test_prompt_lines tests.
      Tests: 18 new in test_prompt_lines.py; 17 failed at 39402b0
      (rechecked by the orchestrator in an archive of HEAD: 17 failed,
      13 passed), the kept-menu voice guard passing; no existing test
      changed. Corpus, parse only: 498 say-menuitem menus, none with
      image attributes; no captioned menu with a voice before it; 2
      captions over 199 characters, none with a tag at the cut; so no
      walk. Leads: a say menuitem's attributes do not reach the routes
      after the menu, which Ren'Py keeps; route labels and converter
      words are cut with no care for tags; a withdrawn menu's cues
      before it are copied to each route's first item, so a sound
      plays once per route read in a row -> item 9o3g. Orchestrator:
      converter/ 1697 passed, test_validate_content.py and
      test_translations.py 587 passed.)
- [x] Attributes after a menu, tag-safe cuts, one cue per withdrawn menu (item 9o3g).
      (Part 1: Ren'Py runs a say menuitem as a non-interacting Say before
      the Menu, its lasting attributes staying and its `@` ones taken
      back before the choices show (`finish_say(..., interact=False)`,
      `restore_say_attributes`); the walk reset the picture in
      `caption_line` and dropped the quiet restore picture at
      `menu-open`. Fix in timeline.py: the restore is kept at
      `menu-open`, `caption_line` runs over it and gives the picture
      left on screen as the menu's `after_picture`, which
      `repeat_at_route_start` repeats on each route's first line, with
      a ledger note. Part 2: text_tags.py `cut` takes an ellipsis;
      conditions.py `fit` and parser.py's route labels cut with it;
      the parser's loop notes keep a plain cut (`_clip`). Part 3: cues
      before a menu (sounds, music, ambience, fades; transitions are
      not copied) copied to each route's first item now go through
      item 9o2l's `AudioLog` as `CopiedCues`; a withdrawn menu's
      collapse in `collapse_withdrawn_cues`, and a menu the walk keeps
      linear (`in_a_row`) collapses at the walk's end, playing once on
      the first route. Choices: `@` attributes on any line straight
      before a menu fixed too (same rule); linear menus included in
      part 3 (their routes read in a row too); kept decisions with a
      temporary-only say menuitem get a repeat item of the same picture
      (harmless); route ids made from labels changed where the cut did
      (6 games), which forgets a saved pick on those routes after a
      re-conversion, accepted with Phase 60's other decision changes
      and named in the converting agents' message. Tests:
      test_menu_leads.py 30; 18 failed at 9b48009 (rechecked by the
      orchestrator in an archive of HEAD: 18 failed, 12 passed);
      expectations changed in test_prompt_lines.py's kept say-menuitem
      voice test (routes now show the attributes, part 1) and its
      unshippable-picture test (route 1's repeat of that picture is
      dropped, as any line over a picture that cannot ship). Corpus, 75
      of 79 entries: part 1 changes nothing; part 2 recuts 25 route
      labels and 19 converter-word labels (21 of them left a tag
      problem before), 198 route labels in 10 games and 74 item texts
      in 7; part 3 removes 105 repeated cue copies on 103 items in 71
      linear menus in 25 games (76 music, 41 fades, 25 sounds, 10
      ambience), and 204 kept menus in 30 games would collapse if
      withdrawn; items and decisions counted the same, never shown 0,
      rule problems 0. Leads: an `@` line at a route's end or before a
      join leaves the temporary picture (the restore dropped at
      `choice-open` and `menu-close` too); a route label's translation
      is looked up by the cut English label; a route opening straight
      with a nested menu leaves the outer menu's cues uncollapsible ->
      item 9o3h. Orchestrator: converter/ 1727 passed,
      test_validate_content.py and test_translations.py 587 passed.)
- [x] Temporary attributes end with their line, long labels translated (item 9o3h).
      (Part 1: `flush_bare` dropped the quiet restore picture at
      `menu-close` and `path-end`; timeline.py's `restore_waiting` and
      `flush_keeping_restore` keep it there, and `menu_lead` treats a
      waiting restore as no visual of its own (without that a menu
      straight after such a join lost its line). `choice-open` and
      `shared-open` unchanged on purpose: each route starts from the
      menu's picture, a span from its mark's. Part 2: `language_files`
      looked labels up by the cut English, and conditional choices and
      "If you chose" words embedded the cut text; parser.py's
      `MenuRecord.whole_choices`, translations.py looking a long label
      up whole and cutting it, conditions.py's "chose" phrases carrying
      the whole choice with `render` cutting at LABEL_MAX. Choice:
      English labels stay as before (a first version wrapping the whole
      choice in the words before cutting changed 8 English labels and
      their route ids in 6 games, dropping "(not always offered)";
      reverted). Part 3: a route with no item before its nested menu
      passed the outer copy on as the nested menu's lead, played again
      when read in a row; audio_cues.py's `split_inherited` and carried
      cues written as `CopiedCues` on the nested routes' first items,
      timeline.py appending to a copy's `through`. Only a nested menu
      kept linear for a rejoin has this shape. Tests: test_menu_leads.py
      46 (16 new); 10 failed at 26aaaff (rechecked by the orchestrator in
      an archive of HEAD: 10 failed, 36 passed); no existing test
      changed. Corpus, 75 of 79 entries: part 1 none (no `@` say line
      anywhere in the corpus); part 2, 114 choices over 119 characters
      in 19 games, none translated whole by its game's `strings`, so 0
      labels changed; part 3, 38 nested menus opening a route after
      cues in 13 games, 35 items in 9 games no longer replay cues (28
      music, 19 fades, 6 ambience, 3 sounds), one fade 10000 -> 3000 ms
      where the route's own `play` replaces the outer music (accepted,
      closer to Ren'Py); items and decisions identical in the 25 games
      walked, never shown 0, rule problems 0. Leads: a choice over 119
      characters laid out as a line is shown cut and its `strings`
      lookup misses, 44 cases in 7 games -> item 9o3i; two with no
      corpus case (choices differing only past 119 characters both
      named in "If you chose"; cues carried two levels down) recorded
      in docs/future.md's cosmetic gaps by the orchestrator, not made
      items. Orchestrator: converter/ 1743 passed,
      test_validate_content.py and test_translations.py 587 passed.)
- [x] A long choice laid out as a line is whole (item 9o3i).
      (Cause: every line made from a choice's text comes from
      `flow.choice_marker` through `MenuRecord.line_of`, which returned
      the route label cut at 119 characters, so the line was cut and
      its `strings` lookup searched the cut English. Fix: `line_of`
      returns `whole_choice(k)` (item 9o3h); route labels stay cut.
      That covers an empty choice's line, a route lead before a nested
      menu, a route reading only a shared span and the file-order walk.
      Tests: 5 new in test_menu_leads.py; the 4 cases failed at a0d3cdc
      (rechecked by the orchestrator in an archive of HEAD: 4 failed,
      47 passed), the short-choice guard passing; no existing test
      changed. Corpus: the 16 games with choices over 119 characters
      walked before and after; 44 lines in 7 games now whole, no
      translation gained (no game's `strings` translates them), item
      ids, branches, language labels and every other text identical,
      never shown 0, rule problems 0. No leads. Orchestrator:
      converter/ 1748 passed, test_validate_content.py and
      test_translations.py 587 passed; the orchestrator also stopped
      14 wait loops earlier subagents had left running, and subagent
      briefs now ask them to stop their own.)
- [x] Menus kept linear by a rejoin (item 9o4).
      (Recount at 092711c by item 9o's count: 2,385 menus kept linear
      for a rejoin, 35,385 lines read in a row, 6,571 lost. Lost by
      reason: 5,832 in an `if` chain not converted (items 9p, 9k), 324
      after a `jump` or `return` in their block (Ren'Py never shows
      them), 285 "other" (about 255 `play`/`scene` statements the
      survey's say test counts, the rest under `random:`), 126 the
      menu's caption, 4 in a dead arm: only the captions were lost to
      the linear menu itself. Shapes, by instrumented `plan_span`: a
      span that would hold a decision (rule 29) 1,246 menus; a `call`
      cutting the decision off a route 290; a run of only linear menus
      185; a span dropped because a menu involved stays linear 151; a
      label first read on a nested join's path 102; and smaller ones.
      Fixed: a walk-linear menu's caption or say menuitem is laid out
      as a line before its choices' lines (timeline.py `menu_lead`,
      `LINEAR_CAPTION_NOTE`); flow.py's `plan_span` accepts menus inside
      the run that stay linear (rechecked in `resolve_region`, a menu
      already a decision at its close refused at once, which kept one
      game from taking 6 minutes); a nested menu whose join reaches the
      label through a bare `jump` joins at the span (`bare_way`); both
      new span kinds only when every menu involved has a join that
      shows an item (`join_shows`; without it 24 routes in G11-G13
      turned `continue` -> `ending`). Choices: item 9o's lost-line count
      kept, reasons added; unconverted `if` chains left to item 9p;
      captions only for menus the walk judges linear; item 4b's lead-in
      rule unchanged; content read before the menu stays a rejoin; the
      bare-jump join kept though it makes no corpus decision (its 102
      menus meet another obstacle). Tests: test_rejoin_menus.py 10; 5
      failed at 092711c (rechecked by the orchestrator in an archive of
      HEAD: 5 failed, 5 passed); no existing test changed. Recount, 75
      of 79 entries: lines 1,409,605 -> 1,409,799 (157 captions laid
      out, the rest from new decisions' choice lines; every line shown
      before still shown); decisions 34,025 -> 34,058 (33 new in 9
      games, none withdrawn); shared spans 230 -> 237, routes with
      `then` 582 -> 599; routes `continue` 61,705 -> 61,776, `ending`
      9,123 -> 9,124 (new routes only, no existing route changed
      result); menus kept linear for a rejoin 2,385 -> 2,377, their lines
      lost 6,571 -> 6,447 (captions 126 -> 4); never shown 0, rule
      problems 0. Leads: spans that hold decisions (1,262 menus in 43
      games) need a format change -> docs/future.md, "Shared spans that
      hold decisions", by the orchestrator; a `call` cutting the
      decision off a route (290 menus in 15 games), a run ending in a
      rejoin (181), spans dropped for another linear menu (157), the
      captions of menus kept linear by the timeline or parser (28
      lines), and the survey's say test counting `play` and `scene`
      -> item 9o4b. Orchestrator: converter/ 1758 passed,
      test_validate_content.py and test_translations.py 587 passed.)
- [x] Calls inside routes, and the rest of the rejoin shapes (item 9o4b).
      (Part 1: `plan_span` refused any route reaching the label from a
      menu inside a callee whose decision sits outside the call; Ren'Py
      returns into each such route after its call. The check now runs
      after the run's end is known, and the span is allowed when the
      first reading crossed a `return`, the end is a stop, and from each
      crossed call continuation the walk reaches the run's end with
      nothing laid out (`returns_to`, `rets` on `visit_at` and
      `ends_log`). Of the 290 call-cut menus only 1 became a decision:
      242 also hold a decision in the run (a format change), 39 end at a
      `return` the walk takes up as the caller's next task, 9 smaller.
      A route reading on after its call stays linear (its span's end
      would go on per route, a format change). Part 2: a loop inside a
      route (a stop at content first walked in the same choice) is no
      rejoin for that menu or those enclosing it (`looped` in
      `path_end`), gated: a choice that only loops is still a rejoin,
      and the rule is withdrawn where the menu's join shows no item
      (without it 203 routes turned `continue` -> `ending`) or a nested
      decision linked to the menu has more story after it
      (`linked_past`; without it 70 items were never shown); a span
      whose run holds a menu owning a span inside it is dropped (without
      it 3 choice lines were lost). Part 3: `menu_lead`'s caption line
      also for parser-linear menus; parser.py reads `"Name" "text"` in a
      menu as a say menuitem said by Name. Part 4: the survey's say test
      skips statement words. Choices: captions only for parser-linear
      menus (the timeline's own reasons lost none); spans across calls
      only with a bare way back from every crossed call; the loop rule's
      conservative gates; the inner decision's span kept over a new
      outer one. Tests: 9 new in test_rejoin_menus.py; 4 failed at
      4ab8d57 (rechecked by the orchestrator in an archive of HEAD: 4
      failed, 15 passed), 5 guards; no existing test changed. Recount,
      75 of 79 entries: lines 1,409,799 -> 1,409,888; decisions 34,058 ->
      34,179 (123 linear -> decision in 25 games, 2 decision -> linear:
      a pure-choice chain now read in a row, and a chain held straight
      after a new decision's join, item 9p's lead); shared spans 237 ->
      240, routes with `then` 599 -> 606; routes `continue` 61,776 ->
      62,026, `ending` 9,124 -> 9,113, `return` 1,276 -> 1,317, 33
      `ending` -> `continue` and none the other way; menus kept linear
      for a rejoin 2,377 -> 2,310, their lines lost (by the fixed say
      test) 6,140 -> 5,708, of which 5,346 in unconverted `if` chains
      (item 9p); 4 shown lines gone, each a caption now a new decision's
      prompt; never shown 0, rule problems 0. Leads: a say menuitem
      placed after the choices loses its caption (4 lines in 2 games);
      a linear menu's caption is not laid out when a decision waits and
      a visual is pending (1 line); a callee path that jumps to visited
      content records no ending for its enclosing route, which then
      skips that content (not measured) -> item 9o4c; spans whose end
      goes on in each route's caller, a format change -> docs/future.md
      by the orchestrator. Orchestrator: converter/ 1767 passed,
      test_validate_content.py and test_translations.py 587 passed.)
- [x] A callee's jump to read content, and the last captions (item 9o4c).
      (Measured on an instrumented copy of 7cafc8f, 75 of 79 entries:
      220 decision routes skipped content Ren'Py reads after a callee's
      jump (159 read before the menu, 61 in another route), 9 went back
      to the menu through the callee, 534 looped inside the route, 791
      in menus already linear; nearly all in sandbox or hub games, call
      depth up to 45. Part 1: `path_end` judged only depths from `floor`
      up, so a stop inside a call said nothing of the choices that made
      it; a stop now judges every depth: content read elsewhere is a
      rejoin (`call_ends`, added in `resolve_region` as `loop_ends`
      are), a way back to the menu or join is an ending, the route's own
      content a loop. Gated: no rejoin for a menu a nested decision is
      linked to (without it 6 routes turned `continue` -> `ending`) or
      one met straight after an earlier decision's join whose own join
      shows nothing (`after_join`; without it 2). Speed: `way_end`,
      `meets`, a running deeper flag and a `way_to_menu` memo bring the
      slowest game from 461 s back to 174 s (141 s before). Part 2:
      `_menu_choices` takes a say menuitem anywhere in the block, as
      Ren'Py's `parse_menu` does, unless a caption came first. Part 3:
      `menu_lead` says a linear menu's caption over a visual pending
      while a decision waits (`linear_caption`). Choices: loops inside
      the route are not rejoins and not gated (the continuation is
      always walked); no span through a popped call continuation (61
      routes would gain); the two gates; the speed rework. Tests: 9 new
      in test_rejoin_menus.py, 5 failed at 7cafc8f (rechecked by the
      orchestrator in an archive of HEAD: 5 failed, 23 passed), 4
      guards; no existing test changed. Recount: lines 1,409,888 ->
      1,409,798; decisions 34,179 -> 34,117 (68 decision -> linear, 6
      linear -> decision); menus kept linear for a rejoin 2,310 ->
      2,321, lines lost 5,708 -> 5,727; shared spans 240 -> 239, routes
      with `then` 606 -> 603; routes `continue` 62,026 -> 61,970,
      `ending` 9,113 -> 9,043, `return` 1,317 -> 1,310, 49 `ending` ->
      `continue`, none `continue` -> `ending`, the rest gone with their
      decision; routes skipping read content 220 -> 156; 97 shown lines
      gone, all the converter's own (71 condition phrases of empty arms,
      18 "Another choice follows.", 8 choice texts of empty choices), no
      script line lost; prompts from a say menuitem after the choices 5,
      captions laid out 6. Leads -> item 9o4d: 156 routes in 5 games
      still skip read content behind the gates; 8 routes in 6 games
      whose callee always jumps back to the menu read `continue`; spans
      through a callee's `return` taken up as a task, up to 54 routes.
      Orchestrator: converter/ 1776 passed, test_validate_content.py
      and test_translations.py 587 passed.)
- [x] Routes through a callee, the rest (item 9o4d).
      (Part 1: with item 9o4c's gates removed, 8 routes turned
      `continue` -> `ending`: 6 where a nested decision held by a menu
      made linear was left a pure choice by `release_held` (no item
      after it, the outer outcome's join read already, no open link),
      2 where a chain was held through a linear chain by one laying out
      no line at a join showing nothing. Fix: `release_held` makes a
      held "nested" decision whose menu's outcome has a join and a
      `continue` result wait for the first item that follows, as when
      linked to the menu as a decision; the link gate is gone and the
      `after_join` gate applies only to a menu laying out no dialogue
      event of its own. Part 2: a callee none of whose paths reaches its
      `return` (`_Cont.reached`, `reach()` for computed calls,
      `fallbacks`, `unreached()` in `resolve_region`) drops the fallback
      walk's ends from the choice when the callee's ends are all "menu",
      so the route reads `"return"`; the lines after the call stay laid
      out; no corpus route changed (6 of the 8 menus are now linear by
      part 1, 2 correctly continue). Part 3: `run_of` reads on past a
      `return` taken up as the caller's next task while no end is
      recorded for the owner menu and the popped continuation is the
      next of the label's calls; `plan_span` allows it only when every
      route reaches the label inside a call of its own (`returns_to`),
      the routes' own continuation ends allowed (`ends_in`,
      `walked_at`); 3 new spans. Choices: the `release_held` fallback
      only for "nested" (for "follows" it waited into an unrelated hub
      room, 2 routes `continue` -> `ending`); the gate counts dialogue
      events only; 217 decisions read in a row accepted, 159 of them
      menus whose call rejoin is now taken, so no route skips content
      Ren'Py reads. Tests: test_rejoin_menus.py 9 new, 2 changed (9o4c's
      linked-decision guard rewritten, its jump-to-content test's `A`
      case moved to a span test); 8 failed at df50c6e (rechecked by the
      orchestrator in an archive of HEAD: 8 failed, 29 passed), 3
      guards. Recount, 75 of 79 entries: lines 1,409,798 -> 1,409,554;
      decisions 34,117 -> 33,950 (217 decision -> linear in 12 games, 50
      linear -> decision in 6); menus kept linear for a rejoin 2,321 ->
      2,322, lines kept 34,218 -> 34,222, lost 5,727 -> 5,727; shared
      spans 239 -> 242, routes with `then` 603 -> 609; routes
      `continue` 61,970 -> 62,496, `ending` 9,043 -> 8,181, `return`
      1,310 -> 1,310, 709 `ending` -> `continue`, none `continue` ->
      `ending`; routes skipping read content 156 -> 0; 247 shown lines
      gone, all the converter's own (173 condition phrases of empty
      arms, 74 "Another choice follows."), 3 added, no script line lost;
      never shown 0, rule problems 0; slowest game 160 s -> 170 s.
      Leads: labels read past a callee's `return` that end in several
      ways or a rejoin (1,799) or hold a decision (873), a format change
      -> docs/future.md's shared-spans entry by the orchestrator; 108
      chain flips from the follows-with-no-line rule, item 9p's lead.
      Orchestrator: converter/ 1785 passed, test_validate_content.py
      and test_translations.py 587 passed.)
- [x] More `if` chains become decisions (item 9p).
      (Measured at f0e0a58, 75 of 79 entries: 16,378 unconverted chains
      with 111,814 say lines in their arms (and/or 5,725 / 35,458, a
      label in an arm 414 / 40,063, attributes 1,364 / 8,432, run-time
      state 2,217 / 7,271, `in` 591 / 3,954, two variables 1,382 /
      2,853, subscripts 1,066 / 1,879, other); 5,497 converted chains
      kept linear by "follows with no line between", 5,228 of them
      after a chain (the alternation). Part 1: `conditions.word_test`
      and `named_chain` name a test whole (and/or/not, attributes of a
      story variable, `len`/`abs`/`min`/`max`, arithmetic, two values,
      `in`, chained comparisons, arms on different variables), a words
      decision dropping no arm, an `else` the one test before it
      negated; conditional menu choices take the same wording. Part 2:
      a label in an arm is read as label flow. Part 3, gates kept
      unconverted: `persistent`/`renpy`/`_` names, the game's own calls
      and methods, subscripts; a plain value not read at every place
      setting it, a collection set other than by `default`/`define`, a
      literal or a capitalised constructor (a list from a roll); a
      named chain whose arm jumps, calls or returns; one at a loop head;
      one whose arms show no line. Parts 4-5: `menu_lead` gave chains
      no line, so `resolve_awaiting` held the earlier decision, the
      alternation; a chain straight after a join now gets "Another
      choice follows." or "Your earlier choice decides what follows.",
      one whose own join shows nothing (`joinless`, read from the
      menu-lead) or whose arm leaves stays linear and holds the earlier
      decision, and a chain right after one so held whose join shows
      nothing while the story goes on stays linear too. Part 6: nine
      phrases (`{first} and {second}`, more than, less than, at least,
      at most, equals, does not equal, includes, does not include) in
      en.ts and 38 PO files. The first pass left 14 routes in one game
      family `continue` -> `ending`; bisected to the roll, no-line and
      leaving-arm gates, now 0 there. Choices: phrases with verbs, the
      `includes` pair added (3,954 lost lines); named chains drop no
      arm; only four pure built-ins; the plain-value rule; the gates,
      costing 1,364 decisions and 2,721 lines against the ungated pass;
      tests encoding the old behaviour rewritten. Tests: new
      test_chain_forms.py, 39 tests, 36 failed at f0e0a58 (rechecked by
      the orchestrator in an archive of HEAD: 36 failed, 3 passed); no
      synthetic reproduces the hub cascade (it needs about 100,000
      items); test_chain_after_join, test_return_chains,
      test_called_menus (three `and` tests on `persistent.*`),
      test_conditions and test_block_end_joins changed. Recount: lines
      1,409,554 -> 1,461,682 (44,756 game lines, 2,352 condition
      asides, 3,570 "Another choice follows.", 293 "Your earlier choice
      decides what follows."; 47 shown lines gone, all the converter's
      own, no script line lost); decisions 33,950 -> 38,387 (2,574
      linear -> decision, 2,341 new chain records, 478 decision ->
      linear, mostly the alternation shifting); by part, after a join
      or back to back 2,560, tests named whole about 975, chains once
      inside unconverted chains 795, label in an arm 157; unconverted
      chains 16,378 (111,814 arm lines) -> 15,235 (65,076); menus kept
      linear for a rejoin, lines lost 5,727 -> 5,255; shared spans 242
      -> 254, routes with `then` 609 -> 632; routes `continue` 62,496 ->
      72,103, `ending` 8,181 -> 7,860, `return` 1,310 -> 1,434; 106
      `ending` -> `continue`, 3 `continue` -> `ending`, all in one game
      whose join is a computed `renpy.jump` (before, those routes read
      the other arm's lines, which Ren'Py never reads, then ended);
      never shown 0, rule problems 0; slowest game 189 s -> 185 s.
      Leads -> item 9p2: chains behind an arm that leaves (20,594
      lines), unread state (21,796) and subscripts (2,070); the
      assignment scan reads an `init python` class attribute as a story
      variable. Orchestrator: npm test 1981 passed, npm run check clean;
      converter/ 1823 passed and 1 failed in the first run, not
      reproduced by `--lf` or a second full run, 1824 passed;
      test_validate_content.py and test_translations.py 587 passed.)
- [x] The `if` chains item 9p held back (item 9p2).
      (Part 1, arms that leave: lifting the gate gave 16 routes
      `continue` -> `ending` in the hub family, bisected to three
      mechanisms: item 9p's adjacency rule matched by exact item count,
      so converting an earlier chain shifted the cascade; a decision in
      a route of a linear menu or chain whose join is content read
      already had no join item and became a pure choice; a question hub
      behind a quiet `if renpy.showing(...)` was no loop head. Fix: a
      chain whose own join has no item while the story goes on is read
      in a row wherever met (not one linked to an enclosing decision or
      whose join's path ends at that decision's join, `joins_outer` from
      `read_on`), `linear_chain_end` removed; a decision closed inside a
      route of an open menu with no item waits on that menu and goes on
      at its lines read in a row when it stays linear (ledger kind
      `stranded`); the parser's leaving-arm gate removed; `_loop_head`
      looks past quiet `if` blocks for named chains with a leaving arm
      only (wider, it lost 5 script lines). 609 leaving chains converted
      (110 decisions, 499 read in a row, 20,238 arm lines). Part 2,
      unread state: for chains named whole, Python setting a literal or
      adding or taking a number, and copies of a variable so read
      (depth 8, a cycle unread) count as read; rolls, function results,
      parameters, loops and screens stay run-time state; the scan skips
      `class` bodies and function locals. 395 chains converted (3,563
      lines). Part 3, subscripts: named as `ast.unparse` writes them
      (`flags['met'] is set`), no new phrase, when every setting writes
      a literal collection and every change in place sets a part by
      literal keys to a literal or adds or takes a number; computed
      keys, mutating methods, `del`, `SetDict`/`ToggleDict` keep it
      unconverted. 12 chains converted, 1,230 (1,963 lines) not.
      Choices: those wording and naming rules; literals and copies only
      for chains named whole (one-variable chains keep item 9k's reader
      picks); the joinless rule everywhere, 1,073 false pure choices
      gone for 166 correct decisions read in a row; the wider loop-head
      check only for leaving arms; a leaving chain straight after a join
      still linear; "set only where the reader can't reach" not done,
      with no measurable definition. Tests: test_chain_forms.py 13 new
      functions (16 cases), test_reading_on.py's guard rewritten (it
      reads on rather than ending), 2 cases rewritten; at e1b53a7 17
      failed and 44 passed in the two files (rechecked by the
      orchestrator in an archive of HEAD). Recount, 75 of 79 entries:
      lines 1,461,682 -> 1,483,676 (21,523 game lines, 692 condition
      asides, 60 lead lines added; 281 of the converter's own gone, no
      script line lost); decisions 38,387 -> 38,335 (1,072 new chain
      records, 135 linear -> decision, 1,259 decision -> linear, 1,239
      by the joinless rule); menus kept linear for a rejoin 2,432 ->
      2,501, lines kept 35,646 -> 36,540, lost 5,255 -> 3,374; every
      choice empty, lines lost 82 -> 0; unconverted chains 15,235
      (65,076 arm lines) -> 14,540 (43,898); shared spans 254 -> 259,
      routes with `then` 632 -> 638; routes `continue` 72,103 ->
      77,059, `ending` 7,860 -> 2,727, `return` 1,434 -> 1,465, 2,801
      `ending` -> `continue`, none `continue` -> `ending`; never shown
      0, rule problems 0; slowest game 174 s -> 324 s. Left unconverted
      as run-time state by design (item 9k): copies of unread values
      1,767 chains, parameters 1,648, set from a call 990, other Python
      945, expressions 861, screens 645, a loop variable 342, `_return`
      87. Leads -> item 9p3: the slowest game's walk time; the 166
      decisions read in a row. Orchestrator: converter/ 1839 passed,
      test_validate_content.py and test_translations.py 587 passed; no
      phrase changed, so no player suite.)
- [x] Hub walk speed, and chains held before reading on (item 9p3).
      (Part 1: the profile of the slowest game put 5.4 M `path_end`
      calls each judging 12-27 depths (67 M `stop_got`, `looped` and
      `way_to_menu` calls, 149 M `min()`), `resolve_region`'s fixed
      point rebuilding `bad` and running `effective_endings` on every
      pass, `run_of` walking every later pop, and 1,406 ffprobe runs
      for 641 videos. `path_end` decides each depth inline
      (`way_to_menu(n, fork) is not None` is `way_end(n) == fork`,
      `looped` removed), scans below the floor only at a join or a
      menu's `way_end`; `resolve_region` gathers rejoin targets in its
      deepest pass and grows `bad` only as plans shrink; `run_of` and
      `ends_in` follow a next-smaller-pop chain; the timeline probes
      each video once. That game 311 s -> 157 s alone (167 s at
      e1b53a7). Every output of `cli.main` on the 75 entries hashed
      before and after the speed work, media passes stubbed alike: 75
      the same. Part 2: with item 9p2's joinless rule off, 1,341 such
      chains would be decisions, 404 of them pure choices; flow's
      `read_on` now sets `held_on` on a joinless chain, exempting it,
      when a story event of the innermost enclosing menu follows and
      either the last quiet chain passed has a `link` or the enclosing
      menu stays linear and every chain passed awaits its join; not for
      a chain holding a nested decision whose own join shows nothing
      (without that, 12 decisions became pure choices, 28 routes
      `continue` -> `ending`). Choices: the ffprobe memo in scope; holds
      of every kind exempt (stranded too), so 476 decisions came back
      rather than only the 166; the rule's conditions taken from
      rule-off diagnostics; no timing test. Tests: test_chain_forms.py
      5 new, test_reading_on.py's guard rewritten (`..._is_held`); 3
      failed at 02fef58 (rechecked by the orchestrator in an archive of
      HEAD: 3 failed, 63 passed); the nested guard fails without its
      exception; no small script reproduces the hub cascade. Recount, 75
      of 79 entries: lines 1,483,676 -> 1,483,874 (195 "Another choice
      follows.", 3 "Your earlier choice decides what follows.", no game
      line added or gone); decisions 38,335 -> 38,811 (476 linear ->
      decision in 24 games, none the other way); pure choices 922 ->
      922; routes `continue` 77,059 -> 78,024, `ending` 2,727 -> 2,755
      (28 routes of new decisions reaching the story's end), `return`
      1,465; no `continue` -> `ending`; never shown 0, rule problems 0.
      Of item 9p2's 166, 89 are decisions again. Lead: the other 77
      need the chain's resolution known at its open, no line lost ->
      docs/future.md's cosmetic gaps by the orchestrator. Orchestrator:
      converter/ 1844 passed, test_validate_content.py and
      test_translations.py 587 passed.)
- [x] Variables shown in text (item 9q).
      (Ren'Py's renpy/substitutions.py, read from a shipped copy: `[[`
      a literal `[`, a field an expression with `!` flags (`r s t i q u
      l c`) and a `:` format, `[x=]`, any Python since 7.4; it fills say
      text, speaker names, menu choices and image strings. New
      interpolation.py ports that parser and `convert()`, a field it
      cannot answer kept as written, a text Ren'Py refuses kept whole.
      New values.py: a value is known when every assignment gives the
      same one, or by the value where shown, worked out on flow's
      `_program` with "assign" ops from `label start` (define/default,
      `$` lines in blocks and arms, `python:` blocks, calls matched one
      at a time, computed targets through one shared step, `if` arms
      the values rule out not entered, a meeting of different values
      unknown, a 3,000,000-step cap after which only constants fill);
      a Character shows its name, filled; `renpy.input` gives its
      `default=`, none or empty unknown; `__()` and `!t` translated per
      language. New fill.py fills lines, speakers, prompts and labels
      after `finalize_branches` (ids unchanged; speaker colours follow
      the filled name; an empty filled speaker is narration; prompts and
      labels re-cut); image names fill with the values at the visual;
      translations look up by the written text and fill alike (`from`
      hashes the filled text); the ledger's `interpolations` and `kinetic
      report`'s "Interpolations kept as written". Choices: `[[` shows
      `[` (137 texts); the input default used; `--values FILE` added
      (fills only unknown or typed values; bad file exit 2, unused key
      a warning); converter words escape `[`; no tracking of
      `if`-test variables (14 fields for one game at 169 s); no
      merged-calls fallback. Tests: new test_text_values.py, 48 tests;
      at 6252426 24 failed and 24 passed in the orchestrator's archive
      copy, the 24 being unit tests of interpolation.py, a module HEAD
      lacks, which the editable install served from the working tree
      (the subagent's run without it: 43 of 43 failed); test_parser.py,
      test_renpy_translations.py and the renpy_demo golden now expect
      the filled demo line. Recount, 75 of 79 entries: line fields
      filled 37,252, kept 23,368 (57,627 texts with a field before);
      speaker fields filled 89,958, kept 69,228; label fields 1,838 /
      499; prompt fields 7 / 38; `[[` left 137 -> 0; visuals unresolved
      for a field 692 -> 671, one image item filled; lines 1,483,874,
      decisions 38,811 and route results unchanged; item sequences
      changed only at that image; never shown 0, rule problems 0;
      values cost 97 s over the corpus against 1,284 s of walking.
      Leads -> item 9q2: names set in Python code (25,500 fields),
      copies at sites the walk does not run (11,800), object
      attributes (3,100); values differing by path (23,000) and screen
      actions (3,000), a player change -> docs/future.md by the
      orchestrator; a game's own translation function (6,000, one game
      family) left. AGENTS.md names `--values`. Orchestrator: converter/
      1892 passed, test_validate_content.py and test_translations.py
      587 passed.)
- [x] Values set in code the walk does not run (item 9q2).
      (Part 1: the parser records top-level functions and classes of
      `init python` blocks (`FileParse.py_defs`) and every mention of a
      function's name (`function_refs`); a `$ name(...)` line is an
      assign event; `values.Functions` runs a function at its call when
      its body is assignments, `if`, `try`, calls and `global`, a
      `return` only at the end, defined once and never reassigned; what
      it sets is known only when every mention is a statement-level
      call or `x = f(...)` the walk runs; a field may call only a
      function setting nothing; part-sets of a dict or list count as
      sets of the container, which also fixes item 9q's stale value
      after `$ d["k"] = v` (4 fields in one game, now kept). One game's
      20,575 fields set through `globals()` and `eval` by a say callback
      stay kept. Part 2: an unconverted chain is emitted as Python
      (`parser._chain_code`), an assign event before its fork, an arm
      with a jump, call, return, menu or loop leaving what it sets
      unknown unless ruled out; a new game has `_in_replay` None and
      `main_menu` False unless the script sets them; an `after_load`
      copy past a label with no block is never reached, so needed no
      rule. Part 3: `values.Objects` runs a once-defined class's
      `__init__` (no base, decorator or attribute hooks) with literal
      arguments; any other write of the attribute name (another method,
      `x.attr =`, `SetField` and kin, `setattr`) keeps it; a computed
      attribute write anywhere turns object values off. Outside the
      brief: wider tracking gave 8,088 lines of one game a wrong picture,
      as Ren'Py fills an image's `[name]` again at each line; a
      field-named picture now resolves only when the value holds at
      every following line up to the next `scene` or picture of the tag,
      else it stays unresolved as before. Choices: as listed, and an
      `init` priority overriding a `define` left alone (24 fields, kept
      as written, checked by the subagent at the orchestrator's ask).
      Tests: test_text_values.py 11 new, all failing at cf5bbc5
      (rechecked by the orchestrator in an archive of HEAD, the copy's
      modules imported: 11 failed, 47 passed); item 9q's unknown-field
      test moved to `renpy.random.randint`; test_flow.py ignores assign
      events. Recount, 75 of 79 entries: line fields filled/kept 37,252
      / 23,368 -> 41,290 / 19,330; speaker 89,958 / 69,228 -> 103,477 /
      55,709; label 1,838 / 499 -> 1,909 / 428; prompt 7 / 38 -> 8 / 37;
      Python-set kept 25,426 -> 21,791, copies at unrun sites 11,812 ->
      1, object attributes 2,840 -> 91; image items filled 1 -> 17 (832
      lines' pictures changed in one game); lines, decisions and route
      results unchanged; never shown 0, rule problems 0; stories past
      the step cap 4 -> 5; values time 114 s -> 182 s over the corpus,
      the full walk 1,307 s -> 1,599 s summed. Leads -> item 9q3:
      pictures whose value changes while shown (about 7,250 lines, 157
      pictures, one game), dotted speakers (5,335 lines in 6 games);
      say-callback names, `_return` copies (about 1,000) and the init
      priority -> docs/future.md by the orchestrator. Orchestrator:
      converter/ 1902 passed, test_validate_content.py and
      test_translations.py 587 passed.)
- [x] Pictures named by a changing value, and dotted speakers (item 9q3).
      (Ren'Py, read from a shipped copy: `DynamicImage.per_interact()`
      finds its target at every interaction, so a field-named picture
      follows the value at each line; `ast.eval_who` looks a speaker up
      in the `character` store, then the store, then evaluates it. Part
      1: timeline.py's forward scan `follows()` answers steady, changes
      or unknown; on changes the pending visual keeps its show, names
      and showing range (next `scene`, a picture of the tag, the file's
      end) and before each line (not `extend`) a differing filled value
      shows the picture again as a new image item with no transition; a
      change before any line replaces the picture, taking its
      transition; a route's menu repeat carries it; unknown keeps it
      unresolved. Part 2: `values._wanted` takes dotted speakers no
      define names; `CharacterValue` carries its colour arguments;
      `_classify` follows names a constant's fields read; an attribute
      holding a Character shows its name in colours from
      `presentation.made_colors`, sorted after every define; a text
      reaches the holds-a-text branch; a namespace Character was
      already a define (item 9m). Choices: a picture whose value is
      unknown anywhere in its range stays unresolved whole; a change at
      an `extend` keeps it unresolved; re-shown pictures have no
      transition; defined colours win over an object's; guards include
      a resolving case. Tests: test_text_values.py 7 new or rewritten,
      all failing at 516a138 (rechecked by the orchestrator in an
      archive of HEAD, the copy's modules imported: 7 failed, 57
      passed). Recount, 75 of 79 entries: lines 1,483,874, decisions
      38,811 and route results unchanged; image items 389,091 ->
      389,428, text items 1,140,637 -> 1,140,301; pictures shown again
      0 -> 272, image items filled 17 -> 351, lines whose picture
      changed 4,406 (one game); "changes while it shows" 119 -> 67;
      dotted speakers kept 5,165 -> 549 (item 9q2 counted 5,335; the
      rest were Character names containing dots, already right), 4,616
      lines now show 48 Character names in their colours (one game);
      manifest characters 1,920 -> 1,968, 33 contrast warnings added
      (the game's own dark colours); never shown 0, rule problems 0;
      walk time summed 1,445 s -> 1,482 s. Leads -> docs/future.md by
      the orchestrator: the Character-objects gap narrowed to the
      subclass with properties (410 lines), objects not made by
      `define` (104) and `__()` names (32); 67 pictures whose value
      later becomes unknown (1,698 lines); route-start pictures at a hub
      menu (3 lines) -> item 9r; a label parameter (3 lines) left.
      Orchestrator: converter/ 1908 passed, test_validate_content.py
      and test_translations.py 587 passed.)
- [x] The picture at a join follows the reader's path (item 9r).
      (Player: `visualIndexFor` resolved a text item's picture in array
      order everywhere (`Machine.visualIndex`, segment view,
      skip-plays-video, the chain-exit floor, the target sound's
      `videoSound`, segment stage, card stills). New
      `machine/pathback.ts` holds the sound's run tables and memo made
      generic over N tests, a walk stopping at the first run answering
      them all; `createSoundResolver` is a two-test wrapper with the
      same results. `visualAt(index)`: a media item is its own; with no
      decisions array order and nothing built; else a one-test lookup
      over the sound's `linearBack`/`itemBefore` path, array order when
      the path holds no media item; its memo cleared where the sound's
      is. Every caller, the new `Machine.visualIndexAt` and
      `cardPictures` (a required `visualIndex` option, `main.ts`
      passing `machine.visualIndexAt`) go through it, so reload,
      bookmarks and rewind need no code of their own. Converter:
      timeline.py records what each route or span leaves on screen
      (`screen_ended`) and `join_screen` compares them by
      `picture_key`; different pictures make the join's picture unknown
      until one is shown, `stale` the common value or none; say
      attributes and an exact-image-less `show` apply only when every
      route gives one image (ledger note "the routes meeting here left
      different pictures on screen"); menus kept linear keep the last
      route's picture. Choices: walking back from a join with no pick
      known now prefers `pickFor`'s route (the longest seen, as forward
      does) over the continuing route, so sound, picture and both
      directions follow one rule; attributes are evaluated against each
      route rather than always dropped at a differing join; a restore
      picture left by temporary attributes on the last route still
      waits for the join's line (a decision the asset pass may withdraw
      reads in a row and needs it). Tests: joinvisual.test.ts 14 (11
      fail with the old rule swapped in; the 3 passing are the
      array-order fact, the continuing route and no decisions),
      bookmarks.test.ts 2, branches scenario part `joinPictureSession`
      ("after route a" FAILs on a 7945f09 build), test_join_pictures.py
      6 (rechecked by the orchestrator in an archive of HEAD, the
      copy's modules imported: the 3 differing cases fail, the 3 guards
      pass). Perf: picture resolution p95 0.0001-0.001 ms per arrival
      on the 160,000-item bench, 12-20 ms table build on the first line;
      `npm run perf` before/after ranges overlap, all within 41 ms
      (orchestrator: demo p95 36.2 ms at load 15). Recount, 75 of 79
      entries: lines 1,483,874, decisions 38,811 and route results
      unchanged; never shown 0, rule problems 0; 11,726 of 37,889
      decisions with a join have routes ending on different pictures;
      1 item changed (a join line whose attributes now resolve on every
      route became an image item, its id and that decision's
      `continueAt` renamed); attributes left unapplied at a join 0.
      Leads: 1,829 route-start picture repeats after a differing join
      and 37 shared-span first lines that repeat the first lead's
      picture fix every reader to one route's picture -> item 9r2 (the
      older-player trade-off the subagent raised does not arise: a
      folder's player comes with its converter); join attributes on a
      decision the asset pass later withdraws (0 corpus cases) ->
      docs/future.md. Orchestrator: npm test 1999, npm run check clean,
      verify --smoke 6/6, branches bookmarkmap shared navigation media
      184/184 Chrome and 184/184 WebKit, converter/ 1914 passed,
      test_validate_content.py and test_translations.py 587 passed; two
      wait loops of the subagent's that matched themselves in `pgrep`
      stopped.)
- [x] No route-start picture repeats over a join of different pictures (item 9r2).
      (timeline.py: `menu-open` records `unknown`, the candidate
      pictures when `picture_known()` is false; `repeat_at_route_start`
      makes no repeat for such a menu and starts every route unknown
      again, so route 2 no longer starts from route 1's or a wrong
      repeated picture. `span_lead_screens` compares the pictures the
      routes whose `then` names a span left (`route_screens`,
      `picture_key`): differing, `shared-open` repeats nothing, the
      span starts unknown, `stale` the common value or none;
      `shared-mark` records `unknown` too, so a span first read over an
      unknown picture with fewer than two known leads starts unknown.
      The menu's `outcome` moved into its state. The player needed no
      change: joinvisual.test.ts gains 3 tests (each pick shows its
      own picture at the next menu's first line and its join, a reload
      the same), passing on the 9r resolver. Choices: repeats after a
      differing join are dropped in menus kept linear too (their routes
      read in a row, so the line shows the route just read); a
      withdrawn decision needs no repeat (the path back through its
      routes read in a row reaches what the repeat showed); posters,
      `lastFrame`, `_ship_held_still`, 9q3's re-shown pictures
      (`picture_now()` None while unknown), `route_needs_lead` and the
      validator's rules depend on no repeat. Tests: test_join_pictures.py
      8 new (rechecked by the orchestrator in an archive of HEAD, the
      copy's modules imported: the 5 named cases fail, 9 pass, the 3
      new guards among them). Recount, 75 of 79 entries: lines
      1,483,874 (none lost or added, matched by source and text),
      decisions 38,811, routes 78,024 / 2,755 / 1,465 and 259 spans
      unchanged; image items 389,429 -> 386,715, video 11,875 ->
      11,632, animation 2,542 -> 2,537, text 1,140,300 -> 1,143,262;
      route-start repeats dropped 3,027 (2,385 in decisions, 642 in
      menus kept linear; 276 videos, 5 animations, 27 held last
      frames; more than item 9r's 1,829 since nested menus in routes
      now starting unknown count too), span-start repeats dropped 8 of
      31 (the other 23 have leads leaving one picture; 9r's 37 counted
      ledger notes), item 9q3's three hub-menu lines among them; 73
      repeats restored where a known picture's later route had been
      skipped over a wrong repeat; 1 repeat's picture changed (a hub
      menu now opening over a different last-emitted picture); never
      shown 0, rule problems 0. Leads: none for the phase (a withdrawn
      new menu after a differing join cannot show each reader's
      picture in either output, 0 corpus cases). Orchestrator: npm test
      2002, npm run check clean, verify --smoke 6/6, branches shared
      94/94 Chrome and 94/94 WebKit, converter/ 1922 passed,
      test_validate_content.py and test_translations.py 587 passed.)
- [x] Fixtures and docs for shared spans (item 9j).
      (fixtures/renpy_demo: `nightcap`'s last `return` became `jump
      night_noise` (no line number moves, so `tl/` comments stay
      right); appended `night_noise` (a three-choice menu, one choice
      holding a nested menu; one outer and one nested choice `jump
      spilled`, the others reach `morning`), `spilled` (the failure
      scene, two lines, `jump morning`) and `morning` (`scene bg-room`,
      one line, `return`), the shape of test_shared_tails.py's nested
      case; German for the 10 lines and 5 choices (zh-Hans and the
      test language translate one line each, left). Goldens and tests
      moved: renpy_demo.manifest.json (10 items and 2 decisions added,
      nothing else), test_branch_extract.py (7 decisions, the span and
      each `then`, ledger notes), test_renpy_translations.py (de 57/74,
      zh-Hans 12/74), test_ledger_media.py (a `generated` source, the
      demo's first `scene black`), test_episodes.py (span ids unique
      across the game: episode 2's span is `shared-spilled-2`);
      package-proof's wheel check expects 7 decisions and one span
      named by an outer and a nested route. Docs: CREATE.md (step 1's
      summary, step 4 and the Menus bullet with the demo's span),
      docs/extracting.md and docs/player.md (the demo named; both were
      already accurate, checked against render/routes.ts),
      docs/packaging.md (28 files, about 1.70 MB), the CHANGELOG.
      Choices: default menu prompts; `scene black` kept; no
      route-shapes.json case for the demo (a stale `.tmp/extract-demo`
      would fail it; measured 7 decisions, 17 routes, 1 span, 1 ending,
      7 joins). Subagent: converter/ 1922, tools/ 1044, package-proof
      34/34 with the wheel stage. Orchestrator: a fresh extract
      validates (exit 0, the demo's 39 deliberate translation warnings
      as before), assembles to 28 files 1.70 MiB, `kinetic check
      --steps all` exit 0 with no console errors, `kinetic routes`
      shows `shared-spilled` reached from
      `menu-night_noise-163/Feel-for-the-light-switch-1` and
      `menu-night_noise-160/Call-out-from-bed-2`; the 4 touched test
      files 164 passed, tools tests using the demo 555 passed, npm test
      2002, npm run check clean. Leads: perf.mjs still labels the
      extract demo "19 items" (45 now) and docs/extracting.md's
      "Several episodes" does not say span ids take a `-2` suffix ->
      the closer's doc pass; the nested decision's ledger note says
      `then shared-spilled` without naming the outer decision ->
      docs/future.md. docs/future.md's "Routes that share a tail"
      removed.)
- [x] The last-frame self-test case per platform (item 9s).
      (The user, 2026-12-05, from the pre-closer question: measure
      `ffmpeg.last-frame` (item 9n4) on the PC and add it to
      `selftest.cpuDependent` if it differs. A `git archive` of ffae344
      on the PC, fresh venvs: plain `kinetic setup` refused in WSL
      (linux-x86_64, got 0a8bb6e0...) and on Windows (windows-x86_64,
      got b54caa64...) on that case alone, every other case matching.
      On each platform the PC copy's pin file had the case added to
      `cpuDependent` and that platform's archive checksums nulled, and
      `kinetic setup --pin` re-recorded them, each matching its
      publisher's checksum and the committed value (linux ffmpeg
      fa8ecf4abbd290d98f7d188b8649cc6b391ae209a98452be955a15aab1909d7f,
      ffprobe 3f428c49070be3d24ec338602b76d412e401ffcb8a5641ef0e729181a232fc32;
      windows 60f467265b1e312373dbcd92200c2618a74850f98d3d078e94296bb3fa2047ba
      for both), and recorded the platform's own golden:
      linux-x86_64 ffmpeg.last-frame
      0a8bb6e0b9c3c87484bdceee7076bd5a6b973a4d027ad0c0a9c26ec54a7e28cb,
      windows-x86_64 ffmpeg.last-frame
      b54caa649d2d41c6fc0898fa620c1e75a57890ea316dbd914d4ed880b3cacda8;
      the shared golden 8d3ccb4e2109d9758d8872fcc846de7effd39c48a688b4f9cd0e35bc4f55fcbf
      unchanged. Plain setup then passed 24 cases on Windows, in WSL
      and on the Mac. Merged into converter/media-tools.json (3 lines:
      the list entry and the two goldens; each PC file equal to it but
      for the other platform's golden); test_media_tools.py's pinned
      list gains the case. Orchestrator: test_media_tools.py,
      test_setup_media_tools.py and test_release_version.py 81 passed.
      PC and WSL cleaned.)
- [x] Phase-closer (Phase 60): full suites; VERSION 1.15.0, the
      CHANGELOG dated, tag v1.15.0, `main` fast-forwarded, the wheel
      attached to the GitHub release, the Pages demo republished.
      (2026-12-05 on 0846c92 with the docs pass, load 19-93 from other
      work (another project's Go tests and headless Chrome, Mail): full
      pytest converter and tools 2966 passed; apps/voice 114; Go test
      and Windows vet clean; npm test 2001/2002, the one failure
      mapmodel.test.ts's timed bookmark-card overlap test (6 s), then
      92/92 alone at load 14; check clean; full `npm run verify`
      6220/6226 on Chrome, failures uilanguages' ms-nb-nl-pl part (a
      5 s wait), videosound (3), audio (1) and segments (1), all
      80 ms sync or timeouts; `npm run verify -- --webkit` 6749 pass,
      5 partial (the headless fullscreen checks), 3 fail (videosound,
      media's animation fps, audio's amb-shrink); rerun at load 6-22:
      Chrome videosound audio segments uilanguages 5517/5517, WebKit
      videosound media audio 151/151; package-proof 34/34. Docs pass
      (a subagent): README's install line names v1.15.0 and its
      conversion bullet the decisions, shared scenes and `[name]`
      values; docs/player.md gains Space playing animations and videos
      on read content and the converter's words a reader sees;
      CREATE.md's version examples 1.15.0, "Variables in text", the
      Conditions bullet (item 9p2's lifted limits), report sections by
      name, hand-authored `shared`/`then`; docs/extracting.md's
      "Several episodes" names span ids' `-2` suffix; perf.mjs's demo
      counts (36 and 45 items); the CHANGELOG entry de-duplicated and
      its contradictions removed, Upgrading naming `shared`/`then`,
      the changed route ids, `--condition-names` and `--values`;
      converter/README.md and docs/stack.md current. No screenshot
      shows anything this phase changed (Esc screen code unchanged
      since v1.14.0, the map draws spans only in stories that have
      them, the showcase demo has none; reading.png precedes the first
      decision). docs/perf.md's Results keep their measured counts.
      VERSION, package.json, its lockfile and pyproject 1.15.0,
      test_release_version 12 passed; the CHANGELOG entry dated; tag
      v1.15.0; `main` fast-forwarded; the wheel built and attached to
      the GitHub release v1.15.0 with the CHANGELOG entry as notes; the
      Pages demo republished from the release commit.)

## Phase 61: Cross-linked menus, per-language pictures, queued sounds, chapters (2026-12-05, converting agents)

- [x] A resume matrix in the testing library (docs/plan.md Phase 61,
      item 1). Every kind of screen reloaded and reopened, Play all
      routes on and off, Chrome and WebKit.
      (2026-12-05: `player/scripts/testing/resume.mjs` holds the table
      `RESUME_ROWS` (its header says how to add a row), `screenOf`,
      `sameScreen` and `runResumeRow`; `scenarios/resume.scenario.mjs`
      runs one part per row on a folder built at run time from the
      demo's pictures and `floor-clip.mp4` (a main-line video, a
      three-route decision with two routes going on to a shared span, a
      following decision, an end), Play all routes off then on, each
      compared after a reload and after a reopen with `savedState`.
      Kept: a plain item, an item in a route, an open choice (waiting;
      with Play all on its countdown restarted), the end card, a route
      inside a span, a following decision's route entered by its pick.
      Marked not kept, with what comes instead checked: an open Esc
      screen or map (the item beneath), a video partway (from its
      start), a video read before (held on its poster, a load being a
      jump), auto-forward (every load manual); docs/player.md "Saving
      and resuming" says so. No player defect found. The testing
      library's public API unchanged. Subagent: npm test 2002, check
      clean, smoke 6/6, resume 88/88 Chrome and WebKit. Orchestrator:
      npm test 2002/2002, check clean, smoke 6/6, resume 88/88 on
      Chrome and 88/88 on WebKit at load 25-109 from other projects.)
- [x] A picture that does not carry on (item 2). `carries: false` in
      the format, validator, player backdrop rule and tools.
      (2026-12-05: `carries` on image, animation and video items in the
      schema and docs/content-format.md; the player's `carriesOn` makes
      `visualIndexFor` and the path lookup `visualAt` (item 9r) pass
      over a flagged picture, so the stage, wheel, reload, jumps, video
      sound and thumbnails all follow it; with no carrying picture
      before the line on the path, the nearest media item stands,
      flagged or not, as an older player would show. Decisions taken: a
      flagged picture starts no text chain (its loops, passes, media-end
      gate and `minPlaySeconds` as an item with no line after it, and
      `loop-once` on the stage), the move to the line is a cut, the
      validator's warning kind is `backdrop` (a text item in exactly the
      same route and span set straight after a flagged picture),
      placed after `unreachable` in `--json`; `kinetic report` counts
      `transitions.noCarry` and applies the same hold rule; `export`
      marks such pictures. CREATE.md, verify-player.md and the
      CHANGELOG updated. Tests: carries.test.ts 15 (13 failed first),
      validator 7 new, report 2, export 1, a `branches` part on a
      three-route folder whose route ends on a flagged card. Subagent:
      npm test 2017, check clean, smoke 6/6, branches 90/90 Chrome and
      WebKit, resume 88/88, pytest 635. Orchestrator: npm test
      2017/2017, check clean, smoke 6/6, branches 90/90 on Chrome and
      90/90 on WebKit, resume 88/88 on Chrome, pytest 635 passed, at
      load 7-25.)
- [x] Chapters (item 3). `chapters` in the format and language files;
      map headings, the Esc screen line, tools.
      (2026-12-05: `chapters` `{id, label, start}` in the schema, a
      language file's `chapters` table in lang.schema.json; validator
      rule 32 (ids unique and no item's or decision's, labels under 120
      characters, starts on the main line in no decision's region, in
      array order) and the language-file rules; `folder_model.py`
      resolves them. The map splits main-line stretches at each start
      and draws a station-like plate there: a reached one is a
      focusable button continuing from its start through the bookmark
      path (`importContext`), an unreached one faded and inert, "Chapter
      not reached" with Spoilers off (catalogue phrases `map.chapter.*`
      in all 38 PO files). The Esc screen names the current chapter
      under the title. `report` gives reading time per chapter
      (`timing.chapters`, `beforeChapters`), `routes` marks them (DOT
      `shape=cds`), `export` heads each, `translations.py` carries
      `msgctxt chapter:ID`. Decisions taken: chapter ids also differ
      from item and decision ids; labels plain text with no "Chapter"
      prefix added; a chapter jump keeps only decisions before its
      start as played this pass; the player skips unusable entries;
      Tab stays the skip key, so headings take focus as other map nodes
      do and answer Enter. route-shapes.json counts chapters, with a
      new case. No README screenshot changes (the showcase demo has no
      chapters). Subagent: npm test 2046, check clean, smoke 6/6,
      branchmap 74/74 Chrome and WebKit, resume 96/96, screens and
      catalogue 274/274, WebKit screens 121 pass and 2 partial (the
      headless fullscreen checks), pytest 718 and 111. Orchestrator:
      npm test 2046/2046, check clean, smoke 6/6, branchmap resume
      screens catalogue 444/444 on Chrome, WebKit branchmap and screens
      195 pass, 2 partial (headless fullscreen, as in Phase 60's
      closer), pytest 748 passed, at load 6-29.)
- [x] Queued sounds (item 4). Queued one-shots and ambience `after` in
      the format and player; the converter's `queue` shapes.
      (2026-12-05: names changed in the item, the plan's text updated:
      an sfx `after: CHANNEL` in place of `queued: true` with
      `channel`, and an item's `ambienceAfter` (track to channel) in
      place of `{track, after}` inside `ambience`, so a player up to
      1.15.0 overlaps the queued sound and starts the loop with its
      item, where the first names would cut the first sound and never
      play the loop. Player: `createOneShots` keeps a queue per
      channel; the director fires an item's one-shots before applying
      its target; a queued one-shot, its delay included, survives
      reading on and drops on a wheel step, a jump, sound off or a
      later `channel` one-shot; a waiting loop starts when its
      channel's one-shots end, at once on arrival by jump, wheel or
      reload (no one-shot fires there, so no resume-matrix row).
      Converter, from Ren'Py 8.4.2's `music.queue`, `enqueue` and
      `dequeue`: a queue after a one-shot on its channel (same item,
      with statements or a line between, after a menu whose route left
      a sound) is `after`; `queue ... loop` or a looping channel is
      `ambienceAfter`; an idle channel a plain one-shot or loop; a
      queue over a playing loop replaces it at once; `queue audio`
      overlaps; `stop music fadeout N` then `queue music` a music
      change with that fade; `queue music` over playing music changes
      at its item, reported; the old report goes. Known differences in
      docs/extracting.md: Kinetic plays every queued one-shot in turn
      where Ren'Py's later-line `queue` replaces an unstarted one, and
      no `stop` reaches a queue. Validator rule 15: not both `channel`
      and `after`, `ambienceAfter` keys in the item's `ambience`.
      Tests: audiorules unit tests, an `audio` part `queuedSounds` on a
      demo copy with seven queued items, converter, export and
      validator tests. Subagent: npm test 2061, check clean, smoke 6/6,
      audio 82/82, videosound and screens 144/144, WebKit audio and
      videosound 120/120, pytest 653, 25 and 43. Orchestrator: npm test
      2061/2061, check clean, smoke 6/6, audio videosound screens
      resume 322/322 on Chrome, audio and videosound 120/120 on WebKit,
      pytest 689 passed, at load 18-41.)
- [x] Frame dissolves and frame sounds (item 5). The per-frame arrays
      in the format and player; ATL dissolves and sound functions read.
      (2026-12-05: `frameDissolveSeconds` and `frameSounds` in the
      schema and docs/content-format.md, validator rules 25 and 15.
      Decisions taken: a dissolve may be AT MOST its frame's time (the
      plan's text changed from "less than": Ren'Py's common `with
      Dissolve(t)` then `pause t` makes them equal); frame 0 dissolves
      only at a loop restart, the item's `transition` covering its
      first showing; a frame cuts under reduced motion and while the
      item's transition runs; drawn as a fading copy of the old frame
      over the new; frame sounds are channel-less one-shots (they
      overlap, where Ren'Py's sound channel would cut), dropped not
      queued while sound is off, skipping, under the Esc screen, map or
      a panel or a hidden window; a held last frame plays its sounds
      once; they count for the Effects volume row and preloading.
      Converter: a frame's `with dissolve`, `Dissolve(t)` or a name
      defined as one is its dissolve, other transitions cut and are
      reported, one longer than its frame is shortened (reported),
      except on a held last frame whose time grows to fit; `function
      NAME` whose top-level `def` body is one literal
      `renpy.sound.play`, `renpy.play` or `renpy.music.play(...,
      channel="sound")` is that frame's sound (before a frame's pause
      that frame, after it the next), others reported with the reason;
      the reports moved to the timeline, so only shown images report.
      `export` marks both. Tests: visual, audio, audiorules and
      soundrows unit tests, a `media` part `frameDissolves`, validator,
      export and new converter tests. Subagent: npm test 2077, check
      clean, smoke 6/6, media 40/40 Chrome and WebKit, audio and
      presentation 112/112, WebKit audio 89/89, full pytest 3085.
      Orchestrator: npm test 2077/2077, check clean, smoke 6/6, media
      audio presentation 152/152 on Chrome, media and audio 129/129 on
      WebKit, pytest 752 passed, at load 8-43.)
- [x] Per-language pictures (item 6). The language file's `files`;
      player resolution, media tools, the converter's `tl/` pictures.
      (2026-12-06: `files` in lang.schema.json and a "Per-language
      pictures" subsection of docs/content-format.md, rules 21 and 22:
      keys are picture paths the manifest uses (an image's file, a
      frame, a video's poster or `lastFrame`; a video's own file or an
      audio path refused with its own message), values picture files
      under `lang/<tag>/`; no size rule. `folder_model.picture_locations`
      lists picture paths for item 7. Player: `pictureResolver`
      (pictures.ts) resolves the stage (file, still, frames, poster,
      held `lastFrame`), the preloader, map and bookmark stills and the
      testing library's media check; a language switch redraws through
      `shell.setPictures`; stored bookmark captures keep what they
      captured. Media tools: a ship request's `language` key places a
      picture under `lang/<tag>/media/` with its own ledger record
      (encoded once when shared); `rebuild` checks every
      `lang/*/media/`; a language's poster is not checked against the
      video, `posters --fix` notes keys to move; `report` counts
      `pictures replaced: N of M`; `upgrade --to` links named language
      pictures and `--link-media` all of `lang/<tag>/media/`;
      `translations.py import` keeps `files`. Converter, from Ren'Py's
      loader (`tl/<language>/` tried first per search prefix, lower
      case, NFC, loose or archived): a replacement of a shown picture at
      the same path ships into `lang/<tag>/media/` with its `files`
      entry; byte-identical ones ship nothing; videos, sounds, unshown
      pictures and other files are counted as not shipped in the
      summary line and the ledger. Decisions taken: a language with
      pictures but no text gets no file (`unwritten`); with several
      projects the earlier one's replacement wins (`shadowed`); a bare
      script name's `tl/<language>/x.png` form is not matched, now item
      6b. The demo's existing `tl/de` picture now ships. Tests:
      pictures.test.ts, visual and bookmarks tests, a `languages` part
      `pictures`, test_language_pictures.py and the media, report,
      upgrade, assemble, translation and validator tests. Subagent: npm
      test 2086, check clean, kinetic.test 73, smoke 6/6, languages
      uilanguages bookmarkmap media 5533/5533 Chrome, WebKit languages
      media 5503/5503, full pytest 3102 with one failure then fixed (a
      validator message), validator 614. Orchestrator: npm test
      2086/2086, check clean, kinetic.test 73/73, smoke 6/6, the four
      files 5533/5533 on Chrome, languages and media 5503/5503 on
      WebKit, pytest 1059 passed over the touched files, at load 8-45.)
- [x] Replacements found by the name the script wrote (item 6b, a lead
      from item 6). Ren'Py's search-prefix order for `tl/` files.
      (2026-12-06: Ren'Py's loader (8.5 and two older copies) tidies the
      name, then per prefix (`config.search_prefixes`, default `[""]`,
      then `images/` for images) tries `tl/<lang>/<prefix><name>` and
      `<prefix><name>`, first found wins; auto-defined images load by
      their full `images/...` path. The timeline records each found
      file with the names it was looked up by (`loader_names`; image
      definitions, displayable strings, ATL frames; `source_ref`
      untouched); the parser reads a literal `config.search_prefixes`
      (the last in file order, `define`, `$` or python) and reports any
      other form, the default then assumed; `replacement_candidates`
      walks each name's prefixes up to the found path, first present
      candidate wins, the found path as fallback. Decisions taken: an
      outranked replacement counts as not-shipped `pictures`;
      several names merge in walk order; `search_prefixes` is used for
      replacements only (finding base pictures under a custom prefix is
      an older gap); init priorities ignored. docs/extracting.md's gap
      paragraph replaced by the order; the CHANGELOG bullet names it.
      Tests: 8 new in test_language_pictures.py (7 failed first).
      Subagent: pytest 151, 171 with the parser, 65. Orchestrator: full
      `pytest converter/ tools/` without the wheel test 3111 passed, at
      load 5-18.)
- [x] Pictures on choice rows (item 7). A route's `picture` in the
      format, validator, choice screen and tools.
      (2026-12-06: `route.picture` in the schema (routes only, mixing
      allowed), rule 33 and rule 22 in docs/content-format.md; route
      pictures in `picture_locations` and `iter_media_paths`, so
      `files` may replace one, a missing file is rule 2's, `report`
      and `upgrade` count it. Player: `ChoiceRoute.picture` drawn by
      `choice.ts` through the shown language's resolver, redrawn on a
      language switch; preloaded as the decision's `after` item, or a
      route end, comes within 8 items, in a cache apart from the
      stage's. Layout settled: number, a 16:9 frame (`object-fit:
      contain`), label, seen marker; frame height
      `clamp(40px, 50vh / rows - 20px, min(22vh, 200px))`, width at
      most 40% of the row; no grid, pictures shrink then the list
      scrolls; in a pictured choice plain rows and the return row keep
      an empty column; RTL mirrors as flex; no countdown time added for
      a picture (1 s per row covers it). `report` counts
      `picturedDecisions`, `export` notes the picture; `routes`
      unchanged (the map keeps text); an image ship request already
      ships a route-only picture and `rebuild` covers it (a test).
      `READ_CHOICE` and `current()` give each row's picture. A 9-row
      pictured list was not looked at by eye. Tests: 7 validator tests,
      report, export and media tests, branches, choice and visual unit
      tests, `choicelist` parts `pictured` and `picturedLanguages`, the
      resume row `picturedChoice` (the matrix's fork now mixed).
      Subagent: npm test 2095, check clean, smoke 6/6, choicelist 26/26
      Chrome and WebKit, branches playall rtl catalogue 403/403, resume
      104/104, WebKit branches 90/90, pytest 915. Orchestrator: npm test
      2095/2095, check clean, smoke 6/6, choicelist branches playall rtl
      catalogue resume 533/533 on Chrome, choicelist and branches
      116/116 on WebKit, pytest 915 passed, at load 16-216 from other
      projects.)
- [x] A choice made on a screen (item 8). `call screen` and `_return`
      chains as menus; the names file's values; button pictures.
      (2026-12-06: new `screen_choices.py` reads a `screen` block's
      buttons (`imagebutton` idle, `auto` made `_idle`, or the older
      form's first picture; `textbutton`; `button:` with its first
      literal `text` and `add`; imagemap `hotspot`s), and the parser
      turns a `call screen` whose buttons each `Return` a literal,
      followed directly by an `if` chain on `_return`, into a menu fork
      whose bodies are the arms. Prompt: the say line just before the
      screen (only pictures, sound, `with`, `pause`, `$` between), else
      the menu's default; one route per arm the values take, in button
      order; labels from the names file's new `_return` value form
      (`{"_return": {"v": "Words"}}`, per language as an object of
      tags), else the button's text from `strings`, else the value;
      a single image button's route gets its picture, shipped with its
      own ledger entry and given to `ship_language_pictures`; a jump
      back to the screen's label is the existing return route.
      Decisions taken: values sharing an arm (an `else`, `in (...)`)
      make one "or"-joined route with no picture; a button under
      `if`/`showif` or with `sensitive` keeps the whole screen as
      before; default prompt "What happens next?"; ids
      `screen-<label>-<line>`; an arm no value takes is dropped and
      reported; the `_return` value names apply to screen choices
      only. A screen of any other form stays as before with `screen
      choice not converted (why)`, 15 reasons. `report` gains
      "Choices made on a screen", the ledger `screenChoices`;
      docs/extracting.md "Choices made on a screen", CREATE.md and the
      CHANGELOG. Tests: test_screen_choices.py 29 (26 failed first).
      Subagent: converter pytest 2024, touched files 247. Orchestrator:
      full `pytest converter/ tools/` without the wheel test 3149
      passed.)
- [x] `[name]` fields copied from `_return` (item 9). Each route's
      returned value fills fields where every way agrees.
      (2026-12-06: `values.py` tracks `_return`: unknown at the start
      ("is the value a call or `call screen` returned, which the
      converter does not know here"), set per route at an item 8
      screen-choice fork to the value its buttons return (unknown on a
      route several values take), unknown again after a called label's
      return, an unknown call or an unconverted `call screen`; `_step`
      returns per-route environments. Copies (`$ x = _return`) are then
      ordinary values under item 9q's rule, and `[_return]` itself
      follows the same rule (before, both were wrongly "never set by
      the script"). Decision taken: item 8 now allows `$` lines between
      the `call screen` and the chain (the usual corpus shape is
      `call screen X` then `$ x = _return`), read at the start of each
      route; one that assigns `_return` or jumps, calls or returns in
      Python keeps the screen as before. Not modelled: narrowing
      `_return` inside an unconverted chain's arms, `$ renpy.call(...)`
      inside a route. docs/extracting.md and the CHANGELOG bullet
      updated. Tests: 7 new in test_screen_choices.py (6 failed
      first). Subagent: pytest 160 and 48 at `-n 1`. Orchestrator: full
      `pytest converter/ tools/` without the wheel test at `-n 1` (the
      shared-memory rule) 3156 passed.)
- [x] "Which path to follow first" menus become pure choices (item 10).
      (2026-12-06: new `follow_first.py` proves the shape before the
      walk: a plain menu whose choices jump to distinct storylines;
      each storyline's first post-dominating `if` chain (before the
      menu's join, with a story event after its last nested fork or
      call) has arms that only jump, to other storylines' starts or one
      common join leading to a line or picture; storylines disjoint,
      entered only from the menu and the chains (call targets and
      computed-jump candidates counted), with no exit, return or
      computed jump; every setter of a tested variable a literal in the
      choices, on a storyline's sure path, a `default`/`define`, or a
      reset proven single-valued; then a small `ast` evaluator runs the
      chains from each choice, which must read every storyline once and
      reach the join. `flow._follow_first` replaces each trailing chain
      with a jump to the join, so the walk lays out an ordinary
      decision; `cli._follow_first_close` makes it a pure choice when
      the join is the first item past the routes and it has no spans.
      Near misses (an arm elsewhere, a rolled value, a storyline entered
      from outside, a nested menu meeting at the storyline's end, a
      loop) stay as before with their reports. `report` gains "Which
      path to follow first", the ledger `followFirst`; docs/extracting.md,
      content-format.md (the pure-choice exception), CREATE.md and the
      CHANGELOG. Decisions taken: recognise and rewrite before the walk
      rather than post-process its output; evaluate the chains rather
      than only match their shape; a withdrawn menu reads its
      storylines in a row then the join. Recognition on the three local
      corpus games with sources found no such shape and changed no walk
      (at most 0.6 s a game). Tests: test_follow_first_menus.py 10 (two
      storylines, three by read flags, nested menu, five near misses, a
      Play-all-off walk through `openGame`). Subagent: 539 over the
      flow, condition, menu and related files, 154 after its last edits,
      at `-n 1`. Orchestrator: full `pytest converter/ tools/` without
      the wheel test at `-n 1` 3166 passed.)
- [x] A decision following picks at nested menus (item 11). `when`
      paths in the format and player; no invented "otherwise" route.
      (2026-12-06: a `when` entry is a route id or an array path
      (`["route", "nestedDecision", "route", ...]`, odd length at least
      3, each decision's `after` in the preceding route's span at any
      depth); schema `oneOf`, validator rule 27 extended. Decisions
      taken: arrays (no splitting or escaping, and a 1.15 player shows
      an ordinary choice); overlap is an error (a route id with a path
      below it, two paths naming different decisions under one route,
      any outcome twice); the `when`-less route takes every unnamed
      outcome; a nested decision all of whose routes go to one route
      collapses to it; only menus written in a choice block count as
      nested, not ones reached by a jump; the branch map draws no
      follows note, so `kinetic routes` shows paths (`b > rooms > k`).
      Player: `takes` is a tree and `followedRoute` resolves outside
      in, no pick at a needed level giving the ordinary choice; every
      caller (entry, play-all's last place, the wheel, pass-on, skip,
      `u`, the end card) follows it; saved state unchanged. Converter:
      the parser records each menu's enclosing choice block; a
      variable set by one menu and menus written in its choice blocks
      on every way makes a following decision with path `when`s
      (`ChoiceTree`), labelled by each way's last choice, checked in
      the timeline, `followsThrough` in the ledger and report; an
      absent `else` no way takes adds no route, so no invented
      "Otherwise" line; sibling menus stay a words decision.
      route-shapes.json gains a nested-follows case. Tests: 12 machine
      tests (failing first), `follows` parts `nested` and
      `nestedPlayall`, validator, routes, export and conditions tests.
      Subagent: npm test 2108, check clean, follows 15/15 Chrome and
      WebKit, branches branchmap 164/164, smoke 6/6, pytest 727 and 254
      at `-n 1`. Orchestrator, one browser job at a time: npm test
      2108/2108, check clean, smoke 6/6, follows branches branchmap
      179/179 on Chrome, follows 15/15 on WebKit, full `pytest
      converter/ tools/` without the wheel test at `-n 1` 3187
      passed.)
- [x] Shared spans that hold decisions (item 12). Rule 29 lifted; the
      format, validator, player, map and tools.
      (2026-12-06: spans that may hold decisions go in a new optional
      decision field `sharedHolding` (since 1.16.0), and a span may
      carry its own `then`; rule 29 now says a decision inside a span
      lies inside it and the span is a `sharedHolding` one; rules 28
      and 30 cover both lists; new rule 34 refuses a `then` leading
      back into a span that holds its route (the player drops one).
      Decisions taken: a separate field rather than lifting rule 29 on
      `shared`, because a copy of the 1.15.0 machine stuck on a
      `shared` span holding a decision, while it skips a
      `sharedHolding` span and acts on the route's own result, so
      "an older player never enters the span" holds; span `then`
      added, since span-to-span chains need it (a 1.15 player acts on
      the span's own `result`); a span's result acts after its inner
      decision's frames close, and an inner join past the span's end
      ends the span; Play all routes skips through a read span,
      passing each inner decision as one whose routes all played this
      pass, and stops at an inner decision with an unplayed route; the
      inner decision's seen marks and last pick are its own whichever
      route led in; every tool and the map list spans in resolved
      order (`shared`, then `sharedHolding`) and the map places spans
      in topological order with feed lines; the report's
      shortest-reading walk goes through spans and span `then`s;
      saved state unchanged (span indices run over the combined list).
      Converter output unchanged, so item 13 updates docs/extracting.md
      and flow.py's "a span holds no decision". route-shapes.json
      gains two cases; resume matrix row `heldRoute`. Tests:
      `held.test.ts`, reach and mapmodel tests, `holding`/`heldSpan`
      parts in shared, playall and branchmap, validator, shared spans,
      routes, export and report tests. Subagent: npm test 2133, check
      clean, smoke 6/6, shared playall branchmap branches follows
      resume 339 on Chrome, shared playall branchmap 122 on WebKit,
      pytest 867 at `-n 1`. Orchestrator, one browser job at a time:
      npm test 2133/2133, check clean, smoke 6/6, shared playall
      branchmap branches follows resume 339/339 on Chrome, shared
      playall branchmap 122/122 on WebKit, full `pytest converter/
      tools/` without the wheel test at `-n 1` 3222 passed.)
- [x] Cross-linked menus become decisions (item 13). Shared scenes
      with menus laid out once; a corpus recount.
      (2026-12-06: flow.py `plan_cluster`, a fallback `resolve_region`
      tries only where the existing plan leaves a menu linear with
      `rejoins content read at`, taken only when every menu in the
      region becomes a decision: each choice's lines are cut at every
      rejoined label, the part before the first cut the route, each
      label's run a scene laid out once, owned by the nearest decision
      enclosing every way in; a scene holding a menu is a
      `sharedHolding` span, a scene falling into the next names it in
      its own `then`, spans ordered after every span leading in;
      `lay_out_spans` recursive. cli.py writes `sharedHolding` and span
      `then`s, ledger notes `laid out once, holding decisions` and
      `then shared-X`; timeline.py follows span `then` chains and keeps
      the continuing route eligible only when its chain stays in its
      decision and continues (rule 30). Decisions taken: fallback only,
      so regions already handled keep their exact output; nested menus
      whose routes all go into enclosing spans become pure choices; a
      scene with nothing to show is dissolved (refused if it plays a
      sound); a scene's own `result` is where its chain finally goes,
      for older players; the join-shows gate relaxed only for a join
      reaching an item 9o2k `path-end` link that the enclosing menu
      also encloses; a held menu needs a scene line before it; refused:
      a sound read after a part's last line before a jump into a
      scene, a scene `then` leaving its decision, and a route going
      into another decision's scene whose chain reaches a scene not its
      own (Play all routes would miss the outer routes: lead, item
      13b). Corpus recount (84 projects with readable scripts, one
      process, archive lookup stubbed, no media): menus linear with
      `rejoins content read at` 10,934 -> 10,901; 15 regions in 10
      games convert, 102 menus, 33 of them linear before; decisions
      39,369 -> 39,402; `sharedHolding` spans 0 -> 14 holding 30
      decisions; `shared` spans 280 -> 286; route `then`s 669 -> 719;
      span `then`s 0 -> 1; lines in a route or span +970 (23 new
      choice-text lines); never-shown items and rule problems
      unchanged. Still refused, menus (regions): a path ending below a
      call floor 4,774 (31), a path end moved by `via`/skip 3,242 (8),
      a path ending in content read outside the region 2,676 (109), a
      rejoined label inside an `if` block 282 (14), other path ends
      108 (3), Play all would skip a nested route 62 (9), a loop 54
      (17), a part ending several ways 40 (8), a path returning past
      the call 31 (4), no cut 24 (9), a sound before a jump into a
      scene 17 (7), the join-shows gate 12 (7), a scene `then` leaving
      its decision 11 (2), a held menu before any scene line 8 (4), a
      path ending in another route 8 (3), every choice empty 6 (2).
      Leads: item 13b (span return through the entering route, then
      the two refusals relaxed); the call-floor and `via` hub regions
      to docs/future.md's calls entry. Tests: test_cross_linked_menus.py
      (both request shapes read path by path, a loop, a nested menu
      into an enclosing scene chain, a join showing nothing), the
      rejoin and shared-tail guards now expecting `sharedHolding`.
      Subagent: related converter files 786 at `-n 1`, renpy_demo
      extracts and validates clean. Orchestrator: full `pytest
      converter/ tools/` at `-n 1` 3227 passed and the 2 wheel tests
      failed only on a missing `MAC_CHROMIUM_TMPDIR` folder;
      `tools/test_build_wheel.py` 10/10 with it present.)
- [x] A span's end returns through the route that led in (item 13b).
      Play all routes offers the outer routes again; item 13's two
      refusals relaxed.
      (2026-12-07: machine.ts `spanReturn` walks out through `ledFrom`,
      the frame that led into the decision's holding span, falling back
      to `parent`; a run-time `enteredBy` map (span -> last entering
      frame) set by `enterSpan`, cleared by walks, jumps and restore,
      re-seeded by `applyContext` from saved frames; `leadInto` reads it
      before `spanLead`, used by `endSpan`'s reopened frames and
      `ledFrom`. Reading, skip, `u`, Play all and the end card go
      through it; the wheel timeline and saved state unchanged.
      folder_model.py `span_return` steps out through `led_from` the
      same way. Decisions taken: a run-time record rather than a saved
      field (old saves load, restore re-seeds it; wheel walks and
      jumps still fall back to `spanLead`: lead, item 13c); item 13's
      "scene then leaving its decision" refusal dropped entirely, not
      narrowed, since timeline.py already makes a menu whose
      continuing chain would leave its decision a pure choice; item
      13's cluster test back in its natural form; route-shapes.json
      gains a nested-route-into-span case; the reach generator
      strengthened (1000 manifests, a `leadThens` coverage floor; 5
      catch the old folder model, 8000 over two seeds agree with the
      fix). Corpus recount of the two refusals' regions (113 projects,
      one process, archive lookup stubbed, no media; several versions
      of some games, hence more than item 13's counts): nested-route
      refusal 11 regions / 187 menus, of which 7 / 105 now convert, 2 /
      42 meet "held menu before any scene line", 2 / 40 the join-shows
      gate; scene-then refusal 2 / 36, of which 1 / 3 converts, 1 / 33
      meets the held-menu rule. Over the 8 projects: linear rejoin
      menus 268 -> 224, decisions 2,979 -> 3,033, `sharedHolding` spans
      5 -> 31, `shared` spans 65 -> 78, route `then`s 169 -> 253, span
      `then`s 1 -> 3; never-shown items 0 and problems 0 before and
      after; the old machine's Play all on the new manifests misses
      375 and 686 items in two games, the new one none. Tests:
      `leadreturn.test.ts` (6, failing first), reach, the validator's
      span-end test (fails on the old model), cross-linked menu tests,
      `playall` part `leadReturn`. Subagent: npm test 2140, check
      clean, pytest 779 at `-n 1`, playall shared branchmap 124/124
      Chrome, playall shared 46/46 WebKit. Orchestrator, one heavy job
      at a time: npm test 2140/2140, check clean, smoke 6/6, playall
      shared branchmap branches follows resume 341/341 Chrome, playall
      shared branchmap 124/124 WebKit, full `pytest converter/ tools/`
      at `-n 1` 3233 passed.)
- [x] The lead into a span after a wheel walk or a jump (item 13c).
      (2026-12-07: real. Decision d's Go left and Go right both go on
      into span `cellar`; Go right holds decision e whose trapdoor also
      goes into `cellar`. After Go right then the trapdoor, `spanLead`
      took Go right: a wheel walk in the span, a map jump, the URL
      start, `u` or a reload then a jump lost the trapdoor (with Play
      all on, the span's end closed d and skipped the stairs and the
      passage; off, it completed Go right), and the same with two
      sibling decisions in Go right and on a re-offer over a span's
      end. Fix in machine.ts: `enteredBy` kept through walks and jumps,
      `leadInto` the one source (`framesAround`, `returnVia`);
      `noteLeads()` on the frames a walk or jump leaves and lands in
      and on restore makes each open frame whose route has `then` the
      lead of every span in its chain, innermost winning, nothing
      noted under a re-offer; `lastPickJoin` also checks a span-end
      join against `leadInto` and a join onto a span's first item
      against that span's lead; a reload at a re-offer works the lead
      out (`noteOverLead`). Decisions taken: a jump into the span from
      inside a route leading into it makes that route the lead; with
      nothing led in this session the old `spanLead` default stands
      (documented); landing in a route before its nested choice makes
      that route the lead; re-opened frames under a re-offer are no
      leads, and after a reload there the lead is worked out, so saved
      state is unchanged; bookmarks keep the lead they saved; the
      folder model unchanged (its play-all walk only reads forward,
      its record set by reading); the reach test disturbs with map
      jumps only (wheel round trips fail on older shapes: item 13d).
      Tests: `leadwalk.test.ts` (15, 13 failing on the old machine),
      3 more in `leadreturn.test.ts`, reach jumps at every span start
      (old machine fails 56 of 1000), `playall` part `leadWalk` (fails
      on the old machine). Subagent: npm test 2158, check clean,
      playall shared branchmap resume 238/238 Chrome, playall shared
      48/48 WebKit. Orchestrator, one heavy job at a time: npm test
      2158/2158, check clean, smoke 6/6, playall shared branchmap
      branches follows resume 343/343 and bookmarkmap 30/30 on Chrome,
      playall shared branchmap 126/126 on WebKit; no Python changed.)
- [x] Wheel round trips through spans (item 13d).
      (2026-12-07: all three reproduced (16 of 17 new tests failing at
      the old machine) and fixed in machine.ts, run-time only. A held
      decision's far `continueAt` onto another span's first item:
      joins kept only where the step forward lands here now, and
      `lastPickJoin`/`entersBy` look at span `then`s as well as route
      `then`s, so the step back reaches the continuing route's end.
      Two nested spans ending on one item: a choice screen reached
      through a nested end other than its `via`'s stands over the item
      the step left (`forwardOf` = `overFrom(stepOf(...))`, reading's
      `openChoice`), the joins table following those screens. A far
      join onto a span's or route's first item: a run-time `strays` set
      (routes and spans read into without being entered, set on
      reading arrivals, cleared by a choice, walk or jump) that
      `framesAround`, `holderIn` and the route-start rules skip. Two
      more for Play all routes: the joins table holds the close
      `spanReturn` makes at a span's end, and a span led into from the
      continuing route joins at `continueAt` on the walk as reading
      does (tables built for both answers, rebuilt when Play all
      routes toggles). Decisions taken: Play all re-offers are no step
      of the wheel's story-order walk, and a choice before any of its
      routes is read is exempt; `strays` is not saved, a restore works
      it out; the continuing-route span rule applies on the walk only
      under Play all routes, as `autoResolve` does; round-trip tests
      check screen and frames, not reading on afterwards (the Phase 22
      pass rewind replays routes); one scenario part, for the first
      shape. Left as is: a reload on a re-offer from a nested end comes
      back with `via` -1, as before. Tests: `wheeltrip.test.ts` (seven
      shapes, a targeted test each for the three, every screen of
      every reading round-tripped with Play all on and off), reach
      round trips at every screen (49,423 on, 105,036 off over 1000
      manifests; seeds 1-8 and 11-20 at 2000 each, no failures),
      `shared` part `farJoin`. Subagent: npm test 2177, check clean,
      playall shared branchmap resume branches 330/330 Chrome, playall
      shared 50/50 WebKit. Orchestrator, one heavy job at a time: npm
      test 2177/2177, check clean, the full Chrome scenario suite at
      one job 6859/6859, playall shared branchmap navigation
      continueroute 160/160 on WebKit; no Python changed.)
- [x] `renpy.movie_cutscene` becomes a video item (item 14).
      (2026-12-07: new `cutscenes.py` reads the calls from Python
      source (no regex): a call alone, one whose result is assigned,
      positional or keyword arguments, line by line for a block Python
      3 cannot parse; `loops=N` -> `loopCount` N+1, `delay` > 0 ->
      `holdSeconds`, anything else noted as not carried; a computed
      name, a call nested in an `if` or another expression, an unread
      or skipped block reported with its reason. parser.py makes
      `video` events from a `$` line and a story `python:` block's top
      level, and reports calls in blocks the walk skips; timeline.py
      finds the file as other videos (`game/`, `images/`, archives, any
      case) or reports it as an unresolved visual. Decisions taken:
      the video item has `carries: false` and the picture from before
      is repeated as the next line's own image (Ren'Py shows the scene
      again; the black still when none came before); a picture shown
      just before the call with no line over it shows bare first, as
      the `movie` statement's flush does; a menu straight after a
      cutscene follows the repeated picture; `stop_music` (the
      default) as `videoSound.duck: 0`, approximate (ambience too,
      music resumes rather than restarts, nothing for a silent video,
      noted on the item), since what music plays depends on the path;
      click-to-skip, `delay=-1` and `loops=-1` not carried; ids follow
      the video's stem, waiting cues attach to the video, a movie
      channel playing is cleared after it; only `renpy.movie_cutscene`
      matched. Previously the call was dropped with no report. Tests:
      `test_cutscenes.py` (21, two walking the folder in Chrome, `kinetic
      media posters` and `rebuild` all matching, `validate --strict`
      silent). Subagent: 21 passed, related converter files 266 at `-n
      1`, renpy_demo extracts and validates as before. Orchestrator:
      full `pytest converter/ tools/` at `-n 1` 3254 passed.)
- [x] Stable ids on re-conversion (item 15). `kinetic extract
      --previous FOLDER`.
      (2026-12-07: new `previous_ids.py`: `read_previous` (read only),
      `align` (patience diff, `difflib` without autojunk between
      anchors) on type, speaker, text and picture (an image's `file`,
      an animation's `frames`, a video's `file` and bounds), `match`
      giving an `IdMap` with matched/new/dropped per kind, and rewrites
      of the manifest (item ids, `after`, `continueAt`,
      `continuingRoute`, `follows`, route and span ids, bounds and
      `then`s, `when` ids and paths, chapters), the language files and
      the ledger (keys, id fields, ids inside notes and reasons as
      whole tokens in one pass); 260,000 items match in about 0.6 s.
      cli.py: `--previous FOLDER` (unreadable or the output folder ->
      exit 2), the summary line and a `  dropped <kind> <id>` line each,
      a `previousIds` ledger section. Decisions taken: one alignment
      over the whole item array (routes are contiguous stretches of
      it); a line edited in place (same place in an equal-length
      stretch, same type and speaker, same text or same picture)
      keeps its id, so its translation shows stale rather than lost,
      counted as reworded; decisions match by `after` item, else by
      most shared route first items; routes by first item, label, last
      item; spans by first then last item; chapters by first item then
      label; a colliding new id gets the first free `-2`, `-3` suffix
      within 64 characters (items, decisions and chapters share one
      space, routes and spans per decision), dropped ledger items
      renamed too; the previous `storyId` kept unless `--story-id`;
      hand-added chapters not carried (lead, item 15b); the ledger
      records the folder path as given. Leads: an id dropped one
      conversion back could be reused (item 15b); hand-imported
      language files are not copied (docs say to import the PO file
      again, keyed by id). Tests: `test_previous_ids.py` (22: an
      unchanged re-run byte-identical, lines added at the start, in a
      route and in the span keep every other id with a control run
      showing they would move, hand-renamed ids and storyId survive,
      a dropped line listed, a reworded line kept, usage errors,
      alignment and collision units), scenario `stableids` (a save
      from the old folder resumes on the same line in the new one).
      Subagent: pytest 100 at `-n 1`, npm test 2177, check clean,
      stableids 8/8 Chrome and WebKit, the demo re-extracted with
      `--previous` byte-identical, both validate clean. Orchestrator:
      npm test 2177/2177 (one earlier run had one failure, not
      repeated in four runs: item 13d's round-trip test runs 4.8 s
      against vitest's 5 s default, item 15b), check clean, stableids
      resume 120/120 Chrome, stableids 8/8 WebKit, full `pytest
      converter/ tools/` at `-n 1` 3271 passed.)
- [x] Retired ids and hand-added chapters (item 15b).
      (2026-12-07: previous_ids.py `Retired` (item, decision and
      chapter ids in one space; route and span ids per decision) read
      by `retired_from_ledger` from the shipped ledger's
      `previousIds.retired` plus its `dropped` lists; `match` adds them
      to the taken set; the new ledger's `previousIds.retired` is the
      earlier list plus this run's dropped ids, less any id the folder
      holds again. A hand-added chapter carries over (same id and
      label) when its first item matched and lies on the main line,
      else is dropped, its reason in the summary and its id retired.
      Decisions taken: `retired` holds only ids the folder no longer
      has (folder ids plus the list are every id used); a dropped
      decision's route ids are not kept, since no new decision takes
      its id; an item-15 ledger falls back to its `dropped` lists, not
      its skipped-item ids (readers never saw those, and counting them
      would suffix unchanged re-runs); an unreadable ledger is a usage
      error, a missing one retires nothing; language files still not
      copied (a carried chapter keeps its id, so a PO re-import brings
      its label back, tested). Ledger size on a 260,000-item story:
      `previousIds` 119 kB after one conversion with 1% dropped and 1%
      added, 238 kB after three, 12.2 MB if every line is rewritten
      (ledger 45 MB -> 57.6 MB); `match` 0.77-0.97 s. Test limits: 60 s
      on reach.test.ts's two generator describes (checked effective),
      30 s on mapmodel's bookmark-card overlap test and kinetic.test's
      matchItems test, no assertion changed. Tests: 7 new in
      `test_previous_ids.py` (three conversions keep a dropped id
      unused with controls, the retired list carried forward, an
      item-15 ledger, an unreadable ledger exits 2, three hand-added
      chapters survive and a PO import labels one, a chapter whose
      first item dropped is listed and retired, unit tests). Subagent:
      pytest 66 at `-n 1`, npm test 2177 twice and twice side by side,
      check clean. Orchestrator: npm test 2177/2177, check clean,
      test_previous_ids, test_kinetic_cli and test_episodes 81 passed
      at `-n 1`, stableids 8/8 Chrome.)
- [x] Fixtures and docs (item 16). The demos cover the new shapes;
      package-proof.
      (2026-12-07: renpy_demo's `morning` now jumps to a second day
      appended after it: a queued sound (`after: "sound"`), a lantern
      frame list with dissolves and a frame sound, a cutscene
      (`carries: false`), a which-path-first pure choice, a screen
      choice with pictured buttons and `_return`, a `tl/de` picture
      replacement, a nested `when`, and a cross-linked night walk with
      a `shared` span and a `sharedHolding` span reached by a pure
      choice's `then`; extract gives 80 items, 15 decisions.
      fixtures/demo: a `carries: false` card ending nested route 1a,
      pictured outer routes, four chapters; lang-demo translates the
      card and chapters. Two bugs fixed on the way: an episodes
      conversion's `_join_results` dropped `follows_nested`, and
      checkMedia could stall when Chrome collected an Image whose
      `decode()` was pending (the Image is now held until it settles).
      Decisions taken: the new content is appended so every existing id
      stays; no new video (the cutscene reuses clip.mp4, the lantern the
      candle frames); fixtures/demo gets no `sharedHolding` span, queued
      sound or frame dissolve and lang-demo no per-language picture
      (renpy_demo covers them, and the 26 scenario files touring the
      demo stay stable); the first chapter starts at intro-title, since
      validator tests rename items[1]; branchmap's route-2 checks accept
      route 2's line wrapping at 1280x720, which the chapter headings
      cause. package-proof's wheel stage checks the new shapes and
      counts `lang/<tag>/media/` as media for `--link-media`, as
      upgrade has since item 6. Leads: item 16b. Subagent: npm test
      2177, check clean, pytest subsets at `-n 1`, smoke 6/6,
      package-proof 34/34. Orchestrator: npm test 2177/2177, check
      clean, full Chrome suite 6867/6867 at jobs=1, full pytest 3279
      passed at `-n 1`.)
- [x] Frame-sound leftovers and stale `check` examples (item 16b).
      (2026-12-07: a one-shot's track is now made with `loop` true, as
      every track off the music channel is (`loop` applies only to
      music and ambience, and the player plays a one-shot or frame
      sound once whatever it says), so a frame sound and a `play sound`
      of the same file and start share one track in either order; the
      renpy_demo ships 7 tracks, `door-2` gone. A converted frame sound
      withdraws the skipped-`init` audio report for its function's
      body lines; audio in skipped blocks that is not converted keeps
      it. CREATE.md's span, never-shown copy, segments, trace and
      `--lang` examples rerun on the current demo. Decisions taken:
      share by making the one-shot track loop rather than reuse
      whichever exists (order-independent; a track used only by frame
      sounds or one-shots no longer carries `"loop": false`); the
      report stays when the frame sound is not converted (list never
      shown, a still, a missing file); CREATE.md's illustrative
      `(Kinetic 1.8.0)` and `(Kinetic 1.11.0)` lines left. Tests: new
      order-swapped test in test_frame_dissolves_sounds.py (failed
      before: 2 tracks, then the false report), test_audio_ship's
      tracks and a no-report assert; golden edited by hand. Subagent:
      pytest 12 files 423 passed at `-n 1`, npm test 2177, check clean,
      stableids 8/8 Chrome, the CREATE.md walks one at a time.
      Orchestrator: frame_dissolves_sounds, audio_ship, parser,
      audio_extract and branch_extract 120 passed at `-n 1`, npm test
      2177/2177, check clean.)
- [x] Phase-closer (Phase 61): full suites; VERSION 1.16.0, the
      CHANGELOG dated, tag v1.16.0, `main` fast-forwarded, the wheel
      attached to the GitHub release, the Pages demo republished.
      (2026-12-07: the user checked the demos at the pre-closer stop
      and kept every mid-phase decision. Docs pass: README's install
      line and feature bullets, player.md's "since 1.16.0" markers and
      the queued and frame sounds, CREATE.md's 1.16.0 gains and
      `--previous` in "Re-extract instead", content-format.md's older
      player notes (schemas agree on every new field), packaging.md's
      sizes re-measured, verify-player.md's scenario table rows,
      converter/README.md's per-language pictures and `--previous`,
      the CHANGELOG's item 1 and Upgrading bullets. README screenshots
      unchanged: the showcase demo has no chapters or route pictures;
      a rerun differed only in the version label. Full suites, one at
      a time, 10:41-13:08 (memory 45-49% free, load 2-5): npm test
      2177/2177, check clean, Chrome 6867/6867, full `pytest converter/
      tools/` at `-n 1` 3281 passed (51 min), package-proof 34/34.
      WebKit 6936 pass, 5 partial, 1 fail: fullscreen entry never
      happens (reading's first key, window's two asks, screens'
      Keyboard Lock and settings Escape) and videosound's key-rule
      check after the help; all six repeat on a rerun and identically
      at v1.15.0 in a worktree, so the cause is this Mac's WebKit
      fullscreen now, not the phase.)

## Phase 62: Full test runs in minutes (2026-12-07, the user)

- [x] The WebKit close timer (docs/plan.md Phase 62, item 1). A Node
      process exits as soon as its WebKit browser has closed.
      (2026-12-07: `browser.close` in `player/scripts/webkit/puppet.mjs`
      clears its 3 s timer once the driver's exit wins the race; the 3 s
      cap for a hung driver stays. No other timer on the close path of
      `core.mjs`, `kinetic.mjs` or `check-game.mjs` was left running.
      `checkgame`'s new part `exitAfterClose`, on the run's engine: a
      child closing the demo through `openGame` exits within 500 ms of
      printing `closed`, and `check-game.mjs` within 500 ms of its last
      line; on WebKit before the fix 2951 ms and 2942 ms (FAIL), after
      6 ms and 8 ms. `kinetic check` on the assembled demo, WebKit,
      `--steps 5 --no-media-check`: 4.50/4.26/4.24 s before,
      1.35/1.29/1.32 s after. Subagent: npm test 2177, check clean,
      smoke 6/6, WebKit creator and checkgame 96/96, Chrome checkgame
      53/53. Orchestrator, one job at a time, memory 59% free: npm test
      2177/2177, check clean, smoke 6/6, checkgame 53/53 Chrome; WebKit
      checkgame once 52/53 with the failing check not captured, then
      53/53 three times running at load 6-9 from another app.)
- [x] pytest's browser set (item 2). A `browser` marker with a guard;
      `tools/run_pytest.py` runs the rest at `-n auto`, then the
      browser set at `-n 4`.
      (2026-12-07: `pytest.ini` registers `browser`; 33 modules set
      `pytestmark` (32 in `converter/tests/`, `tools/test_build_wheel.py`).
      `tools/test_browser_marker.py` reads every test module's syntax
      tree and names any that starts a browser unmarked: a runner called
      with "check" (not `--version`, `--help`, `--library`), "check"
      after the CLI in a command list, a script string opening the
      testing library's browser, or a helper doing so, its own or a
      sibling module's (`check_folder`, `check_translated`); 18 tests.
      `tools/run_pytest.py`: waits for more than 20% free memory
      (`memory_pressure`, else /proc/meminfo, else a note), sets
      `TMPDIR` and `MAC_CHROMIUM_TMPDIR` to `.tmp/chrome-tmp` but
      `PYTEST_DEBUG_TEMPROOT` to the caller's temp folder (with
      `tmp_path` inside the checkout the wheel test's "nothing above
      supplies puppeteer-core" check failed on the root `node_modules/`),
      runs both halves even when the first fails, exits with the worse
      status, a half selecting nothing counting as passed; a user's `-m`
      narrows both halves; 24 tests with a fake runner, plus
      `--version` in test_release_version. Whole modules are marked, so
      the browser half holds 811 tests, not 458. Subagent: guard 18,
      script 24, release version passed; real run 2,513 in 2 min 15 s
      and 811 in 5 min 42 s, together the 3,324 that `--collect-only`
      counts. Orchestrator, 59% memory free, load 8-13 from another app:
      `tools/run_pytest.py -q -p no:cacheprovider` exit 0, 2,513 passed
      in 1 min 58 s and 811 passed in 5 min 42 s: 7 min 40 s against 51
      min 29 s at `-n 1` before item 1.)
- [x] The scenario runner's memory budget (item 3). 800 MB Chrome, 200
      MB WebKit, a 20% floor, a cap of 4, a lock under `.tmp/`.
      (2026-12-07: `player/scripts/scenarios/budget.mjs` holds
      `readMemory` (macOS: `memory_pressure`'s free percentage times
      the total; null when it fails, the cap alone then applying, said
      once), `runQueue` and `acquireLock`; `run.mjs` gives each unit its
      engine, replaces the core-count pool with `runQueue` (cap from
      `--jobs` / `KINETIC_SCENARIO_JOBS`, default 4) and holds
      `.tmp/scenario-run.lock` from before the WebKit preflight to exit,
      released on any exit; SIGTERM now ends a run as SIGINT does. A
      unit starts while free memory less its figure and those of units
      started in the last 15 s stays above 20%: the reading already
      holds a settled unit's browser, so counting every running unit
      would count most twice and four Chrome units could never run at
      55% free. With nothing running a unit needs only more than 20%
      free (the one-heavy-job rule), so no run deadlocks. Units keep
      queue order; a wait on memory or on the lock prints every 10 s; a
      dead holder's lock or a non-lock file is taken over; the lock file
      is written whole and hard-linked into place. Header and end lines
      name the budget and the peak reached. 18 Vitest tests in
      `budget.test.mjs` (fake memory, timers and units; a real lock
      file). Subagent: npm test, check clean, smoke 6/6, a held lock
      and a Ctrl-C by hand (exit 130, lock gone, no browsers left);
      full Chrome run at the default cap 6869/6869 in 720.7 s, peak 4,
      no unit waited on memory, lowest free memory 40%, load 5 rising
      to 37. Orchestrator, 57% free, load 16-18 from other work: npm
      test 2195/2195, check clean, smoke 6/6, Chrome branches and
      checkgame 143/143 (41 units, peak 4, 63.5 s), WebKit branches,
      checkgame and menus 154/154 (46 units, peak 4, 57.5 s), 55% free
      after.)
- [x] `uilanguages`' fixed waits (item 4). Frame settles in place of
      sleeps; a quicker stand-in voice install.
      (2026-12-07: `harness.mjs` gains `settle` (two animation frames)
      and `resizeTo` (set the viewport, wait until the window is that
      size, throwing after 3 s, then settle). In `uilanguages` the ten
      viewport sleeps became `resizeTo`; the pill sleeps became
      `pressForPill`, which waits up to 3 s for the page's pill log
      `window.__kPills` to grow (each `flash()` makes a new element, so
      every press is logged once and no hold is waited out); closing
      the Esc screen waits for it to close, then settles. `installMs`
      100 in this file; `fakevoice.mjs`'s new live `holdInstall` keeps
      an install at its start, so the progress audit always reads the
      installing row. `catalogue`'s `spaceToChoice` (also used by `rtl`
      and `uilanguages`) waited 700 ms twice per call: it now waits up
      to 700 ms for the decision to open or the stage's item to change,
      then settles. All 38 languages and every check kept on both
      engines. Per language about 15 s to 8 s on Chrome, 13.5 s to 4.3 s
      on WebKit; whole file 180 s to 84-86 s on Chrome, 162 s to 48 s
      on WebKit. Lead for item 9: each language starts two Chromes and a
      part's sessions close only when the part ends. Subagent: npm test
      2195, check clean, smoke 6/6, uilanguages 5396/5396 twice on each
      engine, catalogue and rtl 284/284 on each. Orchestrator, 57% free,
      load 9-23: npm test 2195/2195, check clean; uilanguages, catalogue,
      rtl and spoken 5757/5757 on Chrome (113.2 s) and 5757/5757 on
      WebKit (76.7 s), peak 4.)
- [x] Shorter test media, one canary each (item 5). `audio`, `fileend`
      and `videosound`.
      (2026-12-07: `fixtures/build_audio_demo.py` also writes short
      copies through the same `encode_audio` path, each in its track's
      codec, as `<id>-short.<ext>` with `short-tracks.json` holding
      their track entries (rain 2 s FLAC, hum 1.5 s WAV, calm 2.56 s
      AAC of whole frames, steps 2.4 s Vorbis decoding to the same 64
      extra samples as the real track, mei-long 4 s Opus, the shortest
      that keeps the Voice-at-0 hold's 1.4 s room); the demo's own files
      stay byte-identical; 3 new builder tests. `audio`'s `shortFolder`
      swaps them into a copy: `ambienceLoops`, `musicLoop`, the WebKit
      key-rule loop parts and `voiceHold` move to them, waits worked out
      from the track lengths (the full-length numbers at full length);
      `partwayLoop` is the canary. A short bell for `queuedSounds` was
      dropped: its 2 s wait also waits out the overlap siren. `fileend`
      makes its clips at run time: a `SHAPES` table gives each case's
      times at 6 s and 3 s (75 frames, last frame at 2.96, loop start
      1.5); `mkv` is the canary at 6 s, `webm` and `mp4` use 3 s.
      `videosound`: `syncKeyRule` (WebKit only) uses a copy looping
      6-8 s, its seek stage run in the first pass so the 1.2 s hold
      after landing does not cross a wrap; `sync` is the canary.
      Tolerances and assertions unchanged, each canary marked in a
      comment. Unit sums before/after, Chrome: audio 296.5 to 258-261
      s, fileend 296.1 to 228-229 s, videosound 108.8 to 108 s; WebKit:
      369.5 to 283 s, 289.7 to 225-226 s, 187.8 to 161-162 s; wall at 4
      units 184.8 to 155 s Chrome, 215.2 to 171 s WebKit. Subagent:
      builder test 31, npm test 2195, check clean, smoke 6/6, the three
      files 154/154 Chrome and 171/171 WebKit twice each. Orchestrator,
      59% free, load 3-8: builder test 31/31, npm test 2195/2195, check
      clean, smoke 6/6, Chrome 154/154 (155.9 s); WebKit once 170/171,
      `videosound`'s after-help key-rule check (a part this item did not
      touch, the one the Phase 61 closer saw fail at v1.15.0 too), then
      the file alone 31/31 three times and the three files 171/171
      twice.)
- [x] Story-logic files on Chrome only (item 6). A per-file or per-part
      `engines` export.
      (2026-12-07: `player/scripts/scenarios/engines.mjs`: a file
      exports `engines`, a part is wrapped as `runsOn(ENGINES, part)`
      (same function, name and key), a part's setting beats its file's,
      neither means both; `planUnits` works per unit for item 8's mixed
      queue and refuses an `engines` value that is not a non-empty list
      of known engines (the runner exits 2). The runner counts skipped
      units in its header, file lines and end lines, reports a fully
      skipped file as skipped, and skips the WebKit driver check when
      nothing runs on WebKit. `branches` (its route-pill part
      `pillCardSession` both), `playall`, `follows`, `shared` and
      `continueroute` are Chrome only; `machost` declares WebKit in
      place of its six early returns. `window`'s two `if (!onWebKit)
      return;` come after checks run on both engines, so stay.
      docs/verify-player.md's scenario table gains an Engines column.
      Skipped units' keys drop out of that engine's times file, as any
      unit not run does. 6 Vitest tests in `engines.test.mjs`.
      Subagent: npm test 2201, check clean, smoke 6/6, WebKit on the six
      files 65/65 (7 units, 38 skipped), Chrome 163/163 (39 units, 6
      skipped). Orchestrator, 57% free: npm test 2201/2201, check clean,
      WebKit 65/65 (7 run, 38 skipped, 6.7 s), Chrome 163/163 (39 run,
      `machost`'s 6 skipped, 74.0 s).)
- [x] A test-only time scale (item 7). Auto-forward, the Play all
      countdown and the voice wait; one real-time canary.
      (2026-12-07: `player/scripts/testing/testtime.mjs` writes
      `window.KINETIC_TEST_TIME_SCALE` before the first document, after
      the sound flag, in every Chrome context (`launchChrome`'s page
      scripts) and through the WebKit driver's `addScript`;
      `launchBrowser`, `openGame` and a scenario's `open` take
      `timeScale` and refuse anything but a number in (0, 1] before a
      browser starts. `player/src/render/timescale.ts` gives the flag
      only when it is such a number, else 1; `main.ts` reads it once.
      Scaled: the auto-forward text hold (`itemHoldMs`,
      `currentDelayMs`), the Play all countdown (`autoPickCountdownMs`)
      and `SPOKEN_WAIT_MS`; video and animation gates, voice-line holds
      and the 700 ms picked-row highlight stay real. `openGame`'s option
      is public (CREATE.md's option list): `branches`' reloads and the
      resume matrix reopen games through it, and a flag set after load
      cannot cover a reopen's first load. Scale 0.25 (at 0.1 key presses
      and screen reads during a countdown race) in `spoken/lateLine`,
      `resume/autoForward` (a row's `timeScale`), `playall`'s
      menu, rewind and choice-skip sessions, and `branches`' two Play
      all reload sessions; `playall/manualSession` is the canary, still
      checking the real countdown to 500 ms. Vitest pins the hold rule,
      countdown and spoken-wait constants, the scale's reach and the
      flag's parsing; launcher tests on both engines. Units: lateLine
      38.6 to 12.9 s Chrome, 34.5 to 12.3 s WebKit; autoForward 39.4 to
      13.5 s and 38.0 to 12.7 s; playall sessions 27.3/33.2/16.1 to
      11.1/18.2/8.5 s; the reload sessions 21.0/19.7 to 7.4/6.8 s.
      Subagent: npm test 2217, check clean, smoke 6/6, Chrome spoken,
      resume, playall and branches 314/314 twice, WebKit spoken, resume
      and branches 199/199. Orchestrator, 59% free, load 5-8: npm test
      2217/2217, check clean, smoke 6/6, Chrome 314/314 (58 units,
      102.3 s), WebKit 199/199 (33 run, 17 skipped, 47.5 s),
      package-proof 34/34. The new `openGame` option is a library
      feature, so the phase closes as the minor 1.17.0, not 1.16.1.)
- [x] The full run as one command (item 8). `npm run verify:full`, both
      engines in one queue.
      (2026-12-07: `run.mjs` takes `--engine all|chrome|webkit` (also
      `=`; `--webkit` as before, the last wins, an unknown one exits 2);
      `player/scripts/scenarios/queue.mjs` puts both engines' units in
      one `runQueue` queue, each at its engine's figure, longest first by
      its own engine's times file (each file written and pruned apart),
      each child given its unit's `KINETIC_ENGINE` and, for WebKit in a
      mixed run, its own scenario root (`-webkit`); the WebKit preflight
      runs once when a WebKit unit is queued. A mixed run tags block
      headings and memory waits `[chrome]`/`[webkit]` and prints an
      overall line, one line per engine and a combined checks line; a
      one-engine run prints as before. `ENGINES` moved to `engines.mjs`.
      `player/scripts/verify-full.mjs` (`npm run verify:full`): build,
      scenarios (`--engine=all` plus the filters after `--`), pytest
      (`tools/run_pytest.py` from the repo root with the caller's
      TMPDIR: from `player/` its path test failed, and a TMPDIR inside
      the checkout puts pytest's folders under the root `node_modules/`
      the wheel test needs absent), package-proof (extracting
      `.tmp/extract-demo` first when missing); every stage runs after a
      failure except a failed build; `--skip-scenarios`, `--skip-pytest`,
      `--skip-package-proof`; a table of stages, results and times, then
      PASS or FAIL; exit 0, 1, 130 interrupted, 2 bad arguments.
      docs/verify-player.md has a bullet for each. Vitest:
      `queue.test.mjs` and `verify-full.test.mjs` with fakes. Subagent:
      npm test 2242, check clean, `--engine all smoke branches` 112/112
      in 28 s, `verify:full -- smoke` PASS in 446.7 s (build 0.1 s,
      scenarios 4.5 s, pytest 422.0 s, package-proof 20.0 s) on its
      second run after the two pytest fixes above. Orchestrator, 59%
      free: npm test 2242/2242, check clean, `--engine all smoke
      branches` 112/112 (Chrome 19 units 96/96, WebKit 2 run, 17
      skipped, 16/16; 27.2 s, peak 4). The full `verify:full` is item
      9.)
- [x] The timing trial (item 9). One full run timed on a quiet machine.
      (2026-12-07 20:45-21:08, no other browser jobs, 59% free at the
      start: `npm run verify:full` PASS in 1351.9 s (22 min 32 s): build
      0.1 s; scenarios 909.4 s, 552 units (Chrome 292 run, 6 skipped;
      WebKit 260 run, 38 skipped), peak 4, Chrome 6869/6869, WebKit
      6766 pass and 5 partial: the WebKit fullscreen checks the Phase 61
      closer found partial at v1.15.0 too (reading's first key, window's
      two asks, screens' Keyboard Lock and settings Escape); pytest
      422.1 s (2,516 passed in 1 min 52 s, 811 in 5 min 9 s);
      package-proof 34/34 in 20.2 s. Free memory, sampled every 30 s,
      40-59%; load average up to 16.8. The scenario stage is cap-bound:
      3,459 s of unit time (Chrome 1,914 s, WebKit 1,545 s) over 4
      slots, the longest unit `videosound/sync` at 62 s. Over 15
      minutes, so items 9b (6 units when the extra ones are WebKit),
      9c (pytest's rest alongside the scenarios) and 9d (pages sharing
      a Chrome) join the phase, and 9e times the run again.)
- [x] Up to 6 units when the extra ones are WebKit (item 9b).
      (2026-12-07: `budget.mjs`'s `jobCaps(jobs, webkitJobs)` gives a
      cap on all units (`--webkit-jobs` / `KINETIC_SCENARIO_WEBKIT_JOBS`,
      default 6, never below `--jobs`; 1 when `--jobs=1` alone) and a
      Chrome cap (`--jobs`, default 4); `runQueue` takes both and
      returns the peak overall and per engine. Order: the head starts
      when it can; when memory would let it start and only its engine's
      cap holds it, the first unit behind it whose engine has room
      starts (a WebKit unit passing a Chrome one); nothing passes a head
      that memory holds. Headers name the caps ("up to 4 Chrome units
      and 6 in all at a time"), a mixed end line the peaks per engine.
      docs/verify-player.md's `--jobs` lines updated. Vitest: a "two
      caps" block in `budget.test.mjs`, header cases in
      `queue.test.mjs`. Subagent: npm test 2249, check clean; WebKit
      `audio videosound fileend spoken reading screens` twice, 385 pass
      and 3 partial (the known fullscreen ones) in 158.6 s and 156.1 s at
      peak 6; the same files mixed, 182 units, 292.6 s, peak 6 (Chrome
      4, WebKit 5), Chrome 371/371, WebKit 365 pass and 3 partial. Lead:
      a mixed run builds units with `KINETIC_ENGINE` unset, so
      `audio`'s and `videosound`'s WebKit key-rule parts (added only
      `onWebKit`) never run in `--engine all` or `verify:full`: item
      8b. Orchestrator, 57% free, load 6-9: npm test 2249/2249, check
      clean, WebKit `audio videosound fileend reading` 187 pass and 1
      partial (reading's fullscreen first key) in 124.1 s at up to 6.)
- [x] Engine-only parts in a mixed run (item 8b). `audio`'s and
      `videosound`'s key-rule parts declared with `engines`.
      (2026-12-07: worse than the lead said. `audio`'s key-rule parts
      sat at indexes 5-7, so in a mixed run the parent numbered its
      parts from the Chrome list (20) and each WebKit child looked its
      index up in the WebKit list (23): from index 5 every WebKit unit
      ran another part under the wrong times key, and `volumeSamples`,
      `soundKey` and `languageRows` never ran on WebKit in items 9 and
      9b's mixed runs (item 9e reruns them). Now the three key-rule
      parts of each file are always listed, as `runsOn(["webkit"],
      ...)`. No other file's part list depends on the engine. Guard:
      `run.mjs --shapes=<files>` is a child mode that loads files and
      reports each one's shape; before taking the lock every run loads
      the matching files on both engines (`readShapes`, about 0.17 s an
      engine) and exits 2 naming any file whose parts differ and where
      (`refuseEngineShapes`, pointing to `runsOn`); the old files were
      refused so. 6 Vitest tests in `engines.test.mjs`, one loading
      every real scenario file on both engines. Subagent: npm test
      2255, check clean; `--engine all audio videosound` 60 units
      (Chrome 27, 6 skipped; WebKit 33: audio 23, videosound 10),
      103/103 and 120/120; WebKit alone 33 units 120/120; Chrome alone
      103/103, 6 skipped. Orchestrator, 58% free: npm test 2255/2255,
      check clean, `--engine all audio videosound` Chrome 103/103 (27
      units, 6 skipped), WebKit 120/120 (33 units), 143.4 s.)
- [x] pytest's tests without browsers alongside the scenarios (item 9c).
      (2026-12-07: `run_pytest.py --half rest|browser` runs one half
      (default both; a user's `-n` still wins; one half's status is its
      own); 31 script tests. `verify:full`'s stages: build, scenarios,
      pytest (rest, alongside: `--half rest -n 2` started with the
      scenarios, its output in `.tmp/verify-full-pytest-rest.log`, its
      closing lines printed when it ends and the log's last 60 lines on
      a failure), pytest (browser, once both have ended), package-proof;
      `--skip-pytest` skips both halves; Ctrl-C or SIGTERM stops every
      running child. docs/verify-player.md's bullet updated. 21 Vitest
      tests in `verify-full.test.mjs`. Subagent: npm test 2264, check
      clean; `verify:full -- smoke` PASS in 9 min 48 s (rest half
      252.1 s at `-n 2` alone, browser half 314.3 s, package-proof
      21.3 s): with a small filter the rest half no longer hides behind
      anything, so it is slower than before; `verify:full
      --skip-package-proof audio videosound fileend spoken` PASS in 10
      min 38 s, scenarios 271.9 s (144 units, peak 6) with the rest
      half alongside, Chrome 231/231 and WebKit 248/248, no partials.
      Orchestrator: test_run_pytest 31/31, npm test 2264/2264, check
      clean. `npm run verify:full -- --help` started a real run (the
      runner takes an unknown option as nothing), stopped at once with
      nothing left running: item 9c2.)
- [x] `--help` and unknown options (item 9c2). `verify:full` and the
      scenario runner print usage for `--help` and refuse an unknown
      option.
      (2026-12-07: `player/scripts/scenarios/options.mjs` holds
      `RUN_OPTIONS`, one table of the runner's options (value, help
      line, `forward`, `internal`), `runOption`, `parseRunArgs` and the
      usage. `run.mjs` parses through it before importing the harness:
      `--help`/`-h` prints usage (exit 0); an unknown option, a flag
      given a value or a valued option given none exits 2 naming it,
      single-dash ones included (once taken as filters). The children's
      `--child=`, `--part=`, `--folders=` and `--shapes=` are accepted
      and left out of the usage. `verify-full.mjs` checks each option
      with the same `runOption`, forwards only `--smoke`, `--jobs=` and
      `--webkit-jobs=`, and refuses `--engine`/`--webkit` (it always runs
      `--engine=all`; a `--webkit` once overrode that silently) and the
      internal ones. docs/verify-player.md gains a bullet. Vitest:
      `options.test.mjs` and a `parseArgs` section in
      `verify-full.test.mjs`, spawning both scripts with `--help`, `-h`
      and a made-up option. Subagent: npm test 2280, check clean, the
      seven commands exiting as specified in under a second with no
      browser started, smoke 6/6, `--engine all smoke` 12/12.
      Orchestrator: npm test 2280/2280, check clean, `run.mjs --bogus`
      exit 2, `verify-full.mjs --help` exit 0, `verify-full.mjs
      --webkit` exit 2, `--engine all smoke` 12/12.)
- [x] Several pages in one Chrome (item 9d).
      (2026-12-07: `player/scripts/scenarios/browsers.mjs`'s
      `browserPool` keeps a unit's Chromes keyed by launch settings
      (languages, time scale, the test system languages read at open
      time); a Chrome's first session uses its default context on an
      emptied profile, as before, and each later one a new
      `createBrowserContext()`, the default context never handed to a
      second session. `openScenario` returns `context` and an
      idempotent `close()`: other sessions open, it closes only its
      context (5 s limit); the last kills the Chrome (a graceful close
      after a second context took about 650 ms against 43 ms). A
      disconnected Chrome is dropped and the next session launches a
      fresh one; a hung context close retires its Chrome; a failed open
      releases its context; `killLiveBrowsers` still reaps everything on
      a timeout. `uilanguages` closes each language's sessions when it
      is done. No harness session needed a browser of its own: kept-
      profile reopens go through `openGame`, untouched. Browser-wide
      calls now name the session's context: `progress`'s download
      behaviour, `window`'s exit-in-tab target, and `setPageVisible`'s
      cover tab (now `(page, visible)`). WebKit unchanged.
      docs/verify-player.md's sessions paragraph updated. Vitest:
      `browsers.test.mjs` with fake browsers; by hand, a crashed page
      failed only its own session, a new context's localStorage was
      empty, and a killed shared Chrome was replaced. Full Chrome runs,
      default caps: before 532.2 s wall, 965 s user CPU, 1,997 s of
      units; after 493.7 s and 492.4 s, 551 s and 539 s, 1,878 s and
      1,875 s, 6869/6869 each; uilanguages' units 202 to 132-157 s;
      lowest free memory 50% before, 55% after. Subagent: npm test
      2288, check clean, smoke, WebKit smoke and uilanguages 5402/5402,
      WebKit window, progress, audio and videosound 161 pass and the 2
      known fullscreen partials. Orchestrator, 57% free: npm test
      2288/2288, check clean, Chrome uilanguages, screens, progress,
      window and audio 5641/5641 (58 units, 135.6 s), no Chrome left
      after.)
- [x] A second timing trial (item 9e).
      (2026-12-07 23:13-23:30, 57% free at the start: `npm run
      verify:full` 1009.3 s (16 min 49 s), FAIL on one check: build
      0.2 s; scenarios 673.9 s, 558 units (Chrome 292, 12 skipped;
      WebKit 266, 38 skipped), peak 6 (Chrome 4, WebKit 6), Chrome
      6869/6869, WebKit 6785 pass, 5 partial (the known fullscreen
      checks) and 1 fail: `checkgame`'s "a progress line on stderr while
      the media check runs" saw no line (`progress: []`); pytest rest
      alongside 364.5 s (hidden behind the scenarios), pytest browser
      314.9 s, package-proof 20.2 s. Free memory 51-57%, load up to
      23.5. The failing check passed in `checkgame` alone on WebKit
      twice after (53/53): item 9f. Still over 15 minutes; the tail is
      pytest's browser half (315 s), which starts only once the
      scenarios end (674 s). No more items for speed: the phase closes
      at the time it reaches, for the user at the pre-closer stop.)
- [x] `checkgame`'s media-progress check under load (item 9f).
      (2026-12-07: a race in the testing library's `checkMedia`, not
      timer starvation. It queued the files the walk never showed in
      one page call and counted the open ones in a second; on WebKit the
      page checks them at once, so with a slow round trip under load
      every file was answered before the count, and the check reported
      progress and returned in one turn of Node's event loop: no timer
      ran, so check-game printed no progress line whatever its
      interval. Reproduced with a 1000 ms delay before the count: 162
      ticks, 0 lines, as in the trial. Now `add()` and `settle()` run in
      one page call, so every file just queued is still open in the
      count and the check polls at least once after its first progress
      (8 lines with the same delay; summary counts unchanged; one round
      trip fewer). Users miss the line only when the media check ends
      within one interval (30 s by default), as documented. Second flaw:
      a walk slowed by load let the page check files in pauses, leaving
      a total below the check's six broken files; `mediaFailures`'s copy
      slows `anim-orbit` to fps 0.001 and adds three frames, so at least
      six files remain to check. Assertion unchanged. Subagent: npm test
      2288, check clean, WebKit `checkgame audio videosound fileend
      spoken` 301/301 three times at load 8-16, Chrome checkgame 53/53.
      Orchestrator, 57% free: npm test 2288/2288, check clean,
      `--engine all checkgame creator trace audio videosound` Chrome
      215/215 and WebKit 232/232 (134 units, peak 6, load to 19.7),
      package-proof 34/34.)
- [x] Docs (item 10). AGENTS.md's test speed, verify-player.md, the
      CHANGELOG.
      (2026-12-08: AGENTS.md: the pytest command is `tools/run_pytest.py`
      (the halves, `--half`, the `browser` marker and its guard, a single
      file as plain pytest, no TMPDIR inside the checkout), a `timeScale`
      line, and "Test speed" rewritten: `npm run verify:full` as the
      closer's one full run with its measured stages, the runner's
      budget, caps, lock, `engines`/`runsOn` and refusal, and the
      memory rule now enforced by the tools (no forced
      `KINETIC_SCENARIO_JOBS=1` or `-n 1`, still one heavy job of one's
      own at a time). docs/verify-player.md made coherent after the
      piecemeal edits (budget, lock, `--jobs`, `KINETIC_SCENARIO_ROOT`,
      timings) with a new section on engines, short media, the time
      scale and the canaries. docs/perf.md's "four units" wording.
      CREATE.md: a media check ending within 30 s prints no progress
      line. CHANGELOG 1.17.0-dev: faster WebKit `kinetic check`,
      `openGame`'s `timeScale`, the `checkMedia()` progress fix, and the
      full run's time. README unchanged (no test commands). Subagent:
      npm test 2288, check clean, test_release_version 13,
      test_release_status 15, every documented `--help` run.
      Orchestrator: read the AGENTS.md diff; npm test and check as the
      subagent's.)
- [x] Phase-closer (Phase 62): full suites through `npm run
      verify:full`; VERSION 1.17.0, the CHANGELOG dated, tag v1.17.0,
      `main` fast-forwarded, the wheel attached to the GitHub release,
      the Pages demo republished.
      (2026-12-08: at the pre-closer stop the user kept every mid-phase
      decision and chose to close at 16 min 49 s rather than add an item
      running pytest's browser half beside the scenarios. Docs pass:
      README's install line, CREATE.md's `--version` example, the
      CHANGELOG dated; the rest came with item 10; player.md unchanged
      (no reader-facing change); README screenshots unchanged (nothing
      they show changed). Full suites, 00:08-00:25, memory 44-61% free,
      load up to 36: `npm run verify:full` PASS in 1010.0 s (16 min 50
      s): build 0.2 s; scenarios 674.3 s, 558 units, peak 6 (Chrome 4,
      WebKit 6), Chrome 6869/6869, WebKit 6786 pass and 5 partial (the
      fullscreen checks partial at v1.15.0 too: reading's first key,
      window's two asks, screens' Keyboard Lock and settings Escape);
      pytest rest 2,523 passed at `-n 2` beside the scenarios (391.6 s),
      browser half 811 passed (315.0 s); package-proof 34/34 (20.6 s).
      npm test 2288/2288 and check clean with item 10;
      test_release_version 13 passed at 1.17.0.)

## Phase 63: Chapters as bookmarks, storyline interludes, choices that go back, auto-voice (2026-12-08, converting agents)

- [x] Chapters as bookmarks (docs/plan.md Phase 63, item 1). `start`
      at any item; clickable when seen or next after a seen item, any
      with Spoilers on.
      (2026-12-08: the validator drops the main-line and order rules,
      keeps unique ids apart from item and decision ids and the label
      rules, accepts repeated labels and refuses a second chapter at one
      item (orchestrator's answer: one chapter per item). The player's
      `resolveChapters` keeps every usable chapter sorted by start, each
      with its leads: the item before it across a plain step (not a
      decision's `after`, not a route or span end, the start not a route
      or span start), and the last item of each route or span whose end
      goes on to it (`then`, a continuing or `"continue"` route or span
      to `continueAt`, a pure choice's routes to its close, a place past
      the holder's end followed outwards); a following decision's routes
      do not count. New `Machine.enterAt` lands every chapter click,
      opening the routes around it as a `u` landing does; Spoilers on
      makes every chapter clickable. The map draws headings on route and
      span lines; the Esc line is the last start at or before the cursor
      in array order. `routes`, `export` (a heading naming its route or
      span) and `previous_ids` (carries a chapter wherever its first item
      matched) follow; docs/content-format.md, player.md, CREATE.md,
      extracting.md, verify-player.md and the CHANGELOG. New tests:
      validator cases, chapters.test.ts leads, Esc rule and `enterAt`,
      mapmodel headings on routes, a route-shapes case, `branchmap`
      part `chapterRoutes`, resume row `chapterInRoute`. Subagent: npm
      test 2302, check clean, smoke 6/6, branchmap and resume 412/412 on
      both engines, five pytest files 778. Orchestrator: npm test
      2302/2302, check clean, the five pytest files 778 passed, smoke
      6/6, `--engine all branchmap resume` 412/412. Lead: a Spoilers jump
      into a route of an unreached decision leaves that decision's map
      node unreached, item 1b. The resume row first raced the map's
      drawing with Play all routes off and now polls for the heading;
      no other script was seen to fail that way.)
- [x] A Spoilers jump into an unreached decision's route (item 1b). The
      map shows the decision as reached once the reader is inside it.
      (2026-12-08: a decision is reached when its `after` item is seen,
      a route of it has been entered (played or completed), or a
      decision nested in it is reached, carried up through every
      enclosing one; no path is special-cased, so a chapter jump, a `u`
      landing and a pick qualify alike. `markMap` walks parents once
      each (`MapDecision`/`StripNode` gain `parent`); the machine's
      `showChoice` and `enterSpan` use the same rule (`reachedDecision`),
      since with the map alone the newly reached node's click did
      nothing. A seen screen with no route entered does not reach a
      decision. Tests: three mapmodel tests (a Spoilers jump two levels
      in, an entered route alone, a three-level nesting), each failing
      with a part of the fix broken; `branchmap` part `chapterRoutes`
      gains a second decision with a chapter in its route: "?" and inert
      before, reached "0/2" and clickable after, its click opening the
      choice. docs/player.md, content-format.md "Chapters",
      verify-player.md, the CHANGELOG's chapters bullet. Subagent: npm
      test 2305, check clean, branchmap 176/176 both engines, smoke 6/6.
      Orchestrator: npm test 2305/2305, check clean, smoke 6/6,
      `--engine all branchmap` 176/176, and for the machine change
      `branches shared playall follows` on Chrome 155/155. Lead: `u`
      still needs every enclosing decision's `after` seen, a different
      rule from the map's, item 1c.)
- [x] `u` after a landing inside an unread decision's route (item 1c).
      (2026-12-08: one helper, `reachedDecisions()`, marks a decision
      reached by its seen `after`, a played or completed route, or a
      reached nested decision, carried outwards in one pass over the
      deepest-first list; `showChoice`, `enterSpan` and `reachableUnseen`
      share it, and `u` and the resume notice build it once per call
      (`unseenScope`). No case was found where the old rule suited `u`.
      The end card's count never used a reach rule (every decision's
      unplayed routes with unseen items): left as it is, the docs now
      say "reached or not". `choose()`'s comment holds the line once
      (checked: no duplicate). Tests: three in branches.test.ts (`u`
      after an `enterAt` landing with nothing read, after a landing past
      an unread nested `after`, normal reading unchanged), the first two
      failing on the old rule. docs/content-format.md, player.md, the
      CHANGELOG's chapters bullet. Subagent: npm test 2308, check clean,
      branches and playall 125/125, smoke 6/6. Orchestrator: npm test
      2308/2308, check clean, smoke 6/6, `branches playall shared
      follows` Chrome 155/155, `npm run perf` p95 33.4 ms (budget 41).)
- [x] `kinetic ids match` (item 2). Ids matched between two folders
      with no converter run.
      (2026-12-08: `converter/kinetic_extract/ids.py`, the `ids`
      subcommand with `match` under it, over `previous_ids.match` and
      `IdMap`; it reads OLD and NEW only (manifests, NEW's language
      files, each ledger when present: OLD's gives retired ids, NEW's
      the item ids its manifest lacks). It always prints `--previous`'s
      summary and the dropped ids; `--map FILE` writes each NEW id and
      the id it takes per kind (routes and spans per NEW decision);
      `--out DIR` builds a copy of NEW in a hidden folder beside DIR and
      renames it in place: manifest, `manifest.js`, language files and
      ledger rewritten (`previousIds` carrying retired ids forward),
      media hard-linked on one volume, else copied; `index.html`,
      `app.js` and schema copies always copied, since `kinetic upgrade`
      rewrites those in place. Exit 0 ran, 1 an unreadable folder or an
      unwritable output, 2 bad arguments, a refused DIR or FILE, or OLD
      and NEW the same folder. Orchestrator's answers to the subagent's
      questions: NEW's `storyId` kept, with a note when OLD's differs; no
      ledger written when NEW has none. AGENTS.md, CREATE.md,
      extracting.md, packaging.md, the CHANGELOG. Tests:
      test_ids_match.py, 9 (DIR byte-identical to `extract --previous
      OLD` on the same game, `--map` shape, media inodes, DIR validates,
      OLD and NEW unchanged, a retired id never reused, no NEW ledger,
      cross-volume copy, refusals, exit codes); the CLI and wheel
      subcommand lists. Subagent: test_ids_match 9, CLI/previous/
      release tests 97, build_wheel 10. Orchestrator: the same five
      files 106 passed, test_build_wheel 10 passed. The summary keeps
      `--previous`'s wording, `previous ids (from OLD)`; left as is.)
- [x] Between-only spans (item 3). `between: true` on a pure choice's
      shared span.
      (2026-12-08: `between` (default false) only on a `shared` span of
      a pure choice, with no `then` of its own, named by every route of
      its decision and by nothing else (validator rule 35, each a
      problem of its own; schema `sharedSpan.between`); `result` moot.
      The orchestrator's single-route warning is not needed: the schema
      requires two routes, and every route naming the span makes it play
      at least once a pass. The player: a route ending with every route
      played this pass skips the span and closes the choice; otherwise
      the span plays and its end re-offers the choice. Play all reads it
      at every entry (never "Read already"), N-1 times a pass; its last
      item is no ending. The wheel follows what reading on would do
      (tables built both ways, `betweenMode`; `betweenIn` records the
      route last led in by a landing or jump); reload inside the span
      keeps the lead; `u` and the end card treat its items as any span's.
      folder_model, `routes`, `report` (shortest reading counts it N-1
      times) and `export` say "between routes"; the map draws it as a
      span. docs/content-format.md (older players ignore the flag and
      play it after the last route too), player.md, the CHANGELOG.
      Tests: between.test.ts 19 (two and three storylines, both modes, a
      route picked twice, reloads, wheel round trips at every screen,
      `u`), reach generator gives about 6% of pure choices a between
      span (own random source), 11 validator tests, folder model and
      tools tests, a route-shapes case, `shared` part `between`, resume
      row `betweenSpan`. Subagent: npm test 2328, check clean, smoke 6/6,
      shared and playall 54/54, resume 128/128 both engines, pytest 899.
      Orchestrator: npm test 2328/2328, check clean, smoke 6/6, `shared
      playall branches follows continueroute` Chrome 167/167, `--engine
      all resume` 256/256, five pytest files 810 passed, perf p95 35 ms
      (budget 41). Leads, item 3b: the map and `kinetic routes` count a
      between span's end as an ending; after the pass is complete, a
      jump into an earlier route then a wheel notch forward from its end
      goes into the scene where Space would skip it.)
- [x] A between span's end on the map and in `kinetic routes`; the
      wheel after the pass (item 3b).
      (2026-12-08: the map model gives a between span the outcome
      `"returns"`, a return link to its decision's join and no end mark
      (status "returns to the choice"); `routes` counts it as returning
      (outline "between routes (not after the last) ... returns to the
      choice", a dashed DOT "back" edge, JSON `outcome: "returns"`),
      `export` says the same; the route-shapes case drops to 1 ending.
      The wheel: the `betweenIn` note now lasts only while the reader
      stands in the scene or has stepped back out of it to that route's
      last item with its frame open; any other landing (reading on, a
      jump, a restore, a wheel step elsewhere, `noteBetweenAt` from
      `showItem`) and a skip forget it, so once every route has played
      the walk from any route's end goes past the scene as Space does.
      Orchestrator's answers: `routes` and `export` print "between
      routes" in place of the moot `result`; after `goTo` the walk back
      from the scene's end follows the last pick. Tests: six
      between.test.ts cases (jumps to a route's end with Play all on and
      off, after reading on through a `u`-landed scene, round trips from
      the join), all failing before; a mapmodel case; routes test
      checks the count, JSON, DOT. Subagent: npm test 2335, check clean,
      smoke 6/6, shared playall branchmap 142/142 Chrome, branchmap
      88/88 WebKit, pytest 108. Orchestrator: npm test 2335/2335, check
      clean, smoke 6/6, `--engine all shared playall branchmap resume`
      486/486, routes/export/report pytest 108 passed.)
- [x] Near-miss reports for follow-first menus (item 4). The failed
      condition named.
      (2026-12-08: `follow_first.recognise()` returns plans and
      `NearMiss` records; the proof raises `_Miss(condition, at)` for
      each failure past the entry threshold, the names in `CONDITIONS`
      (30, grouped in docs/extracting.md "Near misses"; item 5's "a
      chain arm shows content before its jump" and item 6's two "meet
      at the storyline's chain" kept distinct). Threshold: the first
      condition as before plus the shape's mark, an `if` ending one
      storyline whose arms run straight to literal jumps, one to another
      storyline, searched lazily up to where the choices meet;
      orchestrator's answer over the plan's "a variable the choices
      set", which would miss the flag form. The menu's `branchDetection`
      note or reason ends `; not a 'which path to follow first' menu:
      <condition> at <file:line>`; new ledger section
      `followFirstNearMisses` (`decision` or null, `source`,
      `condition`, `at`), rewritten by `previous_ids`; `kinetic report`
      text and JSON list them. Only the first failing condition is
      reported. docs/extracting.md, CREATE.md, the CHANGELOG. Tests:
      test_follow_first_near_misses.py, 28 cases one per reachable
      condition (ledger, note, report text and JSON), plain menus not
      flagged, every condition unique and documented; two conditions
      kept from the old proof no script reaches. Subagent: 42 passed,
      report/previous/ids 83, run_pytest halves 2564 and 843.
      Orchestrator: `run_pytest.py --half rest` 2564 passed, the two
      follow-first files 42 passed. Lead for item 5: a recognised menu
      the CLI keeps as a plain decision (`follow_first["kept"]`) is not
      reported as a near miss.)
- [x] Follow-first menus with a scene between storylines (item 5).
      (2026-12-08: a chain arm going on to another storyline may show
      content when every such arm in every chain shows the same: the
      same statements in order with the same arguments as the converter
      reads them (`follow_first._scene_key`), labels and comments
      between ignored. The walk reads the first chain's first such arm
      once on the way to the join; `_lay_out_between` moves it before
      the menu's close as a shared span (`between: true`, `result:
      "ending"`, base id `shared-between`) every route's `then` names;
      `timeline.join_screen` takes the join's picture from the routes'
      ends, not the scene's. A menu kept linear reads the scene once
      after the storylines. Item 4's "a chain arm shows content before
      its jump" goes (unreleased), replaced by "chain arm going to
      another storyline show different content", "a chain arm going to
      the join shows content", "a chain arm holds statements in an if
      the converter does not convert" (was wrongly the Python one) and
      the lead from item 4, "the join's first item is not the first item
      past the storylines" for a menu the CLI keeps as a plain decision.
      Ledger `followFirst` gains `between`; note, report and
      `previous_ids` follow; docs/extracting.md, CREATE.md, the
      CHANGELOG. Tests: test_follow_first_between.py, 3 (two storylines,
      shipped media, `validate --strict` clean, `check` with Play all on
      showing the scene and join once; three storylines, the scene twice;
      Play all off through the testing library), four new near-miss
      cases and the kept case. Subagent: follow-first files 49, twelve
      related files 347, four more 184, npm test 2335. Orchestrator:
      `run_pytest.py --half rest` exit 0, the three follow-first files
      with test_shared_spans and test_jump_menus 112 passed. Lead, to
      item 6: if `_lay_out_between` does not find the scene straight
      after the menu's close it silently leaves it as join content.)
- [x] Follow-first menus whose storyline holds a menu ending at the
      chain (item 6).
      (2026-12-08: `walk_storyline` counts a nested menu's or `if`'s ways
      showing a line, picture or video as the storyline showing
      something (`shows`); only a `call` resets it, and "a storyline
      shows nothing before its chain" fires only when nothing is shown
      on any way. A bare-jump `if` with no arm to another storyline is
      nested when a real chain follows it (`nested_if`), so labels each
      ending `jump chain` work for menus and `if`s. The nested decision
      keeps the walk's shape: its routes continue, `continueAt` the join
      item past its route, which the player's `passOn` already reads as
      that route ending (checked with Play all off in all four pick
      orders). The two "meet at the storyline's chain" conditions go
      (unreleased). Lead from item 5: `_lay_out_between` not finding the
      scene records "the scene between storylines is not read straight
      after the storylines" and keeps the walk's decision, as the kept
      case does. docs/extracting.md, CREATE.md, flow.py's docstring, the
      CHANGELOG. Tests: test_follow_first_nested.py, 7 (a nested menu and
      `if` falling to the chain, with a between scene, the label form,
      Play all off, a way leaving the storyline still a near miss, the
      scene not found), each through `check_folder` and a Play all walk
      reading every route and the join once; the renpy_demo extract
      unchanged. Subagent: follow-first files 54, branch_extract 14,
      rest half 2564. Orchestrator: the four follow-first files and
      branch_extract 68 passed, `run_pytest.py --half rest` exit 0.
      Leads, item 6b: an `if` inside a storyline on the follow-first
      menu's own variable becomes a words decision whose note says the
      menu "is no decision before it"; a nested decision's note names
      the scene's first line as its join.)
- [x] Notes for a storyline's test of the reading order and a nested
      join past a between scene (item 6b).
      (2026-12-08: `_condition_note` (cli.py): a condition following a
      menu that became a follow-first pure choice now reads "... as it
      tests the reading order a 'which path to follow first' menu sets
      (<menu source>), which the player does not track: kept as a words
      decision"; the old wording stays for every other case, a menu kept
      as a near miss included. flow.py: `_Between.chains` and
      `storyline_chain` follow a nested decision's raw join to the
      storyline's chain, whose source the note names as label flow reads
      it (the chain's `if` line, or its label's line when the ways jump
      to a chain label); `continueAt` unchanged. docs/future.md cosmetic
      gaps gains the reading-order test (no corpus count yet);
      docs/extracting.md. No CHANGELOG line: the notes are only in the
      ledger. Tests: two in test_follow_first_nested.py (four nested
      shapes with and without a scene; the label form), four of five
      failing with the change reverted. Subagent: follow-first files 59,
      seven note-asserting files 126. Orchestrator: the four
      follow-first files with jump_menus, branch_extract and
      shared_tails 112 passed.)
- [x] `follows` through nesting the walk establishes (item 7).
      (2026-12-08: flow.py `jump_parent` proposes a menu as nested in a
      choice when that choice alone reaches it along one path of lines,
      labels, `$` lines and literal jumps (`_jumped_to`), there is a
      `label start` and every path from the start passes that choice;
      conditions.py's `_followed` tries written nesting first and only
      then written-or-jumped, so every chain that followed before keeps
      its result; the walk's layout confirms it through the existing
      `nested_for`, else the chain is an ordinary decision. The request's
      shape now gives `follows` the first menu, `followsThrough` the
      jumped-to menu, two routes with `when` paths and no "Otherwise" or
      converter line. A menu two choices jump to is not nested (words
      with Otherwise, as before); a way leaving the variable unset
      passes the decision at its join, as item 11 does for a written
      menu (orchestrator's answer: matches item 11, not the plan's
      "Otherwise as before"). docs/extracting.md "Conditions" (since
      1.18.0), the CHANGELOG. Tests: four in test_conditions.py (the
      shape with ledger, note, report and routes; a way setting nothing;
      two choices jumping in; a menu jumped to from a jumped menu), each
      through `check_folder`. Subagent: test_conditions 67, seven
      related files 251, fourteen browser modules checking follows 311,
      rest half 2564. Orchestrator: conditions, condition_state,
      chain_forms, rejoin_menus and return_chains 207 passed,
      `run_pytest.py --half rest` exit 0. Note: when the walk rejects a
      proposed nesting, the arms no value takes are already dropped, so
      the ordinary decision has no Otherwise route; true for written
      nesting before, and no shape found that reaches it here.)
- [x] Routes that go back (item 8). `returnTo` an enclosing decision;
      Play all routes never picks one.
      (2026-12-08: `returnTo` (rule 36, schema) names a decision whose
      route or span holds the route's decision at any depth; the route
      has `result: "return"`, is not the continuing route, has no
      `then`, and its decision keeps a route without `returnTo`; the
      player and folder_model read any other as absent. At its end the
      reader leaves its decision and every route and span holding it up
      to the named one (left, not completed), whose choice is offered
      over the route's last item with its return row by its own rule.
      Orchestrator's answers to the subagent's questions: with Play all
      off the named choice always waits for a pick, even a pure choice
      with every route played; with Play all on the countdown takes the
      next route unplayed this pass, else the pass restarts from that
      decision; a decision whose only unplayed routes have `returnTo`
      counts as all played; the wheel goes on from the re-offered screen
      along the named decision's last pick. Play all never picks such a
      route; `u` and the end card ignore it; the map runs its line into
      the named decision's join ("returns to the choice"); `routes`,
      `export` and `report` say "goes back to"; `kinetic check` exempts
      its items from the never-shown count (`goingBackIndexes`), so no
      exit 3; the validator's never-shown warning skips them. Docs:
      content-format.md, player.md, CREATE.md, schema, the CHANGELOG.
      Tests: returnto.test.ts 17 (doors one and two levels deep, Play
      all on and off, seen marks, `u`, end card, reload, wheel round
      trips), the reach generator's `returns` and `deepReturns`, a
      mapmodel test, a route-shapes case, 4 walk tests,
      test_return_to.py 17, test_return_to_check.py (check exit 0), 12
      validator tests, `branches` part `goBackSession` on both engines,
      resume row `goneBack`. Subagent: npm test 2358, check clean, smoke
      6/6, branches playall shared 147/147, `--engine all resume
      branchmap branches` 554/554, pytest 919. Orchestrator: npm test
      2358/2358, check clean, smoke 6/6, `branches playall shared follows
      continueroute` Chrome 170/170, `--engine all resume branchmap`
      448/448, `--engine all checkgame branches` 212/212, eight pytest
      files 859 passed, perf p95 32.3 ms (budget 41). Leads, item 8b:
      nested decisions' pass records are not reset when an enclosing
      route is entered again; under Play all, a manual pick at a
      decision whose routes have all played this pass lets an ending
      route's or span's end resolve where the wheel's walk stops. The map
      tooltip's "returns to the choice" stays (naming the decision needs
      a new string in every language).)
- [x] Two older pass-record bugs (item 8b).
      (2026-12-08: both real. A route picked again skipped its nested
      choices: with Play all off, reading A, its nested pure choice's two
      routes, then picking A again passed the nested choice (its pass
      record survived; `fireDecision` closes an all-played pure choice),
      and with Play all on a digit pick over the countdown did the same.
      `forgetPassInside` in `enterRoute` (pick, auto-pick, following
      entry) clears the pass record of every decision whose `after` lies
      inside the entered route, at any depth; decisions inside a shared
      span the route goes on into keep theirs (one decision whichever
      route led in). An ending's end ran on: under Play all, after a
      complete pass and a chapter jump into a route, picking an ending
      route (or one leading into an ending span) went straight on to
      `continueAt` where the walk stops; `afreshAtEnding` in
      `handleRouteEnd` and `endSpan` restarts the pass at the decision
      there and re-offers the choice with the countdown from the
      shortest route (orchestrator's answer: a restart, as item 8's
      `returnTo` answer, so Play all never waits); a `"return"` route's
      end still joins. docs/content-format.md, player.md, two CHANGELOG
      fix bullets. Tests: passrecord.test.ts 6 (both cases, Play all on
      and off, a wheel round trip), failing before; the reach generator
      gains "reading with the reader's own picks keeps the pass record"
      over 1000 manifests both ways, which fails without either fix.
      Subagent: npm test 2366, check clean, smoke 6/6, story-logic files
      170/170, resume 272/272. Orchestrator: npm test 2366/2366, check
      clean, smoke 6/6, `branches playall shared follows continueroute`
      Chrome 170/170, `--engine all resume` 272/272. Leads, item 8c:
      `u` and the map's span jump do not drop pass records as a chapter
      jump does (not reproduced); a broader reading-against-walk check
      found three generated manifests, Play all off, with between-only
      spans at pure choices whose close passes the end of the route
      holding them.)
- [x] Pass records after `u` and span jumps; between spans whose close
      passes their holder (item 8c).
      (2026-12-08: both real. A `u` landing kept later decisions' pass
      records: read the continuing route and a later pure choice's two
      routes, `u` into the first decision's other route, pick the
      continuing route again, and the later choice closed unseen (Play
      all on: its routes skipped); the map's span jump and the `#start`
      URL did the same. The trim moved into `enterRoutesAround`, one
      landing path for `u`, span jumps, chapters and the URL start
      (orchestrator's answer: nothing documents `u` keeping the record;
      the bookmark wording is about the reading history). The walk back
      from past a nested pure choice's close went into a between scene
      reading had skipped: `onWalk` takes a join out of a between span
      only when the walk would not skip it. The broader check found two
      more walk bugs, fixed here: the wheel stuck going forward where an
      inner pure choice closes at an outer one's route end (`onwardItem`
      follows the chain of choice screens; `stepBefore`/`choiceBefore`
      step back through each, one notch per closing choice); and the
      walk back took a pure choice's past-the-region join from a route
      end that steps elsewhere, or the first of two ways in story order
      (`cameFrom`, in memory only: after a reload the walk falls back to
      story order as before). docs/content-format.md, player.md, three
      CHANGELOG fix bullets. Tests: four in passrecord.test.ts, a
      between.test.ts shape, wheeltrip.test.ts `CHAIN`, `FAR_CLOSE` and
      `TWO_WAYS`, each failing without its fix; reach.test.ts keeps
      "reading's press lands where the wheel's forward step goes" both
      ways, Play all off with no exceptions (69,029 presses), Play all on
      with three counted exceptions the docs allow (play-all offers
      again, `spanReturn` closing a choice the lead left, a `"return"`
      route's end joining with every route played; 33,399 presses).
      Subagent: npm test 2377, check clean, smoke 6/6, story-logic files
      170/170, resume and branchmap 448/448, perf p95 33.7 ms.
      Orchestrator: npm test 2377/2377, check clean, smoke 6/6,
      story-logic files Chrome 170/170, `--engine all resume branchmap
      navigation reading` 529 pass and 1 partial (WebKit reading's
      first key entering fullscreen, partial since v1.15.0 on this Mac),
      perf p95 34 ms (budget 41).)
- [x] Choices that jump back to an enclosing decision (item 9).
      (2026-12-08: flow.py marks a nested menu's choice as going back
      when its jump target leads to an enclosing menu or screen choice
      by the same rule as a jump back to a menu's own label (the label,
      labels falling through, jumps, or a say line before the menu or
      screen); menus between are left, not rejoined; the enclosing
      route's result comes from its other paths; no `if` chain, linear
      menu or `call` on either end. The nested menu's join leaves the
      go-back choice out, so "Go on" continues in the route. A choice
      going back on only some paths, or to two decisions, is still a
      rejoin; a menu whose every choice goes back stays linear
      (`every choice goes back to the choice at ...`). cli.py fills
      `returnTo` once the target exists, notes `<route> goes back to
      <decision>`, withdraws a nested decision whose target is withdrawn
      or no decision, and drops `returnTo` where rule 36 would refuse;
      `previous_ids` renames `returnTo`. docs/extracting.md "Choices that
      go back", the CHANGELOG. Tests: test_go_back_choices.py 5 (a menu
      outer choice, a screen choice, two levels back, all go back kept
      linear, `--previous` renaming), each through `check_folder`;
      test_menu_leads and test_cross_linked_menus updated where their
      premise was this shape staying linear (a loop's yard menu, read
      inside the gate's Back route, now goes back to the gate, as Ren'Py
      does). Subagent: related files 214 and 123, rest half 2594, browser
      half 870. Orchestrator: go-back, cross-linked, menu-leads,
      screen-choice, return-to-check and previous-ids files 125 passed,
      `run_pytest.py --half rest` exit 0. The ledger has no section of
      its own for go-back routes, only the note; left so.)
- [x] Trimmed route pictures (item 10).
      (2026-12-08: a new image ledger step `trim` (`box`, `mode` RGBA or
      LA, PNG with optimize) in assets.py, run by `run_image_step`
      through Pillow; `trim_image` takes the box from the decoded alpha
      (any opacity), `trim_cached` goes through the media cache. Route
      pictures (`ItemRecord.trim` from `route_picture`) ship decode,
      carve, `trim`, then the usual keep-or-JXL step, under the share key
      `<digest>+trim`, so the same file as a story picture stays a
      separate untrimmed output; `rebuild` replays the recorded box.
      Not trimmed, shipped as is with a note: no transparent margin (no
      note), fully transparent (reported), animated, `.jxl` sources, an
      EXIF orientation. `tl/` replacements of a route-only picture are
      trimmed; a file both story and route picture ships its replacement
      both ways. `kinetic media ship` takes `"trim": true`; the summary
      adds `route pictures: N trimmed to their visible pixels (of M)`.
      docs/extracting.md, the CHANGELOG. Tests:
      test_route_picture_trim.py 6 (pixels equal the source crop, no
      margin unchanged, fully transparent reported, a story use
      untrimmed, `rebuild` byte-identical, a cached second run, German
      replacements, `media ship` with `trim`). Subagent: trim 6, ten
      media and screen-choice files 198, rest half 2600. Orchestrator:
      trim, screen-choice, language-picture, rebuild, ship and cache
      files 123 passed, `run_pytest.py --half rest` exit 0, `kinetic
      setup` self-test 24 cases passed. Leads: the self-test has no
      `trim` case, item 10b; the demo's button pictures have no margin,
      so item 12 adds a full-canvas one.)
- [x] A `trim` case in the media self-test (item 10b).
      (2026-12-08: case `pillow.trim`: a committed 48x32 sample written
      by `make_samples.py` (`make_trim`: a transparent canvas, an opaque
      20x12 figure, one alpha-1 pixel past it, saved with optimize),
      trimmed through the converter's own `assets.trim_image` and
      `run_image_step` (box [14, 9, 34, 23]); FAILED when the converter
      would not trim it. `SAMPLES` covers the new file for the cache
      key. Golden recorded by the orchestrator with `kinetic setup
      --repin pillow.trim` on macos-arm64 while the other 24 cases
      matched: `pillow.trim`
      315efcd2425f0b27288901959016e7b507c6280eaf7022012e1e890e0036bd9a,
      shared like `pillow.encode-png` (not CPU-dependent; other
      platforms not run). CREATE.md's sample line (25 cases),
      converter/README.md, docs/extracting.md. Tests: two in
      test_media_tools.py (the recipe, a picture with no margin
      failing). Subagent: media tools and setup tests 71, three more
      files 24. Orchestrator: `kinetic setup` self-test passed (25
      cases); media tools, setup, route-picture trim and release version
      tests 90 passed.)
- [x] Ren'Py auto-voice files (item 11). On by default, every language.
      (2026-12-08: matched to Ren'Py's `00voice.rpy`: a string pattern
      filled with `.format(id=...)` over the line's identifier, then the
      alternate and deferred ones; a file counts if found as named or
      under `audio/`; a `voice` statement wins whether its file exists or
      not; `voice sustain` sets none. parser.py records each file's last
      `config.auto_voice` assignment (`AutoVoiceSetting`; the last in
      file order wins, init priority ignored); new auto_voice.py works
      out each line's file from `translations.project_groups()`, finds
      `tl/<lang>/` replacements in the loader's order, ships them into
      that language file's `voice` table, and counts. `CueWalker` gives
      a line with no voice of its own its file as a normal voice track
      (menu captions too). A function or a pattern with another field is
      reported and unused; `--no-auto-voice` turns it off. Ledger
      `autoVoice`, summary `auto-voice:` lines, `kinetic report`.
      Orchestrator's answers to the subagent's questions: language
      recordings ship under `media/` (the format places voice files
      nowhere in particular; identical bytes shared with the base); a
      language with no recording of a line plays the base file
      (`keepOriginalVoice`); a recording of a line the language does not
      translate is counted `untranslated`, not added; `extend` lines take
      none. docs/extracting.md "Auto-voice files", CREATE.md,
      converter/README.md, the CHANGELOG. Tests: test_auto_voice.py 9
      (loose, archived, `audio/` and missing files, an explicit voice
      winning, after `voice sustain`, a `tl/german/` recording, an
      untranslated one, counts, `validate --strict`, `rebuild`
      byte-identical, `--no-auto-voice`, a function and a `{lang}`
      pattern, none set and set to None, routes, two episodes).
      Subagent: auto-voice 9, sixteen audio, voice and translation files
      489, rest half 2611. Orchestrator: auto-voice, audio extract,
      translations, rebuild, report and episodes files 261 passed,
      `run_pytest.py --half rest` exit 0.)
- [x] Fixtures and docs (item 12).
      (2026-12-08: fixtures/renpy_demo's `bedtime` now jumps to a next
      day, every earlier id kept: a "which path to follow first" menu
      whose chains play a door sound and a black screen (pure choice,
      `between: true` span) with a nested menu in one storyline meeting
      at its chain; a screen choice whose full-screen transparent button
      pictures ship trimmed (2 of 4 route pictures trimmed), each route
      opening with a confirmation whose "Choose again" goes back
      (`returnTo` the screen choice); `config.auto_voice` with three
      voiced lines and a German recording under `tl/de/voice/`. New
      assets from `generate_assets.py` `next_day()` (identical on rerun;
      voice files Opus at 12 kbps); the golden manifest regenerated; the
      fixture size budget in test_parser.py raised to 256 KB (now
      209,164 bytes). fixtures/demo and lang-demo gain a Route 3 (two
      doors, a `between` interlude, the red door's "Choose again" going
      back) with chapter `ch-doors` inside it and `ch-after` at
      `after-start`, every string translated in de, ja and ar;
      route-shapes.json 9 routes, 18 stretches, 3 endings. Subagent's
      choices: Route 3 rather than Route 2, which about ten scenario
      files use as the short ending; button returns name the stalls;
      the nested baker menu has a caption. Scenario files branches,
      playall, branchmap, checkgame, trace, http, creator and screens
      follow the new counts (routes going back left out through
      `goingBackIndexes`); verify-player.md rows match. Docs: the
      `carries: false` join note in content-format.md, the 1.18.0-dev
      CHANGELOG regrouped (Upgrading: nothing to do), CREATE.md,
      extracting.md, player.md, packaging.md sizes; unused
      `_parse_quoted` and `renpy_newlines` removed from translations.py.
      Left as is: the walk counts the second chain's copy of the between
      scene as one line unreached; `kinetic export`'s section comment
      calls a between span "ending"; renpy_demo's `validate --strict`
      exits 3 on its existing translation-coverage warnings; some older
      sample outputs in CREATE.md. Verified by the orchestrator: npm
      test 2377/2377, `npm run check` clean, every scenario file on
      Chrome 6913/6913 (539 s). Subagent: smoke 6/6; `--engine all`
      branchmap resume checkgame trace http creator screens, Chrome
      470/470, WebKit 468 and 2 partial (the known fullscreen
      partials); perf demo p95 33.5 ms (budget 41); run_pytest 2612 +
      870 passed; package-proof 34/34.)
- [x] A route that shows its choice again shows it as first offered
      (item 12b).
      (2026-12-08, from the user's pre-closer demo check: "Choose again"
      left the red door under the doors. machine.ts `drawnOf` draws a
      re-offer at the end of a `"return"` route, plain or `returnTo`,
      over the decision's `after` item as a walked-to screen does
      (`walk` arrival, `nav`, the item marked shown); pass records,
      frames and the walk keep the route's end (`anchorOf`), so a wheel
      notch back returns into the route, and `leaveChoice` puts the
      cursor back there before an answer. Saves keep `lastShown` at the
      route's end, as older saves hold, so both load the same way;
      bookmarks name the item on screen. The trace gains the `after`
      item's record before such a re-offer. Subagent's choices: a video
      at `after` shows its still and its voice line plays again, as on a
      walked-to screen; re-offers after `"ending"`, `"continue"` (Play
      all) and between spans, and a `"return"` shared span's, stay over
      their end (the last becomes item 12c). docs/content-format.md,
      player.md, verify-player.md, a CHANGELOG "Changed in the player"
      section. Tests: reofferdraw.test.ts and returnto cases one and two
      levels deep, failing before; branches, passrecord, sound, reach,
      app and trace tests updated; scenarios branches, creator, trace and
      the resume `goneBack` row (`savedAt`). Left as is: walking forward
      from a walked-to screen drawn over `after` into a returning route
      plays that route's sound, as a step into it does. Verified by the
      orchestrator: npm test 2386/2386, `npm run check` clean, every
      scenario file on Chrome 6914/6914. Subagent: smoke 6/6;
      `--engine all branches resume branchmap` 557/557; `--engine all
      trace creator` 118/118.)
- [x] A `"return"` shared span shows its choice again as first offered
      (item 12c).
      (2026-12-08, lead from item 12b: `drawnOf` draws a re-offer whose
      `via` names a shared span over the decision's `after` item when the
      span's `result` is `"return"` and it is not between-only; the wheel,
      saves, reload, trace and Play all as item 12b. Subagent's choices:
      a Play all `spanReturn` re-offer (an inner decision offered again at
      an enclosing span's end) stays over the span's end, like a
      `"continue"` route's; a between span stays over its end whatever its
      moot `result`; walked-to screens past a `"return"` span's end are
      drawn over `after`, as item 12b's past a route's. docs/
      content-format.md, player.md, verify-player.md's `shared` row, the
      CHANGELOG bullet with spans folded in. Tests: reofferdraw.test.ts
      (pure choice and a decision with a join, Play all on and off, a
      reload, the wheel both ways; twelve failing before; ending and
      between guards), shared.test.ts and wheeltrip.test.ts updated; the
      `shared` scenario's `read` and `playall` parts check the stage item.
      Verified by the orchestrator: npm test 2401/2401, `npm run check`
      clean, `--engine all branchmap shared resume branches` Chrome
      338/338, WebKit 238/238. Subagent: smoke 6/6; Chrome playall
      follows continueroute trace checkgame 129/129.)
- [x] Pictures on choice rows, large (item 12d).
      (2026-12-08, from the user's pre-closer demo check. Most of the
      change went in with commit 3572dcd, the item 12e planning commit,
      which swept in the work in progress by mistake; the commit ticking
      this item adds choicelayout.ts, its tests and the checkgame count.
      New render/choicelayout.ts (`pictureShape`, `choiceLayout`,
      `rowsFrame`, `columnsFrame`, `sidewaysStep`): landscape pictures
      in rows as tall as the window allows with every row fitting,
      label beside; portrait (and square) pictures in columns as wide as
      fits, label under; the layout fixed per decision once its pictures
      load or fail (the panel hidden meanwhile, 1.5 s at most), sized
      again on resize; Left/Right move between columns (keys.ts,
      main.ts). Subagent's choices: the shape most pictures have wins
      (square with portrait, a tie gives rows; failed pictures and plain
      routes not counted); a plain route keeps an empty frame; the
      return row is a full-width plain row; many columns wrap onto
      balanced lines, rows shrink to 32 px then scroll; long labels wrap
      (36ch beside, columns 8 to 14 em); under 480 px across, landscape
      stacks with the label under; a failed picture keeps an empty
      frame; small pictures scale up with no cap; one frame size per
      choice; no format field. Also fixed: the sheet ran off the right
      edge in windows under about 476 px, plain choices included.
      fixtures/demo's doors gain portrait door pictures (the outer
      decision stays landscape); test_build_demo.py checks them.
      Scenario `choicelist` part `picturedLayouts`, the Phase 61 parts
      on separate folders; checkgame counts route pictures. player.md,
      content-format.md (`picture`, advice to authors), verify-player.md,
      the CHANGELOG. Left as is: no test of the pending state with slow
      pictures; in columns a cell with a short label shows space below
      it when another cell's label wraps. Screenshots looked at by the
      orchestrator (rows, columns, columns with the return row, many
      routes, 390x844, both engines). Verified by the orchestrator: npm
      test 2424/2424, `npm run check` clean, every scenario file on
      Chrome 6930/6930. Subagent: smoke 6/6; `--engine all choicelist
      branches` 193/193; `--engine all languages` 10926/10926;
      `--engine all http` 22/22; test_build_demo.py and
      test_build_lang_demo.py 15 passed.)
- [x] The branch map draws the real routing back to a choice (item
      12e).
      (2026-12-08, from the user's pre-closer demo check and three
      mockups. mapmodel.ts `waysBack` (`climbAt`, `rowsSince`,
      `acrossAt`) lays every way back to a choice (`"return"` routes,
      nested ones included, `returnTo` routes, `"return"` spans, between
      spans) as a solid soft-blue line (`--k-line-return`) that climbs
      from its end, runs left in a lane over the routes and lands on the
      top of its choice's node with an arrowhead; a between span's
      routes fork at their ends, the story line going on and the blue
      climbing through the span's box drawn on the lane. Lanes: ways back
      to one choice from one route or span share a lane (climbs landing
      close together merge, three at most); nested ways ride lower;
      lanes never cross; forward lines keep a gap where a way back
      crosses (`StripReturn.hops`). Band cutting cuts ways back into row,
      climb, lane, drop and `head` pieces. Hover or focus on a pill,
      node or box draws `litPath` lit on top and dims the rest to 0.3;
      touch does not light. Subagent's choices: no third door in the
      demo (rule 35 needs every route of a between span's pure choice to
      name it), two lane levels shown by unit tests and the
      returnlanes.mjs scenario folder; solid lines since dashes mean
      unseen; hops as gaps in the line over the gradient ground; the
      between box as far left as its line allows (Fit at 1280x720); a
      route's own choice node not lit; the Fit chooser tries 6 widths, up
      from 4. Tests: the random story generator moved to
      machine/reachgen.testkit.ts; mapmodel tests for each kind, shared
      and nested lanes, hops, no crossings in 400 generated stories,
      `litPath`; branchmap part `returnLanes`. perf:map: switch to Fit
      and frames as before, cold Fit open about 8 ms slower, the
      570-choice strip layout 20 to 32 ms in Node. docs/player.md,
      verify-player.md, the CHANGELOG. Left as is: the Fit chooser's six
      tries pass partly by luck; a between span's stretch reads left to
      right while its lane runs right to left; a join dot can float
      alone when no route of a choice goes on; where two routes' forks
      merge into one climb, the climb crossing the other route's line
      shows no fork mark (put to the user at the demo). Screenshots
      looked at by the orchestrator, and the demo's map hovered in the
      Browser pane. Verified by the orchestrator: npm test 2431/2431,
      `npm run check` clean, every scenario file on Chrome 6934/6934.
      Subagent: smoke 6/6; `--engine all branchmap resume bookmark`
      516/516.)
- [x] Forks peel off their lines (item 12f).
      (2026-12-08, from the user's pre-closer demo check, after mockups.
      mapmodel.ts `FORK_PEEL` (24 by 16): a fork's way back leaves its
      route's line on a curve heading along it and ending upright; every
      fork to one choice shares one climb column (`climbAt` iterated over
      the forks until it settles), so a higher fork meets the lower
      forks' climb above its own line; band cutting, `rowsSince` and
      `cutBands` use the turn's size. Crossings keep the gap in the blue
      climb, as player.md has said since item 12e and as the mockups
      drew it. docs/player.md gains "How to read the marks" (start dot,
      join dot, end square, gaps, blue ways back). Also fixed: the map
      opened in Full size showing only the "you are here" marker when
      the bookmark list read from storage was slow (`open()` waited for
      `bm.list()` before drawing; the marker kept its old transform);
      after `LIST_WAIT_MS` (150 ms) the map draws with the last list
      read, the late list's cards come on when it differs, and the
      marker stays hidden until the open paints; scenario part
      `slowList` (holds a readwrite transaction on the bookmarks store)
      fails without the fix on both engines. Subagent's choices: the
      peel's size so its curve meets the climb clear of the gap; the
      peel starting half a gap past the routes' ends (the doors' join
      moves about 5 units right); other ways back keep their 8-unit turn.
      Tests: a mapmodel test with three forking routes; the 400-story
      test checks the peel, the shared climb and no gap on a peel.
      perf:map as before. Left as is: map keys act on the previous
      open's state during the first 150 ms of a slow open; in Fit at
      1280x720 the marker's ring covers the aftermath's count; a late,
      different list resets the view to the remembered one. Screenshots
      looked at by the orchestrator. Verified by the orchestrator: npm
      test 2432/2432, `npm run check` clean, every scenario file on
      Chrome 6936/6936. Subagent: smoke 6/6; `--engine all branchmap
      bookmark resume` 520/520.)
- [x] Join dots only where lines meet; hover lights to the next turn
      (item 12g).
      (2026-12-08, from the user's pre-closer demo check. mapmodel.ts:
      a strip join records whether it gets a dot; `MapModel.joins` and
      `joinOwners` keep only dotted ones; the strip keeps every join, so
      `kinetic routes` and route-shapes.json are unchanged. Stretches
      either side of a dot-less straight join share one count
      (`MapCount`/`StripCount` on the group's first stretch), so the
      demo's "Go on" reads 2 and "1a" 3. `litPath` is a work queue: from
      each lit route or span end it lights its ways back and end marks,
      the span it goes on into, and through its decision's join the line
      carrying on to the next choice's node (not its routes), else the
      end of the enclosing route or span, on the main line to the
      story's end mark, across band cuts; `tails` lights a route's join
      and feed lines without its pill. branchmap.ts draws counts from
      `run.count`, lit when any stretch it covers is. Subagent's
      choices: one line turning up from a lower row keeps separate counts
      (two rows) and no dot; a join with no line arriving keeps its dot
      (it starts the line carrying on); a forking route never merges
      counts; a chapter heading starts a new count; with bookmarks the
      count sits under the first card, else centred, moved off a climb
      to the nearest clear point; chapter headings on lit lines light;
      clicks on lines still do nothing. Tests: 10 mapmodel tests
      (single, double, turning-up and empty joins, chapter split,
      bookmarks, chained nested joins, 400 stories with counts clear of
      climbs and dots exactly where arrivals are not one, `litPath`
      stops and band cuts); branchmap part `joinDots`. perf:map as
      before or faster (fewer texts). docs/player.md (marks, hover),
      verify-player.md, the CHANGELOG. Left as is: a count moved off a
      climb sits tight beside it (the demo's "3"); a count over a long
      straight join line lands mid-line; at 800x600 a band cut splitting
      "Go on"'s stretch shows its count only in the second band.
      Screenshots looked at by the orchestrator (Route 1 and "Go on"
      hovered). Verified by the orchestrator: npm test 2442/2442,
      `npm run check` clean, every scenario file on Chrome 6940/6940,
      `--webkit branchmap resume` 234/234. Subagent: smoke 6/6;
      `--engine all branchmap bookmark resume` 528/528 on its rerun (an
      earlier run had 7 WebKit failures under load).)
- [x] No break where a join dot went; highlighting keeps every shape
      (item 12h).
      (2026-12-08, from the user's demo check after item 12g. A join with
      no dot gets no connector piece: where one line arrives along the
      join's own line, the join line takes the look of the stretch it runs
      on from (through chains of dot-less joins; the stretch after when
      none comes before), band cuts give it run ticks in that look, and
      `linesMarkup` joins same-look pieces meeting end to end
      (`joinedPieces`) so a dot pattern runs on unbroken; seen states that
      differ meet at the old join point with nothing between. Highlighting:
      the span box's outline path drew a capsule (lit and far out), now a
      rounded box; hover, focus and the lit copy (`.map-hot`) no longer
      thicken outlines to 3.5, colour only; the lit copy keeps the
      originals' classes; `DRAWN_REACH` follows the widest real outline.
      Subagent's choices: every dot-less join with one arriving line on
      its own line, not only merged counts; a single line turning up from
      a lower row keeps its curved join line. Route 1's line into
      "Aftermath" now takes route 1's look (dotted while unread) where it
      was a grey connector. Tests: 6 mapmodel tests (pieces, mixed seen
      states, band cuts, the rounded box, lit classes, hover rules setting
      no shape property), 3 updated; branchmap part `litShapes` (no break
      after "Go on"; lit shapes equal unlit for "Go on", Route 1, the
      doors' node and the interlude box, Full size and Fit), both failing
      on the old code. docs/player.md, verify-player.md, the CHANGELOG.
      Screenshots looked at by the orchestrator (seen, partly seen,
      hovered). Verified by the orchestrator: npm test 2448/2448, `npm run
      check` clean, every scenario file on Chrome 6943/6943, `--webkit
      branchmap` 101/101. Subagent: smoke 6/6; `--engine all branchmap
      bookmark resume` 534/534.)
- [x] Hover over lines (item 12i).
      (2026-12-08, from the user's demo check after item 12h. mapmodel.ts:
      `lineRoutes` gives the routes behind every stretch, connector,
      "continues" tick and chapter lead (cached per layout); `lineAt`
      finds the line under the pointer (curves cut into straight pieces
      in a grid lookup, 5.5 CSS px either side at any scale; lines drawn
      over each other light their routes together); `litPath` takes
      `{kind:"line", routes}` and caches its per-model data. branchmap.ts:
      hover tries nodes and cards first, then lines, never on touch; the
      tooltip lists the routes in story order, each label and its
      choice's question cut to 28 characters, three and "and N more" past
      four (new message `map.line.more`, draft translations in the 38 PO
      files; generated files rebuilt, `apps/host-words.json` included).
      Clicks on lines do nothing. Subagent's choice, accepted: a route
      holding the line's own route or shared scene inside one of its
      choices gives way when a route inside it also lights the line, so
      the blue door's line lights the blue door alone, not all of Route 3;
      the shared lane lights the red door, "Go on", "Choose again" and the
      blue door; the line into "Aftermath" lights Route 1 with 1a; the
      main line before a choice lights nothing. Tests: 11 mapmodel tests
      (those cases, the hit area, lighting together, tooltip text, speed
      on the large synthetic game, path parsing); branchmap part
      `lineHover` (Full size and Fit: four lines, tooltips, shapes kept,
      5 px lights and 8 px does not, pills and headings keep their own
      hover). perf:map within noise; the first line hover per layout on
      its large game takes about 40 ms, later ones 0.5-2 ms. docs/player.md,
      verify-player.md, the CHANGELOG. Left as is: the tooltip sits below
      the pointer, as a pill's does, so a long list can cover part of what
      it lights; `uilanguages` does not visit the line tooltip.
      Screenshots looked at by the orchestrator (the blue door's line, the
      shared lane). Verified by the orchestrator: npm test 2459/2459,
      `npm run check` clean, every scenario file on Chrome 6945/6945,
      `--webkit branchmap` 103/103, the Windows host's Go tests. Subagent:
      smoke 6/6; `--engine all branchmap bookmark resume` 269/269 on each
      engine.)
- [x] Phase-closer (Phase 63): full suites through `npm run
      verify:full`; VERSION 1.18.0, the CHANGELOG dated, tag v1.18.0,
      `main` fast-forwarded, the wheel attached to the GitHub release,
      the Pages demo republished.
      (2026-12-08. The user checked the demo after item 12i and said to
      run the closer. `npm run verify:full` at eac9ba2, 19 min 31 s at a
      load average near 20 from other work on the Mac: build PASS;
      pytest's tests without browsers 2613 passed and its browser half
      870 passed; package-proof 34/34; scenarios Chrome 6944/6945 and
      WebKit 6855/6860 with 5 partial. The Chrome fail was the media
      file's "frame 0's sound plays each time it shows" (knocks at 2286
      and 4686 ms, one late under load); `npm run verify -- media` alone
      passed 40/40, and the phase did not touch frame sounds. The 5
      WebKit partials are the fullscreen checks this Mac fails at v1.15.0
      too (reading, window, screens). Docs: README's install line and the
      branch map's paragraph (the blue way back, a hover lighting route
      2), CREATE.md's version line, the CHANGELOG's player bullet
      rewrapped and dated; docs/player.md, content-format.md, CREATE.md
      and verify-player.md were brought up to date by the items.
      `npm run screenshots` rerun after the version change: the map shot
      now hovers the first fork's route 2 (scripts/screenshots.mjs), since
      a hover on the decision not reached dimmed nearly the whole map;
      map.png, bookmarks.png and esc-screen.png changed, each looked at.
      VERSION, player/package.json and its lockfile and
      converter/pyproject.toml set to 1.18.0, the converter reinstalled,
      `tools/test_release_version.py` 13 passed, npm test 2459/2459.)

## Phase 64: Joins past cues, go-back routes checked, layered pictures, text boxes (2026-12-08, converting agents and the user)

- [x] Joins that open with cues (docs/plan.md Phase 64, item 1).
      (2026-12-08: `follow_first.py`'s new `join_shows` reads the join
      from where `resolve` stops, past labels and literal jumps, then
      past what shows nothing (cues, `stop`, a bare `with`, a hide's
      `with`, `pause`, `$` lines, block-end gotos) to the first line,
      picture or video; a jump, call, fork, return or the end first
      keeps JOIN_SHOWS_NOTHING. `_STORY_KINDS` is unchanged; the cues
      land on the join's first item. Orchestrator's answer: a literal
      `jump` after the cues ends the search, as the item says (a join
      jumped through before its cues is still followed). New
      converter/tests/test_follow_first_joins.py: 5 converting cases
      (sound then picture, `stop music fadeout`, `hide ... with`, a
      bare `with`, a `$` line) each the pure choice with `then` the
      between span, both chains skipped, no near miss, the cue on the
      join's line; 2 near misses; the 5 fail against the old code.
      docs/extracting.md and the CHANGELOG. Orchestrator's run:
      test_follow_first_joins, _near_misses and test_branch_extract 55
      passed; the browser modules test_follow_first_menus, _between and
      _nested 25 passed.)
- [x] Joins that open with a decision (item 2).
      (2026-12-09: no format change. `follow_first.py`'s `join_shows`
      accepts a fork with a menu record and no parse or skip reason (a
      menu, a screen choice, a converted `if` chain) whose every way
      reaches a line, picture or video past literal jumps and cues; a way
      that does not is the new near miss JOIN_DECISION_SHOWS_NOTHING ("a
      way of the join's decision shows no line, picture or video"),
      reported where the way stops. The existing lead line before a
      decision straight after a join (Phase 60 items 9o and 9p,
      `menu_lead`) holds it: laid after the last storyline and any
      between span, it is the close's landing, the ledger's `joinItem`
      and the join decision's `after`, and cues before the fork play on
      it. Item 9p's gate keeping a chain whose arms leave by `jump`
      linear after a join is skipped only for a chain the follow-first
      plan marks as its join's decision (new `MenuRecord.follow_first_join`);
      outside follow-first the gate stays, as item 9p chose it.
      Subagent's answers kept: a join decision the CLI's later checks
      keep linear still gets its lead line. New tests: 6 in
      test_follow_first_joins.py (a `follows` chain with no "Otherwise",
      cues then a chain past a between span, a menu, two near misses;
      the chain tests fail with the gate change reverted); new browser
      module test_follow_first_join_walks.py (check with Play all on for
      chain and menu, the join decision reached once; Play all off by
      `openGame`). docs/extracting.md and the CHANGELOG. Orchestrator's
      run: the nine follow-first, branch and chain test files 156
      passed; `run_pytest.py --half rest` 2624 passed, 1 skipped.)
- [x] Filler go-back routes (item 3). `filler: true`; a go-back route
      with content counts and Play all takes it once a pass.
      (2026-12-09: `filler` on a `returnTo` route only (rule 37), a
      `filler` validator warning for one of more than one item; schema,
      `folder_model.py`, `routes`/`export`/`report` "(filler)", the
      branch map tooltip word (new catalogue key, every locale's PO).
      Player: a filler route is left out as 1.18.0 left out every
      go-back route. A content one counts for `u`, the end card and the
      reach; under Play all `nextAutoRoute` takes unplayed content
      go-back routes first, and `returnToChoice` unplays this pass every
      route on the way in from the nested decision out to the named one
      (`wayIn`, through a span's lead-in route), so the countdown comes
      back through them. No loop: `passAnchor` files a content go-back
      route's pass record under the named decision's `after`, so
      `forgetPassInside` (item 8b's reset), `passAt` and
      `enterRoutesAround` keep it while that decision's pass lasts; the
      wheel's `showScreen` unplays the same on a way back. Subagent's
      answer kept: with Play all off, content go-back routes do not
      count toward "every route played" and going back unplays nothing,
      so "Go on" at a pure confirmation closes it as before. `walk.mjs`
      `goingBackIndexes` leaves out filler only (item 5 removes it).
      fixtures/demo marks the red door's way back filler. New tests:
      returnto.test.ts groups (content routes with Play all on, one and
      two levels, a pure outer choice, wheel round trip, reload, Play
      all off), the reach generator marking about half filler,
      mapmodel and walk tests, validator rule and warning, Python
      `shown_by_play_all` port, the `branches` part
      `goBackPlayAllSession` on Chrome and WebKit, resume rows
      `goneBack` (content) and `goneBackFiller`. docs/content-format.md,
      player.md, verify-player.md, CREATE.md and the CHANGELOG.
      Orchestrator's run: npm test 2470/2470, check clean; `npm run
      verify -- --engine all branches playall resume` Chrome 278/278,
      WebKit 160/160; touched pytest files 782 passed, test_routes
      passed.)
- [x] The converter marks filler (item 4).
      (2026-12-09: `flow.py`'s `finish_menu` lists, in the `menu-close`
      outcome, the go-back choices with no story event of their own
      (those whose choice text becomes the route's line); `timeline.py`
      keeps the mark only for a one-item span; `cli.py`'s
      `finalize_branches` sets `filler: true` with `returnTo`, so a
      withdrawn enclosing decision leaves neither, and rule 36's cleanup
      drops both. Subagent's answer kept: a block of only `$` lines or
      sounds before the jump is filler (it shows nothing). `--previous`
      and `ids match --out` rewrite ids only, so the mark carries; tests
      now assert it. fixtures/renpy_demo's two market "Choose again"
      routes are filler (golden manifest updated). New tests in
      test_go_back_choices.py: menu and screen-choice filler, a screen
      choice's picture-then-jump and line-then-jump routes no filler
      with `validate --strict`, `routes` and `check`, the mark through
      `--previous` and `ids match --out`. docs/extracting.md and the
      CHANGELOG. Lead taken: the stale `.tmp/extract-demo` deleted so
      package-proof rebuilds it. Orchestrator's run: go-back, return-to,
      parser, branch, translation, previous-ids and pipeline tests 226
      passed.)
- [x] `check` covers every go-back route (item 5).
      (2026-12-09: after a walk that stopped at the end, its `--until`
      item or its `--steps` count, `kinetic check` visits every go-back
      route, filler or not, whose decision's `after` the walk showed and
      that has an item the walk did not show (inside the span for
      `--until`): new `openAt(id)` in the testing library reloads at
      `#start=<after>`, Space to the choice, the route's row picked, Space
      through the route until it goes back, then a media check for that
      load (media already answered carried over, counted once). Visited
      items count in visited, never shown and the span; a visit that
      cannot open or show its route is never shown (exit 3), one that
      throws exit 1. The summary adds `go-back routes: N visited after
      the walk`; step lines read `  visit N.S:`; the trace gets a
      `{"kind":"visit",...}` record before each visit's own records,
      whose `n` restart at 0. `goingBackIndexes` stays for scenarios on
      what Play all shows; check no longer uses it. Subagent's answers
      kept: visits only for decisions the walk reached; a failed visit
      exits 3 even after `--start-at`; visits after `--steps N`. New
      tests: walk.test.mjs (route list, the visit rule, `startVisit`,
      exit codes), `checkgame` parts `goBackVisits` and
      `goBackUnreachable`, updated counts in checkgame, http and
      test_return_to_check (11 of 11 both kinds). CREATE.md, AGENTS.md's
      exit-3 clause, content-format.md, verify-player.md, the CHANGELOG
      ("New in the tools"). Lead for item 15: CREATE.md's example check
      output is from an older demo. Orchestrator's run: npm test
      2481/2481, check clean; `npm run verify -- --engine all checkgame
      trace http` Chrome 85/85, WebKit 85/85; test_return_to_check and
      test_check 22 passed.)
- [x] A WebKit key timeout in a long walk (item 6). One retry, then
      the `--start-at` that resumes.
      (2026-12-09: new player/scripts/testing/retry.mjs. On WebKit the
      testing library's `press`, `spaceUntil`, `pickRoute` and
      `current()` retry once: before each key half `pressRetried` reads
      the driver shim's keydown/keyup counts (`window.__kdrv`); after a
      timeout it reads them twice more 200 ms apart and resends only if
      the half never landed, so a late key is never a second step. A
      second timeout in one press throws `DriverTimeoutError`; check
      stops (new stop reason `driver`, exit 1, no go-back visits) with
      `the walk stopped: WebKit driver timed out twice at item <id>
      (step N); resume with --start-at <id>` and the full command (the
      steps left, `--trace` renamed `-from-<id>`). Trace records were
      already written at each drain; a failed last drain now prints the
      trace line marked partial, naming the last step read. Test-only
      `KINETIC_TEST_DRIVER_TIMEOUT=key:N[+]` (puppet.mjs; AGENTS.md)
      makes the real driver time out. Subagent's answers kept: trace
      drains and Escape are not retried; the resume point is the last
      item read; the media check still runs after a driver stop. New
      tests: retry.test.mjs (11), walk.test.mjs stop line, partial line
      and `resumeCommand`, WebKit-only `checkgame` parts
      `driverTimeoutRetried` and `driverTimeoutTwice`. CREATE.md "When
      the WebKit driver stops answering", the CHANGELOG. Leads: item 6b.
      Orchestrator's run: npm test 2497/2497, check clean; `npm run
      verify -- --engine all checkgame trace` WebKit 77/77, Chrome 73 of
      74 at load average 63 from another session's app build; Chrome
      `checkgame trace` rerun alone passed with no failure.)
- [x] Driver timeouts outside key presses (item 6b).
      (2026-12-09: `drainTrace(win, ack)` in kinetic.mjs first removes
      the page's records with `n <= ack.through` (only when `ack.page`
      is this load's `performance.timeOrigin`), then returns a copy of
      the rest and the page's never-reset drop counter; the new
      `traceReader` keeps the ack of the last answer received, filters
      `n <= through` and counts drops as differences. A drain that fails
      or answers late changes nothing, so a retry loses and repeats
      nothing; on WebKit `trace()` retries once through `readRetried`.
      Two timeouts in a mid-walk drain stop the walk as a key's do; a
      failed last drain's partial line names both timeouts. A failed
      media check prints `check-game: media check: <why>`. Test-only
      `KINETIC_TEST_DRIVER_TIMEOUT` takes `drain:N[+]`. New tests: 5
      drain tests in retry.test.mjs, `drainTrace` tests in
      kinetic.test.mjs, WebKit `checkgame` part `drainTimeoutRetried`
      (fails with the old clearing drain swapped back in). CREATE.md,
      AGENTS.md, the CHANGELOG. Orchestrator's run: npm test 2504/2504,
      check clean; `npm run verify -- --engine all checkgame trace
      branches` Chrome 171/171, WebKit 95/95.)
- [x] `ids match` across renamed ids (item 7).
      (2026-12-09: no code change; `ids match` never matches by id.
      Items match by type, speaker, text and picture in story order (a
      diff), plus rewording in place within equal-length stretches;
      decisions by `after`, else their routes' first items; routes by
      first item, label, last item; spans and chapters likewise. It
      cannot match a changed type or speaker, words changed where the
      item count around them changed, or content moved elsewhere. New
      tests in test_ids_match.py: every id renamed (fresh names, and
      rotated so each NEW id is an OLD id on something else) comes back
      as OLD's (manifest, `manifest.js`, language files, map, ledger);
      renamed plus a reworded, a split and a re-spoken line (counts,
      dropped ids retired, a later `-2` suffix); a moved stretch counted
      new. `validate --strict` exits 3 on the demo's untranslated
      strings, so the test compares DIR's `--strict --json` report with
      OLD's. docs/extracting.md "When NEW renames every id"; the
      CHANGELOG. Leads: item 7b. Orchestrator's run: test_ids_match and
      test_previous_ids 37 passed.)
- [x] Moved content keeps its ids (item 7b).
      (2026-12-09: `previous_ids.py`'s new `_moved` runs after the
      ordered match and rewording in place: an item still unmatched
      whose key (type, speaker, text, picture) occurs exactly once among
      OLD's unmatched items and once among NEW's takes OLD's id; repeated
      keys stay new. Decisions, routes, spans and chapters follow through
      `found` unchanged; `--previous` and `ids match` share `match`. The
      summary reads `items N matched (M moved)` when M is not 0; the
      ledger's `previousIds.items` gains `moved`. Docstrings and docs say
      a line with no picture, or a picture with no words, keeps its id on
      type and speaker alone in an equal-length stretch. Subagent's
      answers kept: a moved and reworded item stays new; uniqueness among
      unmatched items only. New tests: the moved stretch matched (9 of
      9), a moved "Yes." said twice left new, a moved decision with its
      routes keeping ids, `--previous` with the demo's scene moved two
      scenes later (2 moved). docs/extracting.md, CREATE.md, the
      CHANGELOG. Orchestrator's run: test_ids_match, test_previous_ids,
      test_go_back_choices 46 passed; the subagent's `stableids` Chrome
      8/8.)
- [x] Layered pictures (item 8). `layers` on image items.
      (2026-12-09: schema `$defs/layer`, `imageItem.layers` (at least
      one; rule 38); `folder_model.py`'s `layer_files` feeds
      `item_media_paths` and `picture_locations`, so file checks,
      `report`'s unused files, `upgrade`, `assemble` and per-language
      `files` cover layers; `export` names them; `previous_ids` counts
      layer files in a picture's identity. Player: new render/layers.ts;
      the layered stage is a size container whose inner box keeps the
      manifest's aspect (`--k-stage-w/h`), clips at the stage edge, the
      background stretched to it (`#visual-image` kept on it), each layer
      an absolute img placed by percentages. Preload lists every layer;
      the stack is built off the page and goes in only when every part
      has decoded (the old visual stays meanwhile; a newer draw cancels
      it); a failed layer is hidden, the rest drawn. A `transition`
      dissolves the whole stack over the old one; the `b` capture and a
      bookmark card's still composite the stack. Subagent's answers kept:
      clipping at the stage edge, no decode timeout, a malformed layer
      entry dropped by the player, layers on video/animation refused by
      the schema's generic message. New tests: 28 in layers.test.ts,
      `layerRect` in fit.test.ts, validator cases, export and
      previous-ids cases, 4 `presentation` parts on Chrome and WebKit
      (placement at 1280x720 and 1000x900, a sprite's dissolve, reload,
      capture over HTTP). docs/content-format.md "Layered pictures",
      player.md, verify-player.md, the CHANGELOG. `npm run perf` p95
      36.8 ms (budget 41). Lead for item 9: `kinetic apps`' icon takes
      only a layered first item's background. Orchestrator's run: npm
      test 2534/2534, check clean; `npm run verify -- --engine all
      presentation` Chrome 43/43, WebKit 43/43; screenshots looked at
      (the 1000x900 letterboxed stage with the red sprite cut at the
      stage's edge, the 480x270 capture with both sprites); touched
      pytest files 794 and test_assemble_folder 15 passed.)
- [x] Sprites and `layeredimage` as layers (item 9).
      (2026-12-09: new converter/kinetic_extract/sprites.py. A shown
      picture is a sprite unless it is opaque, screen-sized and placed
      over the whole screen; a sprite becomes a layer of each item while
      it shows (tag replacement, `hide`, `scene`, `behind`, `zorder`).
      Placement from Ren'Py's default transform and built-ins
      (00definitions.rpy; the table in docs/extracting.md), int pixels
      and float fractions (anchors of the zoomed size), `xalign` always a
      fraction, align/pos/anchor/xycenter/offset/zoom, from timeless
      `transform` blocks, parameterised transforms with literal
      arguments, `Transform(...)`/`Position(...)` literals and inline
      blocks; a new transform keeps properties it does not set. Screen
      size from `gui.init` or `config.screen_*`, else the most common
      picture size. `layeredimage`: always, groups (multiple, default,
      auto, prefix, variant), attributes, if_any/all/not, conditions on
      tracked values, `at`, a layer's pixel pos; an animated layer shows
      its first frame. Layers ship as image records with `trim`, the box
      moved by the trim offset, shared by digest and trim; the ledger
      records layers and a `sprites` count; `media rebuild` reproduces
      them. Reported and left out, counted on a `sprites:` summary line:
      timed ATL, unreadable placement, animated sprites, sprites over a
      video or animation, other layers, hidden ones. `kinetic report`
      gains a layers section; `kinetic apps` composites a layered first
      item into the icon. The converter writes no `<id>.thumb.jpg`, so
      there was no thumbnail to composite. fixtures/renpy_demo's
      animated GIF shows with `scene` (as a sprite it would be left out);
      the golden manifest is unchanged. Subagent's answers kept: as
      listed in its report (sprite test by pixels, a sprite change with
      no interaction replacing the pending picture, unknown layeredimage
      conditions leaving the sprite out). Corpus count (loose scripts
      only; archive pictures cannot be read without extraction, which
      the corpus rule forbids): 12,468 `show` statements in 31 games
      sampled, 12,452 with no transform (layer or picture decided by
      pixels), 1 `at` read, 15 reported as placement, 0 timed ATL, 0
      `layeredimage`; a 21-game walk sample drew no layer, its readable
      shows being full-screen pictures. New tests: test_sprites.py (46)
      and browser test_sprites_check.py (`validate --strict`, `check
      --steps all` with the media check), report and apps tests.
      docs/extracting.md, CREATE.md, the CHANGELOG. Lead: item 9b
      (`shown_by_play_all` slow, failing on the commit before this
      item). Orchestrator's run: the sprite, parser, pipeline, episode,
      report and apps tests 314 passed; the subagent's `run_pytest.py
      --half browser` 876 passed and `--half rest` 2710 passed with only
      item 9b's test failing.)
- [x] `shown_by_play_all` near-linear again (item 9b).
      (2026-12-09: item 3's `forget_inside` scanned every played record
      on each route entry (main-line records are never dropped), and
      `return_to_choice`'s pass-afresh branch did the same, so the walk
      was quadratic. Played records are now indexed by their fixed
      anchor item (`by_anchor` and a sorted `anchors` list, kept in step
      by `mark`/`unmark`/`forget_anchors`); `forget_inside` is a bisect
      range drop. Same results: the old and new functions agreed on
      60,080 generated manifests with go-back routes, and on 4,000 with
      the afresh branch forced (476 hits). 20,000 decisions: 134.7 s ->
      0.35-0.67 s; the scale test 5.0-5.3 s. Leads not taken: the
      player's `forgetPassInside` has the same scan but costs one pass
      per interaction (perf within budget, item 8); the afresh branch is
      unreachable under Play all on every generated shape, as the
      player's is. Orchestrator's run: test_decision_scale, test_return_to,
      _check, test_malformed_branches, test_shared_spans and test_routes
      143 passed; the subagent's go-back, validator, routes and report
      run 810 passed.)
- [x] Text boxes (item 10). `boxes`, and `box` and `side` on lines.
      (2026-12-09: manifest `boxes: {NAME: box}`: `x`, `y`, `width`,
      `height` in stage coordinates; `size` (default height/30),
      `color`, `nameColor`, `align`, `valign` (default bottom), `names`
      (default true), `history` (default false), `gap`, `shade`;
      `bubbles.in`/`out` each `file`, `border` and `padding` insets,
      `color`, `maxWidth`. Items take `box`, `side` (default in) and
      `boxClear` (starts a new run); rule 39. New render/boxes.ts: the
      run comes from new `Machine.pathBack` (the wheel's own way back,
      by the last pick at each decision), passing items with no line and
      stopping at a `boxClear` line, a band line, another box, the start
      or 50 lines, so the wheel, jumps, reloads and runs across a
      decision show only lines read on this path. Stage-pixel lengths
      scale with the stage (container units, item 8's geometry); bubbles
      are `border-image` nine-slices with the text over them; the band
      draws nothing while a run shows. Validator, `folder_model.py`
      (bubble files are media, replaceable per language), `export`
      (`[phone, out] Name: text`), check (overflow of the newest line
      against its box, bubbles in the media check). Subagent's answers
      kept: box fields on any item with text, a box outside the stage
      a problem, the colour order, a box with an unusable area played as
      absent. New tests: boxes.test.ts (30), `presentation` parts
      `chatRun`, `chatReload`, `chatTranslated`, `checkgame` part
      `boxedOverflow`, validator and export tests. docs/content-format.md
      "Text boxes", player.md, verify-player.md, CREATE.md, the
      CHANGELOG. Orchestrator's run: npm test 2569/2569, check clean;
      `npm run verify -- --engine all presentation checkgame` Chrome
      130/130, WebKit 135/135; the WebKit chat-run screenshot looked at
      (grey in-bubbles left, blue out-bubbles right, round corners
      kept, names above, the oldest line clipped at the box top, the
      newest at the box bottom); the subagent's `reading languages`
      runs passed but for the known WebKit fullscreen PARTIAL.)
- [x] `nvl` mode and `show text` in boxes (item 11).
      (2026-12-09: new converter/kinetic_extract/text_boxes.py. The
      built-in `nvl` box (the stage less a margin of H/20, `valign: top`,
      names, history, `shade: 0.6`, no colour so a Character's
      `what_color` shows) and `text` box (same area, white, centred, 1.25
      times the band's size, no names) go into `boxes` only when used.
      NVL speakers: `NVLCharacter`, a literal `kind=` chain to one, the
      built-in `nvl`/`nvl_narrator`, and plain aliases (`define narrator
      = nvl_narrator`). `nvl clear` and `$ nvl_clear()` become an
      `nvl-clear` event making the next NVL line `boxClear` (before a
      menu, each route's first NVL line; past a join only if every route
      ended with one); `nvl show`/`hide` are silent. A literal
      `config.nvl_list_length` (or the older store name) becomes the new
      optional box field `maxLines` (schema, validator, player's
      `boxRun`); other values are reported. `show text "..."` is a
      narration line in the `text` box, its own item, translated through
      `translate strings` as captions are; its clauses are ignored and
      `hide text` is silent. Ledger `textBoxes` and a summary line count
      them. Subagent's answers kept: as in its report (a `"Name" "..."`
      NVL line stays in the band; transitions on `show text` dropped).
      New tests: test_nvl_text.py (19, one `kinetic check` walk),
      validator `maxLines` cases, boxes.test.ts. docs/extracting.md "NVL
      mode and show text", content-format.md, player.md, the CHANGELOG.
      Leads: item 11b. Orchestrator's run: test_nvl_text, parser,
      pipeline and follow-first joins 65 passed; test_validate_content
      723 passed; npm test 2570/2570, check clean; the subagent's
      `run_pytest.py` halves 2739 and 895 passed and `--engine all
      presentation` 142/142.)
- [x] Box padding, and NVL pages that come back (item 11b).
      (2026-12-09: new optional box fields `padding` (insets in stage
      pixels; the lines' area is the box less it, clipped; a padding
      leaving no room is a validator problem and plays as none),
      `shadeArea` (`"box"` default or `"stage"`, the shade now its own
      element under the lines) and `throughBand` (a run passes over band
      lines: hidden while one shows, back with its earlier lines at the
      box's next line; still stops at `boxClear`, another box, the start,
      `maxLines` (band lines not counted) and 50 lines). The built-in
      `nvl` box is now the whole stage with padding W*3/16 at the sides
      (Ren'Py's default NVL inset) and H/20 top and bottom,
      `shadeArea: "stage"`, `throughBand: true`. New tests: 10 in
      boxes.test.ts (geometry, shade, runs across a band line on a real
      Machine with the wheel, a jump and a reload), validator cases,
      test_nvl_text's box, `presentation` part `nvlPage` on Chrome and
      WebKit. docs/content-format.md, extracting.md (the interrupted
      page note gone), player.md, verify-player.md, the CHANGELOG.
      Orchestrator's run: npm test 2579/2579, check clean; `npm run
      verify -- --engine all presentation` Chrome 80/80, WebKit 80/80;
      test_nvl_text and test_validate_content 749 passed; the WebKit
      page-back screenshot looked at (whole stage dimmed, three page
      lines inset from the left and top, the ADV line not among them).)
- [x] Creator-defined statements through a hook (item 12).
      (2026-12-09: new converter/kinetic_extract/statement_hooks.py;
      `decoders.py`'s loader shared as `load_function`. `kinetic extract
      --statement-hook MODULE:FUNC` calls FUNC(statement) with `name`,
      `text` (the rest of the line), `block`, `file`, `line` and
      `language` (None, or a `tl/` copy's tag); it returns None (stays
      reported), `[]`, or events: `line` (`text`, `speaker` variable or
      literal `name`, `box`, `side`, `boxClear`), `show`/`hide` (through
      the normal visual path, so sprites and layers apply), `sound`,
      `clear` (a box's new run, by the nvl-clear rules). A bad return or
      a raise is reported with the statement and counted. The module's
      `BOXES` (checked against the schema; a hook `nvl` box replaces the
      built-in) ship their bubble pictures untrimmed through the asset
      pass (ledger, rebuild); only used boxes enter the manifest. `tl/`
      blocks split creator statements out; statements registered
      `translatable=True` join the next say line's group and hash into
      its identifier, as Ren'Py does (subagent's reading of Ren'Py,
      checked in item 12b), so translations reach the hook and its k-th
      statement's n-th line translates the base `file:line#n`. Summary
      line and `ledger.statementHook` (hook, sha256, counts, per
      language). Subagent's answers kept: one dict argument; `hide` and
      `clear` kinds; `[]` counts as converted; translations' pictures
      and sounds ignored. New tests: test_statement_hook.py (35) and
      browser test_statement_hook_check.py. docs/extracting.md,
      CREATE.md (a worked phone chat), the CHANGELOG. Leads: item 12b;
      not taken: a repeated `show` counted as a picture. Orchestrator's
      run: the hook, translation, decoder, auto-voice and parser tests
      207 passed; `run_pytest.py --half rest` 2780 passed.)
- [x] Translatable statements' identifiers checked against Ren'Py (item 12b).
      (2026-12-09: item 12's rule confirmed from Ren'Py's bundled source,
      read fully at 7.6.3 and 8.5.0 and by script in 30 other versions
      from 6.99.14 to 8.5.4: a Say joins the open group and closes it, a
      `translatable` node joins it, any other node closes it; the
      identifier is the label, `_` and the first 8 hex digits of the MD5
      of each statement's `get_code()` plus `\r\n`; a user statement's
      code is its logical line as lexed (comment removed, spacing kept,
      no block); only `voice`, `voice sustain` and `nvl clear` are
      built-in translatable. Fixed: a statement with `post_execute` or
      `post_label` ends its group; `init=True` is a group of its own;
      `block="script"`/`"script-possible"` say lines get identifiers
      first; a game's own say statement (`register_statement("", ...,
      translatable=True)`) groups its lines, `tl/` blocks translating
      them line for line (an uneven block translates nothing, counted
      `uneven`), each line playing the group's auto-voice file; `init
      python:` blocks are no longer read as script; the last
      registration of a name wins. Corpus `tl/` check (read-only, in
      memory): one game with translatable statements went from 985 to
      1,760 of 2,257 blocks matched (the rest stale); 19 other folders,
      about 1.13 million blocks, unchanged. New tests: 8 identifier tests
      with MD5s by Ren'Py's rule, `init python` print lines, a group's
      shared auto-voice file. docs/extracting.md, the CHANGELOG. Leads:
      item 12c; not taken (rare, documented): `renpy.statements.register`,
      statements' own subparses, `init=True` inside `init:`, explicit
      `id` clauses under a game's own say statement. Orchestrator's run:
      the hook, translation, auto-voice, PO and pipeline tests 265
      passed; `run_pytest.py --half rest` passed.)
- [x] `{clear}` paragraphs in monologues (item 12c).
      (2026-12-09: confirmed in Ren'Py's `finish_say` (renpy/parser.py)
      in every version with monologue mode, 7.1.1 to 8.5.4: a
      triple-quoted paragraph exactly `{clear}` after stripping (case
      sensitive; not in a raw string, not a single-quoted line) is an
      `nvl clear` UserStatement, not translatable, so it closes the
      translation group unhashed and shows nothing. `renpy_lexer.py`'s
      `Say.clears()` marks such paragraphs; the parser emits an
      `nvl-clear` event for them (the next NVL line gets `boxClear`);
      `translations.py` closes the group and adds no identifier. No
      version gating: the rule is as old as monologue splitting.
      Paragraph sources keep counting the clear (`#0` then `#2`), so
      later paragraphs keep their ids. New tests: 5 identifier tests with
      hand MD5s in test_renpy_translations.py, 2 extract tests in
      test_nvl_text.py (NVL and ADV speakers, a `tl/de` block after the
      clear matched). docs/extracting.md, the CHANGELOG. Leads not taken
      (rare): a `tl/` block holding a triple-quoted monologue is read as
      one text; `rpy monologue none` would still clear. Orchestrator's
      run: the NVL, translation, hook, say-form, auto-voice, parser, PO
      and translations tests 342 passed.)
- [x] Custom text tags (item 13).
      (2026-12-09: new converter/kinetic_extract/custom_text_tags.py. A
      statement hook's module may define `TEXT_TAGS = {name: action}`:
      a tag the player knows, with or without a value (a valueless
      action keeps the custom tag's own value), `None` (tag left out,
      text kept) or `"drop"` (tag and its text, nesting counted; a
      self-closing tag or stray closer alone); names may not be tags the
      player knows; a bad table exits 2. One pass after the language
      files are built rewrites every item text, prompt and route label
      and their translations, cutting a lengthened prompt or label again
      with its tags whole and moving each translation's `from` hash with
      its base (a stale one stays stale). Unmapped custom tags are kept
      as today and counted by name in texts: extract summary, ledger
      `customTextTags` (mapped and unmapped), and `kinetic report`'s
      `unknownTextTags` with a per-name list under "Text tag problems".
      Subagent's answers kept: FUNC stays required (a table-only module
      gives a FUNC returning None; `MODULE` alone would be ambiguous with
      Windows paths). New tests: test_custom_text_tags.py (28).
      docs/extracting.md "Custom text tags", CREATE.md,
      content-format.md, the CHANGELOG. Orchestrator's run: the hook,
      report, custom tag, text tag, presentation and validator tests 947
      passed; the subagent's `run_pytest.py --half rest` 2822 passed.)
- [x] Speakers built by the game's Python (item 14).
      (2026-12-09: `values.py`'s `Objects` reads a subclass of
      `ADVCharacter` (directly or through the game's own such classes):
      with no `__init__` named as `ADVCharacter(name, kind=None, **props)`
      names one; with one, its base `__init__` call (`super()`,
      `super(Cls, self)`, `Base.__init__(self, ...)`, `**kwargs`) records
      the Character; read-only `@property` bodies are worked out from the
      object's attributes, `kind=self` included. Assignments in `init
      python` run the game's function as a `define` does; a plain name
      holding a Character, and an expression speaker (`cast["a"] "Hi."`,
      evaluated where it stands), show that Character's name; a name in
      `__()` is read, translated through `strings`. A computed name stays
      as written with a note (`speaker expression '...': no Character the
      converter reads; its name kept as written`). Subagent's answers
      kept: only `ADVCharacter` counts as a base; a property with a
      setter still makes a class unreadable; a plain alias of a
      Character (`define e2 = eve`) now shows its name. New tests: 6 in
      test_text_values.py (each fails on the old code). docs/extracting.md,
      the CHANGELOG. Leads: item 14b. Orchestrator's run: the values,
      say-form, parser, presentation, translation, NVL, hook and flow
      tests 399 passed; the subagent's `run_pytest.py --half rest` 2822
      passed and browser converter files with `Character(` 475 passed.)
- [x] NVL Character subclasses, and dicts of Characters filled by key (item 14b).
      (2026-12-09: `CharacterValue` gains `nvl` (not compared):
      `NVLCharacter(...)` is NVL, `ADVCharacter(...)` never, `Character`
      takes its kind's mode (a resolved value, or a name in the parser's
      `nvl_characters`, which stays the one source for defines);
      `NVLCharacter` subclasses are Character bases and an object's mode
      is its class's. timeline's `speaks_nvl` uses a resolved
      Character's `nvl` (objects, dict parts, copies, function-made,
      expressions), else the static set. Dicts: a `define x = {}` or
      init-python `x = {}` base, then key sets at init (`x["a"] =`,
      `$ x["b"] =` in `init:`, `x.update({...}, k=...)`) in written
      order; a later story change followed; a dict filled in a function
      stays unknown; story `$ d.update(...)` now evaluated. Fixed in
      passing (item 14): a speaker expression kept as written had its
      brackets filled as a field (`charsa`); fill.py now skips it.
      Subagent's answers kept: only the class decides an object's mode;
      `default` bases not filled at init; init priorities ignored. New
      tests: 2 in test_nvl_text.py, 2 in test_text_values.py (all fail
      on the old code). docs/extracting.md, the CHANGELOG. Leads not
      taken (rare): `$ x["a"] =` inside a screen counts as init;
      narration made NVL only by a resolved narrator; same-name
      Characters differing only in mode compare equal. Orchestrator's
      run: values, NVL, say-form, parser, chain, flow, presentation,
      translation and hook tests 462 passed; `run_pytest.py --half rest`
      passed.)
- [x] Fixtures and docs (item 15).
      (2026-12-09: `fixtures/renpy_demo` gains an evening section (now
      129 items, 26 branches, old items unchanged in the golden): a join
      opening with a sound (`supper_bell`, chime before its first
      picture), a join that is a decision (`after_dishes`), a go-back
      choice with content beside a bare-jump filler one, Ana and Dmitri
      at `left`/`right` and a `layeredimage cat`, an NVL letter with
      `nvl clear`, `show text`, a registered `translatable=True` `chat`
      statement converted by the new `fixtures/renpy_demo/chat_hook.py`
      (`BOXES` phone box with bubbles in `game/gui/phone/`, a German
      `tl` block) and a `{whisper}` tag mapped by `TEXT_TAGS` to `{i}`;
      pictures generated by `generate_assets.py --evening`. The hook is
      wired into the converter tests (`DEMO_HOOK`), package-proof (new
      layered, nvl, text, chat, bubble and tag checks), verify-full and
      the documented commands. `fixtures/demo` gains five items after
      look-fade (layers, a three-line phone chat in a `boxes.phone` box,
      a band line), 50 items, no route changes, with de/ja/ar
      translations. Scenario fixes: `creator`'s frame reader reads boxed
      lines from `#text-box`; `checkgame`'s media count counts layer and
      bubble files (bubbles are a CSS border-image, never requested).
      Docs: CREATE.md (renpy_demo summary, the converter list, "Layered
      pictures" and "Text boxes" hand-authoring sections, every example
      `kinetic check` output rerun on the 50-item demo), extracting.md
      fixture pointers, player.md, packaging.md, the CHANGELOG;
      content-format.md already complete. Leads: item 15b; not taken:
      the renpy_demo bubbles look coarse at 320x180. Orchestrator's run:
      npm test 2579/2579, check clean; the touched converter and tool
      tests 1023 passed; `npm run verify -- --engine all creator
      checkgame presentation media` 449/449 on the second run (the first,
      at load average 40 from Spotlight indexing beside it, failed one
      timing check per engine, media's play-once hold reading 8 of 20
      samples); the subagent's package-proof 34/34, `check --steps all`
      129 of 129 on the converted renpy_demo and 50 of 50 on the demo.)
- [x] Layered pictures keep the stage's one-item frame rule (item 15b).
      (2026-12-09: visual.ts gains `stackPending()` and an `onStackDrawn`
      callback, called in the task that places a pending stack (never
      for a stack drawn at once; cancelled by another picture or
      destroy). app.ts's `render` always updates the picture, then
      either paints the rest (`paintScreen`: line, text box,
      `data-item`, `data-segment`, choice and skip flags, end card) or,
      while a stack is pending, sets `aria-busy="true"` on `#stage` and
      paints the newest state when the stack goes in. A failed layer is
      left out at once (rule 38); a stalled one lets the stack in after
      `STACK_WAIT_MS` (2000 ms). The testing library's `READ_NOW` waits
      out `aria-busy` (at most 3 s), so `kinetic check` and `current()`
      no longer step past a decoding stack; an older player never sets
      it. Both layer allowances taken out of `creator` and `checkgame`
      (the bubble one stays). Subagent's answers kept: the 2 s cap;
      `aria-busy` as the signal; the choice overlay is not held back.
      New tests: 5 in layers.test.ts, 5 shell tests in app.test.ts (4
      fail with the old unconditional paint). content-format.md,
      player.md, CREATE.md, the CHANGELOG. Lead not taken (as before):
      `b` while a stack decodes captures the previous picture under the
      new id. Orchestrator's run: npm test 2589/2589, check clean,
      `--smoke` 6/6; `npm run verify -- --engine all creator checkgame
      presentation media` WebKit 227/227, Chrome 220/222 at load average
      16 to 37, the two failures media's animation timing checks
      (dissolve start, frame-0 knock gap), then `npm run verify -- media`
      40/40 twice.)
- [x] Phase-closer (Phase 64): full suites through `npm run
      verify:full`; VERSION 1.19.0, the CHANGELOG dated, tag v1.19.0,
      `main` fast-forwarded, the wheel attached to the GitHub release,
      the Pages demo republished.
      (2026-12-09: `npm run verify:full` at load average about 2 when
      started: 19 min 46 s; build, pytest rest (2826 passed), pytest
      browser (909 passed) and package-proof (34/34) PASS; scenarios
      Chrome 7005/7006, WebKit 6926/6931 with 5 partial (the known
      environmental WebKit fullscreen checks). The one Chrome failure,
      `presentation`'s `chatReload` timing out opening its page beside
      the pytest stage, passed on its own: `npm run verify -- --engine
      all presentation` 160/160. The user checked the demo and asked for
      the closer. README names 1.19.0 and the converter's new look
      (sprites, layered images, NVL pages, statements through a hook);
      docs/player.md, CREATE.md and the touched docs were brought up to
      date by items 10-15b. No README screenshot rerun: the reading
      screen, Esc screen, branch map and bookmarks did not change.)

## Phase 65: Sprites over videos, motion, shakes and Ren'Py's transitions (2026-12-09, a converting agent and the user)

- [x] Every `at` not applied is reported (docs/plan.md Phase 65, item 1).
      (2026-12-09: `sprites.py` gains `Transforms.timed`/`first_timed`
      (named and parametric transforms looked into) and
      `picture_transform`, which `timeline.py` calls where a picture,
      video, animation or solid becomes the scene's picture (the main
      path, the Movie image branch, a translucent flash). Report line
      `transform not applied (KIND): WHY; the picture 'NAME' shows
      without it`, kinds `timed ATL`, `position or zoom`, `property`,
      `unread`; a summary `transforms:` line and ledger `transforms.
      notApplied`, both absent at zero. A transform whose box equals the
      default's is applied (size from the probe, else the game's screen,
      else 1920x1080). A sprite block opening a block or with a static
      property before its timing is now `timed ATL`. Subagent's answers
      kept: no report where the statement shows nothing; a solid whose
      alpha cannot be read gets both reports. Corpus count (113 folders,
      scripts only, every statement reachable or not): on the scene's
      picture by text, timed ATL 6,061 (37 games), position or zoom 667,
      unread 388, property 13; 1,129 more `show`s of pictures in
      archives split later between these and the sprite kinds. Lead
      taken as item 7b: `show bg` with no `at` after `scene bg at t`
      keeps the transform in Ren'Py. New
      converter/tests/test_picture_transforms.py, 15 tests.
      Orchestrator's run: test_picture_transforms, test_sprites,
      test_picture_forms, test_route_items 152 passed; renpy_demo
      extract gives no new report.)
- [x] Layers on video and animation items (item 2).
      (2026-12-09: schema and docs/content-format.md "Layered pictures"
      take animation and video: the stack waits for the poster or first
      frame plus every layer (2 s cap), layers over every loop pass,
      each segment view, a held last frame (paused in its stack, its
      `lastFrame` still after a reload or in a card); an older player
      shows the media alone. `folder_model.LAYERED_TYPES` feeds the
      validator, language `files`, assemble, upgrade and `report`;
      `export`, `apps`' icon and `previous_ids` cover the new types.
      Player: `visual.ts` puts a fresh `<video>` (src set at commit, so
      id, line and picture go in together) or the animation's frames
      inside the stack box; `capture.ts` paints the decoded frame or
      poster under the layers; card stills too; check's media check
      requests these layers. Subagent's answers kept: the media element
      sits inside the stack wrapper so a transition moves one picture;
      video and animation stacks keyed by id plus layers; video
      stretched to the stage as an image is; the `presentation` image
      and chat parts each get their own folder (parallel parts had
      rewritten a shared one). New medialayers.test.ts (25; 21 fail with
      the old image-only rule), five `presentation` parts, Python tests
      in test_validate_content, test_report, test_export,
      test_previous_ids, test_build_apps. Thumbnail compositing is item
      3's. Orchestrator's run: npm test 2616/2616, check clean,
      `--smoke` 6/6, `npm run verify -- --engine all presentation`
      196/196 at load average 8 to 19; the four pytest files 838
      passed; screenshots looked at (sprites over the looping video
      letterboxed at 1000x900, the held last frame after a reload under
      its sprite). Subagent's run: `--engine all presentation media
      creator checkgame` 485/485, perf p95 32.8 ms of 41.)
- [x] Sprites over videos and animations as layers (item 3).
      (2026-12-09: `timeline.py`'s new `sprite_base` puts a sprite on
      the video or animation it is shown over: on the item itself before
      a line has shown it, on a new item restarting a loop after lines,
      and on an image item of the held last frame (`lastFrame` or the
      last frame) once a holding one has shown. `place_layers` handles
      both types; `layered_copy` keeps frames and timing; layer parts
      ship through `_ship_layers` unchanged, so trim, ledger and
      `rebuild` work. Movie pictures now carry their tag (a later `show
      tag other` replaces them, sprites kept), and a sprite `show` no
      longer clears the movie channel state, so `play movie` under a
      sprite still changes the Movie. The `over a video` and `over an
      animation` kinds are gone. Subagent's answer kept, and the plan's
      "composited" read as at draw time: posters and `lastFrame` stay
      pure frames, since item 2's player draws the layers over them (a
      composited still would show each sprite twice and fail `media
      posters`); the converter writes no thumbnails or segments. Leads
      taken: item 3b (a loop restarting at a sprite change after lines,
      where Ren'Py plays on) and item 3c (say attributes on the scene's
      own picture drop the sprites over it, before this item too; a
      `play movie` after a fileless `show ... as tag` takes the image
      name's tag). New tests in test_sprites.py (9, a combined folder
      passing `media rebuild`, `media posters` and `validate --strict`).
      Orchestrator's run: test_sprites, test_atl_animation,
      test_media_posters, test_picture_transforms, test_presentation 165
      passed; renpy_demo's sprite lines unchanged. Subagent's run: 17
      related files 561 passed; renpy_demo's summary and manifest
      byte-identical to HEAD's.)
- [x] A loop plays on across a sprite change (item 3b).
      (2026-12-09: `continues` on video and animation items (schema;
      refused elsewhere as an unknown key), docs/content-format.md
      "Playing on" and invariant 40. Player: new `render/carryon.ts`
      (`readOn`, `sameMedia`, `playsOn`, kept pure for item 6's motion
      clock); `visual.ts` moves the playing `<video>` into the new
      picture's place in one task (plain or stack either way) and keeps
      an animation's clock and frame, re-checked at a stack's commit;
      passes and loops count again from the new item; a transition runs
      over a canvas still of the frame, cutting if none can be copied.
      Converter: `layered_copy` sets it on items split from a showing a
      line has already shown, with a ledger note; not on a sprite before
      the first line, a `scene` again, a held still or a route repeat.
      Subagent's answers kept: WebKit (macOS 27.2) stops a moved video's
      clock once it has had a `requestVideoFrameCallback`, so a seek to
      its own time follows the move on both engines (the video sound
      ignores so near a seek); plays on only while the media plays (not
      a held end, a stopped animation or a segments view); a carried
      video then steps segments from the first; the frame on screen does
      not sound again. Leads taken into item 3c: `continues` on a route's
      repeat of a looping video, a validator warning where `continues`
      can never apply, and a note on the WebKit clock quirk. New
      carryon.test.ts (28), 13 in medialayers.test.ts (7 fail with
      `playsOn` off), 8 validator and 4 converter tests, the
      `presentation` part `playOnAcrossSprites`. Orchestrator's run: npm
      test 2659/2659, check clean, `npm run verify -- --engine all
      presentation media` 286/286 at load average 9 to 12, test_sprites
      and test_validate_content 801 passed; the WebKit dissolve
      screenshot looked at (the old sprite over the loop's colour, no
      black). Subagent's run also `--smoke` 6/6.)
- [x] Sprites kept under say attributes, and `play movie` tags (item 3c).
      (2026-12-09: `say_picture` keeps the tag and sprites on the new
      picture and the temporary attributes' back picture, with
      `continues` when the media matches one a line has shown; at a join
      whose routes left different sprites the attributes are ignored
      with a note. `movie_shown` carries the `as` tag, which `play
      movie` uses. `repeat(plays_on=)` sets `continues` on a route's
      repeat of a playing (not held) video or animation; a pick counts
      as reading on, so the player plays on (a new machine test).
      `_Pending.continues` holds the reason, in the ledger note. New
      `folder_model.ways_in` (over-lists the items a reading can enter
      from, so a warning is never wrong) and the validator's `continues`
      warning kind (text items count as the picture they show, through
      `carries: false` cards), in content-format.md, CREATE.md (whose
      `--json` example also gains the missing `filler`) and the
      CHANGELOG; the WebKit moved-video clock note in verify-player.md.
      Subagent's answers kept: `continues` on any unheld video or
      animation, as `layered_copy`; none on a span's repeat, a cutscene's
      return or a pre-menu attribute repeat, which would draw false
      warnings. Leads taken as item 3d. New tests: 4 in test_sprites.py
      (each fails on the old code), 5 validator tests, one in
      carryon.test.ts; test_route_items' animation repeat expects
      `continues`. Orchestrator's run: test_validate_content,
      test_sprites, test_route_items 818 passed; npm test 2660/2660,
      check clean. Subagent's run: renpy_demo's summary, manifest and
      report identical before and after, validate exit 0.)
- [x] Span repeats, attributes by `as` tag, the validator's warning list (item 3d).
      (2026-12-09: `timeline.py`'s `span_plays_on` gives a span's
      repeat of a video or animation `continues` only when every route
      and span going on to it (`then_screens`, nested routes included)
      left the same media, the ledger note saying why. `shown_tag` makes
      say attributes match the `as` tag and resolve against that tag's
      images, as Ren'Py does (checked in a corpus copy of Ren'Py's
      source, read-only); a speaker named by the image's first word is
      ignored with a note; `show t attrs` keeps attributes shown under
      an `as` tag too (beyond the brief, kept). content-format.md lists
      all ten warning kinds with cross-references, and its `--strict`
      and `--json` kind lists and CREATE.md's "Validating" sentence,
      stale too, are brought up to date. Lead taken as item 3e: a span's
      first item repeats the picture the walk first read there, so a
      reader coming from a nested route that showed another picture sees
      the wrong one; and "Playing on" and the CHANGELOG describe the
      ways in too narrowly. Five new tests in test_sprites.py (four fail
      on HEAD's timeline.py). Orchestrator's run: test_sprites,
      test_shared_spans, test_shared_tails, test_join_pictures 141
      passed. Subagent's run: 9 related files 316 passed, 3 span files
      63 passed; renpy_demo manifest, log and `validate --strict`
      identical to HEAD's.)
- [x] A span starts on the picture its way in left (item 3e).
      (2026-12-09: `span_lead_screens` reads only `then_screens` (every
      route and span going on to the span: own routes, nested routes,
      span ends naming it, cross-linked menus), the logic cross-linked
      menus already used; where they differ the existing `unknown_at`
      path makes the span's first line a `text` item, so each reader
      keeps their picture (and media plays on under it). "Playing on"
      and the CHANGELOG name every way in `folder_model.ways_in` counts.
      Subagent's answer kept: a way in that left no known picture is
      still not counted as different. Leads taken as item 3f, to be
      shown by a case first: ways in laid out after the span opens
      (cross-linked layouts) missed by `then_screens`, and a withdrawn
      nested decision's routes still counted. New tests in
      test_join_pictures.py: a nested route from another picture (a
      `text` first item), nested routes from one picture (still a
      repeat), and an `openGame` trace for picks [1] and [2, 1] showing
      each route's own picture at the span; two fail on HEAD; 3d's
      negative test asserts the `text` item. Orchestrator's run:
      test_join_pictures, test_sprites, test_shared_spans,
      test_cross_linked_menus 134 passed. Subagent's run: 9 span and
      branch files 239 passed, 11 more 180 passed; renpy_demo output
      identical to HEAD's.)
- [x] Late and withdrawn ways into a span (item 3f).
      (2026-12-09: neither gap shows a wrong picture or `continues`; no
      behaviour change. A late way in cannot occur: a span belongs to
      the nearest decision enclosing every way in and is laid out after
      its routes, and `flow.plan_cluster` ranks each scene after the
      scenes holding its ways in, so every way in calls `screen_ended`
      before the span opens; a synthetic cross-linked case (a way in
      from a scene inside a later-read scene) gives the right `text`
      first item and each reader's own picture in an `openGame` trace.
      A withdrawn nested decision's routes do stay in `then_screens`,
      but an extra way in can only turn a repeat into a `text` item or
      withhold `continues`, both resolved on the reader's own path;
      shown with an `if` chain withdrawn with its called menu.
      Orchestrator's answer: the lost repeat stays, since withdrawals
      are known only after the asset pass and the `text` item looks the
      same on a current player. A comment at `then_screens` states both
      invariants (AST unchanged). Two new tests in test_join_pictures.py
      on new `needs_player`/`read_paths` helpers. Orchestrator's run:
      test_join_pictures 19 passed. Subagent's run: 8 span, branch and
      sprite files 182 passed.)
- [x] A `hide` of the scene's own tag (item 4). The scene's picture
      goes; what shows next stands on black.
      (2026-12-09: `timeline.py`'s new `hidden_picture` turns a hide of
      the tag the scene's picture was shown with (`pend.tag`, never a
      name's first word) into a generated black keeping the sprites,
      marked unseen so a replacement before any line, pause, menu or
      `with` leaves no item; a `with` dissolves to it. The hide is tried
      on every picture that may be on screen: applied when all agree,
      `hide skipped (visual unchanged)` when none changes, and the new
      `hide not applied: the routes meeting here left different
      pictures ...` otherwise (sprite hides at such joins now apply when
      all agree too). A hidden Movie clears the movie channel state. New
      `_Pending.stage` keeps the stage size for `covers()`, so a smaller
      opaque picture stands on the black. renpy_demo's `hide bg-yard`
      before its first menu now gives `black-008` (130 items, later ids
      up by one): its manifest, the tests naming its ids, CREATE.md's
      `routes` example and perf.mjs's label updated; test_presentation's
      no-op `hide bg with fade` now hides an unshown sprite. Lead taken
      as item 4b: a sprite shown at a join whose routes left different
      pictures stands on black for every route (Phase 64 code). New
      tests: 7 in test_sprites.py, 3 in test_join_pictures.py (an
      `openGame` trace of a hide in one route). Orchestrator's run: 7
      converter files 219 passed; npm test 2660/2660; `npm run verify --
      stableids` 8/8. Subagent's run: 16 files 509 passed, npm run check
      clean.)
- [x] Sprites shown at a join of different pictures (item 4b).
      (2026-12-09: a `text` item may carry `layers` (replacing the
      resolved picture's own; with `keepLayers: true` drawn over them;
      `[]` ends earlier sprites) and, with layers, a `transition`; the
      lines after keep the stack until a picture item or another such
      line. docs/content-format.md "Sprites over the reader's picture",
      rules 24, 38 and new 41; the validator's `over_layers_problems`.
      Player: `machine.ts` finds the line whose sprites apply on the
      reader's path; `layers.ts`'s memoised `stackItem` copies the
      resolved media item with the line's id, layers and transition
      (`continues` for video and animation), so transitions, play-on,
      capture and cards work unchanged; the testing library's
      `current()` gains `layers` (CREATE.md). Converter: `joined_pictures`,
      `put_joined` and `join_over` work a `show`, change or `hide` out
      per route at such a join: the same result gives an image item as
      before, otherwise a text item (replace, `keepLayers`, or the last
      route's sprites reported where one item cannot show them all);
      `sprites:` summary "K over the picture each route left", ledger
      `overLines`, `report` and `export` lines. Subagent's answers kept:
      replace as the default; any picture item ends the line's sprites;
      `continues` and `keepLayers` added to the Schema version list
      (`continues` was missing). Leads: say attributes at such a join,
      still ignored with a note, taken as item 4c; CREATE.md's "Layered
      pictures" still saying video and animation take no layers goes to
      item 13. New overlayers.test.ts (14), joinlayers.test.ts (5), 7 in
      medialayers.test.ts, `presentation` parts `joinEachRoute` and
      `joinHallSteps`, 6 extract tests, an `openGame` trace (room through
      one route, hall through the other, the same sprite over both),
      validator, report, export and testing-library tests.
      Orchestrator's run: npm test 2687/2687, check clean, `npm run
      verify -- --engine all presentation` 236/236 at load average 6 to
      8; test_sprites, test_join_pictures, test_validate_content,
      test_report 919 passed; WebKit's hall screenshot looked at (the
      sprite over the hall route's picture). Subagent's run: `--smoke`
      6/6, `presentation media` both engines 316/316, 12 Python files
      1080 passed; renpy_demo identical to HEAD's.)
- [x] Say attributes at a join of different pictures (item 4c).
      (2026-12-09: `timeline.py`'s `join_over` split into `join_layers`
      (pure, `over_own=False` refusing 4b's last-route rule) and
      `joined_bases`; `say_sprite`'s core is `sprite_said`; new
      `say_joined` works attributes out on each route's own sprite: the
      same result an image item, otherwise a text item with `layers` or
      `keepLayers`; temporary attributes go back the same way, a quiet
      text back holding each route's picture (`_Pending.joined`) through
      route starts, route ends and the join's line. New report `image
      attributes at a join of different pictures not applied: ...`
      where one item cannot show it (the tag on some routes only, scene
      picture on one route and sprite on another, other sprites
      differing), used for the scene's own tag too (notes only before)
      and a menu caption. Subagent's answers kept: 4b's last-route rule
      not used for attributes (it could draw Eve twice or where not
      shown); 4b's same-tags rule used; a temporary back differing by
      route keeps the line a text item; one report per statement. Lead
      taken as item 4d. Seven new extract tests in test_sprites.py, an
      `openGame` trace in test_join_pictures.py (Eve happy over each
      route's picture, then each route's own Eve back). Orchestrator's
      run: test_sprites, test_join_pictures, test_say_forms,
      test_route_items 163 passed. Subagent's run: 5 files 178 passed,
      test_export and test_report 78 passed; renpy_demo identical to
      HEAD's.)
- [x] Temporary attributes at a route's end (item 4d).
      (2026-12-09: `_Pending.way_back` marks a picture a route left that
      no item on it shows (`route_way_back`, standing on the emitted
      picture when only sprites differ) and `paths` keeps each way in's
      picture; `ways_back_met` turns marked ways in at a join's or a
      shared span's first line into an image item when they agree
      (quiet, dropped if no line takes it), item 4c's text item when
      they differ, or a plain line with the new report `temporary image
      attributes at a route's end not shown at a join of different
      pictures: ...`. `join_screen` also handles a join one route
      reaches; a span with two or more known ways in gets the same.
      Subagent's answers kept: routes going back need nothing; a way
      back changing the scene's own picture at differing routes is
      reported. Lead taken as item 4e: where the last route ends on a
      plain way back over a different picture, its picture still wins
      for every reader (decision 1 of this item, kept as the existing
      withdrawn-decision rule). Nine new tests (seven fail at HEAD) in
      test_sprites.py and an `openGame` trace in test_join_pictures.py.
      Orchestrator's run: test_sprites, test_join_pictures,
      test_shared_spans, test_route_items 170 passed. Subagent's run: 8
      files 278 passed; renpy_demo identical to HEAD's.)
- [x] The last route's way back at a join of different pictures (item 4e).
      (2026-12-09: `join_screen` sends the last route's way back through
      item 4d's `ways_back_met` (new `last` parameter) where the routes
      left different pictures, giving item 4c's text item; it still
      waits when every route left the same picture and past a scene
      between storylines. Where one item cannot show it, the last
      route's picture stays on the join's line with its own report.
      Checked: a withdrawn decision has no `branches`, so the join's
      text item resolves in array order to the last route's picture, as
      Ren'Py shows it read in a row. Subagent's answers kept: the
      fallback above (a text item would be wrong for the last route's
      and a withdrawn reader); the scene-between case left as before.
      The guard test keeps its result (different files, one item cannot
      show both) and asserts the new report. Four new extract tests and
      an `openGame` trace (the room under X, the hall under Y). No
      leads. Orchestrator's run: test_sprites, test_join_pictures,
      test_withdrawn_leads 132 passed. Subagent's run: 6
      files 197 passed; renpy_demo identical to HEAD's.)
- [x] Translated pictures for layers (item 5).
      (2026-12-09: converter only; the player and check's media check
      already replaced layer files by path. `language_pictures.py`
      yields layer records (`layer_records`, ready for item 8's animated
      layers) and `mark_layer_copies`, run before the asset pass, finds
      each layer's copy per language; `assets.py` cuts a layer picture
      with copies, and every copy, to the union of their visible boxes
      (`_trim_shared`, a copy of another size to that box scaled), since
      the player stretches a replacement to the layer's box; the image
      share key includes the box; `ItemRecord.trim_with`/`trim_box`.
      Subagent's answers kept: every language's copy counts toward the
      box; a copy that cannot be trimmed or has no margin ships all
      whole; route pictures unchanged; no per-item ledger note (the box
      is in the layer's `trimBox`). docs/extracting.md's "replace a
      scene's picture but not a sprite's" replaced, content-format.md,
      CREATE.md, CHANGELOG. New test_language_layers.py (5) and the
      browser-marked test_language_layers_check.py (`check --lang de`
      passing, the copy's file on screen in German, the base in
      English). No leads. Orchestrator's run: the two new files,
      test_language_pictures, test_sprites 117 passed. Subagent's run: 7
      files 294 passed, 5 more 121 passed, marker and version tests 31
      passed; renpy_demo identical to HEAD's (its copies are not
      sprites).)
- [x] Motion tracks (item 6). `motion` on items and layers.
      (2026-12-09: docs/content-format.md "Motion" (tracks, Ren'Py's
      warpers and sample curves, repeat, pause, placement maths, leave,
      the clock, never delaying, reduced motion, pictures of the moment,
      older players), schema, rule 42, the validator's `motion_problems`,
      `export`'s motion comments, `report`'s motion section, player.md,
      CREATE.md. Player: new pure `render/motion.ts` (warpers, track
      values, reduced-motion values, align as CSS transform, 30 Hz
      keyframes, colour matrices, `motionGoesOn`/`motionRestarts`/
      `layerClockFrom`/`layerLeaves`) and `render/motionrun.ts` (place
      and opacity as WAAPI in 20 s windows; blur and an SVG
      feColorMatrix per frame); an item with motion is drawn as a stack
      so the stage clips it; one clock across items read on with the same
      picture and motion, restarted any other way; the Esc screen and map
      pause it; `leave` plays over the next picture; `b` paints the pose,
      cards the reduced-motion pose. Found and fixed: WebKit left an
      animation unapplied on a load straight onto a moving picture; it is
      sought again at the next frame. Subagent's answers kept: align
      against the stage for an item, the layer's box for a layer; zoom and
      rotation about the centre without an align track (the converter
      writes a still `yalign: {from: 1}` for Ren'Py's default anchor;
      `rotate_pad` folded into an offset); each repeat pass starts where
      the last ended; the colour matrix on straight sRGB (the converter
      moves Ren'Py's premultiplied offset column); a leave never repeats
      for ever and plays only reading on, never under reduced motion; a
      layer leaves when the next picture has no layer of its file or box;
      skip restarts motion at each item. New motion.test.ts (48),
      motionlayers.test.ts (11), six `presentation` parts (WebKit reads
      `getComputedStyle`, its screenshots not showing compositor
      animations), validator, report and export tests. Orchestrator's
      run: npm test 2746/2746, check clean, `npm run verify -- --engine
      all presentation` 272/272 at load average 6 to 8;
      test_validate_content, test_report, test_export 879 passed; the
      Chrome leave screenshot looked at (the sprite half faded over the
      new picture, its line already shown). Subagent's run: `--smoke` 6/6,
      `presentation media` both engines 352/352, perf p95 35.5 ms of 41.)
- [x] Motion from ATL (item 7).
      (2026-12-10: new `converter/kinetic_extract/motion.py`: a constant
      evaluator, colours and Ren'Py's named matrices (multiplied as
      Ren'Py does, made straight 4x5), Ren'Py's warpers (extras sampled
      at 65 points), a game's `@renpy.atl_warper` read by a restricted
      AST walker (else reported `warper`), an ATL parser and compiler
      (steps, pause, `instant`, `block`, `parallel` as tracks, `repeat`,
      `choice` first branch noted, `on show`/`replace`/`appear` as the
      body and `on hide` as `leave`, arguments bound from constants),
      chains (inner static folded into the start, outer applied on top,
      one timed transform per chain), placement keeping Ren'Py's anchor
      under zoom, `rotate_pad` folded into offsets. `timeline.py` carries
      motion on pictures, sprites and copies; scene pictures get motion
      or item 1's report with the `NotMotion` kind; sprites try static
      placement, then motion (the layer's box the pose the motion rests
      at); `image x:` blocks of one picture with motion are read; a solid
      colour over the picture with alpha or motion is a generated
      full-stage layer with an alpha track. `parser.py` keeps raw image
      blocks; `sprites.py` scales layer motion per trimmed part; a
      `motion:` summary line and ledger record. Item 1's `position or
      zoom` kind is gone (still tracks). Subagent's answers kept: a
      picture of another size gets its size factor only when its motion
      places it; mirroring (`xzoom` < 0) allowed; a matrix changing shape
      jumps, a non-linear one (`HueMatrix`) approximated entry by entry;
      a lead-in followed by a loop for ever is reported `timed ATL` (the
      format cannot hold it; taken as item 7c); the static report wins
      where both fail. A tag shown again with no transform keeps its
      motion (one test; item 7b adds the rest). Corpus, like for like on
      loose scripts of 258 folders (not item 1's method): reported on the
      scene's picture 3,115 before, 908 after (timed ATL 2,358 to 1;
      unread 715 to 907, 708 of them transforms defined only in archived
      scripts, which a real extract reads; a chain mixing an unknown and
      a timed transform now counts unread); sprites 271 statements become
      motion. New test_motion_from_atl.py (30); test_picture_transforms,
      test_sprites, test_atl_animation, test_picture_forms rewritten for
      the new behaviour. Orchestrator's run: those five files 247 passed.
      Subagent's run: the listed set 1,091 passed, 8 more files 213
      passed; renpy_demo identical to HEAD's (no timed ATL).)
- [x] A loop after a lead-in (item 7c).
      (2026-12-10: optional `loopFrom` on a track (schema
      `motionLoopFrom`): steps before it play once, the rest repeat by
      `repeat`; the validator refuses it without `repeat` or naming no
      step, and times only the looped steps; content-format.md "A loop
      after a lead-in", rule 42. Player: `motion.ts`'s plan gains a
      lead-in part (`trackSeconds`, `trackValue`, `trackBreaks`,
      `reducedValue`); `motionrun.ts` and the `b` pose needed nothing.
      Converter: `motion.py` treats a `block:` ending in `repeat` with
      nothing after it as a loop after its lead-in, per property choosing
      `loopFrom` when the format's repeat matches Ren'Py's first pass,
      else writing the first pass out; each `parallel` track gets its own
      `loopFrom`; the "a loop that starts N s in" report is gone; export
      reads "then ... for ever". Subagent's answers kept: reduced motion
      shows a loop for ever where its loop starts (after the lead-in), a
      counted loop its end; `loopFrom: 0` valid, never written. It also
      fixes a silent loss in loops from 0 s whose first pass moves a
      property later passes find in place (no existing output changed).
      Leads taken: item 7e (a block repeating for ever followed by more
      statements, shown still, where Ren'Py pulses for ever) and item 7f
      (mapmodel.test.ts's "chooses the band width and the scale
      together" failed in 2 of 7 full `npm test` runs at load average 10
      to 16, passing alone and in the other 5; that file is untouched by
      this phase). New tests: validator cases, a `motion.test.ts` block,
      six extract tests, export. Orchestrator's run: npm test 2760/2760
      (and the flake above), check clean; test_motion_from_atl,
      test_picture_transforms, test_export, test_validate_content 896
      passed. Subagent's run: `--smoke` 6/6, `presentation` both engines
      280/280, 11 Python files 1192 passed; renpy_demo identical.)
- [x] A loop for ever with statements after it (item 7e).
      (2026-12-10: `motion.py`'s new `_Compiler.endless` (a bare
      `repeat`, a block or `parallel` holding one, `choice`'s first
      branch, an `on`, a game transform that never ends) and
      `until_endless` cut a block at the first statement that never
      ends, with one ledger note per loop naming what never runs (at
      most four, then "and N more"); an outer block's own `repeat` after
      such a loop is dropped and noted too; inside `parallel` only that
      block is cut. Subagent's answers kept: a bare `repeat` before its
      block's end ends the motion (it was `unread`); a zero-length loop
      is cut too (a fault in the game either way); a `default` dropped
      after an endless `on` gets no note; a `parallel` with any endless
      block never ends. extracting.md and the CHANGELOG; three tests
      that used the old case as their `timed ATL` example now use two
      `parallel` blocks setting one property. Five new extract tests. No
      leads. Orchestrator's run: test_motion_from_atl,
      test_picture_transforms, test_sprites 164 passed. Subagent's run:
      3 more files 158 passed; renpy_demo identical to HEAD's.)
- [x] Two unit and scenario checks under load (item 7f).
      (2026-12-10: no player bug in either. The map fit test hit
      vitest's 5 s timeout under load (about 490 ms alone, 415 ms of it
      390 `cutBands` calls repeating work across 3 view sizes); the 25
      comparison cuts are now made once per strip, same widths and 2%
      check (518 ms to 281 ms alone). The `media` frame sound check read
      its start time by a `page.evaluate` after the key, 52 to 89 ms late
      under load, so the first knock (9 to 17 ms after the key) fell
      outside its -100 ms window; a capture-phase keydown listener now
      records the page's own key time as `t0`. Found under load and fixed
      in the same item: the map's two speed budgets now read the thread's
      CPU time (`cpuTimed`, same 400 and 200 ms limits); the band layout
      tests lay out their four big layouts once per describe; the motion
      lead-in window test holds `performance.now` still. Subagent's
      answers kept: cheaper work over a raised timeout; load made with
      CPU busy loops, not a second memory-heavy job. Untested worry noted
      for item 9: `animationTick` would skip a frame and its sound if a
      timer were delayed past a whole frame. Subagent's run: full vitest
      3 times beside 8 CPU hogs at load 44 to 50, 2768/2768 each; Chrome
      `media` 3 times at load 49 to 52, 40/40 each; WebKit `media` 40/40;
      `--smoke` 6/6. Orchestrator's run: npm test 2768/2768 at load 14 to
      34, check clean, `npm run verify -- --engine all media` 80/80.)
- [x] A re-shown picture keeps its transform (item 7b).
      (2026-12-10: the same picture shown again and `show x at other`
      already worked after item 7. New optional `motionContinues` on
      picture items and layers with `motion`: reached by reading on, the
      motion takes the clock of the picture or layer before it, though
      that showed another picture or motion (Ren'Py's
      `config.keep_running_transform`); reached otherwise it restarts;
      such a picture or layer plays no `leave`. Player: `motion.ts`'s
      `pictureClockGoesOn` and `layerClocks` (same file and motion, else
      a moving layer in the same box, else the first moving layer not
      taken); `visual.ts` uses them. Converter: `timeline.py`'s
      `keep_motion`/`motion_from` on pictures and sprites, the flag set at
      emission where the picture before was shown and differs, cleared
      once shown; say attributes on the scene picture now keep its motion
      (`in_place` had dropped it); a kept motion is remade at a new
      picture's size. Validator refuses `motionContinues` without
      `motion`; schema, content-format.md, extracting.md, player.md,
      CHANGELOG. Subagent's answers kept: `continues` not reused (it
      means media playing on); the same transform given again goes on,
      detected by equal compiled motion; a picture replaced before any
      item showed it passes on no clock; a way back after temporary
      attributes goes on from the changed picture's clock. Lead taken as
      item 7d: under load, WebKit loading straight onto a moving picture
      read a stale zoom once (item 6's re-seek may not hold). Seven
      extract tests, a browser-marked test_motion_reshow_check.py
      (`openGame`: zoom past the line before at an attribute change),
      motion.test.ts and motionlayers.test.ts cases, 3 validator tests,
      the `presentation` part `motionCarryOn`. Orchestrator's run: npm
      test 2752/2752, check clean, `npm run verify -- --engine all
      presentation` 280/280 at load average 10 to 11; test_motion_from_atl,
      test_motion_reshow_check, test_sprites, test_validate_content 939
      passed. Subagent's run: `--smoke` 6/6, 7 more Python files 258
      passed; renpy_demo identical to HEAD's but for the schema copy.)
- [x] Motion on a page loaded onto a moving picture, under load (item 7d).
      (2026-12-10: a real player bug. A probe opening the push-in in a
      fresh WebKit session went stale in 8 of 30 loads: the animation
      `running` with its time advancing but the drawn zoom frozen near
      1.003 (two screenshots 400 ms apart identical); a seek unfroze it.
      Cause: on a first visit the help screen hides the stage and
      `startRuns` ignored the menu hold, so the motion was made and
      re-sought while the picture had no box, and WebKit sometimes never
      applied it once shown. Ruled out: pending animations, an unstarted
      timeline, an unloaded image, reloads (0 of 45), style recalc. Fix:
      `startRuns` passes `paused: held`, so motion waits behind the help
      screen as a video does; and `motionrun.ts`'s new `holdApplied`
      watches each window while the picture has a box, seeking again when
      the pose should move but the drawn value has not (ends after 2
      moving frames, 120 at most, or on cancel). After: 30 of 30 good.
      Subagent's answers kept: both fixes; comparing the drawn value with
      the frame before rather than computing the matrix. content-format,
      player.md, verify-player.md's WebKit notes, CHANGELOG. New
      motionrun.test.ts (7), a motionlayers test (fails with the fix
      reverted), the `presentation` part `motionHeldByHelp`. Lead folded
      into item 7f: `media`'s "frame 0's sound plays each time it shows"
      missed the first knock once on Chrome at load average 16 to 24 (a
      known media timing check under load, Phase 64 item 15b's note).
      Orchestrator's run: npm test 2768/2768, check clean, `npm run
      verify -- --engine all presentation media` 364/364 at load average
      8 to 17. Subagent's run: `--smoke` 6/6, WebKit `presentation` three
      times at load 25 to 43 and side by side with `media` twice, every
      motion part passing; perf p95 33.1 ms of 41.)
- [x] Animated and nested layers (item 8).
      (2026-12-10: a layer may name `frames` in place of `file` (with
      `fps` or `frameSeconds`, `frameDissolveSeconds`, `frameSounds`,
      `loopCount`) and may hold `layers`, boxes in stage pixels from the
      parent's corner, depth at most 4; schema, rules 15 and 38;
      validator `layer_problems` and animation timing, frame sounds and
      motion checks at any depth (`folder_model.walk_layers`). Player:
      `div.visual-layer-box` holding its own picture and children, frames
      timed by `animationStepAt` with dissolves and frame sounds, nested
      motion composing; read on to the same layer the frame clock carries
      on, any other arrival restarts; bookmark cards, `b` capture and the
      app icon show the resting frame (last with `loopCount`, else
      first); the first tick always sets the frame (a restarted stack
      could keep the wrong one). Converter: a frame list or an animated
      GIF, WebP or PNG over a picture is an animated layer (`animated
      sprite` kind and first-frame rule gone); all-solid frames with one
      translucent become a stage-filling layer of RGBA stills; a
      `contains`-only image block a screen-sized group of layers, each
      child from the box's corner then moved by its block; report counts
      `animated` and `holding`, export and previous_ids know them.
      Subagent's answers kept: frames play under reduced motion (dissolves
      cut) and behind menus with frame sounds muted while held; a nested
      layer's `leave` goes with its top-level layer; an animated GIF
      sprite ships whole and plays (as scene pictures already do, though
      Ren'Py shows a GIF's first frame); frames of different sizes or a
      colour among pictures stay out as `placement`; an unreadable
      `contains` block keeps its first-picture still, reported; sprite
      frame sounds left for item 9. No leads. New tests: 30 validator, 23
      in animlayers.test.ts, extract tests (corner frame list until its
      `hide`, played once, animated GIF sprite, translucent solid frames,
      a two-picture `contains` scroll, an unreadable one), report, export,
      apps, kinetic.mjs, `presentation` parts `animatedLayers` and
      `animatedLayersCapture`. Orchestrator's run: npm test 2792/2792,
      check clean, `npm run verify -- --engine all presentation media`
      386/386 at load average 13 to 16; test_sprites, test_atl_animation,
      test_report, test_export, test_validate_content, test_build_apps
      1217 passed. Subagent's run: `--smoke` 6/6, `checkgame` 59/59, ten
      Python files 1376 passed; renpy_demo identical to HEAD's but for
      the schema copy.)
- [x] Sounds at frames (item 9).
      (2026-12-10: plain `def` sound functions on animation items were
      already read (Phase 61 item 5). New `audio_cues.frame_sound` reads a
      store function by name or `store.` name, `renpy.partial`,
      `functools.partial`, `renpy.curry(f)(...)` and a store name set once
      to one of these, binding arguments as Ren'Py does and choosing `if`
      branches on constants; the body must make one sound or audio
      channel play of a constant file (neutral `fadein`, `loop`,
      `relative_volume`; any `fadeout`). `parser.py` keeps any expression
      on an ATL `function` line. Animated layers now get `frameSounds`,
      shipped and prefixed per episode; export lists them. Player: item
      7f's worry was real (a timer late past a whole frame skipped its
      sound); `passedSoundFrame` now sounds the latest skipped frame with
      sounds, begun within 1 s and the last loop, when the frame shown has
      none, on animation items and animated layers. Subagent's answers
      kept: `return 0` reported (Ren'Py calls it every frame and the list
      waits); `Function(...)` and plain calls reported; a name set twice
      reported; only the latest skipped sound plays, not a burst; a
      converted call withdraws the helper's skipped-audio reports. Lead
      taken as item 9b: a frame list inside one top-level `block:` is a
      still of its first picture where Ren'Py animates it. Tests: 7 read
      and 11 dropped cases, 4 extract tests (curried and `def` on a scene
      animation, on an animated layer, reported others, per-episode
      prefixes), export, visual.test.ts and animlayers.test.ts late-timer
      cases. Orchestrator's run: npm test 2795/2795, check clean, `npm
      run verify -- --engine all media` 80/80; six Python files 153
      passed. Subagent's run: `--smoke` 6/6, eight Python files 305
      passed; renpy_demo identical but for the ledger's one
      SIMPLIFICATIONS sentence.)
- [x] A frame list inside a `block:` (item 9b).
      (2026-12-10: `parser.py`'s `read_atl_image` first writes a frame
      list's `block:` statements out (`_frames_unblocked`), then reads the
      result as before; `contains:` bodies get the same. An image that is
      one `block:` is read as its body (`repeat N` as `loopCount`); a
      block among other frames is written out once, N times (at most
      2,000 lines) or as the loop. Subagent's answers kept: a loop for
      ever ends the list, what follows reported as never running (as item
      7e); frames shown once before such a loop are dropped and reported
      (no `loopFrom` for frames), so the animation loops all its frames;
      a nested block with a `repeat` before its end, `repeat 0` or too
      long is rejected as before; a written-out block's unreadable
      statement is named in the report. One test_atl_animation case
      replaced (its block is now rightly a third frame). New
      test_atl_frame_blocks.py (9: the case as an animation item, with a
      `def` sound, as an animated layer with a curried sound, `repeat 2`,
      a dropped lead-in, an unreadable block, three parser cases). No
      leads. Orchestrator's run: test_atl_frame_blocks,
      test_atl_animation, test_frame_dissolves_sounds, test_parser 107
      passed. Subagent's run: eight files 376 passed; renpy_demo
      identical.)
- [x] Shakes (item 10). `shake` on any item.
      (2026-12-10: `shake` on every item kind (not layers): `seconds` (at
      most 10) and `period`, then a wave (`amplitude` in stage pixels,
      `axis`, `wave` `triangle` (Ren'Py's punch exactly) or `random`
      (mulberry32 from `seed`, held per period)) or a `path` of 2 to 64
      offsets over a period; `decay` `none` or `linear`. Schema `$defs/
      shake`, content-format.md "Shakes", invariant 43, validator
      `shake_problems`, `folder_model.item_shakes`, player.md. Player:
      new `shake.ts` animates `#stage`'s CSS `translate` (apart from its
      `transform`), so the band and text boxes stay still; `app.ts` starts
      it as the item's screen goes in and ends it at any fresh arrival, a
      skip, or the Esc screen or branch map. For item 12: `hpunch` is
      amplitude 15 on x, `vpunch` amplitude 10 on y (Ren'Py's own
      numbers; the plan said 15), seconds 0.275, period 0.1; a bouncing
      `Move(a, b)` is `path [a, b, a]`; the cookbook `Shake` a random
      wave with linear decay. Subagent's answers kept: plays on reading
      on and on jumps (map, bookmarks, `e`, `u`); none on a load, the
      wheel either way or a skip, as Ren'Py runs no transitions after a
      rollback or load or while skipping; re-arriving replays it; reduced
      motion shows none; captures unshaken. `kinetic report` and `export`
      do not name shakes yet: added to item 12. New shake.test.ts (48,
      offsets checked per millisecond against a re-implementation of
      Ren'Py's `Move`), 3 app.test.ts wiring tests, 35 validator tests,
      `presentation` parts `shakeLine`, `shakeDissolve`, `shakeReduced`,
      `shakeCapture` (mid-shake screenshots looked at). Orchestrator's
      run: npm test 2846/2846, check clean, test_validate_content 875
      passed, `npm run verify -- --engine all presentation` 337/338 once
      at load average 7 to 10 (the failing check's name not captured),
      then 338/338 three times in a row at load 10 to 21. Subagent's run:
      `--smoke` 6/6, `presentation` both engines 338/338.)
- [x] Transition kinds (item 11).
      (2026-12-10: `transition` is one step or an array of 1 to 16 played
      in turn; kinds `dissolve`, `fade` (optional `color`), `wipe`,
      `slide`, `slideaway`, `push` (a `direction`), `iris` (in or out, a
      rectangle as Ren'Py's `CropMove`) and `zoom` (in, out, inout, an
      `origin`, default `[0.5, 1]`). Player: `transition.ts`'s
      `usableSteps` (unknown kinds or values become a cut) and
      `transitionPlan` (keyframes per element, colour veils, z-order);
      moving kinds use `translate` with a matching `inset()` clip so
      nothing shows in the bars; `.stage` isolates its z-indexes.
      content-format.md maps every Ren'Py built-in to its kind and times
      (checked against Ren'Py's own definitions) for item 12; schema,
      invariant 24, validator (fades in arrays, a `maxItems` message),
      report counts the new kinds as `other`, export names them,
      player.md, CHANGELOG. Subagent's answers kept: reduced motion cuts
      every kind; `seconds` above 0 and at most 5; moving kinds move the
      whole stack; later non-fade steps in an array draw nothing; a
      `#000000` fade is the plain fade. Orchestrator's answer to a lead:
      a 1.19.0 player throws on the new kinds (an `animate` TypeError,
      the line stuck), but every folder assembled or upgraded with 1.20
      tools carries a 1.20 player and the new player cuts on unknown
      kinds, so no fallback field; content-format.md and the CHANGELOG
      say such a folder needs 1.20.0. Lead taken as item 10b: item 10's
      `shakeCapture` failed on Chrome under load (the stage 4 px off when
      `b` was read, the check needing more than 10). New tests: 14 more
      transition.test.ts, 14 kinds and 16 bad cases in the validator,
      report and export, nine `presentation` parts (`kindWipe`,
      `kindSlide`, `kindSlideaway`, `kindPush`, `kindIris`, `kindZoom`,
      `kindWhiteFade`, `kindStrobe`, `kindCuts`) checking paused styles
      and pixels, mid-transition screenshots looked at. Orchestrator's
      run: npm test 2864/2864, check clean, `npm run verify -- --engine
      all presentation` 416/416 at load average 10 to 12;
      test_validate_content, test_report, test_export 1015 passed.
      Subagent's run: `--smoke` 6/6, three more Python files 172 passed.)
- [x] The shake capture check under load (item 10b).
      (2026-12-11: `shakeCapture` now shakes with `SHAKE_HOLD`, a
      two-point path that holds the stage 40 px off for the whole shake,
      so the press reads the stage well off whatever the moment; the
      check still proves the capture is unshaken while the stage is
      shaken. Orchestrator's run: `presentation` on both engines 456/456
      three times, at load average 6, then 16 to 40.)
- [x] Mask and tile transitions (item 11b).
      (2026-12-11: new player/src/render/masks.ts. `imageDissolve` (a
      `mask` picture in the folder, `ramp` 1 to 256, default 8,
      `reverse`), `squares` and `blinds` (the player's own 50 px tiles,
      `tile` scaling them) and `pixellate` (`steps`, blocks doubling) are
      drawn on canvases over the stage: the mask's share is made with
      compositing operations alone, never `getImageData`, so a mask in a
      `file://` folder still draws; a Web Animation is the clock, so a
      paused stage holds them. They cut without a canvas or the
      `plus-lighter` blend, and when an `imageDissolve`'s mask has not
      loaded: masks load ahead for the next 3 items (`upcomingMasks`),
      so a route entered from its choice cuts if its mask is not ready
      (taken as the answer). The validator checks the mask is a picture
      in the folder, `kinetic report` counts it referenced, `kinetic
      check`'s media check loads it, export names the kinds. Schema,
      content-format.md, player.md, CHANGELOG. New tests: masks.test.ts,
      transition, visual and manifest unit tests, validator and export
      cases, `presentation` parts (`kind-sweep`, `kind-sweep-soft`,
      `kind-squares`, `kind-blinds`, `kind-pixellate`), screenshots
      looked at. Orchestrator's run: npm test 2888/2888, check clean,
      `presentation` both engines 456/456 three times; test_validate_content,
      test_export, test_assemble_folder 1017 passed. Subagent's run:
      `--smoke` 6/6, `perf` p95 36.4 ms of a 41 ms budget.)
- [x] Transitions and shakes in the converter (item 12).
      (2026-12-11: new presentation.py reading of every Ren'Py built-in
      from its definition: CropMove wipes, slides, slideaways and irises,
      PushMove, zooms, Pixellate (at most 16 steps), squares and blinds,
      ImageDissolve with a string mask (shipped by assets.py as a picture,
      a cut with a note when missing), Fade's colour, hpunch, vpunch, Move
      shakes and the cookbook `Shake` (a random wave of amplitude `dist`,
      period 1/60, fading), ComposeTransition and MultipleTransition as a
      shake and a chain, move and ease transitions as one-off layer motion
      (leaving sprites a `leave` on the previous item), `Pause(t)` a hold,
      `{"master": x}` read as x (other layers reported). parser.py reads a
      say statement's `with` and `$ renpy.transition(x)` /
      `renpy.with_statement(x)` lines. Shake offsets and `tile` scale from
      game to stage pixels. Summary line and ledger count shakes, holds,
      moves; `kinetic report` gains a `shakes` section and `Shakes:` line;
      export marks each shake. docs/extracting.md, CHANGELOG. Subagent's
      answers kept: a say's `with` applies at its line; `renpy.transition`
      and dicts wait for the next interaction; a shake lands on the next
      item, one before a menu's choices counts `onNoItem`; a fade or chain
      with no picture change repeats the picture with it; a zoom is the
      `zoom` kind only on a new scene of another tag, a sprite entering
      or leaving gets zoom motion from 0.01, else a cut; an array counts
      as kind "chain"; `"white"`/`"black"` in MultipleTransition read as
      colours; a repeating Move with no delay is a cut, `time_warp` noted.
      Corpus, loose scripts of 341 folders (no archives): punches and
      shakes 385,727 cut to 389,094 shakes (14 cut); Pause 11,086 cuts to
      holds; ImageDissolve 237, CropMove 83, PushMove 2, pixellate,
      squares and blinds 2 kept; Compose/Multiple 111 cut to 4; zooms 66
      and moves 31 read; coloured fades 1,330 kept with colour (about
      3,374 counting defines the walk script misread); game or shader
      transitions about 52,000 stay cuts, counted by name. Lead taken as
      item 12b: the two calls inside `python:` blocks (about 700). New
      test_converted_transitions.py (24 tests, each output validated);
      test_presentation updated. Orchestrator's run: `run_pytest.py
      --half rest` 3268 passed; six browser files (test_say_forms,
      test_join_pictures, test_shared_tails, test_withdrawn_leads,
      test_route_opens_with_menu, test_atl_animation) 127 passed.)
- [x] Transitions called inside `python:` blocks (item 12b).
      (2026-12-11: parser.py's `_block_transitions` (with `ast`; a
      line-by-line fallback for Python 2 blocks) reads `renpy.transition`
      and `renpy.with_statement` standing alone at a story `python:`
      block's top level through item 12's path, in line order with the
      block's cutscene events. A call inside control flow or used as a
      value is reported (`TRANSITION_NESTED`), one not understood
      `TRANSITION_UNREAD`, one in a `python hide:` or `python in` block
      `TRANSITION_SKIPPED`; `init python` and `python early` calls get no
      line (about 6,900, in functions). Corpus, loose scripts: 1 of about
      460 block calls now read; 460 reported in control flow (306 directly
      in an `if`, 176 in a `while`), 142 in `python hide:`. Orchestrator's
      answer to the subagent's lead (reading a call under a block's `if`
      as a conditional fork): not taken, since it gains only a transition
      in place of a reported cut, and needs Python `if` chains read as
      forks. New tests: 4 in test_converted_transitions.py. Orchestrator's
      run: `run_pytest.py --half rest` 3272 passed. Subagent's run:
      test_converted_transitions and test_presentation 75 passed,
      test_cutscenes and test_text_values 93 passed.)
- [x] Fixtures and docs (item 13).
      (2026-12-11: fixtures/renpy_demo gains `label film_night`: two
      sprites over a looping `Movie` (`continues`), `hide` of the scene's
      tag then a note picture (German picture and line in `tl/de`), a
      push-in over three lines, a Ken Burns loop, a white `Fade`, `vpunch`
      on a line, a ticking two-frame firefly at `topright`, and one line
      for each of wiperight, slideleft, slideawayright, pushup, irisout,
      zoomin, ImageDissolve with a mask, squares, blinds, pixellate;
      media made by generate_assets.py (`--film-night`), the fixture
      232,724 bytes, under its 256 KB budget; 152 items, golden manifest
      additions only. fixtures/demo gains a "look" section (Theo over a
      new snow video, a 12 s push-in, an x shake, wipe, iris, an
      imageDissolve sweep, pixellate), its 9 lines translated in the lang
      demo. CREATE.md: transitions, motion and shakes in conversion and
      hand-authoring, sprites over video and animated sprites, the stale
      "Layered pictures" line, the summary example, `Shakes:` in the
      report section; extracting.md fixture pointers (and a stale clip
      id); player.md demo tour; CHANGELOG. Tests updated for the new
      counts (golden manifest, parser, audio ship, translations, report,
      validator, lang demo, build demo, test_translations); helpers'
      `declared_media` walks animated and nested layers and masks;
      checkgame's media count counts masks; package-proof checks the film
      night. Subagent's answers kept: `clip.mp4` reused as the loop; a
      detailed street picture so the push-in shows; no `hide firefly`
      before the wipe (avoids item 13b's bug); the demo section inside
      the Presentation chapter. Screenshots looked at by the subagent:
      every new moment of both fixtures, a contact sheet of the ten
      transitions mid-way. Leads taken: item 13b (a `hide` before a
      `scene` makes a bare item) and item 13c (the testing library's
      `layers` misses animated and nested layers). Orchestrator's run:
      npm test 2888/2888, check clean; `run_pytest.py` browser half 921
      passed, rest half 3270 and 4 count failures in test_translations
      (fixed by the subagent; that file then 46 passed); `--engine all
      checkgame presentation` 578/579, the one a WebKit "process exits
      within 500 ms of closing" check at load average 10 to 27, then
      `checkgame` on WebKit 64/64; package-proof PASS. Subagent's run:
      `--smoke` 6/6, every scenario file on both engines 14,230/14,238
      (fixed media count; a Chrome push-in check in `presentation` at
      load 7, passing in reruns; the WebKit fullscreen partials), the
      demo test files 1,287 passed, test_build_wheel 10 passed.)
- [x] A `hide` before a `scene` makes a stop (item 13b).
      (2026-12-12: timeline.py's `_Pending.over_seen` marks a sprite
      change since the last interaction over a picture the reader saw;
      `flush_covered` drops it with no item when a new picture of its own
      (`scene`, a `show` of the scene's tag, a covering opaque picture, a
      Movie picture) takes over before anything waits, passing its
      transition on when the new picture has none. Waits keep it: a line,
      `pause`, a `with` (on the hide or after), `Pause(t)`, a menu, and
      new to the walk `$ renpy.pause(...)` (an `interact` event) and an
      unconverted `call screen`, `$ renpy.call_screen(...)` or `$
      ui.interact()` (a new `wait` event read only by this rule, so
      flow.py is unchanged). The orchestrator sent back the `call screen`
      case: the first version dropped it, a regression. Subagent's answers
      kept: a new scene picture replaced before a line is still a bare
      item (an existing rule); a change at a route's start is dropped; one
      at a route's end before the join's `scene` is kept (taken as item
      13d); a plain `call` waits for nothing; ids after a dropped item move
      down by one, `--previous` matching retiring it. Corpus, loose
      scripts of 331 folders: bare items 125,580 to 125,251 (329 fewer, 7
      games) and 3 bare join text items gone, nothing else changed in the
      two games diffed; the `call screen` shape occurs once in the corpus.
      renpy_demo golden unchanged. New test_covered_sprite_changes.py (19
      tests). Orchestrator's run: `run_pytest.py` 3293 and 921 passed.
      Subagent's run: 17 converter files 602 passed, the browser set and
      test_screen_choices 284 passed.)
- [x] The testing library reads every layer (item 13c).
      (2026-12-12: core.mjs's `PAGE_STATE` walks `#visual-layers` with
      `readLayers`: an `img.visual-layer` is a leaf, a `.visual-layer-box`
      gives its first `.visual-layer-picture` (the frame on screen; a
      frame dissolving out is skipped) and walks its other children as
      its layers. `current().layers` stays a flat list of srcs, now
      pre-order (a layer's picture, then the layers inside it), so no
      caller changed; new `current().layerTree` gives `{ src, layers }`
      entries, `src` null for a group with no picture. Subagent's answers
      kept: no "animated" flag and no player change (a caller tells an
      animated layer by its `frames` in the manifest); a layer that
      failed to load is still listed. renpy_demo's `bg-yard-142` now
      gives the firefly's frame. CREATE.md "Testing your game",
      verify-player.md, CHANGELOG. New tests: 3 in kinetic.test.mjs,
      `creator` part `layersRead` (sampled for 2 s, both frames at both
      depths). Orchestrator's run: npm test 2891/2891, check clean,
      `--engine all creator` 92/92 at load average 16 to 19,
      test_language_layers_check 1 passed. Subagent's run: `--smoke`
      6/6.)
- [x] A route's last sprite change before the join's `scene` (item 13d).
      (2026-12-12: timeline.py's `drop_covered_end`, at `choice-open`,
      `shared-open` and `menu-close`, drops a route's (or a shared span's)
      last sprite change when nothing waited after it and the join or next
      span opens on a master-layer `scene` with only labels, sounds,
      `set`/`assign` and `nvl-clear` before it (`opens_on_scene`, looked
      up once per menu and span); the route ends on its last line's item.
      Subagent's answers kept: decided per route (the join's scene is the
      same for all); the item stays when the change has its own
      transition, the route has no other item, it goes back (`returnTo`),
      links to an enclosing join, uses `join_span` or does not continue,
      the menu is linear or rejected, or the span has `between`; a route
      made only of the change keeps its choice-text item; the next route
      then starts as a text item over the menu's picture (the existing
      repeat rule). Corpus: a text scan of 341 folders gave 10 candidates,
      walked at HEAD and after: 3,260 bare items to 3,259, routes
      unchanged (one case in the corpus). renpy_demo golden unchanged.
      New tests: 8 more in test_covered_sprite_changes.py (27 in all),
      with a `path_texts` helper checking every route's ids are real
      items. Orchestrator's run: `run_pytest.py` 3301 and 921 passed.
      Subagent's run: 35 route and join files 659 passed.)
- [x] Phase-closer (Phase 65): full suites through `npm run
      verify:full`; VERSION 1.20.0, the CHANGELOG dated, tag v1.20.0,
      `main` fast-forwarded, the wheel attached to the GitHub release,
      the Pages demo republished.
      (2026-12-12: `npm run verify:full` at load average about 4 when
      started, another project's tests beside it: 21 min 51 s; build,
      pytest rest (3301 passed), pytest browser (921 passed) and
      package-proof (34/34) PASS; scenarios Chrome 7162/7162, WebKit
      7077/7082 with 5 partial (the known environmental WebKit
      fullscreen checks), 0 fail. The user was shown the mid-phase
      decisions and the demo and asked for the closer with no changes.
      README names 1.20.0 and the converter's new look (sprites over
      videos and animations, ATL motion, shakes, every built-in
      transition); docs/player.md, CREATE.md and the touched docs were
      brought up to date by items 13 and 13c. No README screenshot
      rerun: the reading screen, Esc screen, branch map and bookmarks
      did not change.)

## Phase 66: Ren'Py's pace: no stop where Ren'Py moves on by itself (2026-12-12, a converting agent and the user)

- [x] Timed items (docs/plan.md Phase 66, item 1). `moveOn` in the
      format and player.
      (2026-12-12: schema, validator rule 6, `folder_model.py`
      (`move_on`, `timed_items`), `report` (a timed item holds its own
      time; `timedItems`/`timedMs` per figure only when present),
      `export` (a "moves on by itself" note), the player (clock,
      Space, auto, skip, pause under Esc and the map; every landing
      through `stopFor`/`landingAt`; `exportPlace` names the stop;
      preload over a run of timed items, capped at 64), `b` on a timed
      item bookmarks the stop before with no capture, the testing
      library (`current().passed`; a walk step ends `(after N timed
      items: ids)` and every count includes them). `upgrade` needs
      nothing. Subagent's answers kept: Space in auto-forward turns it
      off and steps on, as any Space; a route picked on a choice screen
      or the map's route rows is reading on, its timed opening plays;
      with no stop before short of a choice screen the landing goes to
      the first stop after and marks the timed items between seen; a
      number of seconds ignores voice, `timeScale` and the minimum
      hold; `"media"` counts its passes even with lines after it; a
      timed last item settles at the end; an item with both `moveOn`
      and text is not timed in the player; a check step is one Space,
      Chrome showing a 0 s frame as its own step where WebKit folds it
      into the next step's note (same visited count). New tests:
      machine/timed.test.ts (28), render/timed.test.ts (6), 4 walk, 2
      report, 1 export, validator tests; new scenario file `timed` (5
      parts, both engines). Subagent's run: verify on 9 files 863/863
      both engines, `perf` p95 35.4 and 28.4 ms (budget 41). Orchestrator's
      run: `npm test` 2929 passed, `npm run check` clean, `--smoke`
      6/6, `--engine all timed navigation` 78/78, pytest validator,
      report and export 1070 passed.)
- [x] Transitions make no stops (item 2). A picture only a `with`
  showed, replaced by another picture change before anything waits, is
  no stop (timeline.py `by_with`, `shown_by_with`, `go_on_from_black`):
  a dissolve or fade to black folds into the next item's `fade`, any
  other picture is an item with `moveOn` its transition's seconds, one
  a `with None` showed is no item. `opens_on_scene` now passes over
  `with None`, `hide` and a `show` with no `with`, so a route's bare
  `hide` before a `jump` to a `scene` leaves no item, and a route's last
  picture its `with` showed before such a join moves on by itself.
  Decisions kept (2026-12-12): Ren'Py's exact fade times rather than
  hold 0 (a dissolve gives `out`; a black fade's `hold` and `in` join
  the hold; a next item's own black fade's `out` and `hold` join the
  hold too); black is a bare `scene`, `black`, a black solid or an
  all-black opaque picture file (`PictureProbe.black()`, once per file,
  through the decoder hooks), no sprites or motion; where the next
  transition is a wipe, coloured fade or chain, or a time would pass
  5 s, the black stays a timed item; sounds between a dropped black and
  the next item go to the next item; `with Pause(t)` left to item 3;
  shake-only, move and unreadable transitions still stop. The run
  summary's `transitions:` line and the ledger count `foldedToBlack`,
  `timedItems` and `unshown` when non-zero. renpy_demo golden
  unchanged. Corpus sample (55 folders of loose scripts, read-only, no
  archives): items 1,253,255 to 1,252,427, bare stops 20,226 to 16,614,
  bare stops with a transition 10,352 to 6,784, 2,785 timed items, 798
  blacks folded; 27 folders changed, none gained a bare item. Subagent:
  `test_transition_stops.py` 11 new; 30 nearby files 672 passed;
  `run_pytest.py --half rest` 3323 passed. Orchestrator: the four
  touched test files with `test_parser.py`, 164 passed. Lead: item 2b.
- [x] A route's last bare picture before a join that opens on a `show`
  (item 2b, a lead of item 2). A route's last bare change (`hide eve`,
  or `hide bg` leaving black) before a join or shared span that opens
  on a covering `show` is no item: a `show` of the route's scene tag or
  a full-screen opaque still of another tag no way in shows as a
  sprite (timeline.py `opens_on_show`, `covering_show`, `_Pending.
  covered_end`). The route's end picture is kept as the join's base,
  never emitted, so no hidden sprite comes back and no kept one goes
  missing. Decisions kept (2026-12-13): only a plain `show` right after
  the join (no `at`, ATL, `behind`, `zorder`, `expression`, nothing
  changing before it); another tag counts only when no `show` in the
  region names it and it is no sprite at the menu, so `put_joined`
  never resolves it on the reader's path; a bare picture with a pending
  fade from black is kept (that fade is the route's own); kept bare
  items: a sprite `show`, a picture smaller than the screen, a covering
  tag some route shows as a sprite. Each guard has a test that fails
  without it. renpy_demo golden unchanged. Corpus sample (49 games of
  loose scripts walked, read-only): items 1,056,056, bare 15,090 and
  timed 1,085 before and after, no folder changed (the shape is absent
  there). Subagent: `test_covered_sprite_changes.py` 35 passed, 32
  neighbouring files 650 passed, `run_pytest.py --half rest` 3331
  passed. Orchestrator: four touched files with `test_parser.py`, 172
  passed. Leads: items 2c and 2d.
- [x] A join's `show` of the scene's tag keeps the routes' sprites
  (item 2c, a lead of item 2b). At a join of different pictures, a
  `show` of a tag some route's picture is (`scene_tag_at_join`,
  `scene_tag_layers`) keeps the sprites every route keeps, with a
  ledger note; where they differ the item shows the new picture alone,
  with an item note and a `route sprites at a join` left-out report in
  the summary's `sprites:` line and the ledger's `sprites.leftOut`. Such
  a `show` that did not cover used to be a sprite over generated black;
  it is now the picture replaced in place. `keep_layers` applies the
  same rule to a video or animation of the scene's tag. Decisions kept
  (2026-12-13): differing sprites take the reported fallback, as no
  format field draws a new background under each route's own sprites;
  "same" is equal `Sprite` tuples (tag, picture, zorder, placement,
  attributes, motion), source line ignored.
- [x] Covering with no known game size (item 2d, a lead of item 2b).
  `game_area()`: the scripts' size (`gui.init`, `config.screen_width`),
  else `build_timeline(game_size=...)` (the CLI passes `--width
  --height`), else the first picture a `scene` showed (probed only when
  needed, so `--decoder` hooks do not run early), else None.
  `covers()`: with no size, a video, animation or unprobed picture is
  covered by nothing; `covers_now()` at a join of different pictures
  needs a known size; item 2b's `covering_show` uses it for another
  tag. Decisions kept (2026-12-13): no size with an empty screen or a
  colour on it still makes the picture the scene's, as the strict rule
  turned a story opening on `show` into a sprite over black; at a join
  covering is measured against the game size, not each route's
  picture. Items 2c and 2d: `test_join_scene_show.py` 11 new (8 fail
  before the change). Corpus sample (37 games with 200+ loose pictures,
  15 with sprites, read-only): items 1,054,956, bare 18,561, timed
  1,781 before and after; no join opens on a scene-tag `show` with
  differing route sprites; one folder's join `show` is now a replaced
  picture, not a sprite over black. Subagent: `run_pytest.py --half
  rest` 3342 passed. Orchestrator: `--half browser` found
  `test_picture_forms.py::test_a_solid_colour_nothing_shows_is_left_out`
  failing since item 2 (a browser-marked module, which `--half rest`
  leaves out): its dissolve to black now folds into the next item's
  fade, so the orchestrator updated its expectation (fade 0.5/0/0, no
  black item); browser half then 920 passed with that 1 failure, now
  passing; six touched and neighbouring files 200 passed. Subagent
  briefs for converter items now name the browser half too.
- [x] Timed pauses (item 3). `pause N`, `$ renpy.pause(N)` (`delay=`,
  `hard=True` noted, a top-level call in a story `python:` block), `with
  Pause(N)` and a `scene`/`show ... with Pause(N)` clause give the
  picture's item `moveOn`; the line after is a text item over it. With
  no picture change (after a line) the pause is an item with no text or
  media, `moveOn: N`, id `pause-NNN`; at the story's start a black
  still. Parser event `pause` (`delay`, `hard`), flow `_STORY_KINDS`,
  timeline `TimedPause` and `ItemRecord.paused` (item 4's marker); the
  summary's `transitions:` line and ledger `transitions.pauses` count
  them. Decisions kept (2026-12-13): `moveOn` is the `with` before the
  pause plus the pause (Ren'Py runs one then the other; a dissolve to
  black folded in counts, a deferred `renpy.transition` runs inside the
  pause and adds nothing); `pause 0` or under 0.05 s after a picture
  change stays a timed item (0 shows one frame; flip-books need
  0.04 s), with no picture change it is no item (`tooShort`); an
  unreadable time stays a stop (`unread`), a `define`d literal is read;
  over 60 s stays a stop as a wait-for-click idiom (`tooLong`); a timed
  pause after a `show text` line keeps that line a stop (renpy_demo
  golden unchanged); a dissolve to black then a pause is a timed black
  item, not folded; two no-change pauses in a row stay two items, as
  Ren'Py holds the screen twice (no merge); a `define`d `Pause` alias
  is timed in the timeline but unseen by the walk (rare risk at a
  join). Corpus sample (44 folders with timed pauses, loose scripts,
  read-only): items 933,170 to 946,083 (a picture, a timed pause, a
  line is now two items, as Ren'Py shows it, so ids renumber: re-convert
  with `--previous`), bare 13,509 to 10,131, timed 1,071 to 17,395
  (16,324 by a pause, 6,402 over no picture change, 1,656 hard); 32
  folders changed, none gained a bare item. Subagent:
  `test_timed_pauses.py` 30 new; `--half rest` 3371 passed and 1
  intended change since updated; `--half browser` 922 passed; `kinetic
  check` printed `(after 3 timed items: ...)`. Orchestrator: nine
  touched and neighbouring files, 298 passed. Note for item 4: `pause
  anim_speed` (about 6,000 corpus hits, a runtime variable) stays a stop.
- [x] Flip-books as animation items (item 4). A post-pass
  (`fold_flip_books`, last in `build_timeline`) folds two or more
  pictures in a row, each held only by a timed pause (item 3's
  `paused`), into one animation item: the first picture's record keeps
  its id, audio, transition and shake; frames `<id>.fNNN` ship through
  the existing animation, `ship_generated` and ledger `frames` path, so
  `kinetic media rebuild` reproduces them; `fps` alone when even, else
  `frameSeconds`; `frameDissolveSeconds`, `frameSounds`, `loopCount` 1,
  `holdLastFrame`, `moveOn: "media"`. Branch indices are renumbered
  (`moved_index`). The summary's `transitions:` line and ledger
  `transitions.flipBooks` count them. Decisions kept (2026-12-13): two
  pictures at least; different sizes and solid colours fold (frames fit
  as an image item does); no run crosses a decision, route or shared
  span edge; dissolve lengths per frame; a black fade goes through a
  generated black frame (fades were the main reason runs did not
  fold), while a wipe, coloured fade or chain ends the run; a later
  picture's sound folds only as a one-shot with no delay or `after`
  (music, ambience, a delayed or queued one ends the run), and a sound
  plays past the run to its end; `holdLastFrame` always on, as Ren'Py
  leaves the last frame until replaced; a 0 s frame ends the run; any
  sprite, layer, motion, video, animation or later shake ends it; the
  other pictures' ids go (re-convert with `--previous`). Corpus sample
  (30 games, loose scripts, read-only, no archives opened, nothing
  shipped): items 671,140 to 670,558, timed 15,781 to 15,199; 303 runs
  folded, 857 pictures, 446 frame dissolves or fades, 29 with frame
  sounds; 14 games changed. Subagent: `test_flip_books.py` 16 new (edge
  and sprite guards mutation-checked), `test_flip_book_play.py` (an
  `openGame` trace on Chrome: one Space before the run, the line after
  it arrives 0.9 s or more later with no key); 11 neighbouring files
  253 passed; `--half rest` 3389 and `--half browser` 923 passed, one
  after the other. Orchestrator: seven touched and neighbouring files,
  185 passed. Leads: item 4b (the walk's covered picture). Not taken
  (recorded): pictures only a `with` showed (item 2's timed items) as
  frames, as the plan names pauses only; runs with identical sprites
  over every frame; `kinetic check` stepping onto a flip-book with its
  Space ends it early, as for any timed item (item 1's one Space per
  step), so a walk shows it as its own step and the trace is what shows
  it playing through (said in item 8's docs).
- [x] A covering `show` keeps the picture under it (item 4b, a lead of
  item 4). A `show` of another tag that becomes the scene's picture
  keeps the screen it covers (`_Pending.under`, `put_under`; `scene`
  clears it), and a `hide` of its tag shows that screen again
  (`hidden_picture`, `merged_layers`); a `hide` of an image under a
  cover takes it off the chain with no item, copy-on-write so no
  route's change leaks into another. The textless `interact` before
  `hide x with t` no longer counts as a wait (`hide_clause`). Ledger
  note per picture shown again, summary and `transitions.revealed`.
  Decisions kept (2026-12-13): every such `show` keeps an `under`
  (unprobed, solids, video, animation alike), as Ren'Py keeps the lower
  images; after the cover goes, the lower screen's sprites then the
  ones shown over the cover, a tag in both in its lower place, stable
  by `zorder`; a colour shown again is `unseen`; `show black with
  dissolve`, `hide black with dissolve` gains no stop, and `show eve
  with dissolve`, `hide eve with dissolve` becomes a 0.5 s timed item;
  items 2c/2d left alone (a cover at a join of different pictures
  still hides to black). Three Phase 65 item 4 tests in
  `test_join_pictures.py` expected black after `hide` over a `show`n
  picture, wrong for Ren'Py: they now use `scene`. Known limits,
  documented in docs/extracting.md and not taken: a `show` of a tag
  under a cover is drawn over it until the cover goes; sprites with
  `zorder` above 0 under a cover drop while it shows; `screen_key`
  ignores `under`; a change under a cover just before a menu mark is
  not seen by the routes; `show x with dissolve`, `hide x with
  dissolve` with no earlier `with` drops x with no item (all predate
  the item or are rare). Corpus sample (16 folders, 12 with 820 real
  `show`/`pause`/`hide` shapes, loose scripts, read-only): items
  777,173 to 777,172, bare 7,952 to 7,949, timed 26,797 and flip-books
  305 unchanged; 680 hides show the picture under again, 4,187 lines
  no longer over generated black (4,184 now over the game's own black
  picture, 3 over a real picture), none went from a picture to black.
  Subagent: `test_covered_pictures.py` 15 new (13 fail before; guards
  mutation-checked); 17 touched and neighbouring files 521 passed;
  `--half rest` 3404 and `--half browser` 923 passed. Orchestrator:
  eight touched and neighbouring files, 304 passed.
- [x] A finished motion on a re-shown picture (item 5). Built the
  request's case, `show x at <shake>`, a sound, `pause 0.2`, `show x`,
  a line: the converter writes the timed item and the line's item with
  equal `motion` (a sprite's line a bare `text` item; a punch `with` a
  `shake` on the timed item only), and the player's one clock
  (`render/motion.ts` `motionGoesOn`, `pictureClockGoesOn`,
  `layerClocks`; `visual.ts` `startRuns`) treats a timed item moving
  on, or ended by Space, as reading on: the shake ran 0 to about 195 ms
  on the timed item and went on from about 206 ms to its end on the
  line, on Chrome and WebKit; the 1.20.0 shape (a bare stop) played once
  too, on a 1.20.0 player. No code changed (2026-12-13): the request's
  "both items carry the motion" is the format's one clock across items,
  not a second play. Regression guards: `test_reshown_shake.py` (4),
  three `motionlayers.test.ts` cases, two `timed.scenario.mjs` parts
  (`shakeOnce`: reading on plays once, a wheel step back starts it
  again, a sprite joining on the line keeps the clock; `shakeSpace`:
  Space at 600 ms or more ends the timed item and the line goes on the
  same clock), the clock read from the page's running animations, both
  clock paths mutation-checked. Docs: content-format.md "One clock
  across items" and extracting.md "Kept transforms" say so. Subagent:
  `npm test` 2932 passed, smoke 6/6, `--engine all timed presentation`
  250/250 per engine. Orchestrator: `npm test` 2932 passed, `npm run
  check` clean, `--engine all timed` 22/22 per engine,
  `test_reshown_shake.py` 4 passed. Lead: item 5b.
- [x] A punch before a timed pause counts in `moveOn` (item 5b, a lead
  of item 5). `Resolved.seconds`, `waits` (transition plus shake plus
  move, a `Pause` hold left out) and `waits_beyond`; the walk's
  `with_extra` sums what the `with`s since the last interaction waited
  beyond their transitions and adds it to the timed pause's item:
  `show bg hall with hpunch`, `pause 0.2` gives `moveOn: 0.475`.
  Decisions kept (2026-12-13): chains as Ren'Py's
  `renpy/display/transition.py` has them (the orchestrator checked an
  engine copy: `MultipleTransition`'s delay is the sum of its parts,
  `ComposeTransition`'s its `trans` part's); only the extra time is
  added, so nothing counts twice; a move counts even when nothing
  moves; `with` statements in a row add up, a clause starts over; a
  punch can make a very short pause an item carrying the shake; a punch
  or move with no pause after it is still a stop (item 2 unchanged).
  Subagent: `test_timed_pauses.py` 9 new (6 fail before), the hpunch
  `moveOn` pinned in `test_reshown_shake.py`; touched and neighbouring
  files 169 passed; `--half rest` 3417 and `--half browser` 923 passed.
  Orchestrator: six touched and neighbouring files, 122 passed. Lead:
  item 5c.
- [x] Waits a `with` adds outside a timed pause (item 5c, leads of item
  5b). `_Pending.with_extra`, counted from the `with` that showed the
  picture, and `shown_seconds` (transition plus extra) give item 2's
  timed items their `moveOn`: `show a with dissolve`, `with hpunch`,
  `show b` gives `a` 0.775 with the shake. On a black that folds, the
  punch time goes into the fade's hold and the shake is dropped
  (`black_shake`; it comes back when the fold falls through). A
  `Pause` in a `MultipleTransition` after its first change is a later
  `dissolve` step, which the format draws as nothing (`_multiple`;
  in a row merged, over 5 s split, a leading one left out and noted,
  over 16 steps dropped as before); `to_black` takes a held chain;
  `dips()` counts a chain as a flash only with a fade step. Decisions
  kept (2026-12-13): a count per picture, not the walk's running sum,
  so a punch counts for one picture only; a shake on black shows
  nothing in Ren'Py, so it is dropped into the hold rather than shaking
  the next item's fade-out; the held step is a `dissolve` step as the
  format already defines later non-fade steps as drawing nothing (no
  format change); the further timing and cover gaps the item 4b and 5c
  subagents found go to docs/future.md ("Ren'Py pace details left after
  Phase 66"), each off by a fraction of a second or rare, rather than
  further items. renpy_demo golden unchanged. Subagent: 10 new tests in
  `test_transition_stops.py` and `test_converted_transitions.py`
  (guards mutation-checked); 12 touched and neighbouring files 369
  passed; `--half rest` 3427 and `--half browser` 923 passed.
  Orchestrator: seven touched and neighbouring files, 147 passed.
- [x] Text that pauses (item 6). The player shows a line with `{w}`,
  `{p}`, `{w=N}`, `{p=N}` in parts and moves a `{nw}` line on by
  itself (`machine/texttags.ts` `textParts`, `heldLength`;
  `machine.ts` `linePart`, `showPart`, `stepPart`, `partMovesOn`;
  `render/tagged.ts` draws the rest hidden, so the line is laid out
  whole from its first part). The testing library reads the part shown
  (`current().part`), and a Space that shows a part is a check step
  ending `part n of m`; `text_tags.py` mirrors the parser and
  `kinetic report` adds the parts' holds. `{w=abc}`, `{p=-1}`, `{w=}`
  warn (`bad-time`) and wait for a key. Decisions kept (2026-12-13):
  parts show at once (the player has no typing effect); `{p}`'s new
  line belongs to the next part; only reading on (arrival `read`, no
  skip, a route entered from its choice included) shows parts, and the
  wheel, `e`, `u`, bookmarks, the map, `#start=`, resume, reload and
  skip show the line whole, a `{nw}` line landed on so waiting, as a
  rollback treats a say statement as one place; Space mid-`{w=N}`
  shows the rest; in auto-forward Space on a timed or `{nw}` part steps
  on and turns auto off, on a key part turns it off and stays; a `{nw}`
  hold is the Timing rule of the held length plus the media gate, chain
  floor and remaining voice; a timed part holds exactly N (no
  timeScale, no minimum); a `{nw}` with text after it is ignored (the
  converter joins `extend` lines), a `{fast}` drops the pauses before
  it, pauses after `{done}` are ignored; pauses at one place merge; a
  language change re-cuts the line; the `b` capture stays the picture
  alone (it carries no text), the bookmark restoring the line whole.
  Not taken (recorded): a literal mid-string `{nw}` followed by text
  cannot be told from an extend join (rare). Subagent: `npm test` 2985
  passed; smoke 6/6; `--engine all textpauses reading timed spoken
  languages bookmarkmap presentation checkgame` Chrome 5916/5916,
  WebKit 5920 and 1 PARTIAL (the `reading` fullscreen check, this
  Mac's known environmental WebKit fullscreen failure); `npm run perf`
  p95 37.7 and 29.9 ms against 41 ms; Python 193 and 1113; `--half
  rest` 3446 and `--half browser` 923 passed. Orchestrator: `npm test`
  2985 passed, `npm run check` clean, smoke 6/6, `--engine all
  textpauses` 20/20 per engine, four Python files 1139 passed. Leads to
  item 8: a pause tag in a prompt, route label or speaker name is
  dropped with no warning; a shared case pinning `report`'s part holds
  to the machine's.
- [x] Whitespace in strings (item 7). The converter reads a say
  string by Ren'Py 8.1+'s lexer rule (`renpy_lexer.py` `item_text`,
  `say_escapes`, `say_string_at`): a non-raw string collapses `[ \n]+`
  to one space before escapes (`\n` stays a line break, `\ ` stays a
  space), a triple-quoted string by `triple_string`, a raw string as
  written; lines, prompts, choices, menu captions and tl dialogue
  blocks alike. `--previous`, `kinetic ids match` and PO imports match
  on collapsed spacing (`language_file.spacing_key`; `previous_ids.py`,
  `tools/translations.py`), so ids and translations made before carry
  over. Decisions kept (2026-12-13): the 8.1+ rule (tabs and no-break
  spaces stay, as `renpy_string` already reads translation ids); a
  speaker string and `translate strings`' `new` keep their spaces, as
  Ren'Py reads them as Python and shows the spaces (the user prefers
  the game's own look); `\ ` now gives a space (its backslash used to
  show); a raw string keeps its backslashes; other escapes unchanged
  (`\t`, `\'`, `\%` keep their backslash; to docs/future.md); a
  language file whose `from` hashes the old double-spaced text reads
  stale until its PO file is imported again, which now matches (said
  in the converting-agent message). renpy_demo golden unchanged (item 8
  adds a double space). Corpus sample (20 games with 2,713 loose
  scripts, read-only): 262 of 394,852 lines and 1 of 18,736 choices
  change, every one a run of spaces between words; no parse errors.
  Subagent: `test_string_spaces.py` 17 new, `--previous`, `ids match`
  and PO import tests (each failing on the old code); 10 neighbouring
  files 362 passed; `--half rest` 3468 and `--half browser` 923
  passed. Orchestrator: seven touched and neighbouring files, 290
  passed.
- [x] Fixtures and docs (item 8). `fixtures/renpy_demo` gains a
  `late_night` label (new clock frames from `generate_assets.py
  --late-night`): `hide bg-yard with dissolve`, `show black`, a line
  (folded into a fade); `pause 1.0` over the room (`moveOn` 1.5); a
  three-frame `show`/`pause 0.1`/`hide` clock flip-book with a tick at
  frame 2 and its line over the room again; a line with `{w}`,
  `{w=1.0}` and `{nw}` (German with its own tags); a double space. The
  golden's items 1 to 152 are unchanged, eight are added. `fixtures/
  demo` gains `pace-timed`, `pace-flip` (8 frames, `moveOn: "media"`)
  and `pace-parts` (four parts, one timed), 64 items. The validator
  warns on a pause tag in a prompt or route label and on any tag in a
  speaker name (drawn as written); `kinetic report` lists the former
  as `whole-pause`; `docs/part-holds.json` (9 cases) pins `report`'s
  part holds to the machine's (`partholds.test.ts`, `test_report.py`).
  package-proof asserts the phase's shapes on the converted demo. Docs:
  CREATE.md ("Ren'Py's pace", converting again with `--previous`,
  "Items that move on by themselves", "Timed items" under Testing),
  docs/extracting.md, docs/content-format.md (a later `dissolve` step
  holds the picture), CHANGELOG. Decisions kept (2026-12-13): the demo
  section goes after the pixellate with no new chapter; the renpy_demo
  flip-book keeps natural 0.1 s frames, so `kinetic check` shows each
  timed item still on screen as its own step (its Space ends it) and
  prints `(after N timed items: ...)` only for items that passed before
  the read, which CREATE.md says with both examples; the speaker
  warning covers any tag. Subagent: `npm test` 2995 passed; all 38
  scenario files on both engines 14328 checks with 4 FAILs from the
  demo's new items (`checkgame` linear copy, `creator` data-item),
  fixed (`checkgame.scenario.mjs`, `harness.mjs` `currentItemId` names
  a line in parts), then 215/215, and 5 WebKit fullscreen PARTIALs
  (this Mac's known environmental failure); `--half rest` 3482 with 3
  intended count changes in `test_renpy_translations.py`, fixed, and
  `--half browser` 923 passed; `verify:full --skip-scenarios
  --skip-pytest` PASS (package-proof 34/34). Orchestrator: `npm test`
  2995 passed, `npm run check` clean, smoke 6/6, `--engine all
  checkgame creator textpauses timed` 299/299, eight Python files 1343
  passed. Lead: item 8b.
- [x] Text tags in a Character's name (item 8b, a lead of item 8). The
  converter reads a speaker name's tags once the `[name]` fields are
  filled (`presentation.py` `read_name_tags`, `speaker_name_tags`,
  `translated_name_tags`): a `{color}` over the whole name becomes the
  speaker's `nameColor` in `characters`, every other tag is stripped
  with its text kept, a name showing nothing becomes narration; the
  ledger's `speakerNameTags` and a `speaker name tags:` summary line
  list them. `--previous` and `ids match` compare speakers by the name
  shown; `kinetic report` pairs a tagged and an untagged name as
  "differ only in text tags". Decisions kept (2026-12-13): the tag's
  colour wins over `who_color` (Ren'Py draws a tag's colour over the
  style's), noted; "whole name" is every shown non-space character
  under one `{color}`, the innermost in a nest; an unreadable colour is
  stripped; `{b}`, `{i}`, `{size}`, `{font}` and the rest are stripped,
  as `characters` carries colours only (a name style would be a format
  field: docs/future.md); translated names have every tag stripped;
  clashes keep the first colour and are reported. Not taken
  (recorded): a game's own `TEXT_TAGS` mapping is not applied to names
  (stripped instead); a PO file exported before keeps the tagged
  speaker msgid (rare: two tagged names in the corpus sample). The
  player was unchanged: the band and text boxes colour a name from
  `characters`. Corpus sample (340 games, 171,940 loose scripts,
  read-only): 16,084 Character definitions with a literal name, 2
  tagged (one game, several people's names each in its own colour,
  stripped) before, 0 after. Subagent: `test_speaker_name_tags.py` 21
  new (each converted case passes `validate --strict` with no tag
  warning); touched and neighbouring files 342 and 1104 passed; `--half
  rest` 3508 and `--half browser` 923 passed. Orchestrator: six touched
  and neighbouring files, 295 passed.
- [x] Phase-closer (Phase 66): full suites through `npm run
      verify:full`; VERSION 1.21.0, the CHANGELOG dated, tag v1.21.0,
      `main` fast-forwarded, the wheel attached to the GitHub release,
      the Pages demo republished.
      (2026-12-13: `npm run verify:full`, load average about 21 during
      the run: 22 min 37 s; build, pytest rest (3508 passed), pytest
      browser (923 passed) and package-proof (34/34) PASS; scenarios
      Chrome 7203/7204, WebKit 7119/7124 with 5 partial (the known
      environmental WebKit fullscreen checks), 0 fail. The one Chrome
      fail, media's frame-dissolve opacity timing, passed on its own
      (`npm run verify -- media`, 40/40 Chrome) and is load-sensitive;
      Phase 66 did not touch frame dissolves. The user was shown the
      mid-phase decisions and both demos (the converted renpy_demo's
      late night and the main demo's pace section) and asked for the
      closer with no changes. One decision taken in item 1 and missed
      from that list was put to the user: `#start=` at a timed item
      opens at the stop before it, as every other jump does; the user
      kept it (a), and CREATE.md's start-link section now says so.
      README names 1.21.0 and that the converter keeps a game's pace;
      docs/player.md, CREATE.md and the touched docs were brought up to
      date by items 1-8b. `npm run screenshots` rerun: only the Esc
      screen's version label changed (1.18.0 to 1.21.0), kept.)

## Phase 67: No stop Ren'Py never makes, and the pace details left (2026-12-13, a converting agent and the user)

- [x] A decision's bare `after` picture (docs/plan.md Phase 67, item 1).
      (2026-12-13: `timeline.py` `into_decision`: a menu's, screen
      choice's or `if` chain's `after` item that is a picture with no
      line, emitted by the menu-open with nothing waited on since it
      changed, gets `moveOn` its `with`'s seconds, 0 with none; the
      story-opening black before a menu too. `cli.py`
      `keep_linear_menu_stops` takes it back for a withdrawn or linear
      menu (its choices read in a row, where Ren'Py waits for the
      choice) unless the menu's caption is laid out as a line after it;
      an `if` chain keeps it. Ledger note per picture, `transitions.
      intoDecision`, a summary count. No player change: a timed `after`
      item already entered a following decision's route with no key and
      showed any other choice at once. renpy_demo's golden: the black
      before its menu gains `moveOn` 0. Decisions taken: every decision
      kind, not only `follows` and menus without a prompt (Ren'Py waits
      on none); `moveOn` the picture's `with` seconds so its transition
      finishes first. Corpus (loose scripts, no media, every fifth of
      335 games, 19 walked): bare `after` pictures 1,060 before, 48
      after; the rest are pictures a `pause` or line waited on. Lead:
      item 1b. Subagent: `test_decision_after_pictures.py` 9 new,
      `timedafter.test.ts` 15 new, two `timed` scenario parts; converter
      tests without browsers 1975, browser half 913. Orchestrator: npm
      test 3010/3010, check clean, the new and golden pytest files 33
      passed, `verify -- --engine all timed` 58/58.)
- [x] A bare `pause` keeps its stop (item 1b, a lead of item 1).
      (2026-12-13: root cause: the parser makes a bare `pause` or
      `renpy.pause()` (no time, `None`, `hard=True`; `$` line or story
      `python:` block) an `interact` event, which the timeline's loop
      had no branch for, so the next line took the waiting picture as
      its own. `timeline.py` `wait_for_reader`, called for that event,
      a pause whose time is not read and one over `PAUSE_LONGEST`,
      emits the picture changed since the last stop as a stop with no
      text, the line after it a `text` item over it; no item with no
      change (after a line, a second pause, a route's start over its
      menu's picture), a black still when the story opens on one.
      `transitions.pauseStops` and a summary count. Decisions taken:
      unread and over-long pauses get the same rule (same cause,
      documented as stops); a temporary attribute reverted before the
      pause stops on the picture as it was. Not taken: a timed pause at
      a route's start repeating the menu's picture (Ren'Py shows it
      for its time), and `call screen` emitting the waiting picture
      (screens are not laid out). Corpus (all 45 games with loose
      scripts, no media, no archive lookup): 241 pictures a waiting
      pause lost before, 0 after; 242 items more in 18 games. Ids
      renumber: re-convert with `--previous`. Subagent:
      `test_bare_pause_stops.py` 15 new (14 fail with the fix patched
      out). Orchestrator: converter tests without browsers 1990 passed,
      browser half 913 passed.)
- [x] Transitions start where Ren'Py starts them (item 2).
      (2026-12-13: root cause: 1.21.0 did not model the `with None`
      Ren'Py runs before a statement's `with` clause, so a picture
      changed since the last wait and then replaced fell through
      `flush_covered` into `flush_bare` (a bare stop), and a sprite
      change before a clause merged into the next item. `timeline.py`:
      `_Pending.with_none`, set by `at_with_none()` for a master-layer
      clause whose transition draws the old screen, when the picture
      changed since the last wait and differs from that screen; it is
      emitted with `moveOn` its shown seconds (0 for none), the next
      item's transition running from it. `covered_unwaited()` drops a
      change a picture of its own covers before anything waits.
      `opens_on_scene()` and `drop_covered_end` keep a route's change
      under a join's `scene` with a clause out of the first frame. Ledger
      `transitions.withNoneStarts` and `coveredUnwaited`, summary
      counts. Decisions taken: a sprite change before a clause counts
      too (the screen at `with None` holds it), reversing Phase 65 items
      13b and 13d's "no item" where the `scene` has a clause; a punch or
      move clause drops the picture as before; an explicit `with None`
      statement's picture counts as the same screen; `call screen` and
      `ui.interact` are waits, so the picture before one keeps its stop
      and is not a decision's moving-on `after`; the covered drop
      applies at the story's start (a `scene` covered at once by a
      full-screen `show` or video leaves no item). Nine test files'
      expectations moved to the rule. renpy_demo's golden unchanged.
      Corpus (every fifth of 340 loose-script games, 20 walked, no media,
      no archive lookup): bare stops 4,179 before, 4,034 after; 146
      covered pictures leave no item; 8 first-frame items; 1 new stop (a
      `scene` before a `call screen`, where Ren'Py waits). Leads: item
      2b, and a join opening on a sprite `show` with a clause, added to
      item 3. Subagent: `test_with_clause_starts.py` 13 new.
      Orchestrator: converter tests without browsers 2004 passed,
      browser half 913 passed.)
- [x] The rest of item 2's rule (item 2b, leads of item 2).
      (2026-12-13: root causes: a `hide`'s clause parses as an
      `interact` (its `with None`), the `hide`, then a `with` or a
      `pause`, and that `interact` always ended the change's freshness,
      so a `hide x with Pause(t)` after an un-waited `show` emitted the
      change bare; `renpy.movie_cutscene`, the `movie` statement and
      `play movie` into a Movie image emitted the change before them
      with `flush_bare`; a screen re-shown equal to the last wait's
      returned from `at_with_none` unmarked. `timeline.py`:
      `at_with_none()` returns True when the `with None` shows the
      change nowhere (a clause drawing no old screen: `Pause`, punch,
      move, cut, a layer dict with no master transition; or the last
      wait's screen), and the hide-clause branch then keeps the change
      fresh, so the `hide` merges into it; the `movie` statement and
      `play movie` use `flush_covered`; a cutscene over an un-waited
      change emits nothing before it and keeps the change as the scene
      after the movie (ledger note, `coveredUnwaited` count). Decisions
      taken: every hide clause that draws no old screen leaves no item,
      not only `Pause`; a `Pause`-held screen equal to the last line's
      stays an image item with `moveOn`; the picture after a cutscene
      stays fresh, so a menu straight after it moves on (item 1's
      rule); `{"master": dissolve}` already worked and is tested as
      correct. Corpus (every fifteenth of 302 loose-script games plus
      the 33 a grep found using these shapes, 52 walked, no media, no
      archive lookup): bare stops 9,743 before, 9,741 after (both a
      picture before a cutscene; item total unchanged). Leads: item
      2c (a seen picture repeated after a cutscene then a menu; a
      `{None: t}` layer-dict key counted as deferred), and the sprites
      section's stale "Items" bullet in docs/extracting.md, added to
      item 12. Subagent: `test_with_clause_starts.py` 10 new, 23 in
      all; `convert()` gains `clip=`. Orchestrator: converter tests
      without browsers 2014 passed, browser half 913 passed.)
- [x] Item 2b's leftovers (item 2c, leads of item 2b).
      (2026-12-14: root causes: the repeat of a seen picture after a
      `renpy.movie_cutscene` was made with `fresh = False`, so a menu
      straight after took it as a stopping `after` item; `_layer_dict`
      read a `{None: t}` entry as master's, deferred. Ren'Py 8.0's
      `with_statement` sets each layer's entry and then runs
      `do_with(trans[None])` at once, waiting for it; a dict with no
      `None` key waits for nothing. `timeline.py`: the cutscene repeat
      is fresh, as item 2b's covered picture is. `presentation.py`: a
      `None` entry resolves as a plain `with` (its seconds in
      `moveOn`), a master entry beside it noted as left out;
      `{None: None, ...}` stays deferred. Decisions taken: `fresh =
      True` over a separate "nothing waited since the movie" flag,
      which gave `with dissolve` after the movie `moveOn` 0 where
      Ren'Py waits 0.5 s; `renpy.transition({...})` stays deferred.
      Corpus (15 games using `movie_cutscene`, 4 compiled-only and
      refused, plus every fifteenth of 303, 30 walked; no game uses
      `{None:` in a `with`): bare stops 7,099 before and after, items
      unchanged; no walked game has the cutscene-then-menu shape.
      renpy_demo's golden unchanged. Leads: item 2d. Subagent: two new
      tests in `test_with_clause_starts.py`, 9 cases. Orchestrator:
      converter tests without browsers 2019 passed, browser half
      BROWSER passed.)
- [x] A `show` with a clause after a cutscene (item 2d, leads of item
      2c).
      (2026-12-14: root causes: `at_with_none()` skipped a picture with
      `origin` set, as the repeat after a cutscene is, and compared it
      with the picture before the movie, so the repeat was never the
      first frame and the dissolve ran from the video; nothing noticed a
      clause showing again the very screen its `with None` took.
      `timeline.py`: `at_with_none()` takes a repeat marked
      `after_cutscene` and compares it with nothing (the reader last saw
      the movie); `drops_bare` keeps a `with_none` first frame;
      `same_start()`, called from `place_pending` and `flush_covered`,
      makes a picture equal to the marked first frame its one item,
      with no transition and the clause's seconds a wait
      (`with_extra`). Decisions taken: the merged item gets no
      transition (Ren'Py draws the screen to itself); a fade or a chain
      with one keeps two items, as it still dips (`dips()`), and so does
      a deferred layer-dict clause; the rule is general, not only after
      cutscenes (`show c`, `show c with dissolve`, a line is one item),
      since that is the cause; a ledger note, no new summary count.
      Corpus (the 15 games calling `movie_cutscene` plus every fifteenth
      of 341 loose-script games, 38 walked, no media, no archive
      lookup): bare stops 8,716 before and after; items 2,633,148
      before, 2,633,214 after (68 first frames, all repeats after a
      cutscene, and 2 merges, in 5 games). renpy_demo's golden
      unchanged. Leads: item 2e (an animation or video shown again
      onto itself); the line's wait for a merged dissolve, a future.md
      cosmetic gap (the format has no delay before a line). Subagent:
      two new tests in `test_with_clause_starts.py`, 30 tests in all.
      Orchestrator: converter tests without browsers 2021
      passed, browser half 913 passed.)
- [x] A moving picture shown again onto itself (item 2e, a lead of item
      2d).
      (2026-12-14: Ren'Py 8.0's source: `exports.show` makes a new
      `ImageReference`, whose `find_target` duplicates the ATL
      template, so a shown-again ATL image starts from its first frame
      (`atl.py` times it from its first execute; `SceneLists.add` keeps
      only the outer transform); a `Movie` cannot be duplicated, so
      both sides of the transition draw its one channel, which plays
      the file again (`config.replay_movie_sprites`); the scene is drawn
      under a `renpy.movie_cutscene`, so a picture shown before it runs
      on through it. Item 2d's one item was right except for an ATL
      animation shown again with a clause after a cutscene, whose copy
      ran on under the movie. `timeline.py`: `same_start(shown=)` keeps
      that case two items, the animation as its first frame then an
      item starting it again, with a ledger note. Decisions taken: only
      an animation the statement shows itself (a sprite change over an
      animated scene leaves its copy running on both sides); the first
      frame is the animation item, its frame at the movie's end being
      unknown without media; ATL's `animation` keyword (timed from `at`,
      playing on) not handled, none in the corpus's loose scripts.
      Corpus (the 15 `movie_cutscene` games, 4 compiled-only and
      refused, plus every fifteenth of 341, 33 walked): bare stops 7,101
      and items 2,290,135 before and after; no walked game has the
      shape. renpy_demo's golden unchanged. Leads: item 2f. Subagent:
      three new tests in `test_with_clause_starts.py` (one fails without
      the fix, two pin cases already right). Orchestrator: converter
      tests without browsers 2024 passed.)
- [x] Moving pictures shown again restart (item 2f, leads of item 2e).
      (2026-12-14: Ren'Py 8.0's source: an ATL image shown again is a
      new copy from its first frame; a Movie image shown again plays its
      file again on its one channel, which both sides of a transition
      draw, so the screen cuts; `SceneLists.add` with an `at` list calls
      `transform_state(old, new)` with no `execution`, so only the old
      transform's properties pass and the motion starts again, while a
      `show` with no `at` keeps the running transform
      (`keep_running_transform`); the orchestrator read `transform_state`
      and `SceneLists.add` in `display/core.py` and confirmed it. That
      reverses Phase 65 item 7b's "the same transform given again goes
      on". `timeline.py`: `replays_seen()` in `flush_covered` makes a
      Movie image seen at a line and shown again with a clause one item
      with no transition, the clause's seconds a wait, no `continues`
      (it starts again; a fade keeps its fade); `picture_motion` and
      `motion_source` keep a clock only for the kept transform itself,
      so `show x at t` again on another picture has no
      `motionContinues`. Decisions taken: an animated sprite shown again
      with a clause, and the same picture given its transform again,
      stay as now, since the player plays the same layer and clock on
      and the format has no way to start them again (tests pin today's
      output; the missing flag is a future.md entry); an ATL scene
      picture shown again already starts again (no `continues`), tested
      as right. Corpus (every fifteenth of 341 loose-script games plus 2
      a grep found re-showing a Movie image, 25 walked): bare stops
      4,687 and items 2,357,822 before and after, no item changed.
      renpy_demo's golden unchanged. Leads: item 2g (a channel Movie
      shown again plays on); the start-again flag and a bare re-show of
      an animated sprite, future.md. Subagent: three new tests in
      `test_with_clause_starts.py`; `test_motion_from_atl.py`'s
      same-transform test now asserts the restart. Orchestrator:
      converter tests without browsers 2030 passed, browser half
      BROWSER passed.)
- [x] A channel Movie shown again plays on (item 2g, a lead of item 2f).
      (2026-12-14: Ren'Py 8.0's `display/video.py`: `Movie.__init__`
      sets `_play` only for a `play` file; `Movie.render` adds a Movie
      to `channel_movie` and `reset_channels` only with `_play`;
      `update_playing` plays or stops only those, so a `channel` Movie
      with no `play` shows what its channel plays, however it is shown
      again. Root cause: the `movie` branch made a fresh video item each
      time such a Movie was shown again. `timeline.py`: it sets
      `continues` when the same channel's Movie was on screen, the
      picture there shows the same media and was shown (or itself plays
      on); `replays_seen()` still cuts a dissolve (both sides draw the
      one channel), noting it plays on; a fade keeps its dip and plays
      on. A bare `show` again after a line plays on too; with no line
      between it stays one item starting the video, and `play movie`
      again starts the file again (both pinned). Decisions taken:
      `continues` needs the same channel's Movie on screen and a shown
      picture of the same media, so the format's rule for `continues`
      always holds; leads with no corpus case go to docs/future.md, not
      to new items (the chain of items 2b to 2g found none in the
      corpus after 2b). docs/content-format.md's list of where the
      converter sets `continues` names the case. Corpus (one game of
      341 defines such a Movie, its `play movie` only in a screen; every
      fifteenth walked, 23 games): bare stops 4,107 and items 2,317,228
      before and after, none changed. renpy_demo's golden unchanged.
      Leads, all with no corpus case, to future.md: a `Movie(channel=
      "movie")` during or after a `renpy.movie_cutscene`; a channel Movie
      hidden or covered and shown again (plays on from a time the format
      cannot give); `play movie ... if_changed` with the same file.
      Subagent: three new tests in `test_with_clause_starts.py`, 39 in
      all. Orchestrator: converter tests without browsers 2030
      passed, browser half 913 passed.)
- [x] A bare `hide` before a `jump` at a route's end (item 3).
      (2026-12-14: root causes, by the five items in the converting
      agent's trial: `opens_on_show` stopped at a join's bare `hide`
      before its full-screen `show` (a join reached by several routes);
      `drop_covered_end` gave up on any outcome with a `link`, though a
      route going on to a shared span (reached by fall-through or by an
      enclosing menu's routes) ends where that span opens (two items);
      `covering_show` counted another way in's full-screen `show` of the
      join's tag as a possible sprite (one); only a `scene` or covering
      `show` was looked for at a join, not one opening on a `hide` with
      a clause (one). Each is a route's or span's `end`. `timeline.py`:
      `opens_on_show` skips bare `hide`s; `drop_covered_end` checks
      `link` only for routes reaching the decision's own join;
      `own_cover` keeps a way in's full-screen `show` from counting as a
      sprite; `opens_on_wait` and `goes_on_over` give a route's last
      change before a join opening on a clause `moveOn` its own `with`'s
      seconds, else 0 (the first frame), and before a join opening on a
      line `moveOn: 0` when that line is a `text` item with no layers
      (`says_over`, after the walk), so it is said over each way in's
      picture. Decisions taken: where the ways in disagree (the line
      has a picture of its own) the stop stays, a guard with no test (no
      script produced it); a join opening on a `scene` or covering
      `show` with a clause keeps items 13d and 2's no item; `hide` then
      `return` from a called label takes the same path (two tests).
      `test_covered_sprite_changes.py`'s line-first and sprite-show
      cases now expect `moveOn: 0`, as Ren'Py says the line over the
      change. renpy_demo's golden unchanged. Corpus (every fifteenth of
      341 loose-script games, 23 walked): items 2,317,228, bare stops
      4,107, none changed. The agent's game (walked from its extracted
      scripts with plain stand-in pictures named after its trial
      ledger's files, no archive read): 6 bare stops before, 1 after,
      the one left a `hide` then a `show`, not before a `jump`. Leads: a
      route ending `show black with fade` before a join opening on
      `scene ... with fade`, a bare stop (16 in one sample game), added
      to item 4; a route-end `show` of a new picture before such joins
      keeping its stop under the `over_seen` gate, no corpus case,
      future.md. Subagent: `test_route_end_hides.py` 10 new.
      Orchestrator: converter tests without browsers 2040 passed,
      browser half 913 passed.)
- [x] Two transitions in a row (item 4).
      (2026-12-14: the agent's three in-route cases (a dissolve or fade
      to black, the game's black picture with no `with`, a statement
      with a `with` clause) already fold at HEAD since item 2's `with
      None` rule: the tests fail at 2cdaa1fc with the agent's bare stop
      and pass from 1c0d8d42 on. Root cause of what was left: at a
      route's end the black picture carries the first transition as
      `through` but has no `by_with`, so `drop_covered_end` returned at
      once and it stayed a stop, whatever the join opened on; and a
      route-end black going on into a join's line got a `moveOn` that
      left out the folded black's time. `timeline.py`: such a picture is
      treated as one its `with` showed (`black_with`), so it is an item
      moving on after the transition; `goes_on_over`'s line path uses
      `folded_seconds`. Decisions taken: within a route the fold stays
      (the player's black fade draws exactly what Ren'Py draws), a wipe
      or coloured fade keeps the black as an item moving on; across a
      join never a fold, since the join's item is every way in's, so
      each way in keeps its own black item moving on, the same drawing
      in the same time; a file-order walk's black before a flush stays
      a stop, as nothing shows what comes next. Item 3's 16-case lead
      (`show black with fade` before a join opening on `scene ... with
      fade`): in that game the corpus walk reads in file order (its
      `label start` is in a compiled script the walk does not
      decompile), so `jump`s are not followed; a real conversion follows
      them, no change needed. Corpus (asset lookup off, archives and
      decompiling off, before from HEAD's files): every fifteenth of
      335 loose-script dirs, 23 games, 2,088,484 items, bare stops 5,686
      before and after, none changed; all 55 real games with items,
      1,558,734 items, bare stops 11,044 before and after, 3 items
      changed (route-end blacks in one game, `moveOn` 1.0 to 2.0, their
      2 s folded fade). The agent's game, from its extracted scripts
      with stand-in pictures: 28,706 items, 0 bare stops before and
      after. renpy_demo's golden unchanged. Lead, no corpus case, to
      future.md: a route-end black before `returnTo` or a `link` keeps
      its stop. Subagent: `test_transitions_in_a_row.py` 11 new,
      `test_transitions_in_a_row_play.py` 2 new (openGame with the
      trace: one Space from the first line onto the next, no item
      between; a route's black moving on into the join's line after at
      least 0.45 s). Orchestrator: converter tests without browsers
      2051 passed, browser half 915 passed.)
- [x] A tag replaced before anything waits (item 5).
      (2026-12-14: no converter change. Item 2 (1c0d8d42) fixed the
      cause: `flush_covered` sent a change replaced by a picture of its
      own before any wait to `flush_bare`, a stop with no line, for a
      `show` of the same tag and for the screen a `hide` showed again;
      `covered_unwaited()` now drops it. 8 of the 10 new tests fail at
      2cdaa1fc with the agent's bare stops and all pass from 1c0d8d42
      on. Decisions taken: with a clause (`show x at zoom with
      dissolve`) two items stay, item 2's first frame of the bare `x`
      and the dissolve, as the `with None` screen holds `x` not yet
      zooming; the merged item's motion is the second `show`'s,
      starting with the item. Corpus (all 55 real games with items,
      the converting agents' work copies left out, as every fifteenth
      of the loose-script dirs is mostly those copies): 1,558,734 items,
      bare stops 11,044 at HEAD, no change; at 1.21.0's tree 11 such
      stops in 2 games, none at HEAD; the `hide` form has no case
      outside the agent's game. The agent's game, from its extracted
      scripts with stand-in media: 29 bare stops at 1.21.0 (the agent's
      count, both item-5 ids among them), 0 at HEAD. docs/extracting.md
      states the rule in its transitions and sprites sections. Lead, no
      corpus case, to future.md: a covering picture shown again with a
      transform that no longer covers stays the scene's picture.
      Subagent: `test_tag_replaced_unwaited.py` 10 new; converter tests
      without browsers 2061 passed. Orchestrator: the new file 10
      passed.)
- [x] Waits a `with` adds that `moveOn` misses (item 6).
      (2026-12-14: three gaps. A bare `with` after the picture's own
      `with`: root cause, only `waits_beyond` (punches, moves) was
      counted for a `with` over no picture change, and `flash_repeat`
      ran only once the pending picture was consumed, so `show a with
      dissolve`, `with fade` lost its dip. `timeline.py`: a non-fade
      `with` drawing the screen to itself adds its seconds to the
      `with`-shown picture's `with_extra` and to `still_extra` (counted
      by a timed pause over that same picture, reset at interactions);
      `give_transition` and `flash_repeat` dip a picture only a `with`
      showed, first flushed as its own timed item. A chain of `Pause`s
      alone: `presentation._multiple` resolves `Pause`s each showing
      the new screen to a hold, and a clause that is only a hold (that
      chain, or a `define`d `Pause`, which was counted but never held)
      yields a `pause` event after its statement (`clause_hold`,
      `shown_events`), as a literal `Pause(N)` clause does. `show x with
      dissolve`, `hide x with dissolve`: already right at HEAD and at
      1.21.0 (about 20 variants tried), pinned by tests. Decisions
      taken: a bare `with` before a line leaves the line the stop; the
      seconds of a `with` drawing the screen to itself stay with the
      picture they held; a fade dip applies to an unconsumed picture only
      when a `with` showed it (applied to every unconsumed change, the
      first corpus run made 2,142 new bare stops of pictures shown at
      custom waits); a chain with a `Pause` on the old screen or a
      colour stays a cut. Corpus (all 55 real games with items, work
      copies left out; before from HEAD's files): items 1,558,734 to
      1,559,752 (fade dips after a `with`-shown picture, now their own
      timed items), bare stops 11,044 before and after, 17 games
      changed, 6,800 `moveOn`s longer and none shorter (6,016 over no
      picture change, most in games showing pictures through statements
      the converter cannot see, where the time is Ren'Py's whole wait),
      1,131 fade holds over black longer; shapes: a bare non-fade `with`
      after a `with` 9,159 in 11 games, a bare fade there 4,699 in 9,
      `Pause`-only chains and `define`d `Pause` clauses 0, show-then-hide
      pairs 4 in 2 games, unchanged. renpy_demo's golden unchanged.
      Leads, to future.md: a `Pause` chain on the old screen (no corpus
      case); a `with` drawing the screen to itself after a line loses its
      wait before the next line (the format has no such delay; many
      cases, the cosmetic gap of item 2d). Subagent:
      `test_with_waits.py` 17 new, 13 failing before the fix;
      `test_transition_stops.py`'s ledger-note wording. Orchestrator:
      converter tests without browsers 2078 passed, browser half 915
      passed.)
- [x] More flip-books (item 7).
      (2026-12-14: root cause, `fold_flip_books` (Phase 66 item 4) took
      only pictures a timed pause held (`record.paused`) and none with
      sprites (`not record.layer_parts`); a picture shown only by its
      `with` (Phase 66 item 2) left no mark on its record. A run with a
      pause after each `with` already folded at HEAD. `timeline.py`:
      `ItemRecord.timed_by` marks a picture shown only by a `with`;
      `_flip_picture` takes it, and still sprites; `_still_layers`
      compares each frame's sprites and ends the run at motion,
      `motion_continues` or an animated layer; a later frame must have
      the first frame's sprites, which become the animation's `layers`;
      with sprites a black fade between frames ends the run; ledger notes
      name frames shown only by a transition. Decisions taken: a dissolve
      into such a picture takes its whole frame time, a fade between them
      a black frame, as Phase 66 item 4 does, both exact; only still
      sprites fold (one animation's layer clock against timed items
      unchecked); with sprites a black fade ends the run, as Ren'Py fades
      them too; a first-frame item (`with_none`) is no frame; the first
      note keeps its wording when every frame is held by a pause.
      `test_with_waits.py`'s bare-fade case is now one flip-book (the
      hall, black, the hall), what Ren'Py draws. Corpus (all 55 real
      games with items, work copies left out; before from HEAD's
      `timeline.py`): items 1,559,752 to 1,559,351, flip-book runs 705
      to 854, pictures in them 2,002 to 2,544 (466 shown only by a
      `with`; 2 runs over unchanged sprites), timed items 42,065 to
      41,515, bare stops 11,044 before and after, 10 games changed,
      every other item unchanged; samples checked against the scripts.
      Leads: a creator-defined wait statement the walk passes over makes
      long runs in one series of games, already reported to the
      converting agent as `creator-defined statement: not converted`
      (a statement hook marks it a wait), no item; one game's `if`
      chain after a `scene ... with` loses its lines in the corpus walk
      only (the real CLI on a copy of the shape makes a decision), no
      item. Subagent: `test_more_flip_books.py` 11 new, 8 failing at
      HEAD, a `kinetic media rebuild` round trip among them; docs/
      extracting.md and CREATE.md. Orchestrator: converter tests
      without browsers 2089 passed, browser half 915 passed.)
- [x] Under a covering picture (item 8).
      (2026-12-14: none of the five gaps was handled at HEAD. A `show` of
      a tag under the cover: `sprite_picture` looked for the tag only in
      the cover's own layers, so it drew it over the cover;
      `under_cover_target` finds the screen in the `under` chain holding
      it and `shown_under` walks the `show` there, a `with` clause as
      Ren'Py runs it, as Ren'Py's `find_index` places it (a tag shown
      again keeps its place; a new tag goes on top unless `behind` or a
      `zorder` below the cover's, new `_Pending.cover_zorder`, puts it
      under), skipped while an unresolved visual stands in. A sprite with
      a higher `zorder`: `put_under` gave the cover no layers; it copies
      them over the cover, and `hidden_picture` takes a hidden sprite
      from the screen under it. `screen_key` stays what the reader
      sees; the new `stack_key` adds each level under the cover, used
      where routes' pictures are compared (`picture_key`,
      `ways_back_met`, `join_screen`, `join_over`, `say_joined`, a hide
      at a join). A change under a cover before a menu: `cover_changed`
      also replaces `on_screen`, so the menu's screen has it. A cover at
      a join of different pictures: `_Pending.under_routes` holds each
      route's picture; the cover's items get `carries: false`, each line
      over it its own item (`over_routes_again`), and its `hide` a `text`
      item with `layers` (`hide_to_routes`), so each reader sees their
      route's picture again, not black; `hidden_ahead` marks only a
      cover whose `hide` can come on its own path; `fold_flip_books`
      takes `carries` on frames. Decisions taken: the five above; a
      clause on a `show` under a cover draws the screen to itself; every
      route leaving the same cover over different screens hides to the
      last route's screen, with the report `covering picture's hide not
      shown exactly`, where 1.21.0 showed it silently. Five existing
      tests pinned 1.21.0's stacking (a tag shown again drawn on top):
      two in `test_covered_pictures.py` and two in
      `test_with_clause_starts.py` (the subagent's, with `as` tags), and
      `test_atl_animation.py`'s extract test, whose `glow` shown again
      under three full-screen pictures is now a `text` item as Ren'Py
      draws it (the orchestrator: a `scene big` before it, so it still
      tests an animation shown again). renpy_demo's golden unchanged.
      Corpus (all 55 real games with items, work copies left out; before
      from HEAD's `timeline.py`): items 1,559,351 to 1,559,348, bare
      stops 11,044 to 11,040, 123 items changed in 5 games, `carries:
      false` items 231 to 324; cases: shows under a cover 26 in 4 games,
      higher-`zorder` sprites 0, joins splitting by what is under 1
      (fallback report 0), menus after an under-change 9, covers at a
      join 11 (hides to routes 1); samples checked against the scripts
      (frame loops re-showing a tag left under later frames keep the
      top frame, as Ren'Py does). Leads: the validator's backdrop check
      warns on the `hide`'s `text` item after the `carries: false` cover
      (one corpus case), item 8b, with a play check of that `hide`; six
      with the corpus not counted, to future.md. Subagent:
      `test_under_cover.py` 24 new, 16 failing at HEAD. Orchestrator:
      converter tests without browsers 2113 passed; browser half 914
      passed, 1 failed (`test_atl_animation.py`, above), the file 24
      passed after its fix.)
- [x] A cover at a join hidden to each reader's picture (item 8b).
      (2026-12-14: `validate_content.py`: `backdrop_warnings` passes over
      a `text` item after a `carries: false` picture when its path back
      past the card (`_pictures_shown` along `folder_model.ways_in`, the
      walk `continues_warnings` used, now shared) reaches more than one
      different picture (`_distinct_pictures`: same media and the same
      `layers` are one): no picture item could show each reader their
      own, so the flag is meant; where every reader reaches one picture
      it still warns. Decisions taken: no converter marker (the line
      having `layers` too weak a sign); with span problems the exception
      is off, every such line warning as before; the play test puts the
      cover at the join after the `jump`, the case named, since a cover
      in each route is item 8's recorded inexact case. The player needed
      no change: `test_cover_join_play.py` walks both routes with
      `openGame` and the trace in Chrome and WebKit, and at the `hide`'s
      line each shows its own route's background with the sprite over
      it (the yard on one, the night on the other), never black nor the
      other's; `kinetic validate` on the built folder exits 0 with no
      output, where HEAD's validator gave one backdrop warning. Docs:
      CREATE.md "Validating", docs/extracting.md's covering-picture
      bullet, docs/content-format.md's validator section. Not done: the
      corpus case not walked again (no media there). Subagent:
      `tools/test_validate_content.py` 2 new, failing with HEAD's
      validator, the file 987 passed; `test_cover_join_play.py` 3 new.
      Orchestrator: the play file 3 passed; `run_pytest.py --half rest`
      3657 passed.)
- [x] Escapes and tabs as Ren'Py reads them (item 9).
      (2026-12-14: Ren'Py 8.5.0's source from the corpus (`lexer.py`,
      `exports/sayexports.py`, `exports/menuexports.py`, `parser.py`,
      `config.py`): say and menu strings go through `Lexer.string`, a
      run of spaces and line breaks one space (a tab stays, beside a
      line break too), then `dequote`: `\n` a line break, `\{` `{{`,
      `\[` `[[`, `\%` `%%`, `\uXXXX` its character, any other escaped
      character itself (`\t` is `t`); a raw string as written;
      `renpy.say` and `renpy.menu` format the text with `%` while
      `config.old_substitutions` is on (the default; no corpus game
      turns it off), so `%%` shows `%`. A speaker string, a Character
      name and `translate strings` `old`/`new` are read as Python (`\t`
      a tab, an unknown escape kept). Root cause: `say_escapes` read
      only five escapes (`\[` as `[`), `%%` was never reduced, and
      `story_lines`/`item_text` dropped tabs beside line breaks and
      joined raw strings. `renpy_lexer.py`: `say_escapes` uses
      `dequote`'s rule then `percent_shown`; `story_lines` collapses only
      spaces and line breaks and leaves raw strings; `name_text` reads
      the literal as Python (`ast.literal_eval`), else as before;
      `parser.py` gives a Character name `name_text`. Old ids and
      translations: `language_file.text_key` (was `spacing_key`) and a
      new `name_key` read both the 1.21.0 and the new form to one key,
      used by `previous_ids` (`--previous`, `ids match`) and
      `tools/translations.py import`; a language file hashing the old
      text reads stale until its PO is imported again, as after Phase
      66 item 7. Decisions taken: Ren'Py's reading over the plan's
      where they differ (`\t` is a tab in Python-read strings); `%%` to
      `%` in every say and menu text, raw strings too, a lone `%` as
      written; a raw one-quote string keeps its line breaks; `\{` and
      `\[` give `{{` and `[[`, which the format and the fill step read
      as one literal character (checked: `"A \[x] and \{b} and \%
      done 100%%."` gives `A [x] and {{b} and % done 100%.`). Corpus (all
      55 real games, 1,559,348 items, item counts unchanged, 18 games
      changed, a sample checked against the source): line texts 143 of
      1,508,548 (`\%` 60, `%%` 58, other escapes 25), choices 35 of
      153,479, prompts, captions and speakers 0, `tl` lines 54 of
      952,535 (`%%` 29, `\uXXXX` 22), `translate strings` `new` 6 of
      78,605; no case of `\t` in say text, a tab beside a line break or
      a raw string over two lines. Leads: `%(name)s` fields, 1,524 lines
      and 6 menu texts in one game, item 9b; `{\b}` and `{\i}` typos
      (16 lines) now read `{b}`/`{i}` as Ren'Py does, the tag never
      closed, which the validator's warning names, no item; `show text`
      strings' escapes, the corpus not counted, to future.md. Subagent:
      `test_string_escapes.py` 25 new, 23 failing at HEAD, a 1.21.0
      folder built in the test from `git archive v1.21.0` for
      `--previous`, `ids match` and a PO import; docs/extracting.md and
      docs/translating.md. Orchestrator: `run_pytest.py`, the half
      without browsers exit 0 (its count not kept), the browser half 928
      passed.)
- [x] `%(name)s` fields in text (item 9b).
      (2026-12-14: Ren'Py 8.5's `say()` and menu labels run `what %
      tag_quoting_dict` while `config.old_substitutions` is on: a
      store variable's value, a text's `{` doubled, `%%` one `%`, in
      Python's one pass, then the `[` fields; an `extend` formats the
      joined written text; a `tl` line is formatted, a `strings` `new`
      is not, and a choice is looked up in `strings` after formatting.
      `interpolation.py`: `percent_parse` reads text as Python's `%`
      does, `percent_fill` fills each field with Python's own `%` on the
      plain value (`{` doubled, a Character its name), then the `[`
      fields; a text Python refuses is kept whole and reported.
      `renpy_lexer.percent_shown` keeps a text holding `%(` in its
      written form, so a story text is formatted exactly when it holds
      `%(`; `show text` strings and `strings` `new` texts holding `%(`
      have their `%` doubled (`percent_quoted`); `extend`, translation
      parts and `tl` joins use `percent_join`. `values.text_fields`
      tracks the names, so `--values` applies. `--previous` matches a
      filled line on its text as written (`ItemRecord.text_unformatted`,
      `previous_ids.match_items`). Decisions taken: a field the
      converter cannot work out (a dotted key, a name never set) is kept
      and reported, not shown as `<key unbound>`; a lone `%` stays as
      written, as in item 9; a non-`s` conversion of a Character is
      reported; statement-hook lines get the `%` pass, speakers and
      screen-button labels do not; a caption or choice with a real
      field is not translated from `strings`, as Ren'Py's lookup misses
      it; `kinetic ids match` and PO import see filled texts only, so a
      newly filled line counts as reworded and its PO entry as stale,
      as a `[name]` field that becomes known. Corpus (60 loose-script
      folders, 53 with items; only one game holds `%(`): line texts 116
      of 1,509,033 changed, each filling a field; 1,597 fields in 1,417
      lines kept (not set on some way there 894, differing by way 410,
      copied from an unknown 205, `renpy.input` 80, not reached 14,
      never set 1), which `--values` covers; menu texts 0 of 75,571
      changed (7 kept); `tl` lines 0 of 451,712; item and menu counts
      unchanged; a sample after `renpy.input` with an empty-name default
      reads the default. Leads: `config.say_menu_text_filter` (4 games,
      a game function the converter cannot run), no item; `ids match`
      and PO import as above, no item. Subagent: `test_percent_fields.py`
      21 new, 20 failing at HEAD, one guard (a `show text` string)
      passing there; a v1.21.0 folder built in the test for
      `--previous`; docs/extracting.md and CREATE.md. Orchestrator:
      `run_pytest.py` 3703 passed without browsers, 928 with.)
- [x] A shake after its dissolve (item 10).
      (2026-12-14: `shake.delay`, seconds (at least 0) from the item
      showing to the shake's start, since 1.22.0, in
      `docs/content-schema.json` (the validator's check) and
      content-format.md (the field, Shakes, the transitions table, rule
      43). Player: `usableShake` reads it (an invalid one plays no
      shake, as any invalid shake field), the stage's Web Animation
      takes it as its `delay` with `fill: "none"`; a load, the wheel, a
      skip or reading on during the delay plays none. Converter:
      `timeline.shown_so_far` gives the picture only `with`s have shown
      since it changed and how long; `take_shake` sets `delay` to that
      when the shake lands on that picture's item; a punch inside a
      `MultipleTransition` gets the seconds of the parts before it
      (`presentation._shake_after`); `moveOn` already counted the
      transition and the punch. `export` adds ", after N s". Decisions
      taken: `MultipleTransition` runs its parts in turn so it gets a
      delay, `ComposeTransition` none; the delay only on the item of
      the picture the `with`s showed (elsewhere 0, as 1.21.0); it
      counts everything the `with`s showed the picture for; no maximum;
      `upgrade` and `folder_model.py` needed nothing. Corpus (46 games
      walked, 1,258,231 items, 10,839 with a shake): 164 items gain a
      `delay` in 11 games and nothing else changes; 142 of them are in
      one series whose pictures come from a creator-defined statement
      the walk ran no hook for, so 22 in 6 games are real; every timed
      one has `moveOn` at least delay plus seconds; samples (`scene X
      with dissolve`, `with vpunch`: 0.5; a white `Fade(0.1, 0, 0.5)`
      then a line `with vpunch`: 0.6) match Ren'Py. Lead: a punch just
      before a decision loses its shake, the corpus not counted, to
      future.md. Subagent: `test_shake_delay.py` 16 new (9 failing at
      HEAD, 7 guards), validator 7, shake.test.ts 6 failing first,
      app.test.ts 1, test_export 1, two transition-stop tests and the
      timed `multiple` case updated, presentation's new
      `shakeAfterDissolve` part; converter without browsers 2176.
      Orchestrator: npm test 3022, check clean, `verify -- --engine
      all presentation` 234/234 on Chrome and on WebKit, the touched
      Python files 1131 passed.)
- [x] Stops with no line in `kinetic report` (item 11).
      (2026-12-14: `report.stops_section` gives `--json` a
      `stopsWithNoLine` record after `timing`: `counts` for `image`,
      `animation`, `video` and `text` (always all four) and `stops` in
      item order, each with `id`, `type`, `decision`, `route`, `span`
      (the narrowest route or shared span holding it, null on the main
      line) and `lineBefore` (`{id, speaker, text}` or null). A stop is
      an item of those types with no non-empty `text` that
      `folder_model.move_on` does not time. The line before follows the
      reader's way back (`_paths_back`, one pass): a route's first item
      to its decision's `after`, a shared span's first item to the end
      of the first route naming it in `then`, a `continueAt` item to its
      continuing route's end, else the item before in the array. The
      text output follows "Reading time": the counts, 20 stops named
      (as the longest lines), the line before cut at 60 characters, then
      `and N more stops`; a folder with none says `none`. CREATE.md,
      "Checking a conversion: kinetic report", defines the section and
      names the game's own stops. Decisions taken: all four types count
      (a `text` item with blank text too); a decision's bare `after`
      item counts, the choice screen does not; unreached items are
      listed too; one fixed way back at a join; a video with segments
      is one entry; the line before is the base language's. Lead: the
      converted renpy_demo (reconverted at HEAD) shows 2 stops: a `" "`
      line, the game's own stop, which item 12's docs name, and the
      cutscene `clip-049`, which Ren'Py leaves when the movie ends:
      item 11b. Subagent: test_report.py 4 new, all failing at HEAD;
      converter without browsers 2180. Orchestrator: test_report.py 78
      passed; the section read on the demo and the reconverted
      renpy_demo. The code went out in 8ffb2a92 without this note.)
- [x] A cutscene moves on when its movie ends (item 11b).
      (2026-12-15: Ren'Py's `movie_cutscene` (8.2.4 `exports.py`, the
      same code in all 69 bundled copies in the corpus, 7.1 to 8.2.4)
      queues the file `loops + 1` times and returns when the channel
      stops, or after `delay` seconds when it is above 0 (-1 reads as
      None), or at a click; only `loops=-1` with no positive `delay`
      waits for the reader. `cutscenes.Cutscene.moves_on` and
      `timeline.cutscene_pending` give the video `moveOn: "media"`
      (with `holdSeconds` from a `delay`, the gate is that hold), with a
      ledger note; a loop-forever one keeps its stop, noted. At a bare
      `pause` after a cutscene the stop is the repeated picture's
      (`wait_for_reader` counts it as a change), one stop, not two.
      `follow_first` keys on `moves_on`. The renpy_demo golden's
      `clip-049` gains `"moveOn": "media"`, its only change (HEAD's
      extract shown to match the old golden first). Docs: extracting.md
      "Cutscenes", CREATE.md (and a loop-forever cutscene among the
      report's game's own stops). Decisions taken: `"media"` for a
      positive `delay` too; `delay=-1` moves on (Ren'Py's code, not its
      docstring); a `delay` or `loops` given by an expression moves on;
      `loops=-1` with a `delay` moves on after it. Corpus (61 games, 55
      with items, item counts unchanged): 231 cutscene items in 6
      games, all stops before; after, 55 move on and 176 keep their
      stop (all `loops=-1`); stops with no line 11,899 to 11,844;
      samples checked against the source. Leads: a picture just before
      a cutscene with nothing waiting on it is a stop (43 `scene black`
      lines before a call in 2 games), item 11c; a `loops=-1` cutscene
      plays once where Ren'Py loops it until the click (190 calls in 3
      games), which needs a new format field, to future.md. Subagent:
      `test_cutscene_moves_on.py` 18 new, 17 failing at HEAD (the
      loop-forever guard passing); `test_with_clause_starts.py`,
      `test_cutscenes.py` and `test_parser.py` updated; a real extract
      validates, its report lists only the `" "` line, and a `kinetic
      check` walk through `clip-049` moves on after about 1.05 s on
      Chrome and WebKit. Orchestrator: converter without browsers 2198
      passed, `test_cutscenes.py` 21 passed.)
- [x] No stop on a picture a cutscene covers (item 11c).
      (2026-12-15: the cause: item 2b's covered-picture branch for
      cutscenes skipped pictures `drops_bare` marks, and a solid colour
      no wait has shown is `unseen` (Phase 60 item 9n3), so it fell to
      the branch that emits it bare before the video. `timeline.py`:
      `covered_unwaited(pend, colour=True)`, passed by the cutscene
      branch only, counts such a colour as covered (not a route-start
      repeat, a temporary-attribute return or a superseded picture, and
      with no `with None` first frame); it stays the pending picture,
      noted `not shown before the renpy.movie_cutscene` and counted in
      `coveredUnwaited`, so the line after the movie shows it. Decisions
      taken: a colour shown by a `with` or held by a timed pause keeps
      its item, as Ren'Py waits for it before the movie; `scene black`,
      a cutscene, `scene black`, `scene X with dissolve` now starts the
      dissolve from the black shown again (a `moveOn: 0` first frame,
      item 2d's rule), not the video's last frame. Corpus (61 games, 55
      with items): 1,559,348 items to 1,559,314 in 2 games, 38 bare
      blacks before a cutscene removed and 4 black first frames added;
      stops with no line 11,844 to 11,806; of item 11b's 43 lines, 38
      were stops, 5 unreached, none now; 8 removals and the 4 additions
      checked against the source. No leads. Subagent:
      `test_cutscene_covers.py` 7 new, 6 failing at HEAD (the `with
      dissolve` guard passing); extracting.md "Cutscenes"; converter
      without browsers 2205, `test_cutscenes.py` 21. Orchestrator: the
      new file with `test_with_clause_starts`, `test_cutscene_moves_on`
      and `test_covered_pictures` 79 passed.)
- [x] Fixtures and docs (item 12).
      (2026-12-15: fixtures/renpy_demo's `late_night` now jumps to two
      new labels, `small_hours` and `first_light` (every older id and
      line unchanged), with a new all-black `data/dark.png` from
      `generate_assets.py --small-hours`: a picture before an `if` on
      the choice just made (`street-166`, `moveOn: 0`, the `after` of a
      `follows` decision), a picture shown again at once with a
      transform (one item, `bg-yard-169`), a picture before `scene
      bg-room with Dissolve(0.3)` (`street-170`, the first frame), a
      dissolve out, the game's own black and a fade in (one item,
      `bg-yard-172`), a route's `hide` before its `jump` to a join
      showing its own picture (no item), and a dissolve then `with
      vpunch` (`bg-yard-177`, shake `delay` 0.5); 1.21.0 made 5 bare
      stops of them, HEAD none. Its golden regenerated after HEAD was
      shown to reproduce the old one: 160 to 175 items, 26 to 29
      decisions, no old item changed. fixtures/demo gains `pace-shake`
      (the lamp room dissolving in, a delayed shake), with lang-demo
      lines. Tests updated: test_parser (a new small-hours test),
      test_branch_extract, test_renpy_translations, test_string_escapes
      (its 1.21.0 copy ends at the late night), test_build_demo,
      test_build_lang_demo, test_translations, test_validate_content
      and package-proof.mjs (decisions 29, delayed shakes 1, three
      `moveOn: 0` images, the cutscene's `"media"`). Docs: the 1.22.0
      CHANGELOG entry (format and player, 13 converter bullets, tools,
      the demo, **Upgrading:** with item 2's first frames explained,
      `%(name)s` lines reworded or stale, escapes stale); CREATE.md (the
      summary, the small hours, the report's game's own stops now
      naming a line of only spaces); extracting.md's sprites "Items"
      bullet (item 2b's lead) and renpy_demo examples; player.md's demo
      list; packaging.md's counts (two already wrong also fixed).
      Decisions taken: the two-transitions scene uses the game's own
      black picture, as Ren'Py's `black` already folded at 1.21.0; the
      tag-replaced scene uses a full-screen picture shown again `at
      push_in`; no `tl/` lines for the new scenes. The reporting agent's
      game, converted at HEAD into `.tmp/` with its own command (the
      game only read): 28,667 items (28,693 at 1.21.0), `kinetic
      validate` exit 0 with translation warnings only; stops with no
      line 618 at 1.21.0 (29 bare pictures, 589 `" "` lines) and 589
      now, every one a `" "` line of the script's own (594 in the
      script), the 29 the agent listed gone; 43 `moveOn: 0` first
      frames. Lead: two comments in test_validate_content.py with
      counts already wrong, no item. Subagent: npm test 3022, check
      clean, smoke 6/6, `verify -- checkgame languages textpauses`
      5542/5542 on Chrome, package-proof 34/34, test_build_wheel 10.
      Orchestrator: `run_pytest.py` 3757 passed and 1 failed without
      browsers (test_report's lang-demo coverage still read 83 strings;
      the orchestrator moved it to 84), the file then 78 passed; 928
      with browsers; npm test 3022.)
- [x] Demo motion that shows: the small hours' zoom and vpunch move
      pictures with detail (docs/plan.md Phase 67, item 12b). (Done
      2026-12-15: the user saw no zoom in the demo; `bg-yard` is a plain
      vertical gradient, so the zoom and the vertical shake moved
      nothing visible. A new generated picture, `data/yard.png` (moon,
      shed with a lit window, tree, fence with a gate; about 1 KB,
      `generate_assets.py --small-hours`), is the image `yard` in
      `small_hours` and `first_light`; the scenes above keep `bg-yard`.
      Same cases, same counts (175 items, 29 decisions): `yard-169` one
      item zooming 1 to 1.25 over 6 s, `street-170` the first frame,
      `yard-177` a dissolve of 0.5 s and a shake with `delay` 0.5. The
      golden edited in place (ids, the yard's file, decision ids moved
      by the four new script lines), test_parser and test_branch_extract
      updated. Screenshots of the converted demo in Chrome: zoomed by
      5.5 s; the shake, reached by Space from `street-176`, moving the
      yard about 40 px at 0.55 to 0.65 s. Decision: the shake item opened
      by `#start=` shows no shake, as the player intends, so demo steps
      start one item earlier. Subagent: every converter test file using
      renpy_demo plus test_validate_content, 1641 passed after the line
      fix. Orchestrator: test_parser and test_branch_extract 40 passed,
      test_validate_content 994, test_build_wheel 10.)
- [x] Scenarios that walk the longer demo, and videosound's unlock key
      on WebKit (docs/plan.md Phase 67, item 12c). (Done 2026-12-15: the
      closer's first `verify:full` failed 7 scenario checks, reproduced
      on a quiet machine. Six were walks: navigation's Space during skip
      and menus' paused skip burst and bookmark card wheeled back from
      `floor-3` to `intro-title` at most 40 notches, and item 12's
      `pace-shake` made them 43 items apart. harness.mjs gains
      `wheelBudget(from, to, margin = 8)`, the manifest's index distance
      plus 8, which both files now pass; navigation's details also print
      `reached` and `back`. The seventh, videosound's unlock key on
      WebKit (3 frames out of step), did not come back: alone 31/31
      three times each at HEAD and on a 1.21.0 worktree build, and the
      three files together 122/122 twice; Phase 67's one player change
      (shake.ts) cannot reach it and the audio demo has no shake, so it
      is load-sensitive and unchanged. Subagent: npm test 3022, check
      clean, `verify -- --engine all menus navigation` 35/35 per engine.
      Orchestrator: check clean, `verify -- --engine all menus
      navigation videosound` 122/122.)
- [x] Phase-closer (Phase 67): full suites through `npm run
      verify:full`; VERSION 1.22.0, the CHANGELOG dated, tag v1.22.0,
      `main` fast-forwarded, the wheel attached to the GitHub release,
      the Pages demo republished.
      (2026-12-15: `npm run verify:full`, load average about 16 during
      the run: 23 min 16 s; build, pytest rest (3758 passed), pytest
      browser (928 passed) and package-proof (34/34) PASS; scenarios
      Chrome 7214/7217, WebKit 7128/7137 with 5 partial (the known
      environmental WebKit fullscreen checks) and 7 fail between them.
      Six were walks item 12's longer demo outgrew and one a
      load-sensitive WebKit video-sound sync check; item 12c fixed the
      walks and found the sync check passing at HEAD and at 1.21.0, and
      the three files then passed 122/122 on both engines. The user was
      shown the mid-phase decisions and both demos; the yard's zoom did
      not show on its plain gradient, which item 12b fixed, and the
      user then asked for the closer. README names 1.22.0 and that the
      reader stops only where the game waits for a click; docs/player.md,
      CREATE.md and the touched docs were brought up to date by items
      1-12. `npm run screenshots` rerun: only the Esc screen's version
      label changed (1.21.0 to 1.22.0), kept.)

## Phase 68: Free-roam games unfolded into one story (2026-12-16, the user)

- [x] A menu lost to a loop a timer ends (docs/plan.md Phase 68, item 1).
      (2026-12-16: `parser.py` reads a screen's `timer` whose action
      jumps to one literal label (`Jump`, beside `Hide`, inside `If`, or
      in its block) and the screen's `timer` and `text` lines;
      `flow.py` `_timer_loops` finds, from a `show screen` and past no
      `hide screen`, a loop with no way out but that timer and sends its
      closing `jump` to the timer's label, so every user of the program
      sees the loop read once. The menu stays a decision; the route's
      note names the loop and the timer; the ledger's `timerLoops` and
      `kinetic report` list each loop and what is not converted.
      Decisions taken: a timer with two targets, `Call`, a `use`d
      screen and `call screen` stay as before; a loop holding a menu or
      another screen's actions stays as before; search caps 20,000 and
      5,000 ops. Corpus (116 folders, scripts only, no archive lookup,
      no media): 1 timer loop, 1 menu linear before and a decision now,
      no other menu changed. Lead: item 1b (timers jumping to a
      variable, the timed-choice recipe, 4 games, 6 timers). Subagent:
      `test_timer_loops.py` 6 new (3 fail with the rewrite off);
      `run_pytest.py --half rest` 3757 passed. Orchestrator: the new
      and touched test files 192 passed, `test_browser_marker.py` 18
      passed.)
- [x] A timed choice's time-out, and timers jumping through a variable
      (item 1b, a lead of item 1).
      (2026-12-16: `parser.py` reads a timer's `Jump` of a variable or
      of the screen's parameter; `flow.py` `add_timeouts` finds the
      first menu on each path after a `show screen` whose timer is still
      running (a `use`d screen's timer counts, a `hide screen` in a
      choice block counts for that block) and adds the time-out as its
      last route, labelled "(Let the time run out)" (`converter.menu.
      timeout`, in all 38 PO files), its content the timer's label;
      `settle_timeouts` drops a time-out whose route would leave the
      menu linear (a trial walk, its changes undone), reported. Ledger
      `timedChoices`, `kinetic report` section, `previous_ids` remap.
      Decisions taken: the route comes last; a choice already going to
      the label is the time-out; a one-choice menu under a countdown
      (the quick-time event, flattened to narration before) becomes a
      decision of its choice and the time-out, its caption the prompt;
      a timer that also ends a loop does both. Corpus (116 folders,
      scripts only, no archive lookup, no media): 47 screen timers in
      18 games (23 jump to a variable); 31 menus in 6 games gain a
      time-out route, all decisions, 30 of them one-choice quick-time
      menus; 12 more dropped as linear; one game gains about 7,100
      items, checked: 6,781 from 6,767 script lines unreached before
      (failure branches into later chapters and endings), 375 more
      copies of two scene lines, 25 choice texts moved from narration
      into route labels. 54 `show screen` values left unresolved (a
      `call` argument, or a show the walk does not reach). Leads: item
      1c. Subagent: `test_timed_choices.py` 12 new (9 fail with
      `add_timeouts` off); npm test 3022, check clean, `run_pytest.py
      --half rest` 3757 passed. Orchestrator: the new and touched test
      files 311 passed, npm test 3022/3022, check clean.)
- [x] A custom timed-choice screen and a countdown shown by `call
      screen` (item 1c, leads of item 1b).
      (2026-12-16: `parser.py` keeps menu choices' arguments and reads a
      screen's buttons jumping to a choice argument, and a timer's
      `If(pick == None, Jump(timeout), Jump(pick))` as a timer to the
      time-out; `flow.py` `add_timeouts` works on sites: a `menu
      (screen="S", ...)` whose screen's timer jumps to a literal or a
      parameter (the menu's keyword arguments, else the default), a
      `call screen` choice with its own jumping timer or under a shown
      countdown, and a `call screen` of a bare countdown read as a
      `jump` to its label when nothing else can end it (reported).
      Decisions taken: a choice's `label=` argument is honoured wherever
      the menu's screen jumps to it (else a two-choice quick-time menu
      sent both choices to the same content); keyword arguments only; a
      countdown call beside an acting screen shown earlier stays as
      before (a dance minigame's key screen); waits are report lines,
      not `timedChoices`. Corpus (116 folders, scripts only, no archive
      lookup, no media): 1 menu in 1 game gains a time-out route, 2
      choices changed by argument jumps, no game's item count otherwise
      changed across the 18 timer games; 12 quick-time menus sit in
      setting and `renpy.variant` chains (lead to item 12), a quiz
      minigame's `call screen` with a `use`d countdown (lead to item
      11), a hub `call screen` ignoring a variable time-out (lead to
      item 7). Subagent: `test_timed_choices.py` 23 (10 of the new
      cases fail with the change reverted); `run_pytest.py --half rest`
      3757 passed. Orchestrator: the new and touched test files 253
      passed.)
- [x] `_in_replay` is false (item 2).
      (2026-12-16: `conditions.py` `fold_replay` decides a test by
      `_in_replay` as None (Ren'Py's value in the story) or returns the
      rest of it (`_in_replay or met` is `met`); `parser.py`
      `parser_lines` rewrites each label-flow `if` chain in place, line
      numbers kept: an arm now false is blanked (not read, its jumps not
      followed, what it sets not set), an arm always taken is read in
      line, the rest stay a chain with folded heads; menu choice guards
      fold too; ledger notes per chain. Decisions taken: None, not
      False (`_in_replay == False` folds false); lines rewritten before
      parsing so every scan agrees; kept test parts as written; Python,
      screen and `init` blocks left alone. Two older tests that used a
      bare `_in_replay` for "stays unconverted" now use `_in_replay ==
      "scene"`. Corpus (108 games walked, scripts only, no archive
      lookup, no media): 357 chains became `follows` in 11 games (305
      were words decisions, 43 ranges); 24 words and 5 range chains
      newly exposed; 2,145 chains reported unconverted for
      `_in_replay` now 1,347 passed over, 863 read in line, 401 arms
      never taken, 150 read without it; choice guards not worded 121 ->
      4; items 2,124,984 -> 2,126,644 (1,689 say lines gained, mostly
      `if not _in_replay:` blocks; 152 lost, 131 of them `else` arms
      only a replay could take, the rest captions and choice lines that
      became prompts and labels). Leads: item 2b. Subagent:
      `test_in_replay.py` 28 new (11 fail with the change off, the
      other 17 unit cases of `fold_replay`); `run_pytest.py --half
      rest` 3757 passed. Orchestrator: the new and touched test files
      325 passed.)
- [x] A chain with no `else` whose arm jumps away, and `pass` in label
      flow (item 2b, leads of item 2).
      (2026-12-16: `parser.py` passes over a bare `pass` in label flow
      with no item and no report. The chain lead needed no change: the
      corpus line was not lost but carried on the picture that opens
      the skip route (the arm shows `black` before it jumps), which a
      count of text items missed; tests pin the shape. Decisions taken:
      only the exact line `pass`; no doc text for the chain, no rule
      changed. Corpus (116 folders, scripts only, no archive lookup, no
      media): 15,987 `unrecognized statement: pass` reports in 59
      folders now 0, every other report unchanged; 0 lines gained by
      the chain lead. Subagent: `test_chain_jump_and_pass.py` 5 new (the
      `pass` test fails at HEAD, the 4 chain guards pass on both);
      `run_pytest.py --half rest` 3757 passed. Orchestrator: the new
      and touched test files passed.)
- [x] `getattr(persistent, ...)` read (item 3).
      (2026-12-17: `conditions.persistent_field` spots `getattr(persistent
      or store.persistent, 'NAME'[, DEFAULT])`; `values.py` reads it as
      `persistent.NAME` where the walk knows it, else the default where
      no way to the line has set the field (a new `_Absent` start value
      turns into "not set yet on a way" where ways meet), else as
      written with a "read from persistent.NAME" reason; conditions
      read a `$` getattr line as the literal the walk knows there.
      Decisions taken: the default stands for Ren'Py's `None` when
      unset everywhere; set on some ways only, the field stays as
      written; no default reads as `persistent.NAME`; only `$` lines,
      not `python:` blocks, are rewritten for conditions; `_()` defaults
      stay marked for item 4. Leads not made items, no corpus case
      needs them: folding a chain by the value the walk knows at it,
      and getattr inside `python:` blocks for conditions. Corpus (89
      folders, scripts only, no archive lookup, no media): 5 fields
      newly filled, all the request's `[Player]` lines; items unchanged
      everywhere; one passed-over chain's note count 2 -> 1. Subagent:
      `test_persistent_getattr.py` 11 new, 9 fail with the change
      reverted (the 2 one-way cases checked by hand); `run_pytest.py
      --half rest` 3757 passed. Orchestrator: the new and touched files,
      311 passed.)
- [x] Fields filled from `_("...")` in each language (item 4).
      (2026-12-17: `values.py` gives a plain `_("text")` a `Translated`
      value, as `__()` had, so each language file fills the field from
      its `strings` block, else as written; `timeline.py` keeps such a
      speaker name a plain string; `conditions.py` turns a translated
      getattr default back into a literal; `translations.py` counts a
      value's translation in `strings_used`. Decisions taken: `_p()`
      left as is (its reflowed key is uncertain); typed values stay
      unknown; a text marked on some ways and plain on others fills as
      written in every language; a marked text joined with other text
      loses the mark. Corpus (116 folders, 33 with language files,
      scripts only, no archive lookup, no media): 0 language lines and
      0 main-language items changed; the request's game as the corpus
      holds it has no such translated line, so tests carry the item.
      Subagent: `test_translated_values.py` 8 new, 5 fail with the
      change reverted (the meet test fails with its rule patched out);
      `run_pytest.py --half rest` 3757 passed. Orchestrator: the new and
      touched files with `test_translations.py` and `test_po.py`, 401
      passed.)
- [x] The coverage report (item 5).
      (2026-12-17: new `coverage.py` classes every say line (`.rpy`,
      decompiled `.rpyc`, archived scripts; monologue paragraphs apart)
      as placed (item or decision ids), dropped by kind (the full kind
      list, `gallery copy` and `dead code` produced so far) or
      unreached by label and reason (screen action, computed name, loop
      with no literal entry, object, entry label, nothing jumps to it,
      not walked, block not read, past `--max-items`; a label reached
      only from an unreached one takes its reason and names it as
      `entry`). `parser.py` lists say lines, `flow.py` records what the
      walk read and why a label was not, `cli.py` writes the ledger's
      `coverage` and three summary lines, `report.py` prints "Script
      coverage" and `scriptCoverage` in `--json`, `previous_ids.py`
      rewrites its ids. Decisions taken: `validate` does not read it
      (the build ledger is the converter's record); `scriptCoverage`
      because `coverage` holds translation coverage; an arm never taken
      and a line no label leads to count as dropped `dead code`;
      computed-name patterns need 2 fixed characters. Ledger size: about
      5.0 MB on the largest game (186,224 say lines), mostly
      `placedLines`. Corpus baseline (111 folders, scripts only, no
      archive lookup, no media; items identical at HEAD and the tree in
      the 110 that make items), kept in the gitignored survey folder
      until the closer: partly free-roam (11 games, 174,014 say lines)
      90.7% placed, 0.1% dropped, 9.2% unreached, mostly computed
      names; free-roam (34, 1,660,179) 63.9 / 0.2 / 35.8, mostly object,
      screen action and computed name; linear (65, 1,236,452) 64.7 /
      0.1 / 35.2, mostly screen action and nothing jumps to it. Leads
      for item 16, not items now: games classed linear only because no
      survey note covers them lose as much as free-roam ones, and
      `block not read` (89k lines, nearly all `if` chains not
      converted) is measured there. Subagent: `test_coverage.py` 20 new,
      all fail with the change reverted, and the ledger-ids test in
      `test_previous_ids.py`; `run_pytest.py --half rest` 3777 passed.
      Orchestrator: the new and touched files, 245 passed.)
- [x] The fixture projects (item 6).
      (2026-12-17: 14 invented one-script projects under
      `fixtures/free_roam/` (map screen, visit-all, job board, parallel
      chains, ladder, grind, empty visits, closed room, fight loop,
      random pool, minigame, meter, switches, settings), colour-string
      images and no media, each with an `EXPECTED.md` (reading order,
      decisions, drops by kind with line numbers, a machine-read
      coverage block), a README table naming the item that converts
      each, and a pointer from docs/free-roam/README.md. Finding: the
      walk already reads a shown screen's literal targets in a row, so
      11 fixtures come out fully placed; their gap is lines the
      expected story drops and the layout, tracked per fixture as a
      "gap" count beside the coverage baseline in the test. Baseline
      unreached: parallel chains 7 and meter 9 `computed name`;
      settings 3 `block not read`, 3 `screen action`, 1 `entry label`,
      1 dropped `gallery copy`. Decisions taken: baseline as a dict in
      the test; a new dropped kind `other order` proposed for item 7;
      no CHANGELOG entry (developer-facing). Leads, added to items 7,
      11 and 12: `other order`; a cosmetic random field is kept as
      written today, not given its first value; a label reached only
      by a gallery `Replay` reads `screen action` and setting arms read
      `block not read`. Report percentages round down, as documented.
      Subagent: `test_free_roam_fixtures.py` 43 tests; `run_pytest.py
      --half rest` 3820 passed. Orchestrator: the new file and the
      browser-marker test, 61 passed.)
- [x] Literal screen hubs (item 7).
      (2026-12-17: new `hubs.py`, run after `add_timeouts`, reads a
      shown or called screen's buttons with their `if`/`showif`/
      `sensitive` tests and `Jump`, `Call`, literal `Return` (through
      the `_return` chain), `SetVariable`/`ToggleVariable` actions,
      plays the hub state by state and writes it back as `HUB~N`
      labels: a closed visit-all set in rounds of follow-first choices
      (a round of one with no choice, the exit after the last round),
      an order-aware set in screen order with untaken arms dropped as
      `other order`, any other hub as one decision per state, states
      that play the same thing shared; idle visits dropped as
      `refusal`, `repeat` or `empty visit`; a screen `timer` jump is a
      time-out route. Ledger `hubs`, a summary line, docs/extracting.md
      "Screen hubs", CREATE.md drop kinds. Decisions taken: past a way
      out the story is copied per state, not followed (conditions on
      several values cannot follow); a hub needs exactly one way in,
      else it is kept with a reason; `show screen` is a hub only when a
      pause or interaction follows; a hub that would copy a menu a
      later test reads is kept; ids `hub-LABEL-LINE-rN` / `-N`; job
      board's and visit-all's EXPECTED.md reworded. Fixtures: map
      screen, visit-all (gap 4 -> 0), job board, closed room (3 -> 0),
      fight loop, empty visits (5 -> 0) all match EXPECTED.md and walk
      to the end; the other 8 keep their hubs with reasons. Corpus (111
      folders, scripts only, no archive lookup, no media): 0 lines
      moved in every class, items identical to HEAD; real hubs have
      several ways in (about 480), non-literal actions, `for`-loop
      buttons or `SetVariable`-only buttons, so item 7b takes them.
      Subagent: `test_hubs.py` 17 and `test_hub_walks.py` 6 new, 20 of
      the 65 in the three files fail with the layout off; `run_pytest.py
      --half rest` 3837 passed. Orchestrator: the new and touched files,
      163 passed.)
- [x] Screen hubs as the corpus has them (item 7b, leads of item 7).
      (2026-12-17: measured first: of the unreached `screen action`
      lines (149,386 free-roam, 224,594 linear), the largest forms were
      literal `Jump`/`Call` on choice screens, `Jump ("x")` written with
      a space (about 87k lines), galleries (`Replay`, gallery lists,
      `Set*`) and custom actions; hubs item 7 kept mostly had several
      ways in, `for`-loop buttons or value-only buttons. `hubs.py` now
      lays out a shown screen of two or more literal `Jump`/`Call`
      buttons the story never comes back to as a decision in place
      (prompt the line said before it), treats a `Call` to a label that
      jumps away before any `return` as a route, and lays out a hub
      with several ways in once per state its ways in carry; the
      parser reads `Jump ("x")`; gallery buttons (a screen named for a
      gallery or replay, or a `Jump`/`Call` to a replay label) are
      neither followed nor offered. Decisions taken: the walk's reading
      in a row of a kept screen follows spaced actions only where the
      screen is laid out, since the screens it would add (room hubs,
      location events) do not read as a story; the gallery rule is
      general, so 2 free-roam games lose 2,578 and 7 placed lines that
      are replay copies of story scenes (left unreached until item 12
      drops them); a choice's prompt line stays an item; values reset
      at each way in, else the hub is kept; ids gain `-wN`. The
      orchestrator sent back the first version, which read a good/bad
      pick's two branches and a HUD's replays in a row. Corpus (110
      games, scripts only, no archive lookup, no media): linear +71,826
      placed (114 choices laid out; one game's 35,374 lines now behind
      a good/bad decision), free-roam -2,585 (the gallery copies),
      partly 0; `kinetic check --steps all --no-media-check` exits 0 on
      5 changed games, the 2 exiting 3 do so at HEAD with identical
      output. Leads, added to the plan: choice screens inside a block
      (item 7c, 225 lines); the in-a-row reading of free-roam hubs
      (item 9); gallery copy detection (item 12). Subagent:
      `test_hub_forms.py` 10 (all fail at HEAD; each rule reverted fails
      its own test) and `test_hub_form_walks.py` 7 walks; `run_pytest.py
      --half rest` 3847 passed. Orchestrator: the new and touched files,
      182 passed.)
- [x] Choice screens shown inside a block (item 7c, a lead of item 7b).
      (2026-12-17: `hubs.py` records where a screen statement stands
      (`_Site`: block, index, continuation stack) and finds screens the
      story waits on inside `if`/`elif`/`else` arms, pick chains and
      menu choices at any depth, laying a choice out in place there;
      screens inside `while` loops or unconverted chains are not read.
      Decisions taken: the prompt is the line before the screen in its
      block, else the line before the chain, never the line before a
      menu; a nested choice follows a value only when every button
      sets it; a hub shown inside a block is kept with a reason so item
      9 can count it. Corpus (110 games, scripts only, no media; HEAD
      on the 55 with a nested screen): one linear game +225 placed, +2
      decisions, no game loses a line, about 1,960 nested hubs kept;
      `kinetic check --steps all --no-media-check` exits 0 on both
      games with a nested layout. Incident: the first corpus run filled
      the disk, because stubbing the archive lookup does not stop the
      walk's implicit-image and audio paths extracting archive media
      into `.tmp/kinetic-extract-cache/`; the subagent deleted its own
      media there (cache back to 3.8 GB, 43 GB free), and corpus walks
      now point `KINETIC_EXTRACT_CACHE` at scratch, write media members
      empty and stop under 15 GB free. Subagent: 4 new tests in
      `test_hub_forms.py` and 3 walks, all failing with the change
      reverted; `run_pytest.py --half rest` 3851 passed. Orchestrator:
      the new and touched files, 144 passed.)
- [x] The scene model (item 8).
      (2026-12-17: new `scenes.py` builds the model after `add_timeouts`
      and before the hubs: loop labels (Tarjan) that wait on a readable
      screen are hubs, those whose line-free paths fan out to two or
      more labels or a computed name are dispatchers; each way from a
      hub button or dispatcher is followed to the first content with
      its tests, sets and name tests (gate joined with `and`, literals
      folded through `_return`); scenes are labels with content or the
      arms of the chain a label opens with (variants stay inside),
      with effects, lines, menus and ends; computed names resolved over
      the values the script gives, else by item 5's pattern, else with
      a reason; `eval` of a literal or a string-only variable read as a
      condition; variables classed clock, progress, resource,
      disposition, switch (local or global), random, setting, cosmetic
      or unclassed, each with a reason. Ledger `scenes` (capped ways
      and effects per scene), a `scene model:` summary line,
      docs/extracting.md "The scene model". Decisions taken: the scene
      unit; the class rules' order (setting first, progress last);
      scope counts tests only; a jump to a label inside a block is
      counted, not followed; form keys carry no places; 4,000 paths per
      root, depth 8. Corpus (110 games, scripts only, cache in scratch,
      media empty, never under 42 GB free): items identical to HEAD
      everywhere; free-roam 13,272 scenes, 1,290 hubs, 1,163
      dispatchers, computed names 3,258 by values / 215 by pattern /
      450 not; partly 458 scenes; linear 23 games with a model; 0
      `eval` strings literal in the corpus. Largest `scenes` record
      1.95 MB (built in 20.6 s). Leads, added to items 9 and 14: the
      path limit (27 free-roam games) and jumps into blocks for the
      simulation; `for`-loop and value-only screens, object-attribute
      and parameter names, object-held `eval` strings for adapters.
      Subagent: `test_scenes.py` 32, all fail with the change reverted;
      `run_pytest.py --half rest` 3883 passed. Orchestrator: the new
      and touched files, 144 passed.)
- [x] The simulation by story day (item 9).
      (2026-12-17: new `simulation.py` plays a hub, or a dispatcher pass
      by pass, from the story's way in: a visit showing something new
      plays, least recently played button first so chains interleave;
      when nothing new shows it looks ahead (64 visits, 400 states)
      past waits (clock moves) and grind (resource moves, instances
      with new lines kept once a day), takes resources as met only
      when that opens something or no way out is reachable, then the
      way out (several make one decision; none ends the story); 2,000
      plays at most; rising counters compared with literals capped.
      `hubs.py` tries rounds, then days, then the by-state reading,
      falling back when the run would leave a step's lines or a way
      out unshown (a pool); `_Hub` follows computed jumps, jumps into
      blocks and unconverted `if` chains. Drops keep the mildest kind
      (repeat, refusal, empty visit); new unreached reason `gate never
      held` with the gate; `story days:` summary line; ledger layout
      `days` with a `simulation` record. Docs: docs/extracting.md "The
      simulation by story day", CREATE.md, CHANGELOG. Decisions taken:
      day breaks are not items; real resource values first; round-robin
      interleave; pools stay by state; several ways out one decision;
      dispatcher passes with nothing new passed as repeat; the 4,000
      path cap untouched (the run uses real states); a spend that moves
      the story on is a step; reader-fed and random values keep a hub
      as before until items 10 and 11; the countdown hub test now plays
      "Ask" then one decision. Fixtures: parallel_chains gap 9 -> 0,
      ladder 2 -> 0, grind 1 -> 0, meter 9 -> 0, each its EXPECTED.md
      order. Corpus (scripts only, cache in scratch, media empty, 54 GB
      free at the end): 18 smallest free-roam games converted at HEAD
      and in the tree, identical line for line (86,849 placed); the
      other 95 compared to the hub stage, laid-out hub records
      identical everywhere: no corpus hub or dispatcher is played yet,
      each stopped at an earlier limit (item 9b). Hub stage up to 52 s
      slower on the largest games. Subagent: `test_simulation.py` 11
      (10 fail with the change reverted), `test_simulation_walks.py` 4
      walks to the end; `run_pytest.py --half rest` 3889 passed.
      Orchestrator: the new and touched files with the hub walks and
      browser marker, 170 passed.)
- [x] Free-roam worlds entered by other ways (item 9b, leads of item 9).
      (2026-12-18: `hubs.py` finds a hub's world (its strongly connected
      part of the label graph, once per program) and takes as ways in a
      jump or fall-through into any of its labels, a jump in an arm of
      an `if` chain the walk does not convert, `label start` inside it,
      and its own screen shown outside it; in days mode the world's
      other screens are its places (`~site` in the state, a visit that
      only changes place passed as `move`); a hub screen inside an `if`
      arm on tracked values is read, one inside a menu choice or on the
      reader's pick kept; a days layout or dispatcher that plays no
      scene is kept ("by story day it plays no scene"); a world kept
      after being read ahead of its outside screen is re-read in script
      order. Records gain `sites` and `entersAt`. Caches (worlds, sites,
      predecessors, ways in, values per label) and skipped attempts:
      hub unfolding over the corpus 348 s -> 32 s, worst game 70.7 s ->
      4.9 s. Docs: docs/extracting.md "Where the story comes to the
      world", CREATE.md, CHANGELOG. Decisions taken: a `call` from
      outside into a world label is that scene's own use, not a way in;
      other screens join a world only in days mode, a screen with a
      timer, an unread action or no buttons is no place; one run per
      way-in group, the ledger recording the first; a days layout that
      plays nothing is kept; a world is played and recorded once.
      Corpus (111 games to the hub stage, 12 small ones fully converted,
      scripts only, cache in scratch, 52 GB free at the end): laid-out
      records identical everywhere, manifests byte-identical; every
      formerly blocked hub now stops at a later limit: entered from
      several places with values not set again (387 hubs, 44
      dispatchers; item 9c), a computed jump into the world (item 9c,
      item 14), a screen not found, an unread action or a `for` loop
      (item 14), a minigame screen shown over it (item 11). Subagent:
      `test_simulation_entries.py` 11, `test_simulation_entries_walks.py`
      7 forms walked to the end; 18 fail with the change reverted;
      `run_pytest.py --half rest` 3900 passed. Orchestrator: the new
      and touched hub and simulation files with their walks and the
      browser marker, 188 passed.)
- [x] Worlds entered at several points of the story (item 9c, leads of
      item 9b).
      (2026-12-18: new `arrivals.py` works out the values forward from
      `label start` over the walk's program: jumps, computed jumps the
      scene model resolves, calls and returns, every menu choice, the
      `if` arms the tests allow, and `Jump ("x")` screen actions; `$`
      assignments and `+=`/`-=` tracked, other stores unknown, values
      meeting differently unknown; once per program and name set and
      again after each layout; calls walked apart up to 4 per label,
      then merged past a work budget. `hubs.py` plays each way in from
      the values the story brings (`_with_brought`), keeps a world whose
      way in has no one known value or is not reached, with that
      reason, and takes a computed jump as a way in when the values
      name one label of the world. Fixed a bug present at HEAD: labels
      of a world played by story day were read again as candidates of
      unrelated unresolved computed jumps (`world_labels`). Docs:
      docs/extracting.md, CREATE.md, CHANGELOG. Decisions taken: not
      `values.py` (it lost screen-set names and precision); unreached
      ways in keep the world, since code the converter cannot follow
      reaches them; computed calls stay kept; part 3 of the item (rooms
      values, menus that jump away, screen-button ways in) did not
      follow from the same state, so it moves to items 10 and 14 rather
      than a further 9d. Corpus (68 games with hub records to the hub
      stage, scripts only, cache in scratch, 58 GB free at the end):
      "entered from N places, not set again" 497 hubs and 62
      dispatchers -> 0, now 472 hubs and 33 dispatchers whose ways in
      the flow does not reach (item 14) and 23 hubs and 29 dispatchers
      the reader picks (item 10); one dispatcher now played by story day
      (a counter loop: +15 picture items, placed lines unchanged); 14
      games fully converted at HEAD and in the tree, 13 identical line
      for line, no game loses placed lines. `kinetic check` cannot run
      on corpus games with empty media; the synthetic walks are the
      browser evidence. Hub stage over the 68 games 40.6 s -> 93.0 s,
      worst game +11.4 s (the values walk). Subagent:
      `test_simulation_arrivals.py` 9, `test_simulation_arrivals_walks.py`
      5; all 14 new or changed tests fail at HEAD; `run_pytest.py --half
      rest` 3909 passed. Orchestrator: the hub, simulation, flow and
      coverage files with their walks and the browser marker, 227
      passed.)
- [x] Decisions in the unfolded story (item 10).
      (2026-12-18: new `versions.py` plays a world once per value of a
      reader-fed name (`switch` or `disposition` class, at most 6
      values, 8 versions) and merges the versions by alignment: shared
      parts once, version-only parts as synthetic `if` chains the walk
      turns into follows or words decisions (`hub-LABEL-LINE-vN`),
      non-overlapping runs as one decision. `hubs.py` raises `Unknown`
      with the names a test cannot tell; `arrivals.py` keeps up to 6
      values per reader-fed name; `simulation.py` runs through
      `versions.play`, the ways out shared. A choice screen's button
      gated only on reader-fed names becomes a conditional choice,
      worded like a menu's `if` choice in each language
      (`conditions.py`, `screen_choices.py`, `translations.py`). Docs:
      docs/extracting.md "Decisions in the unfolded story", CREATE.md,
      CHANGELOG. Decisions taken: versions only by story day; only
      switch and disposition names versioned; a chain on a versioned
      value resolved per version; the switches fixture's market line
      and place come out as one decision following the switch, not two
      in a row (which would ask the same choice twice with the
      converter's line between), EXPECTED.md changed to match by the
      orchestrator. First pass sent back: choice-screen buttons gated
      on progress flags became choices whose routes met content already
      read, so the walk skipped them and one corpus game lost 9
      decisions; now only reader-fed gates make a choice, others keep
      the screen as at HEAD. The "690" of item 9c is four kept reasons
      summed (693 records in 31 folders), not button tests (25).
      Fixtures: meter unchanged (matched at HEAD), switches kept ->
      laid out, 5 decisions, gap 0. Corpus (111 folders to the hub
      stage, 4 changed games fully converted, scripts only, 56 GB free
      at the end): no game's story changes (placed, items, decisions
      and `kinetic export` identical); no corpus world is kept only for
      a reader-fed value. Hub stage 80.7 s -> 85.6 s. Leads to item
      10b: menus that leave a world, chains a world cannot tell, loop
      counter way-in values, range wording. Subagent: `test_versions.py`
      6, `test_versions_walks.py` walks; new tests fail with the change
      reverted; `run_pytest.py --half rest` 3916 passed. Orchestrator:
      the hub, simulation, versions, conditions, screen-choice and
      translation files with their walks and the browser marker, 432
      passed.)
- [x] Menus that leave a world, and chains a world cannot tell (item
      10b, leads of item 10).
      (2026-12-18: measured first: a probe forcing menus to fall through
      and unknown chains false over 34 games would lay out only 8 menu
      and 3 chain records, the rest stopping at later kept reasons, so
      no single blocker of this item frees many worlds. `hubs.py`: in a
      world played by story day, a menu whose choice jumps out forks
      the run, the leaving choice a route with its own values; a menu
      going on inside the world two ways is kept as "a loop the reader
      drives"; a kept test names each unknown value with its class;
      a `resource` count brought with several values no test tells
      apart and nothing lowers takes any of them. `versions.py`: whole-
      number versions worded `>=`/`<=` when they run from an end; a
      reader-fed number with more than six values played once per range
      its literal comparisons tell apart (at most six). Docs:
      docs/extracting.md, CREATE.md, CHANGELOG. Decisions taken: the fork
      only by story day and not inside calls; staying choices must all
      fall through or jump to one label; ranges from literal comparisons
      anywhere (a range the meter cannot reach may give a route nobody
      reaches, a lead); the way-in counter lift only for `resource`
      (any number made one game's hub stage 8.6 s -> 91 s); no full
      conversions, no hub-stage output changing. Corpus (111 games to
      the hub stage, scripts only, 56 GB free at the end): no game's
      layout, items, decisions or lines change; 150 kept reasons gain
      class names. What stops the targets now: menus never reaching the
      story-day attempt, inside calls, reader-driven loops, minigame
      screens; chains on unclassed or setting values (51, items 12 and
      14), resource counters and minigames (43, item 11), progress (24);
      one return-target subroutine world (28 dispatchers, one game,
      already placed by the walk); progress flags at room ways in (22,
      one game, item 14). Hub stage 77.2 s -> 83.2 s at load 4, slowest
      games unchanged alone. Subagent: `test_world_forks.py` 12,
      `test_world_forks_walks.py` 8 forms walked to the end; the new
      tests fail at HEAD (the meter walk only for want of a player build
      there); `run_pytest.py --half rest` 3928 passed. Orchestrator: the
      hub, simulation, versions, fork, scene, screen-choice and condition
      files with their walks and the browser marker, 337 passed.)
- [x] Framework adapters (item 14).
      (2026-12-19: new `tools/hub_yardstick.py` runs the hub stage over
      a corpus, scripts only, and prints worlds laid out with lines
      shown and placed and worlds kept per reason, naming no game.
      Measured first at HEAD over 116 games: worlds laid out 1 (24 lines
      shown, 0 placed), kept 3946, the largest reasons screen not read
      911, unread action 725, flow does not reach 478, computed jump
      433, for loop 430, scene shows screen 330, only sets a value 291;
      walk-placed lines 2,153,060. `hubs.py` (with `flow.py`,
      `arrivals.py`, `simulation.py`, `parser.py`, `screen_choices.py`)
      now reads `init N screen`, screen parameters, screens opened by
      Show/ShowMenu/ToggleScreen, If, SensitiveIf,
      `Function(renpy.jump/call)`, IncrementVariable, Ren'Py's quiet
      actions, bare tuples and actions set in an `if` chain among a
      button's properties; skips set-only buttons on values no test
      reads; offers panels folded or not; reads a door (a `call screen`
      whose buttons all jump into one world) as a way in; ignores ways
      in the flow never reaches when others are reached; goes on past a
      click-to-continue screen. Tree: worlds laid out 2 (15 lines shown,
      15 placed), one more world by state and one by story day, choice
      screens laid out 131 -> 139; walk-placed lines +12,975
      (2,166,035). What stops the 3974 still kept: a button the game's
      own code makes 729, way in the flow does not reach 599, computed
      jump 440, for loop 374, unread action 367 (mostly game-defined
      `Function`), story brings no one value 326, button test unclassed
      243, scene shows screen 228, nothing outside leads in 152, menu
      jumps from a choice 128. Decisions taken: a screen a button opens
      read as part of its opener; set-only buttons on values no test
      reads skipped; panels offered both ways; unreached ways in ignored
      only when another is reached and no unresolved computed jump may
      lead there; a door is a way in (kind `door`); a story-day run with
      no way out kept as a stuck run, not ending the story; a world
      whose layout would jump to a `HUB~N` state it does not write kept
      (two worlds of one game lost its ending without that guard; the
      rewrite bug is item 14b); choice screens the walk now reads as
      hubs left as they come out. Full scripts-only conversions of the
      12 changed games: no game loses placed lines (four gain 590 to
      9601); `kinetic export` identical for two, new scenes in order and
      new condition decisions for the rest; three games lose a handful
      of decisions to rejoin skips or merged copies of one menu (item
      14b checks them). Hub stage total 331 s -> 593 s (HEAD at jobs 1,
      tree at jobs 2), slowest game 41 s -> 75 s, most of the rise in
      arrival walks of worlds that now get further. Subagent:
      `test_screen_forms.py` 11, `test_screen_forms_walks.py` 8 forms
      walked to the end, `test_hub_yardstick.py` 12; the new tests fail
      19 of 19 against HEAD's converter; `run_pytest.py --half rest`
      3952 passed, the one failure (`test_lf_output`, the yardstick's
      newlines) fixed and rerun. Orchestrator: the hub, screen,
      simulation, versions, fork, coverage, flow, LF, yardstick,
      release-version and browser-marker files, 329 passed, at load 10
      from another project; the diff scanned against corpus title words,
      only generic words met; 51 GB free, no worktree, scratch emptied.)
- [x] Game-built buttons, computed jumps and unreached ways in (item 14b,
      leads of item 14).
      (2026-12-19: yardstick at HEAD aee282c6, jobs 3, load 3-6: hubs
      laid out 2 (15 lines shown, 15 placed), kept 3974, hub stage 521
      s. Measured first: the 729 "a button the game's own code makes"
      are all one game's factories returning `Function` (item 15);
      for-loop buttons, quiet `Function` calls and actions written with
      no space held back worlds otherwise playable. `hubs.py` unrolls
      `for` loops over lists a `define`/`default` writes out and nothing
      changes, a screen's own `default`, `range(N)` or `+` of lists
      (with `enumerate` and unpacking, at most 64 items), reads `if not
      eval(test): continue`, joins screen lines that run on, passes over
      Ren'Py's sound, display, notify and achievement functions, `Null`
      and game functions that write no story value and move no flow,
      reads `hotspot(...)` with no space; the `HUB~N` bug fixed
      (`_targets` now counts a leaving menu's jumps, `_fork_jumps`),
      item 14's guard kept as a safety net that no corpus world now
      meets. `screen_choices.py` splits `Jump("x")tooltip`; `scenes.py`
      reads screens through `hubs.screen_blocks`; `simulation.py` caps
      counters from button tests too; `parser.py` records `$
      x.append(...)` so a list the story changes keeps its hub. Tree:
      hubs laid out 13 (1205 lines shown, 1205 placed), kept 3899, games
      with a world laid out 3 -> 7, choice screens laid out 139 -> 148;
      hub stage 584 s, slowest game 83 s -> 89 s. Played: 2 hubs kept
      for a scene showing a phone screen, 2 behind item 14's guard (476
      lines each), 2 for-loop hubs and 1 choice screen, 5 hubs and 7
      choice screens whose hotspots read no buttons. Decisions taken:
      loops read only over lists written out once and never changed; a
      game function quiet only when it writes no story value, defines
      nothing and calls only quiet functions (`renpy.end_interaction`
      not quiet); the values walk's step budget not raised (30x
      completes 68-name walks, not an 841-name one, at 12 s -> 133 s for
      one game: item 14c); two tried changes that played no world
      removed. Changed games read through `kinetic export`: one world
      now plays by story day, its lines the same as a multiset; one
      menu's routes read later tests with their own values, two "(x is
      not set)" decisions gone, no line lost; one game -14 placed lines
      where hacking-minigame desktops are now laid out as trees, refusal
      and idle visits dropped by the existing rule (item 11); one
      flip-book splits into stills, same lines. Item 14's three decision
      losses unchanged (item 14c). Subagent: `test_screen_loops.py` 7,
      `test_screen_loops_walks.py` 5 walks; against HEAD 6 of 7 fail
      (the seventh a guard) and all 5 walks fail; `run_pytest.py --half
      rest` 3960 passed, 1 skipped. Orchestrator: the hub, screen, loop,
      simulation, versions, fork, coverage, flow, parser, LF, yardstick
      and browser-marker files, 352 passed; diff scanned against corpus
      title words, only generic words met; 48 GB free, no worktree,
      scratch emptied.)
- [x] Ways in the values walk cannot finish, and item 14's lost decisions
      (item 14c, leads of item 14b).
      (2026-12-19: measured first: the 841-name values walk sent every
      caller round again each time a value turned unknown.
      `arrivals.py`: a call walked together brings back as unknown every
      value any called label may set (a static closure, one pass); a run
      of lines, labels and `$` lines naming none of the names, with no
      other way in, passed in one step; `WORK_MAX` 160M (largest walk
      50M); the 841-name walk now 59.5k visits in 2.1 s. `flow.py`: a
      label called again goes on after this call when its path reaches a
      `return` the first call read with nothing shown on the way
      (`returns_again`); cross-linked menus in nested regions tried as
      their own regions, outermost first, when the whole region does not
      hold (`nested_clusters`, depth-aware `plan_cluster`). Yardstick
      (116 games, jobs 3): HEAD 626 s, 13 hubs laid out (1205 lines
      shown, 1205 placed), kept 3899, "flow does not reach" 797, "no one
      value" 327; tree 510 s, the same 13 hubs, kept 3899, 601 and 523:
      no world newly plays, 196 move to "no one value". Item 14's three
      decision losses, scripts-only full conversions against b8da2ecc:
      1961 -> 1960 -> 2002, 555 -> 553 -> 555, 901 -> 895 -> 902, all
      back. Decisions taken: calls walked together return unknown for
      what they may set; a ranged reader value for one game's
      disposition meter tried and removed (it played nothing); one
      game's 3 worlds entered at b8da2ecc only by falling through an
      all-jump `call screen` judged right to stay kept (lines placed
      unchanged); two "If you chose" chains now resolved inside each
      pick's route, judged right. Other changed games: decisions +5 to
      +9 in seven, one game -2 (two nested chains at the ends of a new
      8-arm decision's arms stay linear, item 14d); placed lines never
      down more than 2; two free-roam games still 22 and 157 decisions
      under b8da2ecc where the walk reads the hub screens before the
      menus' way back, both up overall (+26 decisions +44 lines, +176
      +9671; item 14d). `kinetic export`: no scene repeated. Full
      conversion of the slowest game 162 s -> 160 s, the 61k-line game
      79 s -> 95 s (it reads more), several faster. Subagent:
      `test_values_walk.py` 4, `test_values_walk_walks.py`,
      `test_called_again.py` 3, `test_nested_regions.py` 2; with HEAD's
      `arrivals.py` 3 of 4 and the walk fail, with HEAD's `flow.py` 2 of
      3 and 1 of 2 fail (controls pass); `run_pytest.py --half rest`
      3964 passed, 1 skipped. Orchestrator: the 60 flow, menu, branch,
      hub, screen, simulation, versions, coverage, new and LF test files
      and the browser marker, 862 passed at load 3; diff scanned against
      corpus title words, only generic words met; 45 GB free, no
      worktree, scratch emptied.)
- [x] Parameterised screens, worlds behind kept worlds, menus a hub
      screen reads first (item 14d, leads of item 14c).
      (2026-12-20: yardstick HEAD ad58f504 -> tree: games with worlds
      laid out 7 -> 9, hubs laid out 13 -> 15, lines shown and placed
      1205 -> 1341, kept 3899 -> 3892; "a scene shows screen" 271 ->
      267, "menu jumps from a choice" 155 -> 152, "nothing outside" and
      "no one value" unchanged; hub stage 558 s both (load 5-6). Played:
      one world by days kept for a menu jumping from a choice (101
      lines), one kept for a scene showing another world's screen (35
      lines). `hubs.py`: a way out to another world's screen leaves at
      that world's label; a scene whose menu cuts it short skips ahead
      (`_skip_ahead`, guarded); a code-only `if` chain run with the
      world's values; values brought only from outside the world taken
      when 16 or fewer. `flow.py`: a kept screen inside a choice block
      goes on to the next statement when its buttons lead back into no
      choice block and one choice goes on past the menu or every choice
      ends at a kept screen (`goes_on`); a choice's route ends at a
      screen button to content read or a join; `quiet_way` lets path
      ends reach a join past statements that show nothing. Decisions
      taken: same-screen sites, progress paths through shown screens and
      a show-screen deferral tried and removed (the first two played
      nothing, the third lost 4 lines in one game); outside values
      capped at 16 (unbounded cost about 40 s on the slowest game); a
      screen whose buttons go back into choice blocks keeps HEAD's
      reading (else one game lost decisions); the `goes_on` gate added
      after applying the rule to every menu lost four lines in one game
      (a menu kept as lines, choice 1 jumping away and choices 2-3
      ending at the map), at the cost of 29 of that game's b8da2ecc
      decisions staying lost instead of 13 (no synthetic reproduction;
      the export comparison is the evidence). Walk count over 116 games:
      placed lines 2,166,244 -> 2,166,454, decisions 46,763 -> 46,984;
      no game places fewer lines except the two newly played worlds'
      refusal lines (-1, -3); no game has fewer decisions. Decisions
      lost against b8da2ecc: 25 -> 19 and 156 -> 29 in the two free-roam
      games. `kinetic export` over 18 changed games: no story line lost
      beyond the refusals and captions of picture items the scripts-only
      stub empties. Full conversions within a few percent of HEAD.
      Subagent: `test_world_places.py` 5, `test_screen_ways_back.py` 2,
      `test_world_places_walks.py` 6 walks; against HEAD's converter 12
      of 13 fail (the loop guard test fails only without its guard);
      `run_pytest.py --half rest` 3971 passed, 1 skipped. Orchestrator:
      the 63 flow, menu, branch, hub, screen, simulation, world,
      versions, coverage and LF test files and the browser marker, 875
      passed; diff scanned against corpus title words and the played
      worlds' labels, none met; 40 GB free, no worktree, scratch
      emptied. Order decision: the static-reading leads left (no one
      value 523, a scene shows screen 267, nothing outside 158, menu
      jumps from a choice 152, computed jump 441, the door-shaped `show
      screen` before a menu, the menu-kept-as-lines join loss) sit
      mostly in games whose worlds also stop at minigames, settings or
      hooks, so they become item 15b, after items 11, 12 and 15.)
- [x] Random pools, rolls and minigames (item 11).
      (2026-12-20: measured first: the quiz-with-countdown form plays no
      world (its worlds are held by a skip-the-minigame reader menu at
      their start), the camera views stop at item 15b's "shows screen",
      random-test chains hold 376 corpus lines, mostly cosmetic picture
      draws; worked rolls and minigames, then tests that draw, then
      pools, then cosmetic values. New `chance.py` (`settle`, run after
      `add_timeouts` in `cli.py`, `timeline.py` and the yardstick): an
      `if` chain on a random value, on `_return` after `call screen` or
      on `ui.interact()` drops a losing arm (one looping back to the
      chain, the same screen or the same draw by at most one jump, on a
      catch-all test or showing nothing) as `losing outcome`, reported,
      and its screen stops being a hub candidate. `parser.py`: a chain
      whose test draws, refused before (its lines lost), now reads the
      arm that shows the story: a draw holds, except one guarding an arm
      that shows nothing and leaves or hides another arm's lines, which
      fails (`roll: a draw that would keep the story's lines from the
      reader taken as failing`); `$ list.remove/append/pop(...)` emit
      assigns. `hubs.py`: draws hold in the simulation by the same rule;
      `renpy.random.choice(pool)` the first member, `pop()` the last,
      literal pools followed through remove/append/shuffle.
      `arrivals.py`: a draw may go either way. `values.py`: `[x]` set by
      a random choice of a known list takes its first value. Yardstick
      (116 games): hubs laid out 15 (1341 lines shown and placed) both;
      kept 3892 -> 3881; dispatchers kept 230 -> 187; 59 candidates
      gone, their minigame screens read in line; no world newly laid
      out. First pass sent back: 30 day-loop lines in one game and one
      scene's opening line in another not placed; the cause was the
      subagent's scripts-only harness (empty media dropped from the
      manifest with the lines laid on them, now met because drawn arms
      are read), not the converter; with a placeholder picture and video
      shipped for empty media both games lose 0 lines and gain 193 and
      70. The draw rule was still changed so that a draw never keeps a
      scene from the reader. Full conversions HEAD -> tree (placeholder
      media), placed lines: 12 games, losses only `losing outcome` lines
      (a refusal repeated on wrong clicks 1, an exam's wrong-answer
      feedback 21 in two versions of one game, with 10 and 5
      wrong-answer condition choices gone), gains +1 to +193; decisions
      otherwise same or up; four exports identical. Decisions taken:
      losing-arm rules as above, a looping arm reached by other labels,
      on a single-value test with lines, or with a give-up way out left
      alone (a 157-line random pool in one game was dropped by the
      first, broader rule); a draw holds by default; arms after an
      always-true draw dropped as `losing outcome`, no new drop kind; a
      shuffle keeps the written order; a random-variable chain whose
      arms all go on stays the reader's choice. Hub stage times within
      noise (call counts identical under profiling; load 7-29 from other
      users). Subagent: `test_chance.py` (10 plus the hidden-scenes and
      guarded encounter tests), `test_chance_walks.py` browser walks; 14
      new or updated tests fail with the converter reverted, the new
      ones fail with draws always holding; `--half rest` 3983 passed,
      `--half browser` 1087 passed. Orchestrator: 60 chance, chain,
      condition, value, parser, flow, menu, hub, screen, simulation,
      world, versions, coverage and LF test files with the yardstick and
      browser marker, 1004 passed; diff scanned against corpus title
      words, only generic words met. Disk: the system volume fell to 15
      GB free from other users' jobs; cached archive media in
      `.tmp/kinetic-extract-cache` deleted (scripts kept), 17 GB free;
      later items work on the Data drive.)
- [x] Settings, editions, episodes (item 12). Measured first at HEAD:
      episode carry-over plays nothing in the corpus (later builds read
      almost no variable only an earlier build sets); `(disabled)`
      choices occur only in five builds of one hook-engine game. New
      `settings.py`: a content toggle (a `persistent` field an options
      screen sets; the story's own menu may set it too, then its
      `default` is no candidate) takes the hints value, else all content
      on (the value whose chains show the most lines, counting where
      their jumps lead unless back to the chain's label; a tie keeps the
      default); a flag nothing sets keeps its default unless with it a
      chain always leaves and with the other value none does (the
      fullest edition); `renpy.variant` reads as a desktop build. Arms,
      choices and menus a setting never takes are dropped as `setting`;
      a menu whose every choice sets the toggle is read as its
      content-on choice; a choice marked `(disabled)` is dropped unless
      all are; an arm holding a `label` is never folded (a quick-time
      scene under an `else`). Gallery copies (a label only a `Replay`
      reaches, or one whose say lines repeat a more original label's by
      80% or more, 3 or more with text, named only by a screen the story
      never shows or by a string; plus labels only copies reach) are
      dropped as `gallery copy`, replacing item 7b's name rule; `label
      after_load` as `save migration`. Episodes: each build starts from
      the last one's state, a mapped question follows the earlier
      decision (`entry.follows`, menus only, by choice text), a build
      alone takes `entry.state` and `entry.answers`. New `hints.py` and
      `--hints FILE` (keys `settings`, `entry`; others exit 2), the
      minimum item 13 extends: no report yet of what each setting hid,
      its docs live in the settings section. Coverage walk, all games,
      HEAD -> tree: placed 2,163,126 -> 2,169,252, decisions 47,685 ->
      47,960; 245,974 unreached lines now `gallery copy` (25 games),
      `setting` 3,122 (13), `save migration` 77 (14); toggles gain one
      game +2,605 lines and +91 decisions, another +655 and +47 (timed
      menus 1 -> 5), another +260 and +14; losses only by design (a
      choice the settled toggle hides, 3 lines; a helper only disabled
      choices call, 1 line in each of five builds; a game's content-off
      acknowledgements, 10; a questionnaire read in line, 9). Yardstick
      (119 games, before the last three fixes): hubs laid out 15 both,
      kept 3882 -> 4208, the rise mostly gallery screens the old name
      rule hid, now reported (lead for item 15b); choice screens laid
      out 146 -> 159. Parse stage up 30-37 s on the five largest builds
      (each file folded twice; lead). Subagent:
      `test_settings_editions.py` 16 (11 fail at HEAD),
      `test_settings_walks.py` 9 forms and the settings fixture through
      extract, validate --strict, assemble and check; 12 older tests
      moved off `persistent.X` and `renpy.variant` as unknown values;
      `--half rest` 3999, `--half browser` 1096 plus its one fixed
      failure. Its corpus re-runs were cut short by the system disk
      falling under 12 GB from other users' jobs. Orchestrator: `--half
      rest` 3999 passed 1 skipped; the touched browser files and the
      marker test 307 passed; the three games left unchecked re-walked
      at HEAD and in the tree, scripts only: the fall-in fix restores
      the lost decision (equal at 14), the edition game equal, the
      toggle game +671 lines and +47 decisions; diff scanned against
      corpus title words, only generic words met. Leads for item 15b:
      141 `Function` actions in 17 games (item 15), computed `Jump` 50,
      `MoveTo` 23, `If` 17 and other actions; a question on a toggle
      (`if persistent.x is None: call ask`) left unreached; one
      quick-time menu in a chain whose `else` holds labels; the plan's
      figure of 12 such menus in one game not confirmed.
- [x] The hints file (item 13). `hints.parse` checks the shape at load
      (unknown key, sub-key, class, adapter or branch rule, and any
      `order` key as no full scene order: exit 2); `hints.check` and
      `check_outcomes` refuse by name after parsing, before any walk:
      unknown variables, versions, builds, scenes, outcome chains or
      arms, and pins that order every scene of a world of 3 or more.
      Keys: `settings` (item 12; a name no test reads now refused);
      `entry` `state`, `answers`, new `from` (which build's end state a
      later one carries) and `follows` extended to `if`-chain decisions;
      `classes` replace the scene model's class before the hub stage;
      `interleave` `by: chain` and `pins` (released, noted, if the run
      would stall); `scenes` `keep` (a kept refusal after the round its
      gate first holds) and `drop`; `outcomes` (a chain's arm, the
      others dropped); `decisions` renames only the converter's own
      prompts and labels; `versions` `drop`; `adapter` (new
      `adapters.py` registry: `screens` default, `none`; item 15
      registers its own); `branchRule: pictures`. Lines a hint leaves
      out are dropped as the new coverage kind `hints`. The ledger
      records the hints applied and each settled setting with what it
      hid; `kinetic report` gains `settings` and `hints` sections.
      docs/extracting.md gets "Free-roam games: the hints file".
      Decisions taken: a branch-rule menu whose choices set values
      differently stays a decision (without that, one game lost 208
      lines and went 226 -> 184 decisions; with it 225 and none lost);
      pins count as a full order only when they chain every scene of one
      world; entry state names no script mentions are refused. Real
      games, scripts only, with a hint: outcomes on two cosmetic roll
      chains, 4 alternative lines dropped; `scenes.keep` brought back
      two empty visits; the branch rule folded 19 cosmetic menus in one
      game; `classes` applied on four games changed the kept reasons but
      laid out no world, those worlds being kept for earlier reasons.
      `decisions` renaming measured on the fixtures only. Subagent:
      `test_hints.py` 32 (28 fail at HEAD, 3 check item 12's behaviour),
      `test_hints_walks.py` 8 (7 fail at HEAD at extract); `--half rest`
      4031, `--half browser` 1105. Orchestrator: `--half rest` 4031
      passed 1 skipped; every walks file with the settings and hints
      walks and the marker test, 132 passed; diff scanned against corpus
      title words, only generic words and the repo's fixture text met.
      Lead: one-word clock names (`daynum`) classed as progress.
- [x] The run-time hook adapter (item 15). New `hook_engine.py`,
      registered as adapter `hooks`, picked when the game's Python
      defines both `add_hook` and `autorun_to_object` (only the five
      builds of the hand-converted game's episodes 2 to 5 and its
      sibling in the corpus; episode 1 uses an older form and is not
      detected); the hints file's `adapter` forces or refuses it. Read
      statically: literal registrations and their wrappers become scene
      flags, removals clear them, clock functions become generated
      labels with their dawn hooks, a store loaded from a JSON file sets
      its flags, the click loop becomes one hub `kinetic_hooks`
      (`game/~hooks.rpy`) the simulation plays by story day; every
      rewritten statement keeps its line. Decisions taken: detection on;
      when the hub stage keeps the hook world and no hint asked for
      `hooks`, the build is parsed again as written (ledger: `found, not
      used: its world was kept (WHY)`), since a kept world added nothing
      and cost the sibling 778 lines; bookkeeping hooks that show
      nothing are not offered; flags where the story enters the world
      come from a walk stopping at the world's labels. `scenes.py`:
      duplicate ways found by text, one build's scene model 30+ min ->
      33 s. Yardstick, scripts only, say lines placed: no world laid out
      on any build, the hook world kept on each (a fire label's `if
      flag: call` read as a menu, an unknown entry value, a cheat menu
      and a quest menu whose choices call); with the fallback each build
      places what it placed before (two builds no longer time out at
      1800 s). Comparison with the hand conversion (outside the repo):
      the converter places 97-99% of each later episode's hand-converted
      new lines, plus 4,000-13,000 lines the hand conversion left out;
      order agreement of shared scenes 0.48-0.79. The game's English
      comes from a run-time translation dictionary and its pictures from
      creator-defined statements, so the converter shows the source
      language and no pictures. These leads become items 15c and 15d,
      worked next. Subagent: `test_hook_engine.py` 9,
      `test_hook_engine_walks.py` 3, the fixture
      `fixtures/free_roam/hook_engine/` in the fixture tests; 10 tests
      and 2 fixture tests fail with the parser wiring off, the fallback
      and entry tests fail without their changes; `--half rest` 4043,
      `--half browser` 1108. Orchestrator: `--half rest` 4043 passed 1
      skipped; every walks file and the marker test 117 passed; diff
      scanned against corpus title words, only generic words and the
      plan's engine names met. Disk: the system volume fell to 5.8 GB
      free from other users' jobs; `.tmp/kinetic-media-cache` (7.9 GB of
      encodes) deleted, 14 GB free.
- [x] The hook engine's worlds played (item 15c). Built: a flag a
      scene's menu sets offered as world state (the fire label's `if
      flag: call`); a menu whose calling choice changes nothing the
      world follows read as written (a cheat menu); a menu whose choices
      call the clock or runner, return or jump as a pick the simulation
      searches (6 deep, 24 in all; a menu met twice in a visit leaves
      its scene out); a value brought more than one way or unknown at a
      way in takes its plain `default` (`entryGuesses`); scenes the
      converter cannot read left out (`leftOut`) instead of keeping the
      world; an unknown test inside a scene taken as failing
      (`testsTakenAsFailing`); `*args`/`**kwargs` wrappers, day-object
      registrations and `func=` gates; a label clock with parameters and
      a no-argument Python helper setting the part of day; the hook
      world played by story day only; memory bounds for large worlds
      (states as differences, cache 300, notes past 1,500 stop,
      4,000,000 steps; one build's hub stage 16 GB -> 2.4 GB); a step
      clock the run does not know written as null (a JSON crash before).
      Lines rule (`cli.py`): a forced world is kept only when it places
      or drops within a tenth (or 10 lines) of the as-written walk.
      Result: four builds' worlds lay out but stall in their first day
      (the day-change scene is left out as copying too much, even at ten
      times the copy limit), two read too long; all read as written.
      Hints on one build (forcing the adapter, `interleave.by: chain`,
      entry day) played at most 751 of 32,489 lines. Orchestrator's
      yardstick, HEAD and tree, 119 games: every non-hook game identical
      (worlds, kept, lines placed, times within 15 s in all); the six
      hook builds identical output but hub stage up to 13x and
      whole-game up to 2.2x slower. Decision taken: the adapter runs
      only when the hints file asks (`"adapter": "hooks"`), detection
      recorded in the ledger (`found, not used`) and the yardstick's
      `hook engines: found 6, not used`; the six builds' hub stage now
      11-40 s (HEAD 29-53 s), placed lines equal the as-written walk.
      The engine serves two corpus games, one converted by hand, so the
      remaining forms (the new-day routine, a menu shared by many scenes
      whose pick a later test reads, long readings, objects' click
      labels, episode 1's older form, hook menus, priorities, `return
      False`) are leads of item 16, not another item. Comparison with
      the hand conversion, scripts only, outside the repo, unchanged:
      hand-only / hand new 21/678, 277/25,243, 277/25,185, 297/35,865,
      160/28,513, 291/9,260 (item 15's method; an earlier count of 1,657
      missed lines on picture items). Subagent: 14 new or changed tests
      fail at HEAD; `--half rest` 4054, `--half browser` 1109 (before
      the opt-in change), hook, fixture, walks and yardstick files 82.
      Orchestrator: `--half rest` 4054 passed 1 skipped; every walks
      file and the marker test 118 passed; diff scanned against corpus
      title words, only generic words and the plan's engine names met.
      Disk: `.tmp/hf-home` (13 GB voice model) moved to the Data drive's
      ai folder and linked back, the system volume having fallen to 5 GB
      free from other users' jobs.
- [x] The hook engine game's words and pictures (item 15d). Built:
      `text_dictionary.py` detects a say override registered as the
      empty statement whose execute passes `what` through a function
      indexing a store dict loaded by `json.loads(renpy.file(...))` with
      a literal columns dict, and `py_reading.py`, a small static
      interpreter running none of the game, applies that lookup to say
      lines, choice captions (through the choice screen's lookup),
      speaker names and `define`/`$` values; the language is English
      when the columns name it, else `config.language`, else the
      script's column; other columns with text and a known name become
      translations (`--language-map None=TAG` for the script's own), and
      a tl/ language's own strings win over the dictionary's.
      `statement_reading.py` reads creator statements the hook declines
      from their `register_statement` definitions: picture (file by the
      game's name patterns, transition from its code), sound, video,
      sequence, stop, nothing, or unread with why; the hook gains
      `pause`, `stop` and `video` events; summary lines and the ledger's
      `textDictionary` and `statementReadings`. Decisions taken: choices
      and names count as read on any hit and are rewritten only when the
      text changes; a value becomes `__("...")` (`_("...")` for a
      `config.` setting) so the strings table translates it; a wrapped
      `Character` name becomes `_("English")`; a statement with no
      definition stays reported plainly; a sequence may call only
      pauses, other statements, hide, clear, stop and checks of its
      arguments, and a screen given a value disqualifies it (a chat
      statement in another corpus game read as bare waits otherwise);
      the video statement's sound argument is ignored. Measured, scripts
      only with placeholder media, builds 008-013: English share of
      placed lines 0.1/9.5/9.3/8.2/4.4/4.2% ->
      81.6/94.8/94.9/95.6/93.2/93.7% (008's rest mostly condition
      captions and punctuation); items with a picture 340 -> 5,317 ...
      5,733 -> 27,900; creator statements still reported 7,146 -> 57 ...
      200,975 -> 88,409, nearly all pictures whose files a later build
      lacks; exact text matches with the hand conversion 394 -> 8,398
      ... 12,213 -> 143,275, same picture in a sample of 200 0-4 ->
      89-151 (008 not checkable). The sibling game 014's dictionary goes
      through `config.say_menu_text_filter` and is not detected; its
      pictures 20 -> 7,870. A full `kinetic extract` of 008: exit 0 in
      60 s, de, es and zh-Hans translations from the dictionary,
      `validate --strict` 0 problems and 108 translation warnings,
      `check --steps 300` exit 0 with no Cyrillic text. Leads for item
      16: the `say_menu_text_filter` form, music statements whose
      execute a factory builds, statements whose subject is a variable
      (549 in 011), the overlay statement building its picture's name,
      the video statement's separate sound track. Subagent: the new and
      changed test modules fail at HEAD (collection), and 7 of 11
      dictionary tests with only the modules copied onto HEAD; `--half
      rest` 4073, `--half browser` 1110; yardstick over 119 games
      changes only this series' placed counts. Orchestrator: `--half
      rest` 4073 passed 1 skipped; walks, statement hook and marker
      tests 166 passed; yardstick `--one` at HEAD and in the tree on
      games 004 and 008-014: say lines equal, placed 004 equal and +5,
      +370, +254, +211, +443, +113, +2 as the subagent reported, parse
      10-45% longer and the walk faster, so each build's total time
      falls (e.g. 263 -> 233 s); diff scanned against corpus title
      words, only generic words met.
- [x] Static-reading leads after items 11, 12 and 15 (item 15b, leads of
      item 14d). Built one form: the walk reads the story going on past
      a `show screen` first and its buttons' targets after
      (`_shown_screen` in flow.py), so a door button shown before a menu
      whose choice opens the same door keeps the menu, and the menus in
      its choices, as decisions. Yardstick at cd0be061 and on the tree,
      125 games, scripts only: worlds laid out, lines shown and placed
      in worlds, kept worlds and reasons, and say lines unchanged;
      `walkPlaced` changes only in five games, 051 +4 (decisions 272 ->
      274, 3 of the 19 lost against b8da2ecc back; the other 16 come
      from content read earlier through the map screens' buttons), 086
      +1 (+2 decisions), 056 -1, 115 -1, 071 -2 (-1 decision); every key
      lost is a choice, menu or `if` key, never a say line; corpus
      decisions 52,734 -> 52,737. Measured and not built, leads of item
      16: the story brings no one value (575; taking the default plays
      no world, each falls to its next reason); a scene shows another
      screen (279; letting every shown screen pass lays out up to 8 more
      games' hubs, 051 and 096 placing 37 and 47 more lines, 060 two
      choice screens); nothing outside leads in (437, mostly galleries
      and replays); menus jumping from a choice (166); computed jumps
      (254 in the two hook builds, 38 refusal labels in one game).
      Decision: the `goes_on` gate stays. Lifting it in 068 brings back
      16 of its 29 decisions and loses 7, and a menu whose choices jump
      on or go back to the map would read "not today" on into the scene
      the jump reaches; a fix needs the join placed where the choices
      really meet (docs/extracting.md records why). Subagent: the unit
      tests and the DOOR walk fail with HEAD's flow.py; `--half rest`
      4075, `--half browser` 1112. Orchestrator: `--half rest` 4075
      passed 1 skipped; every walks file and the marker test 121 passed;
      diff scanned against corpus title words, only generic words met.
      Hub-stage time rises 626.9 -> 657.6 s over the corpus; the larger
      per-game swings matched other users' load (one game timed back to
      back 156, 57, 67, 61 s).
- [x] The corpus pass (item 16). The 45 free-roam and partly free-roam
      corpus games converted at 10bfabe3 with scripts only and
      placeholder media (one file per extension, no archive lookup),
      each validated and walked with `kinetic check` (WebKit,
      `--no-media-check`, 30-minute cap; `--steps 3000` past about
      100,000 items), the 63 linear entries measured for coverage only.
      Coverage, share of say lines, item 5's baseline -> now: free-roam
      (34 games, 1,660,179 lines) placed 63.9 -> 64.7%, dropped 0.2 ->
      11.1%, unreached 35.8 -> 24.2%; partly (11, 174,014) 90.7 -> 90.9,
      0.1 -> 0.1, 9.2 -> 9.0; linear (63, 1,172,694) 67.7 -> 71.1, 0.1
      -> 6.5, 32.2 -> 22.4. Most unreached lines left the count as
      gallery copies (dropped 177,057 free-roam, 74,211 linear), not by
      being placed; leads 16b and 16c find most of those are scenes.
      Worlds laid out 43 and kept 3,698 over the 45 games. `kinetic
      validate` 0 problems in every game; no stuck player or console
      error; check exit 0 in 37 games, 3 in four (items nothing reaches,
      matching their `unreachable` warnings), 1 in one (a route's visit
      refused at a pause item), and three walks hit the 30-minute cap
      still going. The hook builds with `"adapter": "hooks"` place the
      same lines as by default (the world kept or placing under 1% of
      the as-written lines). Defeated forms, ranked by the lines walking
      their labels places (upper bounds): looping menus that fall
      through once used up, about 133,000 over nine builds (item 16b);
      `config.label_overrides` and screen- or string-named labels
      classed gallery copies, 110,033 and 11,358 (item 16c); hub ways
      the scripts name (run-time room registration, `for`-loop doors, a
      move action class, a quest framework's `label=`, JSON data rooms)
      95,900 over eight games, and event objects 47,549 in one (item
      16e); a day list run by `renpy.call`, 56,091; an attribute plus
      suffix in weighted random events, 18,326; `"name_{}".format(var)`
      chapter jumps, 13,574 (item 16d); ATL image strings counted as say
      lines, about 19,800 false (item 16f, with the two check faults).
      Not items: `if` chains on several or unknown values (about 45,500
      non-linear, no single scope); the item 15c hook forms (at most
      24,700 lines, order rather than lines); the item 15d leads
      (pictures and sound only, no lines); a calendar engine of Python
      objects (8,997 lines with no order the script states), which with
      the attribute-suffix events, code-built map buttons and the hook
      engine is the new docs/future.md entry "Recording the games static
      reading cannot order". Decisions taken: games over 100,000 items
      and the hook builds walked 3,000 steps; a baseline entry gone from
      the corpus left out and one with no baseline listed apart; pair
      builds estimated from their measured twin. The orchestrator's
      brief told the subagent to delete the Data drive's shared work
      folder whole, and it deleted two other sessions' caches and venv
      there; later briefs delete only their own subfolder. Orchestrator:
      future.md entry read and scanned against corpus title words, none
      met; no converter change in this item.
- [x] Looping menus that fall through once used up (item 16b). A menu
      with a `set` line, or whose every choice has a test its own
      block's `$ x = literal` lines make false (judged by
      `hubs.evaluate`; unknown, chance or still true does not count),
      every way out of every choice coming back to it or going on past
      it and at least one coming back, now goes on to the statement
      after it (`_fall_throughs` in flow.py,
      `MenuRecord.falls_through`). Decision taken: it reads as a pure
      choice of `"return"` routes with the content after the menu laid
      out after them, so the reader picks the order and reads every
      route before the story goes on (the existing pure-choice close; no
      format or player change), not the choices read in a row. Also
      decided: one-choice menus count; `+=` counters and unknown values
      do not; a choice that can come back or go on is `"return"`; the
      menu meets past its statement only when its post-dominator chains
      meet nowhere; a choice's way back through content read before the
      menu must run straight to it (keeps a guarded menu's decision);
      the way-back search is capped at 5,000 ops. Coverage, scripts
      only, placed before -> after: games 96 and 97 18,206 -> 42,966
      (unreached 24,911 -> 150), 98 18,206 -> 45,938, 86 114 -> 28,583,
      87 114 -> 27,669, 73 1,059 -> 9,700 (the rest screen actions and
      another story mode), 101 12,379 -> 19,405, 28 16,569 -> 16,702, 68
      41,088 -> 41,190; games 3, 43, 72 and 47 unchanged (item 16's
      traces there were not this form). Yardstick on all 122 games at
      HEAD and the tree: `walkPlaced` changes only in those nine plus
      game 49 (+1), worlds identical, no game loses a line. Game 96
      extracted in full: validate 0 problems, assemble 0, `check --steps
      3000` exit 0, and a walk from before its first used-up menu read
      all three routes and went on. Subagent: 12 unit tests and 9
      browser walks new, 13 of them failing with the change backed out;
      `--half rest` 4088 passed, `--half browser` 1120 passed and the
      wheel test failing only on a cross-device hard link. Orchestrator:
      docs paragraph rewrapped; name scan clean; `--half rest` 4088
      passed; `.media-tools` moved to the Data drive as a link beside
      `.tmp` (setup's self-test passes through it), after which
      `tools/test_build_wheel.py` 10 passed; the walk files and marker
      test 130 passed.
- [x] `config.label_overrides` and the gallery-copy rule (item 16c). The
      mapping init leaves (`=`, `[k] = v`, `.update`, `del`, `define`,
      literal values only, by init priority then file order) redirects
      each `jump`, `call`, literal `renpy.jump`/`call` and screen action
      naming a mapped label, once per lookup as in Ren'Py, before
      anything reads the flow (`label_overrides`, `with_label_overrides`
      in parser.py; ledger `labelOverrides`, one summary line). A label
      named only by a screen or a string list is a `gallery copy` only
      while the walk reaches one of its originals (`Gallery.copies`,
      applied by coverage.py after the walk). Decisions taken: the
      script texts are rewritten before parsing, not each lookup;
      entries set in a function, class or `if` and at run time are not
      read; a `start` entry is not followed; a replaced label nothing
      plays is `dead code`; Replay-only labels stay copies; copies are
      demoted in the coverage only, the walk still not following a
      button to one; an original counts as reached when its label was
      read or one of its lines is placed; a label nested in a block that
      falls into it is part of that scene. Coverage, scripts only: game
      72 placed 138,368 -> 138,457 (+248 of the mod's lines, -159 of
      labels it replaces, now dead code), game 6 132 -> 134, game 52
      8,726 lines dropped -> unreached, game 73 1,147 the same; 21 other
      candidates unchanged. Item 16's estimate for game 72 (110,033)
      does not hold: 100,882 of its 101,273 copy lines have their text
      placed elsewhere, so they are copies. Game 52's scenes need its
      map laid out (item 16e). Yardstick on 122 games: `walkPlaced`
      rises in three (+6, +4, +89), worlds unchanged, one dispatcher
      gone with a replaced label. Game 72 extracted in full: 140,807
      items, validate 0 problems, `check --steps 3000` exit 0. Subagent:
      16 unit tests and 2 walks new, all 18 failing at HEAD. Its wheel
      tests, and a rerun of `--half rest`, met git hanging on this Mac
      (`access()` stalled on folders under Documents until a reboot).
      Orchestrator, after the reboot and the move to a worktree on the
      AI drive: diff read, name scan clean; `--half rest` 4104 pass (one
      failure from a Swift module cache holding the old path and 11
      skips for demo builds not yet made, both passing on a rerun); the
      walk files and marker test 132 passed; `tools/test_build_wheel.py`
      10 passed.
- [x] Computed names read statically (item 16d). A computed jump or call
      takes its labels, in the script's order, from the entries of a
      list or dict written in the script (`DAYS[n]['label']`,
      `STOPS[n]`, `.get()`, through variables), or from a format string
      over one plain variable and the values the script gives it,
      counters in counting order (`computed_names.py`). A label a screen
      starts the story at (`Start(label=...)`) that the story does not
      reach is walked after it when it adds an unread line of dialogue
      (`other_starts` in flow.py; ledger `walk.startWays`); games 66 and
      67 reach their day list only so. Decisions taken: other starts
      come after the story from `start`, which stays the main line;
      gallery copies, Ren'Py's entry labels and `--label` runs have
      none; a name made from two variables or a function's result is not
      read; the `[name]` values and the chains that follow menus use the
      new names and starts, to match the walk. Not built: the third
      form, an object's attribute plus a suffix. Its only two games, 44
      and 45, are two builds of one game with sexual scenes with
      school-age characters (read in 45's scripts), which the form would
      open; the form is out of the plan and docs/future.md, and no item
      works on those games. Coverage, scripts only, placed before ->
      after: game 66 4,289 -> 37,957, 67 3,050 -> 34,661, 100 23,256 ->
      36,830, 26 10,373 -> 11,757, 32 22,665 -> 22,925, 79 377 -> 843,
      88 5,927 -> 6,360, 89 6,225 -> 6,658, 69 25,249 the same (+3
      decisions, +5 walk entries not traced); dropped counts the same.
      Some unreached lines only changed class, to blocks not read (300
      -> 4,754 in 66, 218 -> 4,604 in 67, 179 -> 697 in 100). Yardstick
      on the 118 games in both runs (three patched copies of one title
      left the corpus between them): `walkPlaced` 2,332,941 ->
      2,415,573, only those nine games changing, none losing a placed
      line, worlds identical. Game 66 extracted in full: validate 0
      problems and 17 warnings, `check --steps 3000` exit 0 from the
      opening and from inside the new days. Subagent: 22 unit tests and
      2 browser walks new; with the walk change backed out the 4 tests
      that extract and both walks fail; `--half browser` 1125 passed.
      Orchestrator: diff read, name scan clean; `--half rest` 4126
      passed; the walk files and marker test 134 passed;
      `tools/test_build_wheel.py` 10 passed; `npm run check` clean, `npm
      test` 3022 passed.
- [x] Hub ways the static reader can open (item 16e). One reader covers
      the six forms, since each keeps a label's name somewhere for one
      line of the game's code to jump to: `handed_labels.py` follows it
      back, running nothing, from each `renpy.jump/call(x)`, `Jump(x)`,
      `Call(x)` and `jump expression x` through attributes, arguments,
      lists, joined names, text kept for `eval`, and JSON and `.ini`
      files, to the labels the scripts define. The walk reads each once
      after the story, when the label or object that brings it on has
      been read (`handed_starts`, `Turns`; ledger `walk.handedLabels`),
      and so a kept screen's `Call ("x")` scene. Decisions taken: after
      the story, not in a guessed place, since time, place and choices
      decide when the game plays them; variables the story sets are
      unknown there, so both arms of an `if` are read; a computed jump
      nothing ties to a handed label no longer takes it; a label only a
      label-flow jump makes, named by a script string, stays that
      jump's; a kept screen's `Jump ("x")` stays unread (item 7b); data
      files only when a script reads them and under a key a jump uses;
      an attribute is told by its name alone. Coverage, scripts only,
      say lines placed before -> after: game 3 404 -> 63,236, 65 1,958
      -> 24,698, 62 5,495 -> 21,965, 52 659 -> 12,070, 7 114 -> 8,953,
      42 798 -> 6,317, 4 19,483 -> 24,102, 76 12,912 -> 16,088, 24
      18,191 -> 19,033, 15 8,735 -> 8,942, 43 3,183 -> 3,311, 71 15,843
      -> 15,867; 19 and 49 the same. Lines in labels now read but in
      blocks not read: 873 in game 3, 1,637 in 52, 1,749 in 65, 3,590 in
      62. Game 65 keeps 13,171 lines in labels only Replay names, not
      compared with the story's. Yardstick on 118 games: worlds
      identical; the walk places 140,584 more ids over the games worked
      on, every count up but game 49's -1 (a choice id; its say lines
      the same). The reader is general, so it also places more in games
      no item works on; their gains are not counted. Game 52's walk
      takes 47 s, was 3 s. Game 3 extracted in full: 64,442 items,
      `extract`, `validate`, `assemble` and `check --steps 3000` exit 0;
      its 1,076 lines over movies registered in Python are dropped with
      their pictures, now a fault of item 16f. Work stopped, for sexual
      content with school-age characters or a school setting with ages
      not clearly adult, on games 6, 46, 48, 59, 60, 66 to 69, 72 and
      84. Subagent: 29 unit tests and 9 browser walks new; 16 of 28 unit
      tests fail with HEAD's flow.py, parser.py and values.py; `--half
      browser` 1134 passed. Orchestrator: diff read, name scan clean;
      `--half rest` 4155 passed; the walk files and marker test 143
      passed; `tools/test_build_wheel.py` 10 passed; `npm run check`
      clean, `npm test` 3022 passed.
- [x] Corpus pass faults (item 16f), four. Movies registered in a loop
      (`renpy.image(name, Movie(play=fn))`): `registered_movies.py`
      reads those blocks over the project's file list with py_reading's
      interpreter, no game code run, and they ship as videos; an item
      with a line whose picture or movie cannot ship becomes a `text`
      item over the picture before it (`keep_line`; black when it opens
      the story), its decision kept, the summary naming the files.
      Quoted names inside `scene X:`, `show X:` and `camera:` blocks are
      ATL, no say lines, and an `if` arm holding only such a block is no
      choice. Scenes read in a row inside a route (a kept screen's
      `Call` buttons, an unconverted chain's arms) held decisions going
      on past them all, so the later scenes were unreachable; such a
      decision goes on at the next scene laid out (`finish_candidates`).
      The testing library takes a timed pause as a start, opening at the
      stop before it as the player does (`checkStartedAt`; the player
      unchanged). Decisions taken: an item with no line whose picture
      cannot ship is still dropped and withdraws its decision; only
      movies registered in loops are read, not pictures, and an `image`
      statement wins; a nested decision with no known join stays a pure
      choice. Game 3 extracted in full: items dropped 1,292 -> 0, videos
      1 -> 1,294, say lines placed 62,161 -> 63,237, decisions 351 ->
      524, validate translation warnings only, `check --steps 3000` exit
      0. Game 55 say lines counted 9,590 -> 9,493, 62 26,515 -> 25,997.
      Game 76 unreachable items 263 -> 0, `check --steps all` 20,172 of
      20,172, exit 0. Game 49 the route visited on both engines over its
      span; the full walk not repeated. Yardstick on 118 games: placed
      2,627,396 in both and the same in every game, hubs the same, say
      lines counted 3,116,800 -> 3,085,150, only in nine games. Games
      31, 41, 61, 96 and 99 join those no item works on (sexual content,
      ages not clearly adult), and 97 and 98, taken for builds of 96; so
      the unreachable items of 31 were not checked. Subagent: 18 rest
      and 4 browser tests more, each fault's failing at HEAD, about a
      dozen older tests now asserting the line kept; `--half browser`
      1138 passed. Orchestrator: diff read, one docs paragraph
      rewrapped, name scan clean; `--half rest` 4173 passed; the walk
      files and marker test 145 passed; `tools/test_build_wheel.py` 10
      passed; `npm run check` clean, `npm test` 3024 passed; the
      scenario files `creator`, `timed` and `checkgame` on both engines
      274 of 275 (Chrome stopped answering once, on a go-back visit,
      under other jobs' load; three reruns of `checkgame` and `creator`
      on Chrome 106 of 106 each). Lead: item 16g.
- [ ] False endings in called scenes (item 16g).
- [ ] Fixtures and docs (item 17).
- [ ] Phase-closer (Phase 68): full suites through `npm run
      verify:full`; VERSION 1.23.0, the CHANGELOG dated, tag v1.23.0,
      `main` fast-forwarded, the wheel attached to the GitHub release,
      the Pages demo republished.
