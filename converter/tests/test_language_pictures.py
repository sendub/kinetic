"""Per-language pictures from a game's tl/ replacements (docs/plan.md
Phase 61 item 6).

Ren'Py's loader opens ``tl/<language>/<path>`` in place of ``<path>``
under game/ (lower case, NFC, loose files and archive members alike).
kinetic-extract ships each replacement of a picture the manifest shows
(an image item's file, an animation frame) into ``lang/<tag>/media/``
and maps the base picture's shipped path to it in the language file's
``files``; a replacement with the base picture's bytes ships nothing;
a replaced video, a sound, a picture nothing shows and any other file
are counted, their paths in the build ledger. ``kinetic media rebuild``
makes each shipped replacement again from its source. All pictures here
are generated.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest

from kinetic_extract import rpa as rpa_mod
from kinetic_extract.cli import main as cli_main
from kinetic_extract.media_cli import main as media_main
from test_renpy_translations import ident
from test_rpa import tiny_png_bytes, write_rpa

REPO_ROOT = Path(__file__).resolve().parents[2]
CLIP = REPO_ROOT / "fixtures" / "renpy_demo" / "game" / "data" / "clip.mp4"

SCRIPT = """\
image sign = "sign.png"
image hall = "rooms/hall.png"
image same = "same.png"
image room = "bg/room.png"
image spin:
    "f1.png"
    pause 0.1
    "f2.png"
    pause 0.1
    repeat

label start:
    scene sign
    "Hello."
    scene hall
    "The hall."
    scene same
    "The same."
    scene room
    "The room."
    scene spin
    "It spins."
    movie "clip.mp4"
    "A film."
    stop movie
"""

LINES = ["Hello.", "The hall.", "The same.", "The room.", "It spins.",
         "A film."]
GERMAN = ["Hallo.", "Die Halle.", "Dasselbe.", "Das Zimmer.", "Es dreht "
          "sich.", "Ein Film."]


def _write(path: Path, data: bytes | str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    rpa_mod.reset_cache()
    monkeypatch.setenv("KINETIC_EXTRACT_CACHE", str(tmp_path / "cache"))
    game = tmp_path / "proj" / "game"
    _write(game / "script.rpy", SCRIPT)
    # sign.png is found under the images/ search prefix.
    _write(game / "images" / "sign.png", tiny_png_bytes((10, 120, 200)))
    _write(game / "rooms" / "hall.png", tiny_png_bytes((90, 90, 30)))
    _write(game / "same.png", tiny_png_bytes((30, 30, 30)))
    _write(game / "f1.png", tiny_png_bytes((200, 200, 0)))
    _write(game / "f2.png", tiny_png_bytes((0, 200, 200)))
    shutil.copyfile(CLIP, game / "clip.mp4")
    blocks = "".join(
        f'translate german {ident("start", json.dumps(line))}:\n'
        f'    "{german}"\n\n' for line, german in zip(LINES, GERMAN))
    _write(game / "tl" / "german" / "script.rpy", blocks)
    tl = game / "tl" / "german"
    # Replacements, each at the path it replaces under game/: one in a
    # name differing in case, one the same as its base.
    _write(tl / "images" / "sign.png", tiny_png_bytes((250, 20, 20)))
    _write(tl / "Rooms" / "HALL.png", tiny_png_bytes((20, 250, 20)))
    _write(tl / "same.png", tiny_png_bytes((30, 30, 30)))
    _write(tl / "f2.png", tiny_png_bytes((20, 20, 250)))
    # Not shipped: a video, a sound, a picture nothing shows, a font.
    shutil.copyfile(CLIP, tl / "clip.mp4")
    _write(tl / "audio" / "hello.ogg", b"OggS not really")
    _write(tl / "unused.png", tiny_png_bytes((1, 2, 3)))
    _write(tl / "fonts" / "face.ttf", b"font")
    # The room comes from an archive, and so does its replacement.
    write_rpa(game / "images.rpa", {
        "bg/room.png": tiny_png_bytes((120, 60, 200)),
        "tl/german/bg/room.png": tiny_png_bytes((240, 160, 0))})
    return game.parent


def extract(project: Path, out: Path) -> str:
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main([str(project), str(out),
                         "--language-map", "german=de"]) == 0
    return buf.getvalue()


def test_replacements_ship_as_the_language_pictures(project: Path,
                                                    tmp_path: Path) -> None:
    out = tmp_path / "out"
    printed = extract(project, out)
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    by_source = {}
    for ref, entry in ledger["media"].items():
        for made in (entry, *entry.get("alsoFrom", [])):
            source = made["source"]
            key = source.get("path") or (
                f"{source['archive']}!{source['member']}")
            by_source[key] = ref
    items = {i["id"].split("-")[0]: i for i in manifest["items"]}
    spin = next(i for i in manifest["items"] if i["type"] == "animation")
    assert de["files"] == {
        items["sign"]["file"]: by_source["game/tl/german/images/sign.png"],
        items["hall"]["file"]: by_source["game/tl/german/Rooms/HALL.png"],
        items["room"]["file"]:
            by_source["game/images.rpa!tl/german/bg/room.png"],
        spin["frames"][1]: by_source["game/tl/german/f2.png"]}
    for replacement in de["files"].values():
        assert replacement.startswith("lang/de/media/")
        assert (out / replacement).is_file()
    assert list(de)[-1] == "files"   # no voice: files ends the file
    assert "game/tl/german/same.png" not in by_source
    record = ledger["translations"]["languages"]["de"]
    assert (record["replacement_files"], record["pictures_shipped"],
            record["pictures_same"]) == (9, 4, 1)
    assert record["not_shipped"] == {
        "videos": ["game/tl/german/clip.mp4"],
        "sounds": ["game/tl/german/audio/hello.ogg"],
        "pictures": ["game/tl/german/unused.png"],
        "others": ["game/tl/german/fonts/face.ttf"]}
    assert ("    replacement files 9: pictures shipped 4, same as the base "
            "picture 1; not shipped: videos 1, sounds 1, pictures the "
            "story does not show 1, other files 1 (paths in "
            "build-ledger.json)") in printed.splitlines()

    # The folder validates, and kinetic report counts the pictures.
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "validate_content.py"),
         str(out)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    from kinetic_extract.report import build_report
    report = build_report(out)
    assert report["pictures"]["de"]["replaced"] == 4
    assert not any(f.startswith("lang/") for f in report["unusedFiles"])

    # rebuild makes each replacement again from its source.
    assert media_main(["rebuild", str(project), str(out)]) == 0
    redo = tmp_path / "redo"
    assert media_main(["rebuild", str(project), str(out), "--out",
                       str(redo)]) == 0
    for replacement in de["files"].values():
        assert (redo / replacement).read_bytes() == \
            (out / replacement).read_bytes()


def test_a_language_without_replacements_gets_no_files(
        project: Path, tmp_path: Path) -> None:
    tl = project / "game" / "tl" / "german"
    for child in list(tl.iterdir()):
        if child.name != "script.rpy":
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    (project / "game" / "images.rpa").unlink()
    write_rpa(project / "game" / "images.rpa",
              {"bg/room.png": tiny_png_bytes((120, 60, 200))})
    out = tmp_path / "out"
    printed = extract(project, out)
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    assert "files" not in de
    assert not (out / "lang" / "de").exists()
    assert "replacement files" not in printed


def test_each_episode_ships_its_own_replacements(project: Path,
                                                 tmp_path: Path) -> None:
    """Two projects: each project's tl/ replaces its own pictures. The
    second's sign is its own picture, replaced by its own; its hall is
    the first's, already replaced by the first's replacement, which
    wins. rebuild finds each source under its project."""
    second = tmp_path / "proj2"
    shutil.copytree(project, second)
    game2 = second / "game"
    _write(game2 / "images" / "sign.png", tiny_png_bytes((60, 60, 60)))
    tl2 = game2 / "tl" / "german"
    _write(tl2 / "images" / "sign.png", tiny_png_bytes((160, 0, 160)))
    _write(tl2 / "Rooms" / "HALL.png", tiny_png_bytes((0, 90, 160)))
    out = tmp_path / "out"
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main([str(project), str(second), str(out),
                         "--language-map", "german=de"]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    signs = [i["file"] for i in manifest["items"]
             if i["id"].startswith(("ep1-sign", "ep2-sign"))]
    assert len(set(signs)) == 2
    second_sign = de["files"][signs[1]]
    source = ledger["media"][second_sign]["source"]
    assert (source["path"], source["project"]) == (
        "game/tl/german/images/sign.png", 2)
    record = ledger["translations"]["languages"]["de"]
    assert record["not_shipped"]["shadowed"] == [
        "ep2:game/tl/german/Rooms/HALL.png"]
    assert ", replaced already by an earlier project 1" in buf.getvalue()
    assert media_main(["rebuild", str(project), str(second), str(out)]) == 0


def test_a_language_with_no_file_ships_no_pictures(project: Path,
                                                    tmp_path: Path) -> None:
    (project / "game" / "tl" / "german" / "script.rpy").unlink()
    out = tmp_path / "out"
    printed = extract(project, out)
    assert not (out / "lang").exists()
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    record = ledger["translations"]["languages"]["de"]
    assert record["pictures_shipped"] == 0
    assert len(record["not_shipped"]["unwritten"]) == 9
    assert ", of a language with no file 9 (paths in build-ledger.json)" \
        in printed
