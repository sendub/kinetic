# closed_room: a closed room of activities with a locked exit

A closed set (docs/free-roam/any-order-sets.md): a storm keeps the
reader in the cabin until every activity is used up, the book's two
chapters, the card game's two rounds and the radio's one fix, each
activity a counter picking its scene. The door refuses the reader,
more sharply each time (`door_tries`), until all are done, then leads
to `storm_ends`. The first card game holds a menu that the second
remembers. No line depends on the order of activities. The settled
answer: rounds of follow-first choices, round N offering each
activity's Nth scene, a round of one played with no choice; a menu
inside a scene stays a decision and a later scene's test on it follows
it; refusals dropped, escalating ones too (docs/plan.md Phase 68
item 7).

## The story as it reads

1. `start`: two lines.
2. Round 1, a follow-first choice of three routes:
   - "Read the book": chapter one (two lines);
   - "Play cards with Oona": "Gin rummy. A penny a point.", then a
     decision, "Let her win" or "Play to win" (a line each), then
     "Again later. I want my pennies back.";
   - "Fix the radio": two lines.
3. Round 2, a follow-first choice of two routes:
   - "Read the book": chapter two (two lines);
   - "Play cards with Oona": "You let me win last time..." on the "Let
     her win" route, "Rematch..." on the "Play to win" route (following
     the round-1 decision), then "We play until the candle gutters."
4. The exit, `storm_ends`: two lines, and the story ends.

## Decisions

The two rounds and the card game's menu. The second card game's first
line follows the menu.

## Dropped

The door's three refusals, as `refusal`: lines 89, 91 and 93. The
hints file's keep key brings one back, after the round in which its
gate first holds.

## Coverage once converted

```text
say lines: 20
placed: 17
dropped: refusal 89,91,93
unreached: none
```
