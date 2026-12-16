# Finding the scenes, gates and effects

Every solution in this folder needs three things for each scene: where it
starts, the condition that lets it play, and the state it changes. Today's
converter walks label flow from `start`; in free-roam games that reaches
15% to 35% of the lines, sometimes less.

## Where they hide

- **Screen actions.** Buttons, imagebuttons and hotspots with `Jump`,
  `Call`, `SetVariable` and `Function` actions, their conditions in the
  screen's `if` or `showif`. Readable statically, but a screen shared by
  every room (a `use` of a control bar) links everything to everything.
  Following only the literal targets on screens the flow shows lifts one
  game from 15% to 100% of its lines, and another from 35% to 99.5%.
- **Python navigation.** `renpy.jump(obj.label)`, `jump expression
  current_location.label`, move and click-door actions defined in Python.
- **Literal arguments to framework calls.** Event objects
  (`Event(label=...)`), registrations (`set_event(room, "label", day,
  slot)`), hooks attached to room objects. Readable, but only by a
  converter that knows each framework. Two corpus games share one
  developer's framework; two others share a map and time template.
- **Data files.** Rooms and their objects in JSON, quests in `.ini` files,
  conditions as strings run through `eval` (found in about 5 games). A
  small evaluator for those strings is needed.
- **Computed label names.** `"day" + str(d)`, `char + "_" + action +
  "_script"` (one game reaches 29 characters x 60 verbs this way). The
  candidates are the defined labels matching the pattern; `renpy.has_label`
  guards confirm them.
- **State that changes as the game runs.** Hooks added and removed,
  events registered inside a label that rebuilds the world on every time
  step (1,174 lines in one game).
- **Order-only meaning.** Opaque flag names, and flags set in one of 1,149
  files and tested in another.

## What the authors already wrote down

About 9 games carry their own statement of the intended order:

- An author-made linear mode: one series ships a "visual novel" mode in
  all four seasons that plays a list of day labels and reaches 70% to 82%
  of the lines, with bridging lines written only for it. Fixing its mode
  flag gives the author's own unfolding.
- Sandboxes re-cut by their authors as visual novels, with the hub code
  left behind.
- Hint tables (118 entries in one game), hint texts on every event, a
  journal, walkthroughs sold in an in-game shop, and bundled fan
  walkthrough mods.

These are the best check on an extracted order, and a hints file can
point at them.

## Static or recorded

- **Static analysis** reads the scripts, screens and data files, knows the
  common frameworks, and simulates the gates
  ([hidden-chains.md](hidden-chains.md)). It works offline, needs no
  game engine, and explains every placement. It fails where logic lives in
  arbitrary Python.
- **Recording** runs the game's own bundled engine headless with a click
  and menu policy and converts the trace, as the hand conversion did (a
  route runner of about 5,000 lines that loaded saves, clicked as the
  game's loop would and fixed 390 random draws in one episode). It handles
  any engine, but needs stand-ins for every custom screen and minigame,
  different launch handling for each Ren'Py version, and running a game's
  code, and it shows only the paths the policy took.

The two can share the simulation's output format: a list of scenes in
order with the decisions between them.

To settle: which the phase builds first.
