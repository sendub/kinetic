# meter: a reader-fed meter with thresholds

A value fed by the reader's picks (docs/free-roam/accumulated-values.md):
each of three days' menus moves `kindness` up or down by one; the last
scene offers "Tell her about the boy's cap" only `if kindness >= 2`,
and its ending is chosen by `kindness >= 1`. The days are reached
through a dispatcher's computed name, `jump expression "day_%d" % day`.
The settled answer: a decision at each threshold, worded by its
condition, as linear games get now; no per-game policy (docs/plan.md
Phase 68 items 8 and 10).

## The story as it reads

1. `start`: Hale's opening line.
2. `day_1`: the boy's line, then a decision, "Climb down for it" or "Tell
   him to be more careful" (a line each).
3. `day_2`: the shopkeeper's line, then a decision, "Let it go" or
   "Count it out on the counter" (a line each).
4. `day_3`: the farmer's line, then a decision, "Help him mend it" or
   "Walk on" (a line each).
5. `gran_returns`: Gran's question, then a decision whose first route,
   "Tell her about the boy's cap", is labelled with its condition
   (kindness 2 or more), and "Say it was quiet" (a line each).
6. The ending: a decision at the threshold, worded by its condition
   (kindness 1 or more, or not), two lines each, and the story ends.

## Decisions

The three days' menus, Gran's menu and the ending's threshold.

## Dropped

Nothing.

## Coverage once converted

```text
say lines: 17
placed: 17
dropped: none
unreached: none
```
