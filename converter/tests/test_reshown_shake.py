"""A shake on a picture shown again with no `at` across a timed pause
(docs/plan.md Phase 66 item 5; docs/extracting.md, "Kept transforms").

`show x at shake`, a sound, `pause 0.2`, `show x`, a line: in Ren'Py the
second `show` keeps x's running transform, so the shake runs once from the
first `show`. The converter writes the pause's item (`moveOn` 0.2, the
sound) and the line's with the same picture and the same `motion` and no
`motionContinues`, which the player plays on one clock when the reader
reads on (docs/content-format.md, Motion, "One clock across items"):
timed or Space-ended, the shake is not started again on the line
(player/scripts/scenarios/timed.scenario.mjs, the shake parts). A sprite
shaken that way keeps the same layer, its line a `text` item over the
timed item's picture or, when another sprite joins it, an item drawing
the same layer again. A `with hpunch` is a `shake` on the one item it
comes in with, never on the line.
"""

from __future__ import annotations

import sys
from pathlib import Path

from test_jump_menus import ogg
from test_sprites import extract, project

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import validate_content  # noqa: E402

# A shake as an ATL transform: three passes side to side, then back.
HEAD = '''\
init python:
    gui.init(200, 100)
transform golpe:
    block:
        linear 0.05 xoffset 10
        linear 0.05 xoffset -10
        repeat 3
    linear 0.05 xoffset 0
label start:
    scene bg room
    "Before."
'''
SHAKE = {"xoffset": {"from": 0, "steps": [
    {"to": 10, "seconds": 0.05}, {"to": -10, "seconds": 0.05},
    {"to": 10, "seconds": 0.05}, {"to": -10, "seconds": 0.05},
    {"to": 10, "seconds": 0.05}, {"to": -10, "seconds": 0.05},
    {"to": 0, "seconds": 0.05}]}}
HIT = [{"track": "hit", "channel": "sound"}]


def convert(tmp_path: Path, body: str) -> list[dict]:
    """The items of HEAD + ``body`` converted at 200x100, after checking
    the folder validates."""
    proj = project(tmp_path, HEAD + body)
    ogg(proj / "game" / "hit.ogg", 440)
    out = tmp_path / "out"
    manifest, _, _ = extract(proj, out, "--width", "200", "--height", "100")
    assert validate_content.validate_folder(out) == []
    return manifest["items"]


def test_a_reshown_picture_keeps_its_shake_on_one_clock(
        tmp_path: Path) -> None:
    """The scene's picture: the timed item and the line's item show the
    same picture with the same motion, so the clock goes on."""
    _, hit, line = convert(tmp_path, '''\
    show bg hall at golpe
    play sound "hit.ogg"
    pause 0.2
    show bg hall
    "A line."
''')
    assert (hit["type"], hit.get("text"), hit["moveOn"]) == (
        "image", None, 0.2)
    assert hit["motion"] == {"tracks": SHAKE}
    assert hit["audio"]["sfx"] == HIT
    assert (line["type"], line["text"]) == ("image", "A line.")
    assert line["file"] == hit["file"]
    assert line["motion"] == hit["motion"]
    for key in ("motionContinues", "moveOn", "audio", "shake", "transition"):
        assert key not in line, key


def test_a_reshown_sprite_keeps_its_shake_under_the_line(
        tmp_path: Path) -> None:
    """A sprite: its layer shakes on the timed item, and the line is a
    `text` item over that picture, its layers' clocks going on."""
    _, hit, line = convert(tmp_path, '''\
    show eve happy at golpe
    play sound "hit.ogg"
    pause 0.2
    show eve happy
    "A line."
''')
    assert (hit["type"], hit["moveOn"], hit["audio"]["sfx"]) == (
        "image", 0.2, HIT)
    [eve] = hit["layers"]
    assert eve["motion"] == {"tracks": SHAKE}
    assert line == {"id": line["id"], "type": "text", "text": "A line."}


def test_a_reshown_sprite_joined_by_another_keeps_the_same_layer(
        tmp_path: Path) -> None:
    """Another sprite shown before the line: the line's item draws Eve's
    layer again, the same picture, box and motion (the clock goes on), no
    `motionContinues`."""
    _, hit, line = convert(tmp_path, '''\
    show eve happy at golpe
    pause 0.2
    show eve happy
    show ann at left
    "A line."
''')
    [eve] = hit["layers"]
    assert hit["moveOn"] == 0.2
    assert line["type"] == "image" and line["text"] == "A line."
    assert line["file"] == hit["file"]
    assert "motion" not in line and "motion" not in hit
    assert line["layers"][0] == eve
    assert "motion" not in line["layers"][1]


def test_a_punch_shakes_only_the_item_it_comes_in_with(
        tmp_path: Path) -> None:
    """`with hpunch` is the timed item's `shake`; the line has none, so
    nothing shakes again on it. The item moves on after the punch's
    0.275 s and the pause's 0.2 s, as Ren'Py's `with` waits for the punch
    before the pause runs (docs/plan.md Phase 66 item 5b)."""
    _, hit, line = convert(tmp_path, '''\
    show bg hall with hpunch
    pause 0.2
    show bg hall
    "A line."
''')
    assert hit["shake"] == {"amplitude": 15, "axis": "x",
                            "seconds": 0.275, "period": 0.1}
    assert hit["moveOn"] == 0.475
    assert "shake" not in line and "motion" not in line
