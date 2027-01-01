"""Scenes that return early, walked (docs/plan.md Phase 68 item 16g; how
they convert is test_called_scene_endings.py): `kinetic check --steps all`
shows every item, and a reader who leaves each scene by its early `return`
reads on into the next one, where the story ended or asked again.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

import test_called_scene_endings as endings
from helpers import REPO_ROOT
from test_chance_walks import _walk_in_line

pytestmark = pytest.mark.browser

# Play all routes off: the given row of each choice offered, then the
# items shown up to the line asked for.
READ = """\
const [library, folder, picks, last] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null,
                                      trace: true });
try {
  for (const pick of JSON.parse(picks)) {
    await game.spaceUntil((now) => now.choice !== null);
    await game.pickRoute(pick);
  }
  await game.spaceUntil((now) => now.text === last);
  const shown = (await game.trace()).records
    .filter((r) => r.kind === "item").map((r) => r.itemId);
  console.log(JSON.stringify({ shown, errors: game.errors() }));
} finally {
  await game.close();
}
"""

LEAVING = ["The first door.", "No time, sorry.", "The second door.",
           "Bye, then.", "The third door.", "It is late."]


def read_on(tmp_path: Path, script: str, picks: list[int], last: str
            ) -> list[str | None]:
    """The lines a reader who picks those rows is shown, up to ``last``."""
    _walk_in_line(endings.project(tmp_path, script), tmp_path)
    play, read = tmp_path / "play", tmp_path / "read.mjs"
    read.write_text(READ, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(read), str(library), str(play), json.dumps(picks),
         last], capture_output=True, text=True, cwd=tmp_path,
        env=dict(os.environ), timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    got = json.loads(proc.stdout)
    assert got["errors"] == []
    manifest = json.loads((play / "manifest.json").read_text("utf-8"))
    text = {i["id"]: i.get("text") for i in manifest["items"]}
    return [text[i] for i in got["shown"]]


@pytest.mark.parametrize(("script", "picks", "last"), [
    (endings.BY_SCREEN, [1, 1, 1], "Afterwards."),
    (endings.BY_NAME, [1, 1], "Afterwards."),
    (endings.BY_CODE, [1, 1], "The last door."),
], ids=["screen", "computed", "code"])
def test_a_reader_leaving_early_reads_on(
        tmp_path: Path, script: str, picks: list[int], last: str) -> None:
    shown = read_on(tmp_path, script, picks, last)
    start = shown.index(LEAVING[0])
    assert shown[start:] == [*LEAVING, last]


def test_a_reader_leaving_from_inside_a_route_reads_on(tmp_path: Path
                                                       ) -> None:
    """A choice inside another's goes past its scene to the next (docs/
    plan.md Phase 69 item 9b)."""
    shown = read_on(tmp_path, endings.knocking(endings.BY_NAME),
                    [1, 1, 1], "The second door.")
    start = shown.index(LEAVING[0])
    assert shown[start:] == [LEAVING[0], "You knock.", "You run.",
                             "The second door."]


def test_true_endings_are_all_shown(tmp_path: Path) -> None:
    _walk_in_line(endings.project(tmp_path, endings.ENDINGS), tmp_path)
