"""Scenes reached from several depths (docs/plan.md Phase 69 item 8;
docs/extracting.md, "Cross-linked menus").

A scene that routes of one decision come to, each at a depth of its own, is
laid out once, a shared scene of the innermost decision around every way in,
whether a menu, an `if` chain or a line stands at its head. Before, the walk
read it in the first route that came to it and the choice of every other way
in stayed linear: `choice N (...) rejoins content read at ...`. Each case is
a synthetic project extracted end to end, read choice by choice in Ren'Py's
order (test_straight_after.readings) and walked to its end in the player.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_jump_menus import check_folder, menu_reports, texts
from test_straight_after import AFTER, NEXT, NOT_ONE, ROLL, menu, test
from test_untied_chains import convert, reasons, shown

pytestmark = pytest.mark.browser

PIER = 'label pier:\n    "The pier."\n    return\n'
ONE = "dice exactly 1"


def scene(name: str, *body: str) -> str:
    return f"label {name}:\n" + "".join(body)


def say(*lines: str) -> str:
    return "".join(f'    "{line}"\n' for line in lines)


def go(label: str) -> str:
    return f"    jump {label}\n"


def rejoins(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]
            if "rejoins content" in r["reason"]
            or "comes round again" in r["reason"]]


def once(manifest: dict, *lines: str) -> None:
    """Every line of the story is laid out, none twice."""
    for line in lines:
        assert texts(manifest).count(line) == 1, line


# --- two, three and four ways in ---------------------------------------------

# The yard's head: (its statements, its picks -> what each reads there).
HEADS = {
    "menu": (say("The yard.") + menu(("Dig", '"You dig."'),
                                     ("Rest", '"You rest."')),
             {"Dig": ["The yard.", "You dig."],
              "Rest": ["The yard.", "You rest."]}),
    "line": (say("The yard.") + test(("if dice == 1", '"Rain."'),
                                     ("else", '"Dry."')),
             {ONE: ["The yard.", "Rain."], NOT_ONE: ["The yard.", "Dry."]}),
    # A decision needs an item before it: the converter's own line.
    "chain": (test(("if dice == 1", '"Rain."'), ("else", '"Dry."')),
              {ONE: [NEXT, "Rain."], NOT_ONE: [NEXT, "Dry."]}),
}
IN = {
    # Each way in: the picks to it -> the lines read before it.
    2: {("Out",): ["Out"], ("In", "Window"): ["The hall.", "You climb."]},
    3: {("In", "Cellar", "Hatch"): ["The hall.", "Dark.", "You crawl."]},
    4: {("Up", "dice exactly 2"): ["The loft.", "A rope."]},
}
PAST = {
    2: {("In", "Stay"): ["The hall.", "You stay.", "The pier."]},
    3: {("In", "Cellar", "Sleep"): ["The hall.", "Dark.", "You sleep.",
                                    "The pier."]},
    4: {("Up", "dice under 2 or dice 3 or more"): [
        "The loft.", "No way down.", "The pier."]},
}


def ways_in(ways: int, head: str) -> str:
    out = [("Out", "jump yard"), ("In", '"The hall."\njump hall')]
    if ways > 3:
        out.append(("Up", '"The loft."\njump loft'))
    deeper = ("Cellar", '"Dark."\njump cellar') if ways > 2 \
        else ("Stay", '"You stay."\njump pier')
    return (ROLL + menu(*out)
            + scene("hall", menu(("Window", '"You climb."\njump yard'),
                                 deeper))
            + (scene("cellar", menu(
                ("Hatch", '"You crawl."\njump yard'),
                ("Sleep", '"You sleep."\njump pier'))) if ways > 2 else "")
            + (scene("loft", test(
                ("if dice == 2", '"A rope."\njump yard'),
                ("else", '"No way down."\njump pier'))) if ways > 3 else "")
            + scene("yard", head, say("Dusk."), go("pier")) + PIER)


@pytest.mark.parametrize("head", list(HEADS))
@pytest.mark.parametrize("ways", [2, 3, 4])
def test_a_scene_routes_come_to_at_several_depths(tmp_path: Path, ways: int,
                                                  head: str) -> None:
    body, picks = HEADS[head]
    out, manifest, ledger = convert(tmp_path, ways_in(ways, body), "")
    want = {}
    for n in range(2, ways + 1):
        for way, before in IN[n].items():
            for pick, said in picks.items():
                want[(*way, pick)] = [*before, *said, "Dusk.", "The pier."]
        if n in (max(2, min(ways, 3)), 4):
            want |= PAST[n]
    assert shown(manifest) == want
    assert rejoins(ledger) == []
    once(manifest, "Dusk.", "The pier.", *(
        s for said in picks.values() for s in said))
    first = manifest["branches"][-1]
    assert [s["id"] for s in first["sharedHolding"]] == ["shared-yard"]
    check_folder(tmp_path, out, manifest)


def test_ways_in_from_another_file(tmp_path: Path) -> None:
    body, picks = HEADS["menu"]
    script = ways_in(3, body)
    at = script.index("label cellar:")
    (tmp_path / "proj" / "game").mkdir(parents=True)
    (tmp_path / "proj" / "game" / "lower.rpy").write_text(
        script[at:], encoding="utf-8")
    _out, manifest, ledger = convert(tmp_path, script[:at], "")
    assert rejoins(ledger) == []
    got = shown(manifest)
    assert len(got) == 7
    assert got[("In", "Cellar", "Hatch", "Dig")] == [
        "The hall.", "Dark.", "You crawl.", *picks["Dig"], "Dusk.",
        "The pier."]


def test_a_scene_of_the_innermost_decision_around_its_ways(tmp_path: Path
                                                           ) -> None:
    """Both ways in are choices inside In: the yard is a scene of the
    hall's menu, not of the first."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Out", '"The gate."\njump pier'),
             ("In", '"The hall."\njump hall'))
        + scene("hall", menu(("Window", '"You climb."\njump yard'),
                             ("Cellar", '"Dark."\njump cellar')))
        + scene("cellar", menu(("Hatch", '"You crawl."\njump yard'),
                               ("Sleep", '"You sleep."\njump pier')))
        + scene("yard", HEADS["menu"][0], go("pier")) + PIER), "")
    assert rejoins(ledger) == []
    owners = [b["id"] for b in manifest["branches"] if "sharedHolding" in b]
    assert len(owners) == 1 and owners[0].startswith("menu-hall-")
    assert shown(manifest)[("In", "Cellar", "Hatch", "Dig")] == [
        "The hall.", "Dark.", "You crawl.", "The yard.", "You dig.",
        "The pier."]
    check_folder(tmp_path, out, manifest)


def test_ways_in_after_a_label_come_back_from(tmp_path: Path) -> None:
    """The first menu comes straight after a `return`: what stands between
    is no part of its choices."""
    out, manifest, ledger = convert(tmp_path, (
        "    call kitchen\n" + ways_in(2, HEADS["menu"][0])[len(ROLL):]
        + scene("kitchen", menu(("Brew", '"You brew."'),
                                ("Pour", '"You pour."')), "    return\n")),
        "")
    assert rejoins(ledger) == []
    assert shown(manifest)[("Brew", "In", "Window", "Dig")] == [
        "You brew.", NEXT, "The hall.", "You climb.", "The yard.", "You dig.",
        "Dusk.", "The pier."]
    check_folder(tmp_path, out, manifest)


WHEEL = """
screen wheel(where, long):
    text "Turn it."
    timer long action Jump(where)
"""


def test_a_way_in_past_a_round_of_its_own(tmp_path: Path) -> None:
    """Turn goes round the mill till it is done, coming twice to the slip
    inside that one route: nothing read elsewhere, so the menu around it
    stays a decision, as does the first."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Out", '"The gate."\njump lane'),
             ("In", '"The hall."\njump hall'), ("Up", '"The loft."'))
        + go("pier")
        + scene("hall", menu(("Turn", '"You turn."\njump mill'),
                             ("Stay", '"You stay."\njump step')))
        + scene("mill", "    if turns >= 3 or slips >= 3:\n"
                "        jump step\n"
                "    if slips == 0:\n"
                '        "Flour."\n'
                '        call screen wheel("slip", 4)\n'
                "    if slips == 1:\n"
                '        "More flour."\n'
                '        call screen wheel("slip", 3)\n')
        + scene("slip", "    $ slips += 1\n", go("mill"))
        + scene("step", say("The step."), go("yard"))
        + scene("lane", menu(("Left", '"A field."\njump yard'),
                             ("Right", '"A wood."\njump pier')))
        + scene("yard", HEADS["menu"][0], go("pier"))
        + "label pier:\n    return\n"),
        "default turns = 0\ndefault slips = 0\n" + WHEEL)
    assert rejoins(ledger) == [] == menu_reports(ledger)
    got = shown(manifest)
    assert got[("In", "Stay", "Dig")] == [
        "The hall.", "You stay.", "The step.", "The yard.", "You dig.",
        "<ending>"]
    assert got[("Out", "Left", "Rest")] == [
        "The gate.", "A field.", "The yard.", "You rest.", "<ending>"]
    assert got[("Up",)] == ["The loft.", "<ending>"]
    check_folder(tmp_path, out, manifest)


# --- one fork several places run ---------------------------------------------

def test_a_fork_several_places_jump_to(tmp_path: Path) -> None:
    """The bend's `if` and the lane's menu, each run from several places,
    are laid out once and every place goes to them."""
    out, manifest, ledger = convert(tmp_path, (
        ROLL + menu(("Out", '"The gate."\njump bend'),
                    ("In", '"The hall."\njump hall'))
        + scene("hall", menu(("Window", '"You climb."\njump bend'),
                             ("Stay", '"You stay."\njump bend')))
        + scene("bend", test(("if dice == 1", '"The mill."\njump mill'),
                             ("else", '"Wind."\njump lane')))
        + scene("mill", say("Flour."), go("lane"))
        + scene("lane", say("The lane."), menu(
            ("Left", '"A field."'), ("Right", '"A wood."')), go("pier"))
        + PIER), "")
    assert rejoins(ledger) == []
    places = {("Out",): ["The gate."], ("In", "Window"): [
        "The hall.", "You climb."], ("In", "Stay"): ["The hall.",
                                                     "You stay."]}
    arms = {ONE: ["The mill.", "Flour."], NOT_ONE: ["Wind."]}
    turns = {"Left": "A field.", "Right": "A wood."}
    assert shown(manifest) == {
        (*way, arm, turn): [*before, NEXT, *said, "The lane.", last,
                            "The pier."]
        for way, before in places.items() for arm, said in arms.items()
        for turn, last in turns.items()}
    once(manifest, "Flour.", "The lane.", "A field.", "A wood.")
    assert len(manifest["branches"]) == 4
    check_folder(tmp_path, out, manifest)


# --- a scene an earlier route holds ------------------------------------------

def test_a_later_menus_choice_goes_to_an_earlier_routes_scene(tmp_path: Path
                                                              ) -> None:
    out, manifest, ledger = convert(tmp_path, (
        menu(("Out", '"The gate."\njump lane'), ("In", '"The hall."'))
        + menu(("Leave", "jump lane"), ("Stay", '"You stay."'))
        + go("pier") + scene("lane", say("The lane."), menu(
            ("Left", '"A field."'), ("Right", '"A mill."')), go("pier"))
        + PIER), "")
    assert rejoins(ledger) == []
    assert shown(manifest) == {
        ("Out", "Left"): ["The gate.", "The lane.", "A field.",
                          "The pier."],
        ("Out", "Right"): ["The gate.", "The lane.", "A mill.",
                           "The pier."],
        ("In", "Leave", "Left"): ["The hall.", "Leave", "The lane.",
                                  "A field.", "The pier."],
        ("In", "Leave", "Right"): ["The hall.", "Leave", "The lane.",
                                   "A mill.", "The pier."],
        ("In", "Stay"): ["The hall.", "You stay.", "The pier."]}
    check_folder(tmp_path, out, manifest)


BRIDGE = (
    menu(("Out", '"The gate."\njump lane'), ("In", '"The hall."\njump hall'))
    + scene("lane", say("The lane."), go("bridge"))
    + scene("hall", menu(("Leave", "jump lane"),
                         ("Stay", '"You stay."\njump bridge')))
    + scene("bridge", say("The bridge."),
            menu(("Cross", '"You cross."'), ("Turn", "jump lane")),
            go("pier")) + PIER)


def test_a_way_back_through_an_earlier_scene_asks_again(tmp_path: Path
                                                        ) -> None:
    """Turn goes back to the lane, a scene of a decision that is over,
    which leads to the same menu again: no route may go back into it, so
    the menu is asked again. Before, the menu was no choice at all."""
    out, manifest, ledger = convert(tmp_path, BRIDGE, "")
    assert menu_reports(ledger) == []
    assert shown(manifest) == {
        (*way, pick): [*before, "The bridge.", *after]
        for way, before in {
            ("Out",): ["The gate.", "The lane."],
            ("In", "Leave"): ["The hall.", "Leave", "The lane."],
            ("In", "Stay"): ["The hall.", "You stay."]}.items()
        for pick, after in {"Cross": ["You cross.", "The pier."],
                            "Turn": ["Turn", "<return>"]}.items()}
    check_folder(tmp_path, out, manifest)


# --- a test of what was picked at another depth ------------------------------

STEAM = test(("if tea == 1", '"Mint steam."'), ("else", '"Lemon steam."'))


def test_a_shared_scenes_test_follows_the_decision_holding_it(tmp_path: Path
                                                              ) -> None:
    """The porch, a scene of the first menu's, tests what that menu's
    choice set: laid out after its routes, it follows it."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Mint", '$ tea = 1\n"Mint it is."\njump porch'),
             ("Lemon", '$ tea = 2\n"Lemon it is."\njump kitchen'))
        + scene("kitchen", menu(("Slice", '"A slice."\njump porch'),
                                ("None", '"No slice."\njump pier')))
        + scene("porch", say("The porch."), STEAM, go("pier")) + PIER), "")
    assert rejoins(ledger) == []
    assert shown(manifest) == {
        ("Mint",): ["Mint it is.", "The porch.", "Mint steam.",
                    "The pier."],
        ("Lemon", "Slice"): ["Lemon it is.", "A slice.", "The porch.",
                             "Lemon steam.", "The pier."],
        ("Lemon", "None"): ["Lemon it is.", "No slice.", "The pier."]}
    check_folder(tmp_path, out, manifest)


def test_a_test_follows_an_answer_laid_out_after_it(tmp_path: Path) -> None:
    """The yard's test goes by the first menu's answer or by the lamp's,
    whose menu is inside the other route."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Out", '"The gate."\njump yard'),
             ("In", '"The hall."\njump hall'))
        + scene("hall", menu(("Lamp", '$ lamp = True\n"Light."\njump yard'),
                             ("Dark", '"No light."\njump yard')))
        + scene("yard", say("The yard."), test(
            ("if lamp", '"You see."'), ("else", '"You trip."')),
            say("Dusk."), go("pier")) + PIER), "")
    assert rejoins(ledger) == []
    assert shown(manifest) == {
        ("Out",): ["The gate.", "The yard.", "You trip.", "Dusk.",
                   "The pier."],
        ("In", "Lamp"): ["The hall.", "Light.", "The yard.", "You see.",
                         "Dusk.", "The pier."],
        ("In", "Dark"): ["The hall.", "No light.", "The yard.",
                         "You trip.", "Dusk.", "The pier."]}
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("inner", [False, True])
def test_a_test_inside_the_route_that_decides_it(tmp_path: Path, inner: bool
                                                 ) -> None:
    """The porch is come to with the first menu's Mint picked: that answer
    leaves one arm, read in line, or (``inner``) a menu inside the route
    tells between them."""
    porch = "$ tea = 1\njump porch" if not inner else "jump shelf"
    script = (
        menu(("Mint", porch), ("Lemon", '$ tea = 2\n"A slice."\njump pier'))
        + (scene("shelf", say("The shelf."), menu(
            ("Tin", '$ tea = 1\n"A tin."'), ("Jar", '$ tea = 3\n"A jar."')),
            go("porch")) if inner else "")
        + scene("porch", say("The porch."), test(
            ("if tea == 1", '"Mint steam."'), ("else", '"Other steam."')),
            go("pier")) + PIER)
    _out, manifest, _ledger = convert(tmp_path, script, "")
    lemon = {("Lemon",): ["A slice.", "The pier."]}
    if inner:
        assert shown(manifest) == lemon | {
            ("Mint", "Tin"): ["The shelf.", "A tin.", "The porch.",
                              "Mint steam.", "The pier."],
            ("Mint", "Jar"): ["The shelf.", "A jar.", "The porch.",
                              "Other steam.", "The pier."]}
    else:
        assert shown(manifest) == lemon | {
            ("Mint",): ["The porch.", "Mint steam.", "The pier."]}
        assert len(manifest["branches"]) == 1


# --- the head of a loop, on one variable -------------------------------------

def room(tests: str, mopped: str = "room") -> str:
    return (go("room") + scene("room", tests, say("The room."), menu(
        ("Sweep", '$ lamp = True\n"You sweep."\njump room'),
        ("Mop", f'"You mop."\njump {mopped}'))) + PIER)


def test_a_one_variable_test_at_a_loops_head(tmp_path: Path) -> None:
    """Asked each time round of what the loop itself changes: the way a
    reader takes the first time is read, then the one that leaves."""
    out, manifest, ledger = convert(tmp_path, room(
        test(("if lamp", '"All is done."\njump pier'))), "")
    assert shown(manifest) == {
        (pick,): ["The room.", did, "All is done.", "The pier."]
        for pick, did in (("Sweep", "You sweep."), ("Mop", "You mop."))}
    (reason,) = reasons(ledger, "if chain at the head of a loop")
    assert "label room is come back to after it" in reason
    check_folder(tmp_path, out, manifest)


def test_a_loops_head_the_loop_does_not_change_is_followed(tmp_path: Path
                                                           ) -> None:
    """Near miss: what the test reads was picked before the loop and never
    changes in it, so the answer decides it."""
    _out, manifest, ledger = convert(tmp_path, (
        menu(("Mint", '$ tea = 1\n"Mint it is."'),
             ("Lemon", '$ tea = 2\n"Lemon it is."')) + say("The stairs.")
        + room(test(("if tea == 1", '"All is done."\njump pier')),
               "pier")), "")
    assert reasons(ledger, "if chain at the head of a loop") == []
    got = shown(manifest)
    assert got[("Mint",)] == ["Mint it is.", "The stairs.", "All is done.",
                              "The pier."]
    assert got[("Lemon", "Mop")] == ["Lemon it is.", "The stairs.",
                                     "The room.", "You mop.", "The pier."]


def test_a_loops_menu_whose_choices_meet_further_on(tmp_path: Path) -> None:
    """Stay comes to the pier as Leave does only round the loop, where the
    `if` may go round for ever: the menu is still a decision."""
    out, manifest, ledger = convert(tmp_path, (
        say("Morning.") + go("room") + scene("room", say("The room."), test(
            ("if dice == 1", '"A bend."\njump room')), menu(
            ("Leave", '"You leave."\njump pier'),
            ("Stay", '$ dice = 1\n"You stay."')), go("room")) + PIER), "")
    assert menu_reports(ledger) == []
    got = shown(manifest)
    assert got[("Leave",)][-2:] == ["You leave.", "The pier."]
    assert got[("Stay",)][-2:] == ["You stay.", "<return>"]
    check_folder(tmp_path, out, manifest)


# --- near misses -------------------------------------------------------------

def test_a_loop_with_no_menu_in_it_stays_in_a_row(tmp_path: Path) -> None:
    """Round and round an `if` alone: nothing there asks again, so its arms
    are read in a row, the way out last."""
    _out, manifest, ledger = convert(tmp_path, (
        menu(("Out", '"The gate."\njump lane'), ("In", '"The hall."'))
        + go("pier") + scene("lane", ROLL, test(
            ("if dice == 1", '"A bend."\njump lane')), say("The mill."),
            go("pier")) + PIER), "")
    assert shown(manifest) == {
        ("Out",): ["The gate.", "A bend.", "The mill.", "The pier."],
        ("In",): ["The hall.", "The pier."]}
    assert len(reasons(ledger, "if chain unsupported")) == 1


def test_a_scene_come_to_one_way_is_no_scene_apart(tmp_path: Path) -> None:
    """Near miss: labels the routes run through, each from one place."""
    _out, manifest, _ledger = convert(tmp_path, (
        menu(("Out", '"The gate."\njump yard'), ("In", '"The hall."'))
        + go("pier") + scene("yard", HEADS["menu"][0], go("pier")) + PIER),
        "")
    assert len(manifest["branches"]) == 2
    assert not any("shared" in b or "sharedHolding" in b
                   for b in manifest["branches"])


def test_what_every_route_comes_to_is_where_they_meet(tmp_path: Path
                                                      ) -> None:
    """Near miss: the yard is where the choices meet, no shared scene."""
    _out, manifest, _ledger = convert(tmp_path, (
        menu(("Out", '"The gate."\njump yard'),
             ("In", '"The hall."\njump hall'))
        + scene("hall", menu(("Window", '"You climb."\njump yard'),
                             ("Door", '"You walk."\njump yard')))
        + scene("yard", say("The yard."), AFTER)), "")
    assert not any("shared" in b or "sharedHolding" in b
                   for b in manifest["branches"])
    assert texts(manifest).count("The yard.") == 1
