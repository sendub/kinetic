"""Translated pictures for layers (docs/plan.md Phase 65 item 5;
docs/extracting.md, "Sprites and layered images" and "Translations").

A sprite's, a `layeredimage` part's or any layer's picture that a
language's ``tl/<language>/`` folder replaces ships as that language's
picture, named in its language file's ``files`` as a scene's picture's
copy is. The player draws the copy in the layer's box, so a layer
picture and its copies are cut to one box holding the visible pixels of
all of them. Every picture here is generated, as in test_sprites.py.
"""

from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from helpers import open_image
from kinetic_extract import rpa as rpa_mod
from test_renpy_translations import ident
from test_sprites import FIGURE, boxes, extract, figure, film_project, \
    project

GERMAN = "german=de"


@pytest.fixture(autouse=True)
def cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rpa_mod.reset_cache()
    monkeypatch.setenv("KINETIC_EXTRACT_CACHE", str(tmp_path / "cache"))


def translate(proj: Path, lines: list[str],
              pictures: dict[str, Image.Image]) -> None:
    """German blocks for each narration line of label `start` and the
    German copies of `pictures` (path under game/images -> picture)."""
    tl = proj / "game" / "tl" / "german"
    tl.mkdir(parents=True, exist_ok=True)
    (tl / "script.rpy").write_text("".join(
        f'translate german {ident("start", json.dumps(line))}:\n'
        f'    "DE {line}"\n\n' for line in lines), encoding="utf-8")
    for rel, img in pictures.items():
        path = tl / "images" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path)


def convert(proj: Path, out: Path) -> tuple[dict, dict, dict, str]:
    """(manifest, German language file, ledger, printed summary)."""
    manifest, ledger, printed = extract(proj, out, "--width", "200",
                                        "--height", "100",
                                        "--language-map", GERMAN)
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    return manifest, de, ledger, printed


def picture(out: Path, path: str) -> Image.Image:
    return open_image(out / path).convert("RGBA")


def item_with(manifest: dict, text: str) -> dict:
    """The item on screen at line `text` with layers: the item itself."""
    return next(i for i in manifest["items"] if i.get("text") == text)


def test_a_translated_opaque_sprite_ships_as_the_languages_picture(
        tmp_path: Path) -> None:
    """An opaque picture smaller than the stage, shown over a scene: its
    copy under tl/german/ replaces it in the German file's ``files``,
    whole, as the picture is."""
    letter = Image.new("RGB", (60, 40), (200, 30, 30))
    proj = project(tmp_path, '''\
label start:
    scene bg room
    "The room."
    show letter
    "A letter."
''', {"letter.png": letter})
    translate(proj, ["The room.", "A letter."],
              {"letter.png": Image.new("RGB", (60, 40), (30, 30, 200))})
    out = tmp_path / "out"
    manifest, de, ledger, printed = convert(proj, out)
    item = item_with(manifest, "A letter.")
    # Centred, standing on the bottom edge, whole: it has no margin.
    assert boxes(item) == [(70, 60, 60, 40)]
    layer = item["layers"][0]["file"]
    assert list(de["files"]) == [layer]
    copy = de["files"][layer]
    assert copy.startswith("lang/de/media/")
    assert ledger["media"][copy]["source"]["path"] == \
        "game/tl/german/images/letter.png"
    shown = picture(out, copy)
    assert shown.size == (60, 40)
    assert shown.getpixel((30, 20)) == (30, 30, 200, 255)
    assert picture(out, layer).getpixel((30, 20)) == (200, 30, 30, 255)
    record = ledger["translations"]["languages"]["de"]
    assert record["pictures_shipped"] == 1
    assert "replacement files 1: pictures shipped 1" in printed


def test_a_translated_part_of_a_layered_image(tmp_path: Path) -> None:
    proj = project(tmp_path, '''\
layeredimage kit:
    always "kit_base"
    group face:
        attribute smile default
label start:
    scene bg room
    show kit
    "Kit smiles."
''', {"kit_base.png": figure((90, 90, 90)),
      "kit_face_smile.png": figure((250, 250, 0), (15, 25, 25, 30))})
    translate(proj, ["Kit smiles."],
              {"kit_face_smile.png": figure((250, 0, 250),
                                            (15, 25, 25, 30))})
    out = tmp_path / "out"
    manifest, de, ledger, _printed = convert(proj, out)
    base, face = item_with(manifest, "Kit smiles.")["layers"]
    assert list(de["files"]) == [face["file"]]
    copy = de["files"][face["file"]]
    assert ledger["media"][copy]["source"]["path"] == \
        "game/tl/german/images/kit_face_smile.png"
    # Same visible pixels: the same box, the layer's own trim.
    assert picture(out, copy).size == picture(out, face["file"]).size \
        == (10, 5)
    assert picture(out, copy).getpixel((5, 2)) == (250, 0, 250, 255)
    assert (face["width"], face["height"]) == (10, 5)


def test_a_translated_layer_on_a_video_item(tmp_path: Path) -> None:
    proj = film_project(tmp_path, '''\
image film = Movie(play="film.mp4")
label start:
    scene film
    show overlay
    "Over the film."
''')
    translate(proj, ["Over the film."],
              {"overlay.png": figure((0, 200, 200), (0, 70, 200, 100),
                                     (200, 100))})
    out = tmp_path / "out"
    manifest, de, _ledger, _printed = convert(proj, out)
    video = manifest["items"][0]
    assert video["type"] == "video"
    layer = video["layers"][0]["file"]
    assert list(de["files"]) == [layer]
    assert picture(out, de["files"][layer]).getpixel((5, 5)) == \
        (0, 200, 200, 255)


def test_a_copy_with_other_visible_pixels_shares_one_box(
        tmp_path: Path) -> None:
    """Eve's German copy reaches past her own figure: both ship cut to
    the box holding both, so the copy draws in her box where Ren'Py
    draws it. Ann's copy is twice her size: cut to her box scaled to
    it. A sprite with no copy keeps its own trim. The summary counts
    the layers' copies, and rebuild makes each again."""
    from kinetic_extract.media_cli import main as media_main
    from kinetic_extract.validate_content import main as validate_main

    wide = (4, 10, 36, 50)
    proj = project(tmp_path, '''\
label start:
    scene bg room
    show eve happy
    "Eve arrives."
    show ann at right
    "Ann joins."
    show eve sad
    "Eve frowns."
''')
    big = Image.new("RGBA", (80, 120), (0, 0, 0, 0))
    big.paste((250, 250, 250, 255), tuple(2 * v for v in FIGURE))
    translate(proj, ["Eve arrives.", "Ann joins.", "Eve frowns."],
              {"eve happy.png": figure((250, 120, 0), wide),
               "ann.png": big})
    out = tmp_path / "out"
    manifest, de, ledger, printed = convert(proj, out)
    eve = item_with(manifest, "Eve arrives.")["layers"][0]
    union = (4, 10, 36, 60)
    # The canvas lies at x 80..120, y 40..100.
    assert (eve["x"], eve["y"], eve["width"], eve["height"]) == \
        (84, 50, 32, 50)
    copy = de["files"][eve["file"]]
    for path in (eve["file"], copy):
        assert ledger["media"][path]["steps"][0]["box"] == list(union)
        assert picture(out, path).size == (32, 50)
    source = proj / "game" / "images"
    tl = proj / "game" / "tl" / "german" / "images"
    with Image.open(source / "eve happy.png") as img:
        assert picture(out, eve["file"]).tobytes() == \
            img.convert("RGBA").crop(union).tobytes()
    with Image.open(tl / "eve happy.png") as img:
        assert picture(out, copy).tobytes() == \
            img.convert("RGBA").crop(union).tobytes()
    ann = item_with(manifest, "Ann joins.")["layers"][1]
    assert (ann["width"], ann["height"]) == (20, 40)
    ann_copy = de["files"][ann["file"]]
    assert ledger["media"][ann_copy]["steps"][0]["box"] == \
        [2 * v for v in FIGURE]
    assert picture(out, ann_copy).size == (40, 80)
    assert picture(out, ann_copy).getpixel((20, 40)) == (250, 250, 250, 255)
    sad = item_with(manifest, "Eve frowns.")["layers"][0]
    assert sad["file"] not in de["files"]
    assert ledger["media"][sad["file"]]["steps"][0]["box"] == list(FIGURE)
    assert len(de["files"]) == 2
    record = ledger["translations"]["languages"]["de"]
    assert record["pictures_shipped"] == 2
    assert "replacement files 2: pictures shipped 2" in printed
    with redirect_stdout(StringIO()):
        assert validate_main([str(out)]) == 0
    with redirect_stdout(StringIO()) as said:
        assert media_main(["rebuild", str(proj), str(out), "--out",
                           str(tmp_path / "rebuilt")]) == 0
    assert f"{len(ledger['media'])} matched, 0 failed" in said.getvalue()
    for path in (copy, ann_copy, eve["file"]):
        assert (tmp_path / "rebuilt" / path).read_bytes() == \
            (out / path).read_bytes()


def test_a_copy_filling_the_canvas_ships_both_whole(tmp_path: Path) -> None:
    """A copy with no transparent margin: Eve's picture ships whole too,
    so her copy fills the same box."""
    proj = project(tmp_path, '''\
label start:
    scene bg room
    show eve happy
    "Eve arrives."
''')
    translate(proj, ["Eve arrives."],
              {"eve happy.png": Image.new("RGB", (40, 60), (9, 9, 9))})
    out = tmp_path / "out"
    manifest, de, ledger, _printed = convert(proj, out)
    eve = item_with(manifest, "Eve arrives.")["layers"][0]
    assert (eve["x"], eve["y"], eve["width"], eve["height"]) == \
        (80, 40, 40, 60)
    assert picture(out, eve["file"]).size == (40, 60)
    assert picture(out, de["files"][eve["file"]]).size == (40, 60)
    assert all(step["step"] != "trim"
               for step in ledger["media"][eve["file"]]["steps"])
