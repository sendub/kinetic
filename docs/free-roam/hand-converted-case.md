# The hand-converted hub game

One free-roam game in the corpus was converted by a converting agent and
the user: five episodes, the largest Kinetic story so far. This file
records what it took, to judge how much a converter could do.

## The game

- Its own engine, about 30,000 lines of Python, not Ren'Py screens with
  `Jump` actions. The same developer's other corpus game uses it too.
- About 95 rooms filled with clickable objects from Python data, a city
  map and a minimap. One loop waits for a click and dispatches it.
- Scenes attached to objects at run time with literal arguments: 2,548
  registration sites and 585 sites queueing a scene for the next time a
  room is entered. Registrations may be one-time, prioritised, or offered
  as a menu.
- Parallel quest chains (310 objective ids), each advancing at most one
  step a day, some starting others.
- Two parts a day, sleep advancing the day, weekly events; one episode
  spans about 190 game days.
- 654 menu options with conditions on money, corruption, relationship,
  visit counts, Patreon status or a "(disabled)" marker; a stance meter
  picking kind or harsh lines and endings.
- Chores, jobs and a training montage repeated for money; 98 random sites
  drawing passers-by; a fight minigame, dance, photo shoots and outfit
  choosers on special screens.
- Episodes as separate builds, the later ones cumulative, each starting
  from an imported save or a quick-start questionnaire. The English text
  comes from a translation dictionary, not `tl/`. Dialogue uses custom
  statements for pictures and transitions.
- New script per episode: 60,000 to 309,000 lines; 16,000 to 77,000 say
  lines; 349 to 1,697 menus.

## How the order was found

The converting agent recorded playthroughs in the game's own engine: a
route runner of about 5,000 lines ran each build headless and muted,
loaded the previous stage's save, clicked as the game's loop would, picked
menu options, fixed random draws and stood in for the special screens.
Kinetic items were built from the logged traces, not by the converter.
Tools checked that every queued scene was later played, that gates were
met, and which options showed new pictures.

The user made the taste calls, as rules:

- One route: at each menu, the option that raises the stance meter or goes
  on into new content.
- Leave out repeated chores, travel, credits, music, sound effects and
  minor state-only variants.
- An option becomes a branch only if it shows something the route does
  not; "every option a branch" was tried and rejected as clutter (35% more
  routes).
- The views of one photo shoot read in one pass, with no branches.
- Chores with new pictures placed on different days of the main line.
- Every value of a random pool included, where it plays coherently.
- Every ending reachable.
- Parallel chains interleaved by story day, by editorial choice.

The resulting shape is the one the user wants for free-roam games: one
continuous line in story-day order, no hub, no repeated visits, variants
read end to end, branches only where an alternative shows something new.

## How much was done

All five episodes shipped, about 259,000 items with 340 decisions and 765
routes. The subset is the content: measured as distinct dictionary lines
of 30 characters or more, 63% of the first episode and 76% to 92% of the
later ones are in the folder, about 10,700 of 80,200 lines missing from
episodes 2 to 5. Missing: what the rules excluded, two story entries not
taken, scenes unreachable on the chosen entry, and dead code. One
money-gated option the game shows disabled is offered to every reader,
since the player keeps no money.

## What a converter could do

- **Computable with an adapter for the engine** (a few hundred lines,
  covering both of its corpus games): the unlock graph from the literal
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

In mechanism, yes: no other corpus game but its sibling uses its engine,
so supporting it means an engine adapter that helps two games. In shape,
no: parallel quest chains interleaved by day, with grind and a stance
meter, is the commonest free-roam shape in the corpus. The parts that cost
the most hand work (finding the order) are the parts a converter can do;
the parts it cannot do (the curation) are the user's rules, which a hints
file can state only where they are mechanical.

## What Phase 68 built

The phase did not convert this game into its story-day order.

- **The engine adapter** reads the registrations, the clock and the
  gates, and plays the world by story day. In the build measured it
  places 672 lines, where the scripts read as written place 68,936 of
  72,625, so the converter falls back to the scripts. It runs only when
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
docs/future.md, "Recording the games static reading cannot order", takes
these up. The curation stays the user's.
