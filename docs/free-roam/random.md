# Random encounters, pools and rolls

Random numbers decide which scene plays, which variant, or whether an
event fires at all. Found in about 12 games; most random calls are
cosmetic (music, a line of small talk, a passer-by).

## What the corpus shows

- **Encounter chances.** A walk in a place has a 13% chance of the next
  step of a chain; encounters keyed on place, hour, weather and outfit,
  with daily caps.
- **Pools.** A pool of variants drawn without repeats, with cooldowns; a
  shuffle bag that picks variants of a scene; random passers-by.
- **Rolls that gate story.** In the sandbox-like games dice decide
  whether a story step succeeds.
- **Minigames.** Fights, dance, sliders, catch-the-cat searches: a win or
  a loss, sometimes with no outcome at all. Found in about 10 games.

## Candidate solutions

- **Each pool member once, inline.** Play every variant of a pool once,
  where the pool is first drawn or spread over the days it could be
  drawn. The hand conversion did this: every value of a random pool
  included, provided it plays coherently.
- **An optional span of vignettes.** Random encounters as one optional
  span holding each vignette once.
- **The first outcome, or the winning one.** A roll that gates story
  takes the outcome that moves the story on; a minigame keeps its win
  line.
- **A route per outcome** where the outcomes lead to different stories,
  which the survey found rare.

Settled 2026-12-16: each pool member once, one per day it could be
drawn; a roll or minigame takes the outcome that moves the story on, a
minigame of chance or skill keeping its winning line; losing outcomes are
dropped and reported ([repeats-and-ladders.md](repeats-and-ladders.md)).
A loop the reader's own picks drive (punch or give up, a counter to a
limit, scenes at counts) is no minigame of chance: it unfolds as a state
machine, one decision per state that leads anywhere new, states that play
the same thing joined.

## What Phase 68 built

All of the settled answer is built
([docs/extracting.md](../extracting.md), "Rolls, pools and minigames").
A loop the reader drives is laid out by state
([docs/extracting.md](../extracting.md), "Screen hubs"). A random value
shown in text takes its first value.

Not built: an optional span of vignettes, a route per outcome, and pools
other than a list the script writes out. A pool with cooldowns or daily
caps held in Python leaves its world as the scripts are written. The
hints file's `outcomes` picks another arm of a roll.
