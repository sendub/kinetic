"""'Which path to follow first' menus with a scene between storylines
(docs/plan.md Phase 63 item 5; kinetic_extract.follow_first, docs/
extracting.md, "Which path to follow first").

In each storyline's closing chain the arm going on to another storyline
shows a scene before its `jump` (a sound, a picture with a transition,
two blank lines, the sound stopped), the same in every such arm, while
the arm going on to the join is a bare `jump`. Ren'Py plays the scene
once between one storyline and the next, never before the join. The
menu is a pure choice whose routes are the storylines, the scene laid
out once after the last route as its between-only shared span (`between:
true`), every route's `then` naming it, and the join after it: `kinetic
validate --strict` prints nothing, and `kinetic check` with Play all
routes on plays the scene once fewer than there are storylines and the
join once; with it off, through the testing library, the same. Scenes
that differ, and a join arm showing content, are near misses
(test_follow_first_near_misses.py).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract.cli import main as cli_main
from test_follow_first_menus import THREE, TWO
from test_jump_menus import REPO_ROOT, check_folder, detection, ogg, \
    run_kinetic

pytestmark = pytest.mark.browser

# The scene each arm going on to another storyline shows (8 spaces: an
# arm of a chain at the label's level).
SCENE = ('        play sound "audio/chime.ogg"\n'
         '        scene dusk with dissolve\n'
         '        " "\n'
         '        " "\n'
         '        stop sound\n')


def with_scene(script: str, storylines: list[str],
               scene: str = SCENE) -> str:
    """``script`` with ``scene`` before every chain arm's `jump` to one
    of ``storylines`` (the menu's own choices, deeper, keep theirs)."""
    for name in storylines:
        jump = f"\n        jump {name}\n"
        assert jump in script, name
        script = script.replace(jump, "\n" + scene + jump[1:])
    return script


TWO_SCENE = with_scene(TWO, ["hill", "river"])
THREE_SCENE = with_scene(THREE, ["orchard", "mill", "pier"])


def extract(tmp_path: Path, script: str) -> tuple[Path, dict, dict]:
    """The project with the scene's picture and sound, extracted."""
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True)
    (game / "audio").mkdir()
    Image.new("RGB", (32, 18), (40, 60, 80)).save(game / "images" / "bg.png")
    Image.new("RGB", (32, 18), (90, 30, 10)).save(
        game / "images" / "dusk.png")
    ogg(game / "audio" / "chime.ogg", 440)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert cli_main([str(game.parent), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger


def walk_ids(tmp_path: Path, out: Path) -> list[str]:
    """`kinetic check --steps all` (Play all routes on) to the story's
    end: the item id of each step, a choice's step left out."""
    play = tmp_path / "walk"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    return [line.split(":", 1)[1].split()[0]
            for line in proc.stdout.splitlines()
            if line.startswith("  ") and line.strip()[:1].isdigit()
            and "with the choice" not in line]


def scene_shape(manifest: dict) -> tuple[dict, dict]:
    """The pure choice and its one between-only span, checked: laid out
    once, straight after the last route, every route going on to it, the
    join's item straight after it."""
    [menu] = manifest["branches"]
    assert "continuingRoute" not in menu and "continueAt" not in menu
    [span] = menu["shared"]
    assert span["between"] is True and span["result"] == "ending"
    assert "then" not in span
    ids = [i["id"] for i in manifest["items"]]
    last = max(ids.index(r["end"]) for r in menu["routes"])
    assert ids.index(span["start"]) == last + 1
    assert all(r["then"] == span["id"] for r in menu["routes"])
    return menu, span


def test_two_storylines_with_a_scene_between(tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, TWO_SCENE)
    items = manifest["items"]
    assert [i.get("text") for i in items] == [
        "Lead.", "River one.", "River two.", "Hill one.", "Hill two.",
        " ", " ", "Together again."]
    menu, span = scene_shape(manifest)
    assert (span["start"], span["end"]) == (items[5]["id"], items[6]["id"])
    # The scene converted as other content: the picture with its
    # transition and the sound on it, both shipped.
    dusk = items[5]
    assert dusk["type"] == "image"
    assert dusk["transition"] == {"kind": "dissolve", "seconds": 0.5}
    [shot] = dusk["audio"]["sfx"]
    assert shot["channel"] == "sound"
    assert (out / dusk["file"]).is_file()
    track = manifest["audio"]["tracks"][shot["track"]]
    assert (out / track["file"]).is_file()
    assert "audio" not in items[7]
    # Ledger, note and report say so.
    made = {"decision": menu["id"], "source": "game/script.rpy:4",
            "routes": [r["id"] for r in menu["routes"]],
            "chains": ["game/script.rpy:15", "game/script.rpy:27"],
            "join": "joined", "joinItem": items[7]["id"],
            "between": span["id"]}
    assert ledger["followFirst"] == [made]
    assert "followFirstNearMisses" not in ledger
    assert ledger["report"] == []
    note = detection(ledger)[0]["note"]
    assert (f"through a scene between storylines (shared span {span['id']}"
            ", between: true, played while another storyline is unread) or, "
            "once every storyline is read, to label joined") in note
    assert "plays between one storyline and the next, never after the " \
        "last, between: true" in note
    proc = run_kinetic("report", str(out), "--json")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["followFirst"] == [made]
    proc = run_kinetic("report", str(out))
    assert (f"    the scene between storylines: shared span {span['id']}, "
            "played between one storyline and the next, never after the "
            "last\n") in proc.stdout
    check_folder(tmp_path, out, manifest)
    # Play all routes on: each storyline once, the scene between them
    # once, then the join, past the scene.
    ids = [i["id"] for i in items]
    assert walk_ids(tmp_path, out) == [ids[0], ids[1], ids[2], ids[5],
                                       ids[6], ids[3], ids[4], ids[7]]


def test_three_storylines_with_a_scene_between(tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, THREE_SCENE)
    items = manifest["items"]
    assert [i.get("text") for i in items] == [
        "Lead.", "Orchard one.", "Mill one.", "Pier one.", " ", " ",
        "Together again."]
    menu, span = scene_shape(manifest)
    assert [r["label"] for r in menu["routes"]] == [
        "The orchard", "The mill", "The pier"]
    [made] = ledger["followFirst"]
    assert made["between"] == span["id"]
    assert ledger["report"] == []
    check_folder(tmp_path, out, manifest)
    ids = [i["id"] for i in items]
    # The scene twice (between each two storylines), the join once.
    assert walk_ids(tmp_path, out) == [
        ids[0], ids[1], ids[4], ids[5], ids[2], ids[4], ids[5], ids[3],
        ids[6]]


# The testing library with Play all routes off: the second storyline
# first, the scene, the choice again, the other storyline, then the join.
PLAY_ALL_OFF = """\
const [library, folder] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null });
const read = [];
const note = (now) => { if (read.at(-1) !== now.id) read.push(now.id); };
try {
  let now = await game.spaceUntil((c) => (note(c), c.choice !== null));
  await game.pickRoute(2);
  now = await game.spaceUntil((c) => (note(c), c.choice !== null));
  const again = now.choice.rows.map((r) => [r.label, r.seen]);
  await game.pickRoute(1);
  now = await game.spaceUntil(
    (c) => (note(c), c.text === "Together again." || c.choice !== null));
  console.log(JSON.stringify({ again, read, choice: now.choice,
                               errors: game.errors() }));
} finally {
  await game.close();
}
"""


def test_play_all_routes_off_plays_the_scene_once(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node is not on PATH")
    if not (REPO_ROOT / "player" / "node_modules").is_dir():
        pytest.skip("player/node_modules is missing (npm ci in player/)")
    out, manifest, _ledger = extract(tmp_path, TWO_SCENE)
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "off.mjs"
    script.write_text(PLAY_ALL_OFF, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(["node", str(script), str(library), str(play)],
                          capture_output=True, text=True, cwd=tmp_path,
                          env=dict(os.environ), timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    got = json.loads(proc.stdout)
    ids = [i["id"] for i in manifest["items"]]
    assert got == {
        "again": [["The river", False], ["The hill", True]],
        "read": [ids[0], ids[3], ids[4], ids[5], ids[6], ids[1], ids[2],
                 ids[7]],
        "choice": None, "errors": []}
