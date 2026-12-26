"""`_in_replay` is false (docs/plan.md Phase 68 item 2; docs/extracting.md,
"Conditions").

In the story Ren'Py's `_in_replay` is None (a gallery's replay sets it to
the label it replays), so the walk reads a label's `if` chains on it as
the story runs them: `if _in_replay:` is passed over, its lines and what
they set left out, so a chain on a variable it would set can follow its
menu; `if not _in_replay:` is read in line; a test joined with others
keeps the part that still decides it; an `else` or `elif` after `if
_in_replay:` becomes the chain. A menu choice `if not _in_replay` is a
plain choice. A test comparing `_in_replay` with a label's name, Python
and screens stay as before, and so does a replay label only a gallery
reaches.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract.conditions import fold_replay
from kinetic_extract.parser import parser_lines

from test_conditions import (LEAD, PROMPT, condition_kinds,
                             decision_shape, extract)
from test_jump_menus import check_folder, line_of, texts

pytestmark = pytest.mark.browser

PASSED_OVER = ("if chain passed over: _in_replay is None in the story (a "
               "gallery's replay sets it), so no arm is taken; its lines "
               "left out")
IN_LINE = ("if chain read in line: _in_replay is None in the story (a "
           "gallery's replay sets it), so this arm is always taken")
NEVER = ("if arm never taken: _in_replay is None in the story (a gallery's "
         "replay sets it); its lines left out")

# A menu that sets `pick`, then a scene a gallery may replay, which
# restores `pick` from persistent data when it does.
PICK = (LEAD +
        '    jump pick\n'
        'label pick:\n'
        '    menu:\n'
        '        "Yes":\n'
        '            $ pick = "yes"\n'
        '        "No":\n'
        '            $ pick = "no"\n'
        '    jump scene\n'
        'label scene:\n')
CHAIN = ('    "Middle."\n'
         '    if pick == "yes":\n'
         '        "A."\n'
         '    elif pick == "no":\n'
         '        "B."\n'
         '    else:\n'
         '        "C."\n'
         '    "End."\n'
         '    return\n')
# The texts the walk reads of PICK and CHAIN: the menu's choice lines,
# then the chain's arms; `else` is never taken.
READ = ["Lead.", "Yes", "No", "Middle.", "A.", "B.", "End."]
SAID = '        "Said yes."\n    "End."\n    return\n'
FOLLOWING = {
    "prompt": PROMPT, "follows": 0,
    "routes": [("If you chose: Yes", "A.", "A.", "continue", ["Yes"]),
               ("If you chose: No", "B.", "B.", "continue", ["No"])],
    "continueAt": "End."}


def reasons(ledger: dict, script: str, head: str) -> list[str]:
    """The ledger's report reasons on the line holding ``head``."""
    at = f"game/script.rpy:{line_of(script, head)}"
    return [r["reason"] for r in ledger["report"] if r["source"] == at]


@pytest.mark.parametrize(("test", "folded"), [
    ("_in_replay", False),
    ("not _in_replay", True),
    ("store._in_replay", False),
    ("_in_replay and met", False),
    ("_in_replay or met", "met"),
    ("not _in_replay and met", "met"),
    ("met and not _in_replay and pal", "met and pal"),
    ("not hasattr(store, 'seen') or _in_replay", "not hasattr(store, 'seen')"),
    ("not (_in_replay or met)", "not met"),
    ("_in_replay is None", True),
    ("_in_replay == None", True),
    ("_in_replay == True", False),
    ("_in_replay != True", True),
    ("_in_replay is False", False),
    # Compared with a label's name, or passed on: not decided by its
    # truth, the test stays.
    ('_in_replay == "scene"', None),
    ("check(_in_replay)", None),
    ("met", None),
])
def test_a_test_with_in_replay_folded(test: str,
                                      folded: bool | str | None) -> None:
    assert fold_replay(test) == folded


def test_a_restore_in_a_replay_block_leaves_the_chain_following_its_menu(
        tmp_path: Path) -> None:
    """The agent's case: `if _in_replay:` restores `pick` from persistent
    data. Before, that set made `pick` run-time state, a words decision
    the reader picks; now the block is passed over and the chain follows
    the menu, its `else` never taken."""
    script = PICK + (
        '    if _in_replay:\n'
        '        $ pick = persistent.pick\n'
        '        "Replaying."\n') + CHAIN
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == READ
    assert decision_shape(manifest) == FOLLOWING
    assert condition_kinds(ledger) == [
        ("follows", manifest["branches"][0]["id"])]
    assert "readerPicks" not in ledger["conditions"][0]
    assert reasons(ledger, script, "if _in_replay") == [PASSED_OVER]
    check_folder(tmp_path, out, manifest)


def test_not_in_replay_is_read_in_line(tmp_path: Path) -> None:
    """`if not _in_replay:` is always taken: its lines read in line (a
    chain in it too), its `else` left out."""
    script = PICK + (
        '    if not _in_replay:\n'
        '        "First time."\n'
        '        if not _in_replay:\n'
        '            "Still the first time."\n'
        '    else:\n'
        '        $ pick = persistent.pick\n'
        '        "Replaying."\n') + CHAIN
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Yes", "No", "First time.",
                               "Still the first time.", "Middle.", "A.",
                               "B.", "End."]
    assert decision_shape(manifest) == FOLLOWING
    assert reasons(ledger, script, "if not _in_replay") == [IN_LINE]
    assert reasons(ledger, script, "    else:") == [NEVER]


def test_an_else_after_in_replay_is_read_in_line(tmp_path: Path) -> None:
    script = PICK + (
        '    if _in_replay:\n'
        '        $ pick = persistent.pick\n'
        '    else:\n'
        '        "Not a replay."\n') + CHAIN
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Yes", "No", "Not a replay.",
                               "Middle.", "A.", "B.", "End."]
    assert decision_shape(manifest) == FOLLOWING
    assert reasons(ledger, script, "if _in_replay") == [NEVER]
    assert reasons(ledger, script, "    else:") == [IN_LINE]


def test_an_elif_after_in_replay_is_the_chain(tmp_path: Path) -> None:
    """`if _in_replay: ... elif pick == "yes": ... else: ...` is the chain
    on `pick` its `elif` starts, which follows the menu."""
    script = PICK + (
        '    "Middle."\n'
        '    if _in_replay:\n'
        '        $ pick = persistent.pick\n'
        '        "Replaying."\n'
        '    elif pick == "yes":\n'
        '        "A."\n'
        '    else:\n'
        '        "B."\n'
        '    "End."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == READ
    assert decision_shape(manifest) == {
        "prompt": PROMPT, "follows": 0,
        "routes": [("If you chose: Yes", "A.", "A.", "continue", ["Yes"]),
                   ("If you chose: No", "B.", "B.", "continue", ["No"])],
        "continueAt": "End."}
    assert reasons(ledger, script, "if _in_replay") == [NEVER]
    at = f"game/script.rpy:{line_of(script, 'elif pick')}"
    (chain,) = ledger["conditions"]
    assert chain["source"] == at
    assert chain["condition"] == ['if pick == "yes":', "else:"]


def test_in_replay_and_another_test_is_passed_over(tmp_path: Path) -> None:
    """`_in_replay and ...` is false whatever the rest is."""
    head = 'if _in_replay and pick == "yes":'
    script = PICK + f'    {head}\n' + SAID
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Yes", "No", "End."]
    assert len(manifest["branches"]) == 1
    assert ledger.get("conditions", []) == []
    assert reasons(ledger, script, head) == [PASSED_OVER]


@pytest.mark.parametrize("head", [
    'if _in_replay or pick == "yes":',
    'if not _in_replay and pick == "yes":',
])
def test_in_replay_joined_with_another_test_leaves_that_test(
        tmp_path: Path, head: str) -> None:
    """`pick` alone decides: the chain on it, as written, follows the
    menu."""
    script = PICK + f'    "Middle."\n    {head}\n' + SAID
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert decision_shape(manifest) == {
        "prompt": PROMPT, "follows": 0,
        "routes": [
            ("If you chose: Yes", "Said yes.", "Said yes.", "continue",
             ["Yes"]),
            ("If you chose: No", "(If you chose: No)", "(If you chose: No)",
             "continue", ["No"])],
        "continueAt": "End."}
    (chain,) = ledger["conditions"]
    assert chain["kind"] == "follows"
    assert chain["condition"] == ['if pick == "yes":']
    assert reasons(ledger, script, head) == [
        "if chain read without _in_replay: _in_replay is None in the story "
        "(a gallery's replay sets it)"]


def test_a_choice_shown_unless_replaying_is_a_plain_choice(
        tmp_path: Path) -> None:
    """`"Stay" if not _in_replay:` is always offered: its route label is
    its text; `if met and not _in_replay` is worded on `met` alone."""
    script = ('default met = False\n' + LEAD +
              '    menu:\n'
              '        "Meet":\n'
              '            $ met = True\n'
              '            "You meet."\n'
              '        "Pass":\n'
              '            "You pass."\n'
              '    menu:\n'
              '        "Stay" if not _in_replay:\n'
              '            "You stay."\n'
              '        "Wave" if met and not _in_replay:\n'
              '            "You wave."\n'
              '        "Go":\n'
              '            "You go."\n'
              '    "End."\n'
              '    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert [r["label"] for r in manifest["branches"][-1]["routes"]] == [
        "Stay", "Wave (If you chose: Meet)", "Go"]
    check_folder(tmp_path, out, manifest)


def test_a_replay_label_only_a_gallery_reaches_stays(tmp_path: Path) -> None:
    """A label only a gallery's `Replay` action reaches is not reached by
    the walk: its lines stay out and its `_in_replay` chains report
    nothing, as before; what its `if _in_replay:` sets no longer makes
    `pick` run-time state (before, the chain on it was a words
    decision)."""
    script = PICK + CHAIN + (
        'label replay_scene:\n'
        '    if _in_replay:\n'
        '        $ pick = persistent.pick\n'
        '        "Replaying."\n'
        '    if not _in_replay:\n'
        '        "Never in the story."\n'
        '    $ renpy.end_replay()\n'
        '    return\n'
        'screen gallery():\n'
        '    textbutton "Again" action Replay("replay_scene")\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == READ
    assert decision_shape(manifest) == FOLLOWING
    assert not [r for r in ledger["report"]
                if "_in_replay" in r["statement"] + r["reason"]]


def test_a_chain_after_a_label_with_no_block_is_folded() -> None:
    """A label written with no block of its own, its lines at its indent
    (inside a choice, or at the top level), is still label flow."""
    script = ('label start:\n'
              '    menu:\n'
              '        "Peek":\n'
              '            label peek:\n'
              '            if not _in_replay:\n'
              '                $ seen += 1\n'
              '            "Peeking."\n'
              '    return\n'
              'label after:\n'
              'if _in_replay:\n'
              '    "Replaying."\n'
              '"After."\n')
    notes: list[tuple[int, str, str]] = []
    lines = parser_lines(script, notes)
    assert lines[4:6] == ["", "            $ seen += 1"]
    assert lines[9:11] == ["", ""]
    assert notes == [(5, "if not _in_replay:", IN_LINE),
                     (10, "if _in_replay:", PASSED_OVER)]


def test_python_screens_and_label_names_stay_as_written() -> None:
    """Only label flow is rewritten: an `if _in_replay:` in Python or a
    screen keeps its lines. A test comparing `_in_replay` with a label's
    name is false in the story (docs/plan.md Phase 69 item 7)."""
    script = ('init python:\n'
              '    def back():\n'
              '        if _in_replay:\n'
              '            renpy.end_replay()\n'
              'screen hud():\n'
              '    if not _in_replay:\n'
              '        text "Save"\n'
              'label start:\n'
              '    if _in_replay == "start":\n'
              '        "Replaying the start."\n'
              '    if _in_replay:\n'
              '        "Replaying."\n'
              '    "Hello."\n'
              '    return\n')
    notes: list[tuple[int, str, str]] = []
    lines = parser_lines(script, notes)
    written = script.splitlines()
    assert lines[:8] == written[:8]
    assert lines[8:12] == ["", "", "", ""]
    assert lines[12:] == written[12:]
    (named, why, *_), rest = notes[0][1:], notes[1:]
    assert named == 'if _in_replay == "start":'
    assert why.startswith("if chain passed over: a setting: _in_replay is ")
    assert rest == [(11, "if _in_replay:", PASSED_OVER)]
