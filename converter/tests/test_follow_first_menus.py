"""'Which path to follow first' menus become pure choices (docs/plan.md
Phase 61 item 10; kinetic_extract.follow_first).

A menu picks which storyline comes first; each storyline ends in an `if`
chain that jumps to another storyline's start or, once every storyline
is read, on to one join. Before, the chains' jumps rejoined content read
elsewhere, so the menu stayed linear or became a tangle of decisions. Now
the menu is a pure choice (no `continuingRoute`) whose routes are the
storylines, the chains gone and the join laid out once after the last
route: each route returns to the choice until every route has played,
then the story goes on at the join.

Each case is a synthetic project extracted end to end: `kinetic
validate --strict` prints nothing, `kinetic routes` counts what the
manifest has and `kinetic check --steps all` (Play all routes on) reads
every storyline once and the join once. One walk with Play all routes
off, through the testing library, picks the second storyline first, gets
the choice again and picks the other, then reaches the join. Near misses
(an arm going elsewhere, a test on other state, a storyline entered from
outside, a nested menu with a choice leaving the storyline, chains
that would loop) stay as the walk reads them, with their reports.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from kinetic_extract import follow_first as ff
from kinetic_extract import routes
from kinetic_extract.flow import FOLLOW_FIRST
from test_jump_menus import (LEAD, REPO_ROOT, detection, extract,
                             run_kinetic, shape, texts)

pytestmark = pytest.mark.browser

# Two storylines picked by a variable each choice sets.
TWO = LEAD + (
    '    menu:\n'
    '        "Which path first?"\n'
    '        "The river":\n'
    '            $ first = "river"\n'
    '            jump river\n'
    '        "The hill":\n'
    '            $ first = "hill"\n'
    '            jump hill\n'
    'label river:\n'
    '    "River one."\n'
    '    "River two."\n'
    '    if first == "river":\n'
    '        jump hill\n'
    '    else:\n'
    '        jump joined\n'
    'label hill:\n'
    '    "Hill one."\n'
    '    "Hill two."\n'
    '    if first == "hill":\n'
    '        jump river\n'
    '    else:\n'
    '        jump joined\n'
    'label joined:\n'
    '    "Together again."\n'
    '    return\n')

# Three storylines whose ends check which have been read, by flags set
# along the way: tests named whole (arms that only jump), an absent
# `else` falling through to a jump, and a test of two flags.
THREE = (
    'default seen_a = False\n'
    'default seen_b = False\n'
    'default seen_c = False\n'
    + LEAD +
    '    menu:\n'
    '        "Where first?"\n'
    '        "The orchard":\n'
    '            jump orchard\n'
    '        "The mill":\n'
    '            jump mill\n'
    '        "The pier":\n'
    '            jump pier\n'
    'label orchard:\n'
    '    $ seen_a = True\n'
    '    "Orchard one."\n'
    '    if not seen_b:\n'
    '        jump mill\n'
    '    elif not seen_c:\n'
    '        jump pier\n'
    '    else:\n'
    '        jump joined\n'
    'label mill:\n'
    '    $ seen_b = True\n'
    '    "Mill one."\n'
    '    if not seen_a:\n'
    '        jump orchard\n'
    '    elif not seen_c:\n'
    '        jump pier\n'
    '    jump joined\n'
    'label pier:\n'
    '    $ seen_c = True\n'
    '    "Pier one."\n'
    '    if seen_a and seen_b:\n'
    '        jump joined\n'
    '    elif not seen_a:\n'
    '        jump orchard\n'
    '    else:\n'
    '        jump mill\n'
    'label joined:\n'
    '    "Together again."\n'
    '    return\n')

NOTE = "a pure choice, a 'which path to follow first' menu"
READER = "read every route in the reader's order"


def walk(tmp_path: Path, out: Path, manifest: dict) -> list[str]:
    """Validate --strict silently, count as `kinetic routes` does, and
    walk the assembled folder with Play all routes on to the story's end;
    the walk's steps' texts, a choice's step left out."""
    proc = run_kinetic("validate", str(out), "--strict")
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", ""), \
        proc.stdout + proc.stderr
    branches = manifest.get("branches", [])
    proc = run_kinetic("routes", str(out), "--json")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    counts = json.loads(proc.stdout)["counts"]
    assert counts == routes.build_model(manifest).counts()
    assert counts["decisions"] == len(branches)
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    steps = [line.split('"', 1)[1].rsplit('"', 1)[0]
             for line in proc.stdout.splitlines()
             if line.startswith("  ") and line.strip()[:1].isdigit()
             and "with the choice" not in line and '"' in line]
    return steps


def pure(manifest: dict) -> dict:
    """The one decision, checked to be a pure choice."""
    menu = manifest["branches"][-1]
    assert "continuingRoute" not in menu and "continueAt" not in menu
    assert "shared" not in menu
    return menu


def test_two_storylines_picked_by_a_variable(tmp_path: Path) -> None:
    out, manifest, ledger = extract(tmp_path, TWO)
    assert texts(manifest) == ["Lead.", "River one.", "River two.",
                               "Hill one.", "Hill two.", "Together again."]
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("The river", "River one.", "River two.", "ending"),
                   ("The hill", "Hill one.", "Hill two.", "ending")],
        "continuing": None, "continueAt": None}]
    pure(manifest)
    notes = detection(ledger)
    assert [n["result"] for n in notes] == ["detected", "skipped",
                                            "skipped"]
    assert NOTE in notes[0]["note"] and READER in notes[0]["note"]
    assert "game/script.rpy:15, game/script.rpy:22" in notes[0]["note"]
    assert "label joined" in notes[0]["note"]
    assert notes[0]["note"].endswith("the story goes on at line-006")
    reason = FOLLOW_FIRST.format(menu="game/script.rpy:4")
    assert [n.get("reason") for n in notes[1:]] == [reason, reason]
    assert ledger["report"] == []
    made = {"decision": "menu-start-4", "source": "game/script.rpy:4",
            "routes": ["The-river-1", "The-hill-2"],
            "chains": ["game/script.rpy:15", "game/script.rpy:22"],
            "join": "joined", "joinItem": "line-006", "between": None}
    assert ledger["followFirst"] == [made]
    proc = run_kinetic("report", str(out), "--json")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["followFirst"] == [made]
    proc = run_kinetic("report", str(out))
    assert "Which path to follow first: 1\n  menu-start-4 at " \
        "game/script.rpy:4: a pure choice of 2 storylines, read every " \
        "route in the reader's order, then the join at line-006 (label " \
        "joined)" in proc.stdout
    assert "followFirstNearMisses" not in ledger
    assert walk(tmp_path, out, manifest) == [
        "Lead.", "River one.", "River two.", "Hill one.",
        "Hill two.", "Together again."]


@pytest.mark.parametrize("resets", [False, True])
def test_three_storylines_by_read_flags(tmp_path: Path,
                                        resets: bool) -> None:
    """The flags start as their `default`s, or as label flow sets them
    before the menu (flow.Resets proves the one value there)."""
    script = THREE
    if resets:
        script = script.replace(
            'default seen_a = False\ndefault seen_b = False\n'
            'default seen_c = False\n', '').replace(
            '    "Lead."\n', '    "Lead."\n    $ seen_a = False\n'
            '    $ seen_b = False\n    $ seen_c = False\n', 1)
    out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Orchard one.", "Mill one.",
                               "Pier one.", "Together again."]
    menu = pure(manifest)
    assert [(r["label"], r.get("result")) for r in menu["routes"]] == [
        ("The orchard", "ending"), ("The mill", "ending"),
        ("The pier", "ending")]
    assert NOTE in detection(ledger)[0]["note"]
    # The chains are named whole and only jump, so the parser never made
    # decisions of them: their reports go with them.
    assert ledger["report"] == []
    assert walk(tmp_path, out, manifest) == [
        "Lead.", "Orchard one.", "Mill one.", "Pier one.", "Together again."]


def test_a_nested_menu_inside_a_storyline_stays_nested(
        tmp_path: Path) -> None:
    script = TWO.replace(
        '    "Hill one."\n',
        '    "Hill one."\n'
        '    menu:\n'
        '        "Climb":\n            "You climb."\n'
        '        "Rest":\n            "You rest."\n'
        '    "Hill after."\n')
    out, manifest, ledger = extract(tmp_path, script)
    got = shape(manifest)
    assert got == [
        {"after": "Hill one.",
         "routes": [("Climb", "You climb.", "You climb.", "continue"),
                    ("Rest", "You rest.", "You rest.", "continue")],
         "continuing": "Rest", "continueAt": "Hill after."},
        {"after": "Lead.",
         "routes": [("The river", "River one.", "River two.", "ending"),
                    ("The hill", "Hill one.", "Hill two.", "ending")],
         "continuing": None, "continueAt": None}]
    pure(manifest)
    assert NOTE in detection(ledger)[0]["note"]
    steps = walk(tmp_path, out, manifest)
    assert steps.count("Together again.") == 1
    assert steps.count("River one.") == steps.count("Hill one.") == 1


def _near(kind: str) -> str:
    if kind == "arm":
        # The hill's `else` goes on to a scene of its own first.
        return TWO.replace(
            '        jump river\n    else:\n        jump joined\n',
            '        jump river\n    else:\n        jump aside\n').replace(
            'label joined:', 'label aside:\n    "Aside."\n    jump joined\n'
                             'label joined:')
    if kind == "state":
        # A test on a value the script rolls: not proven.
        return TWO.replace('$ first = "hill"',
                           '$ first = renpy.random.choice(["hill", "x"])')
    if kind == "outside":
        # The hill storyline is also entered before the menu.
        return TWO.replace('    "Lead."\n', '    "Lead."\n'
                           '    if renpy.seen_label("intro"):\n        jump hill\n', 1)
    if kind == "nested-leaves":
        # A nested menu one of whose choices leaves the storyline for the
        # join (a nested menu meeting at the storyline's chain is proven,
        # test_follow_first_nested.py).
        return TWO.replace(
            '    "Hill two."\n',
            '    "Hill two."\n'
            '    menu:\n'
            '        "Climb":\n            "You climb."\n'
            '        "Rest":\n            jump joined\n')
    assert kind == "loop"
    # Played from the river, the hill's chain goes back to the river.
    return TWO.replace('    if first == "hill":\n        jump river\n',
                       '    if first == "river":\n        jump river\n')


@pytest.mark.parametrize("kind,condition", [
    ("arm", ff.ARM_ELSEWHERE), ("state", ff.NOT_LITERAL),
    ("outside", ff.ENTERED), ("nested-leaves", ff.NESTED_MENU_LEAVES),
    ("loop", ff.TWICE)])
def test_a_near_miss_stays_as_the_walk_reads_it(tmp_path: Path, kind: str,
                                                condition: str) -> None:
    """Each looks like the shape but is not proven: no pure choice, and a
    chain (or the menu) read in a row is reported; the near miss names
    the condition it failed (Phase 63 item 4,
    test_follow_first_near_misses.py)."""
    out, manifest, ledger = extract(tmp_path, _near(kind))
    notes = detection(ledger)
    assert not any(NOTE in n.get("note", "") for n in notes)
    assert not any("ends a storyline of the menu" in n.get("reason", "")
                   for n in notes)
    assert [m["condition"] for m in ledger["followFirstNearMisses"]] == [
        condition]
    assert any("rejoins content read at" in r["reason"]
               or "comes round again to" in r["reason"]
               for r in ledger["report"]), ledger["report"]
    # No pure choice, but one whose choices go on into scenes read once.
    assert all("continuingRoute" in b or all("then" in r for r in b["routes"])
               for b in manifest.get("branches", []))
    assert "followFirst" not in ledger
    proc = run_kinetic("validate", str(out), "--strict")
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stdout


# The testing library with Play all routes off: the second storyline
# first, the choice again, then the other, then the join.
PLAY_ALL_OFF = """\
const [library, folder] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null });
const read = [];
const note = (now) => { if (read.at(-1) !== now.text) read.push(now.text); };
try {
  let now = await game.spaceUntil((c) => (note(c), c.choice !== null));
  const first = now.choice.rows.map((r) => r.label);
  await game.pickRoute(2);
  now = await game.spaceUntil((c) => (note(c), c.choice !== null));
  const again = now.choice.rows.map((r) => [r.label, r.seen]);
  await game.pickRoute(1);
  now = await game.spaceUntil(
    (c) => (note(c), c.text === "Together again." || c.choice !== null));
  console.log(JSON.stringify({ first, again, read, choice: now.choice,
                               errors: game.errors() }));
} finally {
  await game.close();
}
"""


def test_play_all_routes_off_picks_the_second_storyline_first(
        tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node is not on PATH")
    if not (REPO_ROOT / "player" / "node_modules").is_dir():
        pytest.skip("player/node_modules is missing (npm ci in player/)")
    out, _manifest, _ledger = extract(tmp_path, TWO)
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
    assert got == {
        "first": ["The river", "The hill"],
        "again": [["The river", False], ["The hill", True]],
        "read": ["Lead.", "Hill one.", "Hill two.", "River one.",
                 "River two.", "Together again."],
        "choice": None, "errors": []}
