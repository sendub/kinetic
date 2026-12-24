# Changelog

What each Kinetic release changed, newest first, for authors and
readers. The player, the Mac and Windows game apps, the Ren'Py
converter and the author tools share one version.

Every closed phase of work is a release. A release that only fixes
things raises the patch number (1.7.0 to 1.7.1); one that adds a
feature or a new optional manifest field raises the minor number (1.7.0
to 1.8.0); one that stops existing game folders or saves working raises
the major number (2.0.0), and only that changes the manifest's
`schemaVersion`. Between releases the version reads as the next release
with `-dev`. Releases before 1.8.0 were numbered before these rules were
written, so their numbers do not always follow them.

Taking a new release means replacing a game folder's player (CREATE.md,
"Upgrading to a newer Kinetic"). Bullets marked **Upgrading:** ask
something more of an author.

## 1.23.0-dev

New in the converter (re-convert to take them up; a folder made by an
older converter is unchanged):

- Settings are read as the story runs them. A content toggle (a
  `persistent` field an options screen sets, such as `persistent.gore`,
  perhaps also set by the game's own "show everything?" menu) takes all
  content on, or the value a new `--hints FILE` gives (`{"settings":
  {"persistent.gore": false}}`); that menu is read as its content-on
  choice, the chains, menu choices and menus on the toggle as it sets
  them, and what it never shows is dropped as `setting`.
  `renpy.variant(...)` reads as a desktop build, a patron edition's flag
  nothing in the scripts sets reads as the fullest edition, and a menu
  option marked `(disabled)` is never taken. A gallery's copy of a scene
  (a label a gallery's screen, or its list of scenes, names, whose lines
  the story already tells), and a label only a gallery's `Replay`
  reaches, is dropped as `gallery copy` instead of unreached, and `label
  after_load` as `save migration`. A gallery's buttons are told by their
  `Replay` action and the scene they copy, not by the screen's or
  label's name: a story screen named `gallery` is read as any other, and
  a screen a gallery's copy shows is no hub (docs/extracting.md,
  "Settings, galleries and save migration").
- Episodes converted together carry what an earlier one sets into the
  next, and a later episode's question about an earlier choice ("Did
  you help her?") follows that decision when the hints file maps it
  (`entry.follows`). An episode converted alone takes its starting
  state and its questionnaire's answers from the hints file
  (`entry.state`, `entry.answers`) (docs/extracting.md, "Several
  episodes, one game").
- **The hints file** (`kinetic extract --hints FILE`) fixes what the
  converter guesses wrong in a free-roam or episodic game, each key
  where the converter decides it: a variable's class (`classes`),
  chains played one at a time or a scene held back until another
  (`interleave`), a scene it left out kept after the round its gate
  first holds in, or one it played dropped (`scenes`), a roll's or
  minigame's outcome (`outcomes`), the prompt and labels of a decision
  it made itself (`decisions`), versions of a global switch left out
  (`versions`), the framework adapter (`adapter`), a menu whose choices
  show no different pictures read as its first (`branchRule`, opt-in),
  and which earlier build a later one goes on from (`entry.from`). A
  later question can follow an earlier `if` chain's decision too
  (`entry.follows`). Each name is checked before the run: an unknown
  key, scene, variable, version or adapter stops it, named (exit 2),
  and no key gives a full scene order. The build ledger's `hints` and
  `settings` records, and `kinetic report`, say what each hint did and
  how many lines each setting hid (docs/extracting.md, "Free-roam
  games: the hints file").
- A game on its own run-time hook engine (rooms of objects, scenes
  registered on them at run time with `add_hook` and
  `autorun_to_object`, one click loop) can be read by a new `hooks`
  adapter, which the hints file's `"adapter": "hooks"` asks for: its
  world plays in no game yet, so without that the engine is found and
  not used (the build ledger says so) and the build converts as fast as
  before. With it, each registered label is a scene of
  a world played by story day, the engine's day and part of the day the
  clock, removals and replacements clear what they name, a clock
  function's dawn hooks play as the night passes, a store loaded from a
  JSON data file registers what it holds, and the story ends where
  nothing is left to play. A world the converter cannot play is read
  again as the scripts are written. The build ledger's `adapter` record
  says what was read (docs/extracting.md, "Free-roam games: the
  run-time hook engine").
  The scene model no longer slows down on a scene entered by thousands
  of ways (a large build's model took over half an hour, now seconds).
  The hook engine's worlds now lay out where they were kept before: a
  flag a scene's menu sets is offered, a menu whose choice calls a label
  that changes nothing the world follows is read as written, a menu
  whose choices call the clock or return (a bed's "sleep" or "not yet")
  is the simulation's pick, a scene the converter cannot read is left
  out (the world's record lists it as `leftOut`) rather than keeping the
  whole world, a way in the story never reaches is left aside, a value
  the ways in bring several ways takes its `default` (`entryGuesses`),
  and a test of the engine's bookkeeping the
  converter cannot tell is taken as failing (`testsTakenAsFailing`).
  A clock kept as a label is followed with the parameters its tests
  read and a Python helper that names the part of the day from its
  index.
  A world laid out is kept only where it places about the lines the
  scripts read as written place (the ledger's `linesPlacedOrDropped`
  and `linesPlacedAsWritten`); short of them, the build is read as
  written.
  Wrappers taking `*args` and `**kwargs`, a wrapper registering on an
  object named from the day (`"day_" + str(day)`) and the runner call
  that fires it, and a registration's gate function (`func=`) are read;
  of the scenes ready, the ones the clock lets play soonest go first.
  `tools/hub_yardstick.py` counts the games whose hook engine it found
  and did not use.
- A game whose say statement is its own and looks each line up in a
  JSON dictionary of languages (the script written in one language, the
  game showing the player's, English by default) converts in the
  game's words: the converter reads the game's code (running none of
  it) and takes each line, choice, speaker's name and looked-up value
  from the dictionary's English column, or the game's language when it
  has no English; the other columns become the game's translations
  (`--language-map None=TAG` names the script's own). The summary's
  `text dictionary` line and the build ledger's `textDictionary` say
  what was read (docs/extracting.md, "A say statement that looks lines
  up in a dictionary").
- A game's own statements for its pictures, waits, music, sounds and
  videos (`slide 3 d`, `wait`, `tune stop`) are read from their
  definitions instead of reported: the converter works out from the
  game's code which file a statement shows or plays, the transition its
  code names, a wait for a click or a hold, and a statement made of
  others (a fade to black that stops the music); one it cannot read
  stays reported with why. The statement hook is asked first and gains
  `stop`, `pause` and `video` events for the statements reading cannot
  map. The summary's line and the ledger's `statementReadings` count
  them (docs/extracting.md, "Creator-defined statements read from their
  definitions").
- Rolls, random pools and minigames come out as the outcome that moves
  the story on. A roll or a minigame whose losing outcome plays it
  again (a dice roll before a guard, an exam started over at a wrong
  answer, a bar stopped in the middle) keeps its winning arm; its
  losing lines are dropped as `losing outcome` and the chain reported
  (`minigame: losing outcome dropped ...`), and a free-roam world whose
  scene shows such a minigame plays. A test that draws
  (`renpy.random.randint(1, 2) == 1`), not converted before, holds: a
  picture drawn from two shows the first, an encounter happens on the
  first visit it can; a draw never keeps a scene from the reader (one
  before `return` skipping a dream fails). A random pool or shuffle bag
  a world draws from by day plays each member once, one per day, and a
  random value shown in text (`[song]`) takes its first
  (docs/extracting.md, "Rolls, pools and minigames").
- The values the story brings to a free-roam world's ways in are worked
  out on large stories too. Before, a story of many thousands of
  statements whose labels are called from many places ran that work
  past its budget, and each world it reaches was kept as before (`...
  is not known at the way in at ..., which the story's flow does not
  reach`). Now such a world goes on to be read; it may still be kept
  for a later reason, which the build ledger's `hubs` names (often
  `where the story brings no one value of it`: the value depends on
  another world the story passes first, itself kept). The hub stage is
  faster on most large games (docs/extracting.md, "Where the story
  comes to the world").
- Decisions a re-conversion with 1.23.0-dev's screen reading had turned
  into lines are decisions again: a menu whose choice calls a label read
  before with an argument of its own (an award by number), and the
  cross-linked menus of a later part that a part's "next part?" screen
  or a chapter select at the start leads into (docs/extracting.md,
  "Cross-linked menus"). So is a menu whose choice comes back to the
  map the scene came from (`call screen kitchen` of an `init 1
  screen`): before, the walk read the map's labels first and kept the
  menu as lines (`choice N rejoins content read at ...`)
  (docs/extracting.md, "Screen hubs"). And an `if` chain at the end of
  an arm of a chain whose arms meet at the next place's label, one arm
  going there by `jump`, is a decision again (it was read as lines,
  `its own join has no item of its own while the story goes on`).
- A looping menu goes on once used up. A menu whose choices each jump
  back to it and are each gone once taken, by the menu's `set` line
  (`menu talk:` then `set asked`) or by a test the choice's own block
  makes false (`"Ask about the mill" if not asked_mill:` with `$
  asked_mill = True`), goes on to the statement after it once no choice
  is left, as Ren'Py does. Before, the story ended at the menu and
  everything after it was unreached. Now the menu is a choice the reader
  comes back to until every route is read, and the story goes on past
  it; its `branchDetection` note says so. Choices that come back with
  nothing used up still stop the story there, as in Ren'Py, where they
  are offered for ever, and a menu behind an `if` on what it uses up,
  left by that `if`'s `else`, reads as before (docs/extracting.md, "The
  walk follows labels").
- A mod's `config.label_overrides` is followed. A `jump`, `call`,
  `renpy.jump` or screen button naming a label the mapping holds plays
  the label it names instead, looked up once as Ren'Py does, so a mod
  wrapping a scene plays its own label and then the scene. Before, the
  walk played the labels the mod replaces and never its own. A label the
  mapping replaces is dropped as `dead code`, and the build ledger's
  `labelOverrides` lists each entry with the jumps and calls it
  redirected (docs/extracting.md, "The walk follows labels").
- A label named only by a screen or a list of strings is a gallery copy
  only while the story reaches a label it copies; one whose originals
  the walk never reaches is a scene, its lines unreached rather than
  dropped, so the coverage shows where the story stops short. A label
  written inside a scene's block, where a replay starts, is part of that
  scene, not a copy (docs/extracting.md, "Settings, galleries and save
  migration").
- Computed jumps and calls play their labels in the script's own order
  where the script gives one. A story kept as a list of days (`{"label":
  "arrival_day"}` entries, each called in turn with `renpy.call(lbl)`)
  is read day by day in the list's order, and `renpy.jump("part_{}"
  .format(n))`, not followed before, goes to the label each value of `n`
  makes, a counter's in counting order, so chapters follow one another.
  A label a main menu's button starts the story at (`Start("story_mode")`)
  is walked after the story when the story does not reach it; before,
  what only it leads to was unreached. The build ledger's `walk` lists
  such labels as `startWays` (docs/extracting.md, "The walk follows
  labels").
- The scenes a free-roam game starts from its own code are read. Such a
  game keeps its scenes' labels in event objects (`Event("pier",
  label="tide_scene")`), in places a map's buttons loop over, in rooms
  filled as the story goes, in a quest framework's `label=`, in a move
  action (`MoveTo("library")`), in names joined from parts or in a JSON
  or `.ini` file, and one line of its Python jumps to whichever is due.
  Before, nothing led to those scenes, and all their lines were
  unreached. Now each is walked once after the story, when the scene or
  the object that brings it on has been read. So is a scene that a map
  or room screen's `Call ("x")` button visits. The build ledger's `walk`
  lists them as `handedLabels` (docs/extracting.md, "Free-roam games:
  labels handed to the game's code").
- A menu shown with a door button (`show screen
  door_button("open_door")`, then the menu), one of whose choices opens
  the same door, is a decision again, and so are the menus written in
  its choices. Before, the walk read the door's scene first, before the
  menu, and kept the menus as lines (`choice 1 ("One moment") rejoins
  content read at ...`). A `show screen` does not wait, so the story
  past it is read first and the scenes its buttons lead to after
  (docs/extracting.md, "Screens").
- More free-roam worlds play: a world whose way out comes to another
  world's screen (a second shift's floor after the first's); a world
  played by story day whose scene's menu cuts the scene short, jumping
  to the scene's last part, which is now a decision; a world whose
  scenes test a value only the story outside it changes (a gallery
  replay's flag); and a map's `if` chain that only sets a flag once
  every place is done. A way out of a world that comes to a menu
  asking again no longer stops the conversion (docs/extracting.md,
  "Screen hubs" and "The simulation by story day").
- A free-roam world played by story day whose scene has a menu with a
  choice that jumps out of the world plays. Before, the world was kept
  as before (`the menu at ... jumps, calls or returns from a choice`)
  and its scenes read one after another. Now the menu is a decision:
  the leaving choice's route goes on where it jumps, the others go on
  in the world. A menu whose staying choices go on in the world two
  ways is a loop the reader drives and keeps the world, with that
  reason. A world reading a meter many picks move (more than six
  values) is played once per range its tests tell apart, and versions
  on a number are worded as a range (`trust 2 or more`, `trust under
  2`, not `trust 2 or 3`). A counter brought with several values that
  no test tells apart no longer keeps a world. A kept reason for a
  value the converter cannot tell names its class (`(roll: random)`)
  (docs/extracting.md, "The simulation by story day").
- More free-roam screens are read as games write them. A screen's
  buttons made by a `for` loop over a list the scripts write out and
  never change (`define places = [...]`, a screen's own `default`,
  `range(N)`, an `if not eval(test): continue` over a test the list
  holds) are read once per item; a `Function` that only plays a sound
  or shows a notification (Ren'Py's own, or a function of the game's
  that does nothing more), `Null`, and a hotspot written with no space
  before its area or action are passed over or read as Ren'Py reads
  them. Before, each kept its world as before (`buttons made in a for
  loop at ...`, `an action the converter does not read (...)`). A
  world whose scene's menu leaves it for a label that reads the
  world's values keeps that copy; before, it was kept (`its layout
  leads to label HUB~N, which it does not write`). Re-convert and read
  the worlds the build ledger's `hubs` now lays out (docs/extracting.md,
  "Screen hubs").
- A menu lost to a loop a screen's timer ends is a decision. A scene
  shows a countdown whose `timer` action jumps to a label when the time
  runs out (`Jump("x")`, beside `Hide(...)` or inside `If(...)`), and a
  choice that stays reads a label that loops back into itself until the
  timer ends it. Before, that choice rejoined content it read, the menu
  stayed linear and the reader read every choice's lines in a row. Now
  the loop is read once and goes on where the timer jumps, so the
  staying route meets the others there. The route's `branchDetection`
  note names the loop and the timer; the build ledger's `timerLoops`
  and `kinetic report` (`timerLoops` with `--json`) list each such loop
  with the screen's `timer` and `text` lines, which are not converted.
  A timer that only hides its screen, and a loop with no such screen
  shown, convert as before (docs/extracting.md, "Loops a screen's timer
  ends").
- A timed choice's time-out is one more route. A scene sets the label
  to go to (`$ timer_jump = "too_slow"`), shows a countdown whose
  `timer` jumps there when the time runs out (`Jump(timer_jump)` or
  `Jump("too_slow")`, in the screen or one it includes with `use`) and
  opens a menu. Before, the reader was never offered the label a reader
  who lets the time run out reads. Now the menu gains a last route,
  labelled `(Let the time run out)` in the converter's words (each
  language file in its language's), its content that label's. A
  `Jump` of a variable reads its value where the screen is shown, and
  of the screen's parameter the `show screen` statement's argument;
  with no one literal value there the time-out is reported and not
  converted. A quick-time event's menu of one choice, read as
  narration before, becomes a decision of that choice and the
  time-out. The same holds for a menu shown on its own timed choice
  screen (`menu (screen="timed_choice", t=2, r="too_slow"):`, the
  label one of its arguments), where a choice's argument naming a
  label the screen's buttons jump to (`"Dodge" (label="dodged"):`)
  sends that choice there, and for a choice made on a screen (`call
  screen` and a chain on `_return`) whose screen has the timer or
  that a countdown runs over. A `call screen` of a countdown with no
  action but its timer waits for the time to run out: the walk goes
  to the timer's label, not on past the statement (reported). A
  countdown hidden before the menu opens, a label a choice already
  goes to, or a time-out that would leave the menu linear (reported)
  adds none. The route's `branchDetection` note names the screen,
  timer and label; the build ledger's `timedChoices` and `kinetic
  report` (`timedChoices` with `--json`) list each such menu, a screen
  choice's time-out route also in `screenChoices` (`labelFrom`
  `timeout`) (docs/extracting.md, "A timed choice's time-out").
- `_in_replay` is read as it is in the story, where only a gallery's
  replay sets it. A scene a gallery replays often restores an earlier
  choice when it does (`if _in_replay: $ pick = persistent.pick`).
  Before, that made `pick` state the converter could not read, so a
  later chain on it became a decision the reader picked ("pick is yes",
  "pick is no", "Otherwise"), and an `if not _in_replay:` block was
  skipped with its lines. Now an `if _in_replay:` block is left out, so
  the chain follows the menu that set `pick`; an `if not _in_replay:`
  block, or the `else` after `if _in_replay:`, is read in line; a test
  joined with others keeps the rest (`if _in_replay or met:` is `if
  met:`), and a menu choice `if not _in_replay` is a plain choice. The
  ledger's `report` says what was left out or read in line
  (docs/extracting.md, "Conditions").
- A `pass` in a label, an `if` arm or a menu's choice block is passed
  over quietly, as an empty block is. Before, each one was reported
  `unrecognized statement: pass` in the build ledger, though nothing
  was lost (docs/extracting.md, "The walk follows labels").
- `getattr(persistent, "name", default)` is read. A game keeps the
  reader's name in persistent data and reads it back later (`$ hero =
  getattr(persistent, "hero", _("Anonymous"))`). Before, every `[hero]`
  after that line stayed as written. Now the line gives the persistent
  field's value where the converter knows it, else the default where
  nothing has set the field yet (a first playthrough, or a later
  episode converted alone), for fields and conditions alike: a chain on
  `hero` reads the line as that value, and a test of the `getattr`
  itself is read as a test of `persistent.hero`. With no default, or
  where the field is set on only some of the ways to the line, the
  field stays as written and is reported, as before (docs/extracting.md,
  "Variables in text").
- A field filled from a text marked for translation is translated in
  each language. A game sets a default name with `$ hero =
  _("Anonymous")` (or a `default`, or the default of a
  `getattr(persistent, ...)`) and translates it in a `translate LANG
  strings` block (`old "Anonymous"`, `new "Anonyme"`). Before, each language file showed the
  main language's value inside its translated line: "Bonjour,
  Anonymous." Now it shows the language's own translation of the
  value, "Bonjour, Anonyme.", as a menu choice's text is translated;
  with no translation of the value, the text as written. The main
  language, and a value with no `_()`, show as before, and a PO export
  carries the filled translated lines (docs/extracting.md, "Variables
  in text").
- Every say line of the scripts is accounted for. Before, the summary
  counted the lines of labels the walk never reached, and nothing said
  where any other line went: into an item, left out on purpose, or
  lost in a block the converter does not read. Now each say line, in
  every script the run reads (archived and compiled-only ones too), is
  placed (the ids of the items, or the decision whose prompt it is,
  that show it), dropped (by kind: `dead code`, after a `jump` or in an
  `if` arm no value takes, or a `gallery copy`, an arm only a gallery's
  replay takes) or unreached (the label it is in and why the walk
  stopped short: a `screen action`, a `computed name`, an `object`, a
  `loop with no literal entry`, `nothing jumps to it`, an `entry label`,
  a `block not read`, with the label a reason comes from). The summary
  prints the counts per class and reason, the build ledger's `coverage`
  holds them with the lines, and `kinetic report` prints them with the
  labels holding the most unreached lines (`scriptCoverage` with
  `--json`) (docs/extracting.md, "Coverage of the script").
- A screen the story comes back to is laid out as story. A game shows
  a map, a room or a fight's controls (`call screen`, or `show screen`
  and a pause) whose buttons jump, call or return to scenes, offered
  under `if`, `showif` or `sensitive` tests and setting values with
  `SetVariable`, and the scenes come back to the screen. Before, the
  walk read every button's scene one after another, refusals and empty
  visits included, and a line tested on what was already seen read
  every branch. Now the converter reads the screen for the reader,
  state by state: a set of places to visit in any order before an exit
  opens becomes rounds of pure choices (every route read, in the
  reader's order, then the story goes on), or one order when the
  scenes depend on the order; any other screen becomes one decision per
  state, states that play the same thing laid out once, and a later
  line about what the reader picked plays as their path gives it. A
  visit that moves nothing on is no route: its lines are dropped as a
  `refusal`, a `repeat` or an `empty visit`, and a line another order
  would give as `other order`. A screen `timer` that jumps to a label
  adds the time-out route. The build ledger's `hubs` says how each hub
  was laid out, or why it was kept as before (docs/extracting.md,
  "Screen hubs").
- A choice drawn as a screen is a decision. A game shows a screen (`call
  screen`, or `show screen` and a pause) whose buttons each jump to a
  scene and never come back, often two pictures to click. Before, the
  reader read every button's scene one after another, and a screen
  writing `Jump ("x")` (a space before the bracket) was not read at all.
  Now the screen is one decision in its place, its prompt the line said
  before it, each route going on at its button's label until the routes
  meet. A choice screen shown inside an `if` arm or a menu choice is laid
  out where it stands too, a decision inside the route that shows it;
  before, its buttons' scenes were read one after another there. A value
  a button sets that a later line tests plays as the
  reader picked; a `Call` of a label that jumps away is a route as a
  `Jump` is. A choice or hub whose actions are written with a space
  before the bracket (`Jump ("x")`) is laid out too; a screen so written
  that the converter cannot lay out stays unread, as before. A gallery's
  buttons (a screen named for a gallery or a replay, a label named for a
  replay) are not followed, as route or otherwise, so its replays of
  scenes stay out of the story. A screen hub the story enters from more
  than one place is laid out once per state its ways in carry, when each
  way in sets the hub's values again; before, it was kept as before. The
  build ledger's `hubs` marks a choice `"choice": true` (layout
  `choice`) and counts each hub's `entries` (docs/extracting.md, "Screen
  choices and hubs entered more than once").
- The converter reads a game the reader roams into a model, for an
  agent to check before the story is laid out from it. A game whose
  map, day or place labels the story comes back to is read as scenes,
  each with the ways in (the tests that open it, the values set on the
  way), the values it changes and where it goes next. A dispatcher, a
  label that tests the day and the time of day and jumps to the scene
  for them, is read as the scenes' gates. A `jump expression`, a `call
  expression` or a `renpy.jump` of a built name is resolved over the
  values its variables take, and a condition kept as a string and run
  through `eval` is read as that condition. Each variable is given a
  class (`clock`, `progress`, `resource`, `disposition`, `switch`,
  `random`, `setting`, `cosmetic`) and the reason. The build ledger's
  `scenes` holds the model and the summary prints a `scene model:` line;
  no item changes yet (docs/extracting.md, "The scene model").
- A game whose scenes run on by story day is played as a reader plays
  it. A screen hub whose places hold the next scene of each
  character's story, a pier visited once a day, a diner paying per
  shift, and a label the story comes back to that jumps to the day's
  scene, are played from the story's way in: each scene that shows
  something new plays once, chains interleave, waits (the next time
  slot, a day of the week, a delay) are passed by moving the clock,
  grind is passed but for the shifts with new lines, and the hub's
  ways out end the run as one decision. Before, such a hub was kept
  and the walk read its buttons' scenes one after another whatever
  their tests, or the scenes a computed jump reached were unreached.
  Visits that show nothing new are dropped as `repeat`, `refusal` or
  `empty visit`; a scene no state opens is unreached as `gate never
  held`, with its gate. The build ledger's `hubs` record has layout
  `days` and a `simulation` record (scenes played, clock moves, visits
  passed), a dispatcher's `"dispatcher": true`, and the summary prints
  a `story days:` line (docs/extracting.md, "The simulation by story
  day").
- Such a game is played from where the story comes to its world, and
  a world of several screens is played as one. A loop the story enters
  at another label (a `morning` label that jumps on to the map, a
  dispatcher's `new_day`), a loop that holds `label start`, a way in
  from an arm of an `if` chain the walk does not convert, and the map
  first shown at the prologue's end are each a way in; rooms a hall's
  buttons lead to, the map shown again at each scene's end and a day
  map and a night map in the arms of an `if` on the time of day are the
  world's places, a visit that only goes from one to another passed as
  `move`. Before, each such hub was kept and its buttons' scenes read
  one after another (`nothing outside it leads into it`, `its screen is
  shown inside an if arm or a menu choice`, `a screen's button or an if
  arm's jump leads into it`). The hub record lists the other screens
  under `sites` and the ways in not at its label under `entersAt`
  (docs/extracting.md, "Where the story comes to the world").
- Such a world entered at several points of the story plays each from
  the values the story brings there. A value the world reads and
  changes is the one the earlier story left at each way in, worked out
  along the story from `label start` (a menu's choices, the arms of an
  `if` its tests allow, calls and their returns), where before it had
  to be set again by a `$` line just before every way in and the world
  was kept (`it is entered from 2 places, and met, which it reads, is
  not set again before each`). A way in where the story brings no one
  value (the reader picked it), or that the story's flow does not reach
  as the converter reads it, still keeps the world, now saying so (`is
  not known at the way in at ...`). A computed `jump expression`
  into the world whose name those values give is a way in too, and the
  scenes of a world played by story day are no longer read again as the
  candidates of an unrelated computed jump (docs/extracting.md, "Where
  the story comes to the world").
- Such a world that reads what the reader picked before it is played
  once per pick and the plays merged into one story. A side taken at
  the opening that decides which places open, a holiday's days named by
  the route chosen, a way in that brings a flag set or not by an
  earlier menu: what every pick plays in the same order comes once,
  what only some picks play is a decision following the menu that set
  the value (each route's `when` its picks, the others passing it), or
  worded by its condition when no one menu sets it, and a scene the
  picks play in different orders comes out in each pick's place.
  Before, such a world was kept and its buttons' scenes read one after
  another (`its test (side == "guild") reads a value the converter does
  not know`, `... is not known at the way in at ...`). The hub record
  has a `versions` record (the names, each pick's values, the decisions
  made); a value drawn at random, and a menu inside the world whose
  choice jumps away, still keep the world (docs/extracting.md,
  "Decisions in the unfolded story").
- A screen of ways out whose button is offered only on a value the
  reader's own choices set, which the converter cannot tell there (`if
  brave:` around a `textbutton`), is a decision with that button a
  conditional choice, labelled as a menu's
  `if` choice is (`Dark alley (If you chose: Climb the old wall)`).
  Before, the screen was kept (`its test (brave) reads a value the
  converter does not know`) and its ways out read one after another
  (docs/extracting.md, "Decisions in the unfolded story").
- Free-roam screens written the ways games write them are read. Before,
  such a world was kept as before (`screen town is not read`, `an
  action the converter does not read (Jump(where))`, `only sets a
  value`, `a scene shows screen ...`, `... which the story's flow does
  not reach`) and its scenes read one after another. Now `init 1
  screen`, a screen's parameters (`call screen door("yard")`, `use
  place("smithy", "Smithy")`), `If`, `SensitiveIf`, `IncrementVariable`,
  `Function(renpy.jump, "x")`, Ren'Py's own actions that change nothing
  (`SelectedIf`, `QuickSave`, `OpenURL` and the like), actions written
  as a tuple with no brackets or set in an `if` chain among a hotspot's
  properties, a button's `Show("phone")` (the phone's
  buttons offered with the screen's), a button setting only values no
  test reads and a panel that folds out (its buttons offered folded or
  not) are read; a scene goes on
  past a screen whose one button only goes on; a door (a `call screen`
  whose every button jumps into a world) is a way in, and the walk
  follows it; and a way in nothing the converter reads leads to (a
  test menu) no longer keeps its world. A world whose run by story day
  comes to a state with no way out, or whose layout would send a jump
  to a state it does not write, is kept as before rather than ending
  the story there or losing the lines behind the jump
  (docs/extracting.md, "Screen hubs").
- Movies the game's own Python registers in a loop over its files
  (`renpy.image(name, Movie(play=fn))`) are video items, as `image x =
  Movie(...)` makes them, their `loop=False` kept. Before, each was taken
  for a picture that could not be read, and every item showing one was
  dropped with its line (docs/extracting.md, "Finding a script's files").
- A picture or movie the converter cannot ship no longer takes its line
  with it: the line is said over the picture before it, and a route
  holding it stays. The summary names the files (`pictures not shipped:
  2, 14 lines kept over the picture before`) (docs/extracting.md, "Video
  policy").
- The pictures an ATL block names (`scene rain:` with `"images/rain
  1.png"` under it) are no longer counted as say lines, which made the
  coverage report lines the story never lost, and an `if` arm holding
  only such a block is no choice (docs/extracting.md, "Coverage of the
  script").
- Scenes a route holds one after another (a kept screen's buttons, the
  arms of a chain not converted) are all reached: a decision in one goes
  on at the next, where it skipped them and `kinetic check` exited 3
  with items never shown (docs/extracting.md, "Scenes read one after
  another").
- A choice or `if` arm that leaves a scene early by `return` goes on with
  the story, where it was marked an ending and the reader was asked the
  choice again: in a scene a kept screen's button calls, one of a
  computed call's labels, or one the game's own code calls. What the
  scene's other choices read together becomes a shared span. One inside
  a route that has another way on in the scene is still an ending
  (docs/extracting.md, "Scenes that return early").

New in the tools:

- `tools/hub_yardstick.py CORPUS [--out DIR]` counts, over a corpus of
  games and from their scripts alone, the free-roam worlds the
  converter lays out with the lines they show and place, and those it
  keeps as before by reason, naming no game (docs/extracting.md, "The
  hub yardstick").
- `kinetic check` visits a route going back whose choice opens after a
  timed pause. It gave up with `the folder's player does not support
  starting at an item`; `openGame`'s `startAt`, `openAt` and
  `--start-at` take such an item too, opening at the item before it as
  the player does (CREATE.md, "Testing your game").

## 1.22.0 (2026-12-15)

New in the format and the player (every field optional):

- A `shake` may set `delay`: seconds (at least 0) from when the item
  shows to when the shake starts, the stage in place meanwhile, so a
  picture dissolves in still and shakes once its dissolve ends, as
  Ren'Py's `with vpunch` after a `with dissolve` does. As any shake, a
  load, the wheel and a skip play none, and moving on, a skip starting,
  the Esc screen or the branch map end one still waiting its delay,
  which then never starts. A timed item's `moveOn` counts the delay
  with the shake. `kinetic validate` refuses a negative one; `kinetic
  export` writes the shake `, after N s`. A player older than 1.22.0
  ignores `delay` and shakes as the item shows (docs/content-format.md,
  "Shakes").
- The demo (https://sendub.github.io/kinetic/) shows it after the line
  in parts: the lamp-lit room dissolves in again under a line and
  shakes once its dissolve ends.

New in the converter (re-convert to take them up; a folder made by an
older converter is unchanged). Most end a stop 1.21.0 made on a screen
with no line, where Ren'Py never stops:

- A picture with no line just before a decision moves on into it. The
  picture a menu, a screen choice or an `if` chain hangs off (its
  `after`), shown with nothing waiting since, gets `moveOn: 0`, or its
  `with`'s seconds (`show bg room with dissolve`, then the menu, moves
  on after 0.5 s): the arm's first line comes, or the choice shows,
  with no key, as Ren'Py shows them over the picture. A menu kept
  linear keeps its stop, as Ren'Py waits for the choice there. So does
  the black a story opens on before a menu. The run summary's
  `transitions:` line and the ledger's `transitions.intoDecision` count
  them (docs/extracting.md, "No stop before a decision").
- A bare `pause` (`pause`, `renpy.pause()` with no time) keeps its stop
  on the picture shown before it: `show bg hall`, `pause`, a line is
  the hall alone, then the line over it, as Ren'Py stops twice; before,
  the line took the picture and the pause's stop was lost. A pause with
  a time the converter cannot read, or over 60 s, does the same. The
  summary counts them ("stops at a pause with no time", the ledger's
  `transitions.pauseStops`).
- A transition starts where Ren'Py starts it. A statement's `with`
  clause runs a `with None` first, which takes the screen as it is
  then as the transition's start, so a picture or sprite changed since
  the last wait just before such a statement (`show c`, `show b with
  dissolve`) is the transition's first frame: an item with `moveOn: 0`
  that the next item's transition runs from (the summary's "first
  frames of a `with` clause's transition", the ledger's
  `transitions.withNoneStarts`). A picture replaced or covered before
  anything waits with no such clause is no item, as Ren'Py never shows
  it (`show c`, `show d`, `with dissolve`; `show x`, `show x at zoom`,
  a line; `show x`, `hide x`, `show x at zoom`, a line; the summary's
  "covered before anything waited", the ledger's
  `transitions.coveredUnwaited`). The same rule takes in a `hide` whose
  clause draws no old screen (`with Pause(t)`, a punch, a move, a
  cut), a video, a `movie` statement or a cutscene
  covering a picture no wait showed (a `scene black` just before
  `renpy.movie_cutscene`, between two, leaves no item) and a layer
  dict (`with {"master": dissolve}` has its first frame like any
  clause; a `{None: t}` entry runs at once, as a plain `with`, its
  seconds in `moveOn`) (docs/extracting.md, "Transitions start where
  Ren'Py starts them").
- After a cutscene, a `show` with a clause runs from the screen shown
  again after the movie: a picture shown again onto itself is one item,
  the clause's seconds a wait, and a menu straight after the movie
  moves on into its choice. A moving picture shown again starts again,
  as in Ren'Py: an ATL animation shown again with a clause after a
  cutscene plays from its first frame, a `Movie` image seen at a line
  and shown again with a dissolve plays its file again with a cut
  (both sides draw its one channel), and `show x at t` showing another
  picture of the tag while `t` runs starts `t` again (no
  `motionContinues`), where a bare `show` keeps the running motion. A
  `Movie` with a `channel` and no `play` shown again plays on
  (`continues`), as its channel does.
- A cutscene moves on when its movie ends: `renpy.movie_cutscene`'s
  video gets `moveOn: "media"` (with a `delay`, its hold), as Ren'Py
  goes on with no key; only one looping until a click (`loops=-1` with
  no `delay`) keeps its stop (docs/extracting.md, "Cutscenes").
- A route's last `hide` before its `jump` leaves no stop. Where the
  join (or the shared span the route goes on to) shows a picture of its
  own first, past a `hide` of another way in's picture, the route's
  last change is no item; where it opens on a statement with a clause,
  that change is the clause's first frame; and where it opens on a
  line, the change moves on at once (`moveOn: 0`) and the line is said
  over it, each way in's picture under it. `hide` then `return` from a
  called label goes the same way (docs/extracting.md, "Sprites and
  layered images").
- Two transitions in a row are one: `hide a with dissolve`, the game's
  own black picture, `show b with fade` (or a dissolve), a line is one
  item whose `fade` goes out over the dissolve, holds black over the
  fade's out and hold, and comes in over its in. A wipe or a coloured
  fade there keeps the black as an item moving on after its transition.
  At a route's end, the game's black picture after a dissolve to black
  is an item moving on after its transition, whatever the join opens
  on, each way in keeping its own (the join's item is every way in's).
- A `with` that waits is counted in `moveOn`. A bare `with` after the
  picture's own (`show a with dissolve`, `with dissolve`) adds its
  seconds, and a bare `with fade` there dips the picture through black
  as its own timed item; a chain of `Pause`s alone
  (`MultipleTransition([False, Pause(1), True])`) and a `define`d
  `Pause` are timed pauses.
- More flip-books: pictures shown only by a `with` (`show f1 with
  dissolve`, `show f2 with dissolve`, ...) are frames of one animation,
  as pictures held by timed pauses are, and so is a run under the same
  unchanged sprites, which become the animation's `layers`; a run whose
  sprites change stays timed items (docs/extracting.md, "Flip-books").
- Under a covering picture, drawn as Ren'Py draws it: a `show` of a tag
  under the cover stays under it until the cover goes, a sprite whose
  `zorder` puts it above the cover shows over it, a change under the
  cover before a menu is seen by its routes, and a cover at a join of
  routes that left different pictures gets `carries: false`, so its
  `hide` shows each reader the picture their route left, not black.
  Where every route leaving the same cover has a different screen, the
  `hide` shows the last route's, reported as `covering picture's hide
  not shown exactly`.
- Escapes and tabs read as Ren'Py reads them: in say and menu text an
  unknown escape is the bare character (`\t` is `t`, `\'` inside
  `"..."` is `'`), `\uXXXX` its character, `\%` and `%%` show `%`, and a
  tab beside a line break stays; a speaker string, a Character name and
  a `translate strings` text are read as Python (`\t` a tab). `{\b}`
  is read `{b}`, as Ren'Py reads it. `--previous`, `kinetic ids match`
  and PO imports match texts converted before (docs/extracting.md,
  "Say statements").
- `%(name)s` fields in say and menu text, Ren'Py's older form, which it
  formats with Python's `%` while `config.old_substitutions` is on (the
  default), are filled from the same values as `[name]` fields:
  `default`, `define`, the script, `--values`, a field the converter
  cannot work out kept as written and listed by `kinetic report`, its
  format applied as Python applies it (`%(gold)03d`), `%%` one `%`
  (docs/extracting.md, "Variables in text").
- A punch after a picture's own `with` (`scene bg yard with dissolve`,
  `with vpunch`, a line) gets a shake `delay` of the seconds the `with`s
  showed that picture for, so it shakes once the dissolve ends; a punch
  inside a `MultipleTransition` gets the seconds of the parts before it.
  A punch that is the transition itself shakes as the item comes in, as
  before.
- These change which items a conversion makes from an unchanged script:
  stops with no line go, first frames come in, a bare pause's picture
  is an item of its own, flip-books take in more pictures, and lines
  with escapes or `%(name)s` fields read differently. Re-convert with
  `--previous` naming the folder you shipped, so every line, decision
  and route that matches keeps its id and readers' places, seen marks
  and translations stay with them (CREATE.md, "Converting again for a
  new episode: keeping the ids").
- The extract demo, fixtures/renpy_demo, ends with the small hours
  showing these: the street before an `if` on the choice just made,
  moving on into the arm's first line; the yard shown and at once
  shown again with a transform, one item; the street just before
  `scene bg-room with Dissolve(0.3)`, the dissolve's first frame; the
  room dissolved out, the game's own black picture and the yard faded
  in, one fade; a route's `hide note` before its `jump` to a join that
  shows its own picture, no item; and the yard dissolved in, then `with
  vpunch`, shaking once the dissolve ends. Its cutscene moves on when
  its movie ends, and its only stop with no line is its own `" "` line
  (CREATE.md, "What the converter carries").

New in the tools:

- `kinetic report` lists the stops with no line: each item the reader
  presses a key on with no line on screen (any item with no non-empty
  `text` and no `moveOn`), counted per type, with the route or shared
  span holding it and the line before it on the reader's way back; the
  text names 20, `--json` has every one under `stopsWithNoLine`. Some
  are the game's own, where Ren'Py stops too (a bare `pause`, a line of
  only spaces, a picture shown with `with` and then a `pause`, a
  cutscene looping until a click); any other is worth checking against
  the script (CREATE.md, "Checking a conversion: kinetic report").
- `kinetic validate` no longer warns about the line after a `carries:
  false` picture when the readers' ways back past it reach different
  pictures, as at a covering picture's `hide` at a join, where no
  picture item could show each reader their own; where every way back
  reaches one picture it still warns (CREATE.md, "Validating").

**Upgrading:**

- Re-convert to take up the converter's changes, with `--previous`
  naming the folder you shipped (above), then upgrade the folder's
  player, so the shake `delay` plays.
- A picture shown just before a statement with a `with` clause (`show
  c`, `show b with dissolve`), different from the screen at the last
  wait, is now an item of its own with `moveOn: 0`: the transition's
  first frame, which the next item dissolves (or fades, or wipes) from,
  as Ren'Py runs the transition from the screen at its `with None`. It
  shows for no time and is never a stop: the reader presses no key on
  it, and the wheel, a bookmark and a resume pass over it. If you asked
  for no item there, expect one; `kinetic report` does not list it, as
  it moves on by itself. A picture before a bare `with` statement, or
  covered before anything waits, still leaves none.
- A line whose `%(name)s` field the converter now fills reads as
  reworded to `kinetic ids match`, and its PO entry as stale on
  `tools/translations.py import` until it is translated again, as a
  `[name]` field that becomes known does; `--previous` still keeps its
  id. A language file that hashed a line whose escapes now read
  differently reads stale until its PO file is imported again.

## 1.21.0 (2026-12-13)

New in the format and the player (every field optional):

- Any item with no non-empty `text` may set `moveOn`: it moves on by
  itself, where Ren'Py moved on with no click (a timed `pause`, a
  `with`). A number of seconds (at least 0) counted from when the item
  shows, its transition included, or `"media"` on an `animation` or a
  `video`, which moves on when its counted loops or passes end, a line
  after it or not. Reading on plays it for its time in manual reading and
  in auto-forward alike (no text hold, no minimum), then steps on as
  Space would, the next item's transition included; Space ends it at
  once (in auto-forward also turning it off); skip passes it in no time;
  the Esc screen and the branch map pause its clock. A timed item is
  never a place to stop: the wheel passes over it, and `e`, `u`, a
  bookmark and `b`, a map jump, `#start=`, a resume and a reload land on
  the stop before it (with none before it in its story or route, the
  first stop after), and a save or a bookmark taken on one names that
  stop. It is marked seen and counts in routes as any item, and the
  player decodes a whole run of timed pictures ahead from the item
  before it. `kinetic validate` refuses `moveOn` with a non-empty
  `text`, and `"media"` on an image or a line; `kinetic check` prints a
  timed item still on screen when it reads a step (a timed picture, a
  flip-book) as a step of its own, which the next Space ends early, as
  a reader's does, so a walk never waits for one to play through (a
  script with `trace: true` that presses nothing sees it play), and
  counts the timed items that came and went before a read (0 s frames)
  as shown by that step, whose line ends `(after N timed items: ...)`;
  `openGame`'s
  `current()` lists them in `passed` (`waitForItem` and `spaceUntil`
  reach an item id there too); `kinetic report` counts each figure's
  timed items and their time; `kinetic export` marks them `moves on by
  itself`. A player older than 1.21.0 stops on each one
  (docs/content-format.md, "Timing").
- The player honours the text tags that pace a line, which it left out
  before: reading on shows a line with `{w}` or `{p}` in parts, one Space
  each (after `{p}` the rest on a new line), and `{w=N}` and `{p=N}` show
  the rest by themselves after N seconds (Space sooner); a line with
  `{nw}` moves on by itself after its text hold, or after a `{w=N}` at
  its end. The line is laid out whole from its first part, so the text
  shown never moves. Only reading on shows parts: the wheel, a bookmark,
  `e`, `u`, a map jump, `#start=`, a resume, a reload and skip show the
  line whole, and a `{nw}` line landed on waits. Auto-forward holds each
  part for its own text hold and a timed part for its seconds; a voice
  line starts with the first part and holds the last. Each language's
  text has its own parts. Pauses before a `{fast}` and after `{done}` end
  no part, a part always shows something new, and a `{nw}` with text
  after it (an `extend` line the converter joined on) moves nothing.
  `kinetic validate` warns about a pause whose time is not a number of
  seconds (`{w=abc}`), which waits for a key; `kinetic check` counts a
  Space that shows a part as a step, its line ending `part n of m`, and
  `openGame`'s `current()` reads the part shown (`text`, and `part`);
  `kinetic report` counts each part's hold and each `{w=N}` in reading
  time. No item is split and no id changes. A player older than 1.21.0
  shows the line whole and waits (docs/content-format.md, "Text tags").
- `kinetic validate` warns, as text tag warnings, about a tag that
  paces a line (`{w}`, `{w=N}`, `{p}`, `{p=N}`, `{nw}`) in a decision
  prompt or a route label, which the player shows whole, so the pause
  is lost (a `{p}` there is only a line break), and about a speaker name
  holding any text tag (a Character named `"{color=#f00}Eve{/color}"`),
  which the player draws as written, the tag shown as text; before,
  both passed silently. `kinetic report` lists the first kind with the
  text tag problems, as `whole-pause` in `--json`. Its reading time for
  a line in parts is held to the player's own auto-forward holds by
  shared cases (docs/part-holds.json).
- The demo (https://sendub.github.io/kinetic/) shows them after the
  pixellate: a lamp-lit room that moves on by itself after 2.5 s, a ball
  bouncing as a flip-book that plays once and moves on, and a line in
  four parts, one of them shown after 1.5 s by itself.

New in the converter (re-convert to take them up; a folder made by an
older converter is unchanged):

- A picture only a `with` shows, replaced by another picture change
  before a line, a menu or a pause, is no stop, as Ren'Py's `with` waits
  for its transition, not for the reader. A dissolve or fade to black (a
  `hide` of the scene's picture, a bare `scene`, `black`, a black colour
  or an all-black picture) becomes the start of the next item's
  transition, one `fade` out over the black's time and in over that
  item's own dissolve or fade in, so `hide bg with dissolve`, `show
  black`, a line no longer stops twice on black (a 1.20.0 regression).
  Any other such picture moves on by itself (`moveOn`) after its
  transition and any punch, shake or move a `with` ran after it (`show
  eve with dissolve`, `with hpunch`, `show bob` moves on after 0.775 s);
  a punch on a black folded into the next fade is that fade's hold, with
  no shake, as Ren'Py shakes only black there. One a `with None` showed
  is no item. A route's bare `hide` before a `jump` to a label whose
  next statement that waits is a `scene` (past a `with None`, a `hide`
  or a `show` with no `with`) leaves no bare item, and a route's last
  picture only its `with` showed before such a `scene` moves on by
  itself. A route's last `hide eve` (or `hide` of the scene's tag)
  before a join or shared span opening on a `show` of an opaque picture
  covering the screen, of the scene's tag (`show bg room with
  dissolve`) or of a tag no route shows as a sprite, leaves no bare item
  either: the join's picture keeps the sprites each route left, without
  the one it hid. The run summary's `transitions:`
  line and the ledger count them (docs/extracting.md, "Colours and
  transitions").
- A `show` of the scene's tag at a join whose routes left different
  pictures (`show bg room` after one route moved to the hall) keeps the
  sprites over the new picture where every route keeps the same ones,
  as Ren'Py does; before, every route's sprites went. Where the routes'
  sprites differ, the new picture still shows alone, now reported and
  counted in the run summary's `sprites:` line and the ledger's
  `sprites` record as `route sprites at a join` (docs/extracting.md,
  "Sprites and layered images").
- With no `gui.init` (or `config.screen_width`), a picture shown at a
  join of different pictures, or over a video or an animation, is
  measured against the folder's `--width`/`--height` or else the first
  picture a `scene` showed, and covers nothing when no size is known;
  before, any opaque picture covered the screen there, so a small
  sprite replaced every route's picture.
- A timed pause is time, not a stop: `pause N`, `$ renpy.pause(N)`
  (`delay=N`, `hard=True` too, noted in the ledger; the same call at the
  top level of a story `python:` block), `with Pause(N)` and a `scene` or
  `show` clause `with Pause(N)`. The picture changed since the last stop
  moves on by itself (`moveOn`) after the pause, a `with` run before it
  included (`show eve with dissolve`, `pause 1.0` moves on after 1.5 s),
  a punch or move transition too (`show bg hall with hpunch`, `pause
  0.2` moves on after 0.475 s, so the shake ends before the line comes),
  and the line after it is said over the same picture; a pause after a
  line is an item with no text over the picture on screen for its time.
  A bare `pause`, a time the converter cannot read (a variable) and one
  over 60 s still wait for the reader. The run summary's `transitions:`
  line and the ledger's `transitions.pauses` count them
  (docs/extracting.md, "Colours and transitions", "Timed pauses").
- A flip-book drawn in label flow, two or more pictures in a row each
  held only by a timed pause (`show f1`, `pause 0.04`, `hide f1`, `show
  f2`, ...), is one `animation` item: each frame shows for its pause and
  the `with` before it, a dissolve between pictures is its frame's
  `frameDissolveSeconds` (a black `fade` goes through a black frame),
  a `play sound` at a picture its `frameSounds`. It plays once, moves
  on by itself when its frames end (`moveOn: "media"`) and holds its
  last frame, under the line after it. A run whose pictures change
  sprites, layers or motion, or that holds a video, a 0 s pause, a wipe
  or a coloured fade, or music, stays timed pictures there. The animation keeps its first picture's id; the
  others' ids go, so re-convert with `--previous`. The run summary's
  `transitions:` line and the ledger's `transitions.flipBooks` count
  them (docs/extracting.md, "Flip-books").
- A picture of another tag that a `show` draws over the scene (an
  opaque picture covering the screen, `show black`, a video) keeps what
  it covers, as Ren'Py's layer does: a `hide` of its tag shows that
  picture again, with the sprites shown since over it, where before it
  left black, and `hide black` after `show black` is no longer skipped.
  So a flip-book drawn as `show fN`, `pause`, `hide fN` puts its line
  over the picture it was drawn on, not black. Covers stacked go one at
  a time; a `hide` of an image under a cover changes nothing on screen
  until the cover goes; a `scene` clears them all. The `with None`
  before a `hide` with a `with` no longer counts as a wait, so `show
  black with dissolve`, `hide black with dissolve` is one fade through
  black with no stop on it. Items that showed black there now show the
  picture, under its own id: re-convert with `--previous`. The run
  summary's `transitions:` line and the ledger's `transitions.revealed`
  count these `hide`s (docs/extracting.md, "Sprites and layered
  images").
- A `Pause` inside a `MultipleTransition`, on a picture after the
  chain's first change (`[False, Dissolve(0.5), True, Pause(1), True]`),
  is a later `dissolve` step of the item's chain, which draws nothing,
  so the chain lasts as long as Ren'Py's; before, it was dropped. Such
  a chain to black folds into the next item's fade, its hold there, and
  one with no picture change, no fade in it, no longer repeats the
  picture. A `Pause` before the chain's first change is still left out
  of its steps (the change starts at once), noted, and counts in a
  `moveOn` (docs/extracting.md, "Colours and transitions").
- Spaces in a line's text, a menu caption and a choice's text follow
  Ren'Py's lexer: every run of spaces is one space before the escapes
  are read, so `"Well,  then."` shows `Well, then.` as in Ren'Py, an
  escaped space `\ ` is a space (before, its backslash showed), and
  `\n` stays a line break. A tab or a no-break space stays, as in
  Ren'Py 8.1 and later; a raw string `r"..."` keeps its text as
  written, backslashes too (before, its escapes were read); a speaker's
  string and a `translate strings` block's `new`, Python to Ren'Py,
  keep their spaces. Ids carry over: `--previous` and `kinetic ids
  match` match a text with whitespace runs one space, and
  `tools/translations.py import` takes a msgid that differs from the
  text now only in its spacing as the text now, so a PO file exported
  before imports as current (docs/extracting.md, "Say statements").
- A Character's name is drawn with its text tags, as in Ren'Py, where
  before `speaker` kept them and the player showed the braces: a
  `{color}` over the whole name (`Character("{color=#f88}Eve{/color}")`)
  is the speaker's name colour in `characters`, over its `who_color` or
  `color`, and every other tag (`{b}`, `{i}`, `{size}`, `{font}`, a
  colour over part of the name) is stripped, its text kept, as
  `characters` holds a name's colour only. The same goes for a string
  speaker, a name filled from a `[name]` field or given by `--values`,
  and a translated name, whose tags are all stripped (it keeps the base
  name's colours). The ledger's `speakerNameTags` lists each name and
  what each tag became, and the run summary counts them (`speaker name
  tags:`). `--previous` and `kinetic ids match` read a speaker by the
  name it shows, so a folder made before keeps its ids, and `kinetic
  report` flags two names that differ only in tags (docs/extracting.md,
  "Colours and transitions").
- These change which items a conversion makes from an unchanged script:
  a picture held by a timed pause is an item before its line, a
  flip-book's pictures are one animation keeping the first one's id, a
  black between scenes is gone into the next item's fade, and a line
  over a picture shown again from under a covering `show` shows that
  picture. Re-convert with `--previous` naming the folder you shipped,
  so every line, decision and route that matches keeps its id and
  readers' places, seen marks and translations stay with them; the
  summary lists the ids dropped. The lines in parts need no new
  conversion: the converter always kept their tags, and a 1.21.0 player
  reads them (CREATE.md, "Converting again for a new episode: keeping
  the ids").
- The extract demo, fixtures/renpy_demo, ends with a late night showing
  these: a `hide` of the yard with a dissolve, `show black` and a line
  as one black item whose fade out is the dissolve; the room held by a
  `pause 1.0` after its dissolve, moving on after 1.5 s, the line after
  it said over it; the hall clock drawn as `show`, `pause 0.1`, `hide`
  three times over the room, the tick at the second, as one animation
  that moves on by itself, the line after it over the room again; a
  line with `{w}`, `{w=1.0}` and `{nw}`, its German translation with its
  own tags; and a line written with a double space, shown with one
  (CREATE.md, "What the converter carries").

## 1.20.0 (2026-12-12)

New in the format and the player (every field optional):

- An `animation` or a `video` item may now set `layers`, as an image
  item does: sprites drawn over the playing frames or video, on every
  pass of a loop, every view of `segments`, the `poster` in skip mode
  and a held last frame (paused at its end, and its `lastFrame` where
  that still shows). Every rule of image layers holds: the item goes
  in once its first frame or poster and every layer have loaded,
  holding it back at most 2 s, its line and id with it; a `transition`
  brings in the whole stack; the stage clips the sprites; a language's
  `files` replace a layer by path. `b`'s capture and the bookmark cards
  show the sprites over the video's frame or poster. `kinetic validate`
  no longer refuses them; `kinetic check`'s media check requests their
  files, `kinetic report` counts them in its `layers` line and no longer
  lists their files as unreferenced, `kinetic export` names them, and
  `kinetic apps` composites them into the icon. A player older than
  1.20.0 shows the frames or the video alone (docs/content-format.md,
  "Layered pictures").
- A `video` or `animation` item may set `continues: true`: reached by
  reading on (Space, auto-forward, a pick entering a route) from an item
  showing the same file and range, or the same frames at the same pace,
  it plays the media on from where it is, with its own layers and
  lines, rather than from its start. The video keeps its element, so
  its frames never fall back to the poster and its sound plays on; an
  animation keeps its frame and clock, and the frame on screen does not
  sound its `frameSounds` again. Its passes or loops count from the one
  under way, so `holdLastFrame` and `loopCount` count from there. Its
  `transition` runs over a still of the video's frame. Reached any
  other way (the wheel, going back, a jump, a bookmark, the load), or
  from media not playing (a still, a counted video held at its end, a
  view of `segments`), it starts as before, and so does it on a player
  older than 1.20.0. `kinetic validate` refuses it on image and text
  items (docs/content-format.md, "Playing on"), and warns, as a new
  `continues` warning kind, where it can never apply: no item a reading
  enters it from shows the same media. Those items are the item before
  it; for a route's first item, a decision's `continueAt` item and the
  item past a pure choice, the decision's `after` item; and for those
  and a shared span's first item, every route and shared span end
  inside the decision's region, a nested decision's included.
- A `text` item may set `layers`: sprites drawn over whatever picture
  the reader's path shows at the line, in place of that picture's own
  layers, or over them with `keepLayers: true` (an empty list: the
  picture without its own, or as it is). The lines after it keep them
  until a picture item or another such line. A video or animation under
  them plays on when reading on reaches the line; a `transition` on
  such a line (allowed only there) brings in the picture and the
  sprites as one. The wheel, reload, `b`'s capture and the branch map's
  bookmark cards draw the same stack on the reader's path, and a
  language's `files` replace a sprite by path. `kinetic validate`
  checks them as an image's layers and refuses `keepLayers` or a
  `transition` on a text item without `layers`; `kinetic report` counts
  such lines in its `layers` line and uses their files, `kinetic
  export` names them, `kinetic check`'s media check requests them, and
  the testing library's `current()` gives the layers on screen as
  `layers`. A player older than 1.20.0 shows the line over the
  reader's picture without the sprites (docs/content-format.md,
  "Sprites over the reader's picture").
- An `image`, `animation` or `video` item, and any layer (a `text`
  item's sprites too), may set `motion`: how the picture moves while it
  shows, as Ren'Py's ATL moves it. Its `tracks` map `zoom`, `xzoom`,
  `yzoom`, `xalign`, `yalign`, `xoffset`, `yoffset`, `rotate`, `alpha`,
  `blur` and `color` (a 4x5 colour matrix) to a track: a `from` value
  and steps `{to, seconds, ease}` run side by side, a step with no `to`
  a pause, `repeat` a count or `true` for ever, and no steps a still
  value. `ease` is `linear`, Ren'Py's own `ease`, `easein` and
  `easeout`, or samples of a game's warper. `xalign` and `yalign` place
  the picture as Ren'Py's `align` does, in the stage for an item's
  picture and in its box for a layer. Its `leave` tracks play as the
  picture or layer goes (`on hide`), over the next picture, never
  delaying it. Consecutive items with the same picture and the same
  motion, read on, continue one clock, so a push-in grows over several
  lines; the wheel, going back, a jump, a bookmark or a reload start it
  again. Motion never delays text, navigation or auto-forward; the
  player plays place and opacity on the compositor, blur and colour per
  frame, and draws a moving picture clipped to the stage. Reduced motion
  shows a motion that ends at its end and a loop at its start, and the
  Esc screen and the branch map pause it; behind a first visit's help
  screen it waits to start until that closes. `b`'s capture paints the
  moment; a bookmark card without one shows the reduced-motion pose, as
  a converter's `<id>.thumb.jpg` and a video's poster should. `kinetic
  validate` checks the tracks (properties, ranges, easings, samples from
  0 to 1, pauses, repeats, leave tracks that end), `kinetic report`
  counts the items and layers with motion in a new `motion` section,
  and `kinetic export` comments each motion. A player older than 1.20.0
  shows the pictures still (docs/content-format.md, "Motion").
- An `image`, `animation` or `video` item with `motion`, and a layer
  with `motion`, may set `motionContinues: true`: reached by reading on,
  its motion goes on from the clock of the picture before rather than
  starting again, even where that showed another picture or another
  motion, as Ren'Py keeps a tag's transform running when a `show`
  changes only its picture (`show bg night` after `scene bg day at
  push`, an expression change of a swaying sprite). A layer takes the
  clock of the layer before with its picture and motion first, else of
  a moving layer before in its box, else of the first moving layer
  before not taken; a picture or layer whose clock goes on this way
  plays no `leave`. Reached any other way it starts as without it, and
  so does it on a player older than 1.20.0. `kinetic validate` refuses
  it without `motion` and on a `text` item (docs/content-format.md,
  "Motion").
- A motion track may set `loopFrom`, the index of the first step its
  `repeat` covers: the steps before it play once, a lead-in, then the
  rest repeat (a count or for ever), as Ren'Py's ATL runs a fade-in and
  then a block that sways and repeats. Reduced motion shows a track that
  repeats for ever at its loop's start, where the lead-in ends.
  `kinetic validate` refuses `loopFrom` without `repeat`, one naming no
  step, and a loop whose steps from it take no time; a player older
  than 1.20.0 shows the picture still, as for any motion
  (docs/content-format.md, "Motion").
- A layer may be animated: `frames` in place of `file`, timed as an
  animation item's (`fps` or `frameSeconds`, `frameDissolveSeconds`,
  `frameSounds`), looping for as long as it shows, or with `loopCount`
  playing that many times and holding its last frame. The frames play
  under reduced motion (their dissolves cut), go on where they are when
  read on to an item showing the same layer, and start again on any
  other arrival. A bookmark card shows the frame the layer rests on,
  `b`'s picture the frame on screen.
- A frame of an animation or an animated layer that a late timer passed
  over (a page busy for longer than a frame) still sounds its
  `frameSounds`, just before the frame shown, when that frame has none
  of its own and the one passed over began within the last second.
  1.19.0 dropped it, so a knock on a short frame could go missing on a
  loaded machine.
- A layer may hold `layers` of its own, each box from its top-left
  corner, with or without a picture of its own, at most 4 deep: the
  holding layer's motion moves and fades the layers inside it, each
  with its own motion within that, and `b`'s capture and the bookmark
  cards draw them. `kinetic validate` checks both (a layer needs
  `file`, `frames` or `layers`, never `file` with `frames`; frames need
  a pace; the frame fields only with `frames`), `kinetic check`'s media
  check requests every frame and inner layer, `kinetic report` counts
  the animated and holding layers in its `layers` line, `kinetic
  export` names them, `kinetic apps` draws their resting frames into
  the icon, and the testing library's `current()` lists them in
  `layers` (an animated layer's frame on screen, the layers inside a
  layer after its own picture) and gives them nested as `layerTree`
  (CREATE.md, "Testing your game"). A player older than 1.20.0 leaves
  out a layer without `file` and draws a holding layer's own `file`
  alone (docs/content-format.md, "Layered pictures").
- Any item, a `text` item's line among them, may set `shake`: the stage
  (the picture, its layers and a video, a transition under way too)
  shakes for `seconds` as the item comes in, while the band and the
  text boxes stay still, then stands in place. A wave of `amplitude`
  stage pixels on `axis` `x`, `y` or `both`, with a `period`: the
  `triangle` wave (the default) is Ren'Py's `hpunch` and `vpunch` shape
  exactly (`hpunch` is axis `x`, amplitude 15 of the game's pixels,
  0.275 seconds, period 0.1; `vpunch` the same on `y` with amplitude
  10), and the `random` wave draws an offset each period from a
  generator seeded by `seed`, as the Ren'Py cookbook's `Shake` does each
  frame. A `path` of offsets in place of the wave draws any Ren'Py
  `Move` shake, and `decay: "linear"` scales it down to nothing over
  its seconds. It plays reading on and on a jump (the branch map, a
  bookmark, `e`, `u`); the load (a reload, a resume), the wheel either
  way and a skip play none, as Ren'Py runs no transition after a
  rollback or a load, and the next item, a skip starting or the Esc
  screen or the branch map opening ends one under way. Reduced motion
  shows no shake.
  `b`'s capture and the bookmark cards are unshaken. `kinetic validate`
  checks it (one of `amplitude` and `path`; `axis`, `wave` and `seed`
  only with `amplitude`, `seed` only on a `random` wave). A player
  older than 1.20.0 shows no shake (docs/content-format.md, "Shakes").
- A `fade` may set `color` (`#rrggbb`), the colour it goes through in
  place of black, Ren'Py's `Fade(..., color=)`: a white flash is
  `{"kind": "fade", "out": 0.1, "hold": 0, "in": 0.5, "color":
  "#ffffff"}`. The colour covers the stage, not the bars beside it.
- New `transition` kinds, Ren'Py's other built-ins, each with `seconds`:
  `wipe` (uncovers the new picture from an edge), `slide` (moves it in
  over the old), `slideaway` (moves the old off it) and `push` (both
  move), each with a `direction` `left`, `right`, `up` or `down`; `iris`
  `in` or `out` (a rectangle closing to or opening from the stage's
  centre); and `zoom` `in`, `out` or `inout`, about an optional `origin`
  (default the bottom centre, Ren'Py's default placement). A moving
  picture is drawn only inside the stage. docs/content-format.md,
  "Transitions", maps each of Ren'Py's built-ins (`wiperight`,
  `slideawayup`, `pushleft`, `irisin`, `zoominout` and the rest) to its
  kind and times.
- `transition` may be an array of 1 to 16 transitions played one after
  another, the first from the picture before and each later one from
  the new picture to itself: two white fades in a row are a strobe.
- Mask and tile kinds, Ren'Py's `ImageDissolve`, `squares`, `blinds`
  and `Pixellate`: `imageDissolve` brings the new picture in through a
  `mask` picture's shades, white first (black first with `reverse`), an
  optional `ramp` (1 to 256, default 8) setting how soft the edge is;
  `squares` and `blinds` do the same through the player's own tiles, an
  optional `tile` (stage pixels, default 50) scaling them; and
  `pixellate` breaks the old picture into blocks doubling over `steps`
  and brings the new one back out of them. They are drawn on canvases
  over the stage, and cut in a browser without a canvas or the
  `plus-lighter` blend mode, or when an `imageDissolve`'s mask has not
  loaded when it starts. The mask is a file in the folder:
  `kinetic validate` checks it is there and a picture, `kinetic report`
  counts it as referenced, and `kinetic check`'s media check loads it.
  docs/content-format.md, "Transitions", maps the Ren'Py built-ins.
- Every rule of transitions holds for the new kinds: the line shows at
  once, only reading on runs one, a key ends it, and skip, the wheel,
  jumps, a reload and reduced motion cut; a shake under way moves it
  with the stage. A player from 1.20.0 on cuts for a kind it does not
  know. `kinetic validate` checks each kind's fields and an array's
  fades; `kinetic report` counts the new kinds and arrays as `other`
  transitions, and `kinetic export` names them (`wipe right 1 s`,
  `imageDissolve through media/m.png 1 s`, `pixellate 5 steps 1 s`,
  steps joined by `then`). A player older than 1.20.0 fades through black for
  a `fade` with a `color`, but stops drawing an item with a newer kind
  or an array (its line stays on the item before), so such a folder
  needs a 1.20.0 player (docs/content-format.md, "Transitions").
- The demo (https://sendub.github.io/kinetic/) shows them after Mei and
  Theo in the room: Theo over falling snow, a video; a slow push into a
  street over three lines; a line that shakes the scene; and a wipe, an
  iris, a sweep through a mask and a pixellate.

New in the converter (re-convert to take them up; a folder made by an
older converter is unchanged):

- A sprite that is an ATL frame list (a blink, a flickering sign) is an
  animated layer at its place, where 1.19.0 left it out as `animated
  sprite`; a `layeredimage` layer that is one plays too, where it
  showed its first frame. Its frames ship whole in one box; frames of
  different sizes leave the sprite out, reported as `placement`. A
  frame list of solid colours, a translucent one among them, shown over
  a picture is an animated layer filling the stage, each frame a still
  of its colour with its alpha, where 1.19.0 kept the picture without
  it. An animated GIF, WebP or PNG sprite is a layer of the file as it
  is, which the browser plays. Its frames' sounds are the layer's
  `frameSounds` (below).
- An ATL `function` at a frame of a frame list that plays one fixed
  sound is that frame's `frameSounds` on an animated layer too, where
  1.19.0 played it only on an animation item, its audio shipped as any
  one-shot's. Besides a store function's name, the converter now reads
  a function given constant arguments: `renpy.partial(f, ...)`,
  `functools.partial(f, ...)`, `renpy.curry(f)(...)`, or `g(...)` after
  `g = renpy.curry(f)`, with an `if` on those arguments picking the
  branch, and a file, channel, `fadein` or `relative_volume` passed in
  as one (a shared play-or-stop helper called with `action="play"`, for
  instance). A function that returns a number (Ren'Py then calls it
  every frame and the frame list waits), does anything else, or plays
  with a fade-in, another volume or off the sound and audio channels
  stays dropped, now reported with the statement or argument that
  stops it (docs/extracting.md, "ATL frame lists").
- An `image x:` frame list whose frames sit in a `block:` (closed by
  `repeat`, `repeat N` or nothing) is an animation, or an animated
  layer over a picture, with its frame sounds, where 1.19.0 showed its
  first picture still, reported as not a frame list. A `block:` among
  other frames runs once, N times or for ever as its `repeat` says;
  what follows a loop for ever never runs, and frames shown once
  before one are left out (the animation loops all its frames), each
  reported (docs/extracting.md, "ATL frame lists").
- An `image x:` block made of `contains:` blocks, each a picture with
  motion or a frame list, is a layer the screen's size holding a layer
  for each, each placed from the box's corner and moving as its block
  says (two copies of a sky scrolling side by side), the group placed
  and moved as a sprite. 1.19.0 showed the block's first picture still.
  A block the converter cannot read keeps that, reported
  (docs/extracting.md, "Sprites and layered images").

- A `show` of a sprite, a change of one or a `hide` of one at a join
  whose routes left different pictures is drawn over each reader's own
  picture, as Ren'Py draws it: the line is a `text` item with `layers`
  (above). It used to be a generated black with the sprite as its only
  layer for every reader, and a `hide` there was reported `hide not
  applied`. Where every route then shows the same, the picture is known
  again and the statement is an image item as before. Where the routes'
  sprites differ in a way one item cannot show, the line is drawn over
  each route's own sprites and reported (`sprites at a join of
  different pictures not shown exactly`). The `sprites:` summary line
  adds `; K over the picture each route left`, and the ledger's
  `sprites` an `overLines` count (docs/extracting.md, "Sprites and
  layered images").
- A say statement's image attributes at such a join (`e happy "..."`,
  with Eve shown on the routes) change Eve on each route's own picture,
  as Ren'Py does, where they used to be ignored with only a ledger
  note: an image item where every route then shows the same, else a
  `text` item with `layers`. Temporary attributes (`e @ happy "..."`)
  go back after their line on each route the same way. Where one item
  cannot show the change, the attributes are still not applied, now
  reported (`image attributes at a join of different pictures not
  applied`): Eve shown on some of the routes only, the other sprites
  differing by route in a way that would drop one or draw Eve twice, or
  attributes that would change the scene's own picture differently by
  route (docs/extracting.md, "Sprites and layered images").
- A route that ends on a line with temporary image attributes (`e @
  happy "..."`) has them taken back at the join on every route, as
  Ren'Py does, where only the last route's were: the way back of an
  earlier route was dropped as the next route started, so the join's
  line kept Eve happy for a reader through it. The same goes for a
  route going on to a shared span, whose first line now shows each way
  in's picture. That line is an image item where every route then
  shows the same picture, else a `text` item with `layers`; where one
  item cannot show it (Eve on that route only, or attributes that
  changed the scene's own picture), it stays a line over each reader's
  picture, now reported (`temporary image attributes at a route's end
  not shown at a join of different pictures`; docs/extracting.md,
  "The walk follows labels").
- The last route's own way back counts the same at a join of different
  pictures: where X stays in the room with Eve and Y goes to the hall
  with Eve, ending on `e @ happy "Y."`, the join's line was an image
  of the hall with Eve for every reader, so a reader through X saw the
  hall. It is now a `text` item drawing Eve over each reader's own
  picture; a withdrawn decision's routes, read in a row, still show the
  hall there. Where one item cannot show each route's own, the line
  keeps the last route's picture as before, now reported.

- `kinetic extract` reports every transform it does not apply to the
  scene's picture, which it used to drop with no word: the `at` list of
  a `scene x at t`, of a `show` of the scene's own tag or of a picture
  covering the scene, and a `scene x:` or `show x:` ATL block, on a
  picture, video, animation or solid colour. Each such statement gets a
  `transform not applied (KIND)` report line, and the summary's new
  `transforms:` line and the ledger's new `transforms` count them by
  kind: `timed ATL` (a parallel block whose tracks clash), `property`
  (`crop`), `unread` (a Python function, a computed value or argument),
  `warper` (a game's warper that is not arithmetic), `contains` and
  `function`. Since motion from ATL (next)
  most transforms are drawn, so these are what remains. A transform
  that draws the picture where it stands (`at truecenter` on a picture
  the screen's size) needs no motion and is not reported. A sprite's
  `show x:` block the converter cannot read is counted with the
  sprites, `timed ATL` when its timing is what it cannot read
  (docs/extracting.md, "Transforms on the scene's picture").
- `kinetic extract` turns timed ATL into `motion` (above), on the
  scene's picture (an image, video or animation item) and on sprites
  (layers): a timed `at` transform, a `scene x:` or `show x:` block,
  and an `image x:` block showing one picture with motion around it.
  It reads steps with Ren'Py's warpers (its extra ones sampled), `pause`,
  `parallel` blocks as tracks side by side, `repeat` (a count or for
  ever, after a lead-in too: statements, then a `block:` ending `repeat`,
  become `loopFrom`, each `parallel` block's loop after its own lead-in;
  a loop for ever ends the motion, as in Ren'Py, the statements after
  it never running and named in the item's ledger notes, where such a
  transform used to be reported `timed ATL` and shown still; in a
  `parallel` block only that block ends),
  `choice` (its first branch, noted), `on show` and `on appear`
  as the motion and `on hide` as its `leave`, transform arguments given
  as constants, a game's `@renpy.atl_warper` whose body is arithmetic
  (sampled), the properties `zoom`, `xzoom`, `yzoom`, `xalign`,
  `yalign`, `align`, `xpos`, `ypos`, `pos` with their anchors,
  `xoffset`, `yoffset`, `rotate`, `alpha` and `blur`, and `matrixcolor`
  from products of Ren'Py's named matrices, computed as Ren'Py does. A
  push-in, a pan across a wide picture, a Ken Burns drift, a sway, a
  fade-in with an `on hide` fade-out, a tint over time and a flash all
  play as in Ren'Py. Static transforms are motion too: `zoom 1.5`,
  `alpha 0.5` on a picture or a sprite, a one-frame image block's
  properties. A solid colour shown over the picture with alpha or
  motion (`show black: alpha 0.5`, a translucent `"#00000080"`, a white
  flash) is now a generated still of the colour as a layer with an
  `alpha` track, where its lines used to be kept over the picture,
  reported `translucent`; a `scene` of a colour with timed alpha fades
  in over black. A tag shown again with no transform keeps its motion,
  as Ren'Py keeps its transform. A sprite with motion has its layer's
  box where the motion rests (where it ends, or where a loop for ever
  starts, after its lead-in). The summary's new `motion:` line and the ledger's new
  `motion` count the statements read as motion by construct and the
  items and layers with motion; each item's ledger notes describe its
  motion. What the converter cannot read is reported as before, the
  picture shown still, and the kind `position or zoom` is gone
  (docs/extracting.md, "Motion from ATL").
- A `show` of a tag on screen with no `at` or block keeps the tag's
  motion on the picture it shows, as Ren'Py keeps the transform
  running, and so do a say statement's image attributes, on the scene's
  picture as on a sprite: the same picture keeps the same `motion` and
  its clock; another picture (`show bg night`, `show eve sad`, `e sad
  "..."` and the way back from `e @ sad "..."`) gets the same motion,
  drawn at its own size, with `motionContinues` (above), so the push-in
  or sway goes on from where it was. The same transform given again
  (`show bg night at push` under `push`) goes on too, as Ren'Py's new
  transform takes the running one's state; another one (`show bg at
  other`) replaces the motion, and a `scene` starts it again. A picture
  no item showed (replaced before its line) passes on no clock
  (docs/extracting.md, "Motion from ATL").
- A sprite over a video or an animation is now a layer of that item,
  as over a still picture, where 1.19.0 left it out (`sprite not drawn
  (over a video)`, `(over an animation)`, two report kinds now gone)
  and did not ship its file: a full-stage picture with transparent
  areas over a looping `Movie` image, a character over a video `scene`,
  a sprite over an ATL frame list. Placement, trimming, `kinetic media
  rebuild`, the ledger's `layers` and the `sprites:` counts are as for
  a still. A sprite shown with the video or animation, before its
  first line, plays with it; one shown after its lines makes a new
  item, a looping video or animation that plays on from where it is
  (`continues`, above; an expression change, a `hide` and a say
  statement's image attributes included), and one that holds its last
  frame (`Movie(..., loop=False)`) an image item of
  that held frame with the sprites over it. A video or animation shown
  in the scene's own tag's place keeps the sprites, as a picture does.
  Posters and `lastFrame` stills stay the video's own frames: the
  player draws the layers over them, and `kinetic media posters` passes
  as before. A sprite whose placement the converter cannot read is
  still left out, reported (docs/extracting.md, "Sprites and layered
  images").
- A say statement's image attributes that change the scene's own
  picture (`e happy "..."` where `e`'s tag drew the scene) keep the
  sprites over it, as Ren'Py does; they used to drop them, over a still
  as over a video. When the changed picture shows the same looping
  video or animation, it plays on (`continues`).
- A `play movie` after `show x as t` of a `Movie` with no file takes the
  tag `t`, as Ren'Py does, not the image name's: the video replaces the
  picture of tag `t` under its sprites, and a later `show t ...`
  replaces the video.
- A route's first item that repeats the looping video or animation on
  screen at the menu (because an earlier route changed the picture) now
  plays it on at the pick (`continues`), where it used to start again;
  Ren'Py plays it on through the menu.
- A shared span's first item that repeats the looping video or
  animation plays it on (`continues`) when every route and span going
  on to the span, a nested decision's routes included, left that media
  on screen.
- A shared span starts on the picture each reader's way in left. Where
  the routes and spans going on to it left different pictures, its
  first line is a `text` item, so the player shows each reader the
  picture their own route left, as Ren'Py does. Outside cross-linked
  menus only the span's own decision's routes used to count: a route of
  a nested decision that showed another picture before going on to the
  span saw the picture where the converter first read the span (a
  wrong character's pose, say). Where every way in left one picture the
  span's first item still repeats it.
- Say attributes go to the tag a picture was shown as, as Ren'Py's do:
  after `scene bg room as place` or `show eve happy as twin`, a speaker
  of `place` or `twin` changes that picture or sprite, picking an image
  of that tag with the shown attributes kept, and a speaker of `bg` or
  `eve` changes nothing. The scene's picture used to go by its image
  name's first word, and a layered image shown as another tag by its
  own. A `show twin ...` keeps the attributes shown under `twin` too.
- A `hide` of the scene's own tag takes the scene's picture away, as
  Ren'Py does. The converter used to skip it as `hide skipped (visual
  unchanged)`, so the hidden picture stayed: `hide bg` then `show note`
  (an opaque picture smaller than the stage) drew the note over `bg`,
  where Ren'Py draws it on black. Now the sprites still shown, and any
  shown next, stand on black, and a line read after the `hide` is said
  over black; a `scene` or a picture replacing the scene's picture
  before any line leaves no black item, and `hide bg with dissolve`
  dissolves to black. A hidden video or animation stops, nothing
  playing on from it. At a join whose routes left different pictures,
  a `hide` that leaves each of them the same picture applies, and one
  that would change them differently is reported as `hide not
  applied`. A hide of a tag not shown is still reported as skipped
  (docs/extracting.md, "Sprites and layered images").
- A translation's own picture of a sprite now ships, as a scene
  picture's does: a sprite's, a `layeredimage` part's or any other
  layer's picture (over a still, a video, an animation or a line) that
  a language replaces under `game/tl/<language>/` ships under
  `lang/<tag>/media/` and is named in that language file's `files`, so
  readers of the translation see their own letter or sign, where 1.19.0
  showed them the base language's. The player draws the copy in the
  layer's box, so a sprite picture and its copies are trimmed to one
  box holding the visible pixels of all of them (a copy of another size
  is cut to that box scaled to its size); a sprite with a copy reaching
  past its own visible pixels ships with that wider margin.
  The summary's and the ledger's per-language picture counts include
  them, `kinetic check --lang` checks them, and `kinetic media rebuild`
  makes them again (docs/extracting.md, "Translations").
- Ren'Py's built-in transitions are kept, where 1.19.0 cut all but
  dissolves and fades: the wipes, slides, slideaways and irises
  (`CropMove`), the pushes (`PushMove`), `pixellate`, `squares`,
  `blinds` and `ImageDissolve` (its mask picture shipped under `media/`
  like any other) become their `transition` kinds with Ren'Py's times;
  `Fade(..., color=)` keeps its colour; `zoomin`, `zoomout` and
  `zoominout` are a `zoom` on a new scene of another tag and a sprite's
  zoom as it enters or leaves; and `ComposeTransition` and
  `MultipleTransition` split into a shake and a chain of fades (a white
  flash with a punch, a strobe). A fade or a chain after no picture
  change still dips the screen, as in Ren'Py: the picture on screen is
  shown again with it for the next line.
- `hpunch`, `vpunch`, a `Move` shake and the cookbook `Shake(...)` with
  literal numbers become a `shake` on the item they land on, a line
  with no picture change included (`"Ouch!" with vpunch`, or `with
  hpunch` before a line), in the stage's pixels.
- The move transitions (`move`, `moveinright`, `moveoutleft`, `ease`,
  `easeinbottom` and the rest, `MoveTransition(...)`) move the sprites
  as layer `motion`: a sprite shown somewhere else slides from its old
  place, one that enters comes in from the stage's edge, and one that
  leaves goes out to it as its layer's `leave`; with no sprite to move
  it is counted and reported.
- `{"master": X}` is read as X, run at the next line as Ren'Py runs it,
  the other layers' entries reported; `$ renpy.transition(X)` too, and
  `$ renpy.with_statement(X)` is `with X`, and so are the same calls
  standing alone at a `python:` block's top level, in the block's order
  (one inside the block's control flow or an expression, or in a
  `python hide:` block, is reported); a say statement's own
  `with` (`e "Hi." with dissolve`) is read. `Pause(t)` is a hold, as a
  `pause` is, no longer a cut. A game's own transitions (shaders,
  `Ripple`) stay cuts, counted by name. The summary's `transitions:`
  line and the ledger's `transitions` count the kept kinds (an array as
  `chain`), the shakes, the `Pause` holds and the move transitions;
  `kinetic report` has a `shakes` section and a `Shakes:` line, and
  `kinetic export` names each shake (`<!-- shake: y 10 px over 0.275
  s, period 0.1 s -->`) (docs/extracting.md, "Colours and
  transitions").
- A sprite change that a new picture covers before anything waits is
  no longer an item of its own. `hide eve` then `scene bg room with
  dissolve` gave an item with no line showing the scene without Eve, a
  stop Ren'Py does not have: the `scene` replaces the whole stage at
  once. A sprite shown, moved or hidden, or the scene's own tag hidden,
  since the last line, with no `pause`, `$ renpy.pause(...)`, `with`,
  menu or `call screen` (or `$ renpy.call_screen(...)`) after it, is
  now drawn with the next `scene` (or `show` of the scene's picture),
  as Ren'Py draws both changes at once, a route's first change
  included. Where something waits between them the item
  stays, as before; so does a new picture of the scene replaced before
  a line. A route's last change goes too when its join (or the shared
  span it goes on to) opens on a `scene`: the route ends on its last
  line's item; a route with no line of its own keeps its choice's text
  as its item. `$
  renpy.pause(...)` now counts as a `pause` everywhere: a picture shown
  just before it is an item, as before a `pause` (docs/extracting.md,
  "Sprites and layered images").
- The extract demo, fixtures/renpy_demo, ends with a film night showing
  these: sprites over a looping `Movie`, the second playing it on, a
  `hide` of the scene's tag leaving a note on black (a German note in
  the German translation), a push-in over three lines, a Ken Burns
  loop, a white `Fade`, a `vpunch` on a line, a firefly sprite ticking
  in a corner, and a line for each other built-in transition kind
  (CREATE.md, "Converting, checking and playing one game").

## 1.19.0 (2026-12-09)

New in the format and the player (every field optional):

- A route going back to an earlier choice (`returnTo`) now counts as
  content unless it carries the new `filler: true`. Play all routes
  takes a route going back with content once in each run through the
  choice it goes back to, first at its own choice; going back leaves
  the route that led into that choice unplayed in the run, so the
  countdown comes back through it and plays the choice's other routes
  ("Choose again", then the door again to "Go on"), and the walk cannot
  loop. `u` and the end card count its items. A filler route (one
  holding only its choice's own text) is left out as 1.18.0 left out
  every route going back: Play all routes never takes it, and `u` and
  the end card leave it alone. With Play all routes off nothing changes
  for the reader: "Go on" at a confirmation goes on. `filler` is allowed
  only on a route with `returnTo` (rule 37), and `kinetic validate`
  warns (a new `filler` kind) when a filler route holds more than one
  item. The branch map's tooltip says "filler" for one; `kinetic
  routes`, `export` and `report` add "(filler)" (JSON `filler`, a DOT
  edge labelled "back, filler"). The validator's never-shown warning
  leaves out filler routes only, so a route going back with content
  that Play all routes cannot reach is reported, and `kinetic check`
  visits every route going back its walk did not show (below). **A folder made for 1.18.0 has no `filler` marks, so every
  route going back in it now counts as content** (Play all reads its
  "Choose again" lines, and `u` and the end card count them) until the
  game is converted again with a converter that marks filler; a player
  older than 1.19.0 ignores the mark (docs/content-format.md,
  "Branches").
- Layered pictures: an image item's new `layers`, a list of `{file, x,
  y, width, height}`, draws pictures over its `file` in order, each
  scaled to its box in the manifest's `width` x `height` coordinates,
  so a scene ships once and each character standing in it once. The
  stage (the manifest's size, fitted to the screen as a picture is)
  keeps the layers in place at any window size and clips what reaches
  past its edge. A layered item goes in, its line with it, only once
  its picture and every layer have loaded (the screen before stays
  meanwhile, for at most 2 seconds), and the player loads the next
  items' layers ahead; a layer that fails to load is left out. While
  it loads the stage is `aria-busy`, which `kinetic check` and
  `openGame`'s `current()` wait out. A transition brings in the whole
  stack, so a dissolve between two scenes that differ in one character
  shows only that character changing. `b`'s thumbnail and a bookmark
  card's picture show the stack, and a language's `files` replaces a
  layer's picture by path. A video or animation takes no `layers`;
  `kinetic validate` checks each layer (rule 38) and its file,
  `kinetic report` counts layer files as used, `kinetic export` names
  them (`, layers A, B`), `kinetic check`'s media check loads them, and
  `kinetic upgrade --to` links them as named media. A player older
  than 1.19.0 shows `file` alone (docs/content-format.md, "Layered
  pictures").
- Text boxes: a manifest's new `boxes` names areas of the stage where a
  line is drawn in place of the usual band, and a line's new `box`
  names one, so a game's phone chat keeps its look: the phone is a layer
  of the picture, and its lines sit in the phone's screen in the game's
  own message bubbles. A box gives its area in stage coordinates, its
  text's size (in stage pixels, scaled with the stage) and colours, its
  alignment, whether names show, whether earlier lines stay
  (`history`) and how many at most (`maxLines`), the room from its
  edges to its lines (`padding`), a shade over its area or the whole
  stage (`shade`, `shadeArea`), whether its run passes over lines in
  the band (`throughBand`: the box hidden while one shows, its earlier
  lines back at its next line), and a bubble picture
  per side, drawn nine-slice as
  Ren'Py's `Frame` (its corners keep their size, its edges and middle
  stretch), with padding and a text colour. A line's `side` (`in`, the
  default, or `out`) picks the bubble, at the box's left or right, and
  `boxClear: true` starts a new run. A run is the box's lines on the
  reader's own path, newest at the bottom, the oldest leaving off the
  top as space runs out; the wheel, jumps and a reload show it as it
  was at that line, and a run across a choice holds only the route
  read. To everything else (skip, auto-forward, saves, bookmarks,
  translations, spoken lines) the lines are plain lines; the text is
  the reader's system font and its tags are read as in the band.
  `kinetic validate` checks boxes and lines (rule 39) and bubble files,
  `kinetic report` counts bubble files as used, `kinetic upgrade --to`
  links them, a language's `files` replaces them, `kinetic export`
  writes a boxed line as `[phone, out] Ben: text`, and `kinetic check`
  judges a boxed line's overflow against its box. A player older than
  1.19.0 shows those lines in the band (docs/content-format.md, "Text
  boxes").
- The demo (https://sendub.github.io/kinetic/) shows both after its
  fade: Mei and Theo standing in a room as layers over its picture, then
  a chat on a phone, the phone a layer and the lines in its screen in
  grey bubbles on the left and a blue one on the right, ended by a line
  back in the usual band.

New in the converter (re-convert to take them up; a folder made by an
older converter is unchanged):

- `kinetic extract` converts a "which path to follow first" menu whose
  join opens with statements that show nothing before its first line,
  picture or video: a sound or music, a `stop`, a `hide`, a bare
  `with`, a `pause` or a `$` line. The menu becomes the pure choice as
  usual, and those sounds play on the join's first item. Before, such a
  menu was a near miss, `the join shows no line, picture or video`; a
  join reaching a `jump`, `call`, menu, `if` or `return` before anything
  shown still is (docs/extracting.md, "Which path to follow first").
- `kinetic extract` converts a "which path to follow first" menu whose
  join opens with a decision: an `if` chain following an earlier menu's
  pick (its arms only jumping, as such chains often do), or a menu,
  each way leading to a line, a picture or a video, perhaps past a
  sound. The pure choice closes onto the line the converter already
  writes before a decision straight after another decision's join
  (`Your earlier choice decides what follows.`, or the menu's caption),
  and the join's decision hangs off it and plays as any decision does:
  a following decision takes the earlier pick's route. No format
  change. Before, such a menu was a near miss, `the join shows no line,
  picture or video`; a join decision with a way that returns or goes on
  to another fork before anything shown is a near miss with the new
  condition `a way of the join's decision shows no line, picture or
  video`.
- `kinetic extract` marks a route going back `filler: true` when its
  choice's block shows nothing before its jump, so its only line is the
  choice's own text: Play all routes never takes it, as 1.18.0 left out
  every route going back. A route going back whose block shows a line,
  a picture or a video before its jump has no mark: Play all routes
  plays it, and `u` and the end card count it. This holds for nested
  menus going back to a menu and to a screen choice; `--previous` and
  `kinetic ids match --out` keep the mark (docs/extracting.md,
  "Choices that go back").
- `kinetic extract` draws sprites as layers: a `show` of a character
  (any tag not the scene's) over a scene becomes a layer of each item
  while it shows, and the scene's picture stays the item's `file`, so
  the scene ships once and each sprite once, trimmed to its visible
  pixels. Several sprites stack; `show` of a tag again replaces its
  layer in place, `hide` removes it, `scene` clears them all, and say
  attributes (`e happy "..."`, `e @ sad "..."`) change the speaker's
  sprite. Placement follows Ren'Py: the built-in positions (`left`,
  `right`, `center`, `truecenter`, `topleft`, `topright`, `top`,
  `offscreenleft`, `offscreenright`, `default`), literal `xpos`,
  `ypos`, `xanchor`, `yanchor`, `xalign`, `yalign`, `align`, `pos`,
  `anchor`, `xcenter`, `ycenter`, `zoom`, `xzoom`, `yzoom` and offsets
  in an `at` transform (`transform name:` blocks, `Transform(...)`, a
  transform with literal arguments) or a `show x:` block with no
  timing, an int as pixels and a float as a fraction; `behind` and
  `zorder` order the layers. A `layeredimage` draws the layers its
  attributes choose (`always`, groups with `default`, `auto` and
  `multiple`, `if_any`/`if_all`/`if_not`, conditions on values the
  converter knows). A sprite it cannot draw (timed ATL, a computed
  position, an animated sprite, one over a video, one on another
  layer) is left out and reported, counted by kind on a new `sprites:`
  summary line and in the ledger's `sprites`. Before, a `show` of a
  sprite replaced the whole picture with the sprite's own. An opaque
  picture covering the scene still replaces it as before
  (docs/extracting.md, "Sprites and layered images").
- `kinetic extract` puts Ren'Py's NVL mode and `show text` in text
  boxes. A line by an NVL-mode Character (`kind=nvl`, `NVLCharacter`,
  `nvl_narrator`, narration after `define narrator = nvl_narrator`)
  goes into a built-in `nvl` box: the whole stage darkened, its text
  set in from the edges as Ren'Py's default NVL window sets it, the
  page's earlier lines kept above, filling from the top; `nvl clear`
  (or `$ nvl_clear()`) starts a new page, and an ADV line between them
  shows in the band with the page hidden, the page coming back with
  its earlier lines at the next NVL line, as in Ren'Py. A literal
  `config.nvl_list_length` is the box's `maxLines`. `show text "..."`
  is a line of its own in a built-in `text` box, centred and a little
  larger than a line in the band, whatever its `at` clause; a
  language's `strings` block translates it. Each box is in the manifest
  only when a line uses it; a new `text boxes:` summary line and the
  ledger's `textBoxes` count the lines. Before, NVL lines were ordinary
  lines, `nvl clear` was reported, and `show text` was a picture that
  resolved nowhere, its words lost (docs/extracting.md, "NVL mode and
  show text").
- `kinetic extract --statement-hook MODULE:FUNC` converts a game's own
  statements (`renpy.register_statement`, often a phone chat). The
  function, loaded as a `--decoder` hook is, gets each such statement's
  name, the rest of its line, its block, where it stands and, for a
  copy in a `tl/` dialogue block, the language; it returns lines (a
  Character or a name as written, a text box, the bubble's side, a new
  run), pictures shown or hidden through the converter's sprite
  reading, sounds and box clears, or `None` to leave the statement
  reported. A bad return or an exception is reported with the
  statement and the run goes on. The module's `BOXES` describes the
  game's chat screen as text boxes, its bubble pictures shipped as
  media, untrimmed; a box named `nvl` replaces the built-in one. A
  translated copy's lines translate the lines the hook made of the
  script's statement. A statement registered `translatable=True` now
  joins the identifier of the say statement after it, as Ren'Py's
  does, and no longer reads as a line in that line's dialogue block, so
  that line's translation matches with or without a hook. The summary
  and the ledger's new `statementHook` count the statements converted
  and those left reported, and the ledger records the hook and its
  file's sha256. Before, every such statement was reported and
  dropped (docs/extracting.md, "Creator-defined statements: the
  statement hook"; CREATE.md, "A game's own statements: the statement
  hook").
- Translation identifiers follow Ren'Py's rule for a game's own
  statements, checked against Ren'Py's source from 6.99 to 8.5: a
  statement registered with `post_execute` or `post_label` ends its
  dialogue block, one registered `init=True` is a block of its own, the
  say statements in a `block="script"` statement's block get identifiers
  too, and a game that registers its own say statement (the empty name)
  `translatable=True` has its say lines grouped into one block until
  another statement, each hashed as written, the block translating them
  line for line (a new `uneven` count in the ledger's language stats for
  a block that does not), and the group's auto-voice file played for
  each. The Python in an `init python:` block no longer counts towards
  identifiers. A monologue paragraph that is exactly `{clear}` is
  Ren'Py's `nvl clear`, as its parser makes it: no line shown, the next
  NVL line starting a new page, and no identifier of its own, so the
  lines after it keep Ren'Py's identifiers; before, it was a line of
  its own text, hashed. Re-convert a game with translations or
  auto-voice files to take them up (docs/extracting.md,
  "Translations").
- A game's custom text tags (made by its `config.custom_text_tags`) are
  mapped by the statement hook module's new `TEXT_TAGS`: each tag by
  name to a Kinetic tag to write instead (`"shout": "b"`, `"red":
  "color=#ff0000"`, `"big": "size"` keeping `{big=40}`'s value), `None`
  to leave the tag out and keep its text, or `"drop"` to leave it out
  with its text (a self-closing tag alone). It applies to every line,
  prompt, choice label and translation the converter writes, a
  translation's `from` following its base; a bad table is a usage error
  (exit 2). A tag the table does not name is kept as before (the player
  leaves it out and shows its text) and now counted by name in texts:
  the summary's `custom text tags kept as written` line and the
  ledger's new `customTextTags`, which also counts what each entry
  changed (docs/extracting.md, "Custom text tags").
- Speakers that are Characters built by the game's own Python show
  their names and colours, where before the speaker kept its name as
  written (`d.t`, `ann`, `cast["a"]`): an object of a subclass of
  `ADVCharacter` (`define d = Voiced("Dan", color=...)`, its
  `__init__` passing the name on to ADVCharacter's), and a property or
  an attribute its `__init__` sets to a Character (`@property def t`
  returning `Character("Tess")` or `Character(self.name + " (thinking)",
  kind=self)`, which takes the object's colours); a property of any
  class the converter reads objects of; a Character a game's function
  returns, made at init or along the story (`$ bo = person("Bo")`); a
  dict of Characters, said with directly (`cast["a"] "Hi."`, which
  Ren'Py evaluates) or copied out (`$ b = cast["b"]`); and an object's
  Character whose name is in `__()`, translated by the game's
  `strings` as a define's name is. A dict of Characters filled key by
  key at init is read too (`chars = {}` then `chars["a"] =
  Character("Ann")` in `init python`, `$ chars["b"] = ...` in an
  `init:` block, `chars.update({...})`). Such a speaker that is an
  NVL-mode Character puts its lines in the `nvl` box: an object of a
  subclass of `NVLCharacter`, an `NVLCharacter` or a Character made
  `kind=nvl` held in a dict or made by a function. A name the converter
  cannot work out stays as written, noted (`speaker expression
  'cast[k]': ...` for an expression), its brackets no longer filled as
  fields. Re-convert to take them up (docs/extracting.md, "Dotted
  speakers", "NVL mode and show text").
- The extract demo, fixtures/renpy_demo, has an evening with each of
  these shapes: joins opening with a sound and with a menu, a route
  going back with a line of its own beside filler ones, sprites and a
  `layeredimage`, an NVL page and a `show text` caption, and a phone
  chat in a statement of its own with the statement hook that converts
  it, `fixtures/renpy_demo/chat_hook.py`, whose `TEXT_TAGS` maps the
  demo's `{whisper}` tag (CREATE.md, "Converting a Ren'Py project").

New in the tools:

- `kinetic apps` draws a layered first picture's layers over it for
  the app icon, as the player shows it. `kinetic report` adds a
  `Layered pictures: N items with L layers (F files)` line under the
  transitions (JSON `layers`).
- `kinetic report` counts the unknown text tags by name, a game's
  custom tags kept as written or a typo, with the texts holding each:
  `Unknown text tags by name: N` and `  {shake}: 12 texts` lines under
  the text tag problems (JSON `unknownTextTags`, the most first).
- `kinetic check` covers every route going back to an earlier choice,
  filler or not, so a check proves every line can be shown. After the
  walk it visits each such route the walk did not show, once: it opens
  the game again at the route's choice (as `--start-at` does), picks
  the route and steps through its items, which then count as shown
  (`visited N of N items`, `never shown`, an `--until` span) and have
  their lines and media checked as the walk's. Each visit prints `visit
  N of T: route ...` and `  visit N.S:` lines, the summary says
  `go-back routes: N visited after the walk`, and a route a visit cannot
  show is reported (`go-back route R of choice D not shown: ...`) and
  exits 3. Before, filler routes' items were left out of the never-shown
  total and the span. With `--trace`, each visit starts with a record of
  check-game's own (`"kind": "visit"`, no `n`) and its records follow,
  `n` from 0 again. Visits follow a walk that reached the end, its
  `--until` (the routes inside the span) or its `--steps`, from the
  opening or `--start-at`, for the routes whose choice the walk reached.
  The testing library's game gains `openAt(id)`, which reopens the game
  at an item (CREATE.md, "Routes that go back").
- `kinetic check` on WebKit tries a key press or a read of the screen
  once more when the hidden driver times out on it (30 s, a page stalled
  on a busy Mac), and says so on stderr. A key is sent again only if the
  page never received it, so a press that lands late is not a second
  step. A second timeout ends the walk, exit 1, with `the walk stopped:
  WebKit driver timed out twice at item <id> (step N); resume with
  --start-at <id>` and below it the `kinetic check` command that resumes
  there (your options, the steps left, a `--trace` file of its own).
  Before, the walk failed with `WebKit driver: key timed out` and no
  way on. A read of the `--trace` records is tried once more too, and
  each read now leaves the records in the page until the next read has
  them, so one that timed out but ran late in the page loses none:
  before, it emptied the page's records unseen and left a gap in `n`
  that only the player's own drops should make. With `--trace`, the
  file keeps the records read before, and when the last read fails the
  summary's trace line ends `; partial: the records after step S were
  not read (...)` in place of printing no trace line. A media check
  that fails says so, `check-game: media check: <why>`, where a driver
  timeout used to print a bare `WebKit driver: eval timed out`. The
  testing library's `press`, `spaceUntil`, `pickRoute`, `current()`
  and `trace()` retry the same way on WebKit; a second timeout throws
  an error whose `driverTimeout` is true (CREATE.md, "When the WebKit
  driver stops answering").
- docs/extracting.md, "When NEW renames every id", now says what
  `kinetic ids match` does with a folder whose build names every id its
  own way: it matches by content and story order, never by id, so the
  same story in the same order matches whole; what it cannot match (an
  item whose type or speaker changed, words changed where the number of
  items changed too); and how the matched, new and dropped counts read.
- Moved content keeps its ids, in `kinetic extract --previous` and
  `kinetic ids match` alike. Items still match in story order first;
  then each item left over on both sides whose type, speaker, text and
  picture occur once among OLD's leftovers and once among NEW's is
  matched too, so a scene moved elsewhere, or parts assembled in
  another order, keep OLD's ids, and their decisions, routes, spans and
  chapters match through them as before. A moved line whose words
  repeat (a "Yes." said twice) stays new. The summary counts them
  (`items 9120 matched (12 moved), ...`) and the build ledger's
  `previousIds.items` gains `moved` beside `reworded`. Before, a moved
  stretch's items were new and their OLD ids dropped.

## 1.18.0 (2026-12-08)

New in the format and the player (every field optional):

- A chapter is now simply your bookmark: its `start` may be any item,
  inside a route or a shared span as well as on the main line, labels
  may repeat (one "Chapter 3" per route, for an episode that opens
  after a choice), and the chapters may be listed in any order (one
  chapter per item). `kinetic validate` no longer refuses a start off
  the main line or out of order. The branch map draws each heading on
  the line its item is on. A reader can click a chapter once they have
  seen its first line or the line Space shows it after, so a chapter
  you add after the end of a game a reader finished is open to them at
  once; with Spoilers on every chapter can be clicked, and a click
  inside a route opens that route as if picked, its decision (and any
  around it) shown reached on the branch map from then on, and `u` goes
  on into that decision's other routes. The Esc screen names the last
  chapter starting at or before the line on screen in the order of
  `items`, which inside routes can be a route listed earlier. `kinetic
  routes`, `report` and `export` show chapters inside routes, and
  `kinetic extract --previous` carries a hand-added chapter over
  wherever its first line matched. A 1.16.0 or 1.17.0 player shows only
  the main-line chapters and skips the rest, so list them in story
  order (docs/content-format.md, "Chapters").
- A scene that plays between one storyline and the next, but not after
  the last (time passing between the paths of a "which path to follow
  first" menu), is a shared span of the pure choice with the new
  `between: true`, which every route of the decision names in `then`.
  The player plays it after a route while another route of the decision
  is unplayed in this run through it, reads it each time (Play all
  routes never skips it as read already), and after the last route
  skips it: the choice closes and the story goes on. The wheel, `u`,
  the end card, a reload inside the scene, `kinetic routes`, `report`
  and `export` follow it (the branch map and `routes` draw the scene's
  end going back to the choice, not as an ending), and `kinetic
  validate` keeps the field to that shape (docs/content-format.md,
  "Branches", rule 35). A 1.16.0 or 1.17.0 player ignores the field and
  plays the scene after the last storyline too.
- A route can go back to an earlier choice that encloses its own: the
  new `returnTo` on a route names that decision, for a "Choose again" at
  a confirmation inside a door's route, say. Give the route `result:
  "return"`. At its end the reader leaves the confirmation and the door
  and the doors are offered again (with Play all routes on, the
  countdown takes the next door). Play all routes never picks such a
  route, `u` and the end card do not count it as unread, the wheel and a
  reload come back to the choice offered again, and the branch map draws
  the route's way back over the top onto the doors' node. `kinetic
  routes`, `report` and `export` say where it goes back to, and the
  validator's never-shown warning and `kinetic check`'s items never
  shown leave its items out. `kinetic validate` keeps the field to that
  shape (docs/content-format.md, "Branches", rule 36). A player older
  than 1.18.0 ignores the field and offers the route's own choice again.
- A route that ends on a `carries: false` card and then joins a line
  shows, on that line, the route's own last picture before the card,
  not the picture from before the decision (only a route with no picture
  of its own before the card shows that one). This is how the player
  has worked since 1.16.0; docs/content-format.md, "Text items", now
  says so.
- The demo (https://sendub.github.io/kinetic/) shows all three: a new
  Route 3 has a chapter of its own and two doors to open in either
  order, with an interlude between them that never plays after the
  second, and the red door's confirmation offers "Choose again", which
  goes back to the doors. The doors' choice shows portrait pictures of
  them side by side, and the first decision landscape pictures as rows.

New in the converter (re-convert to take them up; a folder made by an
older converter is unchanged):

- `kinetic extract` converts a "which path to follow first" menu whose
  storylines' chains show a scene before going on to the next storyline
  (a sound, a picture with a transition, a blank line or two), the same
  scene in every chain: the menu becomes the pure choice as before, and
  the scene is laid out once after the last storyline as its `between:
  true` shared span, named by every storyline's `then`, so it plays
  between one storyline and the next and never before the join. A
  storyline may also end in a menu or an `if` whose every way meets at
  the storyline's chain (falling through to it, or jumping to labels
  that each jump to the chain's label): the nested menu or `if` is a
  decision inside its route. Before, both kinds of menu stayed linear
  (`choice N rejoins content read at ...`). The ledger's `followFirst`
  entry gains `between` (the scene's span id, or null), and the menu's
  note and `kinetic report` name the scene (docs/extracting.md, "Which
  path to follow first").
- A menu that looks like a "which path to follow first" menu but is not
  proven one now says why. It is still read as before, and its ledger
  note ends `not a 'which path to follow first' menu: <condition> at
  <file:line>`, naming the condition that failed (for example `chain
  arms going to another storyline show different content`, `a chain
  arm going to the join shows content` or `a nested menu's choices
  leave the storyline`) and the line where it first failed. The build
  ledger's new `followFirstNearMisses` lists each one, and `kinetic
  report` lists them under "Which path to follow first"
  (docs/extracting.md, "Which path to follow first", has every
  condition). A menu proven before the walk that the converter then
  keeps as a plain decision (its join's first item is not the first
  item past its storylines, or its scene between storylines is not read
  straight after them) is listed too.
- An `if` chain on a variable set at a menu and at a second menu that
  one of its choices reaches by `jump` now follows the first menu, as
  one on a menu written inside a choice has since 1.16.0. When the
  converter lays the second menu out inside that choice's route (the
  choice alone jumps to it, and the story reaches it no other way), each
  way through both menus is a `when` path, and when every way sets the
  variable to a value an arm tests there is no "Otherwise" route. Before,
  the chain was a words decision with an invented "Otherwise" route
  holding the converter's line "(Otherwise)". The ledger's
  `followsThrough`, the decision's note and `kinetic report` name the
  menus passed through (docs/extracting.md, "Conditions").
- A choice that goes back: a menu inside a route of a menu or a screen
  choice, whose choice jumps to the label holding that outer choice (a
  door's "Choose again" jumping back to `label pick_door`), is now a
  decision whose choice is a route with `returnTo` the outer decision
  and `result: "return"`, one or more levels deep. Before, such a menu
  stayed linear, its lines read in a row and the way back lost. The
  confirmation's other choices go on in the door's route as usual. A
  menu whose every choice goes back stays linear and says why. The
  `branchDetection` note says where each such route goes back to, and
  `--previous` renames its `returnTo` with the decision it names
  (docs/extracting.md, "Choices that go back").
- A screen choice's button pictures now ship trimmed to their visible
  pixels: a button picture that is a full-screen canvas, transparent
  but for one figure, fills its row's frame instead of showing small and
  off to one side. Pictures with no transparent margin ship as before,
  the same file shown as a story picture ships untrimmed there, and a
  language's own replacement of a button picture is trimmed too. The
  crop is a `trim` step in the media ledger, so `kinetic media rebuild`
  makes the same files; the summary counts the pictures trimmed. A
  `kinetic media ship` request takes `"trim": true` for the same crop
  (docs/extracting.md, "Choices made on a screen").
- Auto-voice files: when a game sets a literal `config.auto_voice`
  pattern (`define config.auto_voice = "voice/{id}.ogg"`), each line
  with no `voice` statement of its own gets the file the pattern names
  with the line's translation identifier as its voice line, as Ren'Py
  plays it, shipped like any voice line. A line's own `voice` statement
  still wins. A replacement of that file under `game/tl/<language>/` is
  the language's own recording, written to its language file's `voice`;
  a language without one plays the base file under its text. The
  summary, the build ledger's new `autoVoice` and `kinetic report`
  count the lines matched and missing per language. A pattern that is
  not a literal string (a function) is reported and not used, and
  `--no-auto-voice` turns the whole thing off (docs/extracting.md,
  "Auto-voice files").
- The extract demo, fixtures/renpy_demo, has a next day with each of
  these shapes (CREATE.md, "Converting a Ren'Py project").

New in the tools:

- `kinetic ids match OLD NEW [--map FILE] [--out DIR]` gives a folder
  the shipped folder's ids wherever their content matches, as `kinetic
  extract --previous` does, with no converter run: for a game you build
  from parts with your own tools, or a conversion whose shipped folder
  lost its build ledger. It only reads both folders and prints the
  counts matched, new and dropped; `--map` writes each new id and the id
  it takes as JSON, and `--out` writes a copy of NEW with the ids
  applied (manifest, language files and build ledger rewritten, the
  rest hard-linked on the same volume). OLD's build ledger, when there
  is one, keeps its retired ids unused (docs/extracting.md, "Matching
  two folders: kinetic ids match").

Changed in the player:

- The branch map draws every way back to a choice as a soft blue line
  over the top: from where a `"return"` route, a route with `returnTo`
  or a `"return"` shared scene ends, up, left along a lane above the
  choice's routes and down onto the top of the choice's node with an
  arrowhead. Before, a way back ran into the choice's join dot like a
  route going on, dashed. Ways back to one choice from one route share a
  lane; a nested choice's lanes ride below the enclosing choice's, so
  lanes never cross, and a story line crossing a blue line leaves a gap
  in it. A between-only scene sits on its choice's lane: each route
  going on to it forks where it ends, its story line going on to the
  join and the blue line curving up off it into the scene's box and back
  to the choice; the routes' blue lines meet above the story lines in
  one climb, so a fork never reads as a crossing. Hovering a route pill,
  a choice node or a scene's box (or moving the keyboard focus onto one)
  now lights its whole path, nested choices, shared scenes and ways back
  included, and on past the end of its choice until the reader's path
  can next change: the next choice's node, an end mark or a way back's
  arrowhead, across band cuts; the rest dims. A join dot is drawn only
  where lines meet: where a single line arrives (its sibling routes go
  back or end), it runs straight on with no dot, one unbroken line in
  its stretches' own looks (no connector piece where the dot would be),
  and the screen counts either side read as one. Lighting and the
  hover's gold outline change only brightness and colour: lines keep
  their dashes and widths, and nodes, shared scene boxes (no longer
  drawn as capsules when lit or far out) and outlines keep their shapes.
  Hovering a line lights it too: every route whose own highlight takes
  the line in, as if their pills were hovered together (a route holding
  the line's own route inside one of its choices giving way to the
  routes inside it), with a tooltip naming those routes and their
  choices' questions, cut short; the line before the first choice lights
  nothing. Lines answer within about 5 px; nodes, pills, boxes, headings
  and bookmarks over a line keep their own hover, and touch lights
  nothing. Nothing to change in a folder (docs/player.md, "The branch
  map", which now says what each mark means).
- The branch map opened while the bookmark list was slow to read (the
  browser's storage busy) no longer stays blank but for the "you are
  here" marker until a switch of view: after 150 ms it is drawn with
  the bookmarks read last, and the list's cards come on once it is read.
- A choice offered again at the end of a `"return"` route or a
  `"return"` shared scene, and the earlier choice a route with
  `returnTo` goes back to, now shows as when the reader first came to
  it: over the decision's own line and picture, with the sound there,
  as the wheel shows that choice screen. Before (since `"return"`
  routes and scenes first played), it showed over the route's or
  scene's last line, so going back looked like staying put. This
  changes how every existing folder with a `"return"` route or shared
  scene looks at that moment, with nothing to do: one wheel notch back
  still returns to that last line, Play all routes' countdown and its
  "Back in time" line are as before, and a save or reload on that
  choice, one made by an older player included, opens it again the new
  way. A video under the choice shows its still, as on a choice screen
  the wheel walks back to. After an `"ending"` route or shared scene, a
  `"continue"` route under Play all routes and a between-only scene,
  the choice still shows over that last line (docs/content-format.md,
  "Branches", `result` and `shared`).
- Pictures on a choice's routes are large now, in place of small
  thumbnails, and their shape sets the layout: landscape pictures make
  rows, each picture as tall as fits with every row on screen and its
  label beside it; portrait and square pictures stand side by side, each
  as wide as fits with its number and label under it, wrapping onto
  balanced lines when that makes them larger (many routes, a narrow
  window; a phone held upright stacks landscape pictures this way too).
  A choice whose pictures mix shapes follows the shape most have. Every
  picture of a choice is drawn whole in one frame size, scaled up or
  down; a route without one, or whose picture fails to load, keeps an
  empty frame, and "Return to main route" is a plain row under the
  pictures. The choice shows once its pictures have loaded, so the
  layout never jumps, and Left and Right move the cursor across
  side-by-side pictures. Nothing to change in a folder; for the best
  result give one choice's pictures one shape (docs/content-format.md,
  "Branches", `picture`).

Fixes:

- In a window narrower than about 480 pixels (a phone held upright),
  the choice screen's sheet ran past the window's right edge; it now
  keeps its margins as in a wider window.
- Reading a route again plays the choices inside it as the first
  reading did. Before, a route picked a second time (from its choice
  offered again, or after a route going back) passed every choice inside
  it that had played all its routes: the choice never showed, and the
  story skipped past its routes. A choice inside a shared scene still
  counts once whichever route led in.
- With Play all routes on, picking a route already read, at a choice
  whose every route has played in this run through it, and reading it
  to an ending (an ending route's or an ending scene's last line) now
  offers the choice again over that line, the countdown starting again
  from its shortest route. Before, the story went on into the scene
  after the choice, where the wheel stops at that ending.
- `u`, the branch map's click on a shared scene and a `#start` address
  now land as a chapter click does: reading on from there plays the
  later choices' routes afresh. Before, a later choice whose routes had
  all played in this run through the story was passed: with Play all
  routes off a choice with no way to go on after its routes closed
  without showing, and with it on its routes were not read again.
- The wheel walks forward past a choice inside a route that closes at the
  end of that route together with the choice around it: each choice's
  screen is a notch, both ways. Before, the wheel stopped on the route's
  last line and went no further, though the story after it had been read.
- Walking back with the wheel from the line after a choice comes back the
  way you read to it. Before, after reading one way to that line and then
  another (out of a route, and later through a scene a route inside it
  goes on to), it could walk back the earlier way, or into a scene played
  between storylines that reading had skipped after the last storyline.

**Upgrading:** nothing to do. The new fields are optional and a folder
made for 1.17.0 plays as before; `kinetic upgrade` brings in the new
player as usual, and re-converting with `--previous` takes up the
converter's new shapes with your ids kept.

## 1.17.0 (2026-12-08)

- `kinetic check` and test scripts on the `webkit` engine finish about
  3 s sooner on macOS: the process now exits as soon as the WebKit
  helper has closed, where it waited out a 3 s timer. A five-step check
  of the demo went from about 4.3 s to about 1.3 s.
- `openGame`'s new `timeScale` option, for tests only, runs the
  player's auto-forward holds, the Play all countdown and the wait for a
  spoken line at that fraction of their real lengths (`0.25` waits a
  quarter), so a test that waits them out takes less time. Media and
  voice lines keep their real lengths, and a player older than the
  option ignores it (CREATE.md, "Testing your game").
- `checkMedia()` queues the files left to check and counts them in one
  page call, one round trip fewer. On WebKit under load it could find
  every file already answered when it counted and return at once,
  before check-game's progress timer could print a `media check: C of
  T files checked` line.
- Kinetic's own full test run, `npm run verify:full` in a checkout,
  takes about 17 minutes, down from about 2.5 hours.

## 1.16.0 (2026-12-07)

- A picture can be marked as one that does not carry on: `carries:
  false` on an `image`, `animation` or `video` item, such as a title
  card between scenes. No line after it shows it: a route ending on the
  card that joins in a line shows, on that line, the picture from
  before the card on the reader's path, not the card. `kinetic
  validate` warns (`backdrop`) about a line straight after such a card
  in the same route, which shows the picture before the card too;
  `kinetic report` counts the flagged pictures and `kinetic export`
  marks them. An older player ignores the flag.
- Chapters: an optional top-level `chapters` list names stretches of
  the main line, each with an `id`, a `label` and the `start` item it
  begins at. The branch map draws a heading where each chapter starts,
  and a click on one the reader has reached carries on from there, as a
  bookmark does (with Spoilers off one not reached reads "Chapter not
  reached"); the Esc screen names the chapter the reader is in under
  the game's title. A language file translates the labels in its own
  `chapters` table, which `tools/translations.py` exports and imports;
  `kinetic validate` checks the list, `kinetic report` gives each
  chapter's reading time, `kinetic routes` shows the chapters and
  `kinetic export` writes a heading for each. An older player ignores
  the field.
- Queued sounds: a one-shot may give `after: CHANNEL` instead of
  `channel`, and it plays once the one-shots playing and queued on that
  channel have ended, even after the reader reads on; a loop named in
  an item's new `ambienceAfter` (`{"hum": "door"}`) joins the ambience
  once that channel's one-shots end. A wheel step or jump onto the item
  plays the loop at once. kinetic-extract turns Ren'Py's `queue sound`
  after a sound on its channel (before the same line or an earlier one)
  into a queued one-shot, `queue ... loop` into such a loop, and `queue
  music` into a music change, with the fade of a `stop music fadeout`
  before it; the files of those queues now ship, and only a `queue
  music` while music plays is reported. `kinetic validate` checks both
  fields and `kinetic export` marks them. An older player plays a queued
  one-shot at once and starts the loop with its item.
- Frame dissolves and frame sounds: an `animation` item may give
  `frameDissolveSeconds`, one per frame, to dissolve into each frame
  from the one before (frame 0's where a loop restarts; a cut under
  reduced motion), and `frameSounds`, one per frame, `null` or track
  ids played as one-shots each time that frame shows, every loop, at
  the Effects volume. kinetic-extract turns an ATL frame's `with
  dissolve` (or `Dissolve(t)`, or a name defined as one) into its
  dissolve, and a frame's `function NAME` whose `init python` body only
  plays one sound file into its frame sound, where both were dropped
  before; other transitions and functions are still reported. A frame
  sound shares the track a `play sound` of the same file ships, and the
  function's body is not reported as skipped audio.
  `kinetic validate` checks both fields and `kinetic export` marks
  them. An older player cuts the frames and plays no frame sound.
- Cutscenes: kinetic-extract turns Ren'Py's `renpy.movie_cutscene`
  with a literal file name, in a `$` line or a `python:` block, into a
  video item where the call stands, shipped as other videos are, with
  `carries: false`, and the line after it shows the picture from
  before the movie again, as Ren'Py does. Before, the call played
  nothing and was not reported. `loops` becomes `loopCount`, `delay`
  `holdSeconds`, and `stop_music` (the default) a `duck` of 0 on the
  video's own sound. A file named by an expression is reported and
  plays nothing.
- Per-language pictures: a language file's optional `files` maps a
  picture the manifest uses (an image's file, an animation frame, a
  video's poster or last frame) to that language's own picture under
  `lang/<tag>/`, such as a sign with its words. The player draws it on
  the stage, in the preloading, on the branch map and in bookmark rows,
  and a language switch redraws the picture on screen; a bookmark's
  captured thumbnail keeps what it captured. kinetic-extract ships a
  Ren'Py game's `game/tl/<language>/` replacements of the pictures the
  story shows, each the one Ren'Py's loader opens for the name the
  script wrote (`tl/<language>/x.png` before
  `tl/<language>/images/x.png` for `x.png`), into `lang/<tag>/media/`
  with their own ledger entries,
  which `kinetic media rebuild` checks, where it counted and ignored
  them before; replaced videos and sounds are counted and left out.
  `kinetic media ship` takes a request's `"language": TAG` for such a
  picture, `kinetic validate` checks the table, `kinetic report` counts
  each language's replaced pictures, `kinetic upgrade --link-media`
  links `lang/<tag>/media/` as it links `media/`, and `posters --fix`
  names a language entry whose key a remap moves. An older player draws
  the manifest's pictures.
- Pictures on choice rows: a route may give `picture`, drawn on its row
  of the choice screen between the number and the label (which stays
  required), for a choice a game makes with picture buttons. The
  picture sits whole in a 16:9 frame whose height follows the window
  and the number of rows (large for two to four rows, small for a long
  list, which scrolls as before), at most 40% of the row in a narrow
  window; in a choice mixing pictured and plain rows, the plain rows and
  "Return to main route" keep the picture's place so the labels line
  up. Digits, the arrows, Play all routes' marks and countdown and the
  seen marker work on a pictured row as on any; the picture adds no
  countdown time. A language file's `files` may replace it, the player
  loads a choice's pictures as it nears, and the branch map keeps the
  labels. `kinetic validate` checks the picture (an image path, on
  routes only, the file there), `kinetic report` counts the decisions
  with pictured routes and names each picture, `kinetic export` notes it
  on the route's row, and the testing library's `current()` gives each
  choice row's `picture`. An older player shows the label alone.
- A choice made on a screen: kinetic-extract turns a `call screen` whose
  buttons each `Return` a literal (image buttons, text buttons, a
  `button`, an imagemap's hotspots), followed directly by an `if` chain
  on `_return`, into a menu decision, where it was a decision labelled
  `_return is ...` without the button pictures. The say line before the
  screen is the prompt, each arm a route with its image button's idle
  picture on its row (shipped as any picture, and replaced by a
  language's `tl/` picture), and a route that jumps back to the screen
  returns to the choice. `--condition-names` may name the returned
  values, one string or per language (`{"_return": {"north": "Take the
  north road"}}`); without, a route reads its text button's text or the
  value. A screen of another form stays as before, its reason reported;
  the build ledger's `screenChoices` and `kinetic report` list the
  screen choices with their values. `$` lines may stand between the
  screen and the chain (each route reads them first), and `_return`,
  and a copy of it (`$ shade = _return`), is on each route the value
  that route's button returned, so `[_return]` and `[shade]` fields are
  filled there and after the join where every route reaching it
  agrees.
- "Which path to follow first" menus: kinetic-extract turns a menu
  whose choices each jump to a storyline, every storyline ending in an
  `if` (on the menu's variable or on flags the storylines set) that
  jumps to another storyline or, once all are read, on to one join,
  into a pure choice of the storylines, the join laid out once after
  them. Each storyline returns to the choice until all have played,
  then the story goes on at the join, in the order the reader picks;
  before, the menu stayed linear, its storylines read in a row, or its
  chains became decisions of their own. A menu like it that the
  converter cannot prove (an arm going elsewhere, a test on other
  state) is read as before. The build ledger's `followFirst` and
  `kinetic report` list them.
- A following decision can follow picks made at nested menus: a route's
  `when` entry may be a path, a route id of the followed decision, then
  a decision nested in that route and one of its route ids
  (`["house", "rooms", "attic"]`), resolved from the reader's last picks
  from the outside in; with no pick known at a level it needs, the
  choice screen shows. `kinetic validate` checks the nesting and that no
  outcome is named twice (a route id covers every path below it);
  `kinetic routes` and `kinetic export` show paths as `house > rooms >
  attic`. kinetic-extract turns a chain on a variable set in a menu's
  choices and in menus written inside them into such a decision, where
  it was a words decision, and adds no "Otherwise" route when every way
  sets a value an arm tests; the build ledger's `followsThrough` and
  `kinetic report` name the nested decisions. A player of 1.15 shows a
  choice there.
- A shared scene can hold a menu of its own: a decision's
  `sharedHolding` lists spans as `shared` does, but a decision may fire
  inside one, its routes, spans and join inside it too. Whichever route
  led into the scene, its menu is one decision, with one set of seen
  marks and one last pick; under Play all routes the first route of a
  run into the scene plays the menu's routes and a later one's skip
  through the scene passes it. A route inside such a scene may name in
  `then` a span of any decision around it, and a span may name another
  in a `then` of its own, read after its end in place of its `result`.
  The branch map draws the menu inside the scene's box and a line from
  a scene into the one it goes on to; `kinetic validate` checks that a
  menu lies inside its scene, that a scene holding one is in
  `sharedHolding` and that no `then` goes round; `kinetic routes`,
  `export` and `report` show the menus inside scenes. A player older
  than 1.16.0 never enters a `sharedHolding` scene (a route naming one
  acts on its own `result`) and ignores a span's `then`.
- Cross-linked menus: kinetic-extract lays out a cluster of menus whose
  choices jump into each other's scenes (several short endings that jump
  to one join, or a second menu's choice going to the first menu's
  scene) as decisions, each shared scene laid out once as a span of the
  nearest decision around every way into it, a scene holding a menu in
  `sharedHolding` with that menu a decision inside it, and a scene
  falling into the next naming it in its own `then`. Before, every menu
  of such a cluster stayed linear (`choice N rejoins content read at
  ...`), its alternatives read back to back. A nested menu's choice may
  go on into a scene whose menu goes on into the enclosing decision's
  scenes, and a nested decision's scene may fall into one of the
  enclosing decision's: under Play all routes the end of such a scene
  goes back out through the route that led into each scene on the way,
  so the nested menu's other routes are offered again (before, the
  player went out through the scene's own decision and skipped them).
  A cluster the format still cannot hold (a loop, a call cutting a
  route off its menu, a path into another route's lines) is read and
  reported as before.
- The way into a shared scene survives the wheel, a jump and a reload.
  Where a route and a choice inside it both lead into one scene, a
  wheel notch inside the scene, back out of it or back from a choice
  offered again at its end, the branch map's jump into it, `u`, and a
  reload inside it or on that choice keep the route that led in; a
  walk or a jump into a route leading there makes that route the way
  in. Before, they went by the last picks alone and could take the
  outer route: the scene's end then skipped the inner choice's other
  routes under Play all routes, and the wheel stepped back from the
  scene's first line into the wrong route.
- One wheel notch back and one forward always come back to the same
  screen with the same routes open, with Play all routes on or off.
  Before, three shapes the validator accepts went wrong: from the first
  line of a scene reached by a far join from a choice inside another
  scene the wheel could not step back at all; where two scenes, one
  inside the other, end on one line, the step forward after a step back
  stopped short; and a far join onto the first line of a scene or route
  opened that route on the walk back to it, though reading never had.
- Stable ids when a game is converted again: `kinetic extract
  --previous FOLDER`, naming the folder shipped from the last
  conversion, gives every item, decision, route, shared scene and
  chapter that matches one there that one's id, a hand-renamed one
  included; items match by type, speaker, text and picture, in story
  order as a diff lines up two files, and a line reworded in place
  keeps its id too. Only new ones get new ids, never one that folder
  or any conversion before it used: the build ledger's
  `previousIds.retired` carries the ids dropped along the way from one
  conversion to the next, so a save from two conversions back never
  lands on another line (a folder shipped without that list gives its
  dropped ids). The folder's `storyId` stays, and chapters added to it
  by hand carry over to the new folder, each dropped and listed when
  its first item was dropped or now lies inside a choice. Readers'
  places, seen lines, picks and bookmarks, translations kept by id
  (language files, PO files) and the author's edits by id carry over to
  the new folder. The summary counts what matched, what is new and what
  was dropped, and lists the dropped ids; the build ledger's
  `previousIds` records the same. Before, a line added near the start
  gave every later item another id.
- The demos show the new shapes. The online demo (`fixtures/demo`) has
  four chapters on its branch map and Esc screen, pictures on its
  decision's rows, and a card in the nested route that does not carry
  on. `fixtures/renpy_demo` gains a second day that converts to a
  queued sound, a dissolving frame list with a frame sound, a cutscene,
  a "which path to follow first" menu, a screen choice with picture
  buttons and a German replacement picture, an `if` chain following a
  nested menu, and a cross-linked night walk with a shared scene holding
  a menu. The testing library's media check no longer stalls on a
  picture Chrome collected mid-decode.
- docs/player.md, "Saving and resuming", says which screens a reload,
  or closing and reopening the game, brings back as they were (a line,
  a route, an open choice, the end card, a route inside a shared scene,
  a following decision's route) and what comes back in place of the
  rest (an open Esc screen or branch map: the screen beneath; a video
  partway: from its start; auto-forward: off). Kinetic's own tests now
  check each of them with Play all routes on and off, in Chrome and
  WebKit.
- **Upgrading:** a folder you keep as converted needs nothing; once
  upgraded (`kinetic upgrade`) its player reads `carries`, `chapters`,
  route `picture`s, `after`, `ambienceAfter`, `frameDissolveSeconds`,
  `frameSounds`, a language file's `files` and `chapters`, `when`
  paths, `sharedHolding` and a span's `then`. Converting a Ren'Py game
  again with this release gains its cross-linked menus, choices made on
  a screen, "which path to follow first" menus, `if` chains following
  nested menus, queued sounds, frame dissolves and sounds, cutscenes
  and per-language pictures. Pass `--previous` naming the folder you
  shipped, and keep its `build-ledger.json`, so that what did not
  change keeps its ids and readers' places, seen lines and bookmarks
  follow; read the summary's dropped ids before shipping the new folder
  under the same `storyId`. Chapters are yours to add: the converter
  writes none, and `--previous` carries over those you added.

## 1.15.0 (2026-12-05)

- A reload, or closing and reopening the game, with a choice open
  shows the choice again, waiting for an answer (with Play all routes
  on, its countdown starts again). Before, no choice showed, and with
  Play all routes off the reader was stuck until a wheel notch back and
  forward.
- Reading on at a branch plays the animation or video there as the
  first reading did, over content already read too: from a route's end
  onto where the routes join, past a decision that passes on, and into
  a route picked on the choice screen, by Play all routes or by a
  following decision. Before, back before the branch and reading on
  again showed it as a still (an animation's first frame, a video's
  poster) and played nothing. A jump from the branch map still shows a
  still.
- A decision that follows an earlier one: a decision's optional
  `follows` names an earlier decision, and each of its routes may give
  `when`, the routes of that decision it belongs to (at most one route
  without `when` takes the rest). With Play all routes off it shows no
  choice: the route matching the reader's last pick there starts at
  once, its route pill shown, or, when no route takes that pick, the
  story goes on at `continueAt`; with no pick known it is an ordinary
  choice. With Play all routes on it is an ordinary decision whose
  matching route plays last. The wheel follows the matching route
  through it, and `kinetic routes` and `kinetic export` say what it
  follows and which pick each route takes. The validator checks both
  fields (docs/content-format.md, "Branches", rules 26 and 27). An
  older player ignores them and shows an ordinary choice.
- Shared spans in the format: a decision's optional `shared` lists
  spans of items laid out once, each with an `id`, `start`, `end` and
  a `result` as a route's, and a route's optional `then` names one of
  them, of its own decision or of one enclosing it, to read after the
  route's end, the span's `result` then acting in place of the
  route's. The validator checks both (docs/content-format.md,
  "Branches", rules 28 to 30). An older player ignores them: a route
  with `then` acts on its own `result`.
- The player reads shared spans: after the end of a route with `then`
  the story reads on into its span with no choice screen, the reader
  still in the route they picked (no new route pill; the route counts
  as finished when the span is), and at the span's end its `result`
  acts as that of a route of the span's decision would. With Play all
  routes on, a span an earlier route of the same pass read already is
  skipped through on its own, as Tab skips, under the pill "Read
  already: skipping" (Space stops it); with it off a span is read every
  time. The wheel walks a span after the route last picked that reaches
  it, and a bookmark, save or reload inside a span keeps the route
  that led in. Under Play all routes the end of a span entered from a
  route of a nested decision first offers that decision again while a
  route of it is unplayed this pass, then each decision enclosing it,
  innermost first, the routes holding it open again (a nested pure
  choice played through closes inside its route instead), before the
  span's `result` acts, so every route of a chain of menus into one
  span plays once a pass. The validator's never-shown warnings follow
  spans, and a pure choice's region runs to its last route or span end.
- The branch map draws a shared span once, as a box with rounded
  corners after its decision's routes, with a line into it from each
  route that goes on to it (a route of a nested decision too), and
  shows where the span leads as a route's: back to the story, back to
  the choice, or an ending. The box fills in as a route pill does, "you
  are here" follows the reader through the span, and a click on the box
  plays the span from its start as one of the routes going on to it.
  `kinetic routes` lists each decision's shared spans after its routes,
  with the routes reaching each, and a route with `then` names its span
  (`--dot` draws the span as a box, `--json` carries `shared`, `then`
  and `thenDecision`); `kinetic export` prints a span once, after its
  routes, under a heading naming the routes that reach it (`--out`
  writes it a file of its own); `kinetic report` counts a span's items
  once in the story's reading time, adds a span to each route with
  `then` and lists the spans, and its shortest reading goes through
  them. A pure choice's line on the map and in these tools now carries
  on past its spans, where it went into them.
- The converter makes a decision of a menu whose choices set variables
  and `jump` (or `call`, or `return`) elsewhere, the commonest Ren'Py
  menu, where it used to keep it linear (`jump inside a choice block`).
  Each choice's path to where the paths meet is its route: one reaching
  that join is `"continue"`, the last such route the `continuingRoute`
  and the join its `continueAt`; one jumping back to the menu, or to the
  question just before it (a refusal), `"return"`; one reaching the
  story's end `"ending"`. A menu whose choices hold their lines in place
  now continues at its join too, where 1.14.0 wrote a pure choice whose
  routes all ended, which made a reader with Play all routes off read
  every route before going on. A choice with no line of its own, and a route
  that opens with a nested menu, shows its choice text as a line,
  translated from the language's `strings` block. Menus inside routes
  become nested decisions. A menu stays linear, reported, when every
  choice is empty or when a choice's path rejoins another's content in
  a shape a shared span cannot hold (below). The
  ledger's `branchDetection` note says how each route's result was
  proven (docs/extracting.md, "The walk follows labels").
- A menu of one plain choice keeps the choice, often the protagonist's
  line, as a narration line where the menu stood, translated from the
  language's `strings` block, and reads on with its block, where the
  converter dropped it (`fewer than two choices`).
- The converter makes a decision of an `if`/`elif`/`else` chain whose
  tests read one variable the script sets (`$ x = ...`, `+=`, `-=`,
  `default`, `define`), where it used to skip every arm as an
  `unrecognized statement` and drop their lines and sound. The arms
  become routes that go on where they meet. A variable only one menu's
  choices set gives a decision that `follows` that menu, its routes
  labelled `If you chose: Wake Robin`, also when label flow gives it a
  starting value before the menu (`$ pick = ""`) that nothing sets again
  after it; a counter gives an ordinary decision labelled by ranges
  (`love 3 or more`, `love 1 or 2`, `love under 1`); any other test one
  labelled by the choices that set it or in words (`met is set`); the
  prompt is `Which fits your story so far?`. The words come from the
  player's catalogue, in the game's base language and each language
  file's own (English where the catalogue lacks a language). `kinetic
  extract --condition-names FILE` names the variables in the labels, for
  every language or per language. An arm no value takes is left out,
  reported. A chain whose tests join with `and`/`or`, compare two values
  (`love > trust`), name a value by an attribute (`p.love`), `len(...)`,
  `abs`, `min`, `max` or arithmetic (`love + trust >= 3`), ask what a
  value includes (`"alex" in seen`) or test different variables in
  different arms is a decision the reader picks too, each route labelled
  by its whole test (`met is set and love 2 or more`, `love is more than
  trust`, `seen includes alex`), and a conditional menu choice with such
  a test says it in the same words where it said `not always offered`. A
  `label` inside an arm no longer keeps the chain unconverted: it is
  read as Ren'Py flows through it, and an arm that jumps, calls or
  returns is read as a menu choice's is. Such a test may name Python
  setting a value to a literal (`won = True`), a copy of a story
  variable (`$ mood = first_mood`) and a part of a collection the story
  writes out, by literal keys (`flags["met"]`, said `flags['met'] is
  set`), when its every change sets a literal there. A chain on Ren'Py's
  or persistent state, a call of the game's own function or a subscript
  by a computed key stays as before, reported `if chain not converted
  (why)`, and so does a chain named whole (the kinds above) on a label
  parameter, `_return` or a value a roll, a function's result or a
  screen sets (or on a list set from a call, such as a random sample, or
  a collection changed in ways the converter does not read), one whose
  arms show no line, or one at the head of a loop (a label's first test,
  which a `jump` later in the file goes back to). A `class` body's
  attribute and a name a function sets without declaring it `global` are
  no longer read as a story variable of the same name. The ledger's
  `conditions` and a new `kinetic report` section, "Decisions made from
  conditions", list each such decision with the languages whose words
  fell back to English (docs/extracting.md, "Conditions").
- A chain on its own label's parameter (`label scene(n):` then `if n ==
  1:`) is no decision when every call of the label gives the parameter a
  literal (an argument or the default): at each call the story reads the
  arm that call's value picks. A chain testing one variable set where
  the converter cannot read the value (a label parameter some call gives
  an expression, a loop variable, a random roll or another call's value,
  `renpy.input`, `_return`, another variable, Python code, a screen
  action) is a decision as before, and its `branchDetection` note, the
  ledger's `conditions` (`readerPicks`) and `kinetic report` say why the
  reader picks (`r is set from a call to renpy.random.randint at
  game/script.rpy:12`). An arm is left out as never taken only when the
  converter read every place that sets the variable, and the report says
  so; before, a label parameter or a value set in Python could drop an
  arm the game takes, with its lines, or read a chain in line on one
  arm. `_return` chains were left unconverted before and are now such
  decisions.
- Animation timing: two new optional fields on an `animation` item.
  `frameSeconds`, one display time in seconds per frame, times the
  frames unevenly in place of `fps`, and one loop lasts their sum;
  `holdLastFrame: true` stops on the last frame after `loopCount` loops,
  under the lines after the animation too, instead of looping on, and
  rewinding, skipping or jumping onto those lines shows that last frame
  (docs/content-format.md, "Items" and "Text items"). `fps` stays
  required: an older player ignores both fields and plays the frames
  evenly at `fps`, looping under the lines as before. The validator
  checks that `frameSeconds` has one entry per frame, each above 0, and
  `kinetic report`'s reading time counts the loops by `frameSeconds`.
- The converter turns an `image name:` ATL frame list (quoted frames,
  `pause N` between them, perhaps a last `repeat` or `repeat N`) into an
  `animation` item that `show name` shows, where it used to report
  `image without a file` and drop every line said over it. Even pauses
  set `fps`, uneven ones `frameSeconds`; a bare `repeat` loops, `repeat
  N` plays N loops and holds the last frame, no `repeat` plays once and
  holds. The frames ship as images, a shared one once, and `kinetic
  media rebuild` checks them. A frame's `with` plays as a cut and a
  `function` is dropped, both reported; a one-frame block is that
  picture as a still, its transform properties reported as not applied;
  a block with other ATL stays `image without a file`, the report naming
  the statement (docs/extracting.md, "ATL frame lists").
- The converter makes a decision of a menu whose route shows an
  animation or plays a video, where it used to keep it linear (`choice
  N contains a animation item`). A route after the first whose first
  line is said over the picture, animation or video on screen at the
  menu now shows that visual, where the player showed whatever the
  route before it last showed: the line's item repeats the menu's
  visual (docs/extracting.md, "The walk follows labels").
- The converter reads script and `tl/` lines indented with
  non-breaking spaces (U+00A0) as Ren'Py does, where a translation block
  indented that way gave no text, and breaks lines only where Ren'Py
  does, so a form feed, U+2028 or another such character inside a line
  no longer splits it and shifts the line numbers that sources and
  translation identifiers come from.
- The converter lays out once a scene that two or more choices of one
  menu go on to before the paths meet (a failure scene two choices
  jump to, say), where it used to keep the menu linear (`choice N
  rejoins content read at ...`): the scene becomes a shared span of the
  decision after its routes, each route reaching it names it in `then`,
  and the span goes on where the scene does: back to the story at the
  join, to the story's end, or back to the choice. A nested menu whose
  choices meet at the scene joins at it, the route holding that menu
  going on to it, and a nested menu's route, at any depth, may go on to
  a scene of an enclosing menu while its sibling routes go elsewhere. A
  scene holding a decision of its own still keeps the menu linear,
  reported as before. The validator's never-shown
  warning for an item in a shared span no route reaches says so
  (docs/extracting.md, "The walk follows labels").
- The Ren'Py demo (fixtures/renpy_demo) shows a shared span: after the
  house sleeps, a failure scene that a choice and a choice of a menu
  nested in another choice both jump to becomes one span of the outer
  decision that rejoins the story, which `kinetic routes` lists after
  that decision's routes and the branch map draws as one box (CREATE.md,
  "What the converter carries").
- The converter follows a `return` back to its `call`: a choice that
  returns from a called label goes on in the caller instead of ending
  the story, and a menu's choices meet where they meet through returns.
  A menu at the end of a called label, whose choices meet at its
  `return`, and one whose choices `call` scenes that `return`, continue
  at the caller's next line instead of being pure choices, also when
  the `call` ends an `if` arm or a menu choice, where they continue
  where the enclosing decision does; so does a decision whose join
  opens with a `call` of a label that shows nothing
  or with an `if` that shows nothing, and one in a `call expression`
  candidate, which goes on into the next candidate. Only a `return`
  with no call under way ends the story. A menu the walk reaches the
  label of but never lays out says why in `branchDetection` (after a
  `jump` or `return`, or inside a block the walk does not read) instead
  of "menu region not completed".
- The converter reads say statements as Ren'Py does. A line whose
  string runs over several physical lines is one line, where a
  continuation starting `return` or `jump` used to end the label there;
  a test or call over several lines is one statement too. `e happy
  "..."` is e's line, where it used to be dropped, and when e's
  Character has `image="e"` and an `e` picture is on screen the
  attributes change that picture (`@` ones for the one line), the
  routes of a menu after it included: a menu's say menuitem `e happy
  "Which one?"` changes it for every choice, and `@` ones on the line
  before a menu are gone in its choices, as they are on the line after
  a join when a choice ends with them. `c.ann
  "..."` is said by `define c.ann = Character(...)`'s name (or, kept as
  written, by `c.ann`); `"Ann" "Hello."` is Ann's line, where the item
  used to read "Ann"; single-quoted and triple-quoted lines are read, a
  triple-quoted one as a line per paragraph; `if(x):` is an `if`; and a
  `call`'s `from` clause alone on the next line is the call's
  (docs/extracting.md, "Say statements").
- A line said by a Character with no name, `Character(None, ...)` (or
  one whose `kind=` has none, and Ren'Py's own `narrator` and
  `centered`), is narration, as Ren'Py shows it, where the item used to
  name the variable as its speaker; its `what_color` is not carried, as
  narration is never coloured, and the ledger notes it. Each paragraph
  of a triple-quoted line takes its own `translate` block's text, where
  only the first paragraph was translated (docs/extracting.md, "Say
  statements").
- Pictures resolve as Ren'Py resolves them: `image a = "b c"` shows the
  image `b c` (and `"#000"` is a solid colour); `image` statements
  inside `init:` blocks are read; `.avif` files ship, converted as other
  non-browser stills are; file names match whatever their case; a
  `ConditionSwitch` or another displayable the converter cannot show
  shows its first picture that resolves, noted; `show x:` with an ATL
  block, and `show x behind y`, `onlayer`, `zorder` and `as`, show `x`;
  `show expression "file.png"` shows the file; an ATL image that is not
  a frame list shows its first picture, and one with none (a `Solid`
  flash) leaves the picture as it was; and the images folder's files
  take part in a say statement's image attributes as `image`
  definitions do. A line whose picture still resolves nowhere is kept
  over the picture before it and reported (`unresolvedVisual`), where
  it used to be dropped (docs/extracting.md, "Finding a script's
  files").
- A line before any picture shows over black, as Ren'Py's empty scene
  does: one black still at the game's size, recorded so `kinetic media
  rebuild` makes it again, where the converter used to make a first
  `text` item the validator refused (or drop the line). Single-quoted
  ATL frames and `pause (0.5)` frame lists animate; `show eve happy`
  with `eve casual calm` on screen shows `eve casual happy`, as Ren'Py
  chooses an image by its attributes; literal `renpy.image("name",
  "file")` calls define images; and a `Movie(...)` image is its video,
  its `play` file or what `play movie` plays, the Movie arguments a
  video item cannot hold (`size`, `mask`) noted in the
  ledger (docs/extracting.md, "Finding a script's files").
- A shown solid colour (`scene black`, `scene white`, `image flash =
  "#fff"`, `Solid((r, g, b))`) is a still of that colour at the game's
  size, one file per colour that `kinetic media rebuild` makes again,
  where its lines used to stay over the picture before it; a file of
  the image's name still shows in its place, a translucent colour
  shown over a picture still keeps its lines over that picture, and a
  colour nothing shows before the next picture is no item. A menu
  before any picture follows a black still instead of staying linear,
  and a say statement's attributes take an image named as they are
  written (`e happy` shows `eve happy`) before Ren'Py's attribute
  choice (docs/extracting.md, "Finding a script's files").
- A video can play once and hold its last frame: a video item's
  optional `holdLastFrame` plays its `loopCount` passes beneath its
  lines and then holds paused at the end instead of looping on, and its
  `lastFrame` still (required with it) shows on its lines after a
  reload, rewind, skip or jump and in thumbnails, as an animation's
  held frame does; the validator refuses it with `segments`
  (docs/content-format.md, "Text items", rule 31). A `Movie(...,
  loop=False)` image converts to one, its last frame shipped as that
  still and recorded in the ledger for `kinetic media rebuild`, and
  `kinetic media ship` takes `"lastFrame": true` on a video request.
  An older player loops the video on and never shows the still.
- `kinetic extract` no longer hangs on a game where two decisions'
  ids are the same once cut to the 64-character limit (menus or `if`
  chains in a label whose long name leaves no room for their line
  numbers): the second takes `-2`, the next `-3` and so on, the id's
  end cut to make room, where the cut used to drop the suffix and the
  search for a free id never ended. A game with thousands of decisions
  also finishes its decisions faster.
- A bare `scene` shows black, as Ren'Py clears the layer, even where a
  game defines its own `image black` (which `scene black` still
  shows); an ATL frame list whose frames are solid colours (`"#000"`
  then `pause 1`, alone or among pictures) animates, each colour a
  still at the game's size that `kinetic media rebuild` makes again;
  and a solid colour shown with an ATL block that sets `alpha` (`show
  black:` then `alpha 0.5`, or the end of a `linear` to it) takes that
  alpha, so over a picture it keeps its lines over that picture and on
  a `scene` blends onto black (docs/extracting.md, "Finding a script's
  files").
- A route whose first line is said over a video that plays once now
  shows that video's held `lastFrame` as a still, as Ren'Py does, not
  the video played again. `kinetic media posters` checks each held
  video's `lastFrame` against the last frame of its range (`FAIL <id>
  lastFrame:` lines and a `last frames:` summary), and `--fix` ships
  the right one, writing item id -> new `lastFrame` to the new
  `--last-frame-remap FILE`; `--remap` stays item id -> new poster. A
  `kinetic media ship` request with `"lastFrame": true` may give
  `endSeconds`, the range's end (docs/extracting.md, "kinetic-media
  posters").
- More menus become decisions. A conditional choice (`"Kiss her" if
  love >= 3:`) is a route labelled with its condition in words, `Kiss
  her (love 3 or more)`, or `(not always offered)` when the converter
  cannot word it; a menu whose choices only set variables (a stat
  choice) is a decision of its choice lines; a menu straight after
  another decision gets a line before it, its caption (whole, however
  long: the decision's prompt alone is cut at 199 characters) or
  `Another choice follows.` (none for a menu with no caption the
  converter keeps linear, which offers no choice, when it shows lines of its own, nor
  for one it withdraws, whose lines are then read in a row, as when a
  picture in it cannot ship);
  choices in single quotes or with arguments, a say menuitem (`e
  "Which one?"`, the prompt, translated from the game's dialogue block
  for it as a say statement is, and the line before the menu, where it
  has one, its speaker's), and `set`, `with`, `$`, `pass` or a
  later caption among the choices no longer keep a menu
  linear, nor does a `label` in a choice block. A menu that still stays
  linear keeps every choice's lines in a row, reported, where they
  were lost. The new words are in every interface language
  (docs/extracting.md, "The walk follows labels").
- A menu or `if` chain that opens with no line since another decision,
  past a `return` or an `if` that shows nothing, or after a choice
  whose story the walk left for another place, no longer hangs off
  that decision's last route, where the player offered it from that
  route only and a reading stopped, never showing the rest of the
  story, nor one straight after a shared span off the span's last
  line, which the validator refused (`shared span holds decision`): it
  gets a line of its own before it, its caption or `Another
  choice follows.` (before an `if` chain on what an earlier menu's
  choice set, whose route the player takes without showing a choice,
  `Your earlier choice decides what follows.`, or `Another choice
  follows.` when that menu is withdrawn and the chain is shown as a
  choice; none before a decision the converter withdraws), and the
  decision before
  it goes on into it there when its choices lead there, as Ren'Py's do
  (docs/extracting.md, "The walk follows labels"). An `if` chain
  straight after another decision's join (a stat choice, then an `if`
  on what it set; chains back to back) gets that line too and is a
  decision of its own, where it stayed linear, its arms read in a row,
  so chains back to back were a decision and a linear chain by turns
  (one with an arm that jumps, calls or returns stays linear, as
  before). An `if` chain whose own join shows nothing more while the
  story goes on (in a hub's called handler, say) is read in a row
  wherever it is met, unless it goes on where an enclosing decision
  does, or a menu or chain kept linear holds it (one it is nested in,
  with more lines after it, or a chain after it that only sets values
  and goes on where an enclosing decision does): it was a pure choice
  whose routes ended the story there, where Ren'Py goes on. So was a
  decision inside a route of a menu or chain read in a row whose
  choices go on to content read elsewhere: it now goes on at the next
  line read in a row. A chain named whole with an
  arm that leaves is also found to head a loop past a quiet `if` at its
  label's start and by a jump back from its own arms.
- An `if` arm holding a menu's decision no longer has its line said a
  second time after that decision, at its route's end or in no route
  (which `kinetic validate` warned of as an item never shown), when
  the menu becomes a decision only once the walk has read every
  choice, as when its choices meet only through a called label's
  `return`: the line comes once, before the decision. Such an `if`
  with no `else` is now a decision too, and the menu's routes go on to
  what follows it instead of ending the story (docs/extracting.md,
  "The walk follows labels").
- A converted folder no longer fails `kinetic validate` when a route
  or item id would start with `_`, as a chain on `_return` made, or an
  item id past the 10,000th would run over 64 characters, or when the
  1,000th route on a long caption lost its number and took another
  route's id: such ids drop the leading `_` or the end of the name,
  and every other id is as before. A
  Character with an empty name, `Character("")`, now gives narration
  instead of the empty speaker name and `characters` entry the schema
  refused (docs/extracting.md, "Say statements" and "Output layout").
- A decision whose choices meet past a `return` or an `if` that shows
  nothing, at a menu or `if` chain the converter keeps linear (a lone
  conditional choice, an arm that leads back to its condition), now
  goes on into that menu's lines, as it already did into a chain
  straight after its menu, instead of ending the story there (a pure
  choice) where Ren'Py goes on; its ledger note names the item it
  continues at and the menu or chain that holds it, besides the join
  its routes reach (docs/extracting.md, "The walk follows labels").
- A decision whose choices meet at the end of a block now goes on at
  the statement that block's end leads to, as Ren'Py does, instead of
  ending the story (a pure choice whose ledger note named an empty
  place, `reaches the join at ,`): a menu nested at the end of a
  choice, and a menu in a label called from an `if` the converter does
  not convert with no `else`, which now continues at the line after
  the `if`. A menu or chain met there stays a decision, with the line
  before it that the earlier decision continues at (docs/extracting.md,
  "The walk follows labels").
- A sound or music cue after a menu nested in a route, at the end of
  that route, now plays on every nested route that goes on, each with
  the ambience its route left, instead of only on the last nested
  route's last line; when the converter withdraws the nested decision
  (a picture dropped from a route, or an `if` chain that cannot follow
  its menu), its routes read in a row and the cue plays once, after
  them, as before. Such a cue, a bare `with` or a `pause` there no
  longer ends the nested menu's routes (a pure choice) where Ren'Py
  goes on: they continue where the enclosing decision does
  (docs/extracting.md, "The walk follows labels" and "Reading Ren'Py
  audio").
- An `if` chain on `_return` after a `call` whose menu's choices each
  `return` a value is now a decision, with the line "Another choice
  follows." before it that the called menu's routes continue at, as
  when the choices fall through to the `return`, instead of a linear
  chain whose arms the reader read one after another, except where the
  chain's own join has nothing to continue at while the story goes on
  after it (the last candidate of a `call expression` returning to a
  hub label already read): there it stays linear, so the reader reads
  on, where as a decision its routes would end the story. A menu or
  chain nested in a block of a menu or chain the converter keeps
  linear, and meeting where its blocks do, now goes on into the lines
  that follow it, or, where those lines meet an enclosing decision's
  other routes, where that decision goes on, instead of ending the
  story there (docs/extracting.md, "The walk follows labels").
- A menu nested in a choice of a called label's menu, at the end of
  that choice or of the label, now goes on after the `call` where the
  enclosing menu's choices meet, as Ren'Py's `return` does, instead of
  ending the story there (a pure choice) when the enclosing menu's
  other choice `return`s or jumps away. So does any nested decision
  whose choices meet at a place that leads, with nothing shown on the
  way, to where the enclosing menu's choices meet (a `jump` there, or a
  `call` of a label that shows nothing and then a `return`). An
  enclosing menu another choice of which meets the others only through
  that `return` stays linear, as before, where its own join has nothing
  to continue at while the story goes on after it, so the reader reads
  on instead of reaching an end (docs/extracting.md, "The walk follows
  labels").
- A converted menu with no question of its own now has its prompt,
  `What happens next?`, in the game's base language, and in each
  language file in that language's words, as the condition phrases
  are, instead of in English everywhere; `kinetic report`'s new
  "Converter words" section names, per language the catalogue lacks
  and kind, the places the
  converter's words are English: default prompts, conditional choices'
  labels, the lines saying a choice follows and conditions
  (docs/extracting.md, "The walk follows labels" and
  "Translations").
- A menu the converter withdraws after the walk (a picture in it
  cannot ship), so that its choices' lines are read in a row, keeps its
  caption, which was gone: it is a line before them, its speaker's for
  a say menuitem, translated, with the voice of a `voice` statement
  just before the menu (no longer reported as not converted) and a say
  menuitem's image attributes changing the picture, as the same line
  outside a menu. A caption over 199 characters, cut for its decision's
  prompt, now has that prompt translated, cut the same, where it had
  none, and the cut keeps its text tags whole, so the prompt no longer
  ends inside a tag or leaves `{b}` open; so does a route label cut at
  119 characters, a choice's text or the converter's words for its
  condition, which is now translated, cut the same, where it had none,
  while a line made of a choice's text (a choice with nothing of its
  own) is the whole choice, translated, where it was cut short and
  never translated (docs/extracting.md, "The walk follows labels" and
  "Translations").
- A sound, music or ambience cued just before a menu whose choices'
  lines are read in a row (a menu the converter keeps linear, or
  withdraws because a picture in it cannot ship) now plays once, at
  the first choice's lines, instead of again at each choice's, where a
  one-shot was heard once per choice and the music went back to what
  played before the menu, a choice that opens with a menu of its own
  included (docs/extracting.md, "Reading Ren'Py audio").
- More menus whose choices go on to one scene are decisions with that
  scene laid out once, where they stayed linear: a scene holding a menu
  that itself stays linear (every choice empty, say, one looping back
  to it), whose lines the shared scene now holds, and a scene a nested
  menu's choices `jump` to straight from where they meet, which that
  nested decision now continues at; a scene choices reach from menus
  in labels their routes call, whose `return` goes back into each route
  with nothing more before the join; and a menu whose route loops back
  to content it read already (past an `if`), the nested menu that loops
  staying lines read in a row in that route. A menu the walk or the
  parser still keeps linear (one choice after a say menuitem, say) keeps
  its caption or say menuitem, which was gone: it is a line before its
  choices' lines, its speaker's for a say menuitem, translated, also
  straight after another decision over a picture shown there, and a
  say menuitem may name its speaker as a string (`"Name" "Which
  one?"`), which used to keep the menu linear, and may come after the
  choices or between them, as Ren'Py allows, where it was passed over
  (docs/extracting.md, "The walk follows labels"). A choice whose
  called label jumps to a scene read elsewhere no longer skips that
  scene, which Ren'Py reads there: the menu's lines are read in a row
  instead, a decision inside it going on at the next of them (or at
  what follows them), unless a decision just before it would then end
  the story where Ren'Py goes on; a scene one route's called label reads
  and returns from, which another route's called label jumps to, is laid
  out once as a shared span. A choice whose called label always jumps
  back to the menu goes back to the menu (`"return"`), where it read as
  going on to the join.
- A variable's `[name]` in a line, a speaker's name, a menu's caption
  or choice now shows its value where the converter knows it there, the
  same on every way the story reaches the line: a `define` or `default`,
  a `$` line or `python:` block along the story, a Character's name, and
  `renpy.input` with its default (what a reader pressing Enter gets) or
  the name the script puts in its place; flags (`!u`, `!c`, `!t` and the
  rest) and format specs (`[gold:.2f]`) apply as in Ren'Py, `[[` shows
  `[`, and a translation keeping the field is filled the same. Before,
  every such field showed as written. An image named with a field
  (`image dress = "dress_[outfit].png"`, `scene expression
  "room_[time].png"`) shows the right picture where it stayed over the
  last one. A field the converter does not know stays as written, and
  `kinetic report` lists each (Interpolations kept as written), with
  why; `kinetic extract --values FILE` gives values for them
  (docs/extracting.md, "Variables in text"). The converter also works
  out values the game's own Python sets: a function of an `init python`
  block called from a `$` line (`$ ask_name()`, setting a `global`) or
  returning a value, a dict changed by literal keys (`$ names["mc"] =
  "Ann"`, where before its first value showed throughout), an object's
  attributes its class's `__init__` sets (`define c = Person("Ann")`,
  `[c.name]`), and what an `if` the walk does not convert sets, as
  Ren'Py runs it for a reader of a new game (`if _in_replay:` never);
  lines a label nobody reaches (an `after_load`) falls into change
  nothing. A picture named with a field whose value the script changes
  while it shows (`show pic` of `image pic = "pic_[pose].png"`, then `$
  pose = "b"`) changes from the next line on, as Ren'Py fills the name
  again at each line, each value its own picture where its lines stayed
  over the last one. A speaker written as an object's attribute (`c.c
  "Hello."`, `self.c = Character(name, color=color)` in its class) shows
  the Character's name in its colours, or the text the attribute holds,
  where it showed `c.c`.
- A line where routes meet again after a choice shows the picture the
  reader's own route left on screen, and so does a shared span's line;
  before, it showed whatever picture came last in the item array, often
  the last route's. A line shows the latest picture on the reader's
  path back, through the route last picked at each decision, and with
  none picked there the longest route read; rewinding, a bookmark and
  its card on the branch map, and a reload show the same picture as
  reading did. The wheel walking back onto such a join with no pick
  known takes that longest route too, where it took the continuing
  route (docs/content-format.md, "Text items"). The format is
  unchanged: an older player still shows the array's order.
- The converter's picture at a join is the one every route reaching it
  left, or unknown where they differ, not the last route's: a say
  statement's image attributes there (`e happy "..."`) change the
  picture only when they give every route's picture the same one, and a
  `show` naming no image keeps the shown attributes only when the
  routes agree; otherwise the line stays over each reader's own
  picture, its ledger note saying why (docs/extracting.md, "Menus").
  A menu opening there, and a shared span the routes reach from
  different pictures, no longer repeat one route's picture on their
  routes' first line: before, every reader saw the last route's (or
  the first lead's) picture there.
- `kinetic extract` walks a game whose menus and chains nest deeply (a
  hub game's) about twice as fast, with the same output, and probes
  each video's length once however many items show it.
- **Upgrading:** a folder you keep as converted needs nothing; its
  player reads `follows`, `shared`, `then`, `frameSeconds`,
  `holdLastFrame` and `lastFrame`, and shows each reader's own picture
  where routes meet, once upgraded (`kinetic upgrade`). Converting a
  Ren'Py game again with this release gains its jump menus, conditions,
  shared scenes, one-choice lines, frame-by-frame animations and the
  values of `[name]` fields, with the lines and sound that went with
  them, and its converted menus continue at their joins instead of being
  pure choices: more items come out, items after the first change get
  new ids, and a reader's saved place, seen items and bookmarks follow
  item ids, so check them before shipping the game again under the same
  `storyId`. A route label made from a choice over 119 characters is now
  cut with an ellipsis and its text tags kept whole, so in some games
  the route ids made from such labels changed too: a re-converted game
  forgets a reader's saved pick on those routes. Read `kinetic report`'s
  "Decisions made from conditions", name the variables there in a
  `--condition-names` file kept with the game, and pass it on every
  conversion. Read its "Interpolations kept as written" too: give the
  names a reader types (and any other value you know) in a `--values`
  file kept with the game, passed the same way.

## 1.14.0 (2026-11-21)

- `kinetic upgrade <folder> --to NEW --link-media` hard-links every
  file under the folder's `media/`, named or not, for a game that keeps
  every media file it has shipped. `--to`, real or dry run, now prints
  how many files it hard-links and copies and their sizes, and without
  `--link-media` a second line counts the files under `media/` that
  nothing names and that are copied. A hard link that fails still stops
  the copy and leaves no NEW (CREATE.md, "Upgrading to a newer
  Kinetic").

## 1.13.0 (2026-11-20)

- How a reader gets the player's own words in another language:
  docs/player.md ("Languages") and CREATE.md ("Translating a game") say
  where, for the Mac app (System Settings, General, Language & Region,
  for the whole Mac or the game's app alone), the Windows app (the
  display language) and a browser (its language). By design no manifest
  setting pins them to the game's language. A check script that reads
  the player's words passes `language` to `openGame` (`--lang` to
  `kinetic check`), so it passes on a machine in any language.
- Every `kinetic` subcommand's `--help` describes it in a whole
  sentence, true for an installed Kinetic and a checkout alike.
- `kinetic upgrade --dry-run` says what an upgrade would replace and
  validates the folder as it is, writing nothing. `kinetic upgrade
  <folder> --to NEW` upgrades a copy made at NEW and only reads the
  folder: its media are hard-linked, so the copy takes almost no space,
  and everything else is copied, the apps with their signatures intact.
  Check the copy, then upgrade the delivered folder with the same
  release, which writes the same player files (CREATE.md, "Upgrading to
  a newer Kinetic").
- The testing library comes in the wheel: `kinetic check --library`
  prints the path a test script imports, with no npm, clone or
  `node_modules` (CREATE.md, "A test script"). `openGame`'s `savedState`
  opens the game as for a reader who saved that state record, and the
  handle's `storageKey` and `savedState()` read the key and the record
  back.
- `kinetic release-status [--json]` prints the installed Kinetic's
  version, the commit it was built from, how many items of its
  release's checklist are checked and open, and its CHANGELOG entry,
  with no network. The wheel carries that checklist (docs/progress.md)
  and CHANGELOG.md.

## 1.12.0 (2026-11-17)

- Kinetic installs without a checkout: each GitHub release carries a
  wheel, so `pip install
  https://github.com/sendub/kinetic/releases/download/vX.Y.Z/kinetic-X.Y.Z-py3-none-any.whl`
  into a venv of its own, then `kinetic setup` once, gives every tool
  as one command, `kinetic`: `setup`, `extract`, `media` (`ship`,
  `rebuild`, `posters`), `validate`, `assemble`, `apps`, `upgrade`,
  `check`, `report`, `routes` and `export`. It needs Python 3.12 or
  later; `kinetic check` also needs Node.js 22.12 or later (and Chrome
  for its `chrome` engine), and the Mac app needs macOS. No Swift, Go,
  npm or clone. An installed Kinetic keeps its media tools and caches in
  folders of the user's own (`~/Library/Application Support/Kinetic`
  and `~/Library/Caches/Kinetic` on macOS), or under `KINETIC_HOME`.
  The old names, `kinetic-extract`, `kinetic-media` and the `tools/`
  scripts in a checkout, still work with the same arguments. CREATE.md
  starts with "Installing Kinetic".
- The game apps are made from host programs each release builds once,
  so `kinetic apps` (and `kinetic assemble --mac --windows`) needs no
  Swift or Go: the Windows program is made on any system, the Mac app
  on any Mac, which signs it ad hoc. Each app reads its game's title,
  story id and first window size as it starts. `--self-check FILE` on
  either app writes those settings to FILE and exits, with no window.
- Speaker colours: a new optional manifest field, `characters`, gives a
  speaker a colour for the name (`nameColor`), for the lines
  (`textColor`), or both (docs/content-format.md, "Characters"). A
  coloured thought stays italic and is drawn dimmer, and a translated
  name keeps its colours. The validator warns about an entry no speaker
  uses and a colour hard to read against the text band. Older players
  ignore the field.
- Text tags: the player reads Ren'Py's tags in lines, choice questions
  and route labels, in every language. `{i}`, `{b}`, `{u}` and `{s}`
  draw italic, bold, underlined and struck-through text, `{p}` starts a
  new line, `{{` is a brace, the tags that only time Ren'Py's typing
  (`{w}`, `{nw}`, `{fast}`, `{cps}`) are left out, and the others keep
  their text (docs/content-format.md, "Text tags"). Reading time counts
  what is shown, not the tags. Converted games already hold the tags,
  which older players showed as written. The validator warns about an
  unknown or unclosed tag.
- Transitions: a picture item may set `transition`, a `dissolve` over
  the picture before or a `fade` through black (docs/content-format.md,
  "Transitions"). A transition never holds up the reader: the line shows
  at once, a key ends it, and skip, the wheel, jumps, a reload and a
  reduced-motion setting cut. Older players cut.
- Spoken lines say the line as shown, its tags read, live and in
  `tools/record_lines.py` alike.
- `kinetic extract` keeps a Ren'Py game's presentation: a Character's
  literal colours become `characters`, and `with dissolve`, `with
  fade`, `Dissolve(t)`, `Fade(out, hold, in)` and names defined as those
  become transitions. Other transitions cut, and the summary counts
  them by name (docs/extracting.md, "Colours and transitions").
- `kinetic extract` reads the story as Ren'Py runs it: from `label
  start` through `jump`, `call` and the fall into the next label of a
  file, each statement once, with computed jumps (`jump expression` and
  the like) walked to the labels the game's code names, each where its
  name is written. Labels the story never reaches, such as a developer
  script or a minigame, are reported, not converted; `--also-label
  NAME` and `--include-unreached` bring them in after the story. Before,
  the scripts were joined in file-name order, so such lines became
  items and a game whose files were not in story order read out of
  order (docs/extracting.md, "The walk follows labels").
- More `kinetic extract` fixes: scripts in subfolders of `game/` are
  read, as Ren'Py loads them; characters made in `init:` blocks, `$`
  lines and `init python` get their names and colours, and a nameless
  one takes its `kind`'s name; a file under `images/` named by its bare
  file name, or by the lowercased name Ren'Py gives it, is found, as
  Ren'Py finds it; `show screen` is no longer read as a picture; a
  `define` with an init priority is read; an `image x:` animation block
  no longer gives text items.
- `kinetic report` prints what someone who cannot watch the game wants
  to compare with the original: reading time per route, speakers with
  their line counts and look-alike names flagged, colours and
  transitions, text tag problems, files nothing uses and the longest
  lines. `kinetic routes` prints the decisions and routes as an outline
  (or Graphviz DOT), and `kinetic export` the story as Markdown, a file
  per route, to lay beside the Ren'Py script. Report and routes print
  plain text, or JSON with `--json` (CREATE.md, "Checking a conversion:
  kinetic report").
- check-game (`kinetic check`) opens a game at its own size, scaled into
  480 x 270 to 1920 x 1200, in place of 1280 x 720, and warns about each
  line that runs off the screen or out of its column, with a summary
  line; the exit status is unchanged.
- The validator, report, routes and export stay fast on games with
  thousands of decisions (20,000 decisions: the validator's branch
  checks from 35 s to under a second), and stop with a message on
  malformed branches instead of running on.
- Media tools: converting now works on 64-bit Windows and 64-bit Linux
  on Intel or AMD as well as on Apple silicon Macs; Linux on Arm is not
  pinned yet, and setup there says so. Intel Macs are dropped from the
  pins (the Mac app is arm64 only). A few recipes give other bytes on
  an Intel or AMD processor than on Apple silicon, so a folder's ledger
  records the platform that made it and `kinetic media rebuild`
  verifies it there; elsewhere it stops with `made on <platform>;
  rebuild there to verify` (exit 3). Files the tools write have LF line
  ends on every system.
- The validator suits a gate: a clean folder prints nothing at all,
  translations included, since the per-language coverage lines (and
  `0 poster warnings` with `--ledger`) are gone from its output.
  `--strict` makes warnings of any kind exit 3 when there are no
  problems (0 clean, 1 problems, 2 bad arguments, as before), and
  `--json` prints problems, warnings grouped by kind, each language's
  coverage and the exit status as one JSON object. `kinetic report`
  gains a translation coverage section, counted by the validator's own
  code (CREATE.md, "Validating").
- **Upgrading:** a checkout's venv that has Kinetic installed under its
  old name needs `.venv/bin/pip uninstall kinetic-extract` before
  `.venv/bin/pip install -e ./converter --cache .tmp/pip-cache`. From
  now on a release can be installed from its wheel instead (CREATE.md,
  "Installing Kinetic").
- **Upgrading:** a folder converted before this release shows its text
  tags as emphasis once its player is upgraded, but gains speaker
  colours and transitions only by converting it again. Converting
  again also follows the story from `label start`: lines in labels the
  story never reaches drop out, the items may come in another order,
  and items after the first change get new ids. A reader's saved place,
  seen items and bookmarks follow item ids, and the manifest's `voices`
  follow speaker names, so check both before shipping a converted game
  again under the same `storyId`, and read the summary's `walk:` lines
  for anything that should come back with `--also-label`.
- **Upgrading:** a folder converted before this release names no
  platform in its ledger and counts as made on an Apple silicon Mac:
  rebuild it there, since elsewhere `kinetic media rebuild` exits 3. A
  script that reads rebuild's exit status meets that new code. The
  reuse cache now keys on the platform, so the first conversion after
  upgrading encodes everything once more.
- **Upgrading:** the validator no longer prints a coverage line per
  language: read coverage from `kinetic report` or `kinetic validate
  --json`. A gate can rely on silence and exit 0 when a folder is clean,
  and add `--strict` to fail on warnings too (exit 3); a script that
  matched the coverage lines or `0 poster warnings` on stderr needs
  changing.
- **Upgrading:** check-game now walks a game at its own size, so a line
  that fitted at 1280 x 720 may be reported as overflowing at a smaller
  game size; a test that reads check-game's output also meets the new
  `line overflow at W x H` summary line. Apps already in a folder keep
  working as they were made.

## 1.11.0 (2026-11-17)

- Translations: a game can be read in several languages from one
  folder. The manifest keeps the game's own text, and each translation
  is a language file, `lang/<tag>.json` with its script `lang/<tag>.js`,
  named in two new optional manifest fields: `language`, the game's own
  (default `en`), and `languages` (docs/content-format.md,
  "Translations"). A language file translates the lines, speaker names,
  choice questions and route labels, the title and the version, each
  recording which original it was made from; pictures, timing, sound
  and branches stay the same in every language. Older players ignore
  both fields and play the game's own language. The validator checks
  the files and warns about each missing translation, each stale one
  (its original changed since) and each much longer than its original,
  with a coverage line per language.
- The Language control: in a game with more than one language, the Esc
  screen's title bar shows a globe and the current language in its own
  name, at the right of "Esc or Space closes"; a click opens the list
  over the screen, so nothing moves. Switching draws the screen on show
  again in the new language and keeps the place, picks, seen items,
  bookmarks and auto-forward. A game opens in the reader's system
  language when it has it (`de-AT` takes `de`, `zh-TW` takes `zh-Hant`),
  otherwise in its own; once the reader picks one, the pick is kept for
  that game. A line with no translation shows the original. Auto-forward
  gives each language its own reading time, so Chinese, Japanese and
  Korean lines, which say more per character, are not rushed.
- The player's own words (the Esc screen and its notes, help, pills,
  confirmation boxes, choice hints, the end card, the branch map, the
  Volumes sheet) come in 39 languages, following the reader's system
  language when Kinetic has it, and English otherwise; the Language
  control changes the story only, never them. The Mac app's menus, both
  apps' messages before the game loads, and the voice download's
  messages follow too; the window title follows the story's language. The 38 languages besides English are unreviewed drafts;
  corrections are welcome (docs/verify-player.md, "The player's words").
- A reader can give a game's Mac app a language of its own in System
  Settings (Language & Region, Applications): the app declares the 39
  languages of the player's words, so macOS no longer says it "doesn't
  support additional languages". The game, the player's words and the
  menus then start in that language, and the controls stay in it after
  a pick of another language for the story.
- Right to left: under an Arabic, Persian, Hebrew or Urdu system
  language the text, choices, Esc screen, help, Volumes sheet, end card
  and pills mirror, and sliders run from the right; a story picked in
  one of them reads right to left in its own lines. The branch map keeps its layout, and the
  arrow keys keep their direction.
- Every language is drawn in the reader's system fonts, a readable face
  per writing system, so Chinese, Japanese and Korean each get their own
  forms of shared characters. In scripts whose fonts have no italic
  (Chinese, Japanese, Korean, Arabic, Persian, Urdu, Hebrew, Thai and
  the Indian scripts), thoughts are drawn upright, set apart by colour
  alone, and so are the end card's hint and the resume notice.
- Spoken lines follow the language shown. A language file may carry its
  own recorded lines (`voice`); without one, the apps speak a line live
  in the language shown, and a language the voice engine does not speak
  stays silent. `keepOriginalVoice` plays the original recordings under
  a translation, like subtitles; without it they stay silent there. The
  Sound row, Volumes..., `v` and the Volumes sheet's rows follow the
  language shown, changing on a switch. `tools/record_lines.py --lang
  TAG` records a language's lines into its language file, and without
  `--lang` it now speaks the manifest's `language` rather than always
  English, refusing one the engine lacks.
- `tools/translations.py` hands a game's text to translators as PO
  files, the format Poedit, Weblate and Crowdin read: `export` writes a
  language's strings with context for each line (merging what the game
  already has, and marking for review a translation whose original has
  changed), `import` writes the language file from the translated file,
  and `status` shows each language's coverage (docs/translating.md;
  CREATE.md, "Translating a game").
- `kinetic-extract` reads a Ren'Py game's own translations (`game/tl/`,
  loose or inside its `.rpa` archives): each language becomes a language
  file, its lines matched to the story by Ren'Py's translation
  identifiers and its menu choices, captions and character names taken
  from its `strings` blocks; a translation whose English changed since
  is kept, marked stale; a game with recorded voice lines gets
  `keepOriginalVoice`, as Ren'Py plays the original voices. The summary
  reports what matched and the coverage. `--language-map NAME=TAG` names
  a language the converter does not know, `--base-language TAG` names a
  game's own language when it is not English (its `tl/english` then
  becomes an English language file), and `--no-translations` leaves
  them out (docs/extracting.md, "Translations").
- `kinetic-extract` fixes: an `extend` line joins the line before it,
  in one item with that line's speaker, as Ren'Py shows it (before, it
  became an item of its own spoken by "extend"); a character named with
  `_()`, `name=` or a dynamic name gets its display name; an archive
  holding both `x.rpy` and `x.rpyc` has the story read once, from the
  `.rpy`, as for loose files (before, it was read twice, doubling every
  item); a loose script in a subfolder of `game/`, which the walk does
  not read, no longer hides the archived script it shadows; archived
  scripts follow `--files` as loose ones do, and a loose `.rpyc` is no
  longer also read as script text; looking up a game's archived
  pictures and sounds is much faster (one large game's walk went from
  over 5 minutes to under 40 seconds).
- **Upgrading:** a folder you keep as converted needs nothing. Converting
  a Ren'Py game again with this release may give a different folder:
  the converter numbers items in story order, so in a game with `extend`
  lines or with archived `.rpy` and `.rpyc` pairs, fewer items come out
  and the items after the first change get new ids, and a speaker
  defined with `_()` gets its display name in place of what it had. A
  reader's saved place, seen items and bookmarks follow item ids, and
  the manifest's `voices` follow speaker names, so check both before
  shipping a converted game again under the same `storyId`.
- `check-game.mjs --lang TAG` walks a game with that language shown and
  reports the lines it met that showed the original (no translation)
  or were stale; `openGame`'s `language` option does the same in a test
  script (CREATE.md, "Testing your game").
- `tools/assemble_folder.py` carries `lang/` into the folder readers
  get, writing a missing `lang/<tag>.js`, and ships a language's
  recorded lines as their scripts, leaving the audio files out as for
  every track; `tools/upgrade_folder.py` leaves `lang/` as it is and
  refreshes `lang.schema.json`, the language files' schema copy for an
  author's editor, which assembly leaves out (docs/packaging.md).
- The route pill on an ending no longer covers the end card: it sits
  just below it at every window size.

## 1.10.1 (2026-11-17)

- Tests on the `webkit` engine (check-game, `openGame`) no longer lose
  clicks and drags when the computer's own mouse button is down while
  they run: the WebKit helper now reports only its own simulated
  button to the page.

## 1.10.0 (2026-11-17)

- A test-only trace of every screen the player shows: with
  `window.KINETIC_TEST_TRACE` set before it starts, the player records
  each item, choice screen and end card, skipped items included, in
  `window.__kineticTrace` and as `kinetic:item` events.
- The testing library reads that trace: `openGame(folder, { trace: true
  })` turns it on, and the game's `trace()` returns the records since
  the last call, so a test can check every item a skip or a Play all run
  passed. It refuses a folder whose player is too old to keep a trace,
  saying so.
- check-game's `--trace FILE` writes every record of its walk to FILE,
  one JSON object per line, and its summary says how many it wrote.

## 1.9.1 (2026-11-16)

- CREATE.md, README.md and docs/packaging.md no longer describe spoken
  lines on Windows as still to come: the Windows program has them since
  1.9.0, on a PC with an NVIDIA card.

## 1.9.0 (2026-11-16)

- Spoken lines: a game can give its characters voices, and the reader's
  computer speaks each line in its speaker's voice, generated while they
  read, in the Mac app and the Windows program. A reader opts in with
  **Download voice model** in the Voice row of the Esc screen's
  Volumes... sheet, a one-time download shared by every Kinetic game on
  the computer: about 3.3 GB on a Mac (Apple silicon, macOS 14 or
  later), 6.8 GB on Windows. The row's ? explains it, and once the model
  is in, the row holds the Voice slider with a small **remove voice
  model** button. Voice volume 0 asks for no lines. Lines are made at
  about half their length, the next ones ahead of the reader, and kept
  so a reread is instant. Auto-forward waits for a line still being
  made, up to 20 seconds. Thoughts are spoken in their speaker's voice,
  lines with no speaker in a narrator voice, and a recorded voice line
  always plays instead. A browser plays such a game silently. On
  Windows, spoken lines need an NVIDIA graphics card (driver 570.65 or
  later); on any other PC the download button is greyed out and its ?
  says why.
- The Volumes... sheet shows a slider only for the sound a game has
  (music, effects, voice), and a game with no sound at all has no
  Volumes... button. Dragging a slider out of the sheet and letting go
  no longer closes it.
- New optional manifest fields `voices` and `narrator` give each speaker
  a reference clip to clone (docs/content-format.md, "Voices"). The
  validator checks their files and scripts and warns about a voice nobody
  uses. `tools/assemble_folder.py` ships the clips' scripts and leaves
  the clips out, as for tracks. Older players ignore both fields.
- `tools/cast_voices.py` casts the voices: `design` makes several takes of
  each character from a written description (Qwen3-TTS VoiceDesign, on an
  Apple silicon Mac, with its packages in a separate `.venv-voice` from
  `requirements-voice.txt`) and a listening page, `pick` ships the take
  you chose and writes the manifest, and `record` ships your own
  recording. CREATE.md has a new section, "Giving characters voices".
- `fixtures/voice-demo`, built by `fixtures/build_voice_demo.py`, is a
  short story with two characters and a narrator to try spoken lines on.
- `tools/record_lines.py` records every line that would be spoken live,
  with the same engine the apps use, as mono Opus in WebM (16 kb/s by
  default) and writes them into the game as recorded voice lines, so a
  reader needs no 3 GB voice download: about 0.8 GB for a 75-hour game.
  It resumes after an interruption, and a rerun after edits records only
  the lines that changed and removes the recordings no item uses.
  CREATE.md has "Recording the lines".
- In a game app (the Mac app, the Windows program) no text on the Esc
  screen names a browser any more: Progress's help reads "Saved as you
  read. Export and Import carry it to another device.", and the Import
  button, its confirmation box and its failure notice speak of the
  progress saved here. The browser tab keeps its words.
- **Upgrading:** nothing is needed for a game without voices. To give a
  game voices, upgrade its player (`tools/upgrade_folder.py`), cast the
  voices, and either build the Mac and Windows apps again or record the
  lines with `tools/record_lines.py`.

## 1.8.0 (2026-11-15)

Release basics.

- Kinetic is MIT licensed (`LICENSE`). The notice travels in what an
  author ships: every built `app.js` and `index.html` opens with it, the
  Mac app carries it in its Resources and its Get Info line, and the
  Windows program in its resources beside the Go runtime's BSD notice.
  An author owes nothing beyond shipping the files as built.
- Kinetic's version is easy to find: small and dim in the bottom-right
  corner of the Esc screen, below the sheet (`Kinetic 1.8.0`), at the
  top of `app.js` and `index.html`, from `--version` on
  `kinetic-extract`, `kinetic-media`, `check-game.mjs` and the `tools/`
  scripts, and in check-game's first line, which names the folder's
  player version (`unknown` for an older player). Built apps record the
  version that built them.
- A game can state its own version: the optional manifest field
  `version` (plain text, 1 to 40 characters) shows after the title on
  the Esc screen, smaller and dimmer. kinetic-extract fills it from the
  Ren'Py `config.version` string, or from `--game-version TEXT`. Older
  players ignore the field.
- Editors can check a `manifest.json` as you type: the manifest accepts
  a top-level `"$schema"`, and kinetic-extract writes a copy of the
  schema, `manifest.schema.json`, beside the manifest and points at it.
  `tools/assemble_folder.py` leaves the copy out of the folder readers
  get. docs/content-format.md, "Schema version", says when
  `schemaVersion` changes.
- `tools/upgrade_folder.py <folder>` upgrades a game folder's player in
  one step: it copies only `index.html` and `app.js` from the built
  player, refreshes the folder's schema copy when it has one, runs the
  validator and prints `Kinetic <old> -> <new>`. It never touches
  `manifest.json`, `manifest.js` or the apps, and refuses a built player
  that is missing or of another version than the checkout (run `npm run
  build`).
- This changelog.
- **Upgrading:** use `tools/upgrade_folder.py` in place of copying the
  player files by hand. To show a game's version, add `version` to its
  manifest or convert it again. To have your editor check a
  hand-written manifest, copy docs/content-schema.json into the folder
  as `manifest.schema.json` and add `"$schema":
  "./manifest.schema.json"` (CREATE.md, "Manifest").

## 1.7.0 (2026-11-15)

Video loops at a file's end in WebKit.

- In Safari and the Mac app, a video whose pass runs to the end of its
  file loops every time, as in Chrome; before, it looped once and then
  stayed on its last frame. A range that ends past the last frame
  completes at the file's end.
- A camera view stepped to from a video held at its file's end plays
  from the view's start.
- A video held at its end stays held when the Esc screen or the branch
  map closes over it (WebKit replayed it from the start).
- A video with a loop count, opened with `#start=`, plays all its
  passes.

## 1.6.0 (2026-11-14)

Video segments.

- A video item can list `segments`, the camera views one file holds
  (CREATE.md, "Camera views in one video: segments"). After the item's
  last line, Space steps through the views before moving on; Left and
  Right step to the next or previous view without leaving the item, and
  each step shows "View n of m". The Esc screen lists the arrow keys.
- check-game walks segment steps, printing each as a step of its own.
- In WebKit a loop back from a file's end no longer restarts the video
  from 0.

## 1.5.0 (2026-11-14)

check-game for large games.

- check-game's media check runs in parallel after the walk, printing
  progress; `--no-media-check` skips it. It covers every file a shown
  item uses (later animation frames and sound included), and its summary
  says what loaded during the walk, what was checked after it and what
  was never requested.
- A file that fails to load says why: not found, could not decode, not
  readable, or a symbolic link out of the folder.
- `--until ID` walks to that item and reports what the span from the
  start left unshown.
- The validator warns about items that no play-all reading from the
  opening ever shows.
- **Upgrading:** a symbolic link out of the game folder now fails
  check-game on both engines, since the Mac app cannot read through
  one; copy or hard-link those files into the folder instead.

## 1.4.0 (2026-11-14)

Sound.

- Games can have sound, all optional: music that crossfades, ambience
  loops (several at once), one-shot effects, voice lines that hold
  auto-forward until they end, and a video's own soundtrack in step with
  the clip, lowering the music. What plays follows the reader's path,
  through the wheel, jumps and skip too.
- Readers get `v` for sound on or off, and a Volumes box on the Esc
  screen with Music, Effects and Voice sliders, shown only in a game
  with sound. In a browser, sound starts on the first key press.
- kinetic-extract converts a Ren'Py game's sound (`play`, `queue`,
  `stop` and `voice` on every channel, and audible video soundtracks).
  Voice lines no longer become dialogue, and a menu with sound
  statements in a choice block now converts. `kinetic-media ship` takes
  sound files too.
- Each sound file ships with a small script holding its bytes
  (`<file>.js`), so sound plays in a folder opened from disk; looping
  tracks move to a format that loops without a gap. The validator
  checks sound, and `tools/assemble_folder.py` writes a hand-written
  folder's missing scripts.
- `fixtures/audio-demo`, a guided tour of sound, with a listening
  checklist in docs/verify-player.md. Automated test browsers make no
  sound.
- A very large game (around 160,000 items) no longer stops answering
  keys in Chrome.
- **Upgrading:** convert a Ren'Py game again to get its sound. Rebuild
  a game's Windows program (`tools/build_apps.py --windows`) so it can
  play sound from launch; the Mac app needs no rebuild.

## 1.3.1 (2026-11-10)

Game apps, a simpler branch map, large-game checks, poster checks.

- `tools/build_apps.py` adds a Mac app (`--mac`) and a Windows program
  (`--windows`) to a game folder, each playing the game in its own
  fullscreen window; `tools/assemble_folder.py` takes the same flags.
- The Esc screen gains Exit and a Fullscreen | Window switch, in the
  apps and in a browser. Keys held with Cmd, Ctrl or Alt are left to
  the browser or the app.
- The branch map has two views, Full size (scrolls up and down) and Fit
  (the whole map), switched with F. It wraps into bands like a score,
  with route lines spaced evenly.
- Test a built game with no window: `check-game.mjs` and the `openGame`
  library walk it in WebKit or headless Chrome, to the story's end, with
  a coverage summary, `--start-at` and `--until`.
  `index.html#start=<id>` opens a game at an item.
- `kinetic-media posters` checks that each video item's poster is the
  frame at its start, `--fix` ships the right ones, and `--items` limits
  both to listed items; `validate_content.py --ledger` warns about such
  posters.
- Saving progress costs the same however much has been read, so very
  large games stay quick. Also fixed: auto-forward on restored and
  stopped items, Tab and `a` on a choice screen, "Skip on" and "Skip
  off" pills, and images decoded ahead so WebKit skips smoothly.
- **Upgrading:** readers' progress moves to the new save layout on the
  first open. A reader who goes back to an older player of the same
  story, in the same browser, sees fewer items marked seen there;
  nothing is lost.

## 1.3.0 (2026-11-08)

A new look; routes that continue into the join.

- The Transit look: one grey ground with one gold accent, a contained
  Esc screen, and a transit-diagram branch map with larger nodes and
  lines that keep their width at every zoom. Bookmark cards drop their
  caption; hovering shows the time.
- A route's `result` can be `"continue"`: after its last item the story
  flows on into the decision's join, so several alternatives can lead
  into one shared scene without copying it.
- The mouse wheel steps back over unseen screens to the nearest seen
  one, so it no longer dead-ends after a route grows, items are
  inserted or `u` jumps ahead.
- Fixed: after a route is extended, "Return to main route" waits until
  the reader has read the new content.

## 1.2.0 (2026-11-07)

The branch map.

- `m` opens the branch map: every decision and route with the reader's
  marks, endings and a "you are here" marker. Click a reached decision
  or route to go there. Spoilers, off by default, hides the questions
  and route labels of decisions not yet reached.
- Bookmarks sit on the branch map as thumbnails at their place in the
  story: click one to continue there, delete with undo. The `t` screen
  and the `t` and `T` keys are gone.
- Map buttons and the bookmark delete button show their hints at once
  on hover or focus.
- `kinetic-media ship` and `rebuild` encode on parallel workers
  (`--jobs`, `--video-jobs`) with byte-identical output and progress
  lines; a large poster batch ran several times faster.

## 1.1.1 (2026-11-03)

- In Safari, picture bookmarks' thumbnails appear one by one at once,
  instead of all together after a pause, in a game opened from disk.

## 1.1.0 (2026-11-03)

Reproducible media; settings on the Esc screen; a story-order wheel.

- Converted media is reproducible: the same game gives the same bytes
  on any machine, with pinned tools that pass a self-test. Each file is
  named by its content (`media/<h[:2]>/<hash>.<ext>`), stored once, and
  a ledger records how it was made. Images ship as lossless JPEG XL
  when that is smaller and exact; video posters are lossless.
- `kinetic-media ship` converts a list of media without parsing a
  story, for your own converter; `kinetic-media rebuild` verifies or
  reproduces a folder's media from its ledger and the original files.
  `--decoder MODULE:FUNC` hooks in game-specific decoding, a cache makes
  re-runs encode nothing, and several episode projects convert into one
  game.
- Videos follow one measured rule: kept as they are when Safari and
  Chrome both play them, remuxed when only the container fails, and
  re-encoded to H.264 MP4 otherwise.
- Settings live on the Esc screen beside the keys, laid out in a grid
  (`c` is retired). The bookmark list is a grid of large cards that
  opens at once.
- The mouse wheel walks the story in story order, following the route
  picked last at each decision, and `e` goes to the furthest point
  read. Saves migrate by themselves.
- Long choice lists scroll, and the arrow keys and Enter reach every
  route. Fixed: nested routes that share an ending complete the outer
  route too, and the route pill never covers a choice screen.
- **Upgrading:** run `tools/setup_media_tools.py` once before
  converting; the converter refuses to start until it passes. Folders
  converted earlier still play; convert or ship again for the new media
  layout, a ledger and lossless posters (CREATE.md, "Regenerating JPEG
  posters as lossless ones").

## 1.0.0 (2026-11-02)

The first release: a browser player for kinetic visual novels, opened
from a folder on disk with no install, server or network.

- A game is a folder: `index.html`, `app.js`, a `manifest.json` (with
  its `manifest.js`) and the media. Images, animations and videos fill
  the screen; videos take a loop count, a display duration, a playback
  range with its own poster, a loop restart point and a minimum play
  time. Dialogue with speaker names, thoughts and narration show over
  the picture.
- Branches: decisions with routes that continue, return or end, nested
  decisions, and "Return to main route". Play all routes is on by
  default, so every route plays with no interaction.
- Reading: Space, auto-forward (`a`), the mouse wheel back through what
  was seen, Tab to skip seen content, `e` to the end of what was read,
  `u` to the next unseen content, `h` to hide the text, bookmarks with
  thumbnails (`b`, `t`), a settings screen (`c`) and key help (Esc).
- Progress saves in the browser under the manifest's `storyId`, so
  moving the folder keeps it; it can be exported and imported between
  browsers.
- `kinetic-extract` converts a Ren'Py project (`.rpy`, `.rpyc`, `.rpa`),
  making menus into branches where their shape is clear;
  `tools/validate_content.py` checks a folder, and
  `tools/assemble_folder.py` puts the player beside the content.
- Not yet: sound, title or menu screens, windowed play.
