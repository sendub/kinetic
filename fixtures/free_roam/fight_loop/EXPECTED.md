# fight_loop: a fight loop the reader drives on a counter

A loop the reader drives (docs/free-roam/random.md): `screen
spar_controls` offers "Punch", which raises `hits` and returns, and
"Give up", which returns `"give_up"`. One hit and two hits play their
lines; the third hit wins; giving up at no hits plays one line and at
one or two hits another. The way out sets `passed`, which the locker
room's line tests. The settled answer: no minigame of chance but a
state machine, one decision per state that leads anywhere new, states
that play the same thing joined, each way out reachable in its own
order (docs/plan.md Phase 68 item 7).

## The story as it reads

1. `start`: two lines.
2. State `hits == 0`: a decision, "Punch" or "Give up".
   - "Give up": "Not one swing? Come back when you mean it.", then the
     locker room's "Not today. My hands shake anyway.", and the story
     ends.
   - "Punch": the jab (two lines), then state `hits == 1`.
3. State `hits == 1`: a decision, "Punch" or "Give up".
   - "Give up": "You landed some. Come back when you can finish it.",
     then "Not today...", the end.
   - "Punch": the hook (two lines), then state `hits == 2`.
4. State `hits == 2`: a decision, "Punch" or "Give up".
   - "Give up": plays what giving up at one hit plays, so it joins that
     route.
   - "Punch": `spar_won` (two lines), then the locker room's "A pass.
     My hands shake all the way home.", and the story ends.

## Decisions

One per state, three in all; the locker room's line follows the way
out.

## Dropped

Nothing: every way out is a route.

## Coverage once converted

```text
say lines: 12
placed: 12
dropped: none
unreached: none
```
