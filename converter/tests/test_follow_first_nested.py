"""'Which path to follow first' menus whose storyline holds a menu or an
`if` ending at the storyline's chain (docs/plan.md Phase 63 item 6;
kinetic_extract.follow_first, docs/extracting.md, "Which path to follow
first").

A storyline may end in a nested menu or `if` whose every way meets at
the storyline's closing chain: the ways fall through to it, or jump to
labels that each end with a `jump` to the chain's label. Ren'Py reads
one way of it, then the chain. The follow-first menu is proven as
before, and the nested menu or `if` stays a decision inside its route,
as other nested menus do: its routes are the route's last content, and
it continues at the join, past the route, which the player reads as the
route ending (the route's `then` or the choice offered again). `kinetic
validate --strict` prints nothing, and `kinetic check` with Play all
routes on reads every route once and the join once; with it off, through
the testing library, a reader reads one way of the nested decision and
goes on to the next storyline. A nested menu with a way leaving the
storyline stays a near miss, and a scene between storylines the walk
does not read straight after the storylines is a near miss of its own.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from kinetic_extract import follow_first as ff
from test_follow_first_between import SCENE, TWO_SCENE, extract, walk_ids
from test_follow_first_menus import NOTE, TWO
from test_follow_first_near_misses import MISS, _swap
from test_jump_menus import REPO_ROOT, check_folder, detection, run_kinetic

pytestmark = pytest.mark.browser

# A menu, then an `if`, at the end of the hill storyline, each way
# falling through to its chain.
NESTED_MENU = ('    "Hill two."\n    menu:\n'
               '        "Climb":\n            "You climb."\n'
               '        "Rest":\n            "You rest."\n')
NESTED_IF = ('    "Hill two."\n    if first == "hill":\n'
             '        "Up close."\n    else:\n        "From afar."\n')

# Each storyline's chain under its own label, reached by `jump`: the
# river's menu jumps to two labels, the hill's `if` arms only jump to
# two labels, each label ending `jump <chain label>`; each chain's arm
# going on to the other storyline shows a scene between them.
LABELS = (
    'label start:\n'
    '    scene bg\n'
    '    "Lead."\n'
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
    '    menu:\n'
    '        "Wade":\n'
    '            jump wade\n'
    '        "Fish":\n'
    '            jump fish\n'
    'label wade:\n'
    '    "You wade."\n'
    '    jump river_end\n'
    'label fish:\n'
    '    "You fish."\n'
    '    jump river_end\n'
    'label river_end:\n'
    '    if first == "river":\n'
    + SCENE.replace('        stop sound\n', '') +
    '        jump hill\n'
    '    else:\n'
    '        jump joined\n'
    'label hill:\n'
    '    "Hill one."\n'
    '    if first == "hill":\n'
    '        jump close\n'
    '    else:\n'
    '        jump afar\n'
    'label close:\n'
    '    "Up close."\n'
    '    jump hill_end\n'
    'label afar:\n'
    '    "From afar."\n'
    '    jump hill_end\n'
    'label hill_end:\n'
    '    if first == "hill":\n'
    + SCENE.replace('        stop sound\n', '') +
    '        jump river\n'
    '    else:\n'
    '        jump joined\n'
    'label joined:\n'
    '    "Together again."\n'
    '    return\n')


def line_of(script: str, text: str) -> str:
    """The `game/script.rpy:N` of the one line of ``script`` that is
    ``text`` (its indent and line end left out)."""
    found = [n for n, line in enumerate(script.splitlines(), 1)
             if line.strip() == text]
    assert len(found) == 1, (text, found)
    return f"game/script.rpy:{found[0]}"


def after(source: str) -> str:
    """The `game/script.rpy:N` of the line after ``source``."""
    rel, line = source.rsplit(":", 1)
    return f"{rel}:{int(line) + 1}"


def nested_shape(manifest: dict, nested_count: int = 1) -> dict:
    """The follow-first menu, checked: a pure choice, last in
    `branches`, each nested decision inside one of its routes, its
    routes the route's last content and continuing at the pure choice's
    join, past the route."""
    *nested, menu = manifest["branches"]
    assert len(nested) == nested_count
    assert "continuingRoute" not in menu and "continueAt" not in menu
    ids = [i["id"] for i in manifest["items"]]
    at = ids.index
    close = max(at(r["end"]) for r in menu["routes"]
                + menu.get("shared", [])) + 1
    for inner in nested:
        [route] = [r for r in menu["routes"]
                   if at(r["start"]) <= at(inner["after"]) <= at(r["end"])]
        assert max(at(r["end"]) for r in inner["routes"]) == at(route["end"])
        assert all(at(r["start"]) > at(inner["after"])
                   for r in inner["routes"])
        assert inner["continuingRoute"] == inner["routes"][-1]["id"]
        assert inner["continueAt"] == ids[close]
        assert all(r["result"] == "continue" for r in inner["routes"][:-1])
    return menu


def proven(ledger: dict, menu: dict) -> None:
    """The menu is proven: in the ledger's `followFirst`, its note saying
    so, no near miss, no report."""
    [made] = ledger["followFirst"]
    assert made["decision"] == menu["id"]
    assert "followFirstNearMisses" not in ledger
    assert ledger["report"] == []
    [note] = [n for n in detection(ledger) if n["source"] == made["source"]]
    assert NOTE in note["note"]


@pytest.mark.parametrize("nested", ["menu", "if"])
def test_a_nested_fork_meeting_at_the_chain(tmp_path: Path,
                                            nested: str) -> None:
    script = _swap(TWO, '    "Hill two."\n',
                   NESTED_MENU if nested == "menu" else NESTED_IF)
    out, manifest, ledger = extract(tmp_path, script)
    ways = (["You climb.", "You rest."] if nested == "menu"
            else ["Up close.", "From afar."])
    assert [i.get("text") for i in manifest["items"]] == [
        "Lead.", "River one.", "River two.", "Hill one.", "Hill two.",
        *ways, "Together again."]
    menu = nested_shape(manifest)
    [inner] = manifest["branches"][:-1]
    items = manifest["items"]
    assert inner["after"] == items[4]["id"]
    assert [(r["start"], r["end"]) for r in inner["routes"]] == [
        (items[5]["id"], items[5]["id"]), (items[6]["id"], items[6]["id"])]
    hill = menu["routes"][1]
    assert (hill["start"], hill["end"]) == (items[3]["id"], items[6]["id"])
    proven(ledger, menu)
    check_folder(tmp_path, out, manifest)
    # Play all routes on: every route once, the nested decision's too,
    # then the join once.
    assert walk_ids(tmp_path, out) == [i["id"] for i in items]


def test_a_nested_menu_with_a_scene_between(tmp_path: Path) -> None:
    out, manifest, ledger = extract(
        tmp_path, _swap(TWO_SCENE, '    "Hill two."\n', NESTED_MENU))
    items = manifest["items"]
    assert [i.get("text") for i in items] == [
        "Lead.", "River one.", "River two.", "Hill one.", "Hill two.",
        "You climb.", "You rest.", " ", " ", "Together again."]
    menu = nested_shape(manifest)
    [span] = menu["shared"]
    assert span["between"] is True
    assert (span["start"], span["end"]) == (items[7]["id"], items[8]["id"])
    assert all(r["then"] == span["id"] for r in menu["routes"])
    proven(ledger, menu)
    assert ledger["followFirst"][0]["between"] == span["id"]
    check_folder(tmp_path, out, manifest)
    ids = [i["id"] for i in items]
    # The river, the scene, the hill with both nested routes, the join.
    assert walk_ids(tmp_path, out) == [ids[0], ids[1], ids[2], ids[7],
                                       ids[8], ids[3], ids[4], ids[5],
                                       ids[6], ids[9]]


def test_nested_forks_jumping_to_the_chain(tmp_path: Path) -> None:
    """The river's menu and the hill's `if` each jump to two labels that
    each end `jump <chain label>`; a scene between storylines."""
    out, manifest, ledger = extract(tmp_path, LABELS)
    items = manifest["items"]
    assert [i.get("text") for i in items] == [
        "Lead.", "River one.", "You wade.", "You fish.", "Hill one.",
        "Up close.", "From afar.", " ", " ", "Together again."]
    menu = nested_shape(manifest, 2)
    river, hill = manifest["branches"][:2]
    assert river["after"] == items[1]["id"]
    assert hill["after"] == items[4]["id"]
    [span] = menu["shared"]
    assert (span["start"], span["end"]) == (items[7]["id"], items[8]["id"])
    proven(ledger, menu)
    assert ledger["followFirst"][0]["chains"] == [
        line_of(LABELS, 'if first == "river":'),
        after(line_of(LABELS, "label hill_end:"))]
    check_folder(tmp_path, out, manifest)
    ids = [i["id"] for i in items]
    assert walk_ids(tmp_path, out) == [ids[0], ids[1], ids[2], ids[3],
                                       ids[7], ids[8], ids[4], ids[5],
                                       ids[6], ids[9]]


# The testing library with Play all routes off, picking by number: the
# rows picked, then what was read (each line once in a row) and the
# choice screens met, each as [prompt, [label, seen] per row].
PLAY_ALL_OFF = """\
const [library, folder, ...picks] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null });
const read = [];
const note = (now) => { if (read.at(-1) !== now.id) read.push(now.id); };
const done = (c) => (note(c), c.choice !== null
                     || c.text === "Together again.");
try {
  let now = await game.spaceUntil(done);
  const met = [];
  for (const pick of picks) {
    met.push([now.choice.prompt,
              now.choice.rows.map((r) => [r.label, r.seen])]);
    await game.pickRoute(Number(pick));
    now = await game.spaceUntil(done);
  }
  console.log(JSON.stringify({ met, read, choice: now.choice,
                               errors: game.errors() }));
} finally {
  await game.close();
}
"""


def play_off(tmp_path: Path, out: Path, picks: list[int]) -> dict:
    if shutil.which("node") is None:
        pytest.skip("node is not on PATH")
    if not (REPO_ROOT / "player" / "node_modules").is_dir():
        pytest.skip("player/node_modules is missing (npm ci in player/)")
    play = tmp_path / "play-off"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    script = tmp_path / "off.mjs"
    script.write_text(PLAY_ALL_OFF, encoding="utf-8")
    library = REPO_ROOT / "player" / "scripts" / "testing" / "kinetic.mjs"
    proc = subprocess.run(
        ["node", str(script), str(library), str(play),
         *[str(p) for p in picks]],
        capture_output=True, text=True, cwd=tmp_path,
        env=dict(os.environ), timeout=300)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


def test_play_all_routes_off_reads_one_nested_way(tmp_path: Path) -> None:
    """The hill first, its first nested way, the scene, the choice again
    with the hill seen, the river and its second nested way, the join:
    the nested decision's end goes on as the storyline's end does."""
    out, manifest, _ledger = extract(tmp_path, LABELS)
    ids = [i["id"] for i in manifest["items"]]
    got = play_off(tmp_path, out, [2, 1, 1, 2])
    rows = [["The river", False], ["The hill", False]]
    assert got == {
        "met": [["Which path first?", rows],
                ["Which fits your story so far?", [
                    ["If you chose: The hill", False],
                    ["If you chose: The river", False]]],
                ["Which path first?", [["The river", False],
                                       ["The hill", True]]],
                ["What happens next?", [["Wade", False],
                                        ["Fish", False]]]],
        "read": [ids[0], ids[4], ids[5], ids[7], ids[8], ids[1], ids[3],
                 ids[9]],
        "choice": None, "errors": []}


def test_a_nested_menu_jumping_out_stays_a_near_miss(
        tmp_path: Path) -> None:
    """The river's nested menu's second way jumps to a label going on to
    the join, not to the river's chain: a near miss at that menu."""
    script = _swap(LABELS, '    "You fish."\n    jump river_end\n',
                   '    "You fish."\n    jump joined\n')
    out, manifest, ledger = extract(tmp_path, script)
    assert "followFirst" not in ledger
    at = after(line_of(script, '"River one."'))
    [miss] = ledger["followFirstNearMisses"]
    assert (miss["condition"], miss["at"], miss["source"]) == (
        ff.NESTED_MENU_LEAVES, at, "game/script.rpy:4")
    [note] = [n for n in detection(ledger)
              if n["source"] == "game/script.rpy:4"]
    assert (note.get("note") or note["reason"]).endswith(
        f"{MISS}{ff.NESTED_MENU_LEAVES} at {at}")
    proc = run_kinetic("validate", str(out), "--strict")
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stdout


def test_a_scene_the_walk_does_not_lay_out_is_a_near_miss(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A menu proven before the walk whose scene between storylines the
    walk does not read straight after the storylines keeps the walk's
    decision, the scene in the join's content: a near miss of its own
    condition, at the scene's first line, rather than silence. No script
    reaches it today, so the walk is handed the scene with none of its
    events known."""
    from kinetic_extract import flow

    real = flow._follow_first

    def lost(*args):  # noqa: ANN002, ANN202
        got = real(*args)
        for scene in got:
            scene.events = set()
        return got

    monkeypatch.setattr(flow, "_follow_first", lost)
    out, manifest, ledger = extract(tmp_path, TWO_SCENE)
    [menu] = manifest["branches"]
    assert "continuingRoute" in menu and "shared" not in menu
    assert "followFirst" not in ledger
    # The scene's first line in the river's chain, the first one.
    at = after(line_of(TWO_SCENE, 'if first == "river":'))
    miss = {"decision": menu["id"], "source": "game/script.rpy:4",
            "condition": ff.SCENE_NOT_FOUND, "at": at}
    assert ledger["followFirstNearMisses"] == [miss]
    [note] = [n for n in detection(ledger)
              if n["source"] == "game/script.rpy:4"]
    assert note["note"].endswith(f"{MISS}{ff.SCENE_NOT_FOUND} at {at}")
    proc = run_kinetic("report", str(out), "--json")
    assert json.loads(proc.stdout)["followFirstNearMisses"] == [miss]
    proc = run_kinetic("validate", str(out), "--strict")
    assert (proc.returncode, proc.stdout) == (0, ""), proc.stdout


# The words a storyline's test of the menu's own variable gets in its
# note (docs/plan.md Phase 63 item 6b).
READING_ORDER = ("as it tests the reading order a 'which path to follow "
                 "first' menu sets (game/script.rpy:4), which the player "
                 "does not track: kept as a words decision")


@pytest.mark.parametrize("nested", ["menu", "if"])
@pytest.mark.parametrize("scene", [False, True])
def test_a_nested_forks_notes(tmp_path: Path, nested: str,
                              scene: bool) -> None:
    """The nested decision's note names the hill's chain as where its
    ways meet, with a scene between storylines too (where the walk's
    join is the scene's first line, in the river's chain); a nested `if`
    on the menu's own variable says it tests the reading order."""
    script = _swap(TWO_SCENE if scene else TWO, '    "Hill two."\n',
                   NESTED_MENU if nested == "menu" else NESTED_IF)
    _out, manifest, ledger = extract(tmp_path, script)
    [inner] = manifest["branches"][:-1]
    lines = script.splitlines()
    # The hill's chain: the last `if first == "hill":` (a nested `if`
    # tests the same before it).
    chain = max(n for n, line in enumerate(lines, 1)
                if line.strip() == 'if first == "hill":')
    [note] = [n["note"] for n in detection(ledger)
              if n.get("note", "").startswith(f"decision {inner['id']}:")]
    joins = [part.split(")")[0] for part in
             note.split("(reaches the join at ")[1:]]
    assert joins == [f"game/script.rpy:{chain}"] * 2, note
    if nested == "if":
        assert READING_ORDER in note
        assert "is no decision before it" not in note
    else:
        assert "reading order" not in note


def test_nested_forks_jumping_to_the_chain_name_its_label(
        tmp_path: Path) -> None:
    """Nested decisions whose ways jump to their chain's label name that
    label, as label flow reads it, past a scene between storylines."""
    _out, manifest, ledger = extract(tmp_path, LABELS)
    river, hill = manifest["branches"][:2]
    for inner, label in ((river, "label river_end:"),
                         (hill, "label hill_end:")):
        [note] = [n["note"] for n in detection(ledger)
                  if n.get("note", "").startswith(
                      f"decision {inner['id']}:")]
        assert note.count(f"(reaches the join at {line_of(LABELS, label)})"
                          ) == 2, note
    [note] = [n["note"] for n in detection(ledger)
              if n.get("note", "").startswith(f"decision {hill['id']}:")]
    assert READING_ORDER in note
