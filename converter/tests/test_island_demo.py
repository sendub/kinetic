"""fixtures/island_demo, a whole small free-roam game (docs/plan.md Phase
68 item 17; fixtures/island_demo/EXPECTED.md).

The game converts with the hints file beside it, and the manifest is
compared with the golden, `data/island_demo.manifest.json`, whole: the
order of the scenes, the decisions, every picture's bytes. The other tests
say what in it comes from the free-roam reading, so a change of the golden
can be judged: where each line of the script went, how each hub was laid
out, what the game's own code opens, and what the hints file changes. The
walk to the end is test_island_demo_walks.py.

After a change meant to alter the conversion, read the new story
(`kinetic export`), then copy the new manifest.json over the golden.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, NamedTuple

import pytest

import test_free_roam_fixtures as shapes
from helpers import REPO_ROOT
from test_hub_walks import run_kinetic

GAME = REPO_ROOT / "fixtures" / "island_demo"
GOLDEN = Path(__file__).parent / "data" / "island_demo.manifest.json"
SHUT_DOOR = ("The lighthouse door is locked. I try it twice, in case it "
             "was only shy.")


class Converted(NamedTuple):
    out: Path
    manifest: dict[str, Any]
    ledger: dict[str, Any]


def convert(out: Path, *args: str) -> Converted:
    proc = run_kinetic("extract", str(GAME), str(out), *args)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "--hints:" not in proc.stderr, proc.stderr
    return Converted(
        out, json.loads((out / "manifest.json").read_text("utf-8")),
        json.loads((out / "build-ledger.json").read_text("utf-8")))


@pytest.fixture(scope="module")
def hinted(tmp_path_factory: pytest.TempPathFactory) -> Converted:
    return convert(tmp_path_factory.mktemp("island") / "out",
                   "--hints", str(GAME / "hints.json"))


@pytest.fixture(scope="module")
def plain(tmp_path_factory: pytest.TempPathFactory) -> Converted:
    return convert(tmp_path_factory.mktemp("island-plain") / "out")


def lines_of(manifest: dict[str, Any]) -> list[str]:
    return [item["text"] for item in manifest["items"] if "text" in item]


def prompts_of(manifest: dict[str, Any]) -> list[str]:
    return [branch["prompt"] for branch in manifest["branches"]]


def test_conversion_is_the_golden(hinted: Converted) -> None:
    assert hinted.manifest == json.loads(GOLDEN.read_text("utf-8"))


def test_conversion_validates_clean(hinted: Converted) -> None:
    proc = run_kinetic("validate", str(hinted.out), "--strict")
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_every_line_is_placed_or_dropped(
        hinted: Converted, monkeypatch: pytest.MonkeyPatch) -> None:
    """The ledger's coverage is EXPECTED.md's block."""
    monkeypatch.setattr(shapes, "FIXTURES", GAME.parent)
    total, placed, dropped = shapes.expected_coverage("island_demo")
    cov = hinted.ledger["coverage"]
    assert (cov["sayLines"], cov["placed"], cov["unreached"]) == \
        (total, placed, 0)
    numbers = shapes.say_line_numbers("island_demo")
    assert len(numbers) == total
    today = shapes.classes_today(cov, numbers)
    assert {n: c for n, c in today.items() if c != "placed"} == {
        n: f"dropped: {kind}" for kind, at in dropped.items() for n in at}


def test_the_hubs_as_laid_out(hinted: Converted) -> None:
    """The passengers in a round, the map by story day, the pick of who
    climbs as a choice; what the map's run played and passed is in its
    record (`idle` is the visit the hints file keeps)."""
    hubs = {hub["hub"]: hub for hub in hinted.ledger["hubs"]}
    assert {name: hub.get("layout") for name, hub in hubs.items()} == {
        "deck": "rounds", "island": "days", "who_climbs": "choice"}
    run = hubs["island"]["simulation"]
    assert [(step["kind"], step["labels"][-1]) for step in run["steps"]] \
        == [("step", "tobias_1"), ("grind", "post_office"),
            ("idle", "lighthouse"), ("step", "ines_1"),
            ("wait", "time_passes"), ("step", "tobias_2"),
            ("step", "ines_2"), ("step", "ships_store"),
            ("step", "tobias_3")]
    assert sum(g["count"] for g in run["passed"]["grind"]) == 2
    assert run["end"] == "way out"


def test_later_scenes_follow_the_menus(hinted: Converted) -> None:
    follows = [(b["id"].split("-")[1], b["follows"].split("-")[1])
               for b in hinted.manifest["branches"] if "follows" in b]
    assert follows == [("ines_1", "ashore"), ("time_passes", "ashore"),
                       ("tobias_3", "ines_2")]


def test_the_letters_the_code_opens_come_after_the_story(
        hinted: Converted) -> None:
    """Their labels are named only by the Letter objects; the first's
    menu returns in both choices, and each goes on with the second."""
    assert [h["label"] for h in hinted.ledger["walk"]["handedLabels"]] == [
        "ines_writes", "wil_writes"]
    assert lines_of(hinted.manifest)[-1] == \
        "I pin it over the desk, next to the ferry times."
    answer = hinted.manifest["branches"][-1]
    assert {route.get("result") for route in answer["routes"]} == {"continue"}
    joined = next(i for i in hinted.manifest["items"]
                  if i["id"] == answer["continueAt"])
    assert joined["text"].startswith("Weather for Orrin")


def test_what_the_hints_file_changes(hinted: Converted,
                                     plain: Converted) -> None:
    assert SHUT_DOOR in lines_of(hinted.manifest)
    assert [text for text in lines_of(hinted.manifest)
            if text != SHUT_DOOR] == lines_of(plain.manifest)
    changed = [(before, after) for before, after in zip(
        prompts_of(plain.manifest), prompts_of(hinted.manifest),
        strict=True) if before != after]
    assert changed == [
        ("What happens next?", "Who shall I talk to first?"),
        ("A hundred and nine steps. Somebody has to hold the lantern.",
         "Who climbs with me?")]


def test_chains_one_at_a_time_keep_the_map_and_say_so(
        tmp_path: Path) -> None:
    """With the chains hint the way out of the map has to be copied, and
    the copy runs into the screen that picks who climbs: the map is kept
    and the ledger names the hint (docs/plan.md Phase 68 item 17b)."""
    given = json.loads((GAME / "hints.json").read_text("utf-8"))
    del given["decisions"]
    hints = tmp_path / "hints.json"
    hints.write_text(json.dumps({**given, "interleave": {"by": "chain"}}),
                     encoding="utf-8")
    chained = convert(tmp_path / "out", "--hints", str(hints))
    kept = [h for h in chained.ledger["hubs"] if "kept" in h]
    assert [h["hub"] for h in kept] == ["island"]
    assert kept[0]["kept"].startswith("a scene shows screen climbers at ")
    assert chained.ledger["hints"]["keptWorlds"] == [{
        "hub": "island", "source": kept[0]["source"],
        "hints": ["interleave.by"], "reason": kept[0]["kept"]}]
    assert chained.ledger["coverage"]["placed"] == 84


def test_pictures_are_as_drawn(tmp_path: Path) -> None:
    """The committed pictures are what generate_assets.py draws."""
    script = tmp_path / "generate_assets.py"
    script.write_bytes((GAME / "generate_assets.py").read_bytes())
    subprocess.run([sys.executable, str(script)], check=True)
    drawn = {p.name: p.read_bytes()
             for p in (tmp_path / "game" / "images").iterdir()}
    assert drawn == {p.name: p.read_bytes()
                     for p in (GAME / "game" / "images").iterdir()
                     if not p.name.startswith(".")}
