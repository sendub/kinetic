"""Routes that go back (docs/content-format.md, "Branches", `returnTo`;
docs/plan.md Phase 63 item 8) in the folder model and the tools:
`resolve_decisions` carries each route's `returnTo` as `returns`, Play
all routes never picks one (`shown_by_play_all`), its items are not
unreached content (`going_back_items`), and `kinetic report`, `routes`
and `export` run on a manifest that has them and say where it goes."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import folder_model, report

REPO_ROOT = Path(__file__).resolve().parents[2]
BOUND_S = 30


def text(item_id: str) -> dict[str, Any]:
    return {"id": item_id, "type": "text", "text": f"Line {item_id}."}


ITEMS = [text(i) for i in "abcdefghijk"]


def route(route_id: str, start: str, end: str, **extra: Any
          ) -> dict[str, Any]:
    return {"id": route_id, "label": route_id.upper(), "start": start,
            "end": end, **extra}


# `doors` off a: red at b..e and blue at f..h ("continue"), green at i
# (continuing, joining at j). Each door opens with a confirmation, a pure
# choice: `red-sure` off b, go at c..d, back at e going back to `doors`;
# `blue-sure` off f, go at g, back at h going back to `doors`.
DOORS: list[Any] = [
    {"id": "doors", "prompt": "Which door?", "after": "a",
     "continuingRoute": "green", "continueAt": "j",
     "routes": [route("red", "b", "e", result="continue"),
                route("blue", "f", "h", result="continue"),
                route("green", "i", "i")]},
    {"id": "red-sure", "prompt": "Open it?", "after": "b",
     "routes": [route("go", "c", "d"),
                route("back", "e", "e", result="return",
                      returnTo="doors")]},
    {"id": "blue-sure", "prompt": "Open it?", "after": "f",
     "routes": [route("go", "g", "g"),
                route("back", "h", "h", result="return",
                      returnTo="doors")]},
]


def doors() -> list[Any]:
    return copy.deepcopy(DOORS)


def decisions_of(branches: list[Any]) -> list[folder_model.Decision]:
    return folder_model.resolve_decisions(ITEMS, branches)


def test_decisions_carry_where_each_route_goes_back() -> None:
    outer, red, blue = decisions_of(doors())
    assert outer.returns == [-1, -1, -1]
    assert red.returns == [-1, outer.index]
    assert blue.returns == [-1, outer.index]
    assert folder_model.goes_back(red, 1)
    assert not folder_model.goes_back(red, 0)


@pytest.mark.parametrize("change", [
    {"result": "ending"}, {"returnTo": "red-sure"}, {"returnTo": "ghost"},
    {"returnTo": 3}])
def test_a_return_to_the_player_ignores_reads_as_absent(
        change: dict[str, Any]) -> None:
    """A `returnTo` on a route without result "return", naming its own
    decision or none, or not an id, reads as absent, as machine.ts
    `resolveReturns` reads it."""
    branches = doors()
    branches[1]["routes"][1].update(change)
    assert decisions_of(branches)[1].returns == [-1, -1]


def test_every_route_going_back_reads_as_none_going_back() -> None:
    branches = doors()
    branches[1]["routes"][0].update(result="return", returnTo="doors")
    assert decisions_of(branches)[1].returns == [-1, -1]


def test_the_items_going_back_are_not_unreached() -> None:
    decisions = decisions_of(doors())
    assert folder_model.going_back_items(decisions) == {4, 7}
    shown = folder_model.shown_by_play_all(ITEMS, decisions)
    assert sorted(shown) == [0, 1, 2, 3, 5, 6, 8, 9, 10]


def write(tmp_path: Path, branches: list[Any]) -> Path:
    folder = tmp_path / "game"
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(
        {"schemaVersion": 1, "title": "Doors", "items": ITEMS,
         "branches": branches}), encoding="utf-8")
    return folder


def run(*argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, *argv], capture_output=True,
                          text=True, timeout=BOUND_S, cwd=REPO_ROOT)


def kinetic(*args: str) -> subprocess.CompletedProcess[str]:
    return run("-m", "kinetic_extract.kinetic_cli", *args)


@pytest.mark.parametrize("args", [
    ["report"], ["report", "--json"], ["routes"], ["routes", "--dot"],
    ["routes", "--json"], ["export"]])
def test_the_tools_run_on_routes_going_back(tmp_path: Path,
                                            args: list[str]) -> None:
    folder = write(tmp_path, doors())
    proc = kinetic(args[0], str(folder), *args[1:])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Traceback" not in proc.stderr


def test_routes_say_where_a_route_goes_back(tmp_path: Path) -> None:
    folder = write(tmp_path, doors())
    outline = kinetic("routes", str(folder)).stdout
    assert outline.count("goes back to the choice doors") == 2
    assert "every item is reached from the opening" in outline
    data = json.loads(kinetic("routes", str(folder), "--json").stdout)
    assert data["unreachable"] == []
    red = data["mainLine"]["line"][1]["routes"][0]
    sure = red["line"][1]
    assert [r["returnTo"] for r in sure["routes"]] == [None, "doors"]
    assert [r["outcome"] for r in sure["routes"]] == ["ends", "returns"]
    dot = kinetic("routes", str(folder), "--dot").stdout
    # Each back route's item goes to the doors' diamond, dashed.
    assert 's4 -> d0 [style=dashed, label="back"];' in dot
    assert 's7 -> d0 [style=dashed, label="back"];' in dot


def test_export_says_where_a_route_goes_back(tmp_path: Path) -> None:
    out = kinetic("export", str(write(tmp_path, doors()))).stdout
    assert "2. BACK (red-sure/back, return: goes back to the choice doors)" \
        in out
    assert "<!-- end of route blue-sure/back (return): goes back to the " \
        "choice doors -->" in out


def test_report_counts_a_route_going_back_apart(tmp_path: Path) -> None:
    """Its items count for its route and are not unreached; Play all
    routes' total and the shortest reading leave it out."""
    folder = write(tmp_path, doors())
    timing = json.loads(kinetic("report", str(folder), "--json").stdout)[
        "timing"]
    assert timing["unreachable"] == []
    assert timing["everything"]["items"] == 9
    sure = next(d for d in timing["decisions"] if d["id"] == "red-sure")
    assert [(r["returnTo"], r["items"]) for r in sure["routes"]] == [
        (None, 2), ("doors", 1)]
    assert "goes back to doors" in kinetic("report", str(folder)).stdout


def test_the_shortest_reading_never_takes_a_route_going_back() -> None:
    """Every choice pure, nothing an ending but the story's last item:
    the doors play red (b, then `red-sure`'s go at c..d), blue (f, g) and
    green (i), then j and k; with a second each, 9 s. The back routes'
    items (e, h) are not read: `red-sure` closes once go has played."""
    branches = doors()
    del branches[0]["continuingRoute"], branches[0]["continueAt"]
    for route in branches[0]["routes"]:
        route["result"] = "return"
    for branch in branches[1:]:
        branch["routes"][0]["result"] = "return"
    decisions = decisions_of(branches)
    assert [d.returns for d in decisions[1:]] == [[-1, 0], [-1, 0]]
    assert report._shortest_ms([1000.0] * len(ITEMS), decisions) == 9000
