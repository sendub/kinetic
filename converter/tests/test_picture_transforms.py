"""Transforms on the scene's picture the converter cannot read are
reported (docs/plan.md Phase 65 items 1 and 7; docs/extracting.md,
"Transforms on the scene's picture").

A `scene x at t`, a `show` of the scene's own tag or of a full-stage
picture with an `at`, and a `scene x:` / `show x:` ATL block are drawn
as the item's picture: since item 7 their motion is the item's `motion`
(test_motion_from_atl), and what the converter cannot read as motion is
not applied, the picture shown still. Each such statement is reported
by kind in the ledger's report and counted in the summary and the
ledger's `transforms`. A transform that draws the picture where it
stands (`at truecenter` on a picture the screen's size) needs no motion,
so it is neither reported nor given one. The project is test_sprites'
(a 200x100 scene and sprites).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from test_sprites import by_text, convert, extract, project, reasons

TRANSFORMS = '''\
transform push_in:
    zoom 1.0
    linear 25.0 zoom 1.2
transform wide:
    zoom 1.5
transform drift(t=4.0):
    xoffset 0
    ease t xoffset 30
'''


def not_applied(ledger: dict) -> list[str]:
    return [r for r in reasons(ledger)
            if r.startswith("transform not applied (")]


@pytest.mark.parametrize("statement, kind, words", [
    ("scene bg hall:\n        block:\n            linear 1.0 zoom 1.1\n"
     "            repeat\n        linear 1.0 xalign 1.0",
     "timed ATL", "a loop inside a block that goes on after it; the "
     "picture 'bg hall' shows without it"),
    ("show bg hall:\n        linear 1.0 crop (0, 0, 10, 10)", "property",
     "property `crop` is not drawn"),
    ("show bg hall at some_function", "unread",
     "transform `some_function` is not one the converter reads"),
    ("show bg hall:\n        function bounce\n        linear 1.0 zoom 1.1",
     "function", "`function bounce` at game/script.rpy:"),
])
def test_a_transform_on_the_scene_picture_is_reported(
        tmp_path: Path, statement: str, kind: str, words: str) -> None:
    manifest, ledger, printed = convert(tmp_path, f'''\
{TRANSFORMS}label start:
    scene bg room
    "Before."
    {statement}
    "After."
''')
    shown = by_text(manifest)
    # The picture changes, shown as the item's picture without it.
    assert shown["After."]["file"] != shown["Before."]["file"]
    assert "layers" not in shown["After."]
    assert "motion" not in shown["After."]
    got = not_applied(ledger)
    assert len(got) == 1, got
    assert got[0].startswith(f"transform not applied ({kind}): ")
    assert words in got[0]
    assert ledger["transforms"] == {"notApplied": {kind: 1}}
    assert (f"transforms: 1 not applied to the scene's picture ({kind} 1; "
            "the ledger's report says why)") in printed
    assert "sprites:" not in printed


@pytest.mark.parametrize("statement", [
    "scene bg hall at push_in", "scene bg hall at drift(2.0)",
    "scene bg hall:\n        zoom 1.0\n        linear 3.0 zoom 1.1",
    "scene bg hall:\n        parallel:\n            linear 1.0 zoom 1.1",
    "show bg hall at wide", "show bg hall:\n        alpha 0.5",
])
def test_what_item_1_reported_is_now_motion(tmp_path: Path,
                                            statement: str) -> None:
    manifest, ledger, _ = convert(tmp_path, f'''\
{TRANSFORMS}label start:
    scene bg room
    "Before."
    {statement}
    "After."
''')
    assert by_text(manifest)["After."]["motion"]["tracks"]
    assert not_applied(ledger) == [] and "transforms" not in ledger


def test_a_timed_at_on_the_scene_tags_show_keeps_its_sprites(
        tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, f'''\
{TRANSFORMS}label start:
    scene bg room
    show eve happy
    "Before."
    show bg room at push_in
    "After."
''')
    shown = by_text(manifest)
    assert shown["After."]["layers"] == shown["Before."]["layers"]
    assert shown["After."]["motion"]["tracks"]["zoom"]["steps"] == [
        {"to": 1.2, "seconds": 25.0}]
    assert not_applied(ledger) == []
    assert ledger["sprites"]["leftOut"] == {}


def test_static_transforms_drawing_the_picture_in_place_are_applied(
        tmp_path: Path) -> None:
    manifest, ledger, printed = convert(tmp_path, f'''\
{TRANSFORMS}label start:
    scene bg room at truecenter
    "One."
    scene bg hall at center, left
    "Two."
    show bg hall:
        xalign 0.5
        zoom 1.0
    "Three."
''')
    assert not_applied(ledger) == []
    assert "transforms" not in ledger
    assert "transforms:" not in printed
    assert not any("motion" in item for item in manifest["items"])


def test_counts_by_kind_in_the_summary(tmp_path: Path) -> None:
    _manifest, ledger, printed = convert(tmp_path, f'''\
{TRANSFORMS}label start:
    scene bg room at some_function
    "One."
    scene bg hall:
        linear 2.0 crop (0, 0, 5, 5)
    "Two."
    scene bg room at other_function
    "Three."
    scene bg hall at push_in
    "Four."
''')
    assert ledger["transforms"] == {
        "notApplied": {"property": 1, "unread": 2}}
    assert ("transforms: 3 not applied to the scene's picture (property 1, "
            "unread 2; the ledger's report says why)") in printed
    assert ledger["motion"]["statements"] == 1


def test_a_full_stage_show_with_a_timed_at(tmp_path: Path) -> None:
    # An opaque picture as large as the scene, not of its tag, covers
    # it: it replaces the picture, with its motion.
    full = Image.new("RGB", (200, 100), (5, 90, 5))
    manifest, ledger, _ = extract(project(tmp_path, f'''\
{TRANSFORMS}label start:
    scene bg room
    "Before."
    show cg kiss at push_in
    "After."
''', {"cg kiss.png": full}), tmp_path / "out")
    shown = by_text(manifest)
    assert shown["After."]["file"] != shown["Before."]["file"]
    assert "layers" not in shown["After."]
    assert shown["After."]["motion"]["tracks"]["zoom"]["from"] == 1
    assert not_applied(ledger) == []
    assert "sprites" not in ledger


def test_a_flash_on_a_solid_colour_is_a_layer(tmp_path: Path) -> None:
    manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    "Before."
    show white:
        alpha 1.0
        linear 0.5 alpha 0.0
    "After."
    scene black:
        alpha 0.5
    "Dim."
''')
    shown = by_text(manifest)
    (layer,) = shown["After."]["layers"]
    assert layer["motion"] == {"tracks": {"alpha": {
        "from": 1, "steps": [{"to": 0, "seconds": 0.5}]}}}
    # The scene's still alpha: the colour laid over black, as before.
    assert "motion" not in shown["Dim."]
    assert not_applied(ledger) == []
