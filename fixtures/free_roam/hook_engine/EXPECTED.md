# hook_engine: scenes registered on room objects at run time

A game on an engine of its own (docs/free-roam/hand-converted-case.md):
rooms of objects, one loop (`town_loop`) that waits for a click and runs
the scenes hooked on the clicked object through `call expression`, and
scenes that hook the next scenes at run time with literal arguments
(`add_hook(OBJECT, LABEL, scene=ROOM)`, `autorun_to_object(LABEL,
scene=ROOM)` for a scene that plays the next time a room is entered,
`drop_hook()` for "this scene is done", `drop_hook(group=...)`). Mira's
bakery storyline plays in the mornings and Tam's lighthouse storyline in
the evenings, each at most a step a day (`mira_seen == day`); Mira's
second step starts Tam's. The clock is `day` and `day_part`, moved by
`set_part`, whose morning runs the scenes hooked on the dawn. The
settled answer: the hook engine's adapter reads the registrations as
scene units and the clock as the simulation's, and the world plays by
story day (docs/plan.md Phase 68 item 15).

## The story as it reads

1. `start`: two opening lines.
2. Day 1, morning: `mira_1` (two lines), then the harbour gossip,
   `gossip_nets` and `gossip_boats` (a line each, hooked `once`).
3. Day 2, morning: `mira_2`, a line and a decision, "Ask about the
   keeper" or "Ask about the bread" (a line each); then the lighthouse's
   autorun, `lighthouse_first_look` (a line).
4. Day 2, evening: `tam_1` (two lines).
5. The night: `storm_morning`, hooked on the dawn, plays as the day
   moves on (a line).
6. Day 3, morning: `mira_3` (two lines); evening: `tam_2` (a line), which
   jumps to `festival`.
7. `festival`: three lines, and the story ends.

## Decisions

The `mira_2` menu; both routes go on to the lighthouse.

## Dropped

The visits that show only a closed door or "come back tomorrow": as
`empty visit`, lines 155 and 158 ("We're closed, love...", "Enough for
one day...") in `mira_2`, and 197 and 215 ("Come back when the lamp is
lit.") in `tam_1` and `tam_2`; as `refusal`, lines 181 and 184 in
`mira_3` and 218 ("Go home...") in `tam_2`.

## Coverage once converted

```text
say lines: 26
placed: 19
dropped: empty visit 155-158,197,215; refusal 181-184,218
unreached: none
```
