# Free-roam fixture projects

One small Ren'Py project per free-roam story shape (docs/plan.md Phase
68 item 6; the shapes are docs/free-roam/'s). Each is a `game/script.rpy`
written as a game author would write it, with invented content and no
media: its pictures are solid colours (`image bg room = "#3b3f58"`),
which the converter makes from nothing. Beside each, `EXPECTED.md` says
how the story should unfold under the phase's settled answers: the order
it reads in, the decisions and their routes, what is dropped and by
which kind, and a "Coverage once converted" block.

[island_demo](../island_demo/EXPECTED.md) is a whole small game with
several of these shapes in one story, with pictures, to play once
converted: `.venv/bin/python fixtures/build_island_demo.py`.

| Fixture | Shape | Converted by (Phase 68) |
| --- | --- | --- |
| [map_screen](map_screen/EXPECTED.md) | a map screen with literal jumps, calls and returns | item 7 |
| [visit_all](visit_all/EXPECTED.md) | a visit-all set with order-aware lines | item 7 |
| [job_board](job_board/EXPECTED.md) | a job board pool, two slots from three jobs | item 7 |
| [parallel_chains](parallel_chains/EXPECTED.md) | two chains on a day and time-slot clock, a cross-chain gate | items 8, 9 |
| [ladder](ladder/EXPECTED.md) | a ladder with a repeating last step | items 8, 9 |
| [grind](grind/EXPECTED.md) | grind with one new-picture instance | items 7, 9 |
| [empty_visits](empty_visits/EXPECTED.md) | empty visits and refusals | items 8, 9 |
| [closed_room](closed_room/EXPECTED.md) | a closed room of activities, a locked exit with escalating refusals | item 7 |
| [fight_loop](fight_loop/EXPECTED.md) | a fight loop the reader drives on a counter | item 7 |
| [random_pool](random_pool/EXPECTED.md) | a random pool and a cosmetic random choice | item 11 |
| [minigame](minigame/EXPECTED.md) | a minigame of skill | item 11 |
| [meter](meter/EXPECTED.md) | a reader-fed meter with thresholds | items 8, 9, 10 |
| [switches](switches/EXPECTED.md) | a local and a global switch | item 10 |
| [settings](settings/EXPECTED.md) | a content toggle, a save-migration block, a gallery replay | item 12 |
| [hook_engine](hook_engine/EXPECTED.md) | scenes registered on room objects at run time by a game's own engine | item 15 |

`converter/tests/test_free_roam_fixtures.py` checks that each project
parses with only the parser reports it lists, converts with `kinetic
extract`, and matches its coverage baseline: today's counts per class
and reason (docs/extracting.md, "Coverage of the script"), the
unreached labels, the decision count, and the gap, the say lines whose
class differs from EXPECTED.md's block. An item that converts a shape
updates the baseline; a fixture whose gap is 0 has EXPECTED.md's
coverage, and its item then checks the layout against EXPECTED.md.

To convert one by hand:

```sh
.venv/bin/kinetic extract fixtures/free_roam/closed_room .tmp/closed_room
.venv/bin/kinetic report .tmp/closed_room
```
