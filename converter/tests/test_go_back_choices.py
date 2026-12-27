"""Choices that jump back to an enclosing decision (docs/plan.md Phase 63
item 9; docs/extracting.md, "Choices that go back").

A menu nested in a route of an outer choice (a menu, or a `call screen`
choice) whose choice jumps to the label holding that outer choice is a
decision: the choice becomes a route with `returnTo` the outer decision
and `result: "return"`, its content its own lines (or its text as a
line), and the nested menu's other choices go on as usual. Before, such
a menu stayed linear (`choice N rejoins content read at ...`). It works
two levels back too; a choice jumping back to its own menu keeps the
plain `"return"`; a nested menu whose every choice goes back is a
decision of routes that go on to the end of the route holding it, which
goes back (Phase 69 item 8b).

A route going back whose only line is its choice's text, its block
showing nothing before the jump, is marked `filler: true` (Phase 64 item
4): Play all routes never takes it. One whose block shows a line or a
picture before its jump has no mark and counts as any route does.

Each case is a synthetic project extracted end to end: `kinetic
validate --strict` prints nothing, `kinetic routes` counts what the
manifest has, and `kinetic check --steps all` walks the assembled folder
to the story's end with exit 0.
"""

from __future__ import annotations

import json
import shutil
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract.cli import main as cli_main

from test_jump_menus import check_folder, detection, extract, menu_reports, \
    run_kinetic, texts

pytestmark = pytest.mark.browser

LEAD = 'label start:\n    scene bg\n    "You stand in a hall of doors."\n'

# An outer menu under `label pick_door:` whose red and blue routes open
# with a confirmation, "Go on" or "Choose again" (back to pick_door); the
# green door jumps back to its own menu.
MENU = LEAD + '''\
label pick_door:
    menu:
        "Which door?"
        "The red door":
            menu:
                "Open the red door?"
                "Go on":
                    "The red door creaks open."
                "Choose again":
                    jump pick_door
            "A red room lies beyond."
        "The blue door":
            "The blue door is cold to the touch."
            menu:
                "Open the blue door?"
                "Go on":
                    "The blue door swings open."
                "Choose again":
                    "You let go of the handle."
                    jump pick_door
            "A blue room lies beyond."
        "The green door":
            "The green door is painted shut."
            jump pick_door
    "The hall fades behind you."
    return
'''

# The same doors on a screen of text buttons, its prompt the line before
# the `call screen` (the way back passes it, as a lead-in).
SCREEN = '''\
screen door_screen():
    textbutton "The red door" action Return("red")
    textbutton "The blue door" action Return("blue")

''' + LEAD + '''\
label pick_door:
    "Which door?"
    call screen door_screen
    if _return == "red":
        menu:
            "Open the red door?"
            "Go on":
                "The red door creaks open."
            "Choose again":
                jump pick_door
        "A red room lies beyond."
    elif _return == "blue":
        menu:
            "Open the blue door?"
            "Go on":
                "The blue door swings open."
            "Choose again":
                jump pick_door
        "A blue room lies beyond."
    "The hall fades behind you."
    return
'''


def by_id(manifest: dict) -> dict[str, dict[str, Any]]:
    return {b["id"]: b for b in manifest["branches"]}


def routes(manifest: dict, decision: dict) -> list[tuple[Any, ...]]:
    """Each route of ``decision``: (label, first text, last text, result,
    returnTo)."""
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    return [(r["label"], text_of[r["start"]], text_of[r["end"]],
             r.get("result", "ending"), r.get("returnTo"))
            for r in decision["routes"]]


def decision_after(manifest: dict, text: str) -> dict[str, Any]:
    """The decision whose prompt is ``text``."""
    (found,) = [b for b in manifest["branches"] if b["prompt"] == text]
    return found


def fillers(decision: dict) -> list[bool]:
    """Whether each route of ``decision`` is marked `filler`."""
    return [route.get("filler", False) for route in decision["routes"]]


def note_of(ledger: dict, decision_id: str) -> str:
    (note,) = [n["note"] for n in detection(ledger)
               if n.get("note", "").startswith(f"decision {decision_id}:")]
    return note


def test_a_confirmation_menu_goes_back_to_the_menu_holding_it(
        tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, MENU)
    outer = decision_after(manifest, "Which door?")
    red = decision_after(manifest, "Open the red door?")
    blue = decision_after(manifest, "Open the blue door?")
    assert routes(manifest, red) == [
        ("Go on", "The red door creaks open.", "The red door creaks open.",
         "continue", None),
        # Nothing of its own: its choice text as its line.
        ("Choose again", "Choose again", "Choose again", "return",
         outer["id"])]
    assert routes(manifest, blue) == [
        ("Go on", "The blue door swings open.", "The blue door swings open.",
         "continue", None),
        # What its block shows before the jump.
        ("Choose again", "You let go of the handle.",
         "You let go of the handle.", "return", outer["id"])]
    # The red "Choose again" holds only its choice's text: filler. The
    # blue one shows a line of its own, and the green door's plain
    # "return" goes back to its own menu: no mark.
    assert fillers(red) == [False, True]
    assert fillers(blue) == [False, False]
    assert fillers(outer) == [False, False, False]
    # The nested menus continue in their routes, where "Go on" meets the
    # route's next line, not at the outer join.
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert text_of[red["continueAt"]] == "A red room lies beyond."
    assert text_of[blue["continueAt"]] == "A blue room lies beyond."
    assert routes(manifest, outer) == [
        # The red route opens with the nested menu: its choice text leads.
        ("The red door", "The red door", "A red room lies beyond.",
         "continue", None),
        ("The blue door", "The blue door is cold to the touch.",
         "A blue room lies beyond.", "continue", None),
        # A jump back to its own menu: the plain "return", as before.
        ("The green door", "The green door is painted shut.",
         "The green door is painted shut.", "return", None)]
    assert text_of[outer["continueAt"]] == "The hall fades behind you."
    assert menu_reports(ledger) == []
    note = note_of(ledger, red["id"])
    assert ("'Choose again' return (goes back to the choice at "
            "game/script.rpy:5)") in note
    assert f"Choose-again-2 goes back to {outer['id']}" in note
    assert "'The green door' return (jumps back to the menu)" \
        in note_of(ledger, outer["id"])
    proc = run_kinetic("report", str(out))
    assert proc.returncode == 0, proc.stderr
    assert f"return, goes back to {outer['id']}" in proc.stdout
    check_folder(tmp_path, out, manifest)


def test_a_confirmation_menu_goes_back_to_a_screen_choice(
        tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, SCREEN)
    outer = decision_after(manifest, "Which door?")
    assert outer["id"].startswith("screen-")
    for colour in ("red", "blue"):
        nested = decision_after(manifest, f"Open the {colour} door?")
        assert [r[3:] for r in routes(manifest, nested)] == [
            ("continue", None), ("return", outer["id"])]
        assert fillers(nested) == [False, True]
        assert ("'Choose again' return (goes back to the choice at "
                "game/script.rpy:10 through its lead-in at "
                "game/script.rpy:9)") in note_of(ledger, nested["id"])
    assert [r[3] for r in routes(manifest, outer)] == ["continue",
                                                       "continue"]
    assert fillers(outer) == [False, False]
    assert texts(manifest) == [
        "You stand in a hall of doors.", "Which door?", "The red door",
        "The red door creaks open.", "Choose again",
        "A red room lies beyond.", "The blue door",
        "The blue door swings open.", "Choose again",
        "A blue room lies beyond.", "The hall fades behind you."]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# The screen's doors again, the red "Choose again" showing a picture
# before its jump and the blue one a line: neither is filler.
SCREEN_SHOWN = SCREEN.replace('''\
            "Choose again":
                jump pick_door
        "A red room lies beyond."''', '''\
            "Choose again":
                scene bg
                jump pick_door
        "A red room lies beyond."''').replace('''\
            "Choose again":
                jump pick_door
        "A blue room lies beyond."''', '''\
            "Choose again":
                "You let go of the handle."
                jump pick_door
        "A blue room lies beyond."''')


def test_a_screen_choice_s_go_back_routes_showing_content_are_no_filler(
        tmp_path: Path) -> None:
    assert SCREEN_SHOWN.count("scene bg") == 2
    assert "You let go of the handle." in SCREEN_SHOWN
    out, manifest, ledger = extract(tmp_path, SCREEN_SHOWN)
    outer = decision_after(manifest, "Which door?")
    red = decision_after(manifest, "Open the red door?")
    blue = decision_after(manifest, "Open the blue door?")
    by_item = {i["id"]: i for i in manifest["items"]}
    (red_back,) = [r for r in red["routes"] if "returnTo" in r]
    assert red_back["returnTo"] == outer["id"]
    assert by_item[red_back["start"]]["type"] == "image"
    assert red_back["start"] == red_back["end"]
    assert routes(manifest, blue)[1] == (
        "Choose again", "You let go of the handle.",
        "You let go of the handle.", "return", outer["id"])
    assert fillers(red) == [False, False]
    assert fillers(blue) == [False, False]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


TWO_LEVELS = LEAD + '''\
label pick_door:
    menu:
        "Which door?"
        "The red door":
            "Beyond the red door, two paths split."
            menu:
                "Which path?"
                "The left path":
                    menu:
                        "Take the left path?"
                        "Go on":
                            "The left path winds downhill."
                        "Back to the doors":
                            "You turn around and walk back."
                            jump pick_door
                    "The left path ends at a gate."
                "The right path":
                    "The right path climbs a hill."
            "The red wing is quiet."
        "The blue door":
            "A blue room lies beyond."
    "The hall fades behind you."
    return
'''


def test_a_choice_goes_back_two_levels(tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, TWO_LEVELS)
    outer = decision_after(manifest, "Which door?")
    paths = decision_after(manifest, "Which path?")
    left = decision_after(manifest, "Take the left path?")
    assert routes(manifest, left) == [
        ("Go on", "The left path winds downhill.",
         "The left path winds downhill.", "continue", None),
        ("Back to the doors", "You turn around and walk back.",
         "You turn around and walk back.", "return", outer["id"])]
    # The menu between is a decision whose routes meet at its own join.
    assert routes(manifest, paths) == [
        ("The left path", "The left path", "The left path ends at a gate.",
         "continue", None),
        ("The right path", "The right path climbs a hill.",
         "The right path climbs a hill.", "continue", None)]
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    assert text_of[paths["continueAt"]] == "The red wing is quiet."
    assert [r[3:] for r in routes(manifest, outer)] == [
        ("continue", None), ("continue", None)]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


ONLY_BACK = LEAD + '''\
label pick_door:
    menu:
        "Which door?"
        "The red door":
            "The red door is locked."
            menu:
                "What now?"
                "Knock and go back":
                    "Nobody answers."
                    jump pick_door
                "Walk back":
                    "You walk back."
                    jump pick_door
        "The blue door":
            "A blue room lies beyond."
    "The hall fades behind you."
    return
'''


def test_a_menu_whose_every_choice_goes_back_goes_back_with_its_route(
        tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, ONLY_BACK)
    outer = decision_after(manifest, "Which door?")
    inner = decision_after(manifest, "What now?")
    # The red route goes back to the doors when it ends, whichever choice
    # of the menu in it was picked (docs/plan.md Phase 69 item 8b).
    assert routes(manifest, outer) == [
        ("The red door", "The red door is locked.", "You walk back.",
         "return", None),
        ("The blue door", "A blue room lies beyond.",
         "A blue room lies beyond.", "continue", None)]
    assert routes(manifest, inner) == [
        ("Knock and go back", "Nobody answers.", "Nobody answers.",
         "continue", None),
        ("Walk back", "You walk back.", "You walk back.", "continue", None)]
    # Past the end of the route, which is where it ends.
    assert inner["continueAt"] == outer["continueAt"]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_previous_ids_follow_a_renamed_decision_gone_back_to(
        tmp_path: Path) -> None:
    first, manifest, _ledger = extract(tmp_path, MENU)
    outer = decision_after(manifest, "Which door?")
    shipped = tmp_path / "shipped"
    shutil.copytree(first, shipped)
    path = shipped / "manifest.json"
    path.write_text(path.read_text("utf-8").replace(
        f'"{outer["id"]}"', '"doors"'), "utf-8")
    again = tmp_path / "again"
    with redirect_stdout(StringIO()):
        assert cli_main([str(tmp_path / "proj"), str(again),
                         "--previous", str(shipped)]) == 0
    new = json.loads((again / "manifest.json").read_text("utf-8"))
    assert decision_after(new, "Which door?")["id"] == "doors"
    assert [r.get("returnTo") for b in new["branches"]
            for r in b["routes"] if "returnTo" in r] == ["doors", "doors"]
    # The filler mark stays with the red "Choose again" (Phase 64 item 4).
    assert fillers(decision_after(new, "Open the red door?")) == [False,
                                                                  True]
    assert fillers(decision_after(new, "Open the blue door?")) == [False,
                                                                   False]
    proc = run_kinetic("validate", str(again), "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    # `kinetic ids match --out` writes the mark through too.
    matched = tmp_path / "matched"
    proc = run_kinetic("ids", "match", str(shipped), str(first),
                       "--out", str(matched))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    renamed = json.loads((matched / "manifest.json").read_text("utf-8"))
    assert decision_after(renamed, "Which door?")["id"] == "doors"
    assert fillers(decision_after(renamed, "Open the red door?")) == [
        False, True]
    proc = run_kinetic("validate", str(matched), "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr
