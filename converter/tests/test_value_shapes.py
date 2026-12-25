"""Values set by a test's own arms, counters and dictionaries
(docs/plan.md Phase 69 item 5b; docs/extracting.md, "Conditions").

A test on a value the arms of an earlier test set, on a counter a menu's
choices raise, or on a part of a dictionary follows the choice that
decides it, or is read in line when every way gives it one arm
(kinetic_extract.choice_values). Each shape has its near miss, which asks
as before. Each case is a synthetic project extracted end to end; the tied
ones are validated and walked to the end as test_jump_menus does.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_choice_values import TEST, lit, menu, tied
from test_conditions import LEAD, condition_reports, decision_shape, extract
from test_jump_menus import check_folder, texts

pytestmark = pytest.mark.browser

LIT, DARK = "The lamp is lit.", "You eat in the dark."
SUPPER = "    jump supper\n"
# A roll of the dice the converter cannot tell: its test asks.
ROLL = "    $ dice = renpy.random.randint(0, 1)\n"
STATE = ("default lamp = False\ndefault dice = 0\ndefault oil = 0\n"
         "default weather = \"dry\"\n" + LEAD)


def chain(*arms: tuple[str, str]) -> str:
    """An `if` chain at a label's level: (its head, its statements)."""
    return "".join(f"    {head}:\n" + "".join(
        f"        {line}\n" for line in body.split("\n"))
        for head, body in arms)


def test_of(test: str) -> str:
    return TEST.replace("if lamp:", f"if {test}:")


test_of.__test__ = False   # type: ignore[attr-defined]


def labels(manifest: dict, index: int = -1) -> list[str]:
    return [route["label"] for route in manifest["branches"][index]["routes"]]


def never(ledger: dict) -> list[str]:
    """Why each arm left out as never taken is."""
    start, end = "if arm never taken: ", "; its lines left out"
    return [r["reason"][len(start):-len(end)] for r in ledger["report"]
            if r["reason"].startswith(start)]


def asks(manifest: dict) -> bool:
    shape = decision_shape(manifest)
    return shape["follows"] is None and [r[1] for r in shape["routes"]] == [
        LIT, DARK]


# --- values the arms of a test set -------------------------------------------

def test_a_value_every_arm_sets_alike_is_read_in_line(tmp_path: Path
                                                      ) -> None:
    out, manifest, ledger, _err = extract(tmp_path, (
        STATE + ROLL
        + chain(("if dice == 1", '"The wind drops."\n$ lamp = True'),
                ("else", '$ lamp = True\n"The wind is up."'))
        + '    "You strike a match."\n' + SUPPER + TEST))
    assert len(manifest["branches"]) == 1
    assert LIT in texts(manifest) and DARK not in texts(manifest)
    assert never(ledger) == [
        "no value lamp has on a way to the test takes it"]
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


ARMS = {
    # Each arm sets it.
    "each-arm": chain(("if weather == \"wet\"",
                       '"You fetch the oil."\n$ lamp = True'),
                      ("else", '"You save the oil."\n$ lamp = False')),
    # The other arm leaves the value from before.
    "one-arm": chain(("if weather == \"wet\"",
                      '"You fetch the oil."\n$ lamp = True')),
    # The arm's scene does.
    "a-call": chain(("if weather == \"wet\"", "call shed")),
    # An arm that reads nothing: no decision at all.
    "no-line": chain(("if weather == \"wet\"", "$ lamp = True")),
}


@pytest.mark.parametrize("shape", list(ARMS))
def test_a_value_an_arm_sets_follows_the_choice_the_arm_follows(
        tmp_path: Path, shape: str) -> None:
    out, manifest, ledger, _err = extract(tmp_path, (
        STATE + menu('$ weather = "wet"\n"It rains."',
                     '$ weather = "dry"\n"The sun is out."',
                     "What of the sky?", ("Rain", "Sun"))
        + '    "You go in."\n' + ARMS[shape] + '    "You sit."\n' + SUPPER
        + TEST
        + 'label shed:\n    "The shed is damp."\n    $ lamp = True\n'
          '    return\n'))
    assert decision_shape(manifest)["follows"] == 0
    assert tied(manifest) == lit(["Rain"], ["Sun"])
    assert ledger["conditions"][-1]["kind"] == "follows"
    check_folder(tmp_path, out, manifest)


def test_a_value_an_arm_the_reader_picks_sets_follows_that_test(
        tmp_path: Path) -> None:
    """The roll's test asks; the one on what its arms set does not."""
    out, manifest, ledger, _err = extract(tmp_path, (
        STATE + ROLL
        + chain(("if dice == 1", '"The wind drops."\n$ lamp = True'),
                ("else", '"The wind is up."'))
        + '    "You go in."\n' + SUPPER + TEST))
    first, second = manifest["branches"]
    assert "follows" not in first
    assert second["follows"] == first["id"]
    assert [r["when"] for r in second["routes"]] == [
        [first["routes"][0]["id"]], [first["routes"][1]["id"]]]
    assert labels(manifest) == ["lamp is set", "lamp is not set"]
    assert ledger["conditions"][-1]["kind"] == "follows"
    check_folder(tmp_path, out, manifest)


def test_a_value_two_tests_the_reader_picks_set_asks(tmp_path: Path) -> None:
    """Neither test alone decides it."""
    one = chain(("if dice == 1", '"The wind drops."\n$ lamp = True'),
                ("else", '"The wind is up."'))
    out, manifest, _ledger, _err = extract(tmp_path, (
        STATE + ROLL + one + '    "You wait."\n' + ROLL
        + one.replace("wind", "rain") + '    "You go in."\n' + SUPPER
        + TEST))
    assert len(manifest["branches"]) == 3
    assert asks(manifest)
    check_folder(tmp_path, out, manifest)


def test_an_arm_that_leaves_two_values_asks(tmp_path: Path) -> None:
    """Another roll inside the arm sets it or does not: neither test
    alone decides it."""
    out, manifest, _ledger, _err = extract(tmp_path, (
        STATE + ROLL + "    $ gust = renpy.random.randint(0, 1)\n"
        + chain(("if dice == 1", 'if gust == 1:\n    "It gusts."\n'
                                 '    $ lamp = True\nelse:\n'
                                 '    "The air is still."\n"The wind drops."'),
                ("else", '"The wind is up."'))
        + '    "You go in."\n' + SUPPER + TEST))
    assert len(manifest["branches"]) == 3
    assert asks(manifest)
    check_folder(tmp_path, out, manifest)


# --- counters ----------------------------------------------------------------

POUR = menu('$ oil += 2\n"You pour."', '$ oil += 1\n"You drip."')


@pytest.mark.parametrize(("test", "pour_first"), [
    ("oil == 2", True), ("oil != 2", False), ("oil < 2", False),
    ("oil <= 1", False), ("oil > 1", True), ("oil >= 2", True),
    ("1 < oil", True)])
def test_a_counter_one_menu_raises_follows_it(
        tmp_path: Path, test: str, pour_first: bool) -> None:
    out, manifest, ledger, _err = extract(
        tmp_path, STATE + POUR + SUPPER + test_of(test))
    assert tied(manifest) == lit(*(
        [["Fill it"], ["Leave it"]] if pour_first
        else [["Leave it"], ["Fill it"]]))
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


COUNTED = {
    "as-a-flag": (menu('$ oil += 1\n"You pour."', '"You sit down."'),
                  "oil"),
    "written-out": (menu('$ oil = oil + 1\n"You pour."',
                         '"You sit down."'), "oil >= 1"),
    "lowered": ("    $ oil = 5\n"
                + menu('$ oil -= 1\n"You spill."', '"You sit down."'),
                "oil == 4"),
    "raised-before": ("    $ oil += 3\n" + menu(
        '$ oil += 1\n"You pour."', '"You sit down."'), "oil > 3"),
    "in-its-scene": (menu("call shed", '"You sit down."'), "oil == 1"),
}


@pytest.mark.parametrize("shape", list(COUNTED))
def test_a_counter_raised_in_each_way(tmp_path: Path, shape: str) -> None:
    before, test = COUNTED[shape]
    shed = ('label shed:\n    "The shed is damp."\n    $ oil += 1\n'
            '    return\n') if "call shed" in before else ""
    out, manifest, _ledger, _err = extract(
        tmp_path, STATE + before + SUPPER + test_of(test) + shed)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    check_folder(tmp_path, out, manifest)


TWICE = (menu('$ oil += 1\n"You pour."', '"You sit down."')
         + '    "An hour later."\n'
         + menu('$ oil += 5\n"You empty the can."', '"You wait."',
                "It gutters.", ("Top it up", "Let it be")))


def test_two_menus_raise_it_and_one_alone_decides(tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, STATE + TWICE + SUPPER + test_of("oil >= 5"))
    assert decision_shape(manifest)["follows"] == 1
    assert tied(manifest) == lit(["Top it up"], ["Let it be"])
    check_folder(tmp_path, out, manifest)


def test_two_menus_raise_it_and_neither_alone_decides(tmp_path: Path
                                                      ) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, STATE + TWICE + SUPPER + test_of("oil >= 1"))
    assert asks(manifest)
    assert labels(manifest) == ["oil 1 or more", "oil under 1"]
    check_folder(tmp_path, out, manifest)


def test_a_counter_a_loop_raises_asks(tmp_path: Path) -> None:
    """The menu may be read again, the counter raised each time."""
    out, manifest, _ledger, _err = extract(tmp_path, (
        STATE + "label again:\n" + menu(
            '$ oil += 1\n"You pour."\njump again', '"You sit down."')
        + SUPPER + test_of("oil >= 2")))
    assert asks(manifest)


@pytest.mark.parametrize("line", [
    "    $ oil += renpy.random.randint(0, 3)\n", "    $ oil *= 2\n"])
def test_a_counter_a_line_the_converter_cannot_read_changes_asks(
        tmp_path: Path, line: str) -> None:
    _out, manifest, _ledger, _err = extract(tmp_path, (
        STATE + line + '    "You look in the can."\n' + POUR + SUPPER
        + test_of("oil >= 2")))
    assert asks(manifest)


def test_a_counter_a_scene_never_reached_raises_asks(tmp_path: Path) -> None:
    """The menu decides the test on the ways the converter sees, but the
    attic raises it too, and may be reached some way it does not read."""
    _out, manifest, _ledger, _err = extract(tmp_path, (
        STATE + POUR + SUPPER + test_of("oil >= 2")
        + 'label attic:\n    "The attic is dry."\n    $ oil += 2\n'
          '    return\n'))
    assert asks(manifest)


# --- parts of a dictionary ---------------------------------------------------

DICT = 'default jars = {"oil": 0, "lit": False}\ndefault which = "lit"\n' \
    + STATE
PARTS = {
    "set": ('$ jars["lit"] = True', 'jars["lit"]'),
    "single-quoted": ("$ jars['lit'] = True", 'jars["lit"]'),
    "updated": ('$ jars.update({"lit": True})', 'jars["lit"]'),
    "updated-by-name": ("$ jars.update(lit=True)", 'jars["lit"]'),
    "got": ('$ jars["lit"] = True', 'jars.get("lit")'),
    "got-with-another": ('$ jars["lit"] = True', 'jars.get("lit", False)'),
    "a-key-it-lacks": ('$ jars["full"] = True', 'jars.get("full", False)'),
    "raised": ('$ jars["oil"] += 2', 'jars["oil"] >= 2'),
    "raised-by-get": ('$ jars["rags"] = jars.get("rags", 0) + 1',
                      'jars.get("rags", 0) == 1'),
}


@pytest.mark.parametrize("shape", list(PARTS))
def test_a_dictionarys_part_is_a_variable_of_its_own(
        tmp_path: Path, shape: str) -> None:
    line, test = PARTS[shape]
    out, manifest, ledger, _err = extract(tmp_path, (
        DICT + menu(line + '\n"You pour."', '"You sit down."')
        + '    $ jars["wick"] = 3\n' + SUPPER + test_of(test)))
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


UNKNOWN_FROM = {
    "set-whole": '$ jars = dict(lit=True)',
    "a-computed-key": "$ jars[which] = True",
    "a-function": "$ tidy(jars)",
    "another-name": "$ shelf = jars",
    "a-method": "$ jars.clear()",
}
TIDY = ("init python:\n    def tidy(them):\n"
        "        them[\"lit\"] = not them[\"lit\"]\n")


@pytest.mark.parametrize("shape", list(UNKNOWN_FROM))
def test_a_dictionary_changed_as_a_whole_asks_from_there_on(
        tmp_path: Path, shape: str) -> None:
    """The same test before the line follows the menu; after it, it asks,
    also once a line sets the part again."""
    before = chain(('if jars["lit"]', '"It glows."'), ("else", '"It is out."'))
    script = (DICT + TIDY + "default shelf = {}\n").replace(LEAD, "") + LEAD
    out, manifest, _ledger, _err = extract(tmp_path, (
        script + menu('$ jars["lit"] = True\n"You pour."', '"You sit down."')
        + '    "You look."\n' + before + '    "You wait."\n'
        + f"    {UNKNOWN_FROM[shape]}\n" + SUPPER + test_of('jars["lit"]')))
    assert decision_shape(manifest, 1)["follows"] == 0
    assert asks(manifest)
    check_folder(tmp_path, out, manifest)


# --- values the game never gives ---------------------------------------------

HOURS = ("label again:\n" + menu('$ oil += 2\n"You pour."\njump again',
                                 '"You sit down."') + SUPPER)


def three(first: str, second: str) -> str:
    return TEST.replace("if lamp:", f"if {first}:").replace(
        "    else:\n",
        f'    elif {second}:\n        "It smokes."\n    else:\n')


@pytest.mark.parametrize(("first", "second"), [
    ("oil >= 2", "oil < 0"),   # nothing lowers it
    ("oil >= 2", "oil == 1"),  # it goes by twos
])
def test_an_arm_no_value_of_the_game_takes_is_not_offered(
        tmp_path: Path, first: str, second: str) -> None:
    out, manifest, ledger, _err = extract(
        tmp_path, STATE + HOURS + three(first, second))
    assert asks(manifest)
    assert "It smokes." not in texts(manifest)
    assert never(ledger) == ["no value the game gives oil takes it"]


@pytest.mark.parametrize("more", [
    # A function, a screen's button and a line that lowers it.
    "init python:\n    def spill():\n        global oil\n"
    "        oil = -1\n",
    'screen can():\n    textbutton "Spill" action SetVariable("oil", 1)\n',
    "label spill:\n    $ oil -= 1\n    return\n"])
def test_an_arm_some_value_may_take_is_offered(tmp_path: Path, more: str
                                               ) -> None:
    _out, manifest, ledger, _err = extract(
        tmp_path, STATE + HOURS + three("oil >= 2", "oil < 0") + more)
    assert [r[1] for r in decision_shape(manifest)["routes"]] == [
        LIT, "It smokes.", DARK]
    assert condition_reports(ledger) == []


# --- the plays that hold the older rule's ties -------------------------------

AGAIN = ("    jump again\nlabel again:\n"
         + menu("$ lamp = True\n\"You pour.\"", '"You sit down."'))


def test_a_play_raises_a_counter_written_out(tmp_path: Path) -> None:
    """An arm no play takes sends the story back to the menu, where a
    choice that sets nothing would keep an earlier pick: the tie stays."""
    out, manifest, _ledger, _err = extract(tmp_path, (
        STATE + AGAIN + "    $ oil = oil + 1\n"
        + chain(("if oil == 0", '"It is late."\njump again')) + SUPPER
        + TEST))
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    check_folder(tmp_path, out, manifest)


def test_a_play_sets_a_part_of_a_dictionary(tmp_path: Path) -> None:
    """The story comes back to the menu once: filled then left, the lamp is
    lit, so the choice made last does not decide the test."""
    out, manifest, ledger, _err = extract(tmp_path, (
        DICT + AGAIN + '    $ jars["oil"] += 1\n'
        + chain(('if jars["oil"] == 1', '"It is early."\njump again'))
        + SUPPER + TEST))
    assert asks(manifest)
    assert "notChecked" not in ledger["conditions"][-1]
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize(("early", "choice", "test"), [
    ("$ oil += 3", "$ oil += 2", "oil >= 2"),
    ('$ jars["lit"] = True', '$ jars["lit"] = True', 'jars["lit"]')])
def test_a_story_begun_past_a_line_that_sets_it_asks(
        tmp_path: Path, early: str, choice: str, test: str) -> None:
    """Read from the start, every way gives the test one arm; begun at the
    porch, the converter cannot tell what the lines before it set."""
    script = (DICT + f'    {early}\n    "It rains."\n    jump porch\n'
              'label porch:\n    "The porch is dry."\n'
              + menu(f'{choice}\n"You pour."', '"You sit down."')
              + SUPPER + test_of(test))
    _out, manifest, _ledger, _err = extract(tmp_path / "all", script)
    assert len(manifest["branches"]) == 1 and DARK not in texts(manifest)
    _out, manifest, _ledger, _err = extract(
        tmp_path / "porch", script, "--label", "porch")
    assert asks(manifest)
