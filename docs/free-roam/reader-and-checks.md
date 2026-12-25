# The reader's controls and the checks

docs/future.md's "Free-roam stories" entry lists questions about the
reader's controls and the checks once a scene can be read twice. Which of
them remain depends on the approach.

## If the converter unfolds the story

The output is an ordinary Kinetic story: items in one order, decisions,
routes that end, rejoin, go back or follow earlier picks. No scene is read
twice, so the controls questions go away:

- The wheel walks back through items as now.
- Seen marks, Tab's skip, bookmarks, `e`, `u`, Play all routes and the end
  card work as for any converted story.
- `kinetic check`'s walk ends, as the story ends.

What remains:

- **Size.** A converted free-roam story can pass 200,000 items; a full walk
  takes 20 to 30 minutes an engine. A story unfolded from a larger hub,
  or with versions for a stance or a global switch, may be larger still.
  Sharded or resumable walks would help (docs/future.md lists this).
- **Coverage against the source.** The validator checks the folder, not
  the game. A converted hub game needs a report of every say line of the
  game and where it went: placed, dropped by a policy (grind, empty
  visit, repeat, toggle, gallery copy, dead code) or unreached (a gate
  the simulation never met). That report is how the user tells a policy
  loss from a bug, and how a corpus walk measures progress.
- **The order's reasons.** Why each scene sits where it does (the gate
  that held, the simulated day) helps an agent check an order against the
  author's hints and pin a scene that reads badly.

## If the format grows a hub

A hub (a set of scenes read in any order, each once, with the map showing
them) brings back the questions the entry lists: what the wheel does going
back through a hub, what seen marks and skip mean for a scene read on one
visit and not the next, which visit a bookmark restores, what `u` and Play
all routes do, and what the end card means when the story has no single
end. `kinetic check` and the validator need a coverage rule (each scene
once, bounded revisits, each gate state reached).

## If the player keeps story state

Every control that moves the reader (bookmarks, the branch map, the wheel,
`u`, a resume) has to rebuild the state at the place it lands, and a
checker has to walk state space, not a list of items.

## What Phase 68 built

Settled 2026-12-16: the converter unfolds the story, so the first
section applies and every control stays as it was.

- **Coverage against the source**: built
  ([docs/extracting.md](../extracting.md), "Coverage of the script"),
  and `kinetic report` prints it.
- **The order's reasons**: the build ledger's `hubs` lists the scenes a
  world played with the clock at each, and `scenes` the gates
  ([docs/extracting.md](../extracting.md), "The simulation by story
  day").

Not built: a walk split into shards or resumed. `kinetic check` with
`--start-at` and `--until` walks one span. A hub in the format and story
state were settled against.
