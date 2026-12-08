"""`kinetic ids match OLD NEW [--map FILE] [--out DIR]` (docs/plan.md
Phase 63 item 2; docs/extracting.md, "Re-converting: stable ids").

NEW takes OLD's ids wherever their content matches, as `kinetic extract
--previous OLD` would give them, with no converter run: the summary
counts them, `--map` writes each NEW id and the id it takes, `--out`
writes a copy of NEW with them applied (the rest hard-linked), OLD's
retired ids stay unused, and both folders are only read.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import kinetic_cli, previous_ids, upgrade_folder
from kinetic_extract.ids import extra_items

from test_jump_menus import run_kinetic
from test_previous_ids import (
    ADDED_START, BELL_LINE, HOME_LINE, add_chapters, by_id, extract, project,
    read, text_of, validate)

REPO_ROOT = Path(__file__).resolve().parents[2]
VERSION = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
ADD_START = ('    a "Welcome to the house."\n',
             f'    a "Welcome to the house."\n    a "{ADDED_START}"\n')
# A chapter added by hand to the shipped folder, at a line after the
# added one.
CHAPTER = {"id": "harbour-night", "label": "Chapter 2: Night on the quay",
           "start": "line-012"}
RENAMED_ROUTE = {"Walk-the-garden-path-2": "garden"}


def snapshot(folder: Path) -> dict[str, Any]:
    """Every file's bytes and every folder under `folder`, by path."""
    out: dict[str, Any] = {}
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        out[rel] = path.read_bytes() if path.is_file() else "dir"
    return out


def rename(folder: Path, names: dict[str, str]) -> None:
    """Rename ids by hand, as an author would: each quoted id replaced in
    the manifest, its script and the language files and their scripts."""
    paths = [folder / "manifest.json", folder / "manifest.js",
             *sorted((folder / "lang").glob("*.js*"))]
    for path in paths:
        text = path.read_text("utf-8")
        for old, new in names.items():
            text = text.replace(f'"{old}"', f'"{new}"')
        path.write_text(text, "utf-8")


def ids_match(capsys, *args: str) -> tuple[int, str, str]:
    """Exit code, stdout and stderr of `kinetic ids match ARGS`."""
    try:
        code = kinetic_cli.main(["ids", "match", *args])
    except SystemExit as stopped:
        code = stopped.code
    got = capsys.readouterr()
    return code, got.out, got.err


@pytest.fixture(scope="module")
def folders(tmp_path_factory: pytest.TempPathFactory
            ) -> tuple[Path, Path, Path]:
    """(the game with a line added, OLD, NEW): OLD the demo converted
    once with a route renamed and a chapter added by hand, NEW the game
    with a line added near the start converted afresh."""
    root = tmp_path_factory.mktemp("ids")
    old = root / "old"
    extract(project(root, "harbour"), old)
    rename(old, RENAMED_ROUTE)
    add_chapters(old, [CHAPTER])
    validate(old)
    (root / "next").mkdir()
    game = project(root / "next", "harbour", [ADD_START])
    new = root / "new"
    extract(game, new)
    return game, old, new


def test_the_ids_match_as_previous_gives_them(folders, tmp_path: Path,
                                              capsys) -> None:
    game, old, new = folders
    before = snapshot(old), snapshot(new)
    out, map_file = tmp_path / "out", tmp_path / "ids.json"
    code, said, err = ids_match(capsys, str(old), str(new), "--out", str(out),
                                "--map", str(map_file))
    assert code == 0, err
    # Both folders were only read.
    assert (snapshot(old), snapshot(new)) == before

    # The same as previous_ids.match on the two manifests ...
    shipped = previous_ids.read_previous(old)
    mine = previous_ids.read_previous(new)
    ids = previous_ids.match(mine.manifest, shipped.manifest,
                             extra_items(mine.manifest, mine.ledger),
                             shipped.retired)
    want = read(new)
    ids.apply_manifest(want)
    assert read(out) == want
    # ... and as `kinetic extract --previous OLD` gives them: the same
    # manifest, script and language files, byte for byte, and the same
    # `previousIds` record.
    via = tmp_path / "via-previous"
    previous_said = extract(game, via, "--previous", str(old))
    names = ["manifest.json", "manifest.js", "lang/de.json", "lang/de.js",
             "lang/zh-Hans.json", "lang/zh-Hans.js"]
    for name in names:
        assert (out / name).read_bytes() == (via / name).read_bytes(), name
    ledger = read(out, "build-ledger.json")
    assert ledger["previousIds"] == read(via, "build-ledger.json")[
        "previousIds"]
    assert set(ledger["items"]) == set(read(via, "build-ledger.json")[
        "items"])
    # The summary is --previous's.
    summary = [line for line in previous_said.splitlines()
               if line.startswith(("previous ids", "  dropped"))]
    assert said.splitlines()[:len(summary)] == summary
    olds = by_id(read(old))
    assert (f"items {len(olds)} matched, 1 new, 0 dropped") in said
    assert "chapters 1 matched, 0 new, 0 dropped" in said
    assert f"{out}: a copy of {new} with OLD's ids, " in said
    assert "storyId" not in said

    # The renamed route, the hand-added chapter and every old item keep
    # OLD's ids; the added line takes one OLD never used.
    got = read(out)
    routes = [r["id"] for b in got["branches"] for r in b["routes"]]
    assert "garden" in routes and "Walk-the-garden-path-2" not in routes
    assert got["chapters"] == [CHAPTER]
    assert text_of(got)["line-012"] == text_of(read(old))["line-012"]
    for item_id, item in olds.items():
        assert previous_ids.item_key(by_id(got)[item_id]) == \
            previous_ids.item_key(item), item_id
    added = [i for i in got["items"] if i["id"] not in olds]
    assert [i["text"] for i in added] == [ADDED_START]
    validate(out)

    # Every other file is hard-linked: the same inode as NEW's.
    media = [p for p in (new / "media").rglob("*") if p.is_file()]
    assert media
    for path in media:
        rel = path.relative_to(new)
        assert (out / rel).stat().st_ino == path.stat().st_ino, rel
    # The rewritten files, and the schema copy, are NEW files.
    for name in [*names, "build-ledger.json", "manifest.schema.json"]:
        assert (out / name).stat().st_ino != (new / name).stat().st_ino, name
    assert sorted(p.relative_to(out).as_posix() for p in out.rglob("*")) \
        == sorted(p.relative_to(new).as_posix() for p in new.rglob("*"))

    # The map: per kind, each NEW id and the id it takes.
    record = json.loads(map_file.read_text("utf-8"))
    assert list(record) == ["old", "new", "items", "decisions", "routes",
                            "spans", "chapters", "carriedChapters"]
    assert (record["old"], record["new"]) == (str(old), str(new))
    news = read(new)
    assert set(record["items"]) == {i["id"] for i in news["items"]}
    assert record["items"] == ids.items
    assert record["decisions"] == ids.decisions
    assert list(record["routes"]) == [b["id"] for b in news["branches"]]
    for branch in news["branches"]:
        assert list(record["routes"][branch["id"]]) == [
            r["id"] for r in branch["routes"]]
        assert list(record["spans"][branch["id"]]) == [
            s["id"] for key in ("shared", "sharedHolding")
            for s in branch.get(key, [])]
    assert "garden" in [final for table in record["routes"].values()
                        for final in table.values()]
    assert record["chapters"] == {}
    assert record["carriedChapters"] == ["harbour-night"]
    # Moved items map to the ids they had.
    moved = {k: v for k, v in record["items"].items() if k != v}
    assert moved
    for mine, final in moved.items():
        assert by_id(news)[mine].get("text") == by_id(got)[final].get("text")


def test_with_no_option_it_prints_the_counts_and_writes_nothing(
        folders, tmp_path: Path, capsys, monkeypatch) -> None:
    _game, old, new = folders
    before = snapshot(old), snapshot(new)
    here = tmp_path / "empty"
    here.mkdir()
    monkeypatch.chdir(here)
    code, said, err = ids_match(capsys, str(old), str(new))
    assert (code, err) == (0, "")
    lines = said.splitlines()
    assert lines[0].startswith(f"previous ids (from {old}): items ")
    assert "1 new, 0 dropped" in lines[0]
    assert (snapshot(old), snapshot(new)) == before
    assert list(here.iterdir()) == []


def test_a_dropped_line_is_listed(folders, tmp_path: Path, capsys) -> None:
    _game, old, _new = folders
    gone = next(k for k, v in text_of(read(old)).items()
                if v == "It almost feels like home.")
    trimmed = tmp_path / "trimmed"
    shutil.copytree(old, trimmed)
    manifest = read(trimmed)
    manifest["items"] = [i for i in manifest["items"] if i["id"] != gone]
    (trimmed / "manifest.json").write_text(json.dumps(manifest), "utf-8")
    code, said, _err = ids_match(capsys, str(old), str(trimmed))
    assert code == 0
    assert f"  dropped item {gone}" in said.splitlines()


def test_olds_retired_ids_are_never_given_out(tmp_path: Path,
                                              capsys) -> None:
    first = tmp_path / "first"
    extract(project(tmp_path, "one"), first)
    gone = next(k for k, v in text_of(read(first)).items()
                if v == "It almost feels like home.")
    # OLD: the line dropped, converted with --previous, so its ledger
    # retires the id.
    old = tmp_path / "old"
    extract(project(tmp_path, "two", [(HOME_LINE, "")]), old,
            "--previous", str(first))
    assert gone in read(old, "build-ledger.json")["previousIds"][
        "retired"]["ids"]
    # NEW: a new line where it was, converted afresh, so it takes the
    # dropped line's id.
    new = tmp_path / "new"
    extract(project(tmp_path, "three", [(HOME_LINE, BELL_LINE)]), new)
    assert text_of(read(new))[gone] == "The harbour bell rings twice."
    out, map_file = tmp_path / "out", tmp_path / "ids.json"
    code, said, err = ids_match(capsys, str(old), str(new), "--out", str(out),
                                "--map", str(map_file))
    assert code == 0, err
    got = read(out)
    assert gone not in by_id(got)
    assert [k for k, v in text_of(got).items()
            if v == "The harbour bell rings twice."] == [f"{gone}-2"]
    assert json.loads(map_file.read_text("utf-8"))["items"][gone] == \
        f"{gone}-2"
    assert set(by_id(got)) == set(by_id(read(old))) | {f"{gone}-2"}
    assert (f"items {len(read(old)['items'])} matched, 1 new, 0 "
            "dropped") in said
    # Converted from folders of other names, the two derive other story
    # ids (OLD keeps the first's): NEW's is kept, and the summary says
    # so.
    assert got["storyId"] == read(new)["storyId"] == "three"
    assert ("note: OLD's storyId one is not NEW's three; readers' "
            "progress is stored under it, and NEW's is kept") in said
    # The retired list goes on in DIR's ledger.
    assert gone in read(out, "build-ledger.json")["previousIds"][
        "retired"]["ids"]
    validate(out)

    # NEW without a ledger: DIR has none either, and says the retired
    # ids are not carried forward.
    bare = tmp_path / "bare"
    shutil.copytree(new, bare)
    (bare / "build-ledger.json").unlink()
    out2 = tmp_path / "out2"
    code, said, err = ids_match(capsys, str(old), str(bare), "--out",
                                str(out2))
    assert code == 0, err
    assert gone not in by_id(read(out2))
    assert not (out2 / "build-ledger.json").exists()
    assert "does not carry OLD's retired ids forward" in said


def test_on_another_volume_every_file_is_copied(folders, tmp_path: Path,
                                                capsys, monkeypatch) -> None:
    _game, old, new = folders
    devices = {new.resolve(): 1}
    monkeypatch.setattr(upgrade_folder, "volume",
                        lambda path: devices.get(Path(path).resolve(), 2))
    out = tmp_path / "out"
    code, said, err = ids_match(capsys, str(old), str(new), "--out", str(out))
    assert code == 0, err
    assert " 0 files (0 bytes) hard-linked and " in said
    for path in (new / "media").rglob("*"):
        if path.is_file():
            copied = out / path.relative_to(new)
            assert copied.read_bytes() == path.read_bytes()
            assert copied.stat().st_ino != path.stat().st_ino


def test_an_empty_out_folder_is_used(folders, tmp_path: Path,
                                     capsys) -> None:
    _game, old, new = folders
    out = tmp_path / "out"
    out.mkdir()
    code, _said, err = ids_match(capsys, str(old), str(new), "--out",
                                 str(out))
    assert code == 0, err
    assert read(out)["storyId"] == read(new)["storyId"]
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".")]


def test_out_and_map_are_refused_where_they_cannot_go(
        folders, tmp_path: Path, capsys) -> None:
    _game, old, new = folders
    before = snapshot(old), snapshot(new)
    full = tmp_path / "full"
    full.mkdir()
    (full / "note.txt").write_text("kept", "utf-8")
    afile = tmp_path / "afile"
    afile.write_text("x", "utf-8")
    refusals = {
        ("--out", str(full)): "is not empty",
        ("--out", str(new)): "is NEW or lies inside it",
        ("--out", str(new / "copy")): "is NEW or lies inside it",
        ("--out", str(old / "media" / "copy")): "is OLD or lies inside it",
        ("--out", str(tmp_path / "no" / "out")): "does not exist",
        ("--out", str(afile)): "is not a folder",
        ("--map", str(new / "ids.json")): "lies inside NEW",
        ("--map", str(old / "ids.json")): "lies inside OLD",
        ("--map", str(tmp_path / "no" / "ids.json")): "does not exist",
    }
    for args, reason in refusals.items():
        code, said, err = ids_match(capsys, str(old), str(new), *args)
        assert code == 2, args
        assert said == "", args
        assert err.startswith("kinetic ids match: ") and reason in err, \
            (args, err)
    assert (snapshot(old), snapshot(new)) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["afile", "full"]
    assert [p.name for p in full.iterdir()] == ["note.txt"]
    code, _said, err = ids_match(capsys, str(new), str(new))
    assert code == 2 and "the same folder" in err


def test_a_folder_that_cannot_be_read_exits_1(folders, tmp_path: Path,
                                              capsys) -> None:
    _game, old, new = folders
    code, said, err = ids_match(capsys, str(tmp_path / "missing"), str(new))
    assert (code, said) == (1, "")
    assert "manifest.json: no such file (OLD names a content folder)" in err
    broken = tmp_path / "broken"
    shutil.copytree(new, broken)
    (broken / "manifest.json").write_text("{", "utf-8")
    code, said, err = ids_match(capsys, str(old), str(broken), "--out",
                                str(tmp_path / "out"))
    assert (code, said) == (1, "")
    assert "manifest.json: cannot read it" in err
    assert not (tmp_path / "out").exists()
    (broken / "manifest.json").write_bytes((new / "manifest.json")
                                           .read_bytes())
    (broken / "lang" / "de.json").write_text("[", "utf-8")
    code, said, err = ids_match(capsys, str(old), str(broken))
    assert (code, said) == (1, "")
    assert "de.json: cannot read it" in err
    (broken / "lang" / "de.json").write_bytes((new / "lang" / "de.json")
                                              .read_bytes())
    (broken / "build-ledger.json").write_text("{", "utf-8")
    code, said, err = ids_match(capsys, str(old), str(broken))
    assert (code, said) == (1, "")
    assert "build-ledger.json: cannot read it" in err


def test_version_help_and_usage_errors() -> None:
    for argv in (["ids", "--version"], ["ids", "match", "--version"]):
        proc = run_kinetic(*argv)
        assert (proc.returncode, proc.stdout) == (0, f"Kinetic {VERSION}\n")
    proc = run_kinetic("ids", "match", "--help")
    assert proc.returncode == 0
    assert proc.stdout.startswith("usage: kinetic ids match ")
    for flag in ("--map FILE", "--out DIR", "OLD", "NEW"):
        assert flag in proc.stdout
    # `kinetic ids` alone prints its help, naming `match`: exit 2.
    proc = run_kinetic("ids")
    assert (proc.returncode, proc.stdout) == (2, "")
    assert proc.stderr.startswith("usage: kinetic ids ")
    assert "match" in proc.stderr
    for argv in (["ids", "match"], ["ids", "match", "a"],
                 ["ids", "match", "a", "b", "--frobnicate"],
                 ["ids", "frobnicate"], ["ids", "match", "a", "b", "--out"]):
        proc = run_kinetic(*argv)
        assert proc.returncode == 2, argv
        assert proc.stdout == "", argv
