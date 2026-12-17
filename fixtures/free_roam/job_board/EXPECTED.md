# job_board: a job board pool

A pool pick (docs/free-roam/any-order-sets.md, "A shrinking pool across
slots"): two days, one job a day, three jobs on the board, each job
taken once, so one job is always missed, and `payday` says which. The
settled answer: the pick is the game's own choice, a decision the
converter makes itself, one per slot, its options the jobs not yet
picked, labelled from the scenes (their buttons' text) unless the hints
file renames them; later lines about a pick follow it (docs/plan.md
Phase 68 item 7).

## The story as it reads

1. `start`: Quill's two opening lines.
2. Day 1: a decision of three routes, "Courier run" (`job_courier`),
   "Kitchen shift" (`job_kitchen`) and "Garden work" (`job_garden`),
   two lines each.
3. Day 2: on each day-1 route, a decision of the two jobs that route
   did not take.
4. `payday`: the foreman's first line; then the line for the job
   missed, following the two picks ("Somebody else took the courier
   run..." where the courier run was missed, "Cook was asking after
   you..." where the kitchen shift was, "That goose has been asking
   after you." where the garden work was); then "Rent paid. Just.", and
   the story ends.

## Decisions

The day-1 pick and the day-2 pick on each of its routes. The payday
line is no decision of its own: it follows the picks, `payday` laid out
once per job missed, each copy shared by the two pick orders that miss
that job.

## Dropped

Nothing: every job is read on some route.

## Coverage once converted

```text
say lines: 13
placed: 13
dropped: none
unreached: none
```
