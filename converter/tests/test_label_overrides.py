"""`config.label_overrides` honoured, and the gallery-copy rule
(docs/plan.md Phase 68 item 16c; kinetic_extract.parser.label_overrides,
with_label_overrides, Gallery; docs/extracting.md, "The walk follows
labels" and "Settings, galleries and save migration").

A mod that sets `config.label_overrides` makes a `jump` or `call` of one
label play another. Before, the walk ignored the mapping, so it read the
labels the mod replaces and never the mod's own. Now each jump, call and
action naming a label the mapping holds names the label it plays, as
Ren'Py looks the name up, once.

A label named only by a screen the story does not show, or only by a
string (a shop's list of its scenes), whose lines more original labels
hold, was dropped as a gallery copy even when the story never reaches
those labels. Now it is a copy only while the walk reaches one of the
labels it copies; else it is a scene of its own, unreached. A label
written inside a label's block is fallen into, so a replay that names
it is no gallery copy of it.

Each case converts a synthetic project and reads the manifest and the
build ledger's coverage; the walks to the end are
test_label_overrides_walks.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract import coverage
from kinetic_extract.flow import WalkLines
from kinetic_extract.parser import (FileParse, Gallery, SayLine,
                                    label_overrides, with_label_overrides)
from test_hubs import synthetic, texts

# A mod wrapping a scene: the story's `jump dawn` plays the mod's label,
# which reaches the scene it wraps by a name of its own; a Python jump
# and a screen button redirected too, the Python jump to the mod's copy
# of a scene; a function's entry not run at init.
OVERRIDES = """\
define n = Character("Nell")

init 900 python:
    config.label_overrides = {
        "dawn": "dawn_new",
        # The mod's way back to the scene it wraps.
        "dawn_old": "dawn",
        "square": "square_new",
        "tavern": "tavern_new",
    }

init python:
    def close_square():
        config.label_overrides["square"] = "square_closed"

screen town():
    textbutton "The tavern" action Jump("tavern")

label start:
    scene black
    n "The night is long."
    jump dawn

label dawn_new:
    n "A bird sings before the sun is up."
    call dawn_old
    n "The bird falls quiet."
    $ renpy.jump("square")

label dawn:
    n "The sun comes up over the hills."
    return

label square:
    n "The square is full of stalls."
    n "A juggler drops a ball."
    n "Children laugh at him."
    jump square_dusk

label square_dusk:
    n "The old square empties."
    return

label square_new:
    n "The square is full of stalls."
    n "A juggler drops a ball."
    n "Children laugh at him."
    n "A new fountain sings."
    call screen town
    return

label square_closed:
    n "The square is closed today."
    return

label tavern:
    n "The tavern is dark."
    return

label tavern_new:
    n "The tavern is loud with songs."
    n "The end."
    return
"""

# A town the story opens only by a computed name: its bakery button and
# a list of strings name scenes copying labels of a festival nothing
# reaches; its well button copies a scene the story reaches. A replay
# names a label written inside a scene's menu choice.
SCREEN_SCENES = """\
define g = Character("Guide")

init python:
    shop_scenes = ["shop_talk"]

screen town_map():
    textbutton "The bakery" action Jump("bakery_visit")
    textbutton "The well" action Jump("well_visit")

screen extras():
    textbutton "The pond" action Replay("pond_rest")

label start:
    scene black
    g "We arrive in town."
    call well_day
    $ where = "town_map"
    $ renpy.call_screen(where)
    g "The end."
    return

label festival:
    g "The festival begins."
    call bakery_day
    call shop_day
    call pond_walk
    return

label bakery_day:
    g "The baker waves."
    g "Fresh bread fills the air."
    g "She hands us a roll."
    return

label bakery_visit:
    g "The baker waves."
    g "Fresh bread fills the air."
    g "She hands us a roll."
    return

label shop_day:
    g "The shopkeeper smiles."
    g "Everything is half price."
    g "We buy a lamp."
    return

label shop_talk:
    g "The shopkeeper smiles."
    g "Everything is half price."
    g "We buy a lamp."
    return

label well_day:
    g "The well is deep."
    g "We drop a coin in."
    g "It falls a long way."
    return

label well_visit:
    g "The well is deep."
    g "We drop a coin in."
    g "It falls a long way."
    return

label pond_walk:
    g "We reach the pond."
    menu:
        "Sit down":
            g "We sit on the grass."
            label pond_rest:
                g "The ducks glide past."
                g "The water is calm."
                g "A frog jumps in."
            $ renpy.end_replay()
        "Walk on":
            g "We walk on."
    return
"""


def dropped(ledger: dict) -> dict:
    return ledger["coverage"]["droppedLines"]


def unreached(ledger: dict) -> dict[str, tuple[str, str]]:
    """Unreached label -> (reason, its lines)."""
    return {e["label"]: (e["reason"], e["lines"])
            for e in ledger["coverage"]["unreachedLines"]}


def test_a_redirected_jump_plays_the_label_the_mod_names(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, OVERRIDES)
    assert texts(manifest) == [
        "The night is long.", "A bird sings before the sun is up.",
        "The sun comes up over the hills.", "The bird falls quiet.",
        "The square is full of stalls.", "A juggler drops a ball.",
        "Children laugh at him.", "A new fountain sings.",
        "The tavern is loud with songs.", "The end."]


def test_the_overrides_honoured_are_in_the_ledger(tmp_path: Path) -> None:
    _manifest, ledger = synthetic(tmp_path, OVERRIDES)
    assert ledger["labelOverrides"] == [
        {"label": "dawn", "plays": "dawn_new",
         "source": "game/script.rpy:4", "sites": 1},
        {"label": "dawn_old", "plays": "dawn",
         "source": "game/script.rpy:4", "sites": 1},
        {"label": "square", "plays": "square_new",
         "source": "game/script.rpy:4", "sites": 1},
        {"label": "tavern", "plays": "tavern_new",
         "source": "game/script.rpy:4", "sites": 1}]


def test_the_labels_a_mod_replaces_are_dead_code(tmp_path: Path) -> None:
    _manifest, ledger = synthetic(tmp_path, OVERRIDES)
    # `square` and `tavern` are replaced and nothing plays them, so
    # they and `square_dusk`, which only `square` leads to, are dead
    # code, `square` no gallery copy of the mod's version; the entry a
    # function sets at run time is not read, so `square_closed` is a
    # label only the game's code names.
    assert dropped(ledger) == {coverage.DEAD_CODE: {
        "game/script.rpy": "35-41,57"}}
    assert unreached(ledger) == {
        "square_closed": (coverage.OBJECT, "53")}


def test_a_scene_whose_original_is_not_reached_is_no_copy(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, SCREEN_SCENES)
    assert texts(manifest) == [
        "We arrive in town.", "The well is deep.", "We drop a coin in.",
        "It falls a long way.", "The end."]
    # The well's copy holds a scene the story reaches: a copy.
    assert dropped(ledger) == {coverage.GALLERY_COPY: {
        "game/script.rpy": "60-62"}}
    found = unreached(ledger)
    # The bakery's and the shop's labels copy the festival's scenes,
    # which nothing reaches: scenes, unreached as their names are.
    assert found["bakery_visit"] == (coverage.SCREEN_ACTION, "36-38")
    assert found["shop_talk"][1] == "48-50"
    assert found["bakery_day"] == (coverage.NO_JUMP, "30-32")
    assert found["shop_day"][1] == "42-44"


def test_a_label_inside_a_scene_s_block_is_no_copy(tmp_path: Path) -> None:
    _manifest, ledger = synthetic(tmp_path, SCREEN_SCENES)
    lines = {e["label"]: e for e in ledger["coverage"]["unreachedLines"]}
    # Its lines (to the next label, as the parser reads them) are the
    # scene's, unreached with it, not dropped.
    assert lines["pond_rest"]["lines"] == "71-76"
    assert "71" not in str(dropped(ledger))


@pytest.mark.parametrize("text, expected", [
    # The whole mapping, then one entry and an update, by init priority.
    ('init 5 python:\n    config.label_overrides["b"] = "b2"\n'
     'init python:\n    config.label_overrides = {"a": "a2"}\n',
     {"a": "a2", "b": "b2"}),
    # A later `=` replaces what an earlier priority set.
    ('init -1 python:\n    config.label_overrides["b"] = "b2"\n'
     'init python:\n    config.label_overrides = {"a": "a2"}\n',
     {"a": "a2"}),
    ('init python:\n    config.label_overrides.update({\n'
     '    "a": "a2",  # one\n    "c": "c2",\n    })\n'
     '    del config.label_overrides["c"]\n', {"a": "a2"}),
    ('define config.label_overrides = {"a": "a2"}\n', {"a": "a2"}),
    # Run only when called, under a test, or not a literal: not read.
    ('init python:\n    def f():\n'
     '        config.label_overrides["a"] = "a2"\n', {}),
    ('init python:\n    if persistent.mod:\n'
     '        config.label_overrides["a"] = "a2"\n', {}),
    ('init python:\n    config.label_overrides["a"] = name\n', {}),
    ('label start:\n    $ config.label_overrides["a"] = "a2"\n', {}),
])
def test_the_mapping_init_leaves(text: str, expected: dict) -> None:
    found = label_overrides([("game/a.rpy", text)])
    assert {k: v.plays for k, v in found.items()} == expected


def test_each_lookup_is_redirected_once() -> None:
    text = ('label start:\n    jump a\n    call b from _c\n'
            '    $ renpy.call("a")\n    "We jump a fence."\n'
            'screen s():\n    textbutton "x" action [Jump("b"), '
            "Call('a')]\n"
            'label a:\n    jump expression "b"\n')
    found = label_overrides([("game/a.rpy",
                              'define config.label_overrides = '
                              '{"a": "b", "b": "a"}\n')])
    ((_rel, out),) = with_label_overrides([("game/a.rpy", text)], found)
    assert out == ('label start:\n    jump b\n    call a from _c\n'
                   '    $ renpy.call("b")\n    "We jump a fence."\n'
                   'screen s():\n    textbutton "x" action [Jump("a"), '
                   "Call('b')]\n"
                   'label a:\n    jump expression "b"\n')
    assert found["a"].sites == 3 and found["b"].sites == 2


def test_a_copy_counts_only_while_an_original_is_reached() -> None:
    gallery = Gallery(fixed=frozenset({"bonus"}),
                      needs={"copy": frozenset({"scene"})},
                      flow_by={"copy_menu": frozenset({"copy"})})
    assert gallery.copies() == {"bonus", "copy", "copy_menu"}
    assert gallery.copies({"scene"}) == {"bonus", "copy", "copy_menu"}
    assert gallery.copies({"start"}) == {"bonus"}


def test_an_original_whose_lines_an_item_shows_is_reached() -> None:
    # A scene a hub's layout lays out under labels of its own: its label
    # is not read, its lines are shown.
    parsed = FileParse("game/a.rpy", say_lines=[
        SayLine("game/a.rpy:3", 3, "scene")])
    parsed.gallery = Gallery(needs={"copy": frozenset({"scene"})})
    lines = WalkLines({}, {"start", "HUB~1"}, {},
                      {"start": "game/a.rpy:1"})
    parses = [("game/a.rpy", parsed)]
    assert coverage._copies(parses, lines, {}) == frozenset()
    assert coverage._copies(parses, lines,
                            {"game/a.rpy:3": ["hub-1"]}) == {"copy"}
