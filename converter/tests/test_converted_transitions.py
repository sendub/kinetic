"""Ren'Py's transitions and screen shakes in a conversion (docs/plan.md
Phase 65 item 12; docs/extracting.md, "Colours and transitions").

Every Ren'Py built-in transition becomes its Kinetic kind with the times
of docs/content-format.md's table: the CropMove and PushMove families,
`pixellate`, `squares`, `blinds`, `ImageDissolve` (its mask shipped as a
picture), Ren'Py's zooms; fades keep their colour; `hpunch`, `vpunch`, a
`Move` shake and the cookbook's `Shake` become an item's `shake`;
`ComposeTransition` and `MultipleTransition` split into a shake and a
chain; the move transitions become sprites' layer motion; `Pause` is a
hold; `{"master": X}` is X, run at the next interaction as
`renpy.transition(X)` is; `renpy.with_statement(X)` is `with X`, on a
`$` line or alone at a `python:` block's top level (item 12b; in the
block's control flow or a `python hide:` block it is reported). A game's
own (shader) transition stays a cut, counted by name.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import kinetic_cli
from kinetic_extract.cli import main as cli_main
from kinetic_extract.presentation import resolve_transition

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

IMAGES = ('image bg one = "one.png"\n'
          'image bg two = "two.png"\n'
          'image street = "three.png"\n'
          'image eve = "eve.png"\n'
          'image bob = "bob.png"\n')
DISSOLVE = {"kind": "dissolve", "seconds": 0.5}
VPUNCH = {"amplitude": 10, "axis": "y", "seconds": 0.275, "period": 0.1}
HPUNCH = {"amplitude": 15, "axis": "x", "seconds": 0.275, "period": 0.1}
WHITE = {"kind": "fade", "out": 0.1, "hold": 0.0, "in": 0.5,
         "color": "#ffffff"}


def make_project(tmp: Path, script: str) -> Path:
    game = tmp / "proj" / "game"
    game.mkdir(parents=True)
    for name, colour in (("one.png", "red"), ("two.png", "green"),
                         ("three.png", "blue")):
        Image.new("RGB", (64, 36), colour).save(game / name)
    Image.new("RGBA", (16, 30), (255, 255, 0, 255)).save(game / "eve.png")
    Image.new("RGBA", (16, 30), (0, 255, 255, 255)).save(game / "bob.png")
    mask = Image.new("L", (64, 36))
    mask.putdata([x * 4 for _y in range(36) for x in range(64)])
    mask.save(game / "mask.png")
    (game / "script.rpy").write_text(IMAGES + script, encoding="utf-8")
    return tmp / "proj"


def convert(tmp: Path, script: str,
            capsys: pytest.CaptureFixture[str] | None = None
            ) -> tuple[dict, dict, str]:
    """(manifest, ledger, run summary), after checking the folder
    validates."""
    out = tmp / "out"
    assert cli_main([str(make_project(tmp, script)), str(out)]) == 0
    printed = capsys.readouterr().out if capsys is not None else ""
    assert validate_content.validate_folder(out) == []
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return manifest, ledger, printed


def by_text(manifest: dict) -> dict[str, dict]:
    return {item["text"]: item for item in manifest["items"]
            if "text" in item}


def reasons(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]]


# --- the kinds ------------------------------------------------------------

def test_builtin_transitions_become_their_kinds(tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "Start."\n')
    forms = ["wiperight", "slideleft", "slideawayup", "irisin", "irisout",
             "pushdown", 'CropMove(0.5, "wipedown")',
             'PushMove(2.0, "pushleft")', "pixellate", "Pixellate(2.0, 3)",
             "squares", "blinds", "dissolve", "fade"]
    pictures = ["bg two", "street"]
    for k, form in enumerate(forms):
        script += (f'    scene {pictures[k % 2]} with {form}\n'
                   f'    "Line {k}."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    got = [by_text(manifest)[f"Line {k}."].get("transition")
           for k in range(len(forms))]
    assert got == [
        {"kind": "wipe", "direction": "right", "seconds": 1.0},
        {"kind": "slide", "direction": "left", "seconds": 1.0},
        {"kind": "slideaway", "direction": "up", "seconds": 1.0},
        {"kind": "iris", "direction": "in", "seconds": 1.0},
        {"kind": "iris", "direction": "out", "seconds": 1.0},
        {"kind": "push", "direction": "down", "seconds": 1.0},
        {"kind": "wipe", "direction": "down", "seconds": 0.5},
        {"kind": "push", "direction": "left", "seconds": 2.0},
        {"kind": "pixellate", "seconds": 1.0, "steps": 5},
        {"kind": "pixellate", "seconds": 2.0, "steps": 3},
        # Ren'Py's 50-pixel tiles on a game the stage's size: the default.
        {"kind": "squares", "seconds": 1.0},
        {"kind": "blinds", "seconds": 1.0},
        DISSOLVE,
        {"kind": "fade", "out": 0.5, "hold": 0.0, "in": 0.5}]
    assert ledger["transitions"]["kept"] == {
        "blinds": 1, "dissolve": 1, "fade": 1, "iris": 2, "pixellate": 2,
        "push": 2, "slide": 1, "slideaway": 1, "squares": 1, "wipe": 2}
    assert ledger["transitions"]["cut"] == {}


def test_tiles_scale_to_the_stage(tmp_path: Path) -> None:
    # A game of 128x72 pixels on a 64x36 stage: Ren'Py's 50-pixel tiles
    # are 25 of the stage's.
    script = ('init python:\n'
              '    gui.init(128, 72)\n'
              'label start:\n'
              '    scene bg one with squares\n'
              '    "Tiles."\n')
    manifest, _ledger, _out = convert(tmp_path, script)
    assert by_text(manifest)["Tiles."]["transition"] == {
        "kind": "squares", "seconds": 1.0, "tile": 25}


def test_white_flash_keeps_its_colour(tmp_path: Path) -> None:
    script = ('define flash = Fade(0.1, 0.0, 0.5, color="#fff")\n'
              'label start:\n'
              '    scene bg one\n'
              '    "Before."\n'
              '    scene bg two with flash\n'
              '    "Flash."\n'
              '    "No picture change."\n'
              '    with flash\n'
              '    "Flash again."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    assert lines["Flash."]["transition"] == WHITE
    # With no picture change Ren'Py still flashes the screen: the picture
    # on screen again, with the flash, for the next line.
    again = lines["Flash again."]
    assert again["type"] == "image"
    assert again["file"] == lines["Flash."]["file"]
    assert again["transition"] == WHITE
    assert ledger["transitions"]["kept"] == {"fade": 2}
    assert ledger["transitions"]["noPictureChange"] == 0


def test_strobe_is_a_chain_of_fades(tmp_path: Path) -> None:
    script = ('define strobe = MultipleTransition([False, Dissolve(.1), '
              'Solid("#fff"), Dissolve(.1), False, Dissolve(.1), '
              'Solid("#fff"), Dissolve(.1), True])\n'
              'define blink = MultipleTransition([False, Dissolve(0.2), '
              '"black", Pause(0.3), "black", Dissolve(0.4), True])\n'
              'label start:\n'
              '    scene bg one with strobe\n'
              '    "Strobe."\n'
              '    scene bg two with blink\n'
              '    "Blink."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    flash = {"kind": "fade", "out": 0.1, "hold": 0.0, "in": 0.1,
             "color": "#ffffff"}
    assert lines["Strobe."]["transition"] == [flash, flash]
    assert lines["Blink."]["transition"] == {
        "kind": "fade", "out": 0.2, "hold": 0.3, "in": 0.4}
    assert ledger["transitions"]["kept"] == {"chain": 1, "fade": 1}


HELD = "MultipleTransition([False, Dissolve(0.5), True, Pause(1), True])"


@pytest.mark.parametrize("expr, steps, beyond", [
    # The dissolve, then the new picture held 1 s: a later step that draws
    # nothing (the same picture on both sides).
    (HELD, [DISSOLVE, {"kind": "dissolve", "seconds": 1.0}], 0.0),
    ("MultipleTransition([False, Dissolve(0.5), True, Pause(1), True, "
     "Dissolve(0.5), False])",
     [DISSOLVE, {"kind": "dissolve", "seconds": 1.0}, DISSOLVE], 0.0),
    # Two holds in a row are one step; one over 5 s is split.
    ("MultipleTransition([False, Dissolve(0.5), True, Pause(4), True, "
     "Pause(3), True])",
     [DISSOLVE, {"kind": "dissolve", "seconds": 5.0},
      {"kind": "dissolve", "seconds": 2.0}], 0.0),
    # Before the first change no step can hold the old picture: the
    # change starts at once, the hold counted beyond the steps.
    ("MultipleTransition([False, Pause(1), False, Dissolve(0.5), True])",
     DISSOLVE, 1.0),
], ids=["held", "held-between", "long", "leading"])
def test_a_chains_pause_is_a_held_step(expr: str, steps: object,
                                       beyond: float) -> None:
    got = resolve_transition(expr, {})
    assert got.transition == steps
    assert got.waits_beyond == beyond
    assert got.waits == pytest.approx(
        sum(s["seconds"] for s in (steps if isinstance(steps, list)
                                   else [steps])) + beyond)


def test_a_chains_pause_holds_the_picture_in_a_conversion(
        tmp_path: Path) -> None:
    """The chain's steps keep its `Pause`; a picture only it showed moves
    on after the whole chain, a lead-in `Pause` included; a black it
    showed folds into the next item's fade, the hold in the fade's hold;
    with no picture change the chain draws nothing, no repeated
    picture."""
    script = (f'define held = {HELD}\n'
              'define lead = MultipleTransition([False, Pause(1), False, '
              'Dissolve(0.5), True])\n'
              'label start:\n'
              '    scene bg one\n'
              '    "Start."\n'
              '    scene bg two with held\n'
              '    "Held."\n'
              '    scene street with held\n'
              '    scene bg one with dissolve\n'
              '    "After the held street."\n'
              '    scene bg two with lead\n'
              '    scene street with dissolve\n'
              '    "After the lead."\n'
              '    scene black with held\n'
              '    scene bg one with dissolve\n'
              '    "Through black."\n'
              '    with held\n'
              '    "No change."\n')
    manifest, _ledger, _out = convert(tmp_path, script)
    items = manifest["items"]
    chain = [DISSOLVE, {"kind": "dissolve", "seconds": 1.0}]
    assert by_text(manifest)["Held."]["transition"] == chain
    street, two = items[2], items[4]
    assert "text" not in street and street["transition"] == chain
    assert street["moveOn"] == 1.5
    assert "text" not in two and two["transition"] == DISSOLVE
    assert two["moveOn"] == 1.5
    lines = by_text(manifest)
    assert lines["Through black."]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 1.0, "in": 0.5}
    assert lines["No change."]["type"] == "text"
    assert len(items) == 8


def test_compose_splits_into_a_shake_and_a_flash(tmp_path: Path) -> None:
    script = ('define punch_flash = ComposeTransition('
              'Fade(0.1, 0.0, 0.5, color="#fff"), before=vpunch)\n'
              'label start:\n'
              '    scene bg one\n'
              '    "Before."\n'
              '    scene bg two with punch_flash\n'
              '    "Hit."\n')
    manifest, _ledger, _out = convert(tmp_path, script)
    hit = by_text(manifest)["Hit."]
    assert hit["transition"] == WHITE
    assert hit["shake"] == VPUNCH


# --- shakes ---------------------------------------------------------------

def test_punches_on_lines_with_no_picture_change(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    with vpunch\n'
              '    "Thud."\n'
              '    "Ouch!" with hpunch\n'
              '    "Calm."\n')
    manifest, ledger, printed = convert(tmp_path, script, capsys)
    lines = by_text(manifest)
    assert lines["Thud."]["type"] == "text"
    assert lines["Thud."]["shake"] == VPUNCH
    assert lines["Ouch!"]["shake"] == HPUNCH
    assert "shake" not in lines["One."] and "shake" not in lines["Calm."]
    assert ledger["transitions"]["shakes"] == {"kept": 2, "onNoItem": 0}
    assert ledger["transitions"]["cut"] == {}
    assert "; shakes 2;" in printed


def test_a_punch_with_a_picture_change_shakes_that_item(
        tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    pause\n'
              '    scene bg two with hpunch\n'
              '    "Two."\n'
              '    scene street\n'
              '    with vpunch\n'
              '    "Three."\n')
    manifest, _ledger, _out = convert(tmp_path, script)
    items = manifest["items"]
    # The bare bg one, shown at the pause, is not the one shaken.
    assert "shake" not in items[0] and "text" not in items[0]
    assert items[1]["text"] == "Two." and items[1]["shake"] == HPUNCH
    assert items[2]["text"] == "Three." and items[2]["shake"] == VPUNCH


def test_move_and_cookbook_shakes(tmp_path: Path) -> None:
    script = ('define rumble = Move((4, -6), (-4, 6), .06, bounce=True, '
              'repeat=True, delay=.5)\n'
              'define judder = Move((0, 8), (0, -8), .05, repeat=True, '
              'delay=.4)\n'
              'define quake = Shake((0, 0, 0, 0), 1.0, dist=15)\n'
              'define wobble = Shake((0, 0, 0, 0), wobble_time, dist=15)\n'
              'label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    with rumble\n'
              '    "Rumble."\n'
              '    with judder\n'
              '    "Judder."\n'
              '    with quake\n'
              '    "Quake."\n'
              '    with wobble\n'
              '    "Wobble."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    assert lines["Rumble."]["shake"] == {
        "path": [[4, -6], [-4, 6], [4, -6]], "seconds": 0.5,
        "period": 0.06}
    assert lines["Judder."]["shake"] == {
        "path": [[0, 8], [0, -8]], "seconds": 0.4, "period": 0.05}
    assert lines["Quake."]["shake"] == {
        "amplitude": 15, "axis": "both", "wave": "random",
        "decay": "linear", "seconds": 1.0, "period": 0.0167}
    # A time that is no literal: not read.
    assert "shake" not in lines["Wobble."]
    assert ledger["transitions"]["cut"] == {"wobble": 1}


def test_shakes_scale_to_the_stage(tmp_path: Path) -> None:
    script = ('init python:\n'
              '    gui.init(128, 72)\n'
              'label start:\n'
              '    scene bg one\n'
              '    "Ouch!" with hpunch\n')
    manifest, _ledger, _out = convert(tmp_path, script)
    assert by_text(manifest)["Ouch!"]["shake"]["amplitude"] == 7.5


# --- how and when ---------------------------------------------------------

def test_layer_dict_is_its_master_entry_at_the_next_interaction(
        tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    show street\n'
              '    with {"master": Dissolve(0.3), "screens": dissolve}\n'
              '    "Two."\n'
              '    scene bg two\n'
              '    with {"master": dissolve}\n'
              '    scene bg one\n'
              '    "Three."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    items = manifest["items"]
    # bg two, replaced before a line, is a bare item as always.
    assert [i.get("text") for i in items] == ["One.", "Two.", None,
                                              "Three."]
    assert items[1]["transition"] == {"kind": "dissolve", "seconds": 0.3}
    # Not an interaction: the dissolve runs at the line, into bg one.
    assert "transition" not in items[2]
    assert items[3]["transition"] == DISSOLVE
    assert any("transition for the layer 'screens' left out" in r
               for r in reasons(ledger))


def test_pause_is_a_hold_not_a_cut(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    scene bg two\n'
              '    with Pause(1.0)\n'
              '    scene street\n'
              '    "Two."\n')
    manifest, ledger, printed = convert(tmp_path, script, capsys)
    items = manifest["items"]
    # bg two shows for the pause, a timed pause (docs/plan.md Phase 66
    # item 3): an item with no line that moves on after it.
    assert len(items) == 3 and "text" not in items[1]
    assert items[1]["moveOn"] == 1.0
    assert ledger["transitions"]["pauses"]["timed"] == 1
    assert ledger["transitions"]["cut"] == {}
    assert "timed pauses 1" in printed


def test_a_defined_pause_is_a_hold_and_timed(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A `Pause` read through a `define` is counted as a hold, and is the
    same timed pause."""
    script = ('define wait_a_bit = Pause(1.0)\n'
              'label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    scene bg two\n'
              '    with wait_a_bit\n'
              '    scene street\n'
              '    "Two."\n')
    manifest, ledger, printed = convert(tmp_path, script, capsys)
    items = manifest["items"]
    assert len(items) == 3 and items[1]["moveOn"] == 1.0
    assert ledger["transitions"]["holds"] == 1
    assert ledger["transitions"]["cut"] == {}
    assert "Pause holds 1" in printed


def test_renpy_transition_and_with_statement(tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    $ renpy.transition(dissolve)\n'
              '    scene bg two\n'
              '    "Two."\n'
              '    scene street\n'
              '    $ renpy.with_statement(fade)\n'
              '    "Three."\n'
              '    $ renpy.with_statement(vpunch)\n'
              '    "Four."\n'
              '    $ renpy.transition(dissolve, layer="screens")\n'
              '    scene bg one\n'
              '    "Five."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    assert lines["Two."]["transition"] == DISSOLVE
    assert lines["Three."]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 0.0, "in": 0.5}
    assert lines["Four."]["shake"] == VPUNCH
    assert "transition" not in lines["Five."]
    assert any("renpy.transition for the layer \"screens\" left out" in r
               for r in reasons(ledger))


def test_transition_calls_in_python_blocks(tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    python:\n'
              '        renpy.transition(dissolve)\n'
              '    scene bg two\n'
              '    "Two."\n'
              '    python:\n'
              '        mood = "calm"\n'
              '        renpy.transition(Dissolve(0.3,\n'
              '                                  alpha=True))  # soft\n'
              '        visits = 1\n'
              '    scene street\n'
              '    "Three."\n'
              '    scene bg one\n'
              '    python:\n'
              '        visits += 1\n'
              '        renpy.with_statement(fade)\n'
              '        visits += 1\n'
              '    "Four."\n'
              '    python:\n'
              '        renpy.with_statement(hpunch)\n'
              '    "Five."\n'
              '    "Six."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    # renpy.transition waits for the next interaction, as on a `$` line.
    assert lines["Two."]["transition"] == DISSOLVE
    assert lines["Three."]["transition"] == {"kind": "dissolve",
                                             "seconds": 0.3}
    # renpy.with_statement is `with` where the block stands: bg one
    # changed since the last line, so it fades in.
    assert lines["Four."]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 0.0, "in": 0.5}
    assert "transition" not in lines["One."]
    assert lines["Five."]["shake"] == HPUNCH
    assert "shake" not in lines["Six."]
    assert not any("renpy.transition" in r or "renpy.with_statement" in r
                   for r in reasons(ledger))


def test_transition_call_in_python_control_flow_is_reported(
        tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    python:\n'
              '        mood = "calm"\n'
              '        if mood == "calm":\n'
              '            renpy.transition(dissolve)\n'
              '    scene bg two\n'
              '    "Two."\n'
              '    python:\n'
              '        for k in range(2):\n'
              '            renpy.with_statement(vpunch)\n'
              '    "Three."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    assert "transition" not in lines["Two."]
    assert "shake" not in lines["Three."]
    reported = {(r["source"], r["reason"]) for r in ledger["report"]}
    assert ("game/script.rpy:12", "renpy.transition inside Python control "
            "flow or an expression: not read") in reported
    assert ("game/script.rpy:17", "renpy.with_statement inside Python "
            "control flow or an expression: not read") in reported


def test_transition_call_in_a_skipped_block_is_reported(
        tmp_path: Path) -> None:
    script = ('init python:\n'
              '    def flash():\n'
              '        renpy.transition(dissolve)\n'
              'label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    python hide:\n'
              '        renpy.transition(dissolve)\n'
              '    scene bg two\n'
              '    "Two."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    assert "transition" not in by_text(manifest)["Two."]
    reported = [(r["source"], r["reason"]) for r in ledger["report"]
                if "renpy.transition" in r["reason"]]
    # The init block's call is in a function run from elsewhere: no line.
    assert reported == [("game/script.rpy:13", "renpy.transition inside a "
                         "skipped `python hide` block: not read")]


def test_transition_call_in_a_python_2_block(tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    python:\n'
              '        print "moving on"\n'
              '        renpy.transition(dissolve)\n'
              '        if True:\n'
              '            renpy.with_statement(vpunch)\n'
              '    scene bg two\n'
              '    "Two."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    two = by_text(manifest)["Two."]
    assert two["transition"] == DISSOLVE and "shake" not in two
    assert any(r["reason"].startswith("renpy.with_statement inside Python "
                                      "control flow")
               for r in ledger["report"])


def test_shader_transition_stays_a_reported_cut(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = ('define ripple = Ripple(1.0, amount=0.2)\n'
              'label start:\n'
              '    scene bg one with ripple\n'
              '    "One."\n'
              '    scene bg two with RadialWipe(0.8)\n'
              '    "Two."\n')
    manifest, ledger, printed = convert(tmp_path, script, capsys)
    assert all("transition" not in item for item in manifest["items"])
    assert ledger["transitions"]["cut"] == {"RadialWipe": 1, "ripple": 1}
    assert "cut: RadialWipe x1, ripple x1" in printed


# --- ImageDissolve --------------------------------------------------------

def test_image_dissolve_ships_its_mask(tmp_path: Path) -> None:
    script = ('define swipe = ImageDissolve("mask.png", 1.0, 16, '
              'reverse=True)\n'
              'label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    scene bg two with swipe\n'
              '    "Two."\n'
              '    scene street with ImageDissolve("missing.png", 1.0)\n'
              '    "Three."\n')
    manifest, ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    step = lines["Two."]["transition"]
    assert step["kind"] == "imageDissolve"
    assert {k: v for k, v in step.items() if k != "mask"} == {
        "kind": "imageDissolve", "seconds": 1.0, "ramp": 16,
        "reverse": True}
    mask = tmp_path / "out" / step["mask"]
    assert step["mask"].startswith("media/") and mask.is_file()
    entry = ledger["media"][step["mask"]]
    assert entry["source"]["path"] == "game/mask.png"
    # A mask found nowhere: a cut, reported.
    assert "transition" not in lines["Three."]
    assert any("ImageDissolve mask 'missing.png' not found" in r
               for r in reasons(ledger))


# --- move transitions -----------------------------------------------------

def layer_motion(item: dict, k: int) -> dict | None:
    return item["layers"][k].get("motion")


def test_move_transitions_become_layer_motion(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    show eve at left\n'
              '    "Eve."\n'
              '    show eve at right with move\n'
              '    "Moved."\n'
              '    show bob with moveinleft\n'
              '    "Bob in."\n'
              '    hide bob\n'
              '    with easeoutright\n'
              '    "Bob out."\n'
              '    "Nothing."\n'
              '    with move\n'
              '    "Still nothing."\n')
    manifest, ledger, printed = convert(tmp_path, script, capsys)
    lines = by_text(manifest)
    # Eve moves from the left edge to the right: 48 stage pixels.
    assert layer_motion(lines["Moved."], 0) == {"tracks": {"xoffset": {
        "from": -48, "steps": [{"to": 0, "seconds": 0.5}]}}}
    # Shown again after it, she keeps still.
    assert layer_motion(lines["Bob in."], 0) is None
    # Bob comes in from past the left edge: his right edge at 0.
    bob = layer_motion(lines["Bob in."], 1)
    assert bob["tracks"] == {"xoffset": {
        "from": -40, "steps": [{"to": 0, "seconds": 0.5}]}}
    # And leaves past the right edge, easing out, as his layer goes.
    assert set(bob["leave"]["tracks"]) == {"xalign", "xoffset"}
    assert len(lines["Bob out."]["layers"]) == 1
    moves = ledger["transitions"]["moves"]
    assert moves == {"layerMotion": 3, "noSprite": {"move": 1}}
    assert any("move: nothing moves, enters or leaves here" in r
               for r in reasons(ledger))
    assert "move transitions 3 as layer motion, 1 with no sprite" in printed


def test_move_out_is_the_layers_leave(tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    show bob\n'
              '    "Bob."\n'
              '    hide bob with easeoutright\n'
              '    "Gone."\n')
    manifest, _ledger, _out = convert(tmp_path, script)
    bob = by_text(manifest)["Bob."]
    assert bob["layers"][0]["motion"] == {"leave": {"tracks": {
        "xalign": {"from": 0.5, "steps": [
            {"to": 0, "seconds": 0.5, "ease": "easeout"}]},
        "xoffset": {"from": 0, "steps": [
            {"to": 40, "seconds": 0.5, "ease": "easeout"}]}}}}
    assert "layers" not in by_text(manifest)["Gone."] or \
        by_text(manifest)["Gone."]["layers"] == []


def test_zooms(tmp_path: Path) -> None:
    script = ('label start:\n'
              '    scene bg one\n'
              '    "One."\n'
              '    scene street with zoomin\n'
              '    "New scene."\n'
              '    show eve with zoomin\n'
              '    "Eve zooms in."\n')
    manifest, _ledger, _out = convert(tmp_path, script)
    lines = by_text(manifest)
    assert lines["New scene."]["transition"] == {
        "kind": "zoom", "direction": "in", "seconds": 0.5}
    eve = lines["Eve zooms in."]
    assert "transition" not in eve
    zoom = layer_motion(eve, 0)["tracks"]["zoom"]
    assert zoom == {"from": 0.01, "steps": [{"to": 1, "seconds": 0.5}]}


# --- reading --------------------------------------------------------------

@pytest.mark.parametrize("expr, shake, kept, hold, move", [
    ("hpunch", True, False, False, False),
    ("ComposeTransition(dissolve, after=hpunch)", True, True, False, False),
    ("Pause(0.5)", False, False, True, False),
    ("moveinbottom", False, False, False, True),
    ("{None: fade}", False, True, False, False),
    ("Move((0, 10), (0, -10), .1, bounce=True, repeat=True)", False, False,
     False, False),
])
def test_resolve_forms(expr: str, shake: bool, kept: bool, hold: bool,
                       move: bool) -> None:
    got = resolve_transition(expr, {})
    assert (got.shake is not None, got.transition is not None,
            got.hold is not None, got.move is not None) == \
        (shake, kept, hold, move)


def test_report_counts_and_export_names_shakes(tmp_path: Path,
                                               capsys) -> None:
    script = ('label start:\n'
              '    scene bg one with vpunch\n'
              '    "Thud."\n'
              '    "Ouch!" with hpunch\n')
    convert(tmp_path, script)
    capsys.readouterr()
    out = tmp_path / "out"
    assert kinetic_cli.main(["report", str(out), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["shakes"] == {"items": 2, "lines": 1, "wave": 2, "path": 0}
    assert kinetic_cli.main(["report", str(out)]) == 0
    assert "Shakes: 2 items (1 on lines with no picture change)" in \
        capsys.readouterr().out
    assert kinetic_cli.main(["export", str(out)]) == 0
    text = capsys.readouterr().out
    assert "<!-- shake: y 10 px over 0.275 s, period 0.1 s -->" in text
    assert "<!-- shake: x 15 px over 0.275 s, period 0.1 s -->" in text
