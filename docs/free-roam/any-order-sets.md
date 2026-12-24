# Any-order sets and parallel chains

The freedom a hub gives is mostly the order of things that do not depend on
each other. Two forms: a small set the reader must finish before the story
goes on, and whole chains running side by side.

## What the corpus shows

- **Visit-all sets.** The story stops at a map, a laptop, a party or a
  task board until the reader has done every item, in any order; then an
  exit opens. Found in 12 games, mostly the partly free-roam ones, with 2
  to 11 items a set. One game's exit is locked until every activity is
  used up and plays escalating refusals if clicked early.
- **Parallel chains.** Each character or storyline is its own chain
  (see [hidden-chains.md](hidden-chains.md)), and the reader advances
  whichever they like. Found in nearly every free-roam game; 12 to 22
  chains in the larger ones.
- **One step per chain per day.** Many games let a chain advance at most
  once a day, so chains interleave by day whether the reader wants it or
  not.

## The explosion

Offering the order as reader choices multiplies the story with no change
in its text: 4 items have 24 orders, 11 items 39,916,800. Even counting
only distinct sets of what is done, a set of n items has 2^n states.
Kinetic's `returnTo` and `"return"` routes can already draw a visit-all
set as a choice the reader comes back to until every route is read, but
that rebuilds the hub the user wants gone.

## Where the order matters

- **Order-aware lines.** A scene tests whether a sibling is done and says
  a line about it ("you already talked to her"), or an intro names who
  came first. About 15 conditions in one game, 3 in another. The order
  changes these lines and nothing else.
- **Order-dependent outcomes.** None that lose content. In one game,
  which item came first decides only whether the story goes on directly
  or returns to the map once more, which unfolding drops anyway. In
  another, a finale's late or on-time version looks order-dependent but
  follows menu picks inside two earlier scenes: a `follows` on those
  decisions, not an order.
- **Partial order inside a set.** One task board opens its third table
  only after the second.
- **A shrinking pool across slots.** A job board draws 4 jobs for 4 slots
  from a pool of 5 that grows mid-sequence, so one job is always missed;
  in another, two characters cannot take the same job. Which job the
  reader misses is a real choice.

## Interleaving parallel chains

Two readable orders:

- **By story day.** Each simulated day, every chain advances its next
  ready step: the reader follows the game's calendar and sees threads
  cross. Every author-made linear mode in the corpus (one series' own
  "visual novel" mode in all four seasons, and two re-cuts) interleaves by
  day. The hand conversion did the same.
- **One chain at a time.** Each chain read as one chapter, as long as its
  gates allow, before the next. Arcs stay whole, but cross-chain gates
  force breaks, and lines that mention another chain's events may come
  early.

A converter can do either by policy, with per-game pins where a policy
reads badly (the hand conversion called its order "an editorial sequence
of existing traces").

## Candidate solutions

- **One canonical order, no choice** (the default). Simulate the flags
  along it so each order-aware line takes the right branch.
- **A choice only where the order changes the outcome**, as one decision
  whose routes are the outcomes, not the orders.
- **A choice for a missed item** (the shrinking pool): one decision naming
  what the reader does, with `follows` for later content that depends on
  it.
- **A hub decision with `returnTo`** for a set the reader might want to
  pick through, kept for when the user asks for it.

Settled 2026-12-16: by story day as the default policy, with pins; a pick
from a pool becomes a decision the converter makes itself, its labels from
the scene names unless the hints file renames them. A closed set (a room
the story stays in until every item's scenes are read, then an exit)
becomes rounds of follow-first choices: round N offers each item's Nth
scene, so no item's scenes play back to back and the reader picks the
order within each round; a set whose lines or effects depend on the order
is laid out in one order instead.

## What Phase 68 built

A closed set becomes rounds, or one order with the order-aware lines
resolved along it; a pool the picks shrink becomes a decision per state
([docs/extracting.md](../extracting.md), "Screen hubs"). Parallel chains
interleave by story day ([docs/extracting.md](../extracting.md), "The
simulation by story day"). The hints file's `interleave` pins one scene
after another or plays a world one chain at a time
([docs/extracting.md](../extracting.md), "Free-roam games: the hints
file").

Not built: a hub decision the reader comes back to with `returnTo`.
