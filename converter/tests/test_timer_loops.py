"""A menu lost to a loop a timer ends (docs/plan.md Phase 68 item 1).

A scene shows a countdown screen whose `timer` action jumps to a label
when the time runs out; a menu then offers to skip ahead (a jump to that
label) or to stay, and staying reads a label that jumps to a loop
jumping back into itself, which only the timer ends. Before, the stay
choice rejoined content it read (`choice 2 (...) rejoins content read
at ...`), the menu stayed linear and both choices' lines were read in a
row. Now the loop is read once and goes on where the timer jumps: the
menu is a decision whose routes meet there. Its `branchDetection` note
says so, and the ledger's `timerLoops` and `kinetic report` list the
loop with the screen's timer and text, which are not converted.

Guards: a timer that only hides its screen, a loop with no timer shown,
and a screen hidden before the loop leave the menu linear, as before.

The decision cases are extracted end to end and checked as
test_jump_menus checks its folders: `kinetic validate --strict` prints
nothing, `kinetic routes` counts what the manifest has and `kinetic
check --steps all` walks to the story's end.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract import report
from test_jump_menus import (LEAD, check_folder, detection, extract,
                             menu_reports, shape, texts)

pytestmark = pytest.mark.browser

# The countdown's timer actions: the `If(...)` holding `Hide` and
# `Jump` in a list, a bare `Jump`, and a timer whose block holds its
# action.
IF_TIMER = ('    timer 1.0 repeat True action If(time_left > 1, '
            'true=SetVariable("time_left", time_left - 1), '
            'false=[Hide("countdown"), Jump("at_zero")])\n')
BARE_TIMER = '    timer 10.0 action Jump("at_zero")\n'
BLOCK_TIMER = ('    timer 10.0:\n'
               '        repeat False\n'
               '        action [Hide("countdown"), Jump("at_zero")]\n')
HIDE_TIMER = '    timer 10.0 action Hide("countdown")\n'


def countdown(timer: str) -> str:
    return ('default time_left = 10\n'
            'screen countdown():\n' + timer
            + '    text "[time_left]" xalign 0.5\n\n')


def story(shown: bool = True, hidden: bool = False,
          two_labels: bool = False) -> str:
    """The scene: the countdown shown (or not), the menu, the stay
    route's label and its loop (one label jumping to itself, or two
    jumping to each other), then the label the timer jumps to."""
    loop = ('label stay_loop:\n'
            '    "Loop one."\n'
            '    "Loop two."\n'
            '    jump stay_loop\n')
    if two_labels:
        loop = ('label stay_loop:\n'
                '    "Loop one."\n'
                '    jump stay_turn\n'
                'label stay_turn:\n'
                '    "Loop two."\n'
                '    jump stay_loop\n')
    return (LEAD
            + ('    show screen countdown\n' if shown else '')
            + '    "The clock is running."\n'
            + '    menu:\n'
            '        "Skip ahead":\n'
            '            jump at_zero\n'
            '        "Stay until the time runs out":\n'
            '            jump stay\n'
            'label stay:\n'
            + ('    hide screen countdown\n' if hidden else '')
            + '    "Stay one."\n'
            '    jump stay_loop\n'
            + loop
            + 'label at_zero:\n'
            '    "Time is up."\n'
            '    return\n')


def test_a_loop_the_timer_ends_keeps_its_menu(tmp_path: Path) -> None:
    """The stay route reads its label and the loop once, then meets the
    skip route at the label the timer jumps to; the ledger and the
    report list the loop and the screen's timer and text."""
    script = countdown(IF_TIMER) + story()
    out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "The clock is running.",
                               "Skip ahead", "Stay one.", "Loop one.",
                               "Loop two.", "Time is up."]
    assert shape(manifest) == [{
        "after": "The clock is running.",
        "routes": [("Skip ahead", "Skip ahead", "Skip ahead", "continue"),
                   ("Stay until the time runs out", "Stay one.",
                    "Loop two.", "continue")],
        "continuing": "Stay until the time runs out",
        "continueAt": "Time is up."}]
    assert menu_reports(ledger) == []
    (note,) = detection(ledger)
    assert note["result"] == "detected"
    lines = script.splitlines()
    timer_line = 3
    assert lines[timer_line - 1].startswith("    timer 1.0")
    assert ("it reads the loop at label stay_loop once: a loop ended by "
            "the timer of screen countdown at game/script.rpy:3, which "
            "jumps to label at_zero") in note["note"]
    jump = lines.index("    jump stay_loop", lines.index("label stay_loop:"))
    menu = lines.index("    menu:")
    show = lines.index("    show screen countdown")
    (loop,) = ledger["timerLoops"]
    assert loop == {
        "source": f"game/script.rpy:{jump + 1}",
        "statement": "jump stay_loop", "loop": "stay_loop",
        "screen": "countdown", "shown": f"game/script.rpy:{show + 1}",
        "timer": "game/script.rpy:3",
        "timerStatement": IF_TIMER.strip(), "goesTo": "at_zero",
        "menus": [f"game/script.rpy:{menu + 1}"],
        "notConverted": [
            {"source": "game/script.rpy:3", "statement": IF_TIMER.strip()},
            {"source": "game/script.rpy:4",
             "statement": 'text "[time_left]" xalign 0.5'}]}
    got = report.build_report(out)
    assert got["timerLoops"] == [loop]
    text = report.format_text(got)
    assert "Loops a screen's timer ends: 1" in text
    assert ("  label stay_loop at game/script.rpy:"
            f"{jump + 1}: read once, then on at label at_zero, where the "
            "timer of screen countdown (shown at game/script.rpy:"
            f"{show + 1}) jumps; routes of the menus at game/script.rpy:"
            f"{menu + 1}") in text
    assert ('    not converted: game/script.rpy:4: text "[time_left]" '
            'xalign 0.5') in text
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("timer", [BARE_TIMER, BLOCK_TIMER],
                         ids=["bare-jump", "timer-block"])
def test_a_bare_jump_and_a_loop_through_two_labels(tmp_path: Path,
                                                   timer: str) -> None:
    """A timer whose action is `Jump` alone, or written in its block,
    ends the loop too; a loop through two labels reads each once."""
    out, manifest, ledger = extract(tmp_path, countdown(timer)
                                    + story(two_labels=True))
    assert texts(manifest) == ["Lead.", "The clock is running.",
                               "Skip ahead", "Stay one.", "Loop one.",
                               "Loop two.", "Time is up."]
    assert [r[3] for r in shape(manifest)[0]["routes"]] == ["continue",
                                                            "continue"]
    assert menu_reports(ledger) == []
    (loop,) = ledger["timerLoops"]
    assert (loop["statement"], loop["loop"], loop["goesTo"]) == (
        "jump stay_loop", "stay_loop", "at_zero")
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("case", ["hides-only", "no-timer", "hidden-first"])
def test_other_loops_keep_the_menu_linear(tmp_path: Path, case: str) -> None:
    """A timer that only hides its screen, no countdown shown, or the
    countdown hidden before the loop: nothing ends the loop the converter
    reads, so the menu stays linear, reported as before."""
    script = {
        "hides-only": countdown(HIDE_TIMER) + story(),
        "no-timer": countdown(IF_TIMER) + story(shown=False),
        "hidden-first": countdown(IF_TIMER) + story(hidden=True),
    }[case]
    _out, manifest, ledger = extract(tmp_path, script)
    assert manifest.get("branches", []) == []
    (reason,) = menu_reports(ledger)
    assert "choice 2 (Stay until the time runs out) rejoins content read " \
        "at" in reason
    assert "timerLoops" not in ledger
