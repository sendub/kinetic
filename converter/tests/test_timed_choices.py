"""A timed choice's time-out (docs/plan.md Phase 68 item 1b).

The common timed-choice recipe: a scene sets `$ timer_jump = "label"`,
shows a countdown screen whose `timer` action jumps there when the time
runs out (`Jump(timer_jump)`, inside `If(...)` beside `Hide(...)`), then
opens a menu whose choices hide the screen. A reader who lets the time
run out goes to that label. Before, the converter never offered that
route: the menu's routes were its choices alone. Now the menu gains one
more route, labelled in the converter's words "(Let the time run out)"
(in each language file in that language's words), its content the
label's. A timer in a screen included with `use` counts as the
including screen's own, and a `Jump` of the screen's parameter reads
the `show screen` statement's argument. A quick-time event's menu of
one choice, narration with no countdown, is a decision of that choice
and the time-out. The menu's `branchDetection` note says so, and the
ledger's `timedChoices` and `kinetic report` list the menu.

Guards: a variable with no single literal value where the screen is
shown (reported, no route, as before), a screen hidden before the menu
opens, and a timer whose label a choice already jumps to.

The decision cases are extracted end to end and checked as
test_jump_menus checks its folders: `kinetic validate --strict` prints
nothing (with the German file, which translates only the decision,
validate warns only of lines left untranslated), `kinetic routes`
counts what the manifest has and `kinetic check --steps all` walks to
the story's end.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kinetic_extract import paths, report
from test_jump_menus import (LEAD, check_folder, detection, extract,
                             run_kinetic, shape, texts)

pytestmark = pytest.mark.browser

TIMEOUT = "(Let the time run out)"
VAR_TIMER = ('    timer 0.01 repeat True action If(time_left > 0, '
             'true=SetVariable("time_left", time_left - 0.01), '
             'false=[Hide("countdown"), Jump(timer_jump)])\n')
BAR = ('    bar value time_left range timer_range xalign 0.5 yalign 0.9 '
       'xmaximum 300\n')


def countdown(timer: str = VAR_TIMER) -> str:
    return ('default time_left = 3\n'
            'default timer_range = 3\n'
            'default timer_jump = "nowhere"\n'
            'screen countdown():\n' + timer + BAR + '\n')


def scene(setup: str = '    $ timer_jump = "too_slow"\n',
          before_menu: str = "") -> str:
    """The scene: the countdown set up and shown, the menu whose choices
    hide it, each choice's label and the label the timer jumps to."""
    return (LEAD
            + '    $ time_left = 3\n'
            + '    $ timer_range = 3\n'
            + setup
            + '    show screen countdown\n'
            + before_menu
            + '    menu:\n'
            '        "Duck":\n'
            '            hide screen countdown\n'
            '            jump ducked\n'
            '        "Run":\n'
            '            hide screen countdown\n'
            '            jump ran\n'
            'label ducked:\n'
            '    "You ducked."\n'
            '    jump after\n'
            'label ran:\n'
            '    "You ran."\n'
            '    jump after\n'
            'label too_slow:\n'
            '    "You hesitated."\n'
            '    jump after\n'
            'label after:\n'
            '    "The end."\n'
            '    return\n')


TL_DE = ('translate german strings:\n'
         '    old "Duck"\n    new "Ducken"\n'
         '    old "Run"\n    new "Rennen"\n')


def check_partly_translated(tmp_path: Path, out: Path) -> None:
    """check_folder for a folder whose German file translates only the
    decision: validate finds no problem, its warnings name only lines
    and the title left untranslated (no decision or route), then the
    walk to the end."""
    proc = run_kinetic("validate", str(out))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""
    said = [line for line in proc.stderr.splitlines()
            if line.startswith("warning: ")]
    assert said and all(
        line.startswith(("warning: lang/de.json: items.",
                         "warning: lang/de.json: title:"))
        and line.endswith(")") and "no translation" in line
        for line in said), proc.stderr
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout


def test_the_recipe_gains_a_time_out_route(tmp_path: Path) -> None:
    """The variable's value at the `show screen` names the label: the
    menu gains a route to it, labelled in the converter's words, in the
    German file in German; the ledger and the report list it."""
    script = countdown() + scene()
    out, manifest, ledger = extract(tmp_path, script, tl={"german": TL_DE})
    assert texts(manifest) == ["Lead.", "You ducked.", "You ran.",
                               "You hesitated.", "The end."]
    (decision,) = manifest["branches"]
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("Duck", "You ducked.", "You ducked.", "continue"),
                   ("Run", "You ran.", "You ran.", "continue"),
                   (TIMEOUT, "You hesitated.", "You hesitated.",
                    "continue")],
        "continuing": TIMEOUT, "continueAt": "The end."}]
    lines = script.splitlines()
    timer = lines.index(VAR_TIMER.rstrip("\n")) + 1
    show = lines.index("    show screen countdown") + 1
    menu = lines.index("    menu:") + 1
    (note,) = detection(ledger)
    assert note["result"] == "detected"
    assert (f"'{TIMEOUT}' continue (the time-out of the timer of screen "
            f"countdown at game/script.rpy:{timer} (shown at "
            f"game/script.rpy:{show}), which jumps to label too_slow (the "
            "value of timer_jump); then it reaches the join at "
            "game/script.rpy:") in note["note"]
    (timed,) = ledger["timedChoices"]
    assert timed == {
        "source": f"game/script.rpy:{menu}", "decision": decision["id"],
        "screen": "countdown", "shown": f"game/script.rpy:{show}",
        "timer": f"game/script.rpy:{timer}",
        "timerStatement": VAR_TIMER.strip(), "goesTo": "too_slow",
        "variable": "timer_jump",
        "notConverted": [{"source": f"game/script.rpy:{timer}",
                          "statement": VAR_TIMER.strip()}]}
    timeout_route = decision["routes"][2]["id"]
    assert {"kind": "timeout", "decision": decision["id"],
            "source": f"game/script.rpy:{menu}",
            "routes": [timeout_route], "englishFor": []} \
        in ledger["converterWords"]
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    table = json.loads(paths.CONDITION_WORDS_FILE.read_text("utf-8"))
    german = table["languages"]["de"]["converter.menu.timeout"]
    assert german != TIMEOUT
    routes = de["decisions"][decision["id"]]["routes"]
    assert [routes[r["id"]]["text"] for r in decision["routes"]] == [
        "Ducken", "Rennen", german]
    got = report.build_report(out)
    assert got["timedChoices"] == [timed]
    text = report.format_text(got)
    assert "Timed choices' time-outs: 1" in text
    assert (f"  menu at game/script.rpy:{menu} (decision {decision['id']})"
            ": a time-out route to label too_slow (the value of "
            "timer_jump), where the timer of screen countdown (shown at "
            f"game/script.rpy:{show}) jumps") in text
    check_partly_translated(tmp_path, out)


def test_a_used_screens_timer_is_the_screens_own(tmp_path: Path) -> None:
    """The countdown shows a screen it includes with `use`, whose timer
    jumps to a literal label: the menu gains the route all the same."""
    script = ('default time_left = 3\n'
              'screen countdown_clock():\n'
              '    timer 3.0 action [Hide("countdown"), '
              'Jump("too_slow")]\n'
              '    text "[time_left]"\n\n'
              'screen countdown():\n'
              '    use countdown_clock\n\n'
              + scene(setup=""))
    out, manifest, ledger = extract(tmp_path, script)
    assert [r[0] for r in shape(manifest)[0]["routes"]] == [
        "Duck", "Run", TIMEOUT]
    assert shape(manifest)[0]["routes"][2][1] == "You hesitated."
    (timed,) = ledger["timedChoices"]
    assert (timed["screen"], timed["goesTo"], timed["variable"]) == (
        "countdown", "too_slow", None)
    assert timed["timer"] == "game/script.rpy:3"
    check_folder(tmp_path, out, manifest)


def test_a_variable_with_no_one_value_stays_as_before(tmp_path: Path
                                                      ) -> None:
    """The variable names one label on one way to the `show screen` and
    another on the other: no time-out route, reported."""
    setup = ('    menu:\n'
             '        "Early":\n'
             '            $ timer_jump = "too_slow"\n'
             '        "Late":\n'
             '            $ timer_jump = "after"\n')
    script = countdown() + scene(setup=setup)
    _out, manifest, ledger = extract(tmp_path, script)
    labels = [r["label"] for b in manifest.get("branches", [])
              for r in b["routes"]]
    assert TIMEOUT not in labels
    assert ["Duck", "Run"] == labels[-2:]
    assert "timedChoices" not in ledger
    lines = script.splitlines()
    show = lines.index("    show screen countdown") + 1
    (said,) = [r for r in ledger["report"]
               if r["source"] == f"game/script.rpy:{show}"
               and "time-out" in r["reason"]]
    assert said["reason"].startswith(
        "the timer of screen countdown at game/script.rpy:5 jumps to the "
        "label timer_jump names, and timer_jump differs on the ways the "
        "story reaches this point")
    assert said["reason"].endswith(": its time-out is not converted")


@pytest.mark.parametrize("case", ["hidden-first", "a-choice-goes-there"])
def test_no_time_out_route(tmp_path: Path, case: str) -> None:
    """The countdown hidden before the menu opens, or a choice already
    going where the timer jumps: the menu's routes are its choices."""
    if case == "hidden-first":
        script = countdown() + scene(before_menu=(
            '    "Quick!"\n'
            '    hide screen countdown\n'))
    else:
        script = countdown() + scene(setup='    $ timer_jump = "ducked"\n')
    _out, manifest, ledger = extract(tmp_path, script)
    assert [r[0] for r in shape(manifest)[-1]["routes"]] == ["Duck", "Run"]
    assert "timedChoices" not in ledger


def test_a_menu_a_timer_runs_over_and_a_loop_it_ends(tmp_path: Path
                                                     ) -> None:
    """The timer runs over the menu and ends the loop its stay choice
    reads (item 1): the stay route reads the loop once and goes on where
    the timer jumps, and the time-out route goes there at once."""
    script = countdown() + LEAD + (
        '    $ timer_jump = "at_zero"\n'
        '    show screen countdown\n'
        '    "The clock is running."\n'
        '    menu:\n'
        '        "Leave":\n'
        '            hide screen countdown\n'
        '            jump left\n'
        '        "Stay":\n'
        '            jump stay\n'
        'label stay:\n'
        '    "Stay one."\n'
        'label stay_loop:\n'
        '    "Loop one."\n'
        '    jump stay_loop\n'
        'label left:\n'
        '    "You left."\n'
        '    return\n'
        'label at_zero:\n'
        '    "Time is up."\n'
        '    return\n')
    out, manifest, ledger = extract(tmp_path, script)
    assert shape(manifest) == [{
        "after": "The clock is running.",
        "routes": [("Leave", "You left.", "You left.", "ending"),
                   ("Stay", "Stay one.", "Loop one.", "continue"),
                   (TIMEOUT, TIMEOUT, TIMEOUT, "continue")],
        "continuing": TIMEOUT, "continueAt": "Time is up."}]
    (loop,) = ledger["timerLoops"]
    assert (loop["loop"], loop["goesTo"]) == ("stay_loop", "at_zero")
    (timed,) = ledger["timedChoices"]
    assert (timed["goesTo"], timed["variable"]) == ("at_zero", "timer_jump")
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("caption", [False, True],
                         ids=["no-caption", "caption"])
def test_a_one_choice_menu_and_its_time_out(tmp_path: Path,
                                            caption: bool) -> None:
    """A quick-time event: the countdown runs over a menu of one choice,
    which the converter reads as narration when no countdown runs. It is
    a decision of that choice and the time-out, its caption the
    prompt."""
    script = countdown() + LEAD + (
        '    $ timer_jump = "too_slow"\n'
        '    show screen countdown\n'
        '    menu:\n'
        + ('        "Quick!"\n' if caption else '')
        + '        "Dodge":\n'
        '            hide screen countdown\n'
        '            "You dodged."\n'
        'label onwards:\n'
        '    "Onwards."\n'
        '    return\n'
        'label too_slow:\n'
        '    "You hesitated."\n'
        '    jump onwards\n')
    out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "You dodged.", "You hesitated.",
                               "Onwards."]
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("Dodge", "You dodged.", "You dodged.", "continue"),
                   (TIMEOUT, "You hesitated.", "You hesitated.",
                    "continue")],
        "continuing": TIMEOUT, "continueAt": "Onwards."}]
    (decision,) = manifest["branches"]
    assert decision["prompt"] == ("Quick!" if caption
                                  else "What happens next?")
    (timed,) = ledger["timedChoices"]
    assert (timed["decision"], timed["goesTo"]) == (decision["id"],
                                                    "too_slow")
    check_folder(tmp_path, out, manifest)


def test_a_one_choice_menu_with_no_countdown_is_narration(tmp_path: Path
                                                          ) -> None:
    """With no countdown shown the one-choice menu is narration, as
    before: its choice text a line, its block read on."""
    script = countdown() + LEAD + (
        '    menu:\n'
        '        "Dodge":\n'
        '            "You dodged."\n'
        '    "Onwards."\n'
        '    return\n')
    _out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "Dodge", "You dodged.", "Onwards."]
    assert manifest.get("branches", []) == []
    assert "timedChoices" not in ledger


def test_a_screen_parameter_names_the_label(tmp_path: Path) -> None:
    """The countdown takes the label as a parameter, given by the `show
    screen` statement: the menu gains the route to it."""
    script = ('screen countdown(timer_jump, time=3):\n'
              '    timer time action [Hide("countdown"), Jump(timer_jump)]\n'
              '\n' + scene(setup="").replace(
                  'show screen countdown\n',
                  'show screen countdown("too_slow", time=2)\n'))
    _out, manifest, ledger = extract(tmp_path, script)
    assert [r[0] for r in shape(manifest)[0]["routes"]] == [
        "Duck", "Run", TIMEOUT]
    (timed,) = ledger["timedChoices"]
    assert (timed["goesTo"], timed["variable"]) == ("too_slow",
                                                    "timer_jump")


def test_a_time_out_to_a_scene_called_before_is_a_route(tmp_path: Path
                                                         ) -> None:
    """The time-out's label is called before the menu: a short scene is read
    again at each call (docs/plan.md Phase 69 item 9), so the time-out is a
    route of its own, which ends the story at the label's `return`."""
    _out, manifest, ledger = extract(tmp_path, countdown() + LEAD + (
        '    call too_slow\n'
        '    $ timer_jump = "too_slow"\n'
        '    show screen countdown\n'
        '    menu:\n'
        '        "Duck":\n            hide screen countdown\n'
        '            "You ducked."\n'
        '        "Run":\n            hide screen countdown\n'
        '            "You ran."\n'
        '    "You both made it."\n    return\n'
        'label too_slow:\n    "You hesitated."\n    return\n'))
    (found,) = shape(manifest)
    assert found["routes"] == [
        ("Duck", "You ducked.", "You ducked.", "continue"),
        ("Run", "You ran.", "You ran.", "continue"),
        ("(Let the time run out)", "You hesitated.", "You hesitated.",
         "ending")]
    assert found["continueAt"] == "You both made it."
    assert "timedChoices" in ledger


@pytest.mark.usefixtures("long_scenes")
def test_a_time_out_that_would_leave_the_menu_linear_is_dropped(
        tmp_path: Path) -> None:
    """The time-out's label is read before the menu: with the time-out
    the walk would keep the menu linear (the time-out rejoining content
    read), so the menu keeps its own two routes and the time-out is
    reported."""
    script = countdown() + LEAD + (
        '    call too_slow\n'
        '    $ timer_jump = "too_slow"\n'
        '    show screen countdown\n'
        '    menu:\n'
        '        "Duck":\n'
        '            hide screen countdown\n'
        '            "You ducked."\n'
        '        "Run":\n'
        '            hide screen countdown\n'
        '            "You ran."\n'
        '    "You both made it."\n'
        '    return\n'
        'label too_slow:\n'
        '    "You hesitated."\n'
        '    return\n')
    _out, manifest, ledger = extract(tmp_path, script)
    assert shape(manifest) == [{
        "after": "You hesitated.",
        "routes": [("Duck", "You ducked.", "You ducked.", "continue"),
                   ("Run", "You ran.", "You ran.", "continue")],
        "continuing": "Run", "continueAt": "You both made it."}]
    assert "timedChoices" not in ledger
    menu = script.splitlines().index("    menu:") + 1
    (said,) = [r["reason"] for r in ledger["report"]
               if r["source"] == f"game/script.rpy:{menu}"]
    assert said.startswith(
        "the time-out of the timer of screen countdown at "
        "game/script.rpy:5 (to label too_slow) is not converted: with it "
        "the menu would stay linear (choice 3 ((Let the time run out)) "
        "rejoins content read at game/script.rpy:")


@pytest.mark.usefixtures("long_scenes")
def test_a_one_choice_menu_its_time_out_would_leave_linear(
        tmp_path: Path) -> None:
    """The time-out's label is read before the quick-time event: the
    time-out would rejoin it, so the one-choice menu is narration, as
    before, and the time-out is reported."""
    script = countdown() + LEAD + (
        '    call too_slow\n'
        '    $ timer_jump = "too_slow"\n'
        '    show screen countdown\n'
        '    menu:\n'
        '        "Dodge":\n'
        '            hide screen countdown\n'
        '            "You dodged."\n'
        'label onwards:\n'
        '    "Onwards."\n'
        '    return\n'
        'label too_slow:\n'
        '    "You hesitated."\n'
        '    return\n')
    _out, manifest, ledger = extract(tmp_path, script)
    assert texts(manifest) == ["Lead.", "You hesitated.", "Dodge",
                               "You dodged.", "Onwards."]
    assert manifest.get("branches", []) == []
    assert "timedChoices" not in ledger
    menu = script.splitlines().index("    menu:") + 1
    (note,) = detection(ledger)
    assert note == {"source": f"game/script.rpy:{menu}",
                    "result": "skipped",
                    "reason": "one choice, read as narration lines (its "
                              "caption, its choice text) and its block "
                              "read on"}
    assert any(r["source"] == f"game/script.rpy:{menu}"
               and "(to label too_slow) is not converted: with it the "
               "menu would stay linear" in r["reason"]
               for r in ledger["report"])


# docs/plan.md Phase 68 item 1c: a menu's own timed choice screen, and a
# countdown shown by `call screen`.

TIMED_SCREEN = ('screen timed_choice(items, t=None, r=None):\n'
                '    vbox:\n'
                '        for i in items:\n'
                '            textbutton i.caption action i.action\n'
                '    timer t action Jump(r)\n\n')
# A quick-time screen: a choice whose argument names a label jumps there
# (at once, or once the time is up through the screen's own variable);
# with no pick the timer jumps to the time-out label.
QTE_SCREEN = (
    'screen qte_choice(items, time=5, timeout_jump=None, wait=True):\n'
    '    default choice_jump = None\n'
    '    hbox:\n'
    '        for i in items:\n'
    '            textbutton i.caption:\n'
    "                if i.kwargs.get('label'):\n"
    '                    if not wait:\n'
    "                        action Jump(i.kwargs.get('label'))\n"
    '                    else:\n'
    "                        action ToggleScreenVariable('choice_jump', "
    "i.kwargs.get('label'), timeout_jump)\n"
    '                else:\n'
    '                    action i.action\n'
    "    timer time repeat False action [Hide('qte_choice'), "
    'If(choice_jump == None, Jump(timeout_jump), Jump(choice_jump))]\n\n')


def test_a_menus_own_timed_screen(tmp_path: Path) -> None:
    """`menu (screen="timed_choice", t=2, r="too_slow"):` shows the
    choices on a screen whose timer jumps to its `r` argument: the menu
    gains the time-out route, the ledger naming the menu as where the
    screen is shown and `r` as the variable; German in German."""
    script = TIMED_SCREEN + LEAD + (
        '    menu (screen="timed_choice", t=2, r=\'too_slow\'):\n'
        '        "Duck":\n'
        '            "You ducked."\n'
        '        "Run":\n'
        '            "You ran."\n'
        '    "The end."\n'
        '    return\n'
        'label too_slow:\n'
        '    "You hesitated."\n'
        '    jump the_end\n'
        'label the_end:\n'
        '    "Later."\n'
        '    return\n')
    out, manifest, ledger = extract(tmp_path, script, tl={"german": TL_DE})
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("Duck", "You ducked.", "You ducked.", "continue"),
                   ("Run", "You ran.", "You ran.", "continue"),
                   (TIMEOUT, "You hesitated.", "Later.", "ending")],
        "continuing": "Run", "continueAt": "The end."}]
    lines = script.splitlines()
    menu = next(n for n, line in enumerate(lines, 1)
                if line.startswith("    menu ("))
    (timed,) = ledger["timedChoices"]
    (decision,) = manifest["branches"]
    assert timed == {
        "source": f"game/script.rpy:{menu}", "decision": decision["id"],
        "screen": "timed_choice", "shown": f"game/script.rpy:{menu}",
        "timer": "game/script.rpy:5", "timerStatement": "timer t action "
        "Jump(r)", "goesTo": "too_slow", "variable": "r",
        "notConverted": [{"source": "game/script.rpy:5",
                          "statement": "timer t action Jump(r)"}]}
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    table = json.loads(paths.CONDITION_WORDS_FILE.read_text("utf-8"))
    routes = de["decisions"][decision["id"]]["routes"]
    assert routes[decision["routes"][2]["id"]]["text"] == \
        table["languages"]["de"]["converter.menu.timeout"]
    assert report.build_report(out)["timedChoices"] == [timed]
    check_partly_translated(tmp_path, out)


@pytest.mark.parametrize("wait", [True, False], ids=["wait", "at-once"])
def test_a_quick_time_screens_choices_go_to_their_labels(
        tmp_path: Path, wait: bool) -> None:
    """The quick-time screen's buttons jump to the label each choice's
    `label` argument names, its block (`pass`) not run, and its timer
    to `timeout_jump`: a choice going there is the time-out, so the
    menu's routes are its two choices, each going to its own label."""
    script = QTE_SCREEN + LEAD + (
        "    menu (screen='qte_choice', time=3.5, "
        "timeout_jump='too_slow'" + ("" if wait else ", wait=False")
        + '):\n'
        "        \"Duck\" (label='ducked'):\n"
        '            pass\n'
        "        \"Step back\" (label='too_slow'):\n"
        '            pass\n'
        'label ducked:\n'
        '    "You ducked."\n'
        '    jump the_end\n'
        'label too_slow:\n'
        '    "You were too slow."\n'
        '    jump the_end\n'
        'label the_end:\n'
        '    "The end."\n'
        '    return\n')
    out, manifest, ledger = extract(tmp_path, script)
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("Duck", "You ducked.", "You ducked.", "continue"),
                   ("Step back", "You were too slow.",
                    "You were too slow.", "continue")],
        "continuing": "Step back", "continueAt": "The end."}]
    assert "timedChoices" not in ledger
    check_folder(tmp_path, out, manifest)


def test_a_one_choice_quick_time_menu(tmp_path: Path) -> None:
    """A quick-time menu of one choice on the quick-time screen, read as
    narration with no countdown: a decision of its choice, going to its
    label, and the time-out, going to `timeout_jump`."""
    script = QTE_SCREEN + LEAD + (
        "    menu (screen='qte_choice', time=4, timeout_jump='hit'):\n"
        "        \"Block the attack\" (label='blocked'):\n"
        '            pass\n'
        '    "Never read."\n'
        'label blocked:\n'
        '    "You blocked it."\n'
        '    jump the_end\n'
        'label hit:\n'
        '    "It hit you."\n'
        '    jump the_end\n'
        'label the_end:\n'
        '    "The end."\n'
        '    return\n')
    out, manifest, ledger = extract(tmp_path, script)
    assert "Never read." not in texts(manifest)
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("Block the attack", "You blocked it.",
                    "You blocked it.", "continue"),
                   (TIMEOUT, "It hit you.", "It hit you.", "continue")],
        "continuing": TIMEOUT, "continueAt": "The end."}]
    (timed,) = ledger["timedChoices"]
    assert (timed["screen"], timed["goesTo"], timed["variable"]) == (
        "qte_choice", "hit", "timeout_jump")
    check_folder(tmp_path, out, manifest)


def test_a_menu_screens_time_out_label_unknown(tmp_path: Path) -> None:
    """The menu gives the screen no `r` (its default None): no time-out
    route, reported, the menu as before."""
    script = TIMED_SCREEN + LEAD + (
        '    menu (screen="timed_choice", t=2):\n'
        '        "Duck":\n'
        '            "You ducked."\n'
        '        "Run":\n'
        '            "You ran."\n'
        '    "The end."\n'
        '    return\n')
    _out, manifest, ledger = extract(tmp_path, script)
    assert [r[0] for r in shape(manifest)[0]["routes"]] == ["Duck", "Run"]
    assert "timedChoices" not in ledger
    menu = next(n for n, line in enumerate(script.splitlines(), 1)
                if line.startswith("    menu ("))
    (said,) = [r["reason"] for r in ledger["report"]
               if r["source"] == f"game/script.rpy:{menu}"
               and "time-out" in r["reason"]]
    assert said == (
        "the timer of screen timed_choice at game/script.rpy:5 jumps to "
        "the label r names, and r is the screen's parameter, which this "
        "statement gives no literal: its time-out is not converted")


CROSSROADS = ('screen crossroads(t=3):\n'
              '    textbutton "Left" action Return("left")\n'
              '    textbutton "Right" action Return("right")\n'
              '{timer}\n')
CHAIN = ('    if _return == "left":\n'
         '        hide screen countdown\n'
         '        "You went left."\n'
         '    elif _return == "right":\n'
         '        hide screen countdown\n'
         '        "You went right."\n'
         '    "Onwards."\n'
         '    return\n'
         'label too_slow:\n'
         '    "You hesitated."\n'
         '    return\n')


@pytest.mark.parametrize("case", ["own-timer", "countdown-shown"])
def test_a_choice_made_on_a_screen_and_its_time_out(tmp_path: Path,
                                                    case: str) -> None:
    """A `call screen` choice whose screen has a timer jumping to a label,
    or a countdown shown before it: the screen choice gains the time-out
    route, labelled in the converter's words, listed in
    `screenChoices` (labelFrom `timeout`) and `timedChoices`."""
    if case == "own-timer":
        script = (CROSSROADS.format(timer='    timer t action '
                                    'Jump("too_slow")')
                  + LEAD + '    "Which way?"\n'
                  '    call screen crossroads(2)\n' + CHAIN)
    else:
        script = (CROSSROADS.format(timer='')
                  + 'screen countdown(where):\n'
                  '    timer 3 action [Hide("countdown"), Jump(where)]\n\n'
                  + LEAD + '    "Which way?"\n'
                  '    show screen countdown("too_slow")\n'
                  '    call screen crossroads\n' + CHAIN)
    out, manifest, ledger = extract(tmp_path, script, tl={"german": (
        'translate german strings:\n'
        '    old "Left"\n    new "Links"\n'
        '    old "Right"\n    new "Rechts"\n')})
    assert shape(manifest) == [{
        "after": "Which way?",
        "routes": [("Left", "You went left.", "You went left.", "continue"),
                   ("Right", "You went right.", "You went right.",
                    "continue"),
                   (TIMEOUT, "You hesitated.", "You hesitated.", "ending")],
        "continuing": "Right", "continueAt": "Onwards."}]
    lines = script.splitlines()
    call = next(n for n, line in enumerate(lines, 1)
                if line.startswith("    call screen"))
    (timed,) = ledger["timedChoices"]
    assert timed["source"] == f"game/script.rpy:{call}"
    assert timed["goesTo"] == "too_slow"
    assert timed["shown"] == (f"game/script.rpy:{call}"
                              if case == "own-timer"
                              else f"game/script.rpy:{call - 1}")
    (choice,) = ledger["screenChoices"]
    assert [(r["label"], r["labelFrom"], r["values"])
            for r in choice["routes"]] == [
        ("Left", "text", ["left"]), ("Right", "text", ["right"]),
        (TIMEOUT, "timeout", [])]
    (note,) = detection(ledger)
    assert "returns 'left'" in note["note"] and "is the time-out" in \
        note["note"]
    (decision,) = manifest["branches"]
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    table = json.loads(paths.CONDITION_WORDS_FILE.read_text("utf-8"))
    routes = de["decisions"][decision["id"]]["routes"]
    assert [routes[r["id"]]["text"] for r in decision["routes"]] == [
        "Links", "Rechts", table["languages"]["de"]["converter.menu.timeout"]]
    # The German file translates the routes only (its prompt is a line):
    # validate finds no problem, then the walk to the end.
    proc = run_kinetic("validate", str(out))
    assert proc.returncode == 0 and proc.stdout == "", proc.stdout
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr


@pytest.mark.parametrize("shown", ['countdown("too_slow")',
                                   "countdown(where_to)"],
                         ids=["literal", "unknown"])
def test_a_countdown_called_waits_for_its_timer(tmp_path: Path,
                                                shown: str) -> None:
    """`call screen countdown(...)` of a screen with no action but its
    timer waits until the time runs out and goes where the timer jumps:
    the walk reads it as a jump there, reported, the lines after it not
    read. A label with no known value stays as before."""
    script = ('screen countdown(where, time=3):\n'
              '    text "Hold still..."\n'
              '    timer time action Jump(where)\n\n'
              + LEAD + '    "Hold still."\n'
              f'    call screen {shown}\n'
              '    "Never read."\n'
              '    return\n'
              'label too_slow:\n'
              '    "You hesitated."\n'
              '    return\n')
    _out, manifest, ledger = extract(tmp_path, script)
    call = next(n for n, line in enumerate(script.splitlines(), 1)
                if line.startswith("    call screen"))
    said = [r["reason"] for r in ledger["report"]
            if r["source"] == f"game/script.rpy:{call}"]
    if shown.endswith('"too_slow")'):
        assert texts(manifest) == ["Lead.", "Hold still.", "You hesitated."]
        assert said == [
            "call screen countdown: it has no action but the timer at "
            "game/script.rpy:3, so it waits until the time runs out and "
            "goes to label too_slow (the value of where); the walk reads "
            "it as a jump there"]
    else:
        assert "Never read." in texts(manifest)
        assert any(r.endswith(": its time-out is not converted")
                   for r in said)
        assert "call screen: a screen, not converted; the walk goes on " \
               "after it" in said


def test_a_choice_screen_with_no_timer_jumps_to_its_arguments(
        tmp_path: Path) -> None:
    """A menu's own choice screen whose buttons jump to the label a
    choice's argument names, with no timer: each such choice goes to its
    label, its block not run (reported where it holds a line)."""
    script = ('screen jump_choice(items):\n'
              '    vbox:\n'
              '        for i in items:\n'
              "            textbutton i.caption action "
              "Jump(i.kwargs['label'])\n\n"
              + LEAD +
              "    menu (screen='jump_choice'):\n"
              "        \"North\" (label='north'):\n"
              '            "Never shown."\n'
              "        \"South\" (label='south'):\n"
              '            pass\n'
              'label north:\n'
              '    "You went north."\n'
              '    jump the_end\n'
              'label south:\n'
              '    "You went south."\n'
              'label the_end:\n'
              '    "The end."\n'
              '    return\n')
    _out, manifest, ledger = extract(tmp_path, script)
    assert "Never shown." not in texts(manifest)
    assert shape(manifest) == [{
        "after": "Lead.",
        "routes": [("North", "You went north.", "You went north.",
                    "continue"),
                   ("South", "You went south.", "You went south.",
                    "continue")],
        "continuing": "South", "continueAt": "The end."}]
    north = next(n for n, line in enumerate(script.splitlines(), 1)
                 if line.startswith('        "North"'))
    assert any(r["source"] == f"game/script.rpy:{north}"
               and r["reason"].endswith(
                   "its block is not run and is left out")
               for r in ledger["report"])


def test_a_countdown_called_beside_a_screen_with_keys(tmp_path: Path
                                                      ) -> None:
    """A screen whose keys act shown before the `call screen` of the
    countdown may end its wait (a minigame's keys): it stays as before,
    the walk going on after it."""
    script = ('screen countdown(where, time=3):\n'
              '    timer time action Jump(where)\n\n'
              'screen arrows():\n'
              '    key "K_UP" action Return("up")\n\n'
              + LEAD + '    show screen arrows\n'
              '    call screen countdown("too_slow")\n'
              '    "You pressed in time."\n'
              '    return\n'
              'label too_slow:\n'
              '    "You hesitated."\n'
              '    return\n')
    _out, manifest, ledger = extract(tmp_path, script)
    assert "You pressed in time." in texts(manifest)
    assert not any("the walk reads it as a jump there" in r["reason"]
                   for r in ledger["report"])
