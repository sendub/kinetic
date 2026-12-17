# minigame: a minigame of skill

A minigame (docs/free-roam/random.md): `screen reel_in` sweeps a bar
with a repeating `timer` and returns whether "Reel in!" was pressed
while the bar crossed the middle (`Return(40 <= bar_pos <= 60)`, a
computed value). A miss plays two lines and loops back; a catch goes on
to `caught`. The settled answer: a minigame of chance or skill keeps
its winning outcome and drops the losing one, reported (docs/plan.md
Phase 68 item 11).

## The story as it reads

1. `start`: two lines.
2. The catch, `caught`: three lines, and the story ends.

## Decisions

None.

## Dropped

The miss, as `losing outcome`: lines 32 and 33, "The line goes slack.
It got away." and "Again. The lake's full of them."

## Coverage once converted

```text
say lines: 7
placed: 5
dropped: losing outcome 32-33
unreached: none
```
