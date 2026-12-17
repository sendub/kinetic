# visit_all: a visit-all set with order-aware lines

A closed visit-all set (docs/free-roam/any-order-sets.md): the party
screen offers each guest until the reader has talked to them, and
"Slip out the back" once all three are done (`guests_met == 3`). Each
guest's scene has lines that depend on the order: a greeting for the
first guest met (`guests_met == 0`) and another for later, and lines
about guests already met (`if met_rowan`, `if met_ida`, `if met_ida
and met_rowan`). The settled answer for a set whose lines depend on the
order: laid out in one order, screen order, with no choice, each
order-aware line taking the branch the flags along that order give
(docs/plan.md Phase 68 item 7).

## The story as it reads

1. `start`: Pell's two opening lines.
2. `talk_ida`, first: "You're the first person all night...", the
   lemon punch (two lines). Rowan is not met yet, so Ida says nothing
   about the boat.
3. `talk_rowan`, second: "There you are. I saw you doing the
   rounds.", the boat, then Pell and Rowan's two lines about Ida
   (`met_ida` holds).
4. `talk_sefa`, third: "Saved the quiet corner for last?", the new
   tune, and the line about the others' news (`met_ida and met_rowan`
   holds).
5. The exit, `leave_party`: two lines, and the story ends.

## Decisions

None: the order is the screen's, Ida, Rowan, Sefa.

## Dropped

The branches the laid-out order does not take, as `other order`, a kind
item 5's list does not have yet (item 7 adds it with this layout):

- line 51, Ida's greeting for a later visit;
- line 55, Ida's line about Rowan's boat (Rowan comes after her);
- line 63, Rowan's greeting for the first visit;
- line 77, Sefa's greeting for the first visit.

## Coverage once converted

```text
say lines: 18
placed: 14
dropped: other order 51,55,63,77
unreached: none
```
