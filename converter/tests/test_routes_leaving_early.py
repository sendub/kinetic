"""Routes that leave early or cross (docs/plan.md Phase 69 item 8b;
docs/extracting.md, "Cross-linked menus" and "Choices that go back").

A nested choice that goes on further out than the others of its menu, to
where a decision around it meets, is a route that ends there, and what the
others read before it is a scene they share. A choice that jumps into a scene
another comes to by falling through goes to that scene. A menu every choice of
which goes back to a decision around it ends the route holding it, which goes
back. Before, such a menu stayed linear (`choice N (...) rejoins content read
at ...`, `every choice goes back to ...`), its choices' lines read in a row.
Each case is a synthetic project extracted end to end, read choice by choice
in Ren'Py's order (test_straight_after.readings) and walked to its end in the
player.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from test_jump_menus import check_folder, menu_reports
from test_scenes_at_depths import go, once, rejoins, say, scene
from test_straight_after import NOT_ONE, ROLL, menu, test
from test_untied_chains import convert, shown

pytestmark = pytest.mark.browser

LANE = scene("lane", say("The lane."), "    return\n")
ONE = "dice exactly 1"


def lines(manifest: dict) -> dict[tuple[str, ...], list[str]]:
    """shown, without how each reading ends."""
    return {picks: [s for s in said if not s.startswith("<end")]
            for picks, said in shown(manifest).items()}


def decision(manifest: dict, *labels: str) -> dict:
    """The one decision with these routes."""
    (found,) = [d for d in manifest["branches"]
                if [r["label"] for r in d["routes"]] == list(labels)]
    return found


def back_to(manifest: dict, found: dict) -> dict[str, str | None]:
    """Each route of a decision that goes back -> the first route of the
    decision it goes back to, its own for a plain `return`."""
    by_id = {d["id"]: d for d in manifest["branches"]}
    return {r["label"]: by_id[r.get("returnTo", found["id"])]["routes"][0][
        "label"] for r in found["routes"] if r["result"] == "return"}


# --- leaving early -----------------------------------------------------------

def nested(text: str) -> str:
    """Statements at the depth of a choice's own."""
    return "\n".join(line[4:] for line in text.splitlines())


HOME = ("Home", '"The door."')
FALL = ("Wall", '"You fall."\nreturn')
FALL_OFF = ("Slip", '"You fall."\nreturn')
# How the innermost fork is asked: its two arms -> it, and their labels.
ASKED = {
    "menu": (lambda go_on, end: menu(("Wait", go_on), ("Push", end)),
             "Wait", "Push"),
    "chain": (lambda go_on, end: test(("if dice == 1", go_on),
                                      ("else", end)), ONE, NOT_ONE),
}


@pytest.mark.parametrize("ask", list(ASKED))
def test_a_middle_menu_with_no_join_of_its_own(tmp_path: Path, ask: str
                                               ) -> None:
    """Of the path's choices only Gate goes on, and of Gate's only one: it
    goes on at dusk, where the first menu's choices meet. Before, it ended
    the story."""
    make, on, end = ASKED[ask]
    gate = '"The gate."\n' + nested(make('"You wait."',
                                         '"It gives."\nreturn'))
    out, manifest, ledger = convert(tmp_path, (
        ROLL + menu(("Path", '"The path."\n' + nested(menu(
            FALL, ("Gate", gate)))), HOME) + say("Dusk.") + go("lane")
        + LANE), "")
    assert lines(manifest) == {
        ("Path", "Wall"): ["The path.", "You fall."],
        ("Path", "Gate", on): ["The path.", "The gate.", "You wait.",
                               "Dusk.", "The lane."],
        ("Path", "Gate", end): ["The path.", "The gate.", "It gives."],
        ("Home",): ["The door.", "Dusk.", "The lane."]}
    assert rejoins(ledger) == menu_reports(ledger) == []
    once(manifest, "Dusk.", "The lane.")
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("ask", list(ASKED))
def test_a_nested_choice_goes_on_past_the_others_place(tmp_path: Path,
                                                       ask: str) -> None:
    """One of the gate's choices goes on at the lane, past the locked gate
    Wall goes on at: the path's choices meet at the lane, not at the gate.
    Before, it ended the story there."""
    make, on, end = ASKED[ask]
    gate = '"The gate."\n' + nested(make('"You wait."\njump lane',
                                         '"It gives."\nreturn'))
    out, manifest, ledger = convert(tmp_path, (
        ROLL + menu(("Path", '"The path."\n' + nested(menu(
            ("Gate", gate), ("Wall", '"You climb."')) + say("Locked."))),
            HOME) + LANE), "")
    assert lines(manifest) == {
        ("Path", "Gate", end): ["The path.", "The gate.", "It gives."],
        ("Path", "Gate", on): ["The path.", "The gate.", "You wait.",
                               "The lane."],
        ("Path", "Wall"): ["The path.", "You climb.", "Locked.",
                           "The lane."],
        ("Home",): ["The door.", "The lane."]}
    assert rejoins(ledger) == menu_reports(ledger) == []
    once(manifest, "Locked.", "The lane.")
    check_folder(tmp_path, out, manifest)


def test_what_the_others_share_is_a_scene_of_theirs(tmp_path: Path) -> None:
    """Gate leaves for the lane from a menu of its own; Wall and Hedge meet
    at the locked gate, a scene of the path's decision."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Path", '"The path."\n' + nested(menu(
            ("Gate", '"The gate."\n' + nested(menu(
                ("Push", '"It gives."\nreturn'),
                ("Wait", '"You wait."\njump lane')))),
            ("Wall", '"You climb."'), ("Hedge", '"Thorns."'))
            + say("Locked."))), HOME) + LANE), "")
    said = lines(manifest)
    assert said[("Path", "Wall")] == ["The path.", "You climb.", "Locked.",
                                      "The lane."]
    assert said[("Path", "Hedge")] == ["The path.", "Thorns.", "Locked.",
                                       "The lane."]
    assert said[("Path", "Gate", "Wait")] == [
        "The path.", "The gate.", "You wait.", "The lane."]
    assert rejoins(ledger) == menu_reports(ledger) == []
    middle = decision(manifest, "Gate", "Wall", "Hedge")
    (span,) = middle["shared"]
    assert [r.get("then") for r in middle["routes"]] == [
        None, span["id"], span["id"]]
    assert middle["continueAt"] == manifest["items"][-1]["id"]
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("end", ["label", "past a jump"])
def test_a_choice_that_jumps_to_where_the_story_just_ends(tmp_path: Path,
                                                          end: str) -> None:
    """Nothing is shown where Wait jumps to: it ends the story there, as
    Push does at its `return`."""
    last = "label close:\n" + ("" if end == "label" else
                               go("shut") + "label shut:\n    return\n")
    out, manifest, ledger = convert(tmp_path, (
        menu(("Gate", '"The gate."\n' + nested(menu(
            ("Wait", '"You wait."\njump close'), ("Push", '"It holds."')))
            + "\nreturn"), HOME) + last), "")
    assert lines(manifest) == {
        ("Gate", "Wait"): ["The gate.", "You wait."],
        ("Gate", "Push"): ["The gate.", "It holds."],
        ("Home",): ["The door."]}
    assert rejoins(ledger) == menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- crossing ----------------------------------------------------------------

# What stands at the lane, where the choices go on or the story just ends.
LANES = {"line": (LANE, ["The lane."]),
         "nothing": ("label lane:\n    return\n", [])}


@pytest.mark.parametrize("lane", list(LANES))
def test_a_choice_jumps_into_a_scene_another_falls_into(tmp_path: Path,
                                                        lane: str) -> None:
    """The barn's scene stands before the loft's: Door falls through the one
    into the other, Ladder jumps past it."""
    last, said = LANES[lane]
    out, manifest, ledger = convert(tmp_path, (
        menu(("Well", '"The well."\njump loft'),
             ("Barn", '"The barn."\n' + nested(menu(
                 ("Wait", '"You wait."'), ("Hay", '"You sleep."\nreturn')))
                 + "\njump barn"))
        + scene("barn", say("The stalls."), menu(
            ("Ladder", '"You climb."\njump lane'), ("Door", '"A door."')))
        + scene("loft", say("The loft.")) + last), "")
    assert lines(manifest) == {
        ("Well",): ["The well.", "The loft."] + said,
        ("Barn", "Wait", "Ladder"): ["The barn.", "You wait.",
                                     "The stalls.", "You climb."] + said,
        ("Barn", "Wait", "Door"): ["The barn.", "You wait.", "The stalls.",
                                   "A door.", "The loft."] + said,
        ("Barn", "Hay"): ["The barn.", "You sleep."]}
    assert rejoins(ledger) == menu_reports(ledger) == []
    once(manifest, "The loft.", *said)
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("lane", list(LANES))
def test_leaving_early_and_crossing_together(tmp_path: Path, lane: str
                                             ) -> None:
    """Rope jumps to the loft Home falls into, Hook goes on past it, and
    both past the locked stalls Door goes on at."""
    last, said = LANES[lane]
    out, manifest, ledger = convert(tmp_path, (
        menu(("Barn", '"The barn."\n' + nested(menu(
            ("Ladder", '"You climb."\n' + nested(menu(
                ("Rope", '"You swing."\njump loft'),
                ("Hook", '"It slips."\njump lane'),
                ("Hay", '"You sleep."\nreturn')))),
            ("Door", '"A door."')) + say("Locked."))), HOME)
        + scene("loft", say("The loft.")) + last), "")
    assert lines(manifest) == {
        ("Barn", "Ladder", "Rope"): ["The barn.", "You climb.",
                                     "You swing.", "The loft."] + said,
        ("Barn", "Ladder", "Hook"): ["The barn.", "You climb.",
                                     "It slips."] + said,
        ("Barn", "Ladder", "Hay"): ["The barn.", "You climb.",
                                    "You sleep."],
        ("Barn", "Door"): ["The barn.", "A door.", "Locked.",
                           "The loft."] + said,
        ("Home",): ["The door.", "The loft."] + said}
    assert rejoins(ledger) == menu_reports(ledger) == []
    once(manifest, "Locked.", "The loft.", *said)
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("bend", [[], ["The bend."]])
def test_a_choice_reads_on_into_the_scene_another_jumps_to(
        tmp_path: Path, bend: list[str]) -> None:
    """Gate jumps to a label that falls through, past a line of its own or
    none, into the one Wall comes to, where another of Wall's choices ends
    the story: both read the lane. Before, Gate's route passed over it."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Path", '"The path."\n' + nested(menu(
            ("Gate", '"The gate."\njump bend'),
            ("Wall", '"You climb."\n' + nested(menu(
                ("Over", '"You jump."'), FALL_OFF)) + "\njump lane")))),
            HOME)
        + say("Dusk.") + "    return\n" + "label bend:\n" + say(*bend)
        + LANE), "")
    assert lines(manifest) == {
        ("Path", "Gate"): ["The path.", "The gate.", *bend, "The lane."],
        ("Path", "Wall", "Over"): ["The path.", "You climb.", "You jump.",
                                   "The lane."],
        ("Path", "Wall", "Slip"): ["The path.", "You climb.", "You fall."],
        ("Home",): ["The door.", "Dusk."]}
    assert rejoins(ledger) == menu_reports(ledger) == []
    once(manifest, "The lane.")
    check_folder(tmp_path, out, manifest)


def test_a_shared_scene_whose_menu_meets_at_a_bare_jump(tmp_path: Path
                                                        ) -> None:
    """The yard's menu meets at a label that only jumps to the lane: the
    yard, which Gate and Fence both jump to, goes on there too."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Path", '"The path."\n' + nested(menu(
            ("Wall", '"You climb."'),
            ("Barn", '"The barn."\n' + nested(menu(
                ("Ladder", '"You swing."\njump bend'),
                ("Gate", '"It creaks."'))) + "\njump yard")))),
            HOME,
            ("Field", '"The field."\n' + nested(menu(
                ("Stile", '"One step."'),
                ("Fence", '"You duck."\njump yard')))))
        + say("Dusk.") + go("lane") + LANE
        + scene("yard", say("The yard."), menu(
            ("Kennel", '"A growl."\nreturn'), ("Pump", '"Water."'))
            + go("bend"))
        + "label bend:\n    jump lane\n"), "")
    assert lines(manifest) == {
        ("Path", "Wall"): ["The path.", "You climb.", "Dusk.", "The lane."],
        ("Path", "Barn", "Ladder"): ["The path.", "The barn.", "You swing.",
                                     "The lane."],
        ("Path", "Barn", "Gate", "Kennel"): [
            "The path.", "The barn.", "It creaks.", "The yard.",
            "A growl."],
        ("Path", "Barn", "Gate", "Pump"): [
            "The path.", "The barn.", "It creaks.", "The yard.",
            "Water.", "The lane."],
        ("Home",): ["The door.", "Dusk.", "The lane."],
        ("Field", "Stile"): ["The field.", "One step.", "Dusk.",
                             "The lane."],
        ("Field", "Fence", "Kennel"): ["The field.", "You duck.",
                                       "The yard.", "A growl."],
        ("Field", "Fence", "Pump"): ["The field.", "You duck.",
                                     "The yard.", "Water.", "The lane."]}
    assert rejoins(ledger) == menu_reports(ledger) == []
    once(manifest, "Dusk.", "The yard.", "Water.", "The lane.")
    check_folder(tmp_path, out, manifest)


# --- ways back to a hub ------------------------------------------------------

HALL = "label hall:\n" + say("The hall.")


def hub(barn: str, *more: tuple[str, str], after: str = "") -> str:
    return "    jump hall\n" + HALL + menu(("Barn", '"The barn."\n' + barn),
                                           *more) + after


OUT = ("Out", '"You go."')


def test_a_menu_whose_choices_all_go_on_goes_back_with_its_route(
        tmp_path: Path) -> None:
    """Barn goes back to the hall after its menu, with nothing said
    between."""
    out, manifest, ledger = convert(tmp_path, hub(nested(menu(
        ("Ladder", '"You climb."'), ("Hay", '"You sleep."')))
        + "\njump hall", OUT, after=go("lane") + LANE), "")
    assert shown(manifest) == {
        ("Barn", "Ladder"): ["The hall.", "The barn.", "You climb.",
                             "<return>"],
        ("Barn", "Hay"): ["The hall.", "The barn.", "You sleep.",
                          "<return>"],
        ("Out",): ["The hall.", "You go.", "The lane."]}
    assert back_to(manifest, decision(manifest, "Barn", "Out")) == {
        "Barn": "Barn"}
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("deep", [False, True])
def test_a_menu_whose_every_choice_jumps_back(tmp_path: Path, deep: bool
                                              ) -> None:
    """Each choice jumps back itself, from one level down or two."""
    barn = nested(menu(("Ladder", '"You climb."\njump hall'),
                       ("Hay", '"You sleep."\njump hall')))
    picks: tuple[str, ...] = ("Barn",)
    if deep:
        barn = nested(menu(("Loft", '"The loft."\n' + barn),
                           ("Leave", '"You leave."\njump lane')))
        picks = ("Barn", "Loft")
    out, manifest, ledger = convert(tmp_path, hub(
        barn, OUT, after=go("lane") + LANE), "")
    before = ["The hall.", "The barn.", *(["The loft."] if deep else [])]
    want = {(*picks, "Ladder"): [*before, "You climb.", "<return>"],
            (*picks, "Hay"): [*before, "You sleep.", "<return>"],
            ("Out",): ["The hall.", "You go.", "The lane."]}
    if deep:
        want[("Barn", "Leave")] = ["The hall.", "The barn.", "You leave.",
                                   "The lane."]
        assert back_to(manifest, decision(manifest, "Loft", "Leave")) == {
            "Loft": "Barn"}
    assert shown(manifest) == want
    assert menu_reports(ledger) == []
    inner = decision(manifest, "Ladder", "Hay")
    assert [r["result"] for r in inner["routes"]] == ["continue"] * 2
    check_folder(tmp_path, out, manifest)


def test_a_choice_that_stays_in_a_route_beside_one_going_back(
        tmp_path: Path) -> None:
    """The only choices that go on do so from inside a nested menu: the
    hall's choices do not meet in its lines."""
    out, manifest, ledger = convert(tmp_path, hub(nested(menu(
        ("Ladder", '"You climb."\njump hall'), ("Hay", '"You sleep."'))),
        ("Out", '"Locked."\njump hall')), "")
    assert lines(manifest) == {
        ("Barn", "Ladder"): ["The hall.", "The barn.", "You climb.",
                             "<return>"],
        ("Barn", "Hay"): ["The hall.", "The barn.", "You sleep."],
        ("Out",): ["The hall.", "Locked.", "<return>"]}
    assert back_to(manifest, decision(manifest, "Ladder", "Hay")) == {
        "Ladder": "Barn"}
    assert rejoins(ledger) == menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("deep", [False, True])
def test_a_way_back_with_nothing_laid_out_after_it(tmp_path: Path,
                                                   deep: bool) -> None:
    """The barn's lines are the last there are: no item stands past them
    for its choices to go on at. Before, each ended the story."""
    hay = '"You sleep."'
    if deep:
        hay += "\n" + nested(menu(("Dream", '"You dream."'),
                                  ("Wake", '"You wake."\n"Owls."')))
    out, manifest, ledger = convert(tmp_path, (
        "    jump hall\n" + HALL + menu(
            ("Out", '"You go."\nreturn'),
            ("Barn", '"The barn."\n' + nested(menu(
                ("Ladder", '"You climb."'), ("Hay", hay)))
             + "\njump hall"))), "")
    before = ["The hall.", "The barn."]
    want = {("Out",): ["The hall.", "You go."],
            ("Barn", "Ladder"): [*before, "You climb.", "<return>"]}
    if deep:
        want[("Barn", "Hay", "Dream")] = [*before, "You sleep.",
                                          "You dream.", "<return>"]
        want[("Barn", "Hay", "Wake")] = [*before, "You sleep.", "You wake.",
                                         "Owls.", "<return>"]
    else:
        # A route needs an item of its own: the choice's text.
        want[("Barn", "Hay")] = [*before, "Hay", "You sleep.", "<return>"]
    assert lines(manifest) == want
    assert back_to(manifest, decision(manifest, "Ladder", "Hay")) == {
        "Ladder": "Out"}
    hall = decision(manifest, "Out", "Barn")
    (span,) = hall["shared"]
    assert span["result"] == "return"
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_way_back_at_the_end_from_a_scene_answers_share(
        tmp_path: Path) -> None:
    """The same, where two of a question's answers share the last lines:
    that scene goes back. Before, both ended the story there."""
    out, manifest, ledger = convert(tmp_path, (
        ROLL + "    jump hall\n" + HALL + menu(
            ("Out", '"You go."\nreturn'),
            ("Barn", '"The barn."\n' + nested(test(
                ("if dice == 1", '"You climb."\njump hall'),
                ("elif dice == 2", '"You sleep."'), ("else", '"You sit."'))
                + say("Owls.")) + "\njump hall"))), "")
    before = ["The hall.", "The barn."]
    asked = decision(manifest, "Out", "Barn")
    (span,) = asked["shared"]
    assert span["result"] == "return"
    assert sorted(lines(manifest).values()) == sorted([
        ["The hall.", "You go."], [*before, "You climb.", "<return>"],
        [*before, "You sleep.", "Owls.", "<return>"],
        [*before, "You sit.", "Owls.", "<return>"]])
    once(manifest, "Owls.")
    assert rejoins(ledger) == menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_choices_that_go_back_to_different_menus(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, hub(
        '    label barn:\n'.lstrip() + '    "Hay dust."\n' + nested(menu(
            ("Loft", '"The loft."\n' + nested(menu(
                ("Down", '"You climb down."\njump barn'),
                ("Window", '"You drop."\njump hall')))),
            ("Leave", '"You leave."\njump lane'))),
        OUT, after=go("lane") + LANE), "")
    before = ["The hall.", "The barn.", "Hay dust.", "The loft."]
    assert shown(manifest) == {
        ("Barn", "Loft", "Down"): [*before, "You climb down.", "<return>"],
        ("Barn", "Loft", "Window"): [*before, "You drop.", "<return>"],
        ("Barn", "Leave"): [*before[:3], "You leave.", "The lane."],
        ("Out",): ["The hall.", "You go.", "The lane."]}
    assert back_to(manifest, decision(manifest, "Down", "Window")) == {
        "Window": "Barn"}
    assert back_to(manifest, decision(manifest, "Loft", "Leave")) == {
        "Loft": "Loft"}
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- near misses -------------------------------------------------------------

def test_choices_that_all_meet_meet_where_they_did(tmp_path: Path) -> None:
    """No choice ends the story: the menu meets at the lane, past the locked
    gate, as before."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Gate", '"The gate."\n' + nested(menu(
            ("Push", '"It holds."'), ("Wait", '"You wait."\njump lane'))
            + say("Locked."))), ("Home", '"The door."'))
        + go("lane") + LANE), "")
    assert lines(manifest) == {
        ("Gate", "Push"): ["The gate.", "It holds.", "Locked.", "The lane."],
        ("Gate", "Wait"): ["The gate.", "You wait.", "The lane."],
        ("Home",): ["The door.", "The lane."]}
    assert rejoins(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_choice_that_ends_the_story_moves_no_join(tmp_path: Path) -> None:
    """Every way on comes by the locked gate: the choices meet there, one
    `continue`, no shared scene."""
    out, manifest, _ledger = convert(tmp_path, (
        menu(("Gate", '"The gate."\n' + nested(menu(
            ("Push", '"It holds."'), ("Wait", '"You wait."'),
            ("Call", '"Nobody comes."\nreturn')) + say("Locked."))),
             ("Home", '"The door."')) + go("lane") + LANE), "")
    inner = decision(manifest, "Push", "Wait", "Call")
    assert "shared" not in inner
    assert [r["result"] for r in inner["routes"]] == [
        "continue", "continue", "ending"]
    at = [i["text"] for i in manifest["items"]
          if i["id"] == inner["continueAt"]]
    assert at == ["Locked."]
    check_folder(tmp_path, out, manifest)
