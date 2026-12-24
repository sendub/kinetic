# Approaches

The candidate designs, built from the shape files, and a proposed order of
work.

## The model every approach needs

A free-roam game is a set of scenes. Each scene has an entry (a label, an
arm of a label, a screen action's target), a gate (a condition over the
game's variables) and effects (the assignments it makes, the scenes it
registers). The game's variables fall into classes, and the class decides
what the converter does with each:

| Class | Examples | Treatment |
| --- | --- | --- |
| Clock | time slot, day, weekday, delays, cooldowns | simulated; never a choice ([waiting-gates.md](waiting-gates.md)) |
| Progress | counters, quest steps, done flags, seen counts | simulated; they give the order ([hidden-chains.md](hidden-chains.md)) |
| Resource | money, points, energy, grind-fed stats | assumed sufficient ([accumulated-values.md](accumulated-values.md)) |
| Disposition | stance, morality, corruption from the reader's picks | versions, a policy, or a decision ([accumulated-values.md](accumulated-values.md)) |
| Switch | exclusive route per arc, factions, entries | decisions with `follows` ([route-switches.md](route-switches.md)) |
| Random | encounter chances, pools, minigame outcomes | unrolled or fixed ([random.md](random.md)) |
| Setting | content toggles, persistent data, editions | converter options ([settings-and-editions.md](settings-and-editions.md)) |
| Cosmetic | outfit, weather, makeup, hygiene | fixed to the simulation's value |

A converter can guess most classes from how a variable is used (only
rises and set once per value: progress; changed by menu picks: disposition;
set from `renpy.random`: random; read only to pick pictures: cosmetic) and
takes the rest from a hints file.

## How the converter learns the model

- **A. Static analysis.** Read scripts, screens and data files: literal
  screen actions and their conditions, computed label names matched
  against the defined labels, condition strings through a small
  evaluator, and adapters for the frameworks the corpus repeats (event
  objects, run-time hooks, data-file rooms). Explains every placement and
  runs offline; fails where logic is arbitrary Python.
- **B. Recording.** Run the game's bundled engine headless with a click
  and menu policy, as the hand conversion did, and convert the trace.
  Handles any engine; needs stand-ins for each custom screen, launch
  handling for each Ren'Py version and running a game's code, and covers
  only the paths the policy took.
- **C. Both.** Static analysis first; recording for a game whose engine
  defeats it, writing the same scene list.

## How the story is laid out

A simulation plays the model: it starts from the state after the
prologue, picks a ready scene by an interleaving policy
([any-order-sets.md](any-order-sets.md)), applies its effects, advances
the clock when nothing is ready, and appends the scene's items. It forks
only at real choices: the game's own menus (converted as today), route
switches and disposition versions. Forks that reach the same later state
rejoin. Everything it drops or never reaches is reported with the reason
([reader-and-checks.md](reader-and-checks.md)).

## What the format becomes

- **1. Unfolded, as now** (the user's position). The output uses today's
  decisions, rejoins, shared spans, `returnTo` and `follows`. No hub, no
  state; every control and check works as for any story. Gaps: the
  branch map draws versions as one line with forks, not lanes
  ([prerequisites.md](prerequisites.md)), and options the game disables
  by money, offered to everyone.
- **2. A hub in the format.** A set of scenes read in any order, each
  once, with the map showing them. Keeps the reader's freedom, which the
  survey found changes almost no text, and reopens every controls
  question ([reader-and-checks.md](reader-and-checks.md)).
- **3. Story state in the player.** Exact for disposition values and
  disabled options; the player becomes a game engine for gates, and every
  jump has to rebuild state.

The survey points to 1, with 2 kept for a game whose order really matters
and 3 for disposition values if versions and policies read badly.

## The hints file

A JSON file beside the game, as `--condition-names` and `--values` are
today. Settled 2026-12-16: it may say only these, each changing one
mechanical thing; any other key is refused, named, and it gives no full
scene order:

- the entry: start state, questionnaire answers, which earlier episode or
  build a later one goes on from, which earlier episode's decision a later
  episode's question follows;
- settings: the value of each content toggle and edition flag;
- variable classes the converter guessed wrong;
- interleaving: one chain at a time instead of by story day, and pins
  ("this scene after that one");
- single scenes to keep or drop, and the outcome a pool or minigame
  takes;
- prompts and option labels for decisions the converter makes itself;
- versions of a global switch to drop;
- which framework adapter to use;
- an opt-in branch rule: a menu becomes a decision only where its
  options show different pictures.

Reader-fed values take no policy here: they get a decision at each
threshold ([accumulated-values.md](accumulated-values.md)).

## Proposed order of work

1. **Source coverage report.** For a converted folder and its game, every
   say line placed, dropped (with the reason) or unreached. It measures
   every later step and the corpus, and helps today's converter too.
2. **Literal screen hubs.** Follow literal `Jump` and `Call` actions on
   screens the story shows, with their conditions; visit-all sets in one
   canonical order with order-aware lines resolved. Converts most of the
   11 partly free-roam games and the simplest full ones.
3. **The simulation.** Scene units (labels and label arms), gates and
   effects, variable classes, the clock, resources assumed met, ladders,
   empty visits dropped, computed label names, condition strings, the
   interleaving policy, and the hints file. Converts the free-roam games
   whose gates are in Ren'Py script and screens.
4. **Framework adapters.** Event-object frameworks, data-file rooms, and
   the run-time hook engine that the hand-converted game and its sibling
   use.
5. **Switches and versions.** Global switches as one merged layout,
   version-only scenes following the switch, in today's format.
6. **Recording**, if a game the user wants defeats static analysis.

Steps 1 to 3 may be one phase; 4 to 6 later phases. The hand-converted
game needs steps 1, 3, 4 and its hints file, and its curation stays the
user's ([hand-converted-case.md](hand-converted-case.md)).

## What Phase 68 built

The phase took approach A, static analysis, with the unfolded story of
format 1. The order the stages run in is in
[docs/extracting.md](../extracting.md), "Free-roam games".

1. **Source coverage report**: built
   ([docs/extracting.md](../extracting.md), "Coverage of the script").
2. **Literal screen hubs**: built, with choices drawn as a screen
   ([docs/extracting.md](../extracting.md), "Screen hubs").
3. **The simulation**, the scene model, the variable classes and the
   hints file: built ([docs/extracting.md](../extracting.md), "The scene
   model", "The simulation by story day" and "Free-roam games: the hints
   file").
4. **Framework adapters**: one, for the run-time hook engine, used only
   when the hints file asks for it
   ([docs/extracting.md](../extracting.md), "Free-roam games: the
   run-time hook engine"). Event objects and rooms from data files have
   no adapter. Their scenes are found by following the label names
   through the game's code, and each is walked once after the story, not
   in the order the game would play it
   ([docs/extracting.md](../extracting.md), "Free-roam games: labels
   handed to the game's code").
5. **Switches and versions**: built
   ([docs/extracting.md](../extracting.md), "Decisions in the unfolded
   story").
6. **Recording**: not built. docs/future.md, "Recording the games static
   reading cannot order", has what the phase measured about it.

Not built either: formats 2 and 3, a hub in the format and story state in
the player.
