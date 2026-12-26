"""A test follows the choice behind it, wherever the value was set
(docs/plan.md Phase 69 item 5; docs/extracting.md, "Conditions").

The value may be set in the scene a choice jumps to or calls, at any
depth, anywhere before the choice's ways meet again
(kinetic_extract.choice_values): the decision made from the test follows
that choice and asks nothing. A test the converter cannot tie asks as
before. Each case is a synthetic project extracted end to end; the tied
ones are validated and walked to the end as test_jump_menus does.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from test_conditions import (LEAD, PROMPT, condition_reports, decision_shape,
                             extract)
from test_jump_menus import check_folder, texts

pytestmark = pytest.mark.browser

# The test every story here ends in, and what it is laid out as.
TEST = ('label supper:\n'
        '    "Supper."\n'
        '    if lamp:\n'
        '        "The lamp is lit."\n'
        '    else:\n'
        '        "You eat in the dark."\n'
        '    "Good night."\n'
        '    return\n')


def tied(manifest: dict, index: int = -1) -> list[tuple[str, Any]] | None:
    """Each route's (first line, its `when`) of a decision that follows
    another; None for one that asks."""
    shape = decision_shape(manifest, index)
    if shape["follows"] is None:
        return None
    return [(first, when) for _label, first, _last, _result, when
            in shape["routes"]]


def lit(yes: list[Any], no: list[Any]) -> list[tuple[str, Any]]:
    return [("The lamp is lit.", yes), ("You eat in the dark.", no)]


def menu(first: str, second: str, caption: str = "The oil is low.",
         names: tuple[str, str] = ("Fill it", "Leave it")) -> str:
    """A menu of two choices, each with its block's statements."""
    def block(body: str) -> str:
        return "".join(f"            {line}\n" for line in body.split("\n"))
    return (f'    menu "{caption}":\n        "{names[0]}":\n{block(first)}'
            f'        "{names[1]}":\n{block(second)}')


# --- a value set past the choice's own block ---------------------------------

SCENES = {
    # The scene the choice jumps to sets it.
    "jump": menu('jump shed', '"You sit down."\njump supper')
    + 'label shed:\n    "The shed smells of oil."\n    $ lamp = True\n'
      '    "You pour."\n    jump supper\n',
    # The scene it calls does.
    "call": menu('call shed', '"You sit down."') + '    jump supper\n'
    'label shed:\n    "The shed smells of oil."\n    $ lamp = True\n'
    '    return\n',
    # Two jumps on.
    "jump-two-deep": menu('jump yard', '"You sit down."\njump supper')
    + 'label yard:\n    "The yard is wet."\n    jump shed\n'
      'label shed:\n    "The shed smells of oil."\n    $ lamp = True\n'
      '    jump supper\n',
    # Two calls in.
    "call-two-deep": menu('call yard', '"You sit down."')
    + '    jump supper\n'
      'label yard:\n    "The yard is wet."\n    call shed\n'
      '    "You walk back."\n    return\n'
      'label shed:\n    "The shed smells of oil."\n    $ lamp = True\n'
      '    return\n',
    # The scene first puts it out, as the other choice leaves it, then
    # lights it: the last set on the way wins.
    "reset": menu('jump shed', '"You sit down."\njump supper')
    + 'label shed:\n    $ lamp = False\n    "The shed smells of oil."\n'
      '    $ lamp = True\n    jump supper\n',
    # The scene both choices come to puts it out, and one choice of the
    # two lights it again.
    "set-in-both": menu('$ lamp = False\n"You take the can."\n'
                        '$ lamp = True\njump shed',
                        '"You sit down."\njump supper')
    + 'label shed:\n    "The shed smells of oil."\n    jump supper\n',
}


@pytest.mark.parametrize("shape", list(SCENES))
def test_a_value_set_in_a_scene_of_the_choice(tmp_path: Path,
                                              shape: str) -> None:
    out, manifest, ledger, _err = extract(
        tmp_path, "default lamp = False\n" + LEAD + SCENES[shape] + TEST)
    assert len(manifest["branches"]) == 2, manifest["branches"]
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    assert decision_shape(manifest)["prompt"] == PROMPT
    assert ledger["conditions"][-1]["kind"] == "follows"
    assert condition_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_reset_as_the_story_starts_is_what_the_other_choice_leaves(
        tmp_path: Path) -> None:
    """A line before the menu puts it out; the choice's scene lights it."""
    script = (LEAD + "    $ lamp = False\n" + SCENES["jump"] + TEST)
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    got = ledger["conditions"][-1]["startingValue"]
    assert (got["value"], got["default"]) == (False, None)
    assert len(got["resets"]) == 1
    check_folder(tmp_path, out, manifest)


def test_the_last_set_on_a_way_wins_over_an_earlier_menus(tmp_path: Path
                                                          ) -> None:
    """Two menus in turn set it, the second whatever was picked at the
    first: the test follows the second."""
    script = ("default lamp = False\n" + LEAD
              + menu("$ lamp = True\n\"You pour.\"",
                     "$ lamp = False\n\"You sit down.\"")
              + '    "An hour later."\n'
              + menu("$ lamp = True\n\"It flares.\"",
                     "$ lamp = False\n\"It goes out.\"", "A draught.",
                     ("Shield it", "Let it be"))
              + "    jump supper\n" + TEST)
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 3
    assert decision_shape(manifest)["follows"] == 1
    assert tied(manifest) == lit(["Shield it"], ["Let it be"])
    check_folder(tmp_path, out, manifest)


# --- what ties to no choice ---------------------------------------------------

def asks(manifest: dict) -> bool:
    return tied(manifest) is None and decision_shape(manifest)["routes"][0][
        1] == "The lamp is lit."


def read_lit(manifest: dict) -> bool:
    """Whether the test is read in line, the lamp lit on every way
    (docs/plan.md Phase 69 item 5e)."""
    return len(manifest["branches"]) == 1 \
        and "The lamp is lit." in texts(manifest) \
        and "You eat in the dark." not in texts(manifest)


def test_a_value_set_after_the_ways_meet_is_not_the_choices(tmp_path: Path
                                                            ) -> None:
    script = ("default lamp = False\n" + LEAD
              + menu('"You pour."', '"You sit down."')
              + '    "Dusk."\n    $ lamp = True\n    jump supper\n' + TEST)
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert read_lit(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_set_the_ways_pass_after_a_choice_is_not_the_choices(
        tmp_path: Path) -> None:
    """The choice's scene sets it, and then a line every way passes."""
    script = ("default lamp = False\n" + LEAD + SCENES["jump"]
              + TEST.replace('    "Supper."\n',
                             '    "Supper."\n    $ lamp = True\n'))
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert read_lit(manifest)


def test_two_ways_of_one_route_that_set_it_differently_ask(tmp_path: Path
                                                           ) -> None:
    """A test on another value inside the choice's scene decides it: the
    choice alone does not say."""
    script = ("default lamp = False\ndefault rain = 0\n" + LEAD
              + "    $ rain += renpy.random.randint(0, 1)\n"
              + menu('jump shed', '"You sit down."\njump supper')
              + 'label shed:\n    "The shed smells of oil."\n'
                '    if rain > 0:\n        "The can is wet."\n'
                '        jump supper\n'
                '    $ lamp = True\n    "You pour."\n    jump supper\n'
              + TEST)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert asks(manifest)


def test_two_ways_an_inner_choice_decides_follow_it(tmp_path: Path) -> None:
    """The choice's scene asks again, and that choice's scenes set it: a
    path through the choice inside the route."""
    script = ("default lamp = False\n" + LEAD
              + menu('jump shed', '"You sit down."\njump supper')
              + 'label shed:\n    "The shed smells of oil."\n'
              + menu('jump pour', '"You put it back."\njump supper',
                     "A full can.", ("Pour", "Put it back"))
              + 'label pour:\n    "You pour."\n    $ lamp = True\n'
                '    jump supper\n' + TEST)
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 3
    assert tied(manifest) == lit([("Fill it", "Pour")],
                                 [("Fill it", "Put it back"), "Leave it"])
    assert len(ledger["conditions"][-1]["followsThrough"]) == 1
    check_folder(tmp_path, out, manifest)


# --- a menu reached from the test's own scene --------------------------------

ASK = ('label ask:\n    "The oil is low."\n'
       + menu('jump shed', '"You sit down."\njump {back}')
       + 'label shed:\n    "The shed smells of oil."\n    $ lamp = True\n'
         '    jump {back}\n')


def test_a_menu_the_tests_scene_calls(tmp_path: Path) -> None:
    script = ("default lamp = False\n" + LEAD + "    jump supper\n"
              + TEST.replace('    "Supper."\n',
                             '    "Supper."\n    call ask\n')
              + ASK.format(back="done")
              + 'label done:\n    "That is that."\n    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    check_folder(tmp_path, out, manifest)


def test_a_menu_the_tests_scene_jumps_to(tmp_path: Path) -> None:
    script = ("default lamp = False\n" + LEAD + "    jump supper\n"
              + TEST.replace('    "Supper."\n',
                             '    "Supper."\n    jump ask\n'
                             'label table:\n    "You sit."\n')
              + ASK.format(back="table"))
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    check_folder(tmp_path, out, manifest)


def test_a_menu_some_ways_miss_follows_the_choice_before_it(tmp_path: Path
                                                            ) -> None:
    """A first choice may go to the test past the menu that sets it: that
    choice decides, through the menu inside its route."""
    script = ("default lamp = False\n" + LEAD
              + menu('"You go in."\njump ask', '"You are late."\njump supper',
                     "The door is open.", ("Go in", "Hurry"))
              + ASK.format(back="supper").replace(
                  '"You sit down."\n', '$ lamp = False\n'
                  '            "You sit down."\n')
              + TEST)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit([("Go in", "Fill it")],
                                 [("Go in", "Leave it"), "Hurry"])


def test_a_menu_some_ways_miss_by_no_choice_asks(tmp_path: Path) -> None:
    """The story goes past the menu on a random roll."""
    script = ("default lamp = False\ndefault rain = 0\n" + LEAD
              + "    $ rain += renpy.random.randint(0, 1)\n"
                '    if rain > 0:\n        "Rain."\n        jump supper\n'
                '    "Dry."\n    jump ask\n'
              + ASK.format(back="supper") + TEST)
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert asks(manifest)


# --- replays ------------------------------------------------------------------

REPLAYED = {
    "if": '    if _in_replay:\n        $ lamp = True\n',
    "python": '    python:\n        if _in_replay:\n'
              '            lamp = True\n',
}


@pytest.mark.parametrize("shape", list(REPLAYED))
def test_a_set_only_a_replay_runs_is_ignored(tmp_path: Path, shape: str
                                             ) -> None:
    script = ("default lamp = False\n" + LEAD + SCENES["jump"]
              + TEST.replace('    "Supper."\n',
                             '    "Supper."\n' + REPLAYED[shape]))
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    check_folder(tmp_path, out, manifest)


def test_a_set_in_a_scene_only_a_gallery_plays_is_ignored(tmp_path: Path
                                                          ) -> None:
    script = ("default lamp = False\n" + LEAD + SCENES["jump"] + TEST
              + 'label memory:\n    $ lamp = False\n    "The old lamp."\n'
                '    $ renpy.end_replay()\n    return\n'
                'screen gallery():\n'
                '    textbutton "Lamp" action Replay("memory")\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])


# --- a test before the choice that sets its value -----------------------------

def test_a_test_before_the_choice_takes_the_default(tmp_path: Path) -> None:
    """The story tests it, then asks, and never comes back: the arm of
    the default, in line, and the ledger says so."""
    script = ("default lamp = False\n" + LEAD
              + '    if lamp:\n        "The lamp is lit."\n    else:\n'
                '        "You eat in the dark."\n    "Now, the oil."\n'
              + menu("$ lamp = True\n\"You pour.\"", '"You sit down."')
              + '    "Good night."\n    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert len(manifest["branches"]) == 1
    assert "You eat in the dark." in texts(manifest)
    assert "The lamp is lit." not in texts(manifest)
    assert "conditions" not in ledger
    record, = [n for n in ledger["branchDetection"]
               if n["result"] == "skipped"]
    assert record["reason"] == (
        "the story comes to it before any choice that sets lamp: its "
        "default at game/script.rpy:1 takes one arm (else:), read in line")
    assert [r["reason"] for r in ledger["report"]
            if r["reason"].startswith("if arm")] == [
        "if arm never taken: the story comes to the test before any choice "
        "that sets lamp, which has its default at game/script.rpy:1; its "
        "lines left out"]
    check_folder(tmp_path, out, manifest)


def test_a_test_the_story_comes_back_to_after_the_choice_asks(
        tmp_path: Path) -> None:
    """The first time round it reads the default, later the choice: both
    arms are kept."""
    script = ("default lamp = False\n" + LEAD + "    jump evening\n"
              'label evening:\n    "Evening."\n'
              '    if lamp:\n        "The lamp is lit."\n    else:\n'
              '        "You eat in the dark."\n    "Now, the oil."\n'
              + menu('$ lamp = True\n"You pour."\njump evening',
                     '"You sit down."\nreturn'))
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert {"The lamp is lit.", "You eat in the dark."} <= set(
        texts(manifest))


def test_a_test_written_before_its_choice_and_played_after_follows(
        tmp_path: Path) -> None:
    """The scene with the test stands first in the file; the story comes
    to it from the choice."""
    script = ("default lamp = False\n" + TEST + LEAD + SCENES["jump"])
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert tied(manifest) == lit(["Fill it"], ["Leave it"])
    check_folder(tmp_path, out, manifest)


def test_a_choice_the_story_ends_at_takes_no_arm(tmp_path: Path) -> None:
    script = ("default lamp = False\n" + LEAD
              + '    menu "The oil is low.":\n'
                '        "Fill it":\n            jump shed\n'
                '        "Leave it":\n            "You sit down."\n'
                '            jump supper\n'
                '        "Go home":\n            "You go home."\n'
                '            return\n'
                'label shed:\n    "The shed smells of oil."\n'
                '    $ lamp = True\n    jump supper\n' + TEST)
    out, manifest, _ledger, _err = extract(tmp_path, script)
    got = tied(manifest)
    assert got is not None
    assert "Fill it" in got[0][1] and "Leave it" in got[1][1]
    labels = [r[0] for r in decision_shape(manifest)["routes"]]
    assert labels == ["If you chose: Fill it", "If you chose: Leave it"]
    check_folder(tmp_path, out, manifest)


def test_scenes_a_shown_screen_calls_are_each_read_once(tmp_path: Path
                                                        ) -> None:
    """A room's screen calls two scenes the converter reads after the
    story (`Call ("x")`). They may run at any time, but set nothing here:
    the test still follows its choice."""
    script = ("default lamp = False\ndefault warm = False\n" + LEAD
              + SCENES["jump"]
              + TEST.replace("    return\n", "    jump kitchen_room\n")
              + "screen kitchen():\n    if warm:\n"
                '        textbutton "Kettle" action Call ("kettle")\n'
                '    textbutton "Window" action Call ("window")\n'
                '    textbutton "Bed" action Jump("night")\n'
                "label kitchen_room:\n"
                "    $ warm = renpy.random.random() < 0.5\n"
                "    call screen kitchen\n    jump kitchen_room\n"
                'label window:\n    "Snow on the sill."\n    return\n'
                'label kettle:\n    "The kettle sings."\n    return\n'
                'label night:\n    "Night falls."\n    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    (test,) = [b for b in manifest["branches"] if "follows" in b]
    assert {"Snow on the sill.", "The kettle sings."} <= set(texts(manifest))
    assert len(test["routes"]) == 2
