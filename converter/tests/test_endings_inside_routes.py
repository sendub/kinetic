"""An ending inside a route (docs/plan.md Phase 69 item 8c;
docs/extracting.md, "An ending inside a route").

Where one route of a nested decision ends the story only that route ends:
the others go on to where they meet, with the picture and the music of the
routes that come there. A choice that shows nothing but a `return` is a route
that ends there, its own text the line; so is such an arm of a chance. Each
story is told twice, with its choices' lines in the menu's own block and
behind labels they jump to, and both must come out as one layout. Each case
is a synthetic project extracted end to end, read choice by choice in
Ren'Py's order (test_straight_after.readings) and walked in the player.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from kinetic_extract.cli import main as cli_main
from test_cues_after_nested_menus import audio_of, sounds
from test_jump_menus import check_folder, menu_reports, texts
from test_routes_leaving_early import back_to, decision, lines
from test_scenes_at_depths import once, rejoins
from test_straight_after import NOT_ONE, ROLL
from test_untied_chains import convert, reasons, shown

pytestmark = pytest.mark.browser

FORMS = ["inline", "labels"]
ONE = "dice exactly 1"
END = "return"


class Ask:
    """A menu, or a chance with ``tests``: each choice and what it reads (a
    line, a statement, another Ask). ``hub`` is a line under a label of the
    menu's own, which `jump NAME` goes back to."""

    def __init__(self, name: str, *choices: tuple[str, list[Any]],
                 hub: str | None = None, chance: bool = False) -> None:
        self.name, self.choices = name, choices
        self.hub, self.chance = hub, chance


def told(form: str, *story: Any) -> str:
    """The script of ``story`` in one of the two FORMS. A string with a
    capital first is a line, any other a statement."""
    def put(parts: list[Any], pad: str) -> list[str]:
        out: list[str] = []
        for part in parts:
            if isinstance(part, str):
                out.append(pad + (f'"{part}"' if part[0].isupper() else part))
                continue
            if part.hub is not None:
                if form == "labels":
                    out += [f"{pad}jump {part.name}", f"label {part.name}:",
                            f'    "{part.hub}"']
                else:
                    out += [f"{pad}label {part.name}:",
                            f'{pad}    "{part.hub}"']
            heads = [f'"{label}":' for label, _body in part.choices]
            deep = pad + "    "
            if part.chance:
                heads, deep = ["if dice == 1:", "else:"], pad
            else:
                out.append(f"{pad}menu:")
            arms: list[str] = []
            for k, (head, (_label, body)) in enumerate(
                    zip(heads, part.choices)):
                out.append(deep + head)
                if form == "inline":
                    out += put(body, deep + "    ") or [deep + "    pass"]
                    continue
                arm = f"{part.name}_{k}"
                out.append(f"{deep}    jump {arm}")
                read = put(body, "    ")
                arms += [f"label {arm}:", *read]
                if not body or body[-1] != END and not (
                        isinstance(body[-1], str)
                        and body[-1].startswith("jump ")):
                    arms.append(f"    jump {part.name}_on")
            if form == "labels":
                out += [*arms, f"label {part.name}_on:"]
        return out

    return "\n".join(put([*story, END], "    ")) + "\n"


def layout(manifest: dict) -> list[Any]:
    """The items and decisions with places for ids: what the two forms of
    one story share."""
    at = {item["id"]: k for k, item in enumerate(manifest["items"])}
    names = {d["id"]: n for n, d in enumerate(manifest["branches"])}
    spans = {s["id"]: at[s["start"]] for d in manifest["branches"]
             for s in d.get("shared", []) + d.get("sharedHolding", [])}
    return [[(i.get("text"), i.get("audio")) for i in manifest["items"]],
            [(at[d["after"]], at.get(d.get("continueAt")),
              [(r["label"], at[r["start"]], at[r["end"]], r["result"],
                spans.get(r.get("then")), names.get(r.get("returnTo")))
               for r in d["routes"]]) for d in manifest["branches"]]]


def both(tmp_path: Path, *story: Any, tracks: tuple[str, ...] = (),
         alone: bool = False) -> tuple[dict, dict]:
    """``story`` converted in both forms, which come out as one layout; the
    inline form's manifest and ledger. Nothing is left in a row. ``alone``:
    one choice alone goes on from a menu, so behind labels what follows the
    menu is that choice's own; the readings are the same, but for the text
    of a choice that shows nothing."""
    made = []
    for form in FORMS:
        here = tmp_path / form
        here.mkdir()
        if tracks:
            sounds(here, *tracks)
        out, manifest, ledger = convert(here, told(form, *story), "")
        assert menu_reports(ledger) == rejoins(ledger) == [], form
        check_folder(here, out, manifest)
        made.append((manifest, ledger))
    one, other = (manifest for manifest, _ledger in made)
    if alone:
        assert unlabelled(one) == unlabelled(other)
    else:
        assert layout(one) == layout(other)
    return made[0]


def unlabelled(manifest: dict) -> dict[tuple[str, ...], list[str]]:
    """shown, without the picks' own texts and how the readings end."""
    return {picks: [s for s in said if s.strip("()") not in picks
                    and s != "<ending>"]
            for picks, said in shown(manifest).items()}


# --- 1: only the route that ends --------------------------------------------

def test_one_route_of_a_nested_menu_ends(tmp_path: Path) -> None:
    manifest, _ledger = both(
        tmp_path,
        Ask("gate", ("Cross", ["The bridge.", Ask(
            "plank", ("Leap", ["You fall.", END]), ("Crawl", ["You crawl."]),
            ("Walk", ["You walk."])), "The far bank."]),
            ("Wait", ["You wait."])), "Dusk.")
    assert lines(manifest) == {
        ("Cross", "Leap"): ["The bridge.", "You fall."],
        ("Cross", "Crawl"): ["The bridge.", "You crawl.", "The far bank.",
                             "Dusk."],
        ("Cross", "Walk"): ["The bridge.", "You walk.", "The far bank.",
                            "Dusk."],
        ("Wait",): ["You wait.", "Dusk."]}
    once(manifest, "The far bank.", "Dusk.")


def test_all_but_one_route_of_a_nested_menu_end(tmp_path: Path) -> None:
    manifest, _ledger = both(
        tmp_path,
        Ask("gate", ("Cross", ["The bridge.", Ask(
            "plank", ("Leap", ["You fall.", END]), ("Crawl", ["You crawl."])),
            "The far bank."]), ("Wait", ["You wait."])), "Dusk.", alone=True)
    assert lines(manifest) == {
        ("Cross", "Leap"): ["The bridge.", "You fall."],
        ("Cross", "Crawl"): ["The bridge.", "You crawl.", "The far bank.",
                             "Dusk."],
        ("Wait",): ["You wait.", "Dusk."]}
    once(manifest, "The far bank.", "Dusk.")


def test_one_route_of_a_menu_three_deep_ends(tmp_path: Path) -> None:
    manifest, _ledger = both(
        tmp_path,
        Ask("gate", ("Cross", ["The bridge.", Ask(
            "plank", ("Crawl", ["You crawl.", Ask(
                "rope", ("Cut", ["It snaps.", END]), ("Hold", ["It holds."]),
                ("Tie", ["You tie it."]))]), ("Walk", ["You walk."]))]),
            ("Wait", ["You wait."])), "Dusk.")
    said = lines(manifest)
    assert said[("Cross", "Crawl", "Cut")] == ["The bridge.", "You crawl.",
                                               "It snaps."]
    assert said[("Cross", "Crawl", "Hold")] == [
        "The bridge.", "You crawl.", "It holds.", "Dusk."]
    assert said[("Cross", "Crawl", "Tie")] == [
        "The bridge.", "You crawl.", "You tie it.", "Dusk."]
    assert said[("Cross", "Walk")] == ["The bridge.", "You walk.", "Dusk."]
    once(manifest, "Dusk.")


# --- 2: an ending whose paths go on ------------------------------------------

@pytest.mark.parametrize("form", FORMS)
def test_an_ending_whose_paths_go_on_is_reported(
        tmp_path: Path, capsys: pytest.CaptureFixture[str], form: str
        ) -> None:
    """Row's own menu shows nothing and only asks itself again, so Row ends
    at its line though the game does not: said in the ledger and in the
    printed summary as a fork read in a row is."""
    out, manifest, ledger = convert(tmp_path, told(
        form, Ask("gate", ("Row", ["You row.", "jump oars", "label oars:", Ask(
            "oars_on", ("Pull", ["jump oars"]), ("Drift", ["jump oars"]))]),
            ("Rest", ["You rest."])), "Dusk."), "")
    assert cli_main([str(tmp_path / "proj"), str(tmp_path / "again")]) == 0
    printed = capsys.readouterr().out
    short = ("'Row' is an ending here, but the game goes on from there, round "
             "again or in content laid out in other routes")
    assert [r["result"] for r in decision(manifest, "Row", "Rest")[
        "routes"]] == ["ending", "continue"]
    (noted,) = [note for note in ledger["branchDetection"]
                if "cutShort" in note]
    assert noted["cutShort"] == short and noted["result"] == "detected"
    assert f"menu cut short ({short}): its decision kept" in [
        r["reason"] for r in ledger["report"]]
    assert f"; 1 detected but cut short ({short})" in printed
    check_folder(tmp_path, out, manifest)


@pytest.mark.parametrize("form", FORMS)
def test_a_route_whose_menu_goes_round_is_not_cut_short(tmp_path: Path,
                                                        form: str) -> None:
    """A near miss: each choice of Row's own menu has a line and comes back
    to that menu, as in the game; no reader comes to the end of Row."""
    _out, manifest, ledger = convert(tmp_path, told(
        form, Ask("gate", ("Row", ["You row.", Ask(
            "oars", ("Pull", ["You pull.", "jump oars"]),
            ("Drift", ["You drift.", "jump oars"]), hub="The oars.")]),
            ("Rest", ["You rest."])), "Dusk."), "")
    assert [r["result"] for r in decision(manifest, "Pull", "Drift")[
        "routes"]] == ["return", "return"]
    assert not any("cutShort" in note for note in ledger["branchDetection"])
    assert not any("cut short" in r["reason"] for r in ledger["report"])


# --- 3: the picture and the sound where routes meet ---------------------------

def test_a_join_has_the_picture_of_the_routes_that_reach_it(tmp_path: Path
                                                            ) -> None:
    """Leap, read last, changes the picture and ends the story: the far bank
    is over the yard still. Before, it was over the shore."""
    manifest, _ledger = both(
        tmp_path,
        "scene yard", "The yard.",
        Ask("gate", ("Crawl", ["You crawl."]), ("Walk", ["You walk."]),
            ("Leap", ["scene shore", "You fall.", END])), "The far bank.")
    assert shown(manifest) == {
        ("Crawl",): ["[yard]", "The yard.", "You crawl.", "The far bank."],
        ("Walk",): ["[yard]", "The yard.", "You walk.", "The far bank."],
        ("Leap",): ["[yard]", "The yard.", "[shore]", "You fall.",
                    "<ending>"]}


def test_a_join_past_a_nested_ending_has_the_other_routes_picture(
        tmp_path: Path) -> None:
    """Of the plank's choices only Crawl comes to the far bank, on the
    shore; Wait comes to dusk from the yard."""
    manifest, _ledger = both(
        tmp_path,
        "scene yard", "The yard.",
        Ask("gate", ("Wait", ["You wait."]), ("Cross", ["The bridge.", Ask(
            "plank", ("Crawl", ["scene shore", "You crawl."]),
            ("Leap", ["scene bg", "You fall.", END])), "The far bank."])),
        "Dusk.", alone=True)
    said = shown(manifest)
    assert said[("Cross", "Crawl")] == [
        "[yard]", "The yard.", "The bridge.", "[shore]", "You crawl.",
        "The far bank.", "Dusk."]
    assert said[("Wait",)] == ["[yard]", "The yard.", "You wait.", "Dusk."]


def test_a_join_has_the_music_of_the_routes_that_reach_it(tmp_path: Path
                                                          ) -> None:
    """The music after the inner menu plays for the routes that come to it,
    whichever of them the converter reads first, and Leap ends without it."""
    manifest, _ledger = both(
        tmp_path,
        Ask("gate", ("Cross", ["The bridge.", Ask(
            "plank", ("Leap", ["You fall.", END]), ("Crawl", ["You crawl."]),
            ("Walk", ["You walk."])),
            'play music "audio/rain.ogg"']), ("Wait", ["You wait."])),
        "Dusk.", tracks=("rain",))
    audio = audio_of(manifest)
    assert audio["You crawl."]["music"] == "rain"
    assert audio["You walk."]["music"] == "rain"
    assert "You fall." not in audio and "You wait." not in audio


def test_a_way_back_shows_the_menu_gone_back_to(tmp_path: Path) -> None:
    """Turn, in a menu inside the pier's, goes back to the pier, over the
    yard: what is read on from there starts from the yard's picture."""
    manifest, _ledger = both(
        tmp_path, "scene yard",
        Ask("pier", ("Look", ["You look."]), ("Board", [
            "scene shore", "The deck.", Ask(
                "deck", ("Turn", ["You turn.", "scene yard", "jump pier"]),
                ("Sail", ["You sail."]))]), hub="The pier."), "Dusk.",
        alone=True)
    said = shown(manifest)
    assert said[("Look",)] == ["[yard]", "The pier.", "You look.", "Dusk."]
    assert said[("Board", "Sail")] == [
        "[yard]", "The pier.", "[shore]", "The deck.", "You sail.", "Dusk."]
    assert back_to(manifest, decision(manifest, "Turn", "Sail")) == {
        "Turn": "Look"}


# --- 4: choices that show nothing --------------------------------------------

def test_a_bare_return_is_a_route_that_ends(tmp_path: Path) -> None:
    """Leave shows nothing and ends the story. Before, neither choice was a
    decision (`every choice is empty`) and its text was lost."""
    manifest, _ledger = both(
        tmp_path, Ask("gate", ("Stay", []), ("Leave", [END])), "The gate.",
        alone=True)
    assert shown(manifest) == {
        ("Stay",): ["Stay", "The gate."],
        ("Leave",): ["Leave", "<ending>"]}
    assert [(r["label"], r["result"]) for r in manifest["branches"][0][
        "routes"]] == [("Stay", "continue"), ("Leave", "ending")]


def test_a_bare_jump_to_the_storys_end_is_a_route_that_ends(tmp_path: Path
                                                            ) -> None:
    """Stay is the only choice that goes on: its route is what follows."""
    out, manifest, ledger = convert(tmp_path, (
        '    menu:\n        "Stay":\n            pass\n'
        '        "Leave":\n            jump close\n'
        '    "The gate."\n    return\nlabel close:\n    return\n'), "")
    assert shown(manifest) == {("Stay",): ["The gate.", "<ending>"],
                               ("Leave",): ["Leave", "<ending>"]}
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


def test_a_bare_choice_before_another_menu(tmp_path: Path) -> None:
    """Skip shows nothing and the next menu follows at once: Skip comes to
    that menu, not to a choice inside it."""
    manifest, _ledger = both(
        tmp_path, Ask("gate", ("Skip", []), ("Knock", ["You knock."]),
                      ("Leave", [END])),
        Ask("hall", ("Sit", ["You sit."]), ("Stand", ["You stand."])),
        "Dusk.")
    said = lines(manifest)
    for first in (("Skip",), ("Knock",)):
        for then, line in (("Sit", "You sit."), ("Stand", "You stand.")):
            assert said[(*first, then)][-2:] == [line, "Dusk."]
    assert said[("Leave",)] == ["Leave"]
    once(manifest, "You sit.", "You stand.", "Dusk.")


def test_a_bare_return_in_a_nested_menu(tmp_path: Path) -> None:
    manifest, _ledger = both(
        tmp_path,
        Ask("gate", ("Cross", ["The bridge.", Ask(
            "plank", ("Go on", []), ("Give up", [END])), "The far bank."]),
            ("Wait", ["You wait."])), "Dusk.", alone=True)
    assert shown(manifest) == {
        ("Cross", "Go on"): ["The bridge.", "Go on", "The far bank.",
                             "Dusk."],
        ("Cross", "Give up"): ["The bridge.", "Give up", "<ending>"],
        ("Wait",): ["You wait.", "Dusk."]}


def test_a_bare_choice_going_further_than_bare_endings(tmp_path: Path
                                                       ) -> None:
    """Stay and Rest show nothing and the story ends past their menu; Go
    shows nothing either and jumps on to dusk, where Wait comes too."""
    manifest, _ledger = both(
        tmp_path, Ask("gate", ("Cross", [Ask(
            "plank", ("Stay", []), ("Rest", []), ("Go", ["jump dusk"])),
            END]), ("Wait", [])), "label dusk:", "Dusk.", alone=True)
    assert lines(manifest) == {
        ("Cross", "Stay"): ["Cross", "Stay"],
        ("Cross", "Rest"): ["Cross", "Rest"],
        ("Cross", "Go"): ["Cross", "Go", "Dusk."],
        ("Wait",): ["Wait", "Dusk."]}
    once(manifest, "Dusk.")


@pytest.mark.parametrize("form", FORMS)
def test_bare_choices_with_no_ending_among_them_stay_a_stat_choice(
        tmp_path: Path, form: str) -> None:
    """A near miss: neither choice shows anything and both go on, as
    before a decision of their lines alone."""
    out, manifest, ledger = convert(
        tmp_path, told(form, Ask("gate", ("Left", []), ("Right", [])),
                       "The gate."), "")
    assert shown(manifest) == {("Left",): ["Left", "The gate."],
                               ("Right",): ["Right", "The gate."]}
    assert [r["result"] for r in manifest["branches"][0]["routes"]] == [
        "continue", "continue"]
    assert menu_reports(ledger) == []
    check_folder(tmp_path, out, manifest)


# --- 5: a chance ----------------------------------------------------------------

def test_an_arm_of_a_chance_ends_only_itself(tmp_path: Path) -> None:
    manifest, _ledger = both(
        tmp_path, ROLL.strip(),
        Ask("gate", ("Cross", ["The bridge.", Ask(
            "plank", ("", ["It breaks.", END]), ("", ["It holds."]),
            chance=True), "The far bank."]), ("Wait", ["You wait."])),
        "Dusk.", alone=True)
    assert lines(manifest) == {
        ("Cross", ONE): ["The bridge.", "It breaks."],
        ("Cross", NOT_ONE): ["The bridge.", "It holds.", "The far bank.",
                             "Dusk."],
        ("Wait",): ["You wait.", "Dusk."]}


@pytest.mark.parametrize("bare", [0, 1])
def test_a_bare_arm_of_a_chance_that_returns_is_an_ending(tmp_path: Path,
                                                          bare: int) -> None:
    """The arm that only returns is a route ending there, whichever it is.
    Before, the chain was read in a row and the ending lost."""
    arms = [[END], []] if bare == 0 else [[], [END]]
    manifest, ledger = both(
        tmp_path, ROLL.strip(),
        Ask("plank", ("", arms[0]), ("", arms[1]), chance=True),
        "The far bank.", alone=True)
    named = [ONE, NOT_ONE]
    assert reasons(ledger, "if chain unsupported") == []
    said = shown(manifest)
    assert set(said) == {(name,) for name in named}
    assert said[(named[bare],)][-1] == "<ending>"
    assert "The far bank." not in said[(named[bare],)]
    assert said[(named[1 - bare],)][-1] == "The far bank."


def test_a_test_of_the_games_own_with_a_bare_return_stays_in_a_row(
        tmp_path: Path) -> None:
    """A near miss: the test reads a value the story sets, no chance."""
    _out, manifest, _ledger = convert(tmp_path, (
        "    $ lamp = True\n    if lamp:\n        pass\n    else:\n"
        '        return\n    "The far bank."\n    return\n'), "")
    assert manifest.get("branches", []) == []
    assert texts(manifest)[-1] == "The far bank."


# --- a later menu that goes back ----------------------------------------------

def test_a_menu_past_a_loop_goes_back_to_it(tmp_path: Path) -> None:
    """Board is the pier's only choice that does not come back to it, and
    Turn, in the next menu, goes back to the pier: to that choice, not to
    its own. Before, the labels form said its own, or read it in a row."""
    manifest, _ledger = both(
        tmp_path,
        Ask("pier", ("Look", ["You look.", "jump pier"]), ("Board", [
            "The deck.", Ask("deck", ("Turn", ["You turn.", "jump pier"]),
                             ("Sail", ["You sail."]))]), hub="The pier."),
        "Dusk.", alone=True)
    assert back_to(manifest, decision(manifest, "Turn", "Sail")) == {
        "Turn": "Look"}
    assert lines(manifest)[("Board", "Sail")][-2:] == ["You sail.", "Dusk."]


@pytest.mark.usefixtures("long_scenes")
def test_a_loop_whose_way_on_comes_to_content_read_before_stays_a_choice(
        tmp_path: Path) -> None:
    """A near miss: what follows the deck falls into the porch, called
    before, which no route can hold; Board does not hold it then, and the
    pier's menu stays a decision."""
    out, manifest, ledger = convert(tmp_path, (
        "    call porch\n    jump pier\nlabel pier:\n"
        '    "The pier."\n    menu:\n        "Look":\n'
        '            "You look."\n            jump pier\n'
        '        "Board":\n            "You board."\n    "The deck."\n'
        '    menu:\n        "Turn":\n            "You turn."\n'
        '            jump pier\n        "Sail":\n            "You sail."\n'
        '    "The sea."\nlabel porch:\n    "The porch."\n    return\n'), "")
    assert menu_reports(ledger) == rejoins(ledger) == []
    found = decision(manifest, "Look", "Board")
    assert [r["result"] for r in found["routes"]] == ["return", "continue"]
    once(manifest, "The deck.", "The sea.")
    check_folder(tmp_path, out, manifest)


def test_a_later_way_back_beside_one_to_content_read_before(tmp_path: Path
                                                            ) -> None:
    """A near miss: Board cannot hold all that follows the deck, one choice
    there ending in the porch, called before, where Swim comes too; Turn
    still goes back to the pier's menu."""
    out, manifest, ledger = convert(tmp_path, (
        "    call porch\n    jump pier\nlabel pier:\n"
        '    "The pier."\n    menu:\n        "Look":\n'
        '            "You look."\n            jump pier\n'
        '        "Board":\n            "You board."\n    "The deck."\n'
        '    menu:\n        "Turn":\n            "You turn."\n'
        '            jump pier\n        "Sail":\n            "You sail."\n'
        '            jump porch\n        "Swim":\n'
        '            "You swim."\n    "The sea."\n'
        'label porch:\n    "The porch."\n    return\n'), "")
    assert menu_reports(ledger) == rejoins(ledger) == []
    pier = decision(manifest, "Look", "Board")
    deck = decision(manifest, "Turn", "Sail", "Swim")
    assert "returnTo" not in pier["routes"][0]
    assert deck["routes"][0]["returnTo"] == pier["id"]
    once(manifest, "The deck.", "The sea.")
    check_folder(tmp_path, out, manifest)
