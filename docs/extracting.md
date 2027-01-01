# Extracting from the real corpus

Survey and per-game log for docs/plan.md Phase 11. The corpus lives
under the corpus root that AGENTS.md names: two category folders (each
with status subfolders such as complete, ongoing, abandoned and waiting
for updates), a studio's folder, and two `.app` bundles at the top
level. The volume is read-only and slow: targeted listings with
timeouts, never recursive greps, never any writes there. No game is
named here: the sampled games are game A to game F, and a path under the
corpus root reads `<corpus>/<game A>.app` or `<corpus>/…/<game A>.app`.

Sampling rule: a few distinct packaging kinds (`.app` with `.rpy`
sources, loose project dir, compiled-only, `.zip` release), and once the
slice options exist, a few random slices per game (short contiguous runs
of items, not whole games). This file records the survey facts that
picked each slice, and the Results section holds what that slice ran.
Five slices have run; after the bug-fix re-run four of them ship media
and the fifth — a patch overlay whose assets live in another package —
extracts, validates and plays as an honest empty folder.

## Sampled games

| Game (where under the corpus root) | Kind | Script source | Asset archives | Notes |
| --- | --- | --- | --- | --- |
| A: an `.app` in a category's status subfolder (game at `Contents/Resources/autorun/game`) | `.app` + `.rpy` | `script.rpy` 204 KB (whole story, `label start` at line 125), plus `gui`, `options`, `screens` and one more `.rpy` | none | Loose `images/` dir (1044 entries, names contain spaces and audio); scenes referenced by literal file stems (``scene beach 00001``) with no `image` defs; one `menu:` |
| B: an `.app` in a category's status subfolder (same bundle layout) | `.app` + `.rpy` | `script.rpy` 17 KB + six numbered story files (`<part>0-5.rpy`) 111-246 KB (14 `.rpy`, each with stale `.rpyc`) | none | Loose `images/`, `gui/`, `audio/`; story split across the numbered files (filename order matters) |
| C: a patch folder (`a1`) beside a game's main `.app` in a status subfolder | loose dir + `.rpy` | one small `.rpy` three folders down (`.rpyc` alongside) | none | A patch overlay: only script files, assets stay in the main `.app` game dir, so assets resolve only when run against it |
| D: an `.app` in the studio's folder (same bundle layout) | compiled-only (`.rpyc`) | 12 `.rpyc` (`script.rpyc` 332 KB, `02/03.rpyc` 313/629 KB) — no `.rpy` | none | Loose `images/`, `gui/`, `videos/`, `audio/`; needs vendored unrpyc, then parses like any source |
| E: an `.app` at the top level (same bundle layout) | archive-only (`.rpa`) | no `.rpy`; `scripts.rpa` 46 MB holds the script sources; one 910 B patch `.rpyc` on disk | 6 `.rpa`: `images.rpa` 6.9 GB, `videos.rpa` 1.3 GB, two more of 430 MB and 408 MB, `audio.rpa` 241 MB, `scripts.rpa` 46 MB | The hardest case: every asset and the scripts themselves need the `.rpa` reader before a slice is possible |
| F: a `.zip` in a category's status subfolder | `.zip` release | inside the archive: `game/script.rpy` 1.6 MB (+ stale `.rpyc`) | none inside (2.8 GB, 9332 files, all loose) | Standard PC Ren'Py layout; per plan, unpack to a scratch dir before extracting |

Surveyed but not sampled: one `.zip` is an Electron build
(`locales/*.pak`, no `.rpy` anywhere in the archive) — not Ren'Py,
excluded. Game H is a loose project with 4 `.rpa` and no top-level
`.rpy`/`.rpyc` (scripts inside the archive, like game E). One episode's
`.app` of a game released in episodes (game I) has `.rpy` sources, but
its top-level ones are updater stubs; the story lives in two
subdirectories of `game/`, which the parser's `game/*.rpy` glob does not
see. Game J, an `.app`, keeps scripts in 5 `.rpa`. A 16 GB `.rar`
release was not unpacked.

Presence facts across the samples: no `.rpak` was found in any game
directory checked (four checked), so unrpak support stays conditional on
the corpus producing one; `.rpa` appears in game E (6), game J (5), and
game H (4); `.rpyc`-only projects (game D) keep all assets loose on
disk, while archive-only projects move even the `.rpy` sources into
`scripts.rpa`.

Statement census (cheap one-script scan, game A's `script.rpy`):
1013 `scene` + 1013 `with` transitions, speaker dialogue dominates
(the top three speakers have 1169, 431 and 252 lines), `pause` 71,
`play`/`stop` audio 50/44, 9 `image` defs, 3 `menu:`. No exotic custom statements — the gap is
dynamic scene names that bypass `image` definitions, which the ledger
already reports as "image not defined".

## Slice support

The CLI gained `--label NAME` (start the walk at that label, then
follow the story from there: The walk follows labels, below),
`--max-items N` (stop after N items), and `--files GLOB` (restrict the
walked scripts: Which scripts are walked, below). Smoke runs
(2026-02-13):

- fixture: `kinetic-extract fixtures/renpy_demo .tmp/slice-demo --label
  inside --max-items 3` → exit 0, 3 items (image 2, text 1), valid
  manifest;
- corpus: game A with `--files script.rpy --label start --max-items 5`
  → exit 0, 5 items (image 5, media shipped 0 — scene
  names are unresolved dynamic references; item slots and sources are
  recorded in the ledger).

### Which scripts are walked

One function decides it, `walked_scripts` in
`converter/kinetic_extract/parser.py`, and both the story walk and the
translation identifiers (Translations, below) use it, so a script the
walk does not read neither hides another nor feeds identifiers
(docs/plan.md Phase 56 item 9d):

- **In scope**: every loose `.rpy` and `.rpyc` file under `game/`, at
  any depth, and every `.rpy` and `.rpyc` member of the `game/*.rpa`
  archives, at any depth, as Ren'Py loads every script under `game/`
  (docs/plan.md Phase 57 item 4b). `tl/` is never in scope: its scripts
  are translations (Translations, below), never story flow. A file or
  folder whose name starts with `.` is not either, as Ren'Py's loader
  (`walkdir` in `renpy/loader.py`) skips it. Before item 4b only the top
  level of `game/` and the loose files `--files` reached were in scope.
- **One source per path**: a loose file in scope beats an archive member
  with the same key, an earlier archive (in name order) beats a later
  one, and a `.rpy`, loose or archived, beats the `.rpyc` with the same
  path, which may be stale. The ledger lists what lost: `rpycIgnoredTwins`
  for a loose `.rpyc`, `rpaIgnoredTwins` for a member, with the reason.
- **`--files GLOB` chooses** among those: a `.rpy` whose path matches
  GLOB, and a `.rpyc` whose path matches GLOB with a final `.rpy` read
  as `.rpyc`, so `--files "*.rpy"` and `--files script.rpy` also take a
  compiled script that has no `.rpy`. A pattern ending in `.rpyc`
  chooses only compiled scripts, and one with no script extension
  (`cred*`) chooses both kinds. Loose files match as a glob from
  `game/` (`*` stays in one folder, `**` crosses folders); archive
  members match on their key or on their file name (`*` crosses
  folders), so `--files "*.rpy"` takes every archived script but only
  the top-level loose ones, and `--files "**/*.rpy"` takes the same set
  as no `--files` at all. A loose script `--files` leaves out still
  beats an archive member with its key, which is then not walked
  either. The `.rpy` that beats a chosen `.rpyc` is looked for whatever
  `--files` says.

The chosen scripts are parsed in file-name order (loose `.rpy`, loose
`.rpyc`, then archive members, sorted by file name with ties in that
order). Every one of them is read for definitions (`image`, `define`,
Characters, `define audio`, channels, screens), whether or not the story
reaches it; the story itself is read as the next section says.

Every script, and every `tl/` file, is read into lines as Ren'Py's lexer
reads it (docs/plan.md Phase 60 items 2 and 2b): lines end only at `\n`,
`\r` and `\r\n`, never at a form feed, `\x85`, U+2028 or the other
characters Python's `splitlines` breaks at, so line numbers (and the
sources and translation identifiers made from them) match Ren'Py's; a
line's depth comes from its leading spaces and tabs, and any other
leading whitespace, such as the non-breaking spaces (U+00A0) some
editors write, is skipped as Ren'Py skips it.

### The walk follows labels

Ren'Py runs a game from `label start`, and so does the walk
(`kinetic_extract/flow.py`, docs/plan.md Phase 57 item 4e). Before it
the walk joined the scripts in file-name order, so lines in scripts the
story never runs (a developer script, a minigame) became items, and a
game whose story order differs from its file order read out of order.

- **Order**: from `label start` (or `--label NAME`) on through the
  statements of its file; past the end of a label's block into whatever
  follows in the same file (fall-through); to a `jump`'s label, wherever
  it is defined; into a `call`'s label and back to the statement after
  the call at its `return` or at the end of a file. `call x(args) from
  y` calls `x`, its `from` clause on the call's line or alone on the
  next (Say statements, below). Local labels (`label .x`, `label g.x`) and named menus
  (`menu name:`) are labels too, as are literal `$ renpy.jump("x")` and
  `$ renpy.call("x")`. The end of a file returning is a deliberate
  difference: in Ren'Py, falling off the end of a file inside a call
  ends the game, while the walk keeps the content after the call. The
  walk keeps the call stack (docs/plan.md Phase 60 item 9l): a `return`
  inside a called label goes back after its `call`, in a menu's choice
  too, so only a `return` with no call under way, in the main flow,
  ends the story.
- **Each statement once, but for calls**: a label a jump reaches a second
  time is not walked again. The jump ends that path there (a loop back, or
  a scene two paths share, is read once, as the converter's routes rejoin
  the line they left). A label called again is read again at that call,
  as Ren'Py plays it ("Labels called again", below). The ledger counts
  the rejoins and the calls that read nothing again.
- **Labels a mod redirects** (docs/plan.md Phase 68 item 16c;
  `label_overrides` and `with_label_overrides` in parser.py): a mod that
  sets `config.label_overrides` makes a `jump` or `call` of one label
  play another, and the walk follows it as Ren'Py does. The mapping is
  the one init leaves: `config.label_overrides = {...}` (on one line or
  several), `config.label_overrides["a"] = "b"`, its `update({...})` and
  `del` of an entry, at an `init python` block's top level or in a
  `define`, run by init priority, then in file order. An entry set
  inside a function, a class or an `if` runs only when the game calls it
  and is not read. Each `jump` and `call` of label flow, a literal
  `renpy.jump` and `renpy.call`, and a screen's `Jump`, `Call`, `Start`
  and `Replay` naming a label the mapping holds names the label it
  plays. Ren'Py looks a name up once, so a mod wrapping a scene
  (`"dawn": "dawn_new", "dawn_old": "dawn"`) plays its own label from
  the story's `jump dawn` and the scene from its own `call dawn_old`,
  not its label again. Falling into a label from the one above it is no
  lookup and is not redirected, nor is a computed name. A label an entry
  replaces that no entry plays and nothing falls into, and a label only
  such a label leads to, is dropped as `dead code` (Coverage of the
  script), not a gallery copy of the mod's version. The ledger's
  `labelOverrides` lists each entry honoured (`label`, `plays`,
  `source`, `sites`: the jumps, calls and actions it redirected) and the
  summary prints `label overrides: N honoured, M jumps, calls and
  actions redirected`. Before, the mapping was not read: the walk played
  the labels the mod replaces, never its own. A `start` entry is not
  followed: the walk still starts at `label start` (or `--label NAME`).
- **`pass`**: a `pass` in label flow (a label's body, an `if` arm, a
  menu's choice block) is passed over with no item and no report, as an
  empty choice block is (docs/plan.md Phase 68 item 2b; before, it was
  reported `unrecognized statement: pass`). A block holding only `pass`
  is an empty block: an arm or choice with nothing of its own.
- **Forks**: an `if`/`elif`/`else` chain the converter does not read as
  a condition (Conditions, below), a `while`, and a menu that
  does not become a decision keep their blocks skipped, as before, but
  the jumps and calls inside are followed: each block's in turn, up to
  the statement every block reaches (the fork's immediate
  post-dominator in the script's flow), then that statement once. So
  alternatives that rejoin read one after another and then the shared
  rest, as the file-order join usually read them; an `if` with no
  `else`, and a `while`, also go on past the fork. A label inside such a
  block is a place a jump can land. A menu that becomes a decision is
  read as the next item says, and a chain read as a condition as a menu
  is (Conditions, below).
- **Menus** (docs/plan.md Phase 60 item 4): a menu of two or more
  choices becomes a decision (Branches, in docs/content-format.md). The
  menu block is read as Ren'Py's parser reads it (item 9o): a choice is
  a string, `"x":`, `'x':` (any of Ren'Py's quotes, an `r` prefix too),
  with arguments or not (`"x" (badge=1):`), with a test or not (`"x" if
  cond:`); the first caption (a string on its own line, or a head's
  `menu "x":`) before the choices, or a say menuitem (`e "Which one?"`)
  anywhere in the block, before, between or after the choices, as
  Ren'Py's parser takes one (item 9o4c: before, one after a choice was
  passed over), is the prompt (cut at 199 characters, the format's limit on a prompt; a
  line laid out for it, below, keeps it whole, item 9o3d; the cut keeps
  its text tags whole, item 9o3f: it never falls inside a tag, a `{{`,
  `[[` or `[name]`, moving back to before it, and a tag open there that
  the caption closes later, `{b}` or `{color=...}`, is closed at the
  cut, within the 199; before, a plain cut could leave `{b}` open or
  `{color=#ff8` unended, which the validator warns of), and a menu
  with neither gets the converter's words, `What
  happens next?`, in the base language (each language file its own
  language's words, as the condition phrases are: Conditions, below;
  item 9o3: before, English everywhere); a later caption, `set`,
  `with`, a `$` line and `pass` are passed over (the `branchDetection`
  note lists them). A conditional
  choice is a route like any other, labelled with its condition in
  words, as a chain's routes are (Conditions, below): `Kiss her (love 3
  or more)`, `Greet (met is set)`, `Ask (If you chose: Wave)`; a test on
  a variable the menu's own choices set (a hub asking each question
  once) is worded by the test alone, `Ask (asked is not set)`, and one
  the converter does not read is `Gamble (not always offered)`,
  reported `menu choice condition not worded (why)`. A label over 119
  characters, the format's limit on a route label (a choice's text, or
  the converter's words for it or for a chain's arm, which then end
  with `…`), is cut there with its text tags whole, as a prompt is
  (item 9o3g: before, a plain cut could split a tag or leave one open),
  and so are those words in each language file. In each language
  file the choice's text comes from the `strings` block and the
  condition is in that language's words; a choice over the limit is
  looked up there by its whole text and its translation cut as the
  English is, then put in the words as it is in English, in its own
  label or in another menu's or chain's `If you chose: ...` (item 9o3h:
  before, the cut English was looked up, so such a label was never
  translated); the `branchDetection` note
  says which choices are offered only on a condition. A menu of one
  plain choice is no decision (item 3): its caption, if any, and its
  choice text become narration lines where the menu stood, translated
  from the language's `strings` block, and its block is read on as
  label flow (unless a countdown runs over it: A timed choice's
  time-out, below); a lone conditional choice stays linear, reported
  `fewer than two choices`, its block's lines kept in a row. In a
  decision's menu each choice block is read as label flow: its lines,
  audio and nested menus, a `label` (Ren'Py flows through it, and a jump to it
  from elsewhere lands there), its `$` lines (assignments are kept on
  the menu's record for conditions; they change nothing here) and the
  `jump`, `call` or `return` it ends in. The walk reads each choice's
  path in turn up to where the choices meet, then that join once, as for
  any fork; the join is the post-dominator of the choices that do not
  loop back to the menu, read past each choice's own block, or, when one
  choice ends the story, where the others meet. When one ends the story
  or goes back and another goes on further out, to where a menu around
  this one meets, the choices meet at the first place every way there
  passes (docs/plan.md Phase 69 item 8b): "Wait" jumps to the lane, where
  the enclosing menu's choices meet, and "Push" and "Climb" read on at
  the locked gate, so all three go on at the lane and the gate is a scene
  the two share (Shared tails, below). Before, the choices met at the
  gate, and the one going past it rejoined content read elsewhere, or
  ended the story where it lay in a menu nested further in. A join is
  never a line inside one of the choices, nor in a menu nested there:
  where the only way on is a nested menu's choice, they meet past both
  menus. Nor does it move to where no choice has shown anything yet.
  Where one choice of a nested menu falls through a scene into the one
  another jumps to, they meet at the second, the first scene read in that
  choice's route alone. It is read through
  returns (item 9l): a choice leaving a called label by its `return`
  meets the others in the caller, past the `call`. So a menu whose
  choices `call` scenes that `return` (`call lake from _call_lake`) is
  a decision whose routes are the scenes, joining after the menu; a
  menu at the end of a called label, whose choices meet at its
  `return`, joins at the caller's line after the `call`; and a choice
  that returns early beside one reading the label's last lines meets it
  back in the caller. A join that only returns (nothing shown between
  it and the `return`: a sound or transition there is still laid out,
  after the decision) is where that `return` goes on, through as many
  calls as return at once (item 9o2f): so the menu of a label called at
  the end of an `if` arm or a menu choice (`if x: call talk` / `else:
  "line"`, `talk` a stat choice whose choices `pass` to its `return`)
  continues where the enclosing decision does, its routes
  `"continue"`, and a menu in a label called from one of its choices
  goes on where it does. Before, the join was the `return` itself,
  whose path reached the end of the enclosing route with no item of its
  own: a pure choice whose routes were `"ending"`, where Ren'Py goes
  on. So does a menu nested in a choice of a called label's menu whose
  choices meet past the `call` (one reads on to the label's `return`,
  another `return`s or jumps to a label that does), its own choices
  meeting at a `return` of that label with nothing shown between (the
  menu ends the choice's block and the block falls through to the
  `return`, or it is the label's last menu, past the nested one, or it
  is in a label the choice calls): it meets where the enclosing menu
  does, past the `call` (item 9o2k: before, the enclosing menu had
  already taken the call's continuation, so the join stayed at the
  `return`, a pure choice whose routes were `"ending"`). Another choice
  of the enclosing menu stopping at that `return`, which the nested
  menu's join passed, meets the others there too, so the enclosing menu
  is a decision where before it stayed linear, that choice rejoining
  content read elsewhere. Any decision
  whose join's path reaches an enclosing menu's join before an item of
  its own (past a `call` of a label that shows nothing and a `return`
  that goes on there, or by a `jump` there, in a called label or not)
  takes that menu's `continueAt` too (item 9o2k: before, a pure
  choice). Neither applies when the walk lays out
  more of the enclosing route after the decision (what follows an `if`
  it does not convert, say): going on past it would leave that never
  shown, so the decision stays as it was. The join
  stays at the `return` when the call sits in a block of an
  `if` the walk does not convert (Forks, above) whose other blocks the
  walk reads after it: they return there too, and the caller's next
  statement comes after them all. Nor does it go past the end of such a
  block in the caller to where the `if` goes on: the `if`'s other
  blocks are laid out in between, in the same route. The join stays at
  that block's end, but when the `if` has no other block the walk
  reads anything in (no `else`, or one whose lines it does not lay
  out), the join's path goes on from there to where the `if` goes on,
  which the walk lays out next, as it goes on past an `if` met after
  the menu (item 9o2h: `if persistent.seen: call talk` then `"After."`
  continues at `After.`; before, the path stopped at the `if`'s join, a
  pure choice whose routes were `"ending"`). A join at a block's end
  (here, or a menu nested at the end of a choice whose enclosing menu's
  choices meet elsewhere, past a `return`) has no line of its own: it
  is named by the statement it goes on to, which its routes continue
  at, and one at a file's end by its file (`the end of
  game/script.rpy`; item 9o2h: before, only a join item 9o2f follows to
  the caller was; any other read as no join, a pure choice whose ledger
  note said `reaches the join at ,`). What a choice's
  path reads is its route, and its `result` is how the path ended: at
  the join `"continue"`, back at the menu (its label, a named menu, a
  label that reaches it with no line between, or content already read
  from which straight-line code reaches it: the question before a
  refusal, re-read but not laid out again) `"return"`, at the story's
  end `"ending"`. The last choice reaching the join is the
  `continuingRoute`, and the first item the join's path reaches the
  `continueAt`, past a `call` of a label that shows nothing, an `if`
  the walk does not convert whose blocks show nothing, and an `if`
  chain straight after the menu that stays linear for a reason of its
  own (it shows nothing, say: the `continueAt` is then its first line).
  An `if` chain straight after the menu whose choices decide it is no
  decision of its own: each choice goes on through its arm ("Conditions",
  "A test straight after its menu"). Any other that becomes a decision
  gets a line before it, the converter's words, which is the menu's
  `continueAt`, as past a `return` (below; item 9p: before, it stayed
  linear, "follows the menu with no line between", its arms read in a
  row; until docs/plan.md Phase 69 item 6 one with an arm that leaves it
  by a `jump`, `call` or `return` still did). A
  menu or `if` chain the join's path meets past such a
  `return` or `if` before any item stays a decision itself and gets a
  line before it, which is the decision's `continueAt` (below; Phase 60
  item 9o2b: before it the decision was a pure choice and the menu hung
  off its last route), and so does one that is a join in the caller,
  reached through the `return` its choices cross: a join item 9o2f
  follows to the caller, as the walk past the `return` was, or one where
  choices that `return` meet past the `call` (item 9o2j: `call talk`
  then `if _return == 1:`, `talk` a menu whose choices `return 1` and
  `return 2`, gives the chain that line and makes it a decision the
  called menu continues at; before, the chain stayed linear, as one
  straight after the menu, its arms read in a row), and one past a join
  at a block's end, reached past that block as past an `if` that shows
  nothing (item 9o2h: read as straight after the join, a chain there
  stayed linear until item 9p, where before it was a decision of its
  own). One that stays linear for a reason of its own (a lone
  conditional choice, an arm leading back to its condition, every
  choice empty) gets no line and holds the decision, as a linear chain
  straight after the menu does: the decision's `continueAt` is its first item, or, when it
  shows nothing, the first item past it (item 9o2g: before it the
  decision was a pure choice there, its routes `"ending"`, though
  Ren'Py goes on into the linear menu); a menu
  nested in a route whose choices meet where the enclosing menu's do
  (a jump there, or falling through at the end of the enclosing
  choice's block, past statements that show nothing: a sound, a bare
  `with` or `pause`; a timed pause is an item, the nested menu's join)
  takes the enclosing `continueAt`, past its route's
  end (item 9o2i: before, such a statement was the nested menu's join,
  whose path met no item of its own, a pure choice whose routes were
  `"ending"`; the statements are laid out after the nested decision).
  When that enclosing menu or chain stays linear, its blocks' lines kept
  in a row, the nested decision goes on as those lines do: at the next
  block's first item, or, in the last block, past the enclosing join
  (item 9o2j: before, a pure choice whose routes were `"ending"`); when
  nothing is laid out there next because that join is where a decision
  enclosing the linear menu meets, with nothing shown between, it takes
  that decision's `continueAt`, as the lines in a row go on there, and
  so does a decision such a menu holds past a `return` (item 9o2m:
  before, a pure choice). A
  route with no item of its own before a menu nested in it (the
  choice's block opens with the menu, or jumps straight to a label that
  does) starts with one line, its choice text, translated from the
  language's `strings` block, and the nested decision hangs off that
  line (Phase 60 item 8c). A route holding a nested decision has
  that decision as its own content, so its choice text comes once,
  before the nested decision, never again after it; that holds too
  for a menu that becomes a decision only once the walk has read every
  route (a choice falling through to a called label's `return` another
  choice read first; item 9o2d). A menu whose
  choices all fall through meets right after the menu, so it continues
  there too; one with no item after its join (the story's end) is a
  pure choice, its routes `"ending"`. A menu straight after another
  decision's join, no item between (item 9o), gets one line before it,
  which is the earlier decision's `continueAt` and the menu's `after`:
  its caption, whole however long (translated from the `strings` block,
  a say menuitem from its dialogue block, the translation whole too; item
  9o3d: before, cut at 199 characters as the prompt is), else the
  converter's words, `Another choice
  follows.` (in each language file that language's words; its ledger
  note says so). A caption's line is narration; a say menuitem's is its
  speaker's, as the same say statement outside a menu: the speaker's
  name and colour, and the voice of a `voice` statement just before the
  menu (item 9o3b: before, narration). A menu with no caption that stays linear there offers
  no choice, so it gets no line: the decision goes on at its first line,
  as its lines are read in a row (item 9o3: before, `Another choice
  follows.` before lines read in a row); one that lays out no line of
  its own (each choice goes to content read elsewhere) keeps the line,
  which the decision goes on at. A menu or `if`
  chain that would hang off another decision's last item, no item since
  that decision closed, gets that line too, a chain the converter's
  words, and hangs off it (a chain that follows an earlier decision,
  whose route the player takes by the pick there with no choice shown,
  `Your earlier choice decides what follows.` instead; item 9o3): a
  shared span's last item (Phase 60 item
  9o2: the decision follows the span, not inside it), or the end of
  its last route (item
  9o2b: hanging inside that route, the decision would be offered from
  that route only, and a reading from the opening would stop there,
  showing nothing after it). When the earlier decision still waits on
  its join's path, past a `return` or an `if` that shows nothing, the
  line is its `continueAt`, so its routes go on into the decision as
  Ren'Py's do; else (its join has no item of its own, say the join's
  path ended before one and the walk went on elsewhere, to a computed
  jump's next candidate) it goes on at the line too (docs/plan.md Phase
  69 item 6: before, a pure choice, the line after its last route). A
  menu or chain that stays linear gets no line (past a
  `return` it holds the decision waiting there, above), and one
  opening a route with nothing of its own yet hangs off the route's
  choice text, as above. When the CLI withdraws the decision after the
  walk (an item of its span the asset pass dropped, or a `follows`
  rule: "Conditions"), its lines are read in a row, so its line in the
  converter's words goes too, its ledger item note `dropped with its
  decision, which was withdrawn` (item 9o3c: before, it stayed, saying
  a choice follows where none does): a decision that continued at it
  continues at the next item kept, and a cue on it moves there, as a
  dropped item's cue does. A caption's line stays, as Ren'Py shows it,
  and so does a line that is a kept decision's `after` or a route's or
  shared span's first or last item. A withdrawn menu whose caption has
  no line (it was not straight after a join, so the caption was only
  its decision's prompt) gets one before its first route, as Ren'Py
  shows the caption with the choices: the caption whole, a say
  menuitem its speaker's, translated as the line straight after a join
  is, its id the `after` item's with `-caption` and its ledger note
  `laid out as a line: its decision was withdrawn` (item 9o3e: before,
  the caption was gone). It is a full say line, as the line straight
  after a join is (item 9o3f: before, it took neither): the voice of a
  `voice` statement just before the menu plays with it, so that voice
  is no longer reported `voice before a menu: not converted` (its
  ledger note `voice at ... plays with it`; a decision kept, whose
  caption is only its prompt, still reports it), and a say menuitem's
  image attributes (`e happy "Which one?"`) change the picture on
  screen at the menu as the same say statement does outside a menu, the
  line that picture's item, shipped after the asset pass that withdrew
  the decision (a picture it cannot ship leaves a text line, Video
  policy, below); each
  route's first line repeats the picture the attributes leave after the
  line, the temporary ones gone (item 9o3g, below). The other cues
  before the menu play once, on the first route's first item (Reading
  Ren'Py audio, Menus; item 9o3g). The asset pass
  is what withdraws a menu; the `follows` rules withdraw
  chains, which have no caption. A chain the CLI no longer lets
  follow (the decision it follows withdrawn, or its join item dropped)
  is an ordinary decision, which the player shows as a choice: its
  line says `Another choice follows.`. The decision's
  `branchDetection` note says which: `opens right after a shared
  span's last item, which no decision hangs off`, `follows another decision's join, past a return
  or an if that shows nothing, with no line between` or `opens right
  after another decision's last item, which no decision hangs off`. A
  choice with
  nothing of its own (it goes straight to the join) is one line, its
  choice text, translated from the language's `strings` block. Every
  line made of a choice's text (this one, a route lead before a nested
  menu, a route left with nothing but a shared span's run) is the
  whole choice, however long, as Ren'Py shows it, translated by its
  whole text; only the route label is cut at 119 characters (item
  9o3i: before, the line was the cut label, and its translation,
  looked up by the cut English, was never found). So a
  menu every choice of which is empty and meets the others at the join
  (a stat choice: `"Be kind": $ kind += 1`) is a decision whose routes
  are its choice lines, all `"continue"` (item 9o); its note says `a
  stat choice`. So is one of whose empty choices one ends the story
  ("An ending inside a route", below). A route may
  hold any item (Phase 60 item 8b): pictures, ATL animations, videos
  and lines. A player before 1.15.0 shows a `text` item over the
  nearest earlier media item in the item array (a newer one follows the
  reader's path back: docs/content-format.md, "Text items"), so when a
  route after the first starts with a line said
  over the visual on screen at the menu and an earlier route showed
  another, that line's item repeats the menu's visual: the same
  picture, the animation played again, the video from its start (with
  its own sound), the last frame of an animation that holds it, or,
  for a video that holds it (a `Movie` that plays once), that video's
  `lastFrame` still as an image item (Phase 60 item 9n6: the same file,
  one ledger entry), with no transition; its ledger note says `repeats
  the visual on screen at the menu`, with `(its held last frame)` for
  the last two. A menu opening after a join whose routes left different
  pictures (below), with no picture shown since, has no one picture on
  screen: no route's first line repeats one, and the line is a `text`
  item over the picture the reader's own route there left (Phase 60
  item 9r2: before, each later route's first line repeated the last
  route's picture of that earlier decision, so every reader saw it).
  The walk reads each of its routes from those pictures. A say
  statement before the menu whose image attributes leave a picture no
  item before the menu shows, a say
  menuitem's (`e happy "Which one?"`, which Ren'Py says, then shows the
  choices over its picture) or a line's temporary ones (`e @ happy
  "..."`, which Ren'Py takes back before the menu shows), makes every
  route's first line repeat the picture Ren'Py has on screen after it,
  the lasting attributes kept and the temporary ones gone, whether the
  decision is kept or withdrawn (item 9o3g; its ledger note says
  `repeats the picture the image attributes of the say statement before
  the menu at ... leave on screen`): before, the routes were read over
  the picture from before the say menuitem, or the temporary one. A
  line with temporary attributes at a route's end goes back to its
  picture as well: the line after the join (or after a join's path
  ends, a lead line included) is said over the picture without them,
  as Ren'Py shows it, while the next route starts from the menu's
  picture, as every route does (item 9o3h: before, the line after the
  join kept the temporary picture). That holds for every route ending
  so, not only the last, and for the first line of a shared span a
  route goes on to (docs/plan.md Phase 65 item 4d: before, an earlier
  route's way back was dropped as the next route started, so the
  join's line, said over each reader's own route's picture, kept Eve
  happy after `e @ happy "..."` for a reader through it). Where every
  route meeting there then shows the same picture, that line is an
  image item of it; else it is a `text` item drawing each route's
  sprites over the picture the reader's route left, by the rules for
  say attributes there (Sprites and layered images, "At a join of
  different pictures", below), or, where one item cannot show it (Eve
  on that route only, or attributes that changed the scene's own
  picture), a line over each reader's picture as before, reported
  (`temporary image attributes at a route's end not shown at a join of
  different pictures: ...`). The same goes for the last route (item
  4e: before, where routes left different pictures, its picture went
  on the join's line for every reader, so a reader through another
  route saw it). The decision's
  routes read in a row, when it is withdrawn, still show the last
  route's picture there: the join's `text` item resolves to the item
  before it, the last route's line, and draws its sprites as they went
  back. Where one item cannot show each route's own, the last route's
  picture stays on the join's line, as those routes read in a row need
  it, reported (`... the line after it shows the picture the last
  route's temporary image attributes went back to on every route ...`).
  The picture on screen at a join is the one every route reaching it
  left (its own last picture, or its shared span's), or unknown where
  they differ (Phase 60 item 9r: before, the last route's), as the
  player shows each reader the picture their own route left. A say
  statement's image attributes there change the picture only when they
  give every one of those pictures the same one (`e happy` after one
  route left `eve casual calm` and another `eve casual sad` is `eve
  casual happy`), else the line stays a line over each reader's
  picture, its ledger note saying `image attributes ... ignored: the
  routes meeting here left different pictures on screen, which the
  attributes would change differently`; a `show` naming no image keeps
  the shown attributes only when they choose the same image for every
  one; a `show` or `hide` of a sprite there is a line with sprites over
  each reader's picture (Sprites and layered images, "At a join of
  different pictures", below); a picture named with a changing value
  is shown again only over a
  known picture; and the visual that resolved nowhere, whose lines are
  kept over the last one (Finding a script's files, below), is the
  routes' common one, else none. A menu kept linear reads its routes in
  a row and keeps the last route's picture. The ledger's
  `branchDetection` note for a decision gives each route's result and
  how the walk proved it (`reaches the join at game/script.rpy:58`,
  `jumps back to the menu`, `jumps back to the menu through its
  lead-in at game/script.rpy:40`, `reaches the story's end`), and its
  `continuingRoute` and `continueAt` or that it is a pure choice. A
  route whose path left a called label by its `return` says so
  (`reaches the join at game/script.rpy:12 through a return to its
  caller`). A decision a menu or chain kept linear holds (above) also
  says where it continues, as its join names the statement its routes
  reach: `its join leads into the if chain at game/script.rpy:9, which
  stays linear, so it continues at line-008 (game/script.rpy:10) as
  that if chain's lines read in a row`, or, for one nested in a block of
  such a menu, `its choices meet where those of the menu at
  game/script.rpy:20 do, which stays linear, so it continues at ...`
  (item 9o2m).

  **Shared tails** (Phase 60 item 9i): content that two or more choices
  of one menu go on to before the join (a failure scene two choices
  jump to, say) is laid out once, as a `shared` span of the decision
  (docs/content-format.md, "Branches"), after its last route and before
  its `continueAt`. The span is the run from the label the choices
  reach up to where it goes next, and its `result` says where:
  `"continue"` at the join, `"ending"` at the story's end, `"return"`
  back to the menu (through its lead-in, as a refusal). Each route
  reaching it names it in `then`, and its own `result` is the span's,
  what a player older than 1.15.0, which ignores `then`, acts on. The
  span's id is `shared-` and the label's name (`shared-lose`), made
  unique in the manifest. The walk reads the label in the first route
  reaching it; the converter moves that run after the routes, so the
  first route ends where it reached the label (a route left with
  nothing of its own gets its choice text as its line), and the span's
  first line is said over the visual on screen there, repeated as a
  route's first line is when another visual came between (its ledger
  note says `repeats the visual on screen where the walk first read the
  shared span`). When the ways into it left different pictures, or the
  picture where the walk first read it is unknown (a route starting
  after such a join, above), its first line repeats none and is a
  `text` item over the picture the reader's route left (item 9r2:
  before, it repeated the first route's for every reader). The ways in
  are every route and span going on to it: its decision's own routes,
  the routes of a decision nested in one of them, and a span whose
  `then` names it (docs/plan.md Phase 65 item 3e: before, outside
  cross-linked menus, only its decision's own routes counted, so a
  reader coming from a nested route that showed another picture saw
  the picture where the walk first read the span). When they all left
  one picture, its first line repeats that one, as above. Its
  audio cues are read with it, and it plays on from what played there.
  A menu nested in a route whose choices meet at
  such a label (its join, or a `jump` to it with nothing laid out
  between: Phase 60 item 9o4, before which the label, read on that
  join's path before any item, stayed a rejoin) joins at the span's
  first item, and the route holding it names the span. The
  `branchDetection` note lists each
  route's `then` and each span (`shared span shared-lose (reaches the
  join at game/script.rpy:40; the content at game/script.rpy:31, laid
  out once)`), and a route reaching one says `goes on to the shared
  span at game/script.rpy:31`. A route of a nested menu may reach the
  label too while its sibling routes go elsewhere, at any depth: the
  span is the innermost decision's enclosing every route reaching it,
  and that route names it, leaving its own menu and the routes holding
  it at the span (Play all routes then offers that menu again at the
  span's end, docs/content-format.md, "Branches"). fixtures/renpy_demo
  has one (item 9j): `label spilled`, which the choice "Call out from
  bed" jumps to, and "Feel for the light switch" too, a choice of the
  menu nested in "Creep down the stairs", whose other choice reads on to
  the join, is `shared-spilled`, a `"continue"` span of the outer menu
  going on to `label morning`, where every route meets; `kinetic routes`
  lists it after that menu's routes, the two routes naming it. The run
  may hold a menu that stays linear (every choice empty, say, one
  looping back to it), whose lines read in a row are lines the span
  holds (item 9o4: before, any menu in the run kept the label a
  rejoin). That span, and
  one a nested menu's join reaches by a `jump` (above), is taken only
  where the join of each menu whose routes reach it shows an item of
  its own (or that menu continues where an enclosing one does, whose
  join does): else such a menu, linear before, would be a pure choice
  ending the story where its lines read in a row read on, so it stays
  linear. A route may reach the label inside a label it calls (a menu
  there whose choice jumps to it, item 9o4b): Ren'Py's `return` at the
  run's end goes back into that route, after the call, so the span is
  taken only where the run, as the walk first read it, ends through the
  same number of `return`s and each route's calls go on from there to
  where the run ends with nothing laid out between (the ends of blocks,
  labels, literal jumps); a route that reads on after its call keeps
  the label a rejoin, since no span can go on in each route. The run
  goes on past a `return` the walk takes up as the caller's next task,
  into the route that first read it (item 9o4d: before, it ended at
  that `return`, so no span was planned), when every route reaching the
  label does so inside a call made in its route: a route that jumps to
  the label outside any call ends where its own `return` goes. A path
  that goes back to content its own route read already (a label it
  passed, behind an `if` or a line, so no lead-in) is a loop inside
  that route, not a rejoin, for each menu whose route that is (item
  9o4b: before, it kept those menus linear too): the route ends as its
  first reading of that content did, and the menu nested in it whose
  choice loops stays linear, its lines read in a row in the route. That
  holds only where the menu's join shows an item of its own (as for the
  spans above) and no decision nested in its routes goes on where this
  menu does while more of that route follows it (laid out in a row from
  a screen or `if` the walk does not convert, which no reader would then
  reach), and a choice whose every path loops so is still a rejoin. A
  path inside a label a route calls that jumps to content already read
  ends that route too (item 9o4c: before, it said nothing of the route,
  which then skipped that content): Ren'Py reads the content there, its
  `return` coming back after the call, so content read elsewhere (before
  the menu, or in another route) is a rejoin of the route, kept linear
  unless a span above takes it, a way back to the menu is one of the
  route's ends, and content the route read already is a loop inside it,
  the route going on after the call. A callee every path of which that
  says how the route ends goes back to the menu, none coming to its
  `return`, is a way back to the menu for the route, which Ren'Py never
  reads on after the call (item 9o4d: before, the route read
  `"continue"` from the walk of the statement after the call, laid out
  in the route so its lines are kept, which reached the join). The
  rejoin is taken for a menu a decision nested in it goes on where it
  does (its routes meet where this menu's do): that decision goes on at
  the next of the menu's lines read in a row, or, with none after it, at
  the item that follows them, as the menu as a decision would (item
  9o4d: before, the rejoin was not taken for that menu, whose route
  skipped the content). It is still not taken for a menu met straight
  after an earlier decision's join, no item between, that says no line
  of its own and whose own join shows no item: made linear, it would
  leave that decision a pure choice ending the story where Ren'Py goes
  on, so the route still goes on after its call there; with a line of
  its own the menu is linear, and that decision goes on at its first
  line (item 9o4d). A label whose run holds a menu with a span of its
  own inside that run stays a rejoin, so that nested decision keeps its
  span rather than becoming lines of the outer one (item 9o4b). A label
  stays a rejoin when its run holds a menu of its own that is a
  decision, ends in more than one way, or goes on to content read
  elsewhere, when a route reaches it on some paths only, when a call
  cuts a route reaching it off the menu (above), or when it is content
  read before the menu opened (a scene an earlier decision's route
  read, or a jump back whose way to the menu is no lead-in, below),
  which no span of this menu can hold, unless the region is laid out
  as cross-linked menus (next).

  **Cross-linked menus** (Phase 61 item 13, Phase 69 item 8;
  `converter/kinetic_extract/shared_scenes.py`): scenes reached from several
  depths. Where the shared tails above leave a menu linear for a rejoin, the
  converter lays out the menu's whole region (the outermost menu and every
  menu and `if` chain inside it) as scenes. Each choice's lines are cut at
  every place a path elsewhere in the region rejoins, whatever stands there:
  a menu, an `if`, a line, a label, where a call goes on or where a menu's
  choices meet. What comes before the first cut is the route, and the run
  from each cut to the next one (or to where the choice's lines end) is a
  scene, laid out once, that every way in goes to and reads on from. A fork
  several places run (a label holding it, or a jump to it) is so laid out
  once too.

  A route, or a scene, that goes on into another scene (falling or jumping
  into it) names it in `then`; a scene's own `then` is the span `then` of
  docs/content-format.md (since 1.16.0), and its own `result` is where the
  chain of scenes ends for its decision, what a player older than 1.16.0,
  which ignores a span's `then`, acts on. The menus a scene holds are
  decisions inside that scene: a scene holding one is a `sharedHolding`
  span, which a player older than 1.16.0 never enters (a route going on to
  it acts on its own `result`), the others `shared` spans. A scene is a span
  of the innermost decision around every route and scene going on to it for
  which it ends at the join, back at the menu or at the story's end, worked
  out in the layout, not in the walk's order: a scene laid out as a span
  takes the menus it holds with it, so a route of one of those going on to
  another scene makes that scene a span of the decision the first scene's
  span belongs to. So a cluster of menus each offering to go on, turn or
  stop, whose choices jump between scenes and end in a few short endings
  that jump to one join, is a decision whose spans are those scenes and
  endings, each laid out once; and a second menu's choice going to the first
  menu's scene (leave, or stay and then leave) names that scene, a span of
  the first decision. A route or scene may go on into a scene of any
  decision enclosing its own: under Play all routes the end of such a scene
  goes back out through the route that led into each scene on the way (Phase
  61 item 13b), so every route is read. Only the continuing route's chain of
  scenes stays in its decision (rule 30 of docs/content-format.md): the
  continuing route is the last route reaching the join whose chain does, and
  a menu with no such route is a pure choice. Spans of one decision are laid
  out in an order putting a span after every span holding a way into it, so
  the player's picture for its first line is known from each route and span
  leading in.

  Some places are no scene, or not where the script puts them:
  - A scene with nothing to show (a label that only sets values and jumps
    on) is none: a path to it goes on where it does, or ends the story
    where that does.
  - A scene that opens with a menu or a chain has no item for that decision
    to hang off, so the converter puts its own line there (`Another choice
    follows.`), as after a decision with no line between.
  - A route that leaves its decision for where an enclosing decision's
    choices meet goes on to what is read there as to a scene, where that
    lies in the region.
  - A menu one of whose choices never comes to where the others meet may
    read a scene the story after it comes to as well (a bad end several
    menus lead to). Its choices then meet further on, past every way to that
    scene, so that one decision holds them all. Where that leaves the menu
    itself in a row, the story is walked again with its choices meeting
    where they first can, and the walk with fewer menus in a row is kept.
  - A way back to what the reader has read, which would go round for ever as
    `then`, goes back to the first menu it comes to: `result: "return"`, or
    `returnTo` an enclosing decision (next), for an `if` chain's arm too.
    The lines between are not shown again. The same holds for a jump back to
    a scene read before the region, one a decision that is over holds, say,
    when lines and jumps alone lead from there to the menu: `then` can name
    a span only of its own decision or of one around it, so the route goes
    to the menu, not through the scene.
  - Where only some of the ways into a scene are ways back, those go back at
    once and the others read it.

  A menu that none of this can say stays linear, its choices' lines read in
  a row in the route or scene holding it, and only that menu: the region is
  planned again without it (before 1.24.0 one misfit left every menu of the
  region linear). What is left so: a loop holding only `if` chains, where
  nothing asks again (`choice N comes round again to ..., with no menu
  between to ask again`), its arms read in a row and the way out last; a
  loop no statement the walk reads ends (something else must end it: a
  screen, the game's own code), as the route would stop there; a scene read
  before the region that does not lead straight back to the menu; a scene
  read in a call whose `return` goes on elsewhere for another way in; a
  choice reading on past such a scene (it calls a label that jumps there),
  as its route would leave the scene out; a route whose decision meets the
  enclosing one's join past the region. Such a menu is reported `choice N
  rejoins content read at ...`.

  The `branchDetection` note marks a span holding decisions (`laid out
  once, holding decisions`) and gives a span's `then` (`, then
  shared-scene-c`). fixtures/renpy_demo has one (`label night_walk`):
  "Take the lane" leads to the lane's menu, whose "Turn into the
  orchard" reaches `label orchard` as "Cut through the orchard" does;
  the orchard holds a menu of its own, and its "Head home" and the
  lane's both end at `label porch`. The orchard is
  `sharedHolding` span `shared-orchard` of `menu-night_walk-311`, holding
  `menu-orchard-327`, and the porch its `shared` span `shared-porch`;
  the lane's menu, whose two routes both go on into those spans, is a
  pure choice.

  **Choices that go back** (docs/plan.md Phase 63 item 9): a choice of
  a menu nested in a route of an enclosing menu or screen choice (Choices
  made on a screen, below), at any depth, written in the route's block
  or reached by a `jump` the walk lays out in the route, that jumps to the label
  holding that enclosing choice is a route going back to it: `returnTo`
  the enclosing decision and `result: "return"` (docs/content-format.md,
  "Branches", rule 36). The label is found as for a way back to a menu's
  own label: from it, labels falling through and jumps lead to the
  enclosing menu or `call screen` with nothing between, or through its
  lead-in (the say line before it, which the player does not show again:
  a screen choice's prompt line, say). So a door's confirmation, "Go on"
  or "Choose again" (`jump pick_door`, the label above the doors'
  menu), is a decision inside the door's route, as are the menus between
  it and the doors for a choice going back two levels: before, such a
  menu stayed linear (`choice N rejoins content read at ...`) and the
  way back was lost. The route's content is what the choice's block
  shows before its jump, or its text as its line when it shows nothing,
  as for any route with nothing of its own. A route going back whose
  only line is its choice's text, its block showing nothing before the
  jump (`"Choose again":` holding only `jump pick_door`, or a `$` line
  and the jump), is marked `filler: true` (docs/plan.md Phase 64 item
  4; docs/content-format.md, "Branches", rule 37): Play all routes never
  takes it, and `u` and the end card leave it alone. One whose block
  shows a line, a picture or a video before its jump has no mark and
  counts as any route does: Play all routes plays it once in each run
  through the choice it goes back to, and `u` and the end card count
  its items. The nested menu's join
  leaves the choices going back out, as it leaves out one jumping back
  to its own menu: "Go on" continues at the line after the menu in the
  door's route, not at the doors' join. A choice jumping back to its own
  menu keeps the plain `"return"`. A menu every choice of which goes
  back, by jumps of their own or by one after the menu, ends the route or
  scene holding it, which goes back (docs/plan.md Phase 69 item 8b): its
  routes are `"continue"`, its `continueAt` the item past the end of that
  route, whose own `"return"` or `returnTo` acts there. Where its choices
  go back to different menus, the route goes back to the innermost of
  those, and a choice going further has a `returnTo` of its own. Its note
  says `goes on to the end of what holds this choice, which goes back to
  the choice at ...`. Where nothing is laid out after that route there is
  no such item: its choices go back themselves (`returnTo`) but for the
  last, as a decision needs one that does not, and what that one ends on
  is a shared span of the decision gone back to, a choice of one item
  reading its text as its line first, or the scene that several of its
  choices share there. Before, it stayed linear, `every
  choice goes back to the choice at ...`, or ended the story there. A
  choice going back on some paths
  only (an `if` in its block that goes on on another), or out of a label
  called inside the route, is still a rejoin; an `if` chain is not gone
  back to, and an arm of one goes back only where the region is laid out
  as cross-linked menus (above). A menu whose enclosing choice
  the walk or the parser keeps linear stays linear, and one whose
  enclosing decision the asset pass withdraws is withdrawn with it (`the
  choice a route goes back to, at ..., is no decision`). The
  `branchDetection` note gives the route's proof (`'Choose again' return
  (goes back to the choice at game/script.rpy:5)`, with `through its
  lead-in at ...` when it passes one) and names the decision
  (`Choose-again-2 goes back to menu-pick_door-5`); `kinetic report`,
  `routes` and `export` say where it goes back to (and "(filler)" for a
  filler route), and `--previous` renames its `returnTo` with the
  decision it names and keeps its `filler` mark. fixtures/renpy_demo's
  market has one per stall: each route of the screen choice
  `screen-pick_stall-414` opens with a confirmation whose "Choose again"
  jumps back to `label pick_stall`, a route with `returnTo`
  `screen-pick_stall-414` and, as it holds only its choice's text,
  `filler: true`. Its evening's songs show both kinds side by side: each
  route of the menu `menu-pick_song-563` opens with a confirmation whose
  "Pick another" jumps back to `label pick_song`, the waltz's after a
  line of Dmitri's (content, no mark), the march's straight away
  (`filler: true`).

  **Loops a screen's timer ends** (docs/plan.md Phase 68 item 1): a
  scene shows a countdown (`show screen countdown`) whose `timer`
  action jumps to a label when the time runs out (`Jump("at_zero")`,
  alone, in a list beside `Hide(...)`, inside `If(...)` or in the
  timer's block), and a choice of a later menu stays, reading a label
  that jumps back into itself (directly or through other labels) with
  no way out but that timer. Before, the choice rejoined content it
  read (`choice 2 (...) rejoins content read at ...`) and the menu
  stayed linear, its choices' lines read in a row. Now the walk reads
  the loop once and goes on where the timer jumps: the `jump` closing
  the loop goes to the timer's label, so the menu is a decision and
  the staying route meets the others there. The loop is one only the
  timer ends when, from the `show screen` statement and past no `hide
  screen` of that screen, the walk reaches a `jump` back into what it
  read whose label leads only back into the loop: no `return`, file's
  end, computed jump, menu or other screen's actions in it, not the
  timer's label, a story event among it. A screen whose timers jump to
  two labels, a timer that only hides its screen (no `Jump`), a `call
  screen` and a loop with no such screen shown stay as before. The
  route's `branchDetection` note says so (`reaches the join at ...;
  it reads the loop at label stay_loop once: a loop ended by the timer
  of screen countdown at game/script.rpy:3, which jumps to label
  at_zero`), and the ledger's `timerLoops` lists each such loop the
  walk read: the `jump` closing it (`source`, `statement`) and its
  label (`loop`), the `screen`, where it is shown (`shown`), the timer
  (`timer`, `timerStatement`), the label it jumps to (`goesTo`), the
  menus whose routes read the loop (`menus`) and the screen's `timer`
  and `text` lines (`notConverted`), which the converter does not
  show: the countdown is not on the reader's screen. `kinetic report`
  lists them under "Loops a screen's timer ends" (`timerLoops` with
  `--json`).

  **A timed choice's time-out** (docs/plan.md Phase 68 item 1b): the
  common timed-choice recipe sets the label to go to (`$ timer_jump =
  "too_slow"`), shows a countdown whose `timer` jumps there when the
  time runs out (`Jump(timer_jump)`, or a literal `Jump("too_slow")`),
  then opens a menu whose choices hide the countdown. A reader who lets
  the time run out goes to that label, a route the converter never
  offered before. Now the menu gains one more route, its last, labelled
  in the converter's words `(Let the time run out)` (each language file
  in its own language's words, as the condition words are: Conditions,
  above), its content the label's, ending as any choice's route does.
  A `Jump` of a variable reads the variable's value at the `show
  screen` statement, as Variables in text, above, works it out, and a
  `Jump` of the screen's parameter (`screen countdown(timer_jump,
  time):`) the statement's argument for it (`show screen
  countdown("too_slow", 3)`, else the parameter's default): one
  literal naming a label, else the time-out is not converted and the
  `show screen` line is reported (`the timer of screen countdown at
  ... jumps to the label timer_jump names, and timer_jump differs on
  the ways the story reaches this point: its time-out is not
  converted`); the value also names the label a loop the timer ends
  goes on to, above. A timer in a screen the countdown includes with
  `use` counts as the countdown's own. A quick-time event's menu of one
  choice, which the converter otherwise reads as narration (its choice
  text a line, its block read on), is a menu again when a countdown
  runs over it: a decision of that choice and the time-out, its caption
  the prompt. A menu gains the route when,
  from the `show screen` and past no `hide screen` of it (a choice that
  hides it first is no way the countdown runs on), the story reaches it
  as the first menu on its way (through lines, labels, jumps, calls
  and `if` blocks, not past the timer's own label), and its label is
  none of the labels the menu's choices jump or call to (a choice that
  already goes there, a "wait" choice, is the time-out). The timer's
  `Jump` is then no longer read as one of the screen's actions. A menu
  whose countdowns jump to different labels gains none (reported). A
  timer that runs over a menu and ends a loop a choice reads (above)
  does both: that choice's route reads the loop once and goes on to
  the label, and the time-out route goes there at once (its line its
  label when it reads nothing of its own). A time-out the walk would
  keep its menu linear with (its route rejoining content the story
  read before the menu, say) is dropped and reported (`the time-out of
  the timer of screen countdown at ... (to label too_slow) is not
  converted: with it the menu would stay linear (...)`): the menu is
  as without it, a one-choice menu narration again. The route's
  `branchDetection` note says so (`'(Let the time run out)' continue
  (the time-out of the timer of screen countdown at
  game/script.rpy:5 (shown at game/script.rpy:14), which jumps to
  label too_slow (the value of timer_jump); then it reaches the join
  at ...)`), and the ledger's `timedChoices` lists each menu the walk
  read that gained the route: the menu (`source`), the `decision` it
  became (null when it stayed linear), the `screen`, where it is shown
  (`shown`), the timer (`timer`, `timerStatement`), the label
  (`goesTo`), the variable or screen parameter that named it
  (`variable`, null for a literal) and the screen's `timer` and `text`
  lines (`notConverted`), which the converter does not show. `kinetic report` lists them under
  "Timed choices' time-outs" (`timedChoices` with `--json`).

  A menu shown on its own timed choice screen (docs/plan.md Phase 68
  item 1c; `menu (screen="timed_choice", t=2, r="too_slow"):`, whose
  `screen timed_choice(items, t=None, r=None):` has `timer t action
  Jump(r)`) gains the time-out route the same way: the menu's
  arguments are the screen's (else a parameter's default), a `Jump` of
  another variable reads its value at the menu, and its ledger entry's
  `shown` is the menu itself. A one-choice menu on such a screen is a
  menu again, as above. A timer `Jump` of a variable of the screen's
  own (`default pick = None`, `If(pick == None, Jump(timeout_jump),
  Jump(pick))`) is a button's pick, not the time-out. When the screen's
  buttons jump to the label a choice's argument names (`action Jump(i.
  kwargs.get("label"))`, or a screen variable set to it, `action
  ToggleScreenVariable("pick", i.kwargs.get("label"))`, that a `Jump`
  reads), each choice whose arguments give that label (`"Dodge"
  (label="dodged"):`) goes there, as Ren'Py's button does, its block
  not run (reported when it holds anything: `choice 1 of a menu shown
  on screen ..., whose button jumps to the label its label argument
  names (dodged): its block is not run and is left out`); a
  choice going to the timer's label is the time-out. A screen with no
  timer whose buttons jump so sends its choices there too. A choice
  made on a screen (Choices made on a screen, below) whose screen has a
  timer jumping to a label, or that a countdown shown before its `call
  screen` runs over, gains the route as its last, listed in
  `screenChoices` too (`labelFrom` `timeout`, no `values`). A `call
  screen` of a countdown with no action but its timer (no button, key
  or `Return`, in it or a screen it `use`s), with no screen that has
  actions shown before it in its label and not hidden again (a
  minigame's keys, which may end the wait), waits until the time runs
  out: the walk goes to the timer's label (a literal, the statement's
  argument for the screen's parameter or a variable's value there), not
  on past the statement, reported (`call screen countdown: it has no
  action but the timer at ..., so it waits until the time runs out and
  goes to label too_slow; the walk reads it as a jump there`); with no
  known label it stays as before (Screens, below).

  A looping menu used up falls through (docs/plan.md Phase 68 item 16b;
  `_fall_throughs` in flow.py). Ren'Py drops a choice of a `menu:` with
  a `set x` line once it is taken, and hides a choice whose test is
  false; once no choice is left it goes on to the statement after the
  menu. So a menu each choice of which is gone once taken, by the menu's
  `set` or by a test its own block makes false (`"Ask about the mill" if
  not asked_mill:` with `$ asked_mill = True`, or `if talk_1 == 0:` with
  `$ talk_1 = 1`, read from the block's own `$ x = value` lines), and
  every choice of which comes back to the menu on every way (by its
  name, its label or a lead-in), goes on past its statement: the walk's
  way on from the menu is that statement, as for a choice that falls
  through. The decision is a pure choice whose routes are `"return"`,
  and the walk lays out what follows the menu after its routes, so the
  reader picks the order, reads every route, and the player, closing a
  pure choice once every route has played, goes on into it
  (docs/content-format.md, "Branches"). Its ledger note says `a pure
  choice whose choices are each used up once taken (the menu's set) and
  come back to it: once every route is read the story goes on past the
  menu, at <source>`. A menu of one such choice (`menu ask_mill:` with
  one `"Ask about the mill" if not asked_mill:` choice, chained one
  after another), which stays linear (`fewer than two choices`), reads
  its choice's lines once and goes on past it in the same way. A choice
  that comes back to the menu or goes on to the statement after it once
  the menu is used up (a count of choices taken, `if tricks == 2: jump
  park`, `label park:` coming after the menu) is read so too: its route
  is `"return"`, `jumps back to the menu, or on to <source> once the
  menu is used up`; before, such a route reached the join and the reader
  went on after reading one choice. A menu nested in a choice is judged
  first, so an outer menu's choice may come back through one; a used-up
  menu in a called label goes on to the label's `return`, and so after
  the `call`. When the choices' ways meet nowhere else, as in a route of
  an enclosing menu (a chapter a menu's `if` chain jumps to, the
  chapter's end jumping back to that menu), they meet past the menu's
  statement. A choice's way back that reaches what the story read before
  the menu (lines written before it in its file, or reached from `start`
  other than through it) must run from there straight to the menu, as
  the walk's way back does (its label, a lead-in of lines): a menu
  behind a guard on what it uses up (`if not asked_lake or not
  asked_woods:` with the menu inside, its choices jumping back to a
  label before the guard) is left by the guard's `else`, never by
  running out, and reads as before. A choice's own scenes (labels it
  jumps to, reached through it alone) may hold `if` chains and menus.
  Before, a used-up menu was a pure choice the story ended at,
  everything after it unreached. The reading kept is the game's: the
  choices in the reader's order, every one read, then the way on, not
  the choices read in a row (which would take the order from the
  converter). Choices that come back with nothing used up (no `set`, a
  choice with no test, a test its block does not make false, a counter
  moved by `+=`) are offered for ever in Ren'Py, and the walk still
  stops there; a menu with a choice that leaves meets where that choice
  goes, as before.

  Linear and reported (`menu unsupported (...): branch skipped, its
  choices' lines kept in a row`, `skipped` in `branchDetection`): a
  menu every choice of which is empty where one loops back to the menu
  and none ends the story, one whose every
  choice goes back to an enclosing choice (above), one where a
  choice's path rejoins content read somewhere other than the join or
  the menu and that is no shared tail (above; a jump back to a label
  whose way to the menu, after a line, passes an `if` with a jump,
  another menu, a call or another jump is such a rejoin), a line at the
  block's base indent Ren'Py's menu does not take (`show bg`), a
  statement before the first choice, an empty choice label (`"":`), a
  lone conditional choice, and a nested menu with no item of its route
  before it (the route's lines dropped with an unresolved visual and no
  picture before it). Such a menu's choices are walked as a decision's
  are, each path in turn up to where they meet (item 9o), so every
  choice's lines are read in a row, with no decision over them. Its
  caption, or say menuitem, which Ren'Py shows with the choices, is a
  line before them, as the line before a decision straight after a
  join is (its speaker's for a say menuitem, translated; its ledger
  note `the caption of the menu at ..., laid out as a line: the menu
  stays linear, so its choices' lines are read in a row`), for a menu
  the walk keeps linear (a choice rejoining content read elsewhere or
  leading where the walk does not follow, every choice empty; item 9o4:
  before, the caption was gone) or the parser keeps linear for its
  shape (one choice after a say menuitem, say; item 9o4b), said over a
  visual waiting there when an earlier decision's join reaches the menu
  with no line between, that decision going on at it (item 9o4c:
  before, the visual was that decision's item and the caption was
  gone). A say
  menuitem may name its speaker as a string, `"Name" "Which one?"`,
  said by Name as such a say statement outside a menu is. A menu
  with no choice at all keeps its block skipped as for an `if`, its
  jumps and calls followed and its audio reported. A menu in a label
  the walk reaches that it
  never lays out is `skipped` with why: `not reached: no path of the
  walk reaches it` (it follows a `jump` or `return` in its label) or
  `inside a block the walk does not read` (an `if` chain not converted,
  a loop); `menu region not completed in the walked flow (slice)` is
  left for a menu a `--max-items` slice cut off.
- **Screens**: `show screen x` and `call screen x` are a fork of the
  screen's literal `Jump("label")` and `Call("label")` actions, and
  those of the screens it `use`s, in the screen's order, and of going
  on past it, so a hub whose buttons jump reads each place they lead
  (a hub the converter can read for the reader is laid out first:
  Screen hubs, below). A `call screen` of a countdown that only its timer ends is a jump to
  the timer's label (A timed choice's time-out, above). A `show screen`
  does not wait, so the walk reads the story going on past it first
  and the places its buttons lead after (docs/plan.md Phase 68 item
  15b): a door button shown with a menu (`show screen
  door_button("open_door")`, then the menu), one of whose choices opens
  the same door, keeps the menu a decision whose choice reads the
  door's scene. Before, the door's scene was read first, before the
  menu, and the choice opening it rejoined content read (`choice 1
  ("One moment") rejoins content read at ...`), so the menu and the
  menus around it stayed linear, their lines read in a row. A button
  no choice leads to is still read, after the story the menu goes on
  to.
- **Computed targets**: `jump expression`, `call expression` and `$
  renpy.jump(var)`/`renpy.call(var)` name their label when the game
  runs, often from a list or table in Python (a scene picked by a
  function, an event system). The candidates are the labels named by a
  string literal anywhere in the game's code (Python blocks, `$` lines,
  `define` and `default` values, screen code, lists and dicts; not
  dialogue, menu choices or f-strings), leaving out the labels literal
  flow reaches anyway (found by a first walk that follows no computed
  target), Ren'Py's entry labels (below) and the labels a free-roam
  world played by story day reads into its copies (The simulation by
  story day, below: its scenes are read there, not again in a row;
  docs/plan.md Phase 68 item 9c). They are shared out among
  the sites (docs/plan.md Phase 57 item 4f), each label to:
  - the sites tied to it: a site whose own expression names it, or whose
    variable is set by Python that names it, followed through
    assignments in the site's own label or outside every label (init
    and python blocks, `define`, `default`, a screen's `SetVariable`),
    the functions that Python calls (`$ next_label = pick_scene(2)`,
    where `def pick_scene` names the scenes) and the variables those
    read, a few steps deep;
  - else the nearest site, by line, in the label's own file;
  - else, as does a label whose sites the walk never reaches, the first
    site the walk reaches.

  A site tries the labels its own expression names first (written
  order, even ones literal flow reaches), then its share, then the
  labels nobody owns, each group in file order (but a share's names
  that a list or a format string makes come first, in the script's
  order: next), and walks those not
  walked yet: a `call expression` calls each in turn, returning to the
  site after each, and goes on (each candidate's `return` goes on into
  the next, as they are laid out, the last's after the site, so a
  decision whose choices meet at a candidate's `return` continues
  there, and so does a choice with its own `return`: "Scenes that
  return early", below); a `jump expression` reads each as a path
  of its own, one after another (a fork whose paths share no join), and
  its own path ends after them, as a jump's does. Each site is reported
  with how many candidates it had and walked; one with none is reported
  as not followed.
- **Names in the script's order** (docs/plan.md Phase 68 item 16d;
  `kinetic_extract/computed_names.py`). Two forms of a computed target
  say which labels it plays and in what order, so the site reads those
  first, in that order:
  - *A list's entries.* `DAYS[n - 1]["label"]`, with `DAYS` a list (or
    a dict) written in the script: each entry's `"label"`, in the
    list's order. `STOPS[n]` of a list of names, `.get("label")`, and
    an entry kept in a variable first are read too. A story kept as a
    list of days, each day's label called in turn
    (`$ renpy.call(lbl)`, then the loop's own label again with the next
    number), so reads day by day, wherever the labels are written.
  - *A format string.* `"part_{}".format(n)`, `"part_%d" % n` or
    `f"part_{n}"`, with `n` a variable: a label for each literal value
    the script gives it (`$ n = 2`, `default n = 0`, a button's
    `SetVariable("n", 3)`), in the order it gives them. A counter (`$ n
    += 1`) counts on from each of those while the name is a label, and
    its labels are read in counting order: chapters that each end at
    one label, which jumps to `"chapter_{}".format(n)`, follow one
    another. No string of the game holds these names, so before such a
    jump was not followed.

  A variable between (`$ lbl = DAYS[n]["label"]`) is followed through
  its assignments in the site's own label and outside every label, as
  above. A name made from an object's attribute (`person.key`), a
  function's result or two variables is not read so: nothing in the
  script says which it is, or when.
- **Other starts** (docs/plan.md Phase 68 item 16d). A main menu may
  start the story at another label: `Start("story_mode")` or
  `Start(label="story_mode")` in a screen, for a game offering the same
  story as a map to explore or told in order. Each such label the story
  from `label start` does not reach is walked after the story, as
  `--also-label` walks one, its scenes already read not read again; not
  one of Ren'Py's entry labels, nor a gallery's copy of a scene, nor
  one that shows no new line (an updater, a save tool), and none with
  `--label`. The summary names them (`walk: a screen also
  starts the story at ...: walked after the story`). A value the
  button sets with it (`SetVariable("free_play", False)`) is not
  followed.
- **Labels handed to the game's code** (docs/plan.md Phase 68 item 16e;
  `kinetic_extract/handed_labels.py`). A free-roam game rarely writes
  `jump bakery_day_2`: it gives the name to its own Python, which jumps
  to it when the player comes by. Such labels the story does not reach
  are walked after it, and after the other starts ("Free-roam games:
  labels handed to the game's code", below).
- **Not followed, and reported**: a target no walked script defines as
  a label, a computed target with no candidate, and anything Python
  decides without naming the label in a literal.
- **Ren'Py's entry labels** (`splashscreen`, `before_main_menu`,
  `main_menu`, `after_load`, `after_warp`, `quit`, `hide_windows`, and
  labels starting with `_`) are run by Ren'Py itself, not by the story:
  they are not walked and are never pool candidates. The summary names
  the ones the game has (`walk: Ren'Py entry labels not walked: ...`),
  so an agent can add one with `--also-label`.
- **More after the story**: `--also-label NAME` (repeatable) walks the
  story from that label after the story, as from `label start`;
  `--include-unreached` then appends every label still unreached that
  holds dialogue, in file order, each walked the same way. Both are
  recorded in the ledger's `slice` and `walk`. `--also-label` works with
  one project only, like `--label`.
- **No `label start`**: a project without one (a patch, a fragment) is
  read in file-name order as before, and the summary says so.

What the walk left out is listed, not emitted. The summary prints
`walk:` lines (labels reached and unreached, with up to 20 names, lines
of dialogue unreached; scripts unreached, rejoins, calls not repeated
with how many for each reason,
jumps and calls not followed; computed jumps and calls and the
candidates they walked; what `--also-label` and `--include-unreached`
added; the entry labels not walked), and the ledger's `walk` holds:

- `start`: `label start` or `--label NAME`;
- `labelsReached` (a count) and `labelsUnreached`: each label never
  reached, `{"label", "source", "lines"}` with the lines of dialogue in
  its block;
- `scriptsUnreached`: scripts with story statements or labels the walk
  never entered;
- `linesUnreached`: every line of dialogue not walked;
- `reportsUnreached`: how many reports the parser made for statements
  in unreached labels, which are left out of `report` (a menu there is
  `skipped` in `branchDetection` as "not reached from label start");
- `rejoins`; `callsNotRepeated`, `{"source", "statement", "reason"}`
  each, with the `items` the label shows where it was left out for its
  length ("Labels called again", below); and `notFollowed` (`{"source",
  "statement", "reason"}`, also in `report`);
- `dynamic`: each computed jump or call reached, `{"source",
  "statement", "candidates", "own", "walked"}`, `own` the candidates its
  expression names or its share holds, `candidates` those plus the
  labels nobody owns (also in `report`);
- `entryLabelsUnreached`: the entry labels the game has that were not
  walked;
- `startWays`: the labels a screen's `Start` action starts the story
  at that were walked after it, `{"label", "source"}` each, the source
  the button's;
- `handedLabels`: the labels handed to the game's code that were walked
  after the story, `{"label", "source"}` each, in the order they were
  walked, the source where the name is written: a script's line, or a
  data file's path under `game/`;
- `alsoLabels` (the `--also-label` names) and `appendedUnreached` (the
  labels `--include-unreached` appended, `{"label", "source",
  "lines"}`).

With several projects `walk` is a list, one object per project with
its `project` number, each walked from its own `label start`. A
file-order walk records `{"order": "file names (no label start)"}`.

#### Labels called again

    call bell
    "You walk on."
    call bell
    ...
    label bell:
        "A bell rings."
        return

Ren'Py plays a label at each of its calls, and so does the folder (docs/
plan.md Phase 69 item 9; `kinetic_extract.called_again`): the second call
shows "A bell rings." again, after "You walk on.". A menu in the label is a
decision at each call and an `if` chain in it is read for that call, by its
own arguments and by what the story has set by then; the picture, the music
and the page of NVL text are those of the call.

- **A label that shows at most 20 items** is laid out at every call. Of a
  test on its argument only the arm the call takes counts.
- **A longer one that several routes call, with the same arguments, and that
  goes on to the same place** is one scene those routes go through (a
  shared span), once. It stands at the first of the calls that is in no arm
  of an `if`; where every call is in one, each lays it out.
- **Any other longer one** is laid out at each call too, the shortest first,
  while all that is read again stays within a tenth of the story's items
  (or 400 items, in a short story). A call past that is read as passed over,
  with its label's length, in the ledger. The short ones are not held back
  so, and a game that calls many short scenes many times can grow by more
  than a tenth; they stop where they would double the story (or add 400
  items), which only labels that call each other over and over come to.
- **A label's length is its items, or a quarter of its statements and tests**
  where that is more: a scene of two lines and a hundred lines of counting
  is as long as one of 25 lines.
- **A label that is mostly code** (more than 20 statements and tests, with a
  picture or a sound at most, no line and no menu, in the labels it calls
  neither) is read at its first call only: one that draws the screen again or
  runs a game's own hooks is called hundreds of times, and its tests would
  make a decision of nothing at each.
- **A label that never returns** (every way through it goes round for ever)
  is read as a jump where the story calls some label again: nothing after such
  a call is played. A screen shown on the way whose button may leave in a way
  the converter does not read (`Return()`, a function, an action of the
  game's own) counts as coming back.
- **A label that calls itself**, straight or through others, is read once at
  each call from outside; the call inside it is passed over, so the story
  ends. What the label sets is not known after that call ("Values around
  calls" in "Conditions", below).
- **A scene the called label jumps on to** is part of the call. Where that is
  more than 100 items, a label the story also comes to by itself is not
  read again.
- **What a shown screen's buttons lead to** (a map's rooms) is no part of
  the call: it is read once, as before.

The first reading of a statement keeps the id it would have if its label
were called once, and every line outside such calls its number. A later one
has the first's id and six letters and digits made from the call:
`line-014-3fa2c1`, `menu-stall-20-3fa2c1`. They come from the name the
call's `from` clause gives it, else from the label the call is in and which
of that label's calls of the same scene it is, so a call added or taken away
somewhere else changes none. The ledger's `items` entry has `"repeats":
{"of", "call"}`: the item read first and that name. A translation of the
line is put on each, from the one block or PO entry, and media ship once.
`kinetic report`, `routes` and `export` read a repeated scene as any other;
its lines count each time in the reading time.

The ledger's `walk.callsNotRepeated` holds each call that read nothing
again, or left out for its length showed only an arm no other call takes,
and the summary's `walk:` line counts them by reason:

- `the label shows nothing`: no line, picture, sound or menu;
- `the label is already being read: it calls itself`;
- `reading it again would make the story more than a tenth longer`, with
  `items`;
- `the label is mostly code, and shows a picture or a sound at most`;
- `the label goes on to a place computed when the game runs`: a computed
  `jump` in it, whose labels cannot be copied;
- `a screen's button calls it`;
- `the label is read already`: none of these, where the walk comes to the
  calls in another order than was planned.

#### Scenes read one after another

A route may hold scenes the game shows one or another of: those the
buttons of a screen kept as before each call, or those the arms of an
`if` chain not converted call. The converter reads them in a row, in the
order written. The choices of a decision in one of them may meet past
them all, where the enclosing decision's do; a `continueAt` there would
skip the scenes laid out after it, which nothing else leads to. The
decision goes on at the next of those scenes instead (docs/plan.md
Phase 68 item 16f), since the game can show each of them. Before, they
were items no route led to: `kinetic validate` warned `is never shown`
and `kinetic check` exited 3. The decision's `branchDetection` note says
`read on at the scene laid out after it`. A decision there whose join is
not known stays a pure choice, which reads on into the next scene.

#### Scenes that return early

    label back_door:
        "The back door."
        if late:
            a "No time, sorry."
            return
        a "Stay a while."
        return

A `return` in a scene the game calls goes back to the caller, so a
choice or an `if` arm that shows a line and returns is no ending: it
meets the scene's other ways where the story goes on once the scene is
over, its result `"continue"` (docs/plan.md Phase 68 item 16g). Where
that is depends on how the scene is called:

- by a `call`, after the `call`;
- by a button of a screen kept as before, or in an `if` chain not
  converted, at the next scene of the row ("Scenes read one after
  another", above), the last one's after the screen or chain;
- by a `call expression` or `$ renpy.call(x)`, at the next label read at
  that call, the last one's after it;
- by the game's own code, read after the story ("Free-roam games: labels
  handed to the game's code"), at the next such scene. The note names
  the join `the end of label back_door`. The last one's has nothing
  after it, so its decision is a pure choice.

What the scene's other choices read together before its last `return` is
a shared span of the decision. Before, such a route was `"ending"` in the
last three cases: the reader was asked the choice again and could not
read on by it.

A route stays `"ending"` where the story does end: at a `return` with no
call under way, and at one in a scene the game's code may jump to
(`renpy.jump(x)`, `Jump(x)`, `jump expression x`), since that `return`
goes back to nothing. A scene the code both calls and jumps to counts as
jumped to.

It also stays `"ending"` in one case where the story goes on. In a scene
of the last kind, a decision inside a route may have one way that returns
and another that reads on in the scene, past the route:

    label back_door:
        if late:
            menu:
                "Run":
                    "You run."
                    return
                "Wait":
                    "You wait."
        "The door is shut."
        return

A decision goes on at one place, and these ways share none a reader could
go on at: "You run." skips "The door is shut.", which the outer decision's
routes both read. The inner decision is kept, so the reader still chooses,
and "Run" is the ending.

In a scene of the third kind, one called by a computed name, as a loop
calls the handler of whatever was clicked, "Run" goes on at the next label
read at that call (docs/plan.md Phase 69 item 9b). So do the other two
routes, past "The door is shut.", a shared span of the outer decision, as
when the scene is called by its own name. The `return` has to stand in
the routes' own lines: a decision some route jumps to, out of one whose ways
go on inside the scene, is as in the last kind.

#### An ending inside a route

    "The bridge."
    menu:
        "Leap":
            scene shore
            "You fall."
            return
        "Crawl":
            "You crawl."
        "Walk":
            "You walk."
    "The far bank."

Only the route that ends the story ends (docs/plan.md Phase 69 item 8c):
"Leap" is the ending, "Crawl" and "Walk" go on at the far bank, and so does
the choice this menu lies in, however many menus are around it. It comes
out alike with the choices' lines in the menu's own block and behind labels
they jump to: a menu around this one goes on where its own choices meet,
not where the last of them happens to end. Where one choice alone goes on,
what follows a block is where the menu goes on, and what follows a `jump`
is part of that choice's route; the reader is shown the same either way.

- **Picture and sound.** What shows and plays where routes meet is what the
  routes coming there left: the far bank is over the bridge's picture, not
  over the shore, with the bridge's music. Where a nested menu's choices
  come there, theirs count, not what was on before them. Where a route goes
  back to an earlier menu, what is read from there has that menu's picture
  and sound. Before, it was what the converter had read last.
- **A choice that shows nothing and ends the story** (`"Leave": return`, or
  a `jump` to where the story ends) is a route that ends there, its own
  text its line, also where no other choice shows anything. Before, such a
  menu was no decision and the ending was lost. A choice that shows nothing
  just before another menu goes on at that menu, not at a line inside one
  of its choices.
- **A chance** (an `if` chain on a value drawn at random) is read so too:
  an arm that ends the story ends only itself, and one that shows nothing
  but `return` is a route that ends there. A chain on a value the story
  sets, with nothing shown in it, stays in a row.
- **A later menu that goes back.** Where every choice of a menu but one
  comes back to it, and a menu further on goes back to it too, that one
  choice holds what is read on the way, so the later menu goes back to a
  decision around it (`returnTo`). Not where that leaves more menus read in
  a row, or with no choice that goes on: the story is walked again without
  it then, and the better walk kept.

A route is marked an ending too where its paths go on somewhere no result
can say: they come round again to what they read with nothing to ask, say.
The reader's story stops there and the game's does not, so it is reported
as a fork read in a row is: `menu cut short ('Row' is an ending here, but
the game goes on from there, round again or in content laid out in other
routes): its decision kept` in the ledger's `report`, the same words as
`cutShort` on the decision's `branchDetection` entry, and a count on the
`branches:` line of the printed summary. A route that ends in a menu whose
every choice goes back is not reported: no reader comes to its end.

### Coverage of the script

Every run classes each say line of the project's story code as placed,
dropped or unreached (docs/plan.md Phase 68 item 5;
`kinetic_extract/coverage.py`). A say line is a say statement as the
parser reads one (`"text"`, `e "text"`, `e happy "text"`, `extend
"text"`, a menu's caption; each paragraph of a triple-quoted monologue
counts apart), in every script the run reads: loose `.rpy`, decompiled
`.rpyc` and archived scripts, in labels, menus and any block, read or
not. Lines of Python, screens, `init`, `define`, ATL and translation
blocks and creator-defined statements are no say lines. An ATL block is
also one a `scene`, `show` or `camera` statement opens: a string in it
(`"images/rain 1.png"`) names a picture, and an `if` arm holding only
such strings shows no line (docs/plan.md Phase 68 item 16f).

- **placed**: an item shows it (its text, or an `extend` that continues
  it), or a decision's prompt is it. The ids that show it are kept: an
  item's, or the decision's for a prompt.
- **dropped**, by kind: `gallery copy` (an arm of an `if` chain on
  `_in_replay` that only a gallery's replay takes: Conditions, below; a
  gallery's copy of a scene, or a label only a gallery's `Replay`
  reaches: Settings, galleries and save migration, below), `setting` (an
  arm, a menu choice or a menu a settled setting never takes: the same
  section), `save migration` (`label after_load`, Ren'Py's hook after a
  load), `dead code` (a line no label leads to, after a `jump` or a
  `return` or before a file's first label; an `if` arm no value the
  script gives takes, reported `if arm never taken`; or a label a
  `config.label_overrides` entry replaces: The walk follows labels,
  above), and a screen hub's `refusal`, `empty visit`, `repeat` and
  `other order` (Screen hubs, and The simulation by story day, below),
  and a roll's or a minigame's `losing outcome` (Rolls, pools and
  minigames, below), and `hints` (a line the hints file leaves out:
  Free-roam games: the hints file, below). Grind drops no line of its
  own: a passed shift shows only lines already placed, and a hub's
  record counts it under `passed`.
- **unreached**, with the label the line is in and why the walk stopped
  short of it. For a label the walk did not read: `screen action` (a
  screen names it: a `Jump`, `Call` or `Replay` action, or any string of
  a screen), `computed name` (a `jump expression`, `call expression` or
  `renpy.jump` the walk could not follow can make the name: the Python
  setting its variable names it, or its expression's strings with
  anything between them match it, `"day_" + str(n)` matching `day_2`),
  `object` (the game's code names it in a string, as an event object
  or a list does), `not walked` (a line the walk did not read, in a
  label it read, leads to it), `nothing jumps to it`, `entry label`
  (Ren'Py's own, such as `splashscreen`: `--also-label` walks one), or
  `loop with no literal entry` (labels that lead only to each other, or
  a label that jumps only to itself). A label that only another such
  label leads to (a `jump`, a `call` or falling through) takes that
  label's reason, and names it as its `entry`. For a label the walk
  read: `block not read` (an `if` chain not converted, a `while`, a
  statement the converter does not read, named with its line; a label
  inside such a block is in it too), `gate never held` (a scene of a
  hub or dispatcher played by story day that no state of the run opens,
  named with its gate: The simulation by story day, below), `past
  --max-items`, `not walked`
  (the walk never came to the line), or `read, not placed` (the walk
  read it and no item shows it, for none of these reasons: none in the
  corpus, kept so that no line goes uncounted).

The summary prints three `coverage:` lines:

```text
coverage: 64343 say lines: placed 404, dropped 106, unreached 63833
coverage: dropped 106 (gallery copy 68, dead code 38)
coverage: unreached 63833 (screen action 4413, object 43709, nothing jumps to it 15620, ...)
```

The build ledger's `coverage` holds the counts, `sayLines`, `placed`,
`dropped`, `unreached`, `droppedBy` and `unreachedBy` (each kind or
reason met, in the order above), and the lines. Lines are written per
file as ranges among the file's say lines: `12-30,41` is every say line
from line 12 to line 30 and the one at 41, `7#2` the third paragraph of
the monologue at line 7.

- `placedLines`: file -> line -> the ids showing it, space-separated
  (a line two routes copy has two).
- `droppedLines`: kind -> file -> ranges.
- `unreachedLines`: one entry per label and reason, `{"label",
  "source", "reason", "file", "count", "lines"}`, with `entry` for a
  reason taken from another label and `at` and `statement` for a block
  not read.

```json
"coverage": {
  "sayLines": 17, "placed": 9, "dropped": 3, "unreached": 5,
  "droppedBy": {"gallery copy": 1, "dead code": 2},
  "unreachedBy": {"screen action": 2, "block not read": 1, ...},
  "placedLines": {"game/script.rpy": {"4": "bg-001", "7": "menu-start-6"}},
  "droppedLines": {"dead code": {"game/script.rpy": "1,21-22"}},
  "unreachedLines": [
    {"label": "pond", "source": "game/script.rpy:30",
     "reason": "screen action", "entry": "park",
     "file": "game/script.rpy", "count": 2, "lines": "31-32"},
    {"label": "start", "source": "game/script.rpy:2",
     "reason": "block not read", "at": "game/script.rpy:14",
     "statement": "while x < 3:", "file": "game/script.rpy",
     "count": 1, "lines": "15"}]
}
```

With several projects the files are `epN:game/...` and the sources
too. `kinetic report` prints the counts and the labels with the most
lines not reached (CREATE.md, "Checking a conversion: kinetic report").
`kinetic validate` does not read it: it checks the folder the player
reads, and the build ledger is the converter's record.

#### The hub yardstick

`tools/hub_yardstick.py` counts, over a whole corpus of games, the
free-roam worlds the converter lays out and those it keeps as before
(docs/plan.md Phase 68 item 14), the measure each free-roam item is
judged by:

```sh
.venv/bin/python tools/hub_yardstick.py CORPUS [--out DIR] [--jobs N] \
    [--timeout S] [--no-walk]
```

Each folder under CORPUS holding a `game/` folder is a game. Each runs,
in a process of its own, the hub stage on its scripts alone: parsed
(`.rpyc` decompiled, archives' script members read), timed choices'
time-outs, rolls and minigames settled (Rolls, pools and minigames,
below), the scene model, then the hubs, choice screens and
dispatchers (Screen hubs, The scene model and The simulation by story
day, below). Then, unless `--no-walk`, the walk from `label start`
with no media counts which of the lines a layout shows the story
places. It is scripts only by itself: nothing is encoded or shipped, an
archive member that is not a script is written as an empty file, and
the archive and decompile caches sit under DIR (default
`.tmp/hub-yardstick/`), so CORPUS is only read. `--jobs` runs games
side by side (default 1); `--timeout` stops one game after that many
seconds (default 1800), counted as failed.

It writes one record per game, `DIR/games/NNN.json` (the game's folder
relative to CORPUS, its worlds with their layouts, lines shown and
placed or kept reasons, its parse and hub-stage seconds), and
`DIR/totals.json`, and prints the totals, naming no game. With
`fixtures/free_roam` as CORPUS:

```text
games 15 (failed 0, no scripts 0), say lines 231, hub stage 0.7 s
games with worlds laid out 12
hubs: laid out 10, lines shown 102, placed 102; kept 1
       1  screen *: buttons made in a for loop at *
dispatchers: laid out 2, lines shown 25, placed 25; kept 0
choice screens: laid out 0, lines shown 0, placed 0; kept 0
```

Each kept reason is in its template form, a `*` for each name, line
and action, with the classes of the values it names (`(progress,
unclassed)`). Every game is read as `kinetic extract` reads it with no
hints file. The records name the corpus's games: keep DIR out of the
repo but `.tmp/`, and delete it when done. Exit 0 when it ran (a game
that fails is counted, not fatal), 2 bad arguments (CORPUS not a folder,
`--out` inside it, `--jobs` or `--timeout` not above 0).

### Say statements

The converter reads say statements as Ren'Py's grammar reads them
(docs/plan.md Phase 60 item 9m; `kinetic_extract/renpy_lexer.py`, the
lexer translations use too). A say statement is a lone string, or a
speaker, image attributes, `@` and temporary attributes, then a string,
then any `with`, `id`, `nointeract` or argument clause. A line starting
with a statement's keyword (`style`, `show`, `nvl`, ...) is that
statement, never a say. Strings may be double-, single- or
back-quoted.

- **Lines over several physical lines.** A logical line runs on while
  a string or a bracket is open, or after a backslash, as in Ren'Py's
  lexer, so a line whose text breaks onto `return soon, ...` or `jump
  ...` is one line and the label goes on. In the text a line break and
  the spaces around it are one space; a tab beside it stays, and a raw
  string keeps its line breaks (Spaces in strings, below). The line is
  named by its first physical line, as Ren'Py names it. This holds for
  every statement: a menu caption or choice, an `if` test, a `define`
  or `$` line. A string
  or bracket left open to the end of the file, which Ren'Py refuses, is
  read line by line, as before.
- **Triple-quoted strings** are monologue mode: one line per paragraph
  (paragraphs are separated by blank lines), each with its line breaks
  and runs of spaces made one space. A file's `rpy monologue` setting is
  not read: the default, one blank line, always splits. Ren'Py makes a
  say statement of each paragraph, all named by the string's first line,
  each with its own translation identifier and `translate` block
  (docs/plan.md Phase 60 item 9m2), and each paragraph's item takes its
  own block's text (Translations, below). A paragraph that is exactly
  `{clear}` once split (case as written) is no line: Ren'Py makes it an
  `nvl clear` statement (`finish_say` in `renpy/parser.py`, in every
  Ren'Py with monologue mode, 7.1 to 8.5), and so does the converter
  (NVL mode and show text, below; docs/plan.md Phase 64 item 12c). The
  paragraphs after it keep their place on the line (`#2` after a first
  paragraph and a `{clear}`). A `{clear}` in a single-quoted string or a
  raw triple-quoted one is text, as in Ren'Py. The game's Ren'Py version
  is not consulted: the rule is as old as the splitting.
- **Spaces in strings** follow Ren'Py's lexer (`Lexer.string`,
  `Lexer.triple_string`; docs/plan.md Phase 66 item 7) for a line's
  text, a menu caption and a choice's text: every run of spaces and
  line breaks is one space, and only then are the escapes read, so
  `"Well,  then."` is `Well, then.`, an escaped space `\ ` is a space
  no run swallows (`"a\ \ b"` is `a`, two spaces, `b`), and `\n` stays
  a line break with the spaces around it. A tab and a no-break space
  are not spaces to this rule and stay, beside a line break too (a tab
  typed just before a string's line break is a tab, then one space), as
  in Ren'Py 8.1 and later (Ren'Py before it made any whitespace one
  space). A raw string, `r"..."`, keeps its
  text as written: its spaces, its line breaks with the indentation
  after them, and its backslashes. A triple-quoted string's paragraphs
  have their line breaks and runs of spaces made one space, as above.
  A speaker's string (`"Old  Man" "Hello."`) and a `translate strings`
  block's `old` and `new` are Python to Ren'Py, which keeps their
  spaces, and so does the converter. Before 1.21.0 every space was
  kept and an escaped space kept its backslash; a folder converted then
  still matches: `--previous` and `kinetic ids match` match texts with
  whitespace runs one space (Re-converting: stable ids, below), and a
  PO file's msgids too (docs/translating.md). fixtures/renpy_demo's
  late night ends on one: `d "Time  for bed, then."` is `Time for bed,
  then.`
- **Escapes in strings** follow Ren'Py too (`Lexer.string`'s
  `dequote`, read in Ren'Py 8.5; docs/plan.md Phase 67 item 9). In a
  line's text, a menu caption and a choice's text, raw strings aside,
  `\n` is a line break, `\{` and `\[` a literal brace and bracket
  (`{{` and `[[` in the item's text), `\%` a `%`, `\uXXXX` its
  character, and any other escaped character is itself: `\t` is `t`,
  not a tab, `\'` and `\"` are quotes in either kind of string, `\\`
  one backslash. Ren'Py then formats the text with `%`
  (`config.old_substitutions`, on unless a game turns it off; no game
  in the corpus does), so a `%%` shows `%`, a raw string's too, and a
  `%(name)s` shows the variable (Variables in text, below); any other
  `%` is kept as written. A speaker's string, a Character's name
  and a `translate strings` block's `old` and `new` are Python, read as
  Python reads them: `\t` is a tab, `\'` a quote, `\xHH`, `\uXXXX`
  and `\N{...}` their characters, an escape Python does not know
  (`\%`, `\{`) kept with its backslash, and `%%` as written (Ren'Py
  shows a `new` string as it is). Before 1.22.0 the converter kept
  `\t`, `\'` in a double-quoted string, `\%`, `\{`, `\uXXXX` and the
  other unknown escapes with their backslash, read `\[` as `[`, kept
  `%%`, and dropped a tab beside a line break; a folder converted then
  still matches: `--previous` and `kinetic ids match` match texts with
  their escapes read (Re-converting: stable ids, below), speakers as
  Python reads them, and a PO file's msgids too (docs/translating.md).
  An id made from a choice's text (`Walk-the-garden-path-1`) comes from
  the text as Ren'Py shows it, so `--previous` is what keeps an old
  route's id.
- **A nameless speaker**, a Character with no name, is narration, as
  Ren'Py shows its lines (docs/plan.md Phase 60 item 9m2): `define n =
  Character(None, ...)` or `Character(name=None, ...)`; a Character with
  no name argument whose literal `kind=` is nameless, through a chain of
  kinds, or that gives no `kind=` (Ren'Py's default kind, `adv`, has no
  name); and Ren'Py's own `narrator`, `centered`, `vcentered`,
  `nvl_narrator`, `adv` and `nvl`, unless the game defines that name
  itself. It holds however the Character is reached: `define
  character.n`, a dotted name, an `init python` assignment. The item has
  no `speaker`, and the ledger notes the nameless speaker. Narration is
  never coloured (docs/content-format.md, "Characters"), so a
  `what_color` it has is not carried; the note says so. A name or `kind`
  the converter cannot read (an expression, `*args`) is not taken as
  nameless: the line keeps the variable as its speaker, as before.
- **An empty name**, `Character("")` (or `name=""`, `_("")`, or a
  literal `kind=` whose name is empty), and a say statement whose
  speaker is the string `""`, is no speaker name either (docs/plan.md
  Phase 60 item 9o2e): the line is narration, with no `speaker` and no
  `characters` entry, which must name someone, and the ledger notes the
  empty name. Its `what_color` is not carried, as a nameless
  speaker's is not.
- **A speaker with image attributes**, `e happy "..."`, is e's line.
  When e's Character gives a literal `image="tag"` (its own or its
  literal `kind=`'s) and the picture on screen has that tag, the
  attributes change the picture as `show tag happy` would: among the
  `image` definitions with the tag, the one whose attributes are all
  given or kept from the shown picture, with every given one and the
  most attributes, as Ren'Py's `choose_image` picks; with no such
  definition, the name `tag happy`, which the files may answer. An image
  named the tag and the attributes as written (`eve happy`) wins over
  that choice, as Ren'Py's `apply_attributes` takes the exact name first
  (docs/plan.md Phase 60 item 9n3), the line's ledger notes saying so
  when the choice would have been another. A `-x` attribute removes x. Attributes after `@` change the picture for that
  one line, and the next line is said over the picture before them
  again. The new picture takes the place of a picture no line has shown
  yet, keeping its transition. Otherwise the picture stays and the
  line's ledger notes say why the attributes were ignored: the speaker
  has no image tag the converter reads, no picture with the tag is on
  screen (Ren'Py shows the attributes only in a side image then), or no
  image answers the name.
- **A dotted speaker**, `c.ann "..."`, is the Character `define c.ann =
  Character(...)` makes, or `ann = Character(...)` in an `init python
  in c:` block. A speaker `e` with no Character of its own is
  `define character.e = ...`'s, as Ren'Py also looks there. Any other
  dotted speaker (an attribute of an object the script builds in
  Python) shows the Character or text the attribute holds where the
  converter can work it out ("Dotted speakers" under "Variables in
  text"), else keeps its name as written, `c.ann`, noted in the ledger.
- **An expression as the speaker**, `cast["a"] "Hello."`, is evaluated
  as Ren'Py's say statement evaluates it: a Character it gives shows
  its name and colours, a text shows as the name (docs/plan.md Phase 64
  item 14); one the converter cannot work out keeps its name as
  written, noted `speaker expression 'cast[k]': ...`.
- **Two strings**, `"Ann" "Hello."`, are a line said by Ann, the name as
  written (a Character named `Ann` is not looked up), translated like
  any speaker's name.
- **A call's `from` clause alone on the next line** (`call x()` then
  `from _call_x`, as some games' scripts have it) is the call's.
- **`if(x == 1):`**, with no space after the keyword, is an `if`, as are
  `elif(...)` and `while(...)`.

### NVL mode and show text

Ren'Py's NVL mode and its `show text` statement put lines in the
converter's own text boxes (docs/plan.md Phase 64 item 11;
docs/content-format.md, "Text boxes"; `kinetic_extract/text_boxes.py`).
Each box is in the manifest's `boxes` only when a line names it.
fixtures/renpy_demo's evening has an NVL page cleared once (Ana's
letter, `label letter`) and a `show text` caption after it.

- **NVL lines.** A line said by an NVL-mode Character names the box
  `nvl`: an `NVLCharacter(...)`, a Character whose literal `kind=` is
  one through a chain of kinds (`kind=nvl`, `kind=n` where `n` is an
  NVL Character), Ren'Py's own `nvl` and `nvl_narrator` unless the game
  defines that name itself, and a plain `define x = y` naming one.
  `define narrator = nvl_narrator` (or a `narrator` Character with
  `kind=nvl`) makes narration, the lines with no speaker, NVL. An
  `ADVCharacter`, a Character with no `kind=` (Ren'Py's default kind,
  `adv`) and one whose `kind` is an expression are not. A speaker the
  converter reads from the game's Python ("Dotted speakers" below:
  an object of a Character subclass, a Character a function makes, a
  dict's part, a copy of one) speaks in NVL mode by the same rule
  (Phase 64 item 14b): an object of a subclass of `NVLCharacter`,
  directly or through the game's own classes, whatever `kind=` it was
  made with (one of a subclass of `ADVCharacter` never is); an
  `NVLCharacter(...)`; a `Character(...)` whose `kind=` is an NVL
  Character, Ren'Py's `nvl` or one of the game's NVL defines, nameless
  ones included; a Character made `kind=self` in an NVL object's
  property. A line written
  `"Ann" "..."` and the converter's own lines (a choice's text laid out
  as a line, a menu's caption, its words before a decision) stay in the
  band. An `extend` continues its line in that line's box.
- **The `nvl` box** is the whole stage, darkened (`shade` 0.6 with
  `shadeArea: "stage"`) as Ren'Py's translucent full-screen NVL window
  darkens it, its text set in from the edges (`padding`: a twentieth of
  the stage's height at the top and bottom, and three sixteenths of its
  width at each side, where Ren'Py's default GUI starts its NVL text,
  360 pixels in on a 1920-wide screen): the run's earlier lines stay
  above the newest (`history`), it fills from the top (`valign: top`)
  as Ren'Py's NVL page does, and each speaker is named. It sets
  no text colour, so a Character's `what_color` shows as in Ren'Py, and
  the player's light ink otherwise; a name takes its Character's colour.
- **`nvl clear`**, `$ nvl_clear()` or a monologue paragraph that is
  exactly `{clear}` makes the next NVL line start a new run
  (`boxClear: true`). A `{clear}` paragraph spoken by an ADV Character
  shows nothing and changes no band line, as Ren'Py's `nvl clear` only
  empties the NVL page; the next NVL line still starts a new run. One before a menu starts each route's
  first NVL line's run; one at the end of a route carries past the
  menu's join only when every route ends with one. `nvl show` and `nvl
  hide` are passed over silently: a line in the box shows the page.
- **ADV lines between NVL lines** are in the band. Ren'Py hides its
  NVL window for an ADV line and, at the next NVL line, shows the page
  again with its earlier lines, and so does the player: the `nvl` box
  has `throughBand`, so its run passes over band lines, the page hidden
  while one shows and back with its earlier lines at the next NVL line,
  until an `nvl clear`.
- **`config.nvl_list_length`** (or the older `nvl_list_length`), set to
  a literal number (`define`, `$` or a python block; the last one
  read), is the box's `maxLines`: the run shows that many newest lines,
  older ones leaving the top as new ones come, as Ren'Py keeps that
  many entries on the page. `None` keeps every line; any other value is
  reported and read as `None`. Ren'Py's other paging settings
  (`config.nvl_page_ctc`, `config.nvl_paged_rollback`) change nothing
  the folder shows and are not read.
- **An NVL menu** (`menu (nvl=True):`, `define menu = nvl_menu`) is an
  ordinary choice, drawn as every decision is.
- **`show text "..."`** (the string plain or in `_()`) is a line with no
  speaker in the box `text`: centred both ways on the stage less a
  margin of a twentieth of its height on each side, white, at 1.25 times a line's size in the band (the
  manifest's height / 30), with no run and no names. It is always
  centred: its `at`, `as`, `zorder` and `with` clauses and an ATL block
  under it are passed over. It is an item of its own, so a `show text`
  then a `pause` (or `with`) then a line is two items, a timed `pause N`
  too (a line cannot move on by itself, so it stays a stop where Ren'Py
  holds the text N seconds), and a `show text`
  straight before a line, which Ren'Py shows with that line, is too.
  `hide text` needs nothing (the next line replaces it) and is passed
  over silently. Ren'Py translates its string in a language's `strings`
  block (`old`/`new`), as a menu's caption, and so does the converter
  (Translations, below); an NVL line is a say statement, translated by
  its dialogue block as any line (an `nvl clear` before it joins its
  identifier, as Ren'Py's does).

The summary says how many lines went into each box (`text boxes: nvl 12
lines (3 after nvl clear, at most 6 shown); show text 2 lines`, the
`at most` part only with `config.nvl_list_length`), and the ledger's
`textBoxes` holds `nvlLines`, `nvlClears`, `showTextLines` and, when
the game sets it, `nvlListLength` (`maxLines`, `null` for `None` or an
unread value, and the `source` line).

### Creator-defined statements: the statement hook

A game may define statements of its own with
`renpy.register_statement` (often a phone chat: `chat anna "See you at
eight"`). The converter matches their names before dialogue, as Ren'Py
does. Those whose definition says what they show (a picture, a wait,
music, a sound or a video) it reads from the game's own code
(Creator-defined statements read from their definitions, below); the
rest it reports (`creator-defined statement: not converted`, or with
why their definition was not read). The converting agent
says what they show once, in a Python module passed with
`--statement-hook MODULE:FUNC` (docs/plan.md Phase 64 item 12;
`kinetic_extract/statement_hooks.py`). fixtures/renpy_demo registers a
`chat` statement, and the hook beside its `game/` folder,
`fixtures/renpy_demo/chat_hook.py`, turns it into lines in a `phone`
box with bubbles on both sides and maps the demo's `{whisper}` tag
(Custom text tags, below). CREATE.md, "A game's own
statements: the statement hook", walks through one for a phone chat.

```sh
.venv/bin/kinetic extract <game> <out> --statement-hook ./chat_hook.py:chat
```

- **Loading.** MODULE is an importable module name (found through
  `PYTHONPATH`) or a path to a `.py` file, FUNC follows the last `:`, as
  for `--decoder` (Decoder hooks, below). A module that cannot be
  imported, no such function, or a `BOXES` that is not boxes is a usage
  error (exit 2) before any work. The hook runs in-process with the
  converter's trust: use only code you have read.
- **The call.** `FUNC(statement: dict) -> list | None` is called once
  for each creator-defined statement in label flow (a choice's block
  and an `if` arm included; not in `init` or `python` blocks), in file
  order, not story order, so keep no state between calls; and once for
  each one in a `tl/<language>/` dialogue block (Translations, below).
  `statement` holds:
  - `name`: the registered name the line starts with (the longest, when
    one registered name starts another: `chat clear` before `chat`);
  - `text`: the rest of the line after the name, as written (quotes
    and a block's opening `:` included; comments left out);
  - `block`: the lines of its block, their common indent removed and
    comments left out; `[]` without one;
  - `file` and `line`: where it stands (`"game/script.rpy"`, `12`; a
    translation's `"game/tl/german/script.rpy"`);
  - `language`: `None` for the game's script, the language's tag
    (`"de"`) for a translation.
- **The return.** `None` leaves the statement as without a hook: read
  from its definition when the converter can, else reported. The hook
  is asked first, so it can say what a statement the converter reads
  wrongly shows. A list of events turns it into what they describe, where it
  stands; `[]` shows nothing and is not reported. Each event is a dict
  with `kind`:
  - `{"kind": "line", "text": "See you at eight", "speaker": "a",
    "box": "phone", "side": "out", "boxClear": true}`: a line, as a say
    statement makes one. `text` is required, as Ren'Py shows it (text
    tags and `[name]` fields as in any line). `speaker` is a Character
    variable as a say statement names it (`a`, `c.ann`): the Character's
    name and colours, and an NVL Character's lines in the `nvl` box; a
    name the converter knows no Character for is shown as written.
    `name` instead is a name as written (`"Ann Lee"`, as `"Ann Lee"
    "..."`); neither is narration. `box` names a text box: one of the
    module's `BOXES`, or the converter's own `nvl` and `text` (NVL mode
    and show text, above); `side` (`"in"` or `"out"`) its bubble;
    `boxClear: true` starts a new run of the box. `side` and `boxClear`
    need `box`. The n-th line of a statement is its say statement's
    n-th part (`game/script.rpy:12#1` in the ledger's text sources).
  - `{"kind": "show", "image": "phone", "at": "right", "with":
    "dissolve"}`: a picture, as `show phone at right with dissolve`
    shows it, so a phone or a face goes through the converter's own
    sprite and scene reading (Sprites and layered images, below); `file`
    instead of `image` shows a file as `show expression "file"` does;
    `"scene": true` makes it a `scene`.
  - `{"kind": "hide", "image": "phone", "with": "dissolve"}`: as `hide
    phone with dissolve`, which takes the sprite off.
  - `{"kind": "sound", "file": "audio/ping.ogg", "channel": "sound"}`:
    `play sound "audio/ping.ogg"` (`channel` defaults to `sound`).
  - `{"kind": "clear", "box": "phone"}`: the box's next line starts a new
    run, as `nvl clear` does for `nvl`, before a menu and across one as
    it does; for a statement that empties the phone's screen.
  - `{"kind": "stop", "channel": "music"}`: `stop music`.
  - `{"kind": "pause", "seconds": 1.5}`: `pause 1.5`, a hold that moves
    on by itself; without `seconds`, `pause`, a wait for a click.
  - `{"kind": "video", "file": "video/intro.webm"}`: the video played
    full screen, as a `movie` statement plays it (Finding a script's
    files, below).

  A game's statement that shows a picture by a number or a name
  (`pic 1042`, `bg beach_night`) the converter usually reads itself;
  where it does not (the picture's name comes from a table, a variable
  or a screen), the hook maps it in a few lines, for example:

  ```python
  def hook(statement):
      if statement["name"] == "pic":
          number, *code = statement["text"].split()
          event = {"kind": "show", "scene": True,
                   "file": f"images/pics/{PICTURES[number]}.jpg"}
          if code:
              event["with"] = {"d": "dissolve", "f": "fade"}[code[0]]
          return [event]
      if statement["name"] == "hold":
          return [{"kind": "pause", "seconds": float(statement["text"])}]
      return None    # the rest read from their definitions
  ```

  Any other shape (an unknown `kind` or key, a box the module does not
  define, a `side` without a `box`, a speaker that is no variable's
  name), or a hook that raises, is reported with the statement and the
  run goes on: `creator-defined statement: statement hook MODULE:FUNC
  raised ValueError: <the first line of its message>: not converted`,
  or `... returned event 2: side must be 'in' or 'out': not converted`.
- **`BOXES`.** The module may define `BOXES`, text boxes by name in the
  manifest's `boxes` shape (docs/content-format.md, "Text boxes"): the
  area and sizes in the manifest's `width` x `height` (the game's
  screen, unless `--width`/`--height` say otherwise), each bubble's
  `file` a path under the game's `game/` folder, loose or in its
  archives. Each box is checked against the format when the hook loads.
  A box is in the manifest only when a kept line names it, and its
  bubble pictures ship then as any picture, under `media/`, but
  untrimmed (a nine-slice `border` counts the picture's own pixels), and
  are made again by `kinetic media rebuild`. A bubble file not found
  stops the run (exit 1) before anything ships; one that does not ship
  is reported and its side drawn bare. A box named `nvl` replaces the
  converter's own, for a game whose phone is an NVL screen: its NVL
  Characters' lines are drawn there.
- **`TEXT_TAGS`.** The module may also define `TEXT_TAGS`, a table of
  the game's custom text tags (Custom text tags, below), checked when
  the hook loads. FUNC is required even so: a module for the table alone
  gives a function that returns `None`, so every creator-defined
  statement stays reported as without a hook.
- **Translations.** Ren'Py puts a statement registered
  `translatable=True` in a dialogue block, with the say statement after
  it (several in a row join one block), and hashes its line into the
  block's identifier; the converter computes the same identifiers, so
  that say statement's translation matches whether or not a hook is
  given (Translations, below, "Creator-defined statements in the
  identifiers", for the rule as checked against Ren'Py's source). With a hook, each creator-defined statement in a matched
  block goes to the hook with the language, and the lines it returns
  translate the lines it made of the block's statement in the script,
  in order: the k-th statement of the block translates the k-th of the
  group, its n-th line the n-th line made of that one. A statement the
  hook declines or fails on, or whose lines are not one for one with
  the script's, translates nothing and is counted. Pictures and sounds
  a translation returns are passed over. A statement registered without
  `translatable=True` has no dialogue block, so its lines get no
  translation (text the game's own code translates through `translate
  <language> strings` is not read for them).
- **The lines are ordinary items.** To everything else they are lines:
  `--previous` keeps their ids as any line's, and `kinetic check`,
  `export` and `report` read them as any.

The summary says what the hook did (`statement hook: 40 statements
converted (38 lines, 2 pictures, 1 sound); 3 left reported (2 declined,
1 failed)`, a declined statement the converter read from its definition
counted there and not here, and a line per language, `statement hook de: 40 statements
translated (38 lines), 0 declined, 0 failed, 0 not matching their
base`), counting the statements in labels the walk reaches. The
ledger's `statementHook` holds `hook` (as given) and `hookSha256` (the
sha256 of its file, as a decoder hook's), `converted`, `lines`,
`pictures` (shows and hides) and `sounds`, `reported` with `declined` and `failed`,
`boxes` (the module's boxes in the manifest) and, with translations,
`translations`: per tag `statements`, `lines`, `declined`, `failed`,
`mismatched` and up to five `failures`.

### Creator-defined statements read from their definitions

Many games register statements of their own for their pictures, waits
and sound (`slide 3 d`, `wait`, `tune stop`), used thousands of times.
The converter reads each one's definition from the game's code
(docs/plan.md Phase 68 item 15d; `kinetic_extract/statement_reading.py`),
running none of it, and turns the statements whose definitions it can
read into what Ren'Py's own statements make. The statement hook (above)
is asked first; a statement it declines, or every statement without a
hook, is read so.

- **Its arguments** come from its parse function, run over the
  statement's text with a stand-in for Ren'Py's lexer
  (`simple_expression`, `string`, `word`, `rest`, `float`, ...): the
  first value it returns is the statement's subject, a later one the
  transition when its execute function runs one.
- **What it does** is read from its execute function and the game
  functions that calls, four deep (other statements' execute functions
  left out), in this order:
  - a **video** when they make a `Movie`: the subject is the video's
    file;
  - a **picture** when they show a value (`renpy.show_screen` with an
    argument after the screen's name, `renpy.show`, `Image`): the
    picture's file is found from the subject through the names those
    functions build around one value (`"img_" + str(n)`,
    `"images/slides/" + name + ".png"`, the game's own lookups first,
    the execute function's last) and the subject itself, among the
    game's files, loose or archived (a name with no folder or extension
    matches a file's name without its extension in any folder, as a
    game's own index of its files does); it is shown as the scene's
    picture (`scene expression "FILE"`), with the transition the
    statement's code names through a literal dict in the execute
    function (`{"d": dissolve, "f": fade}`) or as written (`pic 3
    Dissolve(0.4)`). A function that builds a name from its argument
    with more after it than an extension (`name + "_glow.png"`) shows
    another picture than it names: not read;
  - a **sound** when they play one (`renpy.music.play`, `renpy.play`,
    `renpy.sound.play`), on the call's literal `channel` (else `music`
    or `sound` as Ren'Py's), its file found the same way, `loop`,
    `fadein` and `fadeout` as the call gives them literally; a subject
    the execute function compares to a literal before it stops the
    channel (`if name == "stop":`) is that `stop`;
  - a **sequence** when the execute function itself waits
    (`renpy.pause()`, a wait for a click; `renpy.pause(N)` of a number,
    or of the statement's own seconds, a hold) or runs other
    statements' execute functions with literal arguments (a fade to
    black that stops the music, shows a black picture and holds): each
    in the order written, so long as it calls nothing else but what
    hides, clears, stops or checks its arguments (a statement that posts
    a message through the game's own objects and then waits is no
    plain wait, and stays reported);
  - a **stop** when it stops a literal channel and plays nothing;
  - **nothing** when it only sets variables, hides screens or sets
    volumes: the statement shows nothing and is not reported.

  Anything else stays reported, with why: `creator-defined statement:
  its execute function does something the converter does not read: not
  converted`, `... no picture file for '1042': not converted` (a
  picture the game's build does not hold), `... it builds a picture's
  name from its argument: not converted`, `... its argument is no name
  or file it reads: not converted` (an expression such as
  `random.choice(sounds)`). A statement whose definition is not in the
  scripts is reported as before.
- **Where reading is not enough**, the statement hook maps the
  statement (its `show`, `sound`, `stop`, `pause` and `video` events,
  above).

The summary has one line (`creator-defined statements read from their
definitions: 6 converted (4 pictures, 2 sounds, 2 waits, 0 videos), 1
left reported`, the fixture's), counting the statements the
walk reaches. The ledger's `statementReadings` holds, per statement
name, `kind` (video, picture, sound, sequence, stop, nothing or unread),
`converted`, the `pictures`, `sounds`, `waits` and `videos` they made,
and `reported`: each why with its count, the name or file it names
written `X`.

### A say statement that looks lines up in a dictionary

Some games replace Ren'Py's say statement with their own
(`renpy.register_statement("", parse=P, execute=E)`) and, at run time,
look each line up in a JSON file with a column per language: the script
is written in one language, and the game shows the column of the
player's. Read as written, the converted story would show the script's
language. The converter reads the game's own code instead (docs/plan.md
Phase 68 item 15d; `kinetic_extract/text_dictionary.py`), running none
of it; fixtures/text_dictionary is a small game written so, in German
with English and French columns.

- **Found** when the say statement's execute function calls, in turn, a
  function that subscripts a store the game loads from a JSON file
  (`book = json.loads(renpy.file("book.json").read())`, directly or
  through a variable holding the read), with the column taken from a
  literal dict of language names (`cols = {None: 0, "english": 1,
  "french": 2}`, `book[key][cols[language]]`). A dictionary the game's
  files do not hold, or that is not JSON, is reported in the summary
  and the ledger (`notRead`) and the scripts are read as written.
- **The game's language**: English when the columns name it (the game
  shows the player's preference, English by default), else the game's
  `config.language` when the columns name it, else the script's own
  column (`None`). The manifest's `language` is the base language as
  always (`--base-language`).
- **Each line** is read by running the game's parse and execute
  functions over it with a stand-in interpreter: that language as
  `_preferences.language`, the file's name as `renpy.get_filename_line`
  gives it (a key that names the file), and the game's variables carried
  from line to line of a file (a speaker remembered for the next line's
  key). What the execute function hands `renpy.say` is the line's text
  when the dictionary had its key, after whatever the game does to it
  (sentence breaks, `%` doubled); a line the dictionary lacks is kept as
  written and counted. A function that fills `[name]` fields from
  `globals()` is taken as giving its text back: the converter fills them
  (Variables in text, below). Python 2 code (`print "x"`,
  `d.has_key(k)`) is read too.
- **Choices** follow the same lookup when the game's `choice` screen
  calls a looking-up function on a caption, **speakers' names** when its
  `say` screen calls one on the speaker's name, and **values** set from a
  looking-up function's call on a literal (`$ boat = phrase("Möwe")`,
  `define config.name = phrase("...")`) always: such a value becomes
  `__("Gull")` (a setting `_("...")`), so each language's value fills
  its lines.
- **The scripts are rewritten** with the text found, line for line,
  before anything reads them: the say statement's string, the choice's,
  the Character's name and the value's literal, so everything after (the
  walk, `--previous`, `kinetic report`) reads the game's words.
- **Other columns** become the game's translations (Translations,
  below): each column with a text in it whose name is a language name
  (`french` is `fr`; `--language-map NAME=TAG` gives one, and the
  script's own column as `None=TAG`), unless the game's `tl/` folder has
  that language's dialogue (a `tl/` language with only `strings` blocks
  takes the dictionary's lines, its own strings winning over the
  dictionary's). Each walked line's text in that column is read the
  same way, and the choices', names' and values' texts go in the
  language's strings table. `--no-translations` reads none.

The summary has one line (`text dictionary phrasebook.json: 7 of 7
say lines read in english (0 with words not in it, 0 unreadable), 2 of
2 choices, 2 of 2 names, 2 of 2 values; translations: french as fr`,
the fixture's). The ledger's
`textDictionary` holds `file`, `store`, `columns`, `sayStatement`,
`lookups`, `choiceLookup`, `nameLookup`, `language`, the counts
(`sayLines`, `linesRead`, `linesNotInDictionary` and of those
`linesNotInDictionaryWithWords`, `linesUnreadable`, `choices`,
`choicesRead`, `names`, `namesRead`, `values`, `valuesRead`) and
`translations` (column name to tag; `translationsSkipped` with why);
one object, or one per project with its number.

### Custom text tags

A game may define text tags of its own (`config.custom_text_tags` and
`config.self_closing_custom_text_tags`, functions in its Python), which
the converter cannot run. Without help it keeps them as written: the
player leaves such a tag out and shows its text, and the validator warns
of an unknown tag (docs/content-format.md, "Text tags"). The statement
hook's module (Creator-defined statements: the statement hook, above)
says what each becomes in a table, `TEXT_TAGS` (docs/plan.md Phase 64
item 13; `kinetic_extract/custom_text_tags.py`):

```python
TEXT_TAGS = {
    "shout": "b",             # {shout}Stop{/shout} -> {b}Stop{/b}
    "red": "color=#ff0000",   # {red}x{/red} -> {color=#ff0000}x{/color}
    "big": "size",            # {big=40}x{/big} -> {size=40}x{/size}
    "shake": None,            # {shake}x{/shake} -> x
    "aside": "drop",          # {aside}x{/aside} -> nothing
}
```

- **A Kinetic tag**, one the player knows (`b`, `i`, `u`, `s`, `color`,
  `size`, `w`, `alt`, ...), with or without a value: the custom tag is
  written as that tag and its closer as that tag's closer. Given without
  a value, it keeps the custom tag's own (`{big=40}` above).
- **`None`**: the tag and its closer are left out, their text kept.
- **`"drop"`**: the tag is left out with its text, through its closer
  (a tag of the same name inside it counts, so nesting holds), as a tag
  function that returns nothing; a tag with no closer after it, a
  self-closing one such as `{beep}`, is left out alone.
- **Checked at load.** A name is letters, digits, `_` and `-`, and not a
  tag the player knows; an action is a known tag (with any value but no
  brace), `None` or `"drop"`. Anything else is a usage error (exit 2)
  before any work: `TEXT_TAGS['x']: 'shout' is not a tag the player
  knows`.
- **Where it applies.** Every text the converter writes that may hold
  tags: item text (a hook's lines and the converter's own included),
  decision prompts and route labels, and their translations in the
  language files. A translation's `from` follows its rewritten base, so
  it is not made stale; one already stale stays so. A prompt or label
  the rewrite makes longer than its limit is cut again with its tags
  whole. `--previous` matches the rewritten text, so convert with the
  same table each time.
- **Tags no entry names** are kept as written, and counted by name, in
  texts, with or without a hook: the summary says `custom text tags kept
  as written: 2 names ({wave} 12 texts, {glitch} 3 texts); the player
  leaves the tag out and shows its text (TEXT_TAGS in a statement hook's
  module maps them)`, and `kinetic report` lists the same counts for a
  folder (CREATE.md, "Checking a conversion: kinetic report"). A typo
  (`{I}`) counts as one too.

The summary's `custom text tags (TEXT_TAGS): {shout} {b}: 40 texts;
{shake} left out, text kept: 3 texts; ...` counts the texts each entry
changed. The ledger's `customTextTags` holds `mapped` (each entry's
`to`, its action as given, and `texts`) and `unmapped` (each tag no
entry names and its texts, the most first); it is left out when there
is no table and no unknown tag.

### Conditions

An `if`/`elif`/`else` chain becomes a decision (docs/plan.md Phase 60
item 6; `kinetic_extract/conditions.py`) when every test in it reads one
variable that the game's script sets (or, below, when its tests can be
named whole), in any script of the project
(`$ x = ...`, `$ x += ...`, `$ x -= ...`, `default`, `define`, or a
place the converter does not read, below), or `_return`. A test
is the variable alone (`if met:`), `not` it, or the variable compared
with a literal: `==`, `!=`, `<`, `<=`, `>`, `>=` (by size only with a
whole number, and only when every literal the script gives the variable
is one), `in` and `not in` a tuple or list of literals, `is` and `is
not` `True`, `False` or `None`; `store.x` is `x`. The chain's arms are
read as a menu's choices are (Menus, above): each arm's lines, pictures,
audio, nested menus and chains, `$` lines and the `jump`, `call` or
`return` it ends in, laid out up to where the arms meet, and every
route that reaches that join is `"continue"` (an arm that ends the story
is `"ending"`; one that jumps elsewhere and rejoins away from the join
keeps the chain linear, reported, as for a menu). An arm with nothing
of its own, and a missing `else` that becomes a route, is one line: the
route's label in parentheses, `(If you chose: Leave)`.

What the decision is depends on where the variable is set:

- **follows**: every assignment but one `default` or `define` is a
  literal `$ x = ...` in the choice blocks of one menu, or in label flow
  before that menu (below). Each choice gives the variable a value (its
  block's last assignment, else the value it had as the menu opened),
  and takes the first arm whose test that value passes. The decision
  `follows` that menu's decision (docs/content-format.md, "Branches"),
  each route's `when` the choices taking its arm, labelled `If you
  chose: Wake Robin` (several choices `A or B`). A missing `else` that
  some choice takes has no route: those choices pass the decision at its
  `continueAt`, unless the decision needs it as its second route (a
  one-arm chain), when it is a route like any other, or that case ends
  the story, reads lines of its own or goes on somewhere the other arms
  do not: then it is a route with those choices as its `when` (before
  1.24.0 its lines were left out and its readers went on with the
  others). When the menu did
  not become a decision before the chain (it stayed linear, one of its
  routes holds the chain, the asset pass withdrew it) the chain is an
  ordinary decision
  with the same labels, every arm a route, or is withdrawn too when it
  had left out its missing `else`.

  Since 1.16.0 the choice blocks may be those of one menu and of menus
  written in its choice blocks (docs/plan.md Phase 61 item 11): the
  outer menu's first choice sets the variable, its second leads to an
  inner menu whose choices set it either way. The followed menu is the
  innermost one whose blocks hold every assignment, and each way through
  the menus (a choice, or a choice then a choice of the menu in its
  block, and so on) gives a value as a choice does above. A route's
  `when` names a choice whose ways all take its arm by the choice's
  route id, and each other way by a path through the nested decisions
  (`["House-2", "menu-start-11", "Kitchen-1"]`; docs/content-format.md,
  "Branches"); its label names the last choice of each way, `If you
  chose: Garden or Kitchen`. fixtures/renpy_demo has one: its
  `if-pick_walk-300` follows `menu-pick_walk-285` through the menu in
  that menu's "Inside" choice, its last two routes' `when` each a path
  (`["Inside-2", "menu-pick_walk-291", "The-kitchen-table-1"]`). A
  choice block may hold one such menu, and
  a choice that sets the variable holds none (else the chain is a words
  decision).

  Since 1.18.0 a menu the walk lays out inside a choice's route counts
  as nested in that choice too, though it is reached by a `jump` and not
  written in the block (docs/plan.md Phase 63 item 7): the outer menu's
  "Wait" choice ends `jump wait`, and `label wait` holds the inner
  menu. The converter takes it as nested when no menu holds every
  assignment as written and the walk's program (the graph
  `kinetic_extract.flow.Resets` builds before the walk, as for resets
  in label flow, below) proves it: the choice's statements go one way
  only, through lines, labels, `$` lines and `jump`s to a label (no
  menu, `if`, `call`, `return` or computed jump, and not out of the
  block to the menu's join), to the inner menu; no other choice of any
  menu reaches it so; and every way from `label start` (or `--label`) to
  it passes that choice. A menu so reached may itself lead by `jump` to
  a third, at any depth. The walk's layout then decides, as for a
  written menu: the chain follows only when the inner menu's decision
  lies inside that choice's route (`kinetic_extract.timeline`'s
  `nested_for`), else it is an ordinary decision. Two menus neither of
  which is nested in the other's choices (one after the other, or one
  that both choices of the other jump to) are not nested (the chain may
  still follow the later one, below). When a nested menu did not become a
  decision inside its route, the chain is an ordinary decision as above. As for
  one menu, a missing `else` no way takes is no route: when every way
  sets a value an arm tests, no `Otherwise` route is added (before
  1.16.0 for a written menu, 1.18.0 for one reached by `jump`, such a
  chain was a words decision with an `Otherwise` route holding the
  converter's line). The ledger's `conditions` entry lists the nested
  decisions in `followsThrough`, and `kinetic report` says `follows D
  through N`.

  A literal `$ x = ...` in label flow (outside every menu choice and
  `if` arm), such as `$ pick = ""` early in the story, is the value as
  the menu opens, as the default is (item 6c), when the walk's program
  proves it: every way from `label start` (or `--label`) to the menu
  passes such lines, the last before the menu on each way giving one
  and the same value (a way that passes none gives the default), and no
  way from the menu leads to one again (a line later in the story, or in
  a loop back to before the menu). The program places them as the walk
  goes, not in file order: a `jump` goes to its label, a `call` into its
  label and on past it, a computed one to every label the game's code
  names, so a reset in a label written after the menu but jumped to
  before it counts. Otherwise the chain is read along the story's ways,
  as follows.

  Since 1.24.0 the value may be set anywhere (docs/plan.md Phase 69 item
  5; `kinetic_extract/choice_values.py`): in the scene a choice jumps to
  or calls, at any depth, or at several menus in turn. The converter
  follows every way of the program from `label start` (or `--label`) to
  the test, through jumps, calls and the `return` of each call, and round
  a `while` block again, and notes which `$ x = ...` line each way passes
  last. The chain follows a menu when all of this holds:

  - every way to the test passes the menu;
  - on the ways after each of its choices (the menu not passed again) the
    value at the test takes one arm, a way that sets nothing keeping what
    the menu opened with; or every such way passes one menu that only
    this choice leads to, whose choices decide the arm in turn (a path
    through nested decisions, as above);
  - the choices take two arms or more. A line every way passes after the
    choices have met gives one value whatever was picked, so it ties the
    test to no choice.

  A chain in a scene that menus' routes share (Cross-linked menus, above)
  follows the menu whose shared scene that is, as every reader of the
  scene has picked there (docs/plan.md Phase 69 item 8: before, the chain
  counted as inside the menu and the reader was asked). One the story
  comes to from a single choice of the menu goes by what is picked after
  that choice: it follows the menu inside it whose choices decide the
  arm, or is read in line where the choice leaves one.

  The menu nearest the test is tried first, so of two menus that both set
  `x` in every choice the test follows the later. A menu the test's own
  scene calls or jumps to counts like any other. A set that only a
  gallery's replay runs (`if _in_replay:` in the scene or in a `python:`
  block, a scene no way of the story reaches) is ignored. A choice the
  story ends at, never reaching the test, is in no route's label; its id
  is listed in the first route's `when`, which no reader sees used.

  Three more kinds of value are followed the same way (docs/plan.md
  Phase 69 item 5b):

  - **set by the arms of another test**: where an arm of a chain sets `x`,
    or goes to a label that does, a way takes only the arms the values
    there allow. So a test of what each arm of a chain set follows the
    choice that chain follows, an arm that sets nothing keeping the value
    from before. When the chain before is one the reader is asked at, the
    test follows that chain: `follows` names its decision, and each route
    keeps its words (`lamp is set`);
  - **a counter**: `$ x += 1`, `$ x -= 1` and `$ x = x + 1` add to the
    value from before. A test of it (`==`, `!=`, `<`, `<=`, `>`, `>=`, or
    the bare name) follows a menu whose choices raise it when one choice
    decides the arm for every value it may have had. With two menus that
    raise it, `x >= 5` follows the one that adds 5 or nothing, and `x >=
    1` asks. A counter a loop raises again and again has no known value.
    One raised by a line the story is not seen to come to asks too, for
    such a scene may be reached some way the converter does not read;
  - **a part of a dictionary**: `flags["met"]` and `flags.get("met",
    False)`, the key a literal, are variables of their own when the
    `default` (or `define`) of `flags` writes a dictionary out. They are
    set by `$ flags["met"] = True`, `+=` and `-=`, `$ flags.update({"met":
    True})` or `update(met=True)`, and by a whole dictionary written out.
    From a line on that may set any part, no part is known: `flags` set to
    something else, a computed key (`flags[who] = True`), another method
    that changes it, or the dictionary handed on whole (`$ tidy(flags)`,
    `$ old = flags`). Where such a line stands in no label flow (a
    function, a screen's `SetDict`), no part is known anywhere.

  A test of such a value every way gives one arm is no decision: the arm
  is read in line, `skipped (every value lamp has on a way to it takes one
  arm (if lamp:), read in line)`, with an `if arm never taken` entry for
  each other arm. So a test after a chain whose every arm sets `x` alike
  asks nothing. A plain variable is read so too (docs/plan.md Phase 69 item
  5e): a flag every way sets to `True` before the test is lit there. But
  where a line on no way the converter finds would take another arm, the
  test keeps every arm and asks. In a conversion begun at a `--label`
  nothing is known of a value that a line before it may have set: such a
  test follows a menu only when every choice there sets the value.

  A variable that code sets by its name is not tied to any choice, as no
  line shows where its value came from: the name written (`globals()["x"] =
  ...`, a bar's `VariableValue("x", 5)`), or a name handed on in a variable
  (`setattr(store, name, ...)`, as a debug screen's list does) where some
  script line has `"x"` in quotes for something else than using it there
  and then (`SetVariable("x", 5)`, `getattr(store, "x")`, `Jump("x")`). The
  test asks, and `readerPicks` says `x may be set by its name at` the
  place. `SetVariable ("x", 1)`, with a space before the bracket, is read
  as without one.

  **Values around calls** (docs/plan.md Phase 69 item 9b). A `call` of a
  label the readable scripts do not hold, or of a computed name the
  converter cannot tell (`call expression "scene_" + str(n)`), runs lines
  nobody has read: after it no variable the scripts set is known, until a
  line, or a choice of a menu, on every way sets it again. A test there
  asks, and `readerPicks` says `x may be set by label back_room, which the
  scripts do not hold, called at game/script.rpy:40` or `x may be set by
  the label called at game/script.rpy:40, whose name is not known`. A
  second test after it follows the first's answer. What no line sets (a
  `define`, a `default` never changed) stays known, and a test before the
  call is read as if the call were not there. A `call screen` changes only
  what its actions may set.

  A value set from a call (`$ x = look()`, `$ x =
  renpy.call_screen("board")`, `$ x = _return`) is unknown from that line
  on, not from the start: a test the story comes to first follows its menu
  or is read in line, and one after a line that sets the value again knows
  it. A function's own line is read where the function is called. Where the
  converter finds no such place, the value may be set at any time, and
  every test of it asks.

  A label's call of itself is passed over ("Labels called again", above),
  and its menus are not shown again, so after it what the label sets is
  not known: `x may be set by the call at game/script.rpy:52 of the label
  it is in`. The `[name]` fields in a line do not go by these rules: one
  worked out before such a call keeps its value after it ("Variables in
  text", below).

  **A question answered once** (docs/plan.md Phase 69 item 5e;
  `kinetic_extract/answered_tests.py`). A chain that asks, for whatever
  reason (a value from a function, a roll, a test named whole), says
  something of the values it tests. A later chain that reads the same value
  goes by that answer when every way to it passes the first chain and
  nothing after it on any of them may change the value. Each earlier arm is
  weighed against the later tests with a value for every stretch the two
  chains tell apart (each number, one below, between and above them, each
  text, any other text, `None`, `True`, `False`, empty and not):

  - each earlier arm gives one later arm, and they differ: the later
    decision `follows` the earlier, its routes keep their words, and nobody
    is asked. So with the same test, its negation (`x != 1` after `x ==
    1`), a range made of the earlier ones (`x >= 3` after arms for 5 and
    more, 3 and more, and the rest) or an `==` against other literals;
  - all of them give the same one: the arm is read in line, as is a test
    inside an arm that settles it;
  - an earlier arm leaves several open: the chain asks, without the arms no
    earlier answer leaves possible (`if arm never taken: no answer to the
    test of x at game/script.rpy:10, which every way to it passes, leaves
    it a value that takes it`).

  A test that followed a chain which so loses arms follows those left; one
  whose value only a line in a part left out sets is read in line. An
  answer is followed only where the first chain became a decision before the
  later one; else the later asks.

  A chain named whole is read the same way, each of its values a value of
  its own and two compared (`x > y`) as less, equal or more; tests with more
  than 20,000 combinations ask. In a very large game the reading of the ways
  stops at a fixed count of steps, and what it had not settled asks.
  `kinetic_extract/value_places.py` finds
  where a value may change. It reads every line of the scripts and counts
  as a change:

  - any line that sets the variable, in label flow, a `python:` block or a
    `while`, as a loop's or `with ... as` name, by an action or by its
    name;
  - a call of a function that does so, by itself or through others. One
    handed on (`Function(f)` in a `$` line, a callback), or that Ren'Py may
    call itself, may run at any time;
  - `call screen` of a screen with a button that does so, by itself or
    through `use`. From a `show screen` on it may at any time, and so may a
    screen Ren'Py shows itself (`quick_menu`, `preferences`);
  - a call whose label is not read, of any variable a line sets ("Values
    around calls", above);
  - for a label's parameter, the label and each `return` of its call, and
    for `_return` every `return` but `return _return`, which gives its
    literal (none written: None) in a label with a challenge in it and may
    give anything in another, and every `call screen`, which may give
    anything unless its buttons say what (Phase 69 item 10);
  - for an attribute (`pal.oil`), every line that sets an attribute of that
    name, whoever's it is; a property is never carried;
  - for what a collection holds (`len(jars)`, `"oil" in jars`), each line
    that changes it in place, and from a line that hands it on
    (`$ shelf = jars`) everything after. A variable whose value may be a
    collection is changed by every such line; one kept from a screen
    (`$ oven = _return`, `$ oven = renpy.call_screen("knead")`) is no
    collection where each `Return(...)` of that screen, or `return` of the
    label called, gives a number, a text or a truth.

  A scene that a shown screen's button jumps to may be come to from
  anywhere, so its tests go only by questions inside it; the lines of one
  that it or the game's Python calls, and that returns, may run at any
  time. A value that may change at any time is asked for at every test. So
  is one read through `persistent` or a call in the test itself, which may
  give another value each time (but for `len`, `max` and the like, which
  only read what they are given). Python in the game's `.py` files is not
  read.

  The chain stays a decision that asks when any of it is not proven: a
  value that is no literal, a menu Ren'Py may pass by (each choice used up
  once taken, or every choice on a condition), two ways of one route that
  another test parts (but for the tests above, each arm of an `if` counts
  as one a way may take, whatever its test says), a place that may set `x`
  at any time (a screen's button to a scene of its own, a label the game's
  Python jumps to), or a story whose tests take more steps to follow than
  the converter allows (`STEPS_MAX`, and `ASK_STEPS_MAX` for one test of
  the three kinds above; the rest ask).

  A test the story comes to only before any choice that sets its variable
  reads the variable's `default`: it is no decision, its arm for that
  value is read in line and the others are left out. The ledger says so
  twice: `branchDetection` has `skipped (the story comes to it before any
  choice that sets lamp: its default at game/script.rpy:1 takes one arm
  (else:), read in line)`, and `report` an `if arm never taken` entry for
  each arm left out. A test the story also comes back to after the choice
  keeps every arm and asks. The scenes a screen's buttons call count as
  coming one after another, as Kinetic reads them, so a choice in one
  comes before a test in the next.

  The rules before 1.24.0 (one menu, or menus nested in its choices, whose
  blocks hold every assignment) go by where the lines stand. Each tie they
  give is held against the story's ways too (docs/plan.md Phase 69 item
  5d; `kinetic_extract/tie_checks.py`):

  - every way reads the arm the tie gives: the tie stands;
  - some ways come to the test past the menu and take an arm none of its
    choices does. The tie the ways themselves give is taken when there is
    one (a choice before the menu that led past it). Else the arm is a
    route with no `when`, worded by its test: a reader who made a pick at
    the menu gets the arm it decides, one who made none is asked, and
    Play all routes reads the arm on the way back. With two such arms or
    more the chain asks everyone. Before, the arm was dropped as one no
    value takes;
  - the story comes back through the menu and a choice that sets nothing
    keeps the value an earlier pick gave, so another arm is read than the
    tie gives: the tie the ways give, else the chain asks;
  - the ways cannot tell: the tie stands, and the ledger's `conditions`
    entry says why (`notChecked`, below).

  The ways follow each arm of an `if` whatever its test says, so they may
  show another arm where no reader can go. To drop a tie the converter
  therefore plays the story, setting every variable (counters and parts of
  dictionaries too) as its lines do and taking only the arms and choices
  the values allow (a test it does not read gives one answer all through a
  play), and drops it only for an arm such a play reads. A play stops at a
  computed jump, holds a variable for unknown past a call of a function (or
  screen) that sets it, takes a screen's buttons only at a `call screen` that
  shows them all whatever the story (no `if`, `for`, `use` or `sensitive`
  in it), and goes past one only when it holds a `Return`; and there are at
  most 400 (`PLAYS_MAX`). So
  a way they do not find leaves the tie with `notChecked`. They are the
  same plays on every run.
- **ranges**: a counter (`+=` or `-=`, or whole numbers) tested against
  whole numbers. Each arm's numbers, what its test passes that no
  earlier arm took, are said as ranges joined by "or": `love 3 or more`,
  `love 1 or 2` (two numbers in a row), `love 2 to 5`, `love exactly
  4`, `love under 1`. An `else` whose numbers are more than two ranges
  is `Otherwise`. An ordinary decision, unless it follows a choice as
  above: the reader picks what fits.
- **words**: any other test, an ordinary decision. An arm that only
  assignments in menu choices give a value it takes is `If you chose:
  A or B`; else its test in words: `met_x is set`, `met_x is not set`,
  `ending is good`, `ending is not good`, an `else` the opposite of the
  one test before it, else `Otherwise`. A `default` or a `$` line
  outside a menu counts as such an assignment.

The converter reads a place that sets the variable when it is `$ x =
literal`, `$ x += literal`, `$ x -= literal`, or a `default` or `define`
of one literal (a string, number, `True`, `False` or `None`). Item 9k
names the places it does not read:

- a label's parameter (`label scene(n):`), or a keyword argument of a
  `call` (`call scene(n=2)`);
- a loop: a name a `while` test reads, or the target of Python's `for`;
- a `$` line whose value is not a literal: a call (`$ r =
  renpy.random.randint(1, 3)`, `$ name = renpy.input(...)`), another
  variable, any other expression, a list or other collection (a
  `default x = []` the script may change in place), `+=` or `-=` of an
  expression, another operator (`*=`), or unpacking (`$ a, b = 1, 2`);
- Python code: an assignment in a `python:` or `init python:` block or a
  function in one, `setattr(store, "x", ...)` (a `class` body's
  attribute, `class Look: met = 0`, and a name a function sets without
  declaring it `global` belong to the class or the function, no story
  variable: item 9p2);
- a screen: `SetVariable`, `ToggleVariable`, `SetField(store, ...)`,
  `ToggleField(store, ...)`, `VariableInputValue` or `FieldInputValue(store,
  ...)`.

A chain on its own label's parameter is no decision when every `call`
and `jump` of the label gives the parameter a literal (a positional or
keyword argument, else the parameter's literal default) and nothing in
the label's block sets it otherwise: at each call the walk reads the arm
that call's value picks, and no other (`label scene(n=1):` called with
`1` and then `n=2` reads the first arm at the first call, the second at
the second). Each call reads its arm, with what the label says around
the chain ("Labels called again", above); a call not read again reads
only an arm no earlier call read, and goes on after the call from the
`return` the first call read (docs/plan.md Phase 68 item 14c).
`branchDetection` says, once for each arm read so, `skipped (a call of label
scene takes the arm its n picks (if n == 1:): read in line)`, or for a label
not read again `skipped (each call of label scene takes the arm its n picks:
no decision)`. An arm no call's value takes is dropped, `if arm never taken:
no call of label scene gives n a value it takes`.

Any other chain on a variable a place the converter does not read sets
(a parameter some call gives an expression too), and one on `_return`
where no label with a challenge gave it (Challenges, below),
is a decision as above, its kind found from the places it does read: the
reader picks. Its `branchDetection` note ends with why, `r is set from a
call to renpy.random.randint at game/script.rpy:12: the reader picks`
(the first such place, a parameter, argument or loop first, and how many
more), and so do the ledger's `conditions` (`readerPicks`) and `kinetic
report`.

An arm no value takes is dropped with its lines, reported `if arm never
taken`: for a counter, one whose numbers the arms before it take (`the
arms before it take every whole number it tests`); else one no literal
of the variable's assignments gives, which can only be when the
converter read every place that sets it (`all 3 places that set x are
read, and none gives a value it takes`): one it does not read could give
any value, so then no arm is dropped. In a chain tied along the story's
ways (above) it is an arm no value takes there: `no value x has on a way
to the test takes it`, as it is in a chain that asks when the test is of a
value an arm sets, a counter or a part of a dictionary and every value on
the ways is known. Nor is an arm kept that a counter's lines can never
give it, whatever the way: `$ x += 2` from 0 leaves out `x == 1` and `x <
0` (`no value the game gives x takes it`). A chain left with one arm is
read in line, `skipped` in `branchDetection` with the arm it took.

The case a chain with no `else` leaves over, when no arm's test holds,
is dropped the same way, and never becomes a route, when the converter
can show that it never comes (docs/plan.md Phase 69 item 5c): every
choice the chain follows gives a value an arm takes, no literal of the
variable's assignments, its `default` among them, is left for it, or, in
a chain named whole (below), every combination of its variables' values
takes an arm. `report` then has, at the chain's first line, `if chain's
missing else never taken: every choice it follows gives road a value an
arm takes; it is no route` (or `all 3 places that set road are read,
...`, or `each of the 4 combinations of values the script gives road and
sky takes an arm`). It cannot show that where a value is set by code it
does not read or work out: a Python block or function, a screen's button,
`renpy.input`, `persistent`, a roll. Nor where a variable may be set by
its name (`sky may be set by its name at game/script.rpy:5`):
`globals()["sky"] = ...` or `VariableValue("sky", 5)` names it; a game
with `setattr(store, name, value)` may set any variable whose name some
script line has in quotes (but where it is used there and then, as above)
or passes as a keyword to a function that takes any (`put(sky=5)` to `def
put(**values)`), and `setattr(persistent, name, value)` any such field.
One that puts names together (`setattr(store, who + "_met", True)`) or runs
code (`exec(line)`) may set any at all,
which keeps the case of a chain named whole; on one variable it is not
taken to be that variable's name. The case is then an ordinary route, as
any that may come.

Such a route may end the story with no line of its own: the script runs
on past the chain into a `return`, or off the end. Often the author
forgot a value, or knows it never comes, so the ledger lists each one
under `likelyDeadEnds`: `decision` and `route` (their ids), `label`,
`source` (the chain's first line), `condition` (its heads as written) and
`why` the converter could not leave it out, such as `road 'lake' and sky
'grey' would take no arm`, `the choice 'Home' gives road a value no arm
tests` or `sky is set in Python code at game/script.rpy:4`. The summary's
`conditions` line counts them (`likely dead ends: 2`) and `kinetic report`
prints them. One that the game never reaches can be mended by hand, by
taking the route and its line out of the manifest; one it does reach is
where the game ends. A project with no `label start` has none listed, as
no walk shows where its story ends.

A decision that follows an earlier one makes a route of that case too
when only its readers see something there: a line past the chain, the
story's end, or a picture taken off, a movie stopped, a tune or a sound
started or stopped (a `hide moon` the arms jump past; docs/plan.md Phase
69 items 5c and 6). Where that is all it holds, its line is `(If you
chose: Lemon)`, which shows or plays the change. Any other such case passes
the decision.

**A test straight after its menu** (docs/plan.md Phase 69 item 6;
`kinetic_extract/straight_after.py`). A menu whose choices set a variable
and an `if` chain on it with nothing said between are one choice, written
in two places. Such a chain is no decision and gets no line of its own:
each choice goes on through the arm its value takes, as if that arm were
written at the end of the choice.

```renpy
menu:
    "Mint":
        $ tea = "mint"
    "Lemon":
        $ tea = "lemon"
scene kitchen
if tea == "mint":
    "The steam smells fresh."
else:
    "The steam smells of summer."
```

is a decision of two routes, `Mint` with the kitchen and the first line,
`Lemon` with the kitchen and the second.

- What stands between may be pictures, sounds, settings, labels and
  jumps; each route shows them once, in order. A line or a video between
  keeps the chain a decision that follows the menu.
- A choice that sets the value in a menu nested in it takes its arm by
  the nested pick. So does an answer to a chain the reader is asked at,
  and a choice made on a screen.
- Choices that take one arm share it, laid out once as a shared scene
  ("Shared tails"), from the first picture between on. An arm that shows
  nothing is no scene: each choice goes on past it by itself.
- An arm that ends the story ends its route, and one that jumps goes where
  it jumps. A choice no arm takes goes on to where the ways meet.
- A chain straight after one read so is read the same way, on to the first
  line all the choices read. One that would part choices sharing a scene
  stays a decision, as a shared scene is one.
- Only a chain whose every way comes from choices that settle its arm is
  read so. It stays a decision that follows when some way comes past the
  menu, when the tie could not be checked (`notChecked`), when the menu is
  in a called label and the chain after the `call` (or the chain opens a
  called label), or when reading it so would keep a menu before it from
  being a decision.

`branchDetection` lists the chain as `skipped`: `no decision of its own:
nothing is said between it and the menu at game/script.rpy:12, each of
whose choices goes on through the arm its value takes`. `--previous`
keeps the ids of the arms' lines, though their decision is gone.

A chain whose tests are not all on one variable as above is named whole
(item 9p): each test is said in words and the chain is a words decision
the reader picks, every arm written a route (none dropped as never
taken: the converter does not weigh such tests against each other), each
labelled by its own test, an
`else` (or missing `else`) by the one test before it negated, else
`Otherwise`. Only a missing `else` may be dropped: each combination of
the values the script gives the variables is tried on the tests (a
counter by the whole numbers its lines can give it, where it is only
compared with whole numbers), up to 20,000 combinations; an attribute's
values (`p.love`) are not seen. A test may join tests with `and`, `or`
and `not` (`not (a and b)` is said `a is not set or b is not set`); name
a value by a variable the script sets, an attribute of one (`p.love`, as
written), a pure built-in of such values (`len`, `abs`, `min`, `max`: `len(seen)`)
or arithmetic on them and numbers (`love + trust`); compare such a
value with a literal as above (`love + trust 3 or more`), with another
such value (`love is more than trust`, `love is less than trust`, `love
is at least trust`, `love is at most trust`, `love equals trust`, `love
does not equal trust`) or ask what it includes (`"alex" in seen`: `seen
includes alex`, `seen does not include alex`); chain comparisons (`1 <=
love <= 3`, each holding); and its arms may test different variables
(`if met:` then `elif trust >= 3:`). Whole-number tests on one value
joined by `and` or `or` are said as one range (`love 1 to 3`); other
parts are joined with `and` (`met is set and love 2 or more`) or `or`.
A value the test reads itself must be one the converter reads at every
place that sets it (above), where for such a test Python setting it to
a literal or adding or taking a number (`won = True` in a `python:`
block, or in a function that declares it `global`) and a copy of
another variable read so in turn (`$ mood = first_mood`) count as read
too (item 9p2): their words stay true. A test naming a label's
parameter, a loop variable, `_return`, or a value set otherwise in
Python (a roll, a function's result), by a screen or from a call is tied
to nothing (below), its `readerPicks` ending `: run-time state, in a test
named whole`; an object whose attribute the test reads, or a collection
it looks in or counts, may be made by the script's own `default` or
`define` (`default p = Stats()`, `default seen = []`), set to a list,
tuple, set or dict written out, or built from a class (a capitalised
name, `p = Stats()`, in label flow or Python), but not set from another
call (`$ picks = renpy.random.sample(...)`), from another variable or
any other way, which hold what one run happened to put there. A part
of a collection by literal keys (`flags["met"]`, `order[0]`,
`d["a"]["b"]`) is named as written, as Python writes it (`flags['met']
is set`, `order[0] is more than order[1]`; the same text is its
`--condition-names` key), when every place that sets the collection
writes out a list, tuple, set or dict of literals and every change in
place sets a part by literal keys to a literal or adds or takes a
number from one (`$ flags["visits"] += 1`; item 9p2). A test of one part
of a dictionary alone is a variable's, as above, and where a line may set
any part the reader picks. A part read by a key that is no literal
(`flags[k]`) is tied to nothing (below), and so is one, in a test named
whole, of a collection changed by a computed key or value (`$ flags[who]
= True`), by a method that changes it in place (`append`, `update`, `pop`
and the like), by `del`, by a screen's `SetDict` or `ToggleDict`,
or set to anything but a literal (`$ flags = dict(...)`): `flags is
changed at game/script.rpy:12 in a way the converter does not read`.
The note says `from a condition on met, love,
kind words`, and `readerPicks` names the first of its variables that a
place the converter does not read sets (such an object or collection). A conditional menu
choice whose test is of these forms is labelled the same way (`Kiss
(met is set and love 2 or more)`; before, `not always offered`).
`--condition-names` words each name a label says: a variable, or an
attribute or expression as written (`p.love`). An arm that leaves the
chain by a `jump`, `call` or `return` is read as a menu choice's is
(item 9p2; item 9p kept such a chain unconverted). (It and any
chain whose own join shows nothing were read in a row until docs/plan.md
Phase 69 item 6; they go on as the next paragraph says.)

A decision whose own join shows nothing before the walk goes on
elsewhere (a menu's too) goes on where the story does (docs/plan.md
Phase 69 item 6). Nested in a route of a decision, it goes on past the
end of that route: at that decision's `continueAt`, or, where it has
none, at the first item past the route, which ends the route by its own
`result` (docs/content-format.md, "Branches": a route that goes back to a
hub goes back to it). Nested in a menu or chain kept linear, it goes on at
the next of that one's lines read in a row, and on the main line at the
next item laid out. Where the story ends at the join with nothing shown,
it is a pure choice, its routes `"ending"`, and the case a missing `else`
leaves over is a route that ends it too. Before, such a chain was read in
a row (`its own join has no item of its own while the story goes on`, or
`its tests named whole, and its join has no item of its own`), and such a
menu was a pure choice, which ended the story there.

A `label` inside an arm is label flow, as Ren'Py falls through it (item
9p; before, the chain was not converted): a jump to it from elsewhere
reads the rest of that arm, then what follows the chain.

A chain in a label that tests Ren'Py's `_in_replay` is read as the story
runs it (docs/plan.md Phase 68 item 2): in the story `_in_replay` is
None, which tests false (a gallery's replay sets it to the label it
replays). An arm whose test is then false (`if _in_replay:`, `if
_in_replay and met:`, `if _in_replay == True:`) is left out with its
lines, the jumps and calls in them not followed and what they set not
set (reported `if arm never taken`, or `if chain passed over` when no
arm is left); the first arm whose test is then true (`if not
_in_replay:`, `if _in_replay is None:`, or an `else` after `if
_in_replay:`) is read in line, the arms after it left out (`if chain
read in line`); any other test keeps the part that still decides it,
as written (`if _in_replay or met:` is `if met:`, `if not _in_replay
and pick == "yes":` is `if pick == "yes":`), and the arms left are the
chain, read as above (`if chain read without _in_replay`). So a scene a
gallery replays, which restores a choice from persistent data in `if
_in_replay: $ pick = persistent.pick`, leaves `pick` as the menu set it,
and a chain on `pick` after it follows that menu. A menu choice `"Stay"
if not _in_replay:` is a plain choice, `"Wave" if met and not
_in_replay:` one on `met`. A chain that compares `_in_replay` with a
label's name (`_in_replay == "scene"`) reads it as None too, as a
setting (`if chain passed over: a setting: ...`; docs/plan.md Phase 69
item 7). A menu choice that does so, and a test that passes it on
(`f(_in_replay)`), stay as below, and so do `if` lines in Python blocks
and screens; `$ renpy.end_replay()` is passed over as before. A label
only a gallery reaches is not walked, as before.

A `$ x = getattr(persistent, "name", default)` line is read as the
value it gives there (docs/plan.md Phase 68 item 3; Variables in text,
below): the persistent field's value where the walk knows it, else the
default where nothing has set the field yet, as if the line were `$ x =
value`. So a chain on `x` whose other places the converter reads too
drops the arms no value takes, as for any literal (`$ met =
getattr(persistent, "met", False)` after `$ persistent.met = True`, then
`if met:`, reads the `if` arm in line when nothing else sets `met`);
where the line stands does not decide the chain, as for any `$ x =
literal`. Where the walk does not know the value (the field set to
different values on different ways, or what the reader types), the
line is read as `$ x = persistent.name`: a place the converter does not
read, its `readerPicks` `x is set from another variable
(persistent.name)`. A test of the `getattr` itself (`if
getattr(persistent, "met", False):`) is a test of `persistent.met`,
run-time state as below.

A chain the story ties to nothing is a question too, with one route an
arm (docs/plan.md Phase 69 item 7), whatever its test reads: a function
of the game's (`lucky()`, `seen.count(1)`), `persistent` or `renpy.`
state, a subscript other than as above (`flags[k]`), a label's
parameter, a variable nothing sets, a comparison by size with what is not
a whole number. It goes by an earlier answer or follows a choice where
the converter can show it does; else the reader picks, and `readerPicks`
says why (`calls lucky`, `reads part of flags (a subscript), not a value
the converter names`). Each arm's jumps, calls and returns belong to its
route, into later chapters and other files, and the routes meet where the
arms do. A label says the test in the converter's words where it has them
and as the script writes it where it has none (`lucky()`, `not lucky()`,
`days[k] is fair`); `--condition-names` words such a part when its key is
the part as the label shows it, each side of a test its own key:

```json
{"lucky()": "Luck was with you", "not lucky()": "Luck was against you"}
```

A `persistent` field the story's own lines set is a variable like any
other, None before the first of them runs, as in a first playthrough: a
chain on it follows the choice that sets it, and one the story comes to
before any line that does takes the arm of a first playthrough. A screen
or function of the game's may set it at any time, and `splashscreen`,
`before_main_menu` or `main_menu` before the story starts (an age gate),
so its chain asks.

What is no question:

- **Arms nobody could notice.** Arms that only set variables or call the
  game's own code show nothing and lead nowhere. The chain is passed over,
  what it sets read as Python (`if chain passed over: its arms only set
  values or call the game's own code, ...`).
- **Pictures and sounds no line is said over.** Where the arms differ only
  in pictures, it is a question if a line is said while the difference is
  on screen, or while music they start plays on. Else, and for sounds
  that play once, the first arm that shows or plays something is read in
  line, and the ledger says which.
- **The head of a loop**, for a chain named whole or tied to nothing, or
  with a `label` in an arm: the first statement of a label (past
  statements that show no line: `scene`, `show`, `$`, `play` and the like,
  and `if` blocks of only those, such as `if renpy.showing("bg"): show
  bg`, for a chain named whole with an arm that jumps, calls or returns)
  that a `jump` or `call` later in the same file goes back to (for such a
  chain, one in its own arms too), so that Ren'Py reads its test again
  each time round, on state the loop changes (a hub's "all done? then
  leave" test). The arm a reader takes the first time round is read, then
  those that leave the loop, or one that runs on past the chain when the
  first never does (`if chain at the head of a loop: ...`). Any other arm
  is left out (`if arm not read`). A chain on one variable is read so too
  (docs/plan.md Phase 69 item 8) when every way of the story takes one
  arm the first time and what the loop does can change that (`if lamp:
  jump porch` above a menu that may light the lamp); one whose value is
  settled before the loop goes by that, as above.
- **Ren'Py's own state** (`config.developer`, `renpy.android`,
  `preferences.text_cps`): the arm a reader of the folder gets
  (Settings, galleries and save migration, below).

Only two chains are still reported `if chain not converted (why)`, their
blocks skipped (the audio in them reported), their jumps and calls
followed: one an arm's head of which does not end in a colon, which Ren'Py
does not run, and one with an arm never taken that holds a label whose
lines run on past the arm. Before 1.24.0 every chain above was. A
conditional menu choice with a test it does not name still says `not
always offered`.

A decision inside a route of a menu or chain that stays linear, whose
join shows no item before that route ends (its choices go on to content
read elsewhere, such as a hub label the walk read first), goes on as
that menu's lines read in a row do, at the first item after it (item
9p2; its note says `its join shows nothing before the end of its route
of the if chain at ..., which stays linear`): before, it was a pure
choice whose routes ended the story where Ren'Py goes on.

The prompt is `Which fits your story so far?`. The prompt and labels are
the converter's phrases of the player's catalogue (the `converter.*`
messages of `player/src/i18n/en.ts`, which `npm run i18n` writes with
every language's translation into `converter/condition-words.json`; the
wheel carries a copy). The manifest's are in the game's base language
(`--base-language`, default English), and each language file gets its
own language's words (matched as the player matches a reader's
language: `de-AT` takes `de`), a choice's text inside a label from that
language's `strings` block. Every interface language of the player has
every phrase; a game language the catalogue lacks gets English, which
`kinetic report` names per language and kind: a condition's words
(the ledger's `conditions`), and every other place the story shows the
converter's words, which the ledger's `converterWords` lists with the
languages whose words are English (items 9o3b, 9o3d): a decision's
default prompt (`What happens next?`, kind `prompt`), a menu's route
labels for its conditional choices (`label`, with the routes so
labelled), a timed choice's time-out route (`(Let the time run out)`,
`timeout`, with the route) and a line before a decision saying a
choice follows (`Another choice follows.`, `Your earlier choice
decides what follows.`), or a time-out route's label when it reads
nothing of its own (`line`, with its item id and text). `--condition-names
FILE` names the variables in the labels: a JSON object of variable to
words, one string for every language or an object of language tag to
words (a language without its own takes the base language's, else the
variable's name):

```json
{"love": {"en": "Love", "fr": "Amour"}, "met_x": "Robin met"}
```

`_return` alone maps an object of values instead, naming the values a
screen's buttons return (Choices made on a screen, below), each one
string or an object of language tag to words; a value is its text as
written in `Return(...)` for a string, the literal as Python writes it
otherwise (`1`, `True`):

```json
{"_return": {"north": "Take the north road",
             "south": {"en": "Go south", "de": "Nach Süden"}}}
```

A key no chain the converter read tests is a warning on stderr, and so
is a `_return` value no screen choice returns; a file that is not such
an object stops the run (exit 2).

The ledger's `branchDetection` note for such a decision ends `from a
condition on love, kind ranges (...)`, and the ledger's `conditions`
lists each one: `decision`, `source`, `condition` (the chain's heads as
written), `kind` (`follows`, `ranges` or `words`), `follows` (the
decision it follows, a menu's or another chain's, or null),
`followsThrough` (the decisions inside that one whose picks its `when`
paths read, since 1.16.0; `[]` for none), `labels`, `englishFor`, the languages
(the base and each language file written) whose words fell back to
English, `readerPicks` when the reader picks (above; left out
otherwise), `notChecked`, why the story's ways could not tell whether the
choices decide the test (above; left out when they could, or when it
follows none), and `startingValue`. That is null unless the decision follows a
menu some choice of which sets nothing and label flow resets the
variable before that menu; then it is the value those choices keep with
where it came from, `{"value": "", "resets": ["game/script.rpy:94"],
"default": null}`: every reset that is the last on some way to the menu
(several when the ways differ but agree on the value), and the
`default`'s source when a way passes no reset. The note says the same
(`the choices there that set nothing start as "" from the reset at
game/script.rpy:94`). The summary counts them (`conditions: ...`), and
`kinetic report` lists them (Decisions made from conditions), a starting
value under its labels.

### Choices made on a screen

A `call screen NAME` (with or without arguments) followed directly by an
`if`/`elif`/`else` chain on `_return` (docs/plan.md Phase 61 item 8;
`kinetic_extract/screen_choices.py`) becomes a menu decision when the
screen, a `screen NAME` statement in any walked script, offers a choice
of buttons each returning a literal (a string, number or `True`/`False`
in `Return("x")`):

- `imagebutton`, its picture its `idle` (or its `auto` pattern with
  `%s` made `idle`, or the older form's first picture); the `hover`,
  `insensitive` and `selected` pictures are not read;
- `textbutton "Label"` (or `_("Label")`);
- `button:` with its `action`, the first literal `text` inside it its
  text and the first literal `add` its picture;
- each `hotspot` of an `imagemap`, with no text or picture.

A button with no action is passed over, and so is a `key` returning a
value a button returns; the screen's other displayables (`add
"bg.png"`, `text`, boxes) are not read, and nothing it draws ships but
the buttons' pictures. Two buttons returning one value are one. A
`timer` whose action jumps to a label (the screen's own, or a
countdown's shown before the `call screen`) adds the time-out route,
the last (Menus, "A timed choice's time-out", above).

fixtures/renpy_demo's `screen afternoon_walk` is one: two `button:`s
with a picture and a text each and a text button, called from `label
pick_walk`, give the decision `screen-pick_walk-274`, whose lake and
woods routes carry their buttons' pictures (the lake's replaced for
German by `game/tl/de/walk_lake.png`) and fill `[walk]` from
`_return`, and whose "Stay in" route returns to the choice. Its
`screen market_stalls` is another: two `imagebutton`s with `focus_mask
True`, whose pictures are full-screen canvases transparent but for one
stall each, give `screen-pick_stall-414`, each route's picture shipped
trimmed to its stall (below).

The decision:

- **prompt**: the say line just before the `call screen` in its block
  (pictures, sound, `with`, `pause` and `$` lines may stand between),
  cut at 199 characters, a language file's from that line's dialogue
  block; it stays a line of its own before the decision. With no such
  line, the converter's `What happens next?`, as a menu with no caption.
- **routes**: each arm a returned value takes (the first whose test
  holds; a test is any the Conditions section reads on `_return`), in
  the order of the arm's first button. Values taking one arm (an `else`,
  `in ("a", "b")`) are one route, labelled by their words joined with
  "or" (`south or east`) and with no picture. Values no arm takes, with
  no `else`, are one route with nothing of its own: its label is its
  line, and it goes on after the chain. An arm no value takes is left
  out with its lines, reported `if arm never taken: no button of screen
  NAME returns a value it takes`.
- **labels**: a value's words in the `--condition-names` file
  (`{"_return": {"x": "Words"}}`, Conditions above), else a text
  button's (or button's) text, its translation from a language's
  `strings`, else the value as written (`north`, `1`).
- **pictures**: each route of one image button (or button with an
  `add`) gets its idle picture as the route's `picture`, found as an ATL
  frame's picture is (a file, under `images/`, in an archive, or an
  image name), shipped as any picture with its own ledger entry (`kinetic
  media rebuild` remakes it), and a language's `tl/` replacement of it
  goes in that language file's `files` (Translations). A picture that
  shows no file is reported (`screen choice picture ... shows no picture
  file`), its route left with none. A route of a text button, a hotspot
  or several values has none.
- **trimmed pictures** (docs/plan.md Phase 63 item 10): a button picture
  is often a full-screen canvas, transparent but for one figure, so
  each route's picture ships cropped to the box of its pixels with any
  opacity (alpha above 0), whatever the screen's `focus_mask` says: the
  figure fills its row's frame. The crop is the `trim` step leading the
  picture's ledger steps (Build ledger, below), so `kinetic media
  rebuild` makes the same bytes and the media cache keys on it. A
  picture with no transparent margin ships as before; one with no
  opaque pixel ships as it is and is reported (`screen choice picture
  is fully transparent: shipped untrimmed`, with its path); an animation or a
  `.jxl` source ships as it is. The same file shown as a story picture
  ships untrimmed there, as its own output. A language's `tl/`
  replacement of a button picture is trimmed by the same rule. The
  summary's `route pictures: N trimmed to their visible pixels (of M)`
  counts them.
- **results**: as a menu's choices' (Menus, above): a route that jumps
  back to the label holding the `call screen`, or to one that only
  leads back to it, is `"return"`, back at the choice; one that reaches
  where the arms meet `"continue"`. A choice of a menu inside a route
  that jumps back there goes back to the screen choice (`returnTo`;
  Menus, "Choices that go back", above).
- **lines between** (item 9): `$` lines may stand between the `call
  screen` and the chain (`$ shade = _return`). Ren'Py runs them once the
  reader has picked, so each route reads them first. A `$` line that
  sets `_return` itself, or jumps or calls, is not one of them: the
  chain then does not follow directly.
- **`_return`** (item 9): on each route, the value its buttons return,
  so a `[_return]` field, or one reading a copy of it, shows that value
  (Variables in text, below).

The ledger's `branchDetection` note says `a choice made on screen NAME
(source), the if chain on _return at ...` with each route's values and
where the prompt came from, and the ledger's `screenChoices` lists each
such decision: `decision`, `source` (the `call screen` line), `screen`,
`screenSource`, `chain`, `prompt` (the prompt line's source, null for
the converter's words) and per route its `route`, `label`, `labelFrom`
(`names`, `text` or `value`; `timeout` for a time-out route, whose
`values` is empty), `values`, `arm` (its head as written, null for
values no arm takes) and `picture`. `kinetic report` lists them
(Choices made on a screen).

Any other `call screen` stays as before (reported `call screen: a
screen, not converted`, the walk going on after it, the chain on
`_return` after it a decision the reader picks, Conditions above). When
an `if` chain on `_return` follows it, or its screen is of this form
but no such chain follows directly, a second report says which part did
not fit, `screen choice not converted (why)`:

- a button's action is `Return` of an expression (`Return(pick)`),
  `Return()` with no value, a list of actions, or another action
  (`Jump`, `SetVariable`);
- a button is inside an `if`, `elif`, `else` or `showif` block, or has
  `sensitive`: offered only sometimes, as a conditional menu choice;
- a button is made in a `for` loop;
- the screen `use`s another screen;
- a `timer`, or any line but a button or a `key`, returns a value; a
  `key` returns a value no button returns;
- fewer than two buttons return a literal;
- no `screen NAME` statement the converter reads defines it (a screen
  made in Python, `renpy.define_screen`);
- the chain tests more than `_return` (an arm on another variable), an
  arm's head does not end in a colon, every value takes one arm, or a
  `label` stands in an arm no value takes;
- no `if` chain on `_return` follows the `call screen` directly (only
  `$` lines between, as above).

A screen choice the walk keeps linear (a route rejoining content read
elsewhere, say) or that the asset pass withdraws reads its arms in a
row, reported `screen choice unsupported (...)`, as a menu.

A screen of the other kind, one the story comes back to (a map, a room,
a fight's controls), is a screen hub, below.

### Challenges

A challenge is a `call screen` the reader plays: a lock to pick, a race
against a bar, a test of skill (docs/plan.md Phase 69 item 10;
`kinetic_extract/challenges.py`). Kinetic plays none, so the reader says
how it went, once for each call, where the challenge is:

```renpy
call screen lockpick("The lock clicks open.", "The pick snaps.")
if _return:
    "You step inside."
else:
    "You walk round to the window."
```

is a decision "What happens next?" with the routes "The lock clicks
open." and "The pick snaps.".

- **Which screens.** What the screen gives back is decided by the play:
  a `timer` returns a value, a `Return` gives one worked out
  (`Return(bar > 40)`) or stands in an `If(...)`, or the screen has no
  `Return`, `Jump` or `Call` of its own and adds a game drawn in Python
  (`add LockGame()`). A screen with two or more buttons that return
  literals, a time limit on them or not (or one such button beside one
  that returns a variable, `Return(pick_a)`), buttons made in a loop or
  an `input` asks the reader for an answer: it is read as before
  (Choices made on a screen, Conditions).
- **Where the result is read.** By the first `if` chain that tests
  `_return` or a variable it is copied to (`$ won = _return`, `$ won =
  renpy.call_screen("lockpick")`), in the label that calls the screen or,
  after `return _return`, in the one that calls that label (a wrapper).
  Each call of a wrapper that tests the result itself is read by itself
  (Labels called again), though it shows nothing.
- **Later tests follow.** A second test of the same result takes the
  route picked there, until the result is set again: one kept in a
  variable (`$ oven = _return`) is not asked for again after another
  challenge, only `_return` itself is. Where the variable may hold the
  result of one challenge or of another, by the way the story came, the
  test asks, as a decision follows one other; one on what a screen of
  the game's own Python may have given may ask too. A wrapper that gives
  its own value (`return True` in one arm, `return False` after it) is
  followed too: what a `return` gives is known where it is a literal and
  the label has a challenge in it, or calls one that has. A menu in a
  called label that returns what was picked is not a challenge: a test
  on that asks, as before. Where something is shown between the
  challenge and its first test, the decision is put at the challenge
  (its id starts with `challenge-`), its routes with no line of their
  own yet, and the test follows it. An outcome that shows nothing and
  that no later test reads is no route.
- **The words.** The texts the call passes, by the name of the parameter
  each goes to, in the screen or in the label that wraps it: a name with
  `win`, `won`, `success`, `good`, `pass` or the like gives the route of
  the success, one with `lose`, `fail`, `bad`, `miss` the failure's, and
  `title`, `prompt`, `question`, `goal`, `message` or the like the
  caption. Only a text written in the call counts, no label's or file's
  name; the game's `strings` translate it. Without one the routes are
  "Success" and "Failure" and the caption "What happens next?", in the
  story's language. They are given where the chain has one arm for each:
  `if _return:`, `if won == True:`, `if result == "win":` (a value that is
  one of those words). Another test keeps its words, `_return` in them
  said "Result": "Result 75 or more". `--condition-names` names `_return`
  or the variable, and the hints file's `decisions` words any decision.
- **Labels handed over.** In a label whose every call names two labels,
  `call pick("shed_open", "shed_shut")`, `jump expression good` goes, for
  each call, to the label that call names.

**A losing outcome dropped, or a route.** An outcome that only plays the
challenge again ("Try again.", then a `jump` back to it), straight or
through a wrapper, is no route: the challenge is read as won, and its
lines are dropped as `losing outcome` (Rolls, pools and minigames). An
outcome with lines of its own that the story goes on from, or ends with,
is a route.

**A menu in the challenge's place.** Some games have a setting that shows
a plain menu of the outcomes instead:

```renpy
label pick(good, bad):
    if persistent.skip_games:
        menu:
            "Win it":
                return True
            "Lose it":
                return False
    call screen lockpick(good, bad)
    return _return
```

Where one value of a `persistent` field leads to a menu first and the
other to a challenge, and every choice gives an outcome the challenge
has (a value returned, a label gone to, a variable set), the field is
settled to the menu's value, and that menu is the decision. The ledger's
`settings` lists it with the kind `menu`. The hints file's `settings`
wins: `{"persistent.skip_games": false}` reads the challenge.

Not read so: a screen made in Python or called by a computed name, one
that only sets a variable, a wrapper's texts put together in an
expression. `ui.interact()` after a `show screen` is no challenge either.

### Free-roam games

In a free-roam game the reader goes where a scene waits: a map, rooms or
a phone, with the scenes behind tests on the day, money, flags and quest
steps. Kinetic keeps no game state, so the converter plays the game's
state itself where it can read it, and writes the scenes out in one
order, with a decision only where the reader's choice changes the story
(docs/plan.md Phase 68; docs/free-roam/README.md holds the research, the
settled answers and how many of the corpus's worlds it can play).
CREATE.md, "Free-roam games", is the guide to converting one. The
sections below give the rules. The converter runs them in this order:

1. The scripts are parsed. Settings, galleries' copies and save
   migration are settled ("Settings, galleries and save migration"), and
   the game's own statements read. A run-time hook engine is written out
   as a world where the hints file asks for it ("Free-roam games: the
   run-time hook engine").
2. A roll or minigame that is played again on a loss keeps its winning
   arm ("Rolls, pools and minigames").
3. The scenes, the tests that open them and the variables' classes are
   read into a model ("The scene model").
4. Each screen is laid out. One the story comes back to is a hub, and
   its world the labels that lead back to it. A closed set of places
   becomes rounds or one order; a world with a clock, quest steps or
   grind is played by story day; any other becomes one decision per
   state ("Screen hubs", "The simulation by story day"). A screen the
   story does not come back to is a choice ("Screen choices and hubs
   entered more than once"). The values each world starts from are the
   ones the story brings to it ("Where the story comes to the world"),
   and a value the reader picked earlier makes versions, merged into one
   story ("Decisions in the unfolded story").
5. The story is walked from `label start`, the laid-out worlds in their
   places. A world the converter cannot lay out is kept as the scripts
   are written: its buttons' scenes are read one after another.
6. The labels only the game's own code starts are walked after the
   story, once each ("Free-roam games: labels handed to the game's
   code").
7. Every say line is counted as placed, dropped or unreached ("Coverage
   of the script", above).

The hints file changes any of these where the converter guesses wrong
("Free-roam games: the hints file"). The build ledger records each step:
`settings`, `scenes`, `hubs`, `walk`, `coverage`, `hints` and `adapter`.

`fixtures/island_demo/` is a small game with most of these parts, and
its EXPECTED.md says what becomes of each. `fixtures/free_roam/` has one
smaller project per shape.

### Screen hubs

A screen hub is a label holding `call screen NAME` (or `show screen
NAME` and a pause) at its top level that the story comes back to: some
label its buttons lead to leads back to it (docs/plan.md Phase 68 item
7; `kinetic_extract/hubs.py`). Its buttons are read with their tests
(`if`, `elif`, `else`, `showif` blocks and `sensitive`) and their
actions: `Jump("label")`, `Call("label")`, `Return(literal)` (read
through the `if` chain on `_return` after the statement),
`SetVariable("name", value)`, `ToggleVariable("name")` and
`IncrementVariable("name", n)` before one of these; sounds,
notifications and other actions that change nothing are passed over,
Ren'Py's own (`SelectedIf`, `Rollback`, `QuickSave`, `FileSave`,
`OpenURL`, `ShowMenu` of a game menu, `Screenshot` and the like)
included. A screen `timer` whose action jumps to a label (or to the
label a value set before the hub names) is one more button, the
time-out, labelled in the converter's words as a timed choice's is.

The corpus writes screens more ways than these (docs/plan.md Phase 68
item 14), and these are read too:

- `init 1 screen town():`, a screen at an init priority, as `screen
  town():`.
- A screen's parameters take the values the statement showing it
  passes (`call screen door("yard")`, `use place("smithy", "Smithy")`,
  keywords and defaults too): a button's `Jump(where)` jumps to
  `yard`, and an `if shown:` on a parameter is settled by it. A screen
  `use`d several times is read each time.
- `If(test, Jump("a"), Notify("closed"))` is two ways, each under its
  test (none when the test is settled); `SensitiveIf(test)` is the
  button's test; `Function(renpy.jump, "x")` is `Jump("x")`;
  `SetDict`, `SetField`, `AddToSet` and the like set a value the
  converter does not follow.
- An action written as a tuple with no brackets (`action
  SetVariable("a", 0), Jump("b")`) or with a list inside the list is
  read as one list. A button's action set in an `if` chain among its
  properties (a hotspot's `if open:` / `action Jump("bar")` / `elif
  barred:` / `action Jump("barred")`) is read as an `If` action.
- A button whose `Show("phone")`, `ShowMenu("phone")` or
  `ToggleScreen("phone")` opens a screen of the game's offers that
  screen's buttons too, under its own tests; a screen it opens that is
  not read (a cheat menu calling the game's own functions) is not
  offered.
- A button that only sets values no test of the story reads (an
  animation's speed) is passed over: it changes nothing the story
  plays. A panel's state, a value only screens' buttons set and only
  screens' tests read (`if collapsed_map:` around a map's buttons, the
  button folding it out `SetVariable ("collapsed_map", False)`), is the
  reader's to pick on the screen: the panel's buttons are offered
  folded or not, and the buttons folding it are passed over. One
  setting a value a test outside a screen reads still keeps the hub
  (`only sets a value: the screen stays`).
- A screen whose buttons the game's own displayable makes (`add
  MapButton(..., action=Jump("x"))`) keeps its hub, named so (`screen
  map: a button the game's own code makes at ...`).
- A scene of a hub's world that shows a screen whose buttons only go on
  (`call screen next_line(_("Ask"))` of a lone `Return(True)` button)
  goes on past it as the walk does.
- A `call screen` whose every button jumps to one label of a world (a
  door: `call screen door("town")`) is a way into that world, as a jump
  there is; the walk follows it, and the label it goes to is no longer
  unreached.
- A way into a world the story's flow does not reach as the converter
  reads it (a test menu, a scene only the game's Python leads to) is no
  way the converted story comes there: it brings no values and keeps
  nothing, and its jump stays as written. One that a computed jump the
  converter cannot resolve may still lead to keeps the world as before.
- A world whose run by story day comes to a state with no way out is
  stuck, not at the story's end (the game would wait there for ever):
  it is kept as before (`its run ends with no way out, N of its lines
  not played`), so the walk still reads its scenes one after another
  and the ways in go on to the story after them.
- A world whose layout would send a jump of the scripts to a state
  label it does not write (`HUB~N`) is kept as before (`its layout
  leads to label HUB~N, which it does not write`): the walk could not
  follow that jump, and the lines behind it would be lost. A menu of a
  scene whose choice leaves the world for a label read with the run's
  values (the road after the town, which tests a value the town sets)
  keeps its own copy of that label, which the layout writes
  (docs/plan.md Phase 68 item 14b).

docs/plan.md Phase 68 item 14d reads these too:

- A way out of a world that comes to another world's screen (the
  first shift's last table, then the second shift's floor) leaves at
  that world's label: the story after it reads the values it brings
  there as any way in does. A way out that comes to a menu asking again
  (a choice jumping back to the menu's own label) ends there.
- A way out whose story is read per state (Past a way out, below) and
  comes to a choice drawn as a screen keeps the world as before (`a
  scene shows screen NAME at ...`); the choice is still laid out as one.
  No world of the corpus is kept by this alone (docs/plan.md Phase 68
  item 17b), so the copy does not go past such a screen.
- An `if` chain at a world's label that only sets values (`if
  pier_done and hill_done and not finale_done:` / `$ finale = True`,
  kept as code with no fork) is run with the world's values, a test it
  cannot tell making what any arm sets unknown.
- A value the world reads that only the story outside it changes (a
  later chapter's `$ finale_done = True`, a gallery replay's
  `in_replay`) takes what the story brings it at the ways in, as a
  value the world changes does (Phase 68 item 9c), unless the world
  reads more than 16 such values (an open world testing hundreds of
  flags set elsewhere, whose walk of the story would carry them all at
  great cost).

docs/plan.md Phase 68 item 14b reads these too:

- A `for` loop making buttons over a list written out once and never
  changed (a `define places = [...]`, a `default` nothing changes, a
  screen's own `default places = [...]`, a `range(N)`, with
  `enumerate` and unpacking) is read once per item, the loop's names
  taking the item's values: `textbutton caption action Jump(where)`.
  An `if not eval(test): continue` over a test the list holds as a
  string is that test. A loop making no button (pictures, text) is
  passed over, as is one over any other list whose buttons do nothing
  the story reads (a gallery's hover effects). A list the story changes
  (`$ places.append(...)`, `+=`, an item set, a `SetVariable` naming
  it) keeps the hub as before (`buttons made in a for loop at ...`).
- `Function(f, ...)` of a Ren'Py function that plays a sound, shows a
  notification or redraws the screen (`renpy.play`,
  `renpy.sound.play`, `renpy.notify`, `renpy.restart_interaction`, the
  `achievement` calls) is passed over, as is `Function(f)` of a
  function of the game's own that only does such things: it sets no
  value a test of the story reads, and calls nothing that jumps, calls
  or shows a screen. `Null` is passed over too. Any other `Function`
  keeps the hub as before.
- A hotspot or button written with no space before its area or after
  an action (`hotspot(0, 0, 100, 100)action Jump("bar")tooltip
  "Bar"`), as Ren'Py reads it.

The converter reads the hub for the reader, state by state: the values
its buttons, its scenes and the labels after it set and test, each given
by a `default` or `define` or brought by the story to the hub (Where the
story comes to the world, below), are followed; a value the reader's own
menu sets inside a scene is the reader's, and a later test on it follows
that menu. Each button's visit plays to the hub again, to the story's
end, or away (a way out). A visit that changes nothing read anywhere is
idle. The hub then becomes ordinary story, in its file as labels named
`HUB~N`, the story's way into the hub sent to the first:

- **Rounds**: when the buttons that move the story on form a closed
  set, each offered until its scenes are used up and one exit opened
  only after all of them, round N is a pure choice (read every route,
  in the reader's order, then the story goes on: "Which path to follow
  first", below) of each item's Nth scene; a round of one plays with no
  choice; the exit's content follows the last round. A menu inside a
  scene stays a decision. A round's decision is `hub-LABEL-LINE-rN`.
- **One order**: when the scenes of such a set read or set differently
  in another order (a line tested on what was already seen), the set is
  read in screen order, round by round, with no choice; a line an `if`
  on the hub's values gives in another order is dropped as `other
  order`.
- **States**: any other hub is one decision per state, its routes the
  visits that move the story on or lead away, its ids `hub-LABEL-LINE-N`
  in reading order. States that play the same thing are laid out once,
  a shared span the routes reaching them go on to. Past a way out the
  story is the game's own label, unless a test on the hub's values lies
  ahead: then that part is read once per state reaching it, so a pool's
  later line about the picks or a fight's line about how it ended plays
  as the reader's path gives it.

Idle visits are no route. Their lines are dropped: `refusal` when the
button moves the story on later (a door that opens once the rest is
done), `repeat` when its lines are its own earlier visit's, else `empty
visit`. A button that shows nothing (a "Wait a while") is dropped
silently.

The build ledger's `hubs` lists each hub met: `hub` (its label),
`source`, `screen`, and either `kept` (why it stays as before: a button
that returns a computed value, a test on a value the converter cannot
tell, a way in that brings no one value of it, too many states, a scene
showing another screen, and so on) or `layout` (`rounds`, `order`,
`tree`, or `days`: The simulation by story day, below), `rounds`,
`decisions`, `labels`, `tracked` (the values followed) and `dropped`
(each line dropped, its `kind`, and the `button` for a visit). A kept
hub reads as before: the walk follows its buttons' targets one after
another. A choice whose route comes to a kept screen (the map the scene
came from, `call screen kitchen`) keeps its menu a decision
(docs/plan.md Phase 68 item 14d; `kinetic_extract/flow.py`): the route
goes on as the screen's statement does, its buttons that lead to content
read elsewhere, or to where an enclosing block's paths meet, being no
rejoin of the choice, and the menu's choices meet where that statement
goes on, as when the screen's buttons are not read. A screen there that
asks the choice again (its buttons going to labels inside the menu's
choice blocks, a "changed my mind" choice calling the screen that picked
the route) still decides where the menu's choices meet, and so does one
in a menu whose other choices jump away and none goes on past it (`jump
danced` beside "too poor" and "not today" back to the map): the
statement's way on is then no place its choices meet. Read the other
way, such a menu's choices would meet at the statement written after the
menu, often the label of the scene the jumping choice goes to, which the
choices going back to the map never reach: "not today" would read on
into the dance.

The summary counts the hubs:

```text
screen hubs: 3: laid out 2 (1 in rounds, 1 by state), kept as before 1
```

```json
"hubs": [{"hub": "cabin_room", "source": "game/script.rpy:42",
          "screen": "cabin", "layout": "rounds", "rounds": 2,
          "decisions": 2, "labels": ["cabin_book", "cabin_cards", "..."],
          "tracked": ["book_reads", "card_games", "..."],
          "dropped": [{"kind": "refusal", "button": "game/script.rpy:33",
                       "line": "game/script.rpy:89"}]}]
```

fixtures/free_roam/ holds one project per shape with the story it
unfolds into beside it (its README); `map_screen`, `visit_all`,
`job_board`, `empty_visits`, `closed_room` and `fight_loop` are hubs.

#### Screen choices and hubs entered more than once

docs/plan.md Phase 68 item 7b reads the forms games write most:

- **A choice drawn as a screen.** A screen the story shows (`call
  screen`, or `show screen` and a pause) that the story does not come
  back to, with at least two literal `Jump` or `Call` actions (in the
  screen or one it includes with `use`), is one decision of its ways
  out, read with the same buttons, tests and actions as a hub's. Before,
  the walk read every button's scene one after another. The decision
  takes the screen statement's place in its label. Its prompt is the
  line said just before the screen (pictures, sound, pauses and `$`
  lines between), cut to a prompt's length; with no such line it is the
  converter's "What happens next?". Each route goes on at the label its
  button names, the game's own, and the routes meet where those labels
  meet, as a menu's do. A value the buttons set (`SetVariable`) that a
  later line tests is followed: the story past the screen is read once
  per pick, so the line about the pick plays as the reader picked. When
  that cannot be read per pick, the decision stands and a later test on
  the pick is read as any test on a value the converter does not follow.
  A screen with one way out is no decision. A choice's id is
  `hub-LABEL-LINE`, its `hubs` record `"choice": true` with `layout`
  `choice`. A `Call` of a label that jumps away before any `return`
  (each label it falls into counted) never comes back to the screen, so
  it is a way out as a `Jump` is.
- **`Jump ("x")`.** A screen action written with a space before its
  bracket, as Python allows (`Jump ("x")`, `Call ('x')`, `SetVariable
  ("x", 1)`), is read by these layouts: a choice or a hub so written is
  laid out as any other. Before, such a screen's buttons were not read
  at all. The walk's reading of a kept screen's targets one after
  another stays as it was, following only actions written without the
  space: read so, a screen the story comes back to (a map, a room, a
  HUD) gives each scene once in screen order whatever its tests, which
  is no story a reader meets, so it is not widened. Such a kept screen's
  labels stay unreached (`screen action`), but for a scene its `Call
  ("x")` visits, which is walked after the story (Free-roam games:
  labels handed to the game's code, below).
- **Galleries.** A gallery's buttons replay scenes the story already
  tells, so the walk does not follow them: not as a route, and not when
  a screen's targets are read one after another. A gallery's button is
  one whose action is Ren'Py's `Replay`, or whose `Jump`, `Call` or
  `Start` names a gallery copy (Settings, galleries and save migration,
  below): told by its action and its label's lines, not by its name or
  its screen's. A copy is dropped as `gallery copy`. A screen whose
  name holds `gallery` is read as any other, and a `Jump` on a screen
  the story shows is the reader's choice, however much its label
  shares with another.
- **A hub with several ways in.** A hub the story enters from more than
  one place (two routes of a menu, a jump from each day) is laid out
  once per state its ways in carry: the values the hub reads, each set
  again before every way in. Ways in that carry the same values share
  one layout. A second layout's decisions are numbered on from the
  first's (`hub-LABEL-LINE-w2-r1` is the second layout's first round). A
  hub with no way in but Ren'Py's start (`label start` itself) is read
  from the script's `default` values. A way in that leaves a value the
  hub reads as the reader's last visit left it keeps the hub as before
  (`kept`: `it is entered from N places, and NAME, which it reads, is
  not set again before each`), as does a computed jump or call into it
  or an `if` arm's `call` of it (`kept`: `a computed jump, or an if
  arm's call, leads into it at SOURCE`). A `jump` in an arm of an `if`
  chain the walk does not convert is a way in as any other (Phase 68
  item 9b). The record's `entries` counts the ways in; how the story
  comes to a hub's world by its other labels and screens is under "The
  simulation by story day", "Where the story comes to the world".

- **A choice shown inside a block.** A choice screen shown inside an
  `if`, `elif` or `else` arm or a menu choice of label flow, at any
  depth, is laid out where it stands (docs/plan.md Phase 68 item 7c):
  the decision takes the screen statement's place in its block, so it
  sits inside the route of the arm or choice that shows it, and its
  routes go on at their buttons' labels as at a label's top level. Its
  prompt is the line said before it in its block, or, inside an `if`
  arm with no such line, the line said before the chain; never the line
  before a menu, whose own choice was just picked. A value the buttons
  set that a later line tests is followed when every button sets it;
  otherwise a later test on the pick is read as any test on a value the
  converter does not follow. A screen whose buttons test a value the
  label or a button changes stays as before (`kept`: `it is shown
  inside an if arm or a menu choice, and its buttons test NAME, which
  the converter cannot tell there`). A hub (a screen the story comes
  back to) shown inside an `if` arm is read where it stands when the
  values the converter follows decide the arm (Phase 68 item 9b: the
  day's map in one arm, the night's in the other); one inside a menu
  choice, or inside an arm on the reader's pick, stays as before
  (`kept`: `its screen is shown inside a menu choice, or an if arm on a
  value the converter does not follow`). Screens inside `while` loops
  and `if` chains the walk does not convert are not read.

The summary counts the choices among the laid-out hubs:

```text
screen hubs: 4: laid out 3 (1 in rounds, 2 as choices), kept as before 1
```

The layouts do not read: a hub shown inside a menu choice, a button in a
`for` loop over a list the story builds or changes (talk-topic lists
filled as the story goes, and a game's own room, door and task objects,
whose label a `SetVariable` before the `Jump` names), actions a game
defines itself (a `Function(...)` that sets the story's values or jumps,
its own classes, buttons a game's Python displayable makes with `add`),
screens shown only from Python, a scene that shows another screen of its
world (a camera view's buttons), and screens a game adds to every scene
(`config.overlay_screens`, a quick menu's map button). Many scenes such
forms lead to are still walked once each, after the story (Free-roam
games: labels handed to the game's code, below). A hub whose picks do
not exclude each other, or whose tests read the clock (a day or time of
day the scenes move on), is played by story day (below), with the other
screens of its world (rooms its buttons lead to).

### Settings, galleries and save migration

A value the reader's story does not move is a setting (docs/plan.md
Phase 68 item 12; `kinetic_extract/settings.py`), settled to one value
before the chains are read:

- **Content toggles.** A `persistent` field an options screen sets to
  literals (`ToggleField(persistent, "gore")`), which the story writes,
  if at all, only in a menu's choices (its own "show everything?"
  question, `$ persistent.gore = True`), takes the hints file's value
  (`settings`, below), else all content on: the value with which the
  chains testing it show the most say lines, counting what an arm's or
  the chain's `jump` (or the label it falls into) leads to, unless that
  comes back to the chain's own label (a gate's question leads back to
  the gate, a hub reaches the whole story); among equals the first
  value the story writes. When the story's menu sets it, its `default` is no
  candidate: the story reads it after that menu. Reported with why, as
  `a content toggle (True, False): all content on, ...`.
- **Persistent data and editions.** A `persistent` field nothing in
  the scripts writes keeps its `default`, a first playthrough's value,
  unless with it a chain always takes an arm that leaves (a `jump` or
  `return` past content) and with the other truth value none does: an
  edition flag a patron build or a code sets (`if not persistent.patron:
  "This scene comes in the next update." jump away`) reads as the
  fullest edition, reported `an edition flag nothing in the scripts
  sets: the fullest edition, ...`. One the story writes outside a
  menu's choices (an unlock, a seen mark), computes (from an input, an
  expression), or sets only in its own menus with no options screen (a
  choice it keeps in persistent data, an age gate) is not settled
  unless every value it takes is one; its chains are read as before.
- **A menu instead of a challenge.** A field one value of which shows a
  menu of a challenge's outcomes takes that value (Challenges, above).
- **The platform.** `renpy.variant(...)` is a desktop build's: `pc`
  and `large` true, `mobile`, `touch`, `small` and the rest false.
- **Ren'Py's own state**, in an `if` chain only (docs/plan.md Phase 69
  item 7): a release for a Windows desktop with a new install's
  preferences. So `config.developer` and `renpy.android` are false,
  `renpy.windows` is true and `preferences.language` is None. A test that
  names no value (`if False:`) goes by what it is.

A chain on settled values is read as the story runs it, as one on
`_in_replay` is (Conditions): an arm never taken is left out with its
lines, dropped as `setting` (`if arm never taken`, `if chain passed
over`), the first always taken read in line (`if chain read in line`),
a test the settings decide only part of keeps the rest (`if chain read
without its settings`). A menu choice shown on a setting (`"Shove him"
if persistent.rough:`) is a plain choice when the setting shows it, left
out (`setting`) when it hides it, its test less the settings otherwise.
A menu whose every choice sets the same settled toggle to a literal
(the story's own "show me everything?" question) is read as the choice
that sets the settled value (`menu read in line`), the others dropped
as `setting` (`menu choice never taken`). So a menu a toggle skips
(`if persistent.rough == False: jump calm` before it) is a menu again
with the toggle on, and its choices on the toggle are offered. An arm
or choice that holds a `label` (a quick-time menu's scene written under
the chain's `else`, which the menu's timeout jumps to) is never left
out: its menu is read as written, and in a chain an arm never taken that
holds one is passed, its lines read where the story jumps or calls to the
label (`if arm never taken: ...; its label's lines are read where the
story jumps or calls to it`).

An edition's option marked disabled (a choice whose text holds
`(disabled)`, which the game shows greyed, often beside the same
choice enabled: "Buy the dress (not enough money) (disabled)") is never
taken: it is left out with its lines, dropped as `setting` (`menu
choice marked disabled`), unless every choice of the menu is so marked.

A gallery copy is a label only a gallery reaches: no `jump` or `call` of
label flow names it (nor the game's Python, `renpy.jump("x")`, nor a
`config.label_overrides` entry), no label of the story falls into it (a
`jump` or `return` inside an `if` arm, `if replaying: return`, lets a
label fall on; a label written inside a label's block, a menu choice's
scene a replay starts at, is fallen into unless a `jump` or `return`
just above it ends the block), and it is not `start` (a label falling
into it counts, unless only a replay names that one); and either only a
`Replay("x")` (or `renpy.call_replay`) names it, or 80% or more of its
say lines a more original label holds too, three or more of them saying
something (not a helper's lone `""` pause), and it is named by the
`Jump`, `Call` or `Start` of a screen the story never shows (nor
includes or opens from one it shows), or by nothing but a string (a
gallery's list of its scenes, called by a computed `Call(ev.label)`;
then only a label of label flow is more original). A label is more
original when the story names it more directly, then when it holds more
say lines, then when it is written first. A label only gallery copies'
flow names or falls into (a replayed scene's own menu, `jump
scene_menu`) is one too, and a label's flow naming itself does not
count. Their lines are dropped as `gallery copy`, not unreached; a
screen's button to it is not followed, nor is a screen it shows read as
a hub.

A label named by a screen or a string is a copy only while the walk
reaches one of the labels it copies, reading that label or showing one
of its lines (a scene a hub's layout lays out) (docs/plan.md Phase 68
item 16c; `Gallery.copies` in parser.py, applied by the coverage once
the walk is done). One whose originals the walk never reaches (a shop's
scenes, a map's places, copying scenes of a chapter the story does not
come to) is a scene of its own, its lines unreached for the reason its
label is (`screen action`, `object`), so the coverage shows where the
story stopped short instead of hiding it as a copy. The walk itself does
not change: a screen's button to a label found a copy is still not
followed. A label only a `Replay` names stays the gallery's, copy or
bonus scene alike. `label after_load` is dropped as `save migration`: a
load's repair of an older save, which the reader's story never runs.

The hints file's `settings` gives a setting's value in place of the one
the converter settles, and its `entry` the state the story starts in
(Free-roam games: the hints file, below). The build ledger's `settings`
record lists each setting settled, its value, why, how many say lines it
hid (`hid`) and the first 20 places it changed (`places`: source,
statement, what was done); `kinetic report` prints them (`Settings:`).

### The scene model

A game the reader roams (a map, a day that moves on, places that hold
the next scene of each character's story) is read into a model of
scenes, the tests that open them and the values they change
(docs/plan.md Phase 68 item 8; `kinetic_extract/scenes.py`). The model
is written to the build ledger's `scenes` record and the summary for an
agent to check; its computed names, variable classes and gates
feed the simulation by story day (below).

- **Scenes.** The model looks for labels on a loop, where the story
  comes back. A loop label that waits on a screen whose buttons are
  read (as in Screen hubs, above) is a **hub**. A loop label whose
  paths only test values and send the story on to other labels is a
  **dispatcher**: a chain that jumps to the scene for the day and the
  time of day, a place's label that picks a character's next step, a
  `jump expression` built from a counter. From each hub button and
  each dispatcher, the model follows the paths that play no line until
  they reach one. The content found there is a **scene**: a label that
  plays lines, or, when a label opens with an `if` chain whose arms
  play different lines, each arm (`LABEL:LINE`, the arm's first line).
  A chain whose arms only vary a line inside the same scene (`if
  fed_gulls:` adding one remark) stays inside it. A label that plays
  no line but changes a value and goes back (going home, sleeping) is
  a scene of its own, with no lines.
- **Ways and gates.** Each way into a scene lists, in order, the tests
  passed on the path (a button's `if`, `showif` and `sensitive`, a
  chain's arm, written `not (...)` for an arm not taken), the values set
  on the way (a button's `SetVariable`, a `$` line before the jump) and
  a computed label's name test (`"ana_%d" % ana_step == 'ana_2'`). Its
  **gate** is the tests joined with `and`. A test the path already
  settles is dropped: a button's `Return("south")` settles `if _return
  == "south"` after the screen. A scene reached by `call` notes `then`:
  the values set after the call returns.
- **Effects.** What a scene does to the values: each assignment of a
  `$` line or a `python:` block in its body, in order, marked
  `[if TEST]` when it sits under a test and `[pick DECISION:K]` when the
  reader's menu choice K sets it.
- **Computed names.** A `jump expression`, a `call expression` and a
  `renpy.jump`/`renpy.call` of a built string are resolved over the
  values their variables can take: literals the script sets, the list
  a `renpy.random.choice` draws from, the range of a `randint`, a
  counter's values up to the literal it is compared with, the values of
  another variable it is copied from. When no value is known, the names
  of the script's labels that match the expression's fixed text are
  taken (`pattern`, as the walk does, Phase 68 item 5). A name with no
  fixed text and no known value is not resolved, and the record says
  why (`is a parameter of label NAME`, `is set from a call to NAME`).
- **Condition strings.** `eval("day > 2")` and `eval(name)`, where
  every value the script gives `name` is a string, are read as the
  condition they hold, in a gate as anywhere else. A string an object
  holds (`eval(self.condition)`, an event framework's) is recorded as
  not read: such a framework's scenes are walked after the story
  instead (Free-roam games: labels handed to the game's code, below).

Each variable a gate, an effect or a line reads is given a class, with
the reason in the ledger. A converting agent can read the class as
what the variable means to the story:

- `clock`: the day or the time of day. Its name says so (`day`,
  `time_of_day`, `slot`, `week`, `hour`, as a word of the name), or it
  copies the clock (`ana_day = day`: a cooldown, a scene that waits for
  the next day).
- `progress`: how far a story has got. It counts up by 1, is set to
  2, 3, 4 a step at a time, or is a flag the story sets, and scenes
  test it by equality or order.
- `resource`: money and other things spent and earned. It is spent
  with `-=`, or raised by more than 1 at a time, outside the reader's
  menu choices.
- `disposition`: an affection or corruption meter. The reader's own
  menu choices or screen buttons move it with `+=` or `-=`.
- `switch`: a route the reader picked. A menu choice or a screen button
  sets it to a literal. `local` when only one label tests it (a scene's
  own variant), `global` when tests in several places read it.
- `random`: drawn with `renpy.random` or `random`, and tested.
- `setting`: a value the reader's story does not move. Persistent data
  and Ren'Py's preferences; a `define` constant; a `default` nothing
  changes (an edition flag); a value set only after a load (save
  migration, `after_load`), only in a gallery replay, or only by a
  screen the story never shows (an options screen).
- `cosmetic`: tested only to pick pictures, or drawn at random and
  read only in text or pictures.
- `unclassed`: the converter cannot tell. It is never set, is a label's
  parameter, is set in Python code or from expressions the converter
  does not read.

The build ledger's `scenes` record holds the model, kept short for a
large game: at most three ways and eight effects per scene (`moreWays`
and `moreEffects` count the rest), each text cut at 160 characters, and
a variable's reason once:

```json
{
  "counts": {"scenes": 10, "hubs": 1, "dispatchers": 2, "ways": 12,
             "effects": 11,
             "computedNames": {"values": 1, "pattern": 0, "none": 0},
             "evalStrings": {"read": 0, "notRead": 0},
             "variables": {"clock": 4, "progress": 2}},
  "hubs": [{"label": "hub", "source": "game/script.rpy:42",
            "screen": "town_hub", "buttons": 4}],
  "dispatchers": [{"label": "cafe", "source": "game/script.rpy:54",
                   "tests": ["slot == 0 and ana_step < 3 and ana_day < day",
                             "not (slot == 0 and ana_step < 3 and ana_day < day)"],
                   "targets": 3, "computed": true}],
  "scenes": [{"id": "bram_2", "source": "game/script.rpy:103",
              "lines": 2,
              "ways": [{"by": "hub town_hub", "via": ["hub", "gym"],
                        "gate": "slot == 1 and bram_day < day and ...",
                        "sets": ["bram_day = day", "bram_step = 2"]}],
              "ends": ["hub"]}],
  "variables": {"clock": {"day": "named for the clock (day)"},
                "progress": {"bram_step": "counts up by 1, tested by equality and order"}},
  "computed": [{"source": "game/script.rpy:59", "by": "values",
                "labels": ["ana_1", "ana_2", "ana_3"]}],
  "notModelled": {"hub screen buttons not read: buttons made in a for loop":
                  {"count": 2, "first": "game/script.rpy:310"}}
}
```

A dispatcher's `tests` are its arms' tests (at most three) and
`targets` counts the labels it sends to; `computed` marks one that
sends by a computed name. A computed name's `labels` are the first
eight it resolves to, `count` the number when there are more, and
`why` the reason it is not resolved by values. A scene's `ends` says where its paths go: `hub` (back to the screen),
`label NAME` (on to a dispatcher or another scene), `return` or `end`.
A way's `unread` names a statement on the path the model passes over.
`notModelled` counts each form the model does not read, with the first
place it was met: hub screens whose buttons are not read (and why),
jumps to labels written inside a block, paths too many to follow, jumps
and screens from Python functions, computed names not resolved and
condition strings not read. The ledger has no `scenes` record when the
model is empty (a linear game).

The summary prints the model on a game with a hub or a dispatcher, or
with forms not modelled:

```text
scene model: 10 scenes (1 hubs, 2 dispatchers); computed names 1 resolved, 0 by pattern, 0 not; variables clock 4, progress 2
```

### The simulation by story day

A hub whose scenes run on as the story's days pass (a town whose
places hold the next scene of each character's story, a pier visited
once a day, a diner that pays per shift), and a dispatcher label the
story comes back to that sends it to the next scene by the values it
tests (a `next_day` label jumping to `day_1`, `day_2` by a computed
name), are played from the story's way in as a reader who sees each
scene once would play them (docs/plan.md Phase 68 item 9;
`kinetic_extract/simulation.py`). The scenes come out as ordinary
story, in the order the run plays them, with no decision but the
scenes' own menus and the choice of the ways out. Before, such a hub
was kept, and the walk read its buttons' targets one after another
whatever their tests; for each hub the run plays, that reading gives
way to the run.

The run reads the hub's buttons as Screen hubs (above) reads them and
the model's computed names (The scene model, above) for its jumps; it
follows a jump to a label written inside a block into the rest of that
block, and reads an `if` chain the walk does not convert by its tests.
From the state at the way in, again and again:

- **A scene that shows something new plays.** Each button whose visit
  shows a line, a picture or a menu no earlier play showed is a
  candidate; the one played least recently goes first, ties in screen
  order, so chains interleave (one character's first scene, then
  another's, then the first one's second). A ladder unfolds step by
  step; tier variants come in ascending order, as each opens; a first
  visit and a repeat with new text are both kept.
- **Waits pass by moving the clock.** When nothing new shows, the run
  looks ahead for the nearest state that opens something (64 visits and
  400 states at most): a visit that changes only `clock` values (a
  "Wait", "Sleep" or "Go home" button, the next time slot, a day of the
  week, a delay of two days) is passed. A wait's own new line plays
  once.
- **Grind is passed, but for new text.** A visit that only moves a
  `resource` (a shift's pay) is grind: the instances that show new
  lines are kept (the first shift; a later shift's one-off rush), on
  different days, and the rest are passed. A visit that spends the
  resource on something else the story reads (buying the dress) is a
  scene. When no grind the run can reach opens anything more,
  resources are taken as met (the ledger's `resourcesMet`) and the run
  goes on.
- **The ways out.** When nothing new opens, the run takes the hub's way
  out: one alone plays on; several are one decision (`hub-LABEL-LINE`,
  each route its way out's scenes). The run ends there. A hub with no
  way out ends the story after its last scene.

A hub whose picks exclude each other (a pool of jobs, a fight the
reader drives), where the run would leave a scene or a way out
unshown, is read by state as before; a closed set still reads in
rounds.

#### Where the story comes to the world

A hub's world is every label its label reaches and comes back from
(the scenes, the day's end, the rooms). The run starts where the story
first comes to it, which need not be the hub's label (docs/plan.md
Phase 68 item 9b):

- **A way in at another label.** A `jump` from outside the world to
  any of its labels, or the story falling into one (a `morning` label
  that jumps on to the map), is a way in; the run reads from that
  label to the screen, and what it shows plays once (a visit that comes
  back through it shows nothing new). A `call` of one of the world's
  scenes from outside is that scene's own use, no way in. A world that
  holds `label start` is entered there with the script's defaults. A
  `jump` in an arm of an `if` chain the walk does not convert is a way
  in too. So is a computed `jump expression` (or `renpy.jump`) the
  scene model resolves into the world, where the values the story
  brings there (below) name one of its labels: the jump goes to the
  world's layout, and the other names it could take are not read from
  it (docs/plan.md Phase 68 item 9c). One whose name the reader picked
  (a holiday's days named by the route chosen) plays the world once per
  pick (Decisions in the unfolded story, below); one whose name the
  converter cannot tell otherwise, and a computed call into the world,
  keep it as before.
- **The world's screen shown outside it.** The map shown at the
  prologue's end (a `call screen` the story does not come back to)
  whose screen the world shows again, every button jumping away, is
  where the story comes to the world: the run starts at that screen.
  Before, it was read as a choice of its buttons' ways out, or kept and
  its targets read in a row.
- **Several screens.** Each screen of the world the story waits on is
  one of the world's places: rooms a hall's buttons lead to (each its
  own `call screen`), the map shown again at each scene's end, the
  day's map and the night's in the arms of an `if` on the time of day
  (an arm the values the converter follows decide). A visit ends when
  it reaches any of them, and the state says which; a screen whose
  buttons all jump away is one place however many statements show it.
  A visit that only goes to another screen (a door, a "Back" button)
  is a `move`: passed as a wait is, unless it shows a new line. A
  screen the converter cannot read (an action it does not know, a
  countdown) is no place: a visit reaching it keeps the world as
  before. The world is played and recorded once, under the screen read
  first; its other screens get no record.

A dispatcher whose loop the story enters at another label (a `new_day`
label that sets the scene and jumps on to it) is read from there in the
same way.

**Entered at several points of the story** (docs/plan.md Phase 68 item
9c; `kinetic_extract/arrivals.py`). A world the story comes to from
several places is played once per state its ways in carry, each from the
values the story brings there: the early train and the late one come to
one town, the late one with a day gone and the stranger met, and each
route plays the town from its own. A value the world reads and changes
is the one a `$ x = ...` just before the way in sets, else the one the
earlier story left, worked out along it as Ren'Py runs it: from `label
start` with the `default` and `define` values, through jumps, calls and
their returns, each choice of a menu, each arm of an `if` chain its
tests do not rule out and each button of a screen (a label called from
many places, in a story too large to follow each call on its own, is
followed once for all of them, its `return` bringing back each value any
called label may set as unknown and each caller's own values of the
rest); a `$` line the converter can work out sets the value, any other
code storing it (a loop, a function's result, an `if` chain's arms in
Python) or a screen button setting it leaves it unknown, and where two
ways meet with different values (the reader's pick) it is unknown there.
A value the world changes that the story also set earlier is followed
the same way when every way in brings it, for one way in as for several.
A way in where a value it needs is unknown keeps the world (`... is not
known at the way in at game/script.rpy:34, where the story brings no one
value of it`), unless the story brings it as the reader picked it
(Decisions in the unfolded story, below), or brings a count (the scene
model's `resource`) with several values no test of the scripts tells
apart (the count the roads there raise by one or by two, the world
testing only `visits >= 1`, and nothing lowering it: any of them is
taken), and so does a way in the story's flow does not reach as the
converter reads it (`... which the story's flow does not reach`: a test
menu nothing jumps to, or a scene a computed jump the converter does not
resolve or a screen action it does not read may lead to). A world
already laid out earlier in the story brings its unfolded scenes' values
to a world after it. A hub's screen inside a menu choice, or inside an
`if` arm on the reader's pick, keeps the world as before. So does a
world where the run would play no scene (a notice board whose adverts
change nothing, a loop the way in already sets past every scene: `kept`:
`by story day it plays no scene`); a screen shown outside it is then
read on its own, as a choice of its buttons.

Visits that show nothing new are dropped by kind, the mildest kind
when a line is met in several ways: `repeat` (the visit's lines were
shown before, or a counter past its last test plays the same again),
`refusal` (a visit that waiting alone does not open: a door that opens
once the rest is done), else `empty visit` (a visit to a chain whose
next scene waits for another day). A scene no state of the run opens
(a flag nothing sets, tests that never hold together) is unreached,
reason `gate never held`, its `statement` the gate that did not hold.
A converting agent reads these as scenes the game shows no reader who
plays straight through.

The `hubs` record of a hub played so has `layout` `days` and a
`simulation` record; a dispatcher's has `"dispatcher": true` too:

```json
"simulation": {"played": 6, "clockMoves": 7,
               "steps": [{"button": "game/script.rpy:28", "kind": "step",
                          "labels": ["ana_1", "cafe"],
                          "clock": {"day": 1, "slot": 0}}],
               "passed": {"wait": [{"button": "game/script.rpy:31",
                                    "count": 7}]},
               "end": "way out", "clock": ["day", "slot"],
               "counters": {"pier_visits": 3}}
```

`played` counts the scenes played and `clockMoves` the waits passed.
`steps` lists each scene played (at most 60, `moreSteps` counting the
rest): the `button` that plays it (none for a dispatcher), its `kind`
(`step`, `grind` for a kept instance, `wait` for a wait's new line,
`move` for a move's),
the labels its visit runs through and the clock when it plays.
`passed` counts the visits passed, per kind (`wait`, `grind`,
`move`, `repeat`) and button. `end` is `way out` (a run that comes to
a state with no way out keeps the hub as before, below). The hub
record's `sites` lists the world's
other screens (their statements), and `entersAt` the labels, or the
statements of the world's screen shown outside it, its ways in go to
when not the hub's label. `clock` names the clock values the run moves,
`counters` the counters it caps (a counter only ever raised and
compared with literals is followed up to its last test), and
`resourcesMet` the resources taken as met. The summary prints one line
for the run after the screen hubs line, which counts the hubs but not
the dispatchers:

```text
screen hubs: 1: laid out 1 (1 by story day), kept as before 0
story days: 1 hubs and 0 dispatchers played; scenes 6, clock moves 7; passed wait 7
```

fixtures/free_roam/ `parallel_chains`, `ladder` and `grind` are hubs
played so, `meter` a dispatcher, `switches` a hub played once per side
(below).

A menu inside a scene the run plays whose choice jumps out of the world
(the smithy's `Steal his horse and ride off` jumping to a label no way
of the world reaches) forks the run on the reader's pick: the menu is a
decision, that choice's route its lines and then the story from the
label it jumps to, the world's other scenes never read on it, and the
other choices go on in the world, the run playing on after the menu
(docs/plan.md Phase 68 item 10b). A staying choice may fall out of the
menu or jump back into the world (`jump town`), and the values it sets
go on with the run. A menu whose staying choices go on in the world two
ways (one falls out, one jumps back to the town's label; or they jump to
two of its labels) is a loop the reader drives, the question loop of a
scene asking each topic once, and keeps the world as before (`the menu
at ... goes on inside the world two ways: a loop the reader drives`),
the walk reading the loop as menus; so does a menu inside a label the
run calls, or one whose choice calls or returns. One whose choices cut
the scene short is no such loop (docs/plan.md Phase 68 item 14d): when
each choice falls out of the menu or jumps to a label of the world, and
every way then comes, falling through labels and taking literal jumps,
to one label before it moves anywhere else (`jump bar_end`, the scene's
last part, where the other choice's way falls too), the menu is a
decision whose routes meet there, the story from that label read once,
with what the choices set as the reader's.

A test the converter cannot tell there names each value it reads with
its scene model class: `... reads a value the converter does not know
(met: random)`, `(seen: setting)`, `(visits: resource)`. A random pool,
a shuffle bag, an encounter left to chance and a minigame over the world
play as Rolls, pools and minigames (below) says. A test on a value the
reader types (a name, a number) is one the converter cannot tell. A run
past 2,000 plays (`its simulation plays too long`), or whose states go
round with nothing new, leaves the hub as before with that reason.

#### Decisions in the unfolded story

The game's own menus inside the scenes a run plays stay decisions, and
so does an `if` chain on the reader's picks made inside the world (a
character's arc testing what the reader answered in her first scene,
a local switch): it follows the menu that set the value, as any chain
the walk reads (Conditions, above). A world that reads a value the
reader picked before the story came to it (a global switch, a side
taken at the opening; a meter the earlier menus moved) is played once
per value: a version (docs/plan.md Phase 68 item 10;
`kinetic_extract/versions.py`). The values are the ones the story can
bring to the world's ways in, worked out as Where the story comes to
the world says but keeping each value a menu choice or a screen button
sets (at most six for one name, eight versions in all; a number the
reader's choices move through more values than six, a meter seven
menus may each raise, is played once per range the scripts' tests of
it tell apart, `trust >= 4` giving two, each played with one number of
its range, up to six ranges, unless a test reads it otherwise or a line
shows it, `[trust]`); the run asks
for them when a button's test, a chain, or a computed jump inside the
world reads a value it does not know, and when its ways in bring a
value it needs one of several ways. Only a value the reader's own
choices set is played so (the scene model's `switch` and `disposition`
classes, The scene model above): a counter the story raises, a flag it
sets, a random draw keep the world as before.

The versions' plays are merged into one order:

- **What every version plays, in the same order, comes once**: the
  market's first line, the scenes every side shares, the way out.
- **What only some versions play is a decision** (`hub-LABEL-LINE-vN`,
  the hub's label and line and a count), each route the part one set of
  versions plays, labelled and decided as an `if` chain on the values
  is: following the menu that set the value when one menu's choices set
  it (`follows`, each route's `when` the choices of its versions, the
  versions with no route passing it at `continueAt`), else worded by
  its condition (`seen_fish is set`, `met exactly 0`), the other
  versions a placeholder route. Versions on a number are worded as a
  range where their values run on from the lowest or to the highest
  (`trust 2 or more`, `trust under 2`, not `trust 2 or 3`), and a range
  played as one of its numbers as the range. Parts of versions that do
  not overlap, one after another (the side's market line, then its own
  place), are one decision of a route per side; a `$` line every version runs among
  them goes into each route when every version has one, else after the
  decision when nothing in it reads what the line sets, else the
  decision ends before it.
  One straight after the menu that set the value, nothing said between,
  is no decision: each choice reads on through its version's part (since
  1.24.0; "Conditions", "A test straight after its menu").
- **A scene the versions play in different orders** comes out in each
  version's place: the mill once, the well before it on the south road
  and after it on the north, each copy a route of its own decision (or
  in its choice's own route, straight after the menu).

A version that meets a new value it does not know asks again, up to
four times. A world whose values the story cannot bring, or whose
versions differ where the condition cannot be worded, is kept with that
reason. The `hubs` record of a world played so has a `versions` record:
the names, the values of each version in play order, and the number of
decisions the merge made (one read in its menu's choices counted); its
`simulation` record is the first
version's run:

```json
"versions": {"names": ["side"],
             "values": [{"side": "guild"}, {"side": "smugglers"}],
             "decisions": 1}
```

fixtures/free_roam/ `switches` is such a world: the side picked at the
opening decides the market's line and the place of the second day, one
decision following the opening menu, and Tamsin's arc follows her first
scene's menu.

A screen of ways out the story does not come back to (a choice, Screen
hubs above) whose button is offered only on a value the reader's own
choices set and the converter cannot tell there (`if brave:` around a
`textbutton`, `brave` a `switch` or `disposition`) is a decision with
that button a conditional choice, labelled as a menu's `if` choice is:
following the menus that set the value (`Dark alley (If you chose:
Climb the old wall)`), else worded by its condition, in each language's
words. Before, the choice was kept (`button at game/script.rpy:8: its
test (brave) reads a value the converter does not know`) and its ways
out read one after another. A test on a value the story itself sets (a
progress flag a later day sets, a counter), on a random draw or on one
of Ren'Py's own values keeps it as before: offered at every place the
screen stands, such a button's route would bring a later scene's lines
forward to where the story first shows the screen.

### Rolls, pools and minigames

Kinetic has no dice and no skill to test: what a game leaves to chance
or to the reader's skill comes out as the outcome that moves the story
on, read once (docs/plan.md Phase 68 item 11;
`converter/kinetic_extract/chance.py`, with the hub stage and the
values shown in text).

- **A roll or a minigame whose losing outcome plays it again**: an `if`
  chain on a value drawn at random (every place the scripts set it
  draws it: `$ luck = renpy.random.randint(1, 6)`, `randint(1, 3)` in a
  `python` block), on `_return` just after a `call screen` or a call of
  a label that plays one and passes its result on (Challenges), or on what
  `ui.interact()` or `renpy.call_screen` gives just after a `show
  screen` (an exam's answer, a bar stopped in the middle). An arm whose
  way comes back to the chain, or to the same screen or draw earlier in
  its file (the exam started over from its first question), before
  meeting another fork, loses: its block, then what follows the chain
  when it falls out of it, through labels, literal jumps and calls
  stepped over. Coming back by at most one jump, it is dropped when its
  test takes every value but some (`else`, the absent else, `!=`, `not
  in`, an order test: the low rolls, the wrong answers lumped
  together), or when it shows no line and sets nothing (a click on
  nothing). The chain keeps the other arms; left with one, it is read
  in line. Its losing lines, those of the labels its losing arms call
  and those on their way back, are dropped as `losing outcome`, each
  chain reported (`roll: losing outcome dropped (else:), ...` or
  `minigame: ...`), and the screen's statement is settled: a free-roam
  world whose scene shows it goes on past it, and it is no hub of its
  own. Left as it was: a chain an arm of which comes back by way of
  other labels (a chance event, then back to the place; a place of a
  world), or on a test of one value with lines of its own (a topic
  asked about; one of several scenes drawn again and again) or setting
  a value (a thing picked up); one a menu on the losing way offers a
  way out of (try again, or give up); one with no losing arm, or none
  that goes on.
- **A test that draws itself** (`if renpy.random.randint(1, 2) == 1:`,
  `if tobin_step == 1 and renpy.random.randint(1, 100) <= 13:`): each
  draw is taken as holding. An arm whose test is then always true is the
  chain's last, read in line when it is the first (a picture drawn from
  two shows the first), the arms after it dropped as `losing outcome`
  and the chain reported (`roll: its first arm read, ...`); a draw
  beside a test of the story's values holds the first time the rest of
  its test does (an encounter happens on the first visit it can),
  reported `roll: a draw taken as holding ...`. A draw never keeps a
  scene from the reader: in an arm that shows no line and leaves (`if
  renpy.random.randint(1, 100) > 30: return` before a dream, the dream
  skipped) or whose chain shows lines in another arm, it is taken as
  failing, the arm not read when its test then never holds, reported
  `roll: a draw that would keep the story's lines from the reader taken
  as failing`. Before, such a chain was not converted, its lines
  skipped. In a world the hub stage reads the test so too: a draw can
  hold, and the first arm that can is taken, but for one that would keep
  the story's lines from the reader.
- **A random pool or a shuffle bag** the story draws from by day: a
  list written out as a `default` or `define`, drawn by
  `renpy.random.choice(pool)` (its first member) or `pool.pop()` (its
  last), changed by `pool.remove(x)` and `pool.append(x)`, a
  `renpy.random.shuffle(pool)` leaving it in its written order: the
  simulation by story day plays each member once, one per day it could
  be drawn (`call expression tale` naming the member drawn). A pool
  changed any other way keeps its world as before.
- **A cosmetic random value** shown in text (`$ song =
  renpy.random.choice(["a waltz", "a sea shanty"])`, `[song]`) takes the
  first value (Variables in text).

fixtures/free_roam/ `random_pool` (three tales over three nights, the
fiddler's tune) and `minigame` (a reel-in bar, its miss lines dropped)
come out so.

### Free-roam games: labels handed to the game's code

A free-roam game keeps its scenes' label names in its own Python, and one
line of it jumps to whichever is due (docs/plan.md Phase 68 item 16e;
`kinetic_extract/handed_labels.py`, `handed_starts` in `flow.py`):

```renpy
define bakery_2 = Event("bakery", label="bakery_day_2")
$ town.add("bakery", "bakery_day_2", day="Monday")
$ places.append(Place("icon.png", "bakery"))
```

No `jump` names those scenes. The converter follows each name through the
code without running it, back from every place that jumps
(`renpy.jump(x)`, `renpy.call(x)`, `renpy.call_in_new_context(x)`,
`Jump(x)`, `Call(x)`, `jump expression x`) to the strings that reach `x`.
A name may be kept in:

- **an object's attribute**, set by its constructor or by any line:
  `Event(label="tide_scene")`, then `renpy.jump(event.label)`. An
  attribute is told by its name alone, whatever object holds it, and
  `x.label`, `x["label"]` and `x.get("label")` are one;
- **a function's argument**, by place or by keyword, through any number
  of calls: a room filled at run time (`house.set_event("Attic",
  "attic_noise", day=2)`), a quest framework's `label=` (kept by its
  `**fields` too), a custom action class (`MoveTo("library")`),
  `Function(go, "mill")`, a screen shown with arguments;
- **a list or dict a loop goes over**: `for p in places: textbutton
  p.icon action Call(p.to)`, the places written out or appended as the
  story goes;
- **a joined name**: `"map_" + area.name`, `"at_%s" % place`,
  `"to_{}".format(x)`, `f"to_{x}"`, `room.replace(" ", "_") + "_" +
  thing.name`. Each combination of the parts' strings that is a label
  the scripts define counts;
- **text the code runs**: `'Jump("rock_pool")'` in a table of hotspots,
  where the scripts call `eval` or `exec`;
- **a data file**: with a script that reads JSON or `.ini` files
  (`json.load`, `ConfigParser`), the strings under the key the jump
  reads (`room["enter"]`), in every such file under `game/` or in its
  archives.

Only a label the scripts define counts, and only one a jump can name: a
label an object holds that no jump reads is not followed.

When the game plays such a scene is not worked out: that depends on the
hour, the place and what the player did. So each is walked after the
story, once, as one of the other starts is, in the order things bring
them on. A label is due once the walk has read the label its name is
written in, a label whose Python names its object (`$
add_event("tide")`), or an object that names its object
(`after="lamp"`); those due come first, first come first read. When none
is due, the first one left in the script's order is read. A computed jump
in label flow that nothing ties to such a label does not take it as a
candidate; a label only a jump in label flow makes, and a string of the
scripts names, stays that jump's own ("The walk follows labels"). A
variable the story sets has no known value at such a scene, so an `if` on
it is read with both arms.

A scene the code only calls (`renpy.call(x)`, `Call(x)`, `call expression
x`) comes back at its `return`, so a decision in it goes on at the next
such scene ("Scenes that return early", above). The `return` of one it
may jump to ends the story.

**A kept screen's `Call ("x")`.** The buttons of a screen the layouts
keep, written with a space before the bracket, are still not read one
after another at the screen ("Screen choices and hubs entered more than
once", above). A scene such a button calls comes back to the screen, so
it is a visit: it is walked after the story, after the labels then due,
when the walk has read the place that shows the screen. A `Jump ("x")`
so written goes elsewhere and stays unread.

Not walked: Ren'Py's entry labels, a gallery's copy of a scene, a label a
world's layout already shows, a scene that adds no new line, and all of
them with `--label`. The summary counts them (`walk: 12 labels handed to
the game's code, which jumps to them, walked after the story`), and the
ledger's `walk` lists them as `handedLabels`.

### Free-roam games: the hints file

Where the converter guesses wrong about a game, a hints file tells it
(docs/plan.md Phase 68 items 12 and 13; `kinetic_extract/hints.py`):

```sh
.venv/bin/kinetic extract <project> [<project> ...] <out> --hints hints.json
```

It is a JSON object. Each key changes one thing the converter decides,
where it decides it; any other key is a usage error naming it (exit 2):

```json
{
  "settings": {"persistent.gore": false},
  "entry": {
    "state": {"met_guide": true},
    "answers": {"game/script.rpy:12": "Yes, I helped"},
    "follows": [{"question": "ep2:game/script.rpy:7",
                 "decision": "ep1:game/script.rpy:8",
                 "choices": {"Yes, I helped": "Help the stranger",
                             "No, I walked on": "Walk on"}}],
    "from": {"ep3": "ep1"}
  },
  "classes": {"turn": "clock", "money": "progress"},
  "interleave": {"by": "chain",
                 "pins": [{"scene": "bram_1", "after": "ana_2"}]},
  "scenes": {"keep": ["cabin_door:89"], "drop": ["cafe"]},
  "outcomes": {"game/script.rpy:22": "game/script.rpy:24"},
  "decisions": {"game/script.rpy:41": {
    "prompt": "Which job today?",
    "labels": {"Garden work": "Weed the garden"}}},
  "versions": {"drop": [{"side": "smugglers"}]},
  "adapter": "screens",
  "branchRule": "pictures"
}
```

Sources are `game/FILE:LINE` as the build ledger writes them, `epN:`
first with several builds; scene ids are the ledger's `scenes` ids
(`LABEL` or `LABEL:LINE`, The scene model, above), `epN:` first with
several builds.

- `settings`: a setting's value by the name a test reads, in place of
  the one the converter settles (Settings, galleries and save
  migration, above). A name no test reads is refused.
- `entry.state`: variables' values as the (first) build starts, in
  place of their `default`. A name no script mentions is refused.
- `entry.answers`: a menu, by its source, read as the choice whose text
  is given, the others and the menu's captions dropped as `setting`;
  what that choice sets (`$ helped = True`) is the story's state from
  its start (an entry questionnaire).
- `entry.follows`: a later build's question about an earlier build's
  decision (Several episodes, one game, below). Either may be a menu or
  an `if` chain the walk made a decision of, by its `if` line; an `if`
  chain's choices are its routes, in order.
- `entry.from`: which earlier build a later one goes on from (`"ep3":
  "ep1"`; `null`, from its own defaults), in place of the build just
  before it. A build that does not exist, or one not earlier, is
  refused.
- `classes`: a variable's class where the converter's guess is wrong:
  `clock`, `progress`, `resource`, `disposition`, `switch`, `random`,
  `setting` or `cosmetic` (The scene model, above). The ledger's
  `scenes.variables` gives the class with `the hints file's class (the
  converter's: ...)`. An unknown variable or class is refused.
- `interleave.by`: `"chain"` plays a world's chains one at a time, each
  to its end before the next starts, instead of by story day (`"day"`,
  the default). A closed set then plays in screen order with no rounds.
- `interleave.pins`: each `{"scene": ID, "after": ID}` holds a scene
  back until the other has played. A pin that would leave the run with
  nothing to play is released (the ledger says so). Pins that order
  every scene of a world are refused: the file gives no full scene
  order, nor does any `order` key.
- `scenes.keep`: a scene the converter leaves out (a refusal, an empty
  visit, a repeat) is played: in a closed set, after the round in which
  its gate first holds; by story day, on the first day it can be.
- `scenes.drop`: a scene the converter plays is left out, its lines
  dropped as `hints`; what it sets still holds (a chain goes on past
  it).
- `outcomes`: a roll's or minigame's `if` chain, by its `if` line, to
  the arm taken, by that arm's `if`, `elif` or `else` line: the arm is
  read in line, the others dropped as `hints`. A chain whose other arm
  holds a label is left as written (reported). A line that is no `if`
  chain, or an arm of another chain, is refused.
- `decisions`: a decision the converter makes itself (a hub's round or
  pick, an `if` chain's decision worded by its condition, a menu with
  no caption), by its id or the source it is made at, to `{"prompt":
  TEXT, "labels": {LABEL: TEXT}}`. Only the converter's words change:
  a game's own caption or choice text stays (the ledger says so), and
  route ids stay as converted. A key that matches no decision is a
  warning.
- `versions.drop`: versions of a global switch (each `{NAME: VALUE}`,
  the value the choice sets) left out: the choices that set them are
  dropped with their lines as `hints`, a menu left with one choice is
  read in line, and the world plays only the versions kept. An
  unknown variable or value is refused.
- `adapter`: how the converter reads the game's free-roam framework
  (`kinetic_extract/adapters.py`): `screens` (the default: screen hubs
  and dispatchers, as above), `hooks` (a game's own run-time hook
  engine, below, with the key `hooks`) or `none` (no world laid out; the
  walk reads the scripts as written). An unknown adapter is refused, the
  known ones named.
- `hooks`: `{"register": NAME, "autorun": NAME}`, the hook engine's two
  functions (below): the one that registers a scene on an object, and
  the one that has a scene run by itself. The adapter `hooks` needs both
  and is refused without them, the missing key named; a value that is no
  function's name, or the key with another adapter or none, is refused
  too. A function the scripts do not define stops nothing: a warning and
  the ledger's `adapter` record name it, and the scripts are read as
  written.
- `branchRule`: `"pictures"` reads a menu whose choices show no
  different pictures (the same `scene` and `show` statements in each
  choice's block and the labels it jumps to or calls, one level deep)
  as its first choice, the others dropped as `hints`. Off by default.

Each name the file gives is checked against the parsed projects before
the walk; the first unknown one stops the run with its name (exit 2).
The build ledger's `hints` record lists the keys given (`keys`), the
adapter and interleaving in force, and, per key, what the run did
(`applied`: each class replaced, scene kept or dropped with its lines
shown, pin held or released, outcome, menu folded and decision
renamed). `kinetic report` prints the keys and how often each applied
(`Hints file:`), after the settings.

A hint can also keep a world the converter would lay out: an entry state
past a chain's last step leaves the map with no way out. So when a run
has a kept world and a hint that changes how worlds read (`settings`,
`entry.state`, `entry.answers`, `classes`, `interleave`, `scenes`,
`outcomes`, `versions` or `branchRule`), the converter parses the
project again and lays out its worlds without those hints, and then, when
several were given and a kept world is laid out, once without each. The
`hints` record's `keptWorlds` lists each world the hints keep: its `hub`
and `source`, the `hints` and the kept `reason`. The hints named are
those that, left out alone, let the world be laid out, or all of them
when no single one does. The summary and `kinetic report` say the same:

```text
hints file: hub island at game/script.rpy:170 kept as before because of
entry.state, laid out without it: its run ends with no way out, 17 of
its lines not played
```

A run with no kept world, or none of those hints, does no extra work.

### Free-roam games: the run-time hook engine

Some games run their own engine on top of Ren'Py (docs/plan.md Phase 68
item 15; `kinetic_extract/hook_engine.py`;
docs/free-roam/hand-converted-case.md): rooms of objects, one loop that
waits for a click and runs the scenes registered on the clicked object
by `call expression`, and scenes that register the next scenes at run
time with literal arguments, `pin_hook(OBJECT, LABEL, scene=ROOM)`, and
`play_on_entry(LABEL, scene=ROOM)` for a scene that plays once the next
time a room is entered (each game has names of its own for the two).
Read as Ren'Py, the story is `label start` and a loop of computed calls.
Where the hints file asks for it and names the two functions, the
converter reads the engine instead, from the scripts alone (no game code
runs), and writes its world out as a screen hub the simulation plays by
story day (above):

```json
{
  "adapter": "hooks",
  "hooks": {"register": "pin_hook", "autorun": "play_on_entry"}
}
```

Without that the converter knows nothing of the engine, reports nothing
about it and reads the scripts as written (reading it doubles a build's
conversion time, and its world plays in no game yet, docs/plan.md
Phase 68 item 15c).

- Beside the two functions named it reads: functions that call
  `pin_hook` with a parameter as the label, or a name set from one of
  their `*args` (`label = args[1]`), as wrappers that register (a
  wrapper passing its `**kwargs` on to `pin_hook` gives the hook its
  keywords; a wrapper that names the object from its arguments,
  `pin_hook("day_" + str(day), label, scene="calendar")`, registers on
  the object its body works out for each call's literal values),
  functions whose names say they remove, clear or replace what the
  register function registers (a verb and that function's own word:
  `drop_hook`, `clear_hooks` or `swap_hook` beside `pin_hook`), the
  store `pin_hook` writes into, and clock functions (a function setting
  a variable named for the day or the part of the day from its
  argument).
- Each label registered with a literal name is a scene: a flag
  (`kinetic_hook_LABEL`, `kinetic_auto_LABEL` for an autorun) the
  registering line now sets to 1 and the removals to 0, and a button of
  the world offering the label while its flag is set. An autorun, and a
  hook registered `once=True`, clears its flag as it plays; autoruns
  come first in screen order.
- A registered label that shows nothing (no line, menu, picture or
  screen, in it or in the labels it calls or jumps to) and changes no
  registration, the clock or the store is the engine's bookkeeping
  (where a character stands, what they wear): it is no button and no
  runner call plays it, and what it sets is not followed (the record's
  `quiet` count).
- A removal reads its literal arguments: a label, a keyword filter
  (`label=GROUP` clears every registration whose call gave that value,
  or, without that keyword, whose label is the value), an object (and
  its room) clearing what is registered on it, and no argument at all
  inside a registered scene clearing that scene. A replacement clears
  the old label and registers the new one.
- A clock function called with literal arguments is read as the
  statements its body runs for them (its tests on the argument decided,
  other tests kept as `if`s, a `renpy.call` of a literal label kept as a
  `call`), in a generated label the call now calls. Each value the
  scripts pass it is also a button of the world (evening comes, the
  night passes), so the clock moves when no scene moves it.
- The hook runner (a label that `call expression`s a name read from the
  store) called with a literal object and room runs the scenes
  registered there in a generated label: a clock function's dawn hooks
  play as the night passes, and such scenes are no buttons. Called with
  an object named from one value and a literal room (`"day_" +
  str(day)`), it runs each scene registered on an object that name
  makes, while the value names it (`if flag and (day == 3): call`). Its
  other calls, and every other `call expression` (the engine's dispatch
  into rooms and objects), are passed over: the world plays what they
  would.
- A registration's gate function (`func="NAME"`, or a list of them, any
  of which may hold) whose body is `if TEST: return True|False` lines
  and a last `return`, reading the game's values and not the hook's
  record, is read as that test: the scene's button, and the runner calls
  that fire it, wait for it (a scene for the evenings plays in the
  evening).
- A store loaded from a JSON data file (`STORE = json.loads(renpy.file(
  "F").read())`, the file loose under `game/` or in an archive) sets
  the flags of the hooks and autoruns the file holds and clears the
  others; a store set to a literal clears them all.
- The click loop (a label that waits for an interaction and calls the
  runner or the engine's click handling with values it read, with the
  labels that fall or jump straight into it showing nothing) is the
  world: each jump into it goes to `kinetic_hooks`, a label showing the
  world's screen. The simulation plays it by story day, the engine's
  day and part of the day its clock; when nothing is left to play, the
  story ends there (the end of the build's content), the ledger's hub
  record giving `"end": "nothing left to play"`.
- The flags' values as the story comes to the world are worked out
  along the story before it (kinetic_extract.arrivals), each call
  walked on its own and the world's own labels not walked, the flags
  the world's buttons read included, and the ways in the story's flow
  does not reach left aside. A scene the story before the world may or
  may not register (an `if` on a value it does not settle) is offered.
  A value the world reads that the story brings to a way in more than
  one way (a day counter set by Python functions as well as by the
  world) takes its `default` (the world's record lists each such value,
  its value and the way in as `entryGuesses`), and the world is kept
  only for a value with no `default`.
- Every scene's flag is the world's state, a scene the runner fires
  inside another one included, and a flag a scene's menu sets is
  offered as the choice that sets it (the scene plays, whichever way
  the reader went). What the labels the world's scenes call change (a
  clock kept as a label the story before the world calls too) is
  followed from the values the ways in bring. Such a label's parameters
  that its own tests read take the values its `call` passes (`call
  change_part("evening")` testing the part it was asked for), and a
  Python helper it calls with no arguments, whose body only sets values
  it declares `global` to literals by `if` tests (the part of the day's
  name set from its index), runs there as written. A Python function
  that shares a label's name and that nothing in the game's Python or
  screens calls is not counted as setting anything (`call NAME` reaches
  the label).
- Inside a scene, a menu whose choice calls a label that comes back
  having changed nothing the world follows (a cheat menu raising a
  meter, a quest log) is read as written, a decision of the scene. A
  menu whose choices call the world's labels (a clock, a runner), return
  or jump (a bed's "sleep till morning", "not yet") is no decision: each
  choice its tests allow is a visit of its own, and the simulation picks
  one, as it picks a button; the choice's lines are read in a row.
- A test inside a scene that reads a value the converter cannot tell
  there (the engine's own bookkeeping: who is in the bar tonight,
  whether a dialogue is open) is taken as failing, as a draw is, and the
  scene plays on: the world's record counts such tests as
  `testsTakenAsFailing`. A scene whose reading still fails (a menu the
  reader loops through) is left out of the world, which plays its other
  scenes: the world's record lists each as `leftOut`, the scene, its
  button and why. Scenes a pick leaves unplayed (one of
  two scenes that clear each other) are counted in the record's
  `simulation` as `linesOfferedNotPlayed`. The world plays by story day
  only; of the scenes that show something new, the ones the clock lets
  play soonest go first (this evening's before the next morning's).

Every line keeps its number: a rewritten statement stays on its line,
a call of a generated label where it needs more than one, and the
generated labels and screen are one more script, `game/~hooks.rpy`. A
registration whose label is not written out, a clock call with values
not written out and a data file not found are listed in the record's
`notRead`.

The build ledger's `adapter` record says what was read and written:
`registers`, `removes`, `clock`, `runners`, `loop`, the counts of
`scenes`, `autoruns`, `buttons`, scenes `firedByClock` and `quiet`
labels left out, and the lines `rewritten` per kind. Where the scripts
define no function of a name the hints file gives, the record is
`"hookEngine": "not found: the scripts define no NAME"`, a warning says
the same, and the scripts are read as written. With no `adapter`, or
with `"screens"` or `"none"`, there is no record.

What it does not read yet: rooms entered through the engine's room
labels (registrations made only in a room's own label are missed), an
object's own click label (a label name the object holds, which the
engine calls by computed name: passed over with the other dispatch, so
the scenes only it reaches are not reached), the older engine form
with no `pin_hook` (`play_on_entry(ROOM, LABEL)` and labels
substituted for an object's click), hook menus, priorities and a
scene's `return False` stopping lower ones, and a move to the next day
whose scene runs the engine's new-day routine through every
character's daily labels (more than the hub stage copies into one
scene: the scene is left out, and the world stays in its first day).

The world is laid out only where the hub stage can play it (Screen hubs,
above). Where it keeps the world (its reading or its simulation running
too long, a value with no `default` it cannot tell at a way in), the
build is read again without the adapter, as the scripts are written, and
the record says so: `"hookEngine": "found, not used: its world was kept
(WHY); the scripts are read as written"`, with the counts of what it
read. Where it lays the world out, the build is also walked as the
scripts are written, and the world is kept only where the lines it
places (or drops, a refusal or a repeat shown in the scene that plays
instead) are short of the lines that walk places by no more than a
tenth, or ten lines: a world stuck early, its later scenes registered in
scenes it cannot read, is read as written (`"hookEngine": "found, not
used: its world places or drops N lines, the scripts as written place M;
the scripts are read as written"`). A world kept records both counts,
`linesPlacedOrDropped` and `linesPlacedAsWritten`. The game's lines are
read as any game's are, with the adapter or without it: a build whose
own say statement looks its lines up in a JSON dictionary converts in
the dictionary's English (A say statement that looks lines up in a
dictionary, above).

### Which path to follow first

A menu may pick which storyline comes first: each choice jumps to its
storyline (setting a variable, `$ first = "river"`, or not), and each
storyline ends in an `if` chain that jumps to another storyline's start
or, once every storyline has been read, on to one join (with three or
more storylines, often by flags each storyline sets, `$ seen_mill =
True`). Ren'Py reads every storyline once, in an order the first pick
sets, then goes on at the join. Read as label flow, each chain's jump to
another storyline rejoined content read elsewhere, so the menu stayed
linear (`choice N rejoins content read at ...`) or became a tangle of
chains (docs/plan.md Phase 61 item 10; `kinetic_extract/follow_first.py`).

Such a menu is a pure choice (no `continuingRoute`;
docs/content-format.md, "Branches") whose routes are the storylines,
each the storyline's content up to its chain, which goes; the join's
content is laid out once, straight after the last route. Each route
returns to the choice until every route has played, then the choice
closes and the story goes on at the join: with Play all routes on, in
the choices' order; with it off, the reader picks the next storyline
on the choice offered again, so the reader sets the order where
Ren'Py's first pick did. A menu nested in a storyline stays a decision
inside its route, one ending at the storyline's chain too (below).

fixtures/renpy_demo's `label day_begins` menu is one: its kitchen and
garden storylines each end in a chain jumping to the other or, once
both are read, to `label midday`, and convert to the pure choice
`menu-day_begins-241` (two of the summary's `4 menus skipped` are those
two chains). Its `label next_day` menu is another, with a scene between
storylines and a storyline holding a menu: the baker's and the potter's
chains play a door, a dark screen and a blank line before going on to
the other storyline, laid out once as `menu-next_day-370`'s `between:
true` span `shared-between`, and the baker's storyline holds a menu
whose two ways fall through to its chain, the decision `menu-baker-382`
inside the baker's route.

The converter proves the shape before the walk, on its program:

- the menu is a decision of two or more choices with no condition on
  any choice, each choice passing nothing a reader sees (`$` lines, a
  sound) to a `jump` to its own storyline's label;
- every way from a storyline's start reaches its chain (a fork of `if`
  arms each passing nothing but labels to a literal `jump`), past
  nothing that returns, jumps to a computed label, or reaches another
  storyline, the menu or the join; a menu or `if` nested in a storyline
  has every way meet again inside it or at its chain (below); nothing
  outside (an earlier `jump` or `call`, a computed jump's candidates)
  enters a storyline; and the storyline shows a line, a picture or a
  video before its chain, on its way or in a nested menu's or `if`'s
  ways, and past its last `call`;
- every chain's arms go to other storylines' starts or to the join,
  the same for every chain, reached by a literal `jump` and leading to
  a line, a picture or a video; the join may open with statements that
  show nothing (a sound or music, a `stop`, a `hide`, a bare `with`, a
  `pause`, `$` lines), which are passed over to its first line, picture
  or video and play on that item as cues do on any item (docs/plan.md
  Phase 64 item 1), or to a decision whose every way leads to one
  (below), but a `jump`, `call` or `return` before it, or a menu or
  `if` that cannot be such a decision, leaves the join showing nothing;
  an arm going on to another storyline may show a scene first (below),
  an arm going on to the join shows nothing, and no arm runs Python;
- the chains' tests read only variables the menu's choices set to
  literals, label flow sets to literals on every way through a
  storyline, a literal `default` or `define` gives, or label flow sets
  before the menu to one value there (as for "follows", Conditions,
  above); played from each choice with those values, the chains read
  every storyline once and then go on to the join.

**A menu or `if` ending at the chain** (docs/plan.md Phase 63 item 6).
A storyline may end in a menu or an `if` whose every way meets at the
storyline's chain: its ways fall through to the chain, or jump to labels
that each end with a `jump` to the chain's label (an `if` whose arms
only jump, none to another storyline, counts as such a nested `if` when
a chain follows it). Ren'Py reads one way, then the chain. The menu is
proven as before, and the nested menu or `if` stays a decision inside
its route, as any nested menu does: its routes are the route's last
content, and its `continueAt` is the join's first item, past the route,
which the player reads as the route ending (docs/content-format.md,
"Branches": a join past the route holding a decision leaves that route
too). So the route's end acts as ever: with Play all routes on every
nested route plays, then the next storyline (through the scene between
storylines, when there is one); with it off the reader reads the nested
way picked and the choice is offered again, or the story goes on at the
join after the last storyline. The storyline must still show something
of its own: a nested decision's ways count, so a storyline that is only
a nested menu meeting at its chain is proven, but one whose menu's ways
show nothing, with nothing else shown, is not (`a storyline shows
nothing before its chain`). A nested menu or `if` with a way leaving
the storyline (a `jump` to the join, to another storyline or elsewhere)
is a near miss (`a nested menu's choices leave the storyline`, `a
nested if's arms leave the storyline`). A nested decision's
`branchDetection` note names its storyline's chain as where its ways
meet (`reaches the join at` the chain's `if`, or the label its ways
jump to), with a scene between storylines too. An `if` in a storyline
that tests the menu's own variable (`if first == "hill":` in the hill
storyline) tests the order the reader takes the storylines in, which
the player does not track: it stays a words decision, both arms read,
its note saying `it tests the reading order a 'which path to follow
first' menu sets (<the menu's source>), which the player does not
track: kept as a words decision` (docs/plan.md Phase 63 item 6b;
docs/future.md, "Cosmetic gaps from the corpus survey").

**A join that opens with a decision** (docs/plan.md Phase 64 item 2).
The join may open, past statements that show nothing as above, with a
decision: an `if` chain the converter converts (often a "follows"
chain on what an earlier menu set, Conditions, above, whose arms only
`jump`), a menu or a screen's choice, each way of which leads, past
labels, literal `jump`s and statements that show nothing, to a line, a
picture or a video. The menu is proven, and its pure choice closes
into that decision: the converter lays out the line it writes before
any menu or chain straight after another decision's join (`Your
earlier choice decides what follows.` before a following chain,
`Another choice follows.` before another chain, a menu's caption; "The
walk follows labels", above), straight after the last storyline (and
the scene between storylines, when there is one), the join's sounds on
it; the choice closes onto that line, the ledger's `joinItem`, and the
join's decision hangs off it. That decision then acts as it does
anywhere: a following decision takes the route of the reader's earlier
pick with no choice shown, and a menu shows its choice. A chain whose arms jump, which
straight after any other decision's join stays linear, becomes a
decision here. A way of the join's decision that `return`s, jumps on to
another menu or `if`, or reaches another statement that stops it before
anything shown is a near miss (`a way of the join's decision shows no
line, picture or video`, at that statement); a join opening with an
`if` the converter does not convert is one as before (`the join shows
no line, picture or video`). No format change: it is the line that
keeps any decision straight after another decision's region off that
region's last item.

fixtures/renpy_demo's evening has both kinds of join: the clock or the
cat first (`label evening`), whose join `label supper_bell` plays the
bell before its first picture, which carries the bell; and who washes
up first (`label supper_bell`'s menu), whose join `label after_dishes`
is a menu, the pure choice closing onto the converter's `Another choice
follows.` before it.

**A scene between storylines** (docs/plan.md Phase 63 item 5). In each
storyline's chain the arm going on to another storyline may show
content before its `jump` (a sound, a picture with a transition, a
blank `" "` line or two, the sound stopped), which Ren'Py plays once
between one storyline and the next, never before the join, while the
arm going on to the join is a bare `jump`. When every arm going on to
another storyline, in every chain, shows the same content, the menu is
proven, and that content is laid out once, straight after the last
storyline and before the join's content, as the pure choice's
between-only shared span (`between: true`, docs/content-format.md,
"Branches"), which every storyline route's `then` names: the player
plays it while another storyline is unread this pass and skips it after
the last, going on at the join. Its items are converted as any content
(pictures, transitions, sounds, blank lines), from the first chain's
first arm going on to another storyline, so its lines take that arm's
translations; its result is the default, `ending`. "The same" is the
same statements in the same order, each with the same arguments as the
converter reads them: the kind and a line's text and speaker, a
picture's name, file, attributes and transition, an audio statement as
written (its spaces collapsed), a video's file and fields, an ATL
block's lines; where a statement stands does not count, nor do labels
between them or comments. Arms that differ, or a join arm that shows
content, are near misses (below).

The menu's `branchDetection` note says `a pure choice, a 'which path to
follow first' menu`, lists the chains and the join (with a scene, `going
on to another storyline's start through a scene between storylines
(shared span S, between: true, ...)`, and the span's own `shared span
S (plays between one storyline and the next, never after the last,
between: true; ...)`), and ends `read every route in the reader's
order, then the story goes on at ...`; the ledger's `followFirst` lists
each such decision (`decision`, `source`, `routes`, `chains`, `join`,
`joinItem`, and `between`, the scene's span id or null), and `kinetic
report` under `Which path to follow first`, with a line naming the
scene's span; each
chain that was a decision candidate is `skipped`, `ends a storyline of
the menu at ...`, and the parser's `if chain not converted` report of a
chain named whole that only jumps goes with it. Anything like the shape
but not proven (an arm going elsewhere, a test on a value the script
rolls or sets in Python, a storyline entered from elsewhere, a nested
menu with a choice leaving the storyline, chains that would read a
storyline twice) is read as before, with its reports. A menu the
asset pass withdraws reads its storylines in a row, then the join.

**Near misses** (docs/plan.md Phase 63 item 4). A menu that passes the
first condition above and has the shape's mark, but fails a later
condition, says which one failed and where. The mark is an `if` that
ends one of its storylines: found on a way from the storyline's label
before the menu's choices meet, each of its arms running straight
(past labels, `$` lines and anything shown, with no fork, `call` or
`return`) to a literal `jump`, and one of those jumps going on to
another of the menu's storylines. A plain menu whose choices jump to
scenes that rejoin has no such `if` and is no near miss, nor is a scene
ending in an `if` on the choices' variable whose arms go on to other
scenes. A near miss is read as before, and:

- its `branchDetection` note (or, for a menu that stayed linear, its
  reason) ends `not a 'which path to follow first' menu: <condition>
  at <file:line>`, the line where the condition first failed;
- the ledger's `followFirstNearMisses` lists it: `decision` (the
  decision it became, null when it stayed linear), `source` (the
  menu's line), `condition` and `at`;
- `kinetic report` counts near misses on its `Which path to follow
  first` heading and gives each (`near miss at <menu> (decision D)` or
  `(stays linear)`, then the note's words); `--json` has them as
  `followFirstNearMisses`.

The condition is one of these phrases, which stay the same from release
to release (`kinetic_extract.follow_first.CONDITIONS`):

- A storyline's way to its chain: `a storyline does not reach a chain
  on every way`, `a nested menu's choices leave the storyline`, `a
  nested if's arms leave the storyline`, `a storyline returns before
  its chain`, `a storyline makes a computed jump`, `a storyline goes
  back to the menu`, `a storyline reaches the join before its chain`,
  `a storyline reaches another storyline before its chain`.
- What comes just before the chain: `a call returns straight into the
  storyline's chain`, `a storyline shows nothing before its chain` (no
  line, picture or video on its way or in a nested menu's or `if`'s
  ways).
- The chains' arms: `chain arms going to another storyline show
  different content` (a scene between storylines that is not the same
  in every such arm, or shown in some and not others; at the first arm
  differing from the first chain's first such arm, at its first
  statement that differs, or its `jump` when it ends sooner), `a chain
  arm going to the join shows content`, `a chain arm holds statements
  in an if the converter does not convert` (a chain whose test the
  converter cannot read, so its arms' lines are not read), `a chain arm
  runs Python before its jump` (a `$` line), `two storylines end in the
  same chain`, `a chain arm goes back to its own storyline`, `a chain
  arm goes somewhere other than another storyline or the join` (two
  joins, or a scene before the join), `a chain never goes on to the
  join`, `a chain goes on to no other storyline`, `the join shows no
  line, picture or video` (at the join's first statement: nothing but
  statements that show nothing before its next `jump`, `call`, `return`,
  the file's end, or a menu or `if` the converter cannot make a
  decision, such as an `if` it does not convert), `a way of the
  join's decision shows no line, picture or video` (at the `return`,
  `jump`, menu or `if` that stops that way, else at the decision).
- Who enters a storyline: `two storylines share content`, `a storyline
  is entered from elsewhere` (at the `jump` or `call` that enters it).
- The chains' tests: `a chain tests a value not set to a literal` (a
  roll, a computed value, `+=`), `a chain tests a value set elsewhere`
  (in a place label flow does not read, such as an `if` arm or a
  `python` block), `a chain tests a value the menu is reached with more
  than one of`, `a chain tests a value the converter cannot read`, `a
  chain takes no arm`.
- Played from each choice: `the chains would read a storyline twice`
  (at the chain whose arm goes back), `the chains would leave a
  storyline unread` (at the chain that goes on to the join too soon).
- After the walk: `the join's first item is not the first item past
  the storylines` (at the first item past them), a menu proven before
  the walk whose pure choice's close would miss its join, kept as the
  walk's decision with its continuing route; `the scene between
  storylines is not read straight after the storylines` (at the scene's
  first line), a menu proven before the walk whose scene the walk does
  not read as the first thing past the menu's storylines, so it cannot
  become the between-only span: kept as the walk's decision, the scene
  in the join's content, rather than left there in silence.

### Variables in text

Ren'Py fills `[name]` in every text it shows, from the game's variables
as it shows it (`renpy/substitutions.py`): a line, a speaker's name
(`Character("[mc_name]")`, `DynamicCharacter("mc_name")`), a menu's
caption and choices, and an image's file name (`image dress =
"dress_[outfit].png"`, `scene expression "room_[time].png"`). The
converter fills a field where it knows the value at that point, the
same on every way the story reaches it (docs/plan.md Phase 60 items 9q
and 9q2; `kinetic_extract/values.py`, `interpolation.py`, `fill.py`):

- **A field as Ren'Py reads it.** `[[` is a literal `[`, and the
  converter writes it so (`[[Peek]` shows `[Peek]`, as in Ren'Py). A
  field is an expression (a name, `persistent.name`, `crew[1]`,
  `ranks['cook']`, any Python Ren'Py 7.4 and later evaluates, such as
  `[n + 1]`), then `!` and conversion flags, then `:` and a format spec:
  `!r` repr, `!s` str, `!t` the value translated (each language file's
  `strings` translation of it), `!i` the value's own fields filled, `!q`
  its `{` doubled, `!u` upper case, `!l` lower case, `!c` its first
  letter capitalised; `[gold:.2f]` formats as Python does; `[x=]` shows
  `x=` before the value's repr. A field Ren'Py would refuse (one that
  never ends, a `!` with no flag) keeps the whole text as written.
- **`%(name)s` fields** (docs/plan.md Phase 67 item 9b). Before it
  fills the `[` fields, Ren'Py formats a line's text, a menu's caption
  and a choice's text with Python's `%` against the store while
  `config.old_substitutions` is on, the default (`renpy.say` and
  `renpy.menu`, `what % tag_quoting_dict` in Ren'Py 8.5's
  `exports/sayexports.py`), and so does the converter, with the values
  of the rules below and `--values`: `%(name)s` shows the variable
  `name` (a text's `{` doubled, as Ren'Py's `TagQuotingDict` doubles
  it, so `{b}` in a value shows as written), a Character its name;
  flags, width, precision and the conversion apply as in Python
  (`%(gold)03d`, `%(rate).1f`, `%(name)r`, `%(name)-8s`). Python reads
  the text in one pass, so `%%` is one `%` and `%%(name)s` a literal
  `%(name)s`. The `[` fields are then filled in what that gives, a
  value's own too, as Ren'Py fills them after. A `tl` dialogue block's
  line is formatted as the line is; a `translate strings` block's
  `new`, a `show text` string, a speaker's name and a screen button's
  text are not, as in Ren'Py. A field the converter cannot fill stays
  as written and is reported as a `[name]` field is (below): a value
  it does not know, a key that is no variable's name (`%(p.name)s`,
  which Ren'Py shows as `<p.name unbound>`), a format that does not
  fit the value (`%(name)d` of a text), or a conversion other than `s`
  of a Character. A text Python refuses (a key that never closes, a
  `*` width, no conversion) is kept whole, as written. Since Ren'Py
  looks a menu's text up in `strings` after formatting it, a caption or
  choice holding a `%(name)s` field is not translated by its `old`,
  which holds the field as written; the converter leaves it in the
  game's language too.
- **One value everywhere.** Every place the script sets the variable
  (any file: `define`, `default`, `$`, Python blocks, screens) sets the
  same value, a literal or one worked out from such values (`_("Ann")`
  and `__("Ann")` are `Ann`, translated in each language, below; `"a"
  + b`, `b.title()`): it shows everywhere, before its first `$` line
  too.
- **The value where it is shown.** Every place that sets it is one the
  story's flow runs and the converter reads: a `define` or `default`, a
  `$` line, the assignments, `if` and `try` statements of a `python:`
  block (not one in a loop or a screen, nor `python hide` or `python
  in`), in label flow, a menu's choice block or an `if` arm the walk
  lays out, or a block of an `if` the walk does not convert (below); a
  function called where the story runs (below); or one in a label the
  program never reaches from `label start` (an `after_load`, a label
  nothing jumps to, and the lines a label with no block of its own
  falls into), which a reader of a new game never runs, though not one
  of Ren'Py's labels that run before it (`splashscreen`,
  `before_main_menu`, `main_menu`). Its value at
  each statement is worked out on the walk's program from `label start`
  (kinetic_extract.flow, the graph item 6c's resets use): through
  jumps, a `call` into its label and back at that label's `return` (or
  its file's end) after that call alone (each called label is worked
  out once per call), every choice of a menu, and the arms of an `if`
  chain the values do not rule out (`if name == "":` after a name the
  converter knows takes one way). A computed jump or call goes to its
  own candidates and every label a string of the game names. Where two
  ways meet with different values, the value is unknown there (a choice
  that changes it, then the join), and known again once a line sets it
  on every way; a Character and a text of its name meet as that text. A
  statement the walk does not reach from `label start` (`--also-label`,
  `--include-unreached`) knows only the first kind, and so does every
  statement of a story whose walk would take more than 3,000,000 steps
  (`CALL_VISITS_MAX`), its other values reported "is set as the story
  runs, in a story too large to follow".
- **An `if` the walk makes no decision of** (its test is a setting,
  such as `renpy.variant("small")`, or no reader could notice its
  arms): what its blocks set is worked out as Ren'Py runs them, an arm
  the values rule out not run (Ren'Py's own `_in_replay` is None and
  `main_menu` False for a reader of a new game, unless the script sets
  them), the others met with the way past the chain. An arm holding a
  jump, a call, a `return`, a menu or a loop leaves what it sets
  unknown after the chain, unless it is ruled out; one holding a
  statement the converter cannot read (`init`, `define`, `python hide`,
  a statement the game defines) leaves the chain's variables set where
  the converter does not read, as before.
- **The game's own functions.** A `def` at the top level of an `init
  python` block (defined once, never set as a variable), whose body is
  assignments, `if` and `try` statements, calls and `global`
  declarations with a `return` only at its end, runs where the story
  calls it: `$ ask_name()` sets the `global` names it sets there, `$
  pet = pet_name("cat")` and a field `[pet_name('cat')]` give what it
  returns (a field only from a function that sets nothing). What it
  sets is known only when every mention of its name in the scripts is
  such a call the story's flow runs: one passed as a callback
  (`config.say_arguments_callback = f`), a screen's `Function(f)` or a
  call in an expression keeps its names as written. A function whose
  value differs as the game runs (`renpy.random`, a test of run-time
  state) gives no value, but for a random choice from a list written
  out, `renpy.random.choice(["a waltz", "a sea shanty"])`, which gives
  its first (docs/plan.md Phase 68 item 11; before, `[song]` kept as
  written).
- **A dict or list changed by a key** (`$ names["mc"] = "Ann"`, the same
  in a `python:` block) has that value from there, read as any other
  value along the story (before item 9q2 its first value showed after
  the change); one changed by a key the converter does not know, by a
  method (`names.update(...)`), by a screen action (`SetDict`) or in a
  function it does not run is unknown there.
- **An object's attribute** (`[c.name]` of `define c = Person("Ann")`, or
  `default`): what its class's `__init__` sets it to, run with the call's
  arguments, when the class is defined once at the top level of an
  `init python` block with no base class, decorator (`@property`
  aside) or attribute hooks (`__getattr__`, `__setattr__`), and nothing
  else ever writes an attribute of that name: another method of the
  class, `x.name = ...` on any object (Ren'Py's `config`, `gui` and
  the like aside), a screen's `SetField`, `FieldInputValue` or
  `ToggleField`, `setattr`. A game that writes attributes by a computed
  name (`setattr(x, name, ...)`, `__dict__`) gets none. `self.c = Character(name, ...)` shows
  the name. A property (`@property def c(self): return
  Character(self.name)`, no setter) is what it returns, worked out from
  the object's attributes (Phase 64 item 14).
- **An object of a Character subclass** (Phase 64 item 14): a class
  deriving from `ADVCharacter` or `NVLCharacter` (item 14b), directly
  or through the game's own such classes, makes a Character, an
  NVL-mode one for `NVLCharacter`'s (NVL mode and show text, above). With no `__init__` the call names it as
  `ADVCharacter(name, kind=None, **properties)` does (`define d =
  Voiced("Dan", color="#0000cc")` is a Character named `Dan`); an
  `__init__` that passes its arguments on (`super().__init__(name,
  **kwargs)`, `super(Pair, self).__init__(...)` or
  `ADVCharacter.__init__(self, ...)`) is run with the call's arguments,
  the Character made from what it passes, `**kwargs` included; one that
  never calls ADVCharacter's makes no Character the converter knows.
  The object's `name` is that Character's name, and its properties and
  the attributes its `__init__` sets are read as for any object; a
  Character made `kind=self` takes the object's name when it gives
  none and its colours under its own.
- **A Character** shows its name, its own fields filled in turn (`[e]`
  is `Eileen`); a Character's variable set to a text later (`$ e =
  renpy.input(...)`) is that text, and its lines show it as the
  speaker's name, as Ren'Py shows a text there, with no Character's
  colours.
- **A choice made on a screen** (Phase 61 item 9; Choices made on a
  screen, above): `_return` is, on each route, the value that route's buttons
  return, shown as Ren'Py's `str()` shows it (`red`, `7`, `True`), so
  `[_return]` and a field reading a copy of it (`$ shade = _return`,
  between the `call screen` and the chain or in an arm) are filled on
  that route, and after the arms meet where every way reaching the line
  agrees (a route that goes back to the screen does not reach it); where
  the routes differ the field stays as written (`differs on the ways
  ...`). A route several values take (an `else`, `in ("a", "b")`) gives
  no one value. A called label's `return`, a `call screen` the converter
  does not convert and a call it does not follow leave `_return`
  unknown, the ledger's why ``is the value a call or `call screen`
  returned, which the converter does not know here``.
- **`renpy.input(...)`** gives its `default=`, what a reader who presses
  Enter gets (the player has no text input); with none, or an empty
  one, it is what the reader types, which the converter does not know,
  unless the script then puts a value in its place (`name.strip() or
  "Ann"`, `if not name: name = "Ann"`), as games usually do. An `input`
  bound to the variable on a screen (`VariableInputValue("name")`,
  `FieldInputValue(obj, "name")`) keeps its value, which Enter keeps.
- **`getattr(persistent, "name", default)`** (docs/plan.md Phase 68
  item 3) is `persistent.name` where the converter knows that value
  (`$ persistent.name = name` earlier on every way to the line), else
  the default where nothing has set the field yet on any way to the
  line, or the script never sets it: the story is read as a first
  playthrough, whose persistent data is empty (Ren'Py's empty field is
  None, which a game reading it with a default means as the default).
  So `$ hero = getattr(persistent, "hero", _("Anonymous"))` in a later
  episode converted alone fills `[hero]` as `Anonymous`, and a field
  read back before the line that sets it shows the default there and
  the value after. The default is worked out as any value (`_()`, a
  variable); `store.persistent`, a `python:` block and a field
  (`[getattr(persistent, 'pet', 'Rex')]`) read the same. With no
  default (`getattr(persistent, "name")`), or where the field is set on
  only some of the ways to the line, the value is unknown, as
  `persistent.name` is there: the field stays as written, its why
  ``is read from persistent.name, which ...``. A persistent field a
  `getattr` reads with a default, set only by `$` lines and Python (no
  `default persistent.name`), is followed along the story, not taken as
  one value everywhere, so `[persistent.name]` too is unknown before
  the line that sets it. Conditions read such a line as the value it
  gives (Conditions, above).
- **An unknown field stays as written**: a value the reader types, one
  set by a function the converter does not run or one called where it
  does not follow (a say callback, a screen's action), in a loop or a
  screen action, an object's attribute other than those above, a value
  that differs on the ways reaching the line, a name the script never
  sets. The item's ledger notes say `kept as written: [x] (x
  why)`; a filled one says `filled [x] as 'Ann'`. The ledger's
  `interpolations` has `counts` (fields filled and kept, and texts, per
  kind: `line`, `speaker`, `prompt`, `label`), `kept` (each item or
  decision that keeps a field: its `kind`, `item` or `decision` and
  `route`, `source`, and each field's `field`, `expression` and `why`)
  and `byVariable` (the kept fields per expression, the most first, with
  why and five examples); the summary counts them (`interpolations: 120
  filled, 12 kept as written (2 expressions; ...)`), and `kinetic
  report` lists them (Interpolations kept as written).
- **`--values FILE`** gives the values the converter does not know: a
  JSON object of a variable or dotted name to a text or number, such as
  `{"mc_name": "Alex", "persistent.nick": "Al"}`, used where the
  converter knows no value (or the reader types it), never in place of a
  known one. A key no text the converter read shows is a warning on
  stderr; a file that is not such an object stops the run (exit 2).
- **Image names.** An image's file name or a `scene expression` / `show
  expression` string with a field is filled with the values where the
  picture shows, then read as any other (a file, an image name, a
  colour), so its lines show the right picture and the media requests
  name the right file; the ledger note says `image 'room_[time].png'
  is 'room_day.png' with the values where it shows`. With a field
  unknown there it resolves nowhere, as before: its lines are kept over
  the last visual, the report naming the field (`unresolvedVisual: image
  ... names a variable the converter does not know here ([time] ...)`).
  Ren'Py fills the name again at each line while the picture shows (its
  `DynamicImage` looks the name up at each interaction), so where the
  value changes before the next `scene` or picture of its tag (`show
  pic`, then `$ pose = "b"`, then a line), that line and those after it
  show the picture of the new value (item 9q3): an image item of its
  own, as a `show` there would give, with no transition, the media
  requests naming its file, and the ledger note `the picture of
  game/script.rpy:5 again from this line, ...`; a picture replaced so
  before any line showed it is no item (its transition goes to the new
  one). A route's first line shows the picture as it was at the menu,
  then its own changes. Where the value changes to one the converter
  does not know there, or at an `extend`, which continues a line one
  item shows, the picture resolves nowhere, as before item 9q3 (`...
  names a variable that changes while it shows ...`).
- **Dotted speakers.** A say statement's speaker is evaluated as Ren'Py
  does (`renpy/ast.py`'s `eval_who`): a name of the `character` store or
  the store, else the expression. A dotted one no Character define names
  (`c.c "Hello."`) is an object's attribute (item 9q3): where the
  object rule above gives it a Character (`self.c = Character(name,
  color=color)`), its lines show that Character's name, filled, in the
  colours it was made with (`color`, `who_color` and `what_color`
  worked out from the call's arguments, as a define's are read; a
  define with the same name gives its colours first); where it gives a
  text, the text is the name, with no Character's look, as Ren'Py shows
  a text speaker. Any other stays as written, noted `dotted speaker
  ...`. Phase 64 item 14 reads more of what a game's Python builds,
  each speaker shown the same way (its Character's name, filled, and
  colours; a text as the name): an object of a Character subclass said
  with directly (`d "Hi."`) and its properties and attributes (`d.t
  "Hello."`, above); a variable holding a Character a game's function
  returns, set at init (`ann = person("Ann")` in `init python`, `$ cy
  = person("Cy")` in an `init` block) or along the story (`$ bo =
  person("Bo")`), its function run as for any value; a dict of
  Characters with literal keys, said with directly (`cast["a"]
  "Hi."`) or copied out (`$ b = cast["b"]`); a dict filled key by key
  at init (item 14b): made once by a `define` or an `init python`
  assignment (`chars = {}`), then its parts set after it at init,
  outside any label, function or class (`chars["a"] =
  Character("Ann")` in `init python`, over several lines too; `$
  chars["b"] = ...` in an `init:` block; `chars.update({...})` with one
  dict and keywords), run in the order written, the files in the order
  read, a part the story sets later followed from there; a dict a
  function fills is not read; and a Character whose name
  is in `__()` (`self.c = Character(__(name))`), its name the text
  inside, translated by the game's `strings` as a define's `_()` name
  is, in a speaker and in a field (`[ann.c]`). A Character's name the
  converter cannot work out (`Character(random.choice(...))`, a key it
  does not know) keeps the speaker as written, noted as before, with
  nothing in its brackets filled (`chars["a"]` stays so). A store namespace's Character (`define e.a = Character(...)`)
  is a Character define (item 9m).
- **Translations.** A dialogue block or `strings` translation is matched
  by the text as the script writes it and filled with the same values,
  in its own language for `!t`, `__()` and `_()` values; its `from` is
  the hash of the manifest's filled text. A prompt or label over its
  limit after filling is cut as the converter cuts one (text_tags.cut).
- **A `_()` value in each language** (docs/plan.md Phase 68 item 4). A
  field whose value is a text marked for translation (`$ hero =
  _("Anonymous")`, a `default` or `define` of one, or the default of a
  `getattr(persistent, ...)`) shows in each language file that text's
  translation from the language's `strings` block (`old "Anonymous"`,
  `new "Anonyme"`), as a menu choice's text is translated, so a
  translated line `"Bonjour, [hero]."` reads `Bonjour, Anonyme.`; with
  no translation of the text there, the language shows it as written.
  The main language shows the text as written. A value with no `_()`
  (`$ hero = "Anonymous"`) is shown as written in every language, as
  Ren'Py shows it, unless the field says `!t`; a value marked on some
  ways to the line and not on others, the same text, is shown as
  written too. A `strings` text so used counts in the ledger's
  `strings_used`. `_p()` texts are not translated so.

## Several episodes, one game

A game released as several Ren'Py projects (episodes) becomes one
Kinetic game (docs/plan.md Phase 25): list the projects in story order,
then the output folder.

```sh
.venv/bin/kinetic-extract <episode1> <episode2> [...] <out> \
    [--decoder MODULE:FUNC ...] [--story-id ID] [--title TEXT] \
    [--game-version TEXT] [--hints FILE]
```

- One continuous story: each project is parsed and walked on its own,
  and episode 2's items follow episode 1's in one manifest. Each
  episode's decisions stay within it, but for these (docs/plan.md
  Phase 68 item 12):
  - Each build starts from where the one before it ends (or the
    earlier one the hints file names, `entry.from`): a variable a
    build reads and never sets (no `default`, no `=`) starts at the
    value the build before it sets it to, when that build sets it to
    one literal only. A build's own `default` holds, as in the game.
  - A later build's question about an earlier build's choice ("Did you
    help the stranger?") follows that decision when the hints file
    maps it (`entry.follows`: the two menus' sources, `epN:` included,
    either of them an `if` chain the walk made a decision of,
    and which choices of the question stand for which of the decision;
    without `choices`, the same order): it shows no choice and plays
    the route of the earlier pick. A question
    the file does not map stays a decision, as does one whose mapping
    names no menu or choice the walk laid out (reported).
  - A build converted alone asks its entry questionnaire as a decision
    at the start, unless the hints file answers it (`entry.answers`)
    or gives the state the earlier builds leave (`entry.state`):
    Free-roam games: the hints file, above.
- Ids: every item, decision and route reference from project N gets
  the prefix `epN-` (`ep2-bg-room-008`, `ep2-menu-start-37`), so ids
  are unique and the same on every re-run with the same order. Saved
  progress is keyed by item id, so keep the order (adding an episode at
  the end changes no earlier id). An id that would pass 64 characters
  loses characters from its name part, never from its trailing number.
  A single project gets no prefix: its output is exactly as before.
  Shared span ids take no prefix: they come from the scene's label and
  are unique across the whole game, so a later episode's span of a
  label an earlier one used takes a suffix (`shared-<label>-2`). Route
  ids are unique only within their decision and take neither.
- One `media/` folder: identical media across episodes is one file (one
  ledger `media` entry, the later episodes' sources under `alsoFrom`).
- `storyId`, `title` and `version` come from the first project unless
  `--story-id`/`--title`/`--game-version` are given; the summary notes when the projects
  derive different story ids. The display size is the most common image
  size across all episodes; `--width`/`--height` and `--decoder` apply
  to every episode.
- `--label`, `--max-items` and `--files` work only with one project (a
  usage error otherwise).
- Ledger: `projects` lists the projects' folder names in order; every
  `media` source (and `alsoFrom` source) carries `"project": N`
  (1-based, in that order); `inputs`, item `source`s and `report`
  sources read `epN:game/script.rpy:12`; the `rpyc*`/`rpa*` lists
  prefix strings the same way and give objects a `project`. Decoder
  hooks are still called with the bare source (`path`, or `archive` +
  `member`), without `project`.
- Rebuild with every project, in the same order:
  `kinetic-media rebuild <episode1> <episode2> [...] <out>`.

A helper that writes its own story ships each episode's media into the
same folder with `kinetic-media ship`, using the episodes' common parent
folder as `<game_root>` (sources such as `Ep1/game/images/a.png`), so the
merged media ledger rebuilds from that one root (kinetic-media ship,
below).

## Re-converting: stable ids

The converter numbers items in story order (`line-002`), so converting
a game again after its script changed (a new episode, a fixed line)
gives every item after the first change another id, and a decision
whose menu moved down a line another id too. A reader's place, seen
lines, picks and bookmarks, the translations kept by id (language
files' tables, a PO file's `item:ID` contexts) and an author's edits
by id all follow ids. `--previous FOLDER` (docs/plan.md Phase 61 item
15) names the folder shipped from the last conversion, and the new
folder takes that folder's ids for everything that matches:

```sh
.venv/bin/kinetic extract <project> [<project> ...] <new-out> \
    --previous <shipped-folder> [other options as before]
```

- Items match by type, speaker, text and picture (an image's `file`, an
  animation's `frames`, a video's `file` and range), in story order, as
  a diff lines up two files: items that occur once on each side anchor
  the match, and the stretches between anchors are lined up the same
  way. Texts match with their escapes read (a `\uXXXX` its character,
  any other backslash dropped, an escaped space a space), `{{`, `[[` and
  `%%` one character and every run of whitespace one space, so a folder
  converted before 1.21.0, which kept a line's runs of spaces, or before
  1.22.0, which kept escapes Ren'Py reads as the bare character with
  their backslash, still matches (Say statements, above); a line whose
  `%(name)s` field the converter now fills (Variables in text, above)
  matches on its text with the field as written, as such a folder has
  it (`kinetic ids match`, which sees only the filled text, matches it
  in place, reworded); and speakers match by the name shown, their text
  tags read and their escapes too (a `\t` a tab), so one whose folder
  kept a Character name's tags (`{color=#f88}Eve{/color}`) still
  matches `Eve` (Colours and transitions, "Text tags in a name"), and
  one kept as `Eve\'s` matches `Eve's`. In a stretch the same length on
  both sides, an item in the same place with the same type and speaker
  matches too unless both its text and its picture changed: a line
  reworded in place keeps its id (a translation of it then reads as
  stale, by its `from`, instead of being lost), as does a picture whose
  bytes changed. A line has no picture and a picture without words has
  no text, so there the type and speaker alone are enough: any line by
  the same speaker in the same place of such a stretch keeps the id.
- A line a later call of a label reads again ("Labels called again",
  above) that is not matched so matches by the item it repeats and its
  call, which both build ledgers name.
- Then moved content (docs/plan.md Phase 64 item 7b): of the items
  still unmatched on both sides, each whose type, speaker, text and
  picture occur once among the previous folder's unmatched items and
  once among the new folder's is matched, wherever it now lies. So a
  scene moved to another place, or parts assembled in another order,
  keep their ids. An item whose key repeats on either side (a "Yes."
  said twice) cannot be told apart and stays new.
- A decision matches by its `after` item, else by the first items of
  its routes, so a line added just before a menu leaves its decision
  matched. Within a matched decision a route matches by its first item,
  else its label (matched as item texts are), else its last item; a
  shared span by its first item, else its last. A chapter matches by
  its first item, else its label.
- A match takes the previous folder's id, whatever it is: an id renamed
  by hand there survives. Everything else keeps the converter's id
  unless the previous folder used it (item, decision and chapter ids
  are one space; route and span ids are checked within their decision),
  an earlier conversion retired it, or a match now holds it; then it
  takes the first free suffix, `-2`, `-3` (`line-002-2`). So no new id
  is one any earlier conversion used, and a reader's saved id never
  lands on another line.
- Retired ids (docs/plan.md Phase 61 item 15b): an id dropped one
  conversion back is no longer in the shipped folder, but a reader may
  still have it saved. The build ledger's `previousIds.retired` keeps
  every id the earlier conversions used that the folder no longer
  holds: `ids`, the item, decision and chapter ids, and `routes`, per
  decision id the route and span ids it no longer has. Each `--previous`
  run reads the shipped folder's `build-ledger.json`, avoids those ids
  too, and writes the list forward with this run's dropped ids added
  (less any id the new folder holds again, a hand-renamed one say). A
  dropped decision's id is retired, and its route ids with it: a new
  decision never takes that id, so its own route ids are free. A
  shipped folder whose ledger has no `retired` list (one converted with
  `--previous` by Kinetic before it) gives the ids its `dropped` lists
  name; one with no ledger, or a ledger without `previousIds`, gives
  none beyond its manifest. A ledger that is there but cannot be read
  is a usage error (exit 2), since a new id could otherwise take a
  retired one. Keep each conversion's folder, or at least its
  `build-ledger.json`, as the one shipped, so the next run reads it.
- Chapters: the converter writes none, so a folder's chapters were
  added by hand. Each chapter of the previous folder carries over to
  the new manifest with its id and label as they were, at the item its
  first item matched, in story order, wherever that item now lies: on
  the main line, in a route or in a shared span (since 1.18.0; before,
  one now inside a decision was dropped). A chapter whose first item was
  dropped is dropped: the summary lists it with why (`dropped chapter
  ch-2 (its first item line-040 was dropped)`), and the ledger counts it
  under `chapters` and retires its id. Check the new folder with
  `kinetic validate`.
- Every reference follows: `after`, `continueAt`, `continuingRoute`,
  `follows`, each route's and span's `start`, `end`, `then` and `when`,
  `chapters`, the language files' `items`, `decisions`, `chapters` and
  `voice.items`, and the build ledger (its `items`, the id fields of
  `conditions`, `likelyDeadEnds`, `converterWords`, `screenChoices`,
  `followFirst`, `followFirstNearMisses`, `timedChoices` and
  `interpolations`, and the ids in its notes).
- The new manifest keeps the previous folder's `storyId` (readers'
  progress is stored under it) unless `--story-id` is given; the summary
  says `story id: ... (from --previous)`.
- The summary counts, for items, decisions, routes, spans and chapters,
  how many matched (for chapters, carried over), how many are new and
  how many were dropped, with the items moved and reworded in place
  (`items 9120 matched (12 moved, 2 reworded in place), 640 new, 3
  dropped`; each note only when not 0), then lists
  each dropped id (`dropped item line-007`, a route or span as
  `decision/route`, a chapter with why). The build ledger's
  `previousIds` records the folder, the same counts and lists (`items`
  also `reworded` and `moved`), and `retired`. A reader whose saved
  place is a dropped item starts the game again, as for any id a folder
  lacks.
- The previous folder is only read: its `manifest.json`, which must be
  a manifest of schemaVersion 1 with an id on every item (a folder that
  is not is a usage error, exit 2), and its `build-ledger.json` when
  there is one. Give another output folder; naming the previous one as
  the output is a usage error too. Its language files are not copied:
  the new ones come from the game's `tl/` folder, so import your PO
  files again (`tools/translations.py import`); their `item:ID`,
  `label:DECISION/ROUTE` and `chapter:ID` contexts find the same ids
  in the new folder, a carried chapter's label included.

### Matching two folders: kinetic ids match

A folder no converter run made from the shipped one cannot use
`--previous`: a game built from parts whose ids the author's own tools
keep across conversions and hand edits, or one whose shipped folder lost
its build ledger. `kinetic ids match` (docs/plan.md Phase 63 item 2)
runs the same matcher on two folders already made:

```sh
.venv/bin/kinetic ids match OLD NEW [--map FILE] [--out DIR]
```

- OLD is the shipped folder whose ids should survive, NEW the new one.
  Both are only read: their `manifest.json` (a manifest of
  schemaVersion 1 with an id on every item), NEW's language files, and
  each one's `build-ledger.json` when it has one. OLD's ledger gives the
  retired ids, as above, and no new id takes one; a folder with no
  ledger gives none beyond its manifest. NEW's ledger gives the item
  ids it lists that its manifest lacks, which keep their ids unless one
  is taken.
- It prints the summary `--previous` prints (`previous ids (from OLD):
  items 80 matched, 1 new, 0 dropped; ...`, then `  dropped item
  line-007` per dropped id), and `note: OLD's storyId ... is not NEW's
  ...` when they differ: NEW's `storyId` is kept, so a reader's
  progress, stored under it, carries over only when they are the same.
- `--map FILE` writes one JSON object: `old` and `new` (the folders as
  given), then each NEW id and the id it takes, every id listed:
  `items`, `decisions`, `routes` and `spans` (each an object per NEW
  decision id, of its route or span ids), `chapters`, and
  `carriedChapters`, the ids of OLD's chapters that carry over to NEW as
  above.
- `--out DIR` writes a copy of NEW with the ids applied: `manifest.json`
  (and `manifest.js` when NEW has one) as the converter writes them,
  each `lang/<tag>.json` and its script, and `build-ledger.json` when
  NEW has one, its `previousIds` recording the match with the retired
  ids carried forward, as `--previous` writes it (NEW with no ledger:
  DIR has none, and a note says the retired ids are not carried
  forward). Every other file is hard-linked when DIR is on NEW's volume,
  else copied, except `index.html`, `app.js` and the schema copies,
  which `kinetic upgrade` rewrites in place and so are always copied;
  the summary ends `DIR: a copy of NEW with OLD's ids, 7 files
  rewritten, 30 files (229.6 kB) hard-linked and 2 files (45.4 kB)
  copied`. DIR is built in a hidden folder beside it and renamed only
  when complete. An existing DIR must be an empty folder; DIR may not
  be OLD or NEW or lie inside either, and its parent must exist. FILE
  may not lie inside OLD or NEW.
- Exit 0 when it ran; 1 when OLD or NEW cannot be read (a missing or
  unreadable manifest, an unreadable build ledger or language file) or
  DIR or FILE cannot be written, the reason on stderr; 2 for bad
  arguments, DIR or FILE refused, or OLD and NEW the same folder.
  `kinetic ids` alone prints its help (exit 2).

### When NEW renames every id

A build that names its ids its own way, a game assembled from parts
built separately say, can give NEW none of OLD's ids, or OLD's ids on
other things. `kinetic ids match` still works, because it never matches
by id (docs/plan.md Phase 64 item 7):

- What it matches by: items by type, speaker, text and picture, in
  story order, then out of order where that key is unique among the
  items left on each side (moved content, below); decisions by the item
  they follow (`after`), else by their routes' first items; within a
  matched decision, routes by their first item, else their label, else
  their last item, and shared spans by their first item, else their
  last; chapters by their first item, else their label. The ids on
  either side play no part. NEW with the same story in the same order
  as OLD matches whole, whatever its ids: every kind reads `N matched,
  0 new, 0 dropped`, and DIR has OLD's ids throughout, even when NEW
  gave OLD's ids to other items (a renumbering).
- What it cannot match:
  - An item whose type or speaker changed. An item whose words
    changed, where the number of items around it changed too: a line
    split in two, or lines added among rewritten ones. A line reworded
    in place (the same type and speaker, between items that match, and
    the same number of items on both sides) keeps OLD's id, counted as
    `reworded in place`, as does a picture whose file changed in place.
    A picture with words whose words and file both changed is new.
  - Moved content whose items repeat. Items match in story order first,
    as a diff lines up two files, so if two parts swap places only one
    of them matches in order. The other's items then match out of order
    (since 1.19.0), each one whose type, speaker, text and picture
    occur once among OLD's unmatched items and once among NEW's,
    counted as `moved` (`items 80 matched (3 moved), ...`). A moved
    item whose key repeats there (a "Yes." said twice, a picture shown
    twice with no words) is new, and so is a moved item that was also
    reworded. Before 1.19.0 the whole moved part was new.
  - A decision whose `after` item and every route's first item are new
    is new, with all its routes and spans. A route of a matched
    decision is new when its first and last items are new and its
    label changed.
- How the counts read, per kind (items, decisions, routes, spans,
  chapters): `matched` ones take OLD's id. `new` ones keep NEW's own
  id, so DIR mixes the two schemes, OLD's ids on what matched and NEW's
  on the rest; a new one whose NEW id OLD used or retired takes the
  first free `-2`, `-3`. `dropped` are OLD's ids that nothing in NEW
  matched, each listed (`  dropped item line-042`). They are retired:
  DIR's build ledger lists them in `previousIds.retired`, so no later
  match against DIR gives one out (when NEW has no build ledger, DIR
  has none and a note says the retired ids are not carried forward).
- To see whether it fits a build, run it with no option first: it
  writes nothing. Large `new` and `dropped` counts mean the story
  changed between the folders, not only the ids (or its order, where
  the moved items repeat). NEW's `storyId` is kept (the note above), so
  a build that names ids its own way should keep OLD's `storyId` as
  well, or readers start again.

## Output layout

Every shipped media file, posters included, is content-addressed
(docs/plan.md Phase 25): it lands at `media/<h[:2]>/<h>.<ext>`, where
`<h>` is the sha256 of the bytes actually shipped and `<ext>` their true
format. `media/` is the one fixed folder name; there is no flat or
name-based option. The same bytes get the same path on every run and
machine, and identical outputs, whatever their sources, are one file
written once (one ledger `media` entry). The two-hex-digit
bucket spreads a big game over up to 256 shallow folders, because a
single huge directory is what macOS Finder stalls on.

A file already at its content path in the output folder (a re-run, a
ship into an existing folder, or a file hard-linked in from another
game or a test) is verified, not replaced (docs/plan.md Phase 26): when
its sha256 is the `<h>` in its name it is left untouched, keeping its
inode and any hard links; when it is not, the run stops with an error
naming the path, `<path>: existing file's sha256 is <got>, not the one
its name gives; not replaced (remove it, or use another output
folder)`, exit 1, and the file is not overwritten. This applies to
kinetic-extract, `kinetic-media ship` and `kinetic-media rebuild --out`.

Manifest `file`, `poster`, `lastFrame` and `frames` values, and the
ledger's item `file`/`poster`/`lastFrame` and `media` keys, carry that
relative subpath
(`media/4e/4e31ed53…882e.jxl`, a 64-hex stem), which the content format's
file-name rule allows; the player resolves it from the folder root and
never reads meaning into the name. Item ids no longer name files, so find
an item's file through the manifest or the ledger. An item id is its
picture's name made id-safe (each run of characters other than ASCII
letters, digits, `_` and `-` one `-`), or `line`, then its place
(`bg-room-001`, `line-002`); a route id is its choice's caption or
arm's test made id-safe the same way, then its number (`Left-way-1`).
An id must start with a letter or digit, so such a name loses a leading
`_` (a chain on `_return` gives `return-is-1-1`; docs/plan.md Phase 60
item 9o2e), and is at most 64 characters, so from item 10,000 on,
whose place takes five digits, a long picture name loses characters
from its end, as a long caption does from route 1,000 on, never the
number, so no two routes of a decision share an id. An id that already fitted is as before, so saved places
in a folder converted earlier still find it. Decision and span
ids start with `menu-`, `if-` or `shared-` and keep the name as it is. A hand-authored folder
such as `fixtures/demo` may use any legal layout and stays flat.

Beside `media/`, kinetic-extract writes `manifest.json`, its
`manifest.js` shim, `build-ledger.json` and `manifest.schema.json`, a
byte copy of `docs/content-schema.json` that the manifest's first key,
`"$schema": "./manifest.schema.json"`, names (docs/plan.md Phase 51), so
an editor checks a hand-edited manifest against the schema of the
Kinetic release that wrote the folder (docs/content-format.md,
Manifest). The ledger, `kinetic-media rebuild` and `kinetic-media
posters` never read the copy, `tools/assemble_folder.py` leaves it
out of the folder readers get, and `tools/upgrade_folder.py` replaces it
with the current schema.

## Build ledger

`build-ledger.json` sits beside the manifest; the player and validator
ignore it. Besides the walk's record (`inputs`, `items`, `report`,
`branchDetection`, the `rpyc*`/`rpa*` source lists, `slice`, `walk`:
The walk follows labels, above, `coverage`: Coverage of the script,
above, `conditions`, `likelyDeadEnds` and `converterWords`:
Conditions, above, `screenChoices`: Choices made on a screen, above,
`hubs`: Screen hubs, above, `scenes`: The scene model, above,
`followFirst` and `followFirstNearMisses`: Which path to follow first,
above, `timerLoops` and `timedChoices`: the walk follows labels,
"Loops a screen's timer ends" and "A timed choice's time-out", above,
an item's `repeats`: "Labels called again", above,
the sound's `audioTracks` and video items' `sound`: Shipping the sound,
below, `transitions` and `speakerNameTags`: Colours and transitions,
below,
`interpolations`: Variables in text, above, `textBoxes`: NVL mode and
show text, above, `statementHook`: Creator-defined statements: the
statement hook, above, `customTextTags`: Custom text tags, above,
`previousIds`:
Re-converting: stable ids, above, `autoVoice`: Auto-voice files, below,
`sprites`: Sprites and layered images, below, `transforms`: Transforms
on the scene's picture, below, `motion`: Motion from ATL, below, and
`translations`: Translations, below), it holds
enough to make every shipped media file again from the original game
files (docs/plan.md Phase 25), which `kinetic-media rebuild` reads:

- `mediaTools`: the tools this run used. `ffmpeg` and `ffprobe` as
  `{version, sha256}` (the version `-version` reports and the binary's
  hash), `Pillow`, `imagecodecs`, `libjxl`, `numpy`, `kinetic-extract`,
  `platform` (the media-tools platform that made the outputs, such as
  `macos-arm64` or `windows-x86_64`; a ledger without it, from before
  it was recorded, was made on `macos-arm64`), and `pinned` (false only
  under the test-only `KINETIC_MEDIA_TOOLS_DIR` override, whose output
  is not reproducible).
- `media`: one entry per shipped file, keyed by its path
  (`media/<h[:2]>/<h>.<ext>`, or `lang/<tag>/media/<h[:2]>/<h>.<ext>`
  for a language's own picture: Translations, below), posters
  included:
  - `kind`: `image`, `video`, `poster`, `lastFrame` or `audio`;
    `sha256` and `bytes`
    of the shipped file.
  - `source`: where the bytes come from, relative to the project root
    (the folder holding `game/`, so a ledger works against any copy of
    the game): `{"path": "game/images/a.png"}` for a loose file, or
    `{"archive": "game/images.rpa", "member": "images/a.png"}` for an
    archive member; plus `sha256` and `bytes` of the raw source, before
    any carve, and, when several projects made one game, `project` (N,
    1-based: Several episodes, one game, above). A poster's source is
    its video, and so is a last-frame still's. A still of one colour, the black a line before any
    picture shows over or a shown solid colour (Finding a script's
    files, below), comes from no game file: its source is
    `{"generated": "black"}` for black, `{"generated": "#rrggbb"}` for
    any other colour, with no `sha256` or `bytes`.
  - `steps`: what was done to the source, in order. Each carries every
    parameter that decides the output bytes:
    - `{"step": "decode", "hook": "MODULE:FUNC", "hookSha256": "…",
      "inputSha256": "…", "outputSha256": "…"}`: a `--decoder` hook
      changed the bytes (Decoder hooks, below); always first, one per
      hook that changed them, in the order they ran. `hook` is the
      `--decoder` value as given, `hookSha256` the sha256 of the hook's
      source file, `inputSha256` the bytes it was given (the raw source
      for the first) and `outputSha256` what it returned.
      `source.sha256` stays the raw original's;
    - `{"step": "carve", "offset": N}`: drop the first N bytes (a
      wrapped image);
    - `{"step": "trim", "box": [L, T, R, B], "mode": "RGBA"|"LA",
      "format": "png", "params": {"optimize": true}}`: a route picture
      or a sprite picture cropped to the box of its pixels with any
      opacity (Choices made on a screen, above), a sprite picture with
      translated copies to the box holding theirs too, and each copy to
      that box (Sprites and layered images): Pillow converts it to
      `mode`, crops it to
      the box (left, top, right and bottom, in pixels) and saves it as
      PNG with these save parameters. The still-image rule follows it
      (`jxl` when strictly smaller, else `preserve`). The media
      self-test's `pillow.trim` case runs this step on a full-canvas
      sample, so a Pillow that writes other bytes for it is refused
      (Phase 63 item 10b);
    - `{"step": "solid", "rgb": [R, G, B], "width": W, "height": H,
      "format": "png", "params": {"optimize": true}}`: a generated
      source's one step, a picture of that colour at that size that
      Pillow saves as PNG with these save parameters;
    - `{"step": "preserve"}`: ship the bytes unchanged. For an image
      that could have become JPEG XL, `reason` says why it did not
      (Image policy, below), e.g. `"jxl 10048 >= original 1306 bytes"`;
      a copied video's or audio file's `codec` is its ffprobe codec name
      (Video policy and Audio policy, below);
    - `{"step": "convert", "format": "png"|"jpeg", "params": {...}}`:
      decode with Pillow and save with these save parameters (`jpeg`
      also names the `mode` it converts to first);
    - `{"step": "jxl", "mode": "lossless", "pixels": "RGB", "effort": 9,
      "threads": 1, "verify": "pixels-identical"}`: libjxl lossless
      encode of the decoded pixels in that Pillow mode, decoded back and
      found identical; or `{"step": "jxl", "mode": "jpeg-recompression",
      "threads": 1, "verify": "jpeg-bytes-identical"}` for a JPEG's
      JPEG XL recompression, whose reconstruction gave back the original
      JPEG bytes exactly;
    - `{"step": "transcode", "args": [...]}`: the full ffmpeg argument
      list after the binary, `{input}` and `{output}` standing for the
      paths. A source with an odd width or height (H.264 yuv420p needs
      even ones) also has `-vf format=yuv444p,pad=W:H:0:0,fillborders=
      left=0:right=R:top=0:bottom=B:mode=smear` in `args`, with the
      literal even size and the 0/1 column/row added, and a `reason`;
      an even-sized source gets neither;
    - `{"step": "remux", "args": [...], "reason": "..."}`: a stream
      copy into MP4 (Video policy below), `args` as for `transcode`,
      `reason` why the source container or tag could not ship. An audio
      `remux` copies the first audio stream into WebM, M4A or MP3, and
      an audio `transcode` re-encodes it to Opus in WebM, or to AAC in
      M4A for a looping track (Audio policy, below); both carry a
      `reason`;
    - `{"step": "extract", "args": [...], "reason": "..."}`: the first
      audio stream of a video, copied or re-encoded by the same rule
      (Audio policy, below);
    - `{"step": "poster", "startSeconds": S, "args": [...],
      "frameFormat": "png", "mode": "RGB", "png": {"optimize": true}}`:
      the poster frame. ffmpeg runs `args` (`{input}` the video,
      `{output}` a `frameFormat` file; the frame is selected by `-ss S`
      after `-i`, an exact output seek, one frame, no scaling), then
      Pillow converts that frame to `mode` and saves it as PNG with the
      `png` save parameters. The next step is the still-image rule
      applied to that PNG: `jxl` (lossless, verified pixel-identical)
      when the JPEG XL is strictly smaller, else `preserve` with its
      `reason` (the PNG ships). The two steps are the complete poster
      recipe; running them again on the source gives the same bytes
      (Video policy, below). Ledgers written before lossless posters
      have a single `poster` step with `"jpeg": {...}` save parameters
      in place of `png` (RGB JPEG q90); rebuild still runs it and gets
      the same JPEG bytes. Nothing new ships with it.
    - `{"step": "lastFrame", "endSeconds": E, "args": [...],
      "frameFormat": "png", "mode": "RGB", "png": {"optimize": true}}`:
      the last-frame still of a video that holds it (`holdLastFrame`,
      docs/content-format.md "Text items"), the item's `lastFrame`: the
      frame before `E`, the item's `endSeconds`, or the file's last
      frame when `E` is null. ffmpeg's `args` decode from a second
      before the end (`-ss` after `-i`) and write every frame after it
      over the one before (`-update 1`), up to `-to E`, so the frame
      left is the last; when that window holds no frame (a duration
      past the video's last frame, as a longer sound gives) the recipe
      recorded decodes from the start. Then Pillow and the still-image
      rule, as for a poster; rebuild runs it the same way.
  - `tools`: name to version for the tools the steps ran (from
    `mediaTools`); absent when nothing was encoded (`preserve`, `carve`).
  - `script` (audio only): `{"sha256", "bytes"}` of the script beside the
    file, `<path>.js` (docs/content-format.md, "The script beside each
    audio file"). It is made from the shipped bytes and their path
    alone, so it has no steps; `kinetic-media rebuild` makes it again
    from the rebuilt file. Ledgers written before scripts have no
    `script`, and their folders have none.
  - `alsoFrom`: other sources that made the same bytes, each with its own
    `source`, `steps` and `tools`; `source` is the first in item order.

- `decoders`: present when the run had `--decoder` hooks: each as
  `{"hook", "hookSha256"}`, in the order given, so a rebuild can require
  the same hooks with the same code.

Each item entry names its outputs with `file` and `poster` (keys into
`media`), its `asset` as a display string (`game/images/a.png`, or
`game/images.rpa!images/a.png` for an archive member), plus
`sniffedFormat`, `decision` and, for video, `codec`. An animation's
entry has `asset: null`, `decision: "frames"` and `frames`, one
`{asset, sniffedFormat, decision, file}` per frame (ATL frame lists,
above; a solid-colour frame has `asset: null` and `decision:
"generated"`). A generated still's item entry (the black still, a solid
colour) has `asset: null` and `decision: "generated"` (Finding a
script's files, below). An image item repeating a held video's
picture (The walk follows labels, above) has the video's `asset`,
`decision: "lastFrame"` and that video's `lastFrame` as its `file`.
Every dict in
`mediaTools` and `media` has sorted keys (step and argument lists keep
their order), so the same input gives the same ledger bytes. A shortened
example:

```json
"media/ef/ef6b02…4806.jxl": {
  "bytes": 102678,
  "kind": "image",
  "sha256": "ef6b02…4806",
  "source": {"bytes": 121094, "path": "game/data/photo-noise.png",
             "sha256": "…"},
  "steps": [{"effort": 9, "mode": "lossless", "pixels": "RGB",
             "step": "jxl", "threads": 1, "verify": "pixels-identical"}],
  "tools": {"Pillow": "13.0.0", "imagecodecs": "2026.10.10",
            "libjxl": "0.12.0", "numpy": "2.5.4"}
}
```

## Finding a script's files

A `scene` or `show` name resolves as Ren'Py resolves it: the game's
`image` definition first (a `Movie(...)` value answers as a video),
then the implicit image index of loose files and archive members (BUG 5
under Results, below): a file's path under `game/` without its
extension, then its file name without the extension, then Ren'Py's own
name for an image under `images/` (its "Images Directory" rule: the
file name without the extension, in lowercase, its directories
dropped, so `scene intro_shot_3` shows `images/Intro/Intro_Shot_3.jpg`),
loose files before archive members. `show screen x` shows a screen,
not an image: it is reported and changes no picture. A file name the script gives, in an `image`
definition, `Movie(play=...)` or `movie`, is looked up as Ren'Py's
loader looks it up, under each of `config.search_prefixes`, `""` then
`"images/"`: `game/<name>`, then `game/images/<name>`, then the
archives (their member with that key or a near match, then
`images/<name>`). So `image first = "day1/first shot.jpg"` plays
`game/images/day1/first shot.jpg` (docs/plan.md Phase 57 item 4d); the
item's ledger `asset` names the file found.

docs/plan.md Phase 60 item 9n read the rest of Ren'Py's rules:

- **A string is read as Ren'Py reads a displayable.** In `image a =
  "..."`, and in the strings of the other forms below, a string with a
  dot is a file, one starting with `#` a solid colour (a still of that
  colour since item 9n3, below, unless a file of the image's name
  answers it, which then shows in its place, noted), and any other an
  image name: `image a = "b c"` shows the image `b c`, its definition
  or its file, through image names naming image names up to 8 deep. A
  string with a `[` names a variable the converter does not know and
  resolves nowhere.
- **`image` statements inside `init:` and `init N:` blocks** are read,
  ATL blocks included.
- **File names match whatever their case**, as Ren'Py's loader matches
  them: `image hall = "Pics/Hall.PNG"` finds `pics/hall.png`, a loose
  file or an archive member, after every exact match. The ledger names
  the file as it is spelled on disk. A leading `/` and repeated ones are
  dropped from a file name, as Ren'Py's loader drops them.
- **AVIF** files (`.avif`) are pictures: an images-folder name, an
  implicit name and a file name find them, and they ship by the image
  rule as other non-browser formats do (Image policy, below).
- **Another displayable shows its first picture that resolves.** An
  `image` defined as an expression the converter cannot show,
  `ConditionSwitch(...)`, `Composite(...)`, `Transform(...)`, `im.*`,
  shows the first of its strings that resolves (a `ConditionSwitch`'s
  or `ShowingSwitch`'s displayables, every second argument, skipping
  the conditions), a picture or a frame list. The item's ledger notes
  name the picture, and the first `scene` or `show` of the image is
  reported. `Solid(...)` is a solid colour, as `"#000"` is. With none
  that resolves,
  the image's name goes to the implicit index, as before.
- **The image name of a `scene` or `show`** ends at `at`, `with`, `as`,
  `behind`, `onlayer` or `zorder`, or at the `:` of an ATL block: `show
  eve calm:` with a block of transform statements shows `eve calm`, the
  block's lines read as no statements. `scene expression "file.png"`
  and `show expression "file.png"`, with a literal string, show the
  string as a displayable; another expression resolves nowhere.
- **Images from the images folder take part in image attributes.** A
  say statement's attributes (Say statements, above) choose among the
  images folder's names as among the `image` definitions, a definition
  of the same name replacing the file's, as Ren'Py defines a file's
  name only where no definition has it: with `images/eve casual
  calm.png` and `images/eve casual happy.png`, `e happy "..."` over `eve
  casual calm` shows `eve casual happy`.
- **A visual that still resolves nowhere leaves the picture on screen as
  it was**, and the lines said under it are kept over that picture: the
  last one emitted, or one no line has shown yet, which then takes the
  line. The statement is reported (`unresolvedVisual`, with why) and
  each such line's ledger notes say `kept over the last visual` and name
  the visual. A `movie` whose file is found nowhere does the same until
  `stop movie`. A menu's routes each start under the visual at the menu.
  A visual is still never shipped as a missing-file placeholder.

docs/plan.md Phase 60 item 9n2 read these too:

- **A line before any picture shows over black**, as Ren'Py's empty
  scene does: a line with no picture emitted before it in the walk (at
  the story's start, after a `scene black` there, or under a visual
  that resolves nowhere) is an `image` item of a black still at the
  game's size, its ledger notes saying so, and the lines after it are
  `text` items over it until a picture comes. One black still serves
  every such place, the first line of each episode included; it is a
  PNG (`decision: "generated"`, `asset: null`), made once the game's
  size is known and recorded in the ledger's `media` with the source
  `{"generated": "black"}` and its `solid` step (Build ledger, above),
  which `kinetic media rebuild` makes again from nothing and checks as
  any other. No line drops for want of a picture (item 9n dropped one,
  `droppedUnresolved`).
- **`renpy.image("name", d)` calls** define images as `image`
  statements do, in a `$` line or a Python block (`init python:` and
  others), a call over several lines included: a name that is a string
  literal, or a tuple of them (`("eve", "calm")` is `eve calm`), and `d`
  a string, read as a displayable, or another expression read as an
  `image` statement's is. A call whose name is computed (`"x %d" % n`)
  defines nothing the converter knows, unless it registers a movie
  (Movies registered in Python, next).
- **Movies registered in Python** (docs/plan.md Phase 68 item 16f;
  `kinetic_extract/registered_movies.py`). A game may name its movies in
  a loop over its files:

  ```renpy
  init python:
      for fn in renpy.list_files():
          if fn.startswith("videos/") and fn.endswith(".webm"):
              name = os.path.splitext(os.path.basename(fn))[0]
              renpy.image(name, Movie(play=fn, loop=False))
  ```

  The converter reads such a block, and a function of the game's that it
  calls to register them, over the project's own files (loose files and
  archive members), running none of the game's code: the block's
  assignments, then each statement that makes the calls. Each `Movie`
  whose name and `play` file come out defines the image as `image rain =
  Movie(...)` does, the video rule and `loop=` below included; an
  `image` statement of the name wins. One it does not work out is found
  by its file's name, as any image with no definition is; a movie's file
  found so is a video item too.
- **A `show` of a tag on screen chooses its image by attributes**, as
  Ren'Py's `apply_attributes` does: the name itself first, when it
  resolves (its definition or its file, as before); else, with `eve
  casual calm` on screen, `show eve happy` shows the
  image with the tag whose attributes are all given or kept from the
  shown ones, every given one among them, the most attributes winning
  (`eve casual happy`), as a say statement's attributes choose (Say
  statements, above), images-folder names included. `-x` removes x, and
  `show eve` with no attributes keeps the picture on screen. A `scene`
  clears the layer, so its name keeps no attributes. The item's ledger
  notes name the picture chosen; with no choice, the name as written
  resolves as before.
- **A `Movie(...)` image is a video.** Its `play` file (either quote)
  is the item's video, shipped by the video rule; with no `play`, it
  shows what its channel (`channel=`, else `movie`) plays: `play movie
  "f.webm"` and `show movie`, in either order, make `f.webm` the video
  item, for the `movie` channel or any registered with `movie=True`.
  `stop movie` ends it, and a `Movie` with no `play` shows nothing while
  its channel plays nothing: the picture on screen stays. A `play` on a
  movie channel with no such `Movie` image is still reported as not
  converted. A Movie that plays once (`loop=False`, docs/plan.md Phase
  60 item 9n4) is a video item with `holdLastFrame`: it plays its pass
  under its lines, then holds its last frame, which ships as the item's
  `lastFrame` still (the ledger's `lastFrame` step, Build ledger,
  above); a looping one (`loop=True`, or no `loop`) loops under its
  lines as every other video item does. The Movie arguments a video
  item cannot hold are named in the item's ledger notes, `not
  carried`: a `loop` that is not `True` or `False` (the video loops
  under its lines), `size` (the player fits the video to the screen),
  `mask`, `image` and `start_image`, and any other but `play`,
  `channel`, `fps` and `loop`. Sprites shown over the video are its
  `layers` (Sprites and layered images, "Over a video or an
  animation", below).

docs/plan.md Phase 60 item 9n3 read solid colours:

- **A shown solid colour is a still of that colour**, made from nothing
  at the game's size as the black still is: Ren'Py's built-in `black`
  (`image black = Solid("#000")`), `white` with no definition (Ren'Py
  defines none; the converter reads it as white), an `image` string
  `"#rgb"`, `"#rgba"`, `"#rrggbb"` or `"#rrggbbaa"`, and `Solid(...)`
  of a literal colour: such a string (the `#` optional), a tuple
  `(r, g, b)` or `(r, g, b, a)`, or `color=`. `scene black`, `scene
  flash` and `show flash` are an `image` item of the still, the lines
  after them `text` items over it, the item's ledger notes naming the
  colour. One still serves each colour, recorded in the ledger's `media`
  with the source `{"generated": "black"}` (as item 9n2 named it) or
  `{"generated": "#rrggbb"}` and the `solid` step that records the
  colour, which `kinetic media rebuild` makes again and checks. A file
  of the image's name still shows in its place (item 9n), `black.png`
  for `scene black` included.
- **A translucent colour** (alpha under 255): a `show` of it over a
  picture is a still of the colour as a layer filling the stage, at the
  colour's alpha (an `alpha` track with no steps: Motion from ATL,
  below). Until docs/plan.md Phase 65 item 7 the picture stayed with
  its lines kept over it, reported `translucent`. A `scene` clears the
  layer to black, so there, and with no picture before it, the colour
  is laid over black (`"#ff000080"` is the still `#800000`).
- **A `Solid` the converter cannot show**, one sized (`xysize=`,
  `xsize=`, `width=` and the like) or of a colour it cannot read (a
  variable), leaves the picture as it was, its lines kept over it and
  reported, as a visual that resolves nowhere does.
- **`scene #000` is a bare `scene`**: Ren'Py reads `#` outside a string
  as a comment, so the statement clears the layer, which shows black
  whatever colour it writes, and so does the converter (item 9n5: black
  whatever the game's own `image black` is).
- **A solid colour nothing shows is no item.** `scene black` then
  `show bg` with no line, `pause`, menu or `with` between: Ren'Py never
  shows the black, so the folder has no item for it, where a picture
  replaced so is still a bare item. A transition (`scene black with
  fade`, or a later `with`) or a `pause` shows it, as a bare item, or
  one moving on by itself after a timed pause (Colours and transitions,
  "Timed pauses").
  Transitions into a solid colour are read as into any picture.
- **A menu before any picture** (at the story's start, an `if` chain's
  decision too) follows a bare black still, the same file as the black
  a line before any picture shows over, as Ren'Py shows the menu over
  its empty scene; it was kept linear (`no item precedes the menu`).

docs/plan.md Phase 60 item 9n5 read solid colours in the last places:

- **A bare `scene`** (`scene`, `scene with fade`, `scene #000`) clears
  the layer, so it shows the black still whatever the game's own
  `image black` is: a picture (`image black = "x.png"`, or
  `images/black.png`) or another colour. Its item's ledger notes say so
  (`a bare `scene` clears the layer`) when the game's `black` is not the
  built-in solid black. `scene black`, which names the image, still
  shows the game's definition, as Ren'Py does.
- **Solid-colour frames** of an ATL frame list (ATL frame lists, below)
  are stills of their colour at the game's size, the same file as any
  other still of that colour.
- **A solid colour's ATL `alpha`**: since docs/plan.md Phase 65 item
  7 a `show` of a solid colour over the picture with an `at` list, a
  `show x:` block or an `image x:` block of its own is a still of the
  colour as a layer with that motion (a flash, a dimming; Motion from
  ATL, below). On a `scene`, or with no picture before it, a block of
  still values takes the `alpha` it sets, multiplied into the colour's
  own alpha, and lays the colour over black (`scene white:` then `alpha
  0.5` is the still `#808080`); timed alpha there is the colour's still
  with an `alpha` track, fading in over the black stage. A block that
  sets no `alpha` and does not move changes nothing. One the converter
  cannot read (`alpha fade_to`, a value that is not a number) leaves
  the colour as it is, noted (`ATL `alpha` ... not read`) and reported
  as not applied (Transforms on the scene's picture, below).

### Cutscenes

docs/plan.md Phase 61 item 14. Ren'Py's `renpy.movie_cutscene(filename,
delay=None, loops=0, stop_music=True)` plays a movie full screen, then
shows the scene again as it was. Its code (`renpy/exports.py`, read in
Ren'Py 8.2.4 and the same in every bundled copy from 7.1 to 8.2) plays
the file `loops + 1` times on the movie channel, on a loop for
`loops=-1`, and returns with no wait when the channel stops (`delay`
None or below 0, -1 included, whatever its docstring says) or after
`delay` seconds (`delay` above 0), or at a click. Only a movie on a
loop with no positive `delay` waits for the reader. A call with a
literal file name plays
that movie as a `video` item where the call stands (fixtures/renpy_demo
plays its old film again so, `clip-049` in `label day_begins`):

- **The forms read.** `$ renpy.movie_cutscene("intro.webm")`, a call on
  a line of its own in a `python:` block of the story, a call whose
  result is assigned (`$ clicked = renpy.movie_cutscene(...)`), and
  the arguments by position or by keyword (`filename=`). The file is
  found as other videos are: under `game/`, then `game/images/`, then
  in the `.rpa` archives, whatever its case (Finding a script's files,
  above), and it ships by the Video policy, with its poster and its
  audible soundtrack as `videoSound`, as every video item does.
- **The item.** It is the call's own item, with no line. It moves on
  by itself when the movie ends, `moveOn: "media"`
  (docs/content-format.md, "Timing"): after its `loopCount` passes, or
  after its `holdSeconds` when `delay` sets them, as Ren'Py returns
  from the call with no wait (docs/plan.md Phase 67 item 11b; 1.21.0
  made it a stop on the movie's last frame). A movie on a loop
  (`loops=-1`) with no positive `delay` keeps the stop, as only a click
  ends it in Ren'Py. It takes `carries: false` (docs/content-format.md,
  "Text items"), and the picture on
  screen before the call waits again for the next line, as a route's
  first line repeats its menu's picture: the line after the cutscene is
  that picture's item again, its ledger notes saying `repeats the
  picture on screen before the renpy.movie_cutscene`. With no picture
  before it, the line shows over the black still; a menu opening
  straight after the call shows over the repeated picture, which its
  decision follows, moving on at once (`moveOn: 0`, No stop before a
  decision, below), as Ren'Py shows the menu with no wait once the
  movie ends (docs/plan.md Phase 67 item 2c); a bare `pause` between
  stops there, on that repeated picture, its own item with no line, and
  a line after the pause is said over it (Phase 67 item 1b), while a
  `with dissolve` between gives the repeat the dissolve's seconds. A
  statement with a `with` clause straight after the call (`show hall
  with dissolve`, a `scene` or `hide` with one) runs its transition
  from that repeated picture, an item moving on at once, not from the
  video (docs/plan.md Phase 67 item 2d). A picture shown
  just before the call with nothing waiting on it (no line, pause or
  `with`) is no item before the video, which covers it before Ren'Py
  shows it; it is the picture Ren'Py shows again after, the next line's
  item (docs/plan.md Phase 67 item 2b, Transitions start where Ren'Py
  starts them, below), or the first frame of a clause after it; shown
  again by that clause (`show hall`, the call, `show hall with
  dissolve`, a line), it is one item, the line's (item 2d). A solid
  colour the same (`scene black`, the call, a line; or the black a
  `hide` of the scene's tag leaves), and a picture shown between two
  cutscenes, whose videos then follow each other: the line after is
  said over that picture (docs/plan.md Phase 67 item 11c; 1.21.0 made a
  solid colour so a stop with no line). One a `with` or a timed pause
  showed keeps its item before the video: `scene black with dissolve`,
  the call, is the black moving on after the dissolve's seconds, as
  Ren'Py runs the transition and waits for it before the movie.
- **The arguments.** `loops=N` (N extra plays) is `loopCount` N + 1;
  `delay=S` (S > 0, the cutscene ends after S seconds) is
  `holdSeconds`, the video's media gate, so the item moves on after S
  seconds, a movie on a loop too. `stop_music` (True by default) gives
  the video's `videoSound` `duck: 0`, so music and ambience are silent
  while it plays and come back after; a video with no audible sound of
  its own cannot duck them, and the music plays on, noted. Not carried,
  and named in the item's ledger notes: `loops=-1` (until a click; the
  video plays once and keeps its stop, unless a `delay` above 0 ends
  it), `delay=-1` or any other `delay` not above 0 (Ren'Py reads one
  below 0 as None: the item moves on when the movie ends), an argument
  given by an expression (a `loops` one plays once and a `delay` one
  ends with the movie, both moving on), and any argument Ren'Py does
  not take.
- **Reported, playing nothing.** A file named by an expression (a
  variable, an f-string, a concatenation): `renpy.movie_cutscene of a
  file named by an expression: not converted`. A file found nowhere:
  `unresolvedVisual: cutscene video 'x' not found: it plays nothing`.
  A call inside Python control flow or another expression (an `if` in a
  `python:` block, `x = a or renpy.movie_cutscene(...)`), and one in a
  block the walk skips (an `init python` function, a screen): `not
  converted`.

### ATL frame lists

An `image name:` block of ATL (docs/plan.md Phase 60 item 8) is read
as a frame list when it holds only these statements, one per line or
joined by commas as Ren'Py allows:

- a frame: a quoted string, double- or single-quoted (docs/plan.md
  Phase 60 item 9n2), a file when it has a dot (as Ren'Py reads one),
  else an image name, resolved as `show` resolves a name (its
  `image` definition, a one-frame ATL image included, then the implicit
  index), or a solid colour (`"#000"`, an image name of one such as
  `black`: docs/plan.md Phase 60 item 9n5); a frame may end in `with
  <transition>`;
- `pause N` or a bare number `N`, the time the frame before it shows
  (several in a row add up), the number in any parentheses (`pause
  (0.5)`, `pause(0.5)`, `(0.5)`: item 9n2);
- `pass`, `animation`, and `function <expression>`;
- a last `repeat` or `repeat N`;
- `block:` holding any of these (docs/plan.md Phase 65 item 9b),
  written out where it stands as Ren'Py runs it.

A block that is one `block:` and nothing else is that block's body, so
`image door:` whose frames sit in a `block:` closed by `repeat` loops
as the same frames written at the top level do, and its `repeat N`
gives `loopCount: N`. A `block:` among other statements runs once
when it has no `repeat`, its frames written out N times for a closing
`repeat N` (at most 2,000 lines), and for ever for a bare `repeat`. A
loop for ever ends the list: what follows it never runs in Ren'Py and
is left out, each statement reported (``ATL `"p3.png"` not converted:
it never runs``), and since an animation loops all its frames, frames
shown once before such a loop are left out too, reported at the first
of them (``ATL frames before a `block:` that repeats for ever not
converted: left out``): the animation loops from the block's first
frame. A `block:` with a `repeat` before its end, or `repeat 0`, is
not written out, and the image is reported at that `block:` as below.
Inside a written-out block the statements are read as at the top
level, `function` frame sounds included, so a statement a frame list
does not hold is the one reported.

Such a block becomes an `animation` item wherever `scene` or `show`
names it (a name with attributes, `image door 2:`, included), and the
lines said over it are kept, with the sprites shown over it as its
`layers` (Sprites and layered images, "Over a video or an animation",
below):

- `fps` alone when every frame shows as long (`1 / pause`), else
  `frameSeconds`, one per frame, with `fps` the frames over their sum
  (the even pace an older player plays);
- a bare `repeat` loops under the lines (`loopCount: 1`); `repeat N` is
  `loopCount: N` with `holdLastFrame: true`; no `repeat` is
  `loopCount: 1` held;
- a frame with no pause after it shows for no time in Ren'Py and is left
  out (reported), except the last frame of a block with no `repeat`,
  which Ren'Py shows from then on: it is the held frame and takes the
  block's shortest pause;
- a frame's `with` is its `frameDissolveSeconds` entry (docs/plan.md
  Phase 61 item 5) when it is a dissolve as an item's transition reads
  one (`dissolve`, `Dissolve(0.5)`, a name defined as one; "Colours and
  transitions", below); any other transition plays as a cut, reported
  once per frame list (`with None` silently). A dissolve longer than its frame is
  shortened to the frame's time, reported, except on the held last frame
  of a block with no `repeat`, whose time grows to the dissolve's; a
  bare `with` is a cut, reported;
- a `function` is a frame sound (`frameSounds`, the same item, or the
  animated layer's when the frame list is drawn as one: docs/plan.md
  Phase 65 item 9) when Ren'Py calls it once there and it plays one
  fixed file on a sound channel. Its expression is a store function's
  name (a top-level `def` of an `init python` block, or `store.name`),
  or binds constant arguments to one: `renpy.partial(f, ...)`,
  `functools.partial(f, ...)`, `renpy.curry(f)(...)`, or `g(...)` where
  the store sets `g = renpy.curry(f)`; a name set once in the store to
  any of these stands for it. Ren'Py calls it with the bound positional
  arguments, then `(trans, st, at)`, then the bound keywords, and
  calls it once when it returns None; a number makes Ren'Py call it
  again every frame while the frame list waits on it, so a function
  that returns one (`return 0` included) is no frame sound. The body,
  after any docstring, may test its arguments with `if` (the branch the
  bound constants pick is read) and must run exactly one
  `renpy.sound.play`, `renpy.play` or `renpy.music.play` of a file
  that is a literal or a bound argument, on the `sound` or `audio`
  channel (the call's own default, or `channel=`), with `loop` false or
  unset, no `fadein`, `relative_volume` 1 and any `fadeout`, and then
  return None (or end, or `return`). The
  file is found as a `play sound` file is ("Reading Ren'Py audio") and
  plays as a one-shot without a channel, so a frame's sound overlaps the
  one before it where Ren'Py's sound channel would cut it. Its audio
  ships as any one-shot's does, through the sound pass ("Shipping the
  sound"), and it shares the
  track a one-shot cue on the same file and start ships, so one file
  played both ways is one track, and the function's body is not
  reported as audio in a skipped `init` block. The
  function belongs to the frame showing as it runs: after a frame and
  before its pause, that frame; after a pause, the next frame. Any other
  function is dropped, reported with why: no `init python` function of
  that name, a name set more than once, a body that does something else
  (the statement named), a return value that is not None, a sound on
  another channel or with a fade-in or volume, an argument that is not a
  constant, a `renpy.curry` not given its arguments, a call of a plain
  function (made as the image is defined: its result is not followed),
  Ren'Py's `Function` action (it takes no arguments, so ATL cannot call
  it), a missing file, not a Python expression,
  before the first frame, between two pauses of one frame (it runs
  partway through it), after the last frame's pause, its frame left out,
  or the frame list shown as a still. A `function` in a transform
  (motion, "Motion") stays reported as the `function` kind.

fixtures/renpy_demo's `image lantern` has both: it dissolves into its
second and third frames (`Dissolve(0.2)`, `Dissolve(0.3)`) and plays
the knock as its second frame shows (`function creak`), so the
`lantern` animations carry `frameDissolveSeconds` `[0, 0.2, 0.3]` and
the knock in `frameSounds` (the `door` track that `play sound` ships
for the same file).

Its frames ship as images through the usual image rule, so a picture
several animations or images use ships once; the item's ledger entry
has `decision: "frames"` and, under `frames`, each frame's `asset` and
image decision, and each frame has its own `media` entry, which
`kinetic media rebuild` checks as any other. A solid-colour frame is a
still of that colour at the game's size, made from nothing as a shown
solid colour's still is (its frame entry `decision: "generated"`, its
`media` entry the `{"generated": ...}` source and `solid` step), one
file per colour; a translucent one (`"#ff000080"`) is laid over black,
noted. A `show` of the animation over a picture, every frame a solid
colour, is an animated layer filling the stage over that picture
(docs/plan.md Phase 65 item 8), each frame a still of its colour with
its alpha (`"#rrggbbaa"`, the `solid` step's `alpha`); with a picture
frame among them it keeps its lines over that picture, reported, as a
translucent colour's does (Finding a script's files, item 9n3). Frames that are all one colour are that
colour's still. An animated GIF or WebP
frame ships as it is (the image rule never re-encodes an animated
image), so the browser plays it inside its frame time. A block of one
frame, or whose frames are all one picture, is that picture as a still
`image` item; a one-frame block's transform properties (`zoom 1.5`,
`xalign 0.5`) are its motion where it shows (Motion from ATL, below). A frame that resolves
nowhere leaves the picture on screen as it was, its lines kept over
it, the `unresolvedVisual` report naming the frame.

Any other ATL keeps the block `image without a file`, reported at its
`image` line with the statement and its line named: ``image without a
file: ATL statement `linear 1.0 xalign 1.0` (game/script.rpy:4) not
converted``. That is motion (`linear`, `ease`, a
warper), a `block` not written out (above), `parallel`, `choice`,
`on`, `contains`, `time`,
`event`, a pause before the first frame or not a number, a statement
after `repeat`, an expression frame (`Image("x.png")`), and a transform
property in a block of several frames. A `scene` or `show` of such an
image (docs/plan.md Phase 60 item 9n) shows the first of the block's
quoted strings that resolves, at any depth, as a still, its ledger
notes saying so; a block with none leaves the picture on screen as it
was, reported once per image, and its lines are said over that
picture. Since docs/plan.md Phase 65 item 7 a block that shows one
picture, a quoted string or a `Solid(...)` at its top level and no
other, with no `contains`, is not reported here: it is that picture
with the rest of the block as its motion where it shows, a `Solid`
flash a layer over the picture (Motion from ATL, below), and what the
converter cannot read there is reported at the `scene` or `show`. Since
item 8 a block made only of `contains:` blocks of such pictures or
frame lists is not reported here either: it is a group of layers where
it shows (Sprites and layered images, "`contains` groups").

### Sprites and layered images

docs/plan.md Phase 64 item 9. Ren'Py draws each image tag shown since
the last `scene` over the scene's picture: a `show` of a new tag adds
it on top, a `show` of a tag already shown replaces its picture where
it stands (keeping its place unless the statement gives a new one),
`hide` removes it, and `scene` clears them all. Only the scene lists
at a wait are drawn: a sprite shown and shown again, or hidden and
shown again, before anything waits (`show eve`, `show eve at zoom`, a
line) is one item, the last state (Transitions start where Ren'Py
starts them, in Colours and transitions; docs/plan.md Phase 67 item
5). The converter keeps the scene's picture as the item's `file` (a
video's `file`, an animation's `frames`) and gives each item the
sprites showing under its line as `layers` (docs/content-format.md,
"Layered pictures"), bottom first, each box in the manifest's stage
coordinates (fixtures/renpy_demo's `label supper_bell` shows two sprites
at `left` and `right` and a `layeredimage`, the cat, whose eyes shut by
attribute):

- **What is a sprite.** A `show` of a still picture, an animated GIF,
  WebP or PNG, or an ATL frame list (Animated sprites, below) whose tag
  is not the scene's own (a `scene` or `show` of the tag that drew the
  picture replaces the picture, keeping the sprites over it), over a
  picture on screen. An opaque picture (every pixel's alpha 255) as
  large as the picture on screen and placed over all of it replaces
  the picture as before, as does one whose placement cannot be read:
  it covers the scene, so nothing under it shows, but the walk keeps
  what it covers, which a `hide` of its tag shows again (A covering
  picture keeps what is under it, below). A sprite shown with
  no picture before it stands on black, as on Ren'Py's empty scene.
  Where the picture on screen has no size of its own (a colour, a
  video, an animation, the routes' different pictures at a join), the
  screen is the game's size: `gui.init(w, h)` or `config.screen_width`
  and `config.screen_height`, else the folder's `--width` and
  `--height`, else the size of the first picture a `scene` showed. With
  none of these a picture covers nothing over a video, an animation or
  a join of different pictures, so it is a sprite there; on an empty
  screen or a colour it is still the scene's picture (docs/plan.md
  Phase 66 item 2d: before, it was measured against its own size, so
  any opaque picture, a 16x30 sprite too, covered every route's picture
  at a join).
- **A covering picture keeps what is under it** (docs/plan.md Phase 66
  item 4b). Ren'Py's `show` of a tag other than the scene's draws its
  image on the master layer over what is there, which stays under it.
  So a picture of another tag that a `show` makes the scene's picture
  (an opaque picture covering the screen, as above, a picture whose
  size the converter cannot read, a solid colour such as `show black`,
  a video or an animation) remembers the screen before it: that
  picture, its sprites and what it covered in turn. A `hide` of its tag
  shows that screen again, with the sprites shown over the covering
  picture since standing on it after its own (a tag in both in the
  lower one's place, as Ren'Py keeps one image of a tag, then in
  `zorder` order), its ledger notes saying `the picture 'f1' of tag
  'f1' hidden at ...: the picture it covered, 'bg yard', shows again`.
  `scene bg yard`, `show f1`, `pause 0.5`, `hide f1`, a line is the
  yard, then f1 moving on after 0.5 s, then the line over the yard
  again; before, the `hide` left black, and a `hide black` after `show
  black` was skipped, the next line said over black. Covers stacked
  (`show f1`, `show f2`) go one at a time: `hide f2` shows f1, `hide f1`
  then the yard. A `hide` of an image under a covering picture (`hide
  f1` while f2 covers it, `hide bg` or a sprite under f1) takes it from
  under it with no item, the screen as it was: the next line is a
  `text` item, and the cover's `hide` later shows what is left (a hidden
  picture's sprites stand on what it covered, or on black). A `show` of
  the covering picture's own tag replaces it in place, over the same
  screen; a `scene` clears it all, so a `hide` after it is skipped as
  before. A `show` of a tag under a covering picture (`show eve happy`
  or `show eve at right` while f1 covers Eve, `show bg night` under f1,
  `show f1` while f2 covers it) changes the image in its place under
  it, as Ren'Py's scene list keeps a tag shown again where it stands
  (docs/plan.md Phase 67 item 8; before, it was drawn over the cover):
  no item, the next line a `text` item, and the cover's `hide` shows
  the change; with a `with` clause, its transition draws the screen to
  itself. A `show` of a new tag goes on top of the layer, over the
  cover, unless `behind` names the cover or an image under it, the
  lowest such of the same `zorder` as Ren'Py picks it (`show ann behind
  f1`, `show ann behind eve` while f1 covers Eve): then it goes under
  that one, unseen until the cover goes; so does one whose `zorder` is
  below the cover's (`show eve` under `show black zorder 5`). A
  `zorder` other than the tag's own, not below the cover's (`show eve
  zorder 1`), takes it out of its place onto the cover. A sprite whose
  `zorder` is above the cover's (0 unless it was shown with one) when the
  cover is shown stays over it (a HUD at `zorder 2`), and stands in its
  place again once the cover goes; a `show` or `hide` of it while the
  cover shows changes it in both. A change under a cover before a menu
  is the screen every route starts from. A `hide` with a `with` runs
  it over the screen shown again (`hide f1 with dissolve` dissolves
  back to the yard), and the `with None` Ren'Py runs before such a
  `hide` waits for nothing, so a picture only a `with` showed before it
  is still only on screen for its transition (No stop for a
  transition, in Colours and transitions): `show black with dissolve`,
  `hide black with dissolve`, a line is one item of the yard fading out
  through black and in. The run summary's
  `transitions:` line counts these `hide`s (`hides showing the picture
  under again N`), as the ledger's `transitions.revealed` does. At a
  join whose routes left different pictures, a covering `show` is over
  each reader's own: its items do not carry on (`carries: false`), each
  line over it is an item of it, and the line after its `hide` is a
  `text` item, which shows the picture the reader's route left (with
  the sprites shown over the cover since, in `layers`; its `with`, as a
  `text` item with `layers` takes one), where 1.21.0 left black; the
  validator's backdrop check accepts that line after the cover, as it
  shows each reader their own route's picture. One a
  `scene` replaces, or still shown where its path ends (a route's end,
  a join, a shared span), with no menu between, carries on as any, its
  `hide` never coming on that path; a flip-book of such
  pictures is one animation as any, not carrying on when its last
  frame does not. Where
  they left the same one, it shows that. Routes that left the same
  covering picture over different screens left different pictures
  (one `text` item for the join's lines, each reader's own): each
  route's own items of it carry on, so no item after them can show the
  screen each route left under it, and its `hide` shows the one the
  last route left for every reader, reported (`covering picture's hide
  not shown exactly`), as 1.21.0 showed it with no report.
- **A `hide` of the scene's own tag** (docs/plan.md Phase 65 item 4)
  with nothing under it (a picture a `scene` showed, or one shown over
  nothing) takes the scene's picture away, as Ren'Py does: the sprites
  still shown, and any shown next, stand on black (the black still a line
  before any picture shows over), and a line read after the `hide`
  with nothing shown between is said over black. `hide bg` then `show
  note`, an opaque picture smaller than the stage at its default
  place, is a layer on black; the stage it must cover to replace the
  black is the game's size, else the hidden picture's. A `scene`, or a
  picture that replaces the scene's picture, before any line, pause,
  menu or `with` shows the black leaves no item for it, as a solid
  colour nobody sees is none (item 9n3's solid colours, above); `hide bg with
  dissolve` dissolves to it. fixtures/renpy_demo's film night has `hide
  bg-room` then `show note` (`black-134`). A hidden video or animation stops:
  nothing plays on from it (`continues`), and a `play movie` after a
  hidden `Movie` image shows nothing. The black item's ledger notes
  say `the scene's picture 'bg' hidden at ...`. In a route the black
  is that route's picture, at its join as anywhere (Text items in
  docs/content-format.md); at a join whose routes left different
  pictures the `hide` applies when it leaves each of them the same
  picture (each route showed the tag as its scene's picture with the
  same sprites over it, say); a `hide` that takes only sprites away is
  a line with sprites over each reader's picture (At a join of
  different pictures, below); one that would change the pictures
  themselves differently (the scene's tag hidden on one route, black
  left there) is reported, `hide not applied`. A `hide` of a tag neither
  the scene's nor a sprite's, of `black` over black, or on another
  layer than `master` changes nothing, reported as before, `hide
  skipped (visual unchanged)`.
- **Over a video or an animation** (docs/plan.md Phase 65 item 3). The
  picture on screen may be a video (a `Movie` image, the file `play
  movie` gives one) or an animation (an ATL frame list): its sprites
  are its item's `layers` as over a still, a full-stage picture with
  transparent areas over a looping video included (fixtures/renpy_demo's
  film night: Ana over its looping film at `film-131`, then Dmitri as
  well at `film-132`, which `continues`). A sprite shown with
  the video or animation, before its first line, plays with it from
  its start. One shown after its lines makes a new item: a looping
  video or animation again, with `continues: true` (docs/plan.md Phase
  65 item 3b; docs/content-format.md, "Playing on"), so the player plays
  the media on from where it is under the new sprites, as Ren'Py plays
  the movie on, where a player older than 1.20.0 starts it again; a
  video or animation that holds its last frame (`Movie(...,
  loop=False)`, `holdLastFrame`) an image item of that held frame (the
  video's `lastFrame` still, made as a route's start repeating it
  makes it; the animation's last frame), with the sprites over it, as
  Ren'Py shows it by then. Every item split that way carries
  `continues`, an expression change, a `hide`, a say statement's image
  attributes and the picture they go back to after their line included,
  and so does one replacing such a split before any line took it; its
  ledger entry notes `plays the video on from the item before
  (continues)` and why. Two more items carry it (docs/plan.md Phase 65
  item 3c): a route's first item repeating the looping video or
  animation on screen at the menu, because an earlier route changed the
  picture, which a pick reads on from the menu's item, as Ren'Py plays
  the movie on through the menu; and the picture a say statement's
  image attributes change the scene's picture to, or go back to after
  their line, when it shows the same video file or the same frames as
  the picture before it and a line has shown that one. A shared span's
  first item repeating the looping video or animation where the walk
  first read the span carries it too, when every route and span going
  on to the span, a nested decision's routes included, left that same
  media on screen, so every reader reads on into it from that media
  (docs/plan.md Phase 65 item 3d). When any of them left another
  picture the span's first line is a `text` item instead (item 3e), so
  the media a reader's route left plays on under it. A repeat some way
  in may not have left (one that left no picture the walk knows) starts
  the media from its start. Nothing else does: a
  sprite shown with the video before its first line, a `scene` of the
  movie again, the still of a held last frame, and a route's first item
  repeating a held video's or animation's last frame. A
  `show` of the scene's own tag that is a video or an animation keeps
  the sprites over it, as a picture's does; `play movie` giving a shown
  `Movie` image a new file keeps them too. A `Movie` image with no
  file shown as another tag (`show film as bg`) takes that tag: the
  `play movie` that gives it a file makes the video the picture of tag
  `bg`, in the place of the picture of that tag and under its sprites,
  and a later `show bg ...` replaces it, as in Ren'Py.
  The poster, a held video's `lastFrame` and every other still stay
  the video's own frames, never composited: the player draws the
  layers over them as over the playing video (docs/content-format.md,
  "Layered pictures"), so a composited still would show each sprite
  twice, and `kinetic media posters` checks each still against the
  frame it is made from. The converter writes no `<id>.thumb.jpg` and
  no video `segments`.
- **Items.** Sprite changes before a line show with that line, as one
  item: `scene`, `show eve`, `show ann`, then a line is one item with
  two layers. A sprite change after a line, a `pause` or a menu makes
  a new item for the next line. A change that another replaces before
  anything waits is no item, as Ren'Py never shows it: `show eve at
  left`, `show eve at right`, a line is one item, Eve at the right
  (docs/plan.md Phase 67 items 2 and 5; before, the first change was a
  bare item, a stop with no line). A statement's `with` clause (`show
  ann with dissolve`) starts its transition from the screen as it is
  just before, so the changes since the last wait are its first frame,
  an item that moves on at once (`moveOn: 0`): `scene`, `show eve`,
  `show ann with dissolve`, then a line is the scene with Eve, then the
  line's item with both layers dissolving in from it (Colours and
  transitions, "Transitions start where Ren'Py starts them"). A bare
  `with` after a sprite change (`show ann`, `with dissolve`) gives the
  item its transition, as it does for a picture.
- **A sprite change a new picture covers is no item** (docs/plan.md
  Phase 65 item 13b). A sprite shown, moved or hidden, or the scene's
  own tag hidden, after a line (or a menu's choice) with nothing that
  waits before the next `scene`, or a `show` replacing the scene's
  picture, is drawn with that picture, as Ren'Py draws both changes at
  once: `show eve`, a line, `hide eve`, `scene bg room`, a line is two
  items, with no bare item of the scene without Eve. With a `with`
  clause on that `scene` (`scene bg room with dissolve`), its `with
  None` takes the scene without Eve as the transition's start, an item
  moving on at once (Colours and transitions, "Transitions start where
  Ren'Py starts them"; Phase 67 item 2). What
  waits keeps the bare item, as Ren'Py shows the change there: a
  `pause` or `$ renpy.pause(...)` (read as a `pause`), a `with Pause(t)`
  hold, a menu, and a screen Ren'Py waits on that the converter does
  not convert (`call screen`, `$ renpy.call_screen(...)`, `$
  ui.interact()`). After a timed pause (`pause 1.0`, `with Pause(1.0)`)
  the item moves on by itself when the pause ends (Colours and
  transitions, "Timed pauses"). A `with` on the change (`hide eve with dissolve`) or
  after it waits for its transition only: the item stays, moving on by
  itself when the transition ends (Colours and transitions, "No stop
  for a transition"). A `call` to a label and a `show screen` wait for
  nothing, so a called label's first `scene` covers the change too. A
  new picture of the scene replaced before a line (`scene bg room`,
  `show bob`, `scene bg yard`) goes the same way since Phase 67 item 2:
  no item, or the first frame of the next `scene`'s clause. A route's
  last
  sprite change goes the same way when what the route goes on to, its
  decision's join or a shared span, opens on a `scene` before anything
  waits (labels, audio and code before it are no wait; item 13d; since
  Phase 66 item 2 also a `with None`, a `hide` and a `show` with no
  `with` of its own, which the `scene` covers, so a route's `hide eve`
  and `jump` to a label whose next statement that waits is a `scene`
  leave no bare item): a
  route ending `hide eve` before a join at `scene bg room` ends on its
  last line's item, every route alike, and a shared span's last change
  before the join's `scene` too. A route whose
  only statement is the change still has an item, its choice's text as
  any choice with no line of its own. The bare item stays where
  something waits after the change, where the change has a transition
  of its own (the join's picture is every route's, so it cannot take
  one route's; the item moves on by itself after that transition,
  Phase 66 item 2), and where the route ends anywhere else: back at a
  menu, at an enclosing decision's join, or in a menu kept linear. A
  route going on to a shared span ends where that span opens, wherever
  the span's decision's join goes on (before Phase 67 item 3, a
  decision whose join went on at an enclosing decision's kept every
  route's change).
  Since Phase 66 item 2b the same goes for a join or a shared span that
  opens (past only labels, audio, code and `hide`s with no `with`) on a
  `show` of a picture covering the whole screen: a plain name with no
  `at`, ATL, `behind` or `zorder`, an opaque still at least the stage's
  size with no motion of its own, of the tag of the scene's picture the
  route leaves (`show bg room with dissolve` after `hide eve`), or of a
  tag no way in shows as a sprite (a full-screen picture after `hide
  eve`, or after `hide bg`, which leaves black). A way in showing that
  tag only as such a picture of its own, the screen's size, is no
  sprite, and a `hide` before the join's `show`, of another way in's
  picture say, builds on what each way in left, which the `show` then
  covers (docs/plan.md Phase 67 item 3: before, either kept the bare
  item: `show hall`, a line, `hide hall`, `jump join` on one route,
  `show porch`, a line, `jump join` on the other, and the join's `hide
  porch`, `show attic`, a line). The route's last change stays the
  picture the join's `show` is built on, with no item: a `show` of the
  scene's tag
  keeps the sprites over it, so after a route's `hide eve` the join's
  `show bg room` shows the room with the sprites that route kept and
  without Eve. Where the
  `show` covers less (a sprite, a picture smaller than the screen, or a
  tag some way in shows as a sprite, which the `show` replaces in its
  place), the join's item may be drawn over each route's own picture,
  which the player resolves on the reader's path, so the bare item
  stays there: without it, that path's picture would be the one before
  the change.
- **A route's last change before a join that shows no picture of its
  own** (docs/plan.md Phase 67 item 3). Where the join or shared span
  opens, past only labels, audio and code, on a line, Ren'Py says the
  line over the change with nothing waiting between, so its item moves
  on at once (`moveOn: 0`), or after its transition where only its
  `with` showed it, into the line, a `text` item drawn over the picture
  each way in left: a route ending `hide hall`, `jump join` before a
  join's `"Later."` shows the yard the `hide` left under that line.
  Where the line shows a picture of its own on the way in (one repeated
  from where the walk first read a shared span), the ways in disagree
  and the item stays a stop. Where it opens on a statement with a
  `with` clause that is not a `scene` or a covering `show` (`show eve
  with dissolve`, `hide bob with dissolve`), that clause's `with None`
  takes the change as its transition's first frame, an item moving on
  at once (Colours and transitions, "Transitions start where Ren'Py
  starts them"), or after its own transition where a `with` showed it
  (Phase 66 item 2). A `hide` then `return` from a label called last
  in a route ends the route the same way, by what follows the `call`.
  1.21.0 made each a stop with no line.
- **Say attributes.** `e happy "..."`, with `e` defined with
  `image="eve"`, shows `eve happy` in the sprite's place when Eve's tag
  is a sprite, as it changes the scene's picture when the tag is the
  scene's; `e @ happy "..."` changes it for that line only. A change of
  the scene's picture keeps the sprites over it, the temporary
  attributes' picture and the one after their line too, as Ren'Py keeps
  them (docs/plan.md Phase 65 item 3c; before, the sprites went). The
  attributes go to the tag a picture was shown as, as Ren'Py's do
  (docs/plan.md Phase 65 item 3d): after `scene bg room as place` or
  `show eve happy as twin`, a speaker whose image tag is `place` or
  `twin` changes that picture or sprite, picking an image of that tag
  with the attributes the shown name had kept (`p hall` shows `place
  hall`, `t sad` `twin sad`), while a speaker of `bg` or `eve`, the
  image name's first word, changes nothing (before, the scene's picture
  went by its name's first word). Attributes naming the picture shown
  (`t happy` while `eve happy` shows as `twin`) change nothing. A
  `show twin calm` keeps the attributes shown under `twin` the same
  way. At a join whose routes left different pictures, the attributes
  of a sprite are worked out per route (below); a change of the scene's
  own picture there applies only when it gives every route the same
  picture with the same sprites, as no item over each route's picture
  can change the picture itself. Where it would differ, the attributes
  are ignored, reported (`image attributes at a join of different
  pictures not applied: ...`) and named in the line's ledger notes.
- **At a join of different pictures** (docs/plan.md Phase 65 item 4b).
  Where the routes meeting at a join left different pictures (the
  picture on screen there is unknown, Choices above), a `show` of a
  sprite, a change of one (a new picture of its tag, a layered image's
  attributes) and a `hide` of one are drawn over each reader's own
  picture, as Ren'Py draws them, rather than over a generated black for
  every reader. The converter works out what each route's picture shows
  after the statement. Where that is the same for every route the
  picture is known again and the statement makes an image item as
  anywhere. Else the line is a `text` item with `layers`
  (docs/content-format.md, "Sprites over the reader's picture"), which
  the lines after it keep until the picture is known again:
  - every route shows the same sprites: they go in place of each
    picture's own (`layers`; an empty list when the `hide` took the
    last one);
  - every route shows its own sprites with the same ones over them (a
    new tag added over sprites that differ by route): those go over
    each picture's own (`keepLayers: true`);
  - every route shows the same tags in the same order, shown
    differently (a layered image keeping each route's outfit): the
    last route's go in place of each picture's own, reported (`sprites
    at a join of different pictures not shown exactly: the routes show
    the same sprites differently; ...`);
  - else they go over each picture's own with the sprites the last
    route shows that its own picture lacks, reported (`sprites at a
    join of different pictures not shown exactly: drawn over each
    route's own sprites, which the change replaces or hides on some
    routes`).

  The item's ledger notes say `sprites at FILE:LINE over the picture
  each reader's route left` and which of those it is; its ledger
  `layers` are the item's. A `with` after it gives it the `transition`.
  A sprite's place, `zorder` and `behind` are each route's, as over a
  known picture; a `show` of the tag that drew one of those pictures
  replaces it and is not this. The summary line adds `; K over the
  picture each route left` and the ledger's `sprites` an `overLines`
  count. A player older than 1.20.0 shows such a line over the
  reader's picture without the sprites.
  A say statement's image attributes at such a join (`e happy "..."`,
  Eve a sprite on the routes; docs/plan.md Phase 65 item 4c) are worked
  out on each route's own sprite of the speaker's tag, as Ren'Py applies
  them, by the first three rules above: the same result on every route
  is an image item, else a `text` item with `layers` (or `keepLayers`).
  Temporary attributes (`e @ happy "..."`) go back after their line the
  same way: the next line shows each route's own sprites again, a
  `text` item with an empty `layers` and `keepLayers` where they differ
  by route. Where they go back to different pictures, the line itself
  stays a `text` item even when every route shows the same during it,
  since an image item there would stand in for each route's picture on
  the reader's path after it. A decision's last route ending on such a
  line leaves the join's line showing every route's picture as that
  route left it; where one item cannot show that, the join's line keeps
  the last route's sprites, reported (`sprites at a join of different
  pictures not shown exactly: the join's line shows the sprites the
  last route's temporary image attributes went back to ...`). Any
  route ending on `e @ happy "..."` over a known picture, the last
  included, has its way back shown on the join's line by the same
  rules, reported as `temporary image attributes at a route's end not
  shown ...` where one item cannot show it (items 4d and 4e; The walk
  follows labels, Menus, above). Where the
  attributes need the fourth rule, the tag is shown on some of the
  routes only (Ren'Py changes it where it shows, which one item cannot
  do without drawing it on the others), or it drew the scene's picture
  on one route and a sprite on another, they are not applied, reported
  (`image attributes at a join of different pictures not applied:
  ...`), and the line is drawn over each route's picture as it was. A
  menu's caption with attributes there is ignored the same way.
- **A `show` of the scene's tag at a join of different pictures**
  (docs/plan.md Phase 66 item 2c). `show bg room` where some route's
  picture is of the `bg` tag replaces that picture in its place, as
  Ren'Py does, and the sprites over it stay; on a route whose picture
  is another tag's, the room goes on top as a new tag, over that
  route's sprites where it covers the screen. The join's line is an
  image item of the room. Where every route keeps the same sprites over
  it (the same tags, pictures, places and motion), it has them, and its
  ledger notes say `keeps the sprites every route meeting at the join
  before FILE:LINE left over its picture`: a route in the yard with Eve
  and one in the hall with Eve where she stood both see the room with
  Eve. Where they differ (Eve on one route, Bob or nobody on another,
  or Eve in another place), the room shows alone on every route, as
  before, reported as a sprite left out (`route sprites at a join`,
  below) and noted on the item (`sprites at the join dropped: ...`):
  one item cannot show the new picture under each route's own sprites,
  since a `text` item's `layers` are drawn over the picture the
  reader's route left, never under a new one. Before Kinetic 1.21.0
  the room always showed alone, with no report. A video or an
  animation shown so keeps the routes' sprites by the same rule.
- **Order.** Each `show` of a new tag goes on top; `zorder N` puts the
  tag over every sprite of its zorder or lower and under higher ones;
  `behind a, b` puts it under the first of those tags showing. A sprite
  `behind` the scene's own tag, or with a negative `zorder`, is under
  the scene's picture and is not drawn (reported, kind `hidden`).
- **Trimmed, shipped once.** Each sprite picture ships through the
  `trim` step route pictures take (Choices made on a screen; Build
  ledger, `trim`), cut to its visible
  pixels, and its box is moved by the trim, so the visible pixels stand
  where Ren'Py draws them (a picture a translation replaces is trimmed
  to a box holding the copy's visible pixels too, below). A picture
  shipped once serves every item
  that shows it with the same trim; its ledger media entry's steps
  start with the trim, so `kinetic media rebuild` makes it again. Each
  item's ledger entry has `layers`: per layer its tag, image, source
  line, asset, shipped file, placement as the ledger names it, any
  `zorder` and `trimBox`.

**Placement.** A sprite's box is worked out from Ren'Py's transform
properties, as Ren'Py works them out:

- An int position is pixels; a float is a fraction of the screen's
  width or height; an anchor's float is a fraction of the picture's
  zoomed size, its int pixels. `absolute(n)` is pixels. So `xpos 100`
  is 100 pixels from the left and `xpos 1.0` is the right edge.
  `xalign a` sets `xpos` and `xanchor` both to the fraction `a` (an int
  `xalign 1` is the fraction 1.0, as Ren'Py makes it); `align (a, b)`,
  `pos (x, y)`, `anchor (x, y)`, `xcenter x` (`xpos x`, `xanchor 0.5`),
  `ycenter`, `xycenter (x, y)` and `offset (x, y)` set their pairs.
- The picture's top-left corner is at `xpos - xanchor + xoffset` (and
  the same for y), its size the picture's size times `zoom` times
  `xzoom` (or `yzoom`).
- A tag shown for the first time starts from Ren'Py's default
  transform: `xpos 0.5`, `xanchor 0.5`, `ypos 1.0`, `yanchor 1.0`
  (centred, standing on the bottom edge). A transform applied later
  keeps every property it does not set from the tag's earlier
  placement, as Ren'Py's transforms take the old one's state; a `show`
  with no `at` keeps the tag's place.
- The screen is the game's size, `gui.init(w, h)` or
  `config.screen_width` and `config.screen_height` when the game
  declares them, else the most common picture size; the boxes are
  scaled from it to the manifest's stage.

The built-in positions, as Ren'Py's `renpy/common/00definitions.rpy`
defines them (each sets the four as fractions):

| Position | `xpos` | `xanchor` | `ypos` | `yanchor` |
| --- | --- | --- | --- | --- |
| `left` | 0.0 | 0.0 | 1.0 | 1.0 |
| `right` | 1.0 | 1.0 | 1.0 | 1.0 |
| `center`, `default` | 0.5 | 0.5 | 1.0 | 1.0 |
| `truecenter` | 0.5 | 0.5 | 0.5 | 0.5 |
| `topleft` | 0.0 | 0.0 | 0.0 | 0.0 |
| `topright` | 1.0 | 1.0 | 0.0 | 0.0 |
| `top` | 0.5 | 0.5 | 0.0 | 0.0 |
| `offscreenleft` | 0.0 | 1.0 | 1.0 | 1.0 |
| `offscreenright` | 1.0 | 0.0 | 1.0 | 1.0 |

`reset` puts every property back to 0 pixels and every zoom to 1.

The properties are read from:

- an `at` list (`show eve at left, half`): each transform applied in
  turn, a later one's positions over an earlier one's;
- a `transform name:` block holding only those properties with literal
  values, with no timing, or a `transform name(a, b=0.5):` with
  parameters, given literal arguments (`at slot(0.25)`);
- `Transform(xalign=0.0, zoom=0.5)` and `Position(xpos=0.2)` of
  literals, and a name `define`d as one;
- a `show eve:` block of those properties with no timing;
- `subpixel`, `transform_anchor` and `nearest` change nothing drawn and
  are passed over, as are `alpha 1.0`, `rotate 0` and `additive 0`.

**Layered images.** A `layeredimage name:` block (at the top level or
in an `init` block) is read as Ren'Py reads it, and a `show` of its tag
draws the layers its attributes choose, each its own picture, trimmed
and shipped once:

- `always` layers; `group` with its attributes, one at a time unless
  the group is `multiple`, its `default` attribute showing while the
  group has none of its own; a group's `auto` attributes, from the
  images named `<name>_<group>_<attribute>`; `attribute` outside a
  group; a layer's picture given or named as Ren'Py names it (the
  image name, group, variant and attribute joined by `_`); a group's
  `variant`, and its `prefix` joined to its attribute names; `if_any`, `if_all` and `if_not`; `if`/`elif`/`else`
  layers (`condition` statements) on values the converter knows where
  the sprite shows (Variables in text, above: the same value tracking
  and `--values`); `at` on the image or a layer and the layer's `pos`,
  `xpos` and `ypos` in pixels.
- `show kit coat` adds attributes to the ones the tag shows (an
  attribute replaces the other attributes of its group); `-coat`
  removes one; say attributes change them as for any sprite.
- An animated layer (an ATL frame list, a blink) is an animated layer
  (Animated sprites, below). Until Kinetic 1.20.0 it showed its first
  frame, reported `sprite layer shows its first frame`.

**Animated sprites** (docs/plan.md Phase 65 item 8). A sprite that is
an ATL frame list is an animated layer at its place
(docs/content-format.md, "Layered pictures"): its frames, shipped whole
(not trimmed) in one box the first frame's size, timed as the frame
list's animation item would be, looping for as long as it shows after a
bare `repeat`, and with `loopCount` and its last frame held after
`repeat N` or none. The ledger's layer entry lists the frames' `assets`
and shipped `frames`. Frames of different sizes, or a solid-colour
frame among pictures, leave the sprite out (`placement`); a frame list
of solid colours is a layer filling the stage (Its frames, above). An
animated GIF, WebP or PNG sprite is a layer of the file as it is, not
trimmed, which the browser plays (Ren'Py shows a GIF's first frame;
the converter ships animated scene pictures as they are too). A frame
list's frame sounds (ATL frame lists, above) are the layer's
`frameSounds`, shipped as an animation item's are (docs/plan.md Phase
65 item 9); until then they were left out with a ledger note.
fixtures/renpy_demo's film night has one: `image firefly`, two frames
whose second ticks (`function tick`), shown `at topright`
(`bg-yard-142`).

**`contains` groups** (docs/plan.md Phase 65 item 8). An `image x:`
block made only of `contains:` blocks, each a picture with motion or a
frame list, is a layer the screen's size with no picture of its own,
holding a layer for each block: placed from the box's top-left corner,
as Ren'Py places a child with no position of its own, then moved by the
block's statements (Motion from ATL, below), a frame list animated.
`show sky` of such a block draws it over the picture, `scene sky` on
black; the group is placed and moved as a sprite of the screen's size,
its tag the `show`'s. Two copies of a sky picture side by side, each
`linear 40 xoffset -1920` and `repeat`, scroll for ever. A block the
converter cannot read (a `function`, a solid colour) keeps the image's
first picture as a still, reported ``` `contains` image 'NAME' (SRC)
not drawn as layers: its block N ... ```.

**Reported, the sprite left out.** The picture stays as it was, a
`sprite not drawn (KIND): WHY; left out` report line names the
statement, and the summary line counts each kind
(`sprites: N shown as layers (M items with layers, F sprite files; L
over the picture each route left); K left out (KIND n, ...; the
ledger's report says why)`, the part after the file count only when
there are such lines; the ledger's `sprites` holds the same counts):

- `timed ATL`: an `at` transform or `show x:` block that runs over time
  in a way motion cannot show (Motion from ATL, below: two `parallel`
  blocks moving one property); since
  docs/plan.md Phase 65 item 7 the rest is the layer's motion, and the
  other kinds Motion from ATL names (`warper`, `contains`, `function`,
  `unread`, `property`) count here too;
- `placement`: frames of different sizes (Animated sprites, above), a
  static position the converter cannot work out, a
  computed value or argument, a transform it does not read (a Python
  function, one with a picture of its own), a property it does not
  draw (a zoom of 0 or less, `crop`); `rotate`, `alpha` and the other
  properties motion draws are the layer's motion;
- `layered image`: an attribute the image does not have, a condition on
  a value the converter does not know, a layer resolving to no picture,
  or an `attribute_function`, `format_function` or `image_format`;
- `other layer`: `show ... onlayer x` for a layer other than `master`;
- `hidden`: under the scene's picture (Order, above);
- `unreadable`: a sprite picture the converter cannot read;
- `route sprites at a join`: a `show` of the scene's tag at a join of
  different pictures, where the routes keep different sprites over the
  new picture (At a join of different pictures, above): the routes'
  sprites, one count per `show`.

Choice pictures are as before; a sprite's
`show` inside a menu's way is a layer of that way's items. Until
Kinetic 1.20.0 a sprite over a video or an animation was left out,
reported `over a video` or `over an animation`, and a sprite that was
an animation or an animated picture as `animated sprite`. A
translation's own pictures (`game/tl/<lang>/`) replace a sprite's as
they replace a scene's picture (Translations, "Replaced pictures";
docs/plan.md Phase 65 item 5): each layer picture's copy ships into
`lang/<tag>/media/` and the language file's `files` names it. The
player draws the copy in the layer's box, so a sprite picture with
copies is trimmed to the box holding its own and every copy's visible
pixels, and each copy is cut to that same box: the translated pixels
stand where Ren'Py draws them. A copy of another pixel size is cut to
the box scaled to its size and drawn in the layer's box; a copy that
cannot be trimmed (frames, a `.jxl` source, an EXIF orientation), or
one with no transparent margin, makes the sprite and its copies ship
whole. Every language's copy counts toward the box, one whose language
gets no language file too (which do is known only after the pictures
ship), so the base picture's trim is the same whichever languages are
written.

### Transforms on the scene's picture

docs/plan.md Phase 65 item 1, narrowed by item 7. The scene's picture
is the item's `file`, and a transform on it is the item's `motion`
(Motion from ATL, below): the `at` list of a `scene x at t`, of a
`show` of the scene's own tag or of a picture that covers the scene
(What is a sprite, above), a `scene x:` or `show x:` ATL block and the
image's own `image x:` block. The same holds for a video and an
animation. What the converter cannot read as motion is not applied,
the picture shown still: each such statement gets a `transform not
applied (KIND): WHY; the picture 'NAME' shows without it` report line
(`the video`, `the animation`, `the colour` for those), and the
summary counts each kind (`transforms: N not applied to the scene's
picture (KIND n, ...; the ledger's report says why)`; the ledger's
`transforms` holds `notApplied`, the same counts, and neither is
written when there are none):

- `timed ATL`: timing motion cannot show: a parallel block whose
  tracks clash, a counted loop with statements after it too long to
  write out, a picture an `image x:` block shows partway through;
- `property`: a property the converter does not draw (`crop`, `xsize`,
  `matrixcolor` whose alpha depends on the colour);
- `unread`: a transform the converter cannot read (a Python function,
  a computed value or argument, a value that is no number, a transform
  that shows another picture);
- `warper`: a game's warper whose body is not arithmetic, naming what
  it calls;
- `contains`: a `contains:` block (pictures with motion of their own)
  in a transform or an image block that also shows other pictures; an
  image block made only of `contains:` blocks is a group of layers
  (`contains` groups, above);
- `function`: a `function` statement.

`position or zoom`, item 1's kind for a static move or zoom, is gone:
such a transform is motion with still tracks. A static transform that
draws the picture where the default transform does needs no motion:
`scene bg at truecenter`, `at left` or `xalign 0.5` on a picture the
screen's size. A solid colour's motion is its layer's or its still's
(Finding a script's files, "A solid colour's ATL `alpha`"). A sprite's
transform is not counted here: a sprite whose transform the converter
cannot read is left out, reported with the sprites above. A statement
whose picture shows nothing (it resolves nowhere, or is an ATL image
with no picture) is not reported for its transform. `show text "..."
at t` is a line of the built-in `text` box (NVL mode and show text),
not a picture.

### Motion from ATL

docs/plan.md Phase 65 item 7. The converter turns Ren'Py's transforms
into the format's `motion` (docs/content-format.md, "Motion"): on the
scene's picture (an `image`, `video` or `animation` item's `motion`)
and on sprites (a layer's `motion`). fixtures/renpy_demo's `label
film_night` has two on the scene's picture: `push_in`, a zoom from 1
to 1.25 over 6 s that goes on over three lines (`street-135` to
`line-137`), and `ken_burns`, a zoom of 1.2 with a pan back and forth
for ever (`street-138`). It reads, as Ren'Py would run it:

- **Where the transforms come from.** A `scene`/`show`'s `at` list
  (inner to outer), its ATL block (outermost), and the image's own
  block: an `image x:` block showing one picture with motion around it,
  or a one-frame block's properties (ATL frame lists, above). At most
  one of them may run over time; static ones inside it are folded into
  its start, static ones outside it apply on top (zoom and alpha
  multiply, a matrix multiplies, a position replaces). A named
  transform's arguments bind from constants at the call (`slide(6.0,
  b=0.75)`, its defaults); a computed argument is reported `unread`.
- **Statements.** Steps with a warper and a time (`linear`, `ease`,
  `easein`, `easeout`, `pause` (a jump at the end), `instant`, Ren'Py's
  extra warpers such as `easein_quad` or `ease_bounce`, sampled into
  the format's array of 65 points), a bare number or `pause N` as a
  pause, statements setting properties at once, `block:`, `parallel:`
  blocks as tracks side by side (a property two blocks both move is
  reported), `repeat` and `repeat N` at the end of a block (a loop for
  ever or N passes; one before more statements is unrolled when it has
  a count, and one for ever ends the motion: A loop for ever with
  statements after it, below), `choice` taking its first branch (noted
  in the item's ledger notes: `ATL `choice` at SRC: its first branch of
  N, as the converter takes it`), and `on show` (`on replace` for a
  tag already shown, `on appear` read as `on show`) as the motion with
  `on hide` as its `leave`; the statements after an `on` never run in
  Ren'Py, so neither here. `contains`, `function`, `time` and `event` are
  reported.
- **A loop after a lead-in.** docs/plan.md Phase 65 item 7c. A block
  ending in `repeat` with nothing after it loops even when statements
  ran before it (`alpha 0.0`, `linear 2.0 alpha 1.0`, then a `block:`
  swaying and repeating): those statements are the lead-in, played once,
  and each track the loop moves gets `loopFrom`, the index of its first
  looped step (docs/content-format.md, "Motion"), after a pause to the
  loop's start where the lead-in does not move it. `repeat` repeats only
  its own block, as in Ren'Py. In a `parallel`, each block's loop starts
  after its own lead-in, so each track has its own `loopFrom`. Ren'Py
  runs a loop's first pass from the values the lead-in left and every
  later pass from where the pass before ended; the format's passes all
  repeat the same steps, so where the first pass moves otherwise (a
  block that starts `xoffset 0`, a jump on the first pass only), the
  first pass is written out after the lead-in and the loop covers the
  later passes (`repeat 3` becomes one written pass and `repeat: 2`); a
  property only the first pass moves (later passes find it there
  already) is a plain step, no loop.
- **A loop for ever with statements after it.** docs/plan.md Phase 65
  item 7e. In Ren'Py a block that loops for ever never ends, so what
  follows it never runs: after `block:` (`linear 1 zoom 1.1`, `linear 1
  zoom 1.0`, `repeat`), a `linear 2 xalign 1.0` is never reached and the
  reader sees the pulse for ever. The converter takes the loop as the
  motion's end: the statements after it are dropped and the item's
  ledger notes name them (`ATL `block:` at SRC loops for ever, so what
  follows it never runs, as in Ren'Py: `linear 2.0 xalign 1.0` (SRC)`).
  A statement never ends when it is a bare `repeat` (one before the
  block's end too), a block holding one that never ends, a `parallel`
  with such a block (it ends with its last block), `choice`'s first
  branch when that one never ends, an `on`, or a transform the game
  defines whose block never ends. A loop for ever inside a block with a
  `repeat` of its own means that `repeat` is never reached either, so
  it is dropped with the rest; inside a `parallel` block only that
  block ends there, and the other blocks run as usual; an event's
  handler of an `on` that loops for ever never goes on to `default`. A
  counted `repeat N` ends, so the statements after it run as before.
- **A game's warper.** A function decorated `@renpy.atl_warper` used as
  a warper is read without running game code: a small evaluator walks
  its body, which may hold arithmetic, comparisons, `if`, local
  assignments, `math`'s functions and constants, `abs`, `min`, `max`,
  `pow`, `round` and calls of other warpers, and samples it at 65
  points into the step's `ease` array. Anything else (`renpy.random`, a
  global, a loop) is reported `warper`, naming what it calls.
- **Properties.** `zoom`, `xzoom`, `yzoom` (a negative one mirrors),
  `xalign`, `yalign`, `align`, `xpos`, `ypos`, `pos` and their anchors
  (`xanchor`, `yanchor`, `anchor`, `xcenter`, `ycenter`, `xycenter`),
  converted to the format's align and offset as Ren'Py places the
  picture (a zoom stays about Ren'Py's anchor, its default the bottom
  centre, whatever the timing), `xoffset`, `yoffset`, `rotate` (with
  Ren'Py's padding of the box to its diagonal), `alpha`, `blur` and
  `matrixcolor`: a product of Ren'Py's named matrices
  (`SaturationMatrix`, `TintMatrix`, `SepiaMatrix`, `BrightnessMatrix`,
  `ContrastMatrix`, `InvertMatrix`, `OpacityMatrix`, `HueMatrix`,
  `ColorizeMatrix`, `IdentityMatrix`), computed as Ren'Py computes it
  and turned from premultiplied to straight colour. A matrix of the
  same shape moves entry by entry (exact when one factor changes
  linearly, close for `HueMatrix`); a change of shape jumps, as in
  Ren'Py. Offsets and blur count in the game's pixels and ship in the
  stage's. Properties that change nothing visible (`subpixel`,
  `transform_anchor`, a zero `additive`) are ignored; any other is
  reported `property`.
- **Pictures not the screen's size.** Ren'Py shows such a picture at
  its own size: when its motion places it (a pan along a wide or tall
  picture), the item's motion carries the picture's size as still
  `xzoom`/`yzoom` tracks, else it fills the stage as before.
- **Sprites.** A sprite whose transform moves has its layer's box where
  the motion rests, the reduced-motion pose the player shows when the
  reader asks for less motion (where the motion ends, or where a loop
  for ever starts, after its lead-in), and the motion is worked out for each part of a
  layered image against its own trimmed box, so the parts move as one.
- **Solid colours.** A solid colour shown over the picture with alpha
  or motion (`show black: alpha 0.5`, a translucent colour, a white
  flash `alpha 0 / linear .25 alpha 1 / linear .25 alpha 0` three
  times) is a generated still of the colour filling the stage as a
  layer, its motion an `alpha` track with the colour's own alpha
  multiplied in; the still is shipped and rebuilt as any generated
  still (Finding a script's files, "Solid colours").
- **Kept transforms.** docs/plan.md Phase 65 item 7b. A tag shown again
  with no `at` or block (`show bg` or `show bg night` after `scene bg
  day at push`, `show eve sad` after `show eve happy at sway`) keeps
  its motion, as Ren'Py's `config.keep_running_transform` keeps the
  tag's transform running with the new picture inside it; so do a say
  statement's image attributes (`e sad "..."`, and the way back after
  `e @ sad "..."`), on a sprite and on the scene's picture. The same
  picture keeps the same `motion`, which the player's clock goes on
  with as it is, across a timed pause too (`show eve at shake`, `pause
  0.2`, `show eve`, a line: the timed item and the line share the
  motion, so the shake plays once; docs/plan.md Phase 66 item 5).
  Another picture gets the same motion, drawn at its own
  size (a wide picture pans as wide), and `motionContinues: true` on
  its item or layer (docs/content-format.md, "Motion"), so the push-in
  or sway goes on from where it stood instead of starting again. The
  flag is set only where the picture before was shown by an item (or
  took over from one that was): a picture replaced before its line
  passes on no clock, as no reader saw it move. A transform given
  again (`show bg night at push` while `push` runs, `show eve sad at
  sway` while `sway` runs, or the image's own ATL block) starts again
  from its first statement, with no `motionContinues` (docs/plan.md
  Phase 67 item 2f): Ren'Py's `SceneLists.add` passes a new transform
  only the old one's properties (`transform_state` calls `take_state`,
  not `take_execution_state`). Another one (`show bg at other`)
  replaces the motion, its clock starting, and a `scene` starts every
  transform again. On the same picture (`show bg night at push` again
  over `bg night`) the format cannot start the clock again: the player
  goes on with one clock across items of the same media and motion
  (docs/content-format.md, "Motion"), so that repeat goes on.

The item's ledger notes describe each motion (`motion from ATL at
SRC: parallel, repeat, steps; for ever`), a sprite's in its
`sprite ...` note, and the ledger's `layers` entries name it under
`motion`. The summary line `motion: N statements read as motion (I
items and L layers with motion; CONSTRUCT n, ...)` and the ledger's
`motion` record (`statements`, `items`, `layers` and `constructs`,
counted by `steps`, `pause`, `parallel`, `repeat`, `choice`, `on
show`, `on hide`, `warper`, `arguments` and `static`) say how much was
read. The converter makes no thumbnails or posters of a moving
picture: the player draws a picture's motion, and in its reduced-motion
pose, over its own poster and stills.

## Image policy

docs/plan.md Phase 25. A browser-compatible still image (PNG, JPEG,
WebP, GIF) ships as lossless JPEG XL only when a verified JXL is
strictly smaller than the original; otherwise the original bytes ship
and the `preserve` step's `reason` says why.

| Source | JXL route | Verification | Kept original when |
| --- | --- | --- | --- |
| JPEG | JPEG XL recompression | reconstruction gives back the original JPEG bytes exactly (no pixel comparison) | libjxl refuses it (CMYK, for one: `jpeg recompression failed: JpegxlError`), the reconstruction differs, or the JXL is not smaller |
| PNG, GIF, lossless WebP | decode to 8-bit pixels (palette to RGB/RGBA, bilevel to L), libjxl lossless, effort 9, one thread | decoded JXL identical to the source pixels, compared in RGBA | 16-bit PNG, a pixel mode other than L/LA/RGB/RGBA/P/1, an embedded ICC profile that is not sRGB for these pixels (converting them to sRGB changes any; an sRGB one is dropped and the `jxl` step records `iccProfile`), an EXIF orientation other than 1, a pixel mismatch, or the JXL is not smaller |
| Lossy WebP | none | - | always, reason `lossy WebP: exact JPEG XL is always larger`: the exact JXL was larger in all 206 measured files (see Results) and cost about 27 s each. Read from the RIFF chunks before any decode: a `VP8 ` image chunk is lossy, `VP8L` lossless; in an extended `VP8X` file the first image chunk (inside the first `ANMF` frame when animated) decides |
| Animated GIF, WebP, PNG | none | - | always: the libjxl binding takes no frame durations or loop count, so an animated JXL could not be verified to keep the timing |
| `.jxl` | shipped as is | libjxl decodes the whole file (else the item is skipped) | - |

A still of one colour (the black a line before any picture shows
over, docs/plan.md Phase 60 item 9n2, or a shown solid colour, item 9n3)
is no game file: Pillow makes it as a PNG at the game's size with the
PNG save parameters above, and it ships as that PNG.

Other formats (BMP, TIFF, AVIF, ...) are converted to the smallest of
PNG, JPEG q92 and JXL of the PNG, as before; AVIF since docs/plan.md
Phase 60 item 9n, decoded by the pinned Pillow's own AVIF plugin (an
AVIF sequence by its first frame, the picture Ren'Py shows), with the
`pillow.decode-avif` self-test case. Compared with the system `cjxl`
this replaced: `cjxl` read 16-bit PNGs and carried any ICC profile, so
16-bit and non-sRGB-profile images could become JXL; now they keep their
original bytes. (The 25.1 imagecodecs route before 25.5 fed a 16-bit RGB
PNG's 8-bit Pillow decode to libjxl and passed its own pixel check, a
silent precision loss now refused.) `cjxl` never read WebP; the pixel
route now reads lossless WebP.

## Video policy

docs/plan.md Phase 26 ("Video playability measured, not assumed",
superseding the earlier one video rule). Files must play in Safari and
Chrome. A local probe page of container x codec samples
(`.tmp/video-probe/`, decoded frames counted, not just audio) was run
on 2026-11-02 in Safari 26.6.2 on an M2 and in headless Chrome 156, and
the user agreed the rule below. Only the video track decides: the
player plays videos muted. Two tables in `kinetic_extract/assets.py`
hold it: `KEEP_VIDEO` (container -> codecs both browsers play there)
and `REMUX_VIDEO` (codecs both play in MP4).

The container comes from the bytes, never the name: for ISO-BMFF files
(ffprobe's `mov,mp4,m4a,3gp,3g2,mj2`) the `ftyp` major brand gives
`mov` (brand `qt`, or no `ftyp`), `m4v` (brand `M4V…`), `3gp` (a 3GPP
brand: `3gp…`, `3ge…`, `3gg…`, ...) or `mp4` (any other); for Matroska
files (ffprobe names every one `matroska,webm`) the EBML header's
DocType gives `webm` (DocType `webm` with VP8, VP9 or AV1) or `mkv`
(anything else); other files get ffprobe's first format name (`avi`,
`mpegts`, `mpeg`, `ogg`, ...). ffprobe also gives the first video
stream's codec and codec tag (`hvc1` or `hev1` for HEVC).

| Decision | When | Shipped | Ledger |
| --- | --- | --- | --- |
| keep (`copy`) | H.264 in MP4/MOV/M4V/3GP; HEVC tagged `hvc1` in MP4/MOV/M4V; VP9 in MP4/WebM/MKV; VP8 in WebM/MKV | byte-identical, at the true container's extension (`.mp4`, `.mov`, `.m4v`, `.3gp`, `.webm`, `.mkv`) | `{"step": "preserve", "codec": …}` |
| `remux` | H.264, HEVC or VP9 anywhere else (MKV, AVI, MPEG-TS, MPEG-PS, ...), or HEVC tagged `hev1` | the video stream copied unchanged into bitexact faststart `.mp4` (HEVC tagged `hvc1`) | `{"step": "remux", "args": […], "reason": …}` |
| `transcode` | any other codec: AV1, MPEG-4 Part 2, MPEG-2, MJPEG, ProRes, H.263, Theora, FFV1, VP8 outside WebM/MKV (Ogg), unknown | bitexact H.264 faststart `.mp4` | `{"step": "transcode", "args": […]}` |

AV1 is re-encoded because Safari on an M2 (no AV1 hardware decoder)
does not play it, though Chrome does. libx264 with yuv420p takes only
even dimensions, so a re-encoded source with an odd width or height
(a 180x101 AV1 clip) is padded by one column and/or row on the right
and bottom, filled with a copy of the last source column or row
(`fillborders` smear): no source pixel is cropped or resampled, no
border shows, and the picture grows by at most one pixel each way.
The padding runs on 4:4:4 pixels because padding odd-sized 4:2:0
frames gave different bytes from run to run with the pinned ffmpeg.
The poster is cut from the source, so it keeps the odd size. Even-sized
transcodes, and every remux (odd-sized H.264, HEVC or VP9 is copied, not
re-encoded), are unchanged. A remux keeps only the first
video stream (`-map 0:v:0 -c:v copy -an -sn -dn`): audio is dropped
because the player plays videos muted (a video's sound ships on its own,
Audio policy below), and one recipe with no
per-audio-codec table cannot fail on an audio, subtitle or attachment
track MP4 cannot hold (an MKV's fonts, a TS file's ADTS AAC). The same
video stream with different audio tracks therefore remuxes to one
shared file. The packets are those of the source (MKV and MP4 both use
length-prefixed H.264/HEVC, so their bytes are identical; MPEG-TS and
AVI carry Annex B start codes that the MP4 muxer rewrites, and the
decoded frames are identical). Kept files keep their audio untouched.

The probe results the rule rests on: both browsers played H.264 in
MP4, MOV, M4V and 3GP; HEVC (`hvc1`) in MP4, MOV and M4V (Chrome only
through the platform decoder, not with `--disable-gpu`); VP9 in MP4,
WebM and MKV; VP8 in WebM and MKV. H.264 and HEVC in MKV, AVI or
MPEG-TS, and HEVC tagged `hev1`, failed in at least one browser; so did
AV1, MPEG-4 Part 2, MPEG-2, MJPEG, ProRes, H.263, Theora and FFV1 in
every container, and VP8 in Ogg. Firefox was not probed. Every
converted probe sample (`.tmp/video-probe/converted/`, 78 clips: 29
kept, 18 remuxed, 31 transcoded) played in headless Chrome with the
GPU. A file ffprobe finds no video stream in is skipped (`unprobeable
video`), and so is one whose remux or transcode fails.

Every shipped video has a poster: the frame at the item's `startSeconds`
(0 when unset), made by the ledger `poster` step above, lossless: a PNG,
or the JPEG XL of it when that is strictly smaller and decodes to
identical pixels (the Image policy's PNG rule), so a poster is `.png` or
`.jxl`. The player shows a `.jxl` poster as it shows `.jxl` images,
with the browser's own decoder. The poster is
made before the video ships. When ffmpeg or Pillow cannot make it, the
video is left out: nothing ships for it (no video, no poster),
`decision` is `skipped`, and the item note, the same text as its ledger
`warning`, reads `poster failed for <asset>: ffmpeg: <ffmpeg's error>:
item dropped from manifest` when the item has no line, which drops it;
the summary prints it as a `warning:` line and counts it under `items
skipped`. A dropped item is handled like any other skipped one (a
decision with a route item dropped is withdrawn). The video never stands
in as its own poster.

A picture or movie that does not ship never takes its line with it
(docs/plan.md Phase 68 item 16f; before, the line went too, and a
decision whose route held it was withdrawn). An item with a line becomes
a `text` item: the line, its speaker, sound and sprites, over the picture
before it. Its ledger entry names the file in `asset`, its `decision` is
`skipped` and its note ends `its line kept, over the picture before it`.
When it is the story's first item it is said over the black still
instead (`decision` `generated`, a second note `no picture before it:
over black`). Only an item with no line is dropped. The summary names
the files, ten at most, and the ledger's `report` has an entry for each:

```
pictures not shipped: 2, 14 lines kept over the picture before, 1 item with no line left out (game/images/lake.bin, game/videos/rain.webm)
```

## Audio policy

docs/plan.md Phase 47, item 2. An `audio` request (kinetic-media ship,
below) ships a file that Chrome and WebKit both play and time right.
ffprobe gives the container, named as for video (an M4A is `mp4`),
and the first audio stream's codec; the file name never decides. A
stream with disposition `attached_pic` (MP3 or M4A cover art) is not a
video, so such a file is an audio file. Two tables in
`kinetic_extract/assets.py` hold the rule: `KEEP_AUDIO` (container ->
codecs kept there) and `COPY_AUDIO` (codec -> the container its stream
is copied into).

| Decision | When | Shipped | Ledger |
| --- | --- | --- | --- |
| keep (`copy`) | MP3 in MP3; AAC in MP4/M4A; PCM (`pcm_u8`, `pcm_s16le`, `pcm_s24le`, `pcm_s32le`, `pcm_f32le`) in WAV; FLAC in FLAC; Vorbis or Opus in WebM | byte-identical, at `.mp3`, `.m4a`, `.wav`, `.flac` or `.webm` | `{"step": "preserve", "codec": ...}` |
| `remux` | Vorbis or Opus in any other container (Ogg `.ogg`/`.oga`/`.opus`, CAF, Matroska), AAC elsewhere (ADTS, MOV, 3GP), MP3 elsewhere (WAV, Matroska) | the stream copied unchanged into `.webm`, `.m4a` (faststart) or `.mp3` | `{"step": "remux", "args": [...], "reason": ...}` |
| `transcode` | anything else: AIFF, ADPCM or big-endian PCM, ALAC, WMA, AC-3, MP2, FLAC outside FLAC, ... | Opus in `.webm` at 128 kb/s; more than 2 channels downmixed to stereo (`-ac 2` in `args`) | `{"step": "transcode", "args": [...], "reason": ...}` |

Ogg is never kept. Measured 2026-11-09 with a 12.000 s Vorbis tone in
headless Chrome 157 and the WebKit driver on macOS 27.2: in WebKit the
Ogg file reports 12.34 s and its clock runs 4-7% slow, and Chrome plays
it 0.8 s past its end, while the same stream copied into WebM is right
in both. Every copy uses `-map 0:a:0 -c:a copy -f <muxer>` plus the
bitexact output flags, and decodes to exactly the source's samples. An
MP3 copy gets `-write_xing 0 -id3v2_version 0`: with the Xing header
ffmpeg writes, its decoder would trim 529 samples the source never
trimmed.

Audio from a video: an `audio` request whose source has a real video
stream ships its first audio stream by the same codec rule, as an
`extract` step: AAC copied into `.m4a`, Vorbis or Opus into `.webm`,
MP3 into `.mp3`, anything else re-encoded to Opus in `.webm` (stereo
at most, as above). First
ffmpeg's `volumedetect` measures the stream's maximum level:

- below `SILENT_MAX_VOLUME_DB` (-70 dB), nothing ships and the
  decision is `silent`;
- no audio stream at all gives `no audio`, for any source.

Neither is an error, and neither changes the exit status, so a
converter can request every video's sound. The threshold comes from
the corpus, measured 2026-11-09 with the pinned ffmpeg on the 9,470
loose video files of 22 game folders: 2,309 carry an audio stream;
1,666 of those are digital silence, peaking at -91.0 dB (1,646) or
-90.3 dB (20), and the other 643 peak at -45.4 dB or louder, with
nothing in between.

Looping tracks. A request with `"loops": true` (kinetic-media ship,
below) is a track the player loops: music, ambience or a video's sound.
The player loops decoded samples, and some decoders shift the start, so
a loop in those formats restarts off its sample and may click
(docs/content-format.md, "Loop-safe formats"). The rule for such a
request is the table above, then one change: when the file would ship
as MP3, or as Opus in WebM, it is re-encoded to AAC in `.m4a` instead,
as a `transcode` step (an `extract` step for a video's sound):

| Source | Not looping | Looping |
| --- | --- | --- |
| MP3 in MP3 (or in WAV, Matroska) | kept (or copied) as `.mp3` | AAC `.m4a` |
| Opus in WebM | kept | AAC `.m4a` |
| Opus in Ogg, CAF, Matroska | copied into `.webm` | AAC `.m4a` |
| Vorbis in Ogg, CAF, Matroska | copied into `.webm` | copied into `.webm` |
| AAC, WAV PCM, FLAC, Vorbis in WebM | kept or copied | kept or copied |
| anything else | Opus `.webm` at 128 kb/s | AAC `.m4a` |

The re-encode uses ffmpeg's own AAC encoder at 192 kb/s (`-c:a aac
-b:a 192k`, more than 2 channels downmixed to stereo), into faststart
M4A (`-movflags +faststart -f ipod`) with the bitexact flags. The `-f
ipod` muxer records the encoder's priming in an edit list, so the
decode starts on the first sample. Why AAC: it starts exactly in Chrome
and WebKit, plays in every Safari the player supports and in both app
hosts, and the pinned ffmpeg has the encoder built in. Opus in Ogg also
decodes exactly, but Safari before 18.4 plays no Ogg. Vorbis in WebM
decodes exactly too, but Safari 15-17 playing it is not verified
(docs/plan.md Phase 47). Why 192 kb/s: about 64 kb/s a channel is the
usual rule of thumb for transparent AAC, ffmpeg's own encoder is not the
best one, and most such sources are lossy already, so 96 a channel for
stereo leaves room for both. Opus cannot be copied into any loop-safe
container every engine plays, so a looping Opus source is re-encoded
even from Ogg. The `reason` names the change, for example
`mp3 in mp3 loops, and as MP3 WebKit decodes it 576 samples late:
re-encoded to aac m4a at 192kb/s`.

A request without `loops`, or with `"loops": false`, ships by the table
above, as before. A source asked for both ways ships both files.

Scripts. Beside every audio file it ships, the asset pass writes the
file's script, `<path>.js` (docs/content-format.md, "The script beside
each audio file"), and records it as the ledger entry's `script` (Build
ledger, above). A script already in the folder with the right bytes is
left untouched; one with other bytes is replaced. Making it again costs
a base64 pass over the file, so the reuse cache keeps nothing for it: a
warm re-ship encodes nothing and rewrites no script. The player reads
only the scripts, so the copy `tools/assemble_folder.py` makes for play
leaves the audio files out (docs/packaging.md); `kinetic-media rebuild`
checks the converter's folder, which keeps both.

`durationSeconds` comes from decoding the shipped file: ffmpeg decodes
its first audio stream to PCM, and the sample count over the sample
rate, to 6 decimals, is the duration. Container headers can be wrong:
a VBR MP3 without a Xing header gives ffprobe a length from its first
frame's bitrate (2.93 s for a 2.04 s test file). A source that probes
but decodes to no samples (a WAV header with no data, say) is
`skipped` with a note; there is never a placeholder. ffprobe failing
on the source is `skipped` too (`unprobeable audio`), as is a failed
copy or re-encode.

## Reading Ren'Py audio

docs/plan.md Phase 47, item 8. kinetic-extract reads a game's audio
statements and attaches each cue to an item as the item's manifest
`audio` (docs/content-format.md, "Audio"): `music` (a track id, or null
to stop), `ambience` (the whole set of loops when it changed), `fadeMs`,
`sfx` (`{track, channel?}`) and `voice`. The tracks they name are
shipped and measured into the manifest's `audio.tracks` (Shipping the
sound, below), with the track fields that differ from their defaults:
`startSeconds`, `loopStartSeconds`, `volume`, and `loop: false` for
music played with `noloop`.

A track is one source file played one way, so a file played from two
start points, or at two volumes, makes two tracks that share one
shipped file. Track ids come from the file's base name (`theme`, then
`theme-2`), `epN-`-prefixed when several projects make one game.

What is read, by the rules of Ren'Py 8.3 (renpy/common/000statements.rpy,
00voice.rpy, 00audio.rpy and renpy/audio/):

- `play`, `queue` and `stop` on `music`, `sound`, `audio`, `voice` and
  any channel a script registers with `renpy.music.register_channel`
  and literal arguments (name, mixer, default loop, file prefix and
  suffix), with the clauses `fadein`, `fadeout`, `loop`, `noloop`,
  `if_changed`, `volume` and `channel`;
- `voice "file"`, through a literal `config.voice_filename_format`;
- `$ renpy.music.play(...)`, `queue(...)` and `stop(...)`, and the same
  three on `renpy.sound`, with literal arguments;
- file names as strings, `define audio.x = "file"` names, and the
  automatic names: every file under game/audio/ (any depth, loose or in
  an archive) with a `.wav`, `.mp2`, `.mp3`, `.ogg`, `.opus` or `.flac`
  extension is `audio.<base name, lowercased>`, the first path in
  sorted order winning a clash. A define wins over an automatic name;
- the partial-file specs `<from N>` and `<loop N>`, as `startSeconds`
  and `loopStartSeconds` (a loop point equal to the start is the
  default and is left out).

Files resolve as Ren'Py's loader finds them: the name as given under
game/, then under game/audio/, loose files before archive members,
compared without case in archives.

How a cue maps:

- `music` is the item's music, and `stop music` sets it to null.
- A looping play on any other channel puts that channel's loop in the
  ambience set, and stopping the channel takes it out. A play stops what
  its channel was playing, so a one-shot on a looping channel ends the
  loop.
- A play that does not loop is a one-shot whose `channel` is the Ren'Py
  channel. On `audio` each sound plays on a fresh sub-channel, so its
  one-shots have no `channel` and overlap, and `stop audio` reaches
  none of them. Two one-shots on one channel before the same item keep
  only the second, which cut the first.
- `voice` belongs to the next item that carries a line. A line dropped
  with its unresolved visual (one with no picture before it) drops its
  voice.
- Loop defaults: `music` loops; `sound`, `voice` and `audio` do not; a
  registered channel loops unless registered with `loop=False`. An
  explicit `loop=None` loops up to Ren'Py 8.3 and not from 8.4, decided
  by the game's `renpy/vc_version.py`. `renpy.sound.play` loops only
  when asked.
- Each cue attaches to the next item emitted, the converting agent's
  rule (it matched an engine trace 99.7% and 99.8%). The cue of an item
  the asset pass drops passes to the next item kept, except its voice.
- `fadein` and `fadeout` become the item's `fadeMs`, the longest given;
  a change with neither keeps the format's default.
- `queue` (docs/plan.md Phase 61 item 4). Ren'Py's `queue` plays its
  file when the one playing on the channel ends, at once on an idle
  channel (renpy/audio/music.py `queue` and audio.py `enqueue`), and
  files queued within one interaction play in turn. On a channel where
  a one-shot may still play or wait (a `play` or `queue` of a one-shot
  there since the channel last stopped or looped, before the same item
  or an earlier one; after a menu, in any of its routes), a one-shot
  queues there, `{"track": ..., "after": CHANNEL}`, and several chain; a
  loop (`queue sound "hum.ogg" loop`, or a queue on a channel that loops
  by default) joins the ambience set with `ambienceAfter: {track:
  CHANNEL}`, so it starts once the channel's one-shots end. A `play` or
  `stop` on the channel before the same item drops what was queued
  there. On an idle channel a queue plays like `play`, and on a channel
  whose loop plays it replaces the loop at once (Ren'Py lets the loop
  finish its pass first). On `audio` each sound takes an idle
  sub-channel (audio.py `get_channel`), so a queue there overlaps like a
  play. Where they differ: a `queue` on a later line while an earlier
  queued file still waits replaces it in Ren'Py (`clear_queue` defaults
  to True and keeps only what this interaction queued), while Kinetic
  plays both in turn; and a `stop` on a later line does not stop a
  one-shot or its queue, as for any one-shot.
- `queue music` changes the music at its item. After `stop music
  fadeout N` it is a change with that fade, as Ren'Py starts it when
  the fade ends; while music plays, Ren'Py waits for the track's end,
  which the format cannot say, so the change at the item is reported.
- `if_changed` changes nothing: a wanted track is never restarted.

Menus. Audio statements in a choice block keep the menu, and a cue there
attaches to the route's first item; a menu nested in a route does the
same inside that route. A cue read just before a detected
menu reaches the first item of every route; each route starts from the
state before the menu; a cue after a route's last item stays on that
item. When the routes are read in a row, a menu the walk keeps linear
or a decision the CLI withdraws (an item of its span the asset pass
dropped), that cue plays once, on the first route's first item (or
the next item kept, when the asset pass dropped that one), and each
later route's first item keeps its own cues alone (item 9o3g: before,
the cue played again at each route's start: a one-shot heard once per
route, music or ambience set back to what played before the menu). A
route that opens with a nested menu, no item of its own before it (one
the walk keeps linear because a choice rejoins content read
elsewhere, which gets no route lead line),
gives that cue to the nested menu's routes' first items, played the
same once in a row: the first route to take it plays it, a later one
holds it as a copy, and a nested menu's later routes hold it too, gone
when either menu's routes are read in a row (item 9o3h: before, the
nested menu's first item took it as its own and played it again). A
transition before the menu is the decision's `after` item's alone; no
route's first item copies it. After the menu the last route's state goes on, and when the
routes left different ambience sets, the next ambience change is
reported. A cue after a nested decision that ends its enclosing route,
no line between (`menu:` in a choice, then `play sound "door.ogg"` at
the choice block's end, or before the `return` of a label the choice
calls), is passed by each of the nested decision's routes that goes on:
it goes on the last item of each (its shared span's, for a route that
goes on to one), with the ambience set that route left, changed as the
cue changes it, and not on a route that ends the story or goes back to
its menu (item 9o2i). Before, it waited for the next item and went on
the enclosing route's last item, the nested decision's last route's,
so a reader who chose another nested route never heard it. That is
still where it goes when the CLI withdraws the nested decision, or a
decision nested in it that those routes pass through (an item of its
span the asset pass dropped, or a `follows` rule): its routes are read
in a row, so the cue plays once, after all of them, not at each
route's end (item 9o2l).

Not converted, each reported with its statement in the ledger `report`
and the summary:

- playlists (the first file plays; a leading `<silence>` is skipped);
- `queue music` while music plays (it changes at its item, not when the
  track playing ends);
- `<silence N>`, and `<to N>` (the track plays to its end);
- `set_volume`;
- a file named by an expression, a variable, an undefined name or a
  name defined by an expression;
- creator-defined statements (`renpy.register_statement`): their names
  are matched before dialogue, as Ren'Py matches them, unless the
  statement hook turns one into a sound (Creator-defined statements:
  the statement hook, above);
- audio inside a skipped block (a screen, a transform, Python, an `if`;
  not an `init python` function a frame plays as its sound) or a menu with no choice the converter reads, and `$` audio Python
  other than the literal
  calls above (`renpy.play` included);
- a channel no script registers with literal arguments, and the movie
  channel, which plays video;
- `voice sustain`, a voice just before a menu (but for a menu whose
  decision the CLI withdraws and whose caption it lays out as a line,
  which plays it: "Menus"), and a missing file (its cue is dropped,
  voice or not);
- a cue after the last item;
- a fade or volume given by an expression (ignored, the rest kept), and
  a volume outside 0-1 (clamped).

## Shipping the sound

docs/plan.md Phase 47, item 9. After the items ship, kinetic-extract runs
the asset pass again over `audio` records, the same records
`kinetic-media ship` makes for `audio` requests (Audio policy, above):

- one per source file that a kept item's cue or frame sounds name (an
  animation item's `frameSounds`, or an animated layer's at any depth:
  docs/plan.md Phase 65 item 9), loose or an `.rpa`
  member, through the `--decoder` hooks. A track named only by a dropped
  item (a voice line that went with its line, a cue after the last item
  kept) is not shipped;
- one per video file of a kept video item, for its own sound.

A source that a kept item plays as music (a track without `loop:
false`) or as ambience, and every video file, is a looping record, as
a kinetic-media request with `"loops": true` is: it ships in a
loop-safe format (Audio policy, above). One-shots and voice lines ship
by the plain rule. Each lands in `media/` with its script and in the
ledger's `media` (kind `audio`, steps `preserve`, `remux`, `transcode`
or `extract`), so `kinetic-media rebuild` checks it like any other
output. A shipped track becomes
`audio.tracks.<id>` with `file`, the decoded `durationSeconds` and its
other fields. Then:

- A track whose file ships nothing (it does not probe or decode, say) is
  dropped, and so are its cues, as a missing file's are: its `music`
  change, `voice` and one-shots go, and it leaves every `ambience` set
  (the rest of the set stays). A fade with no change left goes too.
- A track whose `startSeconds` is not before its measured end is dropped
  the same way: nothing would play.
- A track whose `loopStartSeconds` is not before its end keeps playing
  from its start, once: it gets `loop: false` and no loop point. Ren'Py
  restarts such a loop past the end, which plays nothing.
- A video item whose sound ships and lasts to the item's range end
  (`endSeconds`, else `durationSeconds`) within 0.05 s, the format's
  rule, gets `videoSound: {track}`, `duck` left at its default 1. The
  track id is the video file's base name; items of one video file share
  one track. A sound that is `silent`, has no audio stream (`absent`),
  failed, or is shorter than the range end is not used; the last two
  get an item note.
- When no track ships at all, no item keeps `audio`: a `stop music` or
  an emptied ambience set would stop sound that never played, and
  item `audio` with no `audio.tracks` does not validate.

Each dropped or changed track is reported, with its source file and
`track <id>`, in the ledger `report` and the summary. A shipped file no
track uses (a too-short soundtrack, a track dropped for its start)
stays in `media/` and the ledger: the extractor never deletes files.

The build ledger records:

- `audioTracks`: every track tried, by id: `asset` (the source file, as
  item assets are named; a video's sound names its video), the audio
  `decision`, the shipped `file` and the asset pass's `notes` plus the
  reason a track was dropped or changed;
- each video item's `sound`: the decision for its sound (`extract`,
  `silent`, `no audio`, `skipped`).

The summary counts both:

```text
audio: 11 items carry sound; 11 tracks shipped (5 copy, 1 extract, 3 remux, 2 transcode), 0 dropped
video soundtracks: 1 audible, 0 silent, 4 absent
```

`too short` and `failed` join the second line when there are any.
fixtures/renpy_demo has music, an ambience loop on a registered channel,
a one-shot, a voice line, a music change and a stop in a choice block,
a movie with an audible MP3 soundtrack and one with no audio stream
(played twice, the second time by `renpy.movie_cutscene`), a bell
queued after a knock on the sound channel (`queue sound`, an `after:
"sound"` one-shot whose file nothing else plays) and an ATL frame list
whose second frame plays the knock through a `function` (`frameSounds`,
on the knock's own `door` track), its next day three auto-voice
files (Auto-voice files, below), whose Opus is copied out of Ogg into
WebM, and its film night a firefly sprite whose second frame ticks
(a layer's `frameSounds`, the `tick` track, a WAV copied as it is).
The ambience, the one-shots and the voice line ship
byte-identical. The
music loops and the soundtrack is a video's sound, so both MP3s are
re-encoded to AAC; those bytes, and the length ffmpeg decodes from
them, depend on the ffmpeg version, so the golden manifest test
compares those two tracks by format, and the rest exactly.

## Auto-voice files

docs/plan.md Phase 63 item 11; `converter/kinetic_extract/auto_voice.py`.
A game may name its voice files by line instead of with `voice`
statements: `define config.auto_voice = "voice/{id}.ogg"`. For a line
with no `voice` statement of its own, Ren'Py fills the pattern with the
line's translation identifier and plays that file when it exists
(`VoiceInfo` in renpy/common/00voice.rpy). kinetic-extract does the
same by default, in every language; `--no-auto-voice` turns it off.

- **The pattern.** The last assignment to `config.auto_voice` in the
  scripts read, in file order (`define`, `$` or a plain assignment in
  an `init python` block), is the game's; init priorities are not
  weighed. A string literal is filled as Ren'Py fills it,
  `pattern.format(id=identifier)`, so a format spec such as `{id:.20}`
  works. `None` turns it off. Anything else (a function, which Ren'Py
  calls with the identifier, or a computed name) is reported with its
  statement and not used, and so is a literal that cannot be filled (a
  field other than `id`, which stops Ren'Py too).
- **The identifier** is the one kinetic-extract computes for
  translations (Translations, below, "Dialogue blocks"), from the same
  scripts: the line's own, then its alternate (a line under a label
  starting with `_`), the first whose file exists winning. A line of a
  compiled-only script has none, and gets no file (counted).
- **The file** is found as `renpy.loadable(fn, directory="audio")`
  finds it: the name under game/, then under game/audio/, loose files
  before archive members. `config.voice_filename_format` is not applied
  to it, as in Ren'Py. Found, it becomes the item's `audio.voice` track,
  read and shipped exactly as a `voice` statement's file (Reading Ren'Py
  audio and Shipping the sound, above): the same track id rule, the
  same plain audio rule into `media/` with its script, the ledger's
  `audioTracks` and `media`, so `kinetic media rebuild` makes it again.
  A line whose file is missing gets no voice.
- **An explicit `voice` statement wins**, even when its file is
  missing, as Ren'Py's does: one since the last line in the walk, or one
  in the statements Ren'Py groups with the line (a `voice` the converter
  cannot read, a variable say, included). `play voice` on the line wins
  too. `voice sustain` names no file, so a line after it takes its own
  auto-voice file, the `voice sustain` still reported as before (its
  code is part of that line's identifier). A menu's say caption takes
  its file as a line does: it plays where the CLI lays the caption out
  as a line (Reading Ren'Py audio, "Menus"), and is otherwise the
  decision's prompt, counted nowhere. An `extend` line's own file is
  not used: the extension joins the item before it, which keeps its
  voice.
- **Per language.** Ren'Py's loader tries `tl/<language>/<name>` before
  `<name>` (for the name, then under audio/), so a file there is that
  language's recording of the line, also for a line whose base file is
  missing. Each such file for an item the language file gives text is
  shipped through the same asset pass into `media/` and written to the
  language file's `voice` table (`voice.tracks` and `voice.items`,
  docs/content-format.md, "Spoken lines per language"), its track id
  from the file's base name. A line it does not replace plays the base
  file under the translation, as the language file's
  `keepOriginalVoice`, written when the manifest has voice lines, says.
  A recording of a line the language file gives no text is not used and
  counted (the item shows the base text and its voice). The summary's
  replacement-files line counts the recordings as `voice lines
  shipped`, no longer among the sounds not shipped. The language is the
  language file's: a tl/ folder name maps to its tag as Translations,
  below, says, and `--no-translations` leaves the languages out.

The summary counts matched and missing lines per language:

```text
auto-voice: "voice/{id}.ogg" (game/options.rpy:1): 4 of 5 lines matched, 1 missing; lines with a voice statement of their own 1
  de: 5 of 5 lines matched (2 own recordings), 0 missing, own recordings of untranslated lines 1
  missing: voice/start_0b1c2d3e.ogg (line-004)
```

`lines` are the shown lines with no voice statement of their own and an
identifier; `not shipped` (a file that is silent or does not decode)
and `lines with no identifier` join when there are any. With
`--no-auto-voice` the line reads `off (--no-auto-voice)`; for a pattern
not used, `not used`, the reason being in the reported statements.

The build ledger's `autoVoice` (absent for a game that sets no pattern):
`pattern` (null for one not literal), `source` and `statement`, `used`
(true, `off`, `notLiteral` or `notFilled`) and, when used, `base`
(`lines`, `matched`, `missing`, `notShipped`, `explicit`,
`noIdentifier`, `missingExamples`: the first five missing files with
their items) and `languages`, per language file (`lines`, `matched`,
`own`, `missing`, `notShipped`, `untranslated`, `missingExamples`, and
`tracks`: each own recording's track id with its source `asset`, the
audio `decision` and the shipped `file`). `kinetic report` prints the
counts (CREATE.md, "Checking a conversion: kinetic report").

fixtures/renpy_demo sets `define config.auto_voice = "voice/{id}.ogg"`
for its next day: three lines there have a file under `game/voice/`
(Opus in Ogg, copied into WebM), German has its own recording of the
first under `game/tl/de/voice/`, and Viktor's line keeps its own
`voice` statement (`3 of 87 lines matched`).

## Decoder hooks

Some games wrap or obfuscate their media. Kinetic carves a plain wrapper
(a PNG/JPEG signature within the first 64 bytes, after which the bytes
must decode as a whole image), but it does not ship game-specific
decoders. A game's conversion package provides one as a Python function
and passes it with `--decoder MODULE:FUNC` (docs/plan.md Phase 25):

```sh
.venv/bin/kinetic-extract <game> <out> --decoder ./my_game/unwrap.py:decode
```

- MODULE is an importable module name (`my_package.unwrap`) or a path to
  a `.py` file; FUNC follows the last `:`. A module that cannot be
  imported, or no such function, is a usage error (exit 2) before any
  work.
- `FUNC(data: bytes, source: dict) -> bytes | None` is called once per
  media source the asset pass reads (images, videos and audio), loose
  file or `.rpa` member, with the source's COMPLETE bytes (a wrapper's
  layout may depend on the file length), before format detection and
  carving.
  `source` is a copy of the ledger source ref: `{"path":
  "game/images/a.png"}` or `{"archive": "game/images.rpa", "member":
  "images/a.png"}`.
- Return `None` for data that is not yours (unchanged), or the decoded
  bytes. Returning anything else stops the run.
- Data you recognise but cannot decode (malformed, truncated): raise.
  The run stops with exit 1 and `kinetic-extract: decoder hook
  MODULE:FUNC failed on <source>: <ErrorType>: <message>`, before the
  manifest and ledger are written. A recognised source is never silently
  skipped.
- `--decoder` repeats; the hooks chain in the order given, each getting
  the previous one's output, so one hook can unwrap what another exposed
  and hooks for unrelated wrappers coexist by returning `None`.
- A decoded video's `durationSeconds` is probed from the decoded bytes.
- The hook runs in-process with the converter's trust: use only code you
  have read. The ledger records it (Build ledger: the `decode` step and
  `decoders`); give MODULE as a module name or a path relative to where
  you run if ledgers from different machines should match byte for
  byte. A module name resolves through `PYTHONPATH`, e.g.
  `PYTHONPATH=~/games/rainy-kinetic ... --decoder rainy_unwrap:decode`,
  which records `rainy_unwrap:decode` on every machine.
- `hookSha256` hashes only the file that defines MODULE, not modules it
  imports: keep a hook in one self-contained file so the hash covers
  all of its code.

CREATE.md ("A game that wraps its media: decoder hooks") walks through
writing, packaging and passing a hook. Its EXTRA example, like the
repo's test hook (`converter/tests/extra_hook.py`, applied to synthetic
files only), is illustrative: it is not a correct decoder for any game,
the converted corpus game it was modelled on included (its episodes 4-5
use an activation-dependent offset), and that game's real hook lives in
its own conversion package.

## kinetic-media ship

A game-specific helper that builds the story itself can hand all media
work to Kinetic without a story parse (docs/plan.md Phase 25; a worked
example is in CREATE.md, "Writing your own converter: kinetic media
ship"):

```sh
.venv/bin/kinetic-media ship <game_root> <out> --list requests.json \
    [--decoder MODULE:FUNC ...] [--jobs N] [--video-jobs N]
```

Each request goes through the same asset pass as kinetic-extract: the
decoder hooks, the Image, Video and Audio policies, posters, and
content-addressed placement under `<out>/media/`. The same sources give
the same paths and `media` entries as kinetic-extract. The pinned tools'
self-test runs first, as for kinetic-extract.

The list is one JSON array. Source paths are relative to `<game_root>`,
in POSIX form, and may not be absolute or contain `..`:

```json
[
  {"source": {"path": "game/images/a.png"}, "kind": "image", "id": "q1-a"},
  {"source": {"archive": "game/images.rpa", "member": "bg/room.jpg"},
   "kind": "image"},
  {"source": {"path": "scenes/intro.webm"}, "kind": "video",
   "startSeconds": 2.5},
  {"source": {"path": "game/audio/rain.ogg"}, "kind": "audio",
   "loops": true, "id": "rain"},
  {"source": {"path": "game/audio/knock.mp3"}, "kind": "audio",
   "id": "knock"},
  {"source": {"path": "scenes/intro.webm"}, "kind": "audio",
   "loops": true, "id": "intro-sound"}
]
```

- `source`: `{"path"}` for a loose file, or `{"archive", "member"}` for
  an `.rpa` member (the archive path, and the member key exactly as the
  archive stores it).
- `kind`: `"image"`, `"video"` or `"audio"`. An `audio` request of a
  video ships its sound (Audio policy, above).
- `startSeconds` (videos only, a number >= 0): the poster is the frame
  at that time. The default is 0.
- `lastFrame` (videos only, `true` or `false`, default `false`): the
  file's last frame ships too, as the result's `lastFrame`, the still a
  video item that holds its last frame (`holdLastFrame`) names
  (docs/content-format.md, "Text items").
- `endSeconds` (only with `"lastFrame": true`, a number greater than
  `startSeconds`): the item's range ends there, so the `lastFrame` is
  the frame before it rather than the file's last (docs/plan.md Phase
  60 item 9n6; `kinetic-media posters --fix` asks for it).
- `loops` (audio only, `true` or `false`, default `false`): the track
  loops, as music, ambience or a video's sound do, so it ships in a
  loop-safe format (Audio policy, above). Leave it out for one-shots
  and voice lines.
- `language` (images only, a language tag in canonical casing such as
  `"de"` or `"pt-BR"`): the picture is that language's own, a
  replacement for a language file's `files` (docs/content-format.md,
  "Per-language pictures"; docs/plan.md Phase 61 item 6). It ships under
  `<out>/lang/<tag>/media/` instead of `<out>/media/`, its result's
  `file` and its `media` entry keyed by that path, so `rebuild` makes
  it again. The same picture asked for the base and a language, or two
  languages, is made once and placed in each folder.
- `trim` (images only, `true` or `false`, default `false`): the
  picture is a choice row's (docs/content-format.md, "Branches"), so it
  ships cropped to the box of its pixels with any opacity, as
  kinetic-extract crops a screen choice's button pictures (Choices
  made on a screen, above): a `trim` step leads its steps, and the
  result's `trim` says what was found (`trimmed`, with the box in
  `trimBox`; `no transparent margin`; `fully transparent`; or `not
  trimmed: ...`). Only a `trimmed` picture differs from the untrimmed
  request's.
- `id` (optional, a non-empty string): the helper's own key. It must be
  unique within one list.

A malformed list is refused before any work. The run exits 2 and
names each bad entry by its position, e.g. `request 2: kind must be
"image", "video" or "audio", got 'sound'`.

`<out>/media-ledger.json` holds `generatedBy`, then `mediaTools`,
`decoders` and `media` exactly as in the build ledger (Build ledger,
above), then `requests`. Each request is echoed as given, with paths
normalized, and paired with its result:

```json
{"request": {"kind": "video", "source": {"path": "scenes/intro.webm"},
             "startSeconds": 2.5},
 "result": {"codec": "vp9", "decision": "copy", "durationSeconds": 12.0,
            "file": "media/3f/3f…e1.webm", "height": 720,
            "notes": [], "poster": "media/9a/9a…07.jxl",
            "sniffedFormat": "webm", "width": 1280}}
```

An audio request's result, for a looping Ogg Vorbis file:

```json
{"request": {"id": "rain", "kind": "audio", "loops": true,
             "source": {"path": "game/audio/rain.ogg"}},
 "result": {"codec": "vorbis", "decision": "remux",
            "durationSeconds": 30.002, "file": "media/5c/5c...a2.webm",
            "notes": ["vorbis in ogg is not kept: copied into webm"],
            "sniffedFormat": "ogg"}}
```

- `file`, plus `poster` and `durationSeconds` for a video (and
  `lastFrame` for a `lastFrame` request): the values for the manifest
  item. An audio request's `file` and
  `durationSeconds` (decoded, Audio policy above) are the values for
  its track; its script is `<file>.js`, beside it.
- `width`/`height`: the display size, read from the shipped image or
  from the poster frame; an audio result has none.
- `decision`, `sniffedFormat`, `codec`, `notes` and `warning`: as in a
  build-ledger item entry.
- A request with no `file` shipped nothing. Its `decision` is
  `missing-source` (no such file, `archive not found`, `member not in
  archive`), `skipped` (not a usable image, video or audio file, audio
  that does not decode, or a failed poster), or, for an `audio`
  request, `silent` or `no audio`; its notes say why. The helper drops
  that item or track.

Exit codes:

- 0: every request ran. Skipped requests do not fail the run; the
  summary line `requests: N; shipped: M; skipped: K` lists each one
  with its reason. Audio requests that were `silent` or `no audio` are
  added as `; no sound: S` and listed too.
- 1: a decoder hook raised (the ledger is not written), or the folder's
  existing ledger cannot be merged into.
- 2: a bad list or game root, or media tools that are not ready.

Shipping into a folder that already has a `media-ledger.json` merges
into it, so a helper can ship once per episode into one folder:

- Its `media` entries are kept. An output made again by its own source
  changes nothing; one made by a new source adds that source under
  `alsoFrom`.
- A request with an `id` replaces the earlier request with that `id`,
  in place. A request without one replaces an identical earlier request.
  Any other request is appended. Shipping the same list twice therefore
  changes nothing, and shipping list A and then list B gives the same
  folder as shipping A followed by B in one list.
- `decoders` gains any hook not already listed.
- A ledger made with different `mediaTools` is refused (exit 1): one
  folder's media must rebuild with one tool set, so ship into a new
  folder. That includes the platform, so one ledger's outputs are
  always made on one platform (a ledger without `platform` counts as
  `macos-arm64`).
- An output its ledger already records for the same source, made by
  the same steps with the same tools, and still in `media/` with its
  sha256, is reused as it stands: a transcode or remux is not run
  again, with or without the reuse cache. A poster made by the same
  frame recipe is reused with whichever image step it took.
- Files are never deleted unless asked. An output that only a replaced
  request used stays in `media/`. Poster files no request (nor a
  `manifest.json` or `build-ledger.json` in the folder) names any more
  are counted in the summary (`unreferenced posters: N kept`);
  `--delete-unreferenced-posters` deletes them and drops their ledger
  entries (`unreferenced posters: N deleted`), after the new ledger is
  written. Only `poster` entries are ever deleted, never one still
  named.

### Parallel workers

`ship` and `rebuild` take two limits:

- `--jobs N`: run up to N encodes at once (default: one per core,
  `os.cpu_count()`). `--jobs 1` runs everything in order on one
  thread, as before.
- `--video-jobs N`: of those, at most N transcodes or remuxes, video
  or audio, and audio extracts (default: a quarter of `--jobs`, at
  least 1). A waiting transcode takes the next free slot before any
  waiting still image, so long transcodes start early instead of last.

The folder is the same whatever the limits: the same files, the same
bytes, and a byte-identical `media-ledger.json`. How `ship` keeps it
so (`converter/kinetic_extract/workers.py`, `assets._plan_ahead`):

- First one coordinator walks the requests in order. It reads and
  hashes each source, runs the decoder hooks, sniffs images and probes
  videos and audio (each file once), and queues every encode the
  requests need: an image decision, a poster, a transcode or a remux.
  An audio source's task is its whole slow part: a video's loudness
  check, the copy or re-encode, and the decode for the duration. Each
  is keyed by what it encodes (the input's sha256, plus `startSeconds`
  for a poster), so an encode many requests share is queued once. An output
  the folder's ledger already records is not queued.
- Worker threads run the queue. libjxl, zlib and ffmpeg release
  Python's lock, so threads run truly in parallel and no frame is
  copied between processes. Each encode is still single-threaded
  (`numthreads=1`, `-threads 1`); the speed comes from running several
  at once. A finished output waits in a scratch file, not in memory.
- The coordinator then places the requests one by one, in request
  order, with the same code as `--jobs 1`. It takes each result as it
  is needed, so ledger entries, `alsoFrom` order and notes cannot
  depend on which worker finished first.
- Every output is written to the scratch folder (inside `<out>`, on
  the same disk) and renamed into `media/`. The ledger is written once,
  at the end, to a temporary file that is then renamed. A crash or
  kill therefore never leaves a half-written output or ledger. The
  folder's earlier ledger stays as it was, and any outputs already in
  `media/` are whole.

`rebuild` checks each ledger entry on a worker. Failures are still
listed in ledger order.

Progress goes to stderr at most every 10 seconds, plus a last line:

```text
progress: 5120/87000 (5.9%), 41m10s elapsed, ~10h58m left
```

It counts requests (for `rebuild`, ledger entries) in ledger order, not
distinct outputs, since several requests can share one output file.
The estimate assumes the remaining requests take as long as the
finished ones did.

Measured on an 8-core M2 (4 performance + 4 efficiency cores, 16 GB),
cold (`KINETIC_MEDIA_CACHE=off`), with the pinned tools, on 132
requests for 120 synthetic 1920x1080 six-second videos (124 distinct
posters, all shipped as JPEG XL); see the table below.

Posters only: 132 requests, 124 distinct posters.

| `--jobs` | Wall time | Peak memory | Same folder as before |
| --- | --- | --- | --- |
| before this change (serial) | 1649 s | 0.22 GB | (reference) |
| 1 | 1648 s | 0.20 GB | yes |
| 2 | 828 s | 0.39 GB | yes |
| 4 | 477 s | 0.68 GB | yes |
| 6 | 382 s | 0.84 GB | yes |
| 8 (default) | 357 s | 1.07 GB | yes |

Mixed: 27 requests, 9 needing a transcode (MPEG-4 Part 2) and 18
copied, 25 posters.

| `--jobs` / `--video-jobs` | Wall time | Peak memory | Same folder |
| --- | --- | --- | --- |
| before this change (serial) | 365 s | 0.16 GB | (reference) |
| 1 / 1 | 360 s | 0.15 GB | yes |
| 2 / 1 | 188 s | 0.28 GB | yes |
| 4 / 1 | 111 s | 0.43 GB | yes |
| 8 / 2 (default) | 88 s | 0.86 GB | yes |
| 8 / 4 | 86 s | 0.78 GB | yes |
| 8 / 8 | 86 s | 0.81 GB | yes |

`rebuild` of the mixed folder: 242 s with `--jobs 1` and 62 s with 8,
with the same report.

Another single-threaded conversion was using one core throughout these
runs. Going from 4 to 8 jobs adds the four efficiency cores, which
encode about half as fast. The pinned transcode recipe is
single-threaded (`-threads 1`), so `--video-jobs` hardly changes the
total.

Each JPEG XL encode of a 1080p frame takes about 10 s on a
performance core and about 0.12 GB of memory. The defaults are one job
per core, which is the fastest measured: 8 jobs used about 1.1 GB here.
On a machine short of memory, lower `--jobs`.

A run killed partway writes no ledger, so a restart reuses only what
the reuse cache (Reuse cache, below) holds. With the cache on (the
default), a restart re-reads and hashes every source but encodes
nothing it finished before. With `KINETIC_MEDIA_CACHE=off`, it encodes
everything again.

### Regenerating the posters of an existing shipment

A shipment made before lossless posters has JPEG posters. Ship the same
request list into the same folder again, with the same pinned tools:

```sh
.venv/bin/kinetic-media ship <game_root> <out> --list requests.json \
    [--decoder MODULE:FUNC ...]
.venv/bin/kinetic-media rebuild <game_root> <out> [--decoder ...]
```

Each video is reused from the ledger (copied ones re-hashed, transcodes
and remuxes not run), each poster is made with the lossless recipe, and
each request's `result.poster` (and `width`/`height`) now names the new
file. Rebuild the helper's manifest from the new results. The old JPEGs
stay, counted as unreferenced, and still rebuild; once the manifest
uses the new posters, run the same ship again with
`--delete-unreferenced-posters` to remove them (nothing is encoded the
second time). Requests left out of the list keep their JPEG posters.

Ship every episode from the same `<game_root>`, the folder holding all of
them, with sources naming the episode folder
(`{"path": "Ep2/game/images/a.png"}`) and ids unique across episodes
(`ep2-room`). The merged ledger then names every source against that
one root, and `kinetic-media rebuild <that folder> <out>` checks them
all. Shipping each episode from its own root instead gives a ledger whose
sources rebuild only against that root: rebuild reports the other
episodes' sources missing or mismatched.

## kinetic-media rebuild

Makes a folder's media again from its ledger and the original game
files, and checks every hash (docs/plan.md Phase 25):

```sh
.venv/bin/kinetic-media rebuild <game_root> [<game_root> ...] <folder> \
    [--decoder MODULE:FUNC ...] [--out DIR] [--jobs N] [--video-jobs N]
```

`--jobs` and `--video-jobs` work as for ship (Parallel workers, above).

- `<folder>` holds `build-ledger.json` (kinetic-extract),
  `media-ledger.json` (kinetic-media ship), or both. With both, both
  `media` sections are rebuilt, and together they must account for the
  folder's `media/` and each language's `lang/<tag>/media/` (its own
  pictures; a language's recorded lines, `lang/<tag>/lines/`, are not
  checked).
- `<game_root>` is the original game. A build ledger's `game/...`
  sources resolve against the project as kinetic-extract takes it (the
  project dir, `game/` itself, or a macOS `.app`). A generated source
  (a still of one colour, docs/plan.md Phase 60 items 9n2 and 9n3)
  needs no game file: its `solid` step makes it again. A media ledger's
  sources resolve against `<game_root>` as given, the same root the
  ship ran with.
- Several game roots: for a game kinetic-extract made from several
  projects, give each project, in the same order; a source with
  `"project": N` resolves against the Nth (a missing one fails, naming
  the project). A source without `project` uses the first, as does a
  media ledger (ship each episode from their common parent folder).
- `--decoder`: the hooks the conversion ran, in the same order. A hook
  matches a ledger hook by function name and code sha256. The module
  path may be spelled differently, for example after the hook package
  moved; its code may not change.
- `--out DIR`: also write the rebuilt `media/` tree into `DIR`. Only
  the ledger is needed, so this reproduces a game's media from the
  original files. A file already present in `DIR` is verified and left
  untouched (Output layout, above); one whose bytes do not match its
  name is a `FAIL <output path>: <path>: existing file's sha256 is …`
  line, never overwritten. To repair a folder's altered file, rebuild
  into a new `DIR` and copy its `media/` over. Without `--out` the rebuild only
  verifies: outputs go to a temporary dir that is deleted afterwards,
  and the folder is not written.

The pinned tools' self-test runs first. A ledger made on another
platform is refused before anything runs (exit 3), one line per
ledger: `build-ledger.json: made on windows-x86_64; rebuild there to
verify (this machine is macos-arm64)`. Some recipes give other bytes on
another CPU (`selftest.cpuDependent` in `converter/media-tools.json`:
the AAC and Opus encodes, the poster frame and its JPEG, the H.264
transcodes), and the ffmpeg binaries differ per platform anyway, so
this applies to every output of the folder, not only those recipes. A
ledger without `mediaTools.platform`, from before ledgers recorded it,
counts as made on `macos-arm64`, the only platform pinned then. The
ledger's `mediaTools` must
equal this run's tools exactly, or the rebuild refuses (exit 2) and
names each difference (`mediaTools Pillow: ledger "13.0.0", now
"13.1.0"`). `mediaTools` includes the ffmpeg and ffprobe binaries'
sha256, which differ per platform, so a folder rebuilds on the OS and
architecture that made it, with a Kinetic checkout whose pins match
(the commit that made it is the safe choice). With the same pinned tools every output must come out
byte-identical, so there is no tolerance for drift. The rebuild never
reads the reuse cache (below): it runs every step again, because
verifying means encoding.

For each `media` entry, and separately for each of its `alsoFrom`
sources:

1. Find the source under the game root and check its `sha256` and
   `bytes`.
2. Run its recorded `steps` in order through `assets.run_steps`. This
   is the same step code the converter makes its outputs with: each
   candidate is made by running the step dict that is then recorded,
   so recipe and code cannot drift. Audio entries run their
   `preserve`, `remux`, `transcode` or `extract` step like any other,
   each written at its muxer's extension. The decoder hooks run first,
   as in the asset pass, and the `decode` steps they make must equal
   the recorded ones.
3. Check the output's sha256 against the entry's.
4. For an entry with a `script`, make the script again from the rebuilt
   file and its path, and check its sha256 and size against the
   entry's `script`. `--out` writes it beside the file.

The folder's `media/` is then checked against all entries, an audio
entry's script included. It is
always checked without `--out`, and with `--out` only when the folder
has a `media/`.

Every failure is one line, `FAIL <output path>: <problem>`; an
`alsoFrom` source reads `<output path> (also from <source>)`:

| Problem | Meaning |
| --- | --- |
| `missing source game/a.png` | no such file; for an archive member, `(archive not found)` or `(member not in archive)` is added |
| `source hash mismatch for …: expected …, got …` | the original file changed |
| `decoder hook missing: MODULE:FUNC` | no `--decoder` with that function and code |
| `decoder hook mismatch: FUNC (given …, ledger …)` | a hook of that name was given with other code |
| `decode steps differ from the ledger …` | the given hooks change the source differently |
| `unsupported step 'NAME'` | a step (or a `jxl` mode, or a `convert` format) this converter cannot run |
| `step NAME failed: …` | ffmpeg, Pillow or libjxl failed |
| `output mismatch: expected <sha256>, got <sha256>` | the rebuilt bytes differ |
| `script mismatch: expected …, got …` | on `<output path>.js`: the script made from the rebuilt file is not the entry's `script` |
| `not in the ledger` | a file in the folder's `media/` that no entry lists |
| `absent from the folder` | an entry whose file is missing from `media/` |
| `folder file differs from the ledger: …` | the folder's file is not the entry's bytes |

Hook problems against the ledger's `decoders` list are also reported
under `decoders:`. A given hook that no ledger lists counts too.

The summary reads `build-ledger.json: 8 outputs from 8 sources: 8
matched, 0 failed`, then `rebuild OK`, or `rebuild FAILED: N
problem(s)`.

Exit codes:

- 0: everything matched.
- 1: anything missing, unsupported or mismatched, each named.
- 2: the rebuild cannot start: no ledger in the folder, a ledger with
  no `media` section, other media tools, a bad game root, or tools that
  are not ready.
- 3: a ledger was made on another platform: rebuild on the platform
  each `made on <platform>` line names.

## kinetic-media posters

Checks that every video item's poster is the frame at the item's
`startSeconds`, as docs/content-format.md ("Video playback ranges")
requires, and that every video that holds its last frame
(`holdLastFrame`) has the last frame of its range as its `lastFrame`
(Text items there), and with `--fix` ships the stills that are not
(docs/plan.md Phases 44 and 45, Phase 60 item 9n6). A video item's
`layers` change nothing here: its poster and `lastFrame` are the
video's own frames, which the player draws the layers over:

```sh
.venv/bin/kinetic-media posters <game_root> <folder> [--manifest FILE] \
    [--ledger FILE] [--items FILE] [--first-frame FILE ...] \
    [--first-frame-all] [--decoder MODULE:FUNC ...] \
    [--fix --remap FILE [--last-frame-remap FILE]] [--out FILE] \
    [--jobs N] [--video-jobs N]
```

- `<game_root>`: the root the folder's media was shipped from. Ledger
  source paths are relative to it (for a kinetic-extract folder, the
  project folder holding `game/`).
- `<folder>`: the Kinetic folder holding `media/` and its ledgers.
- `--manifest FILE`: the manifest to check (default
  `<folder>/manifest.json`), for example a staged draft kept elsewhere.
  Its `file` and `poster` paths are read from `<folder>`.
- `--ledger FILE`: check against that ledger alone. The default is the
  folder's `build-ledger.json` and/or `media-ledger.json`, read together
  as `rebuild` reads them.
- `--items FILE`: check, and fix, only the items it lists (Checking one
  shipment, below).
- `--decoder`: the hooks the media was shipped with, in the same order.
- `--jobs N`: up to N pixel comparisons at once. `--fix` ships with
  `--jobs` and `--video-jobs` (Parallel workers, above).

The pinned tools' self-test runs first. The ledgers are read once into
one lookup by media path: 10,000 items against a 174 MB ledger of
113,000 entries took about 1 s.

### The pass rule

Every `video` item is checked. Route items are spans of the one
`items` array (docs/content-format.md, "Branches"), so this covers every
route. An item without `startSeconds` starts at 0.

- By ledger: the poster passes when a ledger record that made it (its
  `media` entry or any `alsoFrom` source) has a `poster` step at the
  item's `startSeconds`, made from a source whose sha256 also made the
  item's video file. Both poster recipes, lossless and the older JPEG,
  record `startSeconds`. Starts are compared as the recipe uses them, to
  six decimals. A recorded other start or other source fails. An item
  that passes this way is not decoded.
- By pixels, when the ledger cannot say: the poster or the video has no
  ledger entry, or the poster's steps record no `startSeconds` (a
  hand-made or edited ledger; a missing start is not read as 0). The
  poster and the frame at `startSeconds` are decoded with the pinned
  tools and compared as 8-bit RGB. The frame comes from the video's
  original source when a ledger record names it and it is still under
  `<game_root>` with the recorded sha256 (after the decoder hooks), else
  from the folder's video file. A frame one column or row bigger (a
  transcode pads an odd size) is cropped to the poster. The poster
  passes when the mean absolute difference per channel (0-255) is at
  most 3.0.

The limit (`POSTER_TOLERANCE`, `converter/kinetic_extract/posters.py`)
comes from measurements with the pinned tools on five 1080p VP9 videos
from two corpus games, a 1080p VP8 video, and synthetic test patterns
and gradients (2026-11-09):

| Comparison | 1080p game video | Synthetic 640x360 |
| --- | --- | --- |
| a correct older JPEG q90 poster against the exact frame | 0.02-1.36 | up to 2.04 |
| the frame of the folder's H.264 transcode against the source's | 0.04-1.23 | up to 0.96 |
| a correct JPEG q90 poster against the transcode's frame | up to 1.51 | up to 2.31 |
| frame 0 against the frame at a later start | 0.75-108 | 5.5-150 |

3.0 passes every correct case at 640x360 and up. Of the 19 real later
starts measured, 15 differ from frame 0 by more than 3; the other four
are a near-static logo fade (0.75) and slow loops of one moving figure
(2.53-2.74). Tiny, sharp test patterns (96x54, 160x90) push a correct
JPEG q90 poster to 3-9; such a poster fails, and `--fix` only ships a
lossless one in its place.

### Held videos' last frames

A video item with `holdLastFrame: true` has its `lastFrame` checked
too, after its poster, by the same two rules:

- By ledger: it passes when a ledger record that made the still has a
  `lastFrame` step (Build ledger, above) at the item's end, made from a
  source whose sha256 also made the item's video file. The end is the
  item's `endSeconds`, compared to six decimals, or the file's end (the
  step's null `endSeconds`) when the item has none. An end within
  1e-6 s of the item's `durationSeconds` counts as the file's end, so a
  null recorded end matches an item ending at its duration, and a
  recorded end at the duration matches an item with no `endSeconds`
  (`END_AT_DURATION_SECONDS`; a frame's length would need the video
  probed). A recorded other end or other source fails.
- By pixels, when the ledger cannot say (no entry for the still or the
  video, or no `lastFrame` step that records `endSeconds`, as for a
  still the ledger holds as a poster): the still and the range's last
  frame are compared as a poster and its frame are, within the same
  3.0. The frame is decoded as the ship step takes it: the frame
  before `endSeconds` (the file's last frame without one), from a
  second before that end (`endSeconds`, else the item's
  `durationSeconds`), and from the file's start when that window holds
  no frame.

`--first-frame` and `--first-frame-all` skip posters only: a last frame
is always checked.

### Report and exit codes

One line per failing item, then a summary:

```text
FAIL ep2-17: file media/3f/3f…e1.webm, startSeconds 2.5, poster startSeconds 0.0, difference 31.42 (ledger: poster made at another start), start luma 48.3, poster luma 52.0
FAIL ep2-30: file media/8a/8a…07.webm, startSeconds 0, poster startSeconds 3.0, difference 71.06 (ledger: poster made at another start), start luma 0.0, poster luma 71.1, dark start
posters: 144 video items: 144 checked, 10 passed (10 by ledger, 0 by pixels), 134 failed, 0 skipped (first frame)
```

A `FAIL` line gives the item's id, `file` and `startSeconds`, the
poster's recorded `startSeconds` (`none` when the ledger records none),
the pixel difference (`unknown` when the poster or the frame cannot be
decoded), why, and the two frames' luma:

- why: `ledger: poster made at another start` or `ledger: poster made
  from another source`; or `pixels: poster not in the ledger`,
  `pixels: video not in the ledger` or `pixels: the ledger records no
  poster startSeconds`, followed by `above 3.0` or what could not be
  decoded.
- `start luma` and `poster luma`: the mean Rec. 601 luma (0.299 R +
  0.587 G + 0.114 B, 0-255) of the frame at the item's start and of the
  poster, from the frames the pixel difference decoded (no extra
  decoding). With no difference, both are `unknown`.
- `dark start`, when the start frame's luma is below 6.0.

A dark start next to a brighter poster suggests the poster was moved
past a black or fade-in lead-in on purpose. The check still fails it:
docs/content-format.md makes the poster the frame at the item's start,
black or not.

The threshold (`DARK_START_LUMA`, `converter/kinetic_extract/posters.py`)
was measured with the pinned tools on synthetic fade-in clips and on
452 videos from two corpus games (2026-11-09):

| Frame | Mean luma |
| --- | --- |
| frame 0 of a fade-in from black (three synthetic clips, one game cutscene) | 0.0 |
| a game video's near-black first 0.25 s (26 after it) | 1.7 |
| one frame into a synthetic 1.5-2 s fade at 24 fps (two frames in) | 1.5-2.4 (2.9-5.2) |
| a game's credits video | 9.9-11.9 |
| 73 game videos named as night scenes | 10.8 at the darkest, median 36 |
| every other game frame measured (first 1-3 s) | 13.1 and up, medians 64 and 90 |

6.0 sits in the gap between the brightest near-black start (2.4) and
the darkest real picture (9.9).

A failing last frame is its own line, `FAIL <id> lastFrame:`, after
the item's poster line if that fails too:

```text
FAIL ep2-40 lastFrame: file media/3f/3f…e1.webm, endSeconds 2.0, lastFrame media/7c/7c…0a.jxl, lastFrame endSeconds file end, difference 12.80 (ledger: last frame made at another end), end luma 40.2, lastFrame luma 44.9
```

It gives the item's `file` and `endSeconds` (`file end` without one),
its `lastFrame`, the ends the ledger records for that still (`file end`
for a null one, `none` when it records none), the difference, why
(`ledger: last frame made at another end`, `ledger: last frame made
from another source`, `pixels: lastFrame not in the ledger`, `pixels:
video not in the ledger` or `pixels: the ledger records no lastFrame
endSeconds`, then `above 3.0` or what could not be decoded) and the
mean luma of the range's last frame and of the still. When the
manifest holds a held video, a second summary line counts them (with
`--items`, `last frames: 1 of 4 held video items selected: ...`):

```text
last frames: 4 held video items: 4 checked, 2 passed (1 by ledger, 1 by pixels), 2 failed
```

`checked` counts the items not skipped; it is `passed` plus `failed`.

Exit codes:

- 0: nothing fails.
- 1: anything fails (with `--fix`: anything is not fixable).
- 2: it cannot start: no manifest or ledger, a bad game root, media
  tools not ready, or bad arguments (`--fix` without `--remap`,
  `--remap`, `--last-frame-remap` or `--out` without `--fix`, `--fix` with a `--ledger` other
  than `<folder>/media-ledger.json`, an `--items` file that cannot be
  read or parsed, or one listing an id that is no manifest item).

The check writes nothing: not the folder, a ledger or the reuse cache.
Frames are decoded in a temporary directory that is deleted afterwards.

### First-frame posters

docs/content-format.md lets a folder that cannot decode to seek keep
the file's first frame as the poster. `--first-frame FILE` (repeatable,
a manifest video `file` value) skips that file's items, and
`--first-frame-all` skips every video item. Skipped items count under
`skipped` and are never reported or fixed. The ledger format does not
change.

### Checking one shipment: --items

`--items FILE` limits the check, and `--fix`, to the items it lists,
for a delivery gate that checks only the shipment being delivered. The
file is either:

- a JSON array of item id strings, when its first non-blank character
  is `[` (anything else in a file that starts that way, such as a
  number in the array or a JSON syntax error, exits 2); or
- one id per line: each line is stripped, and blank lines and lines
  starting with `#` are ignored.

```text
# shipment 3
ep3-001
ep3-002
```

Rules:

- An id that is no manifest item's id exits 2 and is named (the first
  10, then how many more), so a typo cannot gate nothing. Branch and
  route ids are not item ids.
- The id of an item that is not a video is ignored, so the file can be
  a shipment's full item list.
- `--first-frame` and `--first-frame-all` still apply to the selected
  items.
- Items not listed are not checked, decoded, reported or fixed, and
  never reach the remap or `--out`.
- Selecting no video item is not an error: the run exits 0.

The summary then says how many video items were selected out of the
manifest's:

```text
posters: 12 of 1504 video items selected: 12 checked, 12 passed (12 by ledger, 0 by pixels), 0 failed, 0 skipped (first frame)
```

`--fix --items FILE` is idempotent like the unrestricted fix.

### Fixing: --fix

`--fix` needs `--remap FILE`. It:

1. Groups the failing items by (video source sha256, `startSeconds`)
   and makes one ship request per pair from the ledger's source ref for
   the video: `{"source": {...}, "kind": "video", "startSeconds": S}`,
   with no `id`, and no `startSeconds` when it is 0.
2. Ships them into `<folder>` through the code `kinetic-media ship`
   runs: the same recipe, tools, reuse cache, merge into
   `<folder>/media-ledger.json`, `--decoder` hooks and limits. Each
   video is reused from the ledger, so only posters are made. Old
   posters stay in `media/` and in the ledger, as ship leaves them.
3. Writes `--remap FILE`, a JSON object of item id -> new poster (a
   manifest `poster` value) for every failing item it fixed, in
   manifest order. `--out FILE` gets the requests it shipped, in ship's
   `--list` format.

A failing last frame is fixed the same way, with its own request per
(video source sha256, `startSeconds`, end): `{"source": {...}, "kind":
"video", "lastFrame": true}`, with the item's `startSeconds` (unless 0)
and `endSeconds` (unless it has none). Its new path goes to
`--last-frame-remap FILE`, a JSON object of item id -> new `lastFrame`
in manifest order, so `--remap` keeps its shape, item id -> new poster,
and holds posters only: a caller that applies it as before still can.
Without `--last-frame-remap`, each failing last frame is `NOT FIXABLE
<id> lastFrame: --fix needs --last-frame-remap FILE ...`, nothing is
shipped for it, and the posters are still fixed.

It does not edit the manifest: set each remapped item's `poster` (and
`lastFrame`), then run the check again, which exits 0. A language's own
picture for a poster or last frame (a language file's `files`,
docs/content-format.md, "Per-language pictures") is drawn by hand and
never checked against the video; when the fix remaps a path such an
entry replaces, a line `note: lang/<tag>.json replaces '<old path>':
move its key to '<new path>'` says so, since the old path is no longer
the manifest's once the remap is applied (the validator reports a key
the manifest does not use). The run ends
`fix: N failing items, M requests shipped (one per video source and
startSeconds), K items remapped in FILE`; with failing last frames it
also says `L failing last frames` after the items, `and per held
video's range end` in the brackets and, with `--last-frame-remap`, `J
last frames remapped in FILE`.

A failing item it cannot fix is a `NOT FIXABLE <id>: <why>` line: the
ledger has no entry for its video (so names no source to ship), its
source is in project N of a several-project build, the ship skipped the
request (its notes say why), or the file at the source path under
`<game_root>` is not the one the ledger records. The other items are
still fixed and remapped, and the run exits 1.

The requests have no `id`, and ship replaces an identical earlier
request in place, so running `--fix` again on the same manifest finds
the same failures, encodes nothing and leaves the ledger, the media and
the remap byte-identical.

`--fix` ships into `<folder>/media-ledger.json`, so it refuses (exit 2)
a `--ledger` naming any other file; the check alone accepts any ledger.
On a kinetic-extract folder, which has only `build-ledger.json`, the
fix creates `media-ledger.json`. That new ledger does not hold the
folder's transcoded videos yet, so their first fix takes them from the
reuse cache or transcodes them again, to the same bytes.

### The validator's cheap check

`tools/validate_content.py <folder> --ledger FILE` applies the ledger
half of the pass rule without the game, the media tools or any
decoding: it reads the manifest and one ledger with a `media` object
(`build-ledger.json` or `media-ledger.json`) as JSON. It warns on a
video item whose poster's records name only other starts, or the
item's start made from another source, whatever the start. Where the
ledger cannot say (no entry for the poster or the video, or no poster
`startSeconds`) it warns only when the item starts after 0, since a
start-0 item may keep a hand-made first-frame poster. Each warning is a
`warning: ` line on stderr, such as `warning: manifest.json:
items[15].poster: startSeconds 1.0, poster startSeconds 0.0 (poster
made at another start)`, followed by a count. Warnings leave stdout's
problem lines alone, and the exit status too unless `--strict` is given
(exit 3). `kinetic-media posters`
settles what the warning cannot, by pixels, and fixes.

## Reuse cache

Encoding is the slow part of a conversion: lossless JPEG XL at effort 9
on one thread, ffmpeg transcodes, remuxes and posters. `kinetic-extract` and
`kinetic-media ship` keep what they encode in a reuse cache
(`converter/kinetic_extract/media_cache.py`, docs/plan.md Phase 25), so
a re-run, or a later episode shipped into the same folder, encodes
nothing already made from the same bytes, recipe and tools.

- Location: `.tmp/kinetic-media-cache/` at the repo root (gitignored),
  shared by every run from this checkout. `KINETIC_MEDIA_CACHE=DIR`
  puts it elsewhere; `KINETIC_MEDIA_CACHE=off` turns it off. Deleting
  the directory is always safe: the next run encodes again.
- What is remembered: one record per decision. For an image that is the
  whole choice: ext, decision, notes, ledger steps and output sha256,
  so the JPEG XL attempt and the "is it smaller?" comparison are both
  skipped. For a transcode, remux, audio extract or poster it is the
  output sha256. An audio file's decoded duration (keyed by the sha256
  of the file that ships) and a video sound's `volumedetect` maximum
  are remembered as values, so a warm run decodes no audio either.
  Output bytes are stored once by sha256 (`objects/<h[:2]>/<h>`); a
  kept original stores none. A failed transcode, remux, extract,
  poster or decode is not remembered.
- Key: the sha256 of the bytes entering the encode (after any decoder
  hook and carve), the recipe (every step dict and parameter the encode
  can use: PNG and JPEG convert params, JPEG XL effort, the transcode,
  remux, extract, poster, duration and loudness ffmpeg args, the
  poster's start time and PNG params), the run's whole `mediaTools`
  (tool versions and binary sha256s, extractor version), and a cache
  format number that is bumped when the choosing code changes. Any
  difference is a miss.
- Decoder hooks always run, and the ledger's `decode` steps come from
  this run's hooks. The key is the decoded bytes, not the hook's
  identity: a changed hook that decodes differently misses, and one
  that gives the same bytes rightly reuses the encode.
- Integrity: every stored output is hashed when read. A missing, corrupt
  or truncated object is a miss; the corrupt one is deleted and the
  fresh encode stores it again. A record that does not parse is a miss.
  Writes go to a temp file and `os.replace`, so overlapping runs never
  read half a file.
- A warm run gives the same folder as a cold one, byte for byte, ledger
  included (`converter/tests/test_media_cache.py`). It still reads,
  hashes, sniffs and probes every source, and runs the hooks.

Measured on macos-arm64 with the pinned tools (2026-11-02):

| Run | Cold | Warm |
| --- | --- | --- |
| `kinetic-extract fixtures/renpy_demo` | 0.81 s | 0.34 s |
| `kinetic-media ship`, 417-image sample (226 MB) | 300.2 s | 14.6 s |

Both warm folders were `diff -r` identical to the cold ones (the demo's
also to a `KINETIC_MEDIA_CACHE=off` run). The sample's cache held 107 MB
for a 175 MB output folder: only JPEG XL outputs are stored, kept
originals are not. What a warm run still spends is reading, hashing and
sniffing every source.

## Story ID, title and version

Every extraction writes the manifest's `storyId` and `title`
(docs/content-format.md, Manifest; docs/plan.md Phase 21). The `storyId`
comes from `config.save_directory`, else `config.name`, else the project
folder name, slugified; the `title` from `config.name`, else the folder
name with `_`/`-` runs read as spaces. The game's `version` (docs/plan.md
Phase 51) comes from `config.version` when that is a string literal
(plain or `_()`-wrapped, escaped quotes undone, trimmed, cut to 40
characters), such as the `define config.version = "1.0"` of Ren'Py's
`options.rpy` template; an expression, a variable, `None` or a blank
string gives no `version`, and there is no fallback. A slice still reads
all three from `options.rpy`. `--story-id ID`, `--title TEXT` and
`--game-version TEXT` override them (an ID that is not a valid
`storyId`, or a title or version that is blank or too long, is a usage
error), and the run summary prints all three with their sources
(`game version: (none)` when there is none). `--version` prints
Kinetic's own version, not the game's. Keep the `storyId` the same when you
re-extract an updated game, or readers' progress will not follow it.

## Colours and transitions

docs/plan.md Phase 57 item 4: the converter carries the speaker colours
and crossfades Ren'Py draws, into the manifest's `characters` and item
`transition` (docs/content-format.md, "Characters" and "Transitions").
The code is `converter/kinetic_extract/presentation.py`. Text tags
(`{i}`, `{b}`, `{w}` and the rest) stay in the text exactly as written,
neither stripped nor escaped (a speaker's name is the exception: Text
tags in a name, below); the player reads them
(docs/content-format.md, "Text tags"). Since 1.21.0 that includes the
tags that pace a line: `{w}`, `{w=N}`, `{p}` and `{nw}` show it in parts
and move it on, as in Ren'Py, with no item split, each language's text
carrying its own (fixtures/renpy_demo's `line-161`, `"Listen.{w} The
clock has stopped.{w=1.0} No, there it goes.{nw}"`, and its German
translation). The validator warns of one in a menu caption or a choice,
which shows whole.

Speaker colours come from a Character however the game makes it:
`define x = Character(...)` (with or without an init priority),
`$ x = Character(...)`, or `x = Character(...)` in an `init python`
block (and `$` lines in `init:` blocks), from `DynamicCharacter`,
`ADVCharacter` and `NVLCharacter` too, the call over one line or
several. The same statements give the speaker's display name
(docs/plan.md Phase 57 item 4c), and a Character with no name argument
takes its `kind=`'s name, through a chain of kinds, as Ren'Py does; a
later statement for the same variable replaces an earlier one. A
Character with no name says narration, never coloured (Say statements,
"A nameless speaker"). The colours:

- `color` and `who_color` give the name's colour, `nameColor`;
  `who_color` wins when both are given. `what_color` gives the lines'
  colour, `textColor`.
- Only a string literal is read, in the forms Ren'Py's `Color` reads:
  `#rgb`, `#rgba`, `#rrggbb` and `#rrggbbaa`, the `#` optional. It is
  written as `#rrggbb` in lowercase, short forms doubled and any alpha
  dropped. A colour that is an expression or a variable
  (`gui.accent_color`, `"#" + x`) or a string in no such form is left
  out, with a report line.
- `kind=other`, naming another Character define, inherits that define's
  colours, and the define's own colours replace them, as in Ren'Py. Any
  other `kind` (Ren'Py's `adv` or `nvl`, an expression) gives nothing.
- `characters` is keyed by the speaker as the items carry it (the
  display name, or the variable when the name is not a literal), and
  holds only speakers some item in the folder shows, and only those with
  a colour. When several defines give one name, the first defined that
  has a colour wins; a later one with other colours gets a report line,
  `speaker 'Ana' has other colours here than at game/script.rpy:3: the
  first define is kept`. Several projects: the first project's wins.

Text tags in a name (docs/plan.md Phase 66 item 8b): Ren'Py draws a
Character's name with its text tags, as it draws a line, but the player
draws `speaker` as written, its tags shown as text (and `kinetic
validate` warns of one). So the converter reads a name's tags after its
`[name]` fields are filled, and writes `speaker` as the name shows,
the tags out and `{{` one brace:

- A `{color=...}` that covers every character the name shows but its
  spaces (`Character("{color=#f88}Eve{/color}")`, or with `{b}` around
  it), the innermost of a nest, is the speaker's `nameColor`, read in
  the forms above (`#f88` gives `#ff8888`). It wins over the
  Character's `who_color` or `color`, as Ren'Py draws a text tag's
  colour over the style's; `what_color` still gives `textColor`. The
  ledger entry notes a `who_color` it replaced. A colour that covers
  part of the name (`"Eve {color=#f88}Jr{/color}"`) or that the
  converter cannot read (`{color=red}`) is stripped, its text kept.
- Every other tag (`{b}`, `{i}`, `{u}`, `{s}`, `{size}`, `{font}`,
  `{outlinecolor}`, a pause, a game's own tag) is stripped, its text
  kept: `characters` carries a name's colour only.
- A name that shows nothing once its tags are out is narration.
- The rule holds for every speaker the items show: a Character's name,
  a string speaker (`"{b}Stranger{/b}" "Psst."`), a name filled from a
  `[name]` field (Ren'Py reads a field's value for tags too) or given
  by `--values`, a Character an object holds. The speaker's colours
  from its define move to the name shown. A name shown with two
  colours (two names, `{color=#f88}Eve{/color}` and
  `{color=#8f8}Eve{/color}`) keeps the first, with a report line; one
  that also speaks with no tag (`Eve`) gets a report line too, as its
  untagged lines take the colour, `characters` being one entry per name.
- A translated name (`translate strings`, `old "{color=#f88}Eve{/color}"`)
  is looked up by the name as written, and its own tags are all
  stripped in the language file's `speakers`: a translated name keeps
  the base name's colours (docs/content-format.md, "Characters").
- The build ledger's `speakerNameTags` lists each tagged name in item
  order: `name` as written, `speaker` as shown (null for narration),
  `source` (its first line), `lines`, `nameColor` when a tag gave one,
  `note` for a colour given way or kept first, and `tags`, each tag as
  written (an opener; a closer is no tag of its own) with `became`
  (`nameColor` or `stripped`) and `why`; `languages` holds each language
  file's names the same way (`speaker`, the base name it translates,
  `name`, `shown`, `tags`). Each line's ledger notes say `speaker
  '{color=#f88}Eve{/color}' drawn as 'Eve'`. The run summary counts
  them: `speaker name tags: 3 in 2 names (1 a name colour, 2 stripped);
  1 in translated names, stripped`.
- A folder converted before 1.21.0 kept the tags in `speaker`:
  `--previous` and `kinetic ids match` read a speaker by the name it
  shows, so its items match the new folder's and keep their ids, and
  `kinetic report` flags two names that differ only in text tags.

Transitions come from `with`: a clause ending `scene`, `show` or `hide`
(`scene bg with dissolve`), the bare statement (`with fade` after the
lines it applies to), a say statement's own clause (`e "Hi." with
dissolve`, which Ren'Py runs at that line), `$ renpy.with_statement(x)`,
read as `with x`, and `$ renpy.transition(x)`, which Ren'Py runs at the
next interaction (the next line, `pause` or menu), so it lands on what
changed by then (docs/plan.md Phase 65 item 12). The same two calls in a
`python:` block of the story's flow are read the same way where they
stand alone as statements of the block's top level, in the block's order
with its other statements, which the walk passes over (item 12b). One
inside the block's control flow (an `if`, `for`, `while`, `try`, `with`
or a `def`) or an expression is reported, not read: `renpy.transition
inside Python control flow or an expression: not read`; so is one in a
`python hide:` or `python in x:` block, which the converter skips,
``renpy.transition inside a skipped `python hide` block: not read``. One
in an `init python` or `python early` block, in a function the game
calls from elsewhere, gives no line. Ren'Py applies a `with` to what
changed on screen since the last interaction, and the converter
does the same with the pictures it emits: a clause gives its own
statement's item the transition, and a bare `with` gives it to the
picture waiting for its item when that picture changed since the last
line, `pause`, menu or earlier `with`. When several `scene` and `show`
lines come before one `with`, only the screen the `with` lands on is an
item, with the transition: Ren'Py's bare `with` runs from the screen at
the last wait, so a picture shown and replaced before it is never seen
(docs/plan.md Phase 67 item 2, below). A
`with` after no picture change (only a sound, a `hide` of nothing shown,
or a translucent solid colour shown over a picture) gives nothing,
except a fade or a chain (below), which Ren'Py still runs over the
unchanged screen: the picture on screen is shown again with it, as the
next line's item (an item whose picture is the same file runs its
transition: docs/content-format.md, "Transitions"). A `show` or `hide`
of a sprite changes the picture, and so does a `hide` of the scene's own
tag, which leaves black (Sprites and layered images, above).

**No stop for a transition** (docs/plan.md Phase 66 item 2). Ren'Py's
`with` waits for its transition, not for the reader, so a picture that
only a `with` shows, replaced by another picture change before anything
waits (a line, a menu, a `pause`, a `with Pause(t)`: Timed pauses,
below, for the last two), is on screen only
while its transition runs. The converter makes no stop of it:

- A dissolve or fade to black, the black a `hide` of the scene's picture
  leaves, a bare `scene`, Ren'Py's `black`, a black solid colour or a
  picture every pixel of which is opaque black, with no sprites over it,
  becomes the start of the next item's transition: one `fade` with `out`
  the dissolve's seconds (a black fade's `out`, its `hold` and `in`
  added to the hold) and `in` the next item's own dissolve's seconds,
  or a black fade's `in` (its `out` and `hold`, black to black, added to
  the hold), or 0 with none. `hide bg with dissolve`, `show black`,
  `scene bg room with dissolve`, a line is one item with `{"kind":
  "fade", "out": 0.5, "hold": 0, "in": 0.5}`. A punch, shake or move
  transition run after the dissolve to black (docs/plan.md Phase 66
  item 5c) runs over black, so its time is the fade's hold, and the
  item takes no shake, as Ren'Py shakes only black there, which shows
  nothing: `hide bg with dissolve`, `with hpunch`, `scene bg
  room with dissolve` is `{"kind": "fade", "out": 0.5, "hold": 0.275,
  "in": 0.5}`. A chain whose first step goes to black and whose later
  steps draw no colour of their own (a chain's held `Pause`, below)
  folds the same, their time in the hold. Where the next item's own
  transition is another kind (a wipe, a coloured fade, a chain) or a time
  would pass 5 s, the black stays an item that moves on by itself, as
  below, the shake its own. The item's ledger notes say so; sounds
  played between go to the next item.
  Two transitions in a row fold so (docs/plan.md Phase 67 item 4): a
  dissolve or fade to black, a game's own black picture shown with no
  `with` (the screen is still the black the first `with` left), then a
  statement with a `with` clause before any line. `hide a with
  dissolve`, `show black_picture`, `show b with fade`, a line is `b`
  with `{"kind": "fade", "out": 0.5, "hold": 0.5, "in": 0.5}`: the
  dissolve's seconds out, the fade's `out` (black to black) and `hold`
  held, its `in` in, which is what Ren'Py draws, the player's black fade
  ramping the old picture out over black and the new one in at an even
  pace as Ren'Py's dissolve and fade do. With `show b with dissolve` it
  is `{"out": 0.5, "hold": 0, "in": 0.5}`, with `Dissolve(2.0)` `{"out":
  0.5, "hold": 0, "in": 2}`, and after `hide a with fade` the first
  fade's `in` is held too (`{"out": 0.5, "hold": 1, "in": 0.5}` before a
  fade). Where no fold is exact (a wipe, a coloured fade), the black is
  an item moving on after the first transition, as above. 1.21.0 made
  the black picture a stop with no line.
- Any other such picture is an item with `moveOn` the transition's
  length in seconds (a fade's `out`, `hold` and `in`, a chain's sum):
  `show eve with dissolve`, `show bob with dissolve`, a line gives an
  item of Eve alone that moves on after 0.5 s, then the line over both.
  Two or more such pictures in a row, or among pictures a timed pause
  holds, are one flip-book (Flip-books, below; docs/plan.md Phase 67
  item 7): `scene f1 with dissolve`, `scene f2 with dissolve`, `scene
  f3 with dissolve`, a line is an animation of `f1` and `f2`, then `f3`
  with the line, dissolving in from the held `f2`.
  What a `with` waits beyond its transition counts too, from the `with`
  that showed the picture on (item 5c), as for a timed pause (below):
  `show eve with dissolve`, `with hpunch`, `show bob`, a line gives Eve
  `moveOn` 0.775 and the shake with `delay` 0.5 (Shakes, below), as
  Ren'Py waits 0.5 s for the dissolve, then 0.275 s for the punch; a
  clause's chain counts as Ren'Py runs it
  (`MultipleTransition([False, Dissolve(0.5), True, hpunch, True])` is
  0.775 s too). A punch or move before the picture's own `with` belongs
  to the picture before it. A bare `with` after the picture's own, with
  no picture change between, runs from the screen at that `with` to the
  same screen: it draws nothing, but Ren'Py waits for it all the same
  (docs/plan.md Phase 67 item 6), so `show eve with dissolve`, `with
  dissolve`, `show bob`, a line gives Eve `moveOn` 1 (1.21.0 counted
  0.5 s); before a line, which the format cannot hold back, the line
  stays the picture's stop. A fade there still dips the screen to black
  and back: Eve moving on after 0.5 s, then Eve again with the fade,
  moving on after 1 s, where 1.21.0 left the dip out. After a dissolve
  to black that folds, either is in the fade's hold (`hide bg with
  dissolve`, `with dissolve`, `scene bg room with dissolve` is `{"out":
  0.5, "hold": 0.5, "in": 0.5}`, or a `hold` of 1 with `with fade`).
  A route's last item shown so before a join that opens on a `scene`,
  or on a `show` of a picture covering the screen (item 2b), moves on
  too (Sprites and layered images, item 13d's rule), and so does one
  before a join opening on a statement with a `with` clause or on a
  line drawn over each way in's picture (docs/plan.md Phase 67 item 3):
  `hide hall with dissolve`, `jump join`, and the join's `hide porch
  with dissolve` gives the yard moving on after 0.5 s. The same holds
  for a route ending on two transitions' black (docs/plan.md Phase 67
  item 4): `hide porch with dissolve`, `show black_picture`, `jump
  join`, and the join's `scene bg room with fade` (or a `scene`, a
  covering `show`, a clause or a line) gives the black picture, with the
  dissolve as its `fade` out, moving on after 0.5 s, as `show black
  with fade` ending a route moves on after its 1 s. The join's item is
  every way in's, so the black cannot fold into its fade as it does
  within a route: each way in keeps its own black item, which draws the
  same thing in the same time. 1.21.0 made that black picture a stop
  with no line.
- One a `with None` showed, for no time, is no item. The `with None`
  that a `hide` with a `with` clause runs first (`hide x with dissolve`
  is `with None`, `hide x`, `with dissolve`) waits for nothing, so a
  picture only a `with` showed just before it goes the same way
  (docs/plan.md Phase 66 item 4b): `show eve with dissolve`, `hide eve
  with dissolve`, a line is an item of Eve that moves on after 0.5 s,
  then the line dissolving her out.

A `with` followed by a line or a bare `pause` keeps its stop (one
followed by a menu or an `if` chain moves on into the decision after its
transition: No stop before a decision, below), and so
does a picture whose `with` the converter cannot read (a cut), a `with`
that only shakes or moves sprites, and one replaced at a route's end
where the route does not go on to a `scene`, a covering `show`, a
statement with a `with` clause or a line (Phase 67 item 3). The
run summary's `transitions:` line counts each kind when there is one
(`to black and into the next item's fade N`, `moving on after their
transition N`, and the pictures a `with None` showed for no time), as
the build ledger's `transitions` record does (`foldedToBlack`,
`timedItems`, `unshown`). fixtures/renpy_demo's `label late_night`
opens with one: `hide bg-yard with dissolve`, `show black`, a line is
`black-154`, the line over black with `{"kind": "fade", "out": 0.5,
"hold": 0, "in": 0}`.

**Transitions start where Ren'Py starts them** (docs/plan.md Phase 67
item 2). Ren'Py parses a statement's `with` clause (`show b with
dissolve`, and a `scene` or `hide` with one) as three statements: `with
None`, the statement, then `with dissolve` (`renpy/parser.py`, the
paired `With`). `with None` takes the screen as it is at that moment as
the transition's start (`with_none` in `renpy/display/core.py`),
pictures shown since the last wait included; a bare `with dissolve`
statement starts from the screen at the last interaction instead. So:

- A picture changed since the last wait (a line, a `pause`, a menu, an
  earlier `with`), different from the screen the reader saw there, just
  before a statement with a `with` clause whose transition draws the
  screen before it (a dissolve, fade, wipe or chain; not a punch or a
  move, which draw only the new screen), is that transition's first
  frame: an item with `moveOn: 0`, no stop, the next item's transition
  running from it. `show c`, `show b with dissolve`, a line is `c`
  moving on at once, then the line over `b` dissolving from it. A
  sprite change counts too, as Ren'Py's screen does: `show eve`, a line,
  `hide eve`, `scene bg room with dissolve` gives the yard without Eve
  moving on at once, then the room dissolving from it; `scene bg room`,
  `show eve with dissolve` gives the room alone first. A picture that
  only a `with None` statement showed (`show c`, `with None`) is the
  same screen. A dissolve or fade to black followed by a black picture
  keeps its fold into the next item's fade, as the screen at the `with
  None` is the black the last `with` left. fixtures/renpy_demo's `label
  small_hours` has one: `scene street`, `scene bg-room with
  Dissolve(0.3)`, a line.
- Only the screen at the `with None` counts: a picture shown before it
  and replaced, a picture a bare `with` statement replaces (`show c`,
  `show d`, `with dissolve`: no item for `c`), and a picture a picture
  of its own covers before anything waits (a `scene`, a `show` of the
  scene's tag, or of an opaque picture or animation covering the
  screen, with no clause: `show c`, `hide a`, `show anim`, a line) leave
  no item, as Ren'Py never shows them. 1.21.0 made each of these a stop
  with no line. Sounds stay where the audio rules put them: one played
  before the first frame plays with it. A screen Ren'Py waits on that the
  converter does not convert (`call screen`, `$ ui.interact()`) is a
  wait like any other: the picture before it stays its stop, and a
  decision after it no longer takes that picture as an `after` moving on
  at once (No stop before a decision, below).
- A route's last change before a join that opens on a `scene` stays as
  item 13d has it (Sprites and layered images): no item. Where the join
  shows or hides a sprite before a `scene` with such a clause, the
  route's change stays the picture that change builds on, never an item,
  so a sprite the route hid does not come back in the first frame the
  clause's `with None` takes (`hide eve` ending each route, `show bob`,
  `scene bg room with dissolve` at the join: the yard with Bob alone
  moves on at once). A join opening on any other statement with a
  clause whose transition draws the screen before it (a sprite's `show
  eve with dissolve`, a `hide` with one) takes the route's last change
  as that first frame, an item moving on at once (docs/plan.md Phase 67
  item 3; Sprites and layered images): `show hall`, a line, `hide
  hall`, `jump join`, and the join's `show eve with dissolve`, a line,
  is the yard moving on at once, then Eve dissolving in over it.
- Item 2b carries the rule to the rest of the shapes 1.21.0 made a stop
  with no line. A `hide` whose clause draws no old screen leaves no item
  for the change before it, as Ren'Py never draws the screen its `with
  None` took: a `Pause(N)`, which shows only the new screen for N
  seconds (`show c`, `show d`, `hide d with Pause(0.5)`, a line is `c`
  held 0.5 s, then the line), a punch, a move, a cut, and a layer dict
  with no transition for master (`{"screens": dissolve}`, or `{"master":
  Pause(0.5)}`, which runs at the next interaction). A layer dict's
  master transition (`hide eve with {"master": dissolve}`) runs at the
  next interaction from the screen its clause's `with None` took, so
  that screen is its first frame, as with any clause. A picture shown
  again unchanged over the screen the reader saw at the last wait (`show
  a`, a line, `show a`, `hide b with dissolve`) is that same screen: no
  item, the dissolve running from it. A video covers a change since the
  last wait as a picture of its own does, so the change is no item: a
  `movie` statement, `play movie` into a shown Movie image, and
  `renpy.movie_cutscene`, after which the covered picture is the scene
  Ren'Py shows again, the next line's item (a menu straight after shows
  over it, the `after` item moving on at once, No stop before a
  decision, below). 1.21.0 made each of these a stop with no line.
  Item 2c gives the picture the reader saw before a cutscene, shown
  again after it, the same rule: a menu straight after the movie shows
  over it at once, so the `after` item moves on (`show bg yard`, a
  line, the cutscene, the menu); a line after the movie still takes
  it. Item 2d gives a statement with a clause after the movie the same
  start: its `with None` takes the scene Ren'Py shows again, so that
  picture, the repeat of a seen one included, is the first frame, moving
  on at once (`show bg yard`, a line, the cutscene, `show hall with
  dissolve`, a line is the yard moving on at once, then the hall
  dissolving from it, not from the video; a `scene` or `hide` with a
  clause, a sprite's `show`, and a fade the same).
- A statement whose clause's `with None` took the very screen it shows
  (`show c`, `show c with dissolve`, a line; or a picture the movie
  covered, or a seen one's repeat, shown again with a dissolve after a
  cutscene) makes one item (docs/plan.md Phase 67 item 2d): the
  transition runs from that screen to itself and draws nothing, so the
  item has no transition, cut to as Ren'Py shows it, and with no line
  its `moveOn` counts the transition's seconds, as Ren'Py waits for it.
  1.21.0 made a first frame moving on at once and a second item of the
  same picture. A fade, or a chain with one, still dips the screen to
  its colour and back, so its first frame stays an item; so does a
  layer dict's clause, which runs at the next interaction.
- An animation or a video shown again so (docs/plan.md Phase 67 item
  2e) restarts in Ren'Py: a `show` of an ATL image draws a new copy
  from its first frame (`ImageReference.find_target` copies the image's
  ATL afresh, and `SceneLists.add` gives it none of the old copy's
  running state), and a Movie image drawn anew plays its file again
  from the start (`Movie.render` at time 0 and
  `config.replay_movie_sprites`). Where nothing drew it
  before the clause (`show m`, `show m with dissolve`, a line), both
  sides of the transition start together, so it stays item 2d's one
  item, starting the media. After a `renpy.movie_cutscene` it differs:
  Ren'Py draws the scene under the movie, so an animation the clause's
  `with None` takes has run on through it, and the dissolve runs from
  that frame to the new copy's first. The animation is then the first
  frame, moving on at once, and an item starting it again with the
  dissolve. A Movie image stays one item, cut to and playing from the
  start, as both sides of the transition draw its one channel.
- The same holds for a moving picture the reader saw at a line and then
  shown again with a clause (docs/plan.md Phase 67 item 2f). A Movie
  image (`scene mv`, a line, `show mv with dissolve`, a line) cuts to
  its video starting again: its new copy plays the file again on its
  one channel, which both sides of the dissolve draw. The item has no
  transition and does not play on (`continues`), and with no line its
  `moveOn` is the dissolve's seconds; a fade still dips to black and
  back, so it keeps its fade. An animation the statement shows itself
  (`scene clock`, a line, `show clock with dissolve`) keeps its
  dissolve, from the frame the running copy is on to the new copy's
  first, an item that starts it again, as 1.21.0 made it. An animated
  sprite shown again so (`show wink`, a line, `show wink with
  dissolve`) restarts in Ren'Py too, dissolving from its running frame,
  but the format cannot draw that: reading on to the same animated
  layer plays it on (docs/content-format.md, "Layered pictures"), so
  the repeat stays as before, the line over the sprite playing on.
- A Movie image with a `channel` and no file of its own, fed by `play
  movie` (docs/plan.md Phase 67 item 2g), has nothing to play again:
  `Movie.render` puts only a Movie with a `play` file in
  `channel_movie` and `reset_channels`, so `update_playing` never
  starts or stops its channel, and what `play movie` gave it plays on.
  Shown again over its channel's video a line showed (`scene tv`, `play
  movie "f.webm"`, a line, then `show tv with dissolve`, `scene tv with
  dissolve`, `show tv with fade` or a bare `show tv`, a line), its item
  plays the video on (`continues`): a dissolve still cuts, as both
  sides draw the one channel, with no line its seconds the item's
  `moveOn`, and a fade keeps its dip. Before anything showed the video
  (`show tv`, `play movie`, `show tv with dissolve`, a line) the line
  is its one item, starting it; a `play movie` given again starts the
  file again, an item that does not play on. 1.21.0 started the video
  again at each such item.
- A tag shown again, or hidden and shown again, before anything waits
  (docs/plan.md Phase 67 item 5) follows the same rule: only the
  screen at the wait counts. `show x`, `show x at zoom`, a line is one
  item, `x` already in its `at` state under the line, its motion
  starting with the item (the second `show` gives a new transform,
  item 2f); `show x`, `hide x`, `show x at zoom`, a line leaves no item
  of the bare `x` nor of what the `hide` showed again (a game's own
  black picture under `x`); a plain `show x` again is one item too, and
  a sprite's tag the same over the scene. With a clause on the last
  `show` (`show x at zoom with dissolve`), its `with None` takes the
  screen as it is then, the bare `x` or the black the `hide` left, as
  the dissolve's first frame, moving on at once, and none where that is
  the screen of the last wait. A line read over the first `show` keeps
  its item, as the reader saw it. 1.21.0 made a stop with no line of
  each; the covered rule above removes them.

The ledger notes each such item (``on screen at the `with None` before
the `with` clause at ...``) and each covering picture (`covers the
picture of ... before anything waits`, and for a cutscene `not shown
before the renpy.movie_cutscene at ...`), and each picture shown again
over its own first frame (``shows again the picture the `with None`
before the `with` clause at ... took``, and for an animation started
again after a cutscene ``shows again the animation the `with None` ...
took``, and for a video seen at a line ``shows again the video the
reader saw at the last wait``); the run summary's
`transitions:` line counts them (``first frames of a `with` clause's
transition N``, `covered before anything waited N`), as the build
ledger's `transitions.withNoneStarts` and `coveredUnwaited` do. Item
ids after a dropped picture move down and the first frames are new
items: re-convert with `--previous`.

**No stop before a decision** (docs/plan.md Phase 67 item 1). A picture
shown with no line before a menu, a choice made on a screen or an `if`
chain the converter makes a decision of is the item the decision hangs
off (its `after`). Ren'Py shows the menu over it with no wait, and an
`if` waits for nothing, saying the first line of the arm it takes (or
the line after the chain, when it takes none) over the picture. So that
item moves on by itself: `moveOn` 0 with no transition, or its `with`'s
seconds with one, as Ren'Py's `with` waits only for the transition (`show
bg room with dissolve`, then the menu, is `moveOn` 0.5). In the player,
reading on to it enters a following decision's route, or passes on to its
`continueAt`, with no key, and shows any other
decision's choice at once (docs/content-format.md, "Branches"):

```renpy
    menu:
        "Red":
            $ pick = "r"
            "Red it is."
        "Green":
            $ pick = "g"
            "Green it is."
    "Later."
    hide bg
    show bg room
    if pick == "r":
        "The red arm."
    else:
        "The other arm."
```

Here `bg room` is an image item with `moveOn: 0` and the chain's
`after`; "The red arm." and "The other arm." are `text` items over it.
fixtures/renpy_demo's `label small_hours` has one: `scene street`, then
an `if` on the window or the door just chosen.
The same goes for a sprite just shown (`show eve`, then a menu), a menu
with a caption (the caption is the choice screen's prompt, shown with
it) and a story that opens on a menu (its black still). A picture Ren'Py
did wait on keeps its stop: one a bare `pause` held (the reader clicks
on), a black still after a bare `pause` at the story's start, and the
picture before a menu that is no decision (withdrawn or kept linear, its
choices' lines read in a row), where Ren'Py waits for the choice, unless
the menu's caption is laid out as a line after it, which is then that
stop (an `if` chain read in a row still moves on, as Ren'Py waits for
nothing there). A line
the decision hangs off is a stop as ever, and a timed pause's item keeps
its own `moveOn`. Each such item's ledger notes say so (`no line before
the if chain at game/script.rpy:20: Ren'Py says the next line ... over
this picture with no wait, so it moves on by itself at once`), the run
summary's `transitions:` line counts them (`moving on into the decision
after them N`) and the build ledger's `transitions.intoDecision` holds
the count. fixtures/renpy_demo's evening menu has one: `hide bg-yard`
leaves black, and `black-008`, the menu's `after`, moves on at once.
Before 1.22.0 the reader pressed a key on such a picture before the arm's
first line or the choice; re-converting needs no `--previous`, as no id
changes.

**Timed pauses** (docs/plan.md Phase 66 item 3). Ren'Py ends `pause N`,
`$ renpy.pause(N)` (`renpy.pause(delay=N)`, and the same call standing
alone at the top level of a story `python:` block, as above), `with
Pause(N)` and a `scene` or `show` clause `with Pause(N)` (`with None`,
the statement, then the hold) by itself after N seconds, and the same
for a `define`d `Pause` and a chain of `Pause`s alone (Chains, below;
docs/plan.md Phase 67 item 6: 1.21.0 cut the chain and left out a
`define`d `Pause` given as a `scene` or `show` clause). The item such
a pause shows moves on by itself (`moveOn`):

- After a picture change since the last stop, that picture's item:
  `scene bg room`, `pause 1.0`, a line is an item of the room that moves
  on after 1 s, then the line over the room (a `text` item). A `with`
  run before the pause counts too, as `moveOn` counts from when the item
  shows, its transition included: `show eve with dissolve`, `pause 1.0`
  gives `moveOn` 1.5, as Ren'Py waits 0.5 s for the dissolve and then
  1 s; so does a dissolve to black folded into the item's fade (above).
  A punch or shake (`hpunch`, `vpunch`, `Move(...)`, the cookbook's
  `Shake(...)`) and a move transition (`move`, `ease`, `MoveTransition`
  and the rest) count their own seconds too, as Ren'Py's `with` waits
  for them before the pause runs: `show bg hall with hpunch`, `pause
  0.2` gives `moveOn` 0.475, so the 0.275 s shake ends before the line
  comes; `show eve at right with move`, `pause 1.0` gives 1.5. A chain
  counts as Ren'Py runs it: a `MultipleTransition` each part in turn (a
  dissolve and a punch, 0.5 and 0.275 s), a `ComposeTransition` its
  `trans` alone (the punch runs inside it). A bare `with` that draws
  the picture to itself counts its seconds (docs/plan.md Phase 67 item
  6): `show eve with dissolve`, `with dissolve`, `pause 1.0` gives 2,
  and with no picture change at all (a line, `with dissolve`, `pause
  1.0`) the item over the screen moves on after 1.5 s, as Ren'Py waits
  for the dissolve before the pause (1.21.0 gave 1.5 and 1). A line or a
  menu between the `with` and the pause ends its count, and a `with`
  clause starts a new one; a picture change after such a bare `with`
  leaves its seconds to the picture it held. A `renpy.transition(x)` waiting for the next interaction runs
  inside the pause, so it adds nothing. A dissolve to black then a
  pause is a black item that moves on, the next scene's own transition
  coming in from it.
- With no picture change since the last stop (after a line), an item
  with no text and no media of its own, `moveOn` N, over the picture on
  screen, as Ren'Py shows the screen with no line until the pause ends;
  at the story's start, before any picture, a black still. A `with
  vpunch` before the pause is that item's `shake`, its time in `moveOn`
  (`with vpunch`, `pause 1.0` moves on after 1.275 s). Under 0.05 s, a
  punch's time included, it makes no item (the text box would only
  empty for a frame or two), and right after a `show text` line it
  leaves that line the stop it was.
- `hard=True` is timed the same, with a ledger note: Ren'Py lets no
  click end it, and the player's Space ends it as any timed item.
- A bare `pause`, `renpy.pause()` or `renpy.pause(None)`, a time that is
  no number (a variable, an expression; a name a `define` gives a
  number is read) and one over 60 s, which stands for a wait for a
  click (`pause 9999`), wait for the reader as before: a stop. After a
  picture change since the last stop, that picture is its own item
  there, with no text and no `moveOn`, and the next line is said over
  it, a `text` item (docs/plan.md Phase 67 item 1b): `show bg room`,
  `pause`, a line is the room alone, a stop, then the line over the
  room, as Ren'Py stops on the room before the line. The same goes for
  `scene`, a sprite just shown and a picture shown `with dissolve`
  (the item keeps the dissolve), and at the story's start, before any
  picture, for a black still. With no picture change since the last
  stop (after a line, two such pauses in a row, or at a route's start
  over its menu's picture), the pause makes no item: Ren'Py waits a
  click on the screen the reader already stopped on. Each such item's
  ledger notes say so (`the pause at game/script.rpy:12 waits for the
  reader on this picture`), the `transitions:` line counts them (`stops
  at a pause with no time N`) and the build ledger's
  `transitions.pauseStops` holds the count. Before 1.22.0 the picture
  was said with the line, one item, losing the stop; the line's item
  is now a new `text` item after it, so ids after it renumber: re-convert
  with `--previous`. `pause 0` after a picture change is an item with
  `moveOn` 0, shown a frame, as Ren'Py shows it.

Each item a timed pause holds keeps the pause in its ledger notes (`held
by the timed pause at game/script.rpy:12 (1 s after 0.5 s of
transition): moves on by itself after 1.5 s`). The run summary's
`transitions:` line counts them (`timed pauses 12 (2 hard, 3 over no
picture change)`, then those too short to show and those kept as
stops when there are any), and the build ledger's `transitions.pauses`
record holds `timed`, `hard`, `overNoChange`, `tooShort`, `unread`,
`tooLong` and `onShowText`. fixtures/renpy_demo's late night has one:
`scene bg-room with dissolve`, `pause 1.0`, a line is `bg-room-155`,
which moves on after 1.5 s, then `line-156` over the room.

**Flip-books** (docs/plan.md Phase 66 item 4). Two or more pictures in
a row, each held only by a timed pause or shown only by a `with` before
the next picture change (No stop for a transition, above; docs/plan.md
Phase 67 item 7), with nothing but `hide`, sounds, `with` and
passed-over statements between them (`show f1`, `pause 0.04`, `hide
f1`, `show f2`, `pause 0.04`, ...; or `show f1 with dissolve`, `show f2
with dissolve`, ...), are one `animation` item rather than one timed
picture each:

- `frames` are the pictures; each shows for its pause and the `with` run
  before it, or for its `with` alone (the timed item's `moveOn` it would
  have had), plus any timed pause over no picture change right after
  it. A picture a dissolve showed with no pause dissolves in over its
  whole frame, as Ren'Py starts the next `with` once the dissolve ends.
  Even times give `fps` alone, as an ATL frame list does; uneven ones
  `frameSeconds` with `fps` their average.
- The first picture's transition, shake and sounds are the animation's
  own. A later picture's dissolve, each of its own length, is its
  `frameDissolveSeconds` entry, within its frame's time. A black fade
  (`fade`, `Fade(out, hold, in)`) goes through a generated black frame:
  the black dissolves in over the fade's out and shows for its out and
  hold, then the picture dissolves in from it over its in, for the rest
  of its time, as Ren'Py draws the fade. Its one-shots
  played at once (`play sound`) are its `frameSounds`, on no channel as
  frame sounds play, so one overlaps a sound still playing rather than
  stopping it (noted). A one-shot plays on to its end past the run, as
  in Ren'Py. A sound after the last pause goes to the item after the
  run, as before.
- It plays once (`loopCount` 1), moves on by itself when its frames end
  (`moveOn: "media"`) and holds its last frame (`holdLastFrame`), which
  Ren'Py leaves on screen until something replaces it. The item after
  the run is whatever the script does next: a line is a `text` item over
  the held last frame, a `jump` goes on from it to its target's first
  item, a menu's decision follows the animation. A `hide` of the last
  frame before the line leaves the line its own picture item, of what
  the frame covered: `scene bg yard`, a line, then `show fN`, `pause
  0.04`, `hide fN` for each frame and a line, is the yard, the
  animation, then the line over the yard again, as Ren'Py shows it once
  the last frame goes (docs/plan.md Phase 66 item 4b; before, black).
- A picture of another size than the others folds too: the player fits
  every frame to the screen as it fits an image item. A solid colour
  (`show white`) is a generated frame, as in an ATL frame list.
- Sprites the same over every frame (the same pictures in the same
  places, with no motion and no animated layer; docs/plan.md Phase 67
  item 7) are the animation's `layers`, drawn over each frame: `scene
  f1`, `show eve`, `pause 0.1`, and the same for `f2` and `f3`, is one
  animation with Eve as its layer. A frame dissolve dissolves the frames
  under her, which is what Ren'Py's dissolve draws, as her pixels are the
  same on both sides. A black fade between such frames ends the run, as
  Ren'Py's fade takes the sprites to black too and a black frame under
  the layers would not.
- The animation keeps the first picture's item id; the others' ids go.
  Its ledger notes open with `a flip-book of N pictures, each held by a
  timed pause (...)` (`each held by a timed pause or shown only by its
  transition` when a `with` shows one), then, with sprites, `its
  sprites, the same over every frame, are its layers (N)`, then each
  frame's time and pauses (`frame 1: 0.1 s, the timed pause at
  game/script.rpy:14`, or `frame 1: 0.5 s, shown only by the transition
  at game/script.rpy:12`) and the pictures' own notes.

A run ends before a picture whose sprites differ from the run's first
picture's (a `show eve` over the run, `show eve happy` or `show eve at
left` within it), a sprite that moves or plays (motion, an animated
layer, left as timed items, whose motion clocks the format already
keeps), motion on the picture (`show bg at left`), a video, an
animation, a picture with a line, a held video's still, a 0 s pause
(`pause 0`, which Ren'Py shows for one frame and `frameSeconds` cannot
hold), a transition other than a plain dissolve or a black fade (a
wipe, a coloured fade; a black fade with sprites), a shake, music,
ambience or a delayed or queued sound, and at a menu's edges, a
route's ends and a shared span's ends; what is left of it stays timed picture items, and a run of
one picture stays the timed item it was. The run summary's
`transitions:` line counts them (`flip-books 3 as animations of 11
pictures`), and the build ledger's `transitions.flipBooks` record holds
`animations`, `pictures` (a fade's black frames not counted) and
`frameDissolves` (dissolves and fades between pictures, which no item's
transition carries now). fixtures/renpy_demo's late night has one: the
hall clock's `show`, `pause 0.1` and `hide` three times over the room,
the tick played at the second, is `clock-1-157`, `fps` 10 and
`frameSounds` `[null, ["tick"], null]`, then the line over the room
again (`bg-room-160`).

Every Ren'Py built-in transition is read as docs/content-format.md's
table writes it ("Transitions"), with Ren'Py's own times
(`renpy/common/00definitions.rpy`). fixtures/renpy_demo's `label
film_night` has a white `Fade` (`bg-yard-140`), a `vpunch` on a line
(`line-141`) and then `wiperight`, `slideleft`, `slideawayright`,
`pushup`, `irisout`, `zoomin`, an `ImageDissolve` with a mask,
`squares`, `blinds` and `pixellate`, one per line (`bg-room-143` to
`bg-yard-152`):

| Ren'Py | the item |
| --- | --- |
| `dissolve`, `Dissolve(t)`, `Dissolve(time=t)` | `{"kind": "dissolve", "seconds": 0.5 or t}` |
| `fade`, `Fade(out, hold, in)` | `{"kind": "fade", "out": out, "hold": hold, "in": in}` |
| `Fade(out, hold, in, color="#fff")` | the fade with `"color": "#ffffff"` |
| `wiperight`, `slideleft`, `slideawayup`, `irisin`, ..., `CropMove(t, mode)` | `wipe`, `slide`, `slideaway` (a `direction`), `iris` (`in`, `out`); 1 s or `t` |
| `pushright`, ..., `PushMove(t, mode)` | `push` with the `direction`, 1 s or `t` |
| `pixellate`, `Pixellate(t, steps)` | `pixellate`, 1 s and 5 steps, or as given (steps up to 16) |
| `squares`, `blinds` | `squares`, `blinds`, 1 s |
| `ImageDissolve(image, t, ramplen, reverse=)` | `imageDissolve`, its mask shipped as a picture |
| `zoomin`, `zoomout`, `zoominout` | `zoom` on a new scene, else sprites' motion (below) |
| `hpunch`, `vpunch`, `Move(...)`, `Shake(...)` | the item's `shake` (below) |
| `ComposeTransition`, `MultipleTransition` | a `shake` and a transition or a chain (below) |
| `move`, `moveinright`, `easeoutleft`, ..., `MoveTransition(...)` | sprites' layer `motion` (below) |
| `{"master": x}` | as `x`, at the next interaction |
| `{None: x, ...}` | as `with x`, at once |
| `Pause(t)`, a `MultipleTransition` of `Pause`s alone | a timed pause of t seconds, or their sum (Timed pauses, above) |
| a name `define`d as one of these | as that |
| `None`, a game's own transition | none: a cut |

- Ren'Py's own definitions are read as Ren'Py writes them; a game's own
  `define` of the same name wins, as in Ren'Py, and a define may name
  another define. A `define` is read with or without an init priority
  (`define -2 quick = Dissolve(0.2)`), for transitions and Character
  defines alike.
- A time must be a number literal; `Dissolve(t)` with a variable is a
  cut. Arguments with no Kinetic field (`alpha=`, a `time_warp=`, noted
  where it changes the pace) are ignored. `CropMove`'s `"custom"` mode,
  an `ImageDissolve` with a custom `ramp` or `ramptype` and a
  `MoveTransition` of another layer than the scene's are cuts or noted.
- A time above 5 seconds is clamped to 5 (a shake's to 10), and a `Fade`
  time below 0 to 0, each with a report line. `Dissolve(0)`, or a `Fade`
  whose `out` and `in` are both 0, is a cut.
- **Colours.** `Fade`'s `color`, a literal (`"#fff"`, `Color("#fff")`,
  `(255, 255, 255)`), is the fade's `color` (`#rrggbb`, left out for
  black); a colour the converter cannot read goes through black, with a
  report line.
- **Masks.** An `ImageDissolve`'s picture is found as any displayable
  string is (a file name with a dot, else an image name) and ships under
  `media/` through the asset pass like any other picture, its folder
  path the step's `mask` and its source in the ledger's `media`
  (`kinetic media rebuild` makes it again); `ramplen` becomes `ramp`
  (8, the default, left out) and `reverse=True` `reverse`. A mask found
  nowhere, or one that does not ship, leaves the item without that
  transition (a cut), reported. Ren'Py's own `Tile("squarestile.png")`
  with ramp 256 and `Tile("blindstile.png")` with ramp 8 are `squares`
  and `blinds`, their 50-pixel tiles scaled to the stage (`tile`, left
  out at 50).
- **Shakes.** `hpunch` is `{"axis": "x", "amplitude": 15, "seconds":
  0.275, "period": 0.1}` and `vpunch` the same on `y` with amplitude 10
  (docs/content-format.md, "Shakes"). Any `Move(a, b, period,
  repeat=True, bounce=, delay=t)` with number offsets is a shake of `t`
  seconds (its `time_warp` noted and not carried): a triangle wave when `a` and `b` mirror each other on one
  axis with `bounce`, else a `path` (`[a, b, a]` with `bounce`, `[a, b]`
  without); a `Move` with no `delay` that repeats, or one that would
  hold at its end, is a cut. The cookbook's `Shake((0, 0, 0, 0), t,
  dist=d)` is a random wave of amplitude `d`, fading out over `t`, a new
  offset each frame at 60 frames a second. Offsets are the game's pixels
  scaled to the stage. A shake goes on the next item emitted, whatever
  it is: the line a say statement's `with` belongs to, the line after a
  bare `with vpunch` (a text item when the picture did not change), or
  the picture a clause's statement shows. A shake left with no item
  before a menu's choices or a route's end reaches no item, counted.
  A shake after the `with`s that showed its picture starts after them
  (docs/plan.md Phase 67 item 10): Ren'Py's `with` waits for its
  transition, so `show bg hall with dissolve`, `with hpunch`, a line (or
  `"Ouch!" with hpunch` after the `show`) dissolves the hall in, then
  shakes it. The item's `shake` takes a `delay` of the seconds those
  `with`s showed the picture before the punch: its transition (a fade
  going on from black whole), and what the `with`s waited beyond it (an
  earlier punch, a dissolve drawing the screen to itself). A punch that
  is the picture's own transition (`show bg hall with hpunch`, `scene
  bg hall`, `with hpunch`), one with no picture change since the last
  wait, one before the dissolve, and one on another item than that
  picture's (after a timed pause, or a picture shown by a later
  statement) takes none, so 1.21.0's shake as the item comes in stays.
- **Chains.** `ComposeTransition(trans, before=, after=)` gives its
  shake (a punch in any part, run inside `trans`, so with no `delay`)
  and its transition (`trans`'s, else another part's); a part that is
  neither is noted.
  `MultipleTransition([...])` reads its scenes (`False`, `True`, a
  `Solid` colour, a colour string, `"black"`, `"white"`) and transitions
  in turn: a dissolve to a colour, any `Pause` on it and a dissolve away
  are one `fade` through that colour, a transition between two pictures
  is kept, and a punch between them is the shake, its `delay` the
  seconds of the parts before it, as Ren'Py runs the parts in turn
  (`[False, Dissolve(0.4), True, hpunch, True]` shakes after 0.4 s;
  docs/plan.md Phase 67 item 10); two steps or more are
  an array (Ren'Py's strobe is two white fades). A `Pause` on a picture
  (`True, Pause(1), True`; docs/plan.md Phase 66 item 5c) after the
  chain's first change holds the screen: a later `dissolve` step of its
  seconds, which goes from the new picture to itself and so draws
  nothing (docs/content-format.md, "Transitions"), `Pause`s in a row one
  step, over 5 s split into steps of 5 s or less; so
  `MultipleTransition([False, Dissolve(0.5), True, Pause(1), True])` is
  `[{"kind": "dissolve", "seconds": 0.5}, {"kind": "dissolve",
  "seconds": 1}]`, 1.5 s as in Ren'Py. Before the first change no step
  can hold the picture before, as the first step is the change: that
  `Pause` is left out, noted, and the change starts at once, its time
  still counted in a `moveOn`. Where the holds would make more than 16
  steps they are left out, noted. A chain of `Pause`s alone, each on
  the new screen (`MultipleTransition([False, Pause(1), True])`, or
  `[False, Pause(0.5), True, Pause(0.5), True]`), shows the new screen
  for their seconds as `Pause(1)` does: a timed pause (Timed pauses,
  above; docs/plan.md Phase 67 item 6), where 1.21.0 cut. One with a
  `Pause` on the old screen (`[False, Pause(1), False]`) or on a colour
  is still a cut. A chain with no fade in it, run with no picture
  change, draws nothing and repeats no picture (a fade or a strobe
  still flashes the picture on screen), though Ren'Py still waits for
  it (No stop for a transition, above). Any other shape is a cut.
- **Moves.** A move transition moves the sprites (docs/content-format.md,
  "Motion"): each sprite that a `show` put somewhere else since the last
  interaction slides there from its old place, over 0.5 s (eased for
  the `ease` family), as a one-off `motion` on that item's layer only;
  one that enters with `movein*` or `easein*` comes in from past the
  stage's edge (Ren'Py's `_moveright` and the rest: its anchor's far
  side on the edge); one that leaves with `moveout*` or `easeout*` goes
  out to it as the `leave` of its layer on the item on screen. Ren'Py's
  zooms grow a sprite that enters from a hundredth of its size, shrink
  one that leaves to that, and are a `zoom` transition only on a new
  scene whose tag differs from the one before (`scene bg night` over `bg
  day` cuts, as in Ren'Py). A sprite with its own moving transform
  keeps that. A move transition with nothing to move is counted and
  reported (`move: no sprite moves, enters or leaves here: a cut`, or
  `nothing moves, enters or leaves here (no picture change)`).
- **Layer dicts.** `{"master": x}` is read as `x`; the other layers'
  entries are reported (`transition for the layer 'screens' left out`),
  and so is a `renpy.transition` for another layer. Ren'Py runs the
  dict at the next interaction, so a picture shown after it and before
  the line takes it. A `None` entry is the whole screen's transition,
  which Ren'Py's `with_statement` runs at once as a plain `with` (its
  `do_with`), the other entries starting with it: `with {None:
  dissolve, "master": fade}` is read as `with dissolve` there, its
  seconds in the item's `moveOn` as any `with`'s are, and the master
  entry is reported left out (docs/plan.md Phase 67 item 2c). A `None`
  entry of `None` is no transition, the rest of the dict running at
  the next interaction as without it. 1.21.0 ran a `None` entry at the
  next interaction, in place of a missing master entry, and left it out
  beside one.

A note about how a transition was read (a clamped time, an unread
colour, a layer left out, a mask not found) is one report line, at its
first use, counting the uses: `transition: Dissolve time 8 s clamped to
5 s (2 uses; this is the first)`. The run summary prints two lines
after the branches:

```text
speaker colours: 5 of 7 speakers
transitions: kept chain 1, dissolve 40, fade 6, wipe 2; with no picture change 9; shakes 12 (1 on no item); Pause holds 3; move transitions 2 as layer motion, 1 with no sprite to move; cut: None x31, Ripple x4
```

`kept` counts the transitions on the folder's items by kind, an array as
`chain`; `with no picture change` the transitions read that landed on no
item the folder shows (including an item the asset pass dropped);
`shakes` the items with a shake, and the shakes read that reached none;
`Pause holds` the `Pause` transitions read through a `define` (a literal
`with Pause(t)` is a timed pause, counted there); `move transitions` those read as
sprites' motion and those with nothing to move; `cut` every cut met in
the walk, by the name written (a call by its function's name, a define
by its own name). The shakes, holds and moves parts are printed only
when there are any. The ledger's `transitions` holds the same counts:
`kept` (kind to count), `noPictureChange`, `cut` (name to count), and
when there are any `shakes` (`kept`, `onNoItem`), `holds` and `moves`
(`layerMotion`, and `noSprite`: name to count). Before 1.20.0 every kind
but a dissolve or a fade was a cut, a `Fade` colour went through black,
and a say statement's `with` and `renpy.transition` were not read.

## Translations

A Ren'Py project may ship translations under `game/tl/<language>/`
(Ren'Py's "Generate Translations"), as loose files or inside its `.rpa`
archives. kinetic-extract reads them by default (docs/plan.md Phase 56
items 9 and 9b) and writes one language file per language, `lang/<tag>.json` and its `lang/<tag>.js`, in the format of
docs/content-format.md, "Translations"; `--no-translations` leaves them
out. The code is `converter/kinetic_extract/translations.py`.

A game whose own say statement looks its lines up in a JSON dictionary
of languages has its translations there instead: its other columns are
read as languages the same way (A say statement that looks lines up in
a dictionary, above), one language file each, unless `tl/` has the
language's dialogue too. The summary names such a language's file
(`fr (phrasebook.json): ...`) where a `tl/` one names its folder, and
both for a `tl/` language of strings only (`nl (tl/dutch, book.json):
...`).

What is read, per language:

- **Dialogue blocks**, `translate <language> <identifier>:`. Each is
  matched to the item made from the same say statement by Ren'Py's own
  translation identifier, which kinetic-extract computes from the game's
  `.rpy` sources (the `.rpy` scripts the walk reads, with the run's
  `--files`: Slice support, "Which scripts are walked", above; in
  Ren'Py's load order) as Ren'Py does (`renpy/translation/__init__.py`
  and `Say.get_code()` in `renpy/ast.py`): the enclosing label (`.` as
  `_`), `_`, and the first 8 hex digits of the MD5 of the say
  statement's code in Ren'Py's canonical form (speaker, attributes,
  `@` attributes, the text re-quoted after Ren'Py's own string reading,
  `nointeract`, `id`, arguments, `with`), each statement's code followed
  by `\r\n`, the `voice`, `voice sustain` and `nvl clear` statements just
  before it included. A repeated identifier gets `_1`, `_2`, ... across
  the label and the files loaded before; a label starting with `_`, a
  hidden label, a local `.label`, a named `menu` and an explicit
  `id` clause count as in Ren'Py; say statements inside `if`, `while`,
  `menu` and `init` blocks count, those in `python`, `screen` and
  similar blocks do not. A menu's say menuitem (`e "Which one?"` in the
  menu block) is a say statement of its own, its code ending
  `nointeract`: its block translates the decision's prompt (and the
  line before the menu, when it has one), not the `strings` block
  (docs/plan.md Phase 60 item 9o3). A block's say statements give the
  item's text, read with the converter's own string reading, so text
  tags stay as the manifest has them and `[interpolation]` is filled as
  the item's is (Variables in text, above); a block with several
  (a translator's split) joins them with a space, an `extend` line
  continuing the line before as written. A block of `pass` (or without a
  say statement) gives no translation.
- **Creator-defined statements in the identifiers** (docs/plan.md
  Phase 64 items 12 and 12b). Ren'Py groups any statement whose
  `translatable` is set with the say statement after it, as it does
  `voice` and `nvl clear` (themselves statements registered so in
  `renpy/common/`); any other statement closes the group
  (`Restructurer.callback`). A creator-defined statement's code is its
  logical line as the lexer gave it (`UserStatement.get_code()` returns
  `self.line`): the comment gone but the spaces before it kept, the
  spacing not normalised, its block left out. From the
  `renpy.register_statement` call (`register` in
  `renpy/statements.py`), the converter reads: `translatable=True` (the
  statement joins the group); `post_execute` or `post_label` (Ren'Py
  puts a PostUserStatement, which is not translatable, after the
  statement, so the group ends with the statement and the say statement
  after it has a group of its own); `init=True` (an Init wraps the
  statement, so it is a group alone, made before the open group is
  closed); and `block="script"` or `"script-possible"` (the block is
  parsed as script, and Ren'Py gives its say statements identifiers
  before the statement's own group). A statement registered with the
  empty name replaces the say statement: every line no statement's
  keyword starts, a say statement or not, is that statement. Registered
  `translatable=True`, its say lines join one group, hashed as written,
  until another statement, and the block translates them line for line
  (its n-th say statement the group's n-th; a block with another count
  translates none, counted as "blocks not line for line with their say
  statements"). Each of its auto-voice lines plays the group's file. The
  last registration of a name wins, as in Ren'Py. Checked against the
  `renpy/` source bundled with corpus games, Ren'Py 6.99.14, 7.1 to 7.8
  and 8.1 to 8.5 (`translation/__init__.py`, `ast.py`,
  `statements.py`; the PostUserStatement since 7.3, `script-possible`
  later, the rest unchanged in all of them), and against the `tl/`
  files of a corpus game that registers its own say statement this way
  (two episodes, the same `tl/` in each): of its 2,257 dialogue blocks,
  the identifiers matched 985 before and 1,760 now, the rest in labels
  or lines its scripts have since changed; the other 19 corpus game
  folders with dialogue blocks (about 1.13 million blocks) match
  exactly as before. A monologue's `{clear}` paragraph (Triple-quoted
  strings, above) is an `nvl clear` built by Ren'Py's parser, not
  registered, so it is not translatable: it closes the open group and
  is never hashed (item 12c), and the paragraphs and lines after it keep
  Ren'Py's identifiers and `_N` suffixes. Not followed: say statements
  parsed by a statement's own parse function (Ren'Py's subparses), and
  a statement written as `renpy.statements.register(...)`.
- **`extend` lines.** Ren'Py shows an `extend "..."` line as the line
  before it with the text added, as written, in one box with the same
  speaker (`_Extend` in `renpy/common/00library.rpy`; the `{fast}` it
  puts between them only shows the earlier part at once). The walk does
  the same: the extension joins the item of the say statement before it,
  by direct concatenation, and that item's text is all of its parts. An
  `extend` with no line before it in the walk (at the start, or as the
  first line of a menu's choice, since a route's line never continues
  the lead-in's) is narration; a game that defines its own `extend`
  character keeps it as a speaker. A `voice` statement just before an
  `extend` line is reported and not converted (the item keeps its own
  voice). Each `extend` line has its own identifier and dialogue block in
  `tl/`; the item's translation joins its parts' translations the same
  way, and an item with a part untranslated gets none (counted as
  "extended lines missing a part").
- **The location comment** Ren'Py writes above each block,
  `# game/script.rpy:LINE`, names the line of the block's first
  statement when the file was generated. The report counts whether it
  names the identifier's line (agree) or another (disagree: it goes stale
  as the script is edited; a converted corpus game, below, has stale
  comments on about half its blocks). When the identifier names no
  statement, the comment is the fallback, taken only when the statement
  on that line is the one Ren'Py commented inside the block (`    #
  e "Hello."`), so a stale comment never gives a line another line's
  translation. The paragraphs of a triple-quoted string share its line:
  a comment naming it is taken for the paragraph the identifier names,
  else the one whose code Ren'Py commented inside the block.
- **Changed English kept as stale.** A block whose identifier names no
  statement because the English changed since the translation was made
  is kept when the line its comment names is safely the same line: the
  statements Ren'Py commented inside the block hash to the block's
  identifier (so they are the code it was made from), the identifier's
  label is the label of the statement on that line now, and the old and
  new say statements have the same speaker. Its translation is written
  with `from` the hash of the old English (the commented say statement
  read as the converter reads say text), so the validator and
  `tools/translations.py status` report it stale and a translator can
  update it. A block for the current English of the same line wins over
  a stale one, wherever each sits. Anything less certain stays unmatched.
- **String blocks**, `translate <language> strings:`, `old`/`new`
  pairs: a menu's choices become its route labels, its caption the
  decision's prompt (a say menuitem's prompt comes from its dialogue
  block, above, and a prompt the converter supplied, "What happens
  next?", is the language's own words; item 9o3), the lines the
  converter makes of choice text (an
  empty choice, a one-choice menu, a route opening with a nested menu,
  each by the whole choice however long, item 9o3i)
  and the choices named inside condition labels theirs, the speakers'
  names (the manifest's `speaker`, the
  `Character` name) their translations, and the manifest's `title` and
  `version` theirs, each matched with runs of spaces read as one. A
  translated prompt of 200 characters or more, a label of 120 or more, a
  title over 200 or a version over 40 is skipped with a warning, except
  the prompt of a caption over 199 characters (or a say menuitem's),
  whose translation is cut as the prompt is, its text tags whole (item
  9o3f), the line before the menu, where there is one, having it whole
  (item 9o3d), and the label of a choice over 119 characters, looked up
  by the whole choice and cut as the label is (item 9o3h); an empty
  `new` is no translation.
- **Speakers' names.** A `define x = Character(...)` (or
  `DynamicCharacter(...)`) gives the speaker's display name from its
  first positional argument or `name=`, a string literal, plain or
  wrapped in Ren'Py's translation markers: `Character("Ana")`,
  `Character(_("Ana"))`, `Character(__("Ana"))`,
  `Character(name=_("Ana"))`. The wrapped name is the text a `strings`
  block translates, so its translation becomes the language file's
  speaker name. A call written over several lines is read whole. A
  dynamic character, `DynamicCharacter("var")` or `Character("var",
  dynamic=True)`, names a variable whose value Ren'Py shows: its name
  reads `[var]`, as `Character("[var]")` does. A name that is only an
  interpolation, `[var]`, shows the variable's value where the line is,
  filled as any interpolation (Variables in text, above), and no
  `strings` block translates it. An
  expression starting with such a literal, `Character("Ana" + x)` or
  `Character(_("Ana") + x)`, gives the literal, `Ana`, as before item
  9b. A name the converter cannot read (any other expression, `None`)
  leaves the speaker as the variable's name, as before.
- **Replaced pictures** (docs/plan.md Phase 61 items 6 and 6b). Every
  other file under `tl/<language>/` is a per-language file
  replacement: Ren'Py's loader opens `tl/<language>/<path>` in place of
  `<path>` under `game/` while that language is chosen
  (`get_prefixes` in `renpy/loader.py` tries each of
  `config.search_prefixes` under `tl/<language>/` first; a name is
  matched lower case and NFC-normalised, among loose files and every
  archive's members alike),
  for any file: pictures, movies, sounds. For each picture the manifest
  shows (an image item's file, an animation frame, a layer's picture on
  any item, since Kinetic 1.20.0: a sprite, a `layeredimage` part) that
  a replacement
  under `tl/<language>/` (loose or archived, in any case) replaces, the
  replacement ships through the same asset pass as the base picture
  into `lang/<tag>/media/`, and the language file's `files` maps the
  base picture's shipped path to it
  (docs/content-format.md, "Per-language pictures"); its build ledger
  `media` entry is keyed by that path, with the replacement as its
  source, so `kinetic media rebuild` makes it again. A replacement with
  the base picture's bytes ships nothing. A layer's picture and its
  replacements are trimmed to one box (Sprites and layered images,
  above), and the summary's `pictures shipped` counts them with the
  rest. fixtures/renpy_demo's German
  folder replaces three: `tl/de/data/bg-room.png` for the room the script
  names `data/bg-room.png`, `tl/de/walk_lake.png` for the lake
  button's picture, which the screen names `walk_lake.png` and which
  plays `images/walk_lake.png`, and `tl/de/data/note.png` for the note
  the film night shows as a layer on black (`black-134`).
  The replacement is the one Ren'Py's loader opens (docs/plan.md Phase
  61 item 6b), found by the name the script or `image` definition wrote
  (an ATL frame's included): for each of `config.search_prefixes`
  (Ren'Py's default `[""]`) and then the `images/` folder a picture
  loads from, the loader tries `tl/<language>/<prefix><name>`, then
  `<prefix><name>`, and stops at the first file found. So a script
  naming `x.png` that plays `images/x.png` takes `tl/<language>/x.png`,
  else `tl/<language>/images/x.png`; one naming `images/x.png` takes
  only the latter. A picture named by several names tries each name's
  paths in the order the walk met the names. An image Ren'Py defines
  from the `images/` folder (`scene x` showing `images/x.png` with no
  definition) loads by that path, so only `tl/<language>/images/x.png`
  replaces it; any other picture the converter found by no name it
  keeps (the implicit image index) takes the replacement at its own
  path. A literal list assigned to `config.search_prefixes` (`define`,
  `$` or an `init python` block; the last one in file order) replaces
  the default; any other line naming it is reported and the default
  assumed. The rest are not shipped and counted by kind, their paths
  in the ledger: a replaced video or sound (the folder replaces
  pictures only), a picture no shipped
  picture reaches first (nothing the manifest shows comes from it, or
  an earlier path replaces that picture), any other file (fonts,
  scripts' data). With several projects, each project's `tl/`
  replaces its own pictures, and of two replacements of the same
  shipped picture the earlier project's wins (the later counted as
  "replaced already by an earlier project"). A language that gets no
  language file (no translated string) ships no pictures. The
  replacements are never story flow or image names: `tl/` is left out
  of the script walk, whatever `--files` says, and out of the implicit
  image index.
- **Ignored and counted**: `translate <language> style` blocks (fonts:
  Kinetic draws with system fonts) and `translate <language> python`
  blocks. A compiled `.rpyc` with no `.rpy` beside it (loose or in an
  archive) is not read, and counted.

Each translated string records `from`, the hash of the manifest's base
text (or of the old English, for a block kept as stale), so the
validator can tell a stale one. The manifest gains `languages`, the
tags of the language files written, sorted. Its `language` stays absent
(English), since a Ren'Py project does not say which language its
script is in, unless `--base-language TAG` names it: a game written in
Japanese that ships `tl/english` converts with `--base-language ja`,
the manifest says `"language": "ja"`, a `tl/` language whose tag is
`ja` (`tl/japanese`, an older copy of the script) is skipped with a
warning, and `tl/english` (or `tl/en`) becomes `lang/en.json` like any
other language. TAG is a BCP 47 tag, written in canonical casing
(`--base-language PT-br` gives `pt-BR`); a malformed one is a usage
error. When the game has `voice` statements
the converter turned into recorded voice lines, every language file
says `"keepOriginalVoice": true`, as Ren'Py plays the original voice
under a translation. A language with no translated string gets no file.
The files are written before the schema copy, so the folder gets
`lang.schema.json` and each file opens with `"$schema":
"../lang.schema.json"`.

### Language names and tags

A language is known by its Ren'Py name, the name in its `translate`
statements (by convention the `tl/` folder's name), mapped to a
canonical BCP 47 tag:

| Ren'Py name | Tag |
| --- | --- |
| a code, `de`, `fr`, `ja`, `ko`, `ru`, `pl`, `tr`, `it`, `es`, ... | itself |
| a code and region, `ptBR`, `ptPT`, `pt_BR`, `zh-TW` | `pt-BR`, `pt-PT`, `pt-BR`, `zh-Hant` |
| `zh`, `zhCN`, `zhSG`, `chinese`, `schinese`, `SimplifiedChinese` | `zh-Hans` |
| `zhTW`, `zhHK`, `tchinese`, `TraditionalChinese` | `zh-Hant` |
| `esLT`, `esLA`, `latam`, `SpanishLatinAmerican` | `es-419` |
| `brazilian`, `PortugueseBrazil` | `pt-BR` |
| `english`, `french`, `german`, `spanish`, `russian`, `japanese`, `korean`, `italian`, `polish`, `turkish`, `portuguese`, `ukrainian`, `czech`, `dutch`, `indonesian`, `vietnamese`, `thai`, `arabic`, `hebrew`, `greek`, `hungarian`, ... | `en`, `fr`, `de`, `es`, `ru`, `ja`, `ko`, `it`, `pl`, `tr`, `pt`, `uk`, `cs`, `nl`, `id`, `vi`, `th`, `ar`, `he`, `el`, `hu`, ... |

Names are matched without regard to case, and long names written
together (`SpanishSpain`, `chinese_simplified`) as one word. A code is
accepted only for a known ISO 639 language, so a typo is not taken for a
tag. The whole table is `LANGUAGE_NAMES`, `SQUASHED_NAMES` and
`KNOWN_LANGUAGES` in the module. `None`, Ren'Py's untranslated
placeholder, and `__pycache__` (Python's cache, found in some archives)
are skipped silently. An unknown name is skipped with a
warning naming it and `--language-map NAME=TAG` (repeatable), which
gives its tag and also overrides the table (`--language-map
klingon=tlh`, `--language-map zhCN=zh-Hant`); a malformed TAG is a usage
error. A name whose tag is the base language (`english`, or the
`--base-language` tag) is skipped with a warning. When several names give one tag (an older translation
named `German` left beside the current `de`), the one a `tl/` folder is
named after wins, then the one with more dialogue blocks, and the rest
are skipped with a warning.

### The report

The run summary gains, after the sound's lines, the warnings and then a
line per language file written and per language skipped, and per
language: its dialogue blocks matched to items (and of those, through
the comment alone), those kept as stale, those for lines the walk made
no item of (inside a skipped block, a dropped item, a file the walk did
not read), `pass` or empty, and unmatched (with up to five by
`file:line` and identifier); the identifier and comment agreements and
disagreements (up to five examples); the strings used of those read;
the blocks of several lines joined, duplicates, translations equal to
the base text and, when there are any, items of `extend` lines with a
part untranslated; the coverage in the words `tools/translations.py
status` uses (its stale count the translations kept as stale); the
ignored style blocks and python blocks; and, for a language with
replacement files, one line of what became of them (pictures shipped,
pictures the same as the base picture, and those not shipped by kind,
their paths in the ledger's `not_shipped`):

```text
translations: 2 language file(s) written (de, zh-Hans); skipped: klingon (unknown name)
  de (tl/de): dialogue blocks 13: matched to items 9 (by comment only 1), kept as stale 0, lines not in the story 2, pass or empty 1, unmatched 1; identifier and comment: agree 11, disagree 0, no comment 0
    strings used 4 of 5; several lines joined 1, duplicates 0, same as the base text 0; coverage de: 12 of 28 strings (42.8%), 0 stale, 0 unchecked; ignored: style blocks 1, python blocks 1
    replacement files 1: pictures shipped 1, same as the base picture 0; not shipped: videos 0, sounds 0, pictures the story does not show 0, other files 0
    unmatched: game/tl/de/script.rpy:77 (inside_deadbeef)
```

The ledger's `translations` holds the same counts per tag
(`languages`, with `pictures_shipped`, `pictures_same` and
`not_shipped`, kind -> paths: `videos`, `sounds`, `pictures`, `others`,
and, when there are any, `unreadable`, `unwritten`, of a language that
gets no file, and `shadowed`) and the names
skipped (`skipped`).

Not read: compiled-only `tl/` scripts, the lines of compiled-only game
scripts (no identifiers are computed from a `.rpyc`), and translations
of statements the converter itself does not make items of. Run
`.venv/bin/python tools/translations.py status <folder>` for each
language's coverage afterwards, and `export` to hand a language's
missing lines to a translator (docs/translating.md).

### Real check

A converted corpus game ships `tl/` folders for 14 languages (and
`None`), and in them blocks under 12 more names: a lowercase twin,
`eslt`, and 11 older names (`German`, `SpanishSpain`, ...). Read
without its media (the parsing and matching layer called directly, the
walk given every script under `game/`), each of its 14 current languages
(`de`, `es`, `esLT`, `fr`, `it`, `ja`, `ko`, `pl`, `ptBR`, `ptPT`, `ru`,
`tr`, `zhCN`, `zhTW`) has 4,316 dialogue blocks (4,318 for `zhCN`), and:

- identifiers name a statement for 4,314 (99.95%); the other two
  translate lines whose English has changed since, and are left out
  (their comments point at other statements now);
- the comment names the identifier's line for 1,450 blocks, another
  statement's line for 1,694 and no statement's first line for 1,170:
  the script was edited after the files were generated (1 to 62 lines
  off);
- the walk made 641 text items, and the 571 that are dialogue are
  translated in every one of the 14 languages (88.5% of the 645 strings
  the validator would count, the rest being 70 strings of code the walk
  took for lines and the 4 speakers);
- 3,978 of the 4,316 computed identifiers also name the game's own voice
  files, which its `config.auto_voice` names by the same identifier.

`eslt` and 10 of the older names were skipped as duplicates of current
languages; `SpanishSpain` (59 old blocks, 33 matched) became `es-ES`.
No menu strings were used: the game's menus are not detected as
decisions.

Read again with item 9b's changes (2026-11-17), the same way:

- its two `_()`-wrapped `Character` names (`define a =
  Character(_("..."))`) are now the speakers of their 15 lines, and the
  `strings` blocks translate both in each of the 14 current languages
  (in five of them into another script). The other two speakers, 530
  lines, are `Character("[var]")` interpolations, kept literal and not
  translated. Coverage is now 573 of the 645 strings (88.8%) in each
  current language;
- of the two blocks per language whose English changed, one passes the
  stale checks, but every language also has a block for that line's new
  English, which wins; the other's comment names a line spoken by
  another speaker now, so it stays unmatched. None is kept as stale;
- the game has no `extend` lines.

Translations inside archives (read-only, 2026-11-17): 41 of the corpus's
`.rpa` archives hold `tl/` members. In one corpus game whose
scripts and eight languages are all inside one archive, each language's
23,195 to 24,405 dialogue blocks and about 1,040 strings are read, and
the identifiers computed from the 68 archived scripts name a statement
for 19,284 blocks in seven languages (18,360 in the eighth); the rest
name no statement of these scripts (not examined further). Its
`tl/__pycache__` is skipped. In
another, every `tl/` block translates Ren'Py's template script, not the
game's, so none names a statement, as expected.

## Media tools

Since docs/plan.md Phase 25 every extraction runs with the pinned media
tools: run `.venv/bin/python tools/setup_media_tools.py` once per
checkout before extracting, and `kinetic-extract` refuses to start
until its golden-hash self-test passes (converter/README.md, "Pinned
media tools"). Lossless JPEG XL now comes from libjxl inside imagecodecs
instead of a system `cjxl`. The Results below predate this: they ran
with the system ffmpeg 6.1.1 and `cjxl` 0.10.2, so their shipped bytes
are not the pinned tools' bytes.

## Results

One subsection per sampled game. The first pass ran five slices
(2026-10-31) and recorded five extractor bugs; the same five slices were
then re-extracted with the fixes in (same commands, same slice
parameters, output under `.tmp/slice2-*`) and their entries below carry
the new numbers, marked FIXED. Game D keeps its earlier smoke note (not
re-run). Every slice ran the same three commands:
the `kinetic-extract` line quoted per game,
`tools/validate_content.py <out>`, and
`node player/scripts/play-folder.mjs <out>` — a walk driver that copies
the built player bundle into the folder (the folder's own `manifest.js`
always wins), loads `index.html` over `file://`, reads the item count
from `window.KINETIC_MANIFEST`, presses space across the whole manifest
and reports which surfaces decoded (image `naturalWidth > 0`, a
`<video>`, or the notice), how many overlay lines it saw, and every
console or failed-request error. It exits 0 only when the console stayed
clean and each media file the manifest names has painted.

The first pass found that a visual whose name has no `image` definition
kept its item with a placeholder file name the folder never ships, so
the validator failed it and the browser logged `ERR_FILE_NOT_FOUND` per
item — while a folder that dropped all such items was invalid because
the schema demanded at least one item. All five recorded bugs are fixed
in the converter and the tools (with pytest coverage, and player
machine/render tests for the empty state):

- BUG 5 FIXED — implicit image registration, like Ren'Py's own
  (`kinetic_extract/images.py`): an index keys every image/video file
  under `game/` recursively by its path-without-extension and by its
  basename, and answers `.rpa` members the same way through
  `AssetArchives.candidates`; explicit `image` defs win over it. A
  scene/show name resolves exact key → path-with-directory key →
  basename key; an ambiguous basename takes the first candidate in
  sorted order and the item's ledger note says so. This is what binds
  game A's and game B's loose `images/` files (names with spaces
  included) and game E's archive members. A patch overlay whose assets
  live in another package (the game C entry) still answers nothing — cross-dir lookup is out of
  scope and recorded below as an honest empty.
- BUG 1 FIXED — an item whose visual resolves nowhere is dropped (the
  ledger reports `droppedUnresolved` per statement), never shipped as
  a missing-file placeholder; the lines under a dropped visual drop
  with it, because a `text` item needs a visual. (Since docs/plan.md
  Phase 60 item 9n those lines are kept over the picture before them,
  `unresolvedVisual`; only a line with none before it drops.) The schema now accepts
  an empty `items` array (`minItems: 0`, docs/content-format.md), the
  player renders a clean no-content state for an empty manifest, and
  `play-folder.mjs` reports `items: 0` with `errors: []`.
- BUG 2 FIXED — `image X = Movie(play="file.webm")` registers under the
  clean key `X` (`_split_image_def` cuts the key at the `=`; the value
  keeps its parens and `def_value_target` reads the play file), and a
  scene referencing `X` yields a VIDEO item with that file, real
  `durationSeconds` via ffprobe, shipped video and poster.
- BUG 3 FIXED — the speaker regex accepts the no-space `al"..."` /
  `bo"..."` form; those lines are dialogue now, not "unrecognized
  statements".
- BUG 4 FIXED — a `game` dir reached through a symlink parses: ledger
  rels are computed against the `game` dir itself (the old
  `twin.resolve().relative_to(project_root.resolve())` at parser.py
  raised `ValueError` there), with `os.path.realpath` on both sides as
  the fallback. The game C run below re-ran through a corpus symlink
  with the same clean result.

### Image policy sample (Phase 25 item 25.5)

Done (2026-11-02). The converter's own image decision
(`assets.decide_image_ship`, the 25.5 policy, pinned Pillow 13.0.0 and
imagecodecs 2026.10.10 / libjxl 0.12.0, effort 9, one thread) ran over
417 images copied from the corpus into `.tmp/25.5/sample/`: every Nth
file in sorted order, gui folders left out. Game D supplied 200 of
its 1441 `.webp` (WebP-heavy: 1440 of the 1441 are lossy VP8, none
animated, 4 with alpha), game B 60 of 481 `.png` and all 37 `.jpg`,
game A 60 of 1006 `.jpg`, game E 60 of the 13 436 images in
`images.rpa`.

| Source format | Images | JXL shipped | Before | After | Saved |
| --- | --- | --- | --- | --- | --- |
| JPEG (recompression) | 149 | 149 | 93.84 MB | 72.03 MB | 23.2 % |
| PNG (lossless pixels) | 66 | 66 | 70.29 MB | 37.80 MB | 46.2 % |
| WebP, lossy (lossless pixels) | 202 | 0 | 71.92 MB | 71.92 MB | 0 % |
| All | 417 | 215 | 236.05 MB | 181.75 MB | 23.0 % |

Per game: game B PNG 46.3 %, JPEG 14.4 %; game A JPEG 23.0 %; game E
JPEG 25.4 %, PNG 43.1 %; game D 0 %.

Fallbacks, all 202 of them lossy WebP kept because the exact JXL was
bigger: the lossless JXL of a lossy WebP's decoded pixels is 2.0 to 6.7
times the WebP (median 4.6). The four `.tmp/f-slice` WebPs
(game F) went the same way (2.5 to 2.6 times). Every
JPEG's recompression rebuilt the original bytes exactly, so none fell
back. No lossless WebP turned up in the corpus; the lossless route is
covered by the converter tests.

ICC profiles: 147 sampled images embed one (101 JPEG, 43 PNG, 3 WebP),
all sRGB (`GIMP built-in sRGB` in game B's PNGs, `sRGB
IEC61966-2.1` in the JPEGs) except one Adobe RGB JPEG. A JPEG keeps its
profile through recompression. For the pixel route the converter
converts the image's own pixels from the profile to sRGB, and when
nothing changes (true for all 46 PNG/WebP here) it drops the profile and
records `iccProfile` on the `jxl` step. A first run that kept every
profile-carrying original saved 21.6 % on PNG instead of 46.2 %.

Cost: the lossy-WebP attempts are the expensive part, about 27 s per
2560x1440 image single-threaded, 5452 s of CPU for 202 images that all
fell back, against 31 s for the 149 JPEGs. A full game D run would spend
about 11 hours trying JXL on its 1441 lossy WebPs before keeping them
all. Item 25.5b therefore stops trying lossy WebP: it ships unchanged
with no decode, reason `lossy WebP: exact JPEG XL is always larger`.

### Game A: `.app` with `.rpy` sources

Done (2026-10-31, bug-fix re-run; supersedes the first pass).
`kinetic-extract <corpus>/…/<game A>.app .tmp/slice2-a --files
script.rpy --label <a video stretch's label> --max-items 6` →
exit 0: 6 items (video 6), 6 media shipped, resolution 1280x720
(default — the shipped surfaces are all videos, nothing measured as an
image). Validator exit 0. Play: all 6 video surfaces decoded, 0 overlay
lines (this stretch carries no dialogue), console clean, exit 0.

This entry now proves BUG 2 end to end: the six sliced scenes are
exactly `image NAME = Movie(play="NAME.webm")` definitions — the ids
come out clean (`beach-00686-001`, not `beach 00686 = Movie(play…`),
each item is a VIDEO item with the game's own
`images/beach 00686.webm` (spaces in the names are no problem), its
ffprobe duration, and a poster. Ledger for the run: 52 unrecognized
statements (down from 1854 — BUG 3 turns the `al"..."`/`bo"..."` lines
into dialogue), 42 unsupported (`stop music`, `play music "…"`), 9
`hide` skipped, 3 `menu unsupported`; no `image not defined` and no
`droppedUnresolved` entries remain — BUG 5's index answers the other
scene names from the loose `images/` dir.

Control run re-run: `--files screens.rpy --max-items 6` → exit 0, 0
items, validator exit 0 (the empty `items` array is valid), and
play-folder reports `items: 0` with `errors: []` — the "all scenes
dynamic" case is a clean empty pass now, the player showing its
no-content notice (BUG 1 + schema), not a validator failure.

### Game B: `.app` with numbered `.rpy` story files

Done (2026-10-31, bug-fix re-run; supersedes the first pass).
`kinetic-extract <corpus>/…/<game B>.app .tmp/slice2-b --files
<part>0.rpy --label start --max-items 6` →
exit 0: 6 items (image 6, two carrying their first dialogue line), 4
media shipped (three `scene bg black` refs deduped onto one file),
resolution 1920x1080 (most common source image size — real pixels now,
not the default). Validator exit 0. Play: 4 of 4 distinct images
painted (`naturalWidth` 1920), 3 overlay lines, console clean, exit 0.

This is BUG 5's home turf: the game has no `image` statement at all,
and `show title1`/`scene bg black` now resolve through the implicit
index to `images/title1.png`/`images/bg black.png` — the name-is-the-
file-stem case is exactly the path-with-directory/basename key lookup,
and three of the six shipped as lossless JXL (smaller, verified).
Stale twins behaved as designed: ledger `rpycIgnoredTwins` records
`game/<part>0.rpyc` with `game/<part>0.rpy` kept. Ledger for the
run: 33 `menu unsupported` (this game branches a lot), 22 unrecognized
statements (`if cond == True:` and `else:` block heads), `jump` follow
notes. The first pass also turned `show screen hud` into a visual
(`screen-hud-001`); a `show screen` should still be reported and
skipped the way `show layer` is — an open follow-up, not re-run here.

### Game C: a patch overlay (a1)

Done (2026-10-31, bug-fix re-run; supersedes the first pass). Same
scratch copy as the first pass (the patch dir holds four
`.rpy`/`.rpyc` pairs and no `game/` directory):
`cp -R "<corpus>/…/<game C patch>/a1" .tmp/c-src/game`, then
`kinetic-extract .tmp/c-src .tmp/slice2-c --files <script>.rpy --label
<label> --max-items 6` → exit 0:
0 items, 0 media shipped. Validator exit 0. Play: `items: 0`,
`errors: []`, exit 0 — the player's no-content state, clean.

An honest empty, stated plainly: the patch's assets all live in the
main `.app` (its `game/images/a1/<place>/…`), the converter
resolves inside the input `game/` directory only, so no visual in the
sliced flow answers anything and the ledger carries 409
`droppedUnresolved` notes. BUG 1 drops each such item, and its
dialogue lines with it — a `text` item needs a visual — so the first
pass's "6 overlay lines over one placeholder image" became this empty
folder rather than a validator failure; the patch's own three defs are
`image <name> = Movie(play="/images/a1/<place>/<folder>/<name>.webm",
pos=…, anchor=…)` lines, which BUG 2 now registers
under clean keys, but their project-rooted play paths name no file the
patch directory contains. Cross-package (overlay → main game) asset
resolution would be new scope; it stays recorded here as the reason
this entry is empty, not playable content.

BUG 4 re-check, no copy needed any more: `ln -s "<corpus>/…/a1"
.tmp/c-link/game; kinetic-extract .tmp/c-link .tmp/slice2-c-link
--files <script>.rpy --label <label> --max-items 6` → exit 0,
same ledger shape. The old `parser.py` `ValueError` for a symlinked
`game` dir is gone; the corpus was not written to either way. Ledger
for the run otherwise as before: 38 unrecognized, 16 unsupported,
9 `menu unsupported`, two `jump`s followed linearly, one cross-file
`call`.

### Game D: compiled-only `.app`

Done (2026-10-31, unrpyc item smoke). 12 `.rpyc` decompiled via the
vendored unrpyc (no `.rpy` present). `--max-items 8` yields 8 items
(5 image, 3 text), 0 media shipped: scene names are dynamic refs with no
`image` defs, so assets are unresolved. Skips logged are unrecognized
`play/stop sound|music` (925 total), unsupported statements (214), `menu`
(7), image-not-defined (5). Sources recorded in ledger `rpycSources`.

(2026-10-31: not re-run this round — its zero-media outcome is exactly
the BUG 1/5 pair now fixed, and the decompiled-script path with implicit
resolution against a loose `images/` dir is covered by the CLI test in
`converter/tests/test_rpyc.py` on the checked-in `credits.rpyc`.)

### Game E: archive-only `.app`

Done (2026-10-31, bug-fix re-run; supersedes the first pass).
`kinetic-extract <corpus>/<game E>.app .tmp/slice2-e --files
scripts/<part>.rpyc --max-items 6` → exit 0: 6 items (image 2, text
4), 2 media shipped, resolution 1920x1080 (most common source image
size). Validator exit 0. Play: both images painted (`naturalWidth`
1920), all 6 overlay lines, console clean, exit 0.

The binding the first pass found missing is now made the way Ren'Py
makes it: `scene street night 1` has no `image` definition anywhere
(that stays true — the name is built at runtime), and BUG 5's index
answers it from `images.rpa`. The ledger assets read
`rpa!images/EP2/street night 1.jpg` / `… night 2.jpg`, the members
extracted through the usual cache and shipped by the normal asset pass
with their `rpa` provenance notes. `--files` is still what keeps a
slice of this game small: `script_entries` finds 1494 script members,
all `.rpyc`, and the script came out of the archive (ledger
`rpaScriptSources`: `game/scripts.rpa!scripts/<part>.rpyc`). Ledger
for the run keeps its shape: 67 unrecognized statements (mostly
`play music <track> if_changed …`), two cross-file `call target`
notes, 2 `menu unsupported`; no `image not defined` left.

### Game F: `.zip` release

Done (2026-10-31, bug-fix re-run from the same scratch dir; supersedes
the first pass — the unpacking itself, 9 of 9332 entries, stands).
`kinetic-extract .tmp/f-slice .tmp/slice2-f --files script.rpy
--label kinetic_slice_pose07 --max-items 4` → exit 0: 4 items (image 2,
text 2), 2 media shipped, resolution 1280x720 (most common source image
size). Validator exit 0. Play: 2 of 2 images painted (`naturalWidth`
1280), all 4 overlay lines, console clean, exit 0.

The four items changed shape, not health: BUG 3 makes the `al"..."`
lines dialogue, so the 4-item budget is two poses plus two dialogue
lines instead of four poses. Both still ship `decision: preserve` with
`jxl round-trip failed: kept original` — the lossless-JXL route
declines these `.webp`, the originals go out as `.webp`, Chromium
decodes them at full size. No `.jxl` or MKV file reaches the player
here either; this game's `.mkv` cutscene is a `renpy.movie_cutscene`
python call, which the parser does not see.

The unpacking finding from the first pass is now closed by BUG 5. The
defs read `image pose07 = "pose07.webp"` while a faithful unpack puts
the files at `game/images/pose07.webp`; re-running the faithful shape
(the copy-dir run `.tmp/slice2-f-faithful`) resolves the def's
missing file through the implicit basename key and ships 2 of them,
validator exit 0 — no def-pointing copy needed any more.

The 6-item run from the same start re-ran too
(`.tmp/slice2-f6`): exit 0, 6 items (image 2, text 4), 2 media,
validator exit 0, play 0 (both painted, 6 overlay lines). The
first pass's two definition-less placeholder items
are dropped now (BUG 1), the 15 096 unrecognized statements were mostly
the no-space dialogue style and are gone (96 remain), the 195
`hide skipped` stand.

Two facts from the first pass still hold and cost no re-run: the file
has 197 labels all before line 2061 (the story is one ~36 000-line
`label start`, first defined visual at line 3837), so `--label` is the
only way in — the slice start was pinned by inserting
`label kinetic_slice_pose07:` at that line in the scratch copy, corpus
untouched.
