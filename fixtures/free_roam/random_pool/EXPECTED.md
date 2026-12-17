# random_pool: a random pool

A pool drawn without repeats (docs/free-roam/random.md): each of three
nights, `renpy.random.choice` picks a tale not yet told from
`tales_left` and `call expression tale` plays it. The fiddler's tune,
`[song]` from `renpy.random.choice` of three titles, changes nothing
else. The settled answer: each pool member once, one per day it could
be drawn; a cosmetic random choice takes the first value (docs/plan.md
Phase 68 item 11).

## The story as it reads

1. `start`: Wren's opening line, then "The fiddler in the corner plays a
   waltz." (the first of the three titles).
2. Night 1: `tale_sailor` (four lines).
3. Night 2: `tale_baker` (three lines).
4. Night 3: `tale_twins` (two lines).
5. `road_open`: one line, and the story ends.

The nights take the members in the list's order.

## Decisions

None.

## Dropped

Nothing.

## Coverage once converted

```text
say lines: 12
placed: 12
dropped: none
unreached: none
```
