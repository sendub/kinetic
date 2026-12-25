# The hand-converted hub game

One free-roam game was converted by a converting agent and the user. This
file records what it took, to judge how much a converter could do. It says
what shape the work had and not which game it was.

## The shape

- An engine of its own on top of Ren'Py: rooms of clickable objects, and
  one loop that waits for a click and runs what is registered there.
- Scenes attached to objects as the game runs, from literal arguments,
  thousands of times over. Some are queued for the next time a room is
  entered.
- Parallel story chains that advance a step at a time, some starting
  others.
- A clock of days and parts of the day that decides what is on offer.
- Hundreds of menu options behind conditions on totals the reader's picks
  and repeated chores feed.
- Repeated work, random draws and scenes played on screens of their own.
- Several builds, the later ones starting from an imported save or a
  questionnaire, and its text and pictures reached through the engine
  rather than Ren'Py's own statements.

## How the order was found

The converting agent recorded playthroughs in the game's own engine: a
route runner of thousands of lines ran each build headless and muted,
loaded the previous stage's save, clicked as the game's loop would, picked
menu options, fixed random draws and stood in for the special screens.
Kinetic items were built from the logged traces, not by the converter.
Tools checked that every queued scene was later played, that gates were
met, and which options showed new pictures.

The user made the taste calls, as rules:

- One route: at each menu, the option that keeps to one stance or goes on
  into new content.
- Leave out repeated chores, travel, credits, music, sound effects and
  minor state-only variants.
- An option becomes a branch only if it shows something the route does
  not; "every option a branch" was tried and rejected as clutter.
- Several views of one thing read in one pass, with no branches.
- Chores with new pictures placed on different days of the main line.
- Every value of a random pool included, where it plays coherently.
- Every ending reachable.
- Parallel chains interleaved by story day, by editorial choice.

The resulting shape is the one the user wants for free-roam games: one
continuous line in story-day order, no hub, no repeated visits, variants
read end to end, branches only where an alternative shows something new.

## How much was done

The whole game shipped, as one story of a few hundred decisions. Most of
its text is in the folder. Missing: what the rules excluded, entries not
taken, scenes the chosen entry never reaches, and dead code.

## What a converter could do

- **Computable with an adapter for the engine** (a few hundred lines,
  one adapter an engine): the unlock graph from the literal
  registration arguments, the cross-chain prerequisites, a day simulation
  for the cheap gates, the dialogue through a statement map for the custom
  statements and the translation dictionary, and the mechanical rules
  (menus that only show pictures read in sequence, endings as routes,
  disabled options and never-set flags as unreachable).
- **Needs a hints file**: the entry answers and how the builds join, the
  stance policy, repeatable scenes to show once, grind gates to assume
  met, random pools and camera menus to unroll, the interleaving policy
  with pins, and the rule for which options become branches.
- **Stays a judgement**: the user's own rule for which alternatives are
  worth a branch (it rests on what the pictures show), which options
  count as stops, whether an interleaving reads coherently, and the
  minigame outcomes.

Static analysis gives the possible orders, not the one the game's money
and visit economy forces; the agent needed the real engine for that. A
converter could reproduce the delivered story's backbone and its
mechanical branches; it could not reproduce the curation.

## Is it too custom?

In mechanism, yes: an engine adapter helps only the games on that engine,
which are few. In shape,
no: parallel quest chains interleaved by day, with grind and a stance
meter, is the commonest free-roam shape in the corpus. The parts that cost
the most hand work (finding the order) are the parts a converter can do;
the parts it cannot do (the curation) are the user's rules, which a hints
file can state only where they are mechanical.

## What Phase 68 built

The phase did not convert this game into its story-day order.

- **The engine adapter** reads the registrations, the clock and the
  gates, and plays the world by story day. In the build measured it
  places about 1% of the lines, where the scripts read as written place
  95%, so the converter falls back to the scripts. It runs only when
  the hints file asks for it ([docs/extracting.md](../extracting.md),
  "Free-roam games: the run-time hook engine").
- **The dialogue** is read through the translation dictionary, and the
  custom statements for pictures, waits, sounds and videos from their
  definitions ([docs/extracting.md](../extracting.md), "A say statement
  that looks lines up in a dictionary" and "Creator-defined statements
  read from their definitions").
- **The hints file** has keys for the entry answers, how builds join,
  scenes to keep or drop, outcomes, pins and the picture rule for
  branches ([docs/extracting.md](../extracting.md), "Free-roam games:
  the hints file"). It has none for a stance policy, which was settled
  against.

Not built: rooms entered through the engine's room labels, hook menus
and priorities, and the engine's own day loop, which decides the order.
docs/future.md, "Free-roam games in the order they play", takes these
up. The curation stays the user's.
