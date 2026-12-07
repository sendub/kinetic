# Future features

Features not yet scheduled. None of them is in docs/progress.md. An entry
marked "requested" is one the user asked for. An entry marked "maybe" is a
candidate the user has not asked for yet but wants kept on record. When
the user schedules one, it becomes a phase in docs/plan.md with its
checklist items, and its entry here goes. A large entry may become several
phases, and the user may take only some of its candidates. Each entry's
"To settle" list holds the decisions to put to the user before the phase
is planned.

## Authoring from scratch (maybe, 2026-11-14)

Today a hand-author writes the runtime format directly (CREATE.md,
"Hand-authoring a content folder"):

- `manifest.json` by hand: unique ids, each branch as `after`, `start`,
  `end` and `continueAt` spans over one flat item list, segment times,
  and audio tracks with decoded `durationSeconds`;
- every image, animation frame and poster cropped to the exact display
  size with ffmpeg, video durations read with ffprobe;
- looping sound re-encoded to a loop-safe format, and each sound file's
  `<file>.js` script written with `base64` and `printf`;
- `manifest.js` written with `printf`, then the validator run.

`kinetic-media ship` already does the media half for converters:
display-size images, posters, durations measured by decoding, loop-safe
audio, the audio scripts, and cached reproducible encodes (CREATE.md,
"Writing your own converter: kinetic media ship").

Candidates, in a workable order:

1. **A build over a source folder.** The author's manifest names original
   files at any size. The build ships them through kinetic-media, fills in
   posters, durations and audio scripts, writes `manifest.js`, validates
   and assembles. No ffmpeg by hand, and no new format.
2. **A script format compiled to the manifest.** Lines read as
   `Speaker: text`, a media line sets the visual, and indentation under a
   choice holds each route, so the author writes no spans. It needs syntax
   for video ranges, segments, sound and route results. Errors name the
   script line, not a JSON path. A sketch:

   ```text
   # Rainy Day
   story: rainy-day
   size: 1280x720

   [image] art/kitchen.png
   Mei: You're early today.
   Mei (thinks): The street glowed under the awning.
   Neither of us spoke for a while.

   ? How does the afternoon go?
     > To the cafe [ending]
       [image] art/cafe.png
       We took the corner table.
     > Straight home [continue]
       [image] art/street.png
       We walked home under one umbrella.
   ```

3. **Stable ids.** Progress, seen marks and bookmarks are stored by item
   id, so a compiled id must not change when the author inserts a line
   above it. Either the compiler keeps a lock file mapping lines to ids,
   or ids come from a section name plus a hash of the line, with an
   explicit `{#id}` to pin one.
4. **A live preview.** Rebuild on save, reload the page, and open at the
   item being edited through the existing `#start=<id>` (CREATE.md,
   "Playing the folder").
5. **Placeholder art.** A missing image becomes a generated card at
   display size naming the file, so the story plays end to end before the
   art exists. The build lists the placeholders left, and a release build
   refuses them.
6. **A starter.** `kinetic new <folder>` writes a small working project.

To settle:

- Kinetic's own syntax, or an existing one (Ink, a Ren'Py subset, a
  Markdown-like form).
- Whether the script becomes the only source, or a hand-edited manifest
  stays supported beside it.
- The id scheme.
- Where the compiler lives: the converter package or a new one.

## Author checks and helpers (maybe, 2026-11-14)

Phase 57 gives agents `kinetic report`, `kinetic routes` and `kinetic
export`, which print text. The parts below serve a person looking at a
screen, so they stayed here.

Candidates:

- **The route graph** as a page or SVG for the author, from the branch
  map's model (`player/src/render/mapmodel.ts`).
- **A video range picker.** A local page plays a clip and marks
  `startSeconds`, `endSeconds`, `loopStartSeconds` and segment times to
  the frame, then prints the manifest fields or script lines. Typing
  fractional seconds is the slowest part of writing a video item.
- **Placeholders left** in `kinetic report`, once "Authoring from
  scratch" has them.

To settle:

- Which of these.

## Click and touch input (maybe, 2026-11-14)

Today the story advances only from keys and the mouse wheel. Clicks act
on the Esc screen, choice rows, the branch map and the Volumes pop-out. A
click on the story enters fullscreen and starts sound, and nothing else.
Mouse readers expect a click to advance, and a touchscreen laptop or
tablet has no Space, Esc, `m` or `b`.

Candidates:

- A click or tap advances, as Space does.
- An on-screen button opens the Esc screen, with buttons for the map, a
  bookmark, hiding the text and auto-forward.
- A swipe steps back and forward, as the wheel does.

Designing for web hosts is not wanted (below), so phones and tablets may have no way
to open a game folder at all: iOS and Android browsers do not open a
local `index.html` with its scripts (not verified). The gain is then mouse
readers and touchscreen Windows and Mac laptops.

To settle:

- What a click does in auto-forward, in skip and on a choice screen.
- Which part of the screen takes the click.
- Whether on-screen buttons show on a device with no touchscreen.
- Whether touch is in scope at all.

## Signed apps for downloads (maybe, 2026-11-14)

Today `kinetic apps` signs the Mac app ad hoc, for arm64 only
(macOS 12 or later), and leaves the Windows program unsigned. A folder
the author builds opens with no prompt. From a downloaded zip the Mac
app is refused and the Windows program meets SmartScreen (docs/stack.md,
"Distribution decision"), so readers of a download use `index.html`.

Candidates:

- Developer ID signing and notarization with the author's own Apple
  identity, as options on `kinetic apps`.
- Authenticode signing of the Windows program with the author's
  certificate, after `kinetic apps` writes the game's resources (it
  refuses to rewrite a signed exe, as that breaks the signature).
- **One signed player for every game** (the user, 2026-11-17). A
  signature covers the exact bytes of the app, and `kinetic apps`
  writes each game's title, storyId and icon into its copy of the host,
  so a signature on the prebuilt host cannot carry over to a game's
  app: each author would sign their own, or send it to someone else to
  sign as its publisher. Instead, a generic Kinetic player app and exe,
  signed and notarized once per Kinetic release with the Kinetic
  developer's Apple Developer ID and a Windows code-signing
  certificate, ship unchanged beside any game folder and read the
  game's title and storyId from the folder at launch (a game's HTML,
  JavaScript and media are data, not code, so Gatekeeper and SmartScreen
  check only the signed player). Every Kinetic game downloaded with it
  opens with no refusal or warning, and the one exe builds SmartScreen
  reputation across everyone's downloads. The cost is per-game identity:
  Finder, the menu bar and the exe's file properties say "Kinetic" and
  show Kinetic's icon (the window title and Dock icon can still be the
  game's, set at launch), and all games share one app identity, so
  macOS's per-app language setting applies to every Kinetic game (saves
  are per storyId already). Per-game apps signed by their own authors
  can stay beside it for authors who want their game's name and icon.
  The phase-closer would sign, notarize and attach the player to each
  release.

To settle:

- Whether readers should run the apps from a download at all.
- One signed player, per-game apps signed by their authors, or both.
- How the author's identity reaches the build (a keychain profile name,
  never a secret in the repo).
- Testing: agents cannot notarize without the user's Apple account, so
  the user runs that check.

## Accessibility (maybe, 2026-11-14)

Today the player follows `prefers-reduced-motion` for its button
transitions only. It has no text size setting, no opaque text box, no
screen-reader announcement of lines (no `aria-live` region), and Phase
47's sound has no captions. Spoken lines are docs/plan.md Phase 52.

Candidates:

- A text size setting.
- An opaque or darker text box for busy art.
- A reduced-motion setting that holds animations on their first frame
  and videos on their poster.
- Each line announced to screen readers.
- Captions for sound effects, such as a `caption` on a track.

To settle:

- Which of these.
- Where the settings sit; Phase 47 rebalanced the Esc screen for the
  Volumes pop-out.
- Whether reduced motion changes the timing rules in
  docs/content-format.md, "Timing".

## Title screen and About screen from the game's menus (requested, 2026-11-26)

The user asked whether a Ren'Py game's main-menu picture or video could
open the converted story, and whether the menu's links to the author's
sites, with an About text and a changelog, could go on a screen of
their own. A survey of 53 corpus games whose screens could be read
(2026-11-26, archives and compiled scripts included):

- The title picture: the template's `define gui.main_menu_background`
  (gui.rpy), drawn by `add gui.main_menu_background` in `screen
  main_menu`, is changed from the template's file in 50 and drawn that
  way in 36; 26 add other images in `main_menu` (a logo over a
  background, layered pictures, an imagemap), 11 use a `Movie(...)`
  displayable there or in gui.rpy.
- Links: 33 have `OpenURL("...")` buttons in `main_menu` or
  `navigation` (author pages, support pages, community servers).
- About: 44 set `define gui.about = _p("""...""")` (options.rpy), the
  text Ren'Py's About screen shows, translatable through the `strings`
  block. No Ren'Py standard exists for a changelog.

Candidates:

- The converter puts the main menu's background (`gui.main_menu_background`,
  or the one picture or movie `main_menu` adds) as an image or video
  item before the story's first item, with the game's `title` drawn on
  it or as its line.
- A player "About" screen reached from the Esc screen: the manifest's
  `title` and `version`, an optional `about` text (from `gui.about`,
  translated per language), `links` (label and URL, from the menu's
  `OpenURL` buttons) and an optional `changelog` the author writes.

To settle:

- Whether the title picture is a story item (seen, bookmarked, in the
  wheel) or a title screen of its own shown before the first item, and
  what a layered menu (logo plus background), an imagemap or a movie
  becomes.
- Whether to keep a picture still showing the game's own menu buttons.
- The About screen's place (Esc screen tab, key), how links open in a
  browser and in the Mac and Windows apps (an external browser, a
  confirmation), which URL schemes are allowed, and how the label of a
  link drawn as a picture button is found.
- The changelog's form (Markdown, plain text, per version) and whether
  `kinetic report` and `validate` check the new fields.

## Shared spans reached through calls or ending in a rejoin (maybe, 2026-11-29)

Phase 61 lets a shared span hold decisions. Two shapes from Phase 60
item 9o4 stay linear:

- A span reached from routes inside called labels, where a route reads
  on after its call (item 9o4b): the span's end would need to go on in
  each route's own caller.
- In hub and sandbox games, a label read past a callee's `return`
  mostly ends in several ways or a rejoin (1,799 labels in 5 corpus
  games, item 9o4d); a span ending in a rejoin would need a format
  change.
- Phase 61 item 13's corpus recount: in cross-linked menu regions,
  4,774 menus (31 regions) have a path ending below a call floor and
  3,242 (8 regions) a path end moved by a `via` or skip link, almost
  all in a few hub loops of 1,200 to 1,500 menus each; a survey of
  those regions would come first.

To settle:

- Whether a span's end may go on in its entering route's caller, and
  how saved state records the call.
- What a span ending in a rejoin becomes in the format.

## Per-language videos and sounds (maybe, 2026-11-16)

Phase 61 lets a language file replace pictures by path (`files`), and
the converter ships Ren'Py's `tl/<language>/` picture replacements. A
replacement video or sound file is reported and not shipped.

To settle:

- Whether a real game needs them.
- How `kinetic-media ship`, the media ledger, `rebuild`, poster checks
  and preloading handle videos per language.

## Ren'Py auto-voice files (maybe, 2026-11-17)

Ren'Py's `config.auto_voice` plays `voice/<identifier>.ogg` for a line,
named by the line's translation identifier. Phase 56's converter now
computes those identifiers (on a converted corpus game 3,978 of its
lines matched such files), so kinetic-extract could ship them as the
items' recorded voice lines.

To settle:

- Whether to ship them by default, and how the author confirms the
  pattern.
- Per-language voice folders, if a game has them.

## Story state (maybe, 2026-12-05)

A converting agent (2026-12-05) pointed out that "Free-roam stories"
(scenes gated by time of day, money or stats), "Values that differ by
path" and conditional menu choices all need one thing: the player
keeping story variables, and the manifest saying which items, routes
or scenes set and read them. Designing it once keeps the three from
being designed three ways. The gap shows today: a Ren'Py choice offered
only when the reader has enough money is shown to every reader, where
the game shows it disabled to one who cannot afford it.

To settle, before any of the three:

- What is stored: which variables, their types, and their size in saved
  state.
- How a bookmark, a jump from the branch map, `u` and a resume rebuild
  the state at the place they land.
- What a rewind (the wheel walking back) does to it.
- How a disabled or hidden choice looks, and what Play all routes does
  with a route the state does not allow.

## Free-roam stories (requested, 2026-11-27)

The largest loss in the corpus survey of 2026-11-27 (71 projects
walked with the 1.15.0-dev converter): about 409,000 story lines in
40 games are reached only through free-roam navigation, which the
converter's walk does not follow. The forms:

- Labels reached only from screen actions: a map or room screen whose
  buttons `Jump`, `Call`, `Function` or `SetVariable` then `Return`
  (about 84,000 lines), and `Jump` actions on screens never shown in
  label flow (about 61,000).
- Label names built at run time (`jump expression "day" + str(d)`,
  about 113,000), loops with no literal entry (about 116,000), and
  Python location or event objects choosing the next scene (about
  28,000).
- Gallery `Replay` actions (about 7,000).

Such a story is a hub of scenes the reader visits in any order, often
again, with scenes unlocked by time of day or progress. Kinetic plays
one fixed order with branches.

To settle:

- Whether the converter lays the scenes out in one sensible order (by
  day, by unlock order) as a linear story with each hub visit a
  decision, or the format grows a hub: a set of scenes read in any
  order, each once, with the map showing them.
- How far the converter follows screen actions and computed label
  names (the candidates a `jump expression` can reach, the buttons of
  a screen the story calls).
- What the reader sees for scenes the game gates by state Kinetic does
  not track (time of day, money, stats); see "Story state".
- The reader's controls once a scene can be read twice (the same agent,
  2026-12-05): what the wheel does going back through a hub, what seen
  marks and Tab's skip mean for a scene read on one visit and not the
  next, which visit a bookmark restores, what `e` and `u` do, and what
  Play all routes and the end card mean when the story has no single
  end. These are decided before the format is.
- Checking a story with loops: `kinetic check`'s walk and the
  validator's reachability rule assume a story that ends, so a hub
  needs a stated coverage rule (each scene once, bounded revisits, each
  gate state reached) and a report of what was not reached. A full walk
  of a 258,000-item game already takes 20 to 30 minutes per engine, so
  a resumable or sharded walk, or sampling options, would help.
- A first slice: a scene gallery (a list of scenes read in any order,
  with no state and no unlocking) is the simplest hub. It would let the
  hub be built and tested before story state, and the same agent plans
  to ship such a game next and would try it.

## Dialogue from creator-defined statements (maybe, 2026-11-27)

Some games define their own statements (`renpy.register_statement`)
for phone chats or texting screens, `chat who "Hello"`, whose
arguments are story lines; the converter reports them as
unrecognized (about 1,000 lines in 2 corpus games). Each game defines
its own grammar, so a general rule cannot read them.

To settle:

- A per-game hook, like the media decoder hooks: a function the
  converting agent writes that turns such a statement into items.
- Or a chat item in the format (a phone screen with message bubbles),
  which the hook would produce.

## Values that differ by path (maybe, 2026-11-29)

Phase 60 item 9q fills a `[name]` field in a line where the value is
the same on every way reaching it. In 18 corpus games about 23,000
fields have a value that differs by the reader's path (a name chosen
from a menu, a flag set in one route), and screen actions set about
3,000 more; they show the field as written. Showing them needs the
player to keep those variables and fill the text as it reads.

To settle:

- What the manifest carries: variable sets on items and choices, and
  the fields in each text.
- How saved state, bookmarks and the branch map hold those values (see
  "Story state").
- How translations and `kinetic report` treat a field filled at read
  time.

## Cosmetic gaps from the corpus survey (maybe, 2026-11-27)

Found by the 2026-11-27 survey; none loses a line:

- `show x at left` sprites replace the picture instead of layering on
  the background (3,028 shows in 30 games): Kinetic shows one picture
  per item. Layering needs the player to compose a scene from layers,
  or the converter to composite them.
- Custom text tags (10,375 lines in 13 games) show as text or are
  stripped.
- `nvl` mode, `show text`, and transitions that become cuts.
- Speakers that are Character objects built by the game's own Python
  keep the dotted name as the speaker where Phase 60 item 9q3 cannot
  read them: a subclass of `ADVCharacter` with property attributes
  (`.t`, 410 lines in one corpus game), objects made by `$ x =
  person(...)` or held in a dict rather than by `define` (104), a
  Character whose name is in `__()` (32). Item 9q3 reads `define c =
  Person(...)` objects whose `__init__` sets a Character.
- A picture named by a value that later becomes unknown while it shows
  stays unresolved for its whole showing (Phase 60 item 9q3): 67
  pictures in one corpus game, 1,698 lines kept over the last visual,
  about 1,629 of them before the value becomes unknown. Showing those
  needs a rule for what to show after that point.
- `show screen x` over a scene draws nothing (item 9n3): one corpus
  game shows about 13,500 lines over black for it. Showing a screen
  needs its displayables read and composed.
- `layeredimage` definitions are not read (item 9n): showing one needs
  its layers composed into one picture, as for `show x at left` above.
- Double spaces inside one line of a say string stay, where Ren'Py
  collapses them; changing it would alter existing texts and
  translation matching.
- ATL `alpha` beyond a shown solid colour's own block (item 9n5): an
  `image x:` block of a solid colour with `alpha` (stays an image with
  no file), a one-frame ATL image's `alpha`, `alpha` on a picture
  (`show black: alpha 0.5` where `black` is a file), and `alpha` from a
  named transform (`show black at half`); a few dozen lines in two
  corpus games. A frame list with one translucent frame shown over a
  picture loses the whole animation.
- Menu edge cases with no corpus case (Phase 60 item 9o3h): two
  choices whose text differs only past 119 characters can both be
  named in an "If you chose" phrase; cues before a menu are not
  carried two levels down, into a nested menu opening a route of a
  nested menu that itself opens a route.
- `if` chains read in a row that could be decisions (Phase 60 item
  9p3): 77 chains in 7 hub and sandbox games whose own join shows
  nothing stay linear, their lines read in a row. Keeping them as
  decisions needs to know, when the chain opens, how its nested
  decisions and the enclosing menu's close resolve.
- `[name]` fields kept as written whose value is set in ways the
  converter does not model (Phase 60 item 9q2): names written through
  `globals()` and `eval` by a say callback (`config.say_arguments_callback`,
  about 20,000 fields in one corpus game) and an `init` priority
  overriding a `define` (24). Phase 61 fills fields copied from a
  `call screen`'s `_return`.
- Say attributes at a join of different pictures on a decision the
  asset pass later withdraws (Phase 60 item 9r): the converter decides
  the join's picture is unknown before the asset pass, so such a
  decision, read in a row, keeps the join's attributes unapplied. No
  corpus case.
- A nested decision's ledger note for a route reading a span of an
  outer decision says `then <span>` without naming the outer decision
  (Phase 60 item 9j); `kinetic routes` names it.

## Full test runs in minutes (requested, 2026-12-07)

The Phase 61 closer's full suites took 2 h 27 min (10:41-13:08,
2026-12-07), all one at a time under the shared-Mac memory rules: one
heavy job at a time, `KINETIC_SCENARIO_JOBS=1`, `pytest -n 1`, more
than 20% memory free before a heavy job. The goal is a full
pre-release run in under 15 minutes on this 16 GB, 8-core M2 Mac with
those rules kept, or replaced by something just as safe. AGENTS.md's
figures ("about 45 s" for pytest at `-n auto`, "about 2 minutes" for
the scenarios at 4 jobs) date from before the rules, and from when the
suites were smaller: a serial scenario run took 450 s on 2026-11-08
and its units now add up to 2,366 s on Chrome.

Where the time goes (2026-12-07). The pytest run was measured again
the same day. The scenario figures come from the runner's per-unit
times (`.tmp/scenario-times.json`, `-webkit.json`) plus measured
per-unit overheads, so the split is an estimate that adds up to the
147 minutes:

- pytest, `converter/ tools/ -n 1`: 3,281 tests, 51 min 29 s. User
  CPU was 958 s, so the run sat mostly idle. Of the 3,281 tests, 458
  call `kinetic check --steps all` (mostly through `check_folder` in
  `converter/tests/test_jump_menus.py`, used by 30 modules). 402 of
  them walk once and 56 twice, 514 WebKit walks in all, and these 458
  tests take 2,548 s (42.5 min, 82%). Each walk takes 4.3 s on a
  four-line story, against 1.5 s for `--engine chrome`. The other
  ~0.6 s of such a test is the extract plus `validate`, `routes` and
  `assemble` subprocesses at 0.15-0.45 s each. Media encodes (the
  `test_media_*`, poster, video policy and audio ship files) take about
  2.6 min. Extract-pipeline files take about 1.8 min, the wheel and
  app-host tests about 1 min (the hosts are reused from
  `.tmp/app-hosts/`) and the other ~2,700 tests about 3 min.
- `npm run verify`, Chrome: 297 units summing 39.4 min. Each unit's
  child process adds 0.25 s (measured: 15 units, 31.6 s of units, 35.3
  s of wall time), so about 41 min.
- `npm run verify -- --webkit`: 303 units summing 42.6 min. Each unit
  adds 2.2 s (the same 15 units: 29.2 s of units, 61.7 s of wall time),
  so about 54 min, 11 of them spent after the unit had finished.
- `npm test` 6.7 s (2,177 tests), `npm run check` a few seconds,
  `npm run package-proof` 28 s (34 steps, hosts cached).

Causes, measured:

- The WebKit driver's close leaves a 3 s timer running.
  `launchWebKit`'s `browser.close` in `player/scripts/webkit/puppet.mjs`
  races the driver's exit against `setTimeout(r, 3000)` and never clears
  the timer. The driver exits within about 55 ms, but the Node process
  stays up until the timer fires: 2.95 s after `closeBrowser` returned,
  against 0.1 s for Chrome. Every WebKit `kinetic check` therefore takes
  about 2.9 s longer than its walk, which comes to 514 x 2.9 s = 24.8
  min of the pytest run. Every WebKit scenario child waits as well, until
  the runner's unref'd 2 s exit timer: about 11 min of the WebKit run.
  The check-game children of `checkgame` add more on top: 154 s on
  WebKit against 69 s on Chrome. Creators running `kinetic check` on
  macOS lose the same 3 s on each run.
- Real-time waits fill the slow scenario units, not browser speed.
  Chrome and WebKit times for the same unit agree within a few percent
  (`videosound/sync` 62.5 s and 62 s, `uilanguages` parts 51-54 s on
  both). The waits:
  - `audio`'s loop parts play 6-12 s tracks through three lengths in
    real time (`sleep(10000)` to `sleep(27500)`). They take 28-29 s
    each and run twice on WebKit, with and without the key rule.
  - `videosound/sync` and `syncKeyRule` wait out ten wraps of a 4 s
    loop.
  - `fileend` plays a 6 s clip through three wraps in 24 parts (8 per
    container).
  - `spoken/lateLine` (34 s) waits out the player's 20 s wait for a
    voice line.
  - `resume/autoForward` (38 s) waits out a text hold plus 1.5 s.
  - `playall`'s countdown sessions take 26-35 s, at the countdown's real
    length.
  - `uilanguages` spends about 13 s on each of its 38 languages. Of
    that, about 7 s is fixed `sleep(120-500)` calls after viewport
    changes and key presses, and 2.4 s is the stand-in voice engine's
    `installMs: 1200`, which runs twice. Two browsers start per
    language.
- Starting browsers costs little. A warm headless Chrome launch takes
  0.35 s (0.86 s cold) and its first load of a small folder 0.07-0.14 s.
  A WebKit driver launch takes 0.15 s and its first load 0.27 s.
- Memory, measured as RSS of the browser's processes on the demo:
  - One headless Chrome with one page: about 700 MB over 8 processes.
    Each further context with a page adds about 180 MB.
  - One WebKit driver: 82 MB, plus about 60 MB for its new WebContent
    process.

  The "800 MB a process" rule fits Chrome. WebKit takes about a fifth
  of that.

Which files need both engines. AGENTS.md asks for WebKit on rendering,
input, fullscreen, media, sound and the macOS host:

- Layout and fonts: `reading`, `screens`, `branchmap`, `bookmarkmap`,
  `catalogue`, `uilanguages`, `rtl`, `languages`, `versions`,
  `presentation`, `choicelist`, `videofit` and `smoke`.
- Input, fullscreen and the host: `navigation`, `menus` and `window`.
  `machost` already runs on WebKit alone.
- Media and sound: `media`, `fileend`, `segments`, `audio`,
  `videosound`, `spoken` and `http`.
- Storage, which differs in a WKWebView: `resume`, `progress` and
  `storyid`.
- The creators' tools, which support both engines: `creator`,
  `checkgame`, `trace` and `stableids`.
- Story logic only, the same TypeScript on both engines: `branches`
  (except its route-pill layout part), `playall`, `follows`, `shared`
  and `continueroute`. These take about 250 s on WebKit.

Proposed fix, ranked by time saved for the effort (savings are
estimates from the figures above):

1. Clear the close timer in `puppet.mjs` once the driver has exited,
   or `unref()` it. Add a test that a process exits promptly after
   `closeBrowser` on WebKit. This is one line, and it proves exactly
   what it proved before. Saves about 25 min of pytest and about 12
   min of the WebKit run, and makes each WebKit `kinetic check` about
   3 s faster for creators.
2. Split pytest. Mark the browser tests, either with a `browser`
   marker set in `converter/tests/conftest.py` and in the tools tests
   that start browsers (`test_build_wheel.py`, `test_build_apps.py`,
   `test_publish_demo.py`), or per module. Then run the rest
   (2,823 tests, about 9 min serial) at `-n auto` and the browser set
   (458 tests, about 16 min serial after item 1) at `-n 2` to `-n 4`.
   A WebKit walk needs about 150 MB, so 4 workers stay far below one
   Chrome. Estimated pytest time: about 7 min. The risk is a test that
   starts a browser but lacks the marker; a collection check that fails
   on an unmarked module calling `check_folder` or `run_kinetic("check")`
   covers it.
3. A memory budget in the scenario runner in place of a fixed job
   count. `runAll` in `player/scripts/scenarios/run.mjs` would start a
   unit only while free memory (`vm_stat` or `memory_pressure`) minus
   that unit's peak stays above 20%, with at most 4 at a time for the
   timing checks. The runner would record each unit's peak beside its
   time, or use 800 MB for a Chrome unit and 200 MB for a WebKit unit.
   Reading the machine's free memory counts other sessions' jobs too;
   a lock file under `.tmp/` would stop two runs from one checkout
   stacking. Four jobs ran the suite 3.9 times faster on 2026-11-08,
   with every check passing. Estimated: Chrome 41 to about 12 min,
   WebKit (after item 1) 43 to about 12.5 min.
4. `uilanguages`' fixed waits. Replace each `sleep` after a viewport
   change or a key press with a two-animation-frame settle (the pills
   are read from the page's own log of each pill as it showed, so their
   hold need not be waited out). Set the stand-in host's `installMs` to
   about 100. Estimated 13 s to 5 s a language: about 4.75 min per
   engine, serial. Each screen is still audited.
5. Shorter test media where a check measures loops, not the tracks:
   - Copies with 1-3 s tracks for `audio`'s loop parts, and the voice
     and bell timings where checks wait them out.
   - A 2-3 s synthetic clip in `fileend`, keeping its last frame one
     frame before the duration.
   - A shorter loop range on a copy for `videosound/sync`.

   Estimated serial savings: `audio` 40% (about 2 min Chrome, 2.5 min
   WebKit), `fileend` 50% (about 2.4 min per engine), `videosound`
   about 40 s Chrome and 80 s WebKit. Each check still holds sample for
   sample and frame for frame. What is lost: the demo's own listening
   tracks are no longer the ones measured.
6. Run the story-logic files on Chrome only, through a per-file
   `engines` export that the runner reads (`machost` already returns at
   once on Chrome). Saves about 4 min of the WebKit run. Risk: a
   WebKit-only timer or storage difference in those flows goes unseen.
   Storage-heavy files stay on both.
7. A test-only time scale for the player's own timers, set before the
   first document as `testaudio.mjs` sets the sound flag: auto-forward
   holds, the Play all countdown and the 20 s voice wait.
   `spoken/lateLine`, `resume/autoForward`, `playall`'s countdown
   sessions and `branches`' Play all reloads would wait a fraction of
   the time. Estimated 2 min per engine. Risk: these checks would prove
   scaled timers, and only Vitest would hold the real constants.
8. Several pages in one browser: a new context per session instead of
   a new Chrome. Launches save only about 0.5 s per open (about 2.5
   min per engine), but a context costs about 180 MB against 700 MB,
   so more units fit the budget in item 3. Sessions that reopen a kept
   profile (`resume`, `progress`, the reload checks) need a disk profile
   and keep a browser of their own. Risk: one context's crash or leak
   reaches the others.
9. Not worth it. A shared media cache or session-scoped fixtures in
   pytest: the media-bound tests take about 2.6 min serial (well under
   1 min at `-n auto`), and each test starting cold is what proves the
   cold path. Caching the wheel and app-host builds: already done
   through `.tmp/app-hosts/`, and package-proof takes 28 s.

Estimated totals:

- Items 1-2: about 92 min.
- Items 1-3: about 32 min.
- Items 1-6: about 22 min (pytest about 7, Chrome about 8, WebKit
  about 7).
- Under 15 min also needs item 7, and either both engines' units in one
  runner under one budget, so one engine's tail overlaps the other's
  start, or up to 6 WebKit units at a time. Memory allows that; CPU
  and the timing checks would need a trial.

To settle:

- Whether a runner-enforced memory budget replaces the fixed rules
  (`KINETIC_SCENARIO_JOBS=1`, `pytest -n 1`), and its numbers: the 20%
  floor, measured peaks or fixed per-engine figures, the job cap, and a
  lock across runs and sessions.
- How browser tests are marked in pytest (a marker per module, or a
  fixture), and the browser set's parallelism.
- Whether shortened test media (tracks, the `fileend` clip, the
  `videosound` loop) is acceptable proof.
- Whether a test-only time scale for the player's timers is
  acceptable.
- Which files skip WebKit, if any, and whether `uilanguages` keeps
  all 38 languages on both engines (WebKit, the macOS app's engine,
  could keep them all and Chrome a sample).
- Whether the closer still runs everything, or only the
  engine-sensitive files on both engines.

## Not wanted

- Supporting web hosts, such as itch.io (the user, 2026-11-14,
  clarified 2026-11-17): no work to fit a game within a hosting
  platform's limits or rules, and no changes made for one. A game stays
  a folder opened from disk or through its app. A folder is static
  files, so serving it from a web host happens to work, and that is
  welcome (Kinetic's own demo is on GitHub Pages, Phase 57 item 11d);
  it is just not a target to design for.
- Fonts shipped with a game, for its base language or a translation
  (the user, 2026-11-16: game developers choose badly; a good, readable
  system font is wanted). The player picks system fonts by writing
  system.
- Intel Macs (the user, 2026-11-17): the Mac app stays arm64 only, and
  the media tools have no `macos-x86_64` pin.
