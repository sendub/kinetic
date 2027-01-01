"""A label called from several places (docs/plan.md Phase 69 item 9;
docs/extracting.md, "Labels called again").

Ren'Py plays a label at each of its calls, and so does the folder: a later
call is laid out where it stands, with ids of its own, a long scene that
several routes call on their way to one place is one scene they share, and
what is not read again is in the ledger with its reason. Each case is a
synthetic project extracted end to end, read choice by choice in Ren'Py's
order (test_straight_after.readings) and walked in the player.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from kinetic_extract import called_again
from test_cues_after_nested_menus import sounds
from test_jump_menus import (REPO_ROOT, check_folder, menu_reports,
                             run_kinetic, shape, texts)
from test_renpy_translations import ident
from test_routes_leaving_early import decision, lines
from test_scenes_at_depths import once, rejoins
from test_straight_after import ROLL, menu
from test_untied_chains import convert, reasons, shown

pytestmark = pytest.mark.browser

LONG = [f"Step {n} of the climb." for n in range(1, 25)]
CLIMB = "label climb:\n" + "".join(f'    "{x}"\n' for x in LONG) \
    + "    return\n"
BELL = 'label bell:\n    "A bell rings."\n    "Birds rise."\n    return\n'


def say(*words: str) -> str:
    return "".join(f'    "{w}"\n' for w in words)


def left(ledger: dict) -> list[tuple[str, int | None]]:
    """Why each call read nothing again, and the items it would show."""
    return [(e["reason"], e.get("items"))
            for e in ledger["walk"]["callsNotRepeated"]]


def repeats(ledger: dict) -> dict[str, tuple[str, str]]:
    return {name: (entry["repeats"]["of"], entry["repeats"]["call"])
            for name, entry in ledger["items"].items() if "repeats" in entry}


def ids(manifest: dict, text: str) -> list[str]:
    return [i["id"] for i in manifest["items"] if i.get("text") == text]


def read(tmp_path: Path, script: str, *args: str) -> tuple[dict, dict]:
    """``script`` converted and walked; nothing is left in a row."""
    out, manifest, ledger = convert(tmp_path, script, "", *args)
    assert menu_reports(ledger) == rejoins(ledger) == []
    check_folder(tmp_path, out, manifest)
    return manifest, ledger


# --- a short scene -----------------------------------------------------------

def test_a_label_called_twice_is_read_at_each_call(tmp_path: Path) -> None:
    manifest, ledger = read(tmp_path, (
        "    call bell\n" + say("You walk on.") + "    call bell\n"
        + say("You stop.") + "    return\n" + BELL))
    assert texts(manifest) == [
        "Lead.", "A bell rings.", "Birds rise.", "You walk on.",
        "A bell rings.", "Birds rise.", "You stop."]
    assert left(ledger) == []
    # The first reading has the ids it has alone, and the lines after a later
    # one the numbers they have without it.
    first, later = ids(manifest, "A bell rings.")
    assert [ids(manifest, x) for x in ("You walk on.", "You stop.")] == [
        ["line-004"], ["line-005"]]
    assert first == "line-002"
    assert repeats(ledger) == {
        later: ("line-002", "start/bell:2"),
        ids(manifest, "Birds rise.")[1]: ("line-003", "start/bell:2")}
    assert later.startswith("line-002-")


def test_each_route_reads_the_label_it_calls(tmp_path: Path) -> None:
    manifest, _ledger = read(tmp_path, menu(
        ("Left", '"You go left."\ncall bell'),
        ("Right", '"You go right."\ncall bell\n"You wait."'),
        ("Back", '"You go back."')) + say("Home.") + "    return\n" + BELL)
    rung = ["A bell rings.", "Birds rise."]
    assert lines(manifest) == {
        ("Left",): ["You go left.", *rung, "Home."],
        ("Right",): ["You go right.", *rung, "You wait.", "Home."],
        ("Back",): ["You go back.", "Home."]}


def test_a_label_in_a_label_is_read_at_each_call_of_either(
        tmp_path: Path) -> None:
    manifest, ledger = read(tmp_path, (
        "    call gate\n" + say("Noon.") + "    call gate\n" + say("Dusk.")
        + "    call bell\n    return\n"
        "label gate:\n    \"The gate.\"\n    call bell\n"
        '    "It opens."\n    return\n' + BELL))
    rung = ["A bell rings.", "Birds rise."]
    gate = ["The gate.", *rung, "It opens."]
    assert texts(manifest) == ["Lead.", *gate, "Noon.", *gate, "Dusk.", *rung]
    assert len(set(ids(manifest, "A bell rings."))) == 3
    assert {call for _of, call in repeats(ledger).values()} == {
        "start/gate:2", "start/gate:2/bell:1", "start/bell:1"}


# --- a long scene ------------------------------------------------------------

def test_routes_calling_a_long_scene_go_through_one(tmp_path: Path) -> None:
    manifest, ledger = read(tmp_path, menu(
        ("Rope", '"You take a rope."\ncall climb'),
        ("Boots", '"You take boots."\ncall climb'),
        ("Rest", '"You rest."')) + say("The top.") + "    return\n" + CLIMB)
    once(manifest, *LONG)
    assert lines(manifest) == {
        ("Rope",): ["You take a rope.", *LONG, "The top."],
        ("Boots",): ["You take boots.", *LONG, "The top."],
        ("Rest",): ["You rest.", "The top."]}
    found = decision(manifest, "Rope", "Boots", "Rest")
    (span,) = found["shared"]
    assert [r.get("then") for r in found["routes"]] == [
        span["id"], span["id"], None]
    assert left(ledger) == [] and repeats(ledger) == {}


def test_a_long_scene_called_again_is_laid_out_anew(tmp_path: Path) -> None:
    manifest, _ledger = read(tmp_path, menu(
        ("Rope", '"You take a rope."\ncall climb'),
        ("Boots", '"You take boots."\ncall climb')) + say("The top.")
        + "    call climb\n" + say("Higher.") + "    return\n" + CLIMB)
    assert texts(manifest).count(LONG[0]) == 2
    assert lines(manifest) == {
        (pick,): [line, *LONG, "The top.", *LONG, "Higher."]
        for pick, line in (("Rope", "You take a rope."),
                           ("Boots", "You take boots."))}


def test_a_long_scene_going_on_elsewhere_is_laid_out_at_each_call(
        tmp_path: Path) -> None:
    manifest, _ledger = read(tmp_path, menu(
        ("Rope", 'call climb\n"You tie the rope."'),
        ("Boots", 'call climb\n"You rub your feet."')) + say("The top.")
        + "    return\n" + CLIMB)
    assert texts(manifest).count(LONG[0]) == 2
    assert lines(manifest) == {
        ("Rope",): [*LONG, "You tie the rope.", "The top."],
        ("Boots",): [*LONG, "You rub your feet.", "The top."]}


def test_long_scenes_past_a_tenth_are_left_out_longest_first(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(called_again, "GROWTH_MIN", 30)
    longer = CLIMB.replace("climb:", "slope:").replace("climb.", "slope.") \
        .replace("    return\n", '    "The slope ends."\n    return\n')
    calls = "    call slope\n    call climb\n    call bell\n"
    manifest, ledger = read(tmp_path, (
        calls + say("Once more.") + calls + say("The top.") + "    return\n"
        + CLIMB + longer + BELL))
    assert texts(manifest).count("Step 1 of the slope.") == 1
    assert texts(manifest).count(LONG[0]) == 2
    assert texts(manifest).count("A bell rings.") == 2
    assert left(ledger) == [(called_again.TOO_LONG, 25)]


def test_a_shared_scene_does_not_stand_in_an_arm_never_taken(
        tmp_path: Path) -> None:
    """The first of the calls that share a scene is in an arm no value
    takes: the scene stands at another."""
    manifest, _ledger = read(tmp_path, menu(
        ("Rope", '"You take a rope."\nif tea == 5:\n    "Never said."\n'
         "    call climb\nelse:\n    \"You look up.\"\njump top"),
        ("Boots", '"You take boots."\ncall climb'),
        ("Gloves", '"You take gloves."\ncall climb'),
        ("Rest", '"You rest."')) + "    jump top\n" + CLIMB
        + 'label top:\n    "The top."\n    return\n')
    once(manifest, *LONG)
    assert lines(manifest) == {
        ("Rope",): ["You take a rope.", "You look up.", "The top."],
        ("Boots",): ["You take boots.", *LONG, "The top."],
        ("Gloves",): ["You take gloves.", *LONG, "The top."],
        ("Rest",): ["You rest.", "The top."]}


def test_a_call_that_reads_only_a_new_arm_is_listed(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A long scene left out shows only the arm its call's argument takes
    that no earlier call read: the ledger says so."""
    monkeypatch.setattr(called_again, "GROWTH_MIN", 5)
    _out, manifest, ledger = convert(tmp_path, (
        "    call climb(1)\n" + say("Once more.") + "    call climb(2)\n"
        + say("The top.") + "    return\n"
        + CLIMB.replace("climb:", "climb(n):").replace(
            "    return\n", "    if n == 1:\n        \"Tired.\"\n"
            "    else:\n        \"Very tired.\"\n    return\n")), "")
    assert texts(manifest) == ["Lead.", *LONG, "Tired.", "Once more.",
                               "Very tired.", "The top."]
    # The items of the arm this call takes, not of both.
    assert left(ledger) == [(called_again.TOO_LONG, 25)]


# --- what a call never comes back from ---------------------------------------

def test_a_label_that_never_returns_is_read_as_a_jump(tmp_path: Path) -> None:
    """What follows such a call is never played, and routes that call it
    meet there, as jumps would."""
    made = {}
    for word in ("call", "jump"):
        (tmp_path / word).mkdir()
        _out, made[word], ledger = convert(tmp_path / word, menu(
            ("Stay", f'"You stay."\n{word} night\n"Never said."'),
            ("Go", f'"You go."\n{word} night')) + "    return\n"
            'label night:\n    "Night falls."\n    jump sunup\n'
            'label sunup:\n    "The sun comes up."\n'
            + menu(("Sleep", '"You sleep."\njump night'),
                   ("Walk", '"You walk."\njump sunup')), "")
        assert left(ledger) == []
    assert made["call"]["items"] == made["jump"]["items"]
    assert made["call"].get("branches") == made["jump"].get("branches")
    once(made["call"], "Night falls.", "The sun comes up.")


TILL = menu(("Walk", '"You walk."\ncall till'),
            ("Ride", '"You ride."\ncall till'))


@pytest.mark.parametrize("action", [
    "Return()", 'ui.jumps("paid")', 'If(tea, Return(), NullAction())'])
def test_a_loop_a_screen_may_end_comes_back(tmp_path: Path, action: str
                                            ) -> None:
    """A label going round under a screen whose button may leave it, by a
    way the converter does not read, is no label that never returns: what
    follows its call is read."""
    _out, manifest, _ledger = convert(tmp_path, (
        TILL + say("You pay.") + "    return\n"
        "label till:\n    show screen coins\n    \"Count them.\"\n"
        "    jump till\nlabel paid:\n    hide screen coins\n    return\n"),
        "screen coins():\n    use tray\nscreen tray():\n"
        f'    textbutton "Pay" action {action}\n'
        '    textbutton "Add" action SetVariable("tea", tea + 1)\n')
    assert "You pay." in texts(manifest)


def test_a_loop_no_button_ends_never_comes_back(tmp_path: Path) -> None:
    _out, manifest, _ledger = convert(tmp_path, (
        TILL + say("Never said.") + "    return\n"
        "label till:\n    show screen coins\n    \"Count them.\"\n"
        "    jump till\n"),
        'screen coins():\n    textbutton "Add" action [SetVariable("tea", '
        'tea + 1), Play("sound", "clink.ogg")]\n')
    once(manifest, "Count them.")
    assert "Never said." not in texts(manifest)


def test_a_menu_before_a_loop_without_end_stays_a_decision(tmp_path: Path
                                                           ) -> None:
    """Its choices meet at the call, though the story never ends past it."""
    out, manifest, ledger = convert(tmp_path, (
        menu(("Early", '"You rise."'), ("Late", '"You doze."\ncall town'))
        + "    call town\n" + say("Never said.") + "    return\n"
        "label town:\n    \"The square.\"\n    call screen ways\n"
        "    jump town\nlabel mill:\n    \"Flour is in the air.\"\n"
        "    jump town\n"),
        'screen ways():\n    textbutton "Mill" action Jump("mill")\n')
    assert decision(manifest, "Early", "Late")
    assert menu_reports(ledger) == []
    assert "Never said." not in texts(manifest)
    check_folder(tmp_path, out, manifest)


def test_a_label_calling_itself_ends(tmp_path: Path) -> None:
    """The call inside it is passed over, at each call from elsewhere."""
    manifest, ledger = read(tmp_path, (
        "    call stairs\n" + say("Halfway.") + "    call stairs\n"
        + say("The top.") + "    return\n"
        'label stairs:\n    "A step."\n'
        + menu(("Climb", '"You climb."\ncall stairs'), ("Rest", '"You rest."'))
        + '    "A landing."\n    return\n'))
    did = {"Climb": "You climb.", "Rest": "You rest."}
    assert lines(manifest) == {
        (a, b): ["A step.", did[a], "A landing.", "Halfway.",
                 "A step.", did[b], "A landing.", "The top."]
        for a in did for b in did}
    assert left(ledger) == [(called_again.UNDER_WAY, None)]


def test_labels_calling_each_other_end(tmp_path: Path) -> None:
    manifest, ledger = read(tmp_path, (
        "    call left_bank\n" + say("Noon.") + "    call right_bank\n"
        + say("Dusk.") + "    return\n"
        'label left_bank:\n    "The left bank."\n'
        + menu(("Cross", "call right_bank"), ("Sit", '"You sit."'))
        + "    return\n"
        'label right_bank:\n    "The right bank."\n'
        + menu(("Row", "call left_bank"), ("Fish", '"You fish."'))
        + "    return\n"))
    # Each is read where the other calls it, and not once more inside that.
    assert lines(manifest)["Cross", "Fish", "Row", "Sit"] == [
        "The left bank.", "The right bank.", "You fish.", "Noon.",
        "The right bank.", "The left bank.", "You sit.", "Dusk."]
    assert {why for why, _items in left(ledger)} == {called_again.UNDER_WAY}


# --- menus, tests and values -------------------------------------------------

def test_a_menu_is_a_decision_at_each_call(tmp_path: Path) -> None:
    script = (
        "    call stall\n" + say("You walk on.") + "    call stall\n"
        + say("Home.") + "    return\n"
        'label stall:\n    "A stall."\n'
        + menu(("Tea", '"You drink tea."'), ("Soup", '"You eat soup."'))
        + '    "You pay."\n    return\n')
    manifest, _ledger = read(tmp_path, script)
    first, later = manifest["branches"]
    assert first["id"] != later["id"] \
        and later["id"].startswith(first["id"] + "-")
    had = {"Tea": "You drink tea.", "Soup": "You eat soup."}
    assert lines(manifest) == {
        (a, b): ["A stall.", had[a], "You pay.", "You walk on.",
                 "A stall.", had[b], "You pay.", "Home."]
        for a in had for b in had}


def test_a_test_on_an_argument_goes_by_its_call(tmp_path: Path) -> None:
    """Two routes call one label with different arguments; before, its test
    was asked of the reader or read by the first call's."""
    manifest, _ledger = read(tmp_path, menu(
        ("Coin", '"You pay."\ncall door("coin")'),
        ("Key", '"You turn it."\ncall door("key")')) + say("Inside.")
        + "    call door(\"key\")\n    return\n"
        'label door(what):\n    if what == "coin":\n'
        '        "A slot clinks."\n    else:\n        "A lock turns."\n'
        '    "The door opens."\n    return\n')
    rest = ["The door opens.", "Inside.", "A lock turns.", "The door opens."]
    assert lines(manifest) == {
        ("Coin",): ["You pay.", "A slot clinks.", *rest],
        ("Key",): ["You turn it.", "A lock turns.", *rest]}


def test_a_value_set_in_a_called_scene_goes_by_the_call(tmp_path: Path
                                                        ) -> None:
    manifest, _ledger = read(tmp_path, (
        "    call pour\n    \"Outside.\"\n    if tea == 1:\n"
        "        \"Warm hands.\"\n    else:\n        \"Cold hands.\"\n"
        "    \"Inside.\"\n    call pour\n    \"Out again.\"\n"
        "    if tea == 1:\n        \"A warm walk.\"\n"
        "    else:\n        \"A cold walk.\"\n    return\n"
        "label pour:\n"
        + menu(("Pour", '$ tea = 1\n"You pour."'),
               ("Leave", '$ tea = 0\n"You leave it."')) + "    return\n"))
    said = {"Pour": ("You pour.", "Warm hands.", "A warm walk."),
            "Leave": ("You leave it.", "Cold hands.", "A cold walk.")}
    assert lines(manifest) == {
        (a, b): [said[a][0], "Outside.", said[a][1], "Inside.", said[b][0],
                 "Out again.", said[b][2]]
        for a in said for b in said}


def test_a_value_most_calls_give_is_only_theirs(tmp_path: Path) -> None:
    manifest, _ledger = read(tmp_path, (
        "    call weigh(2)\n    call weigh(2)\n    call weigh(1)\n"
        + say("Done.") + "    return\nlabel weigh(what):\n"
        "    if what == 1:\n        \"Light.\"\n"
        "    else:\n        \"Heavy.\"\n    return\n"))
    assert texts(manifest) == ["Lead.", "Heavy.", "Heavy.", "Light.", "Done."]


def test_a_chance_is_drawn_at_each_call(tmp_path: Path) -> None:
    manifest, _ledger = read(tmp_path, (
        "    call toss\n" + say("Again.") + "    call toss\n" + say("Done.")
        + "    return\nlabel toss:\n" + ROLL
        + "    if dice == 1:\n        \"Heads.\"\n"
        "    else:\n        \"Tails.\"\n    return\n"))
    assert sorted(lines(manifest).values()) == [
        [a, "Again.", b, "Done."] for a in ("Heads.", "Tails.")
        for b in ("Heads.", "Tails.")]


def test_a_called_menu_goes_back_at_each_call(tmp_path: Path) -> None:
    """A way back inside a called label comes to that call's menu."""
    manifest, _ledger = read(tmp_path, (
        "    call desk\n" + say("Later.") + "    call desk\n" + say("Home.")
        + "    return\nlabel desk:\n    \"A desk.\"\n"
        + menu(("Read", '"You read."\njump desk'), ("Stand", '"You stand."'))
        + "    return\n"))
    first, later = manifest["branches"]
    assert [r["result"] for r in first["routes"]] == ["return", "continue"]
    assert [r["result"] for r in later["routes"]] == ["return", "continue"]
    assert lines(manifest)["Stand", "Stand"] == [
        "A desk.", "You stand.", "Later.", "A desk.", "You stand.", "Home."]


def test_a_label_leaving_for_the_story_comes_back(tmp_path: Path) -> None:
    """A called label that jumps on into what the story comes to by itself:
    its `return` is the call's, and the story then reads that scene again."""
    manifest, _ledger = read(tmp_path, (
        "    call gate\n" + say("Noon.") + "    call gate\n" + say("Dusk.")
        + "    jump bank\n"
        "label gate:\n    \"The gate.\"\n"
        + menu(("Down", '"You go down."\njump bank'), ("Stay", '"You stay."'))
        + '    "It shuts."\n    return\n'
        "label bank:\n    \"The bank.\"\n    return\n"))
    did = {"Down": ["You go down.", "The bank."],
           "Stay": ["You stay.", "It shuts."]}
    assert lines(manifest) == {
        (a, b): ["The gate.", *did[a], "Noon.", "The gate.", *did[b],
                 "Dusk.", "The bank."] for a in did for b in did}


# --- pictures, music and boxes -----------------------------------------------

def test_picture_and_music_are_those_of_the_call(tmp_path: Path) -> None:
    sounds(tmp_path, "tide", "wind", "door")
    out, manifest, _ledger = convert(tmp_path, (
        "    scene yard\n    play music \"audio/tide.ogg\"\n"
        + say("In the yard.") + "    call knock\n"
        "    scene shore\n    play music \"audio/wind.ogg\"\n"
        + say("On the shore.") + "    call knock\n" + say("Quiet.")
        + "    return\nlabel knock:\n    play sound \"audio/door.ogg\"\n"
        '    "A knock."\n    return\n'), "")
    check_folder(tmp_path, out, manifest)
    assert shown(manifest) == {(): [
        "[yard]", "In the yard.", "A knock.", "[shore]", "On the shore.",
        "A knock.", "Quiet."]}
    knocks = [i["audio"] for i in manifest["items"]
              if i.get("text") == "A knock."]
    assert [k["sfx"] for k in knocks] == [
        [{"track": "door", "channel": "sound"}]] * 2
    assert {i["text"]: i["audio"]["music"] for i in manifest["items"]
            if "music" in i.get("audio", {})} == {
        "In the yard.": "tide", "On the shore.": "wind"}
    assert len(manifest["audio"]["tracks"]) == 3


def test_a_page_of_text_runs_on_at_each_call(tmp_path: Path) -> None:
    out, manifest, _ledger = convert(tmp_path, (
        "    n \"Dear friend.\"\n    call sign\n    nvl clear\n"
        "    n \"Dear town.\"\n    call sign\n    return\n"
        "label sign:\n    n \"Yours.\"\n    return\n"),
        "define n = Character(None, kind=nvl)\n")
    check_folder(tmp_path, out, manifest)
    page = [(i["text"], i.get("box"), i.get("boxClear", False))
            for i in manifest["items"][1:]]
    assert page == [("Dear friend.", "nvl", False), ("Yours.", "nvl", False),
                    ("Dear town.", "nvl", True), ("Yours.", "nvl", False)]


# --- ids, translations and the tools -----------------------------------------

TWICE = ("    call bell\n" + say("You walk on.") + "    call bell\n"
         + say("You stop.") + "    return\n")


def test_ids_hold_when_calls_come_and_go_elsewhere(tmp_path: Path) -> None:
    """A later call keeps its ids when another is added or taken away before
    it, and names itself by its `from` clause."""
    here = {}
    for name, script in {
            "two": TWICE.replace("    call bell\n" + say("You stop."),
                                 "    call bell from evening\n"
                                 + say("You stop.")),
            "three": TWICE.replace(say("You walk on."), say("You walk on.")
                                   + "    call bell from noon\n")
            .replace("    call bell\n" + say("You stop."),
                     "    call bell from evening\n" + say("You stop."))
            }.items():
        (tmp_path / name).mkdir()
        _out, here[name], _ledger = convert(tmp_path / name, script + BELL,
                                            "")
    assert ids(here["two"], "A bell rings.") == [
        ids(here["three"], "A bell rings.")[k] for k in (0, 2)]
    assert ids(here["two"], "You stop.") == ids(here["three"], "You stop.")


def test_a_shipped_folder_keeps_its_ids(tmp_path: Path) -> None:
    before, after = tmp_path / "before", tmp_path / "after"
    before.mkdir()
    after.mkdir()
    out, old, _ledger = convert(before, TWICE + BELL, "")
    new_out, new, ledger = convert(
        after, say("You wake.") + "    call bell\n" + say("Up.") + TWICE
        + BELL, "", "--previous", str(out))
    kept = dict(zip(
        [i["id"] for i in new["items"] if i.get("text") not in (
            "You wake.", "Up.")][3:],
        [i["id"] for i in old["items"]][1:]))
    # Both of the shipped calls keep theirs, the new first one has its own.
    assert kept and all(a == b for a, b in kept.items())
    was = {i["id"] for i in old["items"]}
    assert ids(new, "A bell rings.")[0] not in was
    assert ledger["previousIds"]["items"]["dropped"] == []
    check_folder(after, new_out, new)


def test_a_repeated_line_is_translated_wherever_it_stands(tmp_path: Path
                                                          ) -> None:
    folder = tmp_path / "proj" / "game" / "tl" / "french"
    folder.mkdir(parents=True)
    line = ident("bell", '"A bell rings."')
    (folder / "script.rpy").write_text(
        f'translate french {line}:\n\n    # "A bell rings."\n'
        '    "Une cloche sonne."\n\ntranslate french strings:\n\n'
        '    old "Tea"\n    new "Du the"\n', "utf-8")
    out, manifest, _ledger = convert(tmp_path, (
        "    call bell\n    call bell\n    return\n"
        'label bell:\n    "A bell rings."\n'
        + menu(("Tea", '"Tea it is."'), ("Soup", '"Soup it is."'))
        + "    return\n"), "")
    (made,) = out.glob("lang/*.json")
    told = json.loads(made.read_text("utf-8"))
    assert [told["items"][x]["text"] for x in ids(
        manifest, "A bell rings.")] == ["Une cloche sonne."] * 2
    assert [told["decisions"][b["id"]]["routes"][b["routes"][0]["id"]][
        "text"] for b in manifest["branches"]] == ["Du the"] * 2
    report = json.loads(run_kinetic("report", str(out), "--json").stdout)
    # The bell's line, the choice "Tea" and the question, at both.
    assert report["coverage"]["fr"]["translated"] == 6


def test_a_repeated_line_has_one_po_entry(tmp_path: Path) -> None:
    out, manifest, _ledger = convert(tmp_path, (
        "    call bell\n    call bell\n    return\n"
        'label bell:\n    "A bell rings."\n'
        + menu(("Tea", '"Tea it is."'), ("Soup", '"Soup it is."'))
        + "    return\n"), "")
    made = tmp_path / "proj.fr.po"

    def tool(*args: str) -> None:
        done = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "translations.py"),
             *args], capture_output=True, text=True)
        assert done.returncode == 0, done.stdout + done.stderr

    tool("export", str(out), "fr", "--out", str(made))
    text = made.read_text("utf-8")
    assert [text.count(f'msgid "{x}"') for x in (
        "A bell rings.", "Tea", "Soup it is.")] == [1, 1, 1]
    assert "Shown again at 1 other place, with this translation." in text
    for old, new in {"A bell rings.": "Une cloche sonne.", "Tea": "Du the",
                     "Soup it is.": "Va pour la soupe."}.items():
        text = text.replace(f'msgid "{old}"\nmsgstr ""',
                            f'msgid "{old}"\nmsgstr "{new}"')
    made.write_text(text, "utf-8")
    tool("import", str(out), str(made))
    told = json.loads((out / "lang" / "fr.json").read_text("utf-8"))
    for line, new in (("A bell rings.", "Une cloche sonne."),
                      ("Soup it is.", "Va pour la soupe.")):
        assert [told["items"][x]["text"] for x in ids(manifest, line)] == [
            new] * 2
    assert [told["decisions"][b["id"]]["routes"][b["routes"][0]["id"]][
        "text"] for b in manifest["branches"]] == ["Du the"] * 2
    # Exported again, still one entry each.
    tool("export", str(out), "fr", "--out", str(made), "--force")
    assert made.read_text("utf-8").count('msgid "A bell rings."') == 1


def test_the_tools_read_a_repeated_scene(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, TWICE + BELL, "")
    said = run_kinetic("export", str(out)).stdout
    assert said.count("A bell rings.") == 2
    report = run_kinetic("report", str(out), "--json")
    assert report.returncode == 0, report.stderr
    assert ledger["coverage"]["placedLines"]["game/script.rpy"][
        str(1 + next(k for k, x in enumerate((
            tmp_path / "proj" / "game" / "script.rpy").read_text()
            .splitlines()) if "A bell rings." in x))] \
        == " ".join(ids(manifest, "A bell rings."))
    assert ledger["walk"]["linesUnreached"] == 0


# --- near misses -------------------------------------------------------------

def test_a_label_that_shows_nothing_is_not_read_again(tmp_path: Path) -> None:
    manifest, ledger = read(tmp_path, (
        "    call count_up\n" + say("One.") + "    call count_up\n"
        + say("Two.") + "    return\n"
        "label count_up:\n    $ tea += 1\n    return\n"))
    assert texts(manifest) == ["Lead.", "One.", "Two."]
    assert left(ledger) == [(called_again.NOTHING, None)]


def code(count: int) -> str:
    return "".join(f"    $ tally{n} = {n}\n" for n in range(count))


def test_a_label_that_is_mostly_code_is_not_read_again(tmp_path: Path
                                                       ) -> None:
    """One with a sound and little code is (near miss)."""
    sounds(tmp_path, "door", "wind")
    calls = "    call latch\n" + say("One.") + "    call gust\n" \
        + say("Two.")
    manifest, ledger = read(tmp_path, (
        calls * 2 + "    return\n"
        "label latch:\n    play sound \"audio/door.ogg\"\n" + code(30)
        + "    return\nlabel gust:\n    play sound \"audio/wind.ogg\"\n"
        + code(9) + "    return\n"))
    assert texts(manifest) == ["Lead.", *["One.", "Two."] * 2]
    assert [[c["track"] for c in i.get("audio", {}).get("sfx", [])]
            for i in manifest["items"] if "text" in i] == [
        [], ["door"], ["wind"], [], ["wind"]]
    assert left(ledger) == [(called_again.CODE, None)]


def test_a_scene_counts_by_its_code_where_that_is_more(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two lines and a hundred statements count as 25 items each time."""
    monkeypatch.setattr(called_again, "GROWTH_MIN", 60)
    manifest, ledger = read(tmp_path, (
        "".join("    call bell\n" + say(f"Mile {n}.") for n in range(5))
        + "    return\n" + BELL.replace("    return\n", code(100)
                                       + "    return\n")))
    assert texts(manifest).count("A bell rings.") == 3
    assert left(ledger) == [(called_again.TOO_LONG, 2)] * 2


def test_an_arm_no_call_takes_is_no_line_unread(tmp_path: Path) -> None:
    """Both labels play the shore, so the second is read in a copy: the arm
    its one call leaves out counts as where the label is read itself."""
    manifest, ledger = read(tmp_path, (
        "    call ferry\n" + say("One.") + "    call path(1)\n" + say("Two.")
        + "    return\nlabel ferry:\n    \"You cross.\"\n    jump shore\n"
        "label path(n):\n    if n == 1:\n        \"You walk.\"\n"
        "    else:\n        \"You run.\"\n    jump shore\n"
        'label shore:\n    "The shore."\n    return\n'))
    assert texts(manifest) == ["Lead.", "You cross.", "The shore.", "One.",
                               "You walk.", "The shore.", "Two."]
    assert ledger["walk"]["linesUnreached"] == 0


def test_an_arm_another_call_takes_is_not_reported_never_taken(
        tmp_path: Path) -> None:
    """Each call's reading leaves out the arms its value does not take: only
    the arm no reading takes is reported, the `else` here; and with no
    `else`, the case no arm tests, which the last call takes, is not."""
    script = ("    call path(1)\n" + say("One.") + "    call path(2)\n"
              + say("Two.") + "{more}    return\n"
              "label path(n):\n    if n == 1:\n        \"You walk.\"\n"
              "    elif n == 2:\n        \"You run.\"\n{other}"
              "    \"You arrive.\"\n    return\n")
    for more, other, wanted in (
            ("", '    else:\n        "You crawl."\n', ["else:"]),
            ("    call path(3)\n", "", [])):
        folder = tmp_path / ("else" if other else "none")
        folder.mkdir()
        _manifest, ledger = read(folder, script.format(more=more,
                                                       other=other))
        assert [r["statement"] for r in ledger["report"]
                if "never taken" in r["reason"]] == wanted


def test_a_label_called_once_and_jumped_to_is_read_twice(tmp_path: Path
                                                         ) -> None:
    """A called label the story also comes to by a jump."""
    manifest, _ledger = read(tmp_path, (
        "    call bell\n" + say("You walk on.") + "    jump bell\n" + BELL))
    assert texts(manifest) == [
        "Lead.", "A bell rings.", "Birds rise.", "You walk on.",
        "A bell rings.", "Birds rise."]


def test_a_story_that_calls_each_label_once_is_as_before(tmp_path: Path
                                                         ) -> None:
    manifest, ledger = read(tmp_path, (
        "    call bell\n" + say("You walk on.") + "    call climb\n"
        "    return\n" + BELL + CLIMB))
    assert [i["id"] for i in manifest["items"][1:]] == [
        f"line-{n:03d}" for n in range(2, len(manifest["items"]) + 1)]
    assert repeats(ledger) == {} and left(ledger) == []
    assert reasons(ledger, "a call") == [] and shape(manifest) == []


def test_short_scenes_calling_each_other_do_not_grow_for_ever(
        tmp_path: Path) -> None:
    """Each of fourteen labels calls the next twice: Ren'Py says the last
    one's line 8,192 times."""
    deep = "".join(f"label turn{n}:\n    call turn{n + 1}\n"
                   f"    call turn{n + 1}\n    return\n" for n in range(13))
    _out, manifest, ledger = convert(tmp_path, (
        "    call turn0\n    \"You sit down.\"\n    return\n" + deep
        + 'label turn13:\n    "The wheel turns."\n    return\n'), "")
    assert 100 < len(ids(manifest, "The wheel turns.")) <= 401
    assert ids(manifest, "You sit down.")
    left = [x["reason"] for x in ledger["walk"]["callsNotRepeated"]]
    assert set(left) == {
        "reading it again would make the story more than a tenth longer"}


def test_a_map_a_label_shows_is_read_once(tmp_path: Path) -> None:
    """Its rooms are not said again at the second call, but a reader may go
    to one from there: the shop's test is asked, not settled by what the
    first call has."""
    _out, manifest, ledger = convert(tmp_path, (
        "    call room\n" + menu(("Pour", '$ tea = 1\n"You pour."'),
                                ("Leave", '"You leave it."'))
        + "    call room\n    \"The end.\"\n    return\n"
        'label room:\n    "The room."\n    show screen map\n'
        '    "You look at the map."\n    return\n'
        'label shop:\n    "The shop."\n    if tea == 1:\n'
        '        "Warm hands."\n    else:\n        "Cold hands."\n'
        '    return\nlabel park:\n    "The park."\n    return\n'),
        "screen map():\n"
        '    textbutton "Shop" action Jump("shop")\n'
        '    textbutton "Park" action Jump("park")\n')
    assert [len(ids(manifest, text)) for text in (
        "The room.", "You look at the map.", "The shop.", "The park.",
        "The end.")] == [2, 2, 1, 1, 1]
    assert [r["label"] for r in manifest["branches"][0]["routes"]] == [
        "If you chose: Pour", "If you chose: Leave"]
    assert ledger["walk"]["labelsReached"] == 4
    assert left(ledger) == []
