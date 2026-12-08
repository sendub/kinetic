"""Cross-linked menus become decisions (docs/plan.md Phase 61 item 13;
docs/extracting.md, "Cross-linked menus").

Menus whose choices jump into each other's scenes stayed linear (`choice
N rejoins content read at ...`): no shared tail could take a scene that
holds a menu of its own, nor one first read inside another's run. The
converter now lays such a region out as scenes, each laid out once as a
span of the nearest decision enclosing every way into it, in the layout:
a scene holding a menu is a `sharedHolding` span with that menu a
decision inside it, and a scene falling into the next names it in its
own `then`. Two shapes: a cluster of scenes ending in short endings that
jump to one join, and a second menu's choice going to the first menu's
scene.

A nested menu's choice may reach a scene of the enclosing decision
whose menu goes on into that decision's scenes, and a scene of a nested
decision may fall into one of the enclosing decision's (docs/plan.md
Phase 61 item 13b): under Play all routes the end of such a scene walks
out through the route that led in, so every route is read.

Guards: a cluster leading back into itself (a loop) keeps item 9o4's
layout, its looping menu linear and reported, and one whose join shows
no item stays linear, reported as before.

Each case is a synthetic project extracted end to end and checked as
test_jump_menus checks its folders (`kinetic validate --strict` silent,
`kinetic routes` counts, `kinetic check --steps all` to the story's
end); the two shapes are also read path by path with the testing
library, Play all routes off, each path in Ren'Py's order.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from test_jump_menus import (LEAD, REPO_ROOT, check_folder, detection,
                             extract, menu_reports, run_kinetic, shape,
                             texts)

pytestmark = pytest.mark.browser


def menu(*choices: tuple[str, str]) -> str:
    return '    menu:\n' + ''.join(
        f'        "{label}":\n            jump {target}\n'
        for label, target in choices)


def scene(name: str, line: str, *choices: tuple[str, str],
          to: str | None = None) -> str:
    """`label name`, one line, then a menu of ``choices`` or a jump to
    ``to``."""
    return (f'label {name}:\n    "{line}"\n'
            + (menu(*choices) if choices else f'    jump {to}\n'))


AFTER = 'label after:\n    "After."\n    return\n'

# Shape 1: a cluster. Each menu offers going on, turning or stopping;
# the yard (reached by the first menu's Go right and by the hall's
# Climb over, a choice of a menu nested in Go left) holds a menu whose
# choices reach the well and the gate, the well's menu going on to
# scenes the cellar's menu reaches too; everything ends in one of five
# short endings that jump to `after`.
CLUSTER = (
    LEAD
    + menu(("Go left", "hall"), ("Go right", "yard"), ("Stop", "end_a"))
    + scene("hall", "In the hall.", ("Go on", "cellar"),
            ("Climb over", "yard"), ("Stop", "end_a"))
    + scene("cellar", "In the cellar.", ("Go on", "door"),
            ("Turn", "attic"), ("Stop", "end_b"))
    + scene("door", "At the door.", to="end_d")
    + scene("yard", "In the yard.", ("Go back", "well"),
            ("Go on", "gate"), ("Stop", "end_c"))
    + scene("gate", "By the gate.", ("Go on", "lane"), ("Stop", "end_c"))
    + scene("lane", "In the lane.", to="end_e")
    + scene("attic", "In the attic.", to="end_e")
    + scene("well", "At the well.", ("Go on", "door"), ("Turn", "attic"),
            ("Stop", "end_b"))
    + scene("end_a", "Too soon.", to="after")
    + scene("end_b", "Not yet.", to="after")
    + scene("end_c", "Not now.", to="after")
    + scene("end_d", "At last.", to="after")
    + scene("end_e", "Done.", to="after")
    + AFTER)

# Shape 2: leave or stay; staying leads to a second menu whose "leave"
# choice goes to the first menu's scene, and a third menu whose "stand
# firm" choice goes on to the scene the leaving scene falls into.
SECOND = (
    LEAD
    + menu(("Leave", "leave"), ("Stay", "stay"))
    + scene("leave", "You leave.", to="outside")
    + scene("stay", "You stay.", ("Leave now", "leave"),
            ("Stay on", "wait"))
    + scene("wait", "You wait.", ("Stand firm", "firm"),
            ("Give in", "give"))
    + scene("firm", "You stand firm.", to="outside")
    + scene("outside", "Outside.", to="after")
    + scene("give", "You give in.", to="after")
    + AFTER)


def text_of(manifest: dict) -> dict[str, Any]:
    return {i["id"]: i.get("text") for i in manifest["items"]}


def decision_after(manifest: dict, text: str) -> dict[str, Any]:
    ids = text_of(manifest)
    (found,) = [b for b in manifest.get("branches", [])
                if ids[b["after"]] == text]
    return found


def span_shapes(decision: dict, manifest: dict
                ) -> dict[str, list[tuple[str, str, str, str, str | None]]]:
    """A decision's spans by list: (id, first text, last text, result,
    then)."""
    ids = text_of(manifest)
    return {key: [(s["id"], ids[s["start"]], ids[s["end"]],
                   s.get("result", "ending"), s.get("then"))
                  for s in decision[key]]
            for key in ("shared", "sharedHolding") if key in decision}


def route_thens(decision: dict) -> dict[str, str | None]:
    return {r["label"]: r.get("then") for r in decision["routes"]}


def test_a_cluster_of_scenes_ending_in_short_endings(tmp_path: Path
                                                     ) -> None:
    out, manifest, ledger = extract(tmp_path, CLUSTER)
    assert menu_reports(ledger) == []
    assert [n["result"] for n in detection(ledger)] == ["detected"] * 6
    # Every scene once: the routes' own lines (a route that only goes on
    # to a scene reads its choice's text), then the scenes the choices
    # share, after the first decision's routes, the yard holding its
    # menu and that menu's nested ones, and its own ending.
    assert texts(manifest) == [
        "Lead.", "In the hall.", "In the cellar.", "Go on", "Turn", "Stop",
        "Climb over", "Stop", "Go right", "Stop", "In the yard.",
        "At the well.", "Go on", "Turn", "Stop", "By the gate.",
        "In the lane.", "Stop", "Stop", "Not now.", "Too soon.",
        "At the door.", "At last.", "In the attic.", "Not yet.", "Done.",
        "After."]
    first = decision_after(manifest, "Lead.")
    assert first["continueAt"] == next(
        i for i, t in text_of(manifest).items() if t == "After.")
    assert route_thens(first) == {"Go left": None,
                                  "Go right": "shared-yard",
                                  "Stop": "shared-end_a"}
    assert span_shapes(first, manifest) == {
        "shared": [
            ("shared-end_a", "Too soon.", "Too soon.", "continue", None),
            ("shared-door", "At the door.", "At last.", "continue", None),
            ("shared-attic", "In the attic.", "In the attic.", "continue",
             "shared-end_e"),
            ("shared-end_b", "Not yet.", "Not yet.", "continue", None),
            ("shared-end_e", "Done.", "Done.", "continue", None)],
        # The yard holds its menu, and the menus nested in its routes.
        "sharedHolding": [
            ("shared-yard", "In the yard.", "Not now.", "continue",
             None)]}
    # The hall's menu sends Climb over and Stop on to the first
    # decision's scenes, the yard among them.
    assert route_thens(decision_after(manifest, "In the hall.")) == {
        "Go on": None, "Climb over": "shared-yard", "Stop": "shared-end_a"}
    # The cellar's and the well's menus (the well's inside the yard)
    # name the same scenes, spans of the first decision.
    for after in ("In the cellar.", "At the well."):
        assert route_thens(decision_after(manifest, after)) == {
            "Go on": "shared-door", "Turn": "shared-attic",
            "Stop": "shared-end_b"}
    # The yard's menu: its ending is a span of its own, inside the yard;
    # the gate's menu (in its Go on route) names it and the first
    # decision's ending.
    yard = decision_after(manifest, "In the yard.")
    assert route_thens(yard) == {"Go back": None, "Go on": None,
                                 "Stop": "shared-end_c"}
    assert span_shapes(yard, manifest) == {"shared": [
        ("shared-end_c", "Not now.", "Not now.", "continue", None)]}
    assert route_thens(decision_after(manifest, "By the gate.")) == {
        "Go on": "shared-end_e", "Stop": "shared-end_c"}
    (note,) = [n for n in detection(ledger)
               if "shared-yard (" in n["note"]]
    assert "laid out once, holding decisions" in note["note"]
    assert "shared-attic (" in note["note"]
    assert ", then shared-end_e" in note["note"]
    check_folder(tmp_path, out, manifest)


def test_a_second_menus_choice_to_the_first_menus_scene(tmp_path: Path
                                                       ) -> None:
    out, manifest, ledger = extract(tmp_path, SECOND)
    assert menu_reports(ledger) == []
    assert texts(manifest) == [
        "Lead.", "Leave", "You stay.", "Leave now", "You wait.",
        "You stand firm.", "You give in.", "You leave.", "Outside.",
        "After."]
    assert shape(manifest) == [
        {"after": "You wait.",
         "routes": [("Stand firm", "You stand firm.", "You stand firm.",
                     "continue"),
                    ("Give in", "You give in.", "You give in.",
                     "continue")],
         "continuing": "Give in", "continueAt": "After."},
        {"after": "You stay.",
         "routes": [("Leave now", "Leave now", "Leave now", "continue"),
                    ("Stay on", "You wait.", "You give in.", "continue")],
         "continuing": "Stay on", "continueAt": "After."},
        {"after": "Lead.",
         "routes": [("Leave", "Leave", "Leave", "continue"),
                    ("Stay", "You stay.", "You give in.", "continue")],
         "continuing": "Stay", "continueAt": "After."}]
    first = decision_after(manifest, "Lead.")
    # The leaving scene is the first decision's, read from Leave and
    # from Leave now; it falls into the scene Stand firm reaches.
    assert span_shapes(first, manifest) == {"shared": [
        ("shared-leave", "You leave.", "You leave.", "continue",
         "shared-outside"),
        ("shared-outside", "Outside.", "Outside.", "continue", None)]}
    assert route_thens(first) == {"Leave": "shared-leave", "Stay": None}
    assert route_thens(decision_after(manifest, "You stay.")) == {
        "Leave now": "shared-leave", "Stay on": None}
    assert route_thens(decision_after(manifest, "You wait.")) == {
        "Stand firm": "shared-outside", "Give in": None}
    check_folder(tmp_path, out, manifest)


# The testing library, Play all routes off: each path's picks in turn,
# the texts read until the last line.
READ_PATHS = """\
const [library, folder, paths] = process.argv.slice(2);
const { openGame } = await import(library);
const out = [];
for (const picks of JSON.parse(paths)) {
  const game = await openGame(folder, { playAll: false, log: null });
  const read = [];
  const note = (now) => {
    if (now.choice === null && read.at(-1) !== now.text) read.push(now.text);
  };
  try {
    for (const pick of picks) {
      await game.spaceUntil((c) => (note(c), c.choice !== null));
      await game.pickRoute(pick);
    }
    await game.spaceUntil((c) => (note(c), c.text === "After."));
    out.push({ picks, read, errors: game.errors() });
  } finally {
    await game.close();
  }
}
console.log(JSON.stringify(out));
"""


def read_paths(tmp_path: Path, out: Path,
               paths: list[list[int]]) -> list[list[str]]:
    """Each path's texts as the player reads them (one browser at a
    time), with no page error."""
    if shutil.which("node") is None:
        pytest.skip("node is not on PATH")
    if not (REPO_ROOT / "player" / "node_modules").is_dir():
        pytest.skip("player/node_modules is missing (npm ci in player/)")
    play = tmp_path / "read"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "paths.mjs"
    script.write_text(READ_PATHS, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play), json.dumps(paths)],
        capture_output=True, text=True, cwd=tmp_path, env=dict(os.environ),
        timeout=600)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    got = json.loads(proc.stdout)
    assert [g["errors"] for g in got] == [[] for _ in paths]
    return [g["read"] for g in got]


def test_the_cluster_reads_each_path_as_ren_py_does(tmp_path: Path
                                                    ) -> None:
    """Ren'Py's order, with the converter's choice-text line for a route
    that only goes on to a scene."""
    out, _manifest, _ledger = extract(tmp_path, CLUSTER)
    assert read_paths(tmp_path, out, [[2, 1, 1], [1, 2, 2, 1], [1, 1, 2],
                                      [1, 3], [2, 3], [3]]) == [
        ["Lead.", "Go right", "In the yard.", "At the well.", "Go on",
         "At the door.", "At last.", "After."],
        ["Lead.", "In the hall.", "Climb over", "In the yard.",
         "By the gate.", "In the lane.", "Done.", "After."],
        ["Lead.", "In the hall.", "In the cellar.", "Turn",
         "In the attic.", "Done.", "After."],
        ["Lead.", "In the hall.", "Stop", "Too soon.", "After."],
        ["Lead.", "Go right", "In the yard.", "Stop", "Not now.",
         "After."],
        ["Lead.", "Stop", "Too soon.", "After."]]


def test_the_second_menu_reads_each_path_as_ren_py_does(tmp_path: Path
                                                        ) -> None:
    out, _manifest, _ledger = extract(tmp_path, SECOND)
    assert read_paths(tmp_path, out, [[2, 2, 1], [2, 1], [1],
                                      [2, 2, 2]]) == [
        ["Lead.", "You stay.", "You wait.", "You stand firm.", "Outside.",
         "After."],
        ["Lead.", "You stay.", "Leave now", "You leave.", "Outside.",
         "After."],
        ["Lead.", "Leave", "You leave.", "Outside.", "After."],
        ["Lead.", "You stay.", "You wait.", "You give in.", "After."]]


def test_a_cluster_leading_back_into_itself_keeps_its_rejoin(
        tmp_path: Path) -> None:
    """Guard: the scene behind the gate goes back to the yard, whose menu
    goes on to that scene: a loop no span can hold (a reading would go
    round for ever), so no span holds a decision and the first menu,
    whose Go right rejoins the yard read in the gate's route, stays
    linear and reported. The yard's menu, read inside the gate's Back
    route, is a decision whose Go on goes back to the gate's (docs/plan.md
    Phase 63 item 9; before, it stayed linear too)."""
    out, manifest, ledger = extract(tmp_path, LEAD
        + menu(("Go left", "lane"), ("Go right", "yard"))
        + scene("lane", "In the lane.", to="gate")
        + scene("yard", "In the yard.", ("Go on", "gate"),
                ("Stop", "after"))
        + scene("gate", "By the gate.", ("Back", "yard"),
                ("On", "after"))
        + AFTER)
    assert not any("sharedHolding" in b for b in manifest["branches"])
    assert [r["label"] for b in manifest["branches"]
            for r in b["routes"]] == ["Go on", "Stop", "Back", "On"]
    yard, gate = manifest["branches"]
    assert yard["routes"][0]["returnTo"] == gate["id"]
    (reason,) = menu_reports(ledger)
    assert "choice 2 (Go right) rejoins content read at" in reason
    check_folder(tmp_path, out, manifest)


def test_a_scene_a_nested_route_reaches_whose_menu_leaves_it(
        tmp_path: Path) -> None:
    """Walking leads to a menu whose Rest now reaches the resting scene,
    whose menu goes on to the reading scene, both the first decision's,
    and that one's menu goes on to the first decision's endings. Every
    menu is a decision: under Play all routes the end of an ending walks
    out through the route that led into the scene holding the menu it
    was picked from, so Walk on is read too (docs/plan.md Phase 61 item
    13b; item 13 kept this region linear), and every item shows."""
    out, manifest, ledger = extract(tmp_path, LEAD
        + menu(("Rest", "rest"), ("Walk", "walk"))
        + scene("rest", "You rest.", ("Read", "read"), ("Sleep", "sleep"))
        + scene("walk", "You walk.", ("Rest now", "rest"),
                ("Walk on", "far"))
        + scene("far", "You walk on.", ("Read here", "read"),
                ("Turn back", "after"))
        + scene("read", "You read.", ("Smile", "smile"), ("Yawn", "yawn"))
        + scene("sleep", "You sleep.", ("Smile", "smile"),
                ("Yawn", "yawn"))
        + scene("smile", "You smile.", to="after")
        + scene("yawn", "You yawn.", to="after")
        + AFTER)
    assert menu_reports(ledger) == []
    assert len(manifest["branches"]) == 6
    first = decision_after(manifest, "Lead.")
    assert route_thens(first) == {"Rest": "shared-rest", "Walk": None}
    assert [s[0] for s in span_shapes(first, manifest)["sharedHolding"]] \
        == ["shared-rest", "shared-read"]
    # Rest now, inside Walk, goes on into the resting scene, whose menu
    # goes on into the reading scene, whose menu goes on to the endings.
    assert route_thens(decision_after(manifest, "You walk.")) == {
        "Rest now": "shared-rest", "Walk on": None}
    assert route_thens(decision_after(manifest, "You rest.")) == {
        "Read": "shared-read", "Sleep": None}
    assert route_thens(decision_after(manifest, "You read.")) == {
        "Smile": "shared-smile", "Yawn": "shared-yawn"}
    check_folder(tmp_path, out, manifest)


def test_a_nested_decisions_scene_falling_into_an_enclosing_scene(
        tmp_path: Path) -> None:
    """The hall's Peek and the cellar's Turn (the cellar inside the
    hall's Go on) reach the attic, a scene of the hall's decision, which
    falls into `end_e`, a scene of the first decision that the lane
    reaches too: the attic's span names `end_e` in its own `then`, a
    span of the enclosing decision (item 13 kept this region linear)."""
    script = CLUSTER.replace(
        scene("hall", "In the hall.", ("Go on", "cellar"),
              ("Climb over", "yard"), ("Stop", "end_a")),
        scene("hall", "In the hall.", ("Go on", "cellar"),
              ("Climb over", "yard"), ("Peek", "attic"))).replace(
        scene("well", "At the well.", ("Go on", "door"), ("Turn", "attic"),
              ("Stop", "end_b")),
        scene("well", "At the well.", ("Go on", "door"), ("Stop", "end_b")))
    assert script.count('jump attic') == 2
    out, manifest, ledger = extract(tmp_path, script)
    assert menu_reports(ledger) == []
    hall = decision_after(manifest, "In the hall.")
    assert route_thens(hall) == {"Go on": None, "Climb over": "shared-yard",
                                 "Peek": "shared-attic"}
    assert span_shapes(hall, manifest) == {"shared": [
        ("shared-attic", "In the attic.", "In the attic.", "continue",
         "shared-end_e")]}
    first = decision_after(manifest, "Lead.")
    assert "shared-end_e" in [
        s[0] for s in span_shapes(first, manifest)["shared"]]
    assert route_thens(decision_after(manifest, "In the cellar.")) == {
        "Go on": "shared-door", "Turn": "shared-attic",
        "Stop": "shared-end_b"}
    check_folder(tmp_path, out, manifest)


def test_a_cluster_whose_join_shows_nothing_stays_linear(tmp_path: Path
                                                         ) -> None:
    """Guard: the second shape with no line after the join (the story
    ends there): as decisions the menus would be pure choices ending
    where their lines read in a row read on (join_shows), so they stay
    linear, reported as before."""
    out, manifest, ledger = extract(
        tmp_path, SECOND.replace(AFTER, 'label after:\n    return\n'))
    assert manifest.get("branches", []) == []
    assert any(" rejoins content read at " in r
               for r in menu_reports(ledger))
    check_folder(tmp_path, out, manifest)
