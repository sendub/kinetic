# Implementation Plan

Build order for Kinetic. Each phase is one focused task sized for an
implementing subagent working in clean context under 256k: the inputs are
this repo plus the named files, and the acceptance checks are runnable or
walkable in one sitting. Track completion in docs/progress.md. Read
docs/stack.md before implementing; its decisions are settled unless a
Revisit trigger fires.

## Architecture

Two artifacts sharing one file format:

```text
player/       TypeScript static web app (esbuild bundle + index.html)
converter/    Python package: Ren'Py project -> content directory
fixtures/     demo content pack and synthetic Ren'Py projects
docs/         stack.md, plan.md, progress.md, content-format.md
```

- The player loads a content directory (manifest.json + media files), runs
  a pure timeline state machine, and renders through a thin DOM layer.
  Key handling and the wheel map onto machine commands.
- Item types: `image`, `animation`, `video`, and `text`. A `text` item
  carries only speaker/text and keeps the visual shown by earlier items
  playing underneath, so several lines can advance over one continuous
  looping video or animation (a common shape in kinetic adaptations of
  non-kinetic games, e.g. one episode of a converted corpus game, in a
  dialogue script about 1,700 lines long).
- The converter emits exactly what the player expects; the demo fixture is
  hand-built by script, not by the converter, so each side can be tested
  against the format alone.
- State machine modules import nothing from the DOM; renderer modules
  import nothing from each other. The subscribe/notify seam between machine
  and renderer is the only coupling.

## Phase 1: Player scaffolding

Goal: an empty app that builds, serves, lints, and tests.

- Init `player/` with npm: TypeScript strict, esbuild build to
  `dist/index.html` + single classic `app.js`, Biome, Vitest.
- Scripts: `dev` (esbuild watch + serve), `build`, `test`, `check`.
- `index.html` shows a placeholder; no app code yet.

Acceptance: all four scripts exit 0; `dist/index.html` opens over
`file://` with no console errors; `npm run check` passes.

## Phase 2: Content format and demo fixture

Goal: the contract both artifacts target, plus content to develop against.

- Write docs/content-format.md: item types `image`, `animation` (frames,
  fps, loop count), `video` (file, poster, first frame), fields for text
  overlay and speaker, manifest ordering, and naming conventions. Include
  a JSON Schema file in `player/` or `docs/`.
- Write `fixtures/build_demo.py` (Pillow + ffmpeg) producing
  `fixtures/demo/`: several distinct images, one 4-frame animation, one
  2 s H.264 video with poster, and text overlays including a speaker name.
- Add a validator script (Python or TS) that checks a content directory
  against the schema.
- Write top-level CREATE.md: the guide to making a new kinetic game from
  content you already have (images, animation frame sets, videos, script
  text), covering the content folder layout per the schema, validation,
  and playing it; point the Ren'Py path at the converter.

Acceptance: `build_demo.py` runs clean twice with identical output;
validator passes on `fixtures/demo/` and fails on a deliberately broken
manifest (add it to tests); CREATE.md names only fields the schema
defines.

## Phase 2b: Format revision from external review (2026-10-31)

Another agent building a real timeline (a converted corpus game) reviewed
the format. Four changes follow; Phases 3-9 build against the revised
format.

- 2b.1 Fix docs: the timing formula in docs/content-format.md mixes
  seconds and milliseconds (`max(minHold, chars*msPerChar/speed)/1000`
  with `minHold=1.5` yields 0.06 s for a 1-char line). The implementation
  is already correct (all-ms: `max(minHoldMs=1500, chars*msPerChar/
  speed)`); rewrite the doc formula to match the code. Document the `text`
  item type (no media fields; hold is text-only; shows the nearest earlier
  item's visual, which keeps playing/looping while a `text` item follows
  it; rewind and skip show that visual's still). State that multiple items
  may reference the same derivative file and the converter dedups
  identical sources, so naming conventions describe generated defaults,
  not a one-file-per-item mandate. Note that a content folder may carry
  extra unreferenced files (e.g. the converter build ledger). Sync
  CREATE.md: worked `text`-chain example and the reuse note.
- 2b.2 Schema and validator: add the `text` item variant (required
  `[id, type]`, optional `speaker`/`text`, no media fields,
  additionalProperties false); rules: the first item is not `text`, and a
  `text` item must have some media-bearing item before it. New pytest
  fault tests (leading `text`, text-only manifest) and a test that extra
  unreferenced files are tolerated.
- 2b.3 Machine: `text` item type; its hold is `textHoldMs` only; a media
  item whose next item is `text` also holds text-only and its video loops
  / animation keeps looping underneath the chain (advance is never gated
  on media end while the chain lasts); expose a helper mapping a cursor
  on a `text` item to the index of the visual it displays; rewind, skip,
  and e-jump land on `text` items per the doc rules. Tests per behavior.
- 2b.4 Fixtures: extend `fixtures/build_demo.py` with a video + two
  `text` lines (looping video under dialogue) and an image + two `text`
  lines; all gates green: machine tests, validator, fixture determinism.

Acceptance: all four land with the three suites green
(vitest, pytest, fixture rebuild) and docs/schema/CREATE agreeing on the
`text` semantics.

## Phase 3: Timeline machine - core

Goal: the README's timeline semantics as pure TypeScript, fully unit
tested.

- Model: load manifest items, `cursor` (what is shown), `frontier` (first
  never-shown item; first-ever load starts at item 0, later loads resume at
  the frontier), advance (space), auto-advance timer with a reading-speed
  setting, animation loop counts, video-completion event input, wheel-back
  and wheel-forward rules (back through seen items; forward never past the
  frontier).
- Machine exposes commands in, state out; time comes from an injected
  clock/timer so tests are deterministic.
- Tests cover each README rule, including the frontier boundary and
  wheel-into-unseen rejection.

Acceptance: `npm test` green; the advance, auto-advance, and scroll-wheel
bullets in README §Gameplay features each map to named tests; no DOM
imports in the machine modules (enforced by lint rule or review).

## Phase 4: Timeline machine - skip and jumps

Goal: tab skip mode and e-jump semantics in the same machine.

- Skip mode: fixed fast per-item rate, animations and videos contribute
  their first frame only, mode ends at the frontier unless the `skip_all`
  setting is enabled.
- `e` jump: move cursor to the item immediately before the frontier
  (the state a reload restores).
- Extend tests for mode transitions (space or wheel cancels skip), and for
  `skip_all` on and off.

Acceptance: `npm test` green including the new cases; the skip (tab) and
unseen-jump (e) bullets in README §Gameplay features each map to named
tests.

## Phase 5: Player shell rendering

Goal: see real content, driven by the machine.

- Manifest loader (fetch, or embedded JSON for `file://` mode via a
  generated `manifest.js` shim if needed), machine wiring, DOM renderer
  for image items, text + speaker overlay, `h` toggles text, space
  advances, first keypress or click requests fullscreen.
- Keyboard handler module owns the key map; renderer subscribes to machine
  state.
- Write `docs/verify-player.md`: the manual browser checklist (demo
  fixture, keys so far).

Acceptance: demo fixture plays start to finish in Chrome via keyboard,
checklist walked and recorded in progress.md; unit tests still green.

## Phase 6: Animation and video rendering

Goal: both remaining item types render correctly.

- Animations: frame timer at manifest fps, loop the manifest count, show
  frame 0 when the item is viewed in rewind or skip.
- Videos: `<video muted playsinline>` from the poster to instant first
  paint, autoplay muted, machine notified on `ended`; rewind and skip show
  the poster/first frame, never play.
- `h` hides text over video too.

Acceptance: manual checklist extended and walked on the demo fixture; loop
count and first-frame behaviors observable; tests green.

## Phase 7: Wheel scroll wiring

Goal: scroll wheel rewinds and returns through content.

- Wheel-up steps back through seen items, wheel-down steps forward to the
  frontier, per the machine rules; debounce wheel deltas into discrete
  steps.
- Verify combined flow: space, tab, wheel, e, reload-resume.

Acceptance: checklist walked end to end on the demo fixture; machine tests
unchanged or extended; tests green.

## Phase 7b: Presentation revision (2026-10-31, user requests)

Two additions on top of Phase 7, plus one deferral.

- Fill the screen: media (image items, animation frames, videos) scales
  to fill the viewport as much as possible without changing its aspect
  ratio - the largest centered contain fit, letterboxing the remainder,
  independent of the manifest display size. Runtime rule; the converter
  still pre-sizes assets, the player fits what it is given to whatever
  screen it gets.
- Thought text: overlay text is either dialogue spoken by a character or
  the unspoken thoughts of a character, and the two must read
  differently. Format addition: optional boolean `thought` (default
  false) on items carrying text; `true` marks the line as `speaker`'s
  unspoken thought. Validator: `thought` only allowed where text is
  present. Renderer: overlay exposes `data-mode="speech|thought"` and
  applies a default distinction (thought italic, dialogue upright); all
  styling lives in CSS so the look can change without touching logic.
  CREATE.md and the demo fixture gain a thought line.
- Deferred (needs the user): the final look of overlay text, including
  how thought differs from dialogue, is an iteration to run with the
  user once a playable demo exists. Until then keep the default
  distinction minimal and CSS-only; do not invest in styling depth.

Acceptance: README, docs, schema, validator, renderer, demo fixture, and
verify steps agree on both rules; `data-mode` assertion in verify.mjs;
contain-fit asserted by geometry in verify.mjs.

## Phase 8: Bookmarks

Goal: b/t/e work as one feature.

- Capture the currently visible surface as a thumbnail via canvas (image
  bitmap, animation frame, or video frame through `drawImage`).
- Append `{timestamp, itemIndex, thumbnailBlob}` to an IndexedDB list on
  `b`; brief confirmation flash.
- `t` overlay: scrolling list rendered bottom-first (most recent visible);
  click resumes at that item, closing the overlay. (Superseded by Phase
  35: the `t` overlay is gone, `t` does nothing, and the bookmarks are
  cards on the branch map.)
- Reload restores bookmarks, frontier, and cursor (resume at frontier).
- Storage behind an interface so machine-level tests use a fake.

Acceptance: manual checklist for capture of all three item types, click
resume, and persistence across reload; storage and jump logic unit tested.

## Phase 9: Config screen

Goal: c opens a config overlay; settings persist and apply live.

- Settings: reading speed (auto-advance delay), `skip_all` toggle. Esc or
  c closes; focus handling for clicks.
- Persist to IndexedDB; machine reads settings through its config input,
  never storage directly.

Acceptance: change speed mid-play and see it apply; setting survives
reload; machine tests for config changes green; checklist walked.

## Phase 10: Ren'Py extractor MVP

Goal: `python -m kinetic_extract <renpy_project> <out_dir>` on source
`.rpy` projects.

- Python package `converter/` (name it per its pyproject), CLI, statement
  parser subset from docs/stack.md, asset pass per the Phase 9b policy:
  preserve compatible video/audio-native files as-is and transcode only
  what no target browser plays; images preserved byte-identical when the
  true format is browser-compatible, else converted (lossless JPEG XL
  when smaller, else PNG/JPEG); emit posters and first frames with
  Pillow and ffmpeg. No display-resolution downscaling is needed for
  playback (fill-the-screen CSS scales at runtime); downscale only when
  an asset's bytes are huge, recording the choice in the ledger.
- Build `fixtures/renpy_demo/`: a synthetic project (script.rpy + assets)
  exercising the subset; golden manifest comparison in pytest.
- Unrecognized statements are reported, never fatal.
- Asset handling (external review): detect real formats by content
  sniffing, never by extension (corpus files lie); decode wrapped or
  obfuscated images to standard formats at conversion time (originals
  never reach the player; activation-removal work on the corpus has
  decoding leads); dedup identical source files into one shared
  derivative referenced by many items.
- Write `build-ledger.json` into the output folder (item id -> source
  script paths, source asset paths, branch/skip notes). It is an extra
  unreferenced file: the player and validator ignore it, tools may read
  it.

Acceptance: pytest green; extracting `renpy_demo` yields a directory the
player plays end to end (walk the checklist once on extracted content).

## Phase 11: Extractor completeness on the real corpus

Goal: handle real Ren'Py releases across the packaging kinds they
actually use.

- Corpus: the corpus root (AGENTS.md) holds many games organized in
  category folders with status subfolders, plus Mac `.app` bundles and
  `.zip`/`.rar` releases, some marked broken. Inspect and use it
  read-only.
- Choose a few distinct kinds and take a few random content slices from
  each: a Mac `.app` (game lives under `Contents/Resources/`), a loose
  project dir, a `.zip` (unpack to a scratch dir first), source `.rpy`
  and compiled-only `.rpyc`, `.rpa` archives, and `.rpak` if any game has
  one. A slice is a short contiguous run of items plus its media, not a
  whole game.
- Vendor unrpyc (pin the fetched revision under `converter/vendor/`) and
  decompile `*.rpyc` when `.rpy` is absent; implement the `.rpa` reader;
  `.rpak` only if the corpus contains one.
- Fix ordering and attachment issues the slices surface, and any wrapped
  or misdetectable asset formats they reveal; record per-game inputs,
  kinds, and outcomes in docs/extracting.md.

Acceptance: every sampled slice extracts to a content folder that plays
in the player; docs/extracting.md has an entry per sampled game incl.
what was skipped; every new parser branch is covered by pytest.

## Phase 12: Performance, packaging, docs

Goal: prove the speed budget and ship instructions.

- Preload cursor +/- N items as ImageBitmaps with an LRU cache; tune N.
- Perf harness: scripted navigation over the demo and the extracted game,
  measuring paint-to-paint latency; report p50/p95. Target p95 < 41 ms.
- Self-contained novel folder: the converter copies the player bundle
  (`index.html`, `app.js`) into its output; double-clicking `index.html`
  on a fresh copy plays over `file://`.
- docs/packaging.md: folder layout, browser notes, and the optional
  Tauri path from stack.md without building it.
- Final README accuracy pass; close out progress.md.

Acceptance: harness output recorded in docs/progress.md with p95 under
budget (or a Revisit-trigger note); a folder copied to a fresh machine
plays by double-clicking `index.html` alone.

## Phase 9b: Media revision (2026-10-31, user requests)

Format flexibility for video and smarter image handling, plus the
resulting converter policy.

- Video containers: any browser-playable file is allowed - `.mp4`,
  `.webm`, `.mkv` (VP9/AV1) and `.mov`/`.m4v` are listed in the schema;
  playability is the browser's call, and the player just sets
  `<video src>`. The converter keeps browser-native sources as-is and
  transcodes only what no target browser plays (to H.264 MP4, widest
  support). Note honestly in docs: MKV playback is Chromium-class; Safari
  may refuse MKV, so converting to MP4 when the user's default browser
  needs it is the converter author's call, recorded in the build ledger.
- Short-video timing: optional `loopCount` (integer >= 1, default 1) and
  optional `holdSeconds` (> 0) on video items. `durationSeconds` stays
  required (converter fills it via ffprobe; skip-mode timing needs it).
  Machine rule: media gate = `holdSeconds` when present (time-driven
  only, `ended` ignored - the video is background); otherwise the later
  of the `loopCount`-th `ended` and `durationSeconds * loopCount` as a
  time bound; text hold always also applies. Skip dwell for a video is
  `min(skipDwell, (holdSeconds ?? durationSeconds * loopCount))`. The
  renderer plays with `loop` when `loopCount > 1` and fires
  `mediaEnded()` on the Nth `ended`; with `holdSeconds` it loops freely
  and never fires `mediaEnded` for gating.
- Image pipeline policy (converter): sniff the actual format (extensions
  lie); keep browser-compatible originals (PNG/JPEG/WebP/GIF)
  byte-identical, no re-encode, true extension in the manifest; where a
  lossless JPEG XL encode is smaller than the compatible original, ship
  `.jxl` instead. Player/schema allow `.jxl` images. Honest caveat to
  document: JXL decode requires Chrome/Edge 117+, Safari 17+, Firefox
  133+; the converter must verify an encoder exists (Pillow/libjxl or
  `cjxl`) before shipping `.jxl`, else keep the original. Naming
  conventions relax to `<id>.<ext>` where ext is the true shipped
  format; derivatives of wrapped assets follow the same
  preserve-or-JXL rule.
- Demo fixture gains a looping short video item (loopCount 2) exercising
  the new machine and renderer paths.

## Phase 9c: Video playback ranges (2026-10-31, user requests)

Allow an item to play a sub-range of a video, and let several items
share one file at different ranges.

- Fields on a video item: optional `startSeconds` (number >= 0, default
  0) and `endSeconds` (number > startSeconds, default the file's
  duration). Both stored as exact fractional seconds - the schema,
  validator, and player MUST NOT round them. `durationSeconds` stays
  the file's total duration (required, from ffprobe) and is the default
  `endSeconds`; playback duration is `endSeconds - startSeconds`.
- Timing uses the range length: media gate = `holdSeconds` if present,
  else the later of the `loopCount`-th pass-complete and
  `(endSeconds - startSeconds) * loopCount`; text hold also applies.
  Skip dwell clamps to the range length (or `holdSeconds`). A
  pass-complete means playback reached `endSeconds`: detect it per
  presented frame with `requestVideoFrameCallback` (its `mediaTime` is
  exact per frame), NOT by polling `timeupdate`, which fires only every
  ~4-250ms and so overshoots the end frame; fall back to `timeupdate`
  when rVFC is unavailable (Firefox pre-133) and say so in the docs.
  The file's true `ended` event still serves unbounded videos
  (endSeconds absent).
- Posters and stills show the frame AT `startSeconds`, including skip
  and rewind. The converter extracts the poster at `startSeconds` via
  `ffmpeg -ss <start>`. For hand-authored or test folders that cannot
  decode to seek, `poster` may equal the file (first frame) and the doc
  notes the difference.
- Playback within the range: the player seeks to `startSeconds` on
  enter, clamps to `[startSeconds, endSeconds]`, and loops from `start`
  to `end`. Because `loop=true` seeks to 0 (wrong for a range), range
  looping is done by the player seeking back to `start` on a pass
  complete - the machine counts passes exactly as in Phase 9b.
- A `text`-item chain continues the current item's video playback
  rather than restarting it: while a chain lasts, the shared video
  element keeps playing forward from where it is (within the range),
  and is NOT re-seeked to `start` on each text advance.
- Sharing: several items may reference the same `file` at different
  ranges; the validator checks the range is inside `[0, durationSeconds]`
  but does not dedup or forbid sharing.
- Range validation: validator (schema + tools) rejects `endSeconds <=
  startSeconds`, negative `startSeconds`, and `endSeconds >
  durationSeconds`; the file's real duration is checked by the converter
  (ffprobe), not the validator, which trusts `durationSeconds`.
- Frame-number authoring convenience (optional, documented): an author
  may express `startFrame`/`endFrame` at a given fps as a shorthand; it
  converts to fractional seconds (`frame / fps`) stored in the manifest.
  This is a converter/authoring aid only; the manifest field stays
  fractional seconds. The player never sees frame numbers.
- Honest boundary policy (from external review): two limits are real
  and must be measured, not assumed away. (1) Seek does not necessarily
  display the frame nearest `startSeconds` - it lands on a keyframe,
  possibly earlier. (2) Even rVFC only observes frames the browser
  presents; the last frame before a seek-back can be bounded by present
  cadence. The player therefore TESTS what is actually shown: verify
  captures the first frame displayed after entering a range and the
  last frame before loop/stop (via rVFC metadata and canvas-free
  element-state evidence, or screenshots), records the observed
  tolerances in seconds and frames in docs/verify-player.md, and the
  content-format doc states the guarantee the player actually keeps:
  playback stays inside the range and boundaries land within the
  documented tolerance. No claim of frame-exact start/end anywhere.
- Demo: convert the existing 1 s `loop-012` into a ~2 s clip and split
  it into two items over the SAME file at different ranges (e.g.
  `0.0-1.0` and `1.0-2.0`), so sharing + range + per-item poster are all
  exercised deterministically; a third item may set `holdSeconds` over a
  range. Keep the video tiny.

## Phase 9d: Loop restart point (2026-10-31, user request)

Some videos have an intro that should not repeat on loop.

- Video item gains optional `loopStartSeconds` (exact fractional
  seconds, schema minimum 0). Default = `startSeconds` (today's
  behavior). Validator cross-field: `loopStartSeconds` must be < the
  effective end (`endSeconds ?? durationSeconds`), else the loop pass
  has non-positive length. `loopStartSeconds < startSeconds` is legal
  (loop may include pre-roll the first pass skipped); `> startSeconds`
  is the common case (skip the intro on loops).
- Playback: fresh entry to the item always starts at `startSeconds`;
  after a pass completes at `endSeconds`, subsequent passes restart at
  `loopStartSeconds` (default `startSeconds`). Re-entering the item
  later starts a new first pass from `startSeconds`. Dialogue chains
  continue playback uninterrupted as before. The poster stays the frame
  at `startSeconds` (converter poster logic unchanged).
- Timing: firstPass = end - (start ?? 0); loopPass = end -
  (loopStart ?? start ?? 0); media gate = `holdSeconds` if present,
  else firstPass + (loops - 1) * loopPass (loops = loopCount ?? 1) -
  equal to range * loops when `loopStartSeconds` is absent; text hold
  and skip-dwell clamp apply as before.
- Demo: `part-013` gains `loopStartSeconds: 1.5` (range 1.0-2.0,
  loopCount 2), so the verify step measures loop-back landing near 1.5
  instead of 1.0 and re-records the observed tolerance.

## Phase 13: Author-defined branches (2026-10-31, user request)

Optional routes inside a linear story. The user's example shape (a
`branches` table with `after`, `prompt`, `routes[] {id,label,start,end}`,
`continuingRoute`, `continueAt`) is illustrative, not a mandated schema.

v1 model and decisions:

- Item `id` field: every item gains an optional stable string id (unique
  across the manifest when present). Branch references use ids, never
  array positions. Validator: ids unique; all branch references resolve;
  a route's `start` must not come after its `end` in array order; the
  route span is the contiguous inclusive range start..end (branches
  inside a decision are contiguous route sections in v1).
- `branches` is a top-level array of decisions. A decision fires when the
  LAST item of its `after` item is settled (the item before the choice).
  The lead-in (everything before `after`) and the aftermath (from
  `continueAt`) are ordinary items: they play once, not per route.
- Decision overlay: `prompt` + numbered route list (`label`). Pointer
  click or 1..9 selects; no keyboard-only requirement beyond numbers.
  Routes: 2..N allowed; more than two is required, exactly like
  Ren'Py menus.
- Route end behavior: the continuing route (exactly one,
  `continuingRoute`) proceeds to `continueAt`. Alternate routes declare
  an explicit `result`: `"return"` (after their end: overlay offers the
  still-unseen routes plus "return to main route", which goes to
  `continueAt`) or `"ending"` (their last item IS the ending; afterwards
  the overlay offers only route reselection). DEFAULT is `"ending"`:
  there is NO implicit join - an unmarked alternate route never silently
  merges, because an alternate's later state is not the main route's.
- Pure-choice decisions (no `continuingRoute`), all-played rule
  (2026-10-31, found by the extracted-demo walk): when a route of a
  decision WITHOUT `continuingRoute` completes and every route of that
  decision has now been played, the decision CLOSES and the machine
  advances to the REGION END + 1 - max(end) over all routes of that
  decision, plus one (Ren'Py fall-through: the choice blocks tile the
  menu region, and author flow after the menu continues after the
  whole region, never inside another route's span). Before every route
  has played once, the overlay reopens as before (route replay stays
  possible by returning via `e`/nav). Same rule in `Play all routes`
  and skip mode: the walk flows past instead of stalling. The old
  "at after -> after+1" micro-rule is superseded: a re-arrival at
  `after` (e.g. resume) with all routes played jumps to region end+1
  too. Documented in content-format.md.
- Nested branches: routes may contain decisions. The machine keeps a
  stack of active decision contexts; returning from a nested decision
  resumes its route. v1 supports nesting; the fixture exercises it.
  Shared endings: leaving a route's last item closes every enclosing
  frame whose route ends at that same item, each completing and taking
  its own route-end step (join, re-offer or close), so a nested
  continuing route that ends its enclosing route also completes it.
- `Play all routes` (new persisted setting, default off, in the `c`
  screen): zero interactivity. On reaching a decision, auto-pick routes
  in manifest order among routes not yet played (all seen -> pick the
  continuing route once, then past it); after a route completes, return
  to the decision and repeat until every route has played once, then
  continue via `continueAt`. `holdSeconds`/video/text timing rules
  unchanged. Works inside skip mode too. (Phase 19: the choice now
  shows with a countdown, and routes go shortest first.)
- Seen tracking (biggest machine change): a per-item visited set
  replaces the single `frontier` as the source of truth. An item counts
  seen when it is shown (same as today). Seeing a decision does NOT
  mark its routes' items seen (they are just items - true by
  construction). `e`/jumpToUnseen and skipAll target the first unseen
  item along the CURRENT path's remaining span, else the first unseen
  item of an unplayed route of the nearest open decision, else the
  global first unseen in array order; document this exactly once and
  test all three cases. Wheel/tab semantics over the array stay as
  today (clamped to seen items, except e-jump), now defined against the
  visited set rather than a contiguous frontier; the frontier becomes a
  derived value (highest contiguous seen prefix) kept for backward
  compatibility of resume.
- Persistence: PersistedState gains `visited` (item index list),
  `position` (item index + decision stack: decision id + chosen route +
  per-decision played-route ids) alongside `frontier`. Bookmarks record
  the same context; restoring a bookmark jumps to that item within that
  route context. Old states without the fields still load (visited =
  prefix up to frontier) - migration test required.
- Back/forward across decisions: navigation walks the item array (as
  today); entering the first item of a route via back/forward does not
  re-fire the decision (decisions fire only on forward SETTLE of
  `after`); backing into a decision's `after` item and pressing forward
  again re-fires the overlay. Sensible + testable; document.
- Author-written transitions: no schema mechanism needed - an author
  puts a `text`-only item or a title image at the start or end of a
  route. CREATE.md shows it.
- Deferred (documented, not built): alternate timelines with
  consequences at more than one later point (story state/variables);
  non-contiguous route sections; per-route reading state beyond
  visited items.
- Extractor: Ren'Py `menu:` -> decision table where the shape is
  conservative-detectable: each choice's block parses to a contiguous
  run of recognized items, blocks are adjacent in file order, and
  control after the last block continues in place. The LAST block (or a
  block ending in `jump`/`return` to the point after the menu) is
  `continuingRoute` when detectable, else every route defaults to
  `ending`. Detection is best-effort: when uncertain emit separate
  `ending` routes and log in the ledger; never guess a join.

## Phase 13b: Manual/auto mode clarity + key help (2026-11-01, external-user report + user clarification)

An external user asked for "a manual reading mode that waits for Space"
plus an auto-forward toggle and speed slider - implying they did not
discover that this IS the current design (manual by default; `a` starts
auto-forward; `c` screen has the reading-speed slider). README's
auto-advance bullet now names the `a` key (root cause of the
misunderstanding), and the discoverability fix is a KEY HELP overlay,
not a hint:

- A concise overlay listing every control key, rendered from the SAME
  source as the keymap module (single source of truth; test asserts
  every command appears).
- FIRST LOAD ONLY (before any advance, persisted `helpSeen` flag in
  storage): the overlay shows over a black screen; the machine is
  paused until it closes.
- ESCAPE toggles it any time: opening pauses the machine and replaces
  the screen with black (visuals hidden) + the key list; closing
  resumes exactly where it left off (same item; its hold re-arms on
  resume, like other paused overlays - documented). Uses the shared
  suspend gate with h/t/c overlays (mutual exclusion preserved).
  ESC opens only when no overlay is open; ESC closes the help overlay.
  Fullscreen caveat (documented + verify steps): when fullscreen,
  Chrome consumes the FIRST Escape to exit fullscreen and the page
  cannot reliably see that keydown; windowed-mode Escape works
  directly.
- Verify the underlying real behavior end-to-end rather than assuming
  it: manual mode is the default on a fresh load (only space/wheel/tab
  advance; nothing auto-advances until `a`); `a` toggles auto-forward
  ON and OFF; the `c` screen slider changes speed live; bookmarks,
  history (back/forward), skip, and skip-unseen behave identically in
  BOTH modes. Fix any real bug found; cover gaps in tests/verify.

## Phase 15: Minimum video play time under chains (2026-11-01, external tester)

Observed: an 8 s video followed by dialogue changed visuals at 5.829 s
- chain exit gated on text timing alone, because Phase 4 de-gates media
under text chains (`nextIsText`). Add a per-video opt-in floor:

- New optional field `minPlaySeconds` (number > 0) on video items.
  Semantics: when the CURRENT item is the last of the video's dialogue
  chain (next item is not `text`), and auto-advance governs this step
  (normal auto mode, or a play-all-routes burst - the zero-interactivity
  experience is auto), the hold is
  `max(holdMs, minPlaySeconds*1000 - chainElapsedMs)` where
  `chainElapsedMs` is the machine-time since the chain's video item
  became current (the same bookkeeping `setSettings` re-arm uses;
  deterministic ms). The chain plays through its dialogue normally
  while the video runs; only LEAVING the chain waits.
- Manual advance (space/wheel) and skip stay immediate - the floor
  exists so viewers SEE the video in auto; a reader pressing tab chose
  speed. (The first implementation also gated skip's leaving step on
  the floor; corrected - the README's "manual advance and skip stay
  immediate" is the rule.)
- `holdSeconds` interaction: `holdSeconds` remains the whole-item
  display gate for standalone videos; `minPlaySeconds` concerns chain
  exit. Both on one item: chain exit honors BOTH (max of requirements).
  Outside chains `minPlaySeconds` has no effect beyond the existing
  gate (documented; validator only checks type/positivity).
- Renderer: no change to video playback (background play already
  continues under chains); the wait is purely machine timing.
  `videoEnded`-driven completion of standalone videos unchanged.
- The field is per-video-item, not per-file: shared files may set
  different floors.
- Demo: extend the fixture with an item `stroll-025` (~6 s clip, cheap
  frames) carrying the chain's first line + 2 short dialogue items,
  `minPlaySeconds: 4.5`, placed before the branch demo so the story's
  auto-advance plays through it; verify steps 43-44: auto leaves the
  chain at ~4.5 s, not the text sum, with the dialogue advancing under
  the video, and skip through it stays immediate.

## Phase 16: Player feedback from the playable demo (2026-11-01, user)

The user played `.tmp/pkg-demo` and filed thirteen points. Grouped into
one checklist item per subsystem; these points also open the Phase 7b
deferred overlay styling.

Styling:
- All overlay text centers, dialogue and thought alike; the choice
  prompt and route rows center too.
- A thought renders pastel-blue; when a thought belongs to a named
  character the speaker name still shows (it does not today).
- Reading-speed config becomes minus button, draggable slider, plus
  button, current speed in smaller text right of the slider.

Navigation:
- One space press advances exactly one step, and one wheel tick moves
  exactly one step, forward and back. Investigate the real behavior
  first (auto-mode space may settle without moving; check wheel tick
  pixel thresholds), then make one action mean one step. Auto mode's
  own hold-then-advance is untouched.
- Scrolling (wheel) or tab-skipping onto a decision's `after` item
  SHOWS the choice overlay when the decision is unresolved, instead of
  passing it invisibly.
- Tab skip now PAUSES at a decision (shows the overlay, waits for the
  pick) instead of auto-resolving it; after a pick the player stays in
  manual mode rather than resuming the burst, so the reader is never
  swept past the start of a route they just chose; play-all-routes
  remains the no-pause path.

Branches:
- Re-picking the ending route "Turn them down" currently loops the
  same decision with no exit. Rule: once ANY route of a decision has
  completed, every re-opening of that decision offers the
  "Return to main route" option whenever a continuing route exists,
  whatever result the just-played route had. The ending-loop is
  thereby escapable.
- The seen mark on a route row means the route was PLAYED (items
  became current), not that the decision fired; scrolling back after
  taking one route must not show the other as seen.
- Play-all-routes reportedly played no branches at all on the demo:
  reproduce, fix, and make the journey legible - a flash announcement
  when a route starts ("Route: <label>") and when time jumps back to
  try another ("Back to try another route"). Without play-all,
  picking a route flashes "Route: <label>" once at entry too.
- Continuing-route semantics stay: "Late, over coffee" continues to
  the main route by design; after an ending, `e` surfaces unseen
  route content (see below). Documented in CREATE.md.

Machine bugs to reproduce and fix:
- `e` at the end of content does nothing even though route content is
  unseen; it must land on the first unseen item (routes included).
- New `e` rule (2026-11-01, user): when everything has been seen,
  `e` shows the ENDING content; with multiple endings (branches), the
  most recently seen one. Needs last-ending-touched tracking (the
  ending = the final settled item of an ending route or the array
  end), persisted with the resume context.
- Auto-forward after viewing to the end and wheeling back to the start
  stalls at the range-video item `part-012`: a navigated re-entry into
  a video must replay and complete honestly under auto mode.
- `playAllRoutes` resets to off after reload; it must persist like the
  other settings.

Second round of demo feedback (2026-11-01, user):
- Video re-watch does not replay: after passing one or more videos,
  wheeling back BEFORE them, then advancing forward again with space
  or auto, the videos no longer play (poster only). A forward
  re-entry into a video at the seen edge must play it again, exactly
  like first arrival. Root-cause against the Phase 16.9 gate change
  (`mediaGateSatisfied`) and the renderer's video play trigger: the
  likely culprit is that the play path is skipped when the cursor
  re-enters a video already below/at the edge. Ensure the renderer
  plays on any forward current-item set, independent of the gate.
- New config option "Reset progress" that clears ALL saved state for
  the content (resume position, seen/visited, played routes,
  bookmarks, settings) to restore the "first ever play" experience,
  including the first-load key-help overlay. Selecting it opens a
  confirmation box ("Are you sure? reset / cancel"); nothing is
  cleared until confirmed; cancel leaves state untouched. After
  confirming, the app behaves as a fresh profile at item 1 with help
  shown.

## Phase 17: Converter media organisation into subfolders
(2026-11-01, user)

Real games have hundreds/thousands of media files; putting them all
in one output folder is unwieldy and can choke macOS Finder. The
converter should spread extracted media across subfolders so no single
directory holds too many files.

Superseded by Phase 25: converter media now lands at
`media/<h[:2]>/<h>.<ext>`, named by the sha256 of the shipped bytes;
the `assets/` name-based buckets and `--flat` below are gone. The
subpath support (schema, validator, player, package-proof) stays.

- Bucketing by a deterministic prefix of the file name - a short hash
  prefix (or the leading chars of the file's basename) chosen so the
  same input always maps to the same subfolder. Keep it shallow
  (e.g. `media/ab/…` with a 2-char prefix = 256 buckets); the plan is
  a single flat sharding level, not a trie, unless a bucket still
  overflows.
- The content schema/validator/player must already treat `file` paths
  as relative subpaths (they do - ids map to files under `assets/`);
  confirm media `file` values may include a subfolder (`assets/ab/
  <id>.jpg`) and that the player resolves them from the folder root.
- The player's build-ledger, missing-file checks, and the
  `package-proof` "everything referenced exists" walk must follow the
  subpaths. The manifest validator's filename rule must accept an
  optional subpath while still forbidding `..`/absolute paths.
- Determinism preserved: same input -> same bucket (hash of the name,
  not a counter). The demo fixture may stay flat (small); the
  converter path is what shards.
- Update docs (content-format, extracting) and add a converter test
  asserting shard placement is stable + all referenced files exist.

## Phase 18: Second demo-feedback round (2026-11-01, user, after config reset)

- `e` gains a resume step (user point: after wheeling back, `e`
  jumped past where they had stopped reading): when the cursor is not
  at the LAST-SHOWN item, `e` goes there first (resume reading where
  you left off). From the last-shown position, `e` keeps the existing
  behavior: jump to first unseen (route-aware), repeated presses step
  unseen; all-seen still shows the most recently seen ending.
- "Return to main route" rule refined (user points: offered at a
  branch start; jumped past an unplayed continuing route; "Enter
  returns" hint shown when invalid): the option exists only once the
  decision's CONTINUING route has been completed at least once - a
  continuation you have not seen is not a place to "return" to;
  picking the continuing route is the way forward. The Enter hint
  renders only when the row exists.
- Arriving at a decision's after by navigation re-opens COMPLETED
  decisions too (seen marks, plus return row per the rule above), not
  only unresolved ones - scrolling back from the end must surface
  every decision point, nested included.
- Navigation is never trapped by a choice overlay: a wheel notch
  (either direction) closes the overlay - fired, arrival, or
  re-offer - and moves as usual. Only keys choose or dismiss.
- Skip never reveals unseen content: the skip burst advances only
  through seen items and stops ON the last seen one; from a fresh
  start tab does nothing at all. `skipAll` unchanged (it may reveal).
- Endings offer the way onward: when an ending displays and unseen
  content remains, a quiet standing hint appears ("Some content is
  still unseen - press e."); gone when everything has been seen.
- Play-all legibility: the back-in-time jump gets a dedicated
  interstitial (black screen) held ~2.5 s before the new route
  starts: the decision prompt, the route just completed, seen marks
  for every route, and the route now starting highlighted. Route
  entry pills lengthen to ~1.6 s. (Superseded in Phase 19: the choice
  screen itself shows the countdown; the interstitial is gone.)
- Demo meta pass: the fixture gains short meta text items explaining
  the intent at each demo feature (ranges, loopStart, minPlay,
  chains, the branch map - what continues, what ends, what nests,
  how to replay routes) so a first-time player can tell demo intent
  from behavior; docs list the demo's features; driver strings
  resync.

- Demo and end-to-end tests rebuilt rather than patched (user,
  2026-11-01): the old 47-step driver was one stateful sequence welded
  to the old demo's item order and text, so every demo change cascaded
  through it. The new demo is all-explanatory text, one section per
  feature; the new suite is independent scenarios on fresh profiles,
  each step of the old driver mapped to one of them.

- History rollback replaces index-order wheel walking (user,
  2026-11-01): the wheel walked seen items in array order, so after two
  routes scroll-back interleaved them in file order, and a choice screen
  was never its own step. The record of screens actually shown is now
  what the wheel replays (see docs/progress.md Phase 18). Superseded by
  Phase 27: the wheel walks the story order along the last picks.

### History rollback spec (Phase 18, user-confirmed 2026-11-01; superseded)

Superseded by Phase 27, "Timeline navigation" (user, 2026-11-03): the
wheel now walks the story order along the last pick at each decision,
`e` goes to the furthest screen read, and the reading-history record
(with its cap, Phase 26 future copy and `gap` entries) is gone; old saves
carrying it migrate automatically. Kept below as the record of what
Phases 18-26 built.

- The machine keeps a HISTORY: the ordered record of screens shown while
  reading. An entry is either an ITEM screen `{ index, stack }` (the item
  and the route frames open when it showed) or a CHOICE screen
  `{ decision, stack }` (a decision's overlay as it opened: first fire,
  route-end re-offer). A position `pos` points at the entry on screen;
  normally the last.
- Reading appends: every forward show (Space, auto, skip steps, a pick,
  the return row, a continuing route's join, play-all auto-picks) and
  every overlay open. Navigation that is not reading (`e`, a bookmark
  click, a resume landing) appends its landing too, so the record stays
  what was on screen. Phase 26 (user, 2026-11-02): when the landing's
  screen is already on record, the screens recorded after its latest
  showing are appended after the landing as its future (`pos` stays on
  the landing), so reading on replays them and `e` reaches the furthest
  point read rather than doing nothing.
  When the landing is a seen screen the record no longer holds (the cap
  dropped it, or a one-entry resume record never showed it), the
  record's end is appended again after the landing as a GAP entry: the
  furthest point read, with the screens between unrecorded. `e` goes to
  it; reading on from the landing records each screen just before it,
  so it stays the end through any picks (the record cannot tell a fork
  without the screens in between), until the reader reaches that same
  screen by reading (the gap closes), reads on from it, or jumps again
  (a new landing's gap copies the end once more). A second `e` at the
  end does nothing, as always. A `u` landing is new reading and becomes
  the end as before. The flag persists on the entry (`gap`).
- The wheel moves `pos` only: back/forward one entry, clamped to the
  record; it shows the entry exactly - an item with its stack restored,
  or the choice screen in full (the same panel, current seen marks and
  return-row rule) - and marks nothing played (Phase 22: it does put
  back that screen's played-this-pass record). A pick from a replayed
  choice screen is a real pick.
- Reading from `pos < last`: if the next screen equals the record's next
  entry, `pos` just advances (replay); otherwise the record after `pos`
  is dropped and the new screen appended (Ren'Py-style fork).
- `e` = go to the end of the history (`pos = last`), showing that entry;
  a no-op when already there. No unseen-content jumping, no ending
  lookup (the end card and `u` find unseen content; see
  docs/content-format.md).
- Persistence: the record and `pos` ride in the machine context (capped,
  oldest entries dropped first, e.g. 5000); a save without one restores
  a one-entry history at its landing.
- What stays: the seen set, played/completed routes, the return-row
  rule, skip-never-reveals (skip walks forward reading, not history),
  and bookmarks (a bookmark click is a jump that appends to the
  record). Phase 22 adds one record that does move with `pos`: the
  routes played this pass, which each entry stores and showing it puts
  back.

## Phase 19: Third demo-feedback round (2026-11-02, user)

- Play all routes shows the choice (supersedes Phase 18's back-in-time
  interstitial, user option 3): every decision, first fire and each
  re-offer, shows the real choice screen with a status line and a
  draining bar counting down for the screen's reading time at the
  reader's speed (never under 2.5 s); then the picked row is
  highlighted ~0.7 s and the route starts. Routes go shortest first
  (fewest items), the continuing route last. A re-offer leads with
  "Back in time: <route> done.". Space takes the pick at once; a digit
  or click picks another route. In a skip-all burst there is no
  countdown, only the highlight, and the burst carries on. The choice
  screens are recorded in the history; a replayed one waits, a reload
  onto the live one counts down again. Turning play-all on over a live
  choice starts its countdown; off cancels it.
- `c` works everywhere: the settings screen opens over a pending
  choice (the choice waits underneath, its digits and rows are inert,
  a play-all countdown freezes and restarts when the screen closes)
  and over the key help (`c` replaces it). Only the reset box blocks
  `c`; `t` still cannot open over a choice or the help (`t` is gone
  since Phase 35).
- Settings screen clarity: "Skip all" with an On/Off switch read as
  if turning it on starts skipping. The two skip settings now sit
  indented under a "When Tab skips" heading, as "Skip unseen content
  too" (`skipAll`) and "Play videos in full" (`skipPlaysVideos`); every
  control stays in one column. Play all routes gets a one-line note:
  "choices pick themselves after a countdown".

## Phase 20: Fourth demo-feedback round (2026-11-02, user)

- `a` counts time already shown (user option a): turning auto-forward on
  waits only for the rest of the screen's reading time, measured from
  when the screen first appeared (time under help or settings counts),
  so `a` on a screen already read moves on at once.
- Play-all choice highlight and reading time: the route play-all will
  pick is highlighted from the start of the countdown (`.choice-next`, a
  softer form of the `.choice-picked` look that takes over for the last
  0.7 s). The countdown counts every word on the screen and adds extra
  comprehension time for choice screens:
  `max(AUTO_PICK_MIN_MS, (chars * msPerChar + CHOICE_BASE_MS +
  CHOICE_PER_ROW_MS * rows) / readingSpeed)`, with `CHOICE_BASE_MS`
  1500, `CHOICE_PER_ROW_MS` 1000 and `AUTO_PICK_MIN_MS` 2500
  (`player/src/machine/choicetext.ts`). The words are the prompt, the
  status line with its "Back in time: <route> done." lead, each route
  label with its `seen` marker and the return row when drawn; the key
  hint and row numbers are left out. The audit found the old countdown
  missed the "Back in time"/"done." words, the status line and the
  `seen` markers: the demo's outer choice went from 4.5 s to 9.7 s
  (re-offer 5.6 s to 12.4 s), the nested one from 5.5 s to 10.7 s
  (re-offer 7.4 s to 14.1 s) at 1.00x.
- Auto-forward on/off message: turning auto-forward on shows a brief
  pill ("Auto-forward on"), using the same pill mechanism that shows a
  route's name on entry. Every way it turns off (`a` again, a click or
  key that stops it, Tab, a choice or the end, a panel, anything else
  in the code) shows "Auto-forward off". No pill when nothing changed.

## Phase 21: Progress that survives moving the game (2026-11-02, user)

Progress stays saved automatically in the browser (IndexedDB); these
make it independent of the folder's path and portable between browsers
and machines (user chose a and b).

- Story ID: the manifest gains a stable `storyId`. The converter derives
  it from the Ren'Py project (`config.save_directory`, else
  `config.name`, else the project folder name, slugified); the demo
  assembler and fixtures write one too. The player stores state and
  bookmarks under the story ID, falling back to the folder URL when a
  manifest has none. Progress already saved under the folder URL is
  carried over to the story ID on first load, so nobody loses it.
  Moving or renaming the folder keeps progress in that browser.
- Game name on the Esc screen: the manifest gains an optional `title`,
  shown at the top of the Esc help screen and as the page title.
  Default from the Ren'Py project (`config.name`, else the project
  folder name); the game maker overrides it with the converter option
  `--title` or by editing the manifest, and likewise the story ID with
  `--story-id`. No title, no heading.
- Export / import progress: the `c` screen gains "Export progress"
  (downloads `<storyId>-progress.json`: reading position, settings,
  help-seen, bookmarks) and "Import progress" (file picker). Import is
  for moving to another browser or machine: it checks the file is this
  story's (else a clear refusal), confirms, replaces this browser's
  state for the story, and reloads. From then on state is saved
  automatically in the browser as usual.

## Phase 22: Progress note on the settings screen (2026-11-02, user)

- The `c` screen's Progress group gets a short note saying progress
  saves in this browser automatically, and Export / Import are only for
  moving to another browser or machine.

- Rolling back restores the routes (user, 2026-11-02, option 2 "split"):
  after play-all had finished every route, wheeling back before the first
  decision and going forward skipped the choice and every route, because
  the played record never rewound and the all-played rule closed the
  decision. There are now two route records:
  - Seen routes (`played` / `completed`, cumulative, never rewound) drive
    the rows' seen marks, the return-row rule, the end card and `u`,
    exactly as Phase 18 specifies. Ren'Py also keeps chosen-menu marks
    across rollback.
  - Played this pass (`passRoutes`) rewinds with the reading position.
    Every history entry records it where it changed. The wheel, `e`, a
    resume and a bookmark restore it as of that screen; the bookmark's
    own record is used, not merged. It drives only the route flow:
    play-all's next pick (shortest not played this pass first, the
    continuing route last, never the return row), whether a route end
    re-offers, and whether a pure menu closes (the all-played rule).
  - It only grows during forward play, so within a pass play-all enters
    each route of a decision at most once and always terminates.
  - Going forward from a rolled-back position is live play. Each screen
    that matches the next recorded entry, pass record included, just
    advances the position, so a repeat run keeps the record intact. A
    wheel step forward only replays the record, and a replayed choice
    waits as before.
  - So after a rollback the repeat run is the first one again: the
    choice shows (with its countdown under play-all) and every route
    plays again. The rows keep their seen marks, and the return row
    shows once the continuing route has ever been completed. Under
    play-all the countdown counts that row like any drawn word. A
    manual reader sees which routes are seen and can pick an unseen one,
    even on a pure menu whose routes have all been seen.
  - In-story re-arrival (a route end re-offering its decision, `goTo`)
    keeps the all-played rule: only moving the reading position resets
    the pass.
  - Saves from before this record read it as their played routes, the
    old behaviour.

## Phase 23: Upgrade guide (2026-11-02, user)

- CREATE.md "Upgrading to a newer Kinetic": replace only `index.html`
  and `app.js`, validate; re-extract (same `storyId`) only for converter
  fixes or a rejected folder.

## Phase 24: Interaction-free polish (2026-11-02, user)

- No text change at the play-all pick: the status line ("picks in 1 s",
  never 0) and hint stay as at the countdown's end; only the row
  highlight changes, then the route starts.
- Play all routes on by default (an interaction-free kinetic game); a
  saved Off stays Off; Reset restores On.
- "Reading speed" is named for auto-forward ("Auto-forward speed"),
  noting it also paces play-all's countdown.
- Clicks no longer close the settings screen or the Esc help (keys do);
  `t` unchanged (gone since Phase 35). Hints say "or" in words for alternatives and use "; "
  between clauses, never "·".

## Phase 25: Reproducible, content-addressed media (2026-11-02, user + converting agent)

Source: feedback from an agent converting games (a corpus game),
forwarded by the user; survey of today's converter in that phase's
items. Decisions (user, and the converting agent where the user passed
its answers on):

- Every shipped media file is named by the sha256 of its shipped bytes,
  `media/<h[:2]>/<h>.<ext>`, posters included. `media/` is the one
  fixed folder name (user, matching the converting agent's layout).
  This replaces Phase 17's `assets/` name-based buckets and `--flat`. Not a mode or option; no backward
  compatibility or migration for old folders.
- Reproducibility is the requirement: the same game gives the same bytes
  and paths on any machine. Encoder tools are pinned: Pillow and
  imagecodecs (libjxl, replacing a system `cjxl`) in requirements.txt; a
  setup script fetches a pinned static ffmpeg per OS/arch with checksum;
  encoders run single-threaded with bitexact settings. A golden-hash
  self-test runs at setup and at converter start; on any mismatch the
  converter refuses to run, naming it.
- Images: lossless JPEG XL when it is smaller and the player shows it,
  else the original. WebP (and other pixel formats) decode to pixels,
  encode lossless, and must decode back to identical pixels. JPEG uses
  JPEG XL's JPEG recompression and must reconstruct the original JPEG
  bytes exactly. Animated images keep their animation (animated JXL only
  when verified, else the original). `.jxl` sources ship (today they are
  skipped).
- MKV videos are copied unchanged, whatever the codec. (Superseded by
  Phase 26's one video rule: an MKV no target browser plays now
  transcodes.)
- A ledger records, per output: source (loose path, or archive plus
  member), source sha256, each step with parameters, tool versions,
  output sha256. Poster recipes are recorded; a failed poster drops the
  item instead of silently using the video as its poster.
- Decoder hook `--decoder MODULE:FUNC` (shipped with the game's
  conversion package, not built into Kinetic): called with the complete
  bytes of every loose file and archive member before format detection;
  returns bytes, or `None` for unchanged; raising on recognised but
  malformed data fails loudly, never a silent skip. The ledger records
  original and decoded hashes, hook identity and its code hash.
- `kinetic-media` (separate entry point, same package): `ship` converts
  a list of sources without parsing the story, so game-specific helpers
  can delegate media; `rebuild` reproduces a folder's media from its
  ledger and the original files, verifying hashes, and exits non-zero
  on anything missing, unsupported or mismatched.
- A converter-side cache (source hash + recipe + tool versions) makes
  re-runs skip encoding.
- Several episodes become one Kinetic game: one continuous story
  (episode 2 follows episode 1) with one media folder; identical media
  is stored once.

## Phase 26: One video rule, reused media files (2026-11-02, user + converting agent)

- One video rule (user, superseding Phase 25's MKV bullet; itself
  superseded by the measured rule below): a video some target browser
  could play shipped byte-identical, anything else transcoded.
- Video playability measured, not assumed (user, 2026-11-02): files
  must play in Safari and Chrome, and there is no format restriction
  of our own. A probe page of container x codec samples
  (`.tmp/video-probe/`, decoded frames counted) ran in Safari 26.6.2 on
  an M2 and headless Chrome 156; the user agreed the rule from it.
  Video track only (the player plays videos muted). Keep byte-identical
  when both play it: H.264 in MP4/MOV/M4V/3GP; HEVC tagged `hvc1` in
  MP4/MOV/M4V; VP9 in MP4/WebM/MKV; VP8 in WebM/MKV. Remux without
  re-encoding (stream copy of the video stream into bitexact faststart
  MP4, ledger step `remux` with its `reason`, re-run by `rebuild`) when
  only the container or the HEVC tag fails: H.264, HEVC or VP9 in MKV,
  AVI, MPEG-TS, MPEG-PS, ...; `hev1` becomes `hvc1`. Re-encode to H.264
  MP4 only when the codec fails in either: AV1, MPEG-4 Part 2, MPEG-2,
  MJPEG, ProRes, H.263, Theora, FFV1, VP8 in Ogg, anything unknown. The
  container is probed (MP4 brand incl. 3GP brands, EBML DocType,
  ffprobe format), never taken from the name; the shipped extension is
  the true container's (`mp4`, `mov`, `m4v`, `3gp`, `webm`, `mkv`). The
  schema and validator accept any video extension (images keep their
  browser format list); the player never checked one.
- An existing `media/<h[:2]>/<h>.<ext>` in the output folder is verified
  and left untouched (it may be hard-linked elsewhere); one whose bytes
  do not match its name is an error naming it, never overwritten
  (kinetic-extract, `kinetic-media ship`, `kinetic-media rebuild --out`).

## Phase 27: Timeline navigation (2026-11-03, user)

Supersedes the Phase 18 history rollback spec and its Phase 26 future
copy and gap rules: a history replay took the reader along their
reading order (a bookmark visit at 2% scrolled forward back to 60%),
which the user rejected.

- The wheel walks the STORY ORDER, not a record of what was shown.
  Back from 2% goes towards 1%, forward goes past 3%; after `e` back to
  60%, back goes to 59%. Choice screens are steps of their own that
  the wheel passes through like any screen (user, 2026-11-03: scrolling
  never halts at a choice): shown with the route the walk takes
  highlighted (the `.choice-next` look), going back the route that had
  been taken, going forward the route about to be taken.
- Branches: the machine remembers the LAST PICK at each decision
  (persisted). The wheel follows the last-picked route through a
  decision, so it walks back and forth along the path last taken. With
  no known pick it takes the longest route (most items) that has seen
  content. A returning route leads back to its choice screen, and the
  walk continues past the choice along the route that continues.
  An ending route's end stops the walk.
- The wheel shows only seen screens; forward stops before an unseen
  one. It marks nothing seen or played. Reading on (Space, auto, a
  pick) from a wheeled-to screen simply continues from it: no fork, no
  replay record.
- `e` (user option a, 2026-11-03) = the furthest screen read in story
  order: the highest seen item, shown with its enclosing route frames.
  It moves only when the reader reads past it; revisiting earlier
  screens or trying another branch never moves it back. A no-op when
  already there.
- Play all routes: the played-this-pass record keeps the Phase 22
  split (seen marks stay, the pass rewinds). Wheeling back to a screen
  puts back the pass as of that point in story order: decisions after
  it (and not enclosing it) count as unplayed this pass, so reading on
  replays their choices and routes.
- Saves migrate automatically: a stored context or bookmark with the
  old reading history loses it (the record is dropped on load and not
  written again); the last pick per decision is derived from the old
  record (the latest route entered at each decision) and the current
  route frames. Seen marks, played routes, bookmarks and the current
  position are kept. No user action.

## Phase 31: Branch map (2026-11-06, user)

The route map proposal the user approved on 2026-11-01 ("a key opens the
decision tree with seen/unseen marks; clicking a decision or route jumps
there"), built now, zoomable and pannable.

- Data: only what the player already has: the manifest's `branches`
  (question, routes and labels, `result`, `continuingRoute` /
  `continueAt`, nesting) resolved exactly as the machine resolves them,
  and the reader's state in the machine (seen set, played and completed
  routes, last pick per decision, cursor, open choice). No converter or
  manifest change: existing games get it by the normal upgrade (replace
  `index.html` and `app.js`).
- Shows: each decision as a box with its question; its routes as pills
  with their labels, stacked down from the decision, each followed by its
  own line (nested decisions inside); the routes that continue or return
  meeting at a join on the decision's row, the line carrying on from
  there (at `continueAt`, or past a pure choice's menu region); ending
  routes in an end mark. Stretches without a decision collapse to one
  line with their screen count. Per reader: decisions reached (their
  `after` item seen) or not (faded, inert); each route not seen, partly
  seen (entered, or any screen seen) or played (completed, or entered
  with its last screen seen); the last pick at each decision outlined
  (the route the wheel follows, Phase 27); a "you are here" marker on the
  start dot on the story's first screen (Phase 33), on the
  stretch holding the screen shown, on an ending's (or the story's)
  end square when the screen shown is that line's last, or before the
  decision whose choice screen is up. Labels truncate; the full text and status show on hover
  or focus.
- Layout for a large game: the main line wraps into rows like lines of
  text, left to right then down. A row holds whole top-level segments
  (the stretch before a top-level decision plus that decision's whole
  subtree; a subtree is never split across rows). The row width is the
  one, of 49 tried between the widest segment and everything on one row,
  whose whole layout comes closest to the map view's aspect (the view's
  shape at the open; laid out again only when that shape changes by
  more than about 30%), so a fit fills the screen. A continuation
  connector runs from each row's last join, out right, back left through
  the gap under the row, and into the next row's first stretch with an
  arrowhead. A story with one top-level decision (the demo) stays one
  row.
- Short connectors: everything a route nests lies right of its nested
  decision's box, so the column under a tall route's pill is empty. An
  ending route (it draws no line to the join) goes on the first row under
  its decision where its pill, line and end mark clear that column,
  rather than under its tallest sibling; routes that continue or return
  still stack under everything, in manifest order, since their lines run
  to the join. When a tuck draws a decision's routes out of manifest
  order, that decision's pills (and their tooltips and aria labels) carry
  their choice numbers ("3. End the story"), so the order stays legible;
  in order, no numbers. In the demo, route 2 (an ending) now sits on the
  row right under route 1, beside the nested decision's second route.
- Opening and closing: `m`/`M` toggles it (the key table, a help row,
  and a clickable M entry on the Esc screen; to keep that screen at 12
  rows, 3 full rows of 4 or 2 of 6, with Reset in view at 800x600, the
  two decision-key rows merged into one, `1-9 0 ↑↓ Enter`, "at a
  decision: pick a route; 0 returns to main route"). Over the Esc screen it
  replaces that screen, as `t` does, so the next Esc returns to the game;
  over the bookmark list it swaps the list for the map, and `t` over the
  map swaps back. (Phase 35 removed the list and `t`: the map is the one
  screen besides the Esc screen, and the Esc screen keeps 11 rows.) It opens over a pending choice (the map moves the
  reader, like the wheel); Esc or `m` closes it. While it is open the
  machine is paused like under the other panels, and the story's keys
  and wheel are inert.
- Zoom and pan: the wheel and a trackpad pinch zoom around the pointer
  (ctrl+wheel, and Safari's gesture events); a drag pans; the arrow keys
  pan and +/- zoom; F or 0 fits the whole tree; C (and the Centre
  button) recentres on "you are here". It opens at Fit the first time
  and then where it was left (Phase 33).
  Fit fills the view less a 32 px margin, capped only by the zoom-in
  limit, and a fitted view refits when the window resizes (fullscreen
  included). Dragging never selects text. While open the map owns the
  wheel.
- Jumps use the machine's own operations: a reached decision opens its
  choice screen exactly as a wheel step onto it would (the new
  `showChoice`, which is the wheel's own screen landing, inert unless the
  decision's `after` item was seen: no marks change, the last pick
  highlighted); a route of a reached decision is entered by a real
  `choose()` from that screen (marked played, its last pick, its first
  screen seen, its route pill shown). Unreached decisions and their
  routes are drawn but inert. A jump closes the map before the route
  pill shows. No `#flash` pill is drawn over the map: opening it drops a
  pill still holding (and any queued), and none shows while it is up
  (the choice screen's pill gate, `coverChanged`).
- Scale: the layout is computed once per manifest (and view shape),
  linear in decisions and routes times nesting depth, never in items. SVG, three layers: at a readable zoom only
  the nodes and lines within half a view of the visible area exist
  (culled, redrawn when the view leaves that area); below a scale (0.6;
  0.3 for a tree of 200 nodes or fewer) labels go and the whole tree is
  drawn as one path per look; the marker stays in screen space. Measured
  with `npm run perf:map` (docs/perf.md, "Branch map").
- Spoilers (2026-11-06, user): a header switch, "Spoilers: Off" /
  "Spoilers: On" (aria-pressed, styled like the Esc screen's On/Off
  toggles), and the map-only key S (named in the button's hover title,
  Phase 33). Off by default.
  While off, the question of every decision not reached and the labels of
  all its routes (nested decisions under it are not reached either, so
  theirs too) are replaced by "Decision not reached" and "Unseen route"
  (a tucked, numbered pill keeps its number: "3. Unseen route") in the
  SVG text, the aria labels and the tooltip; the real strings are never
  put in the DOM (a hidden tooltip keeps no text). A reached decision's
  routes keep their labels, played or not: its choice screen already
  showed them. Counts, marks, status lines, layout (boxes are fixed
  sizes, never sized by their text), clicks and "you are here" are the
  same either way; a flip redraws the text only, the view unmoved. On:
  everything, as before. Stored as the `mapSpoilers` reader setting
  (`MachineSettings`, which the machine itself ignores), so it persists
  with the other settings and rides in exported progress. The rule is
  `MapMarks.hidden` (mapmodel.ts `markMap`, from `MapReader.spoilers`);
  `promptText` / `routeText` give the text the map may show.

## Phase 33: Branch map simplification (2026-11-06, user)

- Marker on the start: on the story's first screen (a first load, and
  the boot after "Reset progress", which deletes the record and reloads)
  the "you are here" point is the start dot itself (mapmodel.ts
  `hereOf`). Before, it was the first screen's place along the first
  stretch, `x0 + width * 0.5 / n`, half a stretch right of the dot when
  the first stretch is one screen (2.6 world units, about 2 to 8 px, in
  the demo's 23-screen stretch).
- Default view and memory: the first open, and any open with nothing
  remembered, is a Fit. After that the map reopens at the view it was
  left at, across closes and reloads. Stored in the story's state record
  as `PersistedState.mapView` (storage/types.ts `SavedMapView`: the
  layout signature, whether it was a Fit, the world point at the view's
  centre and the scale), beside the context and settings, so it rides in
  every state write; the map reports each painted view to the shell, and
  a close issues the write. Restore rules (mapmodel.ts `restoreView`):
  - a remembered Fit (F, the button, or the opening Fit untouched) opens
    as a fresh Fit for the window now;
  - otherwise the same world centre and scale, the scale clamped to the
    zoom limits for the window now, so the same window gives the same
    transform and another size shows the same place at the same zoom;
  - a view taken on another layout (`layoutSignature`, a hash of every
    stretch, box and pill position: another game version, or the rows
    wrapped differently for a very different window shape) opens at Fit;
  - "Reset progress" deletes the record, so the next open is a Fit.
  The marker still shows wherever it is; only C centres on it.
- Header: the title and three buttons, Spoilers (Off/On), Centre (was
  "You are here") and Fit, on one line. The hint and legend lines and
  the -, + and Close buttons are gone; the keys stay (+/- zoom, Esc or
  M close, the wheel and pinch zoom). Each button's hover title names its
  key: "shortcut: S", "shortcut: C", "shortcut: F" (0 also fits). The
  node tooltips (full text and status) stay. The map gets the freed
  height.

## Phase 35: Bookmarks on the branch map (2026-11-07, user)

The user approved prototype "B" ("cards on the line"; the shelves variant
was dropped): the bookmarks move onto the branch map, and the `t` screen
goes.

- Placement: each bookmark is a card (its thumbnail over its timestamp)
  centred on the story line at its screen's exact place, like beads on a
  string, in story order (two on one screen: oldest first). A bookmark
  inside a route sits on that route's line, nested routes included; one
  on a screen no stretch holds (between a choice's routes, say) goes at
  the end of the stretch before it, as the "you are here" marker does,
  never dropped. A stretch holding k bookmarks is as long as k cards side
  by side (`k * 290 - 10 + 28` world units) and a point along it runs
  from card to card, so the marker for a bookmarked screen is its card's
  centre; every row holding cards gets their room (101 units above the
  line, 115 below, the count line "N screens · k bookmarks" under the
  cards), the rows around it moving apart; stretches and rows without
  bookmarks keep the compact geometry (mapmodel.ts `buildMapModel`,
  `cardSlots`, `itemX`, `bandOffsets`).
- Compact structure: at 100% a world unit is a screen pixel sized by the
  cards, so a decision is a 40x22 node reading "played/total" ("?" before
  it is reached), a route a numbered pill; their full text and status are
  in the hover tooltip and aria label, where Spoilers still applies (a
  hidden route keeps its number: "2. Unseen route"). The label
  truncation helpers went with the long labels.
- Zoom: two presets with continuous zoom between them: Fit (F, or 0: the
  whole tree, cards scaled with it) and 100% (1: scale 1, a card at the
  old `t` screen's 280 px with its caption, none overlapping), zoomed
  about the view's centre. The zoom-in limit stays 3x (a compact tree in
  a big window stops there, centred). Header: Spoilers, Newest bookmark
  (N: the newest card centred at 100%; disabled with none), Centre, 100%,
  Fit, each with its instant "shortcut: …" hint. The remembered view and
  the Fit-by-default rules are Phase 33's; a change of bookmarked screens
  is a change of layout (its signature), so the next open after adding or
  deleting a bookmark is a Fit.
- Cards: the newest has the accent outline (2 screen pixels at any zoom)
  and a NEWEST tag. Below 0.7x the caption goes (the thumbnail fills the
  card) and a hover tooltip gives the time (at every zoom since Phase
  36, the time alone). A click opens the bookmark
  exactly as the `t` screen's row did (the record's context, converted
  to this manifest, through `importContext` with `mergeProgress`), closes
  the map and lands there; a press that moves 5 px is a drag and pans,
  even on a card. No key acts on a card (no Del, Backspace or Enter).
- Delete: hovering a card shows its × at every zoom, Fit included, drawn
  at a fixed screen size (24 px, down to 14 px on cards under ~80 px)
  in the card's top-right corner, with the instant "Delete this bookmark"
  hint (and no card tooltip over it). The delete is stored at once; the
  card stays as a ghost (a dashed outline at least a screen pixel wide;
  "Deleted" and an Undo button inside once the cards are big enough to
  read) until the map closes; Undo,
  a click anywhere on the ghost, the "Bookmark deleted · Undo (Z)" toast
  or Z (latest delete first) stores the record again. Storage is
  unchanged: an undo is `addBookmark` of the record read before the
  delete; no migration.
- `t`/`T` do nothing; the T row left the Esc screen (11 rows: 3 rows of
  4 or 2 of 6, Reset in view at 800x600); the M row is its only control.
  Removed: `mountBookmarkOverlay` and its CSS, `bookmarksKeyAction`, the
  list/map exclusivity, the list's README and help text. Kept in
  bookmarks.ts: the restore target, `mergeProgress`, the timestamp,
  `entryThumbSrc`, `shrinkStill`, and `cardPictures` (a card's picture:
  its capture, else the manifest still shrunk once per file per page, the
  file itself if it cannot be; the Phase 29 Safari fix), loaded a few at
  a time, the cards in or near the view first, then newest first
  (mapcards.ts `pictureOrder`).
- Rendering: the tree's SVG, the cards (HTML) and the marker live in ONE
  stage element under one CSS transform (`translate(x, y) scale(s)`, set
  once per frame), so lines and cards cannot drift apart. The prototype
  moved the card layer (its own `will-change` compositing layer, CSS
  transform) and the SVG's world group (an attribute transform, repainted)
  by separate writes; in Safari a drag sometimes moved only the cards
  until 1 then F redrew the SVG: the SVG's repaint was lost while the
  composited card layer moved on its own. With one transformed element
  there is no second layer to move; culling redraws repaint inside it.
  The view paints its own ground and isolates and clips what moves in it
  (`contain: paint`), so area the map leaves uncovered never holds stale
  pixels in Safari.
- Measured (`npm run perf:map`, 180 bookmarks over every route depth of
  the 570-decision game, docs/perf.md): opens 55-67 ms to cards painted,
  frames p95 16.7-16.8 ms. Checked by hand on a large real game (178
  bookmarks), not committed: the issues found there (a card tooltip over
  the × at Fit; a ghost at Fit a sub-pixel outline with 3 px text, its
  Undo too small to aim at) are fixed and covered by
  `bookmarkmap.scenario.mjs` with the demo.

## Phase 36: Card hover shows only the timestamp (2026-11-07, user)

- Hovering a bookmark card's picture or body shows the map tooltip at
  every zoom (Fit, 100% and between), ghosts included, with only the
  card's timestamp: `formatTimestamp`, the caption's text, on one line.
  Phase 35 showed it only below 0.7x, as "Bookmark <time>" (plus
  "(newest)") over "click to continue from here · × deletes it" (a
  ghost: "deleted · click or Z puts it back"). Over the × or a ghost's
  Undo their own hint speaks and no card tooltip shows; the tooltip's
  placement is unchanged. Undo stays with the ghost's Undo, a click on
  the ghost, the toast and Z. A card's aria label still reads "Bookmark
  <time>", with "(newest)" on the newest.
- The Esc screen's M row reads "branch map and bookmarks" (it was
  "branch map and bookmarks: click to go there").

## Phase 38: Routes that continue into the join (2026-11-07, converting agent)

A converting agent's story has one decision whose three alternatives
rejoin one long shared scene: in the source game each alternative jumps
into it. Kinetic lets only the continuing route reach `continueAt`;
every other route ends or re-offers the choice, so a reader with Play
all routes off who picks a short alternative is sent back to the choice
and must read the long continuing route to reach the shared scene.
Copying the shared scene after each route is not acceptable (duplicate
content that drifts).

- New route `result` `"continue"`: after the route's last item, flow
  proceeds to the decision's `continueAt`, as the continuing route's
  does. The validator allows it only on a decision with
  `continuingRoute`/`continueAt` (a pure choice has no join). On the
  continuing route itself it is moot, like the other results.
- Completion: stepping off a `continue` route's last item completes
  that route only. The continuing route is not completed by it, so the
  "Return to main route" row still appears only once the continuing
  route has completed (rule unchanged).
- Play all routes keeps its contract: every route of the decision plays
  once this pass, shortest first, the continuing route last, then
  `continueAt`, and the shared scene plays once. So under play-all a
  `continue` route's end behaves as a `return` route's end: it re-offers
  the choice ("Back in time: “<route>” is done.") while a route of the
  decision is unplayed this pass, and joins at `continueAt` once none
  is. The direct join, with no choice screen after the route, is what a
  reader with play-all off gets, every time.
- Passing the decision: a completed `continue` route has reached
  `continueAt`, so for `u`, the end card and every other "flow has
  passed this decision" rule it counts as the continuing route's
  completion does. Its last item is not an ending: no end card there.
- Timeline walk: a `continue` route's end leads forward to `continueAt`
  (story order, as the continuing route's does), not back to the choice
  screen. Walking back from `continueAt` takes the end of the decision's
  last-picked route when that route joins there, else the continuing
  route's end, else another joining route end that was read.
- Branch map: a `continue` route's end draws as a join into the
  decision's join point, like the continuing route's, not as a return.
- No closing-card feature: an author puts a `text` item at the route's
  end ("Later, at the office."), as for any route. Saves and bookmarks
  are unchanged: items and routes keep their ids.
- Route completion follows the route's current end. On restore, a
  completed route counts only if its `end` item is in the restored seen
  set, or flow left it past its end through a directly nested decision
  that is passed: one whose `continueAt` (or, for a pure choice, its
  menu region's fall-through) lies past the route's end, with a joining
  route completed that itself counts by this rule (inner decisions
  first), or for a pure choice every route played. Otherwise it is no
  longer completed (its played mark stays). Every completion live play
  produces survives a reload unchanged. Extending a route moves its
  `end` to a new, unseen item, so a reader who finished the shorter
  route is not offered "Return to main route" past the new content, and
  the decision is not passed until they read to the new end.

## Phase 39: The wheel steps back over unseen content (2026-11-07, user)

After a content update a back notch can do nothing. A reader who
finished a route before it was extended stands on its `continueAt`; the
story-order step back is the route's new end, which they have not seen,
so the wheel does not move (found in Phase 38; older than it). The same
dead end follows any content added behind a seen screen (a prequel, new
items inside a route) and a `u` or bookmark landing past unseen items.

- Going back, when the story-order step lands on a screen the reader
  has not seen, the wheel keeps stepping back through unseen screens
  and shows the nearest seen one. Each step back is chosen as now (the
  last pick at the decision, then the continuing route, then the plain
  step, then the first joining route) but without needing to be seen.
  With no seen screen behind, the wheel does not move.
- The last pick wins over a seen join: back from a screen that the
  decision's last-picked route joins into, the notch follows that route
  even when its end is unseen, to its last read item. So after Play all
  routes read Negotiate, Pay, then Contract, and Contract was extended,
  a back notch from the shared scene shows Contract's old end, not
  Negotiate's. Only when that route holds nothing seen do the other
  joins count.
- Forward is unchanged: the walk stops before the first unseen screen,
  where Space reads on, into the new content after an extension; `e`
  still returns to the furthest point read.
- Nothing unseen is shown or marked on the way.

## Phase 40: The Transit look and a roomier map (2026-11-08, user)

The user ran a speculative visuals pass (`.tmp/visuals`, never
committed) and chose "Scene - Transit" (`skins/s-grey-bold.css`, with
the designer's notes in `notes/s-grey-bold.md`): the Esc screen as one
contained sheet on an opaque grey, the choice screen over the blurred
story, the branch map on the same grey drawn like a transit diagram,
one gold accent, one switch, one capsule family. They compared the two
map node sizes live and chose the larger one.

- Text: the Esc screen's hint reads "Esc or Space closes" (it was "Esc
  or Space closes; click a setting to change it"). Map node tooltips
  drop their "click to ..." parts: a reached decision's status is "N of
  M routes played", and a route's drops "click to play it from its
  start" (an unreached decision's routes keep "decision not reached
  yet"). The aria labels carry the same text.
- Map layout: decisions 40x22 -> 52x28, route pills 24x18 -> 32x24,
  rows 34 -> 42, gap 20 -> 22 (`MAP_GEOMETRY`); node figures 11 -> 13 px,
  still centred in their node. Cards lose the caption strip (timestamp
  and NEWEST tag): a card is its 280x158 thumbnail, the newest keeps
  its accent outline, the hover tooltip still gives the timestamp, and
  the aria label is unchanged ("Bookmark <time>", "(newest)" on the
  newest). Rows holding cards get room for the shorter card, which
  stays centred on the line.
- Look: Transit's styles become `player/index.html`'s own, written as
  one set of rules (no override layer over the old ones), on top of
  the two changes above (no caption-strip styles, no 28-px-node
  workaround). With the user's changes to the sandbox version: key caps
  look as Transit's did before its last consistency pass (the filled,
  raised caps of `.tmp/visuals/skins-archive/scene2.css`), the choice
  numbers matching them; "Esc or Space closes" reads as plain text, not
  a capsule or button; the x of a card's delete button sits centred in
  its circle. Unchanged rules: the Esc screen hides the story (Phase
  13b); the choice screen shows the blurred story; nothing blurred,
  blended or animated inside `.map-view`; system fonts only (offline).
- Map lines: line and outline widths are screen pixels at every zoom,
  as the styles intend. In Chrome `vector-effect: non-scaling-stroke`
  does not undo the stage's CSS scale, so lines thin out at Fit and
  thicken past 100%. Far out, where rows come within a few pixels of
  each other, lines may thin with the zoom so the tree stays readable.

## Phase 41: One look at every zoom, two views (2026-11-08, user)

Zooming the branch map out past a threshold swaps its pieces: the
capsule nodes and numbered route pills become plain rectangles with no
figures, and the stretch counts go. The threshold is `labelMinScale`
(0.6x for a tree of more than 200 nodes, 0.3x for a smaller one). The
far view exists for speed: drawing every node as its own group made the
570-decision tree's later opens take 80-95 ms and its fitted view pan
at 50-80 ms frames (docs/perf.md, Phase 31), and the far view's one
path per look fixed that. The user finds the swap ugly and sees no
reason for it.

- The map's pieces look the same at every zoom: decisions and route
  pills keep their capsule shape, fill, outline, dashes, last-pick and
  reached marks, and their figures; stretches keep their counts. A
  zoomed-out view is the near view scaled down, with no change of look
  at any zoom.
- The far view may keep a cheaper way of drawing, but what it paints
  must match the near view at the same zoom. Leaving a figure or count
  out is allowed only where it would paint too small to see, so that a
  screenshot of the two drawings at that zoom shows no difference.
- Speed: opens stay within docs/perf.md's numbers for the 570-decision
  tree, and the near view's zoom frames keep Phase 40's cost. Panning
  and zooming between Fit and the old threshold need not stay fast:
  the second request below removes free zoom and pan, so Fit becomes a
  still picture.

Second request, same day: drop free zoom and pan. The map has two
views, and since neither pans freely, the fitted view no longer needs
to stay fast while moving.

- Band layout. At 100% a top-level segment of a big game is far wider
  than any screen (about 5,000 px in the 570-decision tree; a stretch
  holding 10 bookmarks is 2,900 px), so wrapping only between top-level
  segments (Phase 31, "Layout for a large game") cannot fit a width.
  The map wraps like the systems of a music score: the laid-out tree is
  cut into bands of a given width, every parallel line cut at the same
  x, and each band sits under the one before. A cut falls only where
  nothing straddles it on any line: never through a node, a pill, a
  card or a count; between two cards of a stretch is fine. A line cut
  at a band's right edge ends in a small "continues" tick, and resumes
  at the next band's left edge from a matching tick; the old
  continuation connector between rows becomes the same ticks, so there
  is one wrap mark. A band is as tall as what it holds; bands are
  `wrapGap` apart. The "you are here" marker, hit testing, tooltips,
  cards and counts follow their pieces into the bands.
- Two views, in place of free zoom and pan, chosen by one two-part
  header button, "Full size | Fit", whose pressed half is the current
  view; F switches between them (its hint "shortcut: F" on both halves).
  The 100% button and the 1 and 0 keys go.
  - Full size: cards at their 100% size, the bands as wide as the map view,
    so nothing runs off the sides. A map taller than the view scrolls up and
    down: the wheel or trackpad, the scroll bar, dragging the map (a press
    that moves 5 px is a drag, as now, so a click still opens a card or
    picks a node), and the up and down arrows, Page Up / Page Down, Home and
    End. Nothing moves sideways.
  - Fit: the bands' width and the scale are chosen together so the whole map
    is on screen at once, as large as fits, enlarging past 100% up to the
    existing 3x limit for a small map. Fit does not move: no scroll, no
    drag, the wheel does nothing. Its drawing may be optimised for a still
    picture, and opening at Fit stays within docs/perf.md's numbers with its
    counts and figures drawn (the first item left the 570-decision tree
    without bookmarks at 77-91 ms for a first open at Fit; the band layout
    added about 7 ms to every first open, from the cold cut and width
    chooser). A Full size open cuts at the view width, with no chooser.
  - No zoom other than these two: the wheel, a pinch, + and - and the
    left and right arrows no longer zoom or pan the map.
  - C (Centre) and N (Newest bookmark) switch to Full size and scroll so
    "you are here" or the newest card is in the middle of the view.
- Remembered view: the first open is Full size, scrolled so "you are here" is
  in the middle. The map remembers the last view (Full size or Fit) and, at
  Full size, where the reader left it, across closes and reloads (the shell's
  state record, as now): a scroll position if they scrolled since the last
  centring, or "centred" if their last move was C (or nothing yet), so the
  next Full size open centres on "you are here" again, wherever the reader has
  got to since. When the layout changes (a bookmark added or deleted, or the
  bookmarked screens otherwise different) a Full size open centres on "you are
  here" too. A window resize lays the bands out again for the new width: at
  Full size what was in the middle of the view stays there; Fit fits again.

## Phase 42: Even route spacing (2026-11-08, user)

The user, on a converted corpus game's map at Full size: the routes of some
decisions sit a wide gap apart and others a narrow one, even under one
decision with no bookmark inside it (route 1 to route 2 wide, route 2 to route
3 narrow), and where a band cut falls inside a decision the lines leave one
band at one set of gaps and enter the next at another, so the two halves would
not join if set side by side. The narrow gap looks better.

Cause: room for bookmark cards is reserved per row of a top-level segment,
separately in each band (mapmodel.ts `planBands`, `rowOffset`): once any card
sits on a row anywhere in a band's part of a segment, every row below it in
that part drops by a card's height, even under decisions far from the card;
and a band holding a different part of the same segment spreads its rows
differently.

- Route lines are spaced by what lies between them: a line sits one `rowH`
  below the line above it unless something that line or this one draws (a
  card, its count line, a node) overlaps it in x, and then only as far as that
  needs. A decision whose routes hold no cards, with cards on the main line
  before and after it, has all its routes `rowH` apart.
- Each line's offset is fixed once for the whole strip, before the cut, so a
  line continues at the same height in every band it crosses and the two sides
  of a cut would join edge to edge. A line is straight, so a card anywhere
  along it sets its offset along its whole length, in every band.
- Everything else stays: the look, band cuts only where every crossing is
  straight, bands sized by what they draw and `wrapGap` apart, endings tucked
  in, nothing overlapping, layout cost near Phase 41's (about 18 ms at 570
  decisions, 130 ms at 2,340).

Follow-up, same day: a straight line takes one height along its whole length,
so a card on a route in one band also lowers that route in the band before, a
gap whose reason is out of sight. The user leans to letting lines step, and
asked to compare both before choosing:

- a) One height per line, fixed for the strip (the bullets above), landed
  first: it is the groundwork for b and fixes the reported gaps.
- b) Stepped lines: each line runs at the lowest height it needs at each x,
  dropping where a card, count or node above needs the room and rising after,
  by a short S-bend in the branch curves' style; everything nested under a
  route steps with it. A cut never falls on a bend, so lines still join edge
  to edge at every cut, and no gap lacks a reason in its own band.
- The user picks between a and b on the corpus game staged with each, with
  screenshots side by side; b lands only if chosen.

The user chose a (2026-11-08). b was built and compared: it removed 60-75% of
the low-held line length on the corpus game but not all (a line stays low
after a cut until its first place to bend), its bends were steep, and dense
trees looked busier. b was dropped and is not in the code.

## Phase 43: Game apps, WebKit tests and test speed (2026-11-08, user)

A game opens by double-clicking `index.html`. The game then lands as a tab
in whichever browser window is in front, goes fullscreen only on the first
press, can drop out of fullscreen on Esc or reload, and the browser may still
show its toolbar in fullscreen. The user asked for an app-like way to play
that stays cross-platform and never meets a Gatekeeper check whose time grows
with the media. Prototypes in `.tmp/app-launch/` (2026-11-08), which the user
played on macOS and on Windows, settled the shape:

- macOS: a small app inside the game folder that shows the folder through the
  system WebKit (WKWebView, the engine Safari uses). It has its own name and
  Dock icon, starts fullscreen as a window (so Esc and reload keep
  fullscreen), and Esc belongs to the game. The app holds only its binary;
  the media stays beside it, so no check reads the media.
- Windows: a small exe inside the game folder that opens `index.html` in a
  Microsoft Edge app window (no tabs or toolbar), fullscreen from the start,
  under a profile used only by this game. Edge ships with Windows 10 and 11.
  Item 11 replaces the Edge window with the exe's own window over WebView2.
- `index.html` stays the fallback everywhere. A macOS Chrome launcher was
  built and dropped (the user, 2026-11-08): macOS gets the app or
  `index.html`, Windows the exe or `index.html`.

Facts the prototypes measured, which the items below rely on:

- Gatekeeper assesses only files that carry the quarantine flag. A folder the
  author builds locally has none, so the app opens with no check. A folder
  downloaded as a zip is quarantined. Its ad-hoc signed app is then refused,
  and App Translocation would run it away from its folder, so readers of a
  download use `index.html` (or clear the flag).
- The first time the app opens from Documents, Desktop or Downloads, macOS
  asks once for access to that folder. An ad-hoc signature changes with
  every build, so a rebuilt app asks again.
- WebKit fetches an image created off the page but decodes it only when it
  first paints, on the main thread: 106-126 ms for a 1080p JPEG XL in
  WKWebView. During a skip burst that stalled the picture at every such
  image. `img.decode()` decodes off the main thread (about 10 ms), and a
  later `<img>` with the same URL reuses the result. On one stretch of a
  converted corpus game, a 25 s Tab skip with "Play videos in full"
  off showed 97 of 275 pictures in WebKit before the change and 275 of 275
  after. Chrome went from 120 to 257 of 275.
- The scenario suite runs unchanged on WebKit through a WKWebView driver
  (`.tmp/webkit-driver/`). The driver uses an off-screen window and is
  configured the way the app configures its web view, so nothing appears on
  screen. On b196322: 325 checks, 319 pass, 3 PARTIAL (element fullscreen,
  which WKWebView has off) and 3 FAIL, all of them Chrome assumptions in the
  tests (`.tmp/webkit-driver/README.md`). The user expects some of the six to
  go with Phases 41-42.

The work, in order:

1. Test speed (the user asked for this first). The suite has got slow. Speed
   it up without losing coverage: every test and check that runs today still
   runs and can still fail. Baseline on 2026-11-08:
   - `npm test`: 5 s, 749 tests.
   - `npm run check`: 1 s.
   - pytest: 168 s, 528 tests in one process.
   - The scenario suite: about 8 min, 14 files run one after another
     (playall about 95 s, bookmarkmap 78 s, screens 76 s, branchmap 61 s).

   Candidate ways to speed it up:
   - run the scenario files side by side (each already starts its own
     profile);
   - wait for the state a check needs instead of sleeping a fixed time;
   - run pytest on several cores;
   - share expensive setup.

   Done means the same test and check counts, and the full suite passing
   twice in a row with no new flake.
2. Auto-forward after a restore. A creator session reported this, and a
   synthetic machine test with ten items reproduced it on b196322. Press `a`
   just after a reload: "Auto-forward on" shows but the restored item never
   moves until a press. README's `a` bullet promises that turning
   auto-forward on counts the time the item has already been on screen, so
   an item already read moves on at once. The cause is in machine.ts, which
   marks a restore landing `settled` and arms the hold only for an unsettled
   item, in both `setAutoAdvance(true)` and `resume()`. Two other paths hit
   the same bug: Space stopping a skip burst followed by `a`, and the Esc
   screen closing over a restored item while auto-forward is on.
   - The fix: turning auto-forward on arms the current item's remaining
     hold (from `itemShownAt`) even when the item is settled, which keeps
     README's promise. Closing a screen while auto-forward is on re-arms the
     hold fresh even when the item is settled, as it already does for an
     unsettled one ("the wait restarts from the moment of closing"). Two
     exceptions: no hold is armed while a choice is open, or when nothing
     follows the last item. The machine's interface docs for
     `setAutoAdvance` and `resume` change to match.
   - Tests and docs use only synthetic content. No game's names, paths or
     text enter the repo (the user).
   - Found while fixing it: with a pure choice whose routes run to the end
     of the item array, once every route has played the menu closes and the
     story ends on a route's last item, yet Space there steps into the next
     route's items. Space treats that point as the end of the story, as at
     the last item.
3. Decoding ahead: `render/visual.ts` `warmFile` calls `img.decode()` on each
   image it preloads (measured above).
4. Skip notices, and both modes on a choice screen.
   - Starting a skip shows the route pill "Skip on". Every stop shows "Skip
     off": Tab, Space, the last seen item, or a choice that ends the burst.
     This is the auto-forward pill's look and rule (Phase 20).
   - `a` and Tab now work on a choice screen. Each shows its pill. Nothing
     moves until the reader answers the choice the normal way. After the
     pick, the mode that is on runs from the route's first item, as if its
     key had been pressed just after the pick.
   - A burst that reaches a choice still stops there (Phase 16). Tab on that
     choice turns skip on for after the pick.
5. Esc and M on a choice screen. Dropped (the user, 2026-11-08, who may have
   misremembered). The user had reported that neither key works there, but on
   HEAD both open their screens over a pending choice, and the choice is still
   open when they close. A probe on 2026-11-08 checked the demo's outer
   decision with play-all off and with the row cursor moved, in headless
   Chrome and in the WebKit driver.
6. WebKit in the scenario suite: the driver and its puppeteer-subset adapter
   move into the repo.
   - `npm run verify -- --webkit` runs any filter on WebKit; Chrome stays the
     default.
   - The driver builds on first use from its Swift source into a gitignored
     folder, and reports a missing Swift toolchain plainly.
   - One Swift source sets up the web view for both the driver and the
     macOS app (item 7), so they cannot drift.
   - The driver fails loudly when a private WebKit hook it relies on is
     missing: occlusion off, scale override, `_simulateMouseMove:`,
     `_doAfterNextPresentationUpdate:`.
   - Rerun the full suite on WebKit first. Make engine-aware only the checks
     that still miss, each with its reason in a comment.
7. The macOS app, built when the author asks.
   - `tools/build_apps.py <game-folder> --mac` adds `<title>.app` to an
     existing game folder. `tools/assemble_folder.py` takes the same flags.
   - The app is arm64 only (Intel Macs use `index.html`), ad-hoc signed,
     macOS 12 or later. Its bundle id comes from the `storyId`, its name
     from the manifest `title`.
   - It behaves as the prototype did:
     - fullscreen from launch, and no key, Esc held or not, beeps or
       leaves fullscreen (the user, 2026-11-09);
     - ⌘Q quits, ⌘R reloads, ⌃⌘F toggles fullscreen;
     - Export saves to Downloads and Import opens a file panel;
     - progress persists across launches;
     - closing the window quits;
     - a missing `index.html` (a moved or translocated app) explains itself
       and quits.
   - Building needs a Mac with a Swift toolchain (Xcode or the Command Line
     Tools). Asking for `--mac` anywhere else fails with an error naming
     that requirement, and nothing is written.
   - `--icon IMAGE` names the icon. PNG, JPEG, WebP or JPEG XL are accepted,
     cut to a centred square. Without it, the game's first graphic is the
     icon.
8. The Windows app, built when the author asks. `--windows` adds
   `<title>.exe` to the folder.
   - It is an x86-64 GUI exe built with Go, which cross-compiles from macOS,
     Linux or Windows.
   - It behaves as the prototype did (item 11 replaces the Edge window):
     - Edge app window, fullscreen, game-only profile;
     - a second launch while open closes the game's Edge and starts it
       fresh;
     - Chrome when Edge is missing, then the default browser;
     - no console window flash.
   - Its icon comes from the same `--icon` image.
   - Building needs Go. Without it `--windows` fails with an error naming
     that requirement.
9. The game's own window controls.
   - The Esc screen gains Exit, which quits the game:
     - in the macOS app, the app;
     - in the Edge app, its window;
     - in a browser tab, the tab where the browser lets a page close itself,
       and otherwise a line asking the reader to close the tab.
   - The Esc screen gains a Fullscreen / Window toggle, and the choice is
     remembered. The window's first size is the resolution and shape of the
     game's first graphic, scaled down to fit the screen. A size the reader
     sets by resizing is kept after that.
     - In the macOS app the page asks the app over a message handler.
     - In a browser tab the toggle uses the Fullscreen API, since the click
       is the gesture.
     - In the Edge app (the user chose this over an F11 hint or a windowed
       start, 2026-11-08), the exe stays running, hidden, while the game is
       open, and steers its Edge over Edge's DevTools connection. A page
       cannot leave the window fullscreen Edge started in. The page calls a
       binding the exe added; the exe switches the window between fullscreen
       and normal and sets its size (`Browser.setWindowBounds`), and closes
       Edge on Exit. The exe ends when Edge does. The debugging port is
       local-only and lives only while the game runs. The core is tested
       against Chrome on macOS; running it on Windows is the user's check.
       Item 11 replaces this with the exe's own window.
   - The `index.html` route takes the prototype's fullscreen changes:
     - a key or click while windowed asks for fullscreen again when the
       setting is Fullscreen, and Escape never asks;
     - no request when the window already fills the screen;
     - Keyboard Lock in Chromium, so a short Esc reaches the game and only
       holding Esc leaves fullscreen.
   - One page-to-host protocol serves both apps (orchestrator's design,
     2026-11-09):
     - The host gives the page `window.kineticHost = { kind, display,
       send(message) }`: `kind` is `"mac-app"` or `"windows-app"`, and
       `display` is `"fullscreen"` or `"window"`. Whenever the object
       appears, or its `display` changes, the host fires a `kinetic-host`
       event on `window`. That includes a change the reader makes with the
       system's own controls. The object may arrive after the page loads.
     - The page sends `{ type: "quit" }` and `{ type: "display", mode }`.
     - The host owns the display mode and its memory, so an app reopens
       the way it was left with no flash. It launches in that mode. The
       first window size comes from the game's first graphic, read at
       build time and baked into the app. A size the reader sets is kept.
     - With a host present the page never asks for element fullscreen.
       With none (a browser tab), the page owns the setting, keeps it with
       the other settings, and uses the Fullscreen API.
     - The macOS side of the bridge (user script and message handler name)
       lives in the shared `WebViewSetup.swift`. The test driver therefore
       installs the same bridge with a recording host, and the scenarios
       test the page against the real Swift side.
   - Two checklist items: first the player, the macOS app and a browser
     tab; then the Edge app.
10. Testing a game with no window on screen (the user, "if possible").
    - A small library opens a built game folder in the hidden WebKit driver
      (macOS) or headless Chrome. It offers the puppeteer-style page, key
      and screenshot calls the scenarios use, plus helpers: press a key,
      read the current item, wait for an item or a choice, pick a route,
      reload.
    - It plays the folder's own `index.html` and `app.js`, so it tests what
      ships. Each open starts a fresh profile unless the creator asks to
      keep one.
    - CREATE.md documents it with a worked example. Creator sessions today
      write their own puppeteer scripts against this repo's
      `node_modules`; this replaces that.
11. The Windows exe on WebView2 (the user, 2026-11-09, after playing item
    8's exe).
    - The play check of the Edge app window found three faults:
      - Going fullscreen always showed Edge's notice ("To exit full screen,
        move mouse to top of screen"). Nothing outside Edge turns it off.
      - Holding Esc left fullscreen. This is Edge's own exit from its
        F11-style fullscreen, which the page cannot refuse.
      - The Window half did nothing until that exit. The window then came
        back at Edge's default size, likely because Edge reported its
        start-up fullscreen to the exe as a plain window.
    - The user chose to own the window. The exe opens its own window and
      shows `index.html` in it through WebView2, the Edge engine Windows
      provides to apps. Fullscreen is that window without its frame,
      covering the whole monitor it is on. WebView2 does not treat this as
      fullscreen, so there is no notice, and every key, Esc held or not, is
      the game's.
    - The page-to-host protocol is unchanged (`kind: "windows-app"`).
      - A script WebView2 runs at document creation defines the host
        object. `send` posts with `window.chrome.webview.postMessage`.
      - The exe tells the page a new mode by running script, and swaps the
        creation script so a reload starts in that mode.
    - It behaves like the macOS app:
      - It launches in the remembered mode with no flash, fullscreen the
        first time.
      - The first window is the first graphic's size, scaled to fit the
        work area. After that the reader's size and place are kept, and
        restored on that monitor while it is still connected.
      - F11 toggles the mode, as ⌃⌘F does on macOS. Exit, or closing the
        window, ends the exe. F5 and Ctrl+R reload in the same mode.
      - Export saves into Downloads, never over a file there (`name
        (2).json`), with no download bubble. Import opens Windows' file
        dialog.
      - A crashed page reloads. The window's title follows the page's, and
        its icon is the build's.
      - It shows black, with no white flash. It is sharp on high-DPI
        screens (per-monitor DPI aware).
      - No context menu, no zoom (Ctrl+wheel, Ctrl+plus), and no browser
        shortcuts beyond reload (no find, print or dev tools).
    - A second launch while the game is open brings its window forward and
      starts nothing new.
    - Progress lives in the WebView2 data folder
      `%LOCALAPPDATA%\Kinetic\WebView2\<storyId>`, with the window memory
      and `kinetic-host.log` beside it. The old Edge profile is left alone.
    - Without the WebView2 runtime, the exe opens `index.html` in the
      default browser, as a double-click would.
    - It is built from standard-library Go only (`syscall`, no cgo, no
      downloaded modules), so `build_apps.py --windows` still builds
      offline from any OS with Go. The Edge launch, the DevTools
      controller, its WebSocket client and their Chrome-based tests go.
    - `go test` covers the platform-neutral logic on any OS. The Windows
      code builds and passes `GOOS=windows go vet`. Running it on Windows
      is the user's check at the phase closer.

12. The Esc screen's balance and notices (the user, 2026-11-09, after a
    second play of the apps).
    - The play check found two faults:
      - The Settings column ran well past the bottom of the Keys card,
        and further still on Windows, whose system font sets the text
        wider.
      - After a second Export the Windows app's message line still said
        `Exported <name>.`, though the app had saved `<name> (2).json`.
        The page cannot know the saved name. The line also pushed
        everything under it down when it appeared.
    - The notices become the pill the mode pills use (Phase 20, item 4),
      shown above the Esc screen and solid there, with the pill rules
      unchanged. Both message lines go, so nothing on the screen moves
      when a notice shows. A polite status region says each notice to
      assistive tech, since the pill is hidden from it.
      - Export done says "Progress exported", with no file name.
      - An Import refusal says its existing text and holds 4 s, longer
        than a mode pill's 1.6 s. So does a failed import.
      - In a browser tab that will not close itself, Exit says "This
        browser keeps the tab open: close the tab to exit." (4 s).
    - Progress: the heading line reads "Progress · saved automatically".
      A "?" after it holds the rest of Phase 22's note: "Saved in this
      browser as you read. Export and Import carry it to another
      browser."
    - Auto-forward speed: Phase 24's note moves behind a "?" after the
      label ("Also times play-all's choice countdown."), and the cell gets
      its rounded bottom back. The - slider + row spans the cell: - on its
      left padding edge, + on its right, the slider between. The readout
      no longer sizes the column + sits in; it shares the label's line and
      takes a line of its own where both do not fit (700 px wide). It
      reads `1.00x (~60 ms/char)`, the per-character figure in
      parentheses (follow-up below).
    - Play all routes: one line like the skip switches. Its note moves
      behind a "?" after the label (follow-up below): "When on, choices
      pick themselves on a countdown." It still says what On does, so it
      reads true in either position (Phase 22).
    - Game window: the heading stays; Fullscreen | Window sits at the start
      of one line and Exit at its end, flush with the column's outer edges
      where the cards start and end.
      The rows keep their hidden labels for screen readers.
    - From 700 px wide the two columns share one width rule, so they are
      the same width (about 300 px each at 700 px, 346 at 800, 430 from
      about 1000). Their natural heights come out within about 20 px at
      1920x1080, 1280x720 and 800x600 (follow-up below).
    - Whichever column is shorter stretches to the other's end, so the
      columns end level whatever the font. A shorter Keys card's rows share
      the extra height evenly. A shorter Settings column shares it evenly
      between the gaps between its groups (each group is one element), and
      nothing inside a group moves apart. Stacked under 700 px neither
      stretches. The whole screen still fits 1280x720, 700x900 and 800x600
      with no scroll, Reset in view at 800x600.
    - Each "?" is a button named "About …" whose tip is in the DOM as its
      description (aria-describedby), never a `title`. The tip shows on
      hover and on keyboard focus, as a chip of the sheet inside the
      settings column. A click or tap pins it open, and a second one shuts
      it. A click never closes the screen, asks for fullscreen or changes a
      setting; Space and Escape still close the screen. The glyph is a
      mask drawn on the ring's own box, so its ink sits centred whatever
      the system font or engine (the user asked for this after the mock).
      The ring sits in its line as an SF Symbol sits in text: 1.5 cap
      heights across, its centre half a cap height above the baseline.
      Both come from the text's own font metrics in CSS (`cap` and `ex`
      units, with an em fallback where `cap` is missing), so they hold on
      SF, Segoe UI or any other system font, in WebKit and Chrome alike.
    - Follow-up (the user, 2026-11-09, after looking at the rebuilt apps;
      Windows looks the same as macOS):
      - The "?" ring sat too low beside its text, most visibly by
        "Auto-forward speed", and the Progress heading's ring loomed over
        its smaller text. The ring is now placed and sized from the cap
        height, as above.
      - The speed readout's dash goes: `1.00x (~60 ms/char)`.
      - Play all routes' note moves behind a "?", as above.
      - The columns were 332 and 430 px wide at 1280x720 (Keys
        `clamp(300px, 26vw, 400px)`, Settings up to 430 px). They now
        share one width. With the wider Keys rows wrapping less and the
        Play all routes note line gone, the natural heights end within
        3 px at 1920x1080, 10 px at 1280x720 and 4 px at 800x600, and the
        stretch rule above became symmetric.
    - The docs stop saying ⌘H hides the macOS app: in the real app it does
      nothing visible, and the user does not mind. The key map is
      unchanged.

Docs for items 7-12: CREATE.md (building the apps, their requirements, what
readers see, testing a game); docs/packaging.md; docs/stack.md (the
Distribution decision now includes the two apps); README.md (Exit, the
display toggle, the skip pill, the keys on a choice, the Esc screen's "?"
tips and notices); AGENTS.md (the WebKit run and whatever item 1 changes in
the test commands); docs/verify-player.md (item 12's checks).

## Phase 44: Poster check and fix (2026-11-09, converting agent)

A converting agent's game ships many videos whose items start partway
into the file. Some of their posters were made at frame 0, so the
manifest's poster is not the frame at the item's `startSeconds`, which
docs/content-format.md "Video playback ranges" requires. The player shows the
poster in skip, rewind and under text lines, so the reader sees a different
shot from the one that plays. The validator never compares a poster with its
item's start. The agent found the faults by comparing frames by hand: 144
items, 134 distinct starts in 60 files, 125 of them visibly different.
`kinetic-media ship` already makes a poster at a request's `startSeconds`
and reuses the video when re-shipping. Nothing finds the wrong posters or
writes the requests that fix them; the agent hand-writes a request file for
each shipment.

1. `kinetic-media posters <game_root> <folder> [--manifest FILE]
   [--ledger FILE] [--first-frame FILE ...] [--first-frame-all]
   [--decoder MODULE:FUNC ...] [--fix --remap FILE] [--out FILE]
   [--jobs N] [--video-jobs N]`.
   - Inputs: `--manifest` defaults to `<folder>/manifest.json` (the agent
     checks a staged manifest, which may live elsewhere and hard-link the
     folder's media). By default the folder's ledgers are read as
     `rebuild` reads them: `build-ledger.json` and/or `media-ledger.json`,
     merged by media key. `--ledger FILE` replaces that default for the
     check; `--fix` refuses (exit 2) a ledger other than the folder's own,
     since ship merges into `<folder>/media-ledger.json`. Their ledger
     holds about 113k media entries, so lookups are built once.
   - Check (the default; writes nothing): every video item, in routes too.
     The poster passes when its ledger entry (the main source or any
     `alsoFrom` source) records a `poster` step made from the same source
     sha256 as the item's video file, at the item's `startSeconds` (0 when
     the item has none). Both poster recipes, lossless and the older JPEG,
     record `startSeconds`. A recorded other start or other source fails.
     The agent confirmed (2026-11-09) that their frame-0 posters came from
     kinetic-media ship requests with `startSeconds` 0.0, so
     this ledger comparison is the whole check for them. A poster or
     video with no ledger entry, or a poster step without `startSeconds`
     (a hand-made or edited ledger), is checked by pixels instead:
     decode the poster and the frame at `startSeconds` (from the original
     source when the ledger names it, else from the folder's video file)
     and fail beyond a tolerance that a correct JPEG q90 poster, or a
     comparison against the shipped transcode, stays within.
   - Report: one line per failing item with its id, file, `startSeconds`,
     the poster's recorded `startSeconds` (or none) and a pixel difference
     (mean absolute difference per channel, 0-255), then a summary
     (checked, passed, failed, skipped). Exit 0 when nothing fails, 1 when
     anything fails, 2 when it cannot start (no manifest or ledger, media
     tools not ready, bad arguments).
   - First-frame exception: content-format.md lets a folder that cannot
     decode to seek keep first-frame posters. `--first-frame FILE`
     (repeatable, a manifest video `file`) and `--first-frame-all` skip
     those items; they count as skipped in the summary and are never
     reported or fixed. The ledger format does not change.
   - Fix (`--fix`, which needs `--remap FILE`): dedupe the failures by
     (video source sha256, `startSeconds`), make one ship request per pair
     from the ledger's source ref, and ship them into `<folder>` through
     the existing ship code: same recipe, tools, encode cache, ledger
     merge and `--decoder` hooks, so the videos are reused and only
     posters are made. Old posters stay, unreferenced, as ship leaves
     them. `--remap FILE` gets item id -> new poster (a manifest `poster`
     value) for every failing item; `--out FILE` gets the requests shipped
     (ship's `--list` format). The tool does not rewrite the manifest; the
     caller applies the remap. A failure whose video source the ledger
     cannot name is reported as not fixable, and the fix then exits 1.
     Running `--fix` again on the same manifest encodes nothing and writes
     the same ledger and remap.
2. Validator warning: `tools/validate_content.py --ledger FILE` warns, and
   does not fail, on a video item with `startSeconds > 0` whose poster's
   ledger entry records a different or missing `startSeconds` (or has no
   entry). It decodes nothing. Warnings print on their own prefixed lines
   and leave the exit code alone; without `--ledger` the output is
   unchanged.

Docs: docs/extracting.md ("kinetic-media posters" beside ship and rebuild,
and the validator option), CREATE.md ("Converting a Ren'Py project": the
check and fix as a delivery step), AGENTS.md's command list, and the
media_cli.py usage text.

## Phase 45: Poster check by item, and dark starts (2026-11-09, converting agent)

On the converting agent's published folder, Phase 44's check failed 429
items. 428 of them have posters made about 3 s into their segment, 127 of
those on items that start at 0. The agent will fix them all with `--fix`,
in a correction separate from the shipment it is delivering now. Its
delivery gate checks only the shipment being delivered. Bookmarks survive a
poster swap: they key on item, story and route ids, and only `poster`
changes. Two additions:

1. `--items FILE` limits the check, and `--fix`, to the listed item ids.
   - The file is a JSON array of strings, or one id per line (blank lines
     and lines starting with `#` ignored).
   - A listed id that is not a manifest item exits 2 and names the ids, so
     a typo cannot gate nothing.
   - A listed id that is a manifest item but not a video is ignored, so
     the file can be a shipment's full item list.
   - Items not listed are neither checked, reported, nor fixed. The
     summary says how many video items were selected out of how many.
2. Each `FAIL` line reports the mean luma (Rec. 601, 0-255) of the frame
   at the item's start and of the poster, from the frames the pixel
   difference already decodes, so no extra decoding. When the start frame
   is dark (below a measured threshold, a named constant), the line also
   says so. A dark start next to a brighter poster suggests the poster was
   moved past a black or fade-in lead-in on purpose. The agent asked this
   about the 127 start-0 items. Existing `FAIL` line fields keep their
   order; the new ones come at the end.

`--fix` stays idempotent and the remap stays as Phase 44 made it. Docs:
docs/extracting.md and CREATE.md ("Checking posters before delivery"),
the media_cli.py usage text.

## Phase 46: Large-game checks and fast saves (2026-11-09, converting agent + user)

A converting agent ran `check-game.mjs --engine webkit` on its published
game: 159,609 items, 399 routes. A full walk took 57.5 minutes and printed
every item with no error. It reported seven problems: the run never stops
at the story's end, it prints nothing for long stretches, ties between
look-alike items are hidden, there is no coverage verdict, late content
can only be reached by walking everything before it, a symlinked `media/`
fails every load on WebKit, and an undecodable picture or video passes on
Chrome.

Measured on a synthetic 160,000-item manifest with ids as long as the real
ones (28.5 characters on average), and read-only on the real manifest:

- Most of a walk step is the player's own save. On every screen change
  the player writes its whole saved context to IndexedDB, including the
  ids of every item seen (about 4.5 MB once the real game is read). On
  WebKit with 160,000 items seen a Space takes 9 ms at the median and
  49 ms at p95, over the 41 ms navigation budget (docs/stack.md); with
  1,000 seen, 1 ms and 5 ms. Chrome's profile puts the whole cost in
  `visitedSorted`, `toSaved`, `saveState` and the `put`. Readers of large
  games pay this on every Space, not just tests. A walk step (Space and
  `current()`, mean ms over 60 steps on the synthetic manifest) grows with
  the number of items seen:

  | engine | 1,000 | 40,000 | 80,000 | 120,000 | 160,000 |
  | --- | --- | --- | --- | --- | --- |
  | WebKit | 3.6 | 11.8 | 14.9 | 17.1 | 21.3 |
  | Chrome | 3.7 | 5.9 | 9.8 | 11.6 | 15.4 |

- `matchItems` costs about 3 ms per step (a scan of every item). A Map
  index gives the same hits on all 159,610 real screens in about 0.001 ms,
  after a 43 ms build.
- 29% of the real game's steps match several items after `narrowItems`.
  Each tie reads the saved place, which clones the whole saved record
  (about 30 ms at 160k seen ids). Ties settle on the first read: the
  "500 ms per tied step" in the report was inferred, not measured. A step
  past the end is about 80 ms (the save plus the read).
- At the story's end, with Play all routes on, the player shows its end
  card (`#end-card`, "You have seen everything."). A linear manifest whose
  items have all been seen shows none.
- WebKit refuses a symlink that resolves outside the game folder; a
  symlink inside it loads. The macOS app shares the test driver's web
  view setup (`WebViewSetup.load` grants read access to the folder only),
  so the app has the same limit. Chrome follows both.
- `REPORT_FAILED_LOADS` runs on WebKit only. On Chrome too, it reports an
  undecodable picture and an undecodable video (one line each, as on
  WebKit); a missing file then prints twice on Chrome (Chrome's own
  `net::ERR_FILE_NOT_FOUND` line and the reporter's).

Decisions (user, 2026-11-09): the save fix is part of this phase; the
player puts the current item's id on the page and the library reads it;
the player opens at an item named in the URL; a full walk with items never
shown exits 3.

1. Player: fast saves that still flag inserted content.
   - Every save costs about the same however much has been read. Neither
     the machine's export nor the storage write does work in proportion to
     the number of seen items on a screen change. The default design: each
     newly seen id is written as its own small record, keyed by story, and
     the main state record keeps the reader's place, open routes, played
     and completed routes and picks, with `ctx.lastShown` where the testing
     library reads it. Any other design is fine that meets both acceptance
     points.
   - Items a content update inserts into already-read content still count
     as unseen: the resume notice ("Earlier content you haven't seen -
     press u.") shows, `u` lands on them, skip stops at them and the end
     card counts them, as now.
   - Old saves load with their seen set intact and move to the new layout
     on first save; exported progress files from before still import;
     Reset progress clears everything; a story's progress stays under its
     story key (Phase 21). Bookmarks: check whether a bookmark's stored
     context needs the seen list; if not, a bookmark stops carrying it.
   - Measured: navigation on WebKit and Chrome with 100 and with 160,000
     items seen, on a synthetic manifest (reuse `mapperf.mjs`'s generator,
     ids padded to the real length), before and after, in docs/perf.md.
2. Player: the item on screen, on the page. The stage carries
   `data-item="<id>"`, the id of the item whose screen is shown (also
   under an open choice, the Esc screen and the map), updated in the same
   frame as the screen.
3. Player: open at an item from the URL. `index.html#start=<id>` opens the
   game at that item for this load, entering its enclosing routes as `u`
   does (`framesAround`: routes marked played and picked, the item seen),
   in place of the saved place. The hash is removed once applied, so a
   reload resumes the saved place. An unknown id opens the game as usual
   and logs one console warning naming it.
4. Testing library (`kinetic.mjs`, `core.mjs`).
   - `current()` takes the id from `data-item` when the stage has one.
     For a folder with an older player it matches the screen through an
     index built once per handle (same hits and order as `matchItems`,
     whose tests stay). No cache of a previous tie's answer (dropped while
     implementing: with `data-item`, fast saves and the end stop it saves
     nothing, and it could name two consecutive look-alike items as one on
     an older player). `current()` says how its id was found (player,
     screen, saved place, guess); the field name is the implementor's.
   - `openGame(folder, { startAt })` opens with `#start=<id>`; an id not
     in the manifest throws before the browser starts; a player that
     ignores the hash (the first screen is not that item) throws, naming
     why.
   - Symlinks: `openGame` looks for links in the folder that resolve
     outside it and, on either engine, logs one note naming up to three
     and the count: WebKit and the macOS app cannot read files through
     them; copy or hard-link the files.
   - Failed loads: the reporter runs on both engines; a failure Chrome
     already logged is not listed twice. A missing, an undecodable picture
     and an undecodable video each give exactly one line on each engine,
     including when the walk has moved past the item before the failure
     (an aborted load fires no error event, so files the page never
     finished loading, and posters, are checked off the page when the
     handle's `checkMedia()` is awaited).
5. check-game.mjs.
   - `--steps all` presses until the story ends; any `--steps N` also
     stops there. The story has ended when a Space changes nothing while
     the end card is shown, or at the manifest's last item. Elsewhere,
     Space changing nothing for 5 presses over at least 2 s is a stuck
     player: the run stops and fails. `--steps all` gives up, and fails,
     after twice the manifest's item count plus 1,000 presses.
   - Prints `story ended at step N` (the step that first showed the last
     screen), or `stopped after N steps`.
   - A heartbeat on stderr every 30 s: step, items seen so far, the item
     on screen.
   - Summary: items visited out of the manifest's count; for an older
     player, how many steps were named from the screen and how many of
     those were guesses; after a full walk that reached the end, up to ten
     ids never shown.
   - `--start-at ID` (through `startAt`) and `--until ID` (stops when the
     item first shows; exit 1 if the run ends without reaching it). An id
     not in the manifest exits 2.
   - Exit codes: 0; 1 for console or page errors, a game that would not
     open, a stuck player, a walk past the cap or an `--until` not
     reached; 2 for bad
     arguments; 3 when a full walk from the opening (no `--start-at`)
     reached the end with items never shown. 1 wins over 3.
6. Player: videos always fill the stage (user, 2026-11-09). A video
   sometimes plays smaller than the stage instead of filling it as its
   poster and pictures do. The trigger is unknown; scrolling back and
   pressing Space usually makes it fill. Find the trigger, reproduce it
   in a test that fails before the fix, on the engine(s) where it
   happens, and fix the cause, so a video fills the stage every time it
   plays, however it was reached (Space, the wheel, skip, a jump, a
   restore, a resize or a fullscreen change).
7. Docs: CREATE.md ("Testing your game": the quick check's new options,
   summary, exit codes, the URL start, the symlink limit for the macOS
   app; "Playing the folder" for `#start=`), docs/perf.md (item 1's
   measurements), docs/verify-player.md (the creator scenario row),
   AGENTS.md's check-game line.
8. Phase-closer: full suites; a `check-game --steps all` walk of the
   synthetic 160,000-item game on WebKit and on Chrome with the new
   player: exit 0, every item visited, `story ended at step N`, and its
   wall time beside this plan's step-time table.

## Phase 47: Audio (2026-11-09, user + converting agent)

Kinetic has had no audio (README.md, docs/stack.md, docs/packaging.md).
A converting agent asked for optional sound: music, ambience loops,
one-shot effects, and a looping sound synced to a video clip. They derive
the cues from their Ren'Py sources themselves and would hand Kinetic a
manifest. A survey of 59 corpus games (51 with audio) found the same needs
and three more:

- voice lines: 4 games, none fully voiced;
- several loops at once: 14 games reach 3 or more;
- sound inside the video files: 452 of 986 probed videos carry an audio
  stream, but only 131 are audible, the rest digital silence.

Audio files there are mostly MP3 (6,874 files in 42 games), then Ogg
(3,546 in 33), WAV (1,492 in 16) and Opus (117 in 7). kinetic-extract reads
no audio and has two faults. It turns `voice "file"` into dialogue spoken by
a character called `voice`. It rejects a menu whose choice block holds a
`play` or `stop`.

The user's decisions (2026-11-09):

- One phase: the format, the player, the validator, kinetic-media and
  kinetic-extract.
- Media rule b (item 2): keep what every engine plays, copy Vorbis and
  Opus out of Ogg into WebM without re-encoding, and re-encode the rest
  to Opus in WebM. The measurements behind the rule used a 12.000 s
  Vorbis tone made with the pinned ffmpeg, in headless Chrome 157 and
  the WebKit driver on macOS 27.2, two runs each:
  - in WebKit the Ogg file reports 12.34 s, and its clock runs 4-7%
    slower than M4A, MP3 and WebM in the same engine;
  - in Chrome it plays 0.8 s past its end;
  - the same stream copied into WebM is right in both engines;
  - the copy decodes to the same samples, and two runs give the same
    bytes.

  Safari plays Ogg only from Safari 18.4 on macOS 15.4. It plays Vorbis
  and Opus in WebM from Safari 15-17.4, inside the Safari 17 baseline
  JPEG XL already sets.
- What plays at an item follows the reader's path back (item 1). No
  item has to carry a full snapshot, and there is no per-route table.
- Controls: `v` turns sound on or off. Music, Effects and Voice volumes
  sit in a Volumes pop-out on the Esc screen, which is rebalanced
  (item 7).
- All sound pauses under the Esc screen. Music and ambience play again
  only while the Volumes pop-out is open (items 5 and 7).
- The Windows app starts sound at launch with no hint, like the Mac app,
  if WebView2 allows it (Settled list below).

Settled here, open to revisit:

- **Web Audio from script-held bytes** (changed 2026-11-11, item 16;
  until then HTMLAudioElement only). An element cannot start a sound at
  an exact moment, so its loops left a gap at every wrap and a video's
  restart click was cut, by ear in Safari, Chrome and the Mac app. Under
  file:// in Chrome, fetch fails and a media-element source outputs
  zeros, so each audio file ships as a script holding its bytes, decoded
  with `decodeAudioData` and played by buffer sources: loops are
  sample-exact, at a cost of a third more bytes and decoded PCM in memory
  (about 23 MB a minute in stereo), decoded on demand under a cap.
- **Videos stay muted.** An unmuted video may be refused autoplay and
  would stall. A video's own soundtrack plays as a separate track
  synced to it.
- **Mac app.** It keeps `mediaTypesRequiringUserActionForPlayback = []`,
  so its sound starts at launch.
- **Windows app.** It passes Chromium's
  `--autoplay-policy=no-user-gesture-required` to WebView2, so its sound
  starts at launch like the Mac app's. The flag goes in through the
  environment options' `AdditionalBrowserArguments`, or through the
  `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS` variable WebView2 reads.
  Microsoft lists the flag but discourages browser flags in production
  apps. It is not verified on Windows. If WebView2 refuses a play anyway,
  the hint shows as it does in a browser.

For the converting agent, compared with their request:

- Per-item `music` and `ambience` replace `state` and `set`.
- No item needs a full snapshot. An item that sets both channels still
  pins the state, so their planned keyframes stay valid.
- `stateByRoute` is not needed: a join plays what the route read last
  left.
- Tracks carry no `kind`: the field that names a track decides its use.
- `videoSound` is `{track, duck}`.
- kinetic-media measures the durations, and it copies Ogg files into
  WebM.

1. Content format, schema and validator (docs/content-format.md, a new
   "Audio" section; docs/content-schema.json; tools/validate_content.py).
   Every field is optional, and a manifest without `audio` is unchanged.
   `schemaVersion` stays 1.
   - Top level `audio.tracks`, an object from id to track. A track has:
     - `file`: the path rule, an audio extension;
     - `durationSeconds`: required, > 0. WebKit misreports Ogg
       durations, so the player never reads the element's;
     - `startSeconds`: where a play starts (Ren'Py `<from N>`), default 0;
     - `loopStartSeconds`: where a loop restarts (`<loop N>`), default
       `startSeconds`, as a Ren'Py `<from N>` loop restarts at N;
     - `loop`: music and ambience only, default true;
     - `volume`: the author's level, 0-1, default 1.

     Several ids may share one file.
   - Per item, an optional `audio` with:
     - `music`: a track id, or null to stop. One track at a time; a
       change crossfades.
     - `ambience`: the whole set of loops from here on, an array of
       distinct ids; `[]` stops them all. A loop in both the old and the
       new set plays on unbroken.
     - `fadeMs`: the fade for this item's music and ambience changes,
       default 1000.
     - `sfx`: one-shots, `[{track, delayMs?, channel?}]`. A `channel`
       name stops the one-shot already playing on that channel, as Ren'Py's
       `play sound` does. Without one, one-shots overlap.
     - `voice`: a track id, the item's voice line.
     - `videoSound`: video items only, `{track, duck?}`. The track's time
       is the video's media time, so it follows the item's range and
       loop restart point. `duck` (0-1, default 1) scales music and
       ambience while it plays.
   - What plays at an item is resolved for music and for ambience
     separately. It is the value set by the nearest item at or before it,
     following the story back the way the reader came: through the route
     last picked at each decision, the path the wheel walks back
     (machine.ts `backwardOf`). Nothing set on the way back to item 0
     means silence.
     - A route's first item inherits from its decision's `after` item. A
       join inherits from the route read last.
     - An item that sets both channels pins the state whatever the path.
     - One-shots and voice belong to their own item and never carry over.
   - Validator rules:
     - Track files exist and pass the path rule.
     - Extensions are `.mp3 .m4a .wav .flac .webm`. Ogg (`.ogg .oga
       .opus`) is accepted with a warning: stderr, exit code unchanged,
       like the poster warning. The warning says the timing is wrong in
       WebKit, Safari needs macOS 15.4, and kinetic-media copies Ogg into
       WebM.
     - `durationSeconds` > 0, with `startSeconds` and `loopStartSeconds`
       inside it.
     - `volume` and `duck` are in [0, 1]; `fadeMs` and `delayMs` are
       >= 0.
     - Every id resolves, and ambience ids are distinct.
     - `videoSound` is only on video items. Its track is at least as long
       as the item's range end (`endSeconds`, else the video's
       `durationSeconds`), within 0.05 s.
     - An item `audio` without top-level tracks is an error. A track no
       item uses warns.
2. kinetic-media `audio` (converter ship, rebuild and ledger;
   docs/extracting.md). A request kind `audio`, with the same `source`
   forms as image and video. The probe goes by container and codec, never
   by name:
   - Keep the bytes: MP3; AAC in MP4/M4A (shipped as `.m4a`); WAV PCM;
     FLAC; Vorbis or Opus in WebM.
   - Vorbis or Opus in Ogg: copy the stream into WebM without
     re-encoding (`-map 0:a:0 -c:a copy -f webm` plus the bitexact output
     flags).
   - Anything else: re-encode to Opus in WebM at a fixed 128 kb/s.
   - Audio from a video: when the source has a video stream, ship its
     first audio stream by the same rule (AAC to M4A, Vorbis or Opus to
     WebM, MP3 as it is, else re-encoded). Loudness is measured first,
     as ffmpeg `volumedetect`'s maximum level.
     - Below a threshold, it ships nothing and the result says `silent`.
       The threshold is a named constant, measured on corpus videos:
       digital silence against the quietest audible stream.
     - A source with no audio stream says `no audio`.
     - Neither is an error, so a converter can ask for every video's
       sound.
   - `durationSeconds` comes from decoding the shipped file: samples over
     rate, 6 decimals. Container headers can be wrong for VBR MP3. A file
     that will not decode fails its request; there is never a placeholder
     (`set_video_duration`'s 1.0 is not used for audio).
   - The ledger:
     - Kind `audio`, with steps `preserve`, `remux`, `transcode` and
       `extract` carrying full parameters.
     - `alsoFrom`, the encode cache, `--jobs`, decoder hooks and
       `rebuild` work as they do for video. `run_steps` gets an
       extension per audio step; it no longer assumes `.mp4`.
   - The self-test gets samples and cases for the remux, the re-encode and
     the extract from a video. Their goldens are recorded from the
     installed pinned tools with `tools/setup_media_tools.py --repin
     CASE`, as the odd-size transcode golden was.
3. `fixtures/audio-demo`, a guided tour of sound, built by
   `fixtures/build_audio_demo.py`. It shares build_demo.py's helpers and
   makes distinct tones from the PATH ffmpeg's `sine` and `anoisesrc`. The
   builder validates its output like the demo builder, with a test in
   `tools/`. Every line of text says what the reader should hear:
   - music starting; a crossfade; a track that starts partway, with a
     loop restart point;
   - two ambience loops starting, then one stopping while the other plays
     on;
   - one-shots: a delayed one, two on one channel (the second cuts the
     first), two without a channel (they overlap);
   - voice lines on a text chain, one longer than its text, so
     auto-forward waits for it;
   - a decision whose two routes leave different music, joining at
     `continueAt`, where the music is the route read last;
   - a video with a range and a loop restart point, its synced sound
     ducking the music, with a text chain over it.

   Tracks are a mix of WebM, M4A, MP3 and WAV. fixtures/demo stays silent,
   so tests also show that a silent game has no sound controls.
4. Player: what should play, and how the cursor arrived (machine;
   Vitest).
   - render/manifest.ts parses `audio` and checks its paths like `file`.
     A manifest without it creates nothing for audio.
   - The machine exposes the target sound for the screen on show:
     - the music, a track id or none;
     - the ambience set;
     - the item's voice;
     - for a video visual, its `videoSound`.

     It is resolved as item 1 says, through the current last picks. Lift
     `backwardOf` out of the `createMachine` closure if needed. Choice
     screens, the play-all countdown and the end card keep the sound of
     the screen before them.
   - Each arrival carries a kind:
     - `read`: Space; auto-forward; a pick on a choice screen, including
       play-all's, entering the route's first item; the join or close
       reached by reading on.
     - `skip`: Tab's steps.
     - `walk`: the wheel.
     - `jump`: `e`, `u`, a bookmark, the branch map, load, reload, Import,
       Reset.

     Today `u` reports `transition` `advance` and picks report `nav`. The
     new field changes neither `transition` nor anything that reads it.
   - Speed: on a synthetic manifest of 160,000 items, 400 decisions and
     5,000 music changes, resolving takes under 1 ms per arrival (p95),
     recorded in docs/perf.md. Nothing in it delays a paint.
5. Player: playback (a new render module, main.ts wiring).
   - Elements are made on first need and reused:
     - two for music, for the crossfade;
     - one per playing ambience loop;
     - a pool of 6 for one-shots, the oldest stolen;
     - one for voice;
     - one for video sound (item 6).

     A manifest without audio makes none.
   - Volume is the track's `volume` x the reader's group volume x duck x
     fade. The groups: Music for music and ambience, Effects for
     one-shots and video sound, Voice for voice. Fades step
     `element.volume` on animation frames.
   - By arrival kind:
     - `read`: apply the target at once with the item's `fadeMs`, start
       its voice, and fire its one-shots after `delayMs`. A pending
       one-shot is dropped if the cursor leaves the item first.
     - `walk` and `jump`: once the cursor has rested 250 ms (a named
       constant), apply the target with a 250 ms fade and start the
       voice. Fire no one-shots; playing ones fade out.
     - `skip`: nothing changes while skipping. When skip stops, the item
       it stopped on is applied as after a rest.
   - Track rules:
     - Voice stops when the cursor leaves its item.
     - A music or ambience track that is still wanted plays on and is
       never restarted.
     - A non-looping music track plays once, then stays silent until the
       music changes.
   - Menus and visibility:
     - Under the Esc screen every element pauses: music, ambience, voice,
       one-shots and video sound.
     - While the Volumes pop-out (item 7) is open, music and ambience
       play. Closing it pauses them again.
     - Closing the Esc screen resumes everything that was playing.
     - Music and ambience play on under the branch map and a choice
       screen. Voice pauses under the map and resumes on close.
     - While the page is hidden, every element pauses; they resume when
       it is shown.
   - Unlock:
     - The first key or click that counts as a user activation (not Esc,
       not a Cmd/Ctrl/Alt shortcut) starts every element the game needs,
       inside that handler. Then the target applies, and the key still
       does its own job.
     - Until then, when sound is on, the manifest has audio and the
       browser refused to play, a quiet hint "Press any key for sound"
       shows. It is styled like the pills, moves nothing, and goes on the
       first gesture.
     - In a browser, nothing plays after a reload before a gesture.
     - The Mac and Windows apps allow sound with no gesture (Settled
       list), so they play at launch and show no hint. The Windows app's
       Go tests check that the flag reaches the environment it creates.
     - The WebKit driver gains a test-only option that requires a gesture
       for audio (`.audio`), so the unlock is tested in WebKit too.
   - Auto-forward waits for the item's voice line to end when the voice
     is audible: sound on, Voice above 0, unlocked. docs/content-format.md
     "Timing" says so.
   - Warm-up: the one-shots and voice of the next 3 items in story order
     get preloaded elements, capped, like the image warm-up.
   - Test hook: a hidden `#audio` element.
     - Its children are the live elements, each with `data-slot`
       (`music`, `ambience`, `sfx`, `voice` or `video`) and `data-track`.
       Tests read `paused`, `currentTime` and `volume` from them.
     - It carries `data-target` (the resolved target, as JSON) and
       `data-unlocked`.
     - `openGame` and `current()` in player/scripts/testing/kinetic.mjs
       report all this as `audio`, so a converter can check the sound per
       item with no window (CREATE.md, "Testing your game").
6. Player: video sound (render/visual.ts and the audio module).
   - It plays only while the video really plays: after its `playing`
     event, not paused, not a poster.
     - Under a text chain the clip plays on, and so does its sound.
     - During a skip with "Play videos in full", a playing video has its
       sound.
     - On posters (skip, walking back over seen content) it is silent.
   - Sync:
     - It starts at the video's `currentTime`.
     - It seeks at every range wrap (`passBoundary`) and at every native
       loop wrap, detected as `currentTime` moving back.
     - It re-seeks when it is more than 80 ms from the video. The
       constant is named and measured: the converting agent found a
       steady 16-43 ms behind, and 200-340 ms off right after a seek in
       Chrome.
   - It pauses and resumes with the video, under menus and on a hidden
     page. Chrome itself pauses a muted video in a hidden tab.
   - `duck` fades music and ambience down while it plays, and back up
     after.
7. Player: sound controls and the rebalanced Esc screen
   (render/keys.ts, config.ts, help.ts, index.html, machine/types.ts).
   - Settings: `soundOn` (default true), and `musicVolume`,
     `effectsVolume` and `voiceVolume` (0-1, default 1, steps of 0.1).
     They are saved per story and exported like the other numbers and
     booleans.
   - `v` turns sound on or off, with a "Sound on" or "Sound off" pill
     like Tab's and `a`'s.
     - In a game without audio it does nothing and shows nothing.
     - Turning sound on applies the current target, with no one-shots and
       no voice restart.
   - The Esc screen changes only when the manifest has audio:
     - The Keys card gains a `v` row, "Sound on/off".
     - Settings gains one "Sound" row: an on/off switch (the same setting
       as `v`) and a "Volumes..." button.
     - The button opens a small sheet over the Esc screen, styled and
       handled like the reset box: centred, focus kept inside, Esc closes
       the sheet alone.
     - The sheet has a `- slider +` row per volume, like auto-forward
       speed: Music, Effects, and Voice only when some item has `voice`.
     - Changes are heard at once and saved. Music and ambience play while
       the sheet is open (item 5). An Effects or Voice change plays a
       sample of at most 2 s at the new level: the last one-shot fired,
       else the game's first one-shot track; the current item's voice,
       else the game's first voice track.
   - Balance:
     - In the wide layout, the Keys card and the Settings section are the
       same width within 1 px, and their natural heights are within
       20 px. This holds at 1920x1080, 1280x720 and 800x600, for both
       fixtures/demo and fixtures/audio-demo.
     - For both, the whole screen fits without a scroll at 1280x720,
       700x900 and 800x600, with Reset in view at 800x600.
     - keys.test's check that every command has a row allows the `v` row
       to be absent in a silent game.
8. kinetic-extract reads Ren'Py audio (converter parser and timeline;
   docs/extracting.md).
   - What it reads:
     - Statements: `play`, `queue` and `stop` on `music`, `sound`,
       `audio`, `voice`, and on channels registered with
       `renpy.music.register_channel` or `renpy.audio.register_channel`.
       Their literal arguments (name, mixer, loop default) are read from
       the scripts.
     - `voice "file"`.
     - `$ renpy.music.play/queue/stop(...)` and `renpy.sound.play(...)`
       with literal arguments.
     - Clauses: `fadein`/`fadeout` become `fadeMs`; `loop`, `noloop` and
       `if_changed`; `volume` becomes the track's `volume`.
     - File names given as strings, `define audio.x = "file"` names, and
       the automatic `audio.` names (a file's base name).
     - The partial-file specs `<from N>` and `<loop N>` become a track's
       `startSeconds` and `loopStartSeconds`.
   - Mapping:
     - The `music` channel becomes music.
     - A looping play on any other channel adds that channel's loop to
       ambience, and stopping the channel removes it.
     - A non-looping play becomes a one-shot whose `channel` is the
       Ren'Py channel. On `audio`, one-shots have no channel, so they
       overlap.
     - `voice` becomes the item's voice.
     - Each cue attaches to the next item emitted. The converting agent
       derived theirs this way, matching an engine trace 99.7% / 99.8%.
     - Music and ambience changes become the item's `music` and
       `ambience` (the whole ambience set).
     - A cue after the last item is reported.
   - Not converted, each reported with its statement:
     - playlists, and `queue` beyond the first track (the first plays);
     - `<silence>`;
     - `set_volume`;
     - expressions and variables naming a file;
     - creator-defined statements;
     - audio inside screens, ATL, and Python other than the literal calls
       above;
     - a voice file that is missing (its cue is dropped).
   - Fixes:
     - `voice "file"` no longer becomes dialogue.
     - Audio statements inside a choice block no longer reject the menu;
       they attach to the route's first item.
9. kinetic-extract ships the sound (converter assets; fixtures/renpy_demo).
   - Every audio file a cue names ships through item 2's `audio` kind into
     `media/` and the ledger, loose or from `.rpa`.
   - `audio.tracks` gets one id per distinct file, `startSeconds`,
     `loopStartSeconds` and `volume`, with the measured duration.
   - Each video item's file is also requested as `audio`. An audible
     soundtrack becomes the item's `videoSound` (`duck` 1). Silent and
     absent ones are skipped and counted in the summary.
   - fixtures/renpy_demo gains music, an ambience loop, a one-shot, a voice
     line, an audio statement inside a menu choice, and a movie with an
     audible soundtrack. generate_assets.py keeps `-an` for every other
     video. The golden manifest is updated.
10. Docs:
    - README: sound under Content, `v` under Playing, the Volumes pop-out
      on the Esc screen, the audio demo under The demo; "Audio" leaves
      Not supported.
    - docs/stack.md: the requirements line; why videos stay muted; an
      audio decision covering formats, HTMLAudioElement, the file:// facts
      and the app hosts.
    - docs/packaging.md.
    - CREATE.md: sound in a hand-written folder; audio in kinetic-extract
      and in kinetic-media ship lists; the `audio` state in "Testing your
      game"; the note that a remuxed video has no audio track points to
      video soundtracks.
    - docs/verify-player.md: the audio scenario rows, and a manual
      listening checklist that walks fixtures/audio-demo step by step,
      saying what to hear.
    - AGENTS.md's command list.
    - apps/README.md: both apps play sound at launch, the Windows app
      through the autoplay flag.
    - docs/perf.md: navigation p95 with audio, on the audio demo and on
      item 4's large synthetic manifest, within 41 ms.
11. The user runs the listening checklist once, on fixtures/audio-demo, in
    real Safari, desktop Chrome and a Mac app built for it. Agents cannot
    hear. What the user reports becomes fixes before the phase closes.
12. Silent automated runs (added 2026-11-10, done after item 5). The user
    heard the item 5 and 6 scenarios play the demo's tones aloud. Every
    browser the tools launch makes no sound: the scenario runner, the
    smoke check, the testing library (`openGame`, check-game.mjs),
    package-proof and the perf and timing scripts, in Chrome and in the
    WebKit driver. The Mac and Windows apps are unchanged.
    - Playback goes on as before: elements play, `currentTime` advances,
      and `playing` and `ended` fire, so the audio checks still read
      `current().audio` the same way.
    - The gesture rule stays real: Chrome still refuses a play before a
      key, and so does the WebKit driver with
      `--require-gesture-for-audio`.
    - Preferred: the engine opens no audio output at all (in Chrome a
      fake output stream, `--disable-audio-output`), checked by whether
      the process opens a Core Audio output. Muting is the fallback where
      that is not possible, and the report says which each engine got.
    - Probes use digitally silent files, so a mechanism that fails is
      still not heard.
13. No argument spread over a story-sized list (added 2026-11-10, found
    measuring item 10). A spread into a call, such as
    `Math.max(...items.map(...))`, passes one argument per element, and
    Chrome throws past about 120,000. render/audio.ts did this for its
    ambience cap, so a 160,000-item game never answered a key, and
    storage/ids.ts does it over the seen set when a saved place no longer
    exists. Both become loops, and a sweep of player/src finds any other
    spread over a list that grows with the story.
14. Ambience loops play on (added 2026-11-10, the user's listening check,
    item 11, the same in Safari, Chrome and the Mac app). On the demo's
    `amb-start` the rain stopped after one play while the hum restarted
    with gaps, and `amb-carry` had no rain at all. An ambience or music
    loop plays on unbroken for as long as it is wanted: a native loop
    (start and loop start 0) wraps with no pause beyond the engine's own
    seam, a loop that restarts elsewhere wraps within one animation
    frame, and nothing else pauses, seeks or restarts a wanted loop.
15. Video sound clicks stay on the wall hits (added 2026-11-10, the user's
    listening check, all three engines): on `video-sync` the clicks were
    usually on the bar's wall hits but sometimes not. The video sound
    neither skips nor doubles a click and stays within the sync bound
    through the wraps, the text chain and the menus, including the re-seeks
    themselves.
16. A trial of two sound routes (added 2026-11-11, the user's choice after
    re-listening to items 14 and 15). An HTMLAudioElement cannot start a
    sound at an exact moment, so loops keep a gap at each wrap and the click
    on a video's restart point is cut or lost on real output. Before items
    14 and 15 are fixed again, scratch pages on the demo's tracks try:
    - Web Audio fed from a track's bytes in a script file (no fetch, no
      media-element source, both of which fail under file:// in Chrome):
      sample-exact loops, and the video sound on the audio clock;
    - the video playing its own soundtrack, unmuted after the first key,
      and element loops crossfaded at the seam.

    Each is measured from the samples it produces (seam gaps, click onsets
    against video frames), in Chrome and WebKit, with which formats each
    engine's Web Audio decodes and whether the decode pads a loop. The user
    listens to both in Safari and Chrome; the route chosen then becomes the
    fix for items 14 and 15, and the Settled list changes if it is Web
    Audio.

    The user chose Web Audio (2026-11-11). The trial measured buffer loops
    bit-exact in Chrome and WebKit, every click of the video sound present
    at full level, 24 ms early to 48 ms late against the frames, and
    `decodeAudioData` exact at the start for AAC (M4A), Vorbis in WebM,
    WAV, FLAC and Opus in Ogg, with MP3 (WebKit +576 samples), Opus in
    WebM (Chrome -24) and Vorbis in Ogg (WebKit -128) not. Items 17-20
    carry it out; items 14 and 15 close when they pass and the user has
    listened again.
17. Audio files ship as scripts (format, kinetic-media, kinetic-extract,
    the validator, the fixture builders, assemble_folder).
    - A track's `file` still names the audio file. Beside it the folder
      ships `<file>.js`, a script that hands the player the file's bytes
      (base64) through one global function the player defines; the exact
      shape is set here and documented in docs/content-format.md "Audio".
      The player reads only the script.
    - kinetic-media's `audio` kind, kinetic-extract and
      fixtures/build_audio_demo.py write the script beside each shipped
      audio file, deterministically; the ledger and `rebuild` cover it.
      `tools/assemble_folder.py` writes a missing script for a
      hand-written folder's tracks. Until item 19 the audio file still
      ships too (the video's sound plays from an element until then);
      from item 19 the assembled folder ships only the scripts.
    - Loop-safe formats: a track that loops (music, ambience, a video's
      sound) ships only in a format `decodeAudioData` decodes with no
      lead change in Chrome and WebKit (AAC, Vorbis in WebM, WAV, FLAC,
      Opus in Ogg as measured). A kinetic-media request says it loops,
      and such a source in MP3, Opus in WebM or Vorbis in Ogg is remuxed
      (Vorbis into WebM) or re-encoded to a loop-safe format, with a new
      self-test golden. The validator warns on a looping track in an
      unsafe format. The audio demo's loops move to safe formats.
18. Player: sound on Web Audio (render/audio.ts and audiorules.ts).
    - One AudioContext, resumed inside the first key that unlocks sound
      (the hint and the rules of item 5 stay). Tracks load by adding
      their script, decode with `decodeAudioData`, and stay decoded in an
      LRU under a byte cap (a named constant, measured), the next items'
      tracks decoded ahead as the warm-up.
    - Music and ambience: buffer sources with `loop`, `loopStart` and
      `loopEnd` from the track, so every wrap is sample-exact; one-shots
      and voice: buffer sources. Volume, fades and the duck are gain
      AudioParams. Item 14's element trade, lead learning and output-grid
      timing go.
    - Every pause rule of items 5 and 7 holds (Esc, the Volumes sheet, the
      map, a hidden page), with a paused source resuming where it
      stopped.
    - The `#audio` hook and `current().audio` keep their shape (slot,
      track, paused, currentTime, volume per playing sound; target;
      unlocked), computed from the engine.
    - Automated runs stay silent: Chrome's fake output covers Web Audio;
      for the WebKit driver it is measured whether the page mute does,
      and if not the testing launchers set a test-only master mute.
    - Tests: item 14's checks (loops play on with no gap) read from a
      test-only tap of the mix in both engines, as the trial measured.
19. Player: a video's sound on the audio clock (render/audio.ts,
    render/visual.ts). The sound is the master: its buffer loops the
    video's range (`loopStart` at the restart point, `loopEnd` at the
    range end), and the video follows it, sought ahead of each wrap and on
    drift. Item 15's checks (no click skipped or doubled across ten wraps,
    every click within 80 ms of its wall hit) read from the tap. The
    element trade of item 15 goes.
20. Docs and speed: docs/stack.md's audio decision, docs/packaging.md
    (sizes with scripts), CREATE.md and docs/extracting.md (scripts,
    loop-safe formats), docs/verify-player.md (the checklist unchanged
    unless a step's sound changes), docs/perf.md (navigation p95 with
    Web Audio on the audio demo and the 160,000-item story, decode time
    and memory against the cap).
21. A measurement of WebKit's decode time (added 2026-11-13, the user's
    choice). After item 18, a 3-minute stereo AAC track takes about 3.7 s
    to decode in the WebKit driver against 0.2 s in headless Chrome, so a
    jump to a scene whose long track is not warmed up starts it that late
    in Safari and the Mac app. Scratch pages time each stage (script load,
    base64 to bytes, `decodeAudioData`) and whether the page stalls while
    it runs. They compare format, sample rate, channels and length, the
    context's own sample rate, and decoding a track in pieces that join
    sample-exactly. The outcome says whether a converter or player choice
    brings such a start under 0.5 s; the user then picks the fix, if
    any. Until then a late start after a jump is a known limit.

    Measured 2026-11-13: WebKit's AAC decode is slow only at the file's
    own sample rate (a 3-minute stereo track 3.5-4.2 s, growing with the
    square of the length) and takes 120-200 ms at any other rate; FLAC,
    WAV, MP3, Opus and Vorbis are not affected. The page does not stall,
    but WebKit decodes one file at a time per context, so a short sound
    waits behind a long track. The user chose the player fix (item 22).
22. Player: fast AAC decodes in WebKit (render/audio.ts; added
    2026-11-13, the user's choice after item 21). Where the engine is
    WebKit (Safari, the Mac app's WKWebView, the WebKit driver), an AAC
    track whose own rate (read from its header) is the context's rate
    decodes on an OfflineAudioContext at twice the context's rate, and
    every second sample is kept in a buffer at the context's rate. Any
    other AAC already decodes fast at the context's rate and does so as
    usual: at twice the rate a resampled length can come out one short,
    and keeping every second sample of a file above the context's rate
    would fold its top octave into the band (found in the item,
    2026-11-13). In WebKit each file decodes on its own
    OfflineAudioContext, so no decode waits behind another. Chrome,
    WebView2 and Firefox decode as now. The kept buffer starts on the
    same sample as the usual decode and has the same length; loops and
    wraps are unchanged. The decode cache's notes and cap are revisited
    against the new times.
    - Tests: Vitest for the sample keeping (start, length, every second
      sample, each channel) and for the choice of decode by engine,
      format and rate; in WebKit a 3-minute stereo 48 kHz AAC ready
      within 0.5 s of the request, and a short sound asked for during
      its decode ready within 0.1 s; item 14's loop checks still passing
      from the tap in both engines.

Not verified, and not verifiable on this machine: WebM Vorbis and Opus in
Safari 15-17 (caniuse and WebKit bug 183852 say yes), WebView2's autoplay,
and Firefox.

## Phase 48: check-game follow-ups (2026-11-14, converting agent + user)

The converting agent ran Phase 46's check-game on its 186,268-item game
(544 routes, 60,924 media references). A full `--steps all` walk took
about 15 minutes on either engine and passed, but the media check after
it printed nothing for 23.7 minutes on Chrome and about 11.5 on WebKit.
They sent ten points. Measured on their folder, read-only (2026-11-10):

- The media check decodes each file the walk did not see load (`new
  Image()` plus `decode()`, 4 at a time in the walking page). One Chrome
  page decodes one at a time: 19-20 ms a file at 4, 8, 16 or 32 at once,
  1.6 ms without the decode. Pages in separate browser contexts add up: 2
  pages 11.7 ms a file, 4 pages 5.9, 6 pages 5.8. WebKit decodes in
  parallel in one page: 8.5 ms a file at 4, 6.7 at 8, 6.5 at 16-32.
- Checking during the walk is slower: a Chrome walk went from 2.6 to 9.4
  ms a step with 4 checking contexts beside it (8 cores).
- Over a full walk the page was given 60,916 of the 60,924 referenced
  files. The 8 it never got are animation frames after the first, which
  a fast walk never cycles to. The agent's "about 800 never requested" read
  `checking 60,122 media files the walk passed` as every file checked; it
  counts only the files left unconfirmed after the walk.
- A walk from `--start-at route1-start` to `--until after-start` on the
  demo shows 6 items. The manifest-order span between them also holds
  route2's two items, which play-all never shows from inside route 1 (the
  continuing route goes on to `continueAt`).
- The validator accepts an item in no route between a decision's last
  route end and its `continueAt`; only a walk finds it (exit 3).

Decisions (user, 2026-11-10): check media in parallel after the walk, with
progress and a skip option; the `--until` span leaves out the other routes
of each decision the start item lies inside; a symlink out of the folder
fails on both engines; an older player refusing `--start-at` keeps exit 1,
documented.

1. Media check: parallel, with progress, skippable. After the walk, on
   Chrome several pages in separate browser contexts (4 measured best), on
   WebKit 8 checks at a time in the page. Every 30 s a stderr line says how
   many files are checked out of how many. `--no-media-check` skips it and
   the summary says media were not checked; the exit code then comes from
   the walk and the console only.
2. Media check covers every file a walked item references: files the page
   was never given (animation frames after the first, and any other kind,
   audio included) are checked too. The summary says how many files loaded
   during the walk, how many were checked after it, and how many of those
   the player never requested; the stderr line before the check says its
   number is the files left to check.
3. Failed loads say why, the same on both engines: `(not found)` when the
   file is not on disk, `(could not decode)` when it is; Chrome's own line
   for a missing file is merged as now.
4. `--until`: implies `--steps all` unless `--steps` is given. When the
   walk reaches the `--until` item it reports the span from the start (the
   opening or `--start-at`) to that item: items in manifest order, leaving
   out the other routes of each decision the start item lies inside. The
   summary says how many of the span's items were shown and lists up to ten
   that were not; exit 3 when any were not (1 still wins).
5. A symbolic link in the folder that resolves outside it fails the run on
   both engines (exit 1), naming the links, as the note does now.
6. Validator: warn, on stderr with the exit code unchanged (as the poster
   warnings do), on items no walk can reach. At least an item inside a
   decision's region (after its `after` item, before its `continueAt`) in
   none of its routes; pure choices and nested routes follow the machine's
   rules (player/src/machine/machine.ts). On generated manifests the warned
   items must equal the items the machine's play-all walk never shows.
7. Docs: CREATE.md (an older player refusing `--start-at` exits 1, beside
   the option; a seeded `ctx.visited` list is merged into the seen records,
   so seeding twice in one profile adds up, and how to start clean; the
   media check's progress, coverage, wording and skip option; the `--until`
   span and exit 3; the symlink failure; the validator warning),
   AGENTS.md's check-game line, docs/verify-player.md rows,
   docs/extracting.md or wherever the validator's warnings are listed.
8. Phase-closer: full suites; a timed `check-game --steps all` walk, media
   check included, of a 160,000-item synthetic game on both engines.

## Phase 49: Video segments (2026-11-14, converting agent + user)

A converting agent's game has hundreds of videos that are one file
holding several camera views joined by smooth camera moves. The original
game knew each view's times, played the views in turn under the dialogue,
and let the reader jump to the next or previous view with arrow buttons.
In Kinetic a reader who presses Space after the last line under such a
video leaves the whole video. The agent asked for an optional list of
views on a video item, so that Space, after the lines, steps through the
views before leaving. They would mark 467 items.

Checked on their data, read-only (2026-11-13): files hold 2 to 6 views;
each view's end is the same number as the next view's start in the
original timing files (values such as `81.03999999999999` included), so
copied as they are, adjacent segments touch exactly; no view ends past
the item's `durationSeconds`. One file's third view has its loop start
(35) before the end of its camera move (35.2), which is also where the
second view ends: a segment starting at the loop start would overlap the
one before. Every marked item loops the whole file from 0 under its lines
(`loopStartSeconds` 0, below `startSeconds`), and many start at a later
view, so by the last line the video can be anywhere in the file. 166 of
the items have no lines after them.

Today's code: Space reaches `machine.advance()` (player/src/machine/
machine.ts), whose branches run in order: an auto-pick, an open choice,
skip playing a video, skip, auto-forward, and last the manual step, which
settles the item and calls `moveForward()` (the decision, a route end,
the story end, else the next item). The renderer (player/src/render/
visual.ts) plays an item's range from a per-item plan (`videoPlanFor`,
`passBoundary`, `seekTo`), and the video's sound follows the stage's pass
(`StageVideo.pass()`, render/audio.ts `followPass`) and restarts where
the video is after a seek (Phase 47 item 19). check-game (player/scripts/
testing/walk.mjs) calls a Space that changes nothing 5 times in 2 s a
stuck player, and one at the last item or end card the story's end.

The user's decisions (2026-11-13):

- After Phase 48, as its own phase.
- The two extras the agent called optional are in: Left and Right step to
  the previous and next segment, and each step shows a short note.
- The validator compares exactly (no tolerance), as it does for ranges;
  segments may touch.

The orchestrator's choices, within the request: the arrow keys work only
where Space steps segments (the chain's last item), as rule 2 below
places Space's step, so "lines first" holds for every key; the note reads
"View n of m", n counting from 1 in the item's segment list.

1. Format, schema and validator. Video items may carry `segments`: a
   non-empty array of `{startSeconds, loopStartSeconds?, endSeconds}`,
   no other keys, and no other item type may carry it. Each
   `startSeconds` is at least 0; `endSeconds` is greater than
   `startSeconds` and at most `durationSeconds`; `loopStartSeconds`
   (default `startSeconds`) is at least 0 and less than `endSeconds`
   (below `startSeconds` is legal, as for an item); each segment starts
   at or after the end of the one before (touching allowed). Exact
   comparison, nothing rounded. Segments may lie outside the item's own
   range. docs/content-format.md gets "Video segments" with the rules of
   items 2 and 3, and the list of what ignores the field: the item's
   range, poster, media gate, auto-forward, skip, the wheel, bookmarks,
   seen marks, the branch map, reload and re-entry (which start at the
   item's `startSeconds` as now), and the validator's reachability walk.
2. Machine: Space steps segments. Only in the manual branch of
   `advance()`, before `moveForward()`: when the cursor is the last item
   of its chain (the video item itself when no `text` follows), its
   visual item is a video with `segments`, and the stage plays that
   video (one a menu holds paused counts; a poster held on a `nav`
   arrival below the seen edge does not), the press makes the
   first segment that starts after the video's current time the active
   segment, and later presses step to the next one by index (never by
   re-reading the time: a seek can land a hair before its target). With
   no later segment the press advances as now, and a decision hanging off
   the item opens then. The active segment is in the machine's state,
   reset to none on every arrival at an item. Auto-forward, skip, an open
   choice and an auto-pick never step segments (their branches return
   first). Once a segment is active the item's media gate counts as met,
   so turning auto-forward on leaves on the text hold alone.
3. Renderer and sound follow the segment. When the active segment
   changes, the stage seeks once to its `startSeconds`, plays to its
   `endSeconds`, then loops `loopStartSeconds..endSeconds` until the next
   step, reporting no passes to the machine; `StageVideo.pass()` reports
   the segment's end and restart point, so the video's sound plays the
   segment and loops with it. Leaving the item, re-entering it or a
   reload plays the item's own range as now. A menu's pause and resume
   keep the segment.
4. check-game sees segment steps. The page shows the active segment
   (machine state, readable by `game.current()` in player/scripts/
   testing/kinetic.mjs), its summary line names it, and walk.mjs counts a
   change of segment as a change, so stepping six segments is not a stuck
   player and a segment item at the story's end does not end the walk
   early. The `--steps all` cap allows the extra presses.
5. Left and Right, and the note. On the item where Space steps segments,
   Right steps to the next segment as Space does but never advances (on
   the last segment it does nothing); Left steps to the previous segment:
   before any step, the segment before the one the video's time is in, or
   the last one starting before that time; after a step, the one before
   the active segment; nothing when there is none. Neither key does
   anything elsewhere. Each segment step (Space, Left, Right) shows "View
   n of m" for a moment, in the overlay's style, without blocking input.
   The help overlay lists the keys.
6. Docs: CREATE.md (marking segments, what Space and the arrows do, an
   example, how to check with check-game), docs/verify-player.md (the
   scenario rows), AGENTS.md if a command changes.
7. Phase-closer: full suites.

Tests and fixtures: scenarios use copies of fixtures/demo and
fixtures/audio-demo with `segments` added to an existing video item (the
audio demo's `video-sync` carries a video sound), written under the
scenario's own temporary root, so no fixture changes and no other
scenario's counts move. If a check needs a longer video, a synthetic one
is generated with the pinned or PATH ffmpeg in the same way; nothing from
any real game is used.

## Phase 50: Loops at a file's end in WebKit (2026-11-14, converting agent)

A converting agent reports that in WebKit (Safari, the macOS app,
check-game's default engine) a video whose pass ends at its file's end
loops back once and then stays on its last frame. Chrome loops the same
items without end. Ranges and segments that end inside the file loop in
both engines, and their `.mp4` files loop in both. They saw it on 16 of
16 sampled WebKit runs and on 42 of 116 cases of their own loop probe
under 6dfd1d6 (none restarted from 0, so Phase 49's play-after-seek
change holds); it predates segments (it is in e4232ff too). In their
game 339 items are `.mkv` ranges that run to the file's end, and 460 of
the 467 items with segments are `.mkv`, so the last view of most of
them stops looping in the macOS app. They will not change their manifest
for it; they upgrade once the player is fixed and rerun their checks.

Checked on their data, read-only (2026-11-14): the files are VP9 in a
Matroska container with no sound, 25 fps; one sampled file reports a
duration of 36.88 and its last frame starts at 36.84, one frame before
the end.

Today's code (player/src/render/visual.ts): `videoPlanFor` gives a plan
whose end is absent or at least `durationSeconds` the boundary `ended`,
and only `onVideoEnded` ends such a pass. A chain, background or segment
plan then plays on from its loop start (`playOnFrom`: the seek, and play
once it lands); a counted plan reports the pass first. The reading in
the report, not confirmed: WebKit fires `ended` once for these files, so
the second end of the file brings no event and nothing plays the video
on.

The same code has a second, related gap, which the agent already works
around: an end a float step below `durationSeconds` gets an rVFC
boundary that no presented frame ever reaches (the last frame starts
before it), and the `ended` that does fire is ignored, so the pass never
completes on either engine.

The orchestrator's choices, within the report:

- The fix is in the player. The converter keeps shipping `.mkv` as it
  is; the agent's folder needs only the new player.
- A loop-back at the file's end must not depend on WebKit firing `ended`
  at every end. The design follows item 1's findings; if they leave a
  real choice (for example between a watch on the last frame and a stall
  watch), it goes to the user before item 2.

Item 1 found that WebKit sends `pause` and `ended` only at a Matroska or
WebM file's first end; at every later end it sends only its periodic
`timeupdate` (currentTime at the duration, `ended` true, `paused` false)
and the video holds on its last frame. Native `loop` sticks the same
way. The user's decision (2026-11-14): the file's end is whichever comes
first of three signals: the frame callback presenting the last frame
plus one frame interval (seamless in the usual case), a `timeupdate` at
the duration (the catch-all, up to about 0.25 s late in WebKit), and the
native `ended`. Each end is handled once, the element is paused before
the end logic runs, and an end seen while seeking or below the duration
is ignored.
- The second gap is fixed in the same item: reaching the file's end
  completes the pass of any range whose end lies at or past the last
  frame.

1. Reproduce and diagnose, in WebKit and Chrome. With synthetic clips made
   by PATH ffmpeg under `.tmp/` (about 6 s, 25 fps, VP9 in `.mkv` and in
   `.webm`, H.264 in `.mp4`, no sound, each with its last frame one frame
   before its duration as the agent's files have), play an item whose
   range runs to the file's end with a loop start mid-file, as a chain,
   as a counted `loopCount` 3 and as a last segment, through
   `openGame`. Over 3 wraps, sample `currentTime` every 50 ms and log,
   at each end of the file, which of `ended`, `pause`, `timeupdate`,
   `seeking`, `seeked`, `waiting` and `stalled` fired, with `paused`,
   `ended`, `currentTime`, `duration` and `readyState` once playback
   stops. Also an end a float step below `durationSeconds`. The findings
   (which containers fail, which signals arrive at the second end, the
   cause) go in the evidence note; no player change.
2. Fix. A pass that ends at the file's end loops back at every end in
   both engines, for chain, background, counted and segment plans; a
   counted plan still reports exactly one pass per end and never one
   twice for the same end; a range whose end lies at or past the last
   frame completes its pass at the file's end. Unit tests for the plan
   and the boundary logic, and a new scenario file (WebKit and Chrome)
   on a copy of a demo folder with the synthetic clips, red first on
   WebKit, checking 3 wraps to the loop start for each case.
3. A counted video opened by `#start=`. Item 1 found that a video item
   with `loopCount` 3 opened at page load by `#start=<id>` (and so by
   `openGame({startAt})` and check-game's `--start-at`) plays one pass
   and holds, on both engines and every container; reached by Space, or
   after a reload, it plays its 3 passes. Diagnose, then fix so that
   every way of arriving plays the item's passes. Tests: a unit test or a
   scenario part, red first, on both engines. (Added 2026-11-14, the
   user's decision.)
4. A segment stepped to from a held end. Item 3 found that Left on a
   counted item whose last pass is done (the element paused and ended at
   the file's end) steps to a segment and plays the ended element at
   once, without waiting for the seek; WebKit played on from 0 instead of
   the segment's start in 3 of 28 runs. Play a stepped segment on an
   ended element only once its seek lands, as a loop-back does. Tests:
   red first where it can be shown (a unit test of the order; a scenario
   part on both engines). (Added 2026-11-15, the user's decision.)
5. A menu over a video held at its file's end. Item 4 found, and the
   orchestrator saw again on WebKit, that opening and closing the Esc
   screen over a counted video held at its file's end (paused, `ended`)
   plays the whole file from 0, footage before the item's start
   included, and on `.mkv` then sticks "playing" on the last frame;
   Chrome stays held. `setPaused(false)` seeks to the current time and
   plays the ended element at once. A video held at its end stays held
   when a menu closes (and the branch map, a hidden page, anything that
   holds and resumes); one paused mid-pass resumes as now. Tests: red
   first, a unit test and a scenario part on both engines, no extra pass
   reported. (Added 2026-11-15: bugs found during the phase are fixed in
   it, the user's direction.)
6. Docs. docs/content-format.md "Video playback ranges" (it still says
   `ended` comes from a `timeupdate` clamp) and "Video segments" where
   they describe the file's end; docs/verify-player.md (the scenario
   rows); CREATE.md if what an author must do changes (the note that a
   last view must end exactly at the file's end).
7. Phase-closer: full suites.

Tests and fixtures: synthetic clips only, generated by PATH ffmpeg into
the scenario's own temporary root, as videofit.scenario.mjs does;
fixtures and other scenarios' counts do not move. Nothing from any real
game is used.

## Phase 51: Release basics (2026-11-15, user)

What a public release needs before anyone else builds games with Kinetic
(docs/future.md's "Release basics" entry, now removed from there). Today
the repo has no license file (only `converter/vendor/unrpyc/LICENSE`,
MIT); tags v1.0.0 to v1.7.0 sit on `main` at phase-closing commits while
`player/package.json` says 0.0.0 and `converter/pyproject.toml` 0.1.0,
and nothing an author or reader sees names the Kinetic release; the
manifest has no field for the game's own version; its top level rejects
`"$schema"` (`additionalProperties: false`), so editors cannot check a
hand-written `manifest.json`; and CREATE.md, "Upgrading to a newer
Kinetic", upgrades a folder with a manual `cp` that must warn against
copying `player/dist/manifest.js`.

The user's decisions (2026-11-14 and 2026-11-15):

- License: MIT for everything (player, apps, converter, tools),
  `Copyright (c) 2026 Sendu Bala`. The notice travels inside what an
  author ships, so authors do nothing. The Windows program also carries
  Go's BSD-3-Clause notice, for the Go runtime linked into it.
- Kinetic's version: every closed phase is a release. Patch for fixes
  only, minor for a feature or a new optional manifest field, major for a
  change that stops existing game folders or saves working, which is
  also the only time `schemaVersion` moves. Between releases the version
  reads as the next one with `-dev` (such as `1.9.0-dev`). This phase
  closes as v1.8.0. A CHANGELOG lists what each release changed,
  including short entries for v1.0.0 to v1.7.0.
- Where the versions show: the game's version after the `title` heading
  on the Esc screen, smaller and dimmer (with no title, the version
  alone where the heading would be); `Kinetic x.y.z` small and dim in a
  corner of the Esc screen, outside the key grid. Also `--version` on
  the tools and the folder's player version in check-game's output.
- The game's version is the optional manifest field `version`, plain
  text, 1 to 40 characters with a non-space character, set as text;
  kinetic-extract fills it from the Ren'Py `config.version` string
  literal, as it fills `title` from `config.name`.
- `$schema`: each content folder kinetic-extract writes gets a copy of
  the schema, `manifest.schema.json`, and its manifest says
  `"$schema": "./manifest.schema.json"`. The upgrade command refreshes
  the copy and the assembler leaves it out of the folder readers get.

- **Routes that share a tail: shared spans** (the user, 2026-11-27,
  moved here from docs/future.md). Ren'Py often sends several choices,
  across nested menus, to one scene (a failure scene) before the story
  goes on. A decision may list `shared` spans, laid out once after its
  routes; a route says `then: <span id>` (a span of its own decision or
  of one enclosing it) to read that span after its end, and the span's
  own `result` then acts. The reader stays in the route they picked.
- **Play all routes and a shared span: auto-skip the repeats** (the
  user, 2026-11-27). The first route in a pass to reach a span reads
  it; a later route reaching it runs a skip through it on its own, as
  Tab does (Space stops it), with a pill saying it was read already;
  then the span's `result` acts.
- **The picture at a join follows the reader's path** (the user,
  2026-11-27): a line at a join shows what the reader's own route left
  on screen, as Ren'Py does (item 9r).
- **The corpus survey's converter gaps join the phase** (the user,
  2026-11-27, after a survey of 71 projects found 40% of story lines
  reaching the output): items 9k to 9q. Free-roam stories and
  creator-defined statements go to docs/future.md for design.

The orchestrator's choices, within those decisions:

- One source of truth for Kinetic's version: a `VERSION` file at the
  repo root (`1.8.0-dev` during this phase). `player/package.json` and
  `converter/pyproject.toml` agree with it (pyproject in its PEP 440
  spelling, `1.8.0.dev0`), checked by a test. Each phase's planning
  commit sets the next `-dev`; its closing commit sets the release
  number, dates the CHANGELOG entry, tags it and fast-forwards `main`.
- The upgrade command is `tools/upgrade_folder.py <folder>`, beside
  `tools/assemble_folder.py`; one `kinetic` command is a separate
  future.md entry. kinetic-extract's override for the game's version is
  `--game-version` (`--version` prints the tool's own).
- The Mac app's `CFBundleShortVersionString` and the exe's numeric
  version stay as they are (both must be numeric; a game's version is
  free text).

1. License. `LICENSE` at the repo root (MIT, the notice above);
   `"license": "MIT"` in `player/package.json` and the pyproject's
   license field. The build puts the full MIT notice in a comment at the
   top of `dist/app.js` and `dist/index.html`, so every folder carries
   it. The Mac app's Info.plist gets `NSHumanReadableCopyright` and the
   bundle carries the license text in `Contents/Resources`; the exe's
   version resource gets `LegalCopyright` and the exe carries Kinetic's
   MIT text and Go's BSD-3-Clause text in its resources. README.md says
   the license and that an author owes nothing beyond leaving the files
   as built. Tests: the built bundle carries the notice; build_apps
   tests read the plist key, the bundle's file and the exe's resources.
2. Kinetic's version stamped. `VERSION` as above and the agreement test.
   The build stamps the version into `app.js` (a header line naming it,
   and a value the player reads) and `index.html`'s comment. `--version`
   on `kinetic-extract`, `kinetic-media`, `tools/validate_content.py`,
   `tools/assemble_folder.py`, `tools/build_apps.py`,
   `tools/setup_media_tools.py` and `check-game.mjs` prints `Kinetic
   x.y.z`. check-game's first line names the folder's player version
   (`webkit: <folder> (Kinetic 1.8.0)`), `unknown` for an older player,
   and `openGame`'s handle exposes it. The Mac app's Info.plist and the
   exe's version resource record the Kinetic version that built them.
   AGENTS.md's workflow gains the version rules above. Tests: the
   stamp, each `--version`, check-game on a folder with this player and
   on one whose `app.js` has no stamp.
3. The game's version in the format. Schema, docs/content-format.md
   ("Manifest", with `title`), validator, `types.ts`; kinetic-extract
   reads `config.version` (a string literal, `_()` unwrapped, as for
   `config.name`; anything else gives no field) and takes
   `--game-version TEXT`. Tests: validator cases (absent, valid, empty,
   blank, 41 characters, not a string), extractor cases (literal,
   `_()`, a non-literal, absent, the flag), the demo still validates.
4. The versions on the Esc screen. The game's version after the title
   heading, smaller and dimmer, set as text, never cut off by a long
   title; with no title the version alone; with neither, no heading. A
   small dim `Kinetic x.y.z` in a corner of the Esc screen outside the
   key grid, clear of the Volumes pop-out, the window controls and the
   pill at every supported size. The page title stays the game's name.
   Tests: help.test.ts; a scenario part on Chrome and WebKit (both texts,
   no overlap with the grid or other controls, a long title).
5. `$schema` and the schema policy. The schema accepts a top-level
   `$schema` string, which the validator and player ignore.
   kinetic-extract writes `manifest.schema.json` (a byte copy of
   docs/content-schema.json) beside `manifest.json` and sets
   `"$schema": "./manifest.schema.json"`; `tools/assemble_folder.py`
   leaves the copy out of the folder it assembles. docs/content-format.md
   gains `$schema` under "Manifest" and a "Schema version" policy: new
   optional fields never change `schemaVersion`; it changes only when a
   folder valid before stops being valid or plays differently, with a
   major Kinetic release, and an older player ignores fields it does not
   know. Tests: validator cases; the extractor writes the copy and the
   key; the assembler leaves the copy out; the copy validates as JSON
   Schema and matches docs/content-schema.json byte for byte.
6. The upgrade command. `tools/upgrade_folder.py <folder>` refuses a
   folder with no `manifest.json`, and a `player/dist/` that is missing
   or whose stamped version is not `VERSION` (it says to run `npm run
   build`). It copies `index.html` and `app.js` from `player/dist/`
   (never `manifest.js` or `app.js.map`), replaces `manifest.schema.json`
   with the current schema when the folder has one, runs the validator,
   and prints `Kinetic <old> -> <new>` (`unknown` for an older
   `app.js`). An app in the folder keeps working. Exit 0 when the
   validator passes, 1 on its problems or a refusal, 2 on bad arguments,
   as `assemble_folder.py` does. Tests: an old folder upgraded, the
   refusals, `manifest.js` untouched, the schema copy refreshed or left
   absent, the exit codes.
7. CHANGELOG. `CHANGELOG.md` at the repo root, newest first: a
   `1.8.0-dev` section listing this phase as items land, and one short
   entry per tag from v1.7.0 back to v1.0.0 with its date, written from
   the tags' commits and the phase sections here, in terms an author or
   reader cares about (no internal item numbers, no game named).
8. Docs. CREATE.md: upgrading with the command (replacing the manual
   `cp`), the game's `version`, `$schema` and the schema copy (with
   hand-authors told to copy docs/content-schema.json), what the license
   asks of an author (nothing beyond shipping the files as built);
   README.md: license and versions; AGENTS.md: the new command and
   `--version`; docs/packaging.md if what a folder holds changes;
   docs/verify-player.md: new scenario rows. Every example run.
8b. Scrub real games from the repo's text (added 2026-11-15, the user's
   decision). Text from before the 2026-11-09 rule names corpus games:
   docs/extracting.md's corpus survey (names and paths under the corpus
   root, including its category folders), the docs/content-format.md
   Manifest example, converter and validator tests, code comments, and
   docs/plan.md and docs/progress.md notes. Every real game name, path
   under the corpus root and piece of game content becomes synthetic or
   generic ("a converted corpus game"); the corpus root itself stays
   named in AGENTS.md as the read-only reference data. Tests keep their
   logic with synthetic names; vendored files stay byte-identical. Git
   history and commit messages still hold the names: the user chose to
   rewrite history before the repo goes public, as its own step with its
   own confirmation, not part of this item.
9. Phase-closer: full suites; then `VERSION` 1.8.0, the CHANGELOG entry
   dated, the tag v1.8.0 and `main` fast-forwarded.

Tests and fixtures: synthetic cases only; nothing from any real game is
used. The demo and audio demo builders gain no `version` unless a
scenario needs one on a copy.

## Phase 52: Spoken lines (2026-11-15, user)

Every line of a game can be spoken in its speaker's own voice, generated
on the reader's machine. docs/voice-reading.md holds the research behind
it: the engines compared, the measurements and the rejected paths
(browser speech, Zonos, Fish recordings). docs/future.md's "Read-aloud"
entry is removed from there.

The user's decisions (2026-11-15):

- The engine is Chatterbox multilingual v3 (MIT, Resemble AI), cloning
  each character from a reference clip. The user rated its line readings
  best of the models that run on a Mac, ahead of Ming-3.0 and Qwen3-TTS.
- It runs live on the reader's machine. Kinetic does not distribute the
  model: the reader opts in, and the app downloads it.
- Every speed-up found in the research is used: each character's voice
  conditioning is computed once, and the model's text-to-token
  transformer is quantized to 8 bits when it loads. 4-bit only if it
  ever gives a smaller download. (The research's 0.35x real time on an
  M2 left out the decoder; item 2 measured 1.03-1.11x, and item 2b looks
  for the speed back.)
- Voices are designed at author time with Qwen3-TTS 1.7B VoiceDesign:
  the author describes a character, picks one of several takes, and that
  take ships as the character's reference. It was the only usable voice
  designer tried.
- No Fish recording support, and lines are spoken as written, with no
  direction markup.
- The Mac app first, demonstrable with its in-app download; then as far
  as possible with the Windows app, checked over SSH on the user's
  Windows PC.
- The user is away for this phase: the orchestrator decides open points
  and lists them in docs/voice-reading.md, "Questions for the user".

The orchestrator's choices, within those decisions:

- **One voice install per machine.** Mac:
  `~/Library/Application Support/Kinetic/Voice/`; Windows:
  `%LOCALAPPDATA%\Kinetic\Voice\`. Every Kinetic game app on the machine
  shares it. It holds a private Python, the pinned packages, the model
  files, the helper and a cache of generated lines.
- **The helper.** A Python program of ours, `kinetic_voice`, embedded in
  each app's binary and written into the voice folder, so app bundles keep
  their layout. The app starts it with the private Python and talks to it
  by JSON lines on stdin and stdout: no network port, so no firewall
  prompt. It installs the packages and model files, then voices lines.
- **The download.** The app fetches the Python build (python-build-standalone,
  sha256-pinned) and unpacks it with the system `tar`; the helper then
  installs pinned wheels by hash (`pip --require-hashes --only-binary
  :all: --no-deps`) and fetches the model files at pinned revisions with
  sha256 checks and resume. On the Mac that is about 3.3 GB: the model
  2.71 GB, its speech tokenizer 0.49 GB, the runtime about 0.15 GB. The
  sources are python-build-standalone's GitHub releases, PyPI and Hugging
  Face; the user never touches a terminal.
- **The bridge.** `window.kineticHost` gains `voice: true` on hosts that
  offer it. The page sends `{type: "voice", op, ...}` through `send`; the
  host answers by calling `window.__kineticVoice(event)`. Generated audio
  comes back as base64 WAV (24 kHz, 16-bit mono).
- **The manifest.** An optional top-level `voices` object maps a speaker
  name, exactly as items give it, to `{file, text?, description?}`: the
  reference clip (an audio file with its `.js` script, as tracks have),
  its transcript and the description it was designed from. An optional
  `narrator` voice of the same shape speaks lines with no speaker.
- **What is spoken.** With spoken lines on, every item with text whose
  speaker has a voice (or, with no speaker, when there is a narrator) and
  no recorded `audio.voice`. Thoughts are spoken in the speaker's voice.
  Speaker names are not spoken. A recorded voice line always wins.
- **How it plays.** A generated line behaves like a recorded voice line:
  the Voice bus and volume, held under the Esc screen, the branch map
  and a hidden page, stopped when the reader leaves the item, and
  auto-forward waits for its end. The player asks for the current line
  and the next three along the reading path, newest first, and drops
  requests the reader has moved past. A line not ready on arrival plays
  when it is ready, if the reader is still there; auto-forward waits for
  it up to 20 s. Generated lines are cached on disk by the helper, keyed
  by model, settings, voice and text, so a reread is instant.
- **The setting.** A "Spoken lines" row on the Esc screen, shown only in
  an app that offers voice and in a game with `voices` or `narrator`. It
  offers the download with its size, shows progress with Cancel, then an
  on/off switch (on after the download) and "Remove" to free the space.
  Errors show with Retry. On an Intel Mac the row says it needs Apple
  silicon.
- **Casting.** `tools/cast_voices.py` reads a JSON file of speaker
  descriptions, makes four candidate takes each with Qwen3-TTS
  VoiceDesign (Apple silicon; its packages pinned in
  `requirements-voice.txt`, outside the converter's install), and writes
  them with a listening page (`design`). `pick NAME=N` copies the chosen
  take into the game as FLAC with its `.js` script and records it in
  `voices`; `record NAME=FILE` uses the author's own clip instead.
- **Windows.** The same helper with a PyTorch backend running Resemble's
  own `chatterbox-tts` package, on CUDA when an NVIDIA GPU is present and
  otherwise on the CPU (measured; if too slow, the row says so).

1. The manifest's `voices` and `narrator`. Schema,
   docs/content-format.md (a "Voices" section), validator (paths and
   scripts as for tracks; a voice no item's speaker uses is a warning),
   `types.ts`, parseManifest's path checks. Tests: validator cases
   (valid, missing file, missing script, bad shape, unused voice), the
   demo still validates, manifest.test.ts.
2. The helper, Mac backend. `apps/voice/kinetic_voice/` (stdlib only
   outside the engine): the JSON-lines protocol (`install`, `status`,
   `voice`, `speak`, `cancel`, `quit`, and progress events), the install
   steps for a lock file (`apps/voice/lock-macos-arm64.json`: wheels with
   hashes, model files with revisions and sha256), the Chatterbox MLX
   engine with the speed-ups, a priority queue (the reader's current line
   first), and the disk cache. A fake engine for tests. Tests: protocol,
   queue order and cancel, cache keys, install against a local file
   server with fake wheels and model files (hash failure, resume, cancel),
   and one real check on this Mac: install into `.tmp`, then voice the
   test line and time it.
2b. Faster lines (added 2026-11-15 from item 2's real check). Lines take
   1.03-1.11x real time on an M2, too slow to keep ahead of a reader.
   Find a setting or change that brings it well under real time without
   an audible loss, judged by Whisper, the speaker match and the pause
   and stress measures of docs/voice-reading.md, with samples kept for the
   user. Candidates: fewer flow steps, Chatterbox Turbo's one-step decoder
   behind the multilingual model's tokens, compiling the decoder. Also
   stream a line in chunks, so it can start before it is finished.
3. The Mac host. A shared `apps/macos/VoiceEngine.swift` compiled into
   the app and the WebKit driver: the voice folder, downloading and
   unpacking Python (progress, cancel, resume, disk-space check), writing
   the embedded helper, running and restarting it, and relaying the
   bridge. `KineticHostBridge` advertises `voice` and accepts the voice
   messages from the main frame only. Test overrides by environment
   (voice folder, download base URL, helper command) for the driver.
   Tests: build_apps (the helper embedded, the bundle listing unchanged),
   driver-based scenario parts with a fake helper and a local server.
4. The player. The Esc screen row and its states; the voice client
   (status, install, cancel, remove, voice registration with the
   reference clips' bytes, speak, cancel); the lines chosen as above;
   prefetch and dropping; playback through the Voice bus with the hold
   rules above; a game with `voices` but no audio still mounts sound and
   shows the Voice volume. Tests: unit tests for line choice, prefetch,
   the hold and the row; a `spoken` scenario file on Chrome and WebKit
   with a fake host.
4b. Streamed lines in the player (added 2026-11-15 from item 2b). When
   the reader reaches a line that is not ready, the player asks for it with
   `stream: true` and plays its chunks back to back without a gap as they
   arrive, so the line starts after about 1.7 s instead of after the whole
   line; prefetched lines stay unstreamed (streaming costs about 1.6x the
   work). The hold counts from the first chunk and ends at the line's end.
   Tests: unit tests for chunk scheduling and the hold; spoken scenario
   parts with the stand-in host streaming.
5. Casting. `tools/cast_voices.py`, `requirements-voice.txt`. Tests: the
   picking and manifest writing with a fake generator; one real casting
   run on this Mac.
6. The voice demo. `fixtures/build_voice_demo.py` builds the gitignored
   `fixtures/voice-demo`: two characters and a narrator over the demo's
   pictures, with reference clips cast by item 5 and committed under
   `fixtures/voices/`. Built as a Mac app and checked end to end on this
   Mac: the download into a `.tmp` voice folder, then a walk with the
   lines generated and their timing recorded. The user's own voice folder
   is left empty, so the demo starts with the download.
7. Docs. docs/voice-reading.md (the Mac models round, the decisions,
   "Questions for the user"), CREATE.md ("Giving characters voices"),
   README, apps/README.md (the voice bridge), docs/packaging.md,
   docs/stack.md (the voice install is the one opt-in download), AGENTS.md
   (the commands), CHANGELOG.
8. The helper, Windows backend. The PyTorch engine and
   `apps/voice/lock-windows-x64.json` (CPU and CUDA variants), with the
   install and a timed line checked over SSH on the user's PC, on CUDA and
   forced to the CPU.
9. The Windows host. Embedded helper, the voice folder, downloading and
   unpacking Python, running the helper, the bridge over
   `chrome.webview.postMessage` and `ExecuteScript`. Tests: `go test` on
   the neutral parts, `GOOS=windows go vet`, the cross-build; over SSH, a
   headless run of the download and helper. The windowed app needs the
   user.
The user's decisions after trying the Mac demo (2026-11-16):

- The sound controls follow what the game has. The Volumes sheet shows
  Music only for a game with music or ambience, Effects only with
  effects, and Voice only with voice lines, recorded or spoken. A game
  with none of them shows no Volumes... button. The Spoken lines row
  goes: the voice model's download button takes the Voice slider's place
  in the sheet, with its explanation in a ? help shown on hover. Once
  the model is installed the slider shows, with a small "remove voice
  model" button beside the Voice label. There is no on/off switch for
  spoken lines; the Voice volume controls them.
- A drag on a slider that ends outside the sheet must not close it.
- Every line of the demo is spoken, the radio's too.
- Windows offers spoken lines only with an NVIDIA card. Without one, the
  download button shows greyed out and its ? says why.
- Recorded lines. A large game's voices come to about 0.8 GB as Opus at
  16 kb/s in base64 scripts (docs/voice-reading.md, "A large game"),
  against a model download of 3.3 GB on the Mac and 6.8 GB on Windows.
  So authors get a tool that records every line with the same engine,
  compresses it and writes it into the manifest as recorded voice lines.
  A game whose lines are all recorded offers no download: the Voice
  slider shows at once, in a browser tab too.

The orchestrator's choices, within those decisions:

- A Voice volume of 0 asks the engine for no lines. The `spokenLines`
  setting goes; a saved or imported one is ignored.
- The voice model is offered only when some line needs it: an item that
  would be spoken and has no recorded `audio.voice`.
- Windows drops the lock's CPU variant. With no NVIDIA GPU, or a driver
  older than the lock's minimum, the host reports voice as unsupported
  with the reason, the state an Intel Mac already shows.
- The recorder drives the same `kinetic_voice` helper as the apps, from
  the machine's voice install, so a recorded line sounds as the live one
  would. Each line's seed comes from its voice and text, so a rerun
  records the same audio. A rerun records only new or changed lines and
  deletes the files it made that no item uses any more.

10. Sound controls by content (added 2026-11-16, user). The Volumes
    sheet's rows by what the game has, the Voice row's download, help,
    progress, error and remove states in place of the Spoken lines row,
    no `spokenLines`, a Voice volume of 0 asking for no lines, and no
    Sound row or `v` for a game with no sound the reader can hear.
    Tests: unit tests for the rows, the Voice row's states and the help;
    `spoken`, `screens`, `audio` and `machost` scenario parts on Chrome
    and WebKit.
11. A drag that ends outside the Volumes sheet leaves it open (added
    2026-11-16, user): the scrim closes the sheet only for a press that
    starts and ends on it, and the confirmation box the same way. Tests:
    a unit test and a scenario part for the drag.
12. Windows voice needs an NVIDIA card (added 2026-11-16, user). The CPU
    variant removed from the lock and the engine; the host's unsupported
    state with its reason; the greyed button and its ? text in the
    player. Tests: go test, vet, the cross-build, apps/voice tests, a
    player unit test; over SSH, the host's check on the user's PC.
13. Recorded lines (added 2026-11-16, user). `tools/record_lines.py`
    records every line that would be spoken, with the helper and the
    machine's voice install (installed first if missing, as the apps do),
    as mono Opus in WebM at 16 kb/s (`--bitrate`) with the pinned ffmpeg,
    each file with its `.js` script, a track per line in `audio.tracks`
    and the item's `audio.voice`. It resumes after an interruption and
    reports progress with time left. Docs: CREATE.md, content-format.md,
    voice-reading.md. Tests: a fake engine for the manifest writing,
    reruns and cleanup; one real recording of the voice demo on this Mac,
    played in Chrome and WebKit with no voice install.
14. The radio's voice (added 2026-11-16, user). A fourth reference clip,
    designed with `tools/cast_voices.py` and committed under
    `fixtures/voices/`, gives the demo's radio a voice. Tests:
    tools/test_build_voice_demo.py.
15. App wording (added 2026-11-16, user). In a game app the player's
    words never mention a browser: the Progress help says "Saved as you
    read. Export and Import carry it to another device." and every other
    text that names a browser (the import box, storage errors, the window
    controls) has an app wording, chosen by whether a host is present.
    The browser tab keeps today's words. Tests: unit tests for each text
    in both forms; a `screens` part with the emulated app host.
16. Phase-closer: full suites; VERSION 1.9.0, the CHANGELOG dated, tag,
    `main` fast-forwarded. The user approved the Mac and Windows apps on
    2026-11-16.

Tests and fixtures: synthetic text only, and the reference clips are
designed voices, not anyone's recording.

## Phase 53: Docs after 1.9.0 (2026-11-16, user)

Three docs released in 1.9.0 still describe spoken lines on Windows as
still to come, though the Windows program has them (Phase 52, item 12):
CREATE.md, "Giving characters voices" ("The Windows program is getting
the same sheet ... Until it ships"), README.md's feature list ("in the
Mac app (the Windows program is next)") and docs/packaging.md ("needs the
Mac app today (the Windows program is next)"). The user asked for them to
be fixed. Docs only, so this phase closes as the patch release 1.9.1.

1. Windows spoken lines in the docs. Those three places, and any other
   user-facing doc found saying the same (a grep of the Markdown for
   wording that puts Windows spoken lines in the future, or that says
   only the reader's Mac generates lines), describe the shipped
   behaviour: the Mac app (Apple silicon, macOS 14 or later, about
   3.3 GB) and the Windows program (an NVIDIA card with driver 570.65 or
   later, about 6.8 GB) both offer the download; elsewhere the button is
   greyed out and its ? says why; a browser plays unrecorded voices
   silently. docs/progress.md and the plan's history stay as written.
   Tests: none (Markdown only); the full pytest at the close covers the
   tests that read the docs.
2. Phase-closer: full suites; VERSION 1.9.1, the CHANGELOG dated, tag,
   `main` fast-forwarded.

## Phase 54: Item trace for tests (2026-11-17, converting agent)

The converting agent's check for decisions with `continue` routes must
show that a first-time reader goes from a pick straight to the
decision's `continueAt` with no stray choice screen, and that Play all
runs each route once. It cannot ask the player which items were shown,
so it reads the player's IndexedDB state writes. Those writes coalesce
during a skip burst (the writer keeps one write in flight and one
pending snapshot, `player/src/main.ts`), so runs of items never reach
the log: on a 57,232-item draft with 50 such decisions the check failed
5 times, reaching the next choice screen before `continueAt` showed in
the log, or jumping over about 120 items. The stage's `data-item`
(Phase 46, item 2) names the item on screen, but a poll misses the
items of a burst too. They asked for an opt-in, test-only trace of
every screen shown, in order, absent from normal play, and for
check-game to expose it; they are fixing their tool meanwhile and
would switch to the trace, keeping page reading for older players.

Settled from the request (the record's names were left to us): the
trace is both an array and an event; it records arrivals, so a skip
burst's items all appear; a video's segment steps are not arrivals and
get no record (an arrival never lands on a segment); the array is
capped with a counter, never silently; nothing is heard or timed
differently. A feature, so this phase closes as 1.10.0.

1. Player trace. `window.KINETIC_TEST_TRACE = true`, set before the
   player starts, turns it on; the player reads the flag once at start
   and, when it is unset, subscribes nothing and defines no globals.
   When on, every record is appended to `window.__kineticTrace` (an
   array the player creates) and dispatched on `document` as a
   `kinetic:item` `CustomEvent` whose `detail` is the same record
   (frozen, plain JSON). Records, in the order they happen:
   - `kind: "item"`, one per machine arrival (`Machine.arrival()`, its
     number changing; a re-emit gives none): `itemId`, `type` (the
     item's type: image, animation, video, text), `arrival` (read,
     skip, walk or jump), `routeStack` (the open routes, outermost
     first, as `{ decision, route }` ids, as the saved state has them),
     `playAll` and `skipping`.
   - `kind: "choice"`, each time a choice screen opens (a new
     arrival's, a choice appearing on the same item, or a different
     decision's): `itemId` (the item it is drawn over), `decisionId`,
     `routes` (the route ids offered, in order), `returnRow` (the
     "Return to main route" row is offered), `autoPick` (Play all is
     answering it), `walked` (the wheel walked onto it), with
     `routeStack`, `playAll` and `skipping`.
   - `kind: "end"`, each time the end card shows: `itemId`, with
     `routeStack`, `playAll` and `skipping`.
   Every record carries `n`, counting from 0 per page load over all
   records, so a gap shows. Within one state change an item record
   comes before its choice or end record. The array holds at most
   200,000 records; past that a record is not appended but still gets
   its `n` and its event, and `window.__kineticTraceDropped` counts it.
   A reader may empty the array (`length = 0`) to make room; the player
   keeps appending to the same array. A render-layer module subscribed
   from main.ts; the game apps never set the flag. Tests (vitest): every
   item of a Tab skip burst appears once, in order, matching the
   machine's own path; a Play all walk over decisions with continuing
   routes (each route once, then `continueAt`, no other choice record);
   choice records with the return row, play-all countdown and a walked
   screen; an end record; the cap and its counter; draining; no flag, no
   globals and no listener. Scenario file `trace`, Chrome and WebKit: a
   skip burst over `fixtures/demo` traced with no gap and the event's
   detail equal to the array's record; no flag, no `__kineticTrace`.
2. The trace in the testing tools. `openGame(folder, { trace: true })`
   sets the flag before the player starts; the handle's `trace()`
   resolves with `{ records, dropped }`, the records since the last call
   (it empties the page's array), and rejects naming the folder's
   player when that player keeps no trace (an older player).
   `check-game --trace FILE` traces its walk and writes every record to
   FILE as one JSON line, and the summary says how many records and how
   many dropped; an older player fails the run with exit 1 and that
   reason. Tests: the argument parsing (walk.test.mjs), the handle on a
   built demo with a pick and a Play all run (kinetic.test.mjs), and the
   written file's records numbered from 0 with no gap.
3. Docs: CREATE.md, "Testing your game" (the trace: flag, records,
   event, cap and draining, detecting an older player with
   `folderKineticVersion`, the stage's `data-item` for the one item on
   screen; `trace()`; check-game `--trace`), AGENTS.md's check-game
   line, docs/verify-player.md (the `trace` scenario), the CHANGELOG.
4. Phase-closer: full suites; VERSION 1.10.0, the CHANGELOG dated, tag,
   `main` fast-forwarded.

## Phase 55: Reliable WebKit map checks, plain commit messages (2026-11-17, user)

Phase 54's closing WebKit run failed 10 checks in the scenario files
`bookmarkmap` and `screens`, though its first full run passed them. Run
alone at load average 5-8 (nothing else busy), the two files failed 1
run in 3 at 1.10.0 and 2 runs in 4 at 1.9.1, so the fault predates the
trace; Chrome passes them. The checks seen failing: "through 8 drags
the cards and the lines move together" (a drag of dx -160, dy 20
scrolled 0 where 20 was wanted), "a drag that starts on a card scrolls
the map...", "clicking a card opens its bookmark", "x at Full size
deletes the bookmark...", then a cascade of later steps in the same
part (m reopens the map, the x on a card, reload resumes, the bookmark
at its new place, `u` from chain-still-3), and once the screens check
"skip from the bookmark stops on inserted-1". The user asked for a fix.

The user also asked that commit messages describe the change rather
than record test runs: recent subjects run to 200 characters of test
counts and verify results. No repo file says how to write them, so
agents copied the history.

A fix with no new feature, so this phase closes as the patch 1.10.1.

1. Commit messages. AGENTS.md's Git section says how the orchestrator
   writes them: a short subject, `area: what changed` (player, tools,
   converter, windows, macos, docs...), with the phase and item when
   there is one; a body only when the reason or the shape of the
   change needs saying; no test counts, verify results, load averages
   or other run evidence, which belong in the item's evidence note in
   docs/progress.md; planning and closing commits likewise (the closer
   says the release, e.g. `release 1.10.1`). History is not rewritten.
   Tests: none (Markdown); the closer's full pytest covers tests that
   read AGENTS.md.
2. WebKit map checks. Find why `bookmarkmap` and `screens` fail on and
   off on WebKit, and fix the cause: a race in the scenarios' drag or
   click helpers, in the WebKit driver, or a real player fault on
   WebKit (Safari readers and the Mac app), which is fixed in the
   player, not hidden in the test. A step that fails stops its part
   cleanly rather than cascading where the harness allows. The report
   names the cause with the evidence for it. Tests: a unit test for a
   player or driver fault where one can show it; `npm run verify --
   --webkit bookmarkmap screens` passes 10 runs in a row at normal load,
   and the same files on Chrome.
3. Phase-closer: full suites; VERSION 1.10.1, the CHANGELOG dated, tag,
   `main` fast-forwarded.

## Phase 56: Translations (2026-11-16, user)

Planned as Phase 54 on the `language` branch and renumbered 56 when
that branch was rebased onto develop's Phases 54 and 55 (2026-11-17);
its commits before the rebase say "Phase 54".

A game can be read in more than one language, in one folder, and the
player's own words come in many languages. The user scheduled
docs/future.md's "Translations" entry, which is removed from there. A
converting agent's feasibility note (2026-11-16) fed the design: its
game's original ships seven filled translations for about 96% of its
lines, and its measurements (German 1.17 of the English characters,
Chinese 0.37, the longest German line three wrapped lines in the band)
show that one translated text per item fits the existing band. The
design serves freshly written games too, whose translations come later
from contributors.

The user's decisions (2026-11-16):

- **The Language control** sits in the Esc screen's title bar, at the
  right of "Esc or Space closes", and shows only when the game has more
  than one language, so its presence changes no height. Below 700px wide
  it stays on the title's line. It shows a globe and the current
  language in its own name; a click opens a list over the screen (each
  language in its own name), so opening it moves nothing either. Escape
  closes the list first, then the screen.
- **A missing line** is a build-time warning (the validator reports each
  one and the coverage per language); in play it shows the original.
- **The starting language** is the reader's system language when the
  game has it (a loose match: `de-AT` takes `de`), otherwise the game's
  own. The reader's choice on the Esc screen then wins, saved in the
  settings per `storyId`.
- **The player's own words** (Esc screen, help, choice hints, end card,
  branch map, Volumes sheet, pills, confirmation boxes) come from a
  catalogue in as many languages as can be written well and drawn by
  system fonts.
- **Fonts:** system fonts only. A language file can neither name nor
  ship a font. The player chooses a readable system stack per writing
  system and marks text with its language, so Chinese, Japanese and
  Korean draw their own forms of shared characters. Shipped fonts are
  not wanted at all (docs/future.md, "Not wanted").
- **Spoken lines:** the shown language is spoken. A language file may
  carry its own recorded lines; without one for an item, the apps
  generate the line live in the shown language, and a browser, or a
  language the engine lacks, stays silent. A language file may instead
  say "keep the original voice lines": then the base recordings play
  under its text, like subtitles. The converter sets that for Ren'Py
  games with acted `voice` lines, as Ren'Py itself does.
- **Pictures** are the same in every language. Per-language pictures
  wait in docs/future.md as a maybe.
- **The translator format** is PO (gettext) only, for games and for the
  player's own catalogue.
- **Right to left** is supported fully, within limits: game text,
  choices, prompts, route labels, the Esc screen, help, end card and
  pills mirror for Arabic, Persian, Hebrew and Urdu; the branch map's
  layout does not (its labels still run right to left), and arrow keys
  keep their physical meaning.
- **The Language control lists the story's languages only**
  (2026-11-17, after checking the demo): the player's other control
  languages come from the system, app or browser language, not from
  the control, so it stays absent in one-language games.
- **kinetic-extract** reads Ren'Py's `translate` blocks: an official
  Ren'Py feature, with a real example in the corpus (a game with `tl/`
  folders in 14 languages, about 4,400 dialogue blocks each, plus
  `translate xx strings` blocks for menu choices). It ignores Ren'Py's
  `translate xx style` fonts and per-language file replacements, which
  the decisions above leave out.

The orchestrator's choices, within those decisions:

- **One folder.** `manifest.json` stays in its base language and
  unchanged apart from two optional fields: `language` (the base, a BCP
  47 tag, default `en`) and `languages` (the tags of the language files
  present, since a page opened from disk cannot list a folder). Older
  players ignore both and play the base. `schemaVersion` stays 1.
- **One language file per language**, `lang/<tag>.json`, with a
  generated `lang/<tag>.js` beside it so it loads from disk as
  `manifest.js` does. Only the chosen language loads. It holds the
  `language` tag (equal to the file name), an optional `name` (else the
  player names the language with `Intl.DisplayNames`), `title`,
  `version`, `items` (item id to its text), `speakers` (the manifest's
  speaker string to the name drawn), `decisions` (decision id to its
  `prompt` and route id to `label`), optional recorded `voice` lines
  with their tracks, and `keepOriginalVoice`. Every translated string
  records a short hash of the base text it was made from, so the
  validator can say which translations are stale. Nothing else is
  translatable: `thought`, media, timing, branches and ids stay the
  manifest's.
- **One item, one text.** A translation never splits an item over
  several screens or merges items. Saves, bookmarks, `#start`, the seen
  set and progress stay per item, so switching language redraws the
  current screen and keeps everything.
- **Speakers stay keys.** The manifest's `speaker` remains the identity
  (the `voices` keys, tools); the language file's `speakers` table
  changes only what is drawn. Uppercase speaker names follow the shown
  language (Turkish `i` becomes `İ`).
- **A stale translation** (its base text changed since) still shows in
  play; the validator warns, and the next PO export marks it for review.
- **The player's language** (the user, 2026-11-17, replacing the
  orchestrator's first rule) follows the reader's system (or app, or
  browser) language when the catalogue has it, otherwise English. The
  Language control changes the story only, never the controls: a pick
  of the original language had pinned the controls to it over a per-app
  language. So a reader of a game with one language still gets controls
  in their own language.
- **Catalogue languages** (39, English included): Arabic, Bulgarian,
  Catalan, Chinese (Simplified and Traditional), Croatian, Czech,
  Danish, Dutch, English, Finnish, French, German, Greek, Hebrew, Hindi,
  Hungarian, Indonesian, Italian, Japanese, Korean, Malay, Norwegian
  Bokmål, Persian, Polish, Portuguese (Brazil and Portugal), Romanian,
  Russian, Slovak, Spanish (Spain and Latin America), Swahili, Swedish,
  Thai, Turkish, Ukrainian, Urdu and Vietnamese. Agents write the drafts;
  each PO file says in its header that it is an unreviewed draft, and
  CREATE.md invites corrections. A language whose text a system font
  on macOS or Windows cannot draw, or whose words do not fit the
  screens, is dropped and listed in its item's evidence note.
- **Reading time per language.** The hold rule counts code points, so a
  Chinese line would get about a third of an English line's time for the
  same meaning. The player scales `msPerChar` by a per-language factor
  from its own table, measured from the corpus example's parallel
  translations (characters per language against English, as the
  feasibility note measured Chinese at 0.37). Languages not in the table
  use 1.

1. The format. Schema for the manifest's `language` and `languages` and
   for a language file (`lang.schema.json`); docs/content-format.md, a
   "Translations" section; `types.ts`; the validator: each language file
   and its `.js` agree; the tag matches the file name and the
   manifest's list; a file the list names exists; an unknown item,
   decision, route or speaker is an error; an empty text is an error;
   a prompt of 200 characters or more, or a label of 120 or more, is an
   error; a missing string is a warning, with coverage per language; a
   stale string (base hash differs) is a warning; a text over 1.5x its
   base, or longer than the game's longest base text, is a warning;
   recorded voice tracks check as tracks do. `fixtures/build_lang_demo.py`
   builds the gitignored `fixtures/lang-demo` from the demo's manifest
   and media with three language files (German, Japanese and Arabic),
   one missing line, one stale line, a speaker table, a translated
   prompt and labels. Tests: validator cases for each rule, the demo and
   the language demo validate, `tools/test_build_lang_demo.py`,
   manifest.test.ts.
2. The player's words in a catalogue, English only. Every reader-visible
   string the player draws (render/*.ts, `wording.ts`'s browser and app
   wordings, accessible names, pills, the confirmation boxes) comes from
   one catalogue by key, with English in TypeScript and other languages
   compiled at build time from PO files under `player/locales/`.
   Plurals by `Intl.PluralRules` categories, numbers by
   `Intl.NumberFormat`. Key-cap labels (Space, Tab, Esc, Enter) stay as
   keyboards print them. A pseudo-locale (every string wrapped and made
   40% longer) exists for tests only. Tests: unit tests of lookup,
   plurals and fallback; a scenario walking every screen and sheet in
   the pseudo-locale that fails on any visible text outside the markers
   or any text overflowing its box, Chrome and WebKit; the existing
   scenarios unchanged in English.
3. Choosing and showing a game's language. The player reads `language`
   and `languages`, picks the starting language as decided (matching
   `navigator.languages` by `Intl.Locale`, so `zh-TW` takes `zh-Hant`
   and `es-MX` takes `es-419`), loads `lang/<tag>.js` by script tag, and
   draws text, speaker names, prompts, labels, title and version through
   it, falling back to the base per string. `lang` (and `dir`) are set
   on the band, the choice screen, the end card and the map's labels,
   per string, so a fallback line carries the base language's tag. The
   title-bar Language control as decided: keyboard reachable, arrows
   move in the open list, Enter or a click picks, Escape closes the list
   only; switching redraws the current item, keeps position, picks, the
   seen set and auto-forward; the choice persists per `storyId` and
   survives a reload. Per-language reading time as decided. The
   system font stack per writing system (`:lang()` rules for Chinese,
   Japanese, Korean, Arabic, Hebrew, Thai and the Indian scripts, with
   the macOS and Windows system faces), and thoughts in those scripts
   drawn upright, told apart by colour alone, since their fonts have no
   italic. Tests: unit
   tests of matching and fallback; a `languages` scenario file on the
   language demo: the control absent in the demo and present in the
   language demo with the Esc panel the same height in both at 1280x800
   and 600 wide, switching on an item and at a decision, a bookmark
   restore landing on the same item in each language, reload keeping
   the language, the missing line showing the base, a Turkish-style
   uppercase check, Chrome and WebKit.
4. The player's words in every catalogue language. The 38 other PO
   files of the decided list, written as drafts and marked so;
   `npm test` checks every catalogue is complete with matching
   placeholders. The player's language follows the decided rule and
   changes with the Language control. Tests: the item 2 scenario run in
   each catalogue language at 1280x800, 700x600 and 600 wide (no
   overflow, no clipping, no text outside the catalogue), Chrome and
   WebKit; a language that cannot pass is dropped and listed.
5. Right to left. `dir="rtl"` on the document for Arabic, Persian,
   Hebrew and Urdu (catalogue or game text); `index.html`'s CSS moves to
   logical properties (start and end, not left and right) so the Esc
   screen, help, Volumes sheet, end card, pills, choice list and band
   mirror; switches, sliders and the speed steps read right to left; the
   branch map's layout stays as it is, its labels right to left; arrow
   keys keep their physical meaning. Tests: an `rtl` scenario file
   (mirrored geometry: Keys at the right of Settings, the Language
   control at the left of the title bar, the slider's minimum at the
   right; no overflow) in Arabic and Hebrew, Chrome and WebKit, and the
   existing scenarios unchanged left to right.
5b. The route pill and the end card, and Arabic-script asides (leads
   from item 5). On an ending the route pill ("Route 2: an ending")
   draws over the end card's box at the top of the screen, in every
   direction; they must not overlap at any window size (stack them, or
   move one). The end card's hint and the resume notice (`.ui-aside`)
   are italic in Arabic, Persian and Urdu, whose faces have no italic,
   so the browser slants them: draw them upright there, as for Chinese,
   Japanese and Korean. Tests: a scenario check that the pill and the
   end card's boxes do not intersect at 1280x800, 700x600 and 600x900,
   Chrome and WebKit; the `uilanguages` style check extended to ar, fa
   and ur.
6. Spoken lines per language. The player passes the shown language to
   the voice helper for live lines, and speaks nothing live in a
   language the engine lacks; a language file's own recorded lines play
   in that language; with `keepOriginalVoice` the base recordings play
   under it, and without it they do not. `tools/record_lines.py --lang
   TAG` records a language's lines into its language file. The helper's
   cache key already includes the language; confirm it. Tests: helper
   tests with the fake engine for `lang`; record_lines tests for
   `--lang`; the `spoken` scenario file extended (the stand-in host
   receives the shown language; base recordings silent under a
   translation without `keepOriginalVoice`, playing with it), Chrome
   and WebKit, and `machost` on WebKit.
6b. Sound controls per language, and base recordings in the base
   language (leads from item 6). The Sound row, the Volumes...
   button and `v` are decided at boot from the base and the starting
   language only: a language with voice where neither has sound gets no
   button, and a language with no sound opens an empty sheet. Decide
   them from what the shown language can play, live on a switch (rows,
   the button, `v`, and the Keys row for `v`). `record_lines.py`
   without `--lang` records in the helper's default `en`; record base
   lines in the manifest's `language` (refusing a base language the
   engine lacks). A game whose every line in every language is recorded
   creates no voice client, so it sends the host no `status`. Tests:
   unit tests of the per-language sound content; `spoken` and `audio`
   scenario checks on copies with sound in only one language, Chrome and
   WebKit; record_lines tests for a German-base game.
7. The game apps. The page tells the host its language
   (`{type: "language", tag, dir}` through `send`); the Mac app retitles
   its menu items and window title from a table the build generates
   from the catalogue; the Windows program retitles its window. The
   dialogs either app shows before the page loads use the system
   language from the same table. Tests: build_apps tests (the table
   embedded), the Go tests for the Windows message, a `machost`
   scenario part for the Mac message, WebKit.
7b. The Mac app's per-app language (the user, 2026-11-17, checking the
   demo). macOS System Settings, Language & Region, Applications, says
   the game app "doesn't support additional languages", because its
   Info.plist declares none. Declare the catalogue's languages
   (`CFBundleLocalizations` from `apps/host-words.json`'s languages,
   in the forms macOS lists, and `CFBundleDevelopmentRegion` `en`), so
   a reader can give the app its own language there; the page's
   `navigator.languages` and the menus then follow it. Tests:
   build_apps tests (the keys present, matching the catalogue); a
   driver check that a per-app language preference reaches the page.
7c. The controls follow the system language only (the user,
   2026-11-17, after an explicit pick of English kept the demo app's
   controls English under a per-app Chinese). `uiLanguageFor` ignores
   the reader's pick: the best catalogue match of the system languages,
   else English. A pick changes the story's text, speakers, prompts,
   labels and title, and its per-string `lang` and `dir`, not the
   controls, the document's `lang`/`dir` or the host's `ui`. Tests:
   unit tests of the rule; the `languages`, `rtl` (its live part: a
   pick of Arabic turns the story right to left and leaves the screen
   left to right), `uilanguages` and `machost` expectations; docs that
   describe the rule.
8. The translator tools. `tools/translations.py export <folder> TAG`
   writes `<tag>.po` with one entry per item text, speaker, prompt,
   label, title and version: the id as `msgctxt`, the base text as
   `msgid`, and as comments the speaker, the item's type, the previous
   and next two lines, the decision and route, and the base length.
   Exporting a language that already has a file merges: translations
   kept, new strings added, stale ones marked fuzzy. `import <folder>
   FILE.po` writes `lang/<tag>.json` and `.js`, records base hashes,
   adds the tag to `languages` and regenerates `manifest.js`; a fuzzy
   entry imports as stale. `status <folder>` prints coverage and stale
   counts per language. `kinetic_extract/schema_copy.py` also copies
   `lang.schema.json` into a folder that has language files (a lead
   from item 1). A pinned pure-Python PO library or our own
   reader, as the item's tests decide. Tests:
   `tools/test_translations.py`: export, import of a translated file
   that then validates, re-export after a base change marking fuzzy, an
   unchanged round trip reproducing the file, Poedit-style line
   wrapping read back, refusal of a PO for another game.
9. kinetic-extract reads Ren'Py translations. Dialogue blocks under
   `game/tl/<lang>/` matched to items by Ren'Py's translation
   identifier (the label and the hash of the say statement, computed as
   Ren'Py computes it), `translate <lang> strings` blocks for menu
   choices and character names, a language-tag table for Ren'Py's
   folder names (`zhCN` to `zh-Hans`, `ptBR` to `pt-BR`, `esLT` to
   `es-419`, `None` skipped), and `--language-map` for others;
   `keepOriginalVoice` set when the game has `voice` statements; style
   blocks and file replacements ignored and counted in the report.
   Lines merged into one item join their parts' translations. Tests: a
   `tl/de` folder added to `fixtures/renpy_demo` with dialogue, strings
   and a style block; converter tests of identifier matching, the tag
   table, coverage and the report; a read-only real check on the corpus
   example (coverage per language in the evidence note, the game not
   named).
9b. Converter leads from item 9. (a) An `extend` line becomes an item
   of its own whose speaker is drawn as "extend": append it to the
   previous say's item, as Ren'Py shows it (this changes output only
   where today's is wrong; list any changed item ids in the evidence).
   (b) `define x = Character(_("Name"))` and similar wrapped names are
   read as the display name, so `strings` blocks can translate speakers.
   (c) `--base-language TAG` names a game's own language (written to the
   manifest's `language`), so a game written in another language that
   ships `tl/english` gets an English language file. (d) A block whose
   English changed since translation is kept, with `from` set to the
   hash of the old English in its commented code, so it shows as stale
   instead of being dropped. (e) `tl/` scripts inside `.rpa` archives
   are read (compiled-only `.rpyc` stay counted, not read). Tests:
   synthetic converter cases for each; the demo's golden output updated
   only where (a) changes it.
9c. Archive script pairs and concatenated names (leads from item 9b).
   An `.rpa` archive holding both `x.rpy` and `x.rpyc` has both walked
   (`rpa.script_entries` drops only exact duplicates), duplicating the
   story and costing a decompile; prefer the `.rpy`, as for loose files.
   Item 9b made `Character("Ana" + x)` give the variable name where it
   used to give "Ana": restore the leading literal for such
   expressions. Tests: synthetic converter cases; a read-only timing
   check of the corpus game whose walk did not finish in 10 minutes.
9d. Asset lookup speed and walk-scope consistency (leads from item
   9c). `AssetArchives.candidates` scans every key of every archive
   twice per lookup (about 0.2 s a call; 84 of 85 s in a profiled
   slice): build an index by stem and base name once. A loose script
   in a subfolder of `game/` is never walked (the walk is top-level
   only) yet shadows an archived script with the same key, and item 9's
   translation identifiers read it: only walked scripts may shadow or
   feed identifiers. `--files "*.rpy"` excludes archived `.rpyc`
   members but maps to `*.rpyc` for loose ones: make archives follow
   the loose rule. Tests: synthetic converter cases; the walk timing of
   item 9c's corpus game again.
10. Tools and docs around it. `check-game --lang TAG` walks with that
    language shown and reports fallbacks and stale lines met;
    `tools/assemble_folder.py` and `tools/upgrade_folder.py` carry
    `lang/`; docs/packaging.md. CREATE.md gains "Translating a game":
    the author's flow, a contributor's flow (Poedit, or Weblate or
    Crowdin for a project online), Ren'Py translations, what readers
    see, and how to correct the player's own catalogue. Tests:
    check-game tests for `--lang`, assemble and upgrade tests for
    `lang/`.
11. Phase-closer: full suites; VERSION 1.11.0, the CHANGELOG dated, tag,
    `main` fast-forwarded.

Sequencing: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 6b -> 7 -> 7b -> 8 -> 9 -> 9b -> 10 -> 11,
serial. Items 8 and 9 need only item 1 and may run before 3 if the
player items stall.

## Phase 57: An installable toolchain, and checks for agent conversions (2026-11-17, user)

The user asked which docs/future.md entries would help an agent convert
an existing Ren'Py game, then scheduled the useful parts: the author
checks an agent can read (a report per game, the route structure as
text, a proofreading export), the Ren'Py presentation a conversion
loses today (speaker colours, emphasis, crossfades, plus a documented
title and credits pattern), and the installable toolchain with a
Windows ffmpeg pin. Parts that serve only a person stay in
docs/future.md: the video range picker and the route graph drawn as a
page or SVG. The entries "Installable toolchain and Windows authoring"
and "Text and presentation" are removed from there; "Author checks and
helpers" keeps the person-only parts. Fonts stay unwanted (docs/future.md,
"Not wanted").

The repo moved to the public `sendub/kinetic` on 2026-11-17, so a
release download needs no sign-in.

The user's decisions (2026-11-17):

- **Installed from a wheel attached to each GitHub release**, with
  `pip install <release-url>`. The phase-closer builds the wheel and
  attaches it to the release from now on.
- **`kinetic check` runs check-game with the system Node.** The wheel
  carries check-game with puppeteer-core bundled into one file, so no
  `npm ci` and no clone; Node and Chrome (or the WebKit driver on
  macOS) stay prerequisites.
- **Emphasis is Ren'Py's own text tags.** The player honours `{i}`,
  `{b}`, `{u}` and `{s}` with their closing tags; `{{` is a literal
  brace. It drops the tags that only time the text (`{w}`, `{w=N}`,
  `{nw}`, `{fast}`, `{cps=N}`), shows `{p}` as a line break, and keeps
  the inner text of any other tag (`{size}`, `{font}`, `{a}`,
  `{color}`). Converted folders already hold these tags literally, so
  upgrading their player is enough. An older player shows the braces,
  as it does today.
- **Crossfades are set per item, in two kinds**: an optional
  `transition` on a visual item, `{"kind": "dissolve", "seconds": S}`
  or `{"kind": "fade", "out": S, "hold": S, "in": S}` (through black).
  The converter maps Ren'Py's `dissolve`, `Dissolve(t)`, `fade` and
  `Fade(out, hold, in)`; any other transition becomes a cut and is
  listed in the conversion report.
- **The Windows ffmpeg pin must match the shared goldens.** No pinned
  publisher builds Windows, so the item tries ffmpeg 9.0.2 builds from
  other publishers (gyan.dev, BtbN) on the user's Windows PC and pins
  the first whose self-test matches every existing golden. If none
  does, the item stops and reports to the user, who may then allow
  per-platform goldens.
- **The orchestrator records new pins**, under rules AGENTS.md gains:
  only by running `--pin` on that platform, only when the download
  matches the publisher's checksum, only while every shared golden
  matches, and listing every hash recorded in the evidence note. This
  phase pins Windows and linux-x86_64 (WSL on the same PC);
  linux-arm64 stays null with a setup error saying so. `macos-x86_64`
  is dropped: Intel Macs are not supported, as the Mac app is already
  arm64 only.
- **The apps come from prebuilt hosts in the wheel**, so making them
  needs no Swift or Go. Each release builds the Mac host and the
  Windows host once; `kinetic apps` writes each game's title, storyId
  and icon into its copy. The hosts read those settings at launch,
  which costs well under a millisecond and nothing afterwards (the Mac
  from Info.plist, which macOS reads anyway; the exe from one small
  resource).

The orchestrator's choices, within those decisions:

- **One command, old names kept.** `kinetic` has subcommands `setup`,
  `extract`, `media` (`ship`, `rebuild`, `posters`), `validate`,
  `assemble`, `apps`, `upgrade`, `check`, `report`, `routes`, `export`
  and `--version`. `kinetic-extract`, `kinetic-media` and the
  `tools/*.py` scripts keep working as thin wrappers, so existing
  agent notes and folders' instructions stay true.
- **Checks print for an agent.** `report`, `routes` and `export` write
  plain text by default and JSON with `--json`; none opens a page.
- **Speaker colours**: an optional top-level `characters` table, keyed
  by the manifest's `speaker` string, each with optional `nameColor`
  and `textColor` as `#rrggbb`. A language file's `speakers` table
  changes only the name drawn, so a translated name keeps its colour.
  The converter fills the table from `Character(...)`'s literal
  `color`, `who_color` and `what_color`.
- **Reading time counts what is shown.** The hold rule
  (docs/content-format.md, "Timing") counts the code points left after
  the tags are read, not the tags.
- **Transitions never delay navigation or text.** The item's text and
  speaker show at once; only the picture under them changes over time.
  Skip, the wheel, back, jumps (map, bookmark, `#start`) and
  `prefers-reduced-motion` cut. A key pressed during a transition ends
  it at once and moves on. Auto-forward's hold starts when the item
  shows, as now.
- **Version.** New optional manifest fields, so the phase closes as the
  minor 1.12.0; `schemaVersion` stays 1.

1. The format. Schema, docs/content-format.md, `types.ts` and the
   validator for `characters` (`nameColor` and `textColor` as
   `#rrggbb`; a key no item's `speaker` uses is a warning; a colour
   whose contrast with the text band is below 4.5:1 is a warning),
   `transition` on `image`, `animation` and `video` items (`dissolve`
   seconds above 0 and at most 5; `fade` parts each 0 to 5, with `out`
   or `in` above 0; any other kind is an error), and text tags in
   `text`, prompts, labels and language files (an unknown or unclosed
   tag is a warning; a tag never makes a text invalid). Content-format
   gains a "Text tags" section with the table of tags and what the
   player does with each, and "Timing" says the count excludes tags.
   `fixtures/build_demo.py` gains a coloured speaker, a line with
   `{i}` and `{b}`, a dissolve and a fade. Tests: validator cases for
   each rule; the demo validates.
2. The player draws tags and colours. Emphasis is built as DOM
   elements from the parsed tags, never through HTML; timing tags go,
   `{p}` breaks the line, other tags leave their inner text. Lines,
   prompts, route labels and language-file text all go through the
   same parser; the branch map, the end card and the help draw the
   plain text. Speaker colours apply to the name and the line, the
   thought style still distinguishes thoughts, and right-to-left text
   keeps working. Reading time counts shown code points. Tests: unit
   tests for the parser (every tag in the table, nesting, unclosed and
   unknown tags, `{{`, right-to-left text); scenario checks in Chrome
   and WebKit that italic and colour reach the page and no brace shows
   on the demo.
2b. Spoken lines say the shown text (item 2's lead). `spokenLine` in
    `player/src/render/spoken.ts` and tools/record_lines.py send the
    raw text, tags included, to the voice engine and use it as the
    cache and recording key. Both switch to the shown text (tags read,
    `{p}` a pause or space) together, so live lines still match
    recorded ones; a folder recorded before keeps working or the
    validator says to re-record. Tests: unit tests on both sides with a
    tagged line; the `spoken` scenario on Chrome and WebKit.
3. The player's transitions. `dissolve` fades the new picture in over
   the old; `fade` takes the old to black over `out`, holds, and brings
   the new in over `in`, all on the compositor (opacity only). The new
   item's first paint stays inside the 41 ms budget, the rules under
   "Transitions never delay navigation or text" hold, and a video's
   playback starts at once under its fade. Tests: unit tests for the
   rules (each cut case, a key during a transition, reduced motion);
   scenario checks in Chrome and WebKit; `npm run perf` navigation p95
   within noise of 1.11.0.
4. The converter carries Ren'Py's presentation. Character colours from
   literal `color`, `who_color` and `what_color` (`#rgb`, `#rrggbb`,
   and `#rrggbbaa` with its alpha dropped) into `characters`; text tags
   stay in the text as now. `with` clauses and statements (`scene x
   with dissolve`, a bare `with fade`, `show ... with`) give the next
   visual item its `transition`, for `dissolve`, `fade`, `Dissolve(t)`,
   `Fade(out, hold, in)` and `define`d names bound to those calls;
   `with None` and every other transition give a cut, counted by name
   in the conversion report. docs/extracting.md says how each maps.
   Tests: synthetic converter cases for each form; a read-only run on
   two corpus games reports how many lines got colours and how many
   transitions mapped or were cut, in the evidence note without naming
   the games.
4b. Ren'Py's script walk (item 4's corpus run). Both corpus games keep
    their story in subfolders of `game/`, which the walk skips unless
    `--files` reaches them (docs/extracting.md, "Which scripts are
    walked"), though Ren'Py loads every script under `game/`. Walk loose
    `.rpy`/`.rpyc` in subfolders by default, as Ren'Py does, keeping
    `tl/` out and the one-source-per-path rules; `--files` still
    narrows. Tests: synthetic walk cases; the two corpus games convert
    with no `--files`.
4c. Old-style characters (item 4's corpus run). Characters made in
    `init:` blocks and `$ e = Character(...)` lines give the same names
    and colours as `define`, and a Character with no name argument takes
    its `kind=`'s name, as Ren'Py does. Tests: synthetic cases.
4d. A corpus game's lost pictures (item 4's corpus run). Game 1's scenes
    mostly resolve to no image (3576 visuals dropped). Find the cause in
    the image lookup and fix it in general, not for that game. Tests: a
    synthetic case of the cause; game 1's dropped count after the fix.
4e. The walk follows labels (item 4d's corpus run). The converter joins
    the walked scripts in file-name order, so lines in non-story scripts
    (a developer script, minigames) become items, and a game whose
    story order differs from its file order reads out of order; one
    corpus game gets 37 validator errors from text before any picture.
    Read the story as Ren'Py runs it: from `label start` through
    `jump`, `call` and fall-through to the next label in the same file,
    taking only reached labels' statements; unreached labels are
    reported, not emitted. Keep `--label` working. Tests: synthetic
    projects with story order unlike file order, a call and return, an
    unreached developer label; the two corpus games before and after.
4f. Python-picked scenes read in place (item 4e's follow-up). Every
    computed `jump/call expression` site draws on one shared list of
    labels named in the game's code, so the first site the walk reaches
    takes all of them (one corpus game reads 30 nightly scenes at a
    gallery-replay call). Give each candidate to the site its name is
    most tied to: a site whose own expression or the Python that sets
    its variable (the same label or init block, a function it calls)
    names it, else the nearest site in the same file, else the first.
    Tests: synthetic projects with two computed sites and their own
    candidate sets; the corpus game's scenes land at the nightly call.
5. `kinetic report <folder>`. Reading time per route from "Timing",
   speakers with line counts (names that differ only in case,
   spacing, or by one letter are flagged), files in the folder no item
   or track uses, the 20 longest lines by shown characters, and the
   unknown tags met. `check-game` also reports a line whose text
   overflows its band at the folder's size, measured in the page during
   the walk, since an agent cannot see the screen. Tests: report tests
   on a synthetic folder with each finding; a check-game test with an
   overflowing line.
6. `kinetic routes <folder>`. The branch structure as an indented
   outline: each decision with its prompt, each route with its label,
   item count, first and last item ids, and where it ends or rejoins;
   `--dot` prints Graphviz DOT; `--json` the same model. It follows the
   branch map's model (`player/src/render/mapmodel.ts`) and the
   validator's reachability, and a test keeps their route counts equal
   on the fixtures. Tests: outline, DOT and JSON on the demo and on a
   synthetic folder with nested decisions and rejoins.
7. `kinetic export <folder> [--lang TAG]`. Each route as Markdown:
   `Speaker: text` lines with tags read, choices with their labels,
   media file names as comments, and item ids as anchors, so an agent
   can lay a route beside its `.rpy` source. Tests: export of the demo
   and of `fixtures/lang-demo` in German.
7b. Decisions resolved in near-linear time (items 6-7's lead).
    `folder_model.resolve_decisions` works out nesting by comparing
    every decision with every other (5000 decisions take about 2 s) and
    `report.timing_section` scans for each decision's branch. Use an
    interval walk or index so validate, report, routes and export stay
    fast on games with thousands of decisions, same results. Tests: the
    existing ones unchanged; a 20,000-decision synthetic folder under a
    time bound.
7c. Malformed branches never hang a tool (item 7b's lead). The
    validator prints its problems and never exits when a `continueAt`
    lies before its routes: `reach_warnings` runs the `shown_by_play_all`
    walk even after `branches_problems` failed, and a backward join
    loops; `report._shortest_ms` loops the same way, and routes raises
    on an unhashable decision id. Skip the reading walks when branch
    problems exist (report, routes and export say the branches are
    malformed and exit 1 or 2 as fits), and guard the walks against a
    backward join. Tests: a malformed folder for each tool finishes
    under a time bound.
8b. Per-platform goldens (the user, 2026-11-17, after item 8 found that
    every x86_64 build, whatever its publisher, differs from the
    arm64 goldens on the same 6 cases: the CPU, not the build). A
    platform may hold its own golden for a case; every other case
    still matches the shared golden. `--pin` on a new platform records
    the archive checksums (publisher-checked) and that platform's own
    goldens for the cases that differ, refusing when a case fails to
    run or differs on more than the cases a CPU difference explains
    (the user approves any new differing case). The encode cache keys
    on the platform; the media ledger records the platform that made
    each output, and `kinetic media rebuild` on another platform says
    which platform can verify those outputs instead of reporting a bare
    mismatch. AGENTS.md's pin rule says so. The orchestrator then runs
    `--pin` on Windows and in WSL. Tests: setup tests for platform
    goldens and the refusal; cache and rebuild tests for the platform
    key; the self-test on Windows and WSL against their own goldens.
8. Media tools for Windows and Linux. Drop `macos-x86_64` from
   `converter/media-tools.json` and the docs. On the user's Windows PC
   over SSH (the user's global notes say how), try ffmpeg 9.0.2 builds
   from gyan.dev and BtbN and pin the first whose self-test matches
   every shared golden, recording the checksum only when it matches the
   publisher's; if none matches, stop and report the differing cases to
   the user. Pin linux-x86_64 in WSL on the same PC the same way.
   linux-arm64 keeps its null pin and setup says so. The media tools
   run on Windows (`.exe` names, paths with drive letters and spaces,
   process spawning). AGENTS.md's pin rule is rewritten as the user
   decided. Remove what was installed on the PC afterwards. Tests:
   setup tests for the Windows platform key and the null-pin message;
   the self-test and a demo conversion on Windows and in WSL, in the
   evidence note.
9. The `kinetic` command and the wheel. A package holding the
   subcommands above (the converter, the tools moved in, the old names
   as wrappers), the built player bundle, the schemas, and check-game
   bundled with puppeteer-core by esbuild into one file run by the
   system Node (a clear error names the Node version needed when it is
   missing or old). `tools/build_wheel.py` builds the wheel from a
   clean `npm run build`. Tests: a wheel test that installs into a
   fresh venv under `.tmp/` and runs every subcommand's `--help` and
   `kinetic check` on the demo in Chrome.
10. Prebuilt app hosts. The Mac host reads storyId and title from its
    Info.plist and the Windows host from an RCDATA settings resource,
    in place of values compiled in. The release build compiles both
    once into the wheel (the WebKit driver too, so `kinetic check` uses
    WebKit on macOS without Swift). `kinetic apps` copies them: for the
    Mac it writes Info.plist and the icon and signs the bundle ad hoc
    with `codesign` (so the Mac app still needs macOS); for Windows it
    rewrites the exe's resources (icon, version, settings) from any OS,
    extending `tools/windows_resources.py`, with the release build
    keeping `.rsrc` as the exe's last section so it can be replaced.
    Both hosts gain a `--self-check` that prints their settings and
    exits without a window. Tests: Swift and Go tests for reading the
    settings; Python tests that a rewritten exe parses and reads back
    its resources; `--self-check` on a built Mac app and, over SSH, on
    the Windows PC; apps built from the wheel with no Swift or Go on
    PATH.
11. Release and install docs. CREATE.md is reorganised around
    `kinetic`: installing from a release, converting a Ren'Py game with
    `report`, `routes`, `export` and `check` as the agent's checks, the
    text tags, speaker colours and transitions, and the title, credits
    and content warnings pattern (image and text items at the start or
    end, no new screens). AGENTS.md's Commands section and README.md
    follow, and AGENTS.md's Versions paragraph gains the closer's wheel
    step: build the wheel and attach it to the release with the
    `sendub` account. `package-proof` gains a wheel stage: install the
    wheel in a fresh venv, run setup, convert the extract demo, report,
    check and build both apps. Tests: package-proof.
11b. The validator for gates (a converting agent's request, 2026-11-17;
    the user chose silent-when-clean). The agent runs the validator as
    a gate, "exit 0 and empty output", which a game with languages can
    never pass: every run prints a coverage line per language, even at
    100%, and warnings cannot fail the exit status. A plain run prints
    only problems and warnings, so a clean folder prints nothing; the
    per-language coverage lines move to `kinetic report` (a section with
    strings, missing, stale, unchecked and long per language, in text
    and `--json`). `--strict` makes warnings alone exit 3 (0 clean, 1
    problems, 2 bad arguments unchanged). `--json` prints problems,
    warnings by kind and per-language coverage as one JSON object on
    stdout, the exit status as without it. Applies to `kinetic validate`
    and the tools/validate_content.py wrapper alike. Tests: a clean
    language folder prints nothing and exits 0; `--strict` on a folder
    with only warnings exits 3, with problems 1; `--json` shape;
    report's coverage section; the demo builders and every test that
    reads the coverage text updated. CREATE.md, AGENTS.md and the
    CHANGELOG (an Upgrading bullet: coverage is in `kinetic report` or
    `validate --json`; gates can use `--strict`).
11c. A README for players and authors (the user, 2026-11-17). README.md
    has grown into 4,000 words of key-by-key detail, and its opening
    does not mention the Mac and Windows apps. Rewrite it as a short,
    engaging overview for a human player and a human author: what
    Kinetic is (a folder that plays from disk, or as its own Mac or
    Windows app), the highlights, and why it is better than Ren'Py for
    a kinetic novel, stated fairly. Screenshots replace walls of text:
    the Esc screen (the keys), the branch map and the bookmarks, each
    with a short caption, taken from the demo by a script that can
    regenerate them (`player/scripts/screenshots.mjs` through the
    testing library, images under `docs/images/`). The detail moves to
    a new docs/player.md that records the intended behaviour of every
    key, control and screen; nothing true is lost. Everything current
    (the `kinetic` command, the wheel, colours, transitions, tags,
    translations, spoken lines, apps). Tests: links and image paths
    resolve; any test that reads README.md updated; docs/player.md
    checked against the help text and keys in the player source.
    The user also asked (2026-11-17) for a rule: AGENTS.md says every
    phase-closer brings the docs up to date, README.md included, and
    regenerates the screenshots (`npm run screenshots`) when anything
    they show changed.
11d. The demo on GitHub Pages (the user, 2026-11-17). A Kinetic folder
    is static files, so it plays from a web host as well as from disk;
    the user's "not wanted" is about designing for or changing games to
    fit a hosting platform, not about hosting that just works (the entry
    in docs/future.md now says so). Publish the demo tour (fixtures/demo,
    the one whose every line explains what it shows) to GitHub Pages on
    sendub/kinetic, so a visitor plays it from the README's "Try it in
    your browser" link. `tools/publish_demo.py` builds the demo,
    assembles it with the current player, and replaces the `gh-pages`
    branch with it (one commit, no history kept), pushing as sendub;
    Pages is enabled on that branch once. Prove the player works over
    HTTPS: a scenario or check-game run against the folder served over
    HTTP(S) locally (sound, saving, bookmarks, the map), and a check of
    the live URL after publishing. The README links to it; AGENTS.md's
    closer republishes it after the release. Tests: publish_demo's
    folder build in a unit test (no push); the served-over-HTTP walk;
    the live page loads (check-game or a fetch of index.html, app.js
    and manifest.js) after the first publish. The Pages demo is the
    only demo: releases attach no demo folder, app or exe (the user,
    2026-11-17), since a downloaded app signed ad hoc is refused by
    macOS and an unsigned exe meets SmartScreen (docs/future.md,
    "Signed apps for downloads", now holds a one-signed-player design).
12. Phase-closer: full suites; VERSION 1.12.0, the CHANGELOG dated,
    tag, `main` fast-forwarded, and the wheel attached to the GitHub
    release v1.12.0.

Sequencing: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 6b -> 7 -> 7b -> 8 -> 9 -> 9b -> 10 -> 11 ->
12, serial. Items 5 to 7 need only item 1, and item 8 needs nothing
before it, so either may move earlier if the player items stall.

## Phase 58: A wheel an agent can check with (2026-11-20, converting agent)

A converting agent tried 1.12.0 installed from the release wheel alone
(request of 2026-11-19, kept in their own workspace). Setup, upgrade,
check on WebKit, apps, media rebuild, report, routes, export and the
strict validator all worked without a checkout. Four gaps still send
them to a clone or to GitHub, and they asked for a way to pin the
player's controls to the game's language.

The user's decisions (2026-11-20):

- **No controls-language setting.** The player's own words keep
  following the reader's system (or app, or browser) language, as
  Phase 56 item 7c decided; a game cannot pin them, by manifest field
  or by its `language`. The docs say how a reader changes them: in the
  operating system's settings.
- **The testing library ships in the wheel.** `kinetic.mjs` and what
  it imports, puppeteer-core and the prebuilt WebKit driver included,
  as one importable file whose path `kinetic check --library` prints.
  `openGame` gains a seeded start, so a test script needs no
  puppeteer-core of its own. No bare puppeteer-core is shipped: the
  handle's `page` gives the same reach.
- **`kinetic upgrade` gains `--to NEW` and `--dry-run`.** `--to`
  upgrades a copy (media hard-linked, the rest copied) and only reads
  the folder; `--dry-run` writes nothing.

The orchestrator's choices, within those decisions:

- **The release's checklist travels with it.** The wheel carries
  `docs/progress.md` and `CHANGELOG.md`, and `kinetic release-status
  [--json]` prints the version, the commit the wheel was built from and
  the checked and open item counts, so the agent's upgrade gate needs
  no network or `gh`.
- **A test script's words are pinned by the test, not the game.** A
  check that reads the player's words passes `openGame`'s `language`
  (check-game's `--lang`), which already opens the game as for a reader
  whose system language that is, so it passes on any machine. Item 1
  proves that on both engines and documents it.
- **Version.** New commands and options, no manifest change: the phase
  closes as the minor 1.13.0; `schemaVersion` stays 1.

1. The controls' language, documented (request a). docs/player.md
   ("Languages") and CREATE.md ("Translating a game") say, for each
   platform, how a reader gets the controls in another language: macOS
   System Settings, General, Language & Region, for the whole Mac or
   for the game's app alone; Windows' display language (the exe has no
   setting of its own); the browser's language for a folder played in
   a browser. CREATE.md says no manifest setting pins the controls, by
   design, and that a check script reading the player's words passes
   `language` to `openGame` (or `--lang` to `kinetic check`) so it does
   not depend on the machine's language. README.md's languages line
   points to docs/player.md if it needs to. Tests: a testing-library
   test that `language: "en"` on a folder with one language gives
   English controls while the browser's own languages are German, on
   Chrome and WebKit; if it does not, the library is fixed, not the
   docs.
2. Whole help texts (request e). `kinetic upgrade --help` and `kinetic
   assemble --help` take the docstring's first line as their
   description, so they stop mid-sentence, and upgrade's says "this
   clone's player", which is wrong for an installed wheel. Every
   subcommand's description is a whole sentence true for a checkout and
   a wheel alike. Tests: a test over every `kinetic` subcommand (and
   `media`'s) that its description ends a sentence and its parentheses
   balance; the wheel test's `--help` runs unchanged.
3. Upgrade a copy, or preview (request d). `kinetic upgrade <folder>
   --to NEW` refuses an existing `NEW`, a `NEW` inside the folder or the
   folder inside `NEW`, and a `NEW` on another volume than the folder
   (hard links cannot cross; it says so and writes nothing). It builds
   the copy in a hidden temporary folder beside `NEW` and renames it to
   `NEW` only when complete: every media file the manifest and its
   language files name (pictures, videos, posters, sound and voice
   tracks with their scripts) hard-linked, every other file copied
   (language files and the manifest included), the apps
   with their symbolic links and modes so their signatures still
   verify. It then upgrades and validates `NEW` as a plain upgrade
   does, with the same output and exit status; the folder is only read.
   `--dry-run`, with or without `--to`, prints the version change and
   the files it would replace (and, with `--to`, how many files it
   would link and copy), runs the validator on the folder as it is, and
   writes nothing. CREATE.md's "Upgrading to a newer Kinetic" gives the
   staged workflow: `--dry-run` on the delivered folder, `--to` a
   copy, check the copy, then a plain `kinetic upgrade` from the same
   release on the delivered folder, which writes byte-identical player
   files. Tests: `--to` on a synthetic folder (links share inodes with
   the source, other files are copies, the source unchanged byte for
   byte and by mtime, `NEW` validates); each refusal writes nothing; an
   interrupted copy leaves no `NEW`; a copied Mac app passes `codesign
   --verify` (macOS only); `--dry-run` writes nothing and its output.
4. The testing library in the wheel (request b). The wheel carries the
   testing library as one importable ES module, built by
   `player/scripts/bundle-check.mjs` with the swaps check-game's bundle
   makes (the prebuilt driver, the version built in, `require` from the
   bundle's URL), with scratch profiles in the per-user folders
   (docs/packaging.md, `KINETIC_HOME`) instead of a checkout's
   `.tmp/`, and puppeteer-core in the wheel once (check-game built on
   the library or sharing its chunk). `kinetic check --library` prints
   the module's absolute path, and in a checkout the path of
   `player/scripts/testing/kinetic.mjs`. `openGame` gains `savedState`:
   a state record (the shape `src/storage/idb.ts` keeps) written under
   the story's storage key before the player reads storage, on either
   engine, so the game opens as for a reader who saved it. The handle
   gains `storageKey` and `savedState()`, which reads the whole record
   (null when none). CREATE.md's "Testing your game" shows a script
   that imports the path `--library` prints. Tests: library tests for
   `savedState` (opens at the seeded place, routes and bookmarks
   carried over) on Chrome and WebKit; the wheel test imports the
   printed path from a script outside the repo, with no
   `player/node_modules`, and runs `openGame` on the demo in Chrome
   (and WebKit on macOS), seeded once.
5. The release's checklist in the wheel (request c). `tools/
   build_wheel.py` copies `docs/progress.md` and `CHANGELOG.md` into
   the wheel and records the commit it was built from and whether the
   tree was clean. `kinetic release-status [--json]` prints the
   version, that commit (with `-dirty` when it was not clean), the
   counts of checked and open items in that progress.md, and the
   CHANGELOG's entry for the version; in a checkout it reads the repo's
   files and `git rev-parse HEAD`. Exit 0 whenever it ran, 2 for bad
   arguments. Tests: release-status on a synthetic progress.md (checked,
   open, nested lines); the wheel test runs it from the installed wheel
   and matches the counts in the checkout.
5b. The build record ends lines with LF (the closer's full pytest).
    `tools/build_wheel.py` writes `build.json` with `write_text` and no
    `newline="\n"`, which `converter/tests/test_lf_output.py` forbids
    for every text writer, so a Windows build would write CRLF. Tests:
    test_lf_output passes; the wheel test unchanged.
6. Docs and package-proof. AGENTS.md's Commands section (`upgrade
   --to` and `--dry-run`, `check --library`, `release-status`),
   docs/packaging.md (what the wheel carries), CREATE.md as items 1 to
   5 left it, and CHANGELOG bullets. package-proof's wheel stage gains
   `release-status --json`, `upgrade --dry-run` and `--to` on the
   extract demo, and a script importing the library from the installed
   wheel. Tests: package-proof.
7. Phase-closer: full suites; VERSION 1.13.0, the CHANGELOG dated, tag
   v1.13.0, `main` fast-forwarded, the wheel attached to the GitHub
   release, the Pages demo republished.

Sequencing: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7, serial. Items 2, 3 and 5
touch only the Python tools and item 4 only the testing library and
the wheel build, so they need not wait on one another if one stalls.

## Phase 59: Link all of media/ in a staged copy (2026-11-21, converting agent)

A converting agent's delivered game keeps every media file it has ever
shipped, since readers' saved places and bookmarks may point at them:
113,415 files under `media/`, of which the current manifest names
60,924. `kinetic upgrade --to` (Phase 58 item 3) hard-links only the
named ones, so it would copy the other 52,491 (about 16.4 GB) in full,
and the agent cannot use it. They asked for an opt-in way to hard-link
everything under `media/`.

The decisions (2026-11-21, the user with the requesting agent):

- **An opt-in `--link-media`**, as requested. With `--to`, it
  hard-links every file under the folder's `media/` (the converter's
  one fixed folder, `media/<h[:2]>/<h>.<ext>`), named or not. Without
  it, `--to` behaves as in 1.13.0. Shared storage stays confined to
  `media/`, where the warning not to edit media in place already
  applies.
- **No `--link PATH`.** Hand-authored layouts that keep media outside
  `media/` wait until a game asks.
- **A link failure stops the copy.** 1.13.0 already aborts `--to`
  when a hard link fails, leaving no NEW and no copy fallback; this
  stays true with `--link-media`, and the docs say so.
- **The copy line counts bytes.** `--to`, real or dry run, prints the
  number and size of the files it links and copies, so a staging
  check can match them.
- **A hint names the flag.** Without `--link-media`, when files under
  `media/` that nothing names would be copied, `--to` and `--dry-run`
  print how many and their size, and that `--link-media` would link
  them.
- **Version.** A new option, no manifest change: the phase closes as
  the minor 1.14.0; `schemaVersion` stays 1.

1. `kinetic upgrade --to NEW --link-media`. Every regular file under
   the folder's `media/` is hard-linked, as are the media the manifest
   and language files name elsewhere (as now); symbolic links under
   `media/` stay links; the files never linked (the player files,
   schema copies, `manifest.json`, `manifest.js`) are never under
   `media/` and stay copied wherever they are. `--link-media` without
   `--to` exits 2; a folder with no `media/` links what it would
   without the flag. The copy line, real and dry run, gives counts and
   sizes, for example `my-novel-new: a copy of my-novel, 113,415 files
   (40.2 GB) hard-linked and 9 files (31 MB) copied`. Without the flag,
   when unnamed files under `media/` would be copied, a second line
   says `52,491 files (16.4 GB) under media/ are named by nothing and
   would be copied; --link-media links them`. The module docstring,
   CREATE.md "Upgrading to a newer Kinetic" (the staged workflow with
   `--link-media` for a game that keeps old media, and that a failed
   link stops the copy), AGENTS.md's upgrade line and a CHANGELOG
   bullet. package-proof's wheel stage runs `--to --link-media` on the
   extract demo with an unnamed file added under `media/`. Tests: with
   the flag an unnamed file under `media/` shares the source's inode
   and without it is a separate copy, with the hint printed; counts
   and sizes in the copy line, real and dry run; `--link-media`
   without `--to` exits 2 and writes nothing; a link failure injected
   under `--link-media` leaves no NEW, no temporary folder and no
   copied file; the source unchanged by bytes, mode and mtime.
2. Phase-closer: full suites; VERSION 1.14.0, the CHANGELOG dated, tag
   v1.14.0, `main` fast-forwarded, the wheel attached to the GitHub
   release, the Pages demo republished.

Sequencing: 1 -> 2.

## Phase 60: Choices that jump, content that follows a choice, ATL animations (2026-11-26, converting agents)

Two converting agents reported, on Kinetic 1.14.0, six problems
(requests of 2026-11-26, kept in their own workspaces):

- A reload or reopen at an open choice comes back with no choice on
  screen; with Play all routes off the reader is stuck until a wheel
  notch back and forward. The choice overlay in `src/main.ts` draws only
  from `machine.subscribe`, which does not call the listener with the
  current state, so the restored `choice` is never drawn.
- A menu whose choices `jump` (the most common Ren'Py menu) never
  becomes a decision: `jump inside a choice block`, `unrecognized
  statement in a choice block: $ x = "..."`, linear flow kept. The walk
  already reads each choice's target in turn up to the fork's
  post-dominator, then the shared rest: exactly the route spans and the
  `continueAt` a decision needs.
- Content chosen by an earlier pick (`if x == "...": ... elif ...:`)
  is lost: the `.rpy` parser skips every arm of an `if` chain as an
  unrecognized block (the request saw the arms read one after another;
  item 6 checks which on a synthetic project), with the arms' audio
  reported dropped.
- A one-choice menu (`fewer than two choices`) drops its choice, which is
  the protagonist's line.
- An `image name:` ATL block listing frames and pauses (a frame-by-frame
  animation) is `image without a file`, and every line said while it
  shows is dropped with it.
- Translation lines indented with a mix of spaces and U+00A0 are read as
  no lines (`texts=[]`), though Ren'Py reads them.

The user's decisions (2026-11-26):

- **Content that follows a choice: a `follows` decision.** A decision
  may name an earlier decision it follows, and each of its routes the
  earlier routes it belongs to. With Play all routes off it fires with no
  choice screen and takes the route matching the reader's last pick
  there; with no pick known, an ordinary choice. With Play all routes on
  it is an ordinary decision whose matching route plays last. An older
  player shows an ordinary choice. The converter makes one from an
  `if`/`elif`/`else` chain on a variable only one decision's choices
  set.
- **Counters and other conditions: an ordinary decision labelled in
  words.** A chain on a counter (`if love >= 3:`), or on a variable
  several places set, becomes an ordinary decision; each arm's route
  label says what it needs ("love 3 or more", "If you chose: Wake
  Robin"), and the reader picks. The game tracks nothing. An optional
  names file maps a variable to reader words, so labels survive a
  re-extract; `kinetic report` lists every decision made from a
  condition. Conditions on two variables, function calls or Python
  state the script does not set stay as today, reported.
- **Animation timing: per-frame durations and a held last frame.** An
  `animation` item may give each frame's duration and may hold its last
  frame after its loops instead of looping on under its lines. The
  converter still writes an `fps`, so an older player plays it looping
  at an even pace.

The orchestrator's choices, within those decisions:

- **Provable joins.** The walk's post-dominator is a proof of where a
  menu's paths meet, so a converted menu now gets `continuingRoute`
  (the last choice that reaches the join) and `continueAt`, its other
  joining routes `"continue"`; in-place menus whose choices fall
  through get the same, instead of 1.14.0's pure choice whose routes
  are all `"ending"` (which made a reader with Play all routes off read
  every route before going on).
- **A choice with no content of its own** (it jumps straight to the
  join) gets one text item, its choice text, as its route, as a
  one-choice menu's choice becomes a line. A menu every choice of which
  is empty stays linear, as now.
- **What a converted menu cannot express stays linear and reported:**
  a choice whose path rejoins content another choice read somewhere
  other than the join, and conditional choices (`"x" if cond:`).
- **`holdLastFrame`, not `once`.** The held frame is a field of its
  own, `holdLastFrame: true`, so it reads correctly with `loopCount`
  (ATL `repeat 3` is `loopCount: 3` held; no `repeat` is `loopCount: 1`
  held; a bare `repeat` loops as today).
- **Generated words in every interface language** (the user,
  2026-11-26). The prompt and labels the converter writes for a
  condition ("Which fits your story so far?", "If you chose: ...",
  "love 3 or more") are phrases of the player's catalogue, translated
  into every language its controls have: the base text in the game's
  base `language`, each `lang/<tag>.json` entry in that tag's words, a
  choice's own text inside them from that language's `strings` block.
  A game language the catalogue lacks gets English, and `kinetic
  report` says so. The names file sets a variable's words, for every
  language or per language.
- **A one-frame ATL image is a still.** `image x:` with one frame and
  transform properties (`zoom`, `xalign`) becomes that picture, its
  properties reported as not applied, so its lines stay.
- **Version.** New optional manifest fields: the phase closes as the
  minor 1.15.0; `schemaVersion` stays 1.

1. A reload at an open choice shows the choice (the reload request). In
   `player/src/main.ts` the choice overlay is drawn from the machine's
   current state when it mounts, as `src/render/app.ts` does for the
   stage, and every other `machine.subscribe` listener in `main.ts` that
   draws from state is checked for the same gap and fixed where it has
   one. Tests: a scenario part (in `branches` or `playall`) that reads to
   a decision's open choice, reloads, and finds the choice open with
   Space and Enter leaving it open and `1` picking route 1, with Play all
   routes off; with it on the choice is open after the reload and its
   countdown picks; the same after closing and reopening the game
   (`openGame` with the saved state). Chrome and WebKit; failing first.
2. Translation and script lines indented with non-breaking spaces (the
   tl request). The tl reader (`read_tl`, `translations.py`) and the
   script parser read indentation as Ren'Py's lexer does: the item reads
   the lexer of a Ren'Py copy in the read-only corpus (renpy/lexer.py)
   for which characters count as indentation, and treats U+00A0 there as
   a space at least. Tests: a tl block whose lines are indented with
   mixed spaces and U+00A0 (CRLF endings) gives its texts; a `.rpy`
   label body indented that way parses as with spaces; existing tl tests
   unchanged.
2b. Script lines split as Ren'Py splits them (a lead from item 2).
    `parse_file` splits a script with `str.splitlines()`, which also
    breaks at `\x0b`, `\x0c`, `\x1c` to `\x1e`, `\x85`, U+2028 and
    U+2029, while Ren'Py breaks only at `\n`, `\r` and `\r\n`; such a
    character inside a line splits it and shifts the line numbers that
    sources and translation identifiers are built from. Every script
    reader splits as Ren'Py does (the tl reader already does). Tests:
    each of those characters inside a dialogue line keeps the line whole
    and the next line's number unchanged, in the parser and in the
    identifiers the tl matcher computes.
3. A one-choice menu keeps its line (the request on single choices).
   A menu with one plain quoted choice is no decision: the parser emits
   the choice text as a narration line where the menu stood, then the
   choice block's statements in place (its flow followed by the walk, as
   any label flow's). Its translation comes from the language's
   `strings` block, as route labels' do. The `fewer than two choices`
   report goes; a one-choice menu with a condition (`"x" if cond:`)
   stays as today. Tests: parser and extract tests (the line's item in
   place, its translation in `lang/<tag>.json`, the body's lines after
   it, a jump in the body followed).
4. Menus whose choices jump become decisions (the jump-menu request). A
   menu's choice block may hold story statements, assignments (`$ x =
   ...`, `+=`, `-=`, kept for item 6) and end in `jump`, `call` (which
   returns and goes on in place) or `return`. The parser gives the walk
   such a menu as a fork whose alternatives carry each choice's
   statements and flow; the walk lays out menu markers around what it
   reads for each alternative (up to the post-dominator) and the join,
   and the timeline makes the decision from them as for an in-place
   menu. Each route's `result` follows how its path ended: at the join
   `"continue"` (the last such choice is the `continuingRoute`, the join
   `continueAt`); back at the menu (its label, or a jump to the label
   the menu opens with no story between) `"return"`; at the story's end
   `"ending"`. A choice with no item of its own gets one text item, its
   choice text (the orchestrator's choice above); a menu all of whose
   choices are empty, a path that rejoins another choice's content away
   from the join, and conditional choices stay linear with a report
   saying which. Nested menus inside a route become nested decisions.
   In-place menus whose choices fall through get `continuingRoute`/
   `continueAt` too (the orchestrator's choice above), and the ledger's
   `branchDetection` notes say how each route's result was proven.
   Tests: synthetic projects for two choices jumping to labels that
   rejoin, three choices, a refusal choice jumping back to its menu,
   menus nested several deep inside routes, every choice to one label
   (linear), a choice ending the story, a `call` in a choice, `$`
   assignments in choices, an in-place menu falling through; each folder
   validates `--strict` clean, `kinetic routes` counts match, and
   `kinetic check --steps all` walks to the end. The orchestrator also
   runs the extract on a reporting agent's game, read-only and outside
   the repo, and records only counts in the evidence note.
4b. A jump back through the menu's lead-in is a return (a lead from
    item 4). Item 4 counts a choice as `"return"` only when its jump
    reaches the menu with no story between, so the common refusal form
    (`label ask:`, a line asking, `menu:`, a choice jumping back to
    `ask`) stays linear as a rejoin. A path that rejoins at a place
    from which the menu follows by straight-line story (lines, shows,
    hides, audio, no fork or other flow) re-reads only the decision's
    lead-in, so it is a `"return"` route too; the re-read lines are
    not repeated (the player re-offers the choice). The ledger note says
    the lead-in was re-read. Tests: the refusal form with one and with
    several lead-in lines (a `"return"` route, validate --strict
    silent, the walk ends); a jump back to a label whose way to the
    menu passes a fork or another jump stays a rejoin.
5. A decision that follows an earlier one (format and player; the
   user's decision above). A decision's optional `follows` names a
   decision whose `after` comes before its own in array order (not
   itself, not a decision enclosing it); each of its routes may give
   `when`, a non-empty list of that decision's route ids, no id in two
   routes' lists; at most one route has no `when` and takes every
   earlier route no other names. When it fires with Play all routes
   off and the reader's last pick at the followed decision is known:
   a route naming it is entered at once, as a pick, with no choice
   screen (the route pill shows); a pick no route names, with no
   `when`-less route, passes the decision and flow goes on at
   `continueAt`. With no pick known it shows its choice screen. With
   Play all routes on it is an ordinary decision, its matching route
   played last in place of the continuing route. The wheel's walk takes
   the matching route where the decision has no pick of its own; `u`,
   the end card and seen marks treat its routes as any decision's.
   docs/content-format.md (Branches, the rules list), the schema,
   `validate_content.py`, folder_model, `kinetic routes` and `export`
   (a line naming what the decision follows), docs/player.md and a
   CHANGELOG bullet. Tests: machine tests (each case above, a reload
   at it, a rewind past it), validator tests (each rule), a scenario
   file `follows` on Chrome and WebKit, and an older player's reading
   unchanged (the field ignored).
6. Conditions become decisions (the user's decisions above). An
   `if`/`elif`/`else` chain in label flow or inside a route, each
   condition on one variable the game's script sets (`$ x = literal`,
   `+=`, `-=`, `default`, `define`; not `persistent.`, `renpy.`,
   `config.`, `_`-prefixed or Python-block state), is given to the walk
   as a fork whose arms carry their statements (audio included) and
   flow, laid out as item 4's menus are, and becomes a decision with
   every route `"continue"` to the chain's join:
   - a variable whose assignments are all literal and all in one
     decision's choice blocks (with its `default`/`define` value for
     the routes that set nothing): `follows` that decision, each arm's
     `when` the routes whose value satisfies its condition (`==`, `!=`,
     `in`, `not in`, truth, `not`), no route for arms no route satisfies
     and no route for an absent `else` (the decision passes);
   - a counter (`+=`/`-=`, or numbers set in several places) compared
     with whole numbers: an ordinary decision labelled by ranges in
     words ("love 3 or more", "love 1 or 2", "love under 1"; the `else`
     the rest, or "Otherwise" when the rest cannot be said);
   - any other one-variable condition: an ordinary decision labelled
     "If you chose: A" (or "A or B") when every assignment satisfying
     the arm is in a menu choice, else the condition in words ("met_x
     is set", "met_x is not set").
   An ordinary decision's absent `else` is a route whose one text item
   is its label in parentheses. The prompt is "Which fits your story
   so far?". These phrases (the prompt, "If you chose: {choice}", the
   range wordings "{name} {n} or more", "{name} {low} to {high}",
   "{name} under {n}", "Otherwise", "{name} is set", "{name} is not
   set") join the player's English catalogue and every PO file in
   `player/locales/`, translated; `npm run i18n` writes them to a file
   the converter reads (as it writes `apps/host-words.json`), and `npm
   test` fails while it is stale. The base text uses the game's base
   `language`, each language file its tag's words (English where the
   catalogue lacks the tag, which `kinetic report` names), a choice's
   text inside a label that language's `strings` translation. `kinetic
   extract --condition-names FILE` reads a JSON object mapping a
   variable to reader words, one string for every language or an object
   of tag to words (a language without its own takes the base
   language's, else the variable's name), used in every label that
   names it (an unknown key a warning). Chains this cannot read stay as
   today, reported. `kinetic report` gains a section listing each
   decision made from a condition (its id, the condition, its labels)
   and the ledger notes each. docs/extracting.md and CREATE.md
   ("Converting a Ren'Py project") describe it. Tests: synthetic
   projects for each kind (a chain following a menu's choice with and
   without `else`, `!=` and `in`, a counter chain with three ranges, a
   flag set in two menus, a chain whose arms jump before rejoining,
   labels in a non-English base game and its language files, per-language
   names, a language the catalogue lacks,
   audio in an arm, a chain inside a route, an unreadable condition),
   each validating `--strict` clean and walking to the end; report
   tests.
6c. An initial value set in label flow (a lead from item 6). Item 6's
    follows rule takes a variable whose assignments are all in one
    menu's choices, plus a `default`; games often reset the variable in
    label flow instead (`$ choice = ""` early in the story), so their
    chains become ordinary decisions asking the reader again. A literal
    `=` assignment outside every menu choice and chain arm that the walk
    reaches before the menu, with no other assignment of the variable
    between it and the menu, is its value for the routes that set
    nothing, as a `default` is; one reached after the menu, or in a
    loop back to before it, still makes the chain a words decision.
    Tests: a reset in label flow before the menu (follows), the same
    with a second reset after the menu (words), a reset in another
    menu's choice (words).
6b. The condition phrases in every interface language (item 6 split in
    two, 2026-11-26: item 6 builds the mechanism and the English
    phrases). Every PO file in `player/locales/` translates item 6's
    phrases, placeholders kept; `npm run i18n` regenerates the file the
    converter reads; a test checks that every language has every phrase
    with the same placeholders. Tests: npm test; the item 6 tests for a
    non-English base game and its language files pass with real words.
7. Animation timing (format and player; the user's decision above).
   An `animation` may give `frameSeconds` (one number greater than 0 per
   frame) in place of even timing at `fps` (still required, so an older
   player plays it), and `holdLastFrame: true` (after `loopCount` loops
   it holds its last frame, under the text items after it too, instead
   of looping on; rewind, skip and `e` onto those text items show the
   last frame). Loop time becomes the sum of `frameSeconds` (else
   `len(frames) / fps`) times `loopCount`. docs/content-format.md (Items,
   Text items, Timing, the rules list), the schema, the validator,
   the player's animation renderer and timing, `kinetic report`'s
   reading time and every other tool that reads animation timing, and
   a CHANGELOG bullet. Tests: player unit tests for frame timing and
   the held frame; validator tests; a scenario part in `media` on
   Chrome and WebKit (frame changes at the given times within a
   tolerance, the held frame under a following text item).
8. ATL frame lists become animations (the ATL request). An `image
   name:` ATL block made only of frames (quoted files or image names
   the converter resolves as it does `show`), `pause N` and an optional
   last `repeat` / `repeat N` becomes an animation the walk's `show`
   finds: `frameSeconds` from the pauses (one pause throughout gives
   `fps` alone), `fps` from their average, `loopCount` and
   `holdLastFrame` from the `repeat` (bare `repeat` loops; `repeat N`
   is `loopCount: N` held; none is `loopCount: 1` held). A per-frame
   `with` becomes a cut and a `function` is dropped, each reported;
   a block with other ATL (motion, `parallel`, `block`, `choice`,
   transform properties over several frames) stays `image without a
   file` with the statement named. A one-frame block is that frame as a
   still, its properties reported (the orchestrator's choice above).
   Frames ship as images through the usual media path (shared frames
   ship once); the lines said over the animation are kept. Tests:
   parser tests per shape; an extract test where a `show` of an ATL
   animation keeps its lines and the folder validates `--strict` and
   walks; mixed pauses give `frameSeconds`; `kinetic media rebuild`
   reproduces the frames.
8b. Routes may hold any item (a lead from item 8). timeline.py's
    `close_menu` (Phase 13's conservative rule) refuses a route holding
    anything but image and text items, so a menu whose route shows an
    ATL animation, or a video, stays linear ("contains a animation
    item"); on a converted corpus game item 8 cost 16 decisions this
    way. The format puts no type limit on a route's items. The check
    accepts every item type; the route-end audio, video segment and
    chain rules (a route's first item after the lead-in's media) are
    checked to hold. Tests: menus whose routes hold an ATL animation, a
    video, and a text item over a video started in the lead-in, each a
    decision, validate --strict silent, `kinetic check --steps all` to
    the end.
8c. A route that opens with a nested menu (a lead from item 8b). When a
    choice's block starts with a menu (`"B": menu "Inner?": ...`), the
    nested decision's `after` is the item before the route (the outer
    lead-in's for route 1, a sibling route's last item for later ones),
    so the join's line is never shown and `kinetic validate --strict`
    exits 3. Such a route gets its choice text as its first item (as an
    empty choice does, translated from `strings`), and the nested
    decision hangs off it. Tests: the shape as route 1 and as a later
    route, nested two deep; validate --strict silent, routes counts,
    `kinetic check --steps all` to the end.
9. Fixtures and docs. `fixtures/renpy_demo` gains a jump menu with a
   refusal choice, a chain following its choice, a counter chain and an
   ATL animation, so package-proof's extract stage covers them (its
   expected counts updated); docs/extracting.md, CREATE.md, AGENTS.md
   (`--condition-names`), docs/player.md and the CHANGELOG as items 1 to
   8 left them. Tests: package-proof.
9b. Ledger notes for condition decisions (leads from items 6c and 9).
    A `follows` decision whose absent `else` was left out says "3
    routes:" in its `branchDetection` note but lists the 2 the manifest
    has (cli.py counts the chain's arms, not the decision's routes), and
    the note does not say when the routes that set nothing took a
    starting value from a reset in label flow (item 6c). The note counts
    the decision's routes and names the reset's source. Tests: the
    demo's nightcap note; a reset's note.
9c. A reload at a choice reopened by moving back (the user's demo
    check). With Play all routes off, the wheel or Left arrow back onto
    a decision's `after` item reopens its choice, but a reload there
    comes back with the choice closed until Space. Reading forward onto
    the choice reloads with it open (item 1). The save records a choice
    however it opened. Tests: the machine's saved place; a scenario part
    reloading after a wheel notch back onto a choice, both play-all
    settings.
9d. An animation read again plays again (the user's demo check). Back
    to before the demo's held candle animation, then Space forward onto
    it, shows its last frame and plays nothing. Reading forward (Space)
    onto any visual over seen items plays it as the first reading did,
    a route's join included; a wheel, bookmark or route-entry arrival
    stays a still (`playbackModeFor`). Tests: the playback rule; a
    scenario part on the demo's held animation and on a join.
9e. Shared spans in the format (the user's decisions above). A
    decision's optional `shared` lists spans `{id, start, end, result}`:
    ids unique among the decision's routes and spans; each span after
    the decision's `after`, outside every route span of the decision
    and of the other spans, before `continueAt` when there is one;
    `result` as a route's, default `"ending"`, `"continue"` needing the
    join. A route's optional `then` names a span of its decision or of
    an enclosing decision (whose route span holds this decision); a
    route naming an enclosing decision's span leaves its own enclosing
    route there. A route with `then` completes when its span completes;
    its own `result` is moot. docs/content-schema.json,
    docs/content-format.md (Branches, the rules list),
    validate_content.py, folder_model.py, and an older player's reading
    (it ignores both fields: a route with `then` acts on its own
    `result`, the span unreached). Tests: the validator's accepts and
    refusals.
9f. Shared spans in the player. After a route's end with `then`, flow
    enters the span; the route pill, `u`, played and completion marks
    stay the route's; at the span's end its `result` acts as the
    route's would, the re-offer rules of Play all routes included. Under
    Play all routes the first route of a pass to reach a span reads it,
    a later one runs a skip burst through it (the skip machinery,
    `skipDwellMs`; Space stops it as it stops Tab's) under a pill
    ("Read already: skipping"), then the result acts. The wheel walks
    a span after the last-picked route reaching it; a save, reload,
    bookmark and resume inside a span keep the route that led in.
    Tests: machine tests (off and on, nested `then`, a span ending the
    story, a span returning to the choice); a scenario file.
9g. The pill's words in every interface language (as item 6b).
9h. Shared spans on the branch map and in the tools. The map draws a
    span once, as a box its routes feed into (mapmodel.ts);
    `kinetic routes` (text, `--dot`, `--json`), `fixtures/route-shapes.json`,
    `kinetic export` (the span once, after its routes) and `kinetic
    report` (reading time counts it once, per route that reaches it
    where it says per route). Tests: mapmodel and the tools' tests.
9i. The converter lays a shared tail out once. Where the walk finds a
    label reached from two or more routes of one decision, nested
    routes included, before the decision's join (today's "rejoins
    content read at ..."), it becomes a `shared` span of the innermost
    decision enclosing every route that reaches it, those routes get
    `then`, and the span's `result` follows where the label goes (the
    join: `"continue"`; the story's end: `"ending"`; back to the menu:
    `"return"`). Shapes that still do not fit stay linear, reported.
    Tests: synthetic projects for each shape; the reporting game's
    linear-menu count checked read-only.
9i2. Nested routes into an enclosing span (a lead from item 9i). A
    route of a nested decision whose `then` names an enclosing
    decision's span leaves its decision at the span, so Play all routes,
    which enters each route once a pass, never reads its siblings: on
    the reporting game the converter would leave 309 items never shown,
    so item 9i keeps such menus linear (all 29 of its rejoining menus).
    Under Play all routes, at the end of a span entered from a nested
    route, the player re-offers that route's decision, then each
    decision enclosing it up to the span's decision, while it has a
    route unplayed this pass (the innermost first), before the span's
    `result` acts at its own decision; with Play all routes off the
    span's `result` acts as now. docs/content-format.md says so; the
    validator's reach walk mirrors it; then the converter's gate goes.
    Tests: machine tests (one and two levels of nesting, chains of
    menus), the reach walk, the converter's nested shapes, the
    reporting game's counts read-only with no never-shown items.
9k. Conditions only on story state (a lead from the corpus survey,
    2026-11-27: 5,739 condition decisions in 45 games, many on runtime
    state, and 1,311 lines dropped as arms "never taken"). A chain on a
    label parameter, a loop index, a random roll, `_return`,
    `_in_replay`, `persistent`, or a variable set in Python the
    converter does not read is not a decision the reader can make: it
    stays as today's unconverted chain, reported, and no arm is dropped
    as never taken unless every place that sets the variable is a
    statement the converter reads. Tests: synthetic chains for each kind.
9l. Joins through calls and returns (a lead from the corpus survey:
    4,228 mid-story decisions in 54 games came out pure choices, and 579
    routes end the story early). A join whose first statement is a
    `call` or an `if` with no item of its own, or that the walk reaches
    through a called label's `return`, is still the menu's join; a
    choice's `return` inside a called label returns to the caller, not
    the story's end. A menu whose choices `call` scene labels that
    `return` (the walk stops today: "menu region not completed in the
    walked flow", about 204,000 lines in 9 games) becomes a decision
    whose routes are the called scenes, joining after the menu. Tests:
    synthetic projects for each shape; the survey's counts rechecked
    read-only.
9m. Say statements as Ren'Py reads them (the corpus survey: about
    26,000 lines dropped in 13 games, 5,800 misread in 10). `e happy
    "..."` (a speaker with image attributes) is the speaker's line, the
    attributes changing the speaker's shown image where the converter
    resolves it; `c.name "..."` (a dotted speaker) resolves the object's
    Character; `"Name" "text"` is a line said by "Name". Also: `call
    x()` with its `from` clause on the next line, and a parenthesised
    test `if (x == 1):`. Tests: parser cases for each form; the reports
    gone.
9m2. Nameless speakers and monologue translations (leads from item
    9m). A line by `Character(None, ...)` (about 10 corpus games) is
    narration, as Ren'Py shows it, keeping the character's `what_`
    styling where the converter reads it, instead of naming the
    variable as the speaker. Each paragraph of a triple-quoted
    (monologue) say string matches its own `translate` block, as
    Ren'Py gives each its own say statement, instead of only the first
    paragraph matching. Tests: one per form, translated paragraphs
    included.
9n. Pictures resolved as Ren'Py resolves them (about 30,000 lines in
    41 games dropped with an unresolved visual). `image a = "b c"` is
    the image named `b c`; `image` statements inside `init:` and `init
    N:` blocks are read; `.avif` files ship (as the media pipeline
    ships other stills); names match case-insensitively as Ren'Py's
    loader does; `ConditionSwitch` and other displayables the converter
    cannot show become their first picture that resolves, reported;
    `show x:` with an ATL block names `x`; an ATL image that is not a
    frame list (a `Solid` flash) leaves the visual as it was. A line
    whose visual still does not resolve is kept over the last visual,
    reported, instead of dropped. Tests: one per form; the demo's
    golden unchanged where none applies.
9n2. Pictures the converter still misses (leads from item 9n). A line
    before any picture shows over black, as Ren'Py's empty scene does
    (a black still at the game's size), instead of a first `text` item
    the validator refuses. Single-quoted ATL frames and `pause (N)`
    frame lists animate as other frame lists do. `show e happy` on a
    shown tag applies Ren'Py's attribute choice as say lines do (item
    9m). Literal `renpy.image("name", "file")` calls define images. An
    `image x = Movie(play="f")` shown, or played with `play movie`, is
    that video, as other videos ship. Tests: one per form; the demo's
    golden unchanged where none applies.
9n3. Solid-colour scenes and a menu before any picture (leads from
    item 9n2; about 14,500 `scene black`, `scene white` or `scene
    #rrggbb` statements in the corpus). A shown solid colour (Ren'Py's
    built-in `black`, an `image x = "#rgb"` or `Solid(...)` with a
    literal colour) shows a generated still of that colour at the
    game's size, one per colour, as item 9n2's black still, instead of
    keeping its lines over the last picture; item 9n's rule that a file
    beside a same-named solid-colour image shows the file stays. A menu
    before any picture hangs off a black item instead of staying
    linear. A say statement's image attributes try the exact image name
    first, as Ren'Py's `apply_attributes` does. Tests: one per form,
    `kinetic media rebuild` matching a coloured still.
9n4. Videos that play once (about 1,200 `Movie(..., loop=False)` in 6
    corpus games). A video item's optional `holdLastFrame`, as an
    animation's: it plays its `loopCount` plays beneath its lines, then
    holds its last frame, and a line reached with no run under way
    shows that last frame. The converter writes it for `loop=False`
    Movies. Format: docs/content-format.md, the schema and validator;
    the player (Chrome and WebKit), the last frame as the still for
    rewind, skip and thumbnails. Tests: validator cases, machine and
    render tests, a scenario part on both engines, the converter case.
9n4b. The walk's time on very large games (the user, 2026-11-27: 9n5
    waits for it and then gets its full recount). Item 9n5's recount
    left three episodes of the corpus's largest game walking for over an
    hour each, at HEAD as with 9n5's changes, where earlier recounts
    finished all games. Find the commit and code that made the walk
    slow, fix it so the walk takes about what it took before, and guard
    it with a test that does not depend on machine load (a count of the
    work done, or a scaling check on a generated large script). Tests:
    that guard; the converter suite; the three episodes timed before and
    after.
9n5. Solid colours in the last places (leads from item 9n3). A bare
    `scene` shows black whatever a game's own `image black` is, as
    Ren'Py clears the layer; ATL frame lists whose frames are solid
    colours (`"#000"` then `pause 1`) animate with generated frames; a
    `show black:` (or any solid) with an ATL `alpha` follows item 9n3's
    translucent rule. Tests: one per form.
9n6. Held videos repeated and checked (leads from item 9n4). Where the
    converter repeats a held video's picture (a route's start, as it
    repeats a held animation as a still of its last frame), it shows the
    video's `lastFrame` as a still instead of replaying the video.
    `kinetic media posters` checks each held video's `lastFrame`
    against the range's last frame too, and `--fix --remap` ships the
    right one. Tests: a route opening after a held video, and the
    checker finding and fixing a wrong `lastFrame`.
9o. Menus no longer kept linear (about 49,000 lines lost, 75,000 read
    in a row, in 43 games). A conditional choice (`"x" if cond:`)
    becomes a route labelled with its condition in words, as a counter
    chain's routes are ("Kiss her (love 3 or more)"); a statement
    between choices that the walk does not need (a caption, `set`, a
    `$` line, `pass`) no longer keeps the menu linear; a label inside a
    choice block is read as Ren'Py flows through it; a menu right
    after a menu gets the placeholder line item 8c gives a nested one;
    a menu every choice of which is empty (a stat choice) becomes a
    decision whose routes are its choice lines, all `"continue"`; and a
    menu that still stays linear keeps every choice's lines in a row,
    reported, instead of losing them. New phrases in every interface
    language, as item 6b. Tests: synthetic menus for each shape.
9o2. Shared spans that hold a decision's `after` item (lead from item
    9o). Converted folders fail the validator's branch rules with
    "shared span holds decision X (its after item ...)" where an `if`
    decision opens right after a shared span's last item: 15 problems
    in 6 corpus games at item 9o's start, 19 in 7 after it. The
    converter makes a folder the validator accepts, the decision kept
    and its lines with it, as Ren'Py flows. Tests: a synthetic script of
    that shape validates `--strict` and plays with `kinetic check`; the
    corpus walk outputs pass the branch rules.
9o2b. Items the player never shows (lead from item 9o2). The
    validator's reach check finds about 813,000 of the corpus walk
    outputs' 1.4 million items never shown; in one game everything after
    its first 165 items. Find what leaves them unreachable (a walk gap, a
    route that ends where Ren'Py goes on, a label reached only by a
    computed jump or call, or the survey's walk itself) and fix the
    causes that the converter can, so the reader reaches what Ren'Py
    reaches. Tests: a synthetic script per cause, its folder passing
    `kinetic validate --strict` with no never-shown warning; a corpus
    recount of never-shown items by cause.
9o2c. A decision that gives up its join at a later decision with no
    span between (lead from item 9o2). Where a decision's join path
    passes an itemless `if` and meets a chain or menu, the decision
    stays a pure choice and the later one hangs off its last route's
    end, leaving items never shown. The later decision gets item 9o2's
    line before it and the earlier one continues there, as Ren'Py's
    routes go on into it; docs/extracting.md's "leaves the decision a
    pure choice" rule changes to match. Tests: a synthetic script of
    that shape validates `--strict` with no never-shown warning.
9o2d. No repeated arm line after a nested decision (lead from item
    9o2b: 4 never-shown items in one game family). Inside an `if`
    chain's route that opens with a line and a nested stat-choice menu
    whose choices `return` to the caller, the arm's line is emitted
    again after the nested decision, in no route a reader plays. The
    flow sets the enclosing choice's story from the menu's final
    judgement, so the line is emitted once. Tests: a synthetic script
    of that shape validates `--strict` with no never-shown warning.
9o2e. Converted folders the schema refuses (leads from item 9o2b). A
    route id made from a label starting with `_` (a chain on
    `_return`) fails the id pattern; a Character with an empty display
    name gives `characters: ''`, refused. Ids drop a leading `_`, an
    empty name is no speaker name, and the corpus recount runs the full
    validator (schema included) over every walk output, fixing what
    else it finds. Tests: a synthetic script per form, validated
    `--strict`; the recount's schema problems by kind, before and
    after.
9o2f. Nested choices in called labels go on (lead from item 9o2b). A
    stat-choice menu in a label reached by `call` whose join reaches
    through `return` into the caller's join is a pure choice, its
    routes `"ending"`, so a reader stops after such a route where
    Ren'Py goes on. Its join follows the `return` to the caller, as
    item 9l's call stack does for the walk. Item 9o2d's shape is one:
    `if x: call talk` / `else: "line"` / `"After."`, `talk` holding a
    menu whose choices all `pass` to its `return`, gives routes
    `"ending"` with no `continueAt`. Tests: a synthetic script whose
    called menu's routes continue into the caller's next line, that
    shape among them.
9o2g. A chain after a join holds its decision (leads from item 9o2f). A
    linear chain (a `_return` chain, or another chain kept linear) met
    straight after a decision's join gets no line and stays linear
    ("the menu follows the menu ... with no line between"), and one
    met past a crossed `return` makes the waiting decision a pure
    choice, while a menu there holds the decision and gives item 9o2b's
    line. Both cases are treated alike: the chain keeps the decision
    open past its line, or the decision continues into it. Tests:
    synthetic scripts of both shapes validate `--strict`, with the
    routes continuing; a corpus recount of the routes changed.
9o2h. Joins at a block's end (leads from item 9o2f). An item 9l
    level-0 join that is a block's end (a goto with no source) reads as
    no join in the timeline, so the decision becomes a pure choice and
    its ledger note says "reaches the join at " with an empty place; a
    called menu inside an `if` the walk does not convert, with no
    `else`, followed by a line, has its join's path end at that `if`'s
    join, walked later, so its routes end. Both join where Ren'Py goes
    on, named by the statement there. Tests: a synthetic script per
    shape, its routes continuing and no empty place in a note.
9o2i. A cue after a nested menu plays on every route (lead from item
    9o2f). A sound or transition between a nested menu's close and its
    enclosing route's end cues only the last route's last item, so a
    reader who chose another route never hears it. It is laid out where
    every route reaches it (the join, or each route's end). Tests: a
    synthetic script whose nested menu is followed by a sound, each
    route's walk meeting the cue.
9o2j. Every join into the caller crosses its return (lead from item
    9o2g). Item 9o2f treated only lifted joins as having crossed their
    `return`; treating every item 9l join whose choices `return` into
    the caller that way made `_return` chains decisions, but turned 606
    routes `continue` -> `ending` through the rule item 9o2g has since
    changed. Retry it: each such join crosses its `return`, and a chain
    on `_return` past it is a decision with item 9o2b's line where it
    converts. Tests: a synthetic `_return` chain past a called stat
    choice whose choices return; a corpus recount with no route turned
    `continue` -> `ending` and no line lost.
9o2k. A nested menu in a called label goes on (lead from item 9o2h).
    A menu at the end of a called label, inside a route of an enclosing
    menu in the same label whose choices meet past the `call`, keeps
    its join at the `return`: the walk has not taken the continuation
    while the enclosing menu is open, and item 9o2f's lift has nothing
    to follow, so its routes are a pure choice where Ren'Py goes on at
    the enclosing decision's `continueAt`. Shape: a called label whose
    menu's first choice says a line and opens a nested menu, its second
    `return`s, followed by another menu and `return`: the nested menu's
    routes end. Its join is the enclosing one's. Tests: that shape's
    nested routes continue, validated `--strict`; a corpus recount.
9o2l. Copied cues on a withdrawn decision play once (lead from item
    9o2i). Item 9o2i copies a cue that follows a nested decision onto
    each continuing route's last item. When the CLI withdraws that
    decision after the timeline (an asset-pass drop, the follows
    rules), its routes are read in a row and the cue plays at each
    copy. A withdrawn decision's copies collapse to the last route's,
    as before item 9o2i. Tests: a synthetic nested decision withdrawn
    by each rule that can, its sound cued once.
9o2m. A new decision with no join item reads on (leads from item
    9o2j). Of the 310 decisions item 9o2j made from chains past a
    crossed `return`, 95 are pure choices: their join, under a computed
    call, has no item of its own, so their routes end the story where
    the chain, linear before, read on into what the walk laid out next.
    Such a chain stays linear when its join has no item, so the reader
    reads on as before; no route of a decision already made changes.
    And a decision item 9o2g or 9o2j holds into a linear menu says in
    its ledger note where it continues, not only the join it reaches.
    Tests: a synthetic `_return` chain under a computed call, its lines
    read on; a held decision's note naming its `continueAt`; a corpus
    recount of the 95, and of the 17 such pure choices item 9o2k made
    (9 inside a continuing route, where the reader read on before).
9o3. Menu prompts in the game's languages (leads from item 9o). A say
    menuitem prompt (`e "Which one?"` in a menu) is translated from the
    game's `translate` blocks as its dialogue is, not looked up in
    `strings`; the default prompt "What happens next?" becomes a
    converter phrase in every interface language, as item 6b. The line
    item 9o2 puts before a following chain says that a choice follows
    only where the player shows one: a following chain gets its own
    phrase (or no line, if the format allows it), and a menu kept
    linear straight after a join (item 9o2g's lead) gets no line that
    says a choice follows. Tests: a
    game with a language file shows both prompts translated.
9o3b. A say-menuitem prompt keeps its speaker (leads from item 9o3). A
    menu whose say menuitem (`e "Which one?"`) is its prompt writes that
    prompt's lead line, where one is laid out, as narration, while
    Ren'Py shows it as that character's line; it keeps the speaker, as
    the line would outside a menu. And `kinetic report` names, per
    language, the default prompts that fell back to English because
    the catalogue lacks the language, as it names condition phrases.
    Tests: a synthetic say-menuitem menu whose lead line has the
    speaker; a report on a game in a language with no catalogue.
9o3c. A withdrawn decision drops its lead line (lead from item 9o3).
    When the CLI withdraws a decision after the timeline (an asset-pass
    drop, the follows rules), the converter's line before it ("Another
    choice follows." or "Your earlier choice decides what follows.")
    stays before lines now read in a row, saying a choice follows where
    none does. That line goes with the decision, and an earlier
    decision that continued at it continues at the next item. Tests: a
    synthetic decision withdrawn by each rule, its lead line gone and
    the earlier decision's `continueAt` moved; validated `--strict`.
9o3d. Converter lines whole, and their English fallback named (leads
    from item 9o3b). A menu's lead line is its prompt as stored, cut at
    199 characters (PROMPT_MAX), so a longer caption or say menuitem is
    laid out cut short where Ren'Py shows it whole: the line keeps the
    whole text, the prompt alone still cut. And the converter's other
    words in a game (its lead lines, the follows phrase, the
    conditional-choice labels in menus) fall back to English for a
    language the catalogue lacks with nothing naming them: `kinetic
    report` names them per language, as item 9o3b's default prompts.
    Tests: a synthetic caption over 199 characters laid out whole; a
    report on a game in a language with no catalogue naming each kind.
9o3e. A withdrawn menu keeps its caption (lead from item 9o3c). A menu
    with a caption (`menu "Which one?":`, or a say menuitem) that is
    not straight after a join lays out no line for it: the caption is
    only its decision's prompt. When the CLI withdraws that decision
    after the timeline, its routes read in a row and the caption, which
    Ren'Py shows, is gone. The withdrawn menu's caption is laid out as
    a line before its first route (with its speaker, translated as the
    prompt was). Tests: a synthetic captioned menu withdrawn by an
    asset drop and by a follows rule, its caption a line, validated
    `--strict` with a German file.
9o3f. A withdrawn caption line is a full say line (leads from item
    9o3e). The caption line laid out for a withdrawn say-menuitem menu
    takes no `voice` statement before the menu (reported "voice before
    a menu: not converted", playing nowhere) and no image attributes
    (`e happy "Which?"`), which a lead line after a join applies; it
    takes both, as that lead line does. A prompt cut at 199 characters
    never splits a text tag (cut before the tag, or the tag closed).
    `withdrawn_candidates`, now run four times per extraction, is
    computed once. Tests: a withdrawn say-menuitem menu with a voice
    and attributes; a long caption with a tag at the cut.
9o3g. Attributes after a menu, tag-safe cuts, one cue per withdrawn
    menu (leads from item 9o3f). A say menuitem's image attributes
    (`e happy "Which?"`) stay on the character after the menu in
    Ren'Py, but the walk lays every route out over the picture from
    before it: the routes' pictures carry the change. Route labels
    (parser.py's `[:LABEL_MAX]`) and converter words (`conditions.fit`)
    are cut with `text_tags.cut`, never splitting a tag. When a menu is
    withdrawn and its routes read in a row, the cues before it, copied
    to each route's first item, play once (on the first route), as
    item 9o2l does for nested copies. Tests: one synthetic script per
    part.
9o3h. Temporary attributes end with their line, long labels translated
    (leads from item 9o3g). A line with `@` attributes at a route's end
    or straight before a join leaves its temporary picture on the next
    line, its quiet restore picture dropped at `choice-open` and
    `menu-close` as it was at `menu-open` before item 9o3g; it is kept
    there too. A route label over 119 characters is looked up in
    `strings` by its cut English, so it is never translated; it is
    looked up whole and then cut, as item 9o3d does for prompts. A
    route that opens straight with a nested menu leaves the outer
    menu's copied cues with no item to collapse onto; they collapse
    onto the nested menu's first item. Tests: one synthetic script per
    part.
9o3i. A long choice laid out as a line is whole (lead from item 9o3h).
    A choice over 119 characters laid out as a line (an empty choice,
    a route lead or a choice-text line: `MenuRecord.line_of`) uses the
    cut label, so it is shown cut where Ren'Py shows it whole, and its
    `strings` lookup misses (44 corpus cases in 7 games). The line uses
    the whole choice, looked up whole; the route label stays cut.
    Tests: a synthetic long choice laid out as a line, whole and
    translated.
9o4. Menus kept linear because a choice rejoins content read elsewhere
    (lead from item 9o: 2,409 menus in the corpus, 35,499 lines kept in
    a row and 6,607 lost). Find why those lines are lost and keep them,
    and make the menus decisions where a route can end in a shared span
    or rejoin (items 9i and 4) instead. Tests: synthetic menus for each
    rejoin shape found; a corpus recount with the lines lost by reason.
9o4b. Calls inside routes, and the rest of the rejoin shapes (leads
    from item 9o4). A menu kept linear because a `call` in a route cuts
    the decision off it (290 menus in 15 games): find what the walk
    needs to follow the call and come back into the route, and make
    those menus decisions where it can. Then, as far as the format
    allows without change: a span's run that ends in a rejoin (181
    menus), a span dropped because another menu involved stays linear
    (157). The captions of menus kept linear by the timeline or the
    parser (28 lines) are laid out as item 9o4 does for walk-linear
    ones. The survey's say test stops counting `play` and `scene`
    statements as lines. Shapes that need a format change are recorded
    with their counts. Tests: a synthetic script per shape fixed; a
    corpus recount as item 9o4's.
9o4c. A callee's jump to read content, and the last captions (leads
    from item 9o4b). A path inside a called label that jumps to content
    already walked records no ending for the route that made the call,
    which then skips that content silently: measure how often, find
    what Ren'Py reads there, and give the route the right result (a
    rejoin, `"return"`, or the content laid out). A say menuitem placed
    after a menu's choices (Ren'Py accepts one anywhere in the menu) is
    the menu's prompt and caption line, as one placed first is (4 lines
    in 2 games); a linear menu's caption is laid out when a decision
    waits and a visual is pending (1 line). Tests: one synthetic script
    per part; a corpus recount as item 9o4's.
9o4d. Routes through a callee, the rest (leads from item 9o4c). A
    route whose called label jumps to content read elsewhere still
    skips it where item 9o4c's gates hold the rejoin back (156 routes in
    5 games): a decision linked to that linear menu, or waiting on it,
    goes on at the menu's lines read in a row, so the rejoin can be
    taken with no route ending the story where Ren'Py goes on. A route
    whose callee always jumps back to the menu reads `continue` from
    the call's fallback-walked continuation, which Ren'Py never reaches
    (8 routes in 6 games): give it the menu's result. A span whose
    first reading ends at a callee's `return` taken up as a task (up to
    54 routes in 5 games) is planned through it, as far as the format
    allows. Tests: one synthetic script per part; a corpus recount as
    item 9o4's, no route `continue` -> `ending`.
9p. More `if` chains become decisions (about 73,000 lines lost and
    34,000 read in a row, in 48 games). Tests joined by `and`/`or`,
    comparisons on expressions the converter can name (`x + y > 3`,
    `len(x)`), object attributes (`p.love >= 3`) and two variables
    become words decisions labelled with the whole test; a label inside
    an arm is read as Ren'Py flows through it. The same wording labels
    item 9o's conditional menu choices, which read "(not always
    offered)" for these tests until then. Item 9k's run-time state
    stays unconverted. A chain that converts, met straight after a
    decision's join (a stat choice, then an `if` on what it set), is a
    decision as it is past a crossed `return`, not forced linear (lead
    from item 9o2g), and back-to-back chains no longer alternate
    decision and linear (24 decisions in one game family lost so after
    item 9o2j, and 3 chains straight after a join that continues
    since item 9o2k). New phrases translated as in item 6b. Tests: one
    synthetic chain per form.
9p2. The `if` chains item 9p held back (leads from item 9p). Item 9p
    keeps a named chain unconverted when an arm jumps, calls or returns
    (20,594 lines in the corpus), when a plain value it tests is set
    somewhere the converter does not read (21,796), and when it tests a
    subscript (2,070), because converting them changes which content
    the walk reads first and left routes ending the story where Ren'Py
    goes on. Make the conversion safe for walk order (a later join
    still finds its item whichever arm the walk read first) and lift
    those gates where it holds; the assignment scan stops reading an
    `init python` class attribute as a story variable of the same name.
    Tests: one synthetic chain per gate lifted; a corpus recount as
    item 9p's, no route `continue` -> `ending` that Ren'Py does not end.
9p3. Hub walk speed, and chains held before reading on (leads from
    item 9p2). The walk of the corpus's slowest hub game rose from
    174 s to 324 s with item 9p2's extra forks (`path_end` called 5.4
    million times, and `resolve_region`): bring it back near its old
    time with the output unchanged. Item 9p2 reads a chain whose own
    join shows nothing in a row wherever it is met, which removed 1,073
    false pure choices but also 166 decisions that were held correctly
    (95 by a following linear menu, 70 nested): keep those decisions,
    knowing at the chain's open whether it will be held. Tests: the
    walk's output byte for byte before and after the speed work on the
    corpus; a synthetic chain per held shape; a corpus recount as item
    9p's.
9q. Variables shown in text (39,000 lines in 51 games show a literal
    `[name]`). `[var]` in a line or a speaker's name is replaced by the
    variable's value where the converter knows it: a `define` or
    `default` string, a `renpy.input` with its default; per language
    where the translation keeps `[var]`. An unknown one stays, reported
    by `kinetic report`. Image names holding `[var]` (`show
    e_[outfit]`, a file named with one) resolve with the same known
    values, so their lines show the right picture instead of staying
    over the last one (item 9n's lead: about 3,800 lines in one corpus
    game). Tests: substitution in lines, speakers, image names and
    translations.
9q2. Values set in code the walk does not run (leads from item 9q).
    `[name]` fields still kept as written because their value is set in
    the game's Python: a dict of names read by a literal key and simple
    functions returning or setting a literal, `global` declared (25,500
    fields in 13 corpus games); a value copied from another variable at
    a site the walk does not run, such as top-level code an unreached
    label falls into or a block the walk does not convert (11,800);
    attributes of objects whose class sets them from literals (3,100).
    Work these out where every way to them gives one value, as item 9q
    does. Tests: one synthetic script per source; a corpus recount as
    item 9q's, no line lost and no route result changed.
9q3. Pictures named by a value that changes while shown, and dotted
    speakers (leads from item 9q2). Ren'Py fills an image's `[name]`
    again at each line: where a script changes the value between lines
    without showing the image again, each change is its own picture,
    so the lines after it show it (about 7,250 lines and 157 pictures
    in one corpus game, now kept over the last visual). A speaker
    written as an object's attribute (`c.c "..."`, 5,335 lines in 6
    games) shows the dotted name: where item 9q2's object rule gives
    the attribute a known Character or text, it is the speaker. Tests:
    a synthetic script per part; a corpus recount as item 9q2's, no
    line lost and no route result changed.
9r. The picture at a join follows the reader's path (the user,
    2026-11-27, moved here from docs/future.md). A `text` item shows the
    latest media-bearing item on the reader's path in story order, as
    the wheel walks it, not the nearest earlier one in array order: at a
    decision's `continueAt`, a span's first item or a nested join, the
    picture the reader's route (or span) left on screen. With no pick
    known (a bookmark, a jump) the path is the wheel's fallback, the
    longest route holding seen content. Rewind, bookmarks, thumbnails,
    the map's previews and reloads use the same path; an older player
    keeps array order. docs/content-format.md (Text items, Timing)
    states the rule. The converter's own picture state at a join (for
    item 9m's attribute choice and item 9n's lines kept over the last
    visual) is the routes' common picture, or unknown where they differ,
    not the last route's (item 9n's lead). Tests: the visual resolution
    at joins after routes ending on different pictures, a span, a nested join, a reload and a
    bookmark; a scenario part.
9r2. No route-start picture repeats over a join of different pictures
    (item 9r's leads). Where a menu opens after a join whose routes
    left different pictures, the converter gives each later route a
    first-line image item repeating the picture `on_screen` holds, the
    previous decision's last route's (1,829 in the corpus), and a shared
    span's first line repeats the picture where the walk first read it
    (37), so every reader sees one route's picture there. While the
    picture is unknown these repeats are dropped and the line resolves
    on the reader's path; item 9q3's three hub-menu route starts are
    among them. Tests: a synthetic script for each, failing at HEAD; a
    corpus recount as item 9r's, no line lost and no route result
    changed.
9j. Fixtures and docs for shared spans. `fixtures/renpy_demo` gains a
    failure scene reached from a choice and a nested choice;
    package-proof's counts; CREATE.md, docs/extracting.md,
    docs/player.md (the pill), the CHANGELOG; the docs/future.md entry
    removed. Tests: package-proof.
9s. The last-frame self-test case per platform (the user,
    2026-12-05). `ffmpeg.last-frame` (item 9n4) is measured on Windows
    and in WSL; where it differs from the shared golden it joins
    `selftest.cpuDependent` and the platform's `--pin` records its own
    golden. Tests: plain `kinetic setup` passes on each platform.
10. Phase-closer: full suites; VERSION 1.15.0, the CHANGELOG dated, tag
    v1.15.0, `main` fast-forwarded, the wheel attached to the GitHub
    release, the Pages demo republished.

Sequencing: 1 -> 2 -> 2b -> 3 -> 4 -> 4b -> 5 -> 6 -> 6c -> 6b -> 7 -> 8 -> 8b -> 8c -> 9 -> 9b -> 9c -> 9d -> 9e -> 9f -> 9g -> 9h -> 9i -> 9i2 -> 9k -> 9l -> 9m -> 9m2 -> 9n -> 9n2 -> 9n3 -> 9n4 -> 9n4b -> 9n5 -> 9n6 -> 9o -> 9o2 -> 9o2b -> 9o2c -> 9o2d -> 9o2e -> 9o2f -> 9o2g -> 9o2h -> 9o2i -> 9o2j -> 9o2k -> 9o2l -> 9o2m -> 9o3 -> 9o3b -> 9o3c -> 9o3d -> 9o3e -> 9o3f -> 9o3g -> 9o3h -> 9o3i -> 9o4 -> 9o4b -> 9o4c -> 9o4d -> 9p -> 9p2 -> 9p3 -> 9q -> 9q2 -> 9q3 -> 9r -> 9r2 -> 9j -> 9s -> 10, serial.
Item 6 needs items 4 (the fork layout) and 5 (`follows`); item 8 needs
item 7. Items 1, 2 and 3 stand alone.

## Sequencing

1 -> 2 -> 2b -> 3 -> 4 -> 5 -> 6 -> 7 -> 7b -> 8 -> 9 -> 9b -> 9c -> 9d ->
10 -> 11 -> 13 -> 12 -> 15, serial. The default is serial per the
single-slot model serving rule. Phase 12 (perf, packaging, final doc
pass) had run when Phase 15 (external tester) arrived; a final README
accuracy pass lands with Phase 15 completion.

## Phase 61: Cross-linked menus, per-language pictures, queued sounds, chapters (2026-12-05, converting agents)

Two converting agents reported on Kinetic 1.15.0 (requests of
2026-12-05, kept in their own workspaces). The first converted a large
Ren'Py game whose base language is not English and listed seven losses:

- Menus whose choices jump into scenes that a choice of another
  decision also reaches stay linear (`choice N rejoins content read at
  ...`): alternatives read back to back, five endings in a row. The
  scenes such choices share hold menus of their own, so a shared span
  cannot take them (validator rule 29); the corpus has 1,262 such menus
  in 43 games (Phase 60 item 9o4).
- The translation's per-language picture replacements
  (`tl/<language>/images/...`, pictures with words drawn in) are ignored
  (`replacement files`), so every reader sees the base language's
  pictures.
- "Which path to follow first" menus stay linear: a menu picks which
  of two storylines comes first, and each storyline ends in an `if` on
  the menu's variable that jumps to the other storyline or, once both
  are done, on to the join.
- A choice made on a screen (`call screen` of `imagebutton`s returning
  literals, then an `if` chain on `_return`) becomes a words decision
  labelled `_return is ...`, and the button pictures never ship; a
  choice that jumps back to the screen stays linear.
- A variable set at two nested menus, every path setting it, becomes a
  words decision with an invented "Otherwise" route holding a converter
  line: `follows` names one decision.
- `queue sound` and `queue music` are dropped (`queued after another
  track`), with files used nowhere else.
- ATL frame lists that dissolve between frames cut, and a frame's
  `function` that only plays a sound is dropped.

The second agent's trial of 1.15.0 on a 258,913-item game found its
earlier report fixed and asked, beyond free-roam stories (to
docs/future.md):

- A way to say a picture is a transition card that does not carry on:
  a route ending on a title card now shows the card under a join line
  with no picture of its own (item 9r's path rule, correct in itself).
- Stable ids for a re-converted game: a reader's place, seen items and
  bookmarks follow ids, and items after the first change get new ones.
- Chapters: an optional list of places, for a game joined from
  episodes or a long novel.
- A resume matrix in the testing library: open every kind of screen,
  reload and reopen, compare, with Play all routes on and off.

The user's decisions (2026-12-05):

- **Scope.** All seven conversion requests and the second agent's four
  non-free-roam requests, plus two docs/future.md entries the requests
  cover ("Per-language pictures", "Shared spans that hold decisions")
  and two cosmetic gaps: `renpy.movie_cutscene` calls (304 in 19 corpus
  games play nothing) and `[name]` fields copied from a `call screen`'s
  `_return` (about 1,000 kept as written). Ren'Py auto-voice files and
  the title and About screens stay in docs/future.md.
- **Cross-linked menus: spans may hold decisions.** A shared scene with
  its own menu is laid out once, as a span holding that menu's
  decision, not copied per path.
- **Per-language pictures by path.** A language file's `files` table
  maps a manifest media path to its replacement under `lang/<tag>/`,
  applied wherever the path is used (an image's file, any frame, a
  poster, a `lastFrame`, thumbnails, route pictures). Pictures only: a
  replacement video or sound is reported, not shipped.
- **"Which path to follow first" menus become pure choices.** Each route
  returns to the choice until both have played, then the story goes on
  past the region; with Play all routes off the reader picks the second
  storyline on the re-offered choice. No field enters the last route on
  its own (the user: continuing to it with no explanation reads badly),
  and nothing goes to docs/future.md.
- **A choice made on a screen shows its pictures.** A route may name a
  picture, drawn on its row of the choice screen beside its label.
- **`when` may name a route of a nested decision**, as a path from the
  followed decision inwards; the reader's last picks resolve it from
  the outside in. `follows` stays one decision.
- **Queued sounds in the format.** A queued one-shot plays when the one
  before it on its channel ends and is not dropped when the reader
  moves on; a queued loop is an ambience loop starting when its
  channel's one-shot ends. No audio files are joined (the user: joining
  does not cover a queue on a later line and duplicates clips).
- **Frame dissolves and frame sounds** as per-frame arrays beside
  `frameSeconds`.
- **A picture that does not carry on: an item flag** on the picture,
  not a route field.
- **Stable ids: `kinetic extract --previous FOLDER`** reuses the
  shipped folder's ids for matched items, decisions and routes; no
  format or player change.
- **Chapters on the branch map**: a heading where each chapter starts,
  a reached one continuing from its start as a bookmark does, an
  unreached one doing nothing and named by the map's Spoilers rule; the
  current chapter named on the Esc screen.

The orchestrator's choices, within those decisions:

- **A decision inside a span is one decision.** Its seen marks, last
  pick and played-this-pass state are the decision's own, whichever
  route entered the span; the span already records the route that led
  in for the pill, `u` and completion.
- **A route's picture keeps its label.** `label` stays required (the
  branch map, speech, an older player and the translation tables use
  it); the converter takes each button's idle picture.
- **Chapter starts lie on the main line**, outside every route and
  span, so every reader passes them; the converter writes none.
- **A frame's dissolve lies inside its own time** (`frameSeconds` or
  `1/fps`), as ATL's `with` does inside the pause that follows.
- **`carries: false` is warned on, not refused, when a line in the same
  route follows the picture directly**: the line then shows the picture
  before it, which the author may not mean.
- **Version.** New optional manifest and language-file fields: the phase
  closes as the minor 1.16.0; `schemaVersion` stays 1.

1. A resume matrix in the testing library (the second agent's request).
   A table-driven check kept with the testing library
   (`player/scripts/testing/`) and run as a scenario file: each row
   reads a built folder to a state, records what is on screen (the
   stage item, an open choice and its countdown, the end card, the Esc
   screen, the branch map, a video partway through, an auto-forward
   countdown, a route inside a shared span, a following decision entered
   by its pick), reloads, then closes and reopens with `savedState`, and
   compares what comes back, with Play all routes on and off. A row
   whose state is not meant to survive a reload says so and what comes
   back instead (docs/player.md, "Saving and resuming"). Later items
   that add a state (a decision inside a span, chapters, a queued sound
   pending, a choice row's picture) add their rows. Tests: the matrix on
   Chrome and WebKit; a defect it finds becomes an item of this phase.
2. A picture that does not carry on (the second agent's join request).
   `carries` (boolean, default true) on `image`, `animation` and `video`
   items: with `false`, a text item after it never uses it as its
   backdrop and shows the picture before it on the reader's path, at a
   join (item 9r's rule) and inside a route alike. Format, schema,
   validator (a warning when a text item in the same route follows the
   flagged picture directly), the player's backdrop resolution, the wheel
   and thumbnails (a bookmark on a line shows that line's backdrop),
   `kinetic report` and `export`. An older player ignores it. Tests:
   unit tests of the resolver at a join and inside a route; a scenario
   part with a three-route folder whose route ends on a flagged card,
   Chrome and WebKit.
3. Chapters (the second agent's request). An optional manifest
   `chapters` array of `{id, label, start}`: ids unique, labels shorter
   than 120 characters, `start` an item id on the main line (outside
   every route span and shared span), in array order. A language file's
   `chapters` table translates labels. The branch map draws a heading
   on the story line at each start; a click on a reached one (its start
   seen) continues from there as a bookmark does; an unreached one does
   nothing and with Spoilers off reads "Chapter not reached". The Esc
   screen names the current chapter under the title. `kinetic report`,
   `routes` and `export` list chapters; `translations.py` exports and
   imports their labels. Tests: validator rules, map model tests, a
   `branchmap` scenario part (heading drawn, jump from a reached one,
   an unreached one inert, the Esc screen line, a reload), the matrix
   row.
4. Queued sounds (the queue request). An `sfx` entry may give `after:
   CHANNEL` (in place of `channel`): it starts when the one-shots
   playing and queued on that channel end (at once if none), and a
   pending queued one-shot is not dropped when the cursor leaves; a
   later one-shot with that `channel` drops the queue as Ren'Py's
   `play` does. An item's `ambienceAfter` (a track of its `ambience`
   to a channel) holds that loop until the channel's one-shots end.
   (Named so in the item, not `queued: true` and `{track, after}`
   inside `ambience` as first planned: a player up to 1.15.0 would cut
   the first one-shot for a `queued` entry with a `channel`, and never
   play an object in `ambience`; with these names it overlaps the
   sound and starts the loop with its item.) The player
   rules for the wheel, jumps, skip, reload and a muted page follow
   one-shots' (docs/plan.md Phase 47). The converter turns `queue
   sound` after a `play` on its channel into a queued one-shot (several
   queues chain), `queue ... loop` into an `ambienceAfter` loop,
   a queue on an empty channel into a plain one-shot, and `queue music`
   after `stop music fadeout N` into a music change with that fade; the
   `queued after another track` report goes. Tests: audio rules unit
   tests, the `audio` scenario file on Chrome and WebKit, converter tests
   for each shape, a queued file used nowhere else shipped.
5. Frame dissolves and frame sounds (the animation request). An
   animation may give `frameDissolveSeconds` (one number per frame, at
   least 0 and at most that frame's time; 0 is a cut) and
   `frameSounds` (one entry per frame, null or an array of track ids
   played each time that frame shows, as one-shots). An older player
   cuts and plays nothing. The converter reads ATL `"f" with dissolve`,
   `Dissolve(t)` and the names it already reads for transitions per
   frame, and a frame's `function NAME` whose body is one literal
   `renpy.sound.play(...)` (or `renpy.play`, `renpy.music.play` on the
   sound channel) as that frame's sound; any other function stays
   reported. Tests: player unit tests and the `media` scenario file on
   Chrome and WebKit; converter tests for a dissolving frame list and a
   sound function; validator rules.
6. Per-language pictures (the picture request). A language file's
   `files` maps a manifest media path of a picture to its replacement
   under `lang/<tag>/media/`, same picture kind. The player resolves
   every picture path through the chosen language's table: the stage,
   the preloader, frames, posters, `lastFrame`, map and bookmark
   thumbnails, route pictures (item 7). `kinetic-media ship`, the
   ledger, `rebuild` and `posters` handle the replacements;
   `validate` checks each key is a picture path of the manifest and
   each replacement exists; `kinetic report` counts replacements per
   language. The converter ships Ren'Py's `tl/<language>/` replacements
   of pictures the folder uses into the matching language file, and
   reports a replacement video or sound as not shipped. Tests: validator
   rules, player resolver tests, a `languages` scenario part switching
   language over a replaced picture and frame, extract tests with a
   `tl/<language>/images/` replacement, a `rebuild` round trip.
6b. Replacements found by the name the script wrote (a lead from item
    6). Ren'Py's loader tries `tl/<language>/<prefix><name>` for each
    search prefix (`""`, then `"images/"`), so a script naming `x.png`
    found as `images/x.png` is replaced by `tl/<language>/x.png` as well
    as by `tl/<language>/images/x.png`. Item 6 matches only the path the
    picture was found at. The converter keeps, for each shipped picture,
    the name the script or image definition wrote, and tries the
    replacement paths in Ren'Py's order. Tests: a synthetic project
    whose script names a picture by its bare name, replaced at
    `tl/<language>/x.png`; both forms present, Ren'Py's first wins.
7. Pictures on choice rows (the screen-choice request, the player's
   part). A route may give `picture`, a picture path drawn on its row of
   the choice screen beside its label; the language file's `files`
   swaps it. The item settles the row layout (size, keyboard focus, the
   countdown's reading time, narrow windows) and records it; the branch
   map keeps text. Format, schema, validator, player, `export` and
   `report`. Tests: a `choicelist` scenario part on Chrome and WebKit,
   the matrix row.
8. A choice made on a screen (the screen-choice request, the
   converter's part). A `call screen` whose buttons return literals
   (`Return("x")`) followed by an `if` chain on `_return` becomes a menu
   decision: the line before it as the prompt, each value a route
   labelled from the names file, which may now name values as well as
   variables (`{"_return": {"x": "Words"}}`, for every language or per
   language), else by the value as written; each route's picture is its
   button's idle picture, shipped. A choice that jumps back to the
   screen is a `"return"` route, as one jumping back to a menu is.
   Tests: extract tests of the shape, named and unnamed, with a return
   route; the names file's value form in the docs.
9. `[name]` fields copied from `_return` (docs/future.md's cosmetic
   gaps). A variable set from a `call screen`'s `_return` takes, on each
   route of the decision item 8 makes, the value that route returned,
   so Phase 60 item 9q fills fields that read it where every way
   reaching them agrees. Tests: extract tests of a field after such a
   choice, agreeing and differing.
10. "Which path to follow first" menus become pure choices (the
    request). A menu that sets a variable, each of whose routes ends in
    an `if` on it jumping to another route's start or, once every route
    has been read, on to one join, becomes a pure choice whose routes
    are the storylines, the join laid after the region; the trailing
    chains go.
    Tests: extract tests with two and three storylines; a scenario
    walk with Play all routes off and on reaching the join once.
11. A decision following picks at nested menus (the nested-variable
    request). A `when` entry may be a path: a route id of the followed
    decision, then a decision nested in that route and one of its route
    ids, and so on. The player resolves it from the last pick at the
    followed decision inwards. Format, schema, validator, player,
    `routes`, `export`, the map's follows note. The converter makes such
    a decision for a chain on a variable set at nested menus, and adds no
    "otherwise" route when every path to the chain sets the variable to
    a value an arm tests. Tests: validator and machine unit tests, a
    `follows` scenario part, extract tests of the nested shape.
12. Shared spans that hold decisions (the cross-link request, the
    format and player's part). Rule 29 goes: a span may hold decisions,
    their `after` items and routes inside it, their joins inside it, and
    a route of a decision inside a span may name in `then` a span of any
    decision enclosing it, through spans as through routes. The item
    checks whether a span going on to another shared scene needs a
    `then` of its own and adds it if the request's two cases do. The
    player: a decision inside a span is one decision (the orchestrator's
    choice above); Play all routes reads it on the pass's first entry
    and skips through it as read on later ones; the branch map draws it
    inside the span's box; the wheel, `u`, the end card, saved state and
    a reload treat it as a nested decision. An older player never enters
    the span. Format, schema, validator, `folder_model.py`, player,
    `routes`, `export`, `report`, docs. Tests: validator, folder model
    and machine unit tests; `shared`, `playall` and `branchmap` scenario
    parts on Chrome and WebKit; the matrix row.
13. Cross-linked menus become decisions (the cross-link request, the
    converter's part). Where the menus between a first menu and their
    join form a directed acyclic graph of labels, a scene reached from
    several paths becomes a span of the nearest decision enclosing every
    route reaching it, holding its own menus as decisions; the
    `rejoins content read at` report stays only for shapes the format
    still cannot hold. Tests: synthetic projects of both request shapes
    (a cluster ending in several short endings that jump to one join; a
    second menu's choice going to the first menu's scene); a corpus
    recount of the 9o4 group without the real archive lookup, its
    numbers in the evidence note.
13b. A span's end returns through the route that led in (leads from
    item 13). When a shared span ends, the player's `spanReturn` and
    `folder_model.shown_by_play_all` walk outward from the decision
    that entered it through `decision.parent`, not through the route
    frame that led into the span, so when a nested decision's route
    goes into an enclosing decision's span, Play all routes never offers
    the outer decision's other routes again (two corpus games would
    lose 360 and 686 items). Return through the entering frame, in the
    player and the folder model alike; then drop item 13's refusal of
    a route going into another decision's scene whose chain leads to a
    scene not its own (62 corpus menus), and relax its refusal of a
    scene `then` leaving its decision to the case rule 30 forbids, a
    continuing route's chain (11 menus). Tests: machine tests and a
    `playall` scenario part for the shape (Chrome and WebKit), the
    folder model's play-all count, item 13's cluster test in its
    natural form, a corpus recount of the two refusals.
13c. The lead into a span after a wheel walk or a jump (lead from item
    13b). Item 13b's run-time `enteredBy` record says which frame led
    into a span while reading; a wheel walk, a jump (a bookmark, the
    map, `u`) and a reload outside the span fall back to `spanLead`,
    which picks among the routes leading into the span by the last
    picks and may pick the wrong one when several match. Build such a
    manifest (two routes, of one decision or of nested ones, leading
    into one span, each picked in turn); if the reader is taken back
    through the wrong route at the span's end, fix it so the place
    jumped to or walked to decides the lead. Tests: machine tests, the
    reach generator, a scenario part if the player changes.
13d. Wheel round trips through spans (leads from item 13c, shapes the
    validator accepts). The wheel cannot step back from a span's first
    item when a nested decision inside a `sharedHolding` span has a far
    `continueAt` past the span's end onto that start (the span-end join
    from an unseen end wins, so `wheelBack` finds no seen screen); when
    a held decision's span ends on the item ending the span holding
    it, a walk back onto that item lands inside the inner span and the
    step forward does not come back; and a far `continueAt` onto a
    span's first item opens the span's lead frames on a walk, which
    reading never opened. Fix each so a wheel step back then forward
    returns to the same screen, with the same frames. Tests: machine
    tests, and a wheel round trip at every screen of the reach
    generator's walks.
14. `renpy.movie_cutscene` becomes a video item (docs/future.md's
    cosmetic gaps). A call with a literal file plays that movie as a
    video item where it stands, shipped as other videos; a computed
    name stays reported. Tests: extract tests; a `media` check of the
    shipped video.
15. Stable ids on re-conversion (the second agent's request). `kinetic
    extract --previous FOLDER` matches the new items against a shipped
    folder's in order (type, speaker, text, picture, as a diff aligns
    two sequences) and reuses each matched item's id; decisions, routes,
    spans and chapters match the same way. Only new items get new ids,
    never one the folder used. A summary counts matched, new and
    dropped; the extract log lists the dropped ids. Tests: extract twice
    with a line added in between keeps every other id; hand-renamed ids
    in the previous folder survive; a reader's saved place resolves in
    the new folder (a scenario part with `savedState`).
15b. Retired ids and hand-added chapters (leads from item 15, and a
    test limit from item 13d). An id dropped one conversion back is not
    in the shipped folder, so a later `--previous` run could hand it to
    a new item and an old save would land on the wrong line: the
    ledger keeps the ids every earlier conversion used (`previousIds`
    carries the shipped ledger's list forward) and new ids avoid them.
    Chapters the converting agent added by hand to the shipped folder
    carry over through the id map (a chapter whose first item was
    dropped is dropped and listed), since the converter writes none.
    And the reach generator's wheel round-trip tests run near vitest's
    5 s default limit (4.8 s with Play all routes on; one `npm test`
    run failed): give the long generator tests an explicit limit.
    Tests: three conversions with a line dropped then a line added
    keep the dropped id unused; a hand-added chapter survives a
    re-conversion; `npm test` under load.
16. Fixtures and docs. `fixtures/renpy_demo` gains the new shapes (a
    queued sound, a dissolving frame list, a screen choice, a
    cross-linked cluster, a follow-first menu, a `tl/` picture
    replacement); `fixtures/demo` gains a chapter, a `carries: false`
    card and a route picture; CREATE.md, docs/extracting.md and
    docs/player.md cover them; package-proof.
16b. Frame-sound leftovers and stale `check` examples (leads from item
    16). A frame-sound function defined in `init python` is converted
    as a frame sound yet still reported as "audio inside a skipped
    `init` block: not converted"; a frame sound ships a second track
    (`loop: false`) for a file that already has a one-shot track. Drop
    the false report and reuse the existing track. CREATE.md's older
    `check` examples (the unreached copy, a `--steps` walk, the trace
    and `--lang` examples) show earlier counts: rerun them on the
    current demo. Tests: the frame-sound extract test asserts no such
    report and one track.
17. Phase-closer: full suites; VERSION 1.16.0, the CHANGELOG dated, tag
    v1.16.0, `main` fast-forwarded, the wheel attached to the GitHub
    release, the Pages demo republished.

Sequencing: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 6b -> 7 -> 7b -> 8 -> 9 -> 9b -> 10 -> 11
-> 12 -> 13 -> 13b -> 13c -> 13d -> 14 -> 15 -> 15b -> 16 -> 16b -> 17, serial. Item 8 needs item 7; item 9 needs
item 8; item 13 needs item 12; item 15 comes after the converter items
so it matches their output.

## Phase 62: Full test runs in minutes (2026-12-07, the user)

The Phase 61 closer's full suites took 2 h 27 min, all run one at a
time under the shared-Mac memory rules of 2026-12-06 (one heavy job at
a time, `KINETIC_SCENARIO_JOBS=1`, `pytest -n 1`, more than 20% memory
free before a heavy job). The user asked for a full pre-release run in
under 15 minutes on this 16 GB, 8-core M2 Mac, as safe as those rules.
The measurements behind this phase (2026-12-07):

- pytest at `-n 1`: 3,281 tests, 51 min 29 s, 958 s of user CPU. 458
  tests walk a story with `kinetic check` on WebKit (514 walks, mostly
  through `check_folder` in `converter/tests/test_jump_menus.py`) and
  take 2,548 s of it.
- `npm run verify`, Chrome: 297 units, about 41 min serial.
  `--webkit`: 303 units, about 54 min, 11 of them spent after units
  had finished.
- The WebKit driver's close in `player/scripts/webkit/puppet.mjs`
  races the driver's exit against `setTimeout(r, 3000)` and never
  clears the timer, so every Node process that closes a WebKit browser
  stays up about 2.9 s longer than its work: 24.8 min of pytest, about
  11 min of the WebKit run, and 3 s of every creator's `kinetic check`
  on macOS.
- The slow scenario units wait in real time, not on the browser:
  `audio`'s loop parts (28-29 s each), `videosound/sync` (ten wraps of
  a 4 s loop), `fileend` (a 6 s clip through three wraps, 24 parts),
  `spoken/lateLine` (the 20 s voice wait), `resume/autoForward`,
  `playall`'s countdown sessions, and `uilanguages` (about 13 s per
  language, 7 s of it fixed sleeps).
- Memory: one headless Chrome with a page about 700 MB, each further
  context about 180 MB; one WebKit driver 82 MB plus about 60 MB for
  its page.

The user's decisions (2026-12-07):

- **A memory budget in the scenario runner replaces the fixed job
  count.** A unit starts only while free memory minus its figure stays
  above 20%: 800 MB for a Chrome unit, 200 MB for a WebKit unit, at
  most 4 units at a time, and a lock under `.tmp/` so two runs from one
  checkout cannot stack. Measured per-unit peaks can come later if a
  unit proves heavier than its figure.
- **pytest's browser tests carry a `browser` marker per module**, with
  a guard test that fails on an unmarked module calling `check_folder`
  or `run_kinetic("check")`. One script checks for more than 20% free
  memory, runs the rest at `-n auto`, then the browser set at `-n 4`.
- **Shorter test media, with one full-length canary per file.**
  `audio`'s loop parts, `fileend` and `videosound/sync` measure loops
  on short synthetic media; one `audio` loop part, one `fileend`
  container and `videosound/sync` itself keep the real demo media.
- **A test-only time scale for the player's timers, with one canary at
  real time.** Auto-forward holds, the Play all countdown and the 20 s
  voice wait run scaled under test; one `playall` countdown session
  runs at real time, and Vitest pins the real constants. The player
  ignores the scale unless a test sets it, as with the sound flag.
- **The story-logic files run on Chrome only; `uilanguages` keeps all
  38 languages on both engines.** `branches` (except its route-pill
  layout part), `playall`, `follows`, `shared` and `continueroute` skip
  WebKit; storage-heavy files (`resume`, `progress`, `storyid`) stay on
  both.
- **The closer runs everything through one command**: both engines'
  scenario units in one runner queue under one budget, then pytest's
  two halves, then `package-proof`, each stage timed. A real full run
  on this Mac is timed before the closer; over 15 minutes, several
  pages sharing one Chrome and up to 6 WebKit units at a time become
  items of this phase, otherwise neither is scheduled.

The orchestrator's choices, within those decisions:

- **Free memory is what `memory_pressure` reports as free on macOS**
  (the figure the 2026-12-06 rule uses); elsewhere `os.freemem()` over
  `os.totalmem()`. The runner reads it before each start, so other
  sessions' jobs count.
- **A second run in the same checkout waits for the lock**, printing
  who holds it every 10 s, rather than refusing. A lock whose process
  has gone is taken over.
- **`--jobs=N` and `KINETIC_SCENARIO_JOBS` stay, as the cap** (default
  4); `--jobs=1` is still the serial path.
- **The old manual rules hold until the item replacing them lands**:
  subagents and the orchestrator keep `KINETIC_SCENARIO_JOBS=1` and
  `pytest -n 1` until items 2 and 3 are ticked.
- **Version.** Faster `kinetic check` on macOS and test tooling, plus
  one new testing-library option (`openGame`'s `timeScale`, item 7),
  no format change: the phase closes as the minor 1.17.0 (planned as
  the patch 1.16.1 until item 7 made the option public);
  `schemaVersion` stays 1.

1. The WebKit close timer. `launchWebKit`'s `browser.close` in
   `player/scripts/webkit/puppet.mjs` clears its 3 s timeout once the
   driver has exited (or `unref()`s it), so a Node process exits as
   soon as its work is done. Tests: a process that launches WebKit,
   opens the demo and calls `closeBrowser` exits within 0.5 s of it;
   `kinetic check` on the demo on WebKit, timed before and after in the
   evidence note; `creator` and `checkgame` scenario files on WebKit.
2. pytest's browser set. A `browser` marker registered for the repo's
   pytest config and set with `pytestmark` in every module that starts
   a browser (`check_folder`, `run_kinetic("check")`, the wheel,
   app-host and publish-demo tests that walk a folder). A guard test
   fails, naming the module, on any test module that calls
   `check_folder` or runs `check` without the marker. One script,
   `tools/run_pytest.py` (`--version` like the other tools), checks for
   more than 20% free memory (waiting and saying so when there is
   less), creates `.tmp/chrome-tmp` and sets `MAC_CHROMIUM_TMPDIR` and
   `TMPDIR` to it, runs `-m "not browser" -n auto`, then `-m browser -n
   4`, passing other arguments through, and exits non-zero if either
   half fails. Tests: the guard against a synthetic unmarked module;
   the script's ordering, memory wait and exit status with a fake
   pytest; one real run, its two halves' times in the evidence note.
3. The scenario runner's memory budget. `runAll` in
   `player/scripts/scenarios/run.mjs` starts a unit only while free
   memory minus the unit's figure (800 MB Chrome, 200 MB WebKit, counted
   for every running unit) stays above 20% of the total, and never more
   than the cap (`--jobs` / `KINETIC_SCENARIO_JOBS`, default 4). It
   reads free memory as the orchestrator's choice above says, and holds
   a lock file under `.tmp/` for the run (pid and start time; a dead
   holder's lock taken over). While a unit waits on memory it says so
   every 10 s. The end line reports the most units that ran at once.
   The scheduler is a module the runner imports, so it can be tested
   with a fake memory reading and fake units. Tests: Vitest for the
   scheduler (the floor, the cap, per-engine figures, the lock, a stale
   lock); a full Chrome run at the default cap on a quiet machine, its
   time and peak concurrency in the evidence note.
4. `uilanguages`' fixed waits. Each `sleep` after a viewport change or
   a key press becomes a two-animation-frame settle (the pills are read
   from the page's own log, so their hold is not waited out), and the
   stand-in voice host's `installMs` drops to about 100. All 38
   languages stay on both engines. Tests: `uilanguages` on Chrome and
   WebKit, per-language time before and after in the evidence note.
5. Shorter test media, one canary each. Short synthetic copies built
   with the test fixtures (1-3 s tracks for `audio`'s loop parts and
   the voice and bell timings where checks wait them out; a 2-3 s clip
   for `fileend` with its last frame one frame before the duration; a
   shorter loop range for `videosound`'s sync check). One `audio` loop
   part, one `fileend` container and `videosound/sync` keep the demo's
   real media. Each check still holds sample for sample and frame for
   frame. Tests: `audio`, `fileend` and `videosound` on Chrome and
   WebKit, file times before and after.
6. Story-logic files on Chrome only. A scenario file or part may export
   `engines` (default both); the runner skips a unit whose engines leave
   out the run's engine and counts it as skipped in the totals.
   `branches` (its route-pill layout part keeps both), `playall`,
   `follows`, `shared` and `continueroute` export Chrome only;
   `machost` exports WebKit only in place of its early return.
   docs/verify-player.md's scenario table says which engines each file
   runs on. Tests: Vitest for the runner's filter; `--webkit` on those
   files reports them skipped and still runs the route-pill part.
7. A test-only time scale. A flag set before the first document, as
   `player/scripts/testing/testaudio.mjs` sets the sound flag, scales
   the player's auto-forward holds, the Play all countdown and the 20 s
   voice wait; with no flag the player uses its real constants. Both
   launchers can set it (`launchBrowser`, a scenario's `open`).
   `spoken/lateLine`, `resume/autoForward`, `playall`'s countdown
   sessions and `branches`' Play all reloads use it; one `playall`
   countdown session runs at real time as the canary. Tests: Vitest
   pins each real constant and that the scale applies only with the
   flag; the files above on Chrome and WebKit, times before and after.
8. The full run as one command. The runner takes both engines in one
   queue (`--engine all`), each unit counted at its own engine's figure,
   so one engine's tail overlaps the other's start. One command,
   `npm run verify:full` from `player/`, builds once, runs that queue,
   then `tools/run_pytest.py`, then `package-proof`, and prints each
   stage's time and an overall pass or fail. Tests: Vitest for the
   mixed queue; `verify:full -- smoke` (a filter passed through)
   end to end.
9. The timing trial. One `npm run verify:full` on a quiet machine (no
   other browser jobs, memory over 20% free), with each stage's time,
   peak concurrency and the load in the evidence note. Over 15 minutes:
   several pages sharing one Chrome (a context per session, sessions
   that reopen a kept profile keeping their own browser) and up to 6
   WebKit units at a time become items 9b and 9c. A timing check that
   fails only under the budget's concurrency becomes an item too.
9b. Up to 6 units when the extra ones are WebKit (lead from item 9: the
    trial took 22 min 32 s, its scenario stage 909 s, cap-bound: 3,459 s
    of unit time over 4 slots, free memory never under 40%). The cap
    stays 4 for Chrome units; a WebKit unit may start while fewer than 6
    units run in all, memory allowing. `--jobs` / `KINETIC_SCENARIO_JOBS`
    keeps setting the Chrome cap, `--webkit-jobs` (default 6) the other;
    `--jobs=1` stays serial for both. Tests: Vitest for the two caps; a
    WebKit-only and an `--engine all` run of the timing-heavy files
    (`audio`, `videosound`, `fileend`, `spoken`, `reading`, `screens`) at
    the new caps; a timing check that fails only there is reported, and
    the WebKit cap comes down rather than a check being loosened.
8b. Engine-only parts in a mixed run (lead from item 9b). The parent of
    an `--engine all` run builds each file's units with `KINETIC_ENGINE`
    unset, so parts a file adds only `onWebKit` (`audio`'s and
    `videosound`'s key-rule parts, three each) are never queued for
    WebKit, and nothing says so. Declare such parts with `runsOn` and
    the engine instead of a conditional spread, and make the runner
    refuse (exit 2, naming the file) a `parts` list whose length
    differs between engines, so the shape cannot come back. Tests:
    Vitest for the refusal; `--engine all audio videosound` runs the
    six WebKit key-rule units; `--webkit audio videosound` as before.
9c. pytest's tests without browsers alongside the scenarios (lead from
    item 9: pytest ran 422 s after the scenario stage). `verify:full`
    starts `run_pytest.py`'s first half, at `-n 2`, when the scenario
    stage starts, and its browser half once the scenarios have finished;
    the stage table gives each half's time and the overall wall time.
    `run_pytest.py` gains a way to run one half (e.g. `--half
    rest|browser`, `-n` passing through). Tests: the script's and
    verify-full's tests with fakes; `verify:full -- smoke` end to end.
9c2. `--help` and unknown options (lead from item 9c). `npm run
    verify:full -- --help` started a full run: `run.mjs` takes an
    unknown `--` option as nothing. Both `verify-full.mjs` and `run.mjs`
    print their usage for `--help` and `-h` (exit 0, nothing run) and
    refuse an option they do not know (exit 2, naming it, before any
    build, lock or browser). Tests: Vitest for both parsers; the two
    commands with `--help` and with a made-up option.
9d. Several pages in one Chrome (item 9's planned lead). A scenario
    session opens a new incognito context in a browser the unit already
    has, in place of a new Chrome, except sessions that reopen a kept
    profile (`resume`, `progress`, the reload checks), which keep a
    browser of their own; `uilanguages` closes each language's sessions
    when the language is done. Tests: the files whose sessions change,
    on Chrome; their unit times before and after; a crashed context
    fails only its own session.
9e. A second timing trial, as item 9, after 9b-9d. Over 15 minutes:
    each stage's remaining tail is named in the evidence note and the
    phase closes with the time it reached; the user hears it at the stop
    before the closer.
9f. `checkgame`'s media-progress check under load (lead from item 9e).
    In the trial its "while the media check runs, a progress line on
    stderr says how many files are checked" check saw no line on WebKit;
    alone it passes. `check-game.mjs` prints media progress from a
    `setInterval` that only prints once `onProgress` has reported, and
    clears it when the check ends, so a check that ends before a tick
    finds progress prints nothing. Find whether the line can be missed
    by a real user's run too (a short check, a long interval) and fix
    the cause in the tool or the check, not by loosening it. Tests: the
    check under load (WebKit `checkgame` beside other WebKit units at
    the default caps) several times.
10. Docs. AGENTS.md's "Test speed" section and Commands figures: the
    budget replaces the fixed job rules, `tools/run_pytest.py` and
    `verify:full` are the commands, the measured times replace "about
    45 s" and "about 2 minutes". docs/verify-player.md: the budget, the
    lock, `engines`, the time scale and the canaries. docs/perf.md if it
    names job counts. The CHANGELOG's bullet for the faster `kinetic
    check` on macOS.
11. Phase-closer: full suites through `npm run verify:full`; VERSION
    1.17.0, the CHANGELOG dated, tag v1.17.0, `main` fast-forwarded,
    the wheel attached to the GitHub release, the Pages demo
    republished.

Sequencing: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 6b -> 7 -> 7b -> 8 -> 9 -> 9b -> 8b ->
9c -> 9c2 -> 9d -> 9e -> 9f -> 10 -> 11, serial. Item 1 first because it shortens every later run; item 8 needs
items 2, 3 and 6; item 9 needs every item before it.

## Phase 63: Chapters as bookmarks, storyline interludes, choices that go back, auto-voice (2026-12-08, converting agents)

Two converting agents reported on Kinetic 1.16.0 (2026-12-07, kept in
their own workspaces). The first tried 1.16.0 on a 258,913-item game
joined from separately converted episodes and found its earlier
requests met. It asked for:

- Chapters that start after a choice. Two of its episode headings lie
  inside routes: one episode opens with a decision whose two routes
  both cross into it, each at its own item, and another's heading lies
  in one route only. `kinetic validate` refuses both (`must lie on the
  main line`), and the nearest main-line items are the end of the
  previous episode and a line partway into the next.
- Matching ids between two manifests with no converter run (`kinetic
  ids match OLD NEW`). A game made of parts keeps its ids in its own
  ledger across several conversions and hand edits, so `kinetic
  extract --previous` does not serve it, nor an author whose build
  ledger was lost.
- A changelog note: a route ending on a `carries: false` card then
  joining a text line shows the last picture in the route before the
  card, not the picture from before the decision. That is the wanted
  behaviour; the docs should say so.

The second converted a 29,471-item game and found four of its seven
round-two requests met. It asked for:

- "Which path to follow first" menus in two more shapes. In each
  storyline's closing chain, the arm going on to another storyline
  plays a short "time passes" scene (a sound, a picture, two blank
  lines) before its `jump`, the same scene in every chain, played once
  between the first storyline and the second. And one storyline holds
  a menu whose choices all end at that storyline's chain. Both menus
  stay linear (`choice N rejoins content read at ...`), and nothing
  says the follow-first shape was tried.
- A report of the near miss: which condition failed when a menu looks
  like a follow-first menu but is not proven one.
- `follows` through nesting the walk establishes. A variable is set at
  a menu and at a second menu reached from one of its choices by
  `jump`, every way setting it, and the chain on it becomes a words
  decision with an invented "Otherwise" route. Phase 61 item 11
  follows nesting written in a choice's block only, though the walk
  already lays the second menu inside the first one's route.
- Route pictures trimmed to their visible pixels. A screen's
  `imagebutton` pictures are full-screen canvases, transparent but for
  one figure each, and with `focus_mask True` only that figure is the
  button. Fitted whole into a choice row, each figure shows small and
  off to one side.
- A nested menu's choice that jumps back to an enclosing decision's
  label, as a way back to that decision's choice screen. Each route of
  a screen choice opens with a confirmation menu: one choice goes on,
  the other jumps back to the label holding the screen. The menus stay
  linear, and the way back is lost.

The user's decisions (2026-12-08):

- **Scope.** Every request above, plus docs/future.md's "Ren'Py
  auto-voice files". The title and About screens stay in
  docs/future.md for a phase of their own.
- **Auto-voice on by default, every language.** When a game sets a
  literal `config.auto_voice` pattern, each line with no `voice`
  statement of its own whose file exists gets that file as its voice
  line; a replacement under `tl/<language>/` goes into that language
  file's `voice` table. `--no-auto-voice` turns it off.
- **A chapter is an author's bookmark.** `start` may be any item, on
  the main line, in a route or in a shared span, and labels may repeat
  (one chapter per route for an episode opening after a choice). The
  main-line and story-order rules go. The branch map draws each heading
  at its item, on the line that item is on. With Spoilers off a
  chapter is clickable when its start is seen, or when its start is
  what reading shows next after something the reader has seen (a
  chapter added past the old end of a game the reader finished). With
  Spoilers on every chapter is clickable, and a jump onto unseen
  content opens the routes around it as `u` does. The Esc screen keeps
  its chapter line: the last chapter whose start is at or before the
  item on screen in story order.
- **A scene between storylines is a between-only shared span.** The
  scene is laid out once as a shared span of the follow-first menu's
  pure choice, every storyline route's `then` names it, and `between:
  true` makes the player play it only while another route of the
  decision is unplayed this pass. After the last storyline it is
  skipped and the story goes on at the join. A player at 1.16.0 or
  1.17.0 ignores the flag and plays the scene after the last storyline
  too.
- **A choice that goes back: `returnTo` on a route.** It names an
  enclosing decision: when the route ends, the reader leaves the nested
  decision and the routes holding it, and the enclosing decision's
  choice screen is offered again, as at a `"return"` route's end. Play
  all routes never picks such a route (it holds only the choice's own
  line, and taken first as the shortest it would cut off the route's
  other path), and `u` and the end card do not count it as unseen. The
  converter also gives it `result: "return"`, so an older player offers
  the nested choice again.

The orchestrator's choices, within those decisions:

- **`between` lies on a pure choice's span only.** The validator
  refuses it on a decision with a continuing route, where "another
  route unplayed" already sends the reader back to the choice, and
  warns when the decision has one route (the span would never play).
  The converter takes the shape only when every chain's scene is the
  same, item for item; scenes that differ are a near miss.
- **A `returnTo` route's `result` is `"return"`**, so the fallback is
  fixed by the format, not left to each converter. `returnTo` names a
  decision whose route or shared span holds the route's decision, at
  any depth.
- **`kinetic ids match OLD NEW [--map FILE] [--out DIR]`** only reads
  both folders. With neither option it prints the counts matched, new
  and dropped, as `--previous` does. `--map FILE` writes, per kind,
  each NEW id to the id it takes. `--out DIR` writes a copy of NEW with
  the ids applied (its manifest, `manifest.js`, language files and
  build ledger rewritten; media hard-linked on the same volume, else
  copied). OLD's build ledger, when present, gives its retired ids.
- **Every route picture is trimmed** to the box of its pixels with any
  opacity, whatever the screen's `focus_mask`: the visible part is what
  the reader sees in either case. A picture with no transparent margin
  is shipped as before. The crop is part of the media request, so the
  ledger records it and `rebuild` reproduces it.
- **An explicit `voice` statement wins over auto-voice**, as in Ren'Py.
  A pattern that is not a literal string (a function, a computed name)
  is reported and unused; a line whose file is missing gets none, and
  the summary and ledger count matched and missing per language.
- **Hand-added chapters carry over a re-conversion wherever their first
  item matched** (`previous_ids.py` drops its main-line condition).
- **Version.** New optional manifest fields: the phase closes as the
  minor 1.18.0; `schemaVersion` stays 1.

1. Chapters as bookmarks (the first agent's chapter request). Format,
   schema and validator: `start` may be any item; ids stay unique and
   apart from item and decision ids; labels may repeat; the order rule
   goes. The player: `resolveChapters` keeps any chapter whose start
   resolves; the map model draws a heading at its item on that item's
   line (a route's, a span's); the click rule and Spoilers as decided;
   the Esc screen's line by story order. `kinetic report`, `routes` and
   `export` list chapters in routes; `previous_ids.py` as above. Tests:
   validator rules; map model tests for a heading on a route and two
   with one label; a `branchmap` scenario part on Chrome and WebKit (a
   heading in a route, clickable once seen, a chapter past the old end
   clickable with its previous item seen, an unreached one inert with
   Spoilers off and a jump with Spoilers on, the Esc line inside a
   route); the resume matrix row.
1b. A Spoilers jump into an unreached decision's route (lead from item
    1). A chapter click with Spoilers on can land inside a route whose
    decision's `after` item is unseen: the route is marked played, but
    the decision's node on the branch map stays "?" and inert. Once the
    reader stands inside a decision's route, the map shows that decision
    (and every decision enclosing it) as reached, with the route
    entered, whatever path led there. Tests: map model tests; the
    `branchmap` part `chapterRoutes` extended on Chrome and WebKit.
1c. `u` after a landing inside an unread decision's route (lead from
    item 1b). Item 1b's reach rule (a decision is reached when its
    `after` item is seen, a route of it entered, or a decision nested
    in it reached) is the map's and `showChoice`'s, but `u`
    (`reachableUnseen` in player/src/machine/machine.ts) still needs
    every enclosing decision's `after` item seen, so after a chapter
    jump into an unread decision's route `u` never lands in its other
    routes. Use the one rule in `u` and the end card's count, unless a
    case shows the old rule is right there (then document why). Also
    the duplicated line in `choose()`'s doc comment. Tests: machine
    unit tests; the reach generator if it covers `u`.
2. `kinetic ids match` (the first agent's id request). A `kinetic`
   subcommand over `previous_ids.match` and `IdMap`, shaped as above.
   Tests: two folders with a line added, a route renamed by hand and a
   chapter added by hand, matched as `--previous` would; `--map` and
   `--out` output; OLD's retired ids kept unused; OLD and NEW left
   unchanged; `--version` and `--help`.
3. Between-only spans (the follow-first request, the format and
   player's part). `between` (boolean, default false) on a shared span
   of a pure choice. When a route whose `then` names it ends and every
   other route of the decision has played this pass, the span is
   skipped and the route's own end acts (the choice closes and the
   story goes on past the region); otherwise the span plays, then the
   choice is offered again. Format, schema, validator,
   `folder_model.py`, player (machine, Play all routes, the wheel, `u`,
   the end card, saved state and a reload inside the span), the branch
   map, `routes`, `export`, `report`. Tests: machine unit tests with
   Play all routes on and off; the reach generator; a `playall` or
   `shared` scenario part on Chrome; the resume matrix row.
3b. A between span's end, and the wheel after the pass (leads from
    item 3). The branch map and `kinetic routes` count and draw a
    between span's end as an ending, though it never ends the story:
    draw it as going back to its choice, as a route's return is drawn,
    and leave it out of the endings count (map model, `routes`,
    `fixtures/route-shapes.json`). And once every route has played, a
    jump into an earlier route then a wheel notch forward from that
    route's end walks into the scene where Space would skip it: make
    the walk agree with reading on, keeping the round-trip guarantee.
    Tests: map model and routes tests; between.test.ts cases for the
    walk; the reach generator.
4. Near-miss reports for follow-first menus (the second agent's report
   request). When a menu matches the first conditions of the shape (a
   decision whose choices each jump to their own label, and at least
   one chain testing a variable those choices set) but fails a later
   one, its `branchDetection` note and the ledger's `followFirst`
   section name the failed condition and where (`not a 'which path to
   follow first' menu: <condition> at <file:line>`), and `kinetic
   report` lists the near misses. Tests: extract tests, one per
   condition, each naming it.
5. Follow-first menus with a scene between storylines (the follow-first
   request, the converter's part). A chain arm going on to another
   storyline may show content before its `jump` when every such arm in
   every chain shows the same content; that content becomes item 3's
   between-only span, laid out once after the last route. Tests:
   extract tests with two and three storylines and a between scene; a
   scene differing between chains reported as a near miss; a scenario
   walk with Play all routes off and on seeing the scene once and the
   join once.
6. Follow-first menus whose storyline holds a menu ending at the chain
   (the follow-first request). A storyline may hold a menu or `if`
   fork whose every way meets at the storyline's chain; it stays a
   decision inside its route, as other nested menus do. docs/extracting.md
   drops it from the unproven shapes. And (lead from item 5) when
   `_lay_out_between` does not find the between scene straight after
   the menu's close, the menu is reported as a near miss rather than
   leaving the scene as join content in silence. Tests: extract tests
   of a nested menu and a nested chain each meeting at the chain; a
   nested menu with one way leaving the storyline stays a near miss;
   the scene not found, reported.
6b. Notes for a storyline's test of the reading order, and a nested
    join past a between scene (leads from item 6). An `if` inside a
    storyline testing the follow-first menu's own variable tests the
    order the reader takes the storylines in, which Kinetic does not
    track; it becomes a words decision whose `branchDetection` note says
    the menu "is no decision before it", wrong next to a follow-first
    menu. Say what it is (a test of the reading order a 'which path to
    follow first' menu sets, kept as a words decision) and add the shape
    to docs/future.md's cosmetic gaps. And a nested decision's note
    names the between scene's first line as where it reaches the join:
    name the storyline's chain, as label flow reads it. Tests: extract
    tests asserting both notes.
7. `follows` through nesting the walk establishes (the nested-variable
   request). A menu reached by `jump` from a choice of another menu, and
   laid by the walk inside that choice's route, counts as nested for
   Phase 61 item 11's rule: the chain becomes a following decision with
   `when` paths through it, and gets no "Otherwise" route when every
   way sets the variable to a value an arm tests. Tests: extract tests
   of the shape, every way setting the variable and one way not.
8. Routes that go back (the go-back request, the format and player's
   part). `returnTo` on a route, as decided. Format, schema, validator
   (it names an enclosing decision, the route's `result` is
   `"return"`), `folder_model.py`, player (the machine, Play all routes
   never picking it, `u`, the end card, the wheel, saved state, a
   reload on the re-offered screen), the branch map (the route drawn
   going back to its decision), `routes`, `export`, `report`. Tests:
   machine unit tests (a confirmation menu inside each route of an
   outer choice, "Go on" and "Choose again", one and two levels deep);
   the reach generator; a `branches` scenario part on Chrome and WebKit
   picking "Choose again" then another route; the resume matrix row.
8b. Two older pass-record bugs (leads from item 8). Nested decisions'
    played-this-pass records are not reset when an enclosing route is
    entered again, so a second reading of the enclosing route treats its
    nested decisions as already played this pass. And under Play all
    routes, a manual pick at a decision whose routes have all played
    this pass lets an ending route's or shared span's end resolve
    where the wheel's walk stops, so reading and the walk disagree.
    Reproduce each with a failing machine test first; fix it so
    reading, Play all and the wheel agree, keeping the round-trip
    guarantee. Tests: machine unit tests; the reach generator.
8c. Pass records after `u` and span jumps; between spans whose close
    passes their holder (leads from item 8b). A chapter jump
    (`enterAt`) keeps only the pass records of decisions before the
    landing, but `jumpToUnseen` and the branch map's span jump
    (`enterSpan`, through `enterRoutesAround`) do not, so a `u` landing
    may leave later decisions' records stale. And a broader check that
    reading's press lands where the wheel's forward step goes found, with
    Play all routes off, three generated manifests with between-only
    spans at pure choices whose close passes the end of the route
    holding them. Reproduce each with a failing machine test; fix it, or
    document why the behaviour is right. Keep the broader check in the
    reach generator, with any disagreement the docs allow (a span's end
    going back to the choices it left) stated as an exception. Tests:
    machine tests; the reach generator.
9. Choices that jump back to an enclosing decision (the go-back
   request, the converter's part). A nested menu's choice that jumps to
   the label holding an enclosing decision (a menu, or a `call screen`
   choice) becomes a route with `returnTo` that decision; the menu it
   sits in becomes a decision where it was linear. Tests: extract tests
   for a menu and a screen choice, and a jump back two levels.
10. Trimmed route pictures (the picture request). The converter crops
    each route picture to its visible pixels when shipping it, through
    the media request, so the ledger, `rebuild` and the media check
    agree. Tests: a synthetic screen choice with full-canvas button
    pictures, each shipped trimmed; a picture with no margin unchanged;
    a `rebuild` round trip.
10b. A `trim` case in the media self-test (lead from item 10). `kinetic
    setup`'s golden-hash self-test (`converter/media-tools.json`
    `selftest`) has no case for item 10's `trim` step, so a platform
    whose Pillow writes other bytes for it would ship other hashes
    unnoticed. Add a case that trims a small generated full-canvas
    picture; the orchestrator records its golden with `--repin CASE`
    while every other case matches, and lists it in the evidence note.
    If the bytes differ by platform, that is the user's call
    (`selftest.cpuDependent`). Tests: the self-test tests; `kinetic
    setup` passing.
11. Ren'Py auto-voice files (docs/future.md). The converter reads a
    literal `config.auto_voice` pattern, fills it with each line's
    translation identifier (Phase 56), and ships the files found as
    item `audio.voice` tracks, and `tl/<language>/` replacements as
    that language file's `voice`, as decided; `--no-auto-voice` turns it
    off; the summary, ledger and `kinetic report` count matched and
    missing per language. Tests: extract tests with a pattern, an
    explicit `voice` statement winning, a missing file, a `tl/`
    replacement, a computed pattern reported, and `--no-auto-voice`.
12. Fixtures and docs. `fixtures/renpy_demo` gains a follow-first menu
    with a between scene and a nested menu ending at its chain, a
    confirmation menu that goes back, a screen choice whose button
    pictures are full-screen canvases (trimmed), and auto-voice files;
    `fixtures/demo` gains a chapter inside a route, a between-only span
    and a `returnTo` route. docs/content-format.md says that a route
    ending on a `carries: false` card shows the route's own last picture
    before the card at the join, not the picture from before the
    decision, and the CHANGELOG says so. CREATE.md, docs/extracting.md
    and docs/player.md cover the rest; package-proof.
12b. A route that shows its choice again shows it as first offered (the
    user, at the pre-closer demo: "Choose again" left the red door's
    picture under the doors). At the end of a `"return"` route, with or
    without `returnTo`, the choice it offers again (its own, or the one
    `returnTo` names) is drawn as when the reader first came to it, over
    that decision's `after` item, as the wheel's walked-to choice screen
    draws it, not over the route's last item. The re-offers after an
    `"ending"` route, a `"continue"` route under Play all routes and a
    between span stay as they are. The wheel's round trip, a save and
    reload on the re-offer, Play all's countdown and the branch map's
    reading place keep working; docs/content-format.md (the `result` and
    `returnTo` rules, rule 36), docs/player.md and the CHANGELOG say so.
    Tests: machine unit tests for both kinds of route, the reach
    generator's round trip, the `branches` go-back part and the resume
    rows on both engines.
12c. A `"return"` shared span shows its choice again as first offered
    (lead from item 12b, which covered routes only). At the end of a
    shared span whose `result` is `"return"`, the choice offered again
    is drawn over the decision's `after` item, as item 12b draws it
    after a `"return"` route; the wheel, saves, Play all and the trace
    as there. Docs and tests as item 12b's.
12d. Pictures on choice rows, large (the user, at the pre-closer demo).
    In place of the small frame Phase 61 item 7 gives each pictured row:
    when the choice's pictures are landscape, each row's picture is as
    tall as the window allows with every row still fitting, with
    tasteful room around, its label beside it as now; when they are
    portrait, the pictures stand side by side, each as wide as the
    window allows with all of them fitting, each route's label under its
    picture. The rows keep the look of a plain choice (number badge,
    seen mark, focus, keys, the return row, the Play all countdown). A
    choice whose pictures mix orientations, a pictured choice with
    plain rows, many routes, long labels, a narrow or short window and
    a picture that fails to load each get a sensible layout, recorded in
    the evidence note. docs/player.md, docs/content-format.md (`picture`)
    and the CHANGELOG. Tests: render unit tests and the `choices`-area
    scenario parts on Chrome and WebKit, with screenshots looked at.
12e. The branch map draws the real routing back to a choice (the user, at
    the pre-closer demo, after three mockups). Today a route that goes
    back to a choice is a dashed line running forward into its
    decision's join dot, which reads as going on. Instead, every way
    back to a choice is a line back to that choice, in one return colour
    (a soft blue), over the top: it climbs from where it leaves, runs
    left in a lane above the routes and lands on the top of the choice's
    node with an arrowhead. That covers a `"return"` route (back to its
    own choice), a route with `returnTo` (back to the named choice), a
    `"return"` shared span, and a between span: from the end of each
    route that goes on to one, the line forks, the story's colour going
    on to what follows the decision and the return colour climbing
    through the scene's box, drawn on that blue line, to the choice. An
    `"ending"` route keeps its end mark. Lanes: returns to the same
    choice that leave from one span share a lane and merge; a return
    nested inside another (a shorter span) rides a lower lane, so return
    lines never cross each other; where one crosses a forward line, the
    forward line keeps a small gap over it (a hop). The old forward
    dashed line into the join dot goes. Hover, for everything: a route's
    pill lights its whole path (its line, the choices nested in it, any
    shared scene and the scene's way back to the arrowhead, both ways on
    from a fork) and dims the rest; a choice's node lights all its
    routes; a shared scene's box lights its path; keyboard focus on them
    does the same. Unreached and unseen parts fade as now; Spoilers as
    now. `perf:map` stays within budget. docs/player.md, "The branch
    map", says how to read the lines; the CHANGELOG. Tests: mapmodel
    unit tests for each kind of return, lane levels and hops; the
    `branchmap` scenario on Chrome and WebKit, with screenshots looked
    at; fixtures/demo's doors gain a third door that goes straight back
    to the question, if the format allows it beside the between span
    (else the evidence note says why and unit tests show the second
    lane level).
12f. Forks peel off their lines (the user, after mockups, from item 12e).
    Where a route's way back leaves the route's own line (a between
    span's fork, and wherever a way back starts mid-line), it leaves on
    a short curve, as a route leaves a choice, not as a straight climb
    through the line; forks going to the same choice merge once, above
    the lines; a climb that passes another route's line keeps the gap
    (a hop), so a fork never reads as a crossing. No new symbol: dots
    keep their meaning, which docs/player.md now states. Also look into
    the Full size view once drawing only the "you are here" marker after
    the map opened at the aftermath (seen once, not reproduced).
    Tests: mapmodel unit tests for the fork shape and merge; the
    `branchmap` scenario on Chrome and WebKit, screenshots looked at.
12g. Join dots only where lines meet; hover lights to the next turn (the
    user, at the pre-closer demo). A join dot (where the story carries on
    after a choice, its `continueAt`) is drawn only where two or more
    lines arrive; where only one does (the demo's "Go on" and "1a",
    whose sibling routes go back), the line runs straight on, with no
    dot, and its stretch counts merge into one. Hovering a route's pill
    (or focusing it) lights on past the end of its choice until the
    reader's path can next change: the next choice's node, an ending's
    end mark or a way back's arrowhead, every line on the way included
    (both ways out of a fork, through joins where lines meet, and on
    across a band cut onto the next band). A choice's node and a shared
    scene's box light the same way for their routes. docs/player.md
    (the marks and the hover) and the CHANGELOG. Tests: mapmodel unit
    tests (single-line joins, merged counts, `litPath` stopping points
    and band cuts); the `branchmap` scenario on Chrome and WebKit.
12h. No break where a join dot went; highlighting keeps every shape (the
    user, at the pre-closer demo, after item 12g). Where item 12g
    dropped a join dot, the line still showed a short piece in the join
    line's style between the two stretches, which read as a gap: the
    merged stretch is now one continuous line in its stretches' own
    style, with no piece or gap where the dot was (two stretches seen
    differently join without a visible seam beyond their own styles).
    Hover and focus highlighting changes brightness and colour only:
    every lit line keeps its dash or dot pattern and width, every pill,
    node and box keeps its outline (dashed or solid), fill and size, the
    hovered element included. Tests: mapmodel or render unit tests for
    the merged stretch's pieces; the `branchmap` scenario on Chrome and
    WebKit compares each lit element's shape attributes with its unlit
    original.
12i. Hover over lines (the user, at the pre-closer demo). Hovering a
    line on the branch map (a route's stretch, a join or connector line,
    a fork, a blue way back or its lane, a shared scene's line) lights
    every route whose own highlight (item 12g's `litPath` from its pill)
    includes that line, as if those pills were hovered together, so the
    choices that lead to a path show at a glance, even for a line alone
    on a row of its own; the line's hover text names those routes (each
    route's label and its choice's prompt, cut short). A line no route's
    highlight reaches (the story line before any choice) lights nothing.
    Lines get a wider invisible hit area so a thin line is easy to hover;
    pills, nodes and boxes keep winning over a line under them. Shapes
    unchanged when lit (item 12h). Touch does not light. docs/player.md
    and the CHANGELOG. Tests: unit tests for the line-to-routes lookup;
    the `branchmap` scenario on Chrome and WebKit hovering a lone line,
    a shared lane and a main-line stretch.
13. Phase-closer: full suites through `npm run verify:full`; VERSION
    1.18.0, the CHANGELOG dated, tag v1.18.0, `main` fast-forwarded, the
    wheel attached to the GitHub release, the Pages demo republished.

Sequencing: 1 -> 1b -> 1c -> 2 -> 3 -> 3b -> 4 -> 5 -> 6 -> 6b -> 7 -> 7b -> 8 -> 8b -> 8c
-> 9 -> 10 -> 10b -> 11 -> 12 -> 12b -> 12c -> 12d -> 12e -> 12f -> 12g -> 12h -> 12i -> 13, serial. Item 5 needs items 3 and 4; item 9 needs item 8.

## Phase 64: Joins past cues, go-back routes checked, layered pictures, text boxes (2026-12-08, converting agents and the user)

Two converting agents reported on Kinetic 1.18.0 (2026-12-08, kept in
their own workspaces). The first converted a 29,476-item game and found
three of its four round-three requests met. It asked for:

- A 'which path to follow first' join that opens with a sound. The
  docs ask that each chain's join lead to a line, a picture or a video,
  but `follow_first.py` requires the join's first statement to be one,
  so a join opening with `play sound` then a picture is a near miss
  (`the join shows no line, picture or video`). With cues passed over,
  the agent's diagnostic run converted the menu as intended.
- A join that opens with a decision: the join label's first statement
  is an `if` chain, itself a `follows` decision, whose every arm jumps
  to content. The pure choice should close into that decision.
- Play all routes playing routes that go back (`returnTo`). A
  confirmation menu's "choose again" route holds only its choice's own
  text as a line; Play all never takes it, so that line is never shown,
  and `kinetic check` leaves such routes out of its span and
  never-shown totals, so a walk reports every item shown.
- A WebKit driver key timeout late in a full walk (26,735 steps), where
  a restart with `--start-at` went on: a retry, or a message saying the
  walk can resume.

The second tried 1.18.0 on copies of a 258,913-item game and asked for
a docs note on what `kinetic ids match` does when a build renames ids
wholesale.

The user's decisions (2026-12-08):

- **Scope.** Every request above, plus from docs/future.md: composed
  pictures (sprites shown over a background, and `layeredimage`),
  creator-defined statements, and the cosmetic gaps of speakers built
  by the game's Python, `nvl` mode, `show text` and custom text tags.
- **Filler go-back routes stay out of reading; `check` covers every
  go-back route.** A go-back route whose only item is its choice's own
  text, which the converter writes when the choice's block shows
  nothing, is filler: Play all routes never takes it and `u` and the
  end card leave it alone, as in 1.18.0. A go-back route with content
  of its own counts as any route does. `kinetic check` reaches every
  go-back route, filler or not, and counts its items.
- **Filler is marked, not guessed.** The converter marks a filler
  route with a new optional route field. A route with `returnTo` and no
  mark counts as content, so a 1.18.0 conversion's go-back routes count
  until the game is converted again.
- **The player composes layered pictures.** An image item may carry
  layers drawn over its picture. The converter ships each sprite once,
  trimmed to its visible pixels, and places it; what it cannot place is
  reported. A player older than 1.19.0 shows the picture alone, which
  the user accepts.
- **Lines in the game's own text boxes.** A game's chat screen keeps
  its art: its phone is a layer of the item's picture, and its lines are
  ordinary text items drawn inside a text box the manifest describes
  (an area, bubble pictures per side drawn nine-slice, colour, size,
  and earlier lines of the run kept above). To every other feature they
  are plain lines. The converter reads Ren'Py's `nvl` mode and `show
  text` into boxes itself; a game's own screen is described once by
  the converting agent through a statement hook, which also turns the
  game's own statements into lines.

The orchestrator's choices, within those decisions:

- **`filler: true` lies on a route with `returnTo` only.** The
  validator refuses it elsewhere and warns when a filler route holds
  more than one item. The converter sets it exactly where it wrote the
  choice's text as the route's line.
- **Play all routes takes a go-back route with content once a pass**,
  before its decision's other routes, as the shortest. Going back
  leaves the route that led to the nested decision unplayed this pass,
  so Play all comes back through it and takes the decision's other
  routes; a go-back route taken this pass is not taken again, so the
  walk cannot loop.
- **A join opening with a decision needs no format change.** If the
  format cannot hold a decision straight after a pure choice's close,
  the item records why and the menu stays a near miss with a reason
  that says so.
- **`check` retries a timed-out WebKit key once.** A second timeout
  ends the walk with exit 1 and a line naming the item reached and the
  `--start-at` that resumes from it; `--trace` keeps what it wrote.
- **Layers are `layers` on image items**: a list of `{file, x, y,
  width, height}` in the manifest's `width` and `height` coordinates,
  drawn in order over the item's `file`, and allowed past the edge. A
  video or animation item takes none. Per-language `files` replaces a
  layer by path as it replaces a picture. A layered item is drawn once
  every layer has decoded; a transition dissolves the whole stage; the
  `b` capture paints the stack; the converter's `<id>.thumb.jpg` is
  composited. A sprite the converter cannot place (timed ATL, a
  computed position, a sprite over a video, an animated sprite) is
  left out and reported.
- **Text boxes are a manifest `boxes` table** of named boxes (area in
  stage coordinates, text colour and size, alignment, bubble pictures
  with nine-slice borders and padding for `in` and `out`, whether the
  speaker's name shows, whether the run's earlier lines stay); a text
  item names its `box` and `side`. A run is the consecutive lines of
  one box on the reader's own path, back to a line that starts a new
  run (for `nvl clear`); the newest is at the bottom, the oldest drop
  off the top as space runs out. Text uses the reader's system font. A
  player older than 1.19.0 shows such lines in the usual box.
- **The statement hook is `--statement-hook MODULE:FUNC`**, passed as
  `--decoder` is. It gets each creator-defined statement's name, raw
  text, location and its `tl/<language>/` copy, and returns lines (with
  box and side), picture shows and sounds, or nothing to keep the
  statement reported. The same module may define boxes (overriding the
  built-in `nvl` box, for games whose phone is an `nvl` screen) and a
  table mapping custom text tags to Kinetic tags or to drop with their
  text. The ledger records the hook's name and the hash of its file.
- **Version.** New optional manifest fields: the phase closes as the
  minor 1.19.0; `schemaVersion` stays 1.

1. Joins that open with cues (the first request). `follow_first.py`'s
   join test passes over cues, `stop`, `hide`, `with` and `$` lines to
   the first line, picture or video, as docs/extracting.md says; the
   cues play at the join as they do today after any join. Tests: extract
   tests of a join opening with a sound, a `hide`, a `with` and a `$`
   line, each converted; a join with no shown content before its next
   jump or menu still a near miss.
2. Joins that open with a decision (the second request). A join whose
   first shown statement is a decision (a `follows` chain, a menu)
   whose every arm leads to a line, a picture or a video is accepted;
   the pure choice closes into that decision. As decided, no format
   change; otherwise the reason is recorded and reported. Tests:
   extract tests of a join opening with a `follows` chain and with a
   menu; a scenario walk with Play all routes on and off reaching the
   join's decision once.
3. Filler go-back routes (the go-back request, the format and player's
   part). `filler: true` on a route with `returnTo`, as decided:
   format, schema, validator, `folder_model.py`. In the player a
   go-back route without it counts as content: Play all routes takes it
   once a pass as decided, `u` and the end card count its items; one
   with it is left alone as in 1.18.0. The branch map, `routes`,
   `export` and `report` mark filler. Tests: machine unit tests (a
   confirmation menu in each route of an outer choice, the go-back
   route filler and with content, one and two levels deep, Play all on
   and off, no loop); the reach generator; the `branches` go-back part
   on Chrome and WebKit; the resume matrix row.
4. The converter marks filler (lead from item 3's format). A route
   going back whose content is its choice's text as its line gets
   `filler: true`; one whose block shows content before its jump does
   not. `--previous` keeps the mark with the route. Tests: extract tests
   of both kinds, for a menu and a screen choice.
5. `check` covers every go-back route (the go-back request, the check's
   part). After the walk, `kinetic check` visits each go-back route the
   walk did not show, picking it at its decision, and counts its items
   in the span and never-shown totals; `goingBackIndexes`' exclusion
   goes, and a go-back route it cannot reach is reported as never shown
   (exit 3). The summary says how many go-back routes it visited.
   `openGame` and the trace agree. Tests: walk tests; a check run on a
   fixture with filler and content go-back routes, every item counted;
   one unreachable, exit 3.
6. A WebKit key timeout in a long walk (the timeout request). As
   decided: one retry, then exit 1 with the item reached and the
   `--start-at` command that resumes. Tests: the driver's key path with
   a stubbed timeout, retried once and then reported; docs (CREATE.md,
   "Testing your game").
6b. Driver timeouts outside key presses (leads from item 6). A trace
    drain empties the page's record array, so a drain that times out
    but runs late loses those records and leaves a gap in `n` that the
    docs say only the player's drops cause: make a drain safe to retry
    (read, then clear what was read) and retry it once as keys are. And
    a media check that fails after a driver stop prints a bare `WebKit
    driver: eval timed out` with no `media check:` prefix: say what
    failed. Tests: unit tests with a stubbed driver; the `checkgame`
    timeout parts on WebKit.
7. `ids match` across renamed ids (the second agent's suggestion).
   docs/extracting.md, "Re-converting: stable ids", says what `kinetic
   ids match` does when NEW renames every id: what it matches by, what
   it cannot match, and how the counts read. Tests: a NEW folder with
   every item, decision, route and chapter id renamed, matched back to
   OLD's ids; one with the text changed as well, counted as new.
7b. Moved content keeps its ids (leads from item 7). Matching follows
    story order, so a build that moves a stretch (parts assembled in
    another order) loses the moved stretch's ids though its words are
    unchanged. After the ordered match, match the items still unmatched
    on both sides whose type, speaker, text and picture are unique on
    each side, then decisions, routes, spans and chapters through them
    as today; `--previous` gains it too. And the module docstring and
    docs/extracting.md's `--previous` text say a reworded item needs
    "the same text or the same picture", where an item with no picture
    or no text keeps its id on type and speaker alone: say so. Tests:
    the moved-stretch test of item 7 now matched; a moved item whose
    words repeat elsewhere left new; `--previous` with a moved scene.
8. Layered pictures (the format and player's part). `layers` on image
   items, as decided: format, schema, validator (files exist, numbers
   positive, not on video or animation), `folder_model.py`, the player
   (the stage box under the fit math, preloading every layer, the
   whole-stage dissolve, the `b` capture, per-language `files`, choice
   pictures and the branch map unchanged), `check`'s media check,
   `report`'s unreferenced files, `export`, `upgrade`, the media ledger.
   docs/content-format.md and docs/player.md. Tests: validator tests;
   render unit tests; a `presentation` scenario part on Chrome and
   WebKit (a sprite over a background, a sprite's change dissolving, a
   reload, a bookmark capture), screenshots looked at; `perf` within
   budget.
9. Sprites and `layeredimage` as layers (the converter's part). Today
   a sprite replaces the picture (3,028 shows in 30 corpus games, from
   the 2026-11-27 survey) and `layeredimage` is not read (Phase 60
   item 9n). `show` of a sprite over a scene becomes a layer of each
   item while it shows: placement from the built-in positions
   (`left`, `right`, `center`, `truecenter` and the rest), literal
   `xalign`, `yalign`, `xpos`, `ypos`, anchors, `align`, `pos` and
   `zoom` in an `at` transform or an ATL block with no timing,
   `behind` and `zorder`;
   `hide` and `scene` remove it. A `layeredimage` becomes its chosen
   layers (`always`, groups, attributes, `if_any`, and conditions on
   values the converter knows where it shows). Sprites ship trimmed to
   their visible pixels with the offset kept, through the media request
   (Phase 63's `trim` step), so `rebuild` reproduces them; the item
   thumbnails, and `kinetic apps`' icon from the first picture (lead
   from item 8), are composited. Anything else is reported, the sprite
   left out. Tests: extract tests per placement form, `layeredimage`
   attributes, a timed ATL reported; a `rebuild` round trip; the
   corpus count before and after in the evidence note (no real archive
   lookup).
9b. `shown_by_play_all` near-linear again (lead from item 9).
    `converter/tests/test_decision_scale.py`'s
    `test_twenty_thousand_decisions_stay_fast` fails: `folder_model.
    shown_by_play_all` takes about 130 s for 20,000 decisions against a
    10 s bound, on the commit before item 9 too; item 3 rewrote that
    port (pass anchors, `way_in`, `return_to_choice`). Find the
    super-linear step and make it near-linear again with the same
    results. Tests: the scale test passing; item 3's Python tests
    unchanged.
10. Text boxes (the format and player's part). The `boxes` table and
    `box` and `side` on text items, as decided: format, schema,
    validator, `folder_model.py`, the player (the line drawn in its
    box, the nine-slice bubbles, the run on the reader's path through
    reading, the wheel, jumps and a reload, the usual text box hidden
    for such a line, skip and auto-forward unchanged, voice unchanged),
    `check`'s overflow warning per box, `export`. docs/content-format.md
    and docs/player.md. Tests: validator tests; render unit tests (run
    building on the path, a new run, overflow); a `presentation`
    scenario part on Chrome and WebKit (a chat run with bubbles both
    sides over a layered phone, the wheel back through it, a reload
    mid-run, a translated run), screenshots looked at.
11. `nvl` mode and `show text` in boxes (the converter's part, from the
    cosmetic gaps). `nvl` characters' lines go into a built-in `nvl`
    box (full screen, with the run kept, a new run at `nvl clear`);
    `show text "..."` becomes a line in a centred box with no run.
    Tests: extract tests of an `nvl` run with a clear and a `show
    text`; a translated `nvl` line.
11b. Box padding, and NVL pages that come back (leads from item 11).
    The `nvl` box's shade covers only its area and its text sits against
    the panel's edge, where Ren'Py's NVL window shades the whole screen
    with its text inset: an optional box `padding` (insets, stage
    pixels) and a way to shade the whole stage behind a box, used by the
    built-in `nvl` box. And Ren'Py shows an NVL page again, with its
    earlier lines, after an ADV line interrupts it, where a band line
    ends the run today: an optional box field letting a run pass over
    band lines (the box hidden while a band line shows, its earlier
    lines back at its next line), set on the `nvl` box. Format, schema,
    validator, player, docs. Tests: boxes.test.ts; extract tests of the
    `nvl` box; a `presentation` part on Chrome and WebKit (an NVL page,
    an ADV line, the page back), screenshots looked at.
12. Creator-defined statements through a hook (docs/future.md; about
    1,000 lines in 2 corpus games are reported today). The
    `--statement-hook` option, as decided, on `kinetic extract`; its
    boxes and lines; the summary and ledger count the statements it
    turned into items and those left reported; docs/extracting.md and
    CREATE.md show a worked hook for a phone chat. Tests: extract tests
    with a fake game's registered statement and a hook (lines in a box
    on both sides, a `tl/` copy translated, a statement the hook
    declines left reported, a hook that raises reported with its
    statement); `--previous` keeping the lines' ids.
12b. Translatable statements' identifiers checked against Ren'Py
    (lead from item 12). Item 12 groups a statement registered
    `translatable=True` with the say line after it and hashes its raw
    line into that group's translation identifier, from memory of
    Ren'Py's source; this changes the identifiers of say lines after
    such statements with or without a hook (and auto-voice lookups by
    them). Check the rule against Ren'Py's own translation code (the
    `renpy/` source bundled with corpus games, read-only) and against a
    corpus game's `tl/` output with translatable statements if one
    exists; fix the converter if it differs, and record what was
    checked. Tests: extract tests pinned to identifiers computed by
    Ren'Py's rule.
12c. `{clear}` paragraphs in monologues (lead from item 12b). Ren'Py
    (7.6.3 and 8.5 parsers) turns a monologue paragraph that is exactly
    `{clear}` into an `nvl clear` statement, which is not translatable,
    so it closes the translation group and is never hashed; the
    converter hashes it as a say paragraph, adding an identifier and
    shifting suffixes. Treat it as Ren'Py does, in identifiers and as
    an `nvl clear` for item 11's `nvl` box. Tests: extract tests of a
    monologue with a `{clear}` paragraph (identifiers by Ren'Py's rule,
    the next NVL line starting a new run).
13. Custom text tags (the cosmetic gaps; 10,375 lines in 13 corpus
    games). The hook module's tag table,
    as decided, applied to every line and choice the converter writes;
    a custom tag with no entry is kept as today (the player leaves out
    the tag and shows its text) and counted per tag name in the summary
    and `kinetic report`. Tests: extract tests of a mapped tag, a tag
    dropped with its text, an unmapped tag counted.
14. Speakers built by the game's Python (the cosmetic gaps). Phase 60
    item 9q3 reads `define c = Person(...)` objects whose `__init__`
    sets a Character; other forms keep the dotted name as the speaker.
    The converter also reads a subclass of `ADVCharacter` whose
    property attributes give a literal name (`.t`, 410 lines in one
    corpus game), Character objects made by `$ x = person(...)` at init
    or before the story's first line and those held in a dict with
    literal keys (104), and a name in `__()` as it reads `_()` (32).
    Tests: extract tests of each form; a computed name still kept as
    written and reported.
14b. NVL Character subclasses, and dicts of Characters filled by key
    (leads from item 14). A subclass of `NVLCharacter` gives its name
    but its lines are not put in item 11's `nvl` box; and a dict of
    Characters filled key by key in `init python` (`chars = {}` then
    `chars["a"] = Character(...)`) is not read, only a dict literal.
    Cover both. Tests: extract tests of each.
15. Fixtures and docs. `fixtures/renpy_demo` gains a join opening with
    a sound, a join opening with a decision, a go-back route with
    content beside the filler ones, a scene with sprites at two
    positions and a `layeredimage`, an `nvl` run, a `show text`, a
    registered chat statement with a hook in the fixtures and a custom
    text tag; `fixtures/demo` gains a layered scene and a chat run in a
    box. CREATE.md, docs/extracting.md, docs/content-format.md,
    docs/player.md and the CHANGELOG; package-proof. CREATE.md's example
    `kinetic check` output ("The quick check", "Checking part of a
    game", "Items never shown") is rerun on the current demo (lead from
    item 5).
15b. Layered pictures keep the stage's one-item frame rule (lead from
    item 15). While a layered stack decodes, the stage's `data-item`
    and line already name the new item over the previous picture,
    though app.ts promises no frame pairs one item's screen with
    another's id; `kinetic check` can then step on before the stack is
    drawn, so its layer files show as never requested. Item 15 relaxed
    `creator`'s frame check and `checkgame`'s media count to allow it.
    Make a layered item go in as a single picture does (id, line and
    picture in one frame, once every layer has decoded), and take the
    layer allowances back out of both scenario files (the bubble one
    stays: bubbles are a CSS border-image). Tests: the `creator` and
    `checkgame` scenarios on both engines, a unit test of the swap.
16. Phase-closer: full suites through `npm run verify:full`; VERSION
    1.19.0, the CHANGELOG dated, tag v1.19.0, `main` fast-forwarded, the
    wheel attached to the GitHub release, the Pages demo republished.

Sequencing: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 6b -> 7 -> 7b -> 8 -> 9 -> 9b -> 10 -> 11 -> 11b -> 12
-> 12b -> 12c -> 13 -> 14 -> 14b -> 15 -> 15b -> 16, serial. Items 4 and 5 need item 3; item 9
needs item 8; items 11 and 12 need item 10; item 13 needs item 12.

## Phase 65: Sprites over videos, motion, shakes and Ren'Py's transitions (2026-12-09, a converting agent and the user)

A converting agent reported on Kinetic 1.19.0 (2026-12-09, kept in its
own workspace). Its 29,472-item game confirmed the 1.19.0 fixes to
'which path to follow first' menus and filler go-back routes, and
found two scenes that 1.19.0's sprite layers drew worse than 1.18.0.
It asked for:

- Pictures over a video. A full-stage picture with transparent areas,
  shown over a looping video, is reported `sprite not drawn (over a
  video)` and left out: the reader sees the bare video, and the
  picture's file no longer ships. 1.18.0 showed the picture in place of
  the video. A picture must not disappear: let a video item take
  layers, or fall back to 1.18.0.
- A `hide` of the scene's own tag before a `show`. `hide bg` then `show
  note` (an opaque picture smaller than the stage, at its default
  place) is drawn as a layer over `bg`, the `hide` skipped as `visual
  unchanged`; Ren'Py draws `note` on black. The same sprite's
  translated picture under `tl/<language>/` no longer ships, because a
  translation's pictures replace a scene's picture but not a sprite's,
  so readers of the translation see the base language's picture.
- `at` transforms on scene pictures, dropped with no report: slow
  push-ins (`linear 25.0 zoom 1.2`), a short shake on a blow, and an
  ATL frame list placed in a corner over the scene, which becomes a
  full-stage animation item that replaces the scene and is gone by
  the next line. Report what is not applied; consider a slow zoom and
  pan on a picture, and a shake; draw an animation at a readable
  placement as an animated layer.

The user's decisions (2026-12-09):

- **Scope.** The three requests, plus two cosmetic gaps from
  docs/future.md: transitions that become cuts, and ATL `alpha`.
- **Video and animation items take `layers`.** The converter places
  sprites over a video or an animation as it does over a picture, and
  the `over a video` and `over an animation` report kinds go. A player
  older than 1.20.0 shows the bare video, as 1.19.0 does.
- **A `hide` of the scene's own tag is honoured.** It takes the scene's
  picture away: sprites still shown, and any shown next, stand on
  black, and a line read after such a `hide`, with nothing shown
  between, is said over black, as in Ren'Py. Translated pictures
  replace sprite layers too.
- **Motion is property tracks, as Ren'Py's ATL has them.** A corpus
  survey (2026-12-09, 105 projects, read-only) found 3,358 timed
  `scene` and `show` statements in 60 games, about 5,300 lines read
  under them, almost all on the scene's picture (34 sprites). One
  timed step alone would fully cover 12 of the 60 games; tracks with
  steps, `parallel`, `repeat`, rotation and alpha cover 39. An optional
  `motion` holds a track per property, each a start value and steps
  (target, seconds, easing; a `pause` is a step that holds), with an
  optional `repeat`; tracks run side by side, as `parallel` does.
  Consecutive items with the same picture and the same `motion`
  continue one clock, timed from the first; reaching an item any way
  but reading on (going back, a bookmark, a map jump, a resume)
  restarts it, as a Ren'Py rollback does. Reduced motion shows a
  motion that ends at its end state (a fade-in visible, a flash gone)
  and a loop at its start; a player older than 1.20.0 shows the
  picture still. The converter binds transform arguments given as
  constants at the call and reads `on show` and `on appear` as the
  body; 1,019 timed statements take their duration from an argument.
- **Motion covers every timed ATL in the corpus.** The 21 games left
  after the tracks were blocked by six constructs and sound calls, all
  readable as data: motion on animation items and animated layers
  (105 statements, 14 games); warpers a game defines with
  `@renpy.atl_warper` (18, 2 games), sampled into a curve at conversion
  time (no timed show uses Ren'Py's own extra warpers); `on hide` exit
  motion (13, 2 games, all 1 to 2 s fade-outs); `blur` and
  `matrixcolor` over time (115, 2 games; every matrix a product of
  Ren'Py's named matrices); `contains` (35, 4 games, pictures with
  motion of their own) as layers holding layers; `choice` (14, 1 game,
  a small jitter) taking its first branch, noted in the ledger; and
  ATL `function` calls (32, 5 games), every one playing a fixed sound
  at a frame of a frame list, as that frame's sounds.
- **Screen shakes are a `shake` field on any item.** `with vpunch` and
  `with hpunch` are 33,250 uses in 77 corpus games, more than half on a
  line with no picture change; ATL shakes are 72 statements in 7.
  `shake` (axis, amplitude in stage pixels, seconds, period) plays once
  as the item comes in, moving the stage (the picture and its layers);
  the text box stays still. Reduced motion, going back and an older
  player show no shake.
- **Every Ren'Py built-in transition is kept.** A second count
  (644,138 `with` uses in 99 games, 85% of them dissolves and fades the
  converter keeps) found: layer-limited dissolves
  (`{"master": Dissolve(.3)}`, 49,323 uses, 5 games) cut; fades with a
  colour (13,849, 57 games) going through black; `Pause(t)` (10,906, 22
  games), whose cut is right, reported as a loss; `ImageDissolve` (645,
  7), `pixellate`, `squares` and `blinds` (514, 9), the `move` and
  `ease` families (435, 3), `ComposeTransition` and
  `MultipleTransition` (286, 5, all a punch with a white flash or a
  white strobe), and wipe, iris, zoom, push and slide (195) all cut;
  and `renpy.transition()` and `renpy.with_statement()` (66, 4) not
  read. All are kept; a game's own shader transitions (`Ripple`,
  `RadialWipe` and the like, about 200 uses in 9 games) stay reported
  cuts.

The orchestrator's choices, within those decisions:

- **`layers` on video and animation items are drawn over the playing
  media** with the image item's rules: drawn once every layer has
  decoded, a transition bringing in the whole stack, layers clipped to
  the stage. The poster, a held video's `lastFrame`, a video segment's
  frames and the `<id>.thumb.jpg` are composited with the layers, and
  so is the `b` capture.
- **`motion` lies on image, animation and video items and on layers.**
  Its `tracks` object maps a property to `{from, steps, repeat}`; a
  step is `{to, seconds, ease}`, `ease` one of `linear`, `ease`,
  `easein`, `easeout` or an array of samples of a curve from 0 to 1
  (a game's warper); `repeat` is a count or `true` for ever. The
  properties are `zoom`, `xzoom`, `yzoom`, `xalign`, `yalign`,
  `xoffset`, `yoffset` (stage pixels), `rotate` (degrees), `alpha` (0
  to 1), `blur` (stage pixels) and `color` (a 4x5 colour matrix, 20
  numbers, interpolated entry by entry); a property with no track keeps
  the item's or layer's own placement. `xalign` and `yalign` place the
  picture as Ren'Py's `align` does, its point at that fraction placed
  at the same fraction of the stage. An optional `leave` holds the
  tracks played as the picture or layer goes (`on hide`), never
  delaying the next item. A static ATL `alpha` is a track with no
  steps.
- **Motion never delays text or navigation**, as transitions do; the
  player animates transform and opacity on the compositor and the rest
  per frame. The `b` capture paints the moment; the
  `<id>.thumb.jpg` and a video's poster show the reduced-motion state.
- **A layer may be an animation** (`frames` with `fps` or
  `frameSeconds`, `loopCount`, `holdLastFrame`, `frameSounds`, as on an
  animation item, in place of `file`) and **may hold `layers`** of its
  own, drawn inside its box with their own motion (`contains`).
- **`shake` is `{axis, amplitude, seconds, period}`**, `axis` `x`, `y`
  or `both`. Ren'Py's `hpunch` is axis `x`, amplitude 15 of the game's
  pixels scaled to the manifest's size, 0.275 s, period 0.1; `vpunch` the
  same on `y`.
- **New transition kinds** keep every rule of Transitions in
  docs/content-format.md (text at once, only reading on runs one, a key
  ends it, reduced motion cuts): `fade` gains `color`; `wipe`, `slide`,
  `slideaway`, `push` (each with a direction), `iris` (`in` or `out`),
  `zoom` (`in`, `out` or `inout`), `imageDissolve` (a mask picture,
  `ramp`, `reverse`), `pixellate` (steps), `squares` and `blinds`;
  `transition` may be an array of transitions run one after another (a
  strobe). A sprite's `move`, `movein*`, `moveout*` and `ease*` become
  a one-off layer `motion` from or to its old place or the stage's
  edge. An older player cuts for a kind it does not know.
- **Version.** New optional manifest fields: the phase closes as the
  minor 1.20.0; `schemaVersion` stays 1.

1. Every `at` not applied is reported (request 3, the report). Today a
   scene picture's `at` transform, `scene x at`, or a `show x:` block
   with timing is dropped with no word. Report each statement whose
   transform the converter does not apply, by kind, in the report and
   the summary, so the rest of the phase can be counted. Tests: extract
   tests of a timed `at` on a `scene`, on a full-stage `show` and in a
   block; the summary counts; the corpus count in the evidence note (no
   real archive lookup).
2. Layers on video and animation items (the format and player's part
   of the first request). As decided: format, schema, validator (no
   longer an error), `folder_model.py`, the player (layers over the
   playing video and animation, preloading, the whole-stack
   transition, the `b` capture, per-language `files`, video segments
   and held last frames), `check`'s media check, `report`, `export`,
   `upgrade`, the media ledger. docs/content-format.md and
   docs/player.md. Tests: validator tests; render unit tests; a
   `presentation` scenario part on Chrome and WebKit (a sprite over a
   looping video, a video segment, a held last frame, a sprite over an
   animation, a reload, a bookmark capture), screenshots looked at;
   `perf` within budget.
3. Sprites over videos and animations as layers (the converter's part
   of the first request). A sprite over a `Movie` image, a video
   `scene` or an animation becomes a layer of those items; the posters,
   last frames and thumbnails are composited; the two report kinds go.
   Tests: extract tests of a full-stage picture with alpha over a
   looping `Movie` image and of a sprite over an ATL animation; a
   `rebuild` round trip; `kinetic media posters` passing on them.
3b. A loop plays on across a sprite change (lead from item 3). A
    sprite change after lines over a looping video or animation makes a
    new item, and the player starts it again from its start (a video's
    `startSeconds`), so the loop jumps back where Ren'Py plays on. An
    optional `continues: true` on a video or animation item: reached by
    reading on from an item showing the same file (or frames) and range,
    it plays on from where that item's media is, with the new layers;
    reached any other way, or on a player older than 1.20.0, it starts
    as today. The converter sets it on the items it splits from one
    showing for sprite changes. Format, schema, validator, player,
    converter, docs. Tests: validator tests; render unit tests (reading
    on continues, the wheel back and a jump restart); extract tests; a
    `presentation` part on Chrome and WebKit (a sprite's expression
    changing over a looping video after a line, the video's time going
    on).
3c. Sprites under say attributes, and `play movie` tags (leads from
    item 3). Say attributes that change the scene's own picture
    (`e happy "..."` where `e` drew the scene) drop the sprites shown
    over it, for stills as for videos: keep them, as Ren'Py does. And
    after `show x as t` of a `Movie` with no file, a later `play movie`
    takes the image name's tag rather than `t`: use the `as` tag. Leads
    from item 3b: a route's first item repeating a looping video
    restarts it at a pick, where Ren'Py plays on: set `continues` there
    too; the validator warns where `continues` can never apply (no item
    leading in shows the same media); and docs/verify-player.md's WebKit
    notes record the moved-video clock quirk item 3b works around.
    Tests: extract tests of each converter case; validator tests of the
    warning.
3d. Span repeats, attributes by `as` tag, the warning list (leads from
    item 3c). A shared span's first item repeating a looping video or
    animation gets `continues` when every route going into it left that
    media. Say attributes apply to the tag a picture was shown as
    (`show x as t`, then `t happy "..."`), not its image name's first
    word, as in Ren'Py. And docs/content-format.md's paragraph listing
    the validator's warnings names only the audio ones: bring it up to
    date with every warning kind. Tests: extract tests of the span
    repeat (all routes leaving the media, and one not) and of attributes
    on an `as` tag.
3e. A span starts on the picture its way in left (lead from item 3d,
    there before this phase). Outside cross-linked menus,
    `span_lead_screens` reads only the enclosing decision's own routes,
    so when a nested decision's route goes on to a shared span after
    showing another picture, the span's first item still repeats the
    picture where the walk first read it, and that reader sees the
    wrong picture. Use every way in (`then_screens`): where the ways in
    left different pictures, the span's first item is the span's own
    first content, not a repeat (a `text` item when it shows none). And
    docs/content-format.md's "Playing on" and the CHANGELOG's validator
    entry name every way in the validator counts, span ends included.
    Tests: extract tests of a nested route showing another picture
    before a shared span, and of nested routes all leaving the same
    picture (still a repeat); `kinetic check` on such a folder showing
    each route's own picture at the span.
3f. Late and withdrawn ways into a span (leads from item 3e).
    `then_screens` holds only the ways in laid out before the span
    opens, so in a cross-linked layout a route of a decision nested in
    a span laid out later may be missed (that reader gets the repeat);
    and it is filled as each route ends, before `close_menu` may
    withdraw a nested decision, so a withdrawn decision's routes may
    still count. Build a synthetic case of each first; fix what a case
    shows wrong (`span_lead_screens` and `span_plays_on` alike), and
    record in the evidence any that cannot occur and why. Tests: the
    cases, as extract tests with an `openGame` trace where a picture is
    wrong.
4. A `hide` of the scene's own tag (the second request). As decided:
   the scene's picture goes, sprites stand on black, a line read after
   a bare `hide` is said over black; the `visual unchanged` skip
   applies no longer to the scene's own tag. Tests: extract tests of
   `hide` then an opaque picture smaller than the stage at its default
   place (a layer on black), a `hide` with sprites left (sprites on
   black), a `hide` then a line, and a `hide` then `scene` (no black
   item).
4b. Sprites shown at a join of different pictures (lead from item 4,
    Phase 64 code). After a decision whose routes left different
    pictures, `show eve happy` then a line becomes a generated black
    with Eve as its layer for every reader, where Ren'Py draws Eve over
    each route's own picture. A `text` item may carry `layers`, drawn
    over the picture on screen on the reader's own path (as a text
    item's picture is resolved today), until a picture item replaces
    them; the items after it keep the same layers while no picture is
    known, and a sprite change there is another such text item. A
    player older than 1.20.0 shows the line over the reader's picture
    without the sprites. Format, schema, validator, player (the stack
    built over the resolved picture, a transition, `b`, a reload and the
    wheel onto such an item), converter, docs. Tests: validator tests;
    render unit tests; extract tests of the case and of a sprite hidden
    and changed there; an `openGame` trace showing each route's picture
    under the sprite; a `presentation` part on Chrome and WebKit.
4c. Say attributes at a join of different pictures (lead from item
    4b). A join whose routes left different backgrounds with Eve shown
    on each, then `e happy "..."`, ignores the attributes with a ledger
    note. Work them out per route as item 4b does for `show`: the same
    result an image item, otherwise a text item with `layers`
    (temporary attributes going back after their line). Tests: extract
    tests of permanent and temporary attributes there, Eve on both
    routes and on one; an `openGame` trace.
4d. Temporary attributes at a route's end (lead from item 4c, there
    before this phase). A route that is not its decision's last, ending
    on `e @ happy "..."`, loses the attributes' way back at the next
    route's opening (`flush_bare`), so the join's line keeps Eve happy
    for that route's reader where Ren'Py shows her as before. Keep each
    route's way back until the join, as the last route's is kept, so the
    join's line shows each route's own picture (an image item when they
    agree, item 4b's text item otherwise). Tests: extract tests of the
    case with the attributes on the first route, on every route and on
    the last; an `openGame` trace.
4e. The last route's way back at a join of different pictures (lead
    from item 4d). When the last route ends on temporary attributes over
    a different picture from the other routes (X stays in the room with
    Eve; Y shows the hall with Eve, then `e @ happy "Y."`), the join's
    line is an image of the last route's picture, so X's reader sees the
    hall. Use item 4d's way-back handling for the last route too: a text
    item by item 4c's rules shows each reader their own picture whether
    the decision is kept or read in a row (withdrawn), since the text
    item resolves on the path read. Keep the existing withdrawn-decision
    guard's result. Tests: extract tests of the case, kept and
    withdrawn; an `openGame` trace.
5. Translated pictures for layers (the second request). A sprite's or
   layer's picture with a `tl/<language>/` copy ships the copy and
   names it in that language file's `files`, as a scene's picture's
   does; the summary's per-language picture count includes them.
   Tests: extract tests of a translated sprite and of a translated
   layer of a `layeredimage`; `kinetic check --lang` showing the
   translated layer.
6. Motion tracks (the format and player's part). `motion`, as decided:
   format, schema, validator, `folder_model.py`, the player (the
   tracks, easings and sampled curves, `repeat`, `leave`, the clock
   across items with the same picture and motion, the restart on any
   entry but reading on, reduced motion, `b`, preloading unchanged),
   `export`, `report` (items with motion). docs/content-format.md and
   docs/player.md. Tests: validator tests; unit tests of the track
   maths and the clock (reading on keeps it, the wheel back restarts
   it); a `presentation` part on Chrome and WebKit (a push-in over
   three lines, a Ken Burns loop, a fade-in, a flash layer, reduced
   motion), screenshots looked at; `perf` within budget.
7. Motion from ATL (the converter's part, request 3 and the ATL
   `alpha` gap). Timed `at` transforms, `show x:` and `scene x:`
   blocks and motion `image x:` blocks become tracks: steps,
   `parallel`, `repeat`, `pause`, `rotate`, `alpha` (static too: `show
   black: alpha 0.5`, `alpha` on a picture, a named transform's, a
   one-frame `image` block's, a solid colour `image` block's), `blur`
   and named-matrix `matrixcolor`; transform arguments bound from
   constants at the call; `on show` and `on appear` as the body, `on
   hide` as `leave`; `choice` taking its first branch, noted; a game's
   `@renpy.atl_warper` sampled when its body is arithmetic in its
   argument (`math` only), reported otherwise. A solid colour flash
   becomes a generated still layer with an `alpha` track. What cannot
   be read is reported (item 1's report), the picture shown still.
   Tests: extract tests of each form in the survey's top shapes
   (generic), a parametric pan, a parallel loop, a flash, a fade-in on
   `on show` with an `on hide` fade-out, a game warper, a computed
   argument reported; the corpus count before and after.
7b. A re-shown picture keeps its transform (lead from item 1). In
    Ren'Py, `show bg` or `show bg night` with no `at` after `scene bg
    at t` keeps the tag's transform running; the converter treats the
    statement as having none. A `show` of a tag with no `at` or block
    keeps the tag's motion (the same `motion`, its clock going on, when
    the picture is the same; the motion on the new picture when an
    attribute changes it), and `show bg at other` replaces it, as in
    Ren'Py. Tests: extract tests of a re-show with no `at`, an attribute
    change and a new `at`, on a scene picture and on a sprite.
7c. A loop after a lead-in (lead from item 7). A track's `repeat`
    repeats all its steps, so ATL that runs a lead-in and then loops for
    ever (`linear 2 alpha 1` then a `block:` that sways and repeats) is
    reported `timed ATL`. An optional `loopFrom` on a track (the index
    of the first step the repeat covers) lets the format hold it.
    Format, schema, validator, player, converter, docs. Tests: validator
    and track-maths tests; extract tests of a lead-in then a loop, and
    of `parallel` tracks with different lead-ins.
7d. Motion on a page loaded onto a moving picture, under load (lead
    from item 7b). Item 6 seeks an animation again at the next frame
    because WebKit left one unapplied on a load straight onto a moving
    picture; under a load average of 14, `motionPushIn`'s first check
    once read a stale zoom (about 1.005) on WebKit. Find whether the
    re-seek can miss (a frame that comes before the animation is ready,
    a timeline not yet started) and make it hold: confirm the applied
    value and seek again until it matches, or start the animation once
    its target is laid out. Tests: a unit test of the retry; the
    `presentation` motion parts on WebKit several times in a row while
    another scenario file runs beside them, all passing.
7e. A loop for ever with statements after it (lead from item 7c).
    `block: linear 1 zoom 1.1 / linear 1 zoom 1.0 / repeat` followed by
    `linear 2 xalign 1.0` is reported `timed ATL` and shown still, where
    in Ren'Py the block never ends and the reader sees the pulse for
    ever. Treat a loop for ever as the motion's end, noting in the
    ledger the statements that never run. Tests: extract tests of the
    case, inside `parallel` too.
7f. Two checks under load (leads from items 7c and 7d).
    `player/src/render/mapmodel.test.ts`'s "chooses the band width and
    the scale together: no other width shows the whole map larger"
    failed in 2 of 7 full `npm test` runs at load average 10 to 16 and
    passes alone. Find the cause (a timeout on a heavy search, a timing
    dependence) and make it pass under load without weakening what it
    checks. Tests: the file under `npm test` several times while another
    heavy job runs. Also `media`'s "frame 0's sound plays each time it
    shows, every loop, under the line too", which missed the first knock
    once on Chrome at load average 16 to 24 (lead from item 7d): find
    whether a sound can really be missed under load or the check reads
    too early, and fix whichever it is. Tests: `npm run verify -- media`
    several times beside another heavy job, all passing.
8. Animated and nested layers (request 3's corner animation, the
   format, player and converter). A layer may be an animation, and may
   hold layers, as decided. The converter makes an ATL frame list or an
   animated GIF, WebP or PNG shown at a readable placement over a
   picture an animated layer (the `animated sprite` kind and the
   first-frame rule go; a frame list with translucent solid frames
   over a picture becomes one too), and a `contains` block of pictures
   a layer holding layers. Tests: validator tests; render unit tests;
   extract tests of a frame list in a corner over a scene until its
   `hide`, an animated GIF sprite, a two-picture `contains` scroll; a
   `presentation` part on Chrome and WebKit.
9. Sounds at frames (the survey's `function` calls). An ATL `function`
   whose body is one `renpy.play`, `renpy.sound.play` or
   `renpy.music.play` of a fixed file, called at a frame of a frame
   list, becomes that frame's `frameSounds` on the animation item or
   animated layer, its audio shipped as any one-shot's; anything else
   in a `function` is reported. Tests: extract tests of a sound
   function in a frame list, on an item and on a layer; a function
   doing something else reported.
9b. A frame list inside a `block:` (lead from item 9). `image door:
    block: "p1.png" / pause 0.5 / "p2.png" / pause 0.5 / repeat` is
    shipped as a still of its first picture with "not a frame list"
    reported, where Ren'Py animates it, and frame sound functions in
    such blocks stay unconverted. Read a frame list wrapped in one
    top-level `block:` (and its `repeat`) as a frame list, for scene
    pictures and sprites alike. Tests: extract tests of the case as an
    animation item and as an animated layer, with a sound function.
10. Shakes (the format and player's part). `shake`, as decided: format,
    schema, validator, `folder_model.py`, the player (the stage moving,
    the text box still, reduced motion, no replay going back, an item
    reached while a shake runs ending it), docs. Tests: validator tests;
    unit tests; a `presentation` part on Chrome and WebKit (a shake
    with no picture change, one with a dissolve, reduced motion).
11. Transition kinds (the format and player's part). `fade`'s `color`,
    the array of transitions, `wipe`, `slide`, `slideaway`, `push`,
    `iris` and `zoom`, as decided: format, schema, validator, player
    (CSS clip and transform), docs. Tests: validator tests; unit tests;
    a `presentation` part on Chrome and WebKit per kind, screenshots
    mid-transition looked at.
10b. The shake capture check under load (lead from item 11). The
    `presentation` part `shakeCapture` presses `b` mid-shake and needs
    the stage more than 10 px off when the press is read; on Chrome at
    load average 12 to 37 it read 4 px (a triangle wave passes through
    0 every half period). Make the check hold whatever the phase (a
    shake that holds one offset, such as a two-point path or a long
    period, or reading the offset in the same task as the press) without
    weakening what it proves: the capture is unshaken while the stage is
    shaken. Tests: the part on both engines several times beside another
    heavy job.
11b. Mask and tile transitions (the format and player's part).
    `imageDissolve` (its mask shipped as a picture, `ramp`, `reverse`),
    `pixellate`, `squares` and `blinds`, drawn on a canvas or with SVG
    filters, cutting where the browser cannot draw them. Tests:
    validator tests; unit tests; a `presentation` part on Chrome and
    WebKit, screenshots looked at; `perf` within budget.
12. Transitions and shakes in the converter (the transitions gap).
    `{"master": X}` read as X (other layers' entries ignored, noted);
    `Fade(..., color=)` kept with its colour; `Pause(t)` counted as a
    hold, not a cut; `hpunch`, `vpunch`, a `Move` shake and the
    cookbook `Shake(...)` class with readable numbers as `shake`;
    `CropMove` wipes, slides and irises, `PushMove`, `zoomin`,
    `zoomout`, `zoominout`, `ImageDissolve` (its mask through the media
    request), `Pixellate`, `squares` and `blinds` as their kinds;
    `ComposeTransition` and `MultipleTransition` split into `shake` and
    a chain; `MoveTransition` families as layer motion; `renpy.
    transition()` and `renpy.with_statement()` read as `with`; a
    game's own shader transitions reported. The summary's transitions
    line and the ledger count by kind; `kinetic report` counts shakes
    and `kinetic export` names them (from item 10). Tests: extract tests of each
    family's commonest form (generic), a punch on a line with no
    picture change, a white flash fade, a strobe; the corpus count
    before and after.
12b. Transitions called inside `python:` blocks (lead from item 12).
    Item 12 reads `$ renpy.transition(x)` and `$ renpy.with_statement(x)`
    lines; the same calls inside a `python:` block (about 700 corpus
    uses) are still unread. Read them where the block's other lines are
    ones the converter already passes over (a plain call statement, no
    control flow around it), deferred as item 12 defers them; report the
    rest. Tests: extract tests of a call alone in a block, beside other
    statements, and inside an `if` (reported); the corpus count before
    and after.
13. Fixtures and docs. `fixtures/renpy_demo` gains a sprite over a
    looping video, a `hide` of the scene then a picture, a translated
    sprite, a push-in over several lines, a Ken Burns loop, a flash, a
    corner animation with a frame sound, a punch and each new
    transition kind; `fixtures/demo` gains a sprite over a video, a
    push-in, a shake and a few new transitions. CREATE.md,
    docs/extracting.md, docs/content-format.md, docs/player.md and the
    CHANGELOG; package-proof. CREATE.md's "Layered pictures" says video
    and animation items take no layers (stale since item 2).
13b. A `hide` before a `scene` makes a stop (lead from item 13). A
    `hide <sprite>` straight before `scene X with <transition>` gives an
    extra item with no text showing the hidden state, a stop Ren'Py does
    not have: `scene bg yard`, `show eve at right`, a line, `hide eve`,
    `scene bg room with dissolve`, a line gives three items, the middle
    one bare. The `scene` replaces the whole stage, so the `hide` makes
    no picture of its own; leave out the bare item (and any like it, a
    picture change with no line that the next `scene` covers before
    anything waits). Tests: extract tests of that case, the same with a
    pause or a `with` on the `hide` (Ren'Py does stop there: kept), and
    with no transition on the `scene`; renpy_demo unchanged or its
    golden updated; the corpus count of such bare items before and
    after.
13d. A route's last sprite change before the join's `scene` (lead
    from item 13b). Item 13b drops a sprite change that a `scene`
    covers before anything waits, but keeps one that ends a route when
    the join's first statement is that `scene`: a route ending `hide
    eve` then joining at `scene bg room with dissolve` still stops on
    a bare item Ren'Py does not have. Drop it there too where every
    route into the join is covered the same way, keeping the route's
    end on its last line's item (an empty route keeps its item). Tests:
    extract tests of one and of every route ending so, a route made only
    of the change, and one route of two covered; the corpus count before
    and after.
13c. The testing library reads every layer (lead from item 13).
    `current().layers` in `player/scripts/testing/core.mjs`
    (`layerSrcs`) reads only `#visual-layers img.visual-layer`, so an
    animated layer or one holding layers (drawn as `.visual-layer-box`
    with `.visual-layer-picture`) is missed: renpy_demo's
    `bg-yard-142` returns `[]` while its firefly shows. Read those too,
    in the documented order, with what a caller needs to tell them
    apart; CREATE.md "Testing your game" says what `layers` holds.
    Tests: kinetic.test.mjs and a scenario check on both engines of an
    animated layer and a nested one.
14. Phase-closer: full suites through `npm run verify:full`; VERSION
    1.20.0, the CHANGELOG dated, tag v1.20.0, `main` fast-forwarded,
    the wheel attached to the GitHub release, the Pages demo
    republished.

Sequencing: 1 -> 2 -> 3 -> 3b -> 3c -> 3d -> 3e -> 3f -> 4 -> 4b -> 4c -> 4d -> 4e -> 5 -> 6 -> 7 -> 7b -> 7c -> 7d -> 7e -> 7f -> 8 -> 9 -> 9b -> 10 -> 10b -> 11 ->
11b -> 12 -> 12b -> 13 -> 13b -> 13c -> 13d -> 14, serial. Item 3 needs item 2; item 7 needs item
6; item 8 needs items 2 and 6; item 9 needs item 8; item 12 needs items
6, 10, 11 and 11b.

## Phase 66: Ren'Py's pace: no stop where Ren'Py moves on by itself (2026-12-12, a converting agent and the user)

A converting agent reported on Kinetic 1.20.0 (2026-12-12, kept in its
own workspace). Its 29,978-item game confirmed the 1.20.0 fixes:
pictures over a video, a sprite over a hidden picture, and transforms
as `motion`. What is left is pace: places where Ren'Py moves on by
itself and the Kinetic reader must press a key. It asked for:

- No empty black stop after `hide x with dissolve` (a regression in
  1.20.0). Phase 65 item 4 takes the picture away at a `hide`, and item
  13b keeps the black it leaves as an item because a `with` follows.
  So a scene ending in `hide x with dissolve`, `show black_picture`,
  `" "` stops twice on black. Ren'Py's `with` waits for the transition,
  not for the reader. The same goes for a bare `hide` just before a
  `jump`, where the next thing that waits shows another picture.
- Timed pauses as time. Flip-books drawn in label flow (`show` of each
  frame, `pause 0.04`, `hide`) are one bare item per frame, so the
  reader presses Space for each frame: runs of up to 25 in that game,
  1,064 frames in all. Some ways to do it: turn such a run into an
  animation item, or give a bare item a hold.
- A shake that plays twice when the game shows the same picture again
  with no `at` (`show x at shake`, a sound, `pause 0.2`, `show x`, a
  line): both items carry the shake as `motion`. Low priority.

A corpus count (2026-12-12, loose scripts of 79 games, no archives,
read-only) sized the shapes: 21,990 `pause N` in 31 games and 6,875
`renpy.pause(N)` in 23 (2,844 of them `hard=True`), and 11,086 `with
Pause(N)`. Flip-books: 951 runs with 7,887 pictures in 22 games, 770 of
the runs ending on a line, 39 playing a sound. 4,963 pictures shown only
by a transition before the next picture change, in 35 games: 442 of
them a `hide`. Text tags that pace a line, which the player drops
today: 9,949 `{w}`, 918 `{w=N}`, 102 `{p}`, 597 `{p=N}` and 1,566 `{nw}`.
Ren'Py's own engine sets no rollback checkpoint for a `pause` with a
delay or for a `with` (`renpy.pause`), so its rollback passes over
them, and a click ends any pause early.

The user's decisions (2026-12-12):

- **Scope.** The three requests; the text tags that pace a line; and,
  from docs/future.md's cosmetic gaps, runs of whitespace in a string
  collapsed as Ren'Py collapses them.
- **Both ways of not stopping.** Where it fits exactly, the converter
  uses existing fields: a flip-book run becomes one animation item, and
  a dissolve to black becomes part of the next item's `fade`. Everywhere
  else a new optional item field makes an item move on by itself after
  a time.
- **A timed item is never a place to stop**, as in Ren'Py's rollback.
  Reading on plays it for its time and moves on. Space ends it at once
  and goes to the next item, a `hard` pause too. Auto-forward uses its
  own time, with no minimum text hold. Skip passes it in no time. The
  wheel, `e`, bookmarks, map jumps and a resume land on the stop before
  it. The Esc screen and the branch map pause its clock. It is marked
  seen and counts in routes as any item.
- **A flip-book has no line.** Its animation item moves on by itself
  when its frames end. The line after it is the next item, over the
  held last frame, so the frames finish before the line shows, as in
  Ren'Py.
- **All the pacing text tags.** `{w}` and `{p}` show a line in parts,
  one Space each, as Ren'Py does; `{w=N}` and `{p=N}` show the rest
  after N seconds; a line with `{nw}` moves on by itself once shown.
- **Whitespace collapsed.** Runs of whitespace inside one string become
  one space, as Ren'Py's lexer makes them (`renpy/parser.py`, `string`:
  every non-raw string, before escapes are read, so `\n` and an escaped
  space stay).

The orchestrator's choices, within those decisions:

- **`moveOn`** is the field: a number of seconds (at least 0) counted
  from when the item shows, its transition included, or `"media"` on an
  animation or video item, which moves on when its counted loops or
  passes end. It lies on items with no non-empty `text`. Reaching the
  end of its time is a forward step (an `advance`), so the next item's
  transition runs. A player older than 1.21.0 ignores it and stops
  there, as 1.20.0 does.
- **The stop before** is the nearest item before it on the reader's
  path with no `moveOn`. A landing with no such item before it (a
  story or route that opens on timed items) lands on the first stop
  after them. A bookmark taken while a timed item shows names that
  stop.
- **Sound on a timed item** plays when reading on shows it, as any
  item's; a skip, a landing or Space ending it early plays what the
  item's audio rules already play there (Audio, "What plays at an
  item").
- **The pacing tags are read by the player**, which already receives
  them in the text and drops them today: no item is split, ids and
  language files stay as they are, and each language's text carries its
  own tags. Only reading on shows a line in parts; every other arrival
  (the wheel, a bookmark, a skip, a jump, a reload) shows it whole, so
  the wheel lands on the whole line, as Ren'Py's rollback treats a say
  statement as one place. A `{nw}` line is a place to stop for the
  wheel (it is a line); reading on moves it on after its text hold, as
  auto-forward would. A player older than 1.21.0 shows the whole line
  and waits, as 1.20.0 does.
- **Version.** A new optional manifest field and new player behaviour:
  the phase closes as the minor 1.21.0; `schemaVersion` stays 1.

1. Timed items (the format and player's part of requests 1 and 2).
   `moveOn`, as decided: format, schema, validator (only on an item
   with no non-empty `text`; `"media"` only on an animation or video
   item), `folder_model.py`, the player (the clock on reading on, Space
   ending it, auto-forward, skip, every landing on the stop before: the
   wheel both ways, `e`, `u`, bookmarks and `b`, a map jump, `#start`, a
   resume and a reload; the Esc screen and the map pausing the clock;
   seen marks; preloading the items after a timed item early enough for
   a 0.04 s frame), the testing library (`kinetic check`'s walk and
   trace show timed items as shown, and a step's Space ends one, as a
   reader's does), `report` (timed items and their time per route),
   `export` (marks them), `upgrade`. docs/content-format.md (Items,
   Timing) and docs/player.md. Tests: validator tests; machine unit
   tests of each landing and of Space ending a timed item; render tests;
   a scenario part on Chrome and WebKit (a timed black, three timed
   pictures in a row, Space ending one, the wheel back passing over
   them, a bookmark taken during one, a reload onto one, auto-forward,
   skip); `perf` within budget.
2. Transitions make no stops (request 1, the regression). A picture
   change that only a `with` shows, followed by another picture change
   before anything waits, is no stop. A dissolve or fade to black (a
   `hide` of the scene's picture, a bare `scene`, a black picture)
   becomes part of the next item's transition: a `fade` with `out` the
   transition's seconds, `hold` 0, and `in` the next item's own
   transition's seconds or 0. Any other such picture is an item with
   `moveOn` the transition's length. A bare `hide` before a `jump` or
   `return` leaves no item when the next statement that waits, at the
   jump's target or after the call's return, shows a new scene (item
   13b's rule across the jump). Tests: extract tests of `hide x with
   dissolve`, then a black picture and a line (one item, no black stop);
   the same then a new picture with its own dissolve (a fade through
   black); `show a with dissolve` then `show b with dissolve` then a line
   (a timed `a`); a bare `hide` then `jump`; renpy_demo's golden; the
   corpus count of bare items shown only by a transition, before and
   after.
3. Timed pauses (request 2, the single pause). `pause N`, `$
   renpy.pause(N)` (with `hard=True`, noted in the ledger), the same
   call in a `python:` block whose other lines the converter passes over
   (Phase 65 item 12b's rule), and `with Pause(N)` (counted as a hold
   since Phase 65 item 12) give the bare item they show `moveOn: N`. A
   timed pause with no picture change since the last stop shows the
   picture on screen for N seconds with no line, as an item with no text
   and `moveOn`. A bare `pause` and `renpy.pause()` stay stops. Tests:
   extract tests of each form, a pause after a line, a pause after a
   picture change, a hard pause; the corpus count of bare items before
   and after.
4. Flip-books as animation items (request 2, the runs). Two or more
   pictures in a row, each held only by a timed pause (item 3), with
   only `hide`, sounds, `with` and passed-over statements between,
   become one animation item: `frames`, `frameSeconds` from the pauses,
   `frameDissolveSeconds` from dissolves between frames, `frameSounds`
   from the sounds played at a frame, `loopCount` 1, `moveOn: "media"`,
   and `holdLastFrame` when lines follow. A line after the run is the
   next item, over the held last frame. A run whose frames change
   sprites, layers or motion stays timed picture items (item 3). Tests:
   extract tests of a run ending on a line, ending on a `jump`, with a
   sound at one frame, with dissolves, and a run with a sprite change
   (timed items); a `kinetic media rebuild` round trip; an `openGame`
   trace of a run playing through with no key; the corpus run lengths
   before and after.
5. A finished motion on a re-shown picture (request 3). Build the case:
   `show x at shake`, a sound, `pause 0.2`, `show x`, a line. With item
   3 the first item is timed and moves on by reading on, where the
   format keeps one clock for the same picture and motion (Motion, "One
   clock across items"); check with an `openGame` trace and a scenario
   check that the shake plays once, both on reading on and when Space
   ends the pause early. Fix the converter or the player for whatever
   the case shows wrong. A landing on the line starts its motion again,
   as the format says a Ren'Py rollback does. Tests: the case as an
   extract test and a scenario check on Chrome and WebKit.
6. Text that pauses (the text tags). In the player and in
   `text_tags.py`, with docs/text-tags.json's shared cases: `{w}` and
   `{p}` show the text up to the tag, and Space shows the rest (after
   `{p}` on a new line); `{w=N}` and `{p=N}` show the rest after N
   seconds; a line with `{nw}` moves on by itself after its text hold;
   `{fast}` shows the text before it at once, as now. Only reading on
   shows a line in parts. Auto-forward holds each part for its own text
   hold. Skip and every landing show the whole line. A spoken line
   (`voice`) starts with the first part. The `b` capture paints the part
   shown. The testing library reads the part shown and counts a Space
   that shows a part as a step. `report` counts the parts in its reading
   time; `export` prints the line whole. docs/content-format.md (Text
   tags, Timing) and docs/player.md. Tests: text tag cases in both
   parsers; machine and render unit tests; a scenario part on Chrome and
   WebKit (a line in three parts, a timed part, a `{nw}` line, the
   wheel back onto a line shown in parts, auto-forward, a translated
   line with its own tags).
7. Whitespace in strings (the cosmetic gap). The converter collapses
   runs of whitespace in a non-raw string to one space before reading
   escapes, as Ren'Py's lexer does, and a triple-quoted string by
   Ren'Py's rule for it (`triple_string`), for lines, prompts, choice
   texts, speaker names and translations alike. `--previous` and PO
   imports still match texts converted before the change (matching on
   collapsed whitespace). Tests: extract tests of a double space, a tab,
   an escaped space and `\n`, a translation; `ids match` against a
   folder converted with double spaces; the corpus count of lines
   changed.
8. Fixtures and docs. `fixtures/renpy_demo` gains a `hide` with a
   dissolve to black, a timed pause, a flip-book with a sound, a line
   with `{w}`, `{w=N}` and `{nw}`, and a double space; `fixtures/demo`
   gains a timed item, a flip-book and a line in parts. CREATE.md,
   docs/extracting.md, docs/content-format.md, docs/player.md and the
   CHANGELOG; package-proof.
9. Phase-closer: full suites through `npm run verify:full`; VERSION
   1.21.0, the CHANGELOG dated, tag v1.21.0, `main` fast-forwarded, the
   wheel attached to the GitHub release, the Pages demo republished.

Sequencing: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 -> 9, serial. Items 2
and 3 need item 1; item 4 needs items 1 and 3; item 5 needs item 3.

## Phase 67: No stop Ren'Py never makes, and the pace details left (2026-12-13, a converting agent and the user)

A converting agent reported on Kinetic 1.21.0 (2026-12-13, kept in its
own workspace). Its 28,693-item game confirmed the 1.21.0 fixes: the
fade to black now goes into the next item's transition, label-flow
flip-books are animations, and a re-shown picture's shake plays once.
A full `kinetic check` showed every item in one walk. What is left is
29 items with no line and no `moveOn`, where the reader presses a key
on a screen Ren'Py never stops on. The agent's own check: every item of
type `image` or `animation` with no `text` and no `moveOn`. Five
shapes:

1. **A picture just before a decision taken with no choice screen**
   (11 items). `show b`, then an `if` on an earlier pick, its arms
   opening on lines. The chain is a `follows` decision, and its `after`
   item is the bare picture, so the reader presses a key on it before
   the arm's first line. Ren'Py says that line over the picture.
2. **A picture covered before anything waits** (8 items). `show c`,
   then `show b with Dissolve(0.05)`; or `hide a`, `show c`, sounds,
   `show d with dissolve`, `hide c`, `pause 0.3`; or `show c`, `hide
   a`, a full-screen `show` of an animation, then a line.
3. **A bare `hide` just before a `jump` at a route's end** (5 items).
   The route's last line, `hide x`, `jump join`, and the join shows its
   own picture before its first line. Phase 66 item 2's rule across the
   jump did not catch these. Item 2 found the same at a join that
   opens on `show <sprite> ... with dissolve` with no `scene`.
4. **Two transitions in a row** (3 items). `hide a with dissolve`,
   `show black_picture`, `show b with fade`, a line: the black item
   carries the fade but no `moveOn`. Also with `show b with dissolve`
   as the second transition.
5. **A tag replaced before anything waits** (2 items). `show x`, `show
   x at zoom`, a line; and `show x`, `hide x`, `show x at zoom`, a line.

Ren'Py's own source (8.0) settles what the screen is at each place:

- A statement's `with` clause (`show b with dissolve`) is parsed as
  three statements, `with None`, the statement, `with dissolve`
  (`renpy/parser.py`, the paired `With`). `with None` takes the screen
  as it is at that moment as the transition's start (`with_none` in
  `renpy/display/core.py`), pictures shown since the last wait
  included. So in shape 2's first two forms the dissolve runs from the
  picture shown just before, which is its first frame.
- A bare `with dissolve` statement starts from `old_scene`, the screen
  last shown at an interaction (set at the end of each interaction), so
  a picture shown and replaced between is never seen.

The user's decisions (2026-12-13):

- **Scope.** The five shapes; all of docs/future.md's "Ren'Py pace
  details left after Phase 66", the shake delay included; and a
  `kinetic report` list of stops with no line, the check the agent
  wrote by hand.
- **Transitions start where Ren'Py starts them.** A picture shown just
  before a statement with a `with` clause, different from the screen
  at the last wait, becomes an item with `moveOn: 0`: it shows for no
  time and is the transition's first frame. A picture before a bare
  `with` statement, or covered before anything waits, leaves no item.
  This differs from the agent's request (no item, the transition
  starting from the last stop's picture), so the closer's message to
  converting agents explains it.
- **Speaker-name styles are not wanted.** A name's bold, italic, size
  and font are the player's UI, set by a game for every speaker alike
  (`gui.name_text_size`, the `say_label` style); a speaker's colour is
  the one per-character signal and `nameColor` carries it. Phase 66
  item 8b's sample had 2 tagged names in 16,084 Character definitions
  (one game, colours only); a count of loose scripts (2026-12-13) found
  1,487 `who_color` and no `who_bold`, `who_italic`, `who_size` or
  `who_font`. The entry moves to docs/future.md's "Not wanted"; a name
  in several colours keeps one.

The orchestrator's choices, within those decisions:

- **The screen at each wait is what counts.** An item is made for what
  Ren'Py shows at a wait (a line, a pause, a menu, a `with`), plus the
  start of a paired `with` (above). The screen states between waits
  leave no item. Items 1 to 5 apply this rule to each shape; each item
  finds why 1.21.0 missed its shape and fixes the cause, not the one
  case.
- **A decision's bare `after` picture moves on at once.** Where Ren'Py
  shows no wait between the picture and what the decision leads to (a
  `follows` decision's arm's first line, or a `menu` with no prompt
  line, shown over the picture), the picture gets `moveOn: 0`. The
  format already shows a route's first line over its decision's
  `after` picture, so no new field is needed.
- **`delay`** on `shake` is the new field: seconds (at least 0) from
  when the item shows to when the shake starts. A player older than
  1.22.0 ignores it and shakes as the item shows, as 1.21.0 does.
- **Version.** A new optional field and a new report section: the phase
  closes as the minor 1.22.0; `schemaVersion` stays 1.

1. A decision's bare `after` picture (shape 1). The converter gives a
   decision's `after` item `moveOn: 0` when it is a picture with no line
   and Ren'Py shows the next thing with no wait: a `follows` decision's
   arms (Ren'Py says the arm's first line over the picture) and a
   `menu` with no prompt line (Ren'Py shows the menu over it at once),
   where 1.21.0 stops there. A
   passed outcome, with no arm, goes on to `continueAt` over the same
   picture. Check the player with a timed `after` item: reading on
   enters the route with no key (Play all routes off) or shows the
   choice screen at once (on); the wheel back from the route's first
   line, a bookmark and a resume land on the stop before; the map's
   route rows still enter the route. Tests: extract tests of a
   `follows` chain after a bare picture, with and without an `else`
   arm, and a menu with no prompt after a bare picture; machine unit
   tests of the timed `after` item; a scenario part on Chrome and
   WebKit; the corpus count of bare `after` pictures before and after.
1b. A bare `pause` keeps its stop (a lead of item 1). `show x`, a bare
    `pause` (or `renpy.pause()` with no delay), then a line makes one
    item, the picture with the line, where Ren'Py stops on the picture
    alone at the `pause`: an untimed pause does not emit the picture
    waiting on it. It becomes the picture's own item, a stop, with the
    line after it over the same picture. Tests: extract tests of `show`,
    `pause`, a line; of `scene`, `pause`, a line; of a line, `pause`, a
    line (no new picture: no new item); the corpus count of such pauses.
2. Transitions start where Ren'Py starts them (shape 2). As decided: a
   picture shown just before a statement's `with` clause, when it
   differs from the screen at the last wait, is an item with `moveOn:
   0` that the transition runs from; only the screen at the `with None`
   counts, so earlier pictures since the wait leave none. A picture a
   bare `with` statement replaces, or one a covering `show` (the
   converter's cover test) hides before anything waits, leaves no item.
   Tests: extract tests of `show c`, `show b with Dissolve(0.05)`; of
   `hide a`, `show c`, a sound, `show d with dissolve`, `hide c`, `pause
   0.3`; of four pictures in a row each shown just before a `show ...
   with dissolve`; of `show c`, `hide a`, a full-screen animation, a
   line; of `show c`, `show d`, `with dissolve` (no item for `c`);
   renpy_demo's golden; the corpus count of bare pictures before a
   paired `with`, before and after.
2b. The rest of item 2's rule (leads of item 2). Shapes item 2 left
    with a bare stop: `hide x with Pause(t)` after an un-waited `show`;
    a video, cutscene or `movie` replacing an un-waited picture; a
    transition given as a layer dict (`with {"master": dissolve}`),
    whose clause item 2 reads only for the master layer; a screen
    re-shown equal to the last one before a `hide` clause. Each follows
    item 2's rule: the first frame of a paired `with` (`moveOn: 0`), no
    item where nothing shows it. Tests: an extract test of each; the
    corpus count before and after.
2c. Item 2b's leftovers (leads of item 2b). A picture the reader saw
    before a cutscene, repeated after it, and then a menu straight
    after is still a stop on the repeated picture; by item 1's rule it
    moves on at once, as the picture no one saw before the cutscene
    now does. `_layer_dict` in `presentation.py` treats a `{None: t}`
    key as deferred, but Ren'Py runs that entry at once as a plain
    `with`, so its seconds belong in the next item's `moveOn` as any
    `with`'s do. Tests: an extract test of each; the corpus count
    before and after.
2d. A `show` with a clause after a cutscene (leads of item 2c). After a
    `renpy.movie_cutscene`, Ren'Py shows the scene again and the next
    clause runs from it. A picture the movie covered, then `show <the
    same picture> with dissolve`, gives a `moveOn: 0` item and a second
    item of the same picture with the dissolve, where Ren'Py shows the
    picture once, dissolving from the screen after the movie. A seen
    picture's repeat, then `show x with dissolve`, gets no first frame,
    so the dissolve runs from the video item. Both follow item 2's rule:
    the screen after the movie is the clause's first frame (`moveOn: 0`),
    and the clause showing that same picture again makes one item. Tests: an extract test of each; the
    corpus count before and after.
2e. A moving picture shown again onto itself (a lead of item 2d). Item
    2d's one item for a clause that shows the same screen again also
    takes an animation or video shown again with a clause (after a
    cutscene, or `show m`, `show m with dissolve`, a line). Check in
    Ren'Py's source whether showing the same Movie or ATL image again
    restarts it or plays on, and make the item match: one item that
    plays on, or the first frame and an item that starts again. Tests:
    an extract test of each; the corpus count before and after.
2f. Moving pictures shown again restart (leads of item 2e). Ren'Py's
    `show` of an ATL image starts a new copy from its first frame, and a
    Movie image shown again plays its file again on its one channel.
    Three shapes miss that: an animated sprite shown again with a clause
    after a line or a cutscene (`put_sprite` sees no change and drops
    the clause, where Ren'Py dissolves to the restarted sprite); a Movie
    image, or an ATL scene picture, seen at a line and shown again with
    a dissolve, which gets a dissolve between two items where Ren'Py
    cuts (a Movie's both sides draw one channel; an ATL repeat restarts
    under the `with None`); `show x at t` given again, which restarts
    the ATL motion `t` where a bare `show x` keeps it. Each follows
    Ren'Py's source. Tests: an extract test of each; the corpus count
    before and after.
2g. A channel Movie shown again plays on (a lead of item 2f). A Movie
    image with a `channel` and no `play`, fed by `play movie`, has no
    file of its own to replay, so shown again Ren'Py's channel plays on
    (`_play` is None; no `config.replay_movie_sprites` replay). Item
    2f's rule gives it an item that starts the video again; it should
    carry on (`continues`). Tests: an extract test; the corpus count
    before and after. Leads with no corpus case that need a format
    change go to docs/future.md, not to new items.
3. A bare `hide` before a `jump` at a route's end (shape 3). Find why
   Phase 66 item 2's rule across the jump misses a `hide` ending a route
   before its join (the route's `end`, a join reached by several
   routes, a target reached by fall-through too) and fix it: no item
   when the next statement that waits shows its own picture. When it
   shows none, the black is that line's picture, so it stays as an item
   with `moveOn: 0` (Ren'Py says the line over black, with no stop on
   it). Tests: extract tests of a route ending `hide x`, `jump join`,
   the join opening on a `show` and a line, and on a line alone; a
   `hide` then `return` from a called label; renpy_demo's golden; the
   corpus count before and after.
4. Two transitions in a row (shape 4). A dissolve or fade to black
   followed, before any line, by another `with` folds into the second
   item's transition where the result is exact: `hide a with
   dissolve`, a black picture, `show b with fade` gives `b` a `fade`
   with `out` the dissolve's seconds, `hold` the fade's `out` plus its
   `hold`, `in` its `in`. Where no fold is exact, the item between
   gets `moveOn` its transition's length (Phase 66's rule for `with`
   waits). The same at a route's end (a lead of item 3): a route ending
   `show black with fade` before a join or shared span opening on
   `scene ... with fade` is a bare stop today (16 in one corpus game).
   Tests: extract tests of a dissolve to black then a fade, then a
   dissolve, then a `Dissolve(2.0)`, and of the route-end form; a timed
   `openGame` trace of the first with no key.
5. A tag replaced before anything waits (shape 5). `show x`, `show x at
   t`, a line makes one item, the second state; `show x`, `hide x`,
   `show x at t`, a line makes no black item. Tests: extract tests of
   both, with a sound between, and with a paired `with` on the last
   `show` (item 2's rule decides); the corpus count before and after.
6. Waits a `with` adds that `moveOn` misses (docs/future.md, pace
   details). A bare `with dissolve` after the picture's own `with` (`show
   a with dissolve`, `with dissolve`) adds its time to `moveOn`, as
   Ren'Py waits for it. A chain of `Pause`s alone
   (`MultipleTransition([False, Pause(1), True])`) is a timed pause
   (Phase 66 item 3's rule). `show x with dissolve`, `hide x with
   dissolve` with no earlier `with` makes `x` an item with `moveOn` its
   dissolve, the `hide`'s dissolve the next item's transition, where
   1.21.0 drops `x`. Tests: an extract test of each; the corpus count of
   each shape.
7. More flip-books (pace details). Pictures shown only by a `with`
   (Phase 66 item 2's timed items) can be flip-book frames, and a run
   whose frames share the same sprites (the same sprites on each frame,
   unchanged) becomes an animation item as Phase 66 item 4's runs do; a
   run whose sprites change stays timed items. Tests: extract tests of a
   run of `show f with dissolve`, `pause 0.1`; of a run over one
   unchanged sprite; of a run whose sprite changes (timed items); a
   `kinetic media rebuild` round trip; the corpus run counts before and
   after.
8. Under a covering picture (pace details, Phase 66 item 4b). Each of
   1.21.0's gaps, drawn as Ren'Py draws it: a `show` of a tag under the
   cover stays under it until the cover goes, where 1.21.0 draws it over
   the cover; a sprite whose `zorder` puts it above the cover shows over
   it, where 1.21.0 drops it while the cover shows; `screen_key` counts
   what is under a cover; a change under a cover just before a menu mark
   is seen by the routes; a cover at a join of different pictures goes
   back to the picture each reader's route left, not to black. Tests: an
   extract test of each; renpy_demo's golden.
8b. A cover at a join hidden to each reader's picture (a lead of item
   8). Item 8 gives such a cover's items `carries: false` and its `hide`
   a `text` item with `layers`, so each reader sees the picture their
   route left; the validator's backdrop check warns on that `text` item
   right after the `carries: false` cover (one corpus case). The check
   accepts it where the item is meant so, and a timed `openGame` walk of
   each route through the join shows the route's own picture at the
   `hide`, in Chrome and WebKit. Tests: the validator's case; the walk.
9. Escapes and tabs as Ren'Py reads them (pace details, Phase 66 item
   7). Escapes Ren'Py reads as the bare character (`\t` as `t`, `\'`
   inside `"..."`, other unknown ones) lose their backslash, `\%` is
   read as `%%` and shown as `%`, and a tab beside a line break in a
   one-quote string is kept as Ren'Py keeps it, in lines, prompts,
   choice texts, speaker names and translations alike. `--previous`,
   `ids match` and PO imports still match texts converted before.
   Tests: extract tests of each escape, a translation; `ids match`
   against a folder converted by 1.21.0; the corpus count of lines
   changed.
9b. `%(name)s` fields in text (a lead of item 9). Ren'Py formats say
   and menu text with `%` under `config.old_substitutions`, so
   `%(name)s` shows the store's value, as `[name]` does (one corpus game,
   1,524 lines and 6 menu texts). The converter fills them as it fills
   `[name]` fields (docs/extracting.md, "Variables in text"): the same
   values, `--values`, the same report of one it cannot work out, and
   `%%` still one `%`. Tests: extract tests of a `%(name)s` from a
   `default`, from `--values`, one unknown, beside `%%`; the corpus
   count.
10. A shake after its dissolve (pace details). `delay` on `shake`, as
    decided: format, schema, validator, `folder_model.py`, the player
    (the shake starts `delay` seconds after the item shows; a landing or
    a skip shows no shake, as now; a timed item's `moveOn` already counts
    the shake), `export`, `upgrade`; the converter sets it to the
    transition's seconds where Ren'Py shakes after the dissolve (`show x
    with dissolve`, `with hpunch`) and leaves it out where the shake is
    part of the transition. docs/content-format.md (Shakes) and
    docs/player.md. Tests: validator tests; render unit tests of the
    delay; an extract test of each order; a scenario check on Chrome and
    WebKit.
11. Stops with no line in `kinetic report`. A section listing each item the
    reader stops on with no non-empty `text` and no `moveOn` (by type, with its
    route and the line before it), counted per type, in the text and `--json`
    output; CREATE.md, "Checking a conversion: kinetic report", says what such
    a stop is and which are the game's own (a bare `pause`, a picture shown
    with `with` then `pause`). Tests: report tests on a folder with each kind
    and with none.
11b. A cutscene moves on when its movie ends (a lead of item 11).
    `renpy.movie_cutscene` returns when the movie ends (or a click skips
    it) and the story goes on, but its `video` item has no line and no
    `moveOn`, so the reader presses a key on the held last frame where
    Ren'Py never stops. The cutscene's item gets `moveOn: "media"`
    (the converted demo's `clip-049` is one). Tests: extract tests of a
    cutscene before a line, before a menu and before a bare `pause`;
    the corpus count of cutscene items.
11c. No stop on a picture a cutscene covers (a lead of item 11b). A
    picture shown just before `renpy.movie_cutscene` with nothing
    waiting on it (`scene black`, then the call) becomes a stop with no
    line, and so does one between two cutscenes; the movie covers it at
    once, so by item 2b's rule it leaves no item (its `with`, if any,
    still runs and waits). Tests: extract tests of `scene black` before
    a cutscene, between two, and with a `with dissolve` clause; the
    corpus count.
12. Fixtures and docs. `fixtures/renpy_demo` gains a picture before a `follows`
    chain, a picture before a paired `with`, a route ending in `hide` and
    `jump`, two transitions in a row, a tag replaced before a line and a shake
    after a dissolve; `fixtures/demo` gains a delayed shake. The orchestrator
    converts the reporting agent's game into `.tmp/` (the game only read) and
    counts its stops with no line before and after, kept out of the repo's
    text. CREATE.md, docs/extracting.md (including the sprites section's
    "Items" bullet, which still says a sprite change with no line shows bare,
    item 2b's lead), docs/content-format.md, docs/player.md and the CHANGELOG;
    package-proof.
12b. Demo motion that shows (the user's demo check). The small hours'
    zoom (`show bg-yard at push_in`) and the closing `with vpunch` both
    move `bg-yard`, a plain vertical gradient, so neither shows on
    screen. Each moves a picture with detail instead (the street, or a
    new generated picture), and each dissolve in the two labels joins
    pictures that differ, while every converter case the scenes test
    stays (the two shows of one tag as one item, the first frame, the
    shake after a dissolve). Tests: the golden and the counts that
    follow it.
12c. Scenarios that walk the longer demo (a lead of the closer's
    `verify:full`). Item 12's `pace-shake` lengthened fixtures/demo, and
    walks with fixed limits fall short: navigation's Space during skip
    (the wheel back to `intro-title`, 40 steps) and the branch map's
    paused skip burst and bookmark card in `menus`, on both engines.
    The walks get limits that follow the demo. videosound's unlock key
    on WebKit (3 frames out of step) also failed twice; it is checked
    against 1.21.0's player and fixed if Phase 67 caused it.
13. Phase-closer: full suites through `npm run verify:full`; VERSION
    1.22.0, the CHANGELOG dated, tag v1.22.0, `main` fast-forwarded, the
    wheel attached to the GitHub release, the Pages demo republished.

Sequencing: 1 -> 1b -> 2 -> 2b -> 2c -> 2d -> 2e -> 2f -> 2g -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 -> 8b -> 9 -> 9b -> 10 -> 11
-> 11b -> 11c -> 12 -> 12b -> 12c -> 13, serial: items 1 to 9 change the converter's timeline in the same
files, item 10 changes the format and player and item 11 reads what the
others produce.

## Phase 68: Free-roam games unfolded into one story (2026-12-16, the user)

docs/future.md's "Free-roam stories" entry (requested 2026-11-27): about
409,000 story lines in 40 corpus games are reached only through free-roam
navigation (map and room screens, label names built at run time, loops,
event objects), the largest loss in converting the corpus. The user asked
for the phase to be informed by every free-roam game in the corpus, for a
coherent linear story with no constant trips back to a hub, and with no
story state in the player: Kinetic is a viewer, so the converter unfolds
the game's state into an order and the reader picks only where the game
really branches. One hope: converting every episode of the one free-roam
game a converting agent converted by hand, at great cost, automatically.

docs/free-roam/ holds the 2026-12-16 survey (115 folders, about 85
distinct games, 36 of them free-roam or partly free-roam): one file per
story shape or problem, the candidate approaches and the decisions below.
Its main finding: in 22 of the 25 fully free-roam games a linear story
sits under the hub (quest chains, per-character ladders, progress
counters); the hub's freedom is mostly the order of independent chains,
waiting, grind and empty visits, none of which changes what the reader
reads.

A converting agent's ninth round of requests (2026-12-16, on 1.22.0,
kept in its own workspace) came in as the phase was planned: a fight
mini-game and a room of activities read in a row (both free-roam shapes
this phase unfolds), a menu lost to a loop only a screen's `timer` ends,
`_in_replay` not read as false, `getattr(persistent, ...)` not read, a
default name filled from `_("...")` left untranslated, and a later
episode's questions about an earlier episode's choices.

The user's decisions (2026-12-16):

- **Static analysis.** The converter learns scenes, gates and effects by
  reading scripts, screens and data files and evaluating conditions,
  with adapters for the frameworks the corpus repeats. Recording the
  real engine waits for a later phase, only if a wanted game defeats
  static analysis.
- **Unfolded, as now.** The output is an ordinary story in today's
  format: no hub, no story state, no format change.
- **By story day.** Parallel chains interleave by the game's simulated
  days: each day, every chain that can move takes its next step. The
  hints file may pin scenes or ask for one chain at a time.
- **Order only reorders.** No corpus outcome depends on order alone, so
  an any-order set is laid out in one order, its order-aware lines
  resolved along it. A pick from a pool (a job board filling 4 slots from
  5 jobs) is the game's own choice: a decision the converter makes
  itself, its labels from scene names unless the hints file renames
  them.
- **Reader-fed values** (a stance or corruption meter built from many
  picks) get a decision at each threshold, worded by its condition, as
  linear games get now. No per-game policy.
- **Global switches** become one merged layout: the switch is a
  decision; scenes every version has are laid out once; each scene only
  some versions have is a decision following the switch, the other
  versions passing it. Every version by default; the hints file may drop
  versions. docs/future.md's "Shared spans reached through calls or
  ending in a rejoin" is not a prerequisite.
- **New content only.** Ladder steps and tier variants once each, in
  order; first visits and repeats with new text kept; a grind instance
  kept only when it shows a line or picture no kept instance showed,
  kept chores on different days; each random pool member once, one per
  day it could be drawn; a roll or minigame takes the outcome that moves
  the story on. Empty visits, refusals, plain repeats and losing
  outcomes are dropped, and every dropped line is reported by kind.
- **The hints file** may say only these (any other key refused, named;
  no full scene order): the entry (start state, questionnaire answers,
  which build a later episode goes on from, which earlier decision a
  later episode's question follows); settings (each content
  toggle and edition flag); variable classes guessed wrong; interleaving
  (one chain at a time, pins); single scenes to keep or drop and the
  outcome a pool or minigame takes; prompts and labels for decisions the
  converter makes; versions of a global switch to drop; the framework
  adapter; an opt-in branch rule (a menu becomes a decision only where
  its options show different pictures).
- **Closed sets in rounds.** A closed any-order set (a room the story
  stays in until every item's scenes are read, then an exit) becomes
  rounds of today's follow-first choice: round N offers each item's Nth
  scene, so no item's scenes play back to back and the reader picks the
  order within each round. A set whose lines or effects depend on the
  order is laid out in one order instead. Open hubs and parallel chains
  still unfold by story day.
- **Refusals dropped**, escalating ones too, reported as `refusal`; the
  hints file's keep key brings one back, placed after the round in which
  its gate first holds.
- **The agent's requests** are items of this phase: the four that need
  nothing the phase builds come first (items 1 to 4), so they land
  before the free-roam work; the fight, the room and the episodes'
  questions are in the items that build their shapes.
- **Scope**: docs/free-roam/approaches.md's steps 1 to 5. The coverage
  report, literal screen hubs, the simulation, global switches, and the
  framework adapters, the run-time hook engine of the hand-converted
  game and its sibling included.

The orchestrator's choices, within those decisions:

- **Automatic.** The walk unfolds a free-roam layer wherever it finds
  one (a hub screen the story shows, a dispatcher label, a computed jump
  over day or step names, an adapter's objects); `--hints FILE` is
  optional. A partly free-roam game's linear parts convert as today.
  `--previous` keeps the ids of what matches a shipped folder.
- **Scene units.** A scene is a label, or an arm of a label's `if`
  chain, that a hub, dispatcher or adapter enters. Its gate is the
  condition under which the game offers it, its effects the
  assignments it makes. Its lines are laid out by today's walk, so menus,
  conditions, sprites, sound and pace inside a scene convert as in a
  linear game.
- **Variable classes.** Each variable a gate reads is classed by how
  the game sets and tests it: clock (day, time slot, weekday), progress
  (set once per step, tested by equality or order), resource (raised by
  repeatable scenes), disposition (moved by menu picks), switch (set
  once by a menu, tested across scenes), random, setting (a toggle, an
  edition, persistent data) or cosmetic. The class decides the
  treatment above; the ledger lists each variable's class and why.
- **Loops the reader drives.** A screen loop whose buttons move a counter
  the reader controls (punch or give up, up to a count) is no minigame
  of chance: it unfolds as a state machine, one decision per state that
  leads anywhere new, states that play the same thing joined.
- **Settings.** Content toggles take their hints value, else all content
  on; persistent data takes its starting value (a first playthrough);
  editions the fullest, options marked disabled unreachable. Save
  migration blocks and gallery replay labels are left out of the story
  and reported, not walked as paths.
- **Episodes.** Builds convert together as episodes of one game, as
  today (CREATE.md, "Several episodes, one game"), each build's
  simulation starting from the previous one's simulated end. A later
  build's questions about an earlier build's choices follow that
  build's decision when the hints file maps them, else stay the
  decision they are; a build converted alone takes its entry state
  from the hints file.
- **Coverage.** Every say line of the project ends the run classed as
  placed (its item ids), dropped (the reason) or unreached (where the
  walk stopped short), for linear games as well; it is how each item and
  the corpus pass are measured.
- **Tests without game names.** Each shape gets a small generic Ren'Py
  project under `fixtures/free_roam/`, built for the shape and converted
  in tests. The orchestrator measures corpus games in `.tmp/` only (the
  games only read, no archive lookup), and records counts per class with
  no game named.
- **Version.** A new converter option and converter behaviour; no format
  or player change: the phase closes as the minor 1.23.0.
  `schemaVersion` stays 1.

1. A menu lost to a loop a timer ends (the agent's request 3). A choice that
   jumps into a label that jumps to itself, a loop that only a shown screen's
   `timer` action ends (`Jump` to a label, or `Hide` and `Jump`), no longer
   makes its menu rejoin and read in a row: the menu stays a decision, and that
   choice's route reads the looping labels once and goes on where the timer's
   action jumps. The screen's `timer` and text, not converted, are listed in
   the ledger and by `kinetic report`. Tests: extract tests of such a menu, of
   a loop with a timer that only hides its screen, and of a loop with no timer
   (as now); the corpus count of menus kept.
1b. A timed choice's time-out (a lead of item 1). The common timed-choice
    recipe sets `$ timer_jump = "label"`, shows a countdown screen whose
    timer runs `Jump(timer_jump)`, then opens a menu: a reader who lets
    the time run out goes to that label (4 corpus games, 6 timers). A
    timer's `Jump` of a variable reads the variable's literal value at
    the `show screen` (as item 1 reads a literal), and a timer in a
    screen included with `use` counts as the screen's own. Where such a
    timer is running when a menu opens and its label is not one of the
    menu's choices, the time-out is one more route of that menu,
    labelled in the converter's words "(Let the time run out)",
    translated as the condition words are, its content the label's.
    Tests: extract tests of the recipe, of a `use`d screen's timer, of a
    variable with no literal value (as now); the corpus count of menus
    gaining a time-out route.
1c. A custom timed-choice screen and a countdown shown by `call screen`
    (leads of item 1b). Some games give a menu its own choice screen with
    a time limit and a time-out label as arguments (`menu
    (screen="timed_choice", t=2, r='label'):`), and some show the
    countdown with `call screen`, so item 1b's search stops there. Both
    get the time-out route as item 1b's does, where the label is a
    literal or a value the walk knows. Tests: extract tests of each form
    and of a label with no known value (as now); the corpus count of
    menus gaining a time-out route.
2. `_in_replay` is false (request 4). The walk reads `_in_replay` as `False`,
   as it is in the story: an `if _in_replay:` block is passed over, and what it
   sets leaves the variable's value as it was, so a chain on that variable can
   follow its menu. `renpy.end_replay()` stays passed over. Tests: extract
   tests of a menu, a replay label's `if _in_replay:` block and a chain that
   then follows the menu; the corpus count of chains that became `follows`.
2b. A chain with no `else` whose arm jumps away, and `pass` in label flow
    (leads of item 2). A words chain on an object's attribute (`if not
    obj.done:` with no `else`) whose arm jumps away lost the lines after
    the chain on the path that skips it (1 say line in the corpus):
    those lines are the missing `else`'s route, as for any other chain.
    A `pass` in label flow is passed over without a report, as an empty
    choice block is. Tests: extract tests of each; the corpus count of
    lines gained.
3. `getattr(persistent, ...)` read (request 5). `$ x = getattr(persistent,
   'NAME', DEFAULT)` is read as `persistent.NAME` where the walk knows that
   value, else as `DEFAULT`, for `[x]` fields and conditions alike
   (docs/extracting.md, "Variables in text"). Tests: extract tests of a known
   and an unknown persistent value, and a field filled after each; the corpus
   count of fields filled.
4. Fields filled from `_("...")` in each language (request 6). A field whose
   value is a `_("...")` text shows that text's translation from each
   language's `strings` block in that language's file, as a menu choice's text
   does; with no translation the language shows the text as written. Tests:
   extract tests with a `translate LANG strings` block, a field with no
   translation, and a PO export of the result.
5. The coverage report (docs/free-roam/approaches.md step 1). The extract run
   classes every say line of the project (`.rpy` and decompiled `.rpyc`,
   archives included): placed, with the item ids showing it; dropped, with the
   reason (a kind list that later items extend: grind, empty visit, refusal,
   repeat, losing outcome, setting, gallery copy, save migration, dead code);
   unreached, with the label and the reason the walk stopped (a screen action,
   a computed name, a loop with no literal entry, an object). The ledger's
   `coverage` holds it; the summary prints the counts per class and per reason;
   `kinetic report` prints them from the folder's build ledger, in text and
   `--json`. docs/extracting.md and CREATE.md ("Checking a conversion"). Tests:
   extract tests on fixture projects with each class and reason; a report test.
   The orchestrator records the corpus baseline per game class (free-roam,
   partly, linear) before any later item.
6. The fixture projects (`fixtures/free_roam/`). One small generic Ren'Py
   project per shape, each with its expected story written down beside it (the
   order, the decisions, what is dropped and why): a map screen with literal
   jumps; a visit-all set with order-aware lines; a job board pool; parallel
   chains on a day and time-slot clock; a ladder with a repeating last step;
   grind with one new-picture instance; empty visits and refusals; a closed
   room of activities with per-activity scenes and a locked exit with
   escalating refusals; a fight loop the reader drives on a counter; a random
   pool; a minigame; a reader-fed meter with thresholds; a local and a global
   switch; a content toggle, a save-migration block and a gallery replay. Later
   items convert them; this item adds the projects, a builder test that each
   parses, and their coverage baseline under item 5.
7. Literal screen hubs (step 2). A screen the story shows (`call screen`, or
   `show screen` then a pause or interaction) whose buttons carry literal
   `Jump`, `Call`, `Return` values or `SetVariable` then `Return`, with their
   `showif`, `if` and `sensitive` conditions: the walk follows each target, a
   `Return` value through the chain on `_return` after the call (no empty arm
   read as a line of the condition's words). A closed visit-all set (an exit
   offered once every item's scenes are read) becomes rounds of follow-first
   choices: round N offers each item's Nth scene (a counter per item picking
   it), a round of one plays it with no choice, a menu inside an item's scene
   stays a decision and a later scene's test on it follows it, and the exit's
   content follows the last round. A set whose lines or effects depend on the
   order is laid out in one order instead (screen order, round by round), each
   order-aware line taking the branch the flags along that order give. A hub
   button that only leads back to the hub, and refusals offered before the exit
   opens, are dropped and reported (`refusal`). A loop the reader drives (the
   buttons move a counter the reader controls, scenes at counts, an exit by a
   button or a count) unfolds as a state machine: one decision per state that
   leads anywhere new, states that play the same thing joined, each way out
   reachable in its own order. A pool pick (a slot filled from options that
   shrink as they are picked) is one decision per slot, the options those not
   yet picked, later lines about a pick following it; labels from scene names.
   A hub `call screen` whose countdown jumps to a variable gets that time-out
   as a fork alternative (a lead of item 1c). The walk already reads a shown
   screen's literal targets one after another (item 6's finding), so refusals,
   empty visits and repeats come out placed today: this item lays them out and
   drops them. An order-aware branch the laid-out order skips is dropped as a
   new kind, `other order`, added to `coverage.DROPPED_KINDS` (a lead of item
   6). Tests: the fixtures' hubs, the room in rounds (and in one order with an
   order-aware line), the fight loop (each of its ways out), the pool; the
   corpus count of lines moved from unreached to placed in the partly free-roam
   games.
7b. Screen hubs as the corpus has them (leads of item 7). Item 7's layouts
    moved no corpus line: real hubs have several ways in (about 480 hubs),
    `Function`, `If`, `Show` or custom actions, buttons made by `for` loops,
    buttons that only `SetVariable` and change what the screen shows, and most
    `screen action` unreached lines (about 374,000) sit behind screens the walk
    never shows. First measure which of these forms holds the most unreached
    lines per game class, then read the literal ones: a hub with several ways
    in laid out once per distinct state its ways in carry and joined where they
    agree; `for` loops over literal lists; `If(test, Jump(...), ...)` and other
    standard actions with literal targets; `SetVariable`-only buttons as state
    changes inside the hub; a screen opened by a button, key or overlay of a
    screen the story shows. Forms that need the clock go to item 9 and
    game-specific code to item 14, each recorded there. Tests: a small generic
    project per form read; the corpus count of lines moved from unreached to
    placed per class.
7c. Choice screens shown inside a block (a lead of item 7b). A choice screen
    shown inside an `if` arm or a menu choice is not laid out, so its labels
    stay unreached (225 say lines in one corpus game); lay it out where it
    stands as item 7b lays out one at a label's top level. Tests: a choice
    screen in an `if` arm and in a menu choice, each walked to the end; the
    corpus count.
8. The scene model. Scene units, gates and effects; variable classes as chosen;
   computed label names (`jump expression`, `call expression`, `renpy.jump` of
   a joined string) resolved over the values the variables can take; condition
   strings the game runs through `eval` read as conditions; dispatcher labels
   (a chain of tests that jumps to the scene for the day and slot) read as
   gates. The ledger lists the scenes, gates, effects and each variable's class
   and why. No layout change yet: the item's output is the model, checked on
   the fixtures. Tests: model tests of each gate and effect form, each class, a
   computed name, an `eval` string, a dispatcher.
9. The simulation by story day (step 3). From the entry state the converter
   advances the clock day by day: each day, each chain whose next scene's gate
   can hold plays it, resources taken as met, waiting gates (a time slot, a
   weekday, a delay) passed by moving the clock. Ladders unfold step by step,
   tier variants in ascending order, first visits and repeats with new text
   kept, grind kept per the new-content rule with kept instances on different
   days, empty visits and plain repeats dropped, every drop classed in
   coverage. The run ends when no gate can hold any more; scenes never reached
   are reported unreached with the gate that failed. The walk's reading of a
   kept free-roam screen's literal targets one after another, whatever their
   day or progress tests, gives way to the simulation (a lead of item 7b). Item
   8's model stops at 4,000 paths per root ("too many ways through the labels",
   27 free-roam games, mostly phone and message webs) and does not follow a
   jump to a label written inside a block: the simulation cuts paths by the
   clock and follows such jumps into the rest of their block (leads of item 8).
   Tests: each fixture laid out as its expected story; a game whose chains need
   a cross-chain gate; a step only grind reaches; the corpus count per class.
9b. Free-roam worlds entered by other ways (leads of item 9). Item 9's run
    plays no hub or dispatcher in the corpus: each stops at an earlier limit
    first. A loop the story enters at a label other than its hub, or one that
    holds `label start` ("nothing outside it leads into it", 115 dispatchers
    and 517 hubs); a hub screen shown inside an `if` arm or a menu choice
    (1,544 hubs in 23 games, the largest); a way in from a screen's button or
    an `if` arm's jump (18 dispatchers, 380 hubs). Play each by story day from
    where the story enters it. The hub stage's extra attempts add up to 52 s on
    the largest games: bring the stage back near its time at item 8. Tests:
    each form, from a synthetic project, played by story day and walked to the
    end; the corpus count per class, the games whose placed lines move sampled
    with `kinetic check` and read with `kinetic export`.
9c. Worlds entered at several points of the story (leads of item 9b). Item 9b
    lifts item 9's blockers, but no corpus hub or dispatcher is played yet:
    each stops at a later limit. The largest is a world the story enters from
    several places with values the earlier play left and the world does not set
    again (387 hubs in 20 games, 44 dispatchers): carry the walk's state at
    each way in into that way in's run, so each entry plays from the values the
    story brings. Next, a computed `jump expression` into the world (149 hubs,
    21 dispatchers, more under item 9b's other blockers) whose names item 8's
    model resolves: take each resolved name as a way in. Rooms worlds whose
    room values are unknown at the way in, or whose choice menu jumps away, and
    worlds entered from another screen's button, where they follow from the
    same state. Tests: a world entered twice with different earlier values,
    each played from its own; a world entered by a resolved computed jump; the
    corpus count per class, the games whose placed lines move sampled with
    `kinetic check` and read with `kinetic export`.
10. Decisions in the unfolded story. The game's own menus inside scenes stay
    decisions. A gate or line on a reader-fed value is a decision at the
    threshold, worded by its condition (the existing words decision). A local
    switch is a decision where the game sets it, the arc's later scenes
    following it. A global switch is simulated per version and the versions
    merged into one order: shared scenes once, version-only scenes as decisions
    following the switch with `when` routes and the other versions passing at
    `continueAt`, a scene the versions order differently copied per version.
    Item 9c left free-roam worlds kept for this item (leads of item 9c): a way
    in where the reader picked the value the world reads (23 hubs, 29
    dispatchers), a hub button whose test reads a value the converter does not
    know (690 hubs in 35 games), and a menu inside a world whose choice jumps
    away (38 hubs, 28 dispatchers); play each by story day with the reader's
    pick as a decision. Tests: the fixtures' meter and switches; a three-way
    switch; versions ordering a scene differently; `kinetic check` walks of
    each with `--steps all`.
10b. Menus that leave a world, and chains a world cannot tell (leads of item
    10). Item 10 plays a world once per reader-picked value and merges the
    versions, but changes no corpus game: no corpus world is kept only for a
    reader-fed value. Still kept: a menu inside a world whose choice jumps away
    (39 hubs, 28 dispatchers), which needs the run to fork on the reader's
    pick, each choice's way out a route; and an `if` chain inside a world on a
    value the converter cannot tell there (56 hubs, 55 dispatchers): class the
    values these read and play those a reader feeds per pick as item 10 does,
    leaving random draws to item 11 and progress values the flow cannot reach
    to item 14. A way in whose value is a loop counter or a return target with
    more than six values (23 hubs, 29 dispatchers) is played per value where
    the values are known. Words decisions on numeric versions read as a range
    where the values are consecutive, not `in (...)`. Tests: each form from a
    synthetic project, walked to the end; the corpus count per class, the games
    whose placed lines or decisions move read with `kinetic export`.
11. Random pools, rolls and minigames. A pool's members once each, one per day
    it could be drawn; a roll that gates story takes the outcome that moves the
    story on; a minigame of chance or skill keeps its win line and drops the
    loss, reported (a loop the reader's own picks drive is item 7's state
    machine). Cosmetic random choices (music, a passer-by line) take the first
    value; today such a field is kept as written, so this item builds it (a
    lead of item 6). A quiz minigame shown by `call screen`, its hotspots
    returning values and a countdown `use`d in it, is read as a choice with the
    time-out (a lead of item 1c). A scene that shows a minigame screen over a
    free-roam world (`show screen`, a photoshoot and the like) keeps the world
    as before (about 350 in the corpus, a lead of item 9b): read the minigame
    so the world plays. Tests: the fixtures' pool and minigame; a shuffle bag;
    an encounter chance on a chain step.
12. Settings, editions, episodes. Toggles, persistent data, editions, save
    migration and gallery copies as chosen; a gallery's copy of a scene counts
    as dropped (gallery copy), not unreached, including a label reached only by
    a gallery `Replay(...)` action, and arms on a setting's `persistent` value
    are classed `setting`, not `block not read` (leads of item 6). Episodes as
    chosen: each build's simulation starts from the previous build's end; a
    later build's question about an earlier build's choice follows that
    decision when the hints file maps it, else stays a decision; an entry
    questionnaire of a build converted alone is a decision at the start unless
    the hints file answers it. Quick-time menus inside chains on a setting,
    `renpy.variant(...)` or `persistent.X` are reached through those chains'
    settled values (a lead of item 1c: 12 such menus in one game). Gallery
    buttons are told by name today (a screen named for a gallery or replay, a
    label named for a replay; item 7b); this item replaces that with copy
    detection (a label whose lines repeat a story label's), and the gallery
    copies item 7b stopped placing come out dropped, not unreached. Tests: the
    fixtures' toggle, migration block and gallery; two builds converted
    together, a question mapped and one not; a build converted alone from a
    hints state.
13. The hints file (`--hints FILE`). The keys as decided, validated before the
    run (an unknown key, scene, variable, version or adapter refused with its
    name, exit 2), each applied where its item applies it: entry state and
    answers, settings, variable classes, interleaving and pins, scenes kept or
    dropped (a kept refusal placed after the round in which its gate first
    holds), pool and minigame outcomes, decision prompts and labels, versions
    dropped, the adapter, the branch rule (a menu whose options show no
    different pictures read as its first option, the others reported as
    dropped). The ledger records the hints applied. docs/extracting.md
    ("Free-roam games") gives the format with an example. Tests: each key on
    the fixtures; each refusal.
14. Framework adapters (step 4). Event objects defined in the script with
    literal labels, locations and condition strings; task and quest objects
    (`new_task(label=...)`, a quest book's steps); rooms and tasks in data
    files the game reads (JSON, `.ini`). Each adapter turns the framework's
    objects into scene units, gates and effects for item 8's model, chosen
    automatically where the framework's definitions are found, or by the hints
    file. Item 8 found these forms unread (leads of item 8): screens whose
    buttons are made by a `for` loop and screens whose buttons only set values
    (stat and talk screens), computed names on an object's attribute or a
    label's parameter, and `eval` of a string an object holds or a helper
    function's argument (no `eval` string in the corpus is a literal). Item 9b
    found free-roam hub screens kept for forms this item reads: a screen the
    converter does not find (defined in Python or by a framework, 795 in the
    corpus), a button action it does not read (324), buttons from a `for` loop
    (73), and a computed `jump expression` into a world whose names item 8 does
    not resolve. Item 9c found ways into free-roam worlds that the story's flow
    from `label start` does not reach as the converter reads it (472 hubs in 21
    games, 33 dispatchers): reached only from engine Python (hooks, queues) or
    a `call expression` not resolved; and worlds entered only from another
    screen's button (47 hubs, 9 dispatchers). First the yardstick:
    `tools/hub_yardstick.py CORPUS [--out DIR]` runs the hub stage over each
    game under CORPUS with scripts only (no media, no archive lookup, its cache
    under DIR), writes a record per game into DIR (default under `.tmp/`) and
    prints the totals with no game named: worlds laid out and their placed
    lines, worlds kept per kept reason, dispatchers per reason. The item is
    done when the yardstick shows corpus worlds laid out that HEAD keeps, their
    lines placed, and names what stops the rest. Tests: a small generic fixture
    project per framework; the yardstick on a folder of fixture projects; the
    corpus count for the games each covers.
14b. Game-built buttons, computed jumps and unreached ways in (leads of item
    14). After item 14 the yardstick keeps 3974 corpus worlds; the forms in
    reach of static reading are: buttons the game's own code makes (`add ...
    action=` displayables built in Python, 729); `for`-loop buttons over lists
    the script defines or the story fills (talk topics, room and door objects,
    navigation zones, 374); computed `jump expression` names (440); ways in the
    flow does not reach (599) and ways in where the story brings no one value
    (326); button tests on unclassed values (243); a scene showing another
    screen of its world (camera views, 228); worlds entered only from another
    choice screen's buttons (152). Also the layout rewrite that sends a jump to
    a `HUB~N` state the world does not write (two worlds of one game, kept by
    item 14's guard): reproduce it in a synthetic project, fix it, and lay
    those worlds out. And the decisions three games lose to rejoin skips or
    merged copies of one menu: check each reads as the game means, else fix.
    Work the forms in the order that plays the most worlds, judged by the
    yardstick; game-defined `Function(...)` actions run at play time stay for
    item 15, minigames for item 11, settings for item 12. Tests: a synthetic
    project per form with a browser walk; the yardstick before and after.
14c. Ways in the values walk cannot finish, and item 14's lost decisions (leads
    of item 14b). After item 14b the yardstick keeps 3899 corpus worlds. The
    largest reason in reach is "a way in the flow does not reach" (797): for at
    least 40 worlds of one game the ways in are reached, but `arrivals.py`'s
    values walk gives up past its step budget on a program of 841 names, and
    raising the budget 30-fold does not finish it and makes that game's hub
    stage 12 s -> 133 s. Make the walk finish on large programs (track only the
    names the world's tests read, join states at labels, or the like) at a cost
    near today's. Then: the story brings no one value (327, such as a
    return-target variable set before a jump to a shared subroutine); a scene
    showing another screen of its world (271: a room whose `show` sits in `if`
    arms before lines and `ui.interact`, a table screen called at each scene's
    end); menus jumping from a choice (155); nothing outside leads in (158);
    `for` loops over lists the story fills (183), with list state in the hub
    state for `in` tests; a leaving menu's copy that words a choice's condition
    instead of reading it with the run's values. And the decisions item 14 lost
    in three games: a chapter-select start screen laid out as a choice whose
    routes read later content first, so later menus become linear; two menus
    turned to "rejoins content read", likely by item 14's walk order through
    `flow._bound_actions`; four decisions rejoining an achievements label read
    earlier. Each must read as the game means, with no decision lost that HEAD
    before item 14 kept. Work in the order that plays the most worlds, judged
    by the yardstick. Tests: a synthetic project per form with a browser walk;
    the yardstick before and after.
14d. Parameterised screens, worlds behind kept worlds, menus a hub screen reads
    first (leads of item 14c). Item 14c made the values walk finish but played
    no further world; of what stops them, the forms in reach of static reading
    are: a scene showing another screen of its world (271), most of them
    parameterised screens such as `If(x == None, Return(1), Jump(x))`, read
    through the call's arguments; a region entered only from a button on a kept
    world's screen (57 of the 158 "nothing outside leads in"), entered once
    that world plays or through the button itself; progress paths through shown
    screens behind "no one value" (149); menus jumping from a choice (155, 28
    in one chapter menu). And two losses: in two free-roam games the walk reads
    the hub screens before the menus' way back, so 22 and 157 decisions that
    b8da2ecc kept rejoin content read; and in one game two nested chains at the
    ends of an 8-arm decision's arms stay linear because the outer join shows
    nothing. Each must read as the game means. Leads that are item 11's (camera
    and minigame screens), item 12's (achievement and persistent tests, 41) or
    item 15's (hook-engine episodes, game `Function` actions, computed
    inventory labels) stay with those items. Work in the order that plays the
    most worlds, judged by the yardstick. Tests: a synthetic project per form
    with a browser walk; the yardstick before and after.
15. The run-time hook adapter. The engine that registers scenes at run time
    (`pin_hook`, `play_on_entry` and their kin) in the hand-converted game
    and its sibling: hooks and quest registration read as scene units and
    gates, its day and slot as the clock. A generic fixture project reproduces
    the engine's shape with no code or text of the game. The orchestrator
    converts each episode of the hand-converted game into `.tmp/` with a hints
    file, compares its coverage and order with the hand conversion (read only,
    in the converting agent's folder), and keeps the comparison out of the
    repo.
15c. The hook engine's worlds played (leads of item 15). Item 15 reads the
     run-time hook engine into a world, but the hub stage keeps that world on
     every build, so the builds fall back to the scripts as written and no
     world plays. Lay it out: a generated fire label's `if flag: call` inside a
     scene is no menu whose choice calls; a value unknown where the story
     enters the world (two builds); a cheat menu and a quest menu whose choices
     call. Read an object's own click label as a scene (another game on the engine
     loses lines without it), registrations' day and time keywords, hook menus,
     priorities and `return False`, the first episode's older engine form
     (`play_on_entry(room, label)` with no `pin_hook`), and apply the
     fallback in the yardstick. Judged by the hook worlds laid out on each
     build and the sibling, lines placed against the fallback's, and the
     orchestrator's comparison with the hand conversion (shared lines and order
     agreement), kept out of the repo. Tests: the hook-engine fixture grown to
     each form, with a browser walk. Measured on 2026-12-20: four builds'
     worlds lay out but stall in their first day (the day-change scene runs the
     engine's new-day routine through every character and is left out as
     copying too much), so no world plays; the adapter is therefore used only
     when the hints file asks for it (`"adapter": "hooks"`), detection only
     reported, and the remaining forms are leads of item 16.
15d. The hook engine game's words and pictures (leads of item 15). Its say
     statement is overridden to look each line up at run time in a translation
     dictionary (a JSON file of columns per language), so today's converter
     shows the lines in the dictionary's source language; its pictures and
     sounds are creator-defined statements (a numbered slide, a wait, a fade,
     music, a video) skipped as unknown, so scenes show no picture. Read the
     dictionary as the game's text, English and the other columns as languages,
     and map the statements to pictures, transitions, sound and video,
     generically (a say override reading a JSON dictionary; statements mapped
     through the statement hook or read from their `renpy.register_statement`
     definitions). Judged on the same builds: lines in English, items with
     pictures, and the comparison with the hand conversion. Tests: a fixture
     with a dictionary and such statements, with a browser walk.
15b. Static-reading leads after items 11, 12 and 15 (leads of item 14d). Items
    14 to 14d lay out 15 corpus worlds and keep 3892; the static-reading
    reasons they left sit mostly in games whose worlds also stop at minigames,
    settings or run-time hooks, so this item runs after those, from a fresh
    yardstick: the story brings no one value (523), a scene shows another
    screen (267), nothing outside leads in (158), menus jumping from a choice
    (152), computed jumps (441, 400 of them one game's two copies), a
    door-shaped parameterised `show screen` before a menu (most of one
    free-roam game's 19 decisions still lost against b8da2ecc), and a menu kept
    as lines that loses its choices' lines when its join moves to a point the
    story never reaches (item 14d's `goes_on` gate avoids it at the cost of 29
    decisions in another game; fix the walk and lift the gate). Work in the
    order that plays the most worlds or restores the most decisions, judged by
    the yardstick; a form that plays nothing after measuring is a lead for item
    16, not built. Tests: a synthetic project per form with a browser walk; the
    yardstick before and after.
16. The corpus pass. The orchestrator converts every free-roam and partly
    free-roam corpus game into `.tmp/` (the games only read, no archive
    lookup), walks each with `kinetic check`, and records the coverage per
    class against item 5's baseline, with no game named. Games still defeated,
    and why, become leads (items of this phase) or a docs/future.md entry
    (recording, for a game static analysis cannot read).
16b. Looping menus that fall through once used up (lead of item 16). A menu
     whose every choice is guarded by a flag or by `menu: set x` and jumps back
     to the menu goes on to the statement after it once no choice is left; the
     walk stops there instead. Read the fall-through as the way on. Measured in
     item 16 at about 133,000 lines over nine builds, almost all of the linear
     class. Tests: a synthetic project with a browser walk; coverage and the
     yardstick before and after.
16c. `config.label_overrides` and the gallery-copy rule (leads of item 16).
     Honour `config.label_overrides` (a label redirected to another), and class
     a label as a gallery copy only when its original is reached: labels named
     only by screens or by a list of strings, whose originals the walk does not
     reach, are scenes, not copies. Measured in item 16 at about 110,000 lines
     in one game and 11,000 in another, most of them now dropped as gallery
     copies. Tests: synthetic projects with a browser walk; coverage before and
     after.
16d. Computed names read statically (leads of item 16): a list of `{'label':
     ...}` entries run in turn by `renpy.call(lbl)` (a day list) and chapter
     jumps by `"name_{}".format(var)` over the values the script gives.
     Measured in item 16 at about 56,000 and 13,600 lines. Tests: a synthetic
     project per form with a browser walk; coverage before and after. A third
     form, an object's attribute plus a fixed suffix, was dropped on
     2026-12-23: the only two games that use it (44 and 45) have sexual scenes
     with school-age characters, which the form would open. No item works on
     those two games.
16e. Hub ways the static reader can open (leads of item 16): rooms registered
     at run time by a call naming a label, doors and buttons made in a `for`
     loop over a literal list or a class's instances, a custom move action
     class naming a place, a quest or scheduler framework's `label=` arguments,
     rooms read from a JSON data file, and event objects (`define X =
     Event(location=, label=, ...)`) run by a helper's jump. Work in the order
     that places the most lines, judged by the yardstick and coverage; a form
     that places nothing after measuring is not built. Measured in item 16 at
     about 96,000 lines over eight games for the ways and 47,500 in one game
     for the event objects. Tests: a synthetic project per form with a browser
     walk.
16f. Corpus pass faults (leads of items 16 and 16e): a movie registered in
     Python (`renpy.image(name, Movie(...))`, in a loop) reaching the image
     shipper, which cannot decode it, so the item goes, its line included
     (1,076 lines of game 3); quoted image names inside a `scene X:` or
     `show X:` ATL block counted as say lines (about 19,800 false unreached
     lines); items the converter writes that nothing reaches (`kinetic check`
     exit 3 in games 31 and 76, matching their `unreachable` validate
     warnings); and `kinetic check` refusing to open a route's visit at a
     pause item ("folder's player does not support starting at an item" with
     a current player). No picture or movie the converter cannot ship may
     take its line with it. Tests: a regression test per fault.
16g. False endings in called scenes (a lead of item 16f): in a label a kept
     screen calls, an arm of an `if` chain that shows a line and then
     returns is marked `"ending"`, though the `return` goes back to the
     caller and the story goes on. Seen on a synthetic project; measure it on
     the corpus first. Tests: a regression test and a browser walk.
17. Fixtures and docs. `fixtures/renpy_demo` or a new demo gains a small
    free-roam layer converted in the golden; CREATE.md ("Converting a Ren'Py
    project": free-roam games, the hints file, reading the coverage),
    docs/extracting.md ("Free-roam games"), docs/free-roam/ (each file's
    settled answer and what the phase built), the CHANGELOG; package-proof.
17b. A way out that meets a choice drawn as a screen (a lead of item 17): a
     world is kept, `a scene shows screen X`, when a way out has to be
     copied and the copy runs into a screen laid out as a choice. The hint
     `"interleave": {"by": "chain"}` turns `fixtures/island_demo`'s played
     world into such a kept one, and the summary does not say so. Measure
     first how many corpus worlds this alone keeps; the copy is built only if
     it lays out one, a hint that turns a played world into a kept one is
     reported either way. Tests: a regression test and a browser walk.
18. Phase-closer: full suites through `npm run verify:full`; VERSION 1.23.0,
    the CHANGELOG dated, tag v1.23.0, `main` fast-forwarded, the wheel attached
    to the GitHub release, the Pages demo republished.

Sequencing: 1 -> 1b -> 1c -> 2 -> 2b -> 3 -> 4 -> 5 -> 6 -> 7 -> 7b -> 7c -> 8
-> 9 -> 9b -> 9c -> 10 -> 10b -> 14 -> 14b -> 14c -> 14d -> 11 -> 12 -> 13 ->
15 -> 15c -> 15d -> 15b -> 16 -> 16b -> 16c -> 16d -> 16e -> 16f -> 16g -> 17 ->
17b -> 18,
serial: items 1 to 4 are the agent's fixes, which need nothing the phase
builds; items 7 to 15 change the converter's walk and layout in the same files,
and item 16 measures them all. Item 14 moved ahead of item 11 on 2026-12-18:
items 9 to 10b passed their tests but played almost no further corpus world,
each stopping at the next form the converter does not read, and item 14 reads
the forms that hold most of them back. From item 14 on, items 14, 11, 12 and 15
are judged by real worlds played: `tools/hub_yardstick.py` (built in item 14)
runs the hub stage over every corpus game, scripts only, and counts the worlds
laid out with their lines placed and the worlds kept, per kept reason. Each
item's evidence note gives the counts before and after; when an item plays no
further world, what stops them becomes the next item of the phase, worked
before the items after it. Items 15c and 15d were added on 2026-12-20: item 15
read the hook engine but laid out no world, and the game's text and pictures do
not come through. Items 16b to 16f were added on 2026-12-21 from item 16's
corpus pass, in the order of the lines each would place.

## Phase 69: Whole routes, and three converting agents' requests (2026-12-24, the user)

The user read three finished conversions and found the branching hard to
follow. A choice made once is asked about again wherever the story tests
it, as "Which fits your story so far?", and with Play all routes on every
such place plays all its versions in turn, so no route is ever read
whole. In one conversion 1,286 of 1,708 decisions carry that question:
627 follow a choice the converter recognised, 412 test an animation
viewer's controls (judged by name), 247 test other switches and counters,
and 871 have a route holding only its own label. The user asked for the
routes to be seen on the map and followed through, with no question where
an earlier choice already decides.

Three converting agents' requests (kept in their own workspaces) come
with it. Most are the same trouble seen from the scripts: a test the
converter cannot tie to its choice, or a fork read in a row. One agent's
earlier round was meant for Phase 68: walked with 1.23.0, its countdown
and replay requests are met, and its fight and its room of activities are
still read in a row.

The user's decisions (2026-12-24):

- **After each choice.** Play all routes follows one route of a choice
  until nothing later depends on the choice, then goes back for the next
  route. Measured first: in two conversions 9 of 14 and 63 of 115 such
  choices last matter more than 2,000 items on, the furthest 44,200. The
  user kept the rule over going back at a gap of 1,000 items.
- **Going back jumps.** It goes from one part that differs to the next,
  starting a line before each, and passes what was read. A setting turns
  the passing off.
- **Every route has a line on the map**, one colour a route, side by side
  through content they share, from the choice to the last place it
  matters. A numbered circle marks only the real choice. The user expects
  a special case for games with too many routes at once (6, 6 and 18
  choices in play together in three conversions).
- **Not every combination.** Two choices are combined only where a scene
  tests both.
- **Needless waits go, with no setting.** The user would rather drop
  "the stupid stuff" authors do than offer an option. Of about 12,000
  timed pauses (5 hours) sorted roughly over 24 games' scripts, 5% of the
  time is flip-books, movements and pictures under a second, 4% blank
  screens, 23% a screen where nothing changed, and 68% a new picture held
  for a second or more. The first kind keeps its timing; blank screens
  and unchanged screens lose their wait; a held picture waits for Space
  as any picture does; a transition lasts a second at most. This
  overrides, for held pictures, Phase 67's rule that the reader stops
  only where Ren'Py waits for a click.

The orchestrator's choices, told to the user or within those decisions:

- **No format change for routes.** The player works the routes out from
  `follows`, `when` and the spans a folder has already, so `kinetic
  upgrade` brings them to a finished conversion. How far a choice reaches
  is the end of the last decision that follows it, through decisions that
  follow those.
- **Overlapping choices** each go back at their own last effect. Going
  back for one keeps the picks of the others, but where a part of the
  route tests a second choice too, each pairing with a part of its own is
  read once.
- **Play all routes off** changes nothing: the reader picks, and later
  tests follow as today.
- **A score with no single choice behind it** stays a question, with only
  the cases the game can reach.
- **An untied test is a question, never read in a row.** Reading both
  arms as one story is the worse fault.
- **Shared scenes are laid out once.** One agent's build that copied them
  for each way in grew from 10,681 items to 24,976 and was unplayable.
- **Generic fixtures.** Each converter item is built on small invented
  projects. The corpus is read for structure only; games the
  orchestrator's notes leave out are not used, and a conversion's own
  folder is only read.
- **Version.** New player behaviour and converter behaviour, no break:
  the phase closes as the minor 1.24.0. `schemaVersion` stays 1.

1. How far each choice reaches (player, DOM-free). A pure function over a
   manifest gives, for each decision nothing decides, its reach (the
   decisions that follow it, directly or through others, and the last
   item of the last of them), the parts of each route that differ, and
   the pairings where a part of one choice's route holds a test of
   another. `kinetic routes` prints each choice's reach, its number of
   parts and how many choices are in play at once, in text, `--json` and
   `--dot`, held to the same counts by `fixtures/route-shapes.json`.
   Tests: one choice with two later tests; tests through `when` paths;
   two overlapping choices; one inside another's route; a pairing; a
   choice with no later test; time on a 160,000-item story.
1b. Decisions resolved in near-linear time. `resolveDecisions`
   (`player/src/machine/machine.ts`) looks for the decision holding each
   one among all of them: about 160 ms at 2,000 decisions, 2 s at 8,000,
   at every load. Find the holders in one pass, as `kinetic routes`
   does. Tests: the same answers on generated stories; time at 2,000 and
   8,000 decisions.
2. Play all routes follows whole routes. With it on, a decision that
   follows an earlier pick shows no choice screen and takes the pick's
   route. At a choice's last effect the player goes back for its next
   route: it jumps to the route's first part, then from each part that
   differs to the next, a line before each, and after the last route goes
   on past the reach. An ending inside a route goes back from there. A
   scene two routes end in is read after the first only (an agent's
   request). A later test's route that no route of the choice comes to
   (item 1 finds a few in three conversions) is still read once, straight
   after the route taken there, under its own pill. Re-offers, `returnTo`, `between` scenes, endings, `u`, `e`,
   bookmarks, the wheel, reload and saves made before this version keep
   working; docs/content-format.md "Branches" states the rules. Tests:
   machine tests of each shape of item 1 and each of those; a generated
   test that every item is read and none twice but the lead-in lines.
2b. What the reader sees of it. The choice screen says how far the routes
   go; going back shows a pill naming the choice and the route ("Back to
   "<choice>": <route>, 2 of 3"), and each jump to a later part a shorter
   one. The Esc screen gains "Skip what you have read when going back",
   on by default; off, going back plays on from the choice in full. The
   words go through the catalogue and all PO files. Tests: scenarios on
   both engines, with saved progress and with the setting off.
2c. `kinetic check` walks it. `--steps all` follows the new order, counts
   an item read twice only where the rules read it twice, and its cap
   allows for the jumps back. When WebKit's page process dies on a long
   walk, check opens a new page at the last item with the routes already
   played kept, and says so (an agent's request: a joined build stopped
   after about 54,000 steps). Tests: scenarios with a killed page; the
   trace of a walk with overlapping choices.
2d. Nothing lost on the way back. In generated stories a whole reading
   under Play all routes now and then ends with items unread, or with no
   end card, after random wheel moves, a reload, Play all routes switched
   off and on, or several routes going back with words of their own (1 in
   1,000 stories or fewer without such routes, up to 15 in 1,000 with
   them; most of it older than this phase). Find each cause and mend it.
   Tests: the generated walks with each of those moves, none lost.
3. A line for every route on the branch map. Each route of a choice is a
   line of its own colour from the choice to its last effect, side by
   side through shared content and apart where a part differs; later
   tests have no numbered circle and no question mark. Pointing at a
   route lights its whole path and lists where it differs. A click on a
   part goes there on that route. The converter's stock question is not
   quoted as the author's. Colours are told apart in both themes
   and by position, not colour alone. Tests: map model tests of item 1's
   shapes, the scenario file `branchmap`.
3b. Too many routes at once. Past a limit of lines side by side, the
   routes with the furthest next part fold into coloured forks at their
   parts, and pointing at one still lights its path. No stretch is left
   too wide to wrap: Full size keeps its scale (a conversion of 37 lines
   side by side is drawn at a fifth of it). The limit is set by
   drawing two finished conversions' maps from their manifests, and
   the user sees them at the stop before the closer. Tests: model tests
   at, under and over the limit; `perf:map` no slower than before by more
   than a tenth.
4. Skip shows each picture whole. The user saw most pictures start black
   while skipping. Reproduce it first on small folders: a fade, a blur or
   an opening motion, a `moveOn: 0` picture before a transition, a
   layered scene; transitions already cut in a skip, so find what does
   not. While skipping every picture is drawn at once, whole and
   unmoving, and a blank one is passed. Tests: scenarios on both engines
   that sample the screen at each step of a skip.
4b. No engine's own names in Kinetic. AGENTS.md now says that nothing in
   the repo may identify a real game (the user, 2026-12-24), and the
   run-time hook adapter knows its engine by two function names only
   that engine uses. The hints file gives the names instead (`"adapter":
   "hooks"` with the function that registers a scene and the one that
   runs a scene by itself); without them the adapter is refused, naming
   the missing key. Finding the engine unasked goes, with its ledger
   line. The code, docs, fixture and older notes use invented names.
   Tests: the hook engine's tests on invented names given by hints; a
   hints file without them refused.
4c. Space never flashes black (a lead of item 4). Outside a skip, Space
   pressed quickly onto pictures not yet decoded may paint black in
   WebKit, as a skip did: the stage takes a loaded picture for a decoded
   one. Measure it with item 4's screen watch; if it does, the picture
   before stays until the next is decoded, as in a skip. Tests: a
   scenario on both engines pressing Space quickly through large
   pictures, no frame black.
4d. What still belongs to the picture before (leads of item 4c). While a
   layered picture decodes, the end of the video still on screen counts
   for the item the reader has gone on to, and a bookmark made then takes
   the picture before as its thumbnail; both are the item before's, as
   for a plain picture. An animation's later frame not yet decoded is
   drawn as it is, black in WebKit: the frame before stays until it is.
   Tests: unit tests of each; `skippictures` on a flip-book of large
   frames.
5. A test follows the choice behind it, wherever the value was set. Today
   a choice decides a test only when its own block sets the variable
   before any jump. Follow also a value set in the scene the choice jumps
   to or calls, anywhere before the routes meet; a reset at that scene's
   start is the value the other choices leave. Follow a menu reached by
   `call` or `jump` from the test's label when every path from it reaches
   the test. Tests: extract tests of each, of a value set after the
   routes meet (a question, as now), and of a set in a replay-only block
   (ignored); the count of questions before and after over the
   corpus's scripts.
   In one conversion 31 tests stood in the story before the choice they
   follow, so they still asked: where the game too tests before it asks,
   take the default value's arm; where it does not, item 8 lays the scene
   after the choice.
5d. Every tie proven, and the counts (leads of item 5; done before 5b).
   The older rule, which ties a test to the one menu that sets its value,
   does not look at ways to the test that miss the menu (their arm is
   dropped and its lines lost) nor at a story that comes back through the
   menu and picks a choice that sets nothing (a wrong arm). Item 5's walk
   of every way checks those ties too; one it disproves takes what the
   walk finds, or asks. A private script lays out the corpus's scripts
   with no media, on the build before item 5 and now, and counts decisions,
   questions by kind, ties, forks read in a row, lines and seconds. Tests:
   extract tests of both faults, and near misses that keep their tie.
5b. Values set by a test's own arms, counters and dictionaries. A value
   every arm of a chain sets is no question; one each arm sets
   differently follows that chain, and so its choice. A counter set or
   raised by one menu's routes follows that menu. `d["key"]` and
   `d.get("key", x)` with a literal key on a dictionary default are a
   variable of their own. A question that stays offers only values the
   game can give. Tests: extract tests of each; the counts again.
5c. A chain with every case covered. Where an `if` chain with no `else`
   tests every value the game assigns, its leftover case is dropped, not
   made an ending; where that cannot be shown and the leftover ends the
   story, the ledger and `kinetic report` list it as a likely dead end.
   Tests: extract tests of one and two variables, and of a case left.
5e. A question answered once (leads of item 5b; done before 6). A test of
   a value the converter cannot read asks, and a second test of it asks
   again though nothing set it between and the first answer decides: the
   second follows the first. A plain flag that every way to a test leaves
   alike is read in line, as a counter is since item 5b. A tie is not
   given on a value set before the `--label` a conversion starts at, and
   the plays that check ties do not take a variable a Python function sets
   for known. A test of a variable that code sets by its name (`setattr`,
   `VariableValue`, `SetVariable (` with a space; a lead of item 5c) is
   not tied. Tests: extract tests of each, and near misses (set between,
   an answer that decides only some arms); the counts again.
6. A test straight after its menu. A chain directly after the menu that
   sets its variable, with nothing or only pictures and sounds between,
   continues each of the menu's routes through the arm its value takes,
   on through further such tests to where the ways meet. A join with no
   item of its own takes the next item, or the enclosing decision's join,
   so no such chain is read in a row. The pictures of a missing `else`'s
   case that has no line are shown too (a lead of item 5c). Tests: extract
   tests of each, three chained, a chain ending an arm; the corpus count
   of `no item of its own`.
7. No fork is read in a row for want of a reason. A chain the converter
   cannot tie to a choice (a value from an expression, a function's
   result, another variable) is a question with one route an arm, worded
   by `--condition-names` or its test, and each arm's jumps belong to its
   route. A chain of ranges on a value the converter cannot read keeps its
   `else` for a value that is no whole number, and a name passed as a
   keyword (`f(x=5)` into `globals()`) counts as set by name (leads of item
   5e). A test tied to a menu nested in one choice asks, or takes the
   default's arm, for the other choices that set nothing (a lead of item
   6). Tests: extract tests of each kind and of arms that jump into
   later chapters; the corpus count of `if chain not converted`.
8. Scenes reached from several depths. A scene holding decisions, reached
   from routes of one decision at any depth, is laid out once as a shared
   scene of the innermost decision around every way in, with an `if`
   chain as well as a menu at its head. Where several places run the same
   fork, the fork is laid out once and each goes to it. An arm that jumps
   to a scene laid out in an earlier route goes there, and no more ends
   the story (a lead of item 5c). A test follows the answer to an earlier
   one in the story's order wherever the two are laid out, or another
   answer that decides it (a lead of item 5e: 883 tests ask for want of
   it). A chain on one variable at a loop's head is read as the others
   there are (a lead of item 7). Tests: extract tests with two, three and
   four ways in at different
   depths, walked to the end on each; no item laid out twice.
8b. Routes that leave early or cross. A nested choice may go on to an
   enclosing decision's join while its siblings meet at their own; and a
   choice may jump into a scene that another reaches by falling through.
   Both are laid out as spans of the outer decision. A middle menu with no
   join of its own no more ends the story where a nested choice goes on
   further out, and a menu nested in a route that goes back to a hub goes
   back too when nothing is laid out after it (leads of item 6). The 52
   forks item 8 left in a row though they were decisions before are traced
   and mended or explained (a lead of item 8). Tests: extract tests
   of each and of both together.
8c. An ending inside a route. Where one route of a nested decision ends
   the story, only that route ends: the others go on to the join, whether
   the scenes are inline or behind labels. A menu whose route is marked
   an ending though its paths go on is reported, not only noted. The
   picture and sound at a join are those of the routes that come to it,
   not of one that ended; and a menu whose choices show nothing, one of
   them a `return`, keeps that ending (leads of item 6). An arm of a
   chance that ends the story ends only itself, and an arm that shows
   nothing but returns is a route that ends there (leads of item 7). The
   player's end card shows only where the story ends, not at an item where
   a nested route that goes on by `then` ends together with an outer route
   marked an ending (a lead of item 8). A menu whose choice shows nothing,
   just before another menu, does not meet inside a choice of that later
   menu (a lead of item 8b). Tests:
   extract tests of the inline and the label form giving one layout.
8d. A choice the player reads past (leads of item 8c, all older faults). A
   choice in a shared scene is not asked again once all its routes and all
   those of the choice around it have been read: the player reads straight
   into its first route. Items `d a b hub r1 r2`; a choice after `d` with
   routes `a` and `b`, both going on by `then` to the scene `hub` to `r2`;
   a choice after `hub` with endings `r1` and `r2`: read `a`, `r1`, `r2`,
   then pick `b`, and nothing is asked at `hub`. With Play all routes off
   every choice the reader comes to is asked. The map draws no end mark
   for a route marked an ending whose last item is that of a route inside
   it that goes on. The testing library's `pickRoute` takes a route that
   opens another choice at once. Tests: machine tests of the choice with
   Play all routes on and off, a map test, a library test, and a scenario
   part on both engines.
8e. No copies of Chrome left behind (the user, 2026-12-29). Every Chrome
   the tools start on a Mac passes `--disable-features=MacAppCodeSignClone`,
   as a killed Chrome leaves the clone it made of its app in a temp folder
   until the next restart. Test: the flag in the arguments.
9. Called scenes at each call. A label called from several places shows
   its content at each: a short run of lines (a cry, a message) at every
   call with ids of its own, a longer scene once as a shared scene its
   routes go through, and again only where the same route calls it again.
   A called label that never returns is read as a jump. Random invented
   stories with a label called from two places are played, as one is
   misread (a lead of item 5c), and with arguments, as the rule for a
   value every call of a label gives misread one (a lead of item 5e).
   Tests: extract tests of each and of a recursive call; the corpus count of `calls not
   repeated` and of items added, which may not grow a game by more than a
   tenth without a note (short scenes are always repeated and may).
9b. Values around calls. A call of a label the readable scripts do not hold may set anything, so
   no value is taken as known after it; and a value set from a call asks
   only at tests the story comes to after that line (leads of item 7). An
   early `return` in a label called by a computed name out of a loop is
   looked into, where 22 forks of one game lost their decisions (a lead of
   item 8b). A value set inside a label's call of itself, which is passed
   over, is not lost (a lead of item 9). Tests: extract tests of each.
10. Challenges and their outcomes. A `call screen` or minigame label
   whose result the caller tests is one decision per call, its routes the
   caller's outcomes, worded from the call's own success and failure
   texts where it passes them. Where the game has a setting that replaces
   the challenge by a menu, that menu is used, through the hints file's
   `settings` or by itself. Tests: extract tests of a challenge called
   three times with other texts, with and without such a setting.
10b. The fight and the room of activities. Phase 68's layouts do not
   reach the shapes a real game has: the fight is kept because a menu its
   screen can reach jumps away, the room because at one state no button
   moves the story on (the locked exit). Reproduce both as fixtures with
   the real shape first, then lay them out by Phase 68's rules (one
   decision per state that leads anywhere new; rounds, refusals dropped).
   Tests: both fixtures walked through every way out; the agent's scripts
   walked with no line in a row.
10c. A called menu's answer. A label with a menu that returns what was
   picked (`return True` in one choice, `return "tea"` in another) is
   asked about again where its caller tests `_return` or a variable it is
   kept in. The test follows the menu, as the test of a challenge does (a
   lead of item 10). Tests: extract tests of each, a label called twice,
   a label whose `return` gives an expression (asks, as now).
11. Lines the game's code says. A label called with a message (a phone
   chat's sender and text) shows it as a line of its sender; a `python:`
   loop over a literal list that calls `renpy.say` shows each line, with
   its transition. The definitions are read from the game's code as
   creator-defined statements are; `--statement-hook` may answer for a
   called label too. Translations follow. Tests: extract tests of a chat
   with pictures, a loop, both called twice.
12. Sounds named in the game's code. `play sound NAME` finds any `define`
   whose value is a file, inside `init:` or not, and a call on a
   `define`d object whose method only looks up literals and joins strings
   is worked out. Tests: extract tests of each and of a method that does
   more (reported as now); the corpus count of cues gained.
13. Viewer controls and empty routes. A decision that only changes how an
   animation is shown (speed, angle, stop) is no question: each different
   picture is shown once, in the order of the controls. A route that
   would hold only its own label is dropped, and a decision left with one
   route goes with it, unless the choice matters later. The ledger lists
   both. Tests: extract tests of a viewer with speeds and views, and of a
   choice that matters later though its route is empty.
14. Needless waits. The converter keeps a wait that shows something: a
   flip-book's frames, a movement or shake up to its end, a picture under
   a second. It drops the wait of a blank screen, whose fade stays, and
   of a screen where nothing changed since the last line or stop. A new
   picture held a second or more is an ordinary item that waits for
   Space. A transition is shortened to a second at most, its parts in
   proportion. The ledger lists each change with the script line, the
   summary counts them, and the hints file may keep a named one. The
   rough count behind the user's table is redone on the converter's own
   items first, and a kind that turns out to show something is kept.
   docs/extracting.md and Phase 67's rules there are brought into line.
   Tests: extract tests of each kind, a movement longer than its wait, a
   sound under a pause, a hint; the corpus count.
15. Several builds as one game. The hints file may name a helper function
   that reads an earlier build's choice (`helper(NAME, VALUE)` means
   `NAME == VALUE` there), so a later build's tests follow it and an
   import screen is passed. Each build keeps its speakers' own colours,
   and reports name the build a path is in. Tests: extract tests of two
   small builds.
16. Smaller findings. The "Route:" and "Back in time" messages keep
   the direction of a game's words in right-to-left languages. A
   `kinetic check --until` span does not report an item that a route
   turned back short of and reads only at the very end. A route that
   jumps to a label the build lacks keeps its decision, ends there and is
   reported, and the `if`s around such a jump are decisions as elsewhere (a
   lead of item 9b); a linked folder's files are found; `config.screen_width` and `config.screen_height` have the
   values `gui.init` sets; a translucent colour shown over a picture is
   drawn; two motions on one picture are both applied, in order. The end
   card and `u` find unseen items without checking each against every
   decision (0.5 s at 14,000 unseen items and 4,000 decisions). While the
   next picture decodes, an animation still on screen plays no more of
   its `frameSounds`; a layer drawn over a playing video or animation
   changes its language's picture only once that has decoded (leads of
   item 4d). `skippictures` part `space` holds on a loaded Mac: a black
   frame counts only where the picture had not been waited for as long as
   the player allows. `kinetic check` counts a picture that moves on at
   once as shown when another follows it (a lead of item 6). A text link
   that calls or jumps to a label (`{a=call:label}`) is a way there, and
   Python 2's `<>` is read as `!=` (leads of item 7). A label's parameter
   in a line (`"[good]"`) is filled in where every call gives a plain
   value (a lead of item 10). `kinetic routes`
   counts endings as the map draws them; a `continueAt` that lands inside
   a later choice's route, which no reader entered, has the choices there
   asked; and Play all routes comes to an end where a continuing route
   ends only through nested routes going on to an ending scene (leads of
   item 8d). Tests: an
   extract or unit test of each, and a time
   test.
17. Measured on whole games. With items 1 to 16 done, the orchestrator
   walks the corpus's scripts and records questions, forks read in a
   row, items and waits before and after, then converts one in full in
   its own task folder, plays it with Play all routes on, looks at the
   map, and deletes the trial. It opens the lines a build before the
   phase showed and this one does not, and weighs whether tests on two
   variables, which ask, should follow (leads of item 7), and whether
   loops with no menu in them, whose arms are read in a row, deserve
   better (a lead of item 8), and whether nested choices that leave for a
   place outside the region the planner lays out, 61 of them, do (a lead
   of item 8b). It counts four shapes with ways back that are still
   misread on invented stories: an empty choice looping to its own menu
   beside one that goes on, hubs in a hub whose choices all go back to
   different menus, and a chance's arm that goes back to a menu or only
   changes the music (leads of item 8c). So are a choice that shows nothing
   and leaves while the others go back, pictures after a way back, and a
   choice going back to a free-roam menu another route reaches first; and
   a call whose label shares its end with an earlier scene (leads of item
   9); and an early `return` a choice jumps to in a label called by a
   computed name, a default that no arm takes, ignored where every other
   value takes one arm, a label straight after an endless loop, read as if
   the loop fell into it, and an `if` whose arm only returns, read in a
   row (leads of item 9b); and a score that sets a flag a later test
   reads in a row, which leaves a question with nothing behind it, a
   wrapper with lines of its own whose caller loops back on a failure, a
   kept result asked for again in a called label that runs on into a label
   the story also jumps to, and a value of unknown kind taken as changed
   by any screen's `SetVariable` (leads of item 10). What is still wrong
   becomes an item.
18. The demo and the guide. `fixtures/showcase-demo` gains a story of two
   overlapping choices with later tests, a pairing and a shared scene, to
   try the routes and the map on. CREATE.md tells an author and a
   converter how routes are followed and what the converter changed.
   Tests: the demo's own test; every item read once in one walk.
19. Phase-closer: full suites through `npm run verify:full`; VERSION
   1.24.0, the CHANGELOG dated, tag v1.24.0, `main` fast-forwarded, the
   wheel attached to the GitHub release, the Pages demo republished.
