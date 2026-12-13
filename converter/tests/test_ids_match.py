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
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import (
    folder_model, kinetic_cli, previous_ids, upgrade_folder)
from kinetic_extract.ids import extra_items

from test_jump_menus import run_kinetic
from test_previous_ids import (
    ADDED_START, BELL_LINE, HOME_LINE, SPACED_BEFORE, SPACED_EDITS, SPACED_NOW,
    add_chapters, by_id, extract, old_spacing, project, read, text_of,
    validate)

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


# --------------------------------------------------------------------------
# A NEW folder that renames every id (docs/plan.md Phase 64 item 7):
# items, decisions, routes and spans match by content and place, never
# by id, so wholesale renames come back as OLD's ids.
# --------------------------------------------------------------------------

_QUOTED_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def every_id(manifest: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(the item, decision and chapter ids, one space; the distinct route
    and span names) of a manifest, in order."""
    space = [i["id"] for i in manifest["items"]]
    space += [b["id"] for b in manifest.get("branches", [])]
    space += [c["id"] for c in manifest.get("chapters", [])]
    names: list[str] = []
    for branch in manifest.get("branches", []):
        for entry in [*branch["routes"],
                      *(s for _k, _n, s in folder_model.span_entries(branch))]:
            if entry["id"] not in names:
                names.append(entry["id"])
    assert len(set(space)) == len(space) and not set(space) & set(names)
    return space, names


def renames(manifest: dict[str, Any], scheme: str) -> dict[str, str]:
    """Each id of the manifest -> another: `fresh` gives every id a name
    of another scheme (as another build's tools would), `rotated` gives
    each id the next one's within its kind (every NEW id one OLD used,
    on another item, decision, route or span)."""
    space, names = every_id(manifest)
    if scheme == "fresh":
        out = {old: f"part1-{k:04d}" for k, old in enumerate(space)}
        out.update({old: f"way-{k}" for k, old in enumerate(names)})
        return out
    out = {old: space[(k + 1) % len(space)] for k, old in enumerate(space)}
    out.update({old: names[(k + 1) % len(names)]
                for k, old in enumerate(names)})
    return out


def rename_all(folder: Path, names: dict[str, str]) -> None:
    """Rename ids wholesale, at once (so a rotation never renames twice):
    every quoted string that is an id, in the manifest, its script, the
    language files and their scripts and the build ledger."""
    paths = [folder / "manifest.json", folder / "manifest.js",
             *sorted((folder / "lang").glob("*.js*")),
             folder / "build-ledger.json"]
    for path in paths:
        text = path.read_text("utf-8")
        text = _QUOTED_RE.sub(
            lambda m: f'"{names.get(m.group(1), m.group(1))}"', text)
        path.write_text(text, "utf-8")


def write_manifest(folder: Path, manifest: dict[str, Any]) -> None:
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", "utf-8")
    (folder / "manifest.js").write_text(
        "window.KINETIC_MANIFEST = "
        + json.dumps(manifest, ensure_ascii=False) + ";\n", "utf-8")


def renamed_copy(old: Path, into: Path, scheme: str) -> dict[str, str]:
    """`into`: a copy of OLD with every id renamed by `scheme`; the
    renames."""
    shutil.copytree(old, into)
    names = renames(read(old), scheme)
    rename_all(into, names)
    return names


@pytest.mark.parametrize("scheme", ["fresh", "rotated"])
def test_every_id_renamed_comes_back_as_olds(folders, tmp_path: Path,
                                             capsys, scheme: str) -> None:
    _game, old, _new = folders
    new = tmp_path / "new"
    names = renamed_copy(old, new, scheme)
    shipped, news = read(old), read(new)
    # Every id differs from the one in its place in OLD: `fresh` ids are
    # none of OLD's, `rotated` ones are all OLD's, on other things.
    for was, mine in zip(every_id(shipped), every_id(news)):
        assert all(a != b for a, b in zip(was, mine))
        if scheme == "fresh":
            assert not set(was) & set(mine)
        else:
            assert set(was) == set(mine)
    out, map_file = tmp_path / "out", tmp_path / "ids.json"
    code, said, err = ids_match(capsys, str(old), str(new), "--out", str(out),
                                "--map", str(map_file))
    assert code == 0, err

    # Everything matched: nothing new, nothing dropped.
    routes = sum(len(b["routes"]) for b in shipped["branches"])
    spans = sum(len(folder_model.span_entries(b))
                for b in shipped["branches"])
    assert said.splitlines()[0] == (
        f"previous ids (from {old}): "
        f"items {len(shipped['items'])} matched, 0 new, 0 dropped; "
        f"decisions {len(shipped['branches'])} matched, 0 new, 0 dropped; "
        f"routes {routes} matched, 0 new, 0 dropped; "
        f"spans {spans} matched, 0 new, 0 dropped; "
        "chapters 1 matched, 0 new, 0 dropped")
    assert "  dropped" not in said

    # DIR is OLD again: its manifest, script and language files.
    assert read(out) == shipped
    assert (out / "manifest.js").read_bytes() == \
        (old / "manifest.js").read_bytes()
    for name in ["lang/de.json", "lang/zh-Hans.json"]:
        assert read(out, name) == read(old, name), name
    ledger = read(out, "build-ledger.json")
    assert set(ledger["items"]) == set(read(old, "build-ledger.json")[
        "items"])
    record = ledger["previousIds"]
    assert record["items"] == {"matched": len(shipped["items"]), "new": 0,
                               "dropped": [], "reworded": 0,
                               "moved": 0}
    assert record["retired"] == {"ids": [], "routes": {}}

    # The map takes each NEW id back to the OLD id it renamed.
    back = {mine: was for was, mine in names.items()}
    got = json.loads(map_file.read_text("utf-8"))
    assert got["items"] == {i["id"]: back[i["id"]] for i in news["items"]}
    assert got["decisions"] == {b["id"]: back[b["id"]]
                                for b in news["branches"]}
    assert got["chapters"] == {c["id"]: back[c["id"]]
                               for c in news["chapters"]}
    assert got["carriedChapters"] == []
    for branch in news["branches"]:
        assert got["routes"][branch["id"]] == {
            r["id"]: back[r["id"]] for r in branch["routes"]}
        assert got["spans"][branch["id"]] == {
            s["id"]: back[s["id"]]
            for _k, _n, s in folder_model.span_entries(branch)}

    # DIR validates as OLD does, with --strict too: no problem, and no
    # warning beyond the demo's own translation gaps, which OLD has too.
    validate(out)
    strict = [run_kinetic("validate", "--strict", "--json", str(folder))
              for folder in (old, out)]
    assert [p.returncode for p in strict] == [3, 3]
    reports = [json.loads(p.stdout) for p in strict]
    assert reports[0]["problems"] == reports[1]["problems"] == []
    assert reports[1] == reports[0]


def plain_lines(manifest: dict[str, Any]) -> list[int]:
    """The places of the text items that no decision or chapter names, so
    editing one leaves the branches as they are."""
    named = set()
    for branch in manifest["branches"]:
        named.update(v for v in json.dumps(branch).split('"'))
    named.update(c["start"] for c in manifest.get("chapters", []))
    return [k for k, item in enumerate(manifest["items"])
            if item["type"] == "text" and item["id"] not in named]


def test_renamed_ids_with_lines_changed(folders, tmp_path: Path,
                                        capsys) -> None:
    _game, old, _new = folders
    new = tmp_path / "new"
    renamed_copy(old, new, "fresh")
    shipped, manifest = read(old), read(new)
    places = plain_lines(manifest)
    # Three lines well apart, each between items that match as they are.
    reword, split, recast = places[2], places[len(places) // 2], places[-3]
    assert reword + 1 < split and split + 1 < recast
    speakers = sorted({i["speaker"] for i in manifest["items"]
                       if i.get("speaker")})
    items = manifest["items"]
    old_ids = [i["id"] for i in shipped["items"]]
    # Reworded in place, the same speaker: one item edited, OLD's id kept.
    items[reword]["text"] = "The kettle sings on the stove."
    # Another speaker and other words: new.
    items[recast]["text"] = "Someone else answers from the stairs."
    items[recast]["speaker"] = next(
        s for s in speakers if s != items[recast].get("speaker"))
    # Rewritten as two lines: an unequal stretch, so both are new.
    added = dict(items[split], id="part1-added",
                 text="Rain taps on the window.")
    items[split]["text"] = "The lamp flickers once."
    items.insert(split + 1, added)
    write_manifest(new, manifest)
    reword_id, split_id, recast_id = (
        items[reword]["id"], items[split]["id"], items[recast + 1]["id"])
    out, map_file = tmp_path / "out", tmp_path / "ids.json"
    code, said, err = ids_match(capsys, str(old), str(new), "--out", str(out),
                                "--map", str(map_file))
    assert code == 0, err
    total = len(shipped["items"])
    dropped = [old_ids[split], old_ids[recast]]
    assert said.splitlines()[0].startswith(
        f"previous ids (from {old}): items {total - 2} matched "
        "(1 reworded in place), 3 new, 2 dropped; decisions "
        f"{len(shipped['branches'])} matched, 0 new, 0 dropped; ")
    assert [line for line in said.splitlines()
            if line.startswith("  dropped")] == [
                f"  dropped item {d}" for d in dropped]

    # The reworded line has OLD's id; the new lines keep NEW's own ids,
    # and OLD's ids for the lines they replaced are retired, not reused.
    got = json.loads(map_file.read_text("utf-8"))["items"]
    assert got[reword_id] == old_ids[reword]
    for mine in (split_id, "part1-added", recast_id):
        assert got[mine] == mine
    finals = by_id(read(out))
    assert finals[old_ids[reword]]["text"] == "The kettle sings on the stove."
    assert not set(dropped) & set(finals)
    record = read(out, "build-ledger.json")["previousIds"]
    assert record["items"] == {"matched": total - 2, "new": 3,
                               "dropped": dropped, "reworded": 1,
                               "moved": 0}
    assert set(dropped) <= set(record["retired"]["ids"])
    validate(out)

    # A later match against DIR never gives a retired id out: a NEW item
    # whose own id is one takes a suffix.
    later = tmp_path / "later"
    shutil.copytree(out, later)
    manifest = read(later)
    kept = old_ids[next(k for k in places if k not in (reword, split, recast))]
    target = next(i for i in manifest["items"] if i["id"] == kept)
    target["text"] = "A cart rattles past the gate."
    target["speaker"] = next(s for s in speakers
                             if s != target.get("speaker"))
    target["id"] = dropped[0]
    write_manifest(later, manifest)
    code, said, err = ids_match(capsys, str(out), str(later), "--map",
                                str(tmp_path / "later.json"))
    assert code == 0, err
    assert json.loads((tmp_path / "later.json").read_text("utf-8"))[
        "items"][dropped[0]] == f"{dropped[0]}-2"
    assert f"  dropped item {kept}" in said.splitlines()


def line(item_id: str, words: str) -> dict[str, Any]:
    return {"id": item_id, "type": "text", "speaker": "Ana", "text": words}


def swapped_parts(second: int = 3) -> tuple[dict[str, Any],
                                           dict[str, Any]]:
    """OLD with three parts in order, NEW with the first two swapped and
    every id renamed: parts assembled in another order. The parts have
    three lines each, the second `second`."""
    parts = {name: [f"{name} line {k}." for k in range(n)]
             for name, n in (("First", 3), ("Second", second),
                             ("Third", 3))}
    old = {"schemaVersion": 1, "items": [
        line(f"{name.lower()}-{k}", words)
        for name in ("First", "Second", "Third")
        for k, words in enumerate(parts[name])]}
    new = {"schemaVersion": 1, "items": [
        line(f"n-{name.lower()}-{k}", words)
        for name in ("Second", "First", "Third")
        for k, words in enumerate(parts[name])]}
    return old, new


def test_a_moved_stretch_keeps_its_ids() -> None:
    # Items match in story order, as a diff lines up two files, so only
    # one of two swapped parts matches in order; the other's items, each
    # unique on both sides, then match out of order (Phase 64 item 7b).
    old, new = swapped_parts()
    ids = previous_ids.match(new, old)
    tally = ids.tallies["items"]
    assert (tally.matched, tally.new, tally.dropped) == (9, 0, [])
    assert ids.moved == 3
    for name in ("first", "second", "third"):
        for k in range(3):
            assert ids.items[f"n-{name}-{k}"] == f"{name}-{k}"
    assert ids.summary_lines(Path("OLD"))[0].startswith(
        "previous ids (from OLD): items 9 matched (3 moved), 0 new, "
        "0 dropped; ")
    assert ids.record(Path("OLD"))["items"] == {
        "matched": 9, "new": 0, "dropped": [], "reworded": 0, "moved": 3}


def test_a_moved_item_whose_words_repeat_stays_new() -> None:
    # "Yes." is said twice in the moved part (the second part, longer,
    # matches in order): which OLD "Yes." is which cannot be told, so
    # both are new and their OLD ids dropped; the part's other lines move.
    old, new = swapped_parts(second=4)
    for items, prefix in ((old["items"], ""), (new["items"], "n-")):
        at = next(k for k, i in enumerate(items)
                  if i["id"] == f"{prefix}first-1")
        items[at:at] = [line(f"{prefix}yes-a", "Yes."),
                        line(f"{prefix}yes-b", "Yes.")]
    ids = previous_ids.match(new, old)
    tally = ids.tallies["items"]
    assert (tally.matched, tally.new, tally.dropped) == (
        10, 2, ["yes-a", "yes-b"])
    assert ids.moved == 3
    assert (ids.items["n-yes-a"], ids.items["n-yes-b"]) == (
        "n-yes-a", "n-yes-b")
    for name, n in (("first", 3), ("second", 4), ("third", 3)):
        for k in range(n):
            assert ids.items[f"n-{name}-{k}"] == f"{name}-{k}"


def scene_with_decision(prefix: str) -> tuple[list[dict[str, Any]],
                                              dict[str, Any]]:
    """A scene that opens with a question, offers two ways, and joins."""
    p = prefix
    items = [line(f"{p}ask", "Which way to the harbour?"),
             line(f"{p}go-left", "Take the cliff path."),
             line(f"{p}left-1", "The wind pulls at the coat."),
             line(f"{p}go-right", "Take the lane."),
             line(f"{p}right-1", "Hedges close in on both sides."),
             line(f"{p}join", "The harbour opens below.")]
    branch = {"id": f"{p}way", "after": f"{p}ask", "prompt": "Which way?",
              "routes": [
                  {"id": f"{p}cliff", "label": "Cliff", "start": f"{p}go-left",
                   "end": f"{p}left-1", "result": "continue"},
                  {"id": f"{p}lane", "label": "Lane", "start": f"{p}go-right",
                   "end": f"{p}right-1"}],
              "continuingRoute": f"{p}lane", "continueAt": f"{p}join"}
    return items, branch


def test_a_moved_decision_keeps_its_ids() -> None:
    # The scene with the decision moves after a part that came after it;
    # NEW renames everything. The decision and its routes match through
    # their moved items.
    tail = [f"Tail line {k}." for k in range(8)]
    scene, branch = scene_with_decision("")
    old = {"schemaVersion": 1,
           "items": scene + [line(f"tail-{k}", w)
                             for k, w in enumerate(tail)],
           "branches": [branch]}
    scene, branch = scene_with_decision("n-")
    new = {"schemaVersion": 1,
           "items": [line(f"n-tail-{k}", w) for k, w in enumerate(tail)]
           + scene,
           "branches": [branch]}
    ids = previous_ids.match(new, old)
    assert ids.moved == len(scene)
    assert all(t.new == 0 and not t.dropped for t in ids.tallies.values())
    ids.apply_manifest(new)
    assert new["branches"] == old["branches"]
    assert [i["id"] for i in new["items"]] == [
        *(f"tail-{k}" for k in range(8)), *(i["id"] for i in old["items"][:6])]


def test_a_folder_with_the_old_spacing_matches(tmp_path: Path,
                                               capsys) -> None:
    """OLD converted before 1.21.0 kept a line's runs of spaces and its
    escaped spaces as written (docs/plan.md Phase 66 item 7); NEW, a line
    added near the start, reads them as Ren'Py does. Every OLD item keeps
    its id, the spaced line as itself, not reworded in place."""
    old = tmp_path / "old"
    extract(project(tmp_path, "harbour", SPACED_EDITS), old)
    old_spacing(old)
    (tmp_path / "next").mkdir()
    new = tmp_path / "new"
    spaced = SPACED_EDITS[0][1]
    added = (spaced, f'{spaced}    a "{ADDED_START}"\n')
    extract(project(tmp_path / "next", "harbour", [*SPACED_EDITS, added]),
            new)
    out = tmp_path / "out"
    code, said, err = ids_match(capsys, str(old), str(new), "--out",
                                str(out))
    assert code == 0, err
    olds = by_id(read(old))
    assert f"items {len(olds)} matched, 1 new, 0 dropped" in said
    assert "reworded" not in said
    line_id = next(k for k, v in text_of(read(old)).items()
                   if v == SPACED_BEFORE)
    assert text_of(read(out))[line_id] == SPACED_NOW
    assert [r["id"] for b in read(out)["branches"] for r in b["routes"]] \
        == [r["id"] for b in read(old)["branches"] for r in b["routes"]]
