"""Stable ids on re-conversion: `kinetic extract --previous FOLDER`
(docs/plan.md Phase 61 item 15; docs/extracting.md, "Re-converting:
stable ids").

The new folder's items, decisions, routes, spans and chapters that match
the previous folder's take its ids, hand-renamed ones included; only new
ones get new ids, never one the previous folder used. Every reference
follows (branches, language files, the build ledger), the summary counts
matched, new and dropped and lists the dropped ids, and the previous
folder is only read.
"""

from __future__ import annotations

import json
import re
import shutil
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import previous_ids
from kinetic_extract.cli import main as extract_main
from kinetic_extract.previous_ids import align, item_key, match

from test_jump_menus import run_kinetic

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = REPO_ROOT / "fixtures" / "renpy_demo"

ADDED_START = "The harbour lights are out tonight."
ADDED_ROUTE = "A gull calls over the harbour."
ADDED_SPAN = "Honey runs along the floorboards."


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def project(root: Path, name: str, edits: list[tuple[str, str]] = ()
            ) -> Path:
    """A copy of the demo game under `root/name` with each (old, new)
    replacement made once in its script."""
    dest = root / name
    shutil.copytree(FIXTURE, dest)
    script = dest / "game" / "script.rpy"
    text = script.read_text("utf-8")
    for old, new in edits:
        assert old in text, old
        text = text.replace(old, new, 1)
    script.write_text(text, "utf-8")
    return dest


def extract(game: Path, out: Path, *more: str) -> str:
    """Extract `game` into `out` with the extra arguments; the summary."""
    buf = StringIO()
    with redirect_stdout(buf):
        assert extract_main([str(game), str(out), *more]) == 0
    return buf.getvalue()


def read(out: Path, name: str = "manifest.json") -> Any:
    return json.loads((out / name).read_text("utf-8"))


def by_id(manifest: dict) -> dict[str, dict]:
    return {i["id"]: i for i in manifest["items"]}


def text_of(manifest: dict) -> dict[str, Any]:
    return {i["id"]: i.get("text") for i in manifest["items"]}


def structure(manifest: dict) -> list[tuple]:
    """Each decision as ids: its own, after, continuingRoute, follows and
    each route's and span's id, start, end, then and when."""
    out = []
    for b in manifest.get("branches", []):
        out.append((
            b["id"], b["after"], b.get("continuingRoute"),
            b.get("continueAt"), b.get("follows"),
            [(r["id"], r["start"], r["end"], r.get("then"), r.get("when"))
             for r in b["routes"]],
            [(s["id"], s["start"], s["end"], s.get("then"))
             for key in ("shared", "sharedHolding")
             for s in b.get(key, [])]))
    return out


def validate(out: Path) -> None:
    """The folder validates: exit 0 and no problems (the demo's own
    translation warnings go to stderr)."""
    proc = run_kinetic("validate", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""


def rename(folder: Path, names: dict[str, str]) -> None:
    """Rename ids by hand in a folder's manifest, as an agent would: each
    quoted id (a value or a key) replaced."""
    path = folder / "manifest.json"
    text = path.read_text("utf-8")
    for old, new in names.items():
        assert f'"{old}"' in text, old
        text = text.replace(f'"{old}"', f'"{new}"')
    path.write_text(text, "utf-8")


@pytest.fixture(scope="module")
def first(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The demo converted once: the shipped folder."""
    root = tmp_path_factory.mktemp("previous")
    out = root / "shipped"
    extract(project(root, "harbour"), out)
    return out


# --------------------------------------------------------------------------
# Re-converting
# --------------------------------------------------------------------------

def test_an_unchanged_game_comes_out_the_same(first: Path,
                                              tmp_path: Path) -> None:
    out = tmp_path / "again"
    said = extract(project(tmp_path, "harbour"), out, "--previous", str(first))
    for name in ("manifest.json", "manifest.js", "lang/de.json",
                 "lang/zh-Hans.json"):
        assert (out / name).read_bytes() == (first / name).read_bytes(), \
            name
    record = read(out, "build-ledger.json")["previousIds"]
    manifest = read(first)
    assert record["items"] == {"matched": len(manifest["items"]), "new": 0,
                               "dropped": [], "reworded": 0}
    assert record["decisions"]["matched"] == len(manifest["branches"])
    assert record["spans"] == {"matched": 1, "new": 0, "dropped": []}
    assert (f"previous ids (from {first}): items "
            f"{len(manifest['items'])} matched, 0 new, 0 dropped") in said


def test_lines_added_keep_every_other_id(first: Path, tmp_path: Path) -> None:
    edits = [
        ('    a "Welcome to the house."\n',
         f'    a "Welcome to the house."\n    a "{ADDED_START}"\n'),
        ('            g "The gravel sounds louder at night."\n',
         '            g "The gravel sounds louder at night."\n'
         f'            "{ADDED_ROUTE}"\n'),
        ('    d "Well. Now everyone is awake."\n',
         f'    "{ADDED_SPAN}"\n    d "Well. Now everyone is awake."\n'),
    ]
    game = project(tmp_path, "harbour", edits)
    out = tmp_path / "next"
    said = extract(game, out, "--previous", str(first))
    old, new = read(first), read(out)
    old_items, new_items = by_id(old), by_id(new)
    # Every item of the shipped folder is still there under its id.
    for item_id, item in old_items.items():
        assert item_key(new_items[item_id]) == item_key(item), item_id
    added = [i for i in new["items"] if i["id"] not in old_items]
    assert [i["text"] for i in added] == [ADDED_START, ADDED_ROUTE,
                                          ADDED_SPAN]
    old_ids = set(old_items) | {b["id"] for b in old["branches"]}
    assert not {i["id"] for i in added} & old_ids
    # The decisions, routes and spans keep theirs; the route and the
    # span that gained a line now end... where they ended, or on it.
    shape_old, shape_new = structure(old), structure(new)
    assert [s[0] for s in shape_new] == [s[0] for s in shape_old]
    for o, n in zip(shape_old, shape_new):
        assert n[1:5] == o[1:5]
        assert [r[0] for r in n[5]] == [r[0] for r in o[5]]
        assert [r[1] for r in n[5]] == [r[1] for r in o[5]]
        assert [(r[3], r[4]) for r in n[5]] == [(r[3], r[4]) for r in o[5]]
        assert [s[:2] for s in n[6]] == [s[:2] for s in o[6]]
    # Translations stay on their lines. (The demo's German file matches
    # its `extend` line by a made-up identifier that a changed script no
    # longer meets, with or without --previous, so compare those both
    # keep.)
    for tag in ("de", "zh-Hans"):
        before, after = read(first, f"lang/{tag}.json"), read(
            out, f"lang/{tag}.json")
        shared = set(after["items"]) & set(before["items"])
        assert len(shared) >= len(before["items"]) - 1, tag
        assert all(after["items"][k] == before["items"][k]
                   for k in shared), tag
        assert after["decisions"] == before["decisions"], tag
    ledger = read(out, "build-ledger.json")
    assert set(ledger["items"]) == set(new_items)
    assert ledger["previousIds"]["items"] == {
        "matched": len(old_items), "new": 3, "dropped": [], "reworded": 0}
    assert f"items {len(old_items)} matched, 3 new, 0 dropped" in said
    validate(out)

    # Without --previous the same game numbers its items afresh: the
    # shipped ids would name other lines.
    fresh = tmp_path / "fresh"
    extract(game, fresh)
    moved = [k for k, v in text_of(old).items()
             if text_of(read(fresh)).get(k) != v]
    assert len(moved) > 30


def test_hand_renamed_ids_survive(first: Path, tmp_path: Path) -> None:
    shipped = tmp_path / "shipped"
    shutil.copytree(first, shipped)
    names = {"line-003": "fire-low", "menu-start-47": "evening",
             "Walk-the-garden-path-2": "garden",
             "menu-ask_drink-98": "drinks", "Cocoa-2": "cocoa",
             "shared-spilled": "honey", "harbour": "harbour-tales"}
    rename(shipped, names)
    game = project(tmp_path, "harbour", [
        ('    a "Welcome to the house."\n',
         f'    a "Welcome to the house."\n    a "{ADDED_START}"\n')])
    out = tmp_path / "next"
    said = extract(game, out, "--previous", str(shipped))
    new = read(out)
    items = by_id(new)
    assert items["fire-low"]["text"] == "The fire is low, but the room is warm."
    assert new["storyId"] == "harbour-tales"
    assert "story id: harbour-tales (from --previous)" in said
    decisions = {b["id"]: b for b in new["branches"]}
    evening = decisions["evening"]
    assert evening["continuingRoute"] == "garden"
    assert [r["id"] for r in evening["routes"]] == ["Warm-the-room-again-1",
                                                    "garden"]
    follows = next(b for b in new["branches"] if "follows" in b)
    assert follows["follows"] == "drinks"
    assert [r["when"] for r in follows["routes"]] == [["Tea-please-1"],
                                                      ["cocoa"]]
    thens = [r["then"] for b in new["branches"] for r in b["routes"]
             if "then" in r]
    assert thens == ["honey", "honey"]
    spans = [s["id"] for b in new["branches"] for s in b.get("shared", [])]
    assert spans == ["honey"]
    german = read(out, "lang/de.json")
    assert set(german["decisions"]["evening"]["routes"]) == {
        "Warm-the-room-again-1", "garden"}
    assert "cocoa" in german["decisions"]["drinks"]["routes"]
    # The ledger's id fields and notes follow.
    ledger = read(out, "build-ledger.json")
    conditions = {c["decision"]: c for c in ledger["conditions"]}
    assert conditions[follows["id"]]["follows"] == "drinks"
    notes = " ".join(n.get("note", "") for n in ledger["branchDetection"])
    assert "decision evening:" in notes and "garden" in notes
    assert "Walk-the-garden-path-2" not in notes
    assert "menu-start-47" not in notes and "menu-start-48" not in notes
    validate(out)
    # The shipped folder was only read.
    assert (shipped / "manifest.json").read_text("utf-8").count(
        '"fire-low"') == 1
    assert not (shipped / "build-ledger.json").read_text(
        "utf-8").count("previousIds")


def test_dropped_and_reworded_lines(first: Path, tmp_path: Path) -> None:
    game = project(tmp_path, "harbour", [
        ('    g "It almost feels like home."\n', ""),
        ('"The night settles over the house."',
         '"The night settles over the harbour."')])
    out = tmp_path / "next"
    said = extract(game, out, "--previous", str(first))
    old, new = text_of(read(first)), text_of(read(out))
    gone = [k for k, v in old.items() if v == "It almost feels like home."]
    reworded = [k for k, v in old.items()
                if v == "The night settles over the house."]
    assert gone and reworded
    assert gone[0] not in new
    assert new[reworded[0]] == "The night settles over the harbour."
    assert set(new) == set(old) - set(gone)
    # The first menu hung off the dropped line: it is found by its routes.
    assert [b["id"] for b in read(out)["branches"]] == [
        b["id"] for b in read(first)["branches"]]
    record = read(out, "build-ledger.json")["previousIds"]
    assert record["items"]["dropped"] == gone
    assert record["items"]["reworded"] == 1
    assert f"  dropped item {gone[0]}" in said.splitlines()
    assert "(1 reworded in place)" in said
    validate(out)


def test_previous_must_be_another_readable_folder(first: Path,
                                                  tmp_path: Path,
                                                  capsys) -> None:
    game = project(tmp_path, "harbour")
    with pytest.raises(SystemExit) as exc:
        extract_main([str(game), str(first), "--previous", str(first)])
    assert exc.value.code == 2
    assert "--previous names the output folder" in capsys.readouterr().err
    with pytest.raises(SystemExit) as exc:
        extract_main([str(game), str(tmp_path / "out"), "--previous",
                      str(tmp_path / "nowhere")])
    assert exc.value.code == 2
    assert "manifest.json: no such file" in capsys.readouterr().err
    (tmp_path / "bad").mkdir()
    (tmp_path / "bad" / "manifest.json").write_text("{}", "utf-8")
    with pytest.raises(SystemExit):
        extract_main([str(game), str(tmp_path / "out"), "--previous",
                      str(tmp_path / "bad")])
    assert "not a Kinetic manifest" in capsys.readouterr().err


# --------------------------------------------------------------------------
# The matching itself
# --------------------------------------------------------------------------

@pytest.mark.parametrize("a, b, want", [
    ("abcd", "abXcd", [(0, 0), (1, 1), (2, 3), (3, 4)]),
    ("abcd", "acd", [(0, 0), (2, 1), (3, 2)]),
    ("xaxbx", "xaxxbx", [(0, 0), (1, 1), (2, 2), (3, 4), (4, 5)]),
    ("", "ab", []),
    ("ab", "ba", [(1, 0)]),
])
def test_align(a: str, b: str, want: list[tuple[int, int]]) -> None:
    got = align(list(a), list(b))
    assert got == want
    assert all(a[i] == b[j] for i, j in got)


def text(item_id: str, words: str, speaker: str | None = None) -> dict:
    out = {"id": item_id, "type": "text", "text": words}
    if speaker:
        out["speaker"] = speaker
    return out


def nested(prefix: str = "") -> dict:
    """A small manifest: an outer decision with a shared span, a nested
    decision whose route goes on into that span, a decision following
    the outer one through the nested one (a `when` path), and a
    chapter."""
    p = prefix
    items = [text(f"{p}a", "The harbour."), text(f"{p}b", "Go left"),
             text(f"{p}c", "Inside left."), text(f"{p}d", "Go right"),
             text(f"{p}e", "The span."), text(f"{p}f", "After."),
             text(f"{p}g", "Later."), text(f"{p}h", "Took left."),
             text(f"{p}i", "Took right."), text(f"{p}j", "End.")]
    return {
        "schemaVersion": 1, "items": items,
        "chapters": [{"id": f"{p}ch", "label": "One", "start": f"{p}a"}],
        "branches": [
            {"id": f"{p}outer", "after": f"{p}a", "prompt": "Which way?",
             "routes": [
                 {"id": f"{p}left", "label": "Left", "start": f"{p}b",
                  "end": f"{p}c", "result": "continue"},
                 {"id": f"{p}right", "label": "Right", "start": f"{p}d",
                  "end": f"{p}d", "then": f"{p}span"}],
             "shared": [{"id": f"{p}span", "start": f"{p}e",
                         "end": f"{p}e", "result": "continue"}],
             "continuingRoute": f"{p}left", "continueAt": f"{p}f"},
            {"id": f"{p}inner", "after": f"{p}b", "prompt": "Really?",
             "routes": [
                 {"id": f"{p}yes", "label": "Yes", "start": f"{p}c",
                  "end": f"{p}c", "then": f"{p}span"},
                 {"id": f"{p}no", "label": "No", "start": f"{p}c",
                  "end": f"{p}c"}]},
            {"id": f"{p}follow", "after": f"{p}g", "prompt": "So?",
             "follows": f"{p}outer",
             "routes": [
                 {"id": f"{p}took-left", "label": "L", "start": f"{p}h",
                  "end": f"{p}h",
                  "when": [[f"{p}left", f"{p}inner", f"{p}yes"]]},
                 {"id": f"{p}took-right", "label": "R", "start": f"{p}i",
                  "end": f"{p}i"}]},
        ]}


def test_every_reference_takes_the_previous_ids() -> None:
    old, new = nested(), nested("n-")
    ids = match(new, old)
    ids.apply_manifest(new)
    assert new == old
    assert all(t.new == 0 and not t.dropped for t in ids.tallies.values())


def test_a_new_id_is_never_one_the_previous_folder_used() -> None:
    old = nested()
    # The game renumbered (every id now starts "x"), with a line added
    # before the first and a route added to the outer decision whose own
    # ids are ones the previous folder used for other things.
    new = nested("x")
    new["items"].insert(0, text("a", "A new opening."))
    new["items"].insert(5, text("xd2", "Go up"))
    new["branches"][0]["routes"].append(
        {"id": "right", "label": "Up", "start": "xd2", "end": "xd2"})
    ids = match(new, old)
    ids.apply_manifest(new)
    assert [i["id"] for i in new["items"]][:2] == ["a-2", "a"]
    assert new["items"][5]["id"] == "xd2"
    assert new["chapters"][0] == {"id": "ch", "label": "One", "start": "a"}
    routes = [r["id"] for r in new["branches"][0]["routes"]]
    assert routes == ["left", "right", "right-2"]
    assert ids.tallies["items"].new == 2
    assert ids.tallies["routes"].new == 1
    assert ids.tallies["routes"].matched == 6


def test_rewriting_text_is_one_pass() -> None:
    ids = previous_ids.IdMap(items={"line-001": "line-002",
                                    "line-002": "line-001"})
    assert ids.rewrite_text("line-001 then line-002; line-0012") == \
        "line-002 then line-001; line-0012"


def test_decisions_match_by_their_routes_when_after_is_new() -> None:
    old = nested()
    new = nested()
    new["items"].insert(1, text("a2", "A line before the choice."))
    new["branches"][0]["after"] = "a2"
    new["branches"][0]["id"] = "outer-renumbered"
    new["branches"][2]["follows"] = "outer-renumbered"
    ids = match(new, old)
    ids.apply_manifest(new)
    assert [b["id"] for b in new["branches"]] == ["outer", "inner", "follow"]
    assert new["branches"][2]["follows"] == "outer"


def test_language_tables_follow() -> None:
    ids = previous_ids.IdMap(items={"n-a": "a"}, decisions={"n-o": "o"},
                             chapters={"n-c": "c"},
                             routes={"n-o": {"n-r": "r"}})
    data = {"language": "de", "items": {"n-a": {"text": "Der Hafen."}},
            "decisions": {"n-o": {"routes": {"n-r": {"text": "Links"}}}},
            "chapters": {"n-c": {"text": "Eins"}},
            "voice": {"tracks": {}, "items": {"n-a": "rec"}}}
    assert ids.apply_language(data) == {
        "language": "de", "items": {"a": {"text": "Der Hafen."}},
        "decisions": {"o": {"routes": {"r": {"text": "Links"}}}},
        "chapters": {"c": {"text": "Eins"}},
        "voice": {"tracks": {}, "items": {"a": "rec"}}}


def test_ledger_notes_name_the_new_ids() -> None:
    old, new = nested(), nested("n-")
    ids = match(new, old)
    ledger = {
        "items": {"n-a": {"notes": ["audio moved to n-b"]}},
        "report": [{"reason": "kept n-c"}],
        "branchDetection": [{"result": "detected",
                             "note": "decision n-inner: n-yes then n-span"}],
        "conditions": [{"decision": "n-follow", "follows": "n-outer",
                        "followsThrough": ["n-inner"]}],
        "converterWords": [{"kind": "label", "decision": "n-outer",
                            "routes": ["n-left"]},
                           {"kind": "line", "item": "n-g"}],
    }
    ids.apply_ledger(ledger)
    assert ledger == {
        "items": {"a": {"notes": ["audio moved to b"]}},
        "report": [{"reason": "kept c"}],
        "branchDetection": [{"result": "detected",
                             "note": "decision inner: yes then span"}],
        "conditions": [{"decision": "follow", "follows": "outer",
                        "followsThrough": ["inner"]}],
        "converterWords": [{"kind": "label", "decision": "outer",
                            "routes": ["left"]},
                           {"kind": "line", "item": "g"}],
    }


def test_long_ids_keep_their_suffix_within_the_limit() -> None:
    base = "x" * 64
    got = previous_ids.free_id(base, lambda c: c == base)
    assert len(got) == 64 and got.endswith("-2")
    assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", got)
