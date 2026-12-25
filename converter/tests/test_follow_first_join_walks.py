"""'Which path to follow first' joins that open with a decision, walked
(docs/plan.md Phase 64 item 2; kinetic_extract.follow_first, docs/
extracting.md, "Which path to follow first").

The join label opens with an `if` chain following an earlier menu (or
with a menu), each way jumping to content. Converted (the shapes are
test_follow_first_joins.py's), the pure choice closes onto the line the
join's decision hangs off: `kinetic validate --strict` prints nothing,
and with Play all routes on (`kinetic check --steps all`) every
storyline and every way of the join's decision plays once; with it off
(the testing library) the following decision takes the route the earlier
pick chose, with no choice shown, once the reader has picked both
storylines.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from test_follow_first_between import extract
from test_follow_first_joins import CHAIN, MENU, decision_join
from test_follow_first_menus import TWO
from test_jump_menus import REPO_ROOT, run_kinetic

pytestmark = pytest.mark.browser


def check_steps(tmp_path: Path, out: Path) -> list[str]:
    """Validate --strict silently, then `kinetic check --steps all` (Play
    all routes on) to the story's end: each step's line, as `<item id>
    "<text>"`, a choice open on it said so."""
    proc = run_kinetic("validate", str(out), "--strict")
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", ""), \
        proc.stdout + proc.stderr
    play = tmp_path / "walk"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout
    return [line.split(":", 1)[1].strip()
            for line in proc.stdout.splitlines()
            if line.startswith("  ") and line.strip()[:1].isdigit()]


UMBRELLA = '"Lead." with the choice "Take the umbrella?" open'
JOIN = '"Your earlier choice decides what follows."'
WHERE = '"Where to now?"'
STORYLINES = [
    '"Off you go."', '"Off you go." with the choice "Which path first?" open',
    '"River one."', '"River two."',
    '"River two." with the choice "Which path first?" open',
    '"Hill one."', '"Hill two."']


@pytest.mark.parametrize(("opening", "expected"), [
    # The join follows the umbrella choice, so that choice's routes are read
    # whole (docs/plan.md Phase 69 item 2): the first to its way at the join,
    # then back for the second, the storylines both share passed over.
    (CHAIN, ['"Lead."', UMBRELLA, '"You take it."', *STORYLINES,
             JOIN, '"A dry evening."',
             UMBRELLA, '"You leave it."',
             JOIN, '"A wet evening."', '"Together again."']),
    # Nothing later depends on it: both its ways there, then the storylines
    # once each, then the join's own menu once, each of its ways played.
    (MENU, ['"Lead."', UMBRELLA, '"You take it."',
            '"You take it." with the choice "Take the umbrella?" open',
            '"You leave it."', *STORYLINES,
            WHERE, f'{WHERE} with the choice "Where to now?" open',
            '"A dry evening."',
            '"A dry evening." with the choice "Where to now?" open',
            '"A wet evening."', '"Together again."']),
], ids=["following-chain", "menu"])
def test_play_all_routes_on_plays_each_storyline_and_way_once(
        tmp_path: Path, opening: str, expected: list[str]) -> None:
    out, manifest, ledger = extract(tmp_path, decision_join(TWO, opening))
    [made] = ledger["followFirst"]
    steps = [step.split(" ", 1) for step in check_steps(tmp_path, out)]
    assert [shown for _, shown in steps] == expected
    [join] = [i for i in manifest["items"] if i["id"] == made["joinItem"]]
    assert {item for item, shown in steps
            if shown == f'"{join["text"]}"'} == {made["joinItem"]}


# The testing library with Play all routes off: "No" at the umbrella
# menu, the hill storyline first, the choice again, the river, then the
# join's following decision takes "No"'s route with no choice shown.
PLAY_ALL_OFF = """\
const [library, folder] = process.argv.slice(2);
const { openGame } = await import(library);
const game = await openGame(folder, { playAll: false, log: null });
const read = [];
const prompts = [];
const note = (now) => { if (read.at(-1) !== now.id) read.push(now.id); };
const until = (c) => (note(c), c.choice !== null);
try {
  let now = await game.spaceUntil(until);
  prompts.push(now.choice.prompt);
  await game.pickRoute(2);
  now = await game.spaceUntil(until);
  prompts.push(now.choice.prompt);
  await game.pickRoute(2);
  now = await game.spaceUntil(until);
  prompts.push(now.choice.prompt);
  await game.pickRoute(1);
  now = await game.spaceUntil(
    (c) => (note(c), c.text === "Together again." || c.choice !== null));
  console.log(JSON.stringify({ prompts, read, choice: now.choice,
                               errors: game.errors() }));
} finally {
  await game.close();
}
"""


def test_play_all_routes_off_takes_the_earlier_pick(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node is not on PATH")
    if not (REPO_ROOT / "player" / "node_modules").is_dir():
        pytest.skip("player/node_modules is missing (npm ci in player/)")
    out, manifest, ledger = extract(tmp_path, decision_join(TWO, CHAIN))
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
    ids = {i.get("text"): i["id"] for i in manifest["items"]}
    [made] = ledger["followFirst"]
    assert got == {
        "prompts": ["Take the umbrella?", "Which path first?",
                    "Which path first?"],
        "read": [ids["Lead."], ids["You leave it."], ids["Off you go."],
                 ids["Hill one."], ids["Hill two."], ids["River one."],
                 ids["River two."], made["joinItem"],
                 ids["A wet evening."], ids["Together again."]],
        "choice": None, "errors": []}
