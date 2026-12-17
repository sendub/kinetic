# ladder: a ladder with a repeating last step

An escalation ladder (docs/free-roam/repeats-and-ladders.md): each
visit to the pier plays the next arm of `label pier`'s chain on
`pier_visits`, and from the fourth visit on the `else` arm repeats. The
second step holds a menu, which the third step's `if fed_gulls` line
remembers. The last bus opens after three visits. The settled answer:
ladder steps once each, in order, the forks inside them kept as
decisions, the plain repeat dropped (docs/plan.md Phase 68 items 8 and
9).

## The story as it reads

1. `start`: Kit's opening line.
2. Step 1 (`pier_visits == 0`): three lines.
3. Step 2 (`pier_visits == 1`): Marlo's line, then a decision, "Feed the
   gulls" or "Keep the chips safe" (a line each), then "My wife used to
   sit where you're sitting."
4. Step 3 (`pier_visits == 2`): "The gulls remember you..." on the
   "Feed the gulls" route only (it follows the step-2 decision), then
   the wooden fish (three lines).
5. `last_bus`: one line, and the story ends.

## Decisions

The step-2 menu. The step-3 line follows it.

## Dropped

The repeating last arm, as `repeat`: lines 55 and 56, "Same bench, same
boats." and "Same as ever."

## Coverage once converted

```text
say lines: 15
placed: 13
dropped: repeat 55-56
unreached: none
```
