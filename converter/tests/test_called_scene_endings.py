"""Routes that leave a scene by its `return` (docs/plan.md Phase 68 item
16g; docs/extracting.md, "Scenes that return early").

A scene the game calls goes back to its caller at a `return`, so a choice
or an `if` arm that shows a line and returns goes on with the story there:
at the next scene laid out, or after the call. It was marked `"ending"`
where the scene is called by a button of a screen kept as before at the
end of a route, is one of a computed call's labels, or is called by the
game's own code. A route that does end the story stays an ending.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import routes
from kinetic_extract.cli import main as cli_main
from kinetic_extract.handed_labels import handed

START = '''default late = False
define a = Character("Ada")
define b = Character("Ben")
label start:
    "We begin."
    menu:
        "When do you leave?"
        "Late":
            $ late = True
            "Late it is."
        "Early":
            "Early it is."
'''

# Three scenes: an early `return` in an arm, one in a menu's choice whose
# other choices read on together, and a chain that ends its label.
SCENES = '''label one:
    "The first door."
    if late:
        a "No time, sorry."
        return
    a "Stay a while."
    a "Sit down."
    return
label two:
    "The second door."
    menu:
        "Stay?"
        "Leave":
            b "Bye, then."
            return
        "Talk":
            b "Let us talk."
        "Sing":
            b "Let us sing."
    b "That was nice."
    return
label three:
    "The third door."
    if late:
        a "It is late."
        return
    else:
        a "It is early."
        return
'''

# The buttons of a screen kept as before, shown at the end of a route.
BY_SCREEN = START + '''    menu:
        "Where to?"
        "The hall":
            "To the hall."
            call screen hall()
        "The yard":
            "To the yard."
    "Afterwards."
    "The end."
    return
screen hall():
    textbutton "1" action Call("one")
    textbutton "2" action Call("two")
    textbutton "3" action Call("three")
''' + SCENES

# A computed call, each label read in turn at the call.
BY_NAME = START + '''    $ door = renpy.random.choice(["one", "two", "three"])
    call expression door
    "Afterwards."
    "The end."
    return
''' + SCENES

# The game's own code, given the labels and calling them: read after the
# story, one after another.
BY_CODE = START + '''    $ first.open()
    "The end."
    return
init python:
    class Door(object):
        def __init__(self, label):
            self.label = label
        def open(self):
            renpy.call(self.label)
define first = Door("one")
define second = Door("two")
define third = Door("three")
''' + SCENES + '''label last:
    "The last door."
    return
define fourth = Door("last")
'''

# Routes that end the story: before the call, past it, and in a scene the
# game's code jumps to, which returns to nothing.
ENDINGS = START + '''    call one
    menu:
        "Give up?"
        "Give up":
            "You give up."
            return
        "Go on":
            "You go on."
    "The end."
    $ first.open()
    return
init python:
    class Door(object):
        def __init__(self, label):
            self.label = label
        def open(self):
            renpy.jump(self.label)
define first = Door("two")
define second = Door("three")
''' + SCENES


def project(tmp_path: Path, script: str) -> Path:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    return game.parent


def convert(tmp_path: Path, script: str) -> dict[str, Any]:
    root, out = project(tmp_path, script), tmp_path / "out"
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        assert cli_main([str(root), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    assert routes.build_model(manifest).unreachable == []
    return manifest


def ways(manifest: dict[str, Any]) -> dict[str, tuple[str, str | None]]:
    """Each route's first line -> its result and the line its decision
    goes on at."""
    text = {i["id"]: i.get("text") for i in manifest["items"]}
    return {text[route["start"]]: (route["result"],
                                   text.get(branch.get("continueAt")))
            for branch in manifest["branches"]
            for route in branch["routes"]}


def scene_ways(last: str) -> dict[str, tuple[str, str | None]]:
    """The routes of SCENES, each scene going on at the next one's first
    line, the last at ``last``."""
    return {
        "No time, sorry.": ("continue", "The second door."),
        "Bye, then.": ("continue", "The third door."),
        "Let us talk.": ("continue", "The third door."),
        "Let us sing.": ("continue", "The third door."),
        "It is late.": ("continue", last),
        "It is early.": ("continue", last)}


@pytest.mark.parametrize(("script", "last"), [
    (BY_SCREEN, "Afterwards."),
    (BY_NAME, "Afterwards."),
    (BY_CODE, "The last door."),
], ids=["screen", "computed", "code"])
def test_a_return_goes_on_with_the_story(tmp_path: Path, script: str,
                                         last: str) -> None:
    manifest = convert(tmp_path, script)
    got = ways(manifest)
    want = scene_ways(last)
    assert {line: got.get(line) for line in want} == want
    # What the menu's other choices read together is laid out once, for
    # them alone.
    text = {i["id"]: i.get("text") for i in manifest["items"]}
    [menu] = [m for m in manifest["branches"] if m["prompt"] == "Stay?"]
    [span] = menu["shared"]
    assert text[span["start"]] == "That was nice."
    assert {r["label"]: r.get("then") for r in menu["routes"]} == {
        "Leave": None, "Talk": span["id"], "Sing": span["id"]}


def test_a_route_that_ends_the_story_stays_an_ending(tmp_path: Path) -> None:
    got = ways(convert(tmp_path, ENDINGS))
    # Called, so it goes on past the call; the story's own `return` ends.
    assert got["No time, sorry."][0] == "continue"
    assert got["You give up."] == ("ending", "The end.")
    assert got["You go on."] == ("continue", "The end.")
    # Scenes the game's code jumps to: their `return` ends the game.
    assert got["Bye, then."] == ("ending", "That was nice.")
    assert got["It is late."] == ("ending", None)


def test_the_last_scene_the_code_calls_has_nothing_after_it(
        tmp_path: Path) -> None:
    script = BY_CODE.replace('define fourth = Door("last")\n', "")
    got = ways(convert(tmp_path, script))
    assert got["Bye, then."] == ("continue", "The third door.")
    assert got["It is late."] == ("ending", None)


def test_scenes_that_are_chains_keep_their_decisions(tmp_path: Path) -> None:
    """Scenes of a picture the game does not have and one chain each: the
    chain before goes on at the line the next one gets, which is a decision
    too, not lines read in a row."""
    scene = '''label {name}:
    scene hall{n}
    if late:
        "Late at door {n}."
        return
    else:
        "Early at door {n}."
    $ seen = {n}
    return
'''
    script = BY_CODE[:BY_CODE.index("label one:")] + "".join(
        scene.format(name=name, n=n)
        for n, name in enumerate(["one", "two", "three"], 1)
    ) + 'label last:\n    "The last door."\n    return\n' \
        'define fourth = Door("last")\n'
    manifest = convert(tmp_path, script)
    got = ways(manifest)
    items = [i.get("text") for i in manifest["items"]]
    for n in (1, 2, 3):
        # Past both routes: the next chain's line, or the last scene's.
        after = items[items.index(f"Early at door {n}.") + 1]
        assert got[f"Late at door {n}."] == ("continue", after)
        assert got[f"Early at door {n}."] == ("continue", after)
    assert after == "The last door."


KNOCK = '''    menu:
        "Knock?"
        "Knock":
            "You knock."
            menu:
                "Who is there?"
                "Run":
                    "You run."
                    return
                "Wait":
                    "You wait."
        "Pass by":
            "You pass by."
    "The door is shut."
'''
RING = KNOCK.replace("nock", "nock again").replace(
    "You run", "You run off").replace("You wait", "You wait more").replace(
    "You pass by", "You pass it by").replace("is shut", "opens")


def knocking(script: str) -> str:
    return script.replace('    "The first door."\n',
                          '    "The first door."\n' + KNOCK + RING)


def test_a_return_inside_a_route_that_reads_on_in_the_scene(
        tmp_path: Path) -> None:
    """In a scene the game's code calls, the outer decisions go on in their
    scene, as ones with no `return` in them do. An inner one's ways part
    for good, one to the scene's rest and one past it: it stays a decision,
    its early `return` an ending."""
    got = ways(convert(tmp_path, knocking(BY_CODE)))
    for lines, after in (
            (("You knock.", "You pass by.", "You wait."),
             "The door is shut."),
            (("You knock again.", "You pass it by.", "You wait more."),
             "The door opens.")):
        assert {got[line] for line in lines} == {("continue", after)}
    assert got["You run."] == ("ending", "The door is shut.")
    assert got["You run off."] == ("ending", "The door opens.")
    assert got["No time, sorry."] == ("continue", "The second door.")


def test_a_return_inside_a_route_of_a_scene_called_by_a_computed_name(
        tmp_path: Path) -> None:
    """The one that returns goes on at the next scene, and so do the rest,
    past what they share of this one (docs/plan.md Phase 69 item 9b)."""
    manifest = convert(tmp_path, knocking(BY_NAME))
    got = ways(manifest)
    for line in ("You knock.", "You run.", "You wait.", "You pass by.",
                 "You knock again.", "You run off.", "You wait more.",
                 "You pass it by.", "No time, sorry."):
        assert got[line] == ("continue", "The second door."), line
    text = {i["id"]: i.get("text") for i in manifest["items"]}
    then = {text[r["start"]]: r.get("then") for b in manifest["branches"]
            for r in b["routes"]}
    spans = {s["id"]: (text[s["start"]], text[s["end"]])
             for b in manifest["branches"] for s in b.get("sharedHolding", [])}
    assert then["You run."] is then["You run off."] is None
    for lines, span in (
            (("You wait.", "You pass by."), ("The door is shut.",
                                             "Sit down.")),
            (("You wait more.", "You pass it by."), ("The door opens.",
                                                     "Sit down."))):
        assert {spans[then[line]] for line in lines} == {span}


def test_only_a_label_every_jump_calls_comes_back() -> None:
    """`Handed.called`: a label the code may jump to as well does not."""
    def called(*code: str) -> dict[str, bool]:
        script = "\n".join(["label one:", "    return", "label two:",
                            "    return", *code])
        return {h.label: h.called
                for h in handed([("game/script.rpy", script)]).labels}

    assert called('$ d = "one"', "$ renpy.call(d)") == {"one": True}
    assert called('$ d = "one"', "call expression d") == {"one": True}
    assert called('$ d = "one"', "jump expression d") == {"one": False}
    assert called('$ d = "one"', "$ renpy.call(d)", '$ e = "one"',
                  "$ renpy.jump(e)") == {"one": False}
    assert called('$ d = "one"', "$ renpy.call(d)",
                  '$ renpy.jump("one")') == {"one": False}
    assert called("""$ doors = ["Call('one')", "Jump('two')"]""",
                  "$ renpy.run(eval(doors[0]))") == {
                      "one": True, "two": False}
