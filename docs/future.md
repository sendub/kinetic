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

The 2026-12-16 free-roam survey (docs/free-roam/prerequisites.md)
found this entry is not a prerequisite of free-roam games (docs/plan.md
Phase 68): an unfolding converter places each scene once itself, and a
global switch or stance version lays out its shared scenes once in
today's format, the scenes only some versions have following the
switch. Its benefits that remain:

- The branch map could draw each version as one lane through the
  shared scenes, instead of one line with many small forks (three
  factions of about 20 events each make dozens of forks).
- Of item 9o4b's 290 call-cut menus, 242 hold a decision in the shared
  run and are read in a row, their choice never offered; some share of
  them is in linear games, never counted by game type.
- Nearly all of the counts above come from hub and sandbox games, which
  Phase 68 moves off the label walk. Recount once it has closed: what
  is left in linear games decides whether this entry becomes a phase of
  its own.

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

## Story state (maybe, 2026-12-05)

A converting agent (2026-12-05) pointed out that free-roam stories
(scenes gated by time of day, money or stats), "Values that differ by
path" and conditional menu choices all need one thing: the player
keeping story variables, and the manifest saying which items, routes
or scenes set and read them. Designing it once keeps the three from
being designed three ways. The gap shows today: a Ren'Py choice offered
only when the reader has enough money is shown to every reader, where
the game shows it disabled to one who cannot afford it.

Free-roam games no longer need it: Phase 68 (2026-12-16, the user)
unfolds them at conversion time with no story state, and values built
from the reader's picks get a decision at each threshold, as linear
games do. What is left for this entry: "Values that differ by path",
and a choice the game shows disabled to a reader who cannot afford it.

To settle, before either:

- What is stored: which variables, their types, and their size in saved
  state.
- How a bookmark, a jump from the branch map, `u` and a resume rebuild
  the state at the place they land.
- What a rewind (the wheel walking back) does to it.
- How a disabled or hidden choice looks, and what Play all routes does
  with a route the state does not allow.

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

- A picture named by a value that later becomes unknown while it shows
  stays unresolved for its whole showing (Phase 60 item 9q3): 67
  pictures in one corpus game, 1,698 lines kept over the last visual,
  about 1,629 of them before the value becomes unknown. Showing those
  needs a rule for what to show after that point.
- `show screen x` over a scene draws nothing (item 9n3): one corpus
  game shows about 13,500 lines over black for it. Showing a screen
  needs its displayables read and composed.
- Menu edge cases with no corpus case (Phase 60 item 9o3h): two
  choices whose text differs only past 119 characters can both be
  named in an "If you chose" phrase; cues before a menu are not
  carried two levels down, into a nested menu opening a route of a
  nested menu that itself opens a route.
- A storyline's test of the reading order a 'which path to follow
  first' menu sets (`if first == "hill":` inside the hill storyline;
  Phase 63 item 6b; no corpus count yet) stays a words decision, both
  arms read. Showing the arm Ren'Py would take needs the player to
  keep the order the reader takes the storylines in.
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
- A picture shown again with a dissolve onto the same screen
  (`show c`, `show c with dissolve`, a line; Phase 67 item 2d) is one
  item with no transition, so its line shows at once where Ren'Py
  waits out the dissolve first. Keeping that wait needs a delay before
  a line in the format.
- Moving pictures that Ren'Py starts again when shown again (Phase 67
  item 2f; no corpus case): an animated sprite shown again, bare or
  with a clause (`show wink`, a line, `show wink`), and a picture given
  its transform again (`show x at t` while `t` runs) restart in Ren'Py,
  while the player plays the same layer and motion clock on across
  items. Drawing it needs a flag on an item or layer, such as
  `startsAgain: true`, meaning reading on starts frames and motion
  fresh even from the same media.
- Videos on a channel with no file of their own (Phase 67 item 2g; no
  corpus case): a `Movie(channel="movie")` shown during or after a
  `renpy.movie_cutscene`, which plays the cutscene inside it and then
  shows nothing; a channel Movie hidden or covered and shown again,
  which plays on from a time the format cannot give; `play movie f
  if_changed` with the file already playing, which plays on.
- A route's last `show` of a new picture (not a `hide`) before a join
  opening on a line or a clause keeps its stop under the `over_seen`
  gate (Phase 67 item 3; no corpus case), where Ren'Py goes on to the
  join with no wait.
- A route's last black picture after a dissolve or fade to black,
  before the route goes back to its menu (`returnTo`) or reaches a
  shared span (`link`), keeps its stop (Phase 67 item 4; no corpus
  case), where Ren'Py's next transition runs on from that black.
- A covering picture shown again with a transform that no longer
  covers (`scene room`, `show x`, `show x at small`, zoom below 1)
  stays the scene's picture, the room under it lost (Phase 67 item 5;
  no corpus case): the scene-picture branch of `sprite_picture` takes
  any `show` of the scene's tag without asking again whether it still
  covers.
- `show text "..."` and other strings Ren'Py reads as Python still go
  through the converter's narrow escape table (Phase 67 item 9; the
  corpus not counted).
- Under a covering picture, left after Phase 67 item 8 (the corpus not
  counted for each): a say statement's image attributes for a speaker
  whose sprite is under a cover are not applied there; under a cover
  that holds each route's picture at a join, a `show` of a route's tag
  is drawn over the cover and a `hide` of a route's sprite is skipped;
  `show x behind` the scene's tag with nothing under it is left out,
  where Ren'Py keeps it for after a `hide`; an unresolved `scene` keeps
  the old picture's `under`, so a later `hide` can show the old screen;
  `stacked()` moves a tag shown again with an equal explicit `zorder` to
  the top of that `zorder`, where Ren'Py keeps its place; when every
  route leaves the same cover over different screens, its `hide` shows
  the last route's screen to every reader (reported as `covering
  picture's hide not shown exactly`).
- A chain of `Pause`s on the old screen (`MultipleTransition([False,
  Pause(1), False])`) holds the old screen for its seconds and then
  cuts in Ren'Py; the converter makes a cut (Phase 67 item 6; no corpus
  case). It could be an item over the old screen moving on after 1 s.
- A `with` that draws the screen to itself after a line (`with
  dissolve` with no change since), then a new picture and a line, loses
  its wait: the format has no delay before a line (Phase 67 item 6,
  the cosmetic gap of item 2d; many corpus cases, all after a line).
- A punch just before a decision loses its shake (`show x with
  dissolve`, `with hpunch`, `menu:`; Phase 67 item 10, the corpus not
  counted): the decision's `after` picture gets a `moveOn` that counts
  the punch's seconds, but the shake is dropped as one "before a
  decision's marker", so the picture holds still for them.
- A cutscene that loops until a click (`renpy.movie_cutscene(...,
  loops=-1)`) plays once and holds its last frame, where Ren'Py loops
  it until the reader clicks (Phase 67 item 11b; 190 calls in 3 corpus
  games). The format has no video that loops until a key with no line
  over it; one would need a new field.

## The report's stops: the game's own blank lines apart (maybe, 2026-12-15, a converting agent)

`kinetic report`'s "Stops with no line" (Phase 67 item 11) lists every
stop one by one. In a game whose script has hundreds of lines of only
spaces (`" "`), which Ren'Py stops on too, those fill the list, and an
agent checking it scans them all for the few that might be the
converter's. A converting agent suggested counting the blank lines
apart, as one total (`589 blank lines (" ")`), and then listing the
other stops, so a clean conversion reads as none left to check. A
convenience, not a fault.

To settle:

- Which stops count as the game's own and go in totals: only lines of
  only spaces, or also bare `pause`s, a picture shown with `with` then
  a `pause`, and cutscenes looping until a click (the kinds the section
  already names as the game's own).
- Whether `--json`'s `stopsWithNoLine` keeps every stop with a kind
  field, or splits the same way as the text.

## Whole routes, with no question where a choice already decides (requested, 2026-12-24)

The next phase, with the requests of three converting agents. A decision
made from an earlier choice asks the reader again wherever the story
tests that choice. With Play all routes on, every such place plays all
its arms in turn, so no route is ever read whole. One finished conversion
asks "Which fits your story so far?" at 1,286 of its 1,708 decisions:

- 627 follow an earlier choice the converter recognised;
- 412 test an animation viewer's controls, by their names;
- 247 test switches and counters it did not link to a menu;
- in 871 of them, at least one route holds only its own label.

Two of its builds, walked with 1.22.0 and with 1.23.0, give the same
counts in both.

Settled with the user:

- Play all routes follows one route of a choice until nothing later
  depends on the choice, then goes back for the next. Going back passes
  what was read and starts a line before each new part; a setting turns
  the passing off.
- The branch map draws a line for every route, one colour each, side by
  side through shared content, from the choice to the last place it
  matters. Only the choice itself has a question.
- Every combination of choices is not played. A combined route is needed
  only where a scene tests two choices.

To settle:

- What the map does when too many routes run at once. The conversions
  measured have up to 6, 6 and 18 choices in play together. The first
  proposal is lines up to a limit and coloured forks past it, tried on
  those conversions and shown to the user.
- What stays a question: a score with no single choice behind it.

## Free-roam games in the order they play (requested, 2026-12-24)

Planned as the phase after whole routes (above). Phase 68 (1.23.0) set out
to unfold free-roam games into one story in the order a reader plays them.
It brought in most of the missing text and little of the order.

What works: say lines behind maps, looping menus, computed names and the
game's own code are now found (docs/free-roam/README.md, "What Phase 68
built"), and a world whose tests the converter can read plays by story day
(`fixtures/island_demo`).

What does not:

- **Most worlds are not in play order.** The corpus pass laid out 43 of
  3,741 worlds. The rest keep script order. Some of those are galleries
  and replay screens, which need no order.
- **Scenes the game's own code starts come after the story**, since
  nothing the converter reads says when the game plays them.
- **The hand-converted game is not reproduced.** The scripts place 97% to
  99% of the lines its hand conversion added in each later episode, but
  the order of the scenes both have agrees only 0.48 to 0.79.

Why more static reading is not expected to fix it. The largest reasons a
world was kept, when items 14 and 15b of Phase 68 last counted them:

| Reason | Worlds |
| --- | --- |
| Buttons one game's own code makes | 729 |
| The story brings no single value to a test | 575 |
| Nothing outside leads in (mostly galleries and replays) | 437 |
| Computed jumps | about 290 |
| A scene shows another screen | 279 |
| A menu jumps away from a choice | 166 |

Items 14 to 14d and 15b took these on in turn, and hubs laid out rose from
1 to 15 over the corpus: a world freed from one reason mostly stops at its
next. Taking a variable's default where the story brings no single value
played no world at all. In the hand-converted game, money and visit counts
in the engine's own day loop decide the order, and the scripts do not
state it.

How to try again: record the order from the running game
(docs/free-roam/approaches.md, "B. Recording"). The game's bundled engine
runs headless and muted, a policy clicks and picks, and the trace of
labels and lines becomes the scene list the simulation writes now. The
converter then lays out its own items in that order, so text, pictures and
decisions still come from the scripts.

1. **A trial on the hand-converted game, one episode, before anything is
   built for others.** Its hand conversion was recorded this way
   (docs/free-roam/hand-converted-case.md, "How the order was found"), so
   the method is known to work there with about 5,000 lines of code for
   one game. The trial asks how much of that is general.
2. **Judge it against the hand conversion**: the share of its lines
   placed, and the order agreement, which has to rise well above 0.48 to
   0.79. If it does not, stop and report before building more.
3. **Then a second game with another engine**, such as the calendar of
   Python objects, to see what each new game costs.

Games where the scripts do not state an order, found by the pass:

- A calendar engine of Python objects: places are objects whose linked
  places a `for` loop draws as buttons, each character's next scene is
  an attribute the game sets as it runs (`person.date_label = "..."`),
  and functions pick the day's events. One game: 9,302 of its 9,435
  say lines were unreached; walking its 106 scene labels as extra
  entries places 8,997 of them, in no order.
- Map buttons the game's own code builds (739 worlds kept in one game).
- The run-time hook engine: with the hints file's `"adapter": "hooks"`,
  one build's world places 672 lines where the scripts read as written
  place 68,936 of 72,625.

To settle:

- Which games are worth a recording, given what the trial costs.
- The policy: which button or menu choice the recording takes at each
  stop, how many runs, and how runs that differ are merged.
- Running a game's own Python: a sandbox, the Ren'Py versions to
  launch, stand-ins for custom screens, and the time a run may take.
- Whether a recording replaces static reading for a whole game or for
  one world, and how the ledger and `kinetic report` show it.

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
- Speaker-name styles (the user, 2026-12-13): a name's bold, italic,
  size and font are the player's UI, which a game sets for every speaker
  alike; a speaker's colour, `nameColor`, is the one per-character
  style kept. A name in several colours keeps one. Phase 66 item 8b's
  sample had 2 tagged names in 16,084 Character definitions, and loose
  scripts held no `who_bold`, `who_italic`, `who_size` or `who_font`.
