"""An `if` chain with no `else` whose every case is covered, and one with
a case left over (docs/plan.md Phase 69 item 5c; docs/extracting.md,
"Conditions").

The case no arm tests is a route of its own. Where every value the script
gives the variables tested takes an arm it is no route, and the ledger's
`report` says so. Where it cannot be ruled out and only ends the story, it
stays, and the ledger and `kinetic report` list it as a likely dead end.
Each case is a synthetic project extracted end to end, validated and walked
to the end as test_jump_menus does.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kinetic_extract.cli import condition_summary

from test_conditions import LEAD, decision_shape, extract
from test_jump_menus import check_folder, run_kinetic, texts

pytestmark = pytest.mark.browser

HILL, LAKE, LAST = "You climb.", "You row.", "You are home."
# Two scenes the arms jump to, which meet before the story's end.
SCENES = ('label hill:\n    "You climb."\n    jump home\n'
          'label lake:\n    "You row."\n    jump home\n'
          'label home:\n    "You are home."\n    return\n')
# The chain's label runs off its end: the leftover case ends the story.
ENDS = "    return\n" + SCENES
ROLL = "renpy.random.randint(1, 3)"


def menu(caption: str, *choices: tuple[str, str]) -> str:
    return f'    menu "{caption}":\n' + "".join(
        f'        "{text}":\n            {line}\n            "{text} it is."\n'
        for text, line in choices)


def left_out(ledger: dict) -> list[tuple[str, str]]:
    """The leftover cases that are no route: the chain's place and why."""
    start, end = "if chain's missing else never taken: ", "; it is no route"
    return [(r["source"], r["reason"][len(start):-len(end)])
            for r in ledger["report"] if r["reason"].startswith(start)]


def dead_ends(ledger: dict) -> list[str]:
    return [entry["why"] for entry in ledger.get("likelyDeadEnds", [])]


def routes(manifest: dict, index: int = -1) -> list[tuple[str, str]]:
    """Each route's first line and result."""
    return [(r[1], r[3]) for r in decision_shape(manifest, index)["routes"]]


# --- every case covered ------------------------------------------------------

ROAD = 'default road = "hill"\n'
ASK_ROAD = menu("Which way?", ("Up", '$ road = "hill"'),
                ("Over", '$ road = "lake"'))


def test_one_variable_every_value_of_which_an_arm_tests(tmp_path: Path
                                                        ) -> None:
    out, manifest, ledger, _err = extract(tmp_path, (
        ROAD + LEAD + ASK_ROAD + '    "Off you go."\n'
        '    if road == "hill":\n        jump hill\n'
        '    elif road == "lake":\n        jump lake\n' + ENDS))
    assert routes(manifest) == [(HILL, "continue"), (LAKE, "continue")]
    assert left_out(ledger) == [(
        "game/script.rpy:13", "every choice it follows gives road a value "
        "an arm takes")]
    assert "likelyDeadEnds" not in ledger
    check_folder(tmp_path, out, manifest)


def test_one_variable_no_choice_decides(tmp_path: Path) -> None:
    """The default is one of the values: a roll parts who picks a road."""
    out, manifest, ledger, _err = extract(tmp_path, (
        ROAD + "default dice = 0\n" + LEAD + f"    $ dice = {ROLL}\n"
        '    if dice == 1:\n        "A sign!"\n        $ road = "lake"\n'
        '    "Off you go."\n'
        '    if road == "hill":\n        jump hill\n'
        '    elif road == "lake":\n        jump lake\n' + ENDS))
    assert [line for line, _r in routes(manifest)] == [HILL, LAKE]
    assert [where for where, _why in left_out(ledger)] == [
        "game/script.rpy:11"]
    assert "likelyDeadEnds" not in ledger
    check_folder(tmp_path, out, manifest)


SKY = 'default sky = "clear"\n'
ASK_SKY = menu("The sky?", ("Clear", '$ sky = "clear"'),
               ("Grey", '$ sky = "grey"'))
BOTH = (
    '    if road == "hill" and sky == "clear":\n'
    '        "The view is long."\n        jump hill\n'
    '    elif road == "hill" and sky == "grey":\n'
    '        "Fog on the path."\n        jump hill\n'
    '    elif road == "lake" and sky == "clear":\n'
    '        "The water shines."\n        jump lake\n')
FOURTH = ('    elif sky == "grey" and road == "lake":\n'
          '        "Rain on the water."\n        jump lake\n')
TWO = ROAD + SKY + LEAD + ASK_ROAD + ASK_SKY + '    "Off you go."\n'


def test_two_variables_every_combination_of_which_an_arm_tests(
        tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(tmp_path, TWO + BOTH + FOURTH
                                          + ENDS)
    assert len(routes(manifest)) == 4
    assert {result for _line, result in routes(manifest)} == {"continue"}
    assert not any(text.startswith("(") for text in texts(manifest))
    assert left_out(ledger) == [(
        "game/script.rpy:21", "each of the 4 combinations of values the "
        "script gives road and sky takes an arm")]
    assert "likelyDeadEnds" not in ledger
    check_folder(tmp_path, out, manifest)


COUNTER = {
    # Every number of courage, and both values of the flag.
    "covered": ('courage < 2', True),
    # Courage may be 2: the flag not set takes no arm.
    "left": ('courage < 1', False),
}


@pytest.mark.parametrize("name", list(COUNTER))
def test_a_counter_and_a_flag(tmp_path: Path, name: str) -> None:
    second, covered = COUNTER[name]
    out, manifest, ledger, _err = extract(tmp_path, (
        "default courage = 0\ndefault rope = False\n" + LEAD
        + menu("Practise?", ("Jump", "$ courage += 1"),
               ("Rest", "$ courage += 0"))
        + menu("Pack it?", ("Pack", "$ rope = True"),
               ("Leave", "$ rope = False"))
        + menu("Again?", ("Once more", "$ courage += 1"),
               ("Enough", "$ courage += 0")) + '    "Off you go."\n'
        '    if courage >= 1 and rope:\n        "Up the cliff."\n'
        f'    elif {second}:\n        "Round by the road."\n'
        '    elif courage >= 2:\n        "Up with bare hands."\n'
        + ENDS))
    assert len(left_out(ledger)) == covered
    assert len(dead_ends(ledger)) == (not covered)
    check_folder(tmp_path, out, manifest)


def test_a_chain_one_arm_of_which_every_value_takes_is_read_in_line(
        tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(tmp_path, (
        ROAD + LEAD + ASK_ROAD + '    "Off you go."\n'
        '    if road == "hill" or road == "lake":\n        "On foot."\n'
        '    "Later."\n    return\n'))
    assert len(manifest["branches"]) == 1
    assert texts(manifest)[-3:] == ["Off you go.", "On foot.", "Later."]
    assert left_out(ledger) == [(
        "game/script.rpy:13", "each of the 2 values the script gives road "
        "takes an arm")]
    check_folder(tmp_path, out, manifest)


# --- a case left over --------------------------------------------------------

def test_a_case_left_over_that_goes_on_is_an_ordinary_route(tmp_path: Path
                                                            ) -> None:
    out, manifest, ledger, _err = extract(tmp_path, (
        TWO + BOTH.replace("        jump hill\n", "")
        .replace("        jump lake\n", "") + '    "Later."\n    return\n'))
    assert routes(manifest)[-1] == ("(Otherwise)", "continue")
    assert decision_shape(manifest)["continueAt"] == "Later."
    assert left_out(ledger) == []
    assert "likelyDeadEnds" not in ledger
    check_folder(tmp_path, out, manifest)


def test_a_case_left_over_with_lines_of_its_own_is_no_dead_end(
        tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(tmp_path, (
        TWO + BOTH + '    "You stay in."\n' + ENDS))
    assert routes(manifest)[-1] == ("You stay in.", "ending")
    assert "likelyDeadEnds" not in ledger
    check_folder(tmp_path, out, manifest)


def test_a_case_left_over_that_ends_the_story_is_a_likely_dead_end(
        tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(tmp_path, TWO + BOTH + ENDS)
    decision = manifest["branches"][-1]
    assert routes(manifest)[-1] == ("(Otherwise)", "ending")
    assert left_out(ledger) == []
    assert ledger["likelyDeadEnds"] == [{
        "decision": decision["id"], "route": decision["routes"][-1]["id"],
        "label": "Otherwise", "source": "game/script.rpy:21",
        "condition": ['if road == "hill" and sky == "clear":',
                      'elif road == "hill" and sky == "grey":',
                      'elif road == "lake" and sky == "clear":'],
        "why": "road 'lake' and sky 'grey' would take no arm"}]
    assert condition_summary(ledger["conditions"], 1) == [
        "conditions: 1 decision from if chains (follows 0, ranges 0, "
        "words 1); likely dead ends: 1"]
    check_folder(tmp_path, out, manifest)


def test_a_story_read_in_file_order_shows_no_dead_end(tmp_path: Path
                                                      ) -> None:
    """With no `label start` no walk says where the story ends."""
    _out, manifest, ledger, _err = extract(tmp_path, (
        TWO + BOTH + ENDS).replace("label start:", "label opening:"))
    assert routes(manifest)[-1] == ("(Otherwise)", "ending")
    assert "likelyDeadEnds" not in ledger


UNSEEN = {
    "roll": ("", f"$ sky = {ROLL}", "sky is set from a call to "
             "renpy.random.randint at game/script.rpy:"),
    "python": ("init python:\n    def turn():\n        global sky\n"
               "        sky = read_the_sky()\n", "$ turn()",
               "sky is set in Python code at game/script.rpy:"),
    "input": ("", '$ sky = renpy.input("The sky?")',
              "sky is set from a call to renpy.input at game/script.rpy:"),
    "persistent": ("", "$ sky = persistent.sky", "sky is set from another "
                   "variable (persistent.sky) at game/script.rpy:"),
    "screen": ("screen skies():\n    textbutton \"Grey\" action "
               "SetVariable(\"sky\", \"grey\")\n", "show screen skies",
               "sky is set by a screen action at game/script.rpy:"),
}


@pytest.mark.parametrize("how", list(UNSEEN))
def test_a_value_set_by_code_the_converter_cannot_follow(tmp_path: Path,
                                                         how: str) -> None:
    """Every value it sees takes an arm; another may be given."""
    before, line, why = UNSEEN[how]
    out, manifest, ledger, _err = extract(tmp_path, (
        ROAD + SKY + before + LEAD + f"    {line}\n" + '    "Off you go."\n'
        '    if sky == "clear":\n        jump hill\n'
        '    elif sky == "grey":\n        jump lake\n' + ENDS))
    assert routes(manifest)[-1][1] == "ending"
    assert left_out(ledger) == []
    (got,) = dead_ends(ledger)
    assert got.startswith(why)
    check_folder(tmp_path, out, manifest)


def test_two_variables_one_set_by_python(tmp_path: Path) -> None:
    """A test named whole is read though Python sets a value of it, but
    the converter does not follow the code."""
    out, manifest, ledger, _err = extract(tmp_path, (
        "init python:\n    def turn():\n        global sky\n"
        "        sky = \"grey\"\n" + TWO + "    $ turn()\n" + BOTH + FOURTH
        + ENDS))
    assert routes(manifest)[-1] == ("(Otherwise)", "ending")
    assert left_out(ledger) == []
    assert dead_ends(ledger) == [
        "sky is set in Python code at game/script.rpy:4"]
    check_folder(tmp_path, out, manifest)


BY_NAME = {
    # The label hands the name to a function that sets it.
    "handed": ("init python:\n    def turn(name, value):\n"
               "        setattr(store, name, value)\n",
               '$ turn("sky", read_the_sky())', 5),
    # The name is a keyword of a function that takes any.
    "keyword": ("init python:\n    def turn(**values):\n"
                "        for name in values:\n"
                "            globals()[name] = values[name]\n",
                '$ turn(sky=read_the_sky())', 6),
    "globals": ("init python:\n    def turn():\n"
                '        globals()["sky"] = read_the_sky()\n', "$ turn()", 5),
    # The name is put together: it may be any variable's.
    "built": ("init python:\n    def turn(part):\n"
              '        setattr(store, "s" + part, 3)\n', '$ turn("ky")', 5),
    "exec": ("init python:\n    def turn(line):\n        exec(line)\n",
             '$ turn("sky = 3")', 5),
    "bar": ("screen skies():\n    bar value VariableValue(\"sky\", 3)\n", "",
            4),
    "walrus": ("", "$ dice = len(sky := read_the_sky())", 11),
}


@pytest.mark.parametrize("chain", ["one", "two"])
@pytest.mark.parametrize("how", list(BY_NAME))
def test_a_value_set_by_the_variables_name(tmp_path: Path, how: str,
                                           chain: str) -> None:
    """Python that sets a variable by its name gives it any value."""
    before, line, at = BY_NAME[how]
    anyone = how in ("built", "exec")
    arms = BOTH + FOURTH if chain == "two" else (
        '    if sky == "clear":\n        "The view is long."\n'
        '        jump hill\n'
        '    elif sky == "grey":\n        "Fog on the path."\n'
        '        jump lake\n')
    out, manifest, ledger, _err = extract(tmp_path, (
        ROAD + SKY + before + LEAD + f"    $ dice = {ROLL}\n"
        '    if dice == 1:\n        "A cloud!"\n        $ sky = "grey"\n'
        '        $ road = "lake"\n' + (f"    {line}\n" if line else "")
        + '    "Off you go."\n' + arms + ENDS))
    if anyone and chain == "one":
        # Too little to say that it is this variable.
        assert len(left_out(ledger)) == 1
        return
    assert left_out(ledger) == []
    assert dead_ends(ledger) == [
        f"{'road' if anyone else 'sky'} may be set by its name at "
        f"game/script.rpy:{at}"]
    check_folder(tmp_path, out, manifest)


OTHERS = {
    # The game sets others by name: this one's name is never handed.
    "handed": ("init python:\n    def turn(name, value):\n"
               "        setattr(store, name, value)\n", '$ turn("mood", 3)'),
    # A keyword of a function that names what it takes.
    "keyword": ("init python:\n    def turn(name, value):\n"
                "        setattr(store, name, value)\n"
                "    def note(sky):\n        return sky\n",
                "$ note(sky=3)"),
    # The screen's line has its own name in quotes, a persistent field's;
    # what the story calls "sky" elsewhere is a picture.
    "written": ('screen skies():\n    textbutton "Grey" action '
                'SetVariable("persistent.seen", True)\n',
                '$ renpy.show("sky")'),
}


@pytest.mark.parametrize("how", list(OTHERS))
def test_other_variables_set_by_name_keep_no_case(tmp_path: Path, how: str
                                                  ) -> None:
    before, line = OTHERS[how]
    _out, _manifest, ledger, _err = extract(tmp_path, (
        before + TWO + f"    {line}\n" + BOTH + FOURTH + ENDS))
    assert len(left_out(ledger)) == 1


# --- a case left over that a choice takes ------------------------------------

THREE = ('default road = "hill"\n' + LEAD + menu(
    "Which way?", ("Up", '$ road = "hill"'), ("Over", '$ road = "lake"'),
    ("Home", '$ road = "none"')) + '    "Off you go."\n'
    '    if road == "hill":\n        jump hill\n'
    '    elif road == "lake":\n        jump lake\n')


def test_a_choice_no_arm_tests_whose_story_ends_there(tmp_path: Path
                                                      ) -> None:
    """Its readers end at the test: they do not go on with the others."""
    out, manifest, ledger, _err = extract(tmp_path, THREE + ENDS)
    shape = decision_shape(manifest)
    assert shape["follows"] == 0
    assert [(r[1], r[3], r[4]) for r in shape["routes"]] == [
        (HILL, "continue", ["Up"]), (LAKE, "continue", ["Over"]),
        ("(If you chose: Home)", "ending", ["Home"])]
    assert shape["continueAt"] == LAST
    assert dead_ends(ledger) == [
        "the choice 'Home' gives road a value no arm tests"]
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("on, result", [("return", "ending"),
                                        ("jump home", "continue")])
def test_a_choice_no_arm_tests_with_lines_after_the_test(
        tmp_path: Path, on: str, result: str) -> None:
    """The lines only that choice comes to are its route."""
    out, manifest, ledger, _err = extract(tmp_path, (
        THREE + f'    "You stay in."\n    {on}\n' + SCENES))
    shape = decision_shape(manifest)
    assert [(r[1], r[3], r[4]) for r in shape["routes"]][-1] == (
        "You stay in.", result, ["Home"])
    assert "likelyDeadEnds" not in ledger
    check_folder(tmp_path, out, manifest)


def test_a_choice_no_arm_tests_that_falls_into_an_arms_scene(tmp_path: Path
                                                             ) -> None:
    out, manifest, _ledger, _err = extract(tmp_path, THREE + SCENES)
    decision = manifest["branches"][-1]
    assert [route.get("then") for route in decision["routes"]] == [
        "shared-hill", None, "shared-hill"]
    check_folder(tmp_path, out, manifest)


def test_a_choice_no_arm_tests_that_goes_on_passes_the_decision(
        tmp_path: Path) -> None:
    """As before: it reads nothing of its own up to where they meet."""
    out, manifest, ledger, _err = extract(tmp_path, THREE + "    jump home\n"
                                          + SCENES)
    assert routes(manifest) == [(HILL, "continue"), (LAKE, "continue")]
    assert "likelyDeadEnds" not in ledger
    check_folder(tmp_path, out, manifest)


# --- kinetic report ----------------------------------------------------------

def test_the_report_lists_likely_dead_ends(tmp_path: Path) -> None:
    out, manifest, ledger, _err = extract(tmp_path, TWO + BOTH + ENDS)
    proc = run_kinetic("report", str(out), "--json")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["likelyDeadEnds"] == \
        ledger["likelyDeadEnds"]
    proc = run_kinetic("report", str(out))
    assert proc.returncode == 0, proc.stderr
    decision = manifest["branches"][-1]
    assert (
        "Likely dead ends: 1\n"
        f"  {decision['id']} at game/script.rpy:21: route "
        f"{decision['routes'][-1]['id']} \"Otherwise\" ends the story with "
        "no line of its own\n"
        "    no else after: if road == \"hill\" and sky == \"clear\": / elif "
        "road == \"hill\" and sky == \"grey\": / elif road == \"lake\" and "
        "sky == \"clear\":\n"
        "    road 'lake' and sky 'grey' would take no arm\n"
    ) in proc.stdout


def test_a_likely_dead_end_keeps_the_previous_folders_ids(tmp_path: Path
                                                          ) -> None:
    """The ledger names the decision and route as the shipped folder does,
    or the report would find no such decision."""
    (tmp_path / "a").mkdir()
    old, manifest, _ledger, _err = extract(tmp_path / "a", TWO + BOTH + ENDS)
    was = manifest["branches"][-1]["id"]
    text = (old / "manifest.json").read_text(encoding="utf-8")
    (old / "manifest.json").write_text(text.replace(f'"{was}"', '"way-out"'),
                                       encoding="utf-8")
    (tmp_path / "b").mkdir()
    _out, manifest, ledger, _err = extract(
        tmp_path / "b", TWO + BOTH + ENDS, "--previous", str(old))
    decision = manifest["branches"][-1]
    assert decision["id"] == "way-out"
    assert [(d["decision"], d["route"]) for d in ledger["likelyDeadEnds"]
            ] == [("way-out", decision["routes"][-1]["id"])]


def test_the_report_of_a_story_without_one(tmp_path: Path) -> None:
    out, _manifest, _ledger, _err = extract(tmp_path, TWO + BOTH + FOURTH
                                            + ENDS)
    proc = run_kinetic("report", str(out), "--json")
    assert json.loads(proc.stdout)["likelyDeadEnds"] == []
    assert "dead end" not in run_kinetic("report", str(out)).stdout
