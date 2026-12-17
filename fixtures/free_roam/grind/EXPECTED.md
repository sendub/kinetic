# grind: grind with one new-picture instance

Grind for a resource (docs/free-roam/repeats-and-ladders.md and
accumulated-values.md): each diner shift adds ten coins, and the train
ticket costs fifty, so the game needs five shifts. Every shift plays
the same picture and lines but the third, the lunch rush, which has its
own picture (`bg diner rush`) and lines. The ticket office turns the
reader away while `coins < 50`. The settled answer: resources taken as
met; a grind instance kept only when it shows a line or picture no kept
instance showed, kept instances on different days; refusals dropped
(docs/plan.md Phase 68 items 7 and 9).

## The story as it reads

1. `start`: Dot's opening line.
2. Day 1: the first shift, the plain one (`bg diner`, "Plates,
   coffee...", "The clock over the door...", "Ten more coins in the
   jar.").
3. A later day (the third shift's): the lunch rush (`bg diner rush`,
   two lines, then "Ten more coins in the jar." again).
4. `ticket_office` with the coins met: two lines, and the story ends.

## Decisions

None.

## Dropped

- Shifts 2, 4 and 5, as `grind`: each shows only what the first shift
  showed, so no say line is lost and the coverage counts none of them;
  the ledger names the instances.
- Line 54, the clerk's "Fifty coins, love. Come back when you've got
  them.", as `refusal`.

## Coverage once converted

```text
say lines: 9
placed: 8
dropped: refusal 54
unreached: none
```
