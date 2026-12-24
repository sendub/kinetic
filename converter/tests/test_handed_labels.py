"""Labels a game hands its own code, which jumps to them later
(docs/plan.md Phase 68 item 16e; kinetic_extract.handed_labels,
flow.handed_starts, flow.screen_calls; docs/extracting.md, "Free-roam
games: labels handed to the game's code").

A free-roam game keeps its scenes' label names in objects, in lists its
screens loop over, in rooms it fills as the story goes and in data files,
and one line of its Python jumps to whichever is due. Label flow names
none of those scenes, so none was read. Now each is read after the story,
once the label or the scene that brings it on has been.

Each case converts a synthetic project and reads the manifest and the
build ledger; the walks to the end are test_handed_labels_walks.py.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import handed_labels
from kinetic_extract.cli import main as cli_main
from test_hubs import convert, synthetic, texts

# Events kept as objects and run by a helper's jump. They are written out
# of story order: `tide` is brought on by the start, `lamp` by the object
# before it, `storm` by the scene that adds it.
EVENTS = """\
define n = Character("Nell")
default pending = []

init python:
    class Event(object):
        def __init__(self, place, label, after=None):
            self.place = place
            self.label = label
            self.after = after

    def add_event(name):
        pending.append(name)

    def visit(place):
        for name in pending:
            event = getattr(store, name)
            if event.place == place:
                target = event.label
                renpy.jump(target)

define storm = Event("pier", "storm_scene")
define lamp = Event("tower", label="lamp_scene")
define tide = Event("pier", label="tide_scene", after="lamp")

label start:
    scene black
    n "The boat is late again."
    $ add_event("tide")
    $ visit("pier")
    return

label storm_scene:
    n "The storm breaks at last."
    n "The end."
    return

label lamp_scene:
    n "The lamp needs oil."
    $ add_event("storm")
    return

label tide_scene:
    n "The tide has turned."
    return

label old_draft:
    n "Nothing names this draft."
    return
"""

# Doors made in a loop over places the story adds as it goes.
PLACES = """\
define n = Character("Nell")
default places = []

init python:
    class Place(object):
        def __init__(self, icon, to, x, y):
            self.icon = icon
            self.to = to
            self.x, self.y = x, y

screen town_map():
    for p in places:
        textbutton p.icon action Call(p.to) xpos p.x ypos p.y

label start:
    scene black
    n "We have a map now."
    $ bakery = Place("Bakery", "bakery_visit", 10, 20)
    $ places.append(bakery)
    show screen town_map
    $ ui.interact()
    return

label harbour_visit:
    n "Nets dry along the wall."
    n "The end."
    return

label bakery_visit:
    n "The baker waves us in."
    $ places.append(Place("Harbour", "harbour_visit", 30, 40))
    return
"""

# Rooms filled at run time by a call that names a label, and things in a
# room whose label is the room's name and the thing's, joined.
ROOMS = """\
define n = Character("Nell")
default here = "Front Hall"

init python:
    class Thing(object):
        def __init__(self, name):
            self.name = name

    class Room(object):
        def __init__(self, name, things):
            self.name = name
            self.things = things
            self.events = []

    class House(object):
        def __init__(self):
            self.rooms = {}

        def add(self, room):
            self.rooms[room.name] = room

        def set_event(self, room, label, day=None):
            self.rooms[room].events.append((label, day))

        def enter(self, room):
            for label, day in self.rooms[room].events:
                renpy.jump(label)

    house = House()
    house.add(Room("Front Hall", [Thing("clock"), Thing("mirror")]))
    house.add(Room("Attic", [Thing("trunk")]))

screen room_things():
    for thing in house.rooms[here].things:
        textbutton thing.name action Jump(here.replace(" ", "_") + "_" + thing.name)

label start:
    scene black
    n "The house is ours for the summer."
    $ house.set_event("Attic", "attic_noise", day=2)
    $ here = "Attic"
    $ house.enter(here)
    return

label Attic_trunk:
    n "The trunk holds old letters."
    return

label Front_Hall_mirror:
    n "The mirror is cracked."
    n "The end."
    return

label Front_Hall_clock:
    n "The clock has stopped."
    return

label attic_noise:
    n "Something scratches overhead."
    return

label Cellar_trunk:
    n "No room is named so."
    return
"""

# A move action class naming a place, the jump in its `__call__`.
MOVES = """\
define n = Character("Nell")

init python:
    class MoveTo(Action):
        def __init__(self, place, minutes=5):
            self.place = place
            self.minutes = minutes

        def __call__(self):
            renpy.jump("at_%s" % self.place)

screen street():
    textbutton "Library" action MoveTo("library", 10)
    textbutton "Station" action [SetVariable("late", True), MoveTo(place="station")]

label start:
    scene black
    n "The street is empty."
    show screen street
    $ ui.interact()
    return

label at_station:
    n "The last train has gone."
    n "The end."
    return

label at_library:
    n "The library smells of dust."
    return
"""

# A quest framework's `label=` keyword, kept by its `**fields`.
QUESTS = """\
define n = Character("Nell")

init python:
    class Log(object):
        def __init__(self):
            self.steps = []

        def step(self, title, **fields):
            fields["title"] = title
            self.steps.append(fields)

        def run(self):
            step = self.steps.pop(0)
            if step.get("label"):
                renpy.call_in_new_context(step["label"])

    log = Log()

label start:
    scene black
    n "There is work to do."
    $ log.step("Mend the fence", label="mend_fence")
    $ log.run()
    return

label paint_gate:
    n "The gate is green now."
    n "The end."
    return

label mend_fence:
    n "Three posts were rotten."
    $ log.step("Paint the gate", label="paint_gate")
    return
"""

# Rooms or quests kept in a data file, read by the game's Python.
DATA_JSON = """\
define n = Character("Nell")

init python:
    import json
    with renpy.file("data/rooms.json") as f:
        rooms = json.load(f)

    def enter(name):
        room = rooms[name]
        renpy.jump(room["enter"])

label start:
    scene black
    n "Pick a door."
    $ enter("study")
    return

label in_garden:
    n "The roses are out."
    n "The end."
    return

label in_study:
    n "The desk is locked."
    return
"""
ROOMS_JSON = {"study": {"enter": "in_study", "exits": ["garden"]},
              "garden": {"enter": "in_garden", "exits": ["study"]}}

DATA_INI = DATA_JSON.replace("import json", "import configparser").replace(
    """    with renpy.file("data/rooms.json") as f:
        rooms = json.load(f)
""", """    rooms = configparser.ConfigParser()
    rooms.read(config.gamedir + "/data/rooms.ini")
""")
ROOMS_INI = """\
[study]
enter = in_study

[garden]
enter = in_garden
"""

# A room's hotspots, their jumps kept as text for `eval`.
HOTSPOTS = """\
define n = Character("Nell")

init python:
    spots = {
        "cove": [[(10, 10, 50, 50), 'Jump("rock_pool")'],
                 [(80, 10, 50, 50), 'Jump("sea_cave")']],
    }

screen cove():
    for area, act in spots["cove"]:
        button area area action eval(act)

label start:
    scene black
    n "The path ends at the cove."
    show screen cove
    $ ui.interact()
    return

label rock_pool:
    n "A crab hides under a stone."
    return

label sea_cave:
    n "The cave goes further than we thought."
    n "The end."
    return
"""

# A room the story comes back to, kept for a test no script settles, its
# buttons `Call ("x")`; no story shows the last screen.
SHOWN_CALLS = """\
define n = Character("Nell")
default warm = False

screen kitchen():
    if warm:
        textbutton "Kettle" action Call ("kettle")
    textbutton "Window" action Call ("window")
    textbutton "Bed" action Jump("night")

screen debug_menu():
    textbutton "Test" action Call ("test_scene")

label start:
    scene black
    menu:
        "Go in":
            $ warm = renpy.random.random() < 0.5
            jump kitchen_room
        "Wait":
            n "The snow gets deeper."
            jump kitchen_room

label kitchen_room:
    call screen kitchen
    jump kitchen_room

label window:
    n "Snow on the sill."
    n "The end."
    return

label kettle:
    n "The kettle sings."
    return

label night:
    n "Night falls."
    return

label test_scene:
    n "Only a tester sees this."
    return
"""


def handed(ledger: dict[str, Any]) -> list[str]:
    return [h["label"] for h in ledger["walk"]["handedLabels"]]


def unread(ledger: dict[str, Any]) -> list[str]:
    return [u["label"] for u in ledger["walk"]["labelsUnreached"]]


def data_file(name: str, text: str) -> Callable[[Path], None]:
    def add(game: Path) -> None:
        (game / "data").mkdir(parents=True, exist_ok=True)
        (game / "data" / name).write_text(text, encoding="utf-8")
    return add


FORMS: dict[str, tuple[str, Callable[[Path], None] | None]] = {
    "events": (EVENTS, None),
    "places": (PLACES, None),
    "rooms": (ROOMS, None),
    "moves": (MOVES, None),
    "quests": (QUESTS, None),
    "json": (DATA_JSON, data_file("rooms.json", json.dumps(ROOMS_JSON))),
    "ini": (DATA_INI, data_file("rooms.ini", ROOMS_INI)),
    "hotspots": (HOTSPOTS, None),
    "shown_calls": (SHOWN_CALLS, None),
}
# What each reads, in order, and the labels left unread.
READ: dict[str, tuple[list[str], list[str]]] = {
    "events": (["The boat is late again.", "The tide has turned.",
                "The lamp needs oil.", "The storm breaks at last.",
                "The end."], ["old_draft"]),
    "places": (["We have a map now.", "The baker waves us in.",
                "Nets dry along the wall.", "The end."], []),
    "rooms": (["The house is ours for the summer.",
               "Something scratches overhead.", "The trunk holds old letters.",
               "The clock has stopped.", "The mirror is cracked.",
               "The end."], ["Cellar_trunk"]),
    "moves": (["The street is empty.", "The library smells of dust.",
               "The last train has gone.", "The end."], []),
    "quests": (["There is work to do.", "Three posts were rotten.",
                "The gate is green now.", "The end."], []),
    "json": (["Pick a door.", "The desk is locked.", "The roses are out.",
              "The end."], []),
    "ini": (["Pick a door.", "The desk is locked.", "The roses are out.",
             "The end."], []),
    "hotspots": (["The path ends at the cove.",
                  "A crab hides under a stone.",
                  "The cave goes further than we thought.", "The end."],
                 []),
    "shown_calls": (["Go in", "The snow gets deeper.", "Night falls.",
                     "The kettle sings.", "Snow on the sill.", "The end."],
                    ["test_scene"]),
}


def written(tmp_path: Path, script: str,
            extra: Callable[[Path], None] | None = None) -> Path:
    """A project of ``script``, with the files ``extra`` adds."""
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    if extra is not None:
        extra(game)
    return game.parent


def form(tmp_path: Path, name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    return convert(written(tmp_path, *FORMS[name]), tmp_path / "out")


@pytest.mark.parametrize("name", sorted(FORMS))
def test_the_scenes_are_read_as_the_game_brings_them_on(
        name: str, tmp_path: Path) -> None:
    manifest, ledger = form(tmp_path, name)
    lines, left = READ[name]
    assert texts(manifest) == lines
    assert unread(ledger) == left


def test_the_ledger_names_each_label_and_where_it_is_handed(
        tmp_path: Path) -> None:
    _manifest, ledger = form(tmp_path, "events")
    assert ledger["walk"]["handedLabels"] == [
        {"label": "tide_scene", "source": "game/script.rpy:23"},
        {"label": "lamp_scene", "source": "game/script.rpy:22"},
        {"label": "storm_scene", "source": "game/script.rpy:21"}]
    assert ledger["walk"]["startWays"] == []


def test_a_data_files_label_is_named_by_the_file(tmp_path: Path) -> None:
    _manifest, ledger = form(tmp_path, "json")
    assert ledger["walk"]["handedLabels"] == [
        {"label": "in_study", "source": "data/rooms.json"},
        {"label": "in_garden", "source": "data/rooms.json"}]


def test_a_data_file_no_script_reads_hands_nothing(tmp_path: Path) -> None:
    script = DATA_JSON.replace("import json", "import re").replace(
        "json.load(f)", "read_rooms(f)")
    project = written(tmp_path, script,
                      data_file("rooms.json", json.dumps(ROOMS_JSON)))
    manifest, ledger = convert(project, tmp_path / "out")
    assert texts(manifest) == ["Pick a door."]
    assert unread(ledger) == ["in_garden", "in_study"]


def test_a_label_kept_but_never_jumped_to_is_not_read(tmp_path: Path
                                                      ) -> None:
    # The events above with the jump taken out: the objects only name
    # their labels.
    script = EVENTS.replace("renpy.jump(target)", "renpy.log(target)")
    manifest, ledger = synthetic(tmp_path, script)
    assert texts(manifest) == ["The boat is late again."]
    assert handed(ledger) == []


def test_text_no_code_runs_is_no_jump(tmp_path: Path) -> None:
    script = HOTSPOTS.replace("action eval(act)", "action NullAction()")
    manifest, ledger = synthetic(tmp_path, script)
    assert texts(manifest) == ["The path ends at the cove."]
    assert handed(ledger) == []


def test_a_label_the_story_reaches_is_read_there_once(tmp_path: Path
                                                      ) -> None:
    script = EVENTS.replace('    $ visit("pier")\n',
                            "    call lamp_scene\n")
    manifest, ledger = synthetic(tmp_path, script)
    assert texts(manifest) == [
        "The boat is late again.", "The lamp needs oil.",
        "The storm breaks at last.", "The end.", "The tide has turned."]
    assert handed(ledger) == ["storm_scene", "tide_scene"]


def test_a_computed_jump_does_not_take_them(tmp_path: Path) -> None:
    # The start calls a tale its code picks: the events are no tale.
    script = EVENTS.replace('    $ visit("pier")\n',
                            "    call expression pick_tale()\n"
                            '    n "Bedtime."\n').replace(
        "label storm_scene:", """\
label fox_tale:
    n "A fox went out."
    return

label storm_scene:""").replace("define storm =", """\
define tales = ["fox_tale"]
define storm =""")
    manifest, ledger = synthetic(tmp_path, script)
    assert texts(manifest) == [
        "The boat is late again.", "A fox went out.", "Bedtime.",
        "The tide has turned.", "The lamp needs oil.",
        "The storm breaks at last.", "The end."]
    assert handed(ledger) == ["tide_scene", "lamp_scene", "storm_scene"]


def test_a_value_the_story_sets_is_not_known_in_a_handed_scene(
        tmp_path: Path) -> None:
    # The scene may play before the boots are bought or after: both
    # arms are read, where the variable's default would drop one.
    script = PLACES.replace("default places = []",
                            "default places = []\ndefault boots = False"
                            ).replace(
        '    n "Nets dry along the wall."\n',
        '    if boots:\n'
        '        n "My new boots stay dry."\n'
        '    else:\n'
        '        n "My feet are soaked."\n').replace(
        "    $ places.append(bakery)\n",
        "    $ places.append(bakery)\n    $ boots = True\n")
    manifest, ledger = synthetic(tmp_path, script)
    lines = texts(manifest)
    assert "My new boots stay dry." in lines
    assert "My feet are soaked." in lines
    assert ledger["coverage"]["dropped"] == 0


def test_a_label_option_starts_no_handed_label(tmp_path: Path) -> None:
    project, out = written(tmp_path, EVENTS), tmp_path / "out"
    assert cli_main([str(project), str(out), "--label", "lamp_scene"]) == 0
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    assert ledger["walk"]["handedLabels"] == []


# -- the reader alone ------------------------------------------------------


def names(script: str) -> list[str]:
    return [h.label for h in handed_labels.handed(
        [("game/script.rpy", script)]).labels]


JUMPER = """\
init python:
    def go(where):
        renpy.jump({target})
"""


@pytest.mark.parametrize("target, call, label", [
    ('"to_" + where', 'go("mill")', "to_mill"),
    ('"to_%s" % where', 'go("mill")', "to_mill"),
    ('"to_{}".format(where)', 'go("mill")', "to_mill"),
    ('f"to_{where}"', 'go("mill")', "to_mill"),
    ('where.replace(" ", "_").lower()', 'go("To Mill")', "to_mill"),
    ("where", 'renpy.run(Function(go, "to_mill"))', "to_mill"),
    ("where", 'go(where="to_mill")', "to_mill"),
    ("where", 'go("to_mill" if wet else "to_barn")', "to_mill"),
    ("where or fallback", 'go(None)\n    $ fallback = "to_mill"',
     "to_mill"),
])
def test_how_a_name_is_followed(target: str, call: str, label: str) -> None:
    script = (JUMPER.format(target=target)
              + f"\nlabel start:\n    $ {call}\n    return\n"
              f'\nlabel {label}:\n    "Flour."\n    return\n')
    assert names(script) == [label]


def test_an_attribute_of_another_name_is_not_the_label() -> None:
    script = """\
init python:
    class Shop(object):
        def __init__(self, title, label):
            self.title = title
            self.label = label
    mill = Shop("bridge", "mill")
    def go(shop):
        renpy.jump(shop.label)

label mill:
    "Flour."
    return

label bridge:
    "Water."
    return
"""
    assert names(script) == ["mill"]


def test_a_joined_name_of_many_parts_is_found_among_the_labels() -> None:
    # 60 rooms by 60 things by 60 hours: 216,000 names, one a label.
    script = "init python:\n" + "".join(
        f"    rooms.append('r{k}')\n    things.append('t{k}')\n"
        f"    hours.append('h{k}')\n" for k in range(60)) + """\
    def go():
        for r in rooms:
            for t in things:
                for h in hours:
                    renpy.jump(r + "_" + t + "_" + h)

label r7_t31_h59:
    "Late."
    return
"""
    assert names(script) == ["r7_t31_h59"]
