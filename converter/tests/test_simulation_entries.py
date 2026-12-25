"""Free-roam worlds entered by other ways (docs/plan.md Phase 68 item 9b;
kinetic_extract.hubs, kinetic_extract.simulation).

A hub or a dispatcher is played by story day from where the story comes
to its world: a loop entered at a label other than the hub's, a loop
holding `label start`, a way in from an arm of an `if` chain the walk
does not convert, the world's screen shown where the story first comes
to it (outside the loop), rooms a map's buttons lead to (each its own
screen) and a hub's screen shown inside an `if` arm the values decide.
Before, each such hub was kept and the walk read its buttons' targets one
after another. Each case converts a synthetic project end to end and
reads the manifest and the build ledger; the walks to the end are
test_simulation_entries_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import hub, synthetic, texts

# A loop the story enters at `morning`, which jumps on to the hub.
ELSEWHERE = """\
define e = Character("Eve")
default day = 1
default met = 0

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Sleep" action Jump("sleep")
        if met == 2:
            textbutton "Leave" action Jump("leave")

label start:
    e "Arrival."
    jump morning

label morning:
    e "Another morning."
    jump town

label town:
    call screen town

label sleep:
    $ day += 1
    jump morning

label park:
    if met == 0 and day == 1:
        $ met = 1
        e "A stranger on the bench."
    elif met == 1 and day >= 2:
        $ met = 2
        e "The stranger again."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    return
"""

# A loop that holds `label start`, the map at another label: Ren'Py
# enters the loop at `start`.
AT_START = """\
define e = Character("Eve")
default day = 1
default met = 0

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Sleep" action Jump("sleep")
        if met == 2:
            textbutton "Leave" action Jump("leave")

label start:
    scene black
    jump town

label town:
    call screen town

label sleep:
    $ day += 1
    jump start

label park:
    if met == 0:
        $ met = 1
        e "A stranger on the bench."
    elif met == 1 and day >= 2:
        $ met = 2
        e "The stranger again."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    return
"""

# A hall whose buttons lead to rooms, each its own screen.
ROOMS = """\
define e = Character("Eve")
default day = 1
default kitchen_done = False
default garden_done = False

screen hall():
    vbox:
        textbutton "Kitchen" action Jump("kitchen")
        textbutton "Garden" action Jump("garden")
        textbutton "Sleep" action Jump("sleep")
        if kitchen_done and garden_done:
            textbutton "Leave" action Jump("leave")

screen kitchen():
    vbox:
        textbutton "Cook" action Jump("cook")
        textbutton "Back" action Jump("hall")

screen garden():
    vbox:
        textbutton "Dig" action Jump("dig")
        textbutton "Back" action Jump("hall")

label start:
    e "A house of my own."
    jump hall

label hall:
    call screen hall

label kitchen:
    call screen kitchen

label garden:
    call screen garden

label cook:
    if not kitchen_done:
        $ kitchen_done = True
        e "Soup for one."
    else:
        e "Nothing to cook."
    jump kitchen

label dig:
    if not garden_done and day >= 2:
        $ garden_done = True
        e "Potatoes, at last."
    else:
        e "The ground is too hard today."
    jump garden

label sleep:
    $ day += 1
    jump hall

label leave:
    e "Time to go."
    return
"""

# The map shown at the prologue's end, then at each scene's end, once
# inside an `else` arm.
SHOWN_FIRST = """\
define e = Character("Eve")
default first_class = False
default band = False
default dorm = True

screen campus():
    vbox:
        if dorm:
            textbutton "The dorm" action Jump("dorm")
        if not dorm and not first_class:
            textbutton "First class" action Jump("lecture")
        if first_class and not band:
            textbutton "The band room" action Jump("band_room")
        if band:
            textbutton "Graduate" action Jump("graduate")

label start:
    e "First day on campus."
    call screen campus

label dorm:
    $ dorm = False
    e "A bunk bed and a view of the car park."
    call screen campus

label lecture:
    $ first_class = True
    e "The professor is late."
    if band:
        jump graduate
    else:
        call screen campus

label band_room:
    $ band = True
    e "Drums, two guitars and no singer."
    call screen campus

label graduate:
    e "Caps in the air."
    return
"""

# A map whose screen depends on the time of day, shown inside the arms
# of an `if` chain on the clock.
IN_AN_ARM = """\
define e = Character("Eve")
default slot = 0
default met = 0

screen day_map():
    vbox:
        textbutton "Cafe" action Jump("cafe")
        textbutton "Wait" action Jump("wait")

screen night_map():
    vbox:
        textbutton "Bar" action Jump("bar")
        textbutton "Wait" action Jump("wait")
        if met == 2:
            textbutton "Go home" action Jump("home")

label start:
    e "A day out."
    jump map

label map:
    if slot == 0:
        call screen day_map
    else:
        call screen night_map

label wait:
    $ slot = 1 - slot
    jump map

label cafe:
    if met == 0:
        $ met = 1
        e "Coffee with Ana."
    else:
        e "The cafe is quiet."
    jump map

label bar:
    if met == 1:
        $ met = 2
        e "Ana again, at the bar."
    else:
        e "The bar is empty."
    jump map

label home:
    e "Home."
    return
"""

# The story comes to the hub from an arm of an `if` chain the walk does
# not convert (a test named whole whose arms show no line).
FROM_AN_ARM = """\
define e = Character("Eve")
default day = 1
default met = 0
default ready = True

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        textbutton "Sleep" action Jump("sleep")
        if met == 2:
            textbutton "Leave" action Jump("leave")

label start:
    e "Arrival."
    if day == 1 and ready:
        jump town
    else:
        jump wrong_day

label wrong_day:
    e "Wrong day."
    return

label town:
    call screen town

label sleep:
    $ day += 1
    jump town

label park:
    if met == 0:
        $ met = 1
        e "A stranger on the bench."
    elif met == 1 and day >= 2:
        $ met = 2
        e "The stranger again."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    return
"""

# A dispatcher the story comes to through `new_day`, which each scene
# jumps back to.
DISPATCHER = """\
define e = Character("Eve")
default step = 0

label start:
    e "Three days by the sea."
    jump new_day

label new_day:
    scene black
    jump next

label next:
    if step == 0:
        jump scene_a
    elif step == 1:
        jump scene_b
    jump finale

label scene_a:
    e "The first day."
    $ step += 1
    jump new_day

label scene_b:
    e "The second day."
    $ step += 1
    jump new_day

label finale:
    e "Home."
    return
"""

# A notice board shown at the prologue's end and again after an advert:
# reading an advert changes nothing.
BOARD = """\
define e = Character("Eve")

screen board():
    vbox:
        textbutton "Piano lessons" action Jump("advert")
        textbutton "A room to let" action Jump("room")

label start:
    e "I should look at the adverts."
    call screen board
    return

label advert:
    "Piano lessons, Tuesdays and Thursdays."
    "Nothing else on it catches my eye."
    call screen board
    return

label room:
    "A room to let."
    e "That will do."
    return
"""

# The map shown at the prologue's end and again in a loop that a
# computed jump on a random draw also leads into: the loop is kept.
KEPT_AHEAD = """\
define e = Character("Eve")
default where = "east"
default n = 0

screen map():
    vbox:
        textbutton "East" action Jump("east")
        textbutton "West" action Jump("west")

label start:
    $ where = renpy.random.choice(["east"])
    e "Two towns."
    call screen map

label east:
    $ n += 1
    e "The east town."
    if n > 3:
        jump done
    call screen map

label west:
    e "The west town."
    jump expression where

label done:
    e "Enough."
    return
"""

# A way in by a computed jump whose name the story's values give.
COMPUTED = """\
define e = Character("Eve")
default met = 0
default where = "town"

screen town():
    vbox:
        textbutton "Park" action Jump("park")
        if met == 1:
            textbutton "Leave" action Jump("leave")

label start:
    e "Arrival."
    $ where = "town"
    jump expression where

label town:
    call screen town

label park:
    if met == 0:
        $ met = 1
        e "A stranger on the bench."
    else:
        e "Nobody."
    jump town

label leave:
    e "Off we go."
    return
"""


def played(ledger: dict) -> dict:
    record = hub(ledger)
    assert record["layout"] == "days", record
    return record


def test_a_loop_entered_at_another_label(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, ELSEWHERE)
    # The way in's line plays once: going to sleep comes back through it
    # with nothing new.
    assert texts(manifest) == [
        "Arrival.", "Another morning.", "A stranger on the bench.",
        "The stranger again.", "Off we go."]
    record = played(ledger)
    assert record["entersAt"] == ["morning"]
    sim = record["simulation"]
    assert [s["clock"]["day"] for s in sim["steps"]] == [1, 2]
    assert sim["passed"] == {"wait": [{"button": "game/script.rpy:8",
                                       "count": 1}]}
    assert ledger["coverage"]["unreached"] == 0


def test_a_loop_that_holds_label_start(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, AT_START)
    assert texts(manifest) == ["A stranger on the bench.",
                               "The stranger again.", "Off we go."]
    record = played(ledger)
    assert record["hub"] == "town" and record["entries"] == 1
    assert record["entersAt"] == ["start"]
    assert ledger["coverage"]["unreached"] == 0


def test_rooms_a_hall_leads_to_are_one_world(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, ROOMS)
    assert texts(manifest) == ["A house of my own.", "Soup for one.",
                               "Potatoes, at last.", "Time to go."]
    record = played(ledger)
    # The rooms' screens are the world's: no record of their own.
    assert record["sites"] == ["game/script.rpy:32", "game/script.rpy:35"]
    sim = record["simulation"]
    assert [s["labels"] for s in sim["steps"]] == [["cook", "kitchen"],
                                                   ["dig", "garden"]]
    # Going from room to room is passed, as a wait is.
    assert {b["button"] for b in sim["passed"]["move"]} == {
        "game/script.rpy:8", "game/script.rpy:9", "game/script.rpy:17",
        "game/script.rpy:22"}
    assert sim["passed"]["wait"] == [{"button": "game/script.rpy:10",
                                      "count": 1}]
    assert ledger["coverage"]["unreached"] == 0


def test_the_screen_shown_where_the_story_first_comes_to_it(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, SHOWN_FIRST)
    # Each scene once, as the map opens it: the prologue's screen is the
    # way in, not a choice whose targets the walk reads in a row.
    assert texts(manifest) == [
        "First day on campus.", "A bunk bed and a view of the car park.",
        "The professor is late.", "Drums, two guitars and no singer.",
        "Caps in the air."]
    record = played(ledger)
    assert record["entersAt"] == ["game/script.rpy:19"]
    assert record["sites"] == ["game/script.rpy:37", "game/script.rpy:32"]
    assert record["simulation"]["played"] == 3
    assert "branches" not in manifest


def test_a_hub_screen_inside_an_if_arm(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, IN_AN_ARM)
    assert texts(manifest) == ["A day out.", "Coffee with Ana.",
                               "Ana again, at the bar.", "Home."]
    record = played(ledger)
    assert record["sites"] == ["game/script.rpy:25"]
    sim = record["simulation"]
    assert [s["clock"]["slot"] for s in sim["steps"]] == [0, 1]
    assert sim["passed"] == {"wait": [{"button": "game/script.rpy:8",
                                       "count": 1}]}


def test_a_way_in_from_an_arm_of_a_chain_not_converted(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, FROM_AN_ARM)
    lines = texts(manifest)
    # The walk reads the chain's arms one after another, as before; the
    # hub's arm goes to its layout.
    assert lines[:4] == ["Arrival.", "A stranger on the bench.",
                         "The stranger again.", "Off we go."]
    assert "Nobody." not in lines
    record = played(ledger)
    assert record["entries"] == 1
    assert ledger["coverage"]["unreached"] == 0


def test_a_dispatcher_entered_at_another_label(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, DISPATCHER)
    assert texts(manifest) == ["Three days by the sea.", "The first day.",
                               "The second day.", "Home."]
    record = played(ledger)
    assert record["dispatcher"] is True
    assert record["entersAt"] == ["new_day"]
    assert [s["labels"] for s in record["simulation"]["steps"]] == [
        ["new_day", "scene_a"], ["new_day", "scene_b"]]


def test_a_computed_way_in_the_values_name_is_sent_on(
        tmp_path: Path) -> None:
    # The name the story's values give the computed jump is the hub's
    # label: a way in (docs/plan.md Phase 68 item 9c; one the reader picks
    # keeps the hub, test_simulation_arrivals.py).
    manifest, ledger = synthetic(tmp_path, COMPUTED)
    record = hub(ledger)
    assert "kept" not in record and record["entries"] == 1
    assert texts(manifest) == ["Arrival.", "A stranger on the bench.",
                               "Off we go."]


def test_a_world_whose_scenes_change_nothing_is_read_as_before(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, BOARD)
    # By story day no visit would play (the advert moves nothing on): the
    # board stays a choice, read before the advert's loop as before, and
    # no line is lost.
    (route,) = manifest["branches"]
    assert [r["label"] for r in route["routes"]] == [
        "Piano lessons", "A room to let"]
    lines = texts(manifest)
    for line in ("I should look at the adverts.",
                 "Piano lessons, Tuesdays and Thursdays.",
                 "Nothing else on it catches my eye.", "A room to let.",
                 "That will do."):
        assert line in lines
    choice, advert = ledger["hubs"]
    assert choice["layout"] == "choice"
    assert advert["hub"] == "advert" and advert["layout"] != "days"
    assert ledger["coverage"]["dropped"] == 0


def test_a_dispatcher_left_at_its_first_pass_is_read_as_before(
        tmp_path: Path) -> None:
    # The way in sets the step past every scene: by story day nothing
    # would play, so the loop is no world, and its tests, which no value
    # of the step takes, show neither scene (docs/plan.md Phase 69 item 5b).
    manifest, ledger = synthetic(
        tmp_path, DISPATCHER.replace("default step = 0", "default step = 2"))
    record = hub(ledger)
    assert record["kept"] == "by story day it plays no scene"
    assert texts(manifest) == ["Three days by the sea.", "Home."]


def test_a_world_kept_after_its_screen_is_read_in_the_scripts_order(
        tmp_path: Path) -> None:
    # The loop is read first, as the prologue's map may be its way in; it
    # is kept, so the map is read in the scripts' order, a choice, and
    # the loop after it, as before.
    manifest, ledger = synthetic(tmp_path, KEPT_AHEAD)
    choice, kept = ledger["hubs"]
    assert choice["hub"] == "start" and choice["layout"] == "choice"
    assert kept["hub"] == "east" and "kept" in kept
    assert texts(manifest) == ["Two towns.", "The east town.", "Enough.",
                               "The west town."]
