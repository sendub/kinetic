# switches: a local and a global switch

Route switches (docs/free-roam/route-switches.md). The global one:
`start`'s menu sets `side` to `"guild"` or `"smugglers"`, which picks a
line in the shared market scene, which place the map offers next (the
guild hall or the night docks) and a line at the end. The local one:
`tamsin_1`'s menu sets `tamsin_trust`, which only `tamsin_2` tests. A
progress counter offers one place at a time; "Sleep" leads only back
to the map. The settled answer: a local switch is a decision where the
game sets it, the arc's later scenes following it; a global switch is
one merged layout, the switch a decision, scenes every version has laid
out once, each scene only some versions have a decision following the
switch, the other versions passing it (docs/plan.md Phase 68 item 10).

## The story as it reads

1. `start`: Cass's line, then the global switch, "Swear to the guild"
   or "Take the smugglers' coin" (a line each); the routes rejoin at
   once.
2. `market`, laid out once: its first line.
3. One step following the switch: the guild version's badge line and
   `guild_hall` (two lines), or the smugglers version's note line and
   `night_docks` (two lines). Two steps in a row, each following the
   same switch, would ask the same choice twice with the converter's
   "Your earlier choice decides what follows." between them.
4. `tamsin_1`: Tamsin's question, then the local switch, "Tell her the
   truth" or "Say you're just curious" (a line each), then "Come back
   tomorrow...".
5. `tamsin_2`: "You were honest with me..." or "Curious people pay
   full fare...", following the local switch, then "Deal."
6. `set_sail`: its first line, then the guild or smugglers line,
   following the global switch, and the story ends.

## Decisions

The two switches. Everything else that differs follows one of them.

## Dropped

Nothing: every version is offered (the hints file may drop one).

## Coverage once converted

```text
say lines: 20
placed: 20
dropped: none
unreached: none
```
