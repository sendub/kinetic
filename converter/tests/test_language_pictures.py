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


# Replacements found by the name the script wrote (docs/plan.md Phase 61
# item 6b). Ren'Py's loader looks a picture's name up under each search
# prefix in turn (``config.search_prefixes``, default ``""``, then the
# ``images/`` directory an image loads with), trying
# ``tl/<language>/<prefix><name>`` before ``<prefix><name>`` and stopping
# at the first file found. So a script naming ``card.png`` that plays
# ``images/card.png`` is replaced by ``tl/<language>/card.png`` first,
# else by ``tl/<language>/images/card.png``; a script naming
# ``images/card.png`` only by the latter.

CARD_LINES = ["A card."]
CARD_GERMAN = ["Eine Karte."]


def card_project(root: Path, show: str, defines: str = "",
                 files: dict[str, bytes] | None = None,
                 archive: dict[str, bytes] | None = None) -> Path:
    """A one-line project showing `show` (a `scene` target) over
    ``images/card.png``, with German `files` under ``game/`` (paths
    relative to it) and an optional ``images.rpa``."""
    rpa_mod.reset_cache()
    game = root / "game"
    _write(game / "script.rpy",
           f"{defines}label start:\n    scene {show}\n    \"A card.\"\n")
    _write(game / "images" / "card.png", tiny_png_bytes((10, 10, 10)))
    _write(game / "tl" / "german" / "script.rpy", "".join(
        f'translate german {ident("start", json.dumps(line))}:\n'
        f'    "{german}"\n\n'
        for line, german in zip(CARD_LINES, CARD_GERMAN)))
    for rel, data in (files or {}).items():
        _write(game / rel, data)
    if archive:
        write_rpa(game / "images.rpa", archive)
    return root


def card_result(project: Path, out: Path) -> tuple[str | None, dict]:
    """(the ledger source of the card's German picture or None, the
    German translations record)."""
    extract(project, out)
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    record = ledger["translations"]["languages"]["de"]
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    card = next(i["file"] for i in manifest["items"]
                if i["type"] == "image")
    replacement = de.get("files", {}).get(card)
    if replacement is None:
        return None, record
    source = ledger["media"][replacement]["source"]
    return (source.get("path")
            or f"{source['archive']}!{source['member']}"), record


RED = tiny_png_bytes((240, 20, 20))
GREEN = tiny_png_bytes((20, 240, 20))
BLUE = tiny_png_bytes((20, 20, 240))


@pytest.fixture
def cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KINETIC_EXTRACT_CACHE", str(tmp_path / "cache"))


def test_a_bare_name_takes_the_replacement_at_that_name(
        tmp_path: Path, cache: None) -> None:
    project = card_project(tmp_path / "proj", "card",
                           'image card = "card.png"\n',
                           {"tl/german/card.png": RED})
    source, record = card_result(project, tmp_path / "out")
    assert source == "game/tl/german/card.png"
    assert record["pictures_shipped"] == 1
    assert "not_shipped" not in record or not record["not_shipped"]


def test_the_name_ren_py_tries_first_wins(tmp_path: Path,
                                          cache: None) -> None:
    files = {"tl/german/card.png": RED, "tl/german/images/card.png": GREEN}
    bare = card_project(tmp_path / "bare", "card",
                        'image card = "card.png"\n', files)
    source, record = card_result(bare, tmp_path / "out1")
    assert source == "game/tl/german/card.png"
    # The other is never reached for that picture: a picture the story
    # does not show.
    assert record["not_shipped"] == {
        "pictures": ["game/tl/german/images/card.png"]}
    # A script naming images/card.png never tries tl/german/card.png.
    full = card_project(tmp_path / "full", "card",
                        'image card = "images/card.png"\n', files)
    source, record = card_result(full, tmp_path / "out2")
    assert source == "game/tl/german/images/card.png"
    assert record["not_shipped"] == {
        "pictures": ["game/tl/german/card.png"]}


def test_an_auto_defined_image_is_looked_up_by_its_path(
        tmp_path: Path, cache: None) -> None:
    """Ren'Py defines `card` from images/card.png as that path, so only
    tl/<language>/images/card.png replaces it."""
    files = {"tl/german/card.png": RED, "tl/german/images/card.png": GREEN}
    both = card_project(tmp_path / "both", "card", "", files)
    source, _record = card_result(both, tmp_path / "out1")
    assert source == "game/tl/german/images/card.png"
    bare_only = card_project(tmp_path / "bare", "card", "",
                             {"tl/german/card.png": RED})
    source, record = card_result(bare_only, tmp_path / "out2")
    assert source is None
    assert record["not_shipped"] == {"pictures": ["game/tl/german/card.png"]}


def test_an_archived_replacement_at_the_bare_name(tmp_path: Path,
                                                  cache: None) -> None:
    project = card_project(
        tmp_path / "proj", "card", 'image card = "card.png"\n',
        archive={"tl/german/card.png": BLUE,
                 "tl/german/images/card.png": GREEN})
    source, record = card_result(project, tmp_path / "out")
    assert source == "game/images.rpa!tl/german/card.png"
    assert record["not_shipped"] == {
        "pictures": ["game/images.rpa!tl/german/images/card.png"]}


def test_a_frame_named_bare_takes_the_bare_replacement(
        tmp_path: Path, cache: None) -> None:
    project = card_project(
        tmp_path / "proj", "spin",
        'image spin:\n    "card.png"\n    pause 0.1\n    "f2.png"\n'
        '    pause 0.1\n    repeat\n',
        {"images/f2.png": tiny_png_bytes((0, 90, 0)),
         "tl/german/f2.png": RED})
    out = tmp_path / "out"
    extract(project, out)
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    spin = next(i for i in manifest["items"] if i["type"] == "animation")
    replacement = de["files"][spin["frames"][1]]
    assert ledger["media"][replacement]["source"]["path"] == \
        "game/tl/german/f2.png"


def test_a_literal_search_prefixes_is_honoured(tmp_path: Path,
                                               cache: None) -> None:
    """`config.search_prefixes = ["", "art/"]`: `art/` is tried before
    the images/ directory, so tl/<language>/art/card.png wins over
    tl/<language>/images/card.png for a script naming card.png."""
    files = {"tl/german/art/card.png": BLUE,
             "tl/german/images/card.png": GREEN}
    for n, setting in enumerate((
            'define config.search_prefixes = [ "", "art/" ]\n',
            'init python:\n    config.search_prefixes = ["", \'art/\']\n')):
        project = card_project(tmp_path / f"p{n}", "card",
                               setting + 'image card = "card.png"\n', files)
        source, _record = card_result(project, tmp_path / f"out{n}")
        assert source == "game/tl/german/art/card.png", setting


def test_search_prefixes_it_cannot_read_are_reported(tmp_path: Path,
                                                     cache: None) -> None:
    files = {"tl/german/art/card.png": BLUE,
             "tl/german/images/card.png": GREEN}
    project = card_project(
        tmp_path / "proj", "card",
        'init python:\n    config.search_prefixes.append("art/")\n'
        'image card = "card.png"\n', files)
    out = tmp_path / "out"
    source, _record = card_result(project, out)
    # Ren'Py's default is assumed.
    assert source == "game/tl/german/images/card.png"
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    text = json.dumps(ledger)
    assert "config.search_prefixes" in text
    assert "default" in text


def test_replacement_candidates_follow_the_loader() -> None:
    from kinetic_extract.language_pictures import replacement_candidates
    assert replacement_candidates(["card.png"], "images/card.png",
                                  [""]) == ["card.png", "images/card.png"]
    assert replacement_candidates(["images/card.png"], "images/card.png",
                                  [""]) == ["images/card.png"]
    # Found at the first prefix: nothing after it is tried.
    assert replacement_candidates(["card.png"], "Card.PNG", [""]) == \
        ["card.png"]
    # Several names of one picture: each one's paths, in name order.
    assert replacement_candidates(["images/card.png", "card.png"],
                                  "images/card.png", [""]) == \
        ["images/card.png", "card.png"]
    # The older default names images/ as a search prefix too.
    assert replacement_candidates(["card.png"], "images/card.png",
                                  ["", "images/"]) == \
        ["card.png", "images/card.png"]
    assert replacement_candidates(["card.png"], "images/card.png",
                                  ["", "art/"]) == \
        ["card.png", "art/card.png", "images/card.png"]
    # A name that does not lead to the file (no name kept): its own path.
    assert replacement_candidates([], "images/card.png", [""]) == \
        ["images/card.png"]
    assert replacement_candidates(["other.png"], "images/card.png",
                                  [""]) == ["images/card.png"]
