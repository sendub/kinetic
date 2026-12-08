"""Route pictures trimmed to their visible pixels (docs/plan.md Phase 63
item 10; docs/extracting.md, "Choices made on a screen").

A screen's image button pictures are often full-screen canvases,
transparent but for one figure. Each route picture ships cropped to the
box of its pixels with any opacity (alpha > 0), through a `trim` step
leading its ledger steps, so `kinetic media rebuild` makes the same
bytes and the media cache keys on it. A picture with no transparent
margin ships as before, one with no opaque pixel ships as it is
(reported), the same file shown as a story picture ships untrimmed
there, and a language's tl/ replacement of a route picture is trimmed by
the same rule. `kinetic media ship` takes `"trim": true` for the same
crop. Every picture here is generated.
"""

from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path

import numpy
import pytest
from PIL import Image

from kinetic_extract import assets, media_tools
from kinetic_extract.cli import main as cli_main
from kinetic_extract.media_cli import main as media_main
from kinetic_extract.ship import ListError, parse_requests

from test_jump_menus import run_kinetic
from test_screen_choices import dialogue_blocks

CANVAS = (120, 60)
# Picture -> the box of its opaque figure on a transparent canvas.
FIGURES = {"way_left.png": (5, 10, 30, 50),
           "way_middle.png": (50, 20, 70, 40),
           "way_right.png": (90, 5, 118, 55)}
# The middle picture's one nearly transparent pixel (alpha 1) widens its
# box: any opacity counts.
FAINT = (45, 15)
MIDDLE_BOX = (45, 15, 70, 40)

SCRIPT = '''\
image figure = "way_left.png"

screen pick_way():
    imagebutton idle "way_left.png" action Return("left") focus_mask True
    imagebutton idle "way_middle.png" action Return("middle") focus_mask True
    imagebutton idle "way_right.png" action Return("right")
    imagebutton idle "way_full.png" action Return("full")
    imagebutton idle "way_none.png" action Return("none")

label start:
    scene bg
    "A lead line."
    scene figure
    "A figure on its own."
    "Which way now?"
    call screen pick_way
    if _return == "left":
        "You go left."
    elif _return == "middle":
        "You go to the middle."
    elif _return == "right":
        "You go right."
    elif _return == "full":
        "You go everywhere."
    elif _return == "none":
        "You go nowhere."
    "The road goes on."
'''


def canvas(box: tuple[int, int, int, int], colour: tuple[int, int, int]
           ) -> Image.Image:
    """A transparent canvas with one opaque rectangle filling `box`."""
    img = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    img.paste((*colour, 255), box)
    return img


def project(tmp_path: Path, tl: dict[str, Image.Image] | None = None
            ) -> Path:
    """The project of SCRIPT with its generated pictures, and German
    replacements of the pictures named in `tl` (with the lead line
    translated, so German gets a language file)."""
    game = tmp_path / "proj" / "game"
    images = game / "images"
    images.mkdir(parents=True)
    Image.new("RGB", CANVAS, (40, 60, 80)).save(images / "bg.png")
    for (name, box), colour in zip(FIGURES.items(),
                                   [(200, 30, 30), (30, 200, 30),
                                    (30, 30, 200)]):
        img = canvas(box, colour)
        if name == "way_middle.png":
            img.putpixel(FAINT, (255, 255, 255, 1))
        img.save(images / name)
    Image.new("RGB", (40, 20), (200, 200, 30)).save(images / "way_full.png")
    Image.new("RGBA", CANVAS, (0, 0, 0, 0)).save(images / "way_none.png")
    (game / "script.rpy").write_text(SCRIPT, encoding="utf-8")
    if tl:
        german = game / "tl" / "german"
        (german / "images").mkdir(parents=True)
        (german / "script.rpy").write_text(dialogue_blocks(
            SCRIPT, "german", {"A lead line.": "Eine Zeile."}),
            encoding="utf-8")
        for name, img in tl.items():
            img.save(german / "images" / name)
    return game.parent


def extract(proj: Path, out: Path, *args: str) -> tuple[dict, dict, str]:
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main([str(proj), str(out), *args]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return manifest, ledger, buf.getvalue()


def pixels(path: Path) -> numpy.ndarray:
    """A shipped picture's decoded RGBA pixels (JPEG XL through the
    pinned libjxl, anything else through Pillow)."""
    data = path.read_bytes()
    if path.suffix == ".jxl":
        arr = numpy.asarray(media_tools.jxl_decode(data))
        if arr.ndim == 3 and arr.shape[2] == 4:
            return arr
        return numpy.asarray(Image.fromarray(arr).convert("RGBA"))
    with Image.open(BytesIO(data)) as img:
        return numpy.asarray(img.convert("RGBA"))


def source_pixels(proj: Path, rel: str,
                  box: tuple[int, int, int, int] | None = None
                  ) -> numpy.ndarray:
    with Image.open(proj / "game" / rel) as img:
        img = img.convert("RGBA")
        return numpy.asarray(img.crop(box) if box else img)


def pictures(manifest: dict) -> dict[str, str]:
    """Route label -> its shipped picture."""
    (branch,) = manifest["branches"]
    return {r["label"]: r.get("picture") for r in branch["routes"]}


def test_route_pictures_ship_trimmed(tmp_path: Path) -> None:
    proj = project(tmp_path)
    out = tmp_path / "out"
    manifest, ledger, printed = extract(proj, out)
    shown = pictures(manifest)
    assert set(shown) == {"left", "middle", "right", "full", "none"}

    # Each figure's picture is the figure alone: its box of the canvas,
    # pixel for pixel, with a trim step leading its ledger steps.
    for label, box in [("left", FIGURES["way_left.png"]),
                       ("middle", MIDDLE_BOX),
                       ("right", FIGURES["way_right.png"])]:
        shipped = shown[label]
        got = pixels(out / shipped)
        assert got.shape[:2] == (box[3] - box[1], box[2] - box[0])
        assert numpy.array_equal(
            got, source_pixels(proj, f"images/way_{label}.png", box))
        entry = ledger["media"][shipped]
        assert entry["source"]["path"] == f"game/images/way_{label}.png"
        step = entry["steps"][0]
        assert step == {"step": "trim", "box": list(box), "mode": "RGBA",
                        "format": "png", "params": {"optimize": True}}
        assert entry["steps"][1]["step"] in ("jxl", "preserve")
        assert entry["tools"]["Pillow"]

    # No transparent margin: shipped as before, byte for byte.
    full = shown["full"]
    assert (out / full).read_bytes() == \
        (proj / "game/images/way_full.png").read_bytes() \
        or full.endswith(".jxl")
    assert not any(s["step"] == "trim"
                   for s in ledger["media"][full]["steps"])
    assert pixels(out / full).shape[:2] == (20, 40)

    # No opaque pixel: shipped as it is, and reported.
    none = shown["none"]
    assert pixels(out / none).shape[:2] == (CANVAS[1], CANVAS[0])
    assert not any(s["step"] == "trim"
                   for s in ledger["media"][none]["steps"])
    assert {"source": "game/script.rpy:8",
            "statement": "game/images/way_none.png",
            "reason": "screen choice picture is fully transparent: "
                      "shipped untrimmed"} in ledger["report"]

    # The same file shown as a story picture ships untrimmed, its own
    # output.
    (figure,) = [i for i in manifest["items"]
                 if i.get("type") == "image" and i["file"] != shown["left"]
                 and ledger["media"][i["file"]]["source"]["path"]
                 == "game/images/way_left.png"]
    assert pixels(out / figure["file"]).shape[:2] == (CANVAS[1], CANVAS[0])
    assert not any(s["step"] == "trim"
                   for s in ledger["media"][figure["file"]]["steps"])

    assert "route pictures: 3 trimmed to their visible pixels (of 5)" \
        in printed.splitlines()
    proc = run_kinetic("validate", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr

    # rebuild makes every file again, trimmed ones included.
    assert media_main(["rebuild", str(proj), str(out)]) == 0
    redo = tmp_path / "redo"
    assert media_main(["rebuild", str(proj), str(out), "--out",
                       str(redo)]) == 0
    for ref in ledger["media"]:
        assert (redo / ref).read_bytes() == (out / ref).read_bytes(), ref


def test_the_media_cache_keeps_the_trim(tmp_path: Path,
                                        monkeypatch: pytest.MonkeyPatch
                                        ) -> None:
    """A second conversion finds each trim in the media cache: the same
    outputs, with no picture decoded to find its box again."""
    proj = project(tmp_path)
    first, _ledger, _printed = extract(proj, tmp_path / "one")
    calls: list[str] = []
    real = assets.trim_image
    monkeypatch.setattr(assets, "trim_image",
                        lambda data, fmt: calls.append(fmt)
                        or real(data, fmt))
    second, _ledger, _printed = extract(proj, tmp_path / "two")
    assert calls == []
    assert pictures(second) == pictures(first)


def test_a_replacement_of_a_route_picture_is_trimmed(tmp_path: Path
                                                     ) -> None:
    # German replaces the right figure, and the left one, which the
    # story also shows as a picture of its own.
    right_box, left_box = (10, 10, 50, 30), (60, 5, 100, 25)
    proj = project(tmp_path, {
        "way_right.png": canvas(right_box, (250, 250, 250)),
        "way_left.png": canvas(left_box, (10, 10, 10))})
    out = tmp_path / "out"
    manifest, ledger, _printed = extract(proj, out, "--language-map",
                                         "german=de")
    shown = pictures(manifest)
    files = json.loads((out / "lang" / "de.json").read_text("utf-8"))[
        "files"]
    tl = "tl/german/images/"
    for label, box in [("right", right_box), ("left", left_box)]:
        replaced = files[shown[label]]
        assert replaced.startswith("lang/de/media/")
        got = pixels(out / replaced)
        assert got.shape[:2] == (box[3] - box[1], box[2] - box[0])
        assert numpy.array_equal(
            got, source_pixels(proj, f"{tl}way_{label}.png", box))
        assert ledger["media"][replaced]["steps"][0]["step"] == "trim"
    # The story picture's replacement is the whole canvas.
    (figure,) = [i["file"] for i in manifest["items"]
                 if i.get("file") in files and i["file"] != shown["left"]]
    assert pixels(out / files[figure]).shape[:2] == (CANVAS[1], CANVAS[0])
    assert ledger["translations"]["languages"]["de"][
        "pictures_shipped"] == 2
    assert media_main(["rebuild", str(proj), str(out)]) == 0


def test_media_ship_trims_a_requested_picture(tmp_path: Path) -> None:
    proj = project(tmp_path)
    requests = [{"source": {"path": "game/images/way_middle.png"},
                 "kind": "image", "trim": True, "id": "row"},
                {"source": {"path": "game/images/way_middle.png"},
                 "kind": "image", "id": "story"},
                {"source": {"path": "game/images/way_full.png"},
                 "kind": "image", "trim": True}]
    listed = tmp_path / "requests.json"
    listed.write_text(json.dumps(requests), encoding="utf-8")
    out = tmp_path / "media-out"
    with redirect_stdout(StringIO()):
        assert media_main(["ship", str(proj), str(out), "--list",
                           str(listed)]) == 0
    ledger = json.loads((out / "media-ledger.json").read_text("utf-8"))
    row, story, full = [e["result"] for e in ledger["requests"]]
    assert row["trim"] == "trimmed" and row["trimBox"] == list(MIDDLE_BOX)
    assert (row["width"], row["height"]) == (25, 25)
    assert (story["width"], story["height"]) == CANVAS
    assert "trim" not in story and row["file"] != story["file"]
    assert full["trim"] == "no transparent margin"
    assert ledger["requests"][0]["request"]["trim"] is True
    assert media_main(["rebuild", str(proj), str(out)]) == 0


@pytest.mark.parametrize("entry, why", [
    ({"kind": "video", "trim": True}, "trim is for images only"),
    ({"kind": "image", "trim": "yes"}, "trim must be true or false"),
])
def test_a_bad_trim_request_is_refused(entry: dict, why: str) -> None:
    with pytest.raises(ListError, match=why):
        parse_requests([{"source": {"path": "a.png"}, **entry}])
