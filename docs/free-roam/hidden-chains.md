# Quest chains, ladders and progress counters behind a hub

The most common shape: under the map sits a story that only goes one way.
22 of the 25 free-roam games have one.

## What the corpus shows

The forms, from simplest to hardest to read:

- **One progress counter.** A whole-number variable that only goes up and
  is set once per value, from 0 to between 16 and 184 in the corpus. Each
  scene tests `counter == N` and ends with `counter += 1`. One game's
  whole story is such a counter under a life simulation.
- **A counter per chain.** One counter per character or storyline, each a
  ladder of 5 to 30 steps; 15 such ladders (about 130 steps) in one game.
  A step may test two chains' counters, as in "the second chain's step 4
  needs the first chain's step 6".
- **Quest objects.** Python objects or a quest log with literal ids, each
  naming its label, its conditions and the next quest. One game has 273
  literal event objects in 13 chains linked by a `next_event` field, with
  50 conditions across chains. Another has a 109-quest log over 5
  episodes.
- **Hooks registered at run time.** A scene, when it ends, attaches the
  next scene to a room's object with literal arguments: "when the reader
  clicks this door on a day after today, play that label". Only one or two
  hooks are live at a time in the simpler of the two games built this way,
  so the order of registration is the reading order. 2,548 registration
  sites in the larger.
- **Flags with no counter.** The order exists only as combinations of
  about 1,600 true/false flags set in one file and tested in another.
- **Seen-label gates.** A scene waits until the reader has seen a label N
  times (422 such tests in one game). The reading order answers them.

Cross-chain rules appear in most games: a scene needs several chains at
given steps, or the last chain to finish starts the next episode. One game
copies that barrier condition into the last scene of several chains, so
no single label shows it.

## Why it is mostly easy

Each step names what it needs and what it sets. A converter that knows
every scene's gate and effects can sort the scenes so each comes after
what it needs: a topological order of the unlock graph. Where several
orders are valid, the choice between them changes no text (see
[any-order-sets.md](any-order-sets.md)).

## Why it is sometimes hard

- The gate may sit in a screen's condition, a Python object, a data file
  or a string run through `eval`, not beside the label
  ([finding-the-graph.md](finding-the-graph.md)).
- A label may hold a whole chain: one 19,500-line label branches on a
  visit counter with `if counter == N` arms. The unit to place is the arm,
  so the converter splits such a label by its arms.
- The step order is right but the gate also needs a time slot, a day
  delay or a money threshold, which the converter must treat as met
  ([waiting-gates.md](waiting-gates.md),
  [accumulated-values.md](accumulated-values.md)).
- Save-migration blocks set the same counters to repair old saves, and
  read like gates ([settings-and-editions.md](settings-and-editions.md)).

## Candidate solution

Model each scene as a unit with a gate (a condition over the game's
variables) and effects (the assignments it makes). Simulate a
playthrough: start from the state after the prologue, repeatedly pick a
scene whose gate holds, apply its effects, and append its items. Clock and
resource conditions are treated as met (their own files say why). The
simulation stops when no scene is ready; scenes never placed are reported
with the gate that kept them out.

A converter can find spine counters itself: whole-number variables that
only increase, are assigned once per value, and appear in most gates. The
authors' own hint tables and walkthroughs list the same order, and serve
as a check ([finding-the-graph.md](finding-the-graph.md)).

## What Phase 68 built

Settled 2026-12-16: the simulation above, and it is what the phase
built. Scenes and their gates come from the scene model, a label with
arms split by its arms ([docs/extracting.md](../extracting.md), "The
scene model"). The simulation plays each once in the order they open,
waiting and grind passed, and a scene no state opens is reported as
`gate never held` with its gate ([docs/extracting.md](../extracting.md),
"The simulation by story day").

Not built: gates and next steps held in Python objects or a quest log.
Those scenes are walked after the story, in the order the code that
starts them is read ([docs/extracting.md](../extracting.md), "Free-roam
games: labels handed to the game's code"). Seen-label counts are not
followed either.
