"""Transforms on the scene's picture the converter does not apply are
reported (docs/plan.md Phase 65 item 1; docs/extracting.md, "Transforms
on the scene's picture").

A `scene x at t`, a `show` of the scene's own tag or of a full-stage
picture with an `at`, and a `scene x:` / `show x:` ATL block are drawn
as the item's picture, which fills the stage: a transform that runs
over time, moves or zooms the picture, or sets a property the converter
does not draw is not applied. Each such statement is reported by kind
in the ledger's report and counted in the summary and the ledger's
`transforms`. A transform that draws the picture where it stands
(`at truecenter` on a picture the screen's size) is applied, so not
reported. The project is test_sprites' (a 200x100 scene and sprites).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from test_sprites import by_text, convert, extract, project, reasons

from kinetic_extract import sprites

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
    ("scene bg hall at push_in", "timed ATL",
     "the `at` transform `push_in` runs over time "
     "(`linear 25.0 zoom 1.2`); the picture 'bg hall' shows without it"),
    ("scene bg hall at drift(2.0)", "timed ATL",
     "the `at` transform `drift(2.0)` runs over time "
     "(`ease t xoffset 30`)"),
    ("scene bg hall:\n        zoom 1.0\n        linear 3.0 zoom 1.1",
     "timed ATL", "the ATL block runs over time (`linear 3.0 zoom 1.1`)"),
    ("scene bg hall:\n        parallel:\n            linear 1.0 zoom 1.1",
     "timed ATL", "the ATL block runs over time (`parallel:`)"),
    ("show bg hall at wide", "position or zoom",
     "it places the picture at zoom 1.5"),
    ("show bg hall:\n        alpha 0.5", "property",
     "property `alpha` is not one the converter places"),
    ("show bg hall at some_function", "unread",
     "transform `some_function` is not one the converter reads"),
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
    got = not_applied(ledger)
    assert len(got) == 1, got
    assert got[0].startswith(f"transform not applied ({kind}): ")
    assert words in got[0]
    assert ledger["transforms"] == {"notApplied": {kind: 1}}
    assert (f"transforms: 1 not applied to the scene's picture ({kind} 1; "
            "the ledger's report says why)") in printed
    assert "sprites:" not in printed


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
    assert [r.split(":")[0] for r in not_applied(ledger)] == \
        ["transform not applied (timed ATL)"]
    # The sprite is drawn: its own summary has no left-out sprites.
    assert "transforms" in ledger and ledger["sprites"]["leftOut"] == {}


def test_static_transforms_drawing_the_picture_in_place_are_applied(
        tmp_path: Path) -> None:
    _manifest, ledger, printed = convert(tmp_path, f'''\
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


def test_counts_by_kind_in_the_summary(tmp_path: Path) -> None:
    _manifest, ledger, printed = convert(tmp_path, f'''\
{TRANSFORMS}label start:
    scene bg room at push_in
    "One."
    scene bg hall:
        linear 2.0 xoffset 10
    "Two."
    scene bg room at wide
    "Three."
    show eve happy:
        xalign 0.0
        linear 1.0 xalign 1.0
    "Four."
''')
    assert ledger["transforms"] == {
        "notApplied": {"position or zoom": 1, "timed ATL": 2}}
    assert ("transforms: 3 not applied to the scene's picture (position or "
            "zoom 1, timed ATL 2; the ledger's report says why)") in printed
    # A sprite's timed ATL is its own report, counted with the sprites.
    assert ledger["sprites"]["leftOut"] == {"timed ATL": 1}


def test_a_full_stage_show_with_a_timed_at(tmp_path: Path) -> None:
    # An opaque picture as large as the scene, not of its tag, covers
    # it: it replaces the picture, its motion reported.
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
    got = not_applied(ledger)
    assert len(got) == 1 and got[0].startswith(
        "transform not applied (timed ATL): the `at` transform `push_in`")
    assert "the picture 'cg kiss' shows without it" in got[0]
    assert "sprites" not in ledger


def test_a_show_block_with_timing_on_a_full_stage_picture(
        tmp_path: Path) -> None:
    full = Image.new("RGB", (200, 100), (5, 90, 5))
    _manifest, ledger, _ = extract(project(tmp_path, '''\
label start:
    scene bg room
    "Before."
    show cg kiss:
        zoom 1.0
        ease 4.0 zoom 1.3
        repeat
    "After."
''', {"cg kiss.png": full}), tmp_path / "out")
    assert ledger["transforms"] == {"notApplied": {"timed ATL": 1}}


def test_a_flash_on_a_solid_colour_reports_its_motion(tmp_path: Path) -> None:
    _manifest, ledger, _ = convert(tmp_path, '''\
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
    got = not_applied(ledger)
    # The flash's motion; the static `alpha` the colour shows is applied.
    assert len(got) == 1 and got[0].startswith(
        "transform not applied (timed ATL): the ATL block runs over time "
        "(`linear 0.5 alpha 0.0`); the colour 'white' shows without it")


def test_a_sprite_block_opening_a_block_is_timed(tmp_path: Path) -> None:
    _manifest, ledger, _ = convert(tmp_path, '''\
label start:
    scene bg room
    "Before."
    show eve happy:
        alpha 0.5
        parallel:
            linear 1.0 xalign 1.0
    "After."
''')
    # Timing wins over the static property met first.
    assert ledger["sprites"]["leftOut"] == {"timed ATL": 1}
    assert not_applied(ledger) == []


def test_picture_transform_kinds() -> None:
    transforms = sprites.Transforms({}, {})
    full = ((200, 100), (200, 100))
    block = [(1, "xoffset 10", 8)]
    assert sprites.picture_transform((), block, transforms, *full) == (
        "position or zoom",
        "it places the picture at xoffset 10, which an item filling the "
        "stage does not take")
    assert sprites.picture_transform(("left",), None, transforms,
                                     *full) is None
    assert sprites.picture_transform((), [(1, "alpha 0.4", 8)], transforms,
                                     *full, alpha_shown=True) is None
    assert sprites.picture_transform((), None, transforms, *full) is None
