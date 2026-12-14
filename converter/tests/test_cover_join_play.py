"""A covering picture at a join is hidden to each reader's own picture,
played (docs/plan.md Phase 67 item 8b; docs/extracting.md, "A covering
picture keeps what is under it"). The routes meet at the join's label
having left different pictures, the yard and the night; the join shows a
full-screen cover, a sprite over it, then hides the cover with a
dissolve. The converter gives the cover's items `carries: false` and the
`hide`'s line a `text` item with the sprite in `layers` (item 8): in the
player, a reader through each route sees their own route's picture under
the sprite again at that line, not black and not the other route's, on
Chrome and WebKit, and the validator warns about nothing."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image
from test_flip_books import make_game
from test_join_pictures import needs_player
from test_jump_menus import REPO_ROOT, run_kinetic
from test_under_cover import MORE

pytestmark = pytest.mark.browser

SCRIPT = MORE + '''\
label start:
    scene bg yard
    "The yard."
    menu:
        "Stay":
            "Still the yard."
            jump join
        "Night":
            scene bg night
            "Night."
            jump join
label join:
    show f1
    "Covered."
    show eve
    "Eve over the cover."
    hide f1 with dissolve
    "Back."
'''

LINES = ["Covered.", "Eve over the cover.", "Back."]

# The testing library, Play all routes off, on the engine given: each
# route picked in turn, then the picture and layers on screen at each of
# the join's lines, the item trace and any errors.
WALK = """\
const [library, folder, engine, lines] = process.argv.slice(2);
const { openGame } = await import(library);
const out = [];
for (const pick of [1, 2]) {
  const game = await openGame(folder, { playAll: false, log: null, engine,
                                        trace: true });
  try {
    await game.spaceUntil((c) => c.choice !== null);
    await game.pickRoute(pick);
    const seen = [];
    for (const line of JSON.parse(lines)) {
      const got = await game.spaceUntil((c) => c.text === line,
                                        { timeout: 15000 });
      seen.push({ id: got.id, file: got.file, layers: got.layers });
    }
    const shown = (await game.trace()).records
      .filter((r) => r.kind === "item").map((r) => r.itemId);
    out.push({ pick, seen, shown, errors: game.errors() });
  } finally {
    await game.close();
  }
}
console.log(JSON.stringify(out));
"""


def by_text(manifest: dict, text: str) -> dict:
    (item,) = [i for i in manifest["items"] if i.get("text") == text]
    return item


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict]:
    """The project extracted with the CLI and assembled: (the game folder
    to play, its manifest)."""
    tmp = tmp_path_factory.mktemp("cover-join")
    game = make_game(tmp, SCRIPT)
    Image.new("RGB", (64, 36), "black").save(game / "night.png")
    out = tmp / "out"
    proc = run_kinetic("extract", str(tmp / "proj"), str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    play = tmp / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return play, json.loads((play / "manifest.json").read_text("utf-8"))


def test_the_converter_hides_the_cover_to_each_readers_picture(
        built: tuple[Path, dict]) -> None:
    """The shape the walk checks: the cover's items do not carry on, the
    `hide`'s line is a `text` item with the sprite and the dissolve, and
    the validator, run as an author runs it, is silent: no backdrop
    warning on that line after the cover."""
    play, manifest = built
    covered, over = (by_text(manifest, text) for text in LINES[:2])
    assert (covered["type"], covered["carries"]) == ("image", False)
    assert (over["type"], over["carries"]) == ("image", False)
    back = by_text(manifest, "Back.")
    assert back["type"] == "text"
    assert [layer["file"] for layer in back["layers"]] \
        == [layer["file"] for layer in over["layers"]]
    assert back["transition"] == {"kind": "dissolve", "seconds": 0.5}
    proc = run_kinetic("validate", str(play))
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


ENGINES = ["chrome", "webkit"] if sys.platform == "darwin" else ["chrome"]


@pytest.mark.parametrize("engine", ENGINES)
def test_each_reader_sees_their_own_picture_at_the_hide(
        built: tuple[Path, dict], tmp_path: Path, engine: str) -> None:
    needs_player()
    play, manifest = built
    script = tmp_path / "walk.mjs"
    script.write_text(WALK, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play), engine,
         json.dumps(LINES)],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    stay, night = json.loads(proc.stdout)
    assert (stay["errors"], night["errors"]) == ([], [])
    yard_file = by_text(manifest, "The yard.")["file"]
    night_file = by_text(manifest, "Night.")["file"]
    cover = by_text(manifest, "Covered.")
    over = by_text(manifest, "Eve over the cover.")
    back = by_text(manifest, "Back.")
    eve = [layer["file"] for layer in back["layers"]]
    for walk, own, other in ((stay, yard_file, night_file),
                             (night, night_file, yard_file)):
        covered, eve_over, at_hide = walk["seen"]
        # Over the cover, the cover itself, Eve over it on the second line.
        assert covered["id"] == cover["id"]
        assert covered["file"].endswith(cover["file"])
        assert eve_over["id"] == over["id"]
        assert eve_over["file"].endswith(cover["file"])
        assert [Path(f).name for f in eve_over["layers"]] \
            == [Path(f).name for f in eve]
        # At the `hide`'s line: this route's own picture, Eve over it.
        assert at_hide["id"] == back["id"]
        assert at_hide["file"] is not None, walk
        assert at_hide["file"].endswith(own), walk
        assert not at_hide["file"].endswith(other)
        assert [Path(f).name for f in at_hide["layers"]] \
            == [Path(f).name for f in eve]
        assert walk["shown"][-3:] == [cover["id"], over["id"], back["id"]]
