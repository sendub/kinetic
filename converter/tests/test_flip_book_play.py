"""A flip-book plays through with no key (docs/plan.md Phase 66 item 4):
the player, reading on from the line before it, shows the animation the
converter made of the run and moves on to the line after it by itself
once its frames have played, as Ren'Py's pauses end by themselves. The
project is test_flip_books'."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from test_flip_books import OPENING, convert
from test_join_pictures import needs_player
from test_jump_menus import REPO_ROOT, run_kinetic

pytestmark = pytest.mark.browser

# The testing library: one Space on the line before the run, then the
# line after it reached with no other key; the item trace and the time
# from the key to that line.
PLAY = """\
const [library, folder, before, after] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null,
                                      engine: "chrome", trace: true });
try {
  await game.waitForItem(before);
  const pressed = Date.now();
  await game.press("Space");
  await game.waitForItem(after, { timeout: 10000 });
  const seconds = (Date.now() - pressed) / 1000;
  const { records } = await game.trace();
  const items = records.filter((r) => r.kind === "item")
    .map((r) => [r.itemId, r.type, r.arrival]);
  console.log(JSON.stringify({ items, seconds, errors: game.errors() }));
} finally {
  await game.close();
}
"""


def test_a_flip_book_plays_through_to_the_next_line_with_no_key(
        tmp_path: Path) -> None:
    needs_player()
    manifest, _ledger = convert(tmp_path, OPENING + (
        '    scene f1\n    pause 0.2\n'
        '    scene f2 with dissolve\n    pause 0.1\n'
        '    scene f3\n    pause 0.2\n'
        '    "After."\n'))
    first, book, after = (item["id"] for item in manifest["items"])
    assert manifest["items"][1]["type"] == "animation"
    assert manifest["items"][1]["frameSeconds"] == [0.2, 0.6, 0.2]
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
    # The opening's arrival, then the key's step onto the animation, then
    # the animation's own step onto the line once its frames end.
    assert [(item_id, kind) for item_id, kind, _arrival in got["items"]] \
        == [(first, "image"), (book, "animation"), (after, "text")]
    assert [arrival for *_rest, arrival in got["items"][1:]] \
        == ["read", "read"]
    # Its frames take 1 s: the line comes after them, not at the key.
    assert got["seconds"] >= 0.9, got
