"""A frame list inside a `block:` (docs/plan.md Phase 65 item 9b).

Ren'Py animates `image door:` whose frames sit in one top-level
`block:` (its `repeat` looping it, `repeat N` playing it N times, none
playing it once and holding) as it animates the same frames written at
the top level, so the converter reads it as that frame list: an
animation item where a `scene` shows it, an animated layer where a
`show` puts it over a picture, frame `function` sounds included. A
nested `block:` is written out where it stands, once, N times for its
`repeat N` or as the loop for its bare `repeat`; a loop for ever ends
the list, what follows it never running (reported), and frames shown
once before such a loop are left out (reported), as the format loops
all of an animation's frames. Any other statement in the block keeps
the image a still of its first picture, the statement named.
"""

from __future__ import annotations

import textwrap
from typing import Any

from test_frame_dissolves_sounds import SFX, convert

from kinetic_extract.parser import read_atl_image

DOOR = '''
image door:
    block:
        "p1.png"
        pause 0.5
        "p2.png"
        pause 0.5
        repeat
'''


def reasons(ledger: dict[str, Any]) -> list[str]:
    return [r["reason"] for r in ledger["report"]]


def block_lines(text: str) -> list[tuple[int, str, int]]:
    """``(lineno, text, indent)`` of an ATL block's non-blank lines."""
    return [(n, line.strip(), len(line) - len(line.lstrip()))
            for n, line in enumerate(textwrap.dedent(text).lstrip("\n").splitlines(), 1)
            if line.strip()]


def test_a_looping_block_is_a_scene_animation(tmp_path) -> None:
    manifest, ledger, _out = convert(tmp_path, DOOR + '''
label start:
    scene door
    "The door swings."
''')
    (door,) = [i for i in manifest["items"] if i["type"] == "animation"]
    assert len(door["frames"]) == 2
    assert door["fps"] == 2 and door["loopCount"] == 1
    assert "holdLastFrame" not in door
    assert not [r for r in reasons(ledger)
                if "frame list" in r or "image without a file" in r]


def test_a_sound_function_in_a_block_is_the_animation_s_frame_sound(
        tmp_path) -> None:
    manifest, ledger, out = convert(tmp_path, SFX + '''
image door:
    block:
        "p1.png"
        pause 0.5
        "p2.png"
        function knock
        pause 0.5
        repeat
label start:
    scene door
    "Someone knocks."
''', sounds=("knock.ogg",))
    (door,) = [i for i in manifest["items"] if i["type"] == "animation"]
    assert door["frameSounds"] == [None, ["knock"]]
    assert (out / manifest["audio"]["tracks"]["knock"]["file"]).is_file()
    assert not [r for r in reasons(ledger) if "function" in r]


def test_a_block_frame_list_is_an_animated_layer_with_its_sound(
        tmp_path) -> None:
    manifest, ledger, out = convert(tmp_path, SFX + '''
image lamp flicker:
    block:
        "p1.png"
        function atl_sfx(action="play", channel="sound", file="buzz.ogg")
        pause 0.25
        "p2.png"
        pause 0.25
        repeat
label start:
    scene bg
    "A dark room."
    show lamp flicker at topleft
    "The lamp buzzes."
''', sounds=("buzz.ogg",))
    shown = {i.get("text"): i for i in manifest["items"]}
    (layer,) = shown["The lamp buzzes."]["layers"]
    assert len(layer["frames"]) == 2
    assert layer["frameSounds"] == [["buzz"], None]
    assert "loopCount" not in layer
    assert (out / manifest["audio"]["tracks"]["buzz"]["file"]).is_file()
    assert not [r for r in reasons(ledger)
                if "function" in r or "frame list" in r]


def test_a_repeat_2_block_plays_twice_and_holds(tmp_path) -> None:
    manifest, _ledger, _out = convert(tmp_path, '''
image door:
    block:
        "p1.png"
        pause 0.5
        "p2.png"
        pause 0.25
        repeat 2
label start:
    scene door
    "The door swings twice."
''')
    (door,) = [i for i in manifest["items"] if i["type"] == "animation"]
    assert door["frameSeconds"] == [0.5, 0.25]
    assert door["loopCount"] == 2 and door["holdLastFrame"] is True


def test_frames_before_a_loop_for_ever_are_left_out_reported(
        tmp_path) -> None:
    manifest, ledger, _out = convert(tmp_path, '''
image door:
    "p3.png"
    pause 1.0
    block:
        "p1.png"
        pause 0.5
        "p2.png"
        pause 0.5
        repeat
    "p3.png"
label start:
    scene door
    "The door opens, then swings."
''')
    (door,) = [i for i in manifest["items"] if i["type"] == "animation"]
    assert len(door["frames"]) == 2 and "holdLastFrame" not in door
    got = [(r["source"], r["reason"]) for r in ledger["report"]
           if r["reason"].startswith("ATL")]
    assert got == [
        ("game/script.rpy:3", "ATL frames before a `block:` that repeats "
         "for ever not converted: left out (1 shown once before the "
         "loop; the animation loops from the block's first frame)"),
        ("game/script.rpy:11", "ATL `\"p3.png\"` not converted: it never "
         "runs (a `block:` before it repeats for ever, as in Ren'Py)")]


def test_an_unreadable_block_keeps_its_first_picture_reported(
        tmp_path) -> None:
    manifest, ledger, _out = convert(tmp_path, '''
image door:
    block:
        "p1.png"
        linear 0.5 alpha 0.5
        "p2.png"
        pause 0.5
        repeat
label start:
    scene door
    "The door fades oddly."
''')
    assert not [i for i in manifest["items"] if i["type"] == "animation"]
    (shown,) = [i for i in manifest["items"]
                if i.get("text") == "The door fades oddly."]
    assert shown["type"] == "image"
    assert ("image without a file: ATL statement `linear 0.5 alpha 0.5` "
            "(game/script.rpy:5) not converted") in reasons(ledger)
    assert ("ATL image 'door' (game/script.rpy:2) is not a frame list: "
            "shows its first picture that resolves, 'p1.png'"
            ) in reasons(ledger)


def test_nested_blocks_are_written_out_where_they_stand() -> None:
    image, reports = read_atl_image(block_lines('''
        "p3.png"
        pause 1.0
        block:
            "p1.png"
            pause 0.5
            block:
                "p2.png"
                pause 0.25
                "p3.png"
                pause 0.25
                repeat 2
        repeat 3
        '''), "game/script.rpy", "game/script.rpy:1")
    assert image is not None and reports == []
    assert [(f.ref, f.seconds) for f in image.frames] == [
        ("p3.png", 1.0), ("p1.png", 0.5), ("p2.png", 0.25),
        ("p3.png", 0.25), ("p2.png", 0.25), ("p3.png", 0.25)]
    assert (image.loop_count, image.hold) == (3, True)


def test_a_nested_loop_for_ever_ends_the_list() -> None:
    image, reports = read_atl_image(block_lines('''
        block:
            block:
                "p1.png"
                pause 0.5
                "p2.png"
                pause 0.5
                repeat
            "p3.png"
            pause 1.0
        repeat
        '''), "game/script.rpy", "game/script.rpy:1")
    assert image is not None
    assert [f.ref for f in image.frames] == ["p1.png", "p2.png"]
    assert (image.loop_count, image.hold) == (1, False)
    assert [(r.source, r.statement) for r in reports] == [
        ("game/script.rpy:8", '"p3.png"'),
        ("game/script.rpy:9", "pause 1.0")]


def test_a_repeat_before_a_nested_block_s_end_is_not_read() -> None:
    image, reports = read_atl_image(block_lines('''
        "p3.png"
        pause 1.0
        block:
            "p1.png"
            pause 0.5
            repeat
            "p2.png"
        '''), "game/script.rpy", "game/script.rpy:1")
    assert image is None
    assert [r.reason for r in reports] == [
        "image without a file: ATL statement `block:` "
        "(game/script.rpy:3) not converted"]
