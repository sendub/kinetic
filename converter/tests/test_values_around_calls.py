"""Values around calls (docs/plan.md Phase 69 item 9b; docs/extracting.md,
"Conditions").

A call of a label the scripts do not hold, or of one whose name the
converter cannot tell, may set anything the scripts set: a test after it
asks. A value set from a call (`$ lamp = look()`, a screen's answer) asks
only at the tests the story comes to after that line, and a label's call of
itself, which is not read again, leaves what the label sets unknown. An
early `return` in a label called by a computed name out of a loop goes on
where the story does. Each shape has its near miss. Each case is a synthetic
project extracted end to end; most are validated and walked to the end as
test_jump_menus does.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from test_choice_values import TEST, lit, menu, tied
from test_conditions import decision_shape, extract
from test_jump_menus import check_folder, texts
from test_value_shapes import DARK, LIT, STATE, SUPPER, asks, chain

pytestmark = pytest.mark.browser

OIL = menu('$ lamp = True\n"You pour."', '$ lamp = False\n"You sit down."')
FOLLOWS = lit(["Fill it"], ["Leave it"])
# The same test at the hall, before supper.
HALL = '    "You go in."\n' + chain(("if lamp", '"The hall is bright."'),
             ("else", '"The hall is dim."')) + '    "You go on."\n'
GONE = "    call back_room\n"


def story(between: str, more: str = "", state: str = STATE,
          test: str = TEST) -> str:
    return state + between + SUPPER + test + more


def hall(manifest: dict) -> list[str] | None:
    """The labels of the choices each route of the hall's test follows, in
    order; None when it asks."""
    found = [k for k, _b in enumerate(manifest["branches"])
             if decision_shape(manifest, k)["routes"][0][1]
             == "The hall is bright."]
    assert len(found) == 1
    got = tied(manifest, found[0])
    return None if got is None else [when for _first, when in got]


# --- a label that is not read --------------------------------------------

UNREAD = {
    "missing": GONE,
    "missing-with-arguments": '    call back_room("quietly")\n',
    "computed": '    call expression "back_" + str(dice)\n',
    "python": "    $ renpy.call(\"back_\" + str(dice))\n",
    "in-a-label": "    call porch\n",
    "on-one-way": chain(("if dice == 1", '"A door bangs."\ncall back_room'),
                        ("else", '"All is still."')) + '    "You wait."\n',
}
PORCH = 'label porch:\n    "The porch is cold."\n    call back_room\n' \
    '    return\n'


@pytest.mark.parametrize("shape", list(UNREAD))
def test_a_test_after_a_label_that_is_not_read_asks(tmp_path: Path,
                                                    shape: str) -> None:
    out, manifest, ledger, _err = extract(
        tmp_path, story(OIL + UNREAD[shape], PORCH))
    assert asks(manifest)
    why = ledger["conditions"][-1]["readerPicks"]
    assert why.startswith("lamp may be set by ")
    assert ("whose name is not known" if shape in ("computed", "python")
            else "label back_room, which the scripts do not hold") in why
    check_folder(tmp_path, out, manifest)


KNOWN = {
    # The label is there, and sets something else.
    "held": ("    call porch\n",
             'label porch:\n    "The porch is cold."\n    $ oil = 2\n'
             '    return\n'),
    # A screen whose buttons set something else.
    "screen": ("    call screen board\n",
               'screen board():\n    vbox:\n'
               '        textbutton "Oil" action SetVariable("oil", 2)\n'
               '        textbutton "Go" action Return()\n'),
    # Never called on a way to the test.
    "elsewhere": ("", 'label porch:\n    "The porch is cold."\n' + GONE
                  + '    return\n'),
}


@pytest.mark.parametrize("shape", list(KNOWN))
def test_a_call_that_sets_something_else_changes_nothing(
        tmp_path: Path, shape: str) -> None:
    between, more = KNOWN[shape]
    _out, manifest, _ledger, _err = extract(tmp_path,
                                            story(OIL + between, more))
    assert tied(manifest) == FOLLOWS


def test_a_screen_that_may_set_it_asks(tmp_path: Path) -> None:
    _out, manifest, _ledger, _err = extract(tmp_path, story(
        OIL + "    call screen board\n",
        'screen board():\n    vbox:\n'
        '        textbutton "Lamp" action ToggleVariable("lamp")\n'
        '        textbutton "Go" action Return()\n'))
    assert asks(manifest)


def test_a_value_set_again_after_it_is_known(tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(tmp_path, story(
        OIL + GONE + '    "You find a match."\n    $ lamp = True\n'))
    assert len(manifest["branches"]) == 1
    assert LIT in texts(manifest) and DARK not in texts(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_menu_after_it_decides(tmp_path: Path) -> None:
    _out, manifest, _ledger, _err = extract(
        tmp_path, story("    $ lamp = True\n" + GONE + OIL))
    assert tied(manifest) == FOLLOWS


def test_a_test_before_it_follows_its_menu(tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(tmp_path, story(OIL + HALL + GONE))
    assert hall(manifest) == [["Fill it"], ["Leave it"]]
    assert asks(manifest)
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("lamp", ["define lamp = True\n",
                                  "default lamp = True\n"],
                         ids=["constant", "never-set"])
def test_what_no_line_sets_stays_known(tmp_path: Path, lamp: str) -> None:
    _out, manifest, _ledger, _err = extract(tmp_path, story(
        GONE, state=STATE.replace("default lamp = False\n", lamp)))
    assert "branches" not in manifest or not manifest["branches"]
    assert LIT in texts(manifest) and DARK not in texts(manifest)


def test_a_second_test_after_it_follows_the_first(tmp_path: Path) -> None:
    """Asked once: nothing between the two may set it."""
    _out, manifest, _ledger, _err = extract(tmp_path, story(OIL + GONE + HALL))
    assert hall(manifest) is None
    assert tied(manifest) == lit(["lamp is set"], ["lamp is not set"])


# --- a value set from a call ---------------------------------------------

LOOK = ('init python:\n    def look():\n'
        '        return renpy.random.choice([True, False])\n'
        'screen board():\n    vbox:\n'
        '        textbutton "Light" action Return(True)\n'
        '        textbutton "Dark" action Return(False)\n')
FROM_A_CALL = {
    "function": "    $ lamp = look()\n",
    "screen": '    $ lamp = renpy.call_screen("board")\n',
    "answer": "    call screen board\n    $ lamp = _return\n",
    "block": "    python:\n        lamp = look()\n",
    "label": "    call porch\n",
}
SETS = ('label porch:\n    "The porch is cold."\n    $ lamp = look()\n'
        '    return\n')


@pytest.mark.parametrize("shape", list(FROM_A_CALL))
def test_only_tests_after_it_ask(tmp_path: Path, shape: str) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, story(OIL + HALL + FROM_A_CALL[shape], LOOK + SETS))
    assert hall(manifest) == [["Fill it"], ["Leave it"]]
    assert asks(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_test_before_it_reads_the_default(tmp_path: Path) -> None:
    _out, manifest, _ledger, _err = extract(
        tmp_path, story(HALL + FROM_A_CALL["function"], LOOK))
    assert len(manifest["branches"]) == 1 and asks(manifest)
    assert "The hall is dim." in texts(manifest)
    assert "The hall is bright." not in texts(manifest)


def test_a_value_set_again_after_a_call_is_known(tmp_path: Path) -> None:
    _out, manifest, _ledger, _err = extract(tmp_path, story(
        FROM_A_CALL["function"] + HALL + "    $ lamp = True\n", LOOK))
    assert hall(manifest) is None and len(manifest["branches"]) == 1
    assert LIT in texts(manifest) and DARK not in texts(manifest)


def test_a_test_a_loop_brings_back_past_it_asks(tmp_path: Path) -> None:
    """The hall comes before the line, and after it the next time round."""
    _out, manifest, _ledger, _err = extract(tmp_path, story(
        OIL + "label hall:\n" + HALL + FROM_A_CALL["function"]
        + menu('"Round again."\njump hall', '"That will do."',
               caption="Once more?", names=("Again", "Enough")), LOOK))
    assert hall(manifest) is None
    assert asks(manifest)


# --- a label that calls itself -------------------------------------------

TALK = '''label talk:
    "A neighbour looks in."
    menu:
        "Talk on":
            "You talk on."
            call talk
            "It grows late."
        "Borrow oil":
            $ lamp = True
            "You fill the lamp."
        "Say good night":
            $ lamp = False
            "You say good night."
    return
'''


def test_what_a_label_calling_itself_sets_is_not_known_after_it(
        tmp_path: Path) -> None:
    """The choices of the call inside are not shown again, so none of them
    settles the test."""
    out, manifest, ledger, _err = extract(
        tmp_path, story("    call talk\n", TALK))
    assert asks(manifest)
    assert re.fullmatch(
        r"lamp may be set by the call at game/script\.rpy:\d+ of the label it "
        r"is in", ledger["conditions"][-1]["readerPicks"])
    check_folder(tmp_path, out, manifest)


LOOKS = '''label talk:
    "A neighbour looks in."
    if lamp:
        "The hall is bright."
    else:
        "The hall is dim."
    menu:
        "Talk on":
            $ lamp = True
            "You talk on."
            call talk
        "Say good night":
            "You say good night."
    return
'''


def test_an_answer_given_in_it_says_nothing_after_the_call_inside(
        tmp_path: Path) -> None:
    """A visit's test asks; the one at supper does not follow that answer,
    as "Talk on" changes the lamp after it."""
    _out, manifest, _ledger, _err = extract(tmp_path, story(
        '    call talk\n    "You sweep up."\n    call talk\n', LOOKS))
    inside = [k for k, _b in enumerate(manifest["branches"]) if
              decision_shape(manifest, k)["routes"][0][1]
              == "The hall is bright."]
    assert inside and tied(manifest, inside[-1]) is None
    assert asks(manifest)


def test_what_it_does_not_set_stays_known(tmp_path: Path) -> None:
    _out, manifest, _ledger, _err = extract(tmp_path, story(
        OIL + "    call talk\n", TALK.replace("$ lamp =", "$ oil =")))
    assert tied(manifest) == FOLLOWS


def test_a_value_set_after_it_is_known(tmp_path: Path) -> None:
    _out, manifest, _ledger, _err = extract(
        tmp_path, story("    call talk\n    $ lamp = True\n", TALK))
    assert LIT in texts(manifest) and DARK not in texts(manifest)


# --- an early return in a label a loop calls by its name -----------------

ROUNDS = '''default thing = "none"
default act = "look"
default late = False
init python:
    DOORS = {"shed": "at_shed", "gate": "at_gate"}
    def look():
        global thing, act, late
        thing = renpy.random.choice(["rope", "latch"])
        act = renpy.random.choice(["look", "use"])
        late = renpy.random.choice([True, False])
        return renpy.random.choice(["shed", "gate"])
label start:
    "You take the keys."
    while True:
        $ look_at = DOORS[look()]
        call expression look_at
        if _return == False:
            jump away
label away:
    "You hang up the keys."
    return
label at_shed:
    if thing == "rope":
        if act == "look":
            "A rope hangs here."
            return
        if act == "use":
            if late:
                "It is too dark to tie it."
                return
            "You tie it."
    return
label at_gate:
    "The gate creaks."
    if thing == "latch":
        if act == "look":
            "The latch is stiff."
            return
        "You lift the latch."
    return
'''


def ways(manifest: dict) -> dict[str, tuple[str, str | None]]:
    """Each route's first line -> its result and where its decision goes
    on."""
    found = {}
    for k in range(len(manifest["branches"])):
        shape = decision_shape(manifest, k)
        for route in shape["routes"]:
            found[route[1]] = route[3], shape["continueAt"]
    return found


def test_an_early_return_goes_on_with_the_story(tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(tmp_path, ROUNDS)
    got = ways(manifest)
    for line in ("A rope hangs here.", "It is too dark to tie it.",
                 "You tie it."):
        assert got[line] == ("continue", "The gate creaks."), line
    for line in ("The latch is stiff.", "You lift the latch."):
        assert got[line] == ("continue", "You hang up the keys."), line
    check_folder(tmp_path, out, manifest)


def test_it_reads_as_labels_called_by_their_own_names(tmp_path: Path
                                                      ) -> None:
    """The decisions of the loop are those of the labels called in turn."""
    plain = ROUNDS[:ROUNDS.index("    while True:")] + (
        "    $ look()\n    call at_shed\n    call at_gate\n"
        '    "You hang up the keys."\n    return\n'
    ) + ROUNDS[ROUNDS.index("label at_shed:"):]
    _out, loop, _ledger, _err = extract(tmp_path / "loop", ROUNDS)
    _out, named, _ledger, _err = extract(tmp_path / "named", plain)
    assert ways(loop) == ways(named)


FARM = '''default rain = 0
default place = ""
label start:
    "You wake at the farm."
    $ rain = renpy.random.randint(0, 3)
    $ place = renpy.random.choice(["yard", "market"])
    call expression place
    "You go to bed."
    return
label yard:
    "The yard is muddy."
    menu:
        "What first?"
        "Feed the hens":
            "You feed the hens."
            jump yard
        "Mend the fence":
            "You mend the fence."
            jump porch
        "Walk out":
            "You walk out."
    jump market
label market:
    "The market is busy."
    menu:
        "What now?"
        "Buy a loaf":
            "You buy a loaf."
        "Go home":
            "You go home."
            return
        "Look around":
            "You look around."
            jump market
    if rain == 2:
        jump porch
    jump yard
label porch:
    "You sit on the porch."
    jump yard
'''


def test_scenes_a_route_jumps_to_keep_their_decisions(tmp_path: Path
                                                      ) -> None:
    """A menu with a `return` in its lines that a route jumped to, out of a
    decision whose ways go on inside the scene, does as that one."""
    out, manifest, _ledger, _err = extract(tmp_path, FARM)
    firsts = {tuple(route[1] for route in
                    decision_shape(manifest, k)["routes"])
              for k in range(len(manifest["branches"]))}
    assert {("You feed the hens.", "You mend the fence.", "You walk out."),
            ("You buy a loaf.", "You go home.", "You look around."),
            ("(rain exactly 2)", "(rain under 2 or rain 3 or more)")
            } == firsts
    check_folder(tmp_path, out, manifest)
