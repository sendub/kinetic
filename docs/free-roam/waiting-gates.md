# Time slots, weekdays, delays and cooldowns

The clock: conditions that a reader meets by waiting, never by choosing.
Found in nearly every free-roam game.

## What the corpus shows

- **Time slots.** 2 to 5 parts a day (morning to night), or an hour and
  minute clock with opening hours. A character is in a room only at some
  slots; a place is closed at others.
- **Weekdays and weekly events.** A weekly timetable written as screen
  conditions, a computed schedule placing each character in a room (in one
  game the schedule itself depends on story flags), weekly events and a
  weekly debt.
- **Delays.** An event fires N days after its source; an item bought
  arrives days later; a phone reply comes after a delay.
- **Cooldowns.** A chain advances at most one step per day: a step records
  the day and the next one says "not today" while that day lasts.
- **Sleep.** Sleeping advances the day and runs the night's event queue.
- **Deadlines.** A task fails if not done by a day; failing school or
  missing a weekly payment ends the game or swaps in a recovery task.

## What dropping the clock loses

- **Line and picture variants.** The time slot often picks the
  background, the outfit or a line ("good morning"). A converter that
  drops the clock still has to pick one variant per scene: the slot the
  simulation is in when the scene plays.
- **A sense of time passing.** A day-by-day game read with no day breaks
  runs scenes from different days together. A short "the next day" item
  between simulated days keeps the calendar readable.
- **Deadlines that bite.** Where a deadline changes the story (a recovery
  task replacing a failed one), the failure path is a real alternative.
  A converter can lay out the success path and offer the failure as a
  route, or drop it.

## Candidate solution

The simulation ([hidden-chains.md](hidden-chains.md)) owns the clock:
advance slots and days whenever no scene is ready, honour cooldowns and
delays so scenes land on plausible days, and never offer the reader a
choice of slot or day. Insert a day-break item where the simulated day
changes, if the game shows days. Treat deadlines as met unless a hints
file names a failure path to keep.

## What Phase 68 built

The simulation owns the clock as proposed
([docs/extracting.md](../extracting.md), "The simulation by story day").
A scene takes the line and picture variants of the day and slot it plays
at.

Settled in the building of it:

- Day breaks are not items. A line the game itself shows as the day
  turns plays once; the converter adds none.
- Deadlines have no rule of their own. A failure scene plays only if the
  run's days come to it, and is otherwise reported as `gate never held`.
  No hints key keeps a failure path as a route.
