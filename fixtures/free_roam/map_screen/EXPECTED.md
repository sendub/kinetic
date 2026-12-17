# map_screen: a map screen with literal jumps

The story calls `screen town_map`, whose buttons go straight to labels in
each form item 7 reads (docs/plan.md Phase 68): an `imagebutton` with
`Jump("bakery")`, a `textbutton` with `Call("library")`, one with
`Return("harbour")` that the chain on `_return` after the `call screen`
sends to `harbour`, and the lighthouse's `[SetVariable("destination",
"lighthouse"), Return()]`, which the same chain sends on through
`destination`. Each errand's button is shown only `if not
visited_...`; the lighthouse is `sensitive` only once all three are
done. "Wait a while" jumps straight back to the map. A closed visit-all
set with one scene per item and no line that depends on the order
(docs/free-roam/any-order-sets.md).

## The story as it reads

1. `start`: Nell's two opening lines.
2. Round 1, a follow-first choice (read every route, in the reader's
   order, then the story goes on) of the three errands:
   - the bakery (`bakery`, three lines; its image button has no text,
     so the route takes the scene's name and the button's picture);
   - "Library" (`library`, two lines);
   - "Harbour" (`harbour`, two lines).
3. The exit, `lighthouse`: three lines, and the story ends.

## Decisions

Only the round. "Wait a while" leads only back to the map and shows
nothing, so no route offers it.

## Dropped

Nothing.

## Coverage once converted

```text
say lines: 12
placed: 12
dropped: none
unreached: none
```
