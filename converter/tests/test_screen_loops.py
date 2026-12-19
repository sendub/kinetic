"""Free-roam screens whose buttons come from a loop, carry calls that only
play a sound, or are written with no space where Ren'Py needs none
(docs/plan.md Phase 68 item 14b; kinetic_extract.hubs; docs/extracting.md,
"Screen hubs").

Each case converts a synthetic project end to end and reads the
manifest and the build ledger: a town played by story day whose buttons
a `for` loop makes over a list the script defines, or over one the
screen sets with a test for each place that `eval` reads; buttons whose
actions also call a sound function of Ren'Py's or the game's own; an
image map whose hotspots run into their actions and tooltips; and a
scene's menu whose choice leaves the town for a label read with the
town's values. Before, each kept the town as before (the last one
because its layout jumped to a state label it did not write). The
walks to the end are test_screen_loops_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import hub, synthetic, texts

_TOWN = """\
define c = Character("Cass")
default day = 1
default met_smith = False
default met_baker = False

label start:
    c "A town at the edge of the moor."
    jump town

label town:
    call screen town
    jump town

label sleep:
    $ day += 1
    jump town

label smithy:
    c "The smith looks up from the anvil."
    $ met_smith = True
    jump town

label bakery:
    c "Warm bread and gossip."
    $ met_baker = True
    jump town

label gate:
    c "I leave by the north gate on foot."
    c "The end of the road."
    return
"""

STORY = ["A town at the edge of the moor.",
         "The smith looks up from the anvil.", "Warm bread and gossip.",
         "I leave by the north gate on foot.", "The end of the road."]

# Its buttons made by a loop over a list the script defines, each place
# with its test as a string the loop reads with `eval`.
DEFINED_LIST = _TOWN + """
define places = [
    ("smithy", _("Smithy"), "not met_smith"),
    ("bakery", _("Bakery"), "not met_baker and day >= 2"),
    ("gate", _("Gate"), "met_smith and met_baker"),
    ("sleep", _("Sleep"), "True"),
]

screen town():
    vbox:
        for where, caption, test in places:
            if not eval(test):
                continue
            textbutton caption action Jump(where)
        for n in range(3):
            text "~"
"""

# The list the screen sets itself, looped over with `enumerate`.
SCREEN_LIST = _TOWN + """
screen town():
    default places = [
        ["smithy", "Smithy", not met_smith],
        ["bakery", "Bakery", not met_baker and day >= 2],
        ["gate", "Gate", met_smith and met_baker],
        ["sleep", "Sleep", True],
    ]
    vbox:
        for n, (where, caption, shown) in enumerate(places):
            if shown:
                textbutton "[n]. [caption]" action Jump(where)
"""

# Buttons whose actions play a sound too: Ren'Py's own function, and a
# function of the game's that only plays one.
SOUNDS = _TOWN + """
init python:
    def chime(name="bell"):
        renpy.sound.play("audio/" + name + ".ogg")

screen town():
    vbox:
        if not met_smith:
            textbutton "Smithy":
                action [Function(renpy.play, "audio/click.ogg"),
                        Jump("smithy")]
        if not met_baker and day >= 2:
            textbutton "Bakery" action [Function(chime), Jump("bakery")]
        if met_smith and met_baker:
            textbutton "Gate":
                action Jump("gate") hovered Function(chime, "low")
        textbutton "Sleep" action Function(chime), Jump("sleep")
"""

# An image map whose hotspots run into their actions and tooltips, and a
# picture that does nothing when clicked.
RUN_TOGETHER = _TOWN + """
screen town():
    imagemap:
        ground "#203040"
        if not met_smith:
            hotspot(0, 0, 100, 100)action Jump("smithy")tooltip "Smithy"
        if not met_baker and day >= 2:
            hotspot (100, 0, 100, 100) action Jump("bakery")tooltip "Bakery"
        if met_smith and met_baker:
            hotspot(200, 0, 100, 100) action Jump("gate")
        hotspot(300, 0, 100, 100)action Jump("sleep")
    imagebutton idle "#000000" action Null
"""

# A scene's menu whose choice leaves the town: the road reads a value of
# the town's, so the choice leads to a copy of it read with the run's
# values, which the layout writes.
LEAVING = """\
define c = Character("Cass")
default day = 1
default met_smith = False
default met_baker = False

label start:
    c "A town at the edge of the moor."
    jump town

label town:
    call screen town
    jump town

label sleep:
    $ day += 1
    jump town

label smithy:
    c "The smith looks up from the anvil."
    $ met_smith = True
    menu:
        "Stay a while":
            c "I watch the sparks fly."
            jump town
        "Leave by the road":
            jump road

label bakery:
    c "Warm bread and gossip."
    $ met_baker = True
    jump town

label gate:
    c "I leave by the north gate on foot."
    jump road

label road:
    if met_baker:
        c "The bread keeps me going on the road."
    c "The end of the road."
    return

screen town():
    vbox:
        textbutton "Smithy" action Jump("smithy")
        if not met_baker and day >= 2:
            textbutton "Bakery" action Jump("bakery")
        if met_smith and met_baker:
            textbutton "Gate" action Jump("gate")
        textbutton "Sleep" action Jump("sleep")
"""


def _played(ledger: dict) -> dict:
    record = hub(ledger)
    assert "kept" not in record, record.get("kept")
    assert record["layout"] == "days"
    return record


def test_buttons_a_loop_makes_over_a_defined_list_are_read(
        tmp_path: Path) -> None:
    # Before: kept (screen town: buttons made in a for loop at ...).
    manifest, ledger = synthetic(tmp_path, DEFINED_LIST)
    record = _played(ledger)
    assert record["simulation"]["clockMoves"] >= 1
    assert texts(manifest) == STORY
    assert ledger["coverage"]["unreached"] == 0


def test_buttons_a_loop_makes_over_the_screen_s_own_list_are_read(
        tmp_path: Path) -> None:
    # Before: kept (screen town: buttons made in a for loop at ...).
    manifest, ledger = synthetic(tmp_path, SCREEN_LIST)
    _played(ledger)
    assert texts(manifest) == STORY
    assert ledger["coverage"]["unreached"] == 0


def test_a_list_the_story_changes_keeps_the_loop_unread(
        tmp_path: Path) -> None:
    script = DEFINED_LIST.replace(
        "label sleep:\n", "label sleep:\n"
        "    $ places.append((\"inn\", \"Inn\", \"True\"))\n")
    _manifest, ledger = synthetic(tmp_path, script)
    assert hub(ledger)["kept"].startswith(
        "screen town: buttons made in a for loop at game/script.rpy:")


def test_a_call_that_only_plays_a_sound_is_passed_over(
        tmp_path: Path) -> None:
    # Before: kept (an action the converter does not read
    # (Function(renpy.play, ...))).
    manifest, ledger = synthetic(tmp_path, SOUNDS)
    _played(ledger)
    assert texts(manifest) == STORY
    assert ledger["coverage"]["unreached"] == 0


def test_a_game_function_that_sets_a_story_value_is_still_not_read(
        tmp_path: Path) -> None:
    script = SOUNDS.replace(
        '        renpy.sound.play("audio/" + name + ".ogg")\n',
        '        renpy.sound.play("audio/" + name + ".ogg")\n'
        "        store.met_baker = True\n")
    _manifest, ledger = synthetic(tmp_path, script)
    assert "an action the converter does not read (Function(chime" \
        in hub(ledger)["kept"]


def test_hotspots_run_into_their_actions_are_read(tmp_path: Path) -> None:
    # Before: kept (an action the converter does not read
    # (Jump("smithy")tooltip)).
    manifest, ledger = synthetic(tmp_path, RUN_TOGETHER)
    _played(ledger)
    assert texts(manifest) == STORY
    assert ledger["coverage"]["unreached"] == 0


def test_a_menu_leaving_the_world_keeps_the_copy_it_leads_to(
        tmp_path: Path) -> None:
    # Before: kept (its layout leads to label town~1, which it does not
    # write): the copy of the road the choice leads to was read into
    # another label and lost.
    manifest, ledger = synthetic(tmp_path, LEAVING)
    _played(ledger)
    assert ledger["coverage"]["unreached"] == 0
    (menu,) = manifest["branches"]
    assert [r["label"] for r in menu["routes"]] == ["Stay a while",
                                                    "Leave by the road"]
    # The first visit to the smith comes before the bakery: the road
    # the choice leads to is read without the bread.
    leave = menu["routes"][1]
    assert texts(manifest, leave["start"], leave["end"]) == [
        "The end of the road."]
    stay = menu["routes"][0]
    assert texts(manifest, stay["start"], stay["end"]) == [
        "I watch the sparks fly.", "Warm bread and gossip.",
        "I leave by the north gate on foot.",
        "The bread keeps me going on the road.", "The end of the road."]
