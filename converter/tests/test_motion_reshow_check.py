"""A re-shown picture keeps its transform, played (docs/plan.md Phase 65
item 7b): the player, reading on, zooms a push-in on across `show bg room`
with no transform (the same picture and motion, case 1) and across `show
bg hall` (another picture, `motionContinues`), the zoom at each later line
past the one before rather than starting again. The project is
test_sprites'."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
from test_join_pictures import needs_player
from test_jump_menus import REPO_ROOT, run_kinetic
from test_sprites import by_text, extract, project

pytestmark = pytest.mark.browser

# The testing library: the picture's zoom on screen about a second into
# each of the lines given by id, read on to with Space.
ZOOMS = """\
const [library, folder, ids] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null,
                                      engine: "chrome" });
const zoom = () => game.page.evaluate(() => {
  const el = document.getElementById("visual-image");
  const style = el === null ? null : getComputedStyle(el);
  if (style === null || style.transform === "none") return 1;
  const m = new DOMMatrixReadOnly(style.transform);
  return Math.hypot(m.a, m.b);
});
const out = [];
try {
  for (const [k, id] of JSON.parse(ids).entries()) {
    if (k > 0) await game.press("Space");
    await game.waitForItem(id);
    await new Promise((done) => setTimeout(done, 1200));
    out.push({ id: (await game.current()).id, zoom: await zoom() });
  }
  console.log(JSON.stringify({ zooms: out, errors: game.errors() }));
} finally {
  await game.close();
}
"""


def test_a_push_in_goes_on_across_a_reshow_and_an_attribute_change(
        tmp_path: Path) -> None:
    needs_player()
    proj = project(tmp_path, '''\
init python:
    gui.init(200, 100)
transform push:
    zoom 1.0
    linear 10.0 zoom 1.5
label start:
    scene bg room at push
    "One."
    show bg room
    "Two."
    show bg hall
    "Three."
''')
    out = tmp_path / "out"
    manifest, _, _ = extract(proj, out, "--width", "200", "--height", "100")
    shown = by_text(manifest)
    ids = [shown[text]["id"] for text in ("One.", "Two.", "Three.")]
    assert shown["Two."]["motion"] == shown["One."]["motion"]
    assert shown["Three."]["motionContinues"] is True
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "zooms.mjs"
    script.write_text(ZOOMS, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play), json.dumps(ids)],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    got = json.loads(proc.stdout)
    assert got["errors"] == []
    zooms = got["zooms"]
    assert [z["id"] for z in zooms] == ids
    # 0.05 a second from the first line: about 1.06 at One., 1.12 at Two.
    # and 1.18 at Three.; a clock starting again would show about 1.06 at
    # each.
    one, two, three = (z["zoom"] for z in zooms)
    assert 1.02 < one < 1.12, zooms
    assert two > one + 0.03, zooms
    assert three > two + 0.03, zooms
