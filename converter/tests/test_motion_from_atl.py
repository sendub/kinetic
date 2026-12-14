"""Motion from ATL (docs/plan.md Phase 65 item 7; docs/extracting.md,
"Motion from ATL").

A timed `at` transform, a `scene x:`/`show x:` block and an `image x:`
block of motion become the item's or the layer's `motion`, a track per
property as docs/content-format.md "Motion" has it; static `alpha`
becomes a track with no steps; a solid colour flash over the scene is a
generated still layer with an `alpha` track. What the converter cannot
read is item 1's report, the picture shown still. The shapes are the
survey's commonest, in generic form; the project is test_sprites' (a
200x100 scene, 40x60 sprite canvases) on a 200x100 screen, with a wide
(400x100) and a tall (200x300) picture to pan over.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
from PIL import Image
from test_sprites import by_text, extract, project, reasons, validates

from kinetic_extract import motion, sprites

SCREEN = "init python:\n    gui.init(200, 100)\n"
PICTURES = {"bg wide.png": Image.new("RGB", (400, 100), (10, 120, 30)),
            "bg tall.png": Image.new("RGB", (200, 300), (120, 10, 30))}


def run(tmp_path: Path, script: str) -> tuple[dict, dict, str]:
    """Convert SCREEN + ``script``; the folder validates strictly."""
    out = tmp_path / "out"
    got = extract(project(tmp_path, SCREEN + script, PICTURES), out,
                  "--width", "200", "--height", "100")
    validates(out)
    return got


def tracks(item: dict) -> dict:
    return item["motion"]["tracks"]


def step(to: float, seconds: float, ease: object = None) -> dict:
    out = {"to": to, "seconds": seconds}
    if ease is not None:
        out["ease"] = ease
    return out


def not_applied(ledger: dict) -> list[str]:
    return [r for r in reasons(ledger)
            if r.startswith("transform not applied (")]


# --------------------------------------------------------------------------
# On the scene's picture
# --------------------------------------------------------------------------

def test_a_pan_down_a_tall_picture(tmp_path: Path) -> None:
    manifest, ledger, printed = run(tmp_path, '''\
transform pan_down:
    yalign 0.0
    linear 10.0 yalign 1.0
label start:
    scene bg tall at pan_down
    "Down."
''')
    item = by_text(manifest)["Down."]
    # Ren'Py shows the picture at its own size: three screens tall, its
    # top then its bottom on the screen.
    assert tracks(item) == {"yzoom": {"from": 3},
                            "yalign": {"from": 0, "steps": [step(1, 10.0)]}}
    assert not_applied(ledger) == []
    assert ledger["motion"]["statements"] == 1
    assert "motion: 1 statement read as motion (1 items and 0 layers " \
        "with motion; steps 1)" in printed


def test_a_slow_push_in_over_several_lines(tmp_path: Path) -> None:
    manifest, ledger, _ = run(tmp_path, '''\
transform push_in:
    zoom 1.0
    linear 25.0 zoom 1.2
label start:
    scene bg room at push_in
    "One."
    "Two."
''')
    shown = by_text(manifest)
    # Zoomed about Ren'Py's default anchor, the bottom centre.
    want = {"zoom": {"from": 1, "steps": [step(1.2, 25.0)]},
            "yalign": {"from": 1}}
    assert tracks(shown["One."]) == want
    # The next line keeps the same picture and motion: one clock.
    assert shown["Two."]["motion"] == shown["One."]["motion"]
    notes = ledger["items"][shown["One."]["id"]]["notes"]
    assert any(n.startswith("motion from ATL at game/script.rpy:")
               for n in notes)


def test_an_eased_zoom_in_a_scene_block(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room:
        ease 4.0 zoom 1.3
    "Closer."
''')
    assert tracks(by_text(manifest)["Closer."]) == {
        "zoom": {"from": 1, "steps": [step(1.3, 4.0, "ease")]},
        "yalign": {"from": 1}}


def test_a_parametric_pan_on_show_with_arguments(tmp_path: Path) -> None:
    manifest, ledger, _ = run(tmp_path, '''\
transform slide(d, a=0.0, b=1.0):
    on show:
        xalign a
        linear d xalign b
label start:
    scene bg wide at slide(6.0, b=0.75)
    "Across."
''')
    assert tracks(by_text(manifest)["Across."]) == {
        "xzoom": {"from": 2},
        "xalign": {"from": 0, "steps": [step(0.75, 6.0)]}}
    assert ledger["motion"]["constructs"] == {
        "arguments": 1, "on show": 1, "steps": 1}


def test_ken_burns_in_parallel_blocks_repeating(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room:
        parallel:
            ease 8.0 zoom 1.2
            ease 8.0 zoom 1.0
        parallel:
            align (.5, .5)
            linear 8.0 align (.5, 0.0)
        repeat
    "Drifting."
''')
    assert tracks(by_text(manifest)["Drifting."]) == {
        "zoom": {"from": 1, "steps": [step(1.2, 8.0, "ease"),
                                      step(1, 8.0, "ease")],
                 "repeat": True},
        # Each pass jumps back to the centre and pans up, then holds while
        # the zoom finishes.
        "yalign": {"from": 0.5, "steps": [step(0.5, 0.0), step(0, 8.0),
                                          {"seconds": 8.0}],
                   "repeat": True}}


def test_a_sway_that_repeats_for_ever(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
transform sway:
    linear 5.0 xalign .375
    linear 10.0 xalign .625
    linear 5.0 xalign .5
    repeat
label start:
    scene bg wide at sway
    "Swaying."
''')
    assert tracks(by_text(manifest)["Swaying."]) == {
        "xzoom": {"from": 2},
        "xalign": {"from": 0.5, "steps": [step(0.375, 5.0),
                                          step(0.625, 10.0),
                                          step(0.5, 5.0)],
                   "repeat": True}}


def test_rotate_with_zoom(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room:
        rotate 0
        linear 2.0 rotate 90 zoom 1.5
    "Turning."
''')
    got = tracks(by_text(manifest)["Turning."])
    assert got["rotate"] == {"from": 0, "steps": [step(90, 2.0)]}
    assert got["zoom"] == {"from": 1, "steps": [step(1.5, 2.0)]}
    # Ren'Py pads a rotated picture's box to its diagonal and stands it on
    # the bottom edge: the picture rises by half the growth.
    d = (200 ** 2 + 100 ** 2) ** 0.5
    assert got["yoffset"]["from"] == pytest.approx(-(d - 100) / 2, abs=1e-3)
    assert got["yoffset"]["steps"][0]["to"] == pytest.approx(
        -(d - 100) * 1.5 / 2, abs=1e-3)


def test_an_eased_blur(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room
    "Clear."
    show bg room:
        ease 1.5 blur 8
    "Blurred."
''')
    assert tracks(by_text(manifest)["Blurred."]) == {
        "blur": {"from": 0, "steps": [step(8, 1.5, "ease")]}}


def test_tint_times_saturation_over_time(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room:
        matrixcolor TintMatrix("#ffffff") * SaturationMatrix(1.0)
        linear 3.0 matrixcolor TintMatrix("#ff8000") * SaturationMatrix(0.0)
    "Sunset."
''')
    colour = tracks(by_text(manifest)["Sunset."])["color"]
    assert colour["from"] == motion.IDENTITY
    (end,) = colour["steps"]
    # Desaturated by Ren'Py's luma weights, then tinted: red stays, green
    # halves (0x80), blue goes.
    g = 128 / 255
    assert end["seconds"] == 3.0 and "ease" not in end
    assert end["to"] == pytest.approx([
        0.2126, 0.7152, 0.0722, 0, 0,
        0.2126 * g, 0.7152 * g, 0.0722 * g, 0, 0,
        0, 0, 0, 0, 0,
        0, 0, 0, 1, 0], abs=1e-4)


def test_named_matrices_as_ren_py_computes_them() -> None:
    brightness = motion.colour_matrix(motion.value("BrightnessMatrix(0.25)"))
    # Ren'Py's offset times alpha, on straight colour an offset.
    assert brightness[4] == 0.25 and brightness[3] == 0
    opacity = motion.colour_matrix(motion.value("OpacityMatrix(0.5)"))
    assert opacity == pytest.approx([1, 0, 0, 0, 0, 0, 1, 0, 0, 0,
                                     0, 0, 1, 0, 0, 0, 0, 0, 0.5, 0])
    contrast = motion.colour_matrix(motion.value("ContrastMatrix(2.0)"))
    assert contrast[:5] == pytest.approx([2, 0, 0, 0, -0.5])
    invert = motion.colour_matrix(motion.value("InvertMatrix(1.0)"))
    assert invert[:5] == pytest.approx([-1, 0, 0, 0, 1])
    sepia = motion.value("SepiaMatrix()")
    assert sepia == motion.value(
        'TintMatrix("#ffeec2") * SaturationMatrix(0.0)')
    hue = motion.colour_matrix(motion.value("HueMatrix(0)"))
    assert hue == pytest.approx(motion.IDENTITY, abs=1e-3)
    assert motion.colour_matrix(motion.value("IdentityMatrix()")) == \
        motion.IDENTITY


def test_a_game_warper_is_sampled(tmp_path: Path) -> None:
    manifest, ledger, _ = run(tmp_path, '''\
init python:
    import math

    @renpy.atl_warper
    def soft(t):
        if t < 0.5:
            return 2 * t * t
        return 1 - math.pow(-2 * t + 2, 2) / 2

    @renpy.atl_warper
    def odd(t):
        return renpy.random.random() * t
label start:
    scene bg room:
        soft 2.0 zoom 1.5
    "Soft."
    scene bg hall:
        odd 2.0 zoom 1.5
    "Odd."
''')
    shown = by_text(manifest)
    (zoom,) = tracks(shown["Soft."])["zoom"]["steps"]
    ease = zoom["ease"]
    assert len(ease) == motion.SAMPLES and ease[0] == 0 and ease[-1] == 1
    assert ease[16] == pytest.approx(2 * 0.25 ** 2, abs=1e-5)
    assert ease[48] == pytest.approx(1 - (-2 * .75 + 2) ** 2 / 2, abs=1e-5)
    # A warper that is not arithmetic in its argument: reported, still.
    assert "motion" not in shown["Odd."]
    (why,) = not_applied(ledger)
    assert why.startswith("transform not applied (warper): warper `odd` is "
                          "not read (it calls `renpy.random.random`)")


def test_ren_py_s_extra_warpers_are_sampled() -> None:
    curve = motion.sample(motion.EXTRA_WARPERS["easein_quad"], "easein_quad")
    assert curve[32] == pytest.approx(0.75)
    assert motion.sample(motion.EXTRA_WARPERS["ease_bounce"],
                         "ease_bounce")[-1] == 1


def test_a_computed_argument_is_reported(tmp_path: Path) -> None:
    manifest, ledger, printed = run(tmp_path, '''\
transform slide(d, a=0.0, b=1.0):
    xalign a
    linear d xalign b
label start:
    $ wait = 3.0
    scene bg wide at slide(wait)
    "Across."
''')
    assert "motion" not in by_text(manifest)["Across."]
    (why,) = not_applied(ledger)
    assert why == (
        "transform not applied (unread): transform `slide`'s argument `d` "
        "is `wait`, computed, not a constant; the picture 'bg wide' shows "
        "without it")
    assert ledger["transforms"] == {"notApplied": {"unread": 1}}
    assert "transforms: 1 not applied to the scene's picture (unread 1; " \
        in printed


@pytest.mark.parametrize("block, kind, words", [
    ("    contains:\n        \"eve happy\"\n", "contains",
     "`contains:` at game/script.rpy:"),
    ("    function bump\n    linear 1.0 zoom 1.2\n", "function",
     "`function bump` at game/script.rpy:"),
    ("    parallel:\n        linear 1.0 xalign 1.0\n"
     "    parallel:\n        linear 2.0 xalign 0.0\n", "timed ATL",
     "two `parallel` blocks at game/script.rpy:"),
    ("    linear 1.0 crop (0, 0, 10, 10)\n", "property",
     "property `crop` is not drawn"),
])
def test_what_cannot_be_read_is_reported_by_kind(
        tmp_path: Path, block: str, kind: str, words: str) -> None:
    manifest, ledger, _ = run(tmp_path, "label start:\n    scene bg room:\n"
                              + textwrap.indent(block, "    ")
                              + '    "Still."\n')
    assert "motion" not in by_text(manifest)["Still."]
    (why,) = not_applied(ledger)
    assert why.startswith(f"transform not applied ({kind}): ")
    assert words in why


def test_choice_takes_its_first_branch_noted(tmp_path: Path) -> None:
    manifest, ledger, _ = run(tmp_path, '''\
label start:
    scene bg room:
        choice:
            linear 0.1 xoffset 2
        choice:
            linear 0.1 xoffset -2
        linear 0.1 xoffset 0
        repeat
    "Jitter."
''')
    item = by_text(manifest)["Jitter."]
    assert tracks(item)["xoffset"] == {
        "from": 0, "steps": [step(2, 0.1), step(0, 0.1)], "repeat": True}
    notes = ledger["items"][item["id"]]["notes"]
    assert any("`choice` at game/script.rpy:" in n and "first branch of 2"
               in n for n in notes)


def test_an_image_block_of_motion_moves_its_picture(tmp_path: Path) -> None:
    manifest, ledger, _ = run(tmp_path, '''\
image drift:
    "bg wide"
    xalign 0.0
    linear 4.0 xalign 1.0
label start:
    scene drift
    "Drifting."
''')
    item = by_text(manifest)["Drifting."]
    assert tracks(item) == {"xzoom": {"from": 2}, "xalign": {
        "from": 0, "steps": [step(1, 4.0)]}}
    assert reasons(ledger) == []


# --------------------------------------------------------------------------
# Solid colours, flashes and static alpha
# --------------------------------------------------------------------------

def test_a_white_flash_is_a_still_layer_with_an_alpha_track(
        tmp_path: Path) -> None:
    manifest, ledger, _ = run(tmp_path, '''\
image flash:
    Solid("#fff")
    alpha 0.0
    linear .25 alpha 1.0
    linear .25 alpha 0.0
    repeat 3
label start:
    scene bg room
    "Before."
    show flash
    "Flash."
''')
    shown = by_text(manifest)
    item = shown["Flash."]
    assert item["file"] == shown["Before."]["file"]
    (layer,) = item["layers"]
    assert (layer["x"], layer["y"], layer["width"], layer["height"]) == (
        0, 0, 200, 100)
    assert layer["motion"] == {"tracks": {"alpha": {
        "from": 0, "steps": [step(1, 0.25), step(0, 0.25)], "repeat": 3}}}
    assert ledger["media"][layer["file"]]["source"] == {
        "generated": "#ffffff"}
    assert ledger["motion"]["layers"] == 1


def test_a_fade_in_on_show_with_an_on_hide_fade_out(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
transform fade_io:
    on show:
        alpha 0.0
        linear 1.0 alpha 1.0
    on hide:
        linear 1.5 alpha 0.0
label start:
    scene bg room
    show eve happy at fade_io
    "In."
''')
    (layer,) = by_text(manifest)["In."]["layers"]
    assert layer["motion"] == {
        "tracks": {"alpha": {"from": 0, "steps": [step(1, 1.0)]}},
        "leave": {"tracks": {"alpha": {"from": 1,
                                       "steps": [step(0, 1.5)]}}}}


def test_a_sprite_sliding_across(tmp_path: Path) -> None:
    manifest, ledger, _ = run(tmp_path, '''\
label start:
    scene bg room
    show eve happy:
        xalign 0.0
        linear 2.0 xalign 1.0
    "Across."
''')
    (layer,) = by_text(manifest)["Across."]["layers"]
    # The layer's box is where the slide ends (the canvas at the right
    # edge, its figure at 170); the motion starts it 160 to the left.
    assert (layer["x"], layer["y"], layer["width"], layer["height"]) == (
        170, 60, 20, 40)
    assert layer["motion"] == {"tracks": {"xoffset": {
        "from": -160, "steps": [step(0, 2.0)]}}}
    assert ledger["sprites"]["leftOut"] == {}
    assert ledger["motion"] == {"statements": 1, "items": 0, "layers": 1,
                                "constructs": {"steps": 1}}


def test_a_sprite_zooming_keeps_its_anchor(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room
    show eve happy:
        zoom 1.0
        linear 1.0 zoom 2.0
    "Bigger."
''')
    (layer,) = by_text(manifest)["Bigger."]["layers"]
    got = layer["motion"]["tracks"]
    assert got["zoom"] == {"from": 0.5, "steps": [step(1, 1.0)]}
    # The canvas's anchor (its bottom centre) as a fraction of the
    # trimmed figure: x (0.5 * 40 - 10) / 20, y (1.0 * 60 - 20) / 40.
    # Centred across: no xalign track.
    assert "xalign" not in got and got["yalign"] == {"from": 1}
    assert "xoffset" not in got and "yoffset" not in got


@pytest.mark.parametrize("script, kind, alpha", [
    # A translucent colour over the picture.
    ("    show black:\n        alpha 0.5\n", "solid", 0.5),
    ('    show dim\n', "solid", 0.6),
    # A named transform's alpha on a sprite.
    ("    show eve happy at half\n", "sprite", 0.5),
    # A one-frame image block's alpha.
    ("    show ghost\n", "sprite", 0.4),
])
def test_static_alpha(tmp_path: Path, script: str, kind: str,
                      alpha: float) -> None:
    manifest, ledger, _ = run(tmp_path, f'''\
transform half:
    alpha 0.5
image ghost:
    "eve happy"
    alpha 0.4
image dim:
    "#000000"
    alpha 0.6
label start:
    scene bg room
    "Before."
{script}    "After."
''')
    shown = by_text(manifest)
    assert shown["After."]["file"] == shown["Before."]["file"]
    (layer,) = shown["After."]["layers"]
    assert layer["motion"] == {"tracks": {"alpha": {"from": alpha}}}
    if kind == "solid":
        assert ledger["media"][layer["file"]]["source"] == {
            "generated": "black"}
    assert not_applied(ledger) == []
    assert ledger["sprites"]["leftOut"] == {}


def test_alpha_on_the_scene_picture(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room:
        alpha 0.5
    "Faint."
''')
    assert tracks(by_text(manifest)["Faint."]) == {"alpha": {"from": 0.5}}


def test_motion_specs_compare_by_program() -> None:
    lines = [(1, "linear 1.0 zoom 1.2", 4)]
    stmts = motion.parse_atl(lines, "g.rpy", motion.warper_test(
        motion.GameWarpers()))
    transforms = sprites.Transforms({}, {})
    one = motion.compile_chain([motion.Element(stmts)], {}, transforms,
                               motion.GameWarpers(), "g.rpy")
    two = motion.compile_chain([motion.Element(stmts)], {}, transforms,
                               motion.GameWarpers(), "g.rpy")
    assert motion.Spec.of(*one) == motion.Spec.of(*two)


def test_a_tag_shown_again_with_no_transform_keeps_its_motion(
        tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
transform bob:
    yoffset 0
    ease 1.0 yoffset -4
    ease 1.0 yoffset 0
    repeat
label start:
    scene bg room at bob
    show eve happy at bob
    "Bobbing."
    show eve sad
    "Still bobbing."
    show bg room
    "The room too."
    scene bg room
    "A scene resets it."
''')
    shown = by_text(manifest)
    bob = shown["Bobbing."]["motion"]
    assert bob["tracks"]["yoffset"]["repeat"] is True
    # Ren'Py keeps a tag's transform when it is shown again without one.
    assert shown["Still bobbing."]["layers"][0]["motion"] == bob
    assert shown["The room too."]["motion"] == bob
    assert "motion" not in shown["A scene resets it."]


# --------------------------------------------------------------------------
# A re-shown picture keeps its transform (docs/plan.md Phase 65 item 7b)
# --------------------------------------------------------------------------

PUSH_IN = '''\
transform push:
    zoom 1.0
    linear 20.0 zoom 1.2
transform fade:
    alpha 0.2
    linear 5.0 alpha 1.0
transform bob:
    yoffset 0
    ease 1.0 yoffset -4
    ease 1.0 yoffset 0
    repeat
define e = Character("Eve", image="eve")
define g = Character("Guide", image="bg")
'''
PUSH_TRACKS = {"zoom": {"from": 1, "steps": [step(1.2, 20.0)]},
               "yalign": {"from": 1}}


def files(manifest: dict, text: str) -> tuple[str, list[str]]:
    item = by_text(manifest)[text]
    return item["file"], [layer["file"] for layer in item.get("layers", [])]


def test_a_reshown_scene_picture_keeps_its_motion_and_its_clock(
        tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, PUSH_IN + '''\
label start:
    scene bg room at push
    "One."
    show bg room
    "Two."
    show bg hall
    "Three."
    show bg hall at fade
    "Four."
''')
    shown = by_text(manifest)
    assert tracks(shown["One."]) == PUSH_TRACKS
    # The same picture again: the same motion, which the player's clock
    # goes on with as it is (no flag needed).
    assert shown["Two."]["motion"] == shown["One."]["motion"]
    assert shown["Two."]["file"] == shown["One."]["file"]
    assert "motionContinues" not in shown["One."]
    assert "motionContinues" not in shown["Two."]
    # An attribute change: the same motion on the new picture, its clock
    # going on from the picture before, as Ren'Py keeps the transform.
    assert shown["Three."]["file"] != shown["Two."]["file"]
    assert shown["Three."]["motion"] == shown["One."]["motion"]
    assert shown["Three."]["motionContinues"] is True
    # A new `at` replaces the motion, its clock starting.
    assert tracks(shown["Four."]) == {
        "alpha": {"from": 0.2, "steps": [step(1, 5.0)]}}
    assert "motionContinues" not in shown["Four."]


def test_the_same_transform_given_again_starts_again(tmp_path: Path) -> None:
    """`show x at t` while `t` runs: Ren'Py's `SceneLists.add` gives the
    new transform only the old one's properties (`take_state`, not
    `take_execution_state`), so `t` starts from its first statement, its
    clock with it (docs/plan.md Phase 67 item 2f); a bare `show` keeps
    the running one (test_a_tag_shown_again_with_no_transform_keeps_its_
    motion). On the same picture the format cannot start the clock again:
    the player goes on with one clock across items of the same media and
    motion, so that repeat stays as it was."""
    manifest, _, _ = run(tmp_path, PUSH_IN + '''\
label start:
    scene bg room at push
    "One."
    show bg hall at push
    "Two."
    show bg hall at push
    "Three."
    scene bg room at push
    "A scene starts it again."
    show eve happy at bob
    "Bobbing."
    show eve sad at bob
    "Bobbing again."
''')
    shown = by_text(manifest)
    assert shown["Two."]["motion"] == shown["One."]["motion"]
    assert "motionContinues" not in shown["Two."]
    assert shown["Three."]["file"] == shown["Two."]["file"]
    assert shown["Three."]["motion"] == shown["Two."]["motion"]
    assert "motionContinues" not in shown["Three."]
    assert shown["A scene starts it again."]["motion"] == \
        shown["One."]["motion"]
    assert "motionContinues" not in shown["A scene starts it again."]
    bobbing = shown["Bobbing."]["layers"][0]
    again = shown["Bobbing again."]["layers"][0]
    assert again["file"] != bobbing["file"]
    assert again["motion"] == bobbing["motion"]
    assert "motionContinues" not in again


def test_a_kept_motion_is_drawn_at_the_new_pictures_size(
        tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, '''\
transform pan:
    xalign 0.0 zoom 1.5
    linear 10.0 xalign 1.0
label start:
    scene bg room at pan
    "Room."
    show bg wide
    "Wide."
''')
    shown = by_text(manifest)
    pan = {"from": 0, "steps": [step(1, 10.0)]}
    assert tracks(shown["Room."]) == {
        "zoom": {"from": 1.5}, "xalign": pan, "yalign": {"from": 1}}
    # Ren'Py draws the wide picture at its own size under the same
    # transform: twice the screen's width.
    assert tracks(shown["Wide."]) == {
        "zoom": {"from": 1.5}, "xzoom": {"from": 2}, "xalign": pan,
        "yalign": {"from": 1}}
    assert shown["Wide."]["motionContinues"] is True


def test_a_picture_no_item_showed_passes_on_no_clock(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, PUSH_IN + '''\
label start:
    scene bg room
    show eve happy at bob
    show eve sad
    "Eve."
''')
    item = by_text(manifest)["Eve."]
    # Eve happy was never on screen: Eve sad's motion starts with her line.
    assert item["layers"][0]["motion"]["tracks"]["yoffset"]["repeat"] is True
    assert "motionContinues" not in item["layers"][0]


def test_a_reshown_sprite_keeps_its_motion_and_its_clock(
        tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, PUSH_IN + '''\
label start:
    scene bg room
    show eve happy at bob
    "One."
    show eve
    "Two."
    show eve sad
    "Three."
    show eve sad at push
    "Four."
''')
    shown = by_text(manifest)
    one = shown["One."]["layers"][0]
    assert one["motion"]["tracks"]["yoffset"]["repeat"] is True
    # `show eve` changes nothing on screen: the line stays on One.'s item.
    assert manifest["items"][1] == {"id": manifest["items"][1]["id"],
                                    "type": "text", "text": "Two."}
    three = shown["Three."]["layers"][0]
    assert files(manifest, "Three.")[1] != files(manifest, "One.")[1]
    assert three["motion"] == one["motion"]
    assert three["motionContinues"] is True
    four = shown["Four."]["layers"][0]
    assert set(four["motion"]["tracks"]) == {"zoom", "yalign"}
    assert "motionContinues" not in four


def test_say_attributes_keep_a_sprites_motion(tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, PUSH_IN + '''\
label start:
    scene bg room
    show eve happy at bob
    "One."
    e sad "Two."
    e @ happy "Three."
    "Four."
''')
    shown = by_text(manifest)
    bob = shown["One."]["layers"][0]["motion"]
    assert "motionContinues" not in shown["One."]["layers"][0]
    for text, picture in (("Two.", "sad"), ("Three.", "happy"),
                          ("Four.", "sad")):
        layer = shown[text]["layers"][0]
        assert layer["motion"] == bob, text
        # Each picture change goes on with the clock, the temporary
        # attributes' way back too.
        assert layer["motionContinues"] is True, text
        assert layer["file"] == files(
            manifest, "One." if picture == "happy" else "Two.")[1][0]


def test_say_attributes_keep_the_scene_pictures_motion(
        tmp_path: Path) -> None:
    manifest, _, _ = run(tmp_path, PUSH_IN + '''\
label start:
    scene bg room at push
    "One."
    g hall "Two."
    g @ room "Three."
    "Four."
''')
    shown = by_text(manifest)
    for text in ("Two.", "Three.", "Four."):
        assert shown[text]["motion"] == shown["One."]["motion"], text
        assert shown[text]["motionContinues"] is True, text
    assert shown["Three."]["file"] == shown["One."]["file"]
    assert shown["Four."]["file"] == shown["Two."]["file"]


# --------------------------------------------------------------------------
# A loop after a lead-in (docs/plan.md Phase 65 item 7c)
# --------------------------------------------------------------------------

def test_a_fade_in_then_a_sway_for_ever(tmp_path: Path) -> None:
    """Statements, then a `block:` ending `repeat`: the lead-in plays once,
    the block loops after it (`loopFrom`); a property the lead-in does not
    move pauses to the loop's start."""
    manifest, ledger, printed = run(tmp_path, '''\
transform fade_sway:
    alpha 0.0
    linear 2.0 alpha 1.0
    block:
        linear 4.0 xalign 0.4
        linear 4.0 xalign 0.6
        repeat
label start:
    scene bg wide at fade_sway
    "Swaying."
''')
    assert tracks(by_text(manifest)["Swaying."]) == {
        "xzoom": {"from": 2},
        "xalign": {"from": 0.5, "steps": [{"seconds": 2.0}, step(0.4, 4.0),
                                          step(0.6, 4.0)],
                   "repeat": True, "loopFrom": 1},
        "alpha": {"from": 0, "steps": [step(1, 2.0)]}}
    assert not_applied(ledger) == []
    assert ledger["motion"]["constructs"] == {"repeat": 1, "steps": 1}
    assert "transforms:" not in printed


def test_parallel_blocks_with_different_lead_ins(tmp_path: Path) -> None:
    """Each `parallel` block's loop starts after its own lead-in: each
    track's `loopFrom` follows its own steps."""
    manifest, ledger, _ = run(tmp_path, '''\
label start:
    scene bg room:
        parallel:
            alpha 0.0
            linear 1.0 alpha 1.0
            block:
                linear 0.5 alpha 0.8
                linear 0.5 alpha 1.0
                repeat
        parallel:
            pause 2.0
            block:
                linear 3.0 xoffset 10
                linear 3.0 xoffset -10
                repeat
    "Both."
''')
    assert tracks(by_text(manifest)["Both."]) == {
        "xoffset": {"from": 0, "steps": [{"seconds": 2.0}, step(10, 3.0),
                                         step(-10, 3.0)],
                    "repeat": True, "loopFrom": 1},
        "alpha": {"from": 0, "steps": [step(1, 1.0), step(0.8, 0.5),
                                       step(1, 0.5)],
                  "repeat": True, "loopFrom": 1}}
    assert not_applied(ledger) == []


def test_a_lead_in_before_a_counted_repeat(tmp_path: Path) -> None:
    """A flash that rises to 0.6 once, then pulses three times."""
    manifest, _, _ = run(tmp_path, '''\
image flash:
    Solid("#fff")
    alpha 0.0
    linear 0.5 alpha 0.6
    block:
        linear .25 alpha 1.0
        linear .25 alpha 0.0
        repeat 3
label start:
    scene bg room
    "Before."
    show flash
    "Flash."
''')
    (layer,) = by_text(manifest)["Flash."]["layers"]
    assert layer["motion"] == {"tracks": {"alpha": {
        "from": 0, "steps": [step(0.6, 0.5), step(1, 0.25), step(0, 0.25)],
        "repeat": 3, "loopFrom": 1}}}


@pytest.mark.parametrize("repeat, want", [
    ("repeat", {"repeat": True, "loopFrom": 4}),
    ("repeat 3", {"repeat": 2, "loopFrom": 4}),
    ("repeat 2", {}),
])
def test_a_first_pass_unlike_the_later_ones_is_written_out(
        tmp_path: Path, repeat: str, want: dict) -> None:
    """The block resets `xoffset` to 0 as it starts: the first pass jumps
    there from where the lead-in left it, later passes are already there.
    The first pass is written out, the later ones loop after it."""
    manifest, _, _ = run(tmp_path, f'''\
label start:
    scene bg room:
        linear 1.0 xoffset 30
        block:
            xoffset 0
            linear 2.0 xoffset 10
            linear 2.0 xoffset 0
            {repeat}
    "Back and forth."
''')
    assert tracks(by_text(manifest)["Back and forth."]) == {"xoffset": {
        "from": 0, "steps": [step(30, 1.0), step(0, 0.0), step(10, 2.0),
                             step(0, 2.0), step(10, 2.0), step(0, 2.0)],
        **want}}


def test_a_property_set_once_by_the_loop_does_not_loop(
        tmp_path: Path) -> None:
    """The block's `alpha` moves on its first pass only (later passes are
    already there): it is a step after the lead-in, and the sway loops
    from the block's start."""
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room:
        linear 1.0 alpha 0.5
        block:
            linear 1.0 alpha 1.0
            linear 2.0 xoffset 10
            linear 2.0 xoffset 0
            repeat
    "Settling."
''')
    assert tracks(by_text(manifest)["Settling."]) == {
        "xoffset": {"from": 0, "steps": [{"seconds": 1.0}, {"seconds": 1.0},
                                         step(10, 2.0), step(0, 2.0)],
                    "repeat": True, "loopFrom": 1},
        "alpha": {"from": 1, "steps": [step(0.5, 1.0), step(1, 1.0)]}}


def test_a_sprite_rests_where_its_loop_starts(tmp_path: Path) -> None:
    """A sprite sliding in, then swaying for ever: its box is the
    reduced-motion pose, where the slide ends and the sway starts."""
    manifest, _, _ = run(tmp_path, '''\
label start:
    scene bg room
    show eve happy:
        xalign 0.0
        linear 2.0 xalign 0.5
        block:
            linear 1.0 xoffset 10
            linear 1.0 xoffset -10
            repeat
    "Sway."
''')
    (layer,) = by_text(manifest)["Sway."]["layers"]
    # The canvas centred (80), its figure 10 in.
    assert (layer["x"], layer["y"], layer["width"], layer["height"]) == (
        90, 60, 20, 40)
    assert layer["motion"] == {"tracks": {"xoffset": {
        "from": -80, "steps": [step(0, 2.0), step(10, 1.0), step(-10, 1.0)],
        "repeat": True, "loopFrom": 1}}}


# --------------------------------------------------------------------------
# A loop for ever with statements after it (Phase 65 item 7e)
# --------------------------------------------------------------------------

def never_run(ledger: dict, item: dict) -> list[str]:
    return [n for n in ledger["items"][item["id"]]["notes"]
            if "so what follows it never runs" in n]


def test_a_loop_for_ever_ends_the_motion(tmp_path: Path) -> None:
    """A pulse that repeats for ever, then a pan: in Ren'Py the block
    never ends, so the pan never runs and the pulse goes on."""
    manifest, ledger, printed = run(tmp_path, '''\
label start:
    scene bg room:
        block:
            linear 1.0 zoom 1.1
            linear 1.0 zoom 1.0
            repeat
        linear 2.0 xalign 1.0
    "Pulse."
''')
    item = by_text(manifest)["Pulse."]
    # A zoom stays about Ren'Py's anchor, the bottom centre.
    assert tracks(item) == {
        "zoom": {"from": 1, "steps": [step(1.1, 1.0), step(1, 1.0)],
                 "repeat": True},
        "yalign": {"from": 1}}
    assert not_applied(ledger) == []
    assert "transforms:" not in printed
    assert never_run(ledger, item) == [
        "ATL `block:` at game/script.rpy:5 loops for ever, so what follows "
        "it never runs, as in Ren'Py: `linear 2.0 xalign 1.0` "
        "(game/script.rpy:9)"]


def test_a_loop_for_ever_in_a_parallel_block_ends_only_that_block(
        tmp_path: Path) -> None:
    """The pulse's block ends there; the other `parallel` block's pan
    runs as usual, as Ren'Py runs it."""
    manifest, ledger, _ = run(tmp_path, '''\
label start:
    scene bg wide:
        parallel:
            block:
                linear 1.0 zoom 1.1
                linear 1.0 zoom 1.0
                repeat
            linear 2.0 alpha 0.5
        parallel:
            xalign 0.0
            linear 4.0 xalign 1.0
    "Both."
''')
    item = by_text(manifest)["Both."]
    got = tracks(item)
    assert got["zoom"] == {"from": 1, "steps": [step(1.1, 1.0),
                                                step(1, 1.0)],
                           "repeat": True}
    assert got["xalign"] == {"from": 0, "steps": [step(1, 4.0)]}
    assert "alpha" not in got
    assert not_applied(ledger) == []
    assert never_run(ledger, item) == [
        "ATL `block:` at game/script.rpy:6 loops for ever, so what follows "
        "it never runs, as in Ren'Py: `linear 2.0 alpha 0.5` "
        "(game/script.rpy:10)"]


def test_a_loop_for_ever_inside_a_repeating_block(tmp_path: Path) -> None:
    """The inner loop never ends, so neither the pan after it nor the
    outer block's `repeat` is ever reached."""
    manifest, ledger, _ = run(tmp_path, '''\
label start:
    scene bg room:
        block:
            alpha 0.0
            linear 1.0 alpha 1.0
            block:
                linear 1.0 zoom 1.1
                linear 1.0 zoom 1.0
                repeat
            linear 2.0 xalign 1.0
            repeat
    "Nested."
''')
    item = by_text(manifest)["Nested."]
    assert tracks(item) == {
        "zoom": {"from": 1, "steps": [{"seconds": 1.0}, step(1.1, 1.0),
                                      step(1, 1.0)],
                 "repeat": True, "loopFrom": 1},
        "yalign": {"from": 1},
        "alpha": {"from": 0, "steps": [step(1, 1.0)]}}
    assert not_applied(ledger) == []
    assert never_run(ledger, item) == [
        "ATL `block:` at game/script.rpy:8 loops for ever, so what follows "
        "it never runs, as in Ren'Py: `linear 2.0 xalign 1.0` "
        "(game/script.rpy:12), `repeat` (game/script.rpy:13)"]


def test_a_counted_repeat_with_statements_after_it_still_ends(
        tmp_path: Path) -> None:
    """`repeat 2` ends: it is written out and the pan after it runs."""
    manifest, ledger, _ = run(tmp_path, '''\
label start:
    scene bg room:
        block:
            linear 1.0 zoom 1.1
            linear 1.0 zoom 1.0
            repeat 2
        linear 2.0 xalign 1.0
    "Twice."
''')
    item = by_text(manifest)["Twice."]
    got = tracks(item)
    assert got["zoom"] == {"from": 1, "steps": [
        step(1.1, 1.0), step(1, 1.0), step(1.1, 1.0), step(1, 1.0)]}
    assert "repeat" not in got["xalign"]
    assert got["xalign"]["steps"][0] == {"seconds": 4.0}
    assert not_applied(ledger) == []
    assert never_run(ledger, item) == []


def test_a_repeat_before_the_blocks_end_ends_it(tmp_path: Path) -> None:
    """A bare `repeat` loops its block for ever whatever follows it, so
    the statements after it never run."""
    manifest, ledger, _ = run(tmp_path, '''\
label start:
    scene bg room:
        linear 1.0 xoffset 10
        linear 1.0 xoffset 0
        repeat
        linear 2.0 alpha 0.5
    "Sway."
''')
    item = by_text(manifest)["Sway."]
    assert tracks(item) == {"xoffset": {
        "from": 0, "steps": [step(10, 1.0), step(0, 1.0)], "repeat": True}}
    assert not_applied(ledger) == []
    assert never_run(ledger, item) == [
        "ATL `repeat` at game/script.rpy:7 loops for ever, so what follows "
        "it never runs, as in Ren'Py: `linear 2.0 alpha 0.5` "
        "(game/script.rpy:8)"]
