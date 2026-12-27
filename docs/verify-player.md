# Verify the Player

End-to-end checks of the built player against the real demo
(`fixtures/demo`) in headless Chrome, or with `--webkit` in the system
WebKit the macOS game app uses ([WebKit](#webkit)). Unit tests
(`npm test`) pin the machine and renderer rules; these scenarios prove
them on screen. Every run is silent; the sound is checked by ear with the
[Listening checklist](#listening-checklist).

## Run it

From `player/`:

- `npm run verify` builds the player, assembles the demo folders under
  `.tmp/scenarios/` and runs every scenario on Chrome (about 8 min).
- `npm run verify -- branches` (any substring) runs only the matching
  scenario files; build first with `npm run build` when calling
  `node scripts/scenarios/run.mjs` directly.
- `npm run verify -- --smoke` runs only `smoke.scenario.mjs`: one quick
  check per area in about 5 s, for per-change runs.
- `npm run verify -- --webkit [filters]` (or `node scripts/scenarios/run.mjs
  --webkit ...`) runs the same files on WebKit instead of Chrome; the
  runner's first and last lines name the engine.
- `npm run verify -- --engine all [filters]` (`--engine=all` too) runs
  both engines' units in one queue under the one memory budget, longest
  first across both by each engine's times file; each block's heading
  says `[chrome]` or `[webkit]`, WebKit's folders live under the root
  plus `-webkit`, and the totals give each engine and both.
- `npm run verify:full [-- filters]` is the full pre-release run. It
  builds once, then runs the scenarios with `--engine all` (filters and
  the runner options `--smoke`, `--jobs=` and `--webkit-jobs=` go to
  that stage only; it refuses the engine options) and, beside them,
  `tools/run_pytest.py --half rest -n 2`, pytest's tests without
  browsers at two workers so the timing checks keep their CPU. That
  half's output goes to `.tmp/verify-full-pytest-rest.log`; when it ends
  its pass or fail line and time are printed, and on a failure the log's
  last 60 lines. Once both have ended it runs `run_pytest.py --half
  browser`, then `npm run package-proof` (making `.tmp/extract-demo`
  first when it is missing). Every stage runs even after a failure
  (except a failed build), and the run ends with each stage's time and
  result, the wall time and `verify:full: PASS` or `FAIL` (exit 1);
  Ctrl-C stops both concurrent stages. `--skip-scenarios`,
  `--skip-pytest` (both halves) and `--skip-package-proof` leave stages
  out. On an 8-core, 16 GB M2 it took 16 min 49 s (2026-12-07):
  scenarios 674 s (558 units, up to 6 at once) with pytest's first half
  (365 s) beside them, the browser half 315 s, package-proof 20 s.
- `npm run verify -- --jobs=<n>` (or `KINETIC_SCENARIO_JOBS=<n>`) caps
  how many Chrome files or parts (units) run side by side, each in its
  own process (default 4, which keeps the timing checks steady).
  `--webkit-jobs=<n>` (or `KINETIC_SCENARIO_WEBKIT_JOBS=<n>`) caps all
  units together (default 6, never below `--jobs`), so a WebKit-only run
  runs up to 6 and a run of both engines adds WebKit units past the 4
  Chrome ones. `--jobs=1` runs one unit at a time on either engine
  unless `--webkit-jobs` is given.
- Within the caps a memory budget (`scenarios/budget.mjs`) decides when
  a unit starts: only while free memory, less the unit's figure (800 MB
  a Chrome unit, 200 MB a WebKit one) and those of units started in the
  last 15 s, stays above 20% of the total. With nothing running, a unit
  needs only more than 20% free, so a run never deadlocks. Free memory
  is the percentage `memory_pressure` reports on macOS, `os.freemem()`
  elsewhere, read before each start, so other programs' use counts. A
  unit held by memory says so every 10 s. When 4 Chrome units run, a
  WebKit unit further back may start ahead of the next Chrome one;
  nothing passes a unit that memory holds. The first line names the
  caps, the last the most units that ran at once (per engine too in a
  run of both). This is the shared-machine rule (one heavy job, more
  than 20% free) built in: no run needs `--jobs=1` for memory.
- Units start longest first, by the times the last run left in
  `.tmp/scenario-times.json` (`.tmp/scenario-times-webkit.json` for
  WebKit). A file's block prints once all its parts are done, its checks
  in the order a one-at-a-time run gives.
- A run holds `.tmp/scenario-run.lock` until it exits, so a second run
  from the same checkout (`verify:full`'s included) waits, naming the
  holder every 10 s; a lock whose process has gone is taken over.
- `node scripts/scenarios/run.mjs --help` (or `-h`) and `npm run
  verify:full -- --help` print their options and exit, running nothing;
  `npm run verify -- --help` builds the player first, as that script
  always does. Each refuses an option it does not know (exit 2, naming
  it) before any build, lock or browser.
- `KINETIC_SCENARIO_ROOT=../.tmp/scenarios-<x>` puts a run's folders and
  profiles there in place of `.tmp/scenarios/`; runs from one checkout
  still wait for each other's lock.
- `KINETIC_SCENARIO_TIMEOUT_MS=<ms>` sets the wall-clock limit of each
  file, or of each part of a file that has them (default 300000, 5
  minutes; the slowest, `videosound/sync`, takes about 65 s). One past
  it FAILs with `finished within <ms> ms`, naming the session and the
  last check it reached; its browsers are killed and the run goes on,
  exiting non-zero.

Each `player/scripts/scenarios/*.scenario.mjs` file opens one or more
sessions, each with FRESH storage (a first-ever load each), so no
scenario depends on another. On Chrome a session is a browser context of
its own in a Chrome its unit shares with its other sessions of the same
launch settings (`languages`, `timeScale`; `scenarios/browsers.mjs`), so
a unit launches one Chrome rather than one per session; a Chrome closes
with its last session, and one that crashes is replaced for the unit's
later sessions. A file exports a default function, or `parts`: functions
that share nothing (each opens its own browsers and folders), which the
runner can run at the same time. The runner prints PASS / PARTIAL / FAIL
per check with evidence for anything that did not pass, adds a "console
stayed clean" check for every session a scenario opened, and exits
non-zero on any FAIL. Scenarios
read every demo string, id and timing from the manifest through the
harness (`harness.mjs`: `item(id)`, `branch(id)`, `currentItemId`), so a
demo text edit never breaks them. What the creators' testing library
also uses (launching either engine, the key and click helpers, the
generic page readers and the item lookup) lives in
`player/scripts/testing/core.mjs`, which the harness re-exports. No run
makes a sound: both launchers give every page the test sound flag
(`player/scripts/testing/testaudio.mjs`), under which the player holds
its Web Audio master gain at 0 while its sound runs on as usual; every
Chrome also starts with `--disable-audio-output` (media plays to a fake
output stream, so no audio device opens); and the key helpers send
Chrome no native key code except for Escape, so a key the
page leaves unhandled never reaches headless Chrome's app, which would
play the macOS alert sound. A part that waits out the player's timers
can open with `open(name, { timeScale: 0.25 })` (openGame and
`launchBrowser` take it too), which gives every page the test time scale
before the player starts (`player/scripts/testing/testtime.mjs`), so its
auto-forward holds on a line, the Play all countdown and the 20 s wait
for a spoken line run at that fraction while media and voice lines keep
their real lengths (`playall`'s `manualSession` keeps real timers as the
canary). A fresh profile has Play all routes
On (its default); a session that answers decisions itself opens with
`open(name, { closeHelp: true, manualChoices: true })`, which turns it
Off on the Esc screen first (`harness.setPlayAll`). `branches` does this.
`open(name, { host: { kind, display } })` opens the page as a game app
shows it, with a recording host (`harness.installRecordingHost`, returned
as `host`: `messages()`, `waitForMessages(n)`, `setDisplay(mode)`). On
WebKit that is the macOS app's own bridge; in Chrome it is a small
stand-in of the same shape as that bridge and the Windows exe's creation
script (`apps/windows/host.go`, whose behaviour its `go test` checks in
Node). `open(name, { voiceHost: { ... } })` opens it instead with a
stand-in voice engine (`player/scripts/testing/fakevoice.mjs`, docs/plan.md
Phase 52): a page script, the same on both engines and apart from the real
bridges, that offers `voice: true`, installs, voices lines as tones after
a set delay, and keeps what the page sent in `window.__fakeVoice`
(`readFakeVoice(page)`). `open(name, { hash: "#start=<id>" })` adds the hash to the page's
URL. `open(name, { locale: PSEUDO_LOCALE })` gives the page the test-only
UI language flag (`player/scripts/testing/testlocale.mjs`), so the player
draws its own words in the pseudo-locale ([The player's
words](#the-players-words)). `open(name, { languages: ["de-AT", "de"] })`
sets the browser's own languages, `navigator.languages` (docs/plan.md Phase
54): Chrome starts with `--lang` and `--accept-lang`, the WebKit driver with
them as its AppleLanguages, which shows the page only the first, with a
region added (`de-DE`). `open(name, { requireGestureForAudio: true })` starts the WebKit
driver with `--require-gesture-for-audio`, so it refuses sound until a key
or click as Safari does; Chrome always refuses, and the stock driver
plays at once, as the macOS app does. The scenarios on
`fixtures/audio-demo` (`audio`, `videosound`, two `screens` parts,
`segments`' `sound` part and `versions`' `withSound` part) need it built with `.venv/bin/python fixtures/build_audio_demo.py`, and
FAIL naming that command when it is missing. Besides `errors`, a session
returns `consoleLines`, every console line as `{ type, text }`: Chrome
types `console.warn` `warn` and WebKit `warning`; `errors`
(`collectErrors`) keeps both as `[warning]`, so the console check fails on
a warning on either engine.
Headless Chrome runs with `--screen-info` reporting a 1920x1200 screen
(`harness.CHROME_SCREEN`), larger than its window as a reader's is;
otherwise the player would read every window as filling the screen and
never ask for fullscreen.

| Scenario | Engines | Covers |
|---|---|---|
| `smoke` | both | one check per area: Space, the chain video playing, a wheel step back, `t` doing nothing, `b` + `m` showing the bookmark's card on the map + Esc opening the settings, a decision opening |
| `reading` | both | first-load Esc screen (keys without `c`, settings under them), Space closing it (and entering fullscreen), manual default, `a` on/off (on counts time already shown) with its "Auto-forward on" / "Auto-forward off" pills (none at load; Space stopping auto shows the off pill), speech / thought / narration / bare picture, `h`, one press = one item, one notch = one step |
| `media` | both | animation fps and loops, video under a text chain (same element, poster first), ranges of one file with a loop restart point, contain fit at two viewports and a mismatched asset, minimum play time in auto, skip through it, loop count, WebM `holdSeconds`; every video with the element's own `loop` off (the player loops it, docs/plan.md Phase 50), a pass ending at the file's end counted from the presented frames (the last before each wrap back, and the last at the pass end), not from `ended`, the frame after a chain advance at most one frame (40 ms) behind the time before it, and the `holdSeconds` video never paused for two reads in a row (a wrap's seek can pause it for one); and, on a story of its own made from the demo's orbit frames, an animation timed by `frameSeconds` (0.3, 0.6, 0.3, 0.9 s) that holds its last frame: each frame change within 100 ms of its time (read from an in-page log of the picture's `src`), the run going on under the line after it and then held there, nothing replayed on the next line, the last frame on a wheel step back to a line and the first on its own item; and, on another story made from the demo's 1 s loop clip, a video that holds its last frame (`holdLastFrame`, docs/plan.md Phase 60 item 9n4): its two passes under the line after it (one wrap back, read from the video's time), then paused at its end with the time unmoving, still held on the next line, a reload there showing its `lastFrame` still and no video, and a wheel step back showing `lastFrame` on its line and the poster on its own item; an animation whose frames dissolve into each other and play a sound as they show (docs/plan.md Phase 61 item 5), on the audio demo's pictures and tracks |
| `videofit` | both | videos filling the stage (docs/plan.md Phase 46 item 6) on a folder of its own built with ffmpeg (solid green videos of several shapes in MP4 and WebM, blue posters, red pictures): on every path onto a video item, the frames' painted box in a screenshot (the poster's for a still) within 3 px of the box `contain` gives the video's own size in the stage, with no frame, poster or picture pixel outside it: Space onto a video after a picture of another shape and straight after another video, the wheel back onto one (its still) and forward, `e` then a notch back, skip stopping on a video and skip playing one in full, a reload restoring onto one, a resize while one is shown and while it is hidden behind a picture, the page grown to a screen's size under one, and the first video of a load opened at it (`#start=`); and a walk over many videos, pictures, a text line and three ranges of one file never holding more than one `<video>`, giving each new file a fresh one and the ranges one between them, every one let go out of the page with no `src`, `networkState` and `readyState` 0. Headless it cannot fail for the user's report: WebKit draws a playing video in its GPU process, which the off-screen window never renders, and its screenshot paints the frame into the element's box |
| `navigation` | both | wheel steps and clamps, poster on rewind, Tab inert with nothing seen ahead (and no pill), skip stopping ON the last seen item, Space stopping skip, the "Skip on" / "Skip off" pills for both stops, `e` to the furthest point read / no-op there, the wheel walking a route path along the last picks, each choice screen a step with the route taken highlighted, never an unplayed route |
| `screens` | both | first-load help left up by a click (Space closes it), a short Escape in fullscreen opening the Esc screen with fullscreen kept (Keyboard Lock), Esc screen mid-flow (paused, the keys one row each, `← →` (a video's views) right after Space, settings beside the keys from 700 px wide and under them below, keys filling across before down in a narrow window, the whole screen fitting 1280x720, 700x900 and 800x600 with no scroll either way, `c` inert, a click leaving it up, Space closing it even with a settings button focused, without pressing that button; headed by the manifest `title`, which is also the page title; no heading and page title `Kinetic` in the untitled empty folder), the map from the Esc screen (a click on the hover-lit M entry, the only clickable one, swaps the screen for the branch map with no frame of neither, story paused under it; Esc then returns to the game with auto-forward resuming, not to the Esc screen; a bookmark's card picked on it lands; `KINETIC_ESC_M_SHOTS=<dir>` saves the hovered entry), bookmarks on the map (`b`, `m` opening at Full size and showing a card per bookmark in story order with its picture and time, the newest marked; the timeline suspended under the map; a card click continuing there with the wheel walking the story around it; × deleting (a ghost, storage dropping the row; gone on reopen and after a reload); with eight bookmarks eight cards in view at Full size at 1280x720, × deleting and a click continuing; `KINETIC_MAPCARDS_SHOTS=<dir>` saves a screenshot; 60 seeded old-format rows showing within 300 ms of `m`, N scrolling to the newest, whose click lands on its item), reload resume (a walked-back screen too), `b` then instant reload, settings on the Esc screen (`c` opening nothing, Esc opening them, a backdrop click leaving them open, Esc closing them; the "When Tab skips" options, the Progress group (export, import, reset) and the Game window group (Fullscreen \| Window, Exit) grouped, labels and headings on one edge, the switches in one column, Export, Import and Reset on one line; live and persisted; the speed readout reading `1.00x (~60 ms/char)` and `2.00x (~30 ms/char)` after four + clicks, written out in the check rather than taken from the player's code; Play all routes On by default, a saved Off surviving a reload; the heading "Progress · saved automatically", Play all routes one line as tall as a skip switch's row, and no note or message lines), the Esc screen's layout (docs/plan.md Phase 43 item 12: the Keys card and the Settings section the same width within 1 px at 1920x1080, 1280x720, 800x600 and 700x900; with stretching off (each column at the start of its grid area) their natural bottoms within 20 px, and with it on ending level within 2 px, at 1920x1080, 1280x720 and 800x600; a settings section 120 px taller, as a wider system font makes it, stretching the Keys card to its end with every key row growing by the same height; a Keys card 120 px taller stretching the settings to its end, the four gaps between settings groups growing by the same height, nothing inside a group moving and the speed cell's top staying level with the card's; stacked at 600x900 neither column stretching; the - slider + row spanning the speed cell, - and + on its padding edges, the readout ending on +'s edge and never over the label, the cell's bottom rounded, at 1920x1080, 1280x720, 800x600 and 700x900; the Game window row with Fullscreen's left edge and Exit's right edge on the cards' outer edges at 1920x1080, 1280x720, 800x600 and 700x900), the "?" tips after Auto-forward speed, Play all routes and the Progress heading (keyboard focus and hover each showing the moved note within a frame, inside the settings column, at 1280x720 and 700x900, on a button named "About …" with no title; a click pinning a tip open and a second click shutting it under the pointer, one tip at a time, the screen staying open, no fullscreen asked and no setting changed; Space and Escape with a "?" focused still closing the screen; each glyph's ink box centred on its ring within 1 px in a screenshot at 1920x1080 and 800x600; in the same screenshots, each ring's painted centre within 1 px of half its text's cap height above the baseline, both read from the ink of the label's or heading's first capital, and the ring 1.3 to 1.7 cap heights across), the empty-manifest folder, Reset progress (the box blocking the screen's keys: Space inert, Esc cancelling the box alone; restoring 1.00x and Play all routes On), a content update (docs/plan.md Phase 18: two prequel items and a deleted one; the save naming items by id, the seen ids in their own records, Phase 46), and two items inserted inside read content after a full read (Phase 46: the state record holding the place with an empty seen list and every seen id in the seen records; the resume notice; the end card one screen on counting unseen content and offering `u`; `u` landing on the first inserted item; Tab from a bookmark before them stopping on the first, short of the one still unseen); the same layout checks on fixtures/audio-demo (docs/plan.md Phase 47 item 7: widths within 1 px and natural heights within 20 px at 1920x1080, 1280x720 and 800x600, no scroll at 1280x720, 700x900 and 800x600 with Reset in view); there the Keys card with V, "sound on / off", after H, and a Sound row in Play all routes' group, Volumes... then its switch (On); Volumes... opening a box centred over the Esc screen (Volumes: Music, Effects and Voice each at 100%, focus on the Music slider); the box from the keyboard (the Left arrow stepping Music to 90%, Tab reaching its + and Enter stepping back to 100%, Tab and Shift+Tab cycling through its controls to Done and wrapping, focus never leaving it); Space and m doing nothing under it, Escape closing the box alone with focus back on Volumes..., Done and a click outside each closing it with the Esc screen staying up; on copies of the audio demo keeping only some kinds of sound (docs/plan.md Phase 52 item 10), no V row, Sound row or Volumes... and no pill from `v` when no item names a track, and all three with only effects or only recorded voice; and on fixtures/demo, a game without audio, `v` showing no pill and changing nothing over the story or the Esc screen, no audio element, no V row and no Sound row |
| `audio` | both | sound (docs/plan.md Phase 47 items 5 and 18) on fixtures/audio-demo, read through the player's hidden `#audio` (its `sounds()` list, `data-target`, `data-unlocked`) and a tap of the mix (`soundtap.mjs`), never by listening, each expected target worked out from the manifest: Space, the wheel, `e`, a bookmark, skip and a reload each landing on the item's target with exactly its music and ambience playing at full level, and skip running on from the bookmark to the last item seen; a loop in both the old and the new ambience set playing on unrestarted while the other fades out; loops playing on (item 14), read from the tap, every frame of the mix matching the tracks' decoded samples looped (within 0.001, nothing lost): rain and hum through three of the rain's lengths over `amb-start` and `amb-carry`, the calm tune through three of its lengths over `music-start` and `music-carry`, and `steps` through three wraps back to 3 s, and `amb-shrink` fading the rain out (its level in the mix half the track's before, partway at 0.5 s, gone at 2 s) while the hum loops on in the phase it had since `amb-start`; on WebKit the loop parts run again with the key rule; a crossfade (both tunes partway, the old falling as the new rises, then the new alone), a `loop: false` track playing once and staying silent, a play starting at `startSeconds` and looping at `loopStartSeconds`, `music: null` fading to silence; a read firing its one-shots (the knock 1.5 s late, the bell cutting the siren on its channel, both together without one), a walk fading out the one-shots playing and a walk or a jump onto one-shot lines firing none, one still waiting dropped when the reader moves on first, skip firing none; `u` landing on the unseen route's first item with its music, and the join playing the music of the route read last (warm, cold entered by `u`, warm, cold); with a gesture required (`requireGestureForAudio` on WebKit, always on Chrome) the first Space unlocking sound, after a reload nothing playing before a key while the target is set and "Press any key for sound" shows in a fixed pill that moves nothing, one Space unlocking, hiding the hint and still advancing, Esc not unlocking and the Space that closes the Esc screen doing so, and a one-shot and a voice line that auto-forward starts seconds after that one key still playing; the WebKit driver with the macOS app's real host bridge, like the app, playing after a reload with no key and no hint, and in a browser (Chrome, the stock WebKit driver) nothing playing after a reload until a key, with the hint (item 5; a reload landing waits for a key on both engines); a hidden page pausing every sound where it had got to and a shown one playing on from there; the Esc screen pausing every sound (music, ambience, a one-shot, a voice) where it had got to and closing it resuming them from there; music and ambience playing on under the branch map, the voice pausing there and resuming from where it stopped when it closes; auto-forward waiting for the 8.4 s voice line past its text hold while it is audible, and holding only for the text with Voice at 0 (set by an imported progress file); the Volumes box: music and ambience pausing under the Esc screen and playing while the box is open (their clocks moving), nothing else playing, five presses of Music's - reading 50%, saved at once and halving the music and ambience volume at once, Escape closing the box and pausing them again, and after a reload the music playing at the saved 50% with the box reading 50%; the box's rows following the sound a game has (docs/plan.md Phase 52 item 10: copies of the audio demo keeping only music, only effects, only recorded voice, music and voice, and all three show exactly those rows, focus on the first slider; with no item naming a track, no Volumes..., Sound row or V, and `v` showing nothing); an Effects change playing the game's first one-shot at the new level when none has fired, else the last one fired (the 3 s bell) for at most 2 s, the item's own one-shots held; a Voice change playing the current item's voice line for at most 2 s while the line itself stays paused; `v` showing "Sound off", saving it at once and silencing every sound, then "Sound on" with the screen's ambience back, turning sound on firing no one-shot (the siren gone, the pending bell dropped) and not restarting the voice line; the Esc screen's Sound switch showing `v`'s Off, `v` over the screen turning it On with its pill, a click turning it Off, which survives a reload with nothing playing and no hint; fixtures/demo making no `<audio>`, no `#audio` and no hint, with `current().audio` null, and `openGame`'s `current()` reporting the audio demo's target, `unlocked` and the music playing; queued sounds (docs/plan.md Phase 61 item 4), on a copy with queued items after the one-shots: a one-shot queued on a channel starting as the one before it ends though the reader moved on, a later one-shot on the channel dropping the queue, an `ambienceAfter` loop waiting for the channel's one-shot then joining, and walked back onto, playing at once with nothing fired; a source that stopped or ended holding its decoded sound no longer (`stoppedSources`, Phase 69 item 2c) |
| `videosound` | both | a video's own sound (docs/plan.md Phase 47 items 6, 15 and 19) on fixtures/audio-demo's video (seconds 2-8 of its file, looping from 4, under a text chain; its `clock` track clicks at each wall hit and ducks the music to 0.3), each part opened at `#start=video-title`, read from the engine and the tap (`soundtap.mjs` `findClicks`, each click found by its 2,500 Hz burst): the video's presented frames (`requestVideoFrameCallback`), `#audio`'s `sounds()` `video` entry and the context's output clock, which places each click on the page's clock as it is heard: the video and its sound playing once the reader reads onto it, on the video's clock track; walking back onto it over seen content showing its poster with the sound silent, and a skip burst over it playing none; a skip burst with "Play videos in full" playing the video and its sound in step; across ten wraps after the first, every click played once, whole and within 80 ms of its wall hit (on the line the video's presented frames lie on), none astray, and every presented frame within 80 ms of where the sound is heard as it shows; after a seek of the video, once it has landed (913 ms at load average 48), the video staying where it was sent and its sound within 80 ms of it (a sound left behind would have the video sought back onto it) and the same holding; a video running 30% fast sought back onto its sound, which never moves; under the text chain the clip and its sound playing on, never restarted (the sound's own timeline unbroken), every click and frame as for the wraps; the music falling to the duck while the sound plays, staying there through a wrap and coming back to its level once the reader leaves; the Esc screen, the branch map and a hidden page each pausing the video and its sound, neither moving, and closing or showing resuming both, the sound from where it stopped, with every click and frame as for the wraps; in Chrome, the stock WebKit driver and WebKit with the key rule, the page opened on the video with Escape closing its help screen, the video then playing with its sound silent by the hook (`data-unlocked` false) and by the tap (all zeros, though WebKit may run the context meanwhile) until a key, and the key that unlocks sound starting the sound where the video is, the video not sought. A run of frames also places the whole second one frame before its first frame shown, as a run after a seek may skip showing the seek's own frame (Chrome under load showed a restart's first frame at 4.04 s). Not judged, each counted: a hit that found no click with frames the tap lost within 500 ms of it (a gap can hide a click, never add or move one); hits, clicks and frames around a jump of the output's clock (the engine late with its sound); a click no hit claims that falls between two runs, where the video showed no frame; and the first 4 frames shown, and any hit before their end, after the browser was slow: a seek of the video that took over 60 ms to land (20-40 ms on a quiet machine, 60-140 ms at load average 20), over 150 ms with no frame shown, or a restart whose timer the player's hook (`restarts()`, each timer's due and run times) says ran over 30 ms late (the player sets that timer up to 300 ms ahead, so only the page's own lateness is left); and a frame whose callback ran over 100 ms after it showed, as the sound read then may have paused or resumed since (a frame shown as the page hid, read 1 s later). After a slow seek or a gap the player is back within 80 ms in 1-2 frames (measured at load average 16-20, 2026-11-13); every frame after them is judged, so a player that does not recover still fails. The ten wraps also need the sound's own timeline unbroken, so a misplaced click in any of these would still fail. On WebKit `sync` and `menus` run again with the key rule. The demo's range ends at the file's end; a range end inside the file, a counted video's last pass and a native loop are covered by Vitest only |
| `spoken` | both | spoken lines (docs/plan.md Phase 52 item 4) on copies of fixtures/demo given voices for Mei and Theo and a narrator (synthetic reference clips shipped as scripts), against the stand-in voice engine `player/scripts/testing/fakevoice.mjs` (`open(name, { voiceHost })`, the same page script on Chrome and WebKit): no Volumes... button, Sound row or `v` in a browser tab for a game with voices and no recordings (the voices cannot be made there), nor with a voice host in a game without voices, which sends the host nothing; on a machine that cannot run the voices the Volumes box's Voice row shows the download greyed out with its ? giving the reason, the player's words for the host's code (docs/plan.md Phase 52 item 10, Phase 56 item 7); the download in the box: "Download voice model (3.3 GB)" in place of the slider with a ? help on keyboard focus and hover (inside the box, read through `aria-describedby`), rising progress with Cancel, an error with Retry (the player's words for the host's `download-failed`), ready with the Voice slider (focus moved to it) and a small "Remove voice model" asking in the confirmation box over the sheet (Escape cancels the box alone, y removes); recorded lines beside lines needing the model (the slider stays and the download takes a second line), a game whose lines are all recorded offering no download and sending the host nothing, in the app and in a browser tab; the Voice volume at 0 dropping every request and asking for none, and raised asking again from the line on show; each voice registered once from its clip, the current line at the top priority and the next three below it in their speakers' voices, a jump dropping what it leaves behind; a generated line on the voice sound (the `#audio` hook and a tap of the mix) held under the Esc screen and stopped on leaving; auto-forward waiting for a late line then its length, and 20 s for one that never comes; a recorded voice played and never asked for; streamed lines (item 4b; the fake host answers `stream: true` with `chunk` events, then the reply, and caches): the reader's line asked for streamed and the lines ahead not, its first chunk playing before the reply, the reply neither restarting nor cutting it, the chunks played back to back (a tap of the mix: one unbroken tone, no gap or click at a seam), a reread from the cache asking nothing, the Esc screen holding it mid-line with chunks joining meanwhile, leaving it silencing the chunks still to come, and auto-forward holding to its end past the text hold and past 20 s from arrival |
| `segments` | both | video segments (docs/plan.md Phase 49 items 3 and 5; docs/content-format.md "Video segments") on copies of fixtures/demo and fixtures/audio-demo under the scenario root with `segments` added to existing video items, read from an in-page log of the stage video's time, paused and seeking state on every frame, its `seeking` events and `data-item` (and in the audio demo the `#audio` hook's video sound), never by looking or listening; parts, each on its own browser: `chain` (the floor clip, 6 s with two lines after it, four segments: Space on the clip and its first line advancing a line each with no seek; on the last line Space putting the video in the first segment starting after its time, which loops from its own restart point; each later press stepping by index, the last segment, ending at the file's end, looping on it; the press after it leaving the clip), `backAndForth` (after a step, the wheel back onto the poster and forward again playing the clip's own range from its start, no segment), `menu` (the Esc screen pausing the video inside its segment and closing it resuming there, the segment's loop going on), `alone` (a video item with no lines, the held WebM, stepping at once and its last segment looping at the file's end; the press after the last segment leaving; `range-a`, held at the end of its 0-1 s range, stepping to a segment past its range, which plays and loops), `sound` (on the audio demo's video, whose sound is the master clock: after a step the sound restarting at the segment and looping it with the video staying on it and within 80 ms of it; a step pressed just before the segment's loop wraps playing the touching next segment with its sound and looping it at the file's end, not a loop behind; the press after the last segment leaving and the sound stopping), `arrows` (Left and Right doing nothing on the clip itself or its first line, no step and no note; on the last line, before any step, Left going to the segment before the one the video is in; Space right after its note still stepping; Right stepping by index and, on the last segment, neither stepping nor leaving; Left stepping back by index to the first segment and no further; each step showing "View n of m" in the pill; with the Esc screen open Left and Right stepping nothing), `arrowsElsewhere` (on the chain's last line over a video without segments Left and Right doing nothing and showing no note; Space then leaving) |
| `fileend` | both | loops at a file's end (docs/plan.md Phase 50; docs/content-format.md "Video playback ranges") on copies of fixtures/demo under the scenario root, each with a synthetic clip made by PATH ffmpeg (6 s, 25 fps, no sound, its last frame at 5.96 s, one frame before its duration) in `.mkv` (VP9), `.webm` (VP9) or `.mp4` (H.264) and its case's items added after the demo's, read from an in-page log of the stage video's time and paused state, never by looking; a wrap is the time going back more than 0.5 s, and a good one leaves from 5.8 s or later and lands on the case's loop start; 8 parts per container, 24 in all, each on its own browser: `chain` (a range from 1.5 s to the file's end looping from 4 s, under a line: 3 wraps to 4 s), `counted` (the same range standalone with `loopCount` 3, auto on and a text hold longer than its passes: 2 wraps, then held paused at the end, then the machine moving on), `startat` (the counted item opened by `#start=` on a fresh profile, so the first load's Esc screen opens as it starts and its close resumes it: the same 2 wraps, hold and move on), `segment` (an item playing 0-1.5 s whose one segment runs from 3 s to the file's end looping from 4 s, stepped by Space from its held end: 3 wraps to 4 s), `back` (a counted item whose range runs from 4.5 s to the file's end, `loopCount` 1, with segments at 1-2.5 s and 3-4.5 s looping from 3.5 s: held at the file's end after its pass, ArrowLeft stepping to the last segment, the time never below 3 s for 1.5 s, then wrapping to 3.5 s), `menu` (the `back` item held at the file's end, then the Esc screen and then the branch map opened and closed over it: for 2 s after each close the video stays paused at the end and the item on screen with no segment, a check each), `free` (no range, under a line: 3 wraps to 0), `nextdown` (a chain range whose `endSeconds` is one float step below the duration, which no frame reaches: 3 wraps to 4 s); `back` and `menu` seek a hold the last-frame signal paused just short of the end (`ended` false) to the duration in the page, so it holds ended as WebKit's own end leaves it |
| `branches` | Chrome; its route-pill, two go-back, `end-inside` and `asked-again` parts both | decision firing, the ending route and its re-offer, the demo's Route 3 read through (Phase 63 item 12: the doors' pure choice, the blue door, the interlude between the doors, the red door's confirmation, "Choose again" back to the doors, drawn over route3-start as first offered (item 12b), "Go on", route3-end, then the outer choice again), the nested decision, the Return row rule, continuing-route join, resume inside branch content and the last picks surviving a reload, `e` to the furthest point read, walked choice screens (route highlighted) and real picks from them, the wheel leaving choices and passing through them both ways, scroll-back following the last pick (Route 2 then Route 1: Route 1's path only), an ending route stopping the walk, the ending hint, walking back before a decision after reading one route (the choice fires again, Route 2 still marked seen, Route 1 pickable), Tab and `a` on a choice screen (docs/plan.md Phase 43: each pill shown over the choice, nothing moving; skip turning off at the pick of an unseen route, and running a read route to its last item; auto-forward running the route after the pick), `index.html#start=<id>` (docs/plan.md Phase 46, each in a fresh profile: a main-line item, `chain-still`, named by the stage's `data-item` under the first-load Esc screen, Space reading on from it and a reload resuming where Space left off, with the hash gone and the resume notice back for that resume; 1a inside Route 1, `nest-continue`, opened with a query kept and no resume notice though everything before it is unread, Space through 1a's card (`nest-card`) joining `route1-end` and, after a reload there, the aftermath; the decision's item, `branch-decide`, where Space opens the choice; an unknown id giving exactly one console warning naming it and the usual first screen); the route pill clear of the end card (docs/plan.md Phase 56 item 5b): at 1280x800, 700x600 and 600x900 the route pill at 8% of the window on route 2's first item and, Space onto its end, under the end card with the two boxes apart, then an auto-forward pill shown at 700x600 moving to stay 8px under the card as the window turns 1280x800 and 600x900; the picture at a join (docs/plan.md Phase 60 item 9r, `join-picture`, a folder of its own whose two routes end on different pictures and whose join is a line, route b last in the item array): read through each route, the join's two lines show that route's picture, and again after a reload at each; a picture that does not carry on (docs/plan.md Phase 61 item 2, `carries-picture`, a folder of its own whose three routes join in a line, route a a line then a title card with `carries: false`): the card shown on its own item, and after route a the join's lines showing the decision's picture, not the card, read and after a reload; after routes b and c their own last picture; routes that go back (docs/plan.md Phase 63 items 8 and 12b, `go-back`, a folder of its own whose doors each open with a confirmation): Red, then "Choose again", offering the doors again over the doors' own item, line and picture, every door a row; one wheel notch back returning into "Choose again"'s line and one forward showing the doors over their own item again; Blue picked there opening Blue's confirmation; the same doors under Play all routes (docs/plan.md Phase 64 item 3, `go-back-play-all`, Red's "Choose again" content and Blue's marked filler, read by Space with the item trace): Red's confirmation takes "Choose again" first, the countdown takes Red again and its confirmation goes on, Blue's filler "Choose again" is never shown, and the walk reaches the end card; a choice in a scene two routes go on into (docs/plan.md Phase 69 item 8d, `asked-again`): with Play all routes off it is asked for the second way in, after a reload in the scene too, though the first way read both its routes; with it on every item is read and the story ends at the choice with one end card, Space changing nothing after it |
| `playall` | Chrome | Play all routes (on by default; the walks find it On on the Esc screen) with skip-all on one Tab (each choice shown and picked at once, no countdown, continuing route last), the on-screen countdown sized to every word on the screen plus comprehension time, with the next pick marked from its start, then the highlighted pick changing no word on #choice (status, seconds, hint stay as the countdown left them, first offer and re-offer), shortest route first, the re-offer's "Back in time: “<route>” is done." line, Space taking the pick (and through the demo's Route 3, each of its choices: the blue door, then after the interlude the red door, then Go on, never the route going back), a digit picking another route, the continuing route's join with no choice, route pills (~1.6 s, no back pill after an auto-pick), no ending hint at play-all route endings, the Esc screen over a counting-down choice (countdown frozen, digits inert, restarted on close), `c` inert on it, walking back before the first decision after every route played (with Space and with auto-forward: the choice and its countdown show again and every route plays again in the same order, seen marks kept), Tab during a countdown ("Skip on" over the choice, the countdown unchanged, skip running the auto-picked read route to its last item, then "Skip off"); spans holding decisions (docs/plan.md Phase 61 items 12, 13b and 13c, the folders of heldspan.mjs): the pass's first route into the span reading its decision's routes, a later one skipping through it as read past that decision with no choice screen and on into the span its `then` names; a nested choice's route going on into the enclosing decision's spans coming back out through that nested choice for its other route; and a wheel notch back from that nested choice offered again keeping the nested route as the way in |
| `follows` | Chrome; its `day` parts both | a decision that follows an earlier one (docs/plan.md Phase 60 item 5) on a folder of its own built from the demo's images, four doors rejoining in a hall whose decision follows them: with Play all routes off, door B's match entered with no choice screen and its route pill, kept by a reload and by a wheel walk back and Space; door D, which no route takes, reading straight on; no pick known (opened at the hall by `#start`) showing the choice; with Play all routes turned on past the choice, the match entered the same way (`turnedOn`); with it on from the start (`playall`, docs/plan.md Phase 69 item 2), each door read to its hall route before the doors come back, a jump over what was read, the wheel back over it and forward, and a reload in the part after it. A second folder follows a pick at a nested decision through `when` paths (Phase 61 item 11): `nested` enters the kitchen's route with no choice and keeps it over a reload, and `nestedPlayall` reads the garden, then the house, each of its rooms to that room's hall route. A third folder, a day out whose reading makes a jump of every kind (Phase 69 item 2b), runs on both engines: `dayPills` reads it whole, each choice screen's line and each landing's pill as they show, a pill still up after two seconds, gone on the next key, and never over the story's line, one drawn in a text box where the pill shows included; `dayKept` reloads on the choice come back to and on a landing; `dayInFull` turns "Skip what you have read when going back" off, on the Esc screen; `dayNarrow` at 375 px and `dayArabic` in Arabic check the same words inside the window |
| `shared` | Chrome | shared spans (docs/plan.md Phase 60 item 9f) on folders of their own built from the demo's images: a route's end reading on into its span with no choice screen and no new route pill, the span's end offering the choice again, drawn over the decision's own item as first offered (Phase 63 item 12c), with Play all routes off and on; with Play all routes on, a span read already skipped under "Read already: skipping" and the nested choice coming back first; a reload inside the span keeping the route that led in; a span holding a decision of its own (Phase 61 item 12, `holding`): the decision firing inside the span, kept by a reload, and the span's `then` going on into the next span; and a far join onto a span's first line that a wheel notch back and forward returns to with the same routes open (Phase 61 item 13d, `farJoin`) |
| `choicelist` | both | long choice lists: 13 routes at 800x600, the panel fitting the window with the rows scrolling inside it, the wheel over the list scrolling it and elsewhere walking the story, ArrowDown and Enter reaching the last row, a walk back scrolling the highlighted route into view, and the route pill never covering a choice; pictures on choice rows (docs/plan.md Phase 61 item 7, `pictured` and `picturedLanguages`): each row's picture loaded in a frame of one size, labels lined up (a plain row keeping the column), digits, arrows and Play all routes picking a pictured row, the seen marker, the label's room at 600 wide, a German language file swapping one picture, and right to left under an Arabic system; large pictures (docs/plan.md Phase 63 item 12d, `picturedLayouts`, its screenshots in `.tmp/choice-pictures-12d/` named for the engine): landscape pictures as rows filling most of the window at 1280x720, shrinking at 960x540 and stacked under one another at 390x844, portrait door pictures side by side with each label under its picture at all three sizes, a missing picture keeping its empty frame, Left and Right moving the cursor across them (mirrored right to left) and Enter picking, the return row a plain row under them, and eight routes with a long label fitting on balanced lines |
| `menus` | both | the Esc screen and the branch map pausing the timeline (docs/plan.md Phase 18): a running auto-forward hold, a skip burst and a playing video frozen and resumed exactly on close, a bookmark jump from the map not resuming the old burst, and `a` and Tab doing nothing over a panel on a choice |
| `branchmap` | both | the branch map (docs/plan.md Phase 31) on the demo after playing Route 2 through: `m` opens it with its four decisions and nine routes, marks (outer reached, nested faded and inert, Route 2 played and outlined as the last pick, Route 1 unseen), the "you are here" marker on Route 2's line; (Phase 40) decisions 52 x 28 and route pills 32 x 24 world units, their 13 px figures' digits centred within 0.25 px; (Phase 41) the first open at Full size (its half pressed), scale exactly 1, the demo shorter than the view so the wheel, a drag, the scrolling keys and + move nothing (and the drag clicks nothing); a drag or double click selecting no text; F switching to Fit with every node in view, clicks on the unreached nested decision and its route doing nothing, Esc returning to the game (not the Esc screen); the map reopening at Fit as it was left, a click on Route 1 there entering it at its first screen and closing the map, reading on reaching the nested decision; a click on the outer decision opening its choice screen with the last pick highlighted; the wheel over the open map leaving the story where it was; `m` on the Esc screen replacing it, Esc then back to the game; Fit filling the view or stopping at 3x centred at 1280x720, after resizes to 1920x1080, 2560x1440 and back (back to the same picture), and when opened at 2560x1440; the marker on the story's and Route 2's end marks when fully seen; Spoilers (off by default, no hidden text in the DOM, S and the button, the tree unmoved, surviving a reload); the marker's ring and label inside the view at Full size (after C) and at Fit, at the story's start and end, at 800x600 and 1920x1080; the header being the title and exactly the Spoilers, Newest bookmark and Centre buttons and the touching halves of "Full size \| Fit" (Full size pressed) hinting "shortcut: S/N/C/F/F" on one line at 800x600 and 1920x1080, each hint showing within a frame of a hover or keyboard focus; (Phase 41, two views, the demo with five bookmarks at 800x600) Full size with every card and line across the view and the scroll bar shown, the wheel scrolling by its delta while a sideways wheel and a ctrl+wheel (pinch) move nothing, Up/Down 80 px, Page Up/Page Down 0.875 of the view, Home/End the ends, Left/Right, +/-, 0 and 1 nothing, the scroll bar's thumb dragged 40 px scrolling in proportion and a press on its track paging, a drag of the map scrolling up or down only and opening nothing, then a click on a card (moving under 5 px) opening it; Fit not moving for the wheel, a drag, the scrolling keys or +, with no scroll bar; the header's halves and F switching views (the pressed half doing nothing); C and N switching from Fit to Full size centred on the marker and on the newest card; the remembered view: the first open Full size centred on the marker (C then changing nothing), a scrolled view reopening with the same transform after a close and after a reload, C then a scroll then C again making the next open (and the one after a reload) centre on the marker where the reader has got to, not the scrolled place, a resize at Full size keeping N's card in the middle, a resize at Fit fitting again and a Fit reopening as a fresh Fit for the window, a bookmark added since making a Full size open centre on the marker rather than the top it was scrolled to, and after Reset progress a Full size open with the marker's ring within 2 px of the start dot (at Fit too); (Phase 40, map lines) the lead-in's read stretch painting 5 screen pixels wide at Fit in 1280x720 (about 1.3x), Full size and Fit at 3x in 3200x1800, equal within half a step of `--line-px` (0.22 px) plus 0.5 px (measured from screenshot pixels with the rest of the map hidden), and `--line-px` set on the world group, whose only text is the decision figures (the counts and pill numbers outside it); (Phase 41, one look at every scale) on a 220-node tree built for the check (node groups from 0.6x), its first decision reached and route 1 the last pick, the window sized so Fit lands just above 0.6x (node groups) and just below (merged), the decision and the pill captured at 4x device pixels with the lines and marker hidden and compared on a 10 x 8 grid of mean colours over each node's ink box, the same within a mean of 0.03 and a worst cell of 0.2 (shares of 255), with a figure standing out of the fill on both; (Phase 61 item 3, chapters) on a folder built at run time (eleven text lines, one decision, three chapters, invented text): the Esc screen naming chapter 1 at its start and inside its decision's route and chapter 2 on its second line; the map with a heading per chapter on the main line, left to right in story order, the reached ones buttons with their labels (a long one cut with "…"), the one not reached inert, out of the tab order, reading "Chapter not reached" with Spoilers off and nothing of its label in the DOM; hovering a cut heading showing the whole label; a click on the one not reached leaving the map open on the same line, and with Spoilers on its label shown and a button (Phase 63 item 1); a click on chapter 1 closing the map onto its start, the Esc screen naming it; chapter 2's heading focused showing its tooltip and Enter continuing from its start; after a reload the Esc screen naming chapter 2; (Phase 63 item 1, chapters as bookmarks, `chapterRoutes`) on a folder built at run time (a decision of two routes with a chapter inside each, the join, two lines read as the old end, two later parts with a chapter each, a second decision whose second route holds a chapter; invented text): the Esc screen in the second route naming the first route's chapter before its own start and its own from there; the second route's heading on that route's line, below the main line, a button once its start is seen; the chapter past the old end a button with its previous line read, a click landing on it; a click on the seen chapter in the second route landing on it with the route open and Space reading on to the join; one not reached inert, reading "Chapter not reached" and doing nothing with Spoilers off, and with Spoilers on a button whose click lands on it; with Spoilers on a click on the chapter inside the unread first route landing on it with that route open, the Esc screen naming it and Space reading on to the join; (Phase 63 item 1b) with Spoilers on a click on a chapter inside a route of a later decision whose `after` line is unread: that decision "?" and inert before, and after it reached ("0/2", a button, its prompt shown and the route partly seen) with Spoilers off too, a click on it opening its choice screen; screenshots `.tmp/branchmap-shots/simp-*.png`, `views-*.png`, `lines-*.png`, `look-*.png`; a decision a shared span holds drawn inside the span's box, its routes below with their own marks, the span its `then` names after it, and a click on an inner route landing in it with the route that led into the span still open (docs/plan.md Phase 61 item 12, `heldSpan`); ways back over the top on a folder built at run time (docs/plan.md Phase 63 item 12e, `returnLanes`, `returnlanes.mjs`: a choice whose first route holds a choice with a `return` route, and a `return` route; invented text): each way back's arrowhead on the top of its choice's node, the nested choice's lane under the enclosing one's; a hover on a route pill lighting its whole path and dimming the rest (the route holding the nested choice lights that choice's way back, not the other route's), on a choice node all its routes' ways, moving off clearing it; keyboard focus on a pill lighting its path as a hover does, blurring clearing it; screenshots `lanes-*.png`; a slow bookmark list (Phase 63 item 12f, `slowList`): the map opened in the aftermath while a readwrite transaction holds the bookmark store, drawn within 150 ms with its lines, nodes and the marker at the reader's place and the card listed last, the new bookmark's card coming on once the list is read; screenshot `slow-list-held.png`; join dots and the lit path to the next turn (Phase 63 item 12g, `joinDots`, the demo opened at its last screen): no dot after "Go on" (its count reading 2) or on route 1's row (1a's count reading 3), one where the doors' lines meet; a hover on route 1's pill lighting Aftermath's heading and the story's end mark at the marker, across the band cuts, at 1280x720 and wrapped at 800x600; screenshots `joins-*.png`; no break where a join dot went and a lit path keeping every shape (Phase 63 item 12h, `litShapes`, the demo played into the red door's "Go on"): the row after "Go on" one line from its pill, each stretch meeting the next end to end in its own look (all unseen at the start; read, then unread, after "Go on") up to the one join line into the doors' dot; a hover on "Go on", Route 1, the doors' choice node and the interlude box, at Full size and Fit, every lit line, dot, end mark and node outline with its unlit original's computed `stroke-dasharray`, `stroke-width`, `stroke-linecap`, fill and box (lines by their subpaths), the hovered node's own outline too; screenshots `shapes-*.png`; hover over lines (Phase 63 item 12i, `lineHover`, the demo at its start with Spoilers on): at 1280x720, at Full size and Fit, a hover on the doors' lone second-route line lighting the blue door alone (not Route 3, which holds it), on the blue lane "Choose again" shares with the interlude lighting the red door, "Go on", "Choose again" and the blue door, on the line into Aftermath lighting Route 1 with 1a (and its nested choice's routes), each with its tip naming those routes in story order with their choices' prompts cut short, and on the main line before any choice lighting nothing with no tip; every lit line and box keeping its unlit shape; the hit area reaching 5 px off a line but not 8; the blue door's pill over its line and the Aftermath heading on its line keeping their own hover and tip; moving off clearing it; screenshots `linehover-*.png`; routes that later scenes depend on (Phase 69 item 3, `routeLines` and `partClick`, on a folder built at run time by `routelines.mjs`: two choices that overlap, tested four times; invented text): a node for the three real choices and a numbered pill for their seven routes only, a small mark with no figure for each of the nine later parts, five lines each in its own colour, side by side at their set distances where the routes share the story, and the ordinary line before and after them; with Spoilers off no part naming a route before its choice is reached, and a click on one then doing nothing; the converter's stock question nowhere; at Full size and Fit a hover on a route's pill lighting its line alone with where it differs in the tip, on a part the lines that read it and whose it is, on one route's line that route's; a click on a part another route reads landing on it and the later tests going by that route; screenshots `routes-*.png`; too many such routes side by side (Phase 69 item 3b, `routeFolds`, on the same folder with six choices of two routes made one after another and tested in that order later; invented text): where all twelve are in play six lines in six colours over one strand in a colour of its own, Full size at scale 1; the strand's tip saying it holds three choices with their questions, "Decision not reached" for each with Spoilers off; at Full size and Fit a hover on the pill of the choice tested last lighting one line in one colour through eleven parts, along the strand's place where it is folded, with where it differs in the tip; screenshots `folds-*.png` |
| `continueroute` | Chrome | routes with `result: "continue"` (docs/plan.md Phase 38) on a folder of its own built from the demo's images (one decision: Negotiate and Pay continue, Contract is the continuing route, all into one shared scene): with Play all routes off, Pay's last item stepping straight to the shared scene with no choice screen between (a page-side log), one wheel notch back from the shared scene showing Pay's last item and one forward the shared scene; the branch map drawing the three routes as join lines into the decision's join, no return line and no end mark but the story's; with Play all routes on, Negotiate's end and Pay's end each re-offering the choice ("Back in time: “<route>” is done.") and Contract, played last, joining the shared scene; content added since (docs/plan.md Phase 39), on a second copy of the folder: Contract read through to the shared scene, the manifest (and manifest.js) rewritten with Contract extended by two items, the page reloaded, then one wheel notch back from the shared scene showing Contract's old last item (passing over the new unseen end), a notch forward staying there and Space reading on into the new item |
| `bookmarkmap` | both | bookmarks on the branch map (docs/plan.md Phase 35) on the demo with bookmarks taken by `b`: `t` doing nothing over the story, the Esc screen (no T row, 12 rows, M the only button, its M row reading "branch map and bookmarks") and the map; cards in story order along the line with their pictures, only the newest marked, the newest card centred on the "you are here" point for its screen and the others on the same line; the map opening at Full size (Phase 41), which shows them 280 px wide with their timestamps, none overlapping, each its 280 x 158 thumbnail alone (no caption strip, Phase 40; the newest outlined and labelled "(newest)"), the count line under them clear of the cards; Delete, Backspace and Enter doing nothing to a hovered card; in a 1280x400 window, where Full size scrolls, a drag that starts on a card scrolling up or down by the distance moved (never sideways) and opening nothing, and through 8 drags the view scrolling by each drag within the map's ends, each card moving with it, keeping its offset from the SVG, and the painted line running through the gap between two cards at their centre height (a screenshot read back pixel by pixel); a card click opening its bookmark; hovering a card at Full size and at Fit (a card, the newest, a ghost) showing the map tooltip whose whole text is the card's timestamp (Phase 36); at Full size a hovered card's × (24 px, its instant "Delete this bookmark" hint, no card tooltip over it), deleting into a ghost with the toast, no card tooltip over the ghost's Undo, the ghost's Undo, Z; at Fit (cards small: taken at 800x500, under 0.7x) the × still shown at 14-24 px in the card's corner, no card tooltip over it, a ghost a dashed outline of at least a screen pixel, a click on the ghost or the toast's Undo restoring it; a delete standing at close being final; the map reopening at Fit as it was left and a small card's click there opening it; screenshots `.tmp/bookmarkmap-shots/` |
| `storyid` | both | progress keyed by the manifest's `storyId`: a manifest without one stores under the folder URL (its seen records too, docs/plan.md Phase 46), adding the id carries progress, seen records and bookmarks over to `story:<id>` (folder-URL record and seen records gone), and a moved and renamed folder resumes where it was with its bookmark |
| `window` | both | the Esc screen's window controls (docs/plan.md Phase 43): under a recording host, for both `mac-app` and `windows-app`, keys and clicks never asking for element fullscreen, the switch showing the host's mode, the Window half sending `{ type: "display", mode: "window" }` with Fullscreen still pressed until the host switches, a host-side change moving the pressed half (with the screen open, and while closed), the pressed half sending nothing, a reload starting in the host's mode then in force, Exit sending `{ type: "quit" }`; in a tab, Escape never asking, a key asking while windowed and not while fullscreen, asking again after leaving fullscreen, Window leaving fullscreen and stopping the asking across a reload, Fullscreen asking at once, a click on a settings control asking nothing, a window the size of the screen asking nothing, a host that appears after load taking over; Exit saying to close the tab in the `#flash` pill where the page may not close it (no refused `window.close()`, nothing on the Esc screen moving), and closing a tab opened straight on the game (one history entry); held keys under the `mac-app` host (`harness.holdKey`: a keydown, five auto-repeats, a keyup): the page taking every keydown of Esc, Space and Tab, repeats included, and acting on the first alone (the Esc screen opening and staying open, Space closing it with the story unmoved), and leaving a held `z` alone; on WebKit, nothing of the held Esc, Space and Tab coming back to the app's window class, and the held `z` coming back, repeats included, and dropped there, never reaching NSWindow's own `keyDown`; ⌘H under the `mac-app` host (`harness.pressShortcut`) left by the page (not prevented) with the text still shown, and a plain `h` still taken and hiding the text; on WebKit, ⌘H offered to the window as a key equivalent, claimed by the web view for the page's turn and then handed back unclaimed (where the app's main menu is offered it), and dropped by the window |
| `machost` | WebKit | the macOS app's voice host (docs/plan.md Phase 52 item 3; apps/README.md, "Spoken lines"), WebKit only (skipped on Chrome: Chrome has no app host): the driver's bridge with the app's own VoiceEngine, a test page speaking the voice protocol, and per part a fresh voice folder, a local server standing in for GitHub, PyPI and Hugging Face, and a test lock (a fake Python archive whose `python3` runs the repo's `.venv` Python, one real wheel, one model file, the helper's fake engine): `kineticHost.voice` true; status absent with the whole download's size, writing and fetching nothing; install with `installing` progress on one scale to ready, at most about four a second, each download from its address under the base (the helper's from its rewritten lock), the folder holding Python, the embedded helper as the driver's build carries it, the wheel and the model; voice registration and a line returned as a 24 kHz WAV of the fake engine's length; remove back to absent with the folder gone; cancel mid-download keeping the partial archive and install again resuming it with one Range request; with the repo's helper on a slow fake engine (`KINETIC_VOICE_HELPER`), drop of a queued and of a running line each giving one `dropped`, a crash restarted once with the voice registered again and the line in flight answered, a second crash giving status error and an error for the line, a status after it starting afresh; with a stand-in helper, chunk events naming a request passed on under the page's id, log and untargeted events kept back, speak's fields passed on, and a status held until the page defines `__kineticVoice`; refused: a lock needing a newer macOS (unsupported, code `macos-version` with its version), too little disk (error, code `disk-space` with the bytes needed and free), a subframe's messages, and voice messages to a host without a voice host; every helper stopped when its driver quits (the second crash's status carries code `helper-crashed`); `language` (docs/plan.md Phase 56 item 7): the player on the language demo under the driver's bridge with German as the system language, its `language` message at boot (ui `de`, `ltr`, the German title), the driver's window taking that title and the app's menu words in German (`apps/macos/HostWords.swift`), then the Arabic title after the reader picks Arabic with `ui` still `de` and `ltr` and the menus still German (a pick changes the story alone, item 7c), no message sent twice running and no other message sent; the driver's `hostWords` answers: the language the app picks before its page loads for every case of `apps/host-language-cases.json` (English when none matches), the missing-game alert in German and in English, and German for the driver's own preferred languages |
| `creator` | both | the creators' testing library (`player/scripts/testing/kinetic.mjs`; CREATE.md, "Testing your game") on the run's engine: `openGame` at the first item with the Esc screen closed, `press("Space")` showing the next item's line and speaker, `waitForItem` by id and by a test (and giving up naming the screen), `spaceUntil` to an item and to a choice, `waitForChoice` with the rows, `spaceUntil` refusing to pass a choice with Play all routes off, `pickRoute(2)` entering route 2, `reload` and a reopen with a kept profile resuming there, a fresh open at the start with `closeHelp: false` leaving the first-load Esc screen for Space, a 1280x720 PNG screenshot, and `errors()` empty in every open of a whole folder (the library opens its own browsers, so this stands in for the console check). Two parts read the stage's `data-item` (docs/plan.md Phase 46): through a Space walk of the whole demo with Play all routes on it equals the item the screen's own line or picture names at every step, and `current()` names every step from it (`foundBy: "player"`); after the walk `checkMedia()` has followed every picture, video and poster shown and found none failed; under an open choice it names the item the choice is drawn over (the decision's `after` item, at a `"return"` route's re-offer too, and an ending route's last item at its re-offer); the Esc screen and the map, opened over a chain line and over the first choice, leave it on the item beneath; an empty-manifest folder's stage has none; and a log kept in the page on every animation frame and after every DOM change, through text chains, picture changes, the animation, the videos and a choice into a route, never shows one item's line or picture with another item's id (a `data-item` set one frame late fails it). Five parts, each on copies of the demo, cover the rest of Phase 46 item 4 and what followed: an older player (a script added to the copy's index.html keeps `data-item` off the stage) on a copy where two items share a line, named from the screen (`foundBy: "screen"`) and the two told apart by the player's saved place in a walk and on a reopen (`"saved place"`); `openGame(folder, { startAt })` opening at `route2-start` with Space reading on, and refusing, with the reason and the fix, a player that ignores `#start=` (a script clears the hash first) and one with no `data-item`; `startAt` and `openAt` at a timed item (`moveOn`) opening at the item before it, its stop (Phase 68 item 16f); a symbolic link out of the folder (in place of a shown picture) named in one `log` note and in one `errors()` line on both engines (Phase 48, item 5, so a check fails on Chrome too), WebKit adding a line for the picture it cannot load through it, `(a symbolic link out of the folder)`, and a link inside the folder loading on both with no note and no line; a missing picture, an undecodable picture, an undecodable video and an undecodable video poster, each passed at check-game's pace (Space and `current()` with no pause, so the player replaces a picture or video before its load can fail, and a poster fires no event at all), giving exactly one `errors()` line each once `checkMedia()` has resolved (on Chrome checked in pages of their own and reported back to the game's page, on WebKit 8 at a time in the game's page), the same on both engines: `(not found)` for the missing picture and `(could not decode)` for the rest (Phase 48, item 3, read from the disk), and a page's `console.warn` listed once as `[warning]`; and `current()`'s layers (Phase 65 item 13c) on a copy of the demo whose story is layered pictures: plain layers as their files in drawing order in `layers` and as `{ src, layers: [] }` in `layerTree`, and, sampled over 2 s, an animated layer (at the top and inside a layer) as the frame on screen, both frames seen, a layer's own picture before the layers inside it, and a group with no picture as a null `src` holding its layer; and `pickRoute` on a route whose one item before another choice moves on in no time (`moveOn` 0), resolving with that choice (Phase 69 item 8d) |
| `checkgame` | both | the creators' quick check, `player/scripts/testing/check-game.mjs` (docs/plan.md Phase 46, item 5), run as a child process on the run's engine, its stdout, stderr and exit code read: `--steps all` on the demo stops with `story ended at step N` at the demo's last screen (N the step whose `  N: <summary>` line first showed it), its walk showing every item but Route 3's going back (`returnTo`, marked filler, which Play all routes never takes), which it then visits (Phase 64 item 5: `visit 1 of 1: route red-back ...`, opened at the red door, the route picked, its line shown and the doors offered again), so every item is visited and `go-back routes: 1 visited after the walk`, exit 0, the item lines as before, and a heartbeat on stderr (`check-game: step N; M items seen; on screen: ...`, its interval shortened through `KINETIC_CHECK_GAME_HEARTBEAT_MS`); routes going back (Phase 64 item 5, `goBackVisits` and `goBackUnreachable`, on the doors folder of `branches`, Red's "Choose again" content and Blue's filler): the walk reads Red's and the visit shows Blue's, `visited 10 of 10 items`, exit 0; `--until after` visits Blue's in its span (`span: 10 of 10`); `--start-at blue-ask` visits it too; a copy whose page swallows the digit keys on a `#start=` load reports Blue's not shown (`go-back routes: 0 of 1 visited after the walk`, `never shown: blue-back`), exit 3; `--steps 1000` stops at the same step (its heartbeat `step N of 1,000`) and `--steps 3` after 3 steps; a linear copy (no branches, so no end card) stops at its last item with each item in order; a copy where the outer decision is a pure choice running to the end stops on route 3's last item, before the manifest's last, by the end card alone; a copy with a text item between the last route's end and the join (no route reaches it; the validator accepts it) exits 3 naming it, and with a picture missing as well exits 1 naming the file; `--start-at route1-end` prints it as step 0 and `--until` stops when the demo's last item first shows; a walk from `--start-at` that reaches the end lists no items never shown (exit 0); an `--until` the walk never reaches exits 1; an id the manifest lacks, for either option, and a bad `--steps` exit 2 with no browser started; a copy whose page swallows Space after three presses is a stuck player (5 or more unchanged presses over 2 s or more), exit 1 naming the screen; the parallel media check after the walk (Phase 48, item 1): a copy with a missing and an undecodable picture, video and poster names each file once, saying why (`[error] Failed to load resource: <url> (not found)` or `(could not decode)`, item 3; a missing poster no longer blames its video on WebKit), and exits 1, with `check-game: media check: C of T files checked` on stderr while it checks (its interval shortened the same way); `--no-media-check` on a copy with a broken poster picture says `media files not checked (--no-media-check)` and exits 0, and the same copy without it exits 1 naming the poster; the check covers every file a walked item references (Phase 48, item 2): the whole demo's summary (`media: N files: L loaded during the walk, C checked after it (R never requested)`) counts each file its items reference once, with no more never requested than the frames after an animation's first; a copy whose animation has an undecodable last frame, which a fast walk never shows, exits 1 naming it once; on the audio demo the summary counts each audio track's script (`<file>.js`, decoded as the player decodes it) and a copy with one undecodable script and one missing exits 1 naming each once, `(could not decode)` and `(not found)`; `--until` (Phase 48, item 4) walks with `--steps all` unless `--steps` is given and, on reaching its item, reports the span: `--start-at route1-start --until after-start` says `span: 7 of 7 items shown` (route 2 left out), a main-line start walks past 10 steps and counts every item between, a copy with an item no route reaches inside the span exits 3 naming it under `not shown in the span:`, and an explicit `--steps 3` still stops the walk short (exit 1, never reached, no span); a copy with a symbolic link out of the folder exits 1 on either engine naming the link once with the fix (Phase 48, item 5), and one with a link inside the folder passes; video segments (Phase 49, item 4), each step a line ending `view n of m`: `segmentsAlone` (`range-a`, no lines after it, carrying six segments past its range) prints `view 1 of 6` to `view 6 of 6` on consecutive steps, then moves on to the story's end, every item visited, no stuck player, exit 0; `segmentsAfterLines` (`video-chain` looping 0-1 s under its two lines, three segments past that) prints the views on its last line only, then walks on to the end, exit 0; `segmentsAtEnd` (a segment item appended as the manifest's last item) steps all three views and ends with `story ended at step N`, N the step of `view 3 of 3`, exit 0; `--trace FILE` (Phase 54, item 2): on the whole demo with `--steps all`, drained every 3 steps (`KINETIC_CHECK_GAME_TRACE_DRAIN_STEPS`), the file holds one JSON record per line, the walk's first, `n` from 0 with no gap, the item records' ids the walk's own steps in order and an end record last, then check-game's `visit` record for Route 3's going back and that load's records, `n` from 0 again (the red door, its choice, the route's line, the doors offered again), the summary says `trace: N records written to FILE, 0 dropped` with N the file's lines, exit 0; a copy whose player keeps no trace (stamped 1.9.1) exits 1 before the walk naming its player and the fix; `--trace` with no file, or a folder for FILE, exits 2 before any browser starts; `--lang` (Phase 56, item 10) on a copy of `fixtures/lang-demo` (FAILs naming its build command when missing): `languageWalks` walks German to the end with the first line ending `, language de`, the German lines on its steps and the missing `floor-2` in English, and reports `floor-2` as the one fallback and `text-thought` as the one stale line met, exit 0; Japanese reports none of either, the base says there is nothing to check, a walk without `--lang` prints no language lines, `--lang xx` exits 2 before any browser starts, and a copy without `lang/de.js` opens in English and exits 1 saying so; a line in a text box (Phase 64 item 10, `boxedOverflow`) is judged against its box: a copy whose small `note` box holds a line taller than it warns once `N px above its box 'note'`, the short line after it in the box warns nothing and shows as a step, exit 0; whole routes (Phase 69 item 2c, `wholeRoutes` and `wholeRoutesPart`) on an invented story of a scene two routes share and two overlapping choices later items test: the shared scene read once, each route read whole, `went back for a choice's next route 2 times, jumped to another part of the story 2 times, 2 items read again`, an `--until` between the two choices' last effects with its span whole, a `--start-at` inside a route going back for the other; on WebKit, a page whose process is killed (`KINETIC_TEST_PAGE_DEATH`, `player/scripts/webkit/puppet.mjs`) twice on a followed route, once from `--start-at` and once on a visit: said once per death, the steps, summary and `--trace` file those of a walk with no death (`pageDies`, `pageDiesOnVisit`), and one killed at every key from one on: exit 1 with where to resume (`pageDiesAgain`) |
| `trace` | both | the item trace for tests (docs/plan.md Phase 54 item 1, `src/render/trace.ts`) on the demo, opened with `trace: true` (`window.KINETIC_TEST_TRACE` set before the player starts): the load's screen as record 0, a Tab skip burst from the first item to the last one read traced item by item in story order as skip arrivals, `n` from 0 with no gap, nothing dropped, each `kinetic:item` event's detail the array's record itself; without the flag no `__kineticTrace`, no `__kineticTraceDropped` and no event; then the testing library's `trace()` (Phase 54 item 2) through `openGame(folder, { trace: true })` on the run's engine, one part each: `libraryPick` (the first call holds only record 0, the load's screen, nothing dropped; after a Space walk to the decision and route 2 picked by its digit, the next call holds the records since, `n` going on with no gap: every item to the decision in story order, the decision's choice record answered by the reader, not Play all and not walked, with its routes in order, and route 2's first item inside the route; a call with nothing new resolves no records), `libraryPlayAll` (a Play all run from the opening to the end card: `n` from 0 with no gap, nothing dropped, every item of the demo once but Route 3's going back (a decision's item shown again under its choice offered again at a `"return"` route's end, a walk arrival with its choice record next, aside: Phase 63 item 12b), only the demo's four decisions' choice records, each answered by Play all, the nested route's items inside both routes, the aftermath after every route, an end record last), `libraryRefusals` (`trace()` rejecting on a game opened without `trace: true`, and on copies whose player keeps no trace, one stamped with an older version and one with no version stamp, naming the player and the fix); `overlappingChoices` (Phase 69 item 2c): a Play all run of `checkgame`'s whole-routes story, its records each route read whole with the lead-in before each part, `n` with no gap, and `current()`'s `jumps` and `skipped` telling each jump and what the player skipped by itself |
| `versions` | both | the versions on the Esc screen (docs/plan.md Phase 51 item 4), each part on a copy of a demo written under the scenario root with its manifest changed, read at 1920x1080, 1280x720, 800x600, 700x900, 600x900 and 480x270 (the Mac app's smallest window) with the screen scrolled to its end: `shown` (the demo with `title` and `version`): the heading reading the name then the version, the version inside it after the name's last line, smaller and dimmer than the name, whole and in the window; `Kinetic x.y.z` (the repo's VERSION) in the bottom-right corner on the ground below the sheet (a probe on the sheet's grid area), on the panel and outside the key grid, in the window, over none of the sheet, the grid, the settings, the heading, the hint, the Keys heading or any control (Fullscreen \| Window and Exit among them); the page title the name alone; `longTitle`: a 200-character title wrapping onto several lines and a 40-character version with no space whole after it, in the window, nothing scrolling across, the corner line still clear; `versionAlone`: no title, the version alone where the heading would be (a `p`, no heading), on or above the hint's line and before the keys, the page title `Kinetic` (1280x720, 480x270); `withSound` (the audio demo with a version): the `Sound off` pill `v` shows over the Esc screen clear of the corner line, and the Volumes sheet clear of it wherever the sheet fits the window, and at 480x270, where it cannot, over it (the point under the line's centre in the Volumes scrim); `KINETIC_VERSIONS_SHOTS=<dir>` saves the Esc screen at 1280x720 and 480x270 and the long title at 800x600 and 480x270 |
| `progress` | both | export / import progress: one browser reads, bookmarks, sets 2.00x and exports (a real download of `<storyId>-progress.json`, checked field by field; "Progress exported" in the `#flash` pill, solid above the open Esc screen, every settings row where it was); a fresh profile on the same folder refuses another story's file in the pill, still fully shown 600 ms past a mode pill's hold, nothing on the screen moving (no box, nothing stored), then imports the real file through the confirm box and reloads onto the same item with the bookmark, 2.00x and help closed; one more item survives a reload (saving automatic again) |
| `catalogue` | both | the player's words (docs/plan.md Phase 56 item 2) in the pseudo-locale on every screen and sheet: the Esc screen at 1280x800 and 600 wide with each "?" tip open, the reset box at both sizes, three import refusals and the close-tab note (pills), skip, auto-forward, bookmark, route, segment and sound pills, hidden text, the branch map with a card (also 600 wide), a route's, a decision's and a card's tooltip, a deleted card and its undo note, a decision counting down under Play all routes (both sizes), decisions picked by hand, an end card (both sizes), a decision offered again with its return row (both sizes), the empty folder's notice, the audio demo's Esc screen and Volumes sheet at both sizes, under a stand-in voice engine the voice model's offer, its tip, progress, error, each voice code a game app sends (the row's message, or its opened "?" for a machine that cannot run the voices, the catalogue's words for the code and never the app's English detail, docs/plan.md Phase 56 item 7), installed row (both sizes) and removal box, and on the language demo the Esc screen with its Language control and the open language list (both sizes; each language named in itself is exempt, as game text is); each fails on a visible word, accessible name, hint or page title with a letter outside the markers (game text and key caps aside) or a text box that overflows or clips |
| `languages` | both | a game's languages (docs/plan.md Phase 56 item 3) on `fixtures/lang-demo` (built with `.venv/bin/python fixtures/build_lang_demo.py`; FAILs naming it when missing) and `fixtures/demo`: no Language control with one language; with several, the Esc panel as tall as a copy without `languages` at 1280x800, 700x600 and 600x900, the control on the title's line; the starting language from the browser's (`de-AT` takes German, `ja-JP` Japanese, French the base); the list by click and by Enter, Up, Down, Home and End, Escape, Tab and a click outside closing the list alone, Space picking in it and closing the screen with it shut; German picked mid-story and at a decision (prompt, labels, route pill; the player's own words and the page's `lang` staying the system's, English mid-story and French at the decision, the control's accessible name in English); the missing German line in English marked `en`; a Japanese thought upright, Arabic `dir="rtl"` and an Arabic thought upright; a bookmark landing on its item in German, Japanese and English; a reload keeping the language (the player's words staying the system's French); the choice kept per `storyId`; a listed language whose file is missing (the base, a pill in the system language, French); a Turkish speaker drawn `MELİS`; per-language pictures (docs/plan.md Phase 61 item 6, `files`): an image's picture and an animation frame swapping on screen and in the map's bookmark still as the language switches |
| `uilanguages` | both | the player's words in each of the 38 catalogue languages besides English (docs/plan.md Phase 56 item 4), one part per four languages: a browser started with the language as the reader's (`languages`), the page's `lang` that language; every character of its catalogue drawn by a system font in the Esc screen's and the end card's fonts; the Esc screen at 1280x800, 700x600 and 600x800 with each "?" tip open, the reset box (1280x800 and 600 wide), a decision and the end card (each at the three sizes), route, auto-forward and bookmark pills, the branch map with a card at the three sizes and its three tooltips; the audio demo's Esc screen and Volumes sheet at the three sizes and its sound pills; the language demo's Esc screen and language list at the three sizes; the Esc screen in a game app at the three sizes and the voice model's row under the stand-in host (offer, tip, progress, error, each voice code a game app sends in the language's words, ready, removal box). Each screen fails on a text overflowing, clipped or pushing its row wider, and on a word its language's catalogue does not give (an English message the language translates); the page's `dir` (`rtl` for ar, fa, he and ur, which are read in the mirrored layout); the end card's hint upright in zh, ja, ko, ar, fa, ur, he, th and hi, italic in the others |
| `rtl` | both | right to left (docs/plan.md Phase 56 item 5) with Arabic and with Hebrew as the browser's language (`languages`), one part each, plus `live`: the document `dir="rtl"`; on the demo at 1280x800 the game's name right of the hint, the Keys column right of Settings (above it at 600 wide, as left to right), each key row's words right of its caps, the arrow caps keeping ← left of →, the `m` row's chevron mirrored, each switch's knob at the left when on and at the right when off, the speed cell's label right of its readout and - right of + (a click near the track's left end raises the speed to its top, - lowers it), the Game window line with Fullscreen \| Window at its right edge and Exit at its left, the Progress buttons from the right; a decision's numbers right of their labels, its hint, the end card and the auto-forward pill reading from the right; the branch map not mirrored (`dir="ltr"`, its first decision left of every route, Full size left of Fit, its title at the left); the audio demo's Volumes sheet at 1280x800 and 600 wide mirrored (labels right of readouts, - right of each slider, a click near a slider's right end turning it down and near its left end up); the language demo's title bar (the name, then the hint, the Language control at the left, its list hanging from the control's left edge; at 600 wide the control on the name's line at its left), and in Arabic a route's title in the map's tooltip `lang="ar"` `dir="rtl"`; every screen through the `catalogue` audit; `live`: English, then Arabic picked in the Language control (the game's name and the line `lang="ar"` and `dir="rtl"`, the document staying `ltr` in the system's English and the Esc screen laid out as before, with no reload), then English, the story left to right again; `pillCard`: the `branches` route pill and end card check in an Arabic UI. `KINETIC_RTL_SHOTS=DIR` saves Arabic and Hebrew screenshots |
| `presentation` | both | a game's presentation (docs/plan.md Phase 57): on the demo, `look-tags` drawing `{i}` and `{b}` as italic and bold elements (computed `font-style` and `font-weight`) with no brace in the band, `look-speaker` drawing Ines's name and line in her `characters` colours (computed `color`) and a speaker with no entry keeping no colour of its own; a copy making her line a thought (her colour, italic, dimmer); `fixtures/lang-demo` in Japanese, her translated name keeping her colours and the tags read; a copy with tags in a decision's prompt and label, the choice screen drawing them as elements and the route pill as plain text; layered pictures (Phase 64 item 8) on a folder of its own (a room and two PNG sprites with transparent corners, one past the stage's edge): each picture's box against `layerRect` at 1280x720 and 1000x900 and the screenshot's pixels (the room through the corners, black where the stage clips), a sprite changing under a 2 s dissolve with the old stack beneath and the room's pixels unchanged (the blend's pixels on Chrome only: the WebKit driver's snapshot shows no running opacity ramp), a reload drawing the stack, and the `b` capture's pixels showing the sprites, over HTTP (a page from disk cannot read its pictures' pixels in Chrome); layers over videos and animations (Phase 65 item 2) on folders of their own, one per part (solid-colour videos made with PATH ffmpeg, PNG frames, the same sprites): a looping video with two sprites at 1280x720 and 1000x900 (the video in the stack filling the fitted stage and playing, each sprite against `layerRect`, the video's colour through the corners), reading on to a layered video of three views with no frame pairing either item's id with the other's stack, Space and Left stepping its `segments` (the view's colour beside the sprite), a reload there drawing the stack and playing, a video holding its last frame paused in its stack on its line and a reload there showing its `lastFrame` under the sprite with no video, an animation's frames changing under its sprite, and the `b` capture's pixels showing the sprites over the video's frame, over HTTP; playing on (Phase 65 item 3b, a folder of its own with an 8 s video and three frames, the first short): a sprite's expression changing over the looping video after a line, the item with `continues`, the same `<video>` element playing on in the new stack with its time never back below where it was (read every frame), a wheel step back and forward onto it starting it again on a fresh element, reading on through a dissolve taking out a canvas still of the frame under the old sprite (the screenshot's room the video's colour early in the dissolve, not black) while the same video plays on in the new stack, and over the animation the frame it was on staying under the new sprite, never its first; sprites over the reader's picture at a join (Phase 65 item 4b, a folder of its own: a decision whose routes leave the room, the hall with a green sprite of its own and a looping video, then a `text` item with red as its `layers`, a plain line, and a `text` item with blue, `keepLayers` and a 1.5 s dissolve): `joinEachRoute` takes each route in a fresh session and reads on to the join, red over that route's own picture (the hall's green gone) against `layerRect` and the screenshot's pixels, the video playing on under it in the same element, and the line after keeping the stack; `joinHallSteps`, through the hall, reloads on the line after the join (the hall with red drawn again), reads on to blue (the hall and red going out beneath, the hall with its green and blue coming in, then the screenshot's pixels showing them, red gone) and wheels back onto the hall (its green alone); text boxes (Phase 64 item 10) on a folder of its own (a phone as a layer of the room, a chat of five lines in its box with grey `in` and blue `out` bubbles drawn nine-slice from 48-pixel PNGs with 16-pixel round corners, a `boxClear` line, a German language file): `chatRun` reads the chat on, the band hidden, the box where `layerRect` puts it with its text scaled with the stage, the lines in order, the newest at the bottom, in bubbles at the left and out at the right with the words inside them and white on blue, the screenshot's pixels showing each bubble's corners transparent just inside and its edges its colour past them, the oldest line clipped off the top once the run is too tall, the names and `{i}` drawn, the `boxClear` line alone, then wheel steps back to chat-5 (the whole run) and chat-3 (the run as it was there) and to the band line (the box hidden); `chatReload` reloads on chat-3 and draws its run again; `chatTranslated` enters chat-5 in German by `#start`, the four translated lines in German (`lang` de), the fifth in English, the names translated; `nvlPage` (Phase 64 item 11b, a folder of its own: a light room and a page box over the whole stage, as the converter's `nvl` box, with `padding`, `shadeArea: "stage"` and `throughBand`) reads two page lines (the shade covering the whole stage where `layerRect` puts it, the lines' area the stage less the padding with the words inside it, the screenshot's pixels at the top corners and side margins the room dimmed by the shade), then an ADV line (the page hidden, the line in the band, the room undimmed), then the next page line (the page back with both earlier lines, the ADV line not among them), then wheel steps back to the ADV line (the page hidden) and the second page line (the page as it was); screenshots in `.tmp/presentation-shots/` |
| `http` | both | the demo served over HTTP as a web host serves it (docs/plan.md Phase 57 item 11d; the testing library's `http` option, `player/scripts/testing/serve.mjs` on 127.0.0.1): check-game `--http --steps all` shows every item (Route 3's going back on its visit after the walk) with no error; a bookmark stored with its picture and its card on the map, a reload and a reopen on the same port with the kept profile resuming the place; the same profile on another port, or the folder from disk, starting at the beginning (storage is per origin); the audio demo's music starting and playing on |
| `resume` | both | the resume matrix (docs/plan.md Phase 61 item 1): its table and runner are `player/scripts/testing/resume.mjs` (its header says how to add a row), one part per row, each on a folder of its own built from the demo's pictures and `floor-clip.mp4` (a train journey: a main line with a video, a decision of three routes, two going on to a shared span, a decision following it, an end). For Play all routes off and then on, each row opens the folder with `openGame` (a kept profile, the item trace on), reads to its state, records the screen (the item, the open routes from the trace, an open choice's rows and whether its countdown runs, the end card, an open Esc screen or map, the setting, the stage's video) and the state record saved there, then compares after a reload and after closing and opening again with that record as `savedState`: a plain main-line item, an item inside a route, an open choice (waiting with Play all routes off; on, its countdown starting again, more seconds left than before the reload), the end card, a route inside a shared span (the route that led in kept), a following decision's route entered by the earlier pick, a route inside the second chapter with the Esc screen naming that chapter (Phase 61 item 3), and a landing by the branch map on a chapter inside a route (its heading focused and Enter; the route open, the Esc screen naming that chapter; Phase 63 item 1), and a choice offered again by a route going back with content and by a filler one (drawn over the choice's own item, saved at the route's last item; with Play all routes on, the countdown's next row the line the content one came in by and another line after the filler one, Phase 64 item 3) all come back as they were; states not kept say so and check what comes instead: an open Esc screen or branch map (the item beneath, the screen closed), a video partway through (the item, playing again from its start), one read past before and played again by Space (the item, held paused at its start on its poster, as a load is a jump) and auto-forward running (the line, still there past its hold: every load starts manual); and each run's `errors()` empty |
| `stableids` | both | stable ids on re-conversion (docs/plan.md Phase 61 item 15; docs/extracting.md, "Re-converting: stable ids"): `fixtures/renpy_demo` converted with `.venv/bin/kinetic extract` (FAILs naming it when missing), a reader opened with `openGame` (Play all routes off) going into the garden route, the saved state record read back; the script copied with a line added near the start and one in that route and converted again with `--previous` naming the first folder (and once without, whose ids for the saved line moved): only the two added lines have new ids, the record's line, decision and route ids name the same things, the record given as `savedState` opens the new folder on the same line, Space reads on to the route's new line and on to where the routes meet, and each run's `errors()` empty |
| `timed` | both | timed items (docs/plan.md Phase 66 item 1; docs/content-format.md, "Timing") on a folder of its own (solid-colour PNGs written by the scenario): one Space from a line plays a black screen held 2 s and three pictures held 0.3 s each by themselves, each its own picture loaded, and stops on the next line; Space during the black ends it at once; the wheel back and forward passes over them; Tab skip shows one of them and passes the rest in no time; `b` during the black bookmarks the line before it; a reload during the black and `#start=` naming a timed picture open on that line; auto-forward holds them their own time, not a line's minimum. A decision's timed `after` picture (docs/plan.md Phase 67 item 1), on another folder: two doors rejoining at a line, then a hall with no line and `moveOn: 0` that a second decision hangs off; with Play all routes off one Space on the line before it enters the following decision's route with no choice screen and no second key, its line over the hall (`afterPicture`); the wheel back from that line lands on the line before the picture and forward again on the route's line; a bookmark there names it and a reload resumes there; with Play all routes on the same Space enters that route too; an ordinary decision off it shows its choice at once, which waits for a pick (`afterChoice`). Screenshots in `.tmp/timed-shots/` |
| `skippictures` | both | what the reader sees of each picture in a skip (docs/plan.md Phase 69 item 4; docs/content-format.md, "Timing"), the screen watched as it is painted (`scenarios/screenwatch.mjs`, below) on a folder of its own of 4K pictures of one colour each, so a decode takes longer than a skip stays: a plain cut, a dissolve, a fade through black, a fade-in, a rise out of black, a pulse from nothing, a flip-book, layers that fade in on a picture and on a line, a video, and a black picture and one of `moveOn: 0` that are passed. Every other picture is painted whole, in order, with no frame black or half drawn between: `unseen` on a first reading with "Skip unseen content too" to a choice, then armed there through a route (from disk, where Chrome may not read that the black picture is black, so it shows there); `seen` over HTTP with Tab over what an earlier, shorter copy of the story was read to, on a fresh page, ending whole on a fade-in, Space there playing the next picture's dissolve; and `space` (item 4c), no skip: a Space at an ordinary pace, its line in with the key press; Space every 120 ms, then after a reload the wheel both ways, through cuts, dissolves, layered pictures, an animation and videos, with no frame black, no press lost and the last picture whole; then (item 4d) a flip-book of 12 such pictures, as an animation and as an animated layer, each opened on a fresh page and each read on to at an ordinary pace, with no frame black and the frames in order to the last, every one of them at the ordinary pace |
| `textpauses` | both | text that pauses (docs/plan.md Phase 66 item 6; docs/content-format.md, "Text tags" and "Timing") on a folder of its own (a room, a line in three `{w}` parts, a line with a `{w=1}` part, a `{nw}` line, two lines after it, a French file giving the first line four parts of its own): `threeParts` reads the line one part per Space (the stage's `data-part` and the text seen, the rest drawn hidden after it with the line's height the same throughout), then on to the timed line's first part; `timedPart` lands on the line whole by `#start`, reads on to the timed part showing its rest after its second by itself, its last part waiting, then from a wheel landing reads it again and Space shows the rest at once; `noWait` reads onto the `{nw}` line, which moves on after its text hold, the next line waiting; `wheel` lands back on the line read in parts and forward on the timed line, each whole and waiting, and back on the `{nw}` line, which stops there; `autoForward` holds each part its own hold and the timed part its second, every screen and part logged with its time from the page; `translated` reads the French line in its own four parts |

## Engines, short media and canaries

- Engines: a file may export `engines` (`["chrome"]` or `["webkit"]`),
  and a part may carry its own as `runsOn(engines, part)` in the file's
  `parts` (`scenarios/engines.mjs`); the part's wins, and neither means
  both. The runner skips a unit whose engines leave out its engine and
  counts it as skipped in the file's block and the totals. The table's
  Engines column says where each file runs: the story-logic files
  (`branches` but its route-pill part, `playall`, `follows` but its `day`
  parts, `shared`, `continueroute`) on Chrome only, `machost` on WebKit only.
- One part list on both engines: a run of both plans every unit from one
  load of each file, so a file's `parts` must be the same list on each
  engine. Before taking the lock every run loads the matching files on
  both engines and refuses (exit 2, naming the file) one whose lists
  differ. An engine-only part goes in the list as `runsOn(["webkit"],
  part)`, never spread in only `onWebKit`.
- Short test media: checks that wait loops out in real time play short
  copies with the same codecs and shapes, and one canary per file keeps
  the demo's real media at full length. `fixtures/build_audio_demo.py`
  also writes `<id>-short.<ext>` copies of its tracks (1.5-4 s) and
  `short-tracks.json`; `audio`'s loop parts and `voiceHold` play them,
  and `partwayLoop` is the canary. `fileend` makes its clips at run time,
  3 s for `webm` and `mp4`, 6 s for the `mkv` canary. `videosound`'s
  WebKit `syncKeyRule` loops 6-8 s of a copy; `sync` is the canary. Every
  check still holds sample for sample and frame for frame, and each
  canary is marked `// canary` in its file.
- Time scale: the parts that wait out the player's timers open at
  `timeScale: 0.25` (above): `spoken/lateLine`, `resume/autoForward`,
  `playall`'s menu, rewind and choice-skip sessions and `branches`' two
  Play all reloads. `playall/manualSession` runs at real time as the
  canary, and Vitest pins the real hold rule, countdown and spoken-line
  wait and that the scale applies only when a test sets it.

## The player's words

Every word the player draws or names for assistive tech (the Esc screen,
help, settings, tips, the Volumes sheet, pills, confirmation boxes,
decision hints, the end card, the branch map and its cards, the page
title) comes from one catalogue by key; no render module draws a literal
(docs/plan.md Phase 56 item 2). Game text and key caps (Space, Esc, Tab,
Enter, letters, digits, arrows) are not the catalogue's: a sentence naming
a key takes it as a placeholder, so a translation keeps it as keyboards
print it.

- `player/src/i18n/en.ts` holds the English, the source of truth: stable
  dotted keys (`config.skip.section`), `{name}` placeholders, and plural
  messages as objects keyed by CLDR plural category (`{ one, other }`).
  Each entry's doc comment says where and how it is used; it becomes the
  translator's note.
- `player/src/i18n/catalogue.ts` looks messages up: `t(key, params)` in
  the UI language, falling back to English per message (a key a language
  lacks, or a language the catalogue lacks); a plural picks its category
  from `params.count` by `Intl.PluralRules`; number parameters go through
  `Intl.NumberFormat` (`formatNumber`). `setUiLanguage(tag)` switches the
  language live: each component draws its words inside `localized(draw)`,
  which runs again on every change, and `src/i18n/document.ts` keeps the
  page's `lang` on the UI language and its `dir` on that language's
  direction ([Right to left](#right-to-left)). The
  UI language follows the system languages alone: the best catalogue
  match of `navigator.languages`, in their order, matched as a game's
  starting language is (`de-AT` takes `de`, `zh-TW` takes `zh-Hant`,
  `es-MX` takes `es-419`); otherwise English (`uiLanguageFor` in
  `player/src/i18n/languages.ts`, which also holds the game's
  starting-language match, text direction and per-language reading
  factors). The game's Language control changes the story only (its
  text, speakers, prompts, labels, title and version, each with its own
  `lang` and `dir`), never the player's words, the page's `lang` and
  `dir`, or the `ui` a game app is told: an explicit pick of the game's
  original language once pinned the controls to it over a Mac app's own
  language (docs/plan.md Phase 56 item 7c).
- Other languages are PO files, `player/locales/<tag>.po` (the tag a BCP
  47 tag: `de`, `pt-BR`, `zh-Hans`). `msgctxt` is the key, `msgid` the
  English; a plural message is one entry per category the language needs,
  `msgctxt` `key#one`, `key#few` and so on. An empty `msgstr` is
  untranslated (English shows); a fuzzy entry is used.
- `npm run i18n` (`player/scripts/i18n.mjs`, which every build also runs)
  writes the template `player/locales/messages.pot` from `en.ts` (English's
  plural categories only, one and other) and compiles every `<tag>.po`
  into `player/src/i18n/locales.generated.ts`, which the bundle carries.
  It also writes `apps/host-words.json`, the game apps' own words (the
  `host.*` messages: the Mac menus and alert, the Windows error box) in
  English and every language, with a digest of `en.ts` and the PO files
  it came from (`sourceDigest`), which the app host build
  (`converter/kinetic_extract/app_hosts.py`) embeds in each host and
  refuses when stale (docs/plan.md Phase 56 item 7;
  apps/README.md, "The apps' own words"), and
  `converter/condition-words.json`, the converter's own words (the
  `converter.*` messages: the prompt and route labels `kinetic extract`
  writes for a decision made from an `if` chain, docs/extracting.md,
  "Conditions", the prompt of a menu with no caption and the line before
  a decision that follows another's join) in English and every
  language that has them, which
  `kinetic_extract/conditions.py` reads and the wheel carries. All four
  are committed; `npm
  test` (`scripts/i18n.test.mjs`) fails while any is stale, and the
  compiler reports and leaves out an entry with an unknown key, a wrong
  plural shape or placeholders that differ from the English. The PO
  reader is `player/scripts/po.mjs`.
- `npm test` also holds every `<tag>.po` to a complete catalogue
  (`auditLocale` in `scripts/i18n.mjs`): its header says it is an
  unreviewed draft; every message is translated, the `converter.*`
  messages included, each with the English placeholders; every plural
  message
  has each CLDR category the language uses
  (`Intl.PluralRules(tag).resolvedOptions().pluralCategories`: Polish
  one, few, many and other; Japanese other alone); and each plural form
  keeps the English placeholders, `{count}` aside only in a category
  that one number alone takes (German "one" may read "Eine Route";
  Russian "one", also 21 and 31, may not).
- To add a language: copy `messages.pot` to `<tag>.po`, add the draft
  header comment (as the others have it), fill each `msgstr`, add the
  entries for any plural category the language has beyond one and other,
  run `npm run i18n` and `npm test`, and run `npm run verify --
  uilanguages` and `npm run verify -- --webkit uilanguages`, which take
  every PO file.
- To correct a translation: edit its `msgstr` in `<tag>.po` (keep each
  `{placeholder}` and the file's own terms), run `npm run i18n` and `npm
  test`, and run the `uilanguages` scenario on both engines: a longer
  wording must still fit its control at 700x600 and 600 wide. Remove the
  "unreviewed draft" line from the header only once a fluent reader has
  checked the whole file.

- To add a message: add it to `en.ts` with its doc comment, draw it with
  `t()` inside the component's `localized` drawing, and run `npm run
  i18n`. A word a game app draws itself takes a `host.` key; the app reads
  it from `apps/host-words.json` (Swift `HostWords` in
  `apps/macos/HostWords.swift`, Go `hostWords` in
  `apps/windows/hostwords.go`), so rebuild the apps after `npm run i18n`.
- A game app's voice error or unsupported machine comes with a `code`
  (apps/README.md, "The voice bridge"); the Voice row shows the
  catalogue's `voice.code.<code>` for it (`voiceProblem` in
  `player/src/render/voicemodel.ts`), and only an unknown code shows the
  general words with the app's English detail (`voice.detail`). A new
  code needs its `voice.code.` message in `en.ts` and every PO file.

The pseudo-locale, `en-XA` (`player/src/i18n/pseudo.ts`), is for tests
only: every English message with its letters accented, padded with short
words to about 140% of its length and wrapped in `⟦ ⟧`, placeholders kept.
A screen drawn in it shows any word that does not come from the catalogue
(no markers) and any box too tight for a longer language. Readers cannot
reach it: the player turns it on only when the page has the test flag
`window.KINETIC_TEST_LOCALE = "en-XA"`, which a launcher's page script sets
before the player starts, as the sound flag is set
(`player/scripts/testing/testlocale.mjs`; `open(name, { locale:
PSEUDO_LOCALE })` in a scenario). The `catalogue` scenario walks every
screen and sheet in it on Chrome and WebKit (`npm run verify -- catalogue`
and `npm run verify -- --webkit catalogue`). Its page-side reader
(`INSTALL_AUDIT`) fails a screen on a visible text node, `aria-label`,
`data-hint` or `title` with a letter outside the markers, and on a text
box wider than itself (a text or box on show inside it reaching past
its sides: the wider scroll width an invisible hit area gives, a "?"
tip's finger-sized ring, is not counted), one pushed past its flex row's
edge, one outside the window or clipped by a box that does not scroll.
Game text is exempt by where it is drawn (the band, a decision's question
and route labels, the game's name and release, the map's labels), as are
a voice engine's own messages, which come from the game app.

The catalogue's languages (39, English the source): Arabic (`ar`),
Bulgarian (`bg`), Catalan (`ca`), Chinese Simplified (`zh-Hans`) and
Traditional (`zh-Hant`), Croatian (`hr`), Czech (`cs`), Danish (`da`),
Dutch (`nl`), English (`en`), Finnish (`fi`), French (`fr`), German
(`de`), Greek (`el`), Hebrew (`he`), Hindi (`hi`), Hungarian (`hu`),
Indonesian (`id`), Italian (`it`), Japanese (`ja`), Korean (`ko`), Malay
(`ms`), Norwegian Bokmål (`nb`), Persian (`fa`), Polish (`pl`), Portuguese
of Brazil (`pt-BR`) and Portugal (`pt-PT`), Romanian (`ro`), Russian
(`ru`), Slovak (`sk`), Spanish of Spain (`es`) and Latin America
(`es-419`), Swahili (`sw`), Swedish (`sv`), Thai (`th`), Turkish (`tr`),
Ukrainian (`uk`), Urdu (`ur`) and Vietnamese (`vi`). The 38 besides
English are drafts written by an AI model, each marked so in its header.

The `uilanguages` scenario checks each of them (`npm run verify --
uilanguages`, and `--webkit`): a browser started with the language as
the reader's shows the player's words in it, and every screen and sheet
of the `catalogue` file is read with the same reader (`INSTALL_AUDIT`) at
1280x800, 700x600 and 600 wide. A screen fails on a text box too small for
its words, and on a word the language's catalogue does not give: an
English message the language translates is caught, and one the PO keeps
identical ("Kinetic") is the language's own. Arabic, Persian, Hebrew and
Urdu are read in the mirrored layout.

Glyphs: the same scenario draws every character of each language's
catalogue on a canvas in the computed fonts of the Esc screen and the end
card, under the page's `lang`, and fails on any drawn as the missing-glyph
box an unassigned code point (U+0378) draws. On macOS both engines draw a
character no system font has as that same box, which the check proves
each time by catching assigned characters of scripts macOS lacks (Kawi,
Garay, Todhri, Ol Onal). Windows cannot be checked here; index.html's
`:lang()` stacks name its system faces after the Mac's, and `system-ui`
(Segoe UI) ends every stack:

| Script | Languages | macOS face | Windows face |
|---|---|---|---|
| Latin, Cyrillic, Greek | bg ca cs da de el es es-419 fi fr hr hu id it ms nb nl pl pt-BR pt-PT ro ru sk sv sw tr uk vi | San Francisco (`system-ui`) | Segoe UI (`system-ui`) |
| Arabic | ar, fa, ur | Geeza Pro (Urdu: Noto Nastaliq Urdu first) | Segoe UI, then Tahoma |
| Hebrew | he | `system-ui`, Arial Hebrew | Segoe UI |
| Thai | th | Thonburi | Leelawadee UI |
| Devanagari | hi | Kohinoor Devanagari | Nirmala UI |
| Chinese, Simplified | zh-Hans | PingFang SC | Microsoft YaHei UI |
| Chinese, Traditional | zh-Hant | PingFang TC | Microsoft JhengHei UI |
| Japanese | ja | Hiragino Sans | Yu Gothic UI, then Meiryo |
| Korean | ko | Apple SD Gothic Neo | Malgun Gothic |

Chinese, Japanese and Korean faces have no italic, and neither have the
Arabic-script, Hebrew, Thai and Indian-script faces (on macOS Geeza Pro,
Noto Nastaliq Urdu, SF Arabic, SF Hebrew, Arial Hebrew, Thonburi, the
Kohinoor faces and the Sangam MN and MN faces have no italic), so the
browser would slant them itself: under one of those UI languages (zh,
ja, ko, ar, fa, ps, ur, he, yi, th, hi, mr, ne, bn, gu, pa, ta, te, kn,
ml, or, si) the end card's hint and the resume notice (class
`ui-aside`) are upright, as a thought in those languages is, told apart
by its colour.


## Right to left

The document's `dir` follows the UI language (`applyDocumentLanguage` in
`player/src/i18n/document.ts`, by `textDirection` in
`player/src/i18n/languages.ts`): `rtl` for Arabic, Persian, Hebrew and
Urdu, `ltr` otherwise. A game language picked on the Esc screen turns
only the story's strings right to left (their own `dir`); the screen
keeps the system language's direction. `index.html` is
written in logical properties (margins, padding, insets, radii and
`text-align` by start and end), and grids and flex rows follow the
direction, so every screen mirrors: the Esc screen, help, the Volumes
sheet, the confirmation boxes, the end card, the pills and the choice
list. What CSS cannot say logically is flipped under `:dir(rtl)`: the
hairline between settings rows (its background position), the `m` row's
chevron and the marks before the Esc screen's, the reset box's and the
Volumes sheet's titles (mirrored with `scaleX(-1)`). Switches put the
knob at the inline end when on. Native range inputs run from the right
under `direction: rtl` in Chrome and WebKit, clicks and drags included;
the player draws no fill of its own, so nothing else follows. The
Language control's list hangs from the control's inline end
(`placeList`). Not mirrored: the branch map (its panel is `dir="ltr"`;
its words come from the catalogue and a label keeps its own `dir`),
pictures and video, key caps, and the arrow keys, whose caps keep ← left
of → (`dir="ltr"` on that row's caps). Game text keeps its own `lang` and
`dir` per string whatever the UI language. Urdu's Nastaliq face stands
tall: under `:lang(ur)` the controls are about 4px taller (`--k-ctl-h`) and a
capsule's words ride 0.2em higher. The `rtl` scenario checks the
mirrored geometry; `uilanguages` reads ar, fa, he and ur mirrored.

The #flash pill and the end card are both centred near the top. While
the end card shows, the pill stands 8px under the card's box (or at its
usual 8% of the window when that is lower), re-placed when the card
shows, hides or changes, and when the window or the card changes size;
under the Esc screen, whose ground covers the card, it keeps its 8%
(`pillTop` in `player/src/render/app.ts`). `branches` (English) and
`rtl` (Arabic) check the two boxes apart at 1280x800, 700x600 and
600x900.

## WebKit

`--webkit` gives the runner's child processes `KINETIC_ENGINE=webkit`
(`--engine all` gives each its unit's engine); `harness.openScenario`
then starts a WebKit driver instead of Chrome, one per session. Each
driver process is a fresh profile, as each Chrome session's context is.
A WebKit-only run runs up to 6 units at a time (`--webkit-jobs`), memory
allowing; units start longest first by
`.tmp/scenario-times-webkit.json`.

- What runs: `apps/macos/driver/main.swift`, a WKWebView host set up by
  `apps/macos/WebViewSetup.swift`, the one source the macOS game app also
  compiles (file access, media autoplay, file loading, the download
  policy, the page-to-host bridge, and the game window's class,
  `KineticWindow`, which drops every key the page leaves unhandled). A
  key the page leaves unhandled comes back from the web view to that
  window, and the driver reports each as a `windowkey` line
  (`page.windowKeys`): `dropped` where the window drops it, `appkit` if
  it ever reaches NSWindow's own `keyDown` (apps/README.md, "Keys in the
  macOS app"). CDP's `autoRepeat` on a key sends a held key's repeat
  (`isARepeat`). A keydown held with ⌘ (CDP's `modifiers`) goes through
  the driver's NSApp, which offers it to the window as a key equivalent
  first, as AppKit does for the app's key window, and reports the answer
  as a `keyequivalent` line (`page.keyEquivalents`). A session opened with
  `host` gets the app's own bridge (`KineticHostBridge`) with a recording
  host: the driver's `host` request installs it before the first page,
  each message the page sends comes back as a `hostmessage` line, and
  `hostDisplay` changes the mode as the reader's green button would. A
  `language` message is also carried out as the game app does it, with
  the app's own `apps/macos/HostWords.swift`: the driver's window takes
  the title and a `hostlanguage` line reports it with the app's menu words
  (`page.hostLanguages`); the `hostWords` request (`page.hostWords`)
  answers which language the app picks before its page loads for lists of
  preferred languages, and its alert's words. The harness's recording host
  keeps language messages apart (`host.languageMessages()`; `messages()`
  holds the rest).
  Without it the page runs as in a browser tab; a `window.close()` the
  engine allows comes back as a `windowclose` line (`page.isClosed()`).
  `player/scripts/webkit/puppet.mjs` gives the harness the
  puppeteer and CDP calls it makes; scenario files are unchanged. The
  creators' testing library starts the same driver with
  `--profile=<dir>` when a test keeps a profile: the page's storage is
  then kept in that folder (WebKit's private directory-rooted data
  store), so a later driver given it resumes; the suite never passes it.
- The screen as painted: a screenshot has the page paint afresh and waits
  for each picture to decode, so it never shows what the reader sees
  meanwhile. `watchScreen` (`player/scripts/scenarios/screenwatch.mjs`)
  gives every frame painted until it is stopped, small, with its time:
  Chrome's screencast (give the page the whole `CHROME_SCREEN` as its
  viewport: a smaller one is sent with black round it), and in WebKit the
  driver's `watch` request, which reads its own window from the window
  server every 8 ms (no permission asked; a playing video is not in it).
- Build: the first run compiles the driver into
  `.tmp/webkit-driver-build/<hash>/` (about 6 s, ad-hoc signed); later
  runs reuse it until a Swift source, the voice helper it embeds
  (apps/voice) or the words table it embeds (`apps/host-words.json`)
  changes. It needs macOS and Xcode or
  the Command Line Tools (`xcode-select --install`); without them the run
  stops with that message.
- Nothing on screen: the driver is an accessory app (no Dock icon, never active)
  whose one borderless window sits off every screen. It checks that
  before showing the window and whenever the displays change, and quits
  rather than show it; if it ever became the active app it hands focus
  back and fails the session's console check. It writes nothing under
  `~/Library/WebKit`.
- Private WebKit hooks keep the hidden page running as if in front (no
  occlusion, no hidden-page throttling, a 1x scale override) and feed it
  mouse moves and layer-tree waits. The driver's ready line reports each;
  if a macOS update removes one, the run stops naming it rather than
  give wrong results.
- Mouse buttons: WebKit reads a mouse event's `buttons` from
  `+[NSEvent pressedMouseButtons]`, the machine's real mouse, so the
  driver answers that method from its own pressed button, as WebKit's test
  runner does. Before, a press read as unpressed, and one that met the
  user's own button held down in any app reached the
  page as a chorded `pointermove` instead of its `pointerdown` or
  `pointerup`: on and off, map drags scrolled nothing and card clicks
  opened nothing (docs/plan.md Phase 55). A mouse request answers once
  the page's pointer event has fired (a page that cancels `pointerdown`
  gets no `mousedown` or `mouseup`).
- Silent: WebKit has no fake output stream, so the driver mutes its page
  (`_setPageMuted:`). Media still plays, its clocks and events run, and
  the gesture rule holds; the muted output plays zeros. A driver that
  cannot mute stops the run. A muted page playing Web Audio still opened
  a Core Audio output (docs/plan.md Phase 47, item 18), so the test sound
  flag above, which holds the player's master gain at 0, is what keeps
  its sound silent; the tap (`soundtap.mjs`) reads the mix before the
  master.
- Covered: the app's engine and web view configuration. Not covered:
  Safari itself (same WebKit, its own settings and window); the app's
  persistent storage (each driver keeps its store in memory); Retina
  (pages render at 1x, as in headless Chrome, unless a scenario sets
  `deviceScaleFactor`); fullscreen (WKWebView has element fullscreen
  off, so the five checks that need the page fullscreen are PARTIAL:
  three in `reading` and `screens`, two in `window`. Chrome has none,
  since the player's Keyboard Lock hands a short Esc to the page there,
  which the checks can see); the app's own window switching (the recording
  host stands in for it); a key taking the app's window out of real
  fullscreen (the held-keys checks show instead that no key reaches
  NSWindow's own `keyDown`, where AppKit's keyboard handling runs); the
  app's main menu (the driver has none: the ⌘H check shows instead that
  the web view hands ⌘H back unclaimed, where AppKit offers it to the
  menu).
- A check that branches on `onWebKit` (from the harness) does so only
  where WebKit's own behaviour differs, with the reason beside it:
  `branchmap` reads only `webkitUserSelect` (WebKit has no unprefixed
  `userSelect`), and `screens` focuses the settings button by script
  before Space (WebKit on macOS does not focus a button on click).
- A moved video's clock: once a `<video>` has had a
  `requestVideoFrameCallback`, WebKit stops advancing its `currentTime`
  after the element is moved in the page, while it still reads as
  playing (`paused` false) and fires no event (the WebKit driver, macOS
  27.2, 2026-12-09). Playing on (`continues`, docs/content-format.md
  "Playing on") moves the playing video into the new picture's place, so
  `player/src/render/visual.ts` seeks it to its own current time right
  after the move, on both engines, which sets the clock going again; the
  video's sound ignores so near a seek (audio.ts `videoSought`). The
  `presentation` part `playOnAcrossSprites` checks on both engines that
  the video's time goes on after the sprite change.
- A frozen compositor animation: WebKit can leave a Web Animations
  animation of `transform` unapplied, its `currentTime` running on while
  the screen, and getComputedStyle, stand at the value of its last seek
  (the WebKit driver, macOS 27.2: a load onto a moving picture, and an
  animation made under the hidden stage of the first load's help screen
  and sought before it showed, 8 loads in 30 under load). Seeking it
  again applies it. `player/src/render/motionrun.ts` (`holdApplied`)
  seeks each new motion window at the next frame, then watches it for a
  few frames once its picture has a box, seeking again whenever the
  pose should have moved and the drawn value has not; a motion drawn
  under a menu waits for the menu to close. The `presentation` parts
  `motionPushIn` and `motionHeldByHelp` read the zoom after such loads
  on both engines.

## Listening checklist

Agents cannot hear, and every automated run is silent, so the scenarios
check the sound through the player's hook. This list is the check by ear,
on fixtures/audio-demo, in real Safari, in desktop Chrome and in a Mac app
built for the demo (docs/plan.md Phase 47, item 11). Each step names the
screen by its item id and the key to press, then what you should hear;
the demo's own lines say the same. Report each step that does not match,
with the engine.

### Setting up

From the repo root:

```sh
.venv/bin/python fixtures/build_audio_demo.py
(cd player && npm run build)
.venv/bin/python tools/assemble_folder.py --force fixtures/audio-demo ~/audio-demo-play --mac
```

The builder needs ffmpeg on PATH. `--mac` adds `Kinetic audio demo.app`
to the folder and needs Xcode or the Command Line Tools (CREATE.md,
"Building the apps"); leave it out to test the browsers alone. Open the
folder in each:

```sh
open -a Safari ~/audio-demo-play/index.html
open -a "Google Chrome" ~/audio-demo-play/index.html
open ~/audio-demo-play/"Kinetic audio demo.app"
```

- Set the Mac's volume to a comfortable level. Headphones make the hum
  and the rain easier to hear.
- In a browser, click Window under "Game window" on the first Esc screen.
  The page then stays in a window, so Esc always opens the Esc screen
  (Safari takes the first Esc to leave fullscreen) and a new tab opens as
  usual. The app stays fullscreen.
- Each browser and the app keep their own progress. To run the list
  again, open the Esc screen, click Reset progress and confirm: the page
  reloads as a first load, with sound on and every volume at 100% (in a
  browser, click Window again).
- Wait for each step's sound before the next key unless the step says
  otherwise. One mouse wheel notch, or a short two-finger swipe, moves
  one screen.
- Play all routes stays on, its default, so the decision counts down and
  picks for you.
- In the app every step is the same, except that sound plays from launch
  and the "Press any key for sound" pill never shows (steps 1 and 48).

### Reading through

- [ ] **1. Open: `intro-title`.** The Esc screen covers the first card.
  Its Keys card lists V, "sound on / off", after H, and its settings have
  a Sound row: Volumes... and a switch showing On. Silence, and no "Press
  any key for sound" pill: in a browser the Esc screen covers it. In a
  browser, click Window now; that click is also what lets sound start.
- [ ] **2. Space.** The Esc screen closes. Silence.
- [ ] **3. Space -> `music-title`.** Silence.
- [ ] **4. Space -> `music-start`.** A calm tune fades in over about a
  second: slow, low notes, half a second each, rising and falling,
  looping every 8 s with no gap. If not: say whether the pill showed, and
  whether the loop leaves a gap or a jump.
- [ ] **5. Space -> `music-carry`**, a line over the same picture. The
  calm tune plays on without starting again. If not: it restarts from
  its first note.
- [ ] **6. Space -> `music-crossfade`.** Over 4 s the calm tune fades out
  while a brighter, faster tune of high notes fades in; midway you hear
  both.
- [ ] **7. Wait 5 s, Space -> `music-once`.** Within a quarter of a
  second the bright tune gives way to a fanfare: three short rising notes
  and a long ringing top note, about 3 s in all, then silence. It does
  not come back.
- [ ] **8. Space -> `music-partway`.** Groups of short beeps fade in, one
  group a second: three beeps a group for 3 s, then four a group, higher,
  for 3 s, then two a group, lower, then three, four and two again. You
  never hear single beeps: the track starts 6 s in and loops back to 3 s,
  both past them. Listen for 15 s to hear the loop, with no gap where it
  jumps back.
- [ ] **9. Space -> `music-stop`.** The beeps fade out over 2 s. Silence.
- [ ] **10. Space -> `amb-title`.** Silence.
- [ ] **11. Space -> `amb-start`.** A soft hiss of rain and a low, steady
  hum fade in together over a second.
- [ ] **12. Space -> `amb-carry`.** Rain and hum play on unbroken.
  Listen for 15 s: the rain loops every 6 s and the hum every 4 s, with
  no gap or click at either seam. If not: say which one stops or has a
  gap.
- [ ] **13. Space -> `amb-shrink`.** The rain fades out over a second, and
  the hum plays on with no break or dip. If not: the hum restarts or
  dips.
- [ ] **14. Space -> `amb-stop`.** The hum fades out. Silence.
- [ ] **15. Space -> `sfx-title`.** Silence.
- [ ] **16. Space -> `sfx-delay`.** Silence, then 1.5 s after the line
  appears a double knock: two low thuds a fifth of a second apart.
  Nothing else.
- [ ] **17. One notch back -> `sfx-title`, then Space twice within a
  second.** The knock never comes; the second Space reaches
  `sfx-channel`, step 18.
- [ ] **18. `sfx-channel`.** A siren starts at once, wailing up and down
  once a second. After 2 s a bell rings, and the siren stops dead at that
  instant; the bell rings out for about 3 s. If not: the siren goes on
  under the bell.
- [ ] **19. When the bell has died away, Space -> `sfx-overlap`.** The
  same siren; after 2 s the bell rings while the siren keeps wailing to
  its end, 6 s after it started.
- [ ] **20. When the siren has ended, Space -> `voice-title`.** Silence. A
  one-shot plays to its end when you read on, so an early Space leaves it
  sounding here.
- [ ] **21. Space -> `voice-mei`.** Mei: three quick, high, rising
  chirps, once.
- [ ] **22. Space -> `voice-theo`.** Theo: two slower, lower, falling
  chirps, once.
- [ ] **23. Space -> `voice-long`.** Mei chirps for about 8 s, rising and
  falling in turn. After 2 s press m: the branch map opens and the chirps
  stop where they are. Press Esc: the map closes and the chirps carry on
  from there. Before they end, press Space -> `voice-after`: the chirps
  stop at once. Silence.
- [ ] **24. One notch back -> `voice-long`, then a.** After a quarter of a
  second the long chirps start again from the beginning; press a at once
  ("Auto-forward on"). The line waits for the chirps: `voice-after` shows
  as they end, about 8 s after they began, where the text alone would
  move on after about 6 s. Press Space ("Auto-forward off") to stay on
  `voice-after`. If not: the line moves on while she still chirps.
- [ ] **25. Space -> `branch-title`, nine notches back, then Tab.** The
  wheel takes you back to "Next: one-shots..." (`sfx-title`); resting on a
  voice line starts its voice, so keep turning. Tab: "Skip on", the skip
  runs over the one-shot and voice lines in about a second and stops back
  on `branch-title` with "Skip off". No knock, siren, bell or chirp sounds
  on the way. If not: name what sounded.
- [ ] **26. Space -> `branch-ask`.** Silence.
- [ ] **27. Space.** The choice "Which route's music?" opens with Route 2
  highlighted and a countdown; the silence goes on. Press Space to take
  Route 2 now, or let the countdown pick it.
- [ ] **28. `route-cold`.** A fast, high trill fades in over a second,
  softer than the tunes before.
- [ ] **29. Space -> `route-cold-2`.** The trill plays on.
- [ ] **30. Space.** The choice comes back, saying Route 2 is done, with
  Route 1 highlighted; the trill plays on under it. Press Space.
- [ ] **31. `route-warm`.** Over a second the trill crossfades into warm,
  slow, low bell notes, one a second, each ringing out.
- [ ] **32. Space -> `route-warm-2`.** The bells play on.
- [ ] **33. Space -> `branch-join`**, a scene that sets no music. The
  bells play on: Route 1 was read last.
- [ ] **34. Three notches back to the choice, then 2.** The bells play on
  over the route's two screens and fade out within half a second on the
  choice, where Route 1 is highlighted. Press 2: `route-cold`, and the
  trill fades in. Space -> `route-cold-2`. Space: the choice comes back,
  since Play all routes plays every route again. Press 0, "Return to main
  route": `branch-join` shows and the trill plays on, since Route 2 was
  read last. If not: the bells come back here.
- [ ] **35. Space -> `video-title`.** The trill plays on.
- [ ] **36. Space -> `video-sync`.** The video plays: a bar crossing
  between two walls on violet. Within a quarter of a second the trill
  drops to about a third of its level, and the video's own sound starts:
  a click each time the bar hits a wall, once a second, over a low steady
  tone. The colour goes violet, rust, blue, then rust and blue in turn,
  2 s each, and green never shows. The tone steps up with each colour and
  changes as the colour changes. Every wall hit has one click, the hit as
  the clip jumps back from blue to rust too: none missing, none doubled.
  If not: say which hits lack a click or how far the clicks drift from
  the wall hits, and in which engine.
- [ ] **37. Space -> `video-sync-2`.** The clip plays on under the line,
  clicks and tone in step and not starting over; the trill stays low.
- [ ] **38. Esc.** The Esc screen opens, and the video, its clicks and
  tone and the trill all stop where they are. Esc again: all resume, the
  clicks still on the wall hits.
- [ ] **39. Space -> `video-sync-3`.** As step 37.
- [ ] **40. Space -> `pin`.** The clicks and tone stop, and over 3 s the
  trill fades out while the calm tune and the rain fade in.
- [ ] **41. Space -> `end`.** The calm tune and the rain play on.

### The controls

- [ ] **42. Walking back.** From `end`, one notch: `pin`, and calm and
  rain play on. One more: `video-sync-3` shows the video's still frame,
  and after a quarter of a second the rain fades out and the calm tune
  crossfades into the trill at its full level, with no clicks. Turn back
  quickly over several screens: nothing changes while the wheel turns.
  Rest on "Mei chirps for about 8 seconds..." (`voice-long`): the trill
  fades out and her chirps start. Rest on "The same siren and bell with
  no channel..." (`sfx-overlap`): no siren and no bell, silence. Rest on
  "Rain and hum play on..." (`amb-carry`): rain and hum fade in. If not:
  a one-shot plays on a screen you walked back to.
- [ ] **43. e.** Back on `end`; after a quarter of a second the hum fades
  out, the rain plays on unbroken and the calm tune fades in.
- [ ] **44. v, then v.** "Sound off": calm and rain stop at once. "Sound
  on": they fade back in.
- [ ] **45. m, then Esc.** The branch map opens, and calm and rain play on
  under it. Esc closes it.
- [ ] **46. Esc, then Volumes...** Esc: calm and rain stop where they are.
  Click Volumes... in the Sound row: a box titled Volumes shows Music,
  Effects and Voice at 100%, and calm and rain play again while it is
  open. Click Music's - five times: 50%, and calm and rain drop to half
  loudness at once. Click Effects' -: 90%, and the bell, the last
  one-shot played, rings at that level for at most 2 s, then stops (after
  a reload it is the knock, the game's first one-shot). Click Voice's -:
  90%, and Mei's three rising chirps, the game's first voice line, play
  once, since `end` has none. Click each + back to 100%; Effects and Voice
  play their samples again. Esc: the box closes, and calm and rain stop
  again under the Esc screen. Esc: the screen closes and they play on.
- [ ] **47. A hidden page.** In a browser, Cmd+T opens a new tab: calm and
  rain stop. Close it with Cmd+W: they play on from where they stopped.
  In the app, click Window on the Esc screen, close the screen and click
  the window's yellow button: silence; click the app in the Dock: they
  play on; then choose Fullscreen again. If not: the sound goes on while
  the page is out of sight.
- [ ] **48. Cmd+R.** In a browser the page resumes on `end`, nothing
  plays, and "Press any key for sound" shows in a small pill at the top
  right; nothing on the screen moves for it. Press Esc: the Esc screen
  opens, still silent. Press Space: the screen closes, the pill goes, and
  calm and rain fade in. Safari and Chrome both wait for that key, even
  where the browser would let the page play: if one plays at once or
  shows no pill, note it. In the app, calm and rain fade in a quarter of
  a second after the reload with no key and no pill; quit with Cmd+Q and
  open the app again, and they start the same way.
- [ ] **49. Five notches back to `video-title`, then Tab.** After a
  moment the trill plays at its full level. Tab: the skip runs over the
  video, showing its still frame, and stops on `end` within about a
  second with "Skip off". No click or tone sounds on the way; then the
  trill crossfades into calm and rain.

## Old driver steps

The one-sequence driver (`scripts/verify.mjs`, 47 steps, retired in Phase
18) maps onto the scenarios as follows. Steps whose rule changed in Phase
18 are checked against the new rule.

| Old step | Scenario |
|---|---|
| 1-8, 21, 45 | `reading` |
| 9-13, 29-30, 32, 43-44 | `media` |
| 14-19 | `navigation` |
| 20, 22-28, 31, 42, 47 | `screens` |
| 33, 41 (console clean) | every scenario (runner check) |
| 34-39, 46 | `branches` (46's tab-skip pause also in `branches`) |
| 40 | `playall` |

## Measured boundary guarantee

The player makes NO frame-exact claim about range boundaries; it
measures what the browser actually presents and states the guarantee it
keeps: playback stays inside the range, and boundaries land within the
tolerances below. Walked 2026-10-31 (on the pre-Phase-18 demo; the range clip is unchanged), headless Chrome 156.0.8078.76:

- `requestVideoFrameCallback` availability: **available** (Chrome/Edge/
  Safari have it; Firefox pre-133 does not — the renderer checks at
  runtime and falls back to `timeupdate`, which fires only every
  ~4-250 ms and so lands boundaries up to that coarse interval late;
  the fallback notes itself once on the console when used).
- OBSERVED max start offset (first presented frame after entering a
  range, both ranges): **+0.000 s** — the entry seeks landed exactly on
  `startSeconds` this run; treat this as measured on this browser/file
  pair, not a universal bound. Keyframe-gated seeks could land on an
  earlier frame elsewhere; the format doc's guarantee is in-range
  playback, never frame-exact starts.
- OBSERVED max end overshoot (pass-complete past `endSeconds`, rVFC
  path): **+0.000 s** at 25 fps, with frame cadence 0.04 s bounding it by
  construction — a pass completes on the first PRESENTED frame at or
  after the bound, so the overshoot is bounded by the presentation
  cadence, not by a promise. The `timeupdate` fallback would replace
  that bound with its ~4-250 ms cadence.
- OBSERVED loop-back landing past `loopStartSeconds` (range-b's seek
  back to 1.5 after pass 1): **+0.020 s** (`mediaTime=1.520`) — a pass
  resumes on the first PRESENTED frame at or after the restart point,
  and 1.5 s is not itself a 25 fps frame time (frames sit at 1.48 and
  1.52), so this is the cadence bound working as designed. The landing
  was at 1.5, not 1.0: the pre-roll played once, as Phase 9d requires.
- The media scenario asserts generous bounds (≤ 0.15 s start offsets and
  loop-back landing offsets, ≤ 0.25 s rVFC overshoot, range containment
  [-0.05, end+0.05]) so a slower machine still passes while the
  OBSERVED numbers above record what this one showed.
- FIXED (was OBSERVED since the branch fixture made range-b mid-story):
  its last pass report advances the machine INSIDE the same `ended`
  event, and the next item's `applyVideoMode` reset the counter under
  the old handler, which then seeked the element back to the old
  `loopStartSeconds` and replayed [1.5, 2.0] once. The renderer now
  reports each pass through `reportEnd`, and every boundary path
  (`passBoundary`, `onVideoEnded`, the autoplay-rejection fallback)
  stops when the report has replaced the plan, so a stale end never
  seeks, replays or reports for the next item (`visual.test.ts`, "a
  stale end event never touches the next item's playback"). The step's
  arithmetic counts only what happened while the item was on screen.

