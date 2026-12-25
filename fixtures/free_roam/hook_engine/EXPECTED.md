# hook_engine: scenes registered on room objects at run time

A game on an engine of its own (docs/free-roam/hand-converted-case.md):
rooms of objects, one loop (`town_loop`) that waits for a click and runs
the scenes hooked on the clicked object through `call expression`, and
scenes that hook the next scenes at run time with literal arguments
(`pin_hook(OBJECT, LABEL, scene=ROOM)`, `play_on_entry(LABEL,
scene=ROOM)` for a scene that plays the next time a room is entered,
`drop_hook()` for "this scene is done", `drop_hook(group=...)`), and
two wrappers of `pin_hook`: `talk_hook(*args, **kwargs)`, its label
taken from `args[1]` and its keywords passed on (`func="is_evening"`, a
gate function the scene waits on), and `hook_on_day(LABEL, day=3)`,
which hooks a scene on the object `day_3`, run at dawn by a runner call
that names its object from the clock (`"day_" + str(day)`). Mira's
bakery storyline plays in the mornings and Tam's lighthouse storyline in
the evenings, each at most a step a day (`mira_seen == day`); Mira's
second step starts Tam's. The clock is `day` and `day_part`, moved by
`set_part`, whose morning runs the scenes hooked on the dawn; the bed's
menu ("Sleep till morning", "Not yet") returns to the loop from each
choice. The settled answer: the hook engine's adapter reads the
registrations as scene units and the clock as the simulation's, and the
world plays by story day (docs/plan.md Phase 68 item 15); a menu whose
choices call the world's labels or return is the simulation's pick, and
one whose choice calls a label that changes nothing the world follows is
read as written (item 15c). The adapter runs where a hints file asks
for it and names the two functions (`{"adapter": "hooks", "hooks":
{"register": "pin_hook", "autorun": "play_on_entry"}}`, Phase 69 item
4b); the story and coverage below are of that conversion.

## The story as it reads

1. `start`: two opening lines.
2. Day 1, morning: `mira_1`, a line and a decision, "I can learn." or
   "I'd rather fish." (each hooks the fisher's tale, gated on the
   evening); then the harbour gossip, `gossip_nets` (a line and a
   decision, "Ask about the net", which calls `fisher_aside`, a line, or
   "Nod and walk on") and `gossip_boats` (a line), both hooked `once`.
3. Day 1, evening: `fisher_tale` (a line).
4. Day 2, morning: `mira_2`, a line and a decision, "Ask about the
   keeper" or "Ask about the bread" (a line each); then the lighthouse's
   autorun, `lighthouse_first_look` (a line).
5. Day 2, evening: `tam_1` (two lines).
6. The night: `storm_morning`, hooked on the dawn, and `market_day`,
   hooked on day 3, play as the day moves on (a line each).
7. Day 3, morning: `mira_3` (two lines); evening: `tam_2` (a line), which
   jumps to `festival`.
8. `festival`: three lines, and the story ends.

## Decisions

The `mira_1`, `gossip_nets` and `mira_2` menus; every route goes on. The
bed's menu is no decision: the simulation picks sleep or not yet.

## Dropped

The visits that show only a closed door or "come back tomorrow": as
`empty visit`, lines 197 ("We're closed, love...") in `mira_2`, and 239
and 257 ("Come back when the lamp is lit.") in `tam_1` and `tam_2`; as
`refusal`, line 200 ("Enough for one day...") in `mira_2`, 223 and 226
in `mira_3` and 260 ("Go home...") in `tam_2`.

## Coverage once converted

```text
say lines: 28
placed: 21
dropped: empty visit 197,239,257; refusal 200,223-226,260
unreached: none
```
