"""Menus whose choices come to a screen the walk reads as written
(docs/plan.md Phase 68 item 14d; kinetic_extract.flow; docs/extracting.md,
"Screen hubs").

Item 14 read more screens (those at an init priority, buttons made of the
statement's arguments), and with them a shape kept menus linear that were
decisions before (`choice N rejoins content read at ...`): a choice
ending at the map the scene came from (`call screen kitchen` of an `init 1
screen`), whose buttons lead to the map's other scenes, read before.

Item 14c made more `if` chains decisions, and with them one more shape
went linear (`its own join has no item of its own while the story goes
on`): an `if` chain at the end of an arm of a chain whose arms meet at
the next place's label (one arm going there by `jump`), its own join a
value set and that `jump`, read first by another arm.

Each converts a synthetic project and reads the manifest; the walks to
the end are test_world_places_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import synthetic, texts

MAP = """\
define c = Character("Cass")
define s = Character("Sid")
default money = 100

init 1 screen kitchen():
    imagemap:
        ground "kitchen.png"
        hotspot (0, 0, 100, 100) clicked Jump("dishes")
        hotspot (200, 0, 100, 100) clicked Jump("leave_house")
        hotspot (100, 0, 100, 100) clicked Jump("ask_sid")
    add room_arrows("kitchen")

label start:
    c "Morning in the kitchen."
    call screen kitchen

label ask_sid:
    s "Did you bring the money?"
    menu:
        "Pay her":
            c "Here you go."
            $ money -= 50
        "Not yet":
            c "Not yet, sorry."
            call screen kitchen
    s "Thanks, I'll start on it."
    call screen kitchen

label dishes:
    c "I wash the dishes."
    call screen kitchen

label leave_house:
    c "I leave the house."
    return
"""

ARMS = """\
define c = Character("Cass")
define o = Character("Olga")
default tests = 1
default smart = 0
default score = 0

label start:
    c "Another day at the villa."
    menu:
        "Study":
            $ smart += 10
        "Rest":
            pass
    c "I knock at the door."
    $ tests = renpy.random.randint(1, 4)
    $ smart = renpy.random.randint(0, 30)
    $ score = renpy.random.randint(0, 1)
    if tests == 1:
        o "Sort these papers."
        c "Fine."
    elif tests == 2:
        o "More papers today."
        if smart >= 20:
            c "I sorted them all."
            $ score += 1
        else:
            c "I left some unfinished."
    elif tests == 3:
        o "A quiz for you."
        c "Easy."
        $ tests += 1
        jump town
    else:
        o "No more tests."
        if score >= 1:
            c "She smiles at me."
        else:
            c "She frowns at me."
    $ tests += 1
    jump town

label town:
    c "Back in town."
    return
"""


def _menus(manifest: dict) -> list[dict]:
    return [b for b in manifest["branches"] if b["id"].startswith("menu-")]


def test_a_choice_back_to_the_map_keeps_its_decision(tmp_path: Path
                                                     ) -> None:
    # Before: linear (`choice 1 (Pay her) rejoins content read at ...`),
    # the map's other scenes read before the menu.
    manifest, _ledger = synthetic(tmp_path, MAP)
    (menu,) = _menus(manifest)
    assert [r["label"] for r in menu["routes"]] == ["Pay her", "Not yet"]
    story = texts(manifest)
    for line in ("I wash the dishes.", "Did you bring the money?",
                 "Thanks, I'll start on it.", "I leave the house."):
        assert story.count(line) == 1


def test_chains_at_the_ends_of_a_chains_arms_stay_decisions(
        tmp_path: Path) -> None:
    # Before: both nested chains linear (`its own join has no item of its
    # own while the story goes on`), their lines read in a row.
    manifest, _ledger = synthetic(tmp_path, ARMS)
    routes = sorted(sorted(r["label"] for r in b["routes"])
                    for b in manifest["branches"]
                    if b["id"].startswith("if-"))
    assert routes == [
        ["score 1 or more", "score under 1"],
        ["smart 20 or more", "smart under 20"],
        ["tests exactly 1", "tests exactly 2", "tests exactly 3",
         "tests under 1 or tests 4 or more"]]
    story = texts(manifest)
    assert story.count("Back in town.") == 1
