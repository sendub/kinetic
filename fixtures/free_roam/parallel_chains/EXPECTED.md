# parallel_chains: parallel chains on a day and time-slot clock

Two storylines side by side (docs/free-roam/hidden-chains.md and
any-order-sets.md) on a clock of days and two slots
(docs/free-roam/waiting-gates.md). The street is an `imagemap` with a
hotspot per place. Ana's steps play at the cafe in the morning, at most
one a day, reached by a computed name (`jump expression "ana_%d" %
ana_step`); Bram's play at the gym in the evening, at most one a day,
through a dispatcher chain, and his second step waits until Ana's
third is done (`ana_step >= 3`). "Go home" moves the clock. The
festival opens once both are done. The settled answer: the simulation
advances the clock day by day, and each day every chain whose next
step's gate can hold plays it (docs/plan.md Phase 68 items 8 and 9).

## The story as it reads

1. `start`: Jo's two opening lines.
2. Day 1: morning `ana_1` (two lines), evening `bram_1` (two lines).
3. Day 2: morning `ana_2` (two lines); in the evening Bram's next step
   waits for Ana's last.
4. Day 3: morning `ana_3` (three lines), evening `bram_2` (two lines).
5. Day 4: evening `bram_3` (two lines).
6. `festival`: three lines, and the story ends.

Whether a day break shows between simulated days is item 9's to settle
(docs/free-roam/waiting-gates.md).

## Decisions

None: the reader picks nothing the game's state does not decide.

## Dropped

The places' lines for a visit with nothing to play, as `empty visit`:

- line 60, "The cafe hums along without anyone I know.";
- line 94, "Nobody I know is lifting tonight."

## Coverage once converted

```text
say lines: 20
placed: 18
dropped: empty visit 60,94
unreached: none
```
