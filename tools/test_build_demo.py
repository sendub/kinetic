"""Tests for fixtures/build_demo.py. Run with:

    .venv/bin/python -m pytest tools/ -q

fixtures/demo is gitignored, and the validator tests reuse it when it is
present, so a builder that no longer runs went unnoticed in existing
checkouts. This test always builds from scratch into a temporary folder.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
BUILD_DEMO = REPO_ROOT / "fixtures" / "build_demo.py"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import validate_content  # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("fresh") / "demo"
    proc = subprocess.run(
        [sys.executable, str(BUILD_DEMO), "--out", str(out)],
        cwd=REPO_ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return out


def test_fresh_build_validates_with_no_warning(built: Path) -> None:
    assert validate_content.validate_folder(built) == []
    check = subprocess.run(
        [sys.executable, str(TOOLS_DIR / "validate_content.py"), str(built)],
        cwd=REPO_ROOT, capture_output=True, text=True)
    assert (check.returncode, check.stdout, check.stderr) == (0, "", "")


def test_the_demo_shows_phase_57s_presentation(built: Path) -> None:
    """A speaker with colours, a line with {i} and {b}, a dissolve and a
    fade (docs/plan.md Phase 57 item 1)."""
    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    items = {item["id"]: item for item in manifest["items"]}
    assert set(manifest["characters"]["Ines"]) == {"nameColor", "textColor"}
    assert items["look-speaker"]["speaker"] == "Ines"
    assert "{i}" in items["look-tags"]["text"]
    assert "{b}" in items["look-tags"]["text"]
    assert items["look-dissolve"]["transition"]["kind"] == "dissolve"
    assert items["look-fade"]["transition"]["kind"] == "fade"
    ids = [item["id"] for item in manifest["items"]]
    # Between range-b and floor-title, which the scenarios walk by id:
    # the presentation section, then the layered picture and the chat
    # run, ended by a line in the band (Phase 64 item 15).
    assert ids[ids.index("range-b") + 1] == "look-dissolve"
    assert ids[ids.index("look-fade") + 1] == "look-layers"
    assert ids[ids.index("floor-title") - 1] == "look-band"
    assert "box" not in items["look-band"]


def test_the_demo_shows_phase_64s_layers_and_chat(built: Path) -> None:
    """A layered picture, figures as `layers` over its background, and a
    chat run in the phone's text box with bubbles on both sides over the
    phone drawn as a layer (docs/plan.md Phase 64 item 15)."""
    from PIL import Image

    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    items = {item["id"]: item for item in manifest["items"]}
    layers = items["look-layers"]["layers"]
    assert [layer["file"] for layer in layers] == ["layer-mei.png",
                                                   "layer-theo.png"]
    for layer in [*layers, *items["look-chat"]["layers"]]:
        with Image.open(built / layer["file"]) as im:
            assert im.mode == "RGBA", layer["file"]
            assert im.size == (layer["width"], layer["height"])
    phone = manifest["boxes"]["phone"]
    assert phone["history"] is True
    assert {side: bubble["file"] for side, bubble in
            phone["bubbles"].items()} == {"in": "bubble-in.png",
                                          "out": "bubble-out.png"}
    chat = [(i, items[i]["box"], items[i].get("side", "in"),
             items[i]["speaker"])
            for i in ("look-chat", "look-chat-2", "look-chat-3")]
    assert chat == [("look-chat", "phone", "in", "Mei"),
                    ("look-chat-2", "phone", "out", "Theo"),
                    ("look-chat-3", "phone", "in", "Mei")]
    # The box lies on the phone's screen.
    (picture,) = items["look-chat"]["layers"]
    assert picture["x"] < phone["x"] < phone["x"] + phone["width"] < \
        picture["x"] + picture["width"]
    assert picture["y"] < phone["y"] < phone["y"] + phone["height"] < \
        picture["y"] + picture["height"]


def test_the_demo_shows_phase_65s_motion_shakes_and_transitions(
        built: Path) -> None:
    """A sprite over a playing video, a push-in over three lines, a
    shake on a line with no picture change, and a wipe, an iris, an
    image dissolve through a mask picture and a pixellation, between the
    layered picture and the chat (docs/plan.md Phase 65 item 13)."""
    from PIL import Image

    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    items = {item["id"]: item for item in manifest["items"]}
    ids = [item["id"] for item in manifest["items"]]
    section = ids[ids.index("look-layers") + 1:ids.index("pace-timed")]
    assert section == ["look-video-sprite", "look-push", "look-push-2",
                       "look-push-3", "look-shake", "look-wipe", "look-iris",
                       "look-sweep", "look-pixellate"]
    video = items["look-video-sprite"]
    assert video["type"] == "video" and "holdLastFrame" not in video
    assert [layer["file"] for layer in video["layers"]] == ["layer-theo.png"]
    assert set(items["look-push"]["motion"]["tracks"]) == {"zoom"}
    assert [items[i]["type"] for i in ("look-push-2", "look-push-3")] == \
        ["text", "text"]
    shake = items["look-shake"]
    assert (shake["type"], shake["shake"]["axis"]) == ("text", "x")
    kinds = [items[i]["transition"]["kind"]
             for i in ("look-wipe", "look-iris", "look-sweep",
                       "look-pixellate")]
    assert kinds == ["wipe", "iris", "imageDissolve", "pixellate"]
    mask = items["look-sweep"]["transition"]["mask"]
    with Image.open(built / mask) as im:
        assert im.mode == "L"


def test_the_demo_shows_phase_66s_pace(built: Path) -> None:
    """Between the motion section and the chat (docs/plan.md Phase 66
    item 8): a picture that moves on by itself after a time, a line over
    it, a flip-book played once that moves on when its frames end and
    holds its last frame under the line after it, and a line shown in
    parts by its pause tags."""
    from kinetic_extract import text_tags

    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    items = {item["id"]: item for item in manifest["items"]}
    ids = [item["id"] for item in manifest["items"]]
    section = ids[ids.index("look-pixellate") + 1:ids.index("look-chat")]
    assert section == ["pace-timed", "pace-timed-2", "pace-flip",
                       "pace-flip-2", "pace-parts", "pace-shake"]
    timed = items["pace-timed"]
    assert (timed["type"], timed["moveOn"]) == ("image", 2.5)
    assert "text" not in timed
    flip = items["pace-flip"]
    assert (flip["type"], flip["moveOn"], flip["loopCount"]) == (
        "animation", "media", 1)
    assert flip["holdLastFrame"] is True and len(flip["frames"]) >= 3
    assert [items[i]["type"] for i in ("pace-timed-2", "pace-flip-2",
                                       "pace-parts")] == ["text"] * 3
    waits = [part.wait for part in text_tags.parts(items["pace-parts"]["text"])]
    assert waits == ["key", 1.5, "key", "key"]


def test_the_demo_shows_phase_67s_shake_after_a_dissolve(
        built: Path) -> None:
    """After the line in parts (docs/plan.md Phase 67 item 12): the lamp-lit
    room dissolves in again under a line and shakes once its dissolve
    ends, its shake's `delay` the dissolve's seconds."""
    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    items = {item["id"]: item for item in manifest["items"]}
    shake = items["pace-shake"]
    assert shake["type"] == "image" and shake["text"]
    assert shake["file"] == items["pace-timed"]["file"]
    assert shake["transition"] == {"kind": "dissolve", "seconds": 0.5}
    assert shake["shake"]["delay"] == shake["transition"]["seconds"]
    delayed = [i["id"] for i in manifest["items"]
               if i.get("shake", {}).get("delay", 0) > 0]
    assert delayed == ["pace-shake"]


def test_the_demo_shows_phase_61s_chapters_card_and_pictures(
        built: Path) -> None:
    """Four chapters on the main line, a card closing a route that does
    not carry on, so the line past the join shows the picture from before
    it, and pictures on the outer decision's rows (docs/plan.md Phase 61
    item 16)."""
    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    items = {item["id"]: item for item in manifest["items"]}
    assert [(c["label"], c["start"]) for c in manifest["chapters"]] == [
        ("Lines and pictures", "intro-title"), ("Video", "video-chain"),
        ("Presentation", "look-dissolve"), ("Decisions", "branch-title"),
        ("Route 3: two doors", "route3-start"),
        ("Aftermath", "after-start")]
    branches = {b["id"]: b for b in manifest["branches"]}
    nest_a = branches["nested"]["routes"][0]
    assert (nest_a["end"], branches["nested"]["continueAt"]) == (
        "nest-card", "route1-end")
    assert items["nest-card"]["carries"] is False
    assert items["route1-end"]["type"] == "text"
    assert [r.get("picture") for r in branches["outer"]["routes"]] == [
        "route1-start.jpg", "route2-start.jpg", "route3-start.jpg"]
    ids = [item["id"] for item in manifest["items"]]
    # The card sits after nest-continue, before the nested return route.
    assert ids[ids.index("nest-continue") + 1] == "nest-card"
    assert ids[ids.index("nest-card") + 1] == "nest-return"


def test_route_3_shows_phase_63s_doors(built: Path) -> None:
    """Route 3 holds two doors, a pure choice whose routes go on to a
    between-only span, the red door opening with a confirmation whose
    "Choose again" goes back to the doors (`returnTo`); Route 3's chapter
    starts inside the route (docs/plan.md Phase 63 item 12). Route 2
    stays the two-item ending the player's scenarios read."""
    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    branches = {b["id"]: b for b in manifest["branches"]}
    doors, confirm = branches["doors"], branches["red-confirm"]
    assert doors["after"] == "route3-start"
    assert "continuingRoute" not in doors
    assert doors["shared"] == [{"id": "interlude", "start": "door-interlude",
                                "end": "door-interlude", "result": "ending",
                                "between": True}]
    assert [r["then"] for r in doors["routes"]] == ["interlude", "interlude"]
    assert confirm["after"] == "door-red"
    back = confirm["routes"][1]
    assert (back["result"], back["returnTo"], back["filler"]) == (
        "return", "doors", True)
    ids = [item["id"] for item in manifest["items"]]
    assert ids[ids.index("door-interlude") + 1] == "route3-end"
    route2, route3 = branches["outer"]["routes"][1:]
    assert (route2["start"], route2["end"]) == ("route2-start", "route2-end")
    assert ids[ids.index("route2-start") + 1] == "route2-end"
    assert (route3["start"], route3["end"], route3["result"]) == (
        "route3-start", "route3-end", "ending")


def test_the_doors_choice_has_portrait_pictures(built: Path) -> None:
    """The doors' rows show portrait pictures, so the choice screen stands
    them side by side, where the outer decision's landscape pictures make
    rows (docs/plan.md Phase 63 item 12d)."""
    from PIL import Image

    manifest = json.loads((built / "manifest.json").read_text(
        encoding="utf-8"))
    branches = {b["id"]: b for b in manifest["branches"]}
    doors = [r["picture"] for r in branches["doors"]["routes"]]
    assert doors == ["door-red-row.jpg", "door-blue-row.jpg"]
    for name in doors:
        with Image.open(built / name) as im:
            assert im.height > im.width, name
    for route in branches["outer"]["routes"]:
        with Image.open(built / route["picture"]) as im:
            assert im.width > im.height, route["picture"]
