"""Two transitions in a row play through with no key (docs/plan.md Phase
67 item 4): the player, reading on from the line before them, runs the
dissolve to black and the fade after it as one transition onto the next
line, with no item between, and at a route's end moves on from the black
into the join by itself, as Ren'Py's `with`s wait for their transitions
and not for the reader. The project is test_transitions_in_a_row's."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from test_join_pictures import needs_player
from test_jump_menus import REPO_ROOT, run_kinetic
from test_transitions_in_a_row import (HIDE_TO_DARK, JOIN_FADE, convert,
                                       in_a_row, two_ways)

pytestmark = pytest.mark.browser

# The testing library: one Space on the line before the transitions, then
# the next line reached with no other key; the item trace.
PLAY = """\
const [library, folder, before, after] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null,
                                      engine: "chrome", trace: true });
try {
  await game.waitForItem(before);
  await game.press("Space");
  await game.waitForItem(after, { timeout: 10000 });
  const { records } = await game.trace();
  const items = records.filter((r) => r.kind === "item")
    .map((r) => [r.itemId, r.type, r.arrival]);
  console.log(JSON.stringify({ items, errors: game.errors() }));
} finally {
  await game.close();
}
"""


def test_a_dissolve_to_black_then_a_fade_plays_with_no_key(
        tmp_path: Path) -> None:
    needs_player()
    manifest, _ledger = convert(tmp_path, in_a_row("fade"))
    first, after = (item["id"] for item in manifest["items"])
    assert manifest["items"][1]["transition"] == {
        "kind": "fade", "out": 0.5, "hold": 0.5, "in": 0.5}
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(tmp_path / "out"), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "play.mjs"
    script.write_text(PLAY, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play), first, after],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    got = json.loads(proc.stdout)
    assert got["errors"] == []
    # The opening's arrival, then the one key's step onto the line after
    # the transitions: no black item between to stop on.
    assert [(item_id, kind) for item_id, kind, _arrival in got["items"]] \
        == [(first, "image"), (after, "image")]
    assert got["items"][1][2] == "read"


# A route picked, then one Space on its last line: the join's line reached
# with no other key, the item trace and the seconds from the key.
ROUTE = """\
const [library, folder, before, after] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null,
                                      engine: "chrome", trace: true });
try {
  await game.spaceUntil((c) => c.choice !== null);
  await game.pickRoute(1);
  await game.waitForItem(before);
  const pressed = Date.now();
  await game.press("Space");
  await game.waitForItem(after, { timeout: 10000 });
  const reached = (Date.now() - pressed) / 1000;
  const { records } = await game.trace();
  const items = records.filter((r) => r.kind === "item")
    .map((r) => [r.itemId, r.type, r.arrival]);
  console.log(JSON.stringify({ items, reached, errors: game.errors() }));
} finally {
  await game.close();
}
"""


def test_a_route_ending_on_black_goes_on_into_the_join_with_no_key(
        tmp_path: Path) -> None:
    """The route's dissolve to black and the game's black picture, then
    the join's `scene ... with fade`: one Space on the route's last line
    plays the black, which moves on by itself, and the join's line."""
    needs_player()
    manifest, _ledger = convert(tmp_path, two_ways(HIDE_TO_DARK, JOIN_FADE))
    ids = [item["id"] for item in manifest["items"]]
    line, black, join = ids[1], ids[2], ids[-1]
    assert manifest["items"][2]["moveOn"] == 0.5
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(tmp_path / "out"), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "route.mjs"
    script.write_text(ROUTE, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play), line, join],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    got = json.loads(proc.stdout)
    assert got["errors"] == []
    shown = [item_id for item_id, _kind, _arrival in got["items"]]
    # The key's step onto the black, then the black's own step onto the
    # join's line once its 0.5 s are up: no second key.
    assert shown[-3:] == [line, black, join]
    assert [arrival for *_rest, arrival in got["items"][-2:]] \
        == ["read", "read"]
    assert got["reached"] >= 0.45, got
