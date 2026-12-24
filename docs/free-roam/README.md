# Free-roam stories: research for the phase

This folder holds the research behind the phase that converts free-roam
Ren'Py games (docs/plan.md Phase 68, from docs/future.md's "Free-roam
stories" entry, now removed). Each file covers one
story shape or one problem: what the corpus shows, why it is hard, and the
candidate solutions. No file names a game; "a corpus game" stands for one.

## The question

A free-roam game lets the reader walk a map, rooms or a phone, and plays a
scene when the reader goes where the scene waits and the game's state
allows it: the day, the time of day, money, stats, flags, quest steps.
Kinetic plays one fixed order of items with decisions laid over it, and
its player keeps no story variables. The 2026-11-27 corpus survey found
about 409,000 story lines in 40 games reached only through free-roam
navigation, the largest loss in converting the corpus.

The position under test: Kinetic is a kinetic viewer, so it should not
keep game state. The converter should unfold the game's state machine
into an order a reader follows, with the reader choosing explicitly where
the game's state really branches, and should lay the scenes out as a
coherent linear story with no repeated trips back to a hub.

## The survey (2026-12-16)

Six survey agents read the scripts of every game folder in the corpus:
115 folders, about 85 distinct games once copies, mods and older versions
are set aside. Each free-roam game got a note covering its mechanism, its
gates, its scene kinds, its backbone, how it would unfold, what static
analysis can find, and its size. A seventh agent read the working notes of
the one free-roam game a converting agent converted by hand
([hand-converted-case.md](hand-converted-case.md)).

Triage:

| Class | Games | What the free-roam layer holds |
| --- | --- | --- |
| Free-roam: the story is reached through a hub | 25 | 67% to 99% of say lines |
| Partly free-roam: linear story with hub rounds | 11 | 1% to 35% of say lines, one game 90% |
| Custom choice screens only, not free-roam | about 15 | none; screens are menus drawn with buttons |
| Linear | the rest | none |

A game counted once covers its seasons or episodes. Two of the partly
free-roam games are sandboxes their own authors cut into a linear visual
novel by hand.

## The main finding

Most free-roam games are linear stories in disguise. In 22 of the 25 a
story spine sits under the hub: quest chains, per-character ladders or a
progress counter, each step set once, the next step gated on the last. The
hub's freedom is mostly the order of independent chains, waiting for the
right time slot, grinding for money or points, and empty visits. None of
those changes what the reader reads, so a converter can drop them and lay
the chains out in one order. Real reader choices are few: the game's own
menus, route switches per character, and stance picks.

The user's position holds for most of the corpus, with these complications,
each in its own file:

- Recovering the order means evaluating conditions, not reading labels:
  gates live in screens, Python objects, data files and strings run
  through `eval` ([finding-the-graph.md](finding-the-graph.md)).
- Values the reader builds through many small moral picks gate later
  options and endings. They cannot be dropped like grind, and unfolding
  them multiplies the story ([accumulated-values.md](accumulated-values.md)).
- A route switch that changes scenes across the whole game makes two
  versions of most of it ([route-switches.md](route-switches.md)).
- Dropping the clock and visit counts means picking one of the variants
  they keyed ([waiting-gates.md](waiting-gates.md),
  [repeats-and-ladders.md](repeats-and-ladders.md)).
- A few lines inside any-order sets mention what came first
  ([any-order-sets.md](any-order-sets.md)).
- Settings, editions and gallery copies look like story paths to a static
  walk ([settings-and-editions.md](settings-and-editions.md)).

## Files

Shapes:

- [hidden-chains.md](hidden-chains.md): quest chains, ladders and progress
  counters behind a hub.
- [any-order-sets.md](any-order-sets.md): visit-all sets and parallel
  chains, and the interleaving question.
- [waiting-gates.md](waiting-gates.md): time slots, weekdays, delays and
  cooldowns.
- [accumulated-values.md](accumulated-values.md): money, points and stats.
- [repeats-and-ladders.md](repeats-and-ladders.md): repeatable scenes,
  escalation ladders, grind and empty visits.
- [route-switches.md](route-switches.md): exclusive routes per character
  and across the whole game.
- [random.md](random.md): random encounters, pools and rolls.

Problems:

- [settings-and-editions.md](settings-and-editions.md): content toggles,
  persistent data, editions, episode builds and save migration.
- [finding-the-graph.md](finding-the-graph.md): where scenes, gates and
  effects hide, and what the authors already wrote down.
- [hand-converted-case.md](hand-converted-case.md): the one free-roam game
  converted by hand, and how much of that work a converter can do.
- [reader-and-checks.md](reader-and-checks.md): the player's controls and
  the checks once a converted story comes from a hub.
- [prerequisites.md](prerequisites.md): the two docs/future.md entries
  named as prerequisites.
- [approaches.md](approaches.md): the candidate designs compared, and a
  proposed order of work.

Fixtures: [fixtures/free_roam/](../../fixtures/free_roam/README.md)
holds one small invented Ren'Py project per shape, each with the story
it should unfold into under the settled answers below, and the coverage
baseline that measures each Phase 68 item against it.

## Settled

The user settled the first seven on 2026-12-16, before the phase was
written; the phase's own work settled the eighth. Each file's last
section says what was built and what was not.

1. **How the converter learns a game's scenes, gates and effects**
   ([approaches.md](approaches.md)): static analysis with framework
   adapters. Recording the real engine waits for a later phase, if a
   wanted game defeats static analysis. Both would write the same scene
   list.
2. **Whether the format grows a hub** ([approaches.md](approaches.md)):
   no. The story is unfolded, with no hub and no story state.
3. **How parallel chains interleave**
   ([any-order-sets.md](any-order-sets.md)): by story day, with per-game
   pins in the hints file. No corpus outcome depends on order alone; a
   pick from a pool (a job board) becomes a decision the converter makes
   itself, labels from scene names, renamed in the hints file.
4. **Values built from the reader's moral picks**
   ([accumulated-values.md](accumulated-values.md)): a decision at each
   threshold, worded by its condition, as linear games get now; no
   per-game policy.
5. **A global route switch** ([route-switches.md](route-switches.md)):
   one merged layout in today's format. The switch is a decision; scenes
   every version has are laid out once; scenes only some versions have
   are decisions that follow the switch, the others passing them. The
   hints file may drop versions.
6. **Grind, repeats, empty visits and random pools**
   ([repeats-and-ladders.md](repeats-and-ladders.md),
   [random.md](random.md)): new content only, every drop reported by
   kind; the hints file keeps or drops single scenes.
7. **The per-game hints file** ([approaches.md](approaches.md)): a fixed
   list of mechanical keys. Any other key is refused, named, and there
   is no full scene order.
8. **Which games the phase must convert**
   ([approaches.md](approaches.md)): no list. Each step was judged by a
   count over the whole corpus, and the phase's corpus pass measured
   every game. The result is below.

Settled later the same day, from a converting agent's requests: closed
sets become rounds of follow-first choices
([any-order-sets.md](any-order-sets.md)); refusals are dropped even when
they escalate ([repeats-and-ladders.md](repeats-and-ladders.md)); a loop
the reader drives unfolds as decisions ([random.md](random.md)); and a
later episode's question about an earlier episode's choice may follow
that decision through the hints file.

## What Phase 68 built

[docs/extracting.md](../extracting.md), "Free-roam games", says how the
converter unfolds such a game, and [CREATE.md](../../CREATE.md),
"Free-roam games", how to convert one.

The corpus pass (docs/plan.md Phase 68 item 16, 2026-12-21) converted
the 45 free-roam and partly free-roam games and measured the 63 linear
ones. Shares of say lines, when the phase's coverage report first ran
and at the pass:

| Class | Games | Placed | Dropped | Unreached |
| --- | --- | --- | --- | --- |
| Free-roam | 34 | 63.9% to 64.7% | 0.2% to 11.1% | 35.8% to 24.2% |
| Partly free-roam | 11 | 90.7% to 90.9% | 0.1% to 0.1% | 9.2% to 9.0% |
| Linear | 63 | 67.7% to 71.1% | 0.1% to 6.5% | 32.2% to 22.4% |

Those games hold 3,741 worlds. The converter laid out 43 and kept 3,698
as the scripts are written, so in a large game most scenes still come one
after another, not in the order of its days. The pass ranked the forms
that stopped the converter, and items 16b to 16g then opened the ones a
reader of scripts can follow: looping menus, label overrides, computed
names, and labels handed to the game's code. The last took one game from
404 lines placed to 63,236. These lines are placed after the story.

What is left, and how to try again, is in docs/future.md, "Free-roam
games in the order they play".
