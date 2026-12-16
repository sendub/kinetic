"""A chain with no `else` whose arm jumps away, and `pass` in label flow
(docs/plan.md Phase 68 item 2b; docs/extracting.md, "The walk follows
labels" and "Conditions").

A words chain on an object's attribute (`if not chore.done:`), with no
`else`, whose one arm jumps away: the lines after the chain are the
missing `else`'s route, read on the path that skips the arm, as for any
other chain. When the arm changes the picture before it jumps, that
route opens on the picture showing as the chain opens, the first line
after the chain on it.

A `pass` in a label's body, an `if` arm or a menu's choice block is
passed over with no item and no report, as an empty choice block is.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_conditions import PROMPT, decision_shape, extract
from test_jump_menus import check_folder, texts

pytestmark = pytest.mark.browser

# An object the game's Python makes, its attribute set as the story runs
# (the converter does not read it): a words decision the reader picks.
TASK = ('init python:\n'
        '    class Task:\n'
        '        def __init__(self):\n'
        '            self.done = False\n'
        'default chore = Task()\n')
NOT_DONE = "chore.done is not set"
DONE = "chore.done is set"


def chain(head: str, arm: str = '        "Not done yet."\n') -> str:
    """A label whose chain on `chore.done` has no `else`, its arm jumping
    to `later`; the lines after the chain go on to `later` too."""
    return TASK + (
        'label start:\n'
        '    scene bg\n'
        '    "Lead."\n'
        f'    {head}\n'
        f'{arm}'
        '        jump later\n'
        '    "After the chain."\n'
        '    "Story goes on."\n'
        '    jump later\n'
        'label later:\n'
        '    "Later."\n'
        '    return\n')


@pytest.mark.parametrize("head", [
    "if not chore.done:",
    # The corpus shape: item 2 folds `_in_replay` out of the test.
    "if not _in_replay and not chore.done:",
])
def test_the_lines_after_the_chain_are_the_missing_elses_route(
        tmp_path: Path, head: str) -> None:
    out, manifest, _ledger, _err = extract(tmp_path, chain(head))
    assert texts(manifest) == ["Lead.", "Not done yet.", "After the chain.",
                               "Story goes on.", "Later."]
    assert decision_shape(manifest) == {
        "prompt": PROMPT, "follows": None,
        "routes": [
            (NOT_DONE, "Not done yet.", "Not done yet.", "continue", None),
            (DONE, "After the chain.", "Story goes on.", "continue",
             None)],
        "continueAt": "Later."}
    check_folder(tmp_path, out, manifest)


def test_a_skip_path_after_an_arm_that_changed_the_picture(
        tmp_path: Path) -> None:
    """The corpus case: the arm shows `black` before it jumps. The route
    that skips it opens on the picture showing as the chain opens, the
    first line after the chain on it: the line is read there, not lost."""
    script = chain("if not _in_replay and not chore.done:",
                   '        "Not done yet."\n'
                   '        scene black with dissolve\n'
                   '        $ tries = 1\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Not done yet.", None,
                               "After the chain.", "Story goes on.",
                               "Later."]
    items = {i["id"]: i for i in manifest["items"]}
    skip = manifest["branches"][0]["routes"][1]
    assert skip["label"] == DONE
    opening = items[skip["start"]]
    assert opening["type"] == "image"
    assert opening["text"] == "After the chain."
    assert opening["file"] == items[manifest["branches"][0]["after"]]["file"]
    assert items[skip["end"]]["text"] == "Story goes on."
    check_folder(tmp_path, out, manifest)


def test_an_arm_that_ends_the_story_leaves_the_rest_as_a_route(
        tmp_path: Path) -> None:
    """With no join, the decision is a pure choice: the route that skips
    the arm still reads every line after the chain."""
    script = TASK + (
        'label start:\n'
        '    scene bg\n'
        '    "Lead."\n'
        '    if not chore.done:\n'
        '        "Not done yet."\n'
        '        jump elsewhere\n'
        '    "After the chain."\n'
        '    "Story goes on."\n'
        '    return\n'
        'label elsewhere:\n'
        '    "Elsewhere."\n'
        '    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert decision_shape(manifest) == {
        "prompt": PROMPT, "follows": None,
        "routes": [
            (NOT_DONE, "Not done yet.", "Elsewhere.", "ending", None),
            (DONE, "After the chain.", "Story goes on.", "ending", None)],
        "continueAt": None}
    check_folder(tmp_path, out, manifest)


PASSES = ('label start:\n'
          '    scene bg\n'
          '    pass\n'
          '    "Lead."\n'
          '    menu:\n'
          '        "Stay":\n'
          '            pass\n'
          '        "Go":\n'
          '            pass\n'
          '            "You go."\n'
          '    "Middle."\n'
          '    if chore.done:\n'
          '        pass\n'
          '    else:\n'
          '        "Not done."\n'
          '    jump quiet\n'
          'label quiet:\n'
          '    pass\n'
          'label finish:\n'
          '    "End."\n'
          '    return\n')


def unrecognized(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]
            if r["reason"].startswith("unrecognized statement")]


def test_pass_in_label_flow_is_passed_over(tmp_path: Path) -> None:
    """`pass` in a label's body, a choice block, an `if` arm and a label
    holding nothing else (the walk falls through it): no item, no report;
    the choice and the arm holding only `pass` are empty blocks, one line
    of their own."""
    out, manifest, ledger, _err = extract(tmp_path, TASK + PASSES)
    assert unrecognized(ledger) == []
    assert texts(manifest) == ["Lead.", "Stay", "You go.", "Middle.",
                               f"({DONE})", "Not done.", "End."]
    assert [r["label"] for r in manifest["branches"][0]["routes"]] == [
        "Stay", "Go"]
    assert decision_shape(manifest) == {
        "prompt": PROMPT, "follows": None,
        "routes": [(DONE, f"({DONE})", f"({DONE})", "continue", None),
                   (NOT_DONE, "Not done.", "Not done.", "continue", None)],
        "continueAt": "End."}
    check_folder(tmp_path, out, manifest)

