# island_demo: a small free-roam game, whole

"Orrin Light" is a free-roam game of about a hundred lines, invented for
Kinetic: Mara, an engineer, mends an island's lighthouse lamp and gets
to know the people there. The projects in
[free_roam/](../free_roam/README.md) each hold one story shape; this one
holds several in one story, with pictures, to play after converting. It
plays in Ren'Py as it stands. `generate_assets.py` draws its pictures.

To convert it and make the folder to play:

```sh
.venv/bin/python fixtures/build_island_demo.py
```

Then open `fixtures/island-demo/index.html`.
`converter/tests/test_island_demo.py` holds the conversion to
`converter/tests/data/island_demo.manifest.json` and to this file, and
`converter/tests/test_island_demo_walks.py` plays the built folder to
its end. docs/extracting.md, "Free-roam games", says how the converter
reads each part.

## The game's free-roam parts

- `label deck`: three passengers to talk to, in any order, before "Go
  ashore" opens.
- `label ashore`: a menu that sets `lodging`, which picks lines on two
  later days.
- `label island`: the map, on a clock of days with a morning and an
  evening. Tobias is at the harbour in the mornings and Ines at the cafe
  in the evenings, each with one scene a day at most. Each waits for the
  other once. The post office pays ten a morning, and the lamp glass
  costs thirty.
- `label who_climbs`: a screen that picks who goes up with Mara, and
  leads out of the map.
- `label post`: two letters, held in `Letter` objects, which
  `open_next_letter` calls by the label each object names. No `jump` or
  `call` names them.

## The story as it reads

1. `start`: three lines on the ferry, then the three passengers, a
   choice whose every route is read before the story goes on.
2. `ashore`: the quay, and the menu "Where will I sleep?".
3. Day 1: `tobias_1`; the first morning at the post office; the locked
   lighthouse, which the hints file keeps; `ines_1` in the evening, its
   last line following the menu; the first night, in the room or the
   cottage.
4. Day 2: `tobias_2`, then `ines_2` with its menu about supper.
5. Day 3: the glass, then `tobias_3`, one line of it following the
   supper menu, and in the evening `who_climbs`.
6. The climb and the lamp room with Tobias or Ines, a route each up to
   what that person says at the lamp, then the village's lights, supper
   and the ferry home.
7. The two letters. The menu in the first returns in both its choices,
   so each goes on with the second letter.

## Decisions

Eight: the three passengers, `lodging`, the two `if` chains that follow
it, the supper menu, the chain that follows it, who climbs, and the
answer to Ines's letter.

## Dropped

As `empty visit`:

- the harbour with nobody there;
- the cafe with its door shut;
- the lighthouse by day with the key in hand;
- without the hints file, the locked lighthouse.

Two more mornings at the post office show no new line, so the run passes
them as grind, and it passes the waits between the scenes.

## The hints file

`hints.json` keeps the locked door (`scenes.keep`) and words the prompts
of the two decisions made from screens (`decisions`). Without it the
first asks "What happens next?" and the second repeats the line before
it.

With `"interleave": {"by": "chain"}` added, the passengers play in one
order and the map is kept: the way out of it then has to be copied, and
the copy runs into the screen of `who_climbs`. The map's scenes come in
script order, all 84 lines placed. The summary, the ledger's `hints` and
`kinetic report` name `interleave.by`, the hub `island` and the reason,
`a scene shows screen climbers`.

## Coverage once converted

```text
say lines: 84
placed: 81
dropped: empty visit 205,246,301
unreached: none
```
