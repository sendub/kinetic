"""`kinetic export <folder> [--lang TAG] [--out DIR]` (docs/plan.md Phase 57
item 7): the demo, fixtures/lang-demo in German, a synthetic folder with
nested decisions and rejoins, one file per route, and the exit codes."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from kinetic_extract import kinetic_cli

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO = REPO_ROOT / "fixtures" / "demo"
LANG_DEMO = REPO_ROOT / "fixtures" / "lang-demo"
SHAPES = json.loads((REPO_ROOT / "fixtures" / "route-shapes.json")
                    .read_text(encoding="utf-8"))["cases"]
NESTED = next(c for c in SHAPES if c["name"] == "nested decisions and rejoins")
FOLLOWS = next(c for c in SHAPES
               if c["name"] == "a decision that follows another")
SPANS = next(c for c in SHAPES if c["name"] == "shared spans")
HOLDING = next(c for c in SHAPES if c["name"]
               == "a span holding a decision, and a span's then")
NESTED_FOLLOWS = next(c for c in SHAPES
                      if c["name"] == "a decision that follows a nested pick")
BETWEEN = next(c for c in SHAPES if c["name"] == "a between-only span")

needs_demo = pytest.mark.skipif(
    not (DEMO / "manifest.json").is_file(),
    reason="fixtures/demo not built (.venv/bin/python fixtures/build_demo.py)")
needs_lang_demo = pytest.mark.skipif(
    not (LANG_DEMO / "manifest.json").is_file(),
    reason="fixtures/lang-demo not built "
           "(.venv/bin/python fixtures/build_lang_demo.py)")

ANCHOR = re.compile(r'^<a id="([^"]+)"></a>$', re.MULTILINE)


def run_cli(argv: list[str], capsys: pytest.CaptureFixture[str]
            ) -> tuple[int, str, str]:
    code = kinetic_cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def nested_folder(tmp_path: Path) -> Path:
    """The shared nested shape, its items given lines, speakers, media and
    audio, with a German file lacking some strings."""
    items = [{"id": i, "type": "text", "text": f"Line {i}."}
             for i in NESTED["items"]]
    by_id = {item["id"]: item for item in items}
    by_id["s0"].update(type="image", file="s0.jpg", speaker="Mei",
                       text="Hello {i}there{/i},{w=0.5} *friend*.{p}"
                            "Second{w} line.{nw}",
                       audio={"music": "theme", "sfx": [{"track": "door"}]},
                       transition={"kind": "dissolve", "seconds": 0.5})
    by_id["s1"].update(speaker="Mei", thought=True)
    by_id["p0"].update(thought=True)
    by_id["p1"].update(type="animation", fps=8, loopCount=1,
                       frames=["p1.f000.jpg", "p1.f001.jpg", "p1.f002.jpg"])
    by_id["q1a"].update(type="video", file="clip.mp4", poster="q1a.jpg",
                        durationSeconds=4, startSeconds=1, endSeconds=2.5,
                        audio={"voice": "v1", "music": None})
    by_id["t0"].update(type="image", file="t0.jpg", text="",
                       transition={"kind": "fade", "out": 0.5, "hold": 0,
                                   "in": 1})
    manifest = {
        "schemaVersion": 1, "title": "Nested", "language": "en",
        "languages": ["de"],
        "audio": {"tracks": {
            "theme": {"file": "audio/theme.m4a", "durationSeconds": 9},
            "door": {"file": "audio/door.m4a", "durationSeconds": 1},
            "v1": {"file": "voice/v1.m4a", "durationSeconds": 1}}},
        "items": items, "branches": NESTED["branches"],
    }
    german = {
        "language": "de", "title": {"text": "Verschachtelt"},
        "speakers": {"Mei": "Mai"},
        "items": {"s0": {"text": "Hallo {b}du{/b}."},
                  "p0": {"text": "Zeile p0."}},
        "decisions": {"outer": {"prompt": {"text": "Wohin?"},
                                "routes": {"r1": {"text": "Der lange Weg"}}}},
    }
    folder = tmp_path / "game"
    (folder / "lang").mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps(manifest),
                                          encoding="utf-8")
    (folder / "lang" / "de.json").write_text(json.dumps(german),
                                             encoding="utf-8")
    return folder


def blocks(text: str) -> list[str]:
    return text.rstrip("\n").split("\n\n")


def test_items_read_as_speaker_lines_with_media_comments(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run_cli(["export", str(nested_folder(tmp_path))], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert parts[0] == "# Nested"
    assert parts[1].startswith("<!-- kinetic export of ")
    assert "the whole story, language en (the base)" in parts[1]
    assert parts[2] == "## Main line"
    # Tags read to plain shown text, asterisks kept as written, {p} a
    # line break, a line in parts whole; media and audio as comments.
    assert parts[3] == """\
<a id="s0"></a>
<!-- image: s0.jpg, dissolve 0.5 s -->
<!-- music: audio/theme.m4a -->
<!-- sfx: audio/door.m4a -->
Mei: Hello there, *friend*.
Second line."""
    assert parts[4] == '<a id="s1"></a>\nMei (thinks): Line s1.'
    assert '<a id="p0"></a>\n(thinks): Line p0.' in parts
    assert ('<a id="p1"></a>\n<!-- animation: p1.f000.jpg .. p1.f002.jpg, '
            '3 frames -->\nLine p1.') in parts
    assert ('<a id="q1a"></a>\n<!-- video: clip.mp4, 1 to 2.5 s -->\n'
            '<!-- music: stop -->\n<!-- voice: voice/v1.m4a -->\n'
            'Line q1a.') in parts
    # A bare picture has no line; narration is the bare text.
    assert ('<a id="t0"></a>\n<!-- image: t0.jpg, fade out 0.5 s, hold 0 s, '
            'in 1 s -->') in parts
    assert '<a id="z1"></a>\nLine z1.' in parts


def test_queued_one_shots_and_waiting_loops_say_so(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 61 item 4: a queued one-shot and a loop waiting for a
    channel name it."""
    folder = tmp_path / "queued"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10,
        "audio": {"tracks": {
            "knock": {"file": "knock.m4a", "durationSeconds": 1},
            "bell": {"file": "bell.m4a", "durationSeconds": 1},
            "hum": {"file": "hum.m4a", "durationSeconds": 1}}},
        "items": [
            {"id": "p", "type": "image", "file": "p.jpg", "audio": {
                "ambience": ["hum"], "ambienceAfter": {"hum": "sound"},
                "sfx": [{"track": "knock", "channel": "sound"},
                        {"track": "bell", "after": "sound"}]}},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    assert ("<!-- ambience: hum.m4a (after sound) -->\n"
            "<!-- sfx: knock.m4a, bell.m4a (after sound) -->") in out


def test_frame_dissolves_and_frame_sounds_say_so(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 61 item 5: an animation's frame dissolves and frame sounds."""
    folder = tmp_path / "frames"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10,
        "audio": {"tracks": {
            "click": {"file": "click.m4a", "durationSeconds": 1},
            "bell": {"file": "bell.m4a", "durationSeconds": 1}}},
        "items": [
            {"id": "a", "type": "animation", "fps": 2, "loopCount": 1,
             "frames": ["a0.jpg", "a1.jpg", "a2.jpg"],
             "frameDissolveSeconds": [0, 0.25, 0],
             "frameSounds": [["click"], None, ["bell", "click"]]},
            {"id": "b", "type": "animation", "fps": 2, "loopCount": 1,
             "frames": ["b0.jpg", "b1.jpg"],
             "frameDissolveSeconds": [0, 0]},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    assert ("<!-- animation: a0.jpg .. a2.jpg, 3 frames, frames dissolve "
            "-->\n<!-- frame sounds: frame 1 click.m4a; frame 3 bell.m4a, "
            "click.m4a -->") in out
    assert "<!-- animation: b0.jpg .. b1.jpg, 2 frames -->" in out


def test_every_transition_kind_is_named(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 65 item 11: a fade's colour, the kinds since 1.20.0 with
    their direction, and an array's steps joined by `then`."""
    folder = tmp_path / "kinds"
    folder.mkdir()
    flash = {"kind": "fade", "out": 0.1, "hold": 0, "in": 0.5,
             "color": "#ffffff"}
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10, "items": [
            {"id": "a", "type": "image", "file": "a.jpg",
             "transition": flash},
            {"id": "b", "type": "image", "file": "b.jpg",
             "transition": {"kind": "wipe", "direction": "right",
                            "seconds": 1}},
            {"id": "c", "type": "image", "file": "c.jpg",
             "transition": {"kind": "zoom", "direction": "inout",
                            "seconds": 0.5, "origin": [0.5, 0.5]}},
            {"id": "d", "type": "image", "file": "d.jpg",
             "transition": [flash, {"kind": "push", "direction": "up",
                                    "seconds": 1}]},
            {"id": "e", "type": "image", "file": "e.jpg",
             "transition": {"kind": "fade", "out": 1, "hold": 0, "in": 1,
                            "color": "#000000"}},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="a"></a>\n<!-- image: a.jpg, fade out 0.1 s, hold 0 s, '
            'in 0.5 s through #ffffff -->') in parts
    assert '<a id="b"></a>\n<!-- image: b.jpg, wipe right 1 s -->' in parts
    assert ('<a id="c"></a>\n<!-- image: c.jpg, zoom inout 0.5 s -->'
            in parts)
    assert ('<a id="d"></a>\n<!-- image: d.jpg, fade out 0.1 s, hold 0 s, '
            'in 0.5 s through #ffffff then push up 1 s -->') in parts
    assert ('<a id="e"></a>\n<!-- image: e.jpg, fade out 1 s, hold 0 s, '
            'in 1 s -->') in parts


def test_mask_and_tile_kinds_are_named(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 65 item 11b: an imageDissolve names its mask (and a ramp or
    reverse when not the default), squares and blinds their time, a
    pixellation its steps."""
    folder = tmp_path / "masks"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10, "items": [
            {"id": "a", "type": "image", "file": "a.jpg",
             "transition": {"kind": "imageDissolve", "mask": "m/iris.png",
                            "seconds": 1}},
            {"id": "b", "type": "image", "file": "b.jpg",
             "transition": {"kind": "imageDissolve", "mask": "m/iris.png",
                            "seconds": 2, "ramp": 256, "reverse": True}},
            {"id": "c", "type": "image", "file": "c.jpg",
             "transition": {"kind": "squares", "seconds": 1}},
            {"id": "d", "type": "image", "file": "d.jpg",
             "transition": {"kind": "pixellate", "steps": 5,
                            "seconds": 1}},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="a"></a>\n<!-- image: a.jpg, imageDissolve through '
            'm/iris.png 1 s -->') in parts
    assert ('<a id="b"></a>\n<!-- image: b.jpg, imageDissolve through '
            'm/iris.png 2 s, ramp 256, reversed -->') in parts
    assert '<a id="c"></a>\n<!-- image: c.jpg, squares 1 s -->' in parts
    assert ('<a id="d"></a>\n<!-- image: d.jpg, pixellate 5 steps 1 s -->'
            in parts)


def test_a_picture_that_does_not_carry_on_says_so(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 61 item 2: `carries: false` ends the picture's comment."""
    folder = tmp_path / "card"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10, "items": [
            {"id": "p", "type": "image", "file": "p.jpg"},
            {"id": "card", "type": "image", "file": "card.jpg",
             "carries": False,
             "transition": {"kind": "dissolve", "seconds": 1}},
            {"id": "t", "type": "text", "text": "Line t."},
            {"id": "q", "type": "image", "file": "q.jpg", "carries": True},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="card"></a>\n<!-- image: card.jpg, dissolve 1 s, does '
            'not carry on -->') in parts
    assert '<a id="q"></a>\n<!-- image: q.jpg -->' in parts


def test_a_timed_item_says_it_moves_on_by_itself(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 66 item 1: `moveOn` in seconds, or `"media"` as frames or
    passes ending."""
    folder = tmp_path / "timed"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10, "items": [
            {"id": "p", "type": "image", "file": "p.jpg", "text": "Look."},
            {"id": "black", "type": "image", "file": "black.jpg",
             "moveOn": 0.5},
            {"id": "flip", "type": "animation", "fps": 25, "loopCount": 1,
             "frames": ["f0.jpg", "f1.jpg"], "moveOn": "media"},
            {"id": "clip", "type": "video", "file": "c.mp4",
             "poster": "c.jpg", "durationSeconds": 2, "moveOn": "media"},
            {"id": "pause", "type": "text", "moveOn": 1.25},
            {"id": "t", "type": "text", "text": "Line t."},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="black"></a>\n<!-- image: black.jpg -->\n'
            '<!-- moves on by itself: after 0.5 s -->') in parts
    assert any(part.startswith('<a id="flip"></a>') and part.endswith(
        "<!-- moves on by itself: when its frames end -->") for part in parts)
    assert any(part.startswith('<a id="clip"></a>') and part.endswith(
        "<!-- moves on by itself: when its passes end -->") for part in parts)
    assert ('<a id="pause"></a>\n<!-- moves on by itself: after 1.25 s -->'
            in parts)


def test_a_shake_says_when_it_starts(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 67 item 10: a shake with a `delay` says how long after the
    item shows it starts; one without says nothing more."""
    folder = tmp_path / "shaken"
    folder.mkdir()
    punch = {"axis": "x", "amplitude": 15, "seconds": 0.275, "period": 0.1}
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 10, "height": 10, "items": [
            {"id": "p", "type": "image", "file": "p.jpg", "text": "Look.",
             "shake": punch},
            {"id": "q", "type": "image", "file": "q.jpg", "text": "Ouch.",
             "transition": {"kind": "dissolve", "seconds": 0.5},
             "shake": {**punch, "delay": 0.5}},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="p"></a>\n<!-- image: p.jpg -->\n'
            '<!-- shake: x 15 px over 0.275 s, period 0.1 s -->\nLook.'
            in parts)
    assert ('<a id="q"></a>\n<!-- image: q.jpg, dissolve 0.5 s -->\n'
            '<!-- shake: x 15 px over 0.275 s, period 0.1 s, after 0.5 s '
            '-->\nOuch.' in parts)


def test_a_layered_picture_names_its_layers(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 64 item 8: a layered picture's comment names its layers after
    its picture, in drawing order, before its transition."""
    folder = tmp_path / "layered"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 960, "height": 540, "items": [
            {"id": "room", "type": "image", "file": "room.jpg",
             "layers": [
                 {"file": "ines.png", "x": 0, "y": 0, "width": 9,
                  "height": 9},
                 {"file": "mei.png", "x": 9, "y": 0, "width": 9,
                  "height": 9}],
             "transition": {"kind": "dissolve", "seconds": 0.5}},
            {"id": "plain", "type": "image", "file": "plain.jpg"},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="room"></a>\n<!-- image: room.jpg, layers ines.png, '
            'mei.png, dissolve 0.5 s -->') in parts
    assert '<a id="plain"></a>\n<!-- image: plain.jpg -->' in parts


def test_animated_and_nested_layers_are_named(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 65 item 8: an animated layer is named by its frames, a layer
    holding layers with them in brackets."""
    folder = tmp_path / "nested"
    folder.mkdir()
    box = {"x": 0, "y": 0, "width": 9, "height": 9}
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 960, "height": 540, "items": [
            {"id": "room", "type": "image", "file": "room.jpg",
             "layers": [
                 {"frames": ["a.png", "b.png", "c.png"], "fps": 2, **box},
                 {**box, "layers": [{"file": "sky.png", **box},
                                    {"file": "sky.png", **box}]}]},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    assert ('<a id="room"></a>\n<!-- image: room.jpg, layers a.png..c.png '
            '(3 frames), [sky.png, sky.png] -->') in blocks(out)


def test_an_animated_layer_s_frame_sounds_say_so(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 65 item 9: an animated layer's frame sounds, named with the
    layer, a nested one's too."""
    folder = tmp_path / "sounding"
    folder.mkdir()
    box = {"x": 0, "y": 0, "width": 9, "height": 9}
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 960, "height": 540,
        "audio": {"tracks": {
            "buzz": {"file": "buzz.m4a", "durationSeconds": 1}}},
        "items": [
            {"id": "room", "type": "image", "file": "room.jpg",
             "layers": [
                 {"frames": ["a.png", "b.png"], "fps": 2, **box,
                  "frameSounds": [None, ["buzz"]]},
                 {**box, "layers": [{"frames": ["c.png", "d.png"],
                                     "fps": 2, **box,
                                     "frameSounds": [["buzz"], None]}]}]},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    assert ("<!-- frame sounds of a.png..b.png (2 frames): frame 2 buzz.m4a "
            "-->\n<!-- frame sounds of c.png..d.png (2 frames): frame 1 "
            "buzz.m4a -->") in out


def test_a_layered_video_or_animation_names_its_layers(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 65 item 2: a video's and an animation's comments name their
    layers after their range or frames, before the transition."""
    folder = tmp_path / "layered"
    folder.mkdir()
    sprite = {"x": 0, "y": 0, "width": 9, "height": 9}
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 960, "height": 540, "items": [
            {"id": "clip", "type": "video", "file": "clip.mp4",
             "poster": "clip.jpg", "durationSeconds": 4,
             "startSeconds": 1, "endSeconds": 3,
             "layers": [{"file": "ines.png", **sprite}],
             "transition": {"kind": "dissolve", "seconds": 1}},
            {"id": "spin", "type": "animation",
             "frames": ["s0.jpg", "s1.jpg"], "fps": 2, "loopCount": 1,
             "layers": [{"file": "mei.png", **sprite}]},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="clip"></a>\n<!-- video: clip.mp4, 1 to 3 s, layers '
            'ines.png, dissolve 1 s -->') in parts
    assert ('<a id="spin"></a>\n<!-- animation: s0.jpg .. s1.jpg, 2 '
            'frames, layers mei.png -->') in parts


def test_motion_is_commented(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 65 item 6: a picture's motion and each moving layer's,
    after the picture's comment: each track's values and seconds, its
    repeat (after a lead-in, item 7c), a still value, then the leave."""
    folder = tmp_path / "moving"
    folder.mkdir()
    sprite = {"x": 0, "y": 0, "width": 9, "height": 9}
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 960, "height": 540, "items": [
            {"id": "room", "type": "image", "file": "room.jpg",
             "motion": {
                 "tracks": {
                     "zoom": {"from": 1, "steps": [
                         {"to": 1.2, "seconds": 25}]},
                     "xalign": {"from": 0.5, "steps": [
                         {"to": 0, "seconds": 8, "ease": "ease"},
                         {"seconds": 1},
                         {"to": 1, "seconds": 8}], "repeat": True},
                     "alpha": {"from": 0.5}},
                 "leave": {"tracks": {"alpha": {"from": 1, "steps": [
                     {"to": 0, "seconds": 1}]}}}},
             "layers": [{"file": "flash.png", **sprite, "motion": {
                 "tracks": {"alpha": {"from": 1, "steps": [
                     {"to": 0, "seconds": 0.2}], "repeat": 3}}}},
                 {"file": "sway.png", **sprite, "motion": {
                     "tracks": {"xoffset": {"from": 0, "steps": [
                         {"to": 5, "seconds": 2}, {"to": -5, "seconds": 1},
                         {"to": 5, "seconds": 1}], "repeat": True,
                         "loopFrom": 1}}}},
                 {"file": "still.png", **sprite}]},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="room"></a>\n'
            '<!-- image: room.jpg, layers flash.png, sway.png, still.png '
            '-->\n'
            '<!-- motion: zoom 1 to 1.2 over 25 s; xalign 0.5 to 0 to 1 '
            'over 17 s, for ever; alpha 0.5; leave: alpha 1 to 0 over 1 s '
            '-->\n'
            '<!-- motion of flash.png: alpha 1 to 0 over 0.2 s, 3 times '
            '-->\n'
            '<!-- motion of sway.png: xoffset 0 to 5 over 2 s, then to -5 '
            'to 5 over 2 s, for ever -->') in parts


def test_sprites_over_the_readers_picture_are_named(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 65 item 4b: a line with sprites over the reader's picture
    names them, `none` for an empty list, `over its own` with
    `keepLayers`, then its transition; a plain line has no comment."""
    folder = tmp_path / "over"
    folder.mkdir()
    sprite = {"x": 0, "y": 0, "width": 9, "height": 9}
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 960, "height": 540, "items": [
            {"id": "room", "type": "image", "file": "room.jpg"},
            {"id": "eve", "type": "text", "text": "Eve.",
             "layers": [{"file": "eve.png", **sprite}],
             "transition": {"kind": "dissolve", "seconds": 0.5}},
            {"id": "ann", "type": "text", "text": "Ann.",
             "layers": [{"file": "ann.png", **sprite}], "keepLayers": True},
            {"id": "gone", "type": "text", "text": "Gone.", "layers": []},
            {"id": "plain", "type": "text", "text": "Plain."},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="eve"></a>\n<!-- sprites over the picture: eve.png, '
            'dissolve 0.5 s -->\nEve.') in parts
    assert ('<a id="ann"></a>\n<!-- sprites over the picture: ann.png, '
            'over its own -->\nAnn.') in parts
    assert ('<a id="gone"></a>\n<!-- sprites over the picture: none -->'
            '\nGone.') in parts
    assert '<a id="plain"></a>\nPlain.' in parts


def test_a_boxed_line_names_its_box_and_side(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Phase 64 item 10: a line drawn in a text box starts with its box
    and side (in by default), and says when it starts a new run."""
    folder = tmp_path / "boxed"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({
        "schemaVersion": 1, "width": 960, "height": 540,
        "boxes": {"phone": {"x": 600, "y": 40, "width": 300,
                            "height": 460}},
        "items": [
            {"id": "room", "type": "image", "file": "room.jpg",
             "speaker": "Ana", "text": "Are you up?", "box": "phone"},
            {"id": "reply", "type": "text", "speaker": "Ben",
             "text": "{i}Now{/i} I am.", "box": "phone", "side": "out"},
            {"id": "aside", "type": "text", "text": "Later.",
             "box": "phone", "boxClear": True, "thought": True},
            {"id": "band", "type": "text", "text": "Back in the room."},
        ]}), encoding="utf-8")
    code, out, err = run_cli(["export", str(folder)], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert ('<a id="room"></a>\n<!-- image: room.jpg -->\n'
            '[phone, in] Ana: Are you up?') in parts
    assert '<a id="reply"></a>\n[phone, out] Ben: Now I am.' in parts
    assert ('<a id="aside"></a>\n[phone, in, new run] (thinks): Later.'
            in parts)
    assert '<a id="band"></a>\nBack in the room.' in parts


def test_routes_follow_their_choice_nested_inline(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _code, out, _err = run_cli(["export", str(nested_folder(tmp_path))],
                               capsys)
    headings = [line for line in out.splitlines()
                if line.startswith("## ") or line.startswith("### ")
                or line.startswith("<!-- end of route")]
    assert headings == [
        "## Main line",
        "### Choice outer: Which way?",
        "## Route outer/r1: The long way",
        "### Choice inner: And then?",
        "## Route inner/q1: Wait",
        "<!-- end of route inner/q1 (continuing): joins at p2 -->",
        "## Route inner/q2: Talk",
        "<!-- end of route inner/q2 (continue): joins at p2 -->",
        "## Route inner/q3: Leave",
        "<!-- end of route inner/q3 (ending): the choice is offered "
        "again -->",
        "## Route outer/r1, after choice inner",
        "<!-- end of route outer/r1 (continuing): joins at t0 -->",
        "## Route outer/r2: The short cut",
        "<!-- end of route outer/r2 (continue): joins at t0 -->",
        "## Route outer/r3: Give up",
        "<!-- end of route outer/r3 (ending): the choice is offered "
        "again -->",
        "## Main line, after choice outer",
        "### Choice pure: Look at what?",
        "## Route pure/u1: The sea",
        "<!-- end of route pure/u1 (ending): the choice is offered "
        "again -->",
        "## Route pure/u2: The sky",
        "<!-- end of route pure/u2 (return): returns to the choice -->",
        "## Main line, after choice pure",
        "## On no line",
    ]
    assert """\
### Choice outer: Which way?

1. The long way (outer/r1, continuing: joins at t0)
2. The short cut (outer/r2, continue: joins at t0)
3. Give up (outer/r3, ending: the choice is offered again)

<!-- choice outer: carries on at t0 -->""" in out
    assert ("<!-- choice pure: carries on at z0 once every route has "
            "played -->") in out
    assert "<!-- 7 items, p0..p2, continuing -->" in out
    # Every item exactly once, in the map's order: the items on no line
    # last.
    ids = ANCHOR.findall(out)
    assert sorted(ids) == sorted(NESTED["items"])
    assert ids[-3:] == ["gap0", "w0", "w1"]
    assert out.rstrip().endswith('<a id="w1"></a>\nLine w1.')


def test_a_decision_that_follows_another(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The choice says what it follows, each route the pick it takes,
    and where a pick no route takes goes."""
    manifest = {"schemaVersion": 1, "title": "Follows",
                "items": [{"id": i, "type": "text", "text": f"Line {i}."}
                          for i in FOLLOWS["items"]],
                "branches": FOLLOWS["branches"]}
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(manifest),
                                          encoding="utf-8")
    code, out, _err = run_cli(["export", str(folder)], capsys)
    assert code == 0
    assert """\
### Choice second: So far?

1. After A (second/x, continue: joins at j0; after a at first)
2. After C (second/y, continuing: joins at j0; after c at first)

<!-- choice second follows first: with Play all routes off it shows no \
choice and plays the route taking the pick at first; after b there: no \
route, carries on at j0 -->

<!-- choice second: carries on at j0 -->""" in out
    assert ("1. Door A (first/a, continue: joins at m0)\n") in out
    assert "<!-- choice first follows" not in out


def test_a_decision_following_a_nested_pick(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A `when` path (docs/plan.md Phase 61 item 11) reads as its ids
    joined by " > ", and the comment names the nested decision whose pick
    it reads too."""
    manifest = {"schemaVersion": 1, "title": "Nested follows",
                "items": [{"id": i, "type": "text", "text": f"Line {i}."}
                          for i in NESTED_FOLLOWS["items"]],
                "branches": NESTED_FOLLOWS["branches"]}
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(manifest),
                                          encoding="utf-8")
    code, out, _err = run_cli(["export", str(folder)], capsys)
    assert code == 0
    assert """1. After the garden (second/x, continue: joins at j0; after a at first)
2. After the kitchen (second/y, continuing: joins at j0; after b > rooms > k at first)

<!-- choice second follows first: with Play all routes off it shows no choice and plays the route taking the picks at first and, inside its routes, at rooms; after b > rooms > t there: no route, carries on at j0 -->""" in out


def spans_folder(tmp_path: Path) -> Path:
    manifest = {"schemaVersion": 1, "title": "Spans",
                "items": [{"id": i, "type": "text", "text": f"Line {i}."}
                          for i in SPANS["items"]],
                "branches": SPANS["branches"]}
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(manifest),
                                          encoding="utf-8")
    return folder


def test_a_shared_span_once_after_its_routes(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A span is printed once, after its decision's routes, under a
    heading naming the routes that reach it, a nested route included;
    each route with `then` ends going on to it (docs/content-format.md,
    "Branches")."""
    code, out, _err = run_cli(["export", str(spans_folder(tmp_path))],
                              capsys)
    assert code == 0
    headings = [line for line in out.splitlines()
                if line.startswith("## ") or line.startswith("### ")
                or line.startswith("<!-- end of ")]
    assert headings == [
        "## Main line",
        "### Choice fight: What now?",
        "## Route fight/a: Attack",
        "<!-- end of route fight/a (ending): goes on to shared span "
        "fight/fail -->",
        "## Route fight/b: Sneak",
        "### Choice sneak: Where?",
        "## Route sneak/x: Run",
        "<!-- end of route sneak/x (ending): goes on to shared span "
        "fight/fail -->",
        "## Route sneak/y: Wait",
        "<!-- end of route sneak/y (continuing): joins at b2 -->",
        "## Route sneak/w: Peek",
        "<!-- end of route sneak/w (continue): goes on to shared span "
        "sneak/caught -->",
        "## Shared span sneak/caught: reached from routes sneak/w",
        "<!-- end of shared span sneak/caught (continue): joins at b2 -->",
        "## Route fight/b, after choice sneak",
        "<!-- end of route fight/b (continue): joins at j0 -->",
        "## Route fight/c: Talk",
        "<!-- end of route fight/c (continuing): joins at j0 -->",
        "## Shared span fight/fail: reached from routes fight/a, sneak/x",
        "<!-- end of shared span fight/fail (ending): the choice is offered "
        "again -->",
        "## Main line, after choice fight",
        "### Choice look: Look at?",
        "## Route look/u1: The sea",
        "<!-- end of route look/u1 (ending): goes on to shared span "
        "look/tail -->",
        "## Route look/u2: The sky",
        "<!-- end of route look/u2 (return): returns to the choice -->",
        "## Shared span look/tail: reached from routes look/u1",
        "<!-- end of shared span look/tail (ending): the choice is offered "
        "again -->",
        "## Main line, after choice look",
    ]
    assert """\
### Choice fight: What now?

1. Attack (fight/a, ending: goes on to shared span fight/fail)
2. Sneak (fight/b, continue: joins at j0)
3. Talk (fight/c, continuing: joins at j0)

- shared span fight/fail (ending: the choice is offered again; reached \
from routes fight/a, sneak/x)

<!-- choice fight: carries on at j0 -->""" in out
    assert ("## Shared span fight/fail: reached from routes fight/a, "
            "sneak/x\n\n<!-- 2 items, f0..f1, ending -->\n\n"
            '<a id="f0"></a>\nLine f0.') in out
    # Every item exactly once: a span's items only under its heading.
    ids = ANCHOR.findall(out)
    assert sorted(ids) == sorted(SPANS["items"])


def test_a_between_span_says_so_on_the_choice(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A between-only span's line under its choice says it plays between
    routes, not after the last (docs/content-format.md, "Branches")."""
    manifest = {"schemaVersion": 1, "title": "Between",
                "items": [{"id": i, "type": "text", "text": f"Line {i}."}
                          for i in BETWEEN["items"]],
                "branches": BETWEEN["branches"]}
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(manifest),
                                          encoding="utf-8")
    code, out, _err = run_cli(["export", str(folder)], capsys)
    assert code == 0
    assert ("- shared span first/gap (between routes, not after the last: "
            "returns to the choice; reached from routes "
            "first/a, first/b, first/c)") in out, out


def test_a_span_holding_a_decision_prints_it_inline(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A decision a shared span holds comes inside the span's part, its
    routes after its choice, and the span resumes after it; a span's
    `then` ends it going on to the span it names (Phase 61 item 12)."""
    manifest = {"schemaVersion": 1, "title": "Holding",
                "items": [{"id": i, "type": "text", "text": f"Line {i}."}
                          for i in HOLDING["items"]],
                "branches": HOLDING["branches"]}
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(manifest),
                                          encoding="utf-8")
    code, out, _err = run_cli(["export", str(folder)], capsys)
    assert code == 0
    headings = [line for line in out.splitlines()
                if line.startswith("## ") or line.startswith("### ")
                or line.startswith("<!-- end of shared")]
    # `shared`'s spans first, then `sharedHolding`'s.
    assert headings[headings.index(
        "## Shared span fork/coda: reached from routes fork/a, fork/b, "
        "inside/x"):] == [
        "## Shared span fork/coda: reached from routes fork/a, fork/b, "
        "inside/x",
        "<!-- end of shared span fork/coda (continue): joins at j0 -->",
        "## Shared span fork/scene: reached from routes fork/a, fork/b",
        "### Choice inside: Wait or leave?",
        "## Route inside/x: Leave",
        "## Route inside/y: Wait",
        "## Shared span fork/scene, after choice inside",
        "<!-- end of shared span fork/scene (ending): goes on to shared "
        "span fork/coda -->",
        "## Main line, after choice fork",
    ]
    assert ("1. Leave (inside/x, ending: goes on to shared span "
            "fork/coda)") in out
    assert sorted(ANCHOR.findall(out)) == sorted(HOLDING["items"])


def test_out_writes_a_file_per_shared_span(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_dir = tmp_path / "export"
    code, out, _err = run_cli(["export", str(spans_folder(tmp_path)),
                               "--out", str(out_dir)], capsys)
    assert code == 0
    assert out == f"kinetic export: wrote 12 files to {out_dir}\n"
    names = sorted(p.name for p in out_dir.iterdir())
    assert {"fight.fail.md", "sneak.caught.md", "look.tail.md"} <= set(names)
    main = (out_dir / "main.md").read_text(encoding="utf-8")
    assert ("- shared span [fight/fail](fight.fail.md) (ending: the choice "
            "is offered again; reached from routes fight/a, sneak/x)") in main
    fail = (out_dir / "fight.fail.md").read_text(encoding="utf-8")
    assert blocks(fail)[2] == ("## Shared span fight/fail: reached from "
                               "routes fight/a, sneak/x")
    assert ANCHOR.findall(fail) == ["f0", "f1"]
    # A route's file holds its nested decision's span inline, not the
    # span of the decision holding it.
    b = (out_dir / "fight.b.md").read_text(encoding="utf-8")
    assert ANCHOR.findall(b) == ["b0", "x0", "y0", "w0", "k0", "b2"]


def test_lang_reads_the_language_file_marking_the_base(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run_cli(["export", str(nested_folder(tmp_path)),
                              "--lang", "de"], capsys)
    assert code == 0 and err == ""
    parts = blocks(out)
    assert parts[0] == "# Verschachtelt"
    assert "language de," in parts[1]
    assert parts[3].endswith("\nMai: Hallo du.")
    assert parts[4] == '<a id="s1"></a>\nMai (thinks): [base] Line s1.'
    assert '<a id="p0"></a>\n(thinks): Zeile p0.' in parts
    assert "### Choice outer: Wohin?" in parts
    assert ("1. Der lange Weg (outer/r1, continuing: joins at t0)\n"
            "2. [base] The short cut (outer/r2, continue: joins at t0)"
            in out)
    assert "### Choice inner: [base] And then?" in parts
    assert "## Route outer/r1: Der lange Weg" in parts


def test_a_route_picture_is_noted_on_its_row(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Pictures on choice rows (Phase 61 item 7): a route's picture is
    noted on its row of the choice, the manifest's path under `--lang`
    too, as an item's media comment is."""
    folder = nested_folder(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    outer = next(b for b in manifest["branches"] if b["id"] == "outer")
    outer["routes"][0]["picture"] = "media/rp/long.png"
    outer["routes"][2]["picture"] = "media/rp/stop.png"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    german = json.loads((folder / "lang" / "de.json").read_text())
    german["files"] = {"media/rp/long.png": "lang/de/media/long.png"}
    (folder / "lang" / "de.json").write_text(json.dumps(german))
    _code, out, _err = run_cli(["export", str(folder)], capsys)
    assert ("1. The long way (outer/r1, continuing: joins at t0; picture "
            "media/rp/long.png)\n"
            "2. The short cut (outer/r2, continue: joins at t0)\n"
            "3. Give up (outer/r3, ending: the choice is offered again; "
            "picture media/rp/stop.png)") in out
    _code, out, _err = run_cli(["export", str(folder), "--lang", "de"],
                               capsys)
    assert ("1. Der lange Weg (outer/r1, continuing: joins at t0; picture "
            "media/rp/long.png)") in out
    assert "picture media/rp/stop.png)" in out


def test_lang_naming_the_base_reads_the_manifest(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    folder = nested_folder(tmp_path)
    _code, base, _err = run_cli(["export", str(folder)], capsys)
    code, out, _err = run_cli(["export", str(folder), "--lang", "en"], capsys)
    assert code == 0 and out == base and "[base]" not in out


def test_out_writes_one_file_per_route(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_dir = tmp_path / "export"
    code, out, err = run_cli(["export", str(nested_folder(tmp_path)),
                              "--out", str(out_dir)], capsys)
    assert code == 0 and err == ""
    assert out == f"kinetic export: wrote 9 files to {out_dir}\n"
    assert sorted(p.name for p in out_dir.iterdir()) == [
        "inner.q1.md", "inner.q2.md", "inner.q3.md", "main.md",
        "outer.r1.md", "outer.r2.md", "outer.r3.md", "pure.u1.md",
        "pure.u2.md"]
    main = (out_dir / "main.md").read_text(encoding="utf-8")
    assert "1. The long way ([outer/r1](outer.r1.md), continuing: joins " \
        "at t0)" in main
    assert ANCHOR.findall(main) == ["s0", "s1", "t0", "t1", "z0", "z1",
                                    "gap0", "w0", "w1"]
    assert "## Route" not in main
    # A route's file holds its whole line, nested routes inline.
    r1 = (out_dir / "outer.r1.md").read_text(encoding="utf-8")
    assert blocks(r1)[0] == "# Nested"
    assert "route outer/r1, language en" in blocks(r1)[1]
    assert blocks(r1)[2] == "## Route outer/r1: The long way"
    assert ANCHOR.findall(r1) == ["p0", "p1", "q1a", "q2a", "q2b", "q3a",
                                  "p2"]
    assert r1.endswith("<!-- end of route outer/r1 (continuing): joins at "
                       "t0 -->\n")
    assert ANCHOR.findall((out_dir / "inner.q2.md").read_text(
        encoding="utf-8")) == ["q2a", "q2b"]


@needs_demo
def test_the_demo(capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run_cli(["export", str(DEMO)], capsys)
    assert code == 0 and err == ""
    manifest = json.loads((DEMO / "manifest.json").read_text(
        encoding="utf-8"))
    assert ANCHOR.findall(out) == [item["id"] for item in manifest["items"]]
    parts = blocks(out)
    assert parts[0] == "# Kinetic demo"
    for block in [
        '<a id="text-speech"></a>\n<!-- image: text-speech.jpg -->\n'
        "Mei: Spoken dialogue: the speaker's name, Mei, sits above it.",
        '<a id="text-thought"></a>\nMei (thinks): A thought: unspoken, so '
        "it is drawn differently from speech.",
        '<a id="look-tags"></a>\nInes: Ren\'Py text tags work too: italic '
        "and bold.",
        "### Choice outer: Demo decision: which route?",
        "## Route nested/nest-b: 1b: comes back to this decision",
        "## Route outer/route1, after choice nested",
        "## Chapter ch-after: Aftermath",
        # Route 3's doors (Phase 63 item 12): a chapter in a route, a
        # between-only span and a route going back.
        "## Chapter ch-doors: Route 3: two doors (in route outer/route3)",
        "- shared span doors/interlude (between routes, not after the "
        "last: returns to the choice; reached from routes doors/red, "
        "doors/blue)",
        "1. Go on (red-confirm/red-go, continuing: joins at red-end)\n"
        "2. Choose again (red-confirm/red-back, return: goes back to the "
        "choice doors (filler))",
        "<!-- the story ends here -->",
    ]:
        assert block in parts, block
    assert "<!-- video: range-clip.mp4, 1 to 2 s -->" in out
    assert "{" not in out.replace("<!--", "")


@needs_lang_demo
def test_the_language_demo_in_german(
        capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run_cli(["export", str(LANG_DEMO), "--lang", "de"],
                             capsys)
    assert code == 0 and err == ""
    german = json.loads((LANG_DEMO / "lang" / "de.json").read_text(
        encoding="utf-8"))
    parts = blocks(out)
    assert parts[0] == f"# {german['title']['text']}"
    for item_id, entry in german["items"].items():
        assert entry["text"].split("{")[0] in out, item_id
    outer = german["decisions"]["outer"]
    assert f"### Choice outer: {outer['prompt']['text']}" in parts
    assert f"1. {outer['routes']['route1']['text']} (outer/route1, " \
        "continuing: joins at after-start; picture route1-start.jpg)" in out
    # The one line the German file lacks falls back to the base, marked.
    assert '<a id="floor-2"></a>\n[base] Short line two.' in parts
    assert out.count("[base]") == 1


def test_exit_2_for_bad_input(tmp_path: Path,
                              capsys: pytest.CaptureFixture[str]) -> None:
    code, out, err = run_cli(["export", str(tmp_path / "missing")], capsys)
    assert code == 2 and out == "" and err.startswith("kinetic export: ")
    folder = nested_folder(tmp_path)
    code, out, err = run_cli(["export", str(folder), "--lang", "fr"], capsys)
    assert code == 2 and out == ""
    assert err == "kinetic export: --lang fr: the folder offers en, de\n"
    (folder / "lang" / "de.json").write_text("{", encoding="utf-8")
    code, _out, err = run_cli(["export", str(folder), "--lang", "de"], capsys)
    assert code == 2 and "cannot read" in err
    blocker = tmp_path / "a-file"
    blocker.write_text("x", encoding="utf-8")
    code, _out, err = run_cli(["export", str(folder), "--out",
                               str(blocker / "sub")], capsys)
    assert code == 2 and "cannot write" in err


def test_exit_2_for_bad_arguments() -> None:
    with pytest.raises(SystemExit) as stop:
        kinetic_cli.main(["export"])
    assert stop.value.code == 2


def test_a_heading_per_chapter(tmp_path: Path,
                               capsys: pytest.CaptureFixture[str]) -> None:
    """A chapter starts under its heading where it starts; one starting
    where a choice's line carries on takes the resuming heading's place;
    one in a route names the route; --lang reads its label from the
    language file."""
    folder = nested_folder(tmp_path)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["chapters"] = [
        {"id": "ch-one", "label": "The {i}Start{/i}", "start": "s0"},
        {"id": "ch-two", "label": "After the Way", "start": "t0"},
        {"id": "ch-lost", "label": "Lost", "start": "p0"},  # in a route
    ]
    (folder / "manifest.json").write_text(json.dumps(manifest))
    german = json.loads((folder / "lang" / "de.json").read_text())
    german["chapters"] = {"ch-two": {"text": "Nach dem Weg"}}
    (folder / "lang" / "de.json").write_text(json.dumps(german))
    _code, out, _err = run_cli(["export", str(folder)], capsys)
    headings = [line for line in out.splitlines()
                if line.startswith("## ")]
    assert headings[:2] == ["## Main line", "## Chapter ch-one: The {i}Start{/i}"]
    assert "## Main line, after choice outer" not in headings
    at = headings.index("## Chapter ch-two: After the Way")
    assert headings[at - 1] == "## Route outer/r3: Give up"
    assert out.index("## Chapter ch-two: After the Way") < out.index(
        '<a id="t0"></a>')
    lost = headings.index("## Chapter ch-lost: Lost (in route outer/r1)")
    assert headings[lost - 1] == "## Route outer/r1: The long way"
    assert out.index("## Chapter ch-lost: Lost") < out.index(
        '<a id="p0"></a>')
    _code, out, _err = run_cli(["export", str(folder), "--lang", "de"],
                               capsys)
    assert "## Chapter ch-two: Nach dem Weg" in out
    assert "## Chapter ch-one: [base] The {i}Start{/i}" in out
    # One file per route: main.md has the headings.
    code, _out, _err = run_cli(
        ["export", str(folder), "--out", str(tmp_path / "out")], capsys)
    main = (tmp_path / "out" / "main.md").read_text()
    assert code == 0 and "## Chapter ch-two: After the Way" in main
    assert "Lost" not in main
    route = (tmp_path / "out" / "outer.r1.md").read_text()
    assert "## Chapter ch-lost: Lost (in route outer/r1)" in route
