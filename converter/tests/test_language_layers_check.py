"""A translated sprite on screen (docs/plan.md Phase 65 item 5): the
player, opened in German, draws the sprite's German copy as the layer,
and in English the base picture; `kinetic check --lang de` walks the
folder to its end with its media check, the copy included. The pictures
are generated, as in test_language_layers.py."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from test_join_pictures import needs_player
from test_jump_menus import REPO_ROOT, run_kinetic
from test_language_layers import cache, convert, translate  # noqa: F401
from test_sprites import figure, project

pytestmark = pytest.mark.browser

# The testing library: the layers on screen at the item ``id``, opened in
# each language given.
LAYERS = """\
const [library, folder, languages, id] = process.argv.slice(2);
const { openGame } = await import(library);
const out = {};
for (const language of JSON.parse(languages)) {
  const game = await openGame(folder, { playAll: false, log: null,
                                        language });
  try {
    const got = await game.spaceUntil((c) => c.id === id);
    out[language] = { layers: got.layers, errors: game.errors() };
  } finally {
    await game.close();
  }
}
console.log(JSON.stringify(out));
"""


def test_the_translated_sprite_is_drawn_in_its_language(
        tmp_path: Path) -> None:
    needs_player()
    proj = project(tmp_path, '''\
label start:
    scene bg room
    show eve happy
    "Eve arrives."
    "Eve stays."
''')
    translate(proj, ["Eve arrives.", "Eve stays."],
              {"eve happy.png": figure((250, 120, 0), (4, 10, 36, 50))})
    out = tmp_path / "out"
    manifest, de, _ledger, _printed = convert(proj, out)
    item = next(i for i in manifest["items"]
                if i.get("text") == "Eve arrives.")
    layer = item["layers"][0]["file"]
    copy = de["files"][layer]
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all", "--lang", "de")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    script = tmp_path / "layers.mjs"
    script.write_text(LAYERS, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play),
         json.dumps(["de", "en"]), item["id"]],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    shown = json.loads(proc.stdout)
    assert shown["de"]["errors"] == shown["en"]["errors"] == []
    assert [src.endswith(copy)
            for src in shown["de"]["layers"]] == [True]
    assert [src.endswith(layer)
            for src in shown["en"]["layers"]] == [True]
