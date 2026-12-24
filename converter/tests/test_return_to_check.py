"""`kinetic check` passes a folder with routes that go back
(docs/content-format.md, "Branches", `returnTo`; docs/plan.md Phase 63
item 8, Phase 64 items 3 and 5): Play all routes never picks a filler
route going back, so the walk from the opening never shows its items;
check then visits it at its decision (walk.mjs `startVisit`), so every
item is shown and the run exits 0. One with content Play all routes
takes, so the walk itself shows its items and nothing is left to
visit. A decision that opens after a timed pause (`moveOn`) is visited
from the pause's stop, the line before it (Phase 68 item 16f)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.browser

REPO_ROOT = Path(__file__).resolve().parents[2]
BRANCH_EXAMPLE = REPO_ROOT / "tools" / "data" / "branches-example"


def run_kinetic(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "kinetic_extract.kinetic_cli", *args],
        capture_output=True, text=True, cwd=REPO_ROOT, timeout=300)


def doors_folder(tmp_path: Path, filler: bool = True) -> Path:
    """The branch fixture's 11 items with `doors` off item 1: red at 2..4
    ("continue") and green at 5, the continuing route, joining at 6. Red
    opens with the confirmation `sure` off item 2: go at 3, and back at 4
    going back to the doors, marked `filler` unless ``filler`` is
    false."""
    content = tmp_path / "content"
    shutil.copytree(BRANCH_EXAMPLE, content)
    (content / "manifest.js").unlink()
    path = content / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    ids = [item["id"] for item in manifest["items"]]
    manifest["branches"] = [
        {"id": "doors", "after": ids[1], "prompt": "Which door?",
         "routes": [
             {"id": "red", "label": "Red", "start": ids[2], "end": ids[4],
              "result": "continue"},
             {"id": "green", "label": "Green", "start": ids[5],
              "end": ids[5]}],
         "continuingRoute": "green", "continueAt": ids[6]},
        {"id": "sure", "after": ids[2], "prompt": "Open it?",
         "routes": [
             {"id": "go", "label": "Go on", "start": ids[3], "end": ids[3]},
             {"id": "back", "label": "Choose again", "start": ids[4],
              "end": ids[4], "result": "return", "returnTo": "doors",
              **({"filler": True} if filler else {})}]},
    ]
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return content


@pytest.mark.parametrize("filler", [True, False])
def test_check_passes_a_folder_with_a_route_going_back(tmp_path: Path,
                                                       filler: bool) -> None:
    content = doors_folder(tmp_path, filler)
    proc = run_kinetic("validate", str(content), "--strict")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == proc.stderr == ""
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(content), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    assert "never shown" not in proc.stdout
    # Every item is shown: a filler back route's on its visit after the
    # walk, one with content by the walk itself.
    assert "visited 11 of 11 items" in proc.stdout
    if filler:
        assert ("\nvisit 1 of 1: route back of choice sure, going back to "
                "doors (filler), from ") in proc.stdout
        assert "\ngo-back routes: 1 visited after the walk\n" in proc.stdout
    else:
        assert "\nvisit 1 of 1" not in proc.stdout
        assert ("\ngo-back routes: none left to visit after the walk\n"
                in proc.stdout)


def test_check_visits_a_route_whose_choice_follows_a_pause(tmp_path: Path
                                                           ) -> None:
    """Red's confirmation opens after a pause with no line, itself after a
    line: the player asked to open at the pause opens at that line."""
    content = doors_folder(tmp_path)
    path = content / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    items = manifest["items"]
    items.insert(3, {"id": "a-pause", "type": "text", "moveOn": 0.4})
    manifest["branches"][1]["after"] = "a-pause"
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(content), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "visited 12 of 12 items" in proc.stdout
    assert ("going back to doors (filler), from a-pause\n"
            f"  visit 1.0: {items[2]['id']}") in proc.stdout
    assert "\ngo-back routes: 1 visited after the walk\n" in proc.stdout
