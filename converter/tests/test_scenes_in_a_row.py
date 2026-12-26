"""Scenes a route holds one after another (docs/plan.md Phase 68 item
16f; docs/extracting.md, "Scenes read one after another").

The buttons of a screen kept as before each call a scene, and an `if`
chain not converted has a call in each arm: the converter reads them in a
row. A decision in one of them, whose choices the game's own flow takes
back past them all, goes on at the scene laid out next, so no reading
skips it.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import routes
from kinetic_extract.cli import main as cli_main

# A map screen read as before, in a route: its three doors in a row. The
# second's last chains meet where the route does.
DOORS = '''default room = "hall"
default brave = False
default where = ""
default sleepy = False
define a = Character("Ada")
label start:
    scene yard
    "We begin."
    menu:
        "Where to?"
        "The hall":
            $ room = "hall"
            "To the hall."
        "The yard":
            $ room = "yard"
            "To the yard."
    "On the way."
    call hall_events
    if room == "hall":
        scene hall
        call screen hall_spots()
    "After the hall."
    return
label hall_events:
    "A noise."
    return
screen hall_spots():
    imagemap:
        ground "hall"
        hotspot (0, 0, 10, 10):
            hovered SetVariable("where", _("one"))
            action Call("door_one")
        hotspot (20, 0, 10, 10):
            if sleepy:
                action Call("door_two")
            elif not sleepy:
                action Call("no_time")
        hotspot (40, 0, 10, 10):
            action Call("door_three")
label door_one:
    menu:
        "Knock?"
        "Knock":
            $ brave = True
            a "Knock knock."
        "Listen":
            a "Quiet."
    scene yard
    a "Door one."
    return
label no_time:
    if sleepy and not brave:
        a "I must hurry."
        return
    if where == "one":
        scene hall
        a "She has gone."
    elif where == "two":
        a "Not now."
    return
label door_two:
    scene hall
    a "Door two."
    return
label door_three:
    scene yard
    a "Door three."
    if brave:
        a "Door three, bravely."
    else:
        a "Door three, quietly."
    return
'''

# Loops, whose blocks are read in a row, in a route: a call in each.
DAYS = '''\
define a = Character("Ada")
default days = ["Fri", "Sat"]
default today = 0
default hour = 0
default key = False
label start:
    scene yard
    "We begin."
    menu:
        "Which?"
        "Take the key":
            $ key = True
            "You take the key."
        "Leave it":
            "You leave it."
    call peek
    "On the way."
    return
label peek:
    call hush
    if key:
        while days[today] == "Fri":
            if hour == 2:
                call friday
        while days[today] == "Sat":
            if hour == 1:
                call saturday
    else:
        a "Nobody."
    call hush
    return
label hush:
    $ key = key
    return
label friday:
    scene hall
    menu:
        "Knock?"
        "Knock":
            a "Knock knock."
        "Listen":
            a "Quiet."
    return
label saturday:
    scene yard
    a "Saturday at last."
    return
'''


def project(tmp_path: Path, script: str) -> Path:
    images = tmp_path / "proj" / "game" / "images"
    images.mkdir(parents=True)
    for name, colour in (("yard", (40, 90, 60)), ("hall", (90, 60, 40))):
        Image.new("RGB", (64, 36), colour).save(images / f"{name}.png")
    (images.parent / "script.rpy").write_text(script, encoding="utf-8")
    return images.parent.parent


@pytest.mark.parametrize(("script", "then"), [
    (DOORS, {"where is one": "Door three.",
             "sleepy is not set or brave is set": "Door three.",
             "If you chose: Knock": "After the hall."}),
    (DAYS, {"Knock": "Saturday at last."}),
])
def test_a_decision_goes_on_at_the_scene_laid_out_next(
        tmp_path: Path, script: str, then: dict[str, str]) -> None:
    root, out = project(tmp_path, script), tmp_path / "out"
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        assert cli_main([str(root), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    assert routes.build_model(manifest).unreachable == []
    texts = {i["id"]: i.get("text") for i in manifest["items"]}
    went = {route["label"]: texts.get(branch.get("continueAt"))
            for branch in manifest["branches"]
            for route in branch["routes"]}
    assert {label: went[label] for label in then} == then
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    assert any("read on at the scene laid out after it" in b.get("note", "")
               for b in ledger["branchDetection"])
