"""A test straight after its menu (docs/plan.md Phase 69 item 6;
docs/extracting.md, "Conditions").

A chain on what the menu before it set, with nothing said between, is read
in that menu's choices: each goes on through the arm its value takes, and
the chain is no decision of its own (kinetic_extract.straight_after). Each
near miss stays the decision it was. Then the joins: a decision whose own
join shows nothing goes on where the story does, so it is not read in a
row. Each case is a synthetic project extracted end to end, read here
choice by choice (``readings``), validated and walked to the end as
test_jump_menus does.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from test_conditions import LEAD, decision_shape, extract
from test_cues_after_nested_menus import audio_of, sounds
from test_jump_menus import check_folder, detection, line_of, texts
from test_previous_ids import by_id

pytestmark = pytest.mark.browser

FOLLOWS = "Your earlier choice decides what follows."
NEXT = "Another choice follows."
READ_IN = "no decision of its own: nothing is said between it and the "
STATE = "default tea = 0\ndefault lamp = False\ndefault dice = 0\n"
# A value the converter cannot read: a test of it asks the reader.
ROLL = "    $ dice = renpy.random.randint(1, 2)\n"
PICTURES = ("yard", "shore")
NOT_ONE = "dice under 1 or dice 2 or more"
AFTER = '    "You drink."\n    return\n'


def convert(tmp_path: Path, script: str, *args: str
            ) -> tuple[Path, dict, dict]:
    images = tmp_path / "proj" / "game" / "images"
    images.mkdir(parents=True, exist_ok=True)
    for k, name in enumerate(PICTURES):
        Image.new("RGB", (32, 18), (90 + 60 * k, 60, 80)).save(
            images / f"{name}.png")
    out, manifest, ledger, _err = extract(tmp_path, STATE + LEAD + script,
                                          *args)
    return out, manifest, ledger


def menu(*choices: tuple[str, str], deep: int = 1) -> str:
    """A menu of (its text, its statements)."""
    pad = "    " * deep
    return f"{pad}menu:\n" + "".join(
        f'{pad}    "{text}":\n' + "".join(
            f"{pad}        {line}\n" for line in body.split("\n"))
        for text, body in choices)


def test(*arms: tuple[str, str]) -> str:
    """An `if` chain: (its head, its statements)."""
    return "".join(f"    {head}:\n" + "".join(
        f"        {line}\n" for line in body.split("\n"))
        for head, body in arms)


test.__test__ = False   # type: ignore[attr-defined]

DRINKS = menu(("Mint", "$ tea = 1"), ("Lemon", "$ tea = 2"))
STEAM = test(("if tea == 1", '"Mint steam."'), ("else", '"Lemon steam."'))


def readings(manifest: dict) -> dict[tuple[str, ...], list[str]]:
    """What the reader is shown for each way to pick, from the opening:
    the picks' labels -> each line, and each picture as `[its name]` where
    it changes. By docs/content-format.md, "Branches"."""
    items = manifest["items"]
    at = {item["id"]: k for k, item in enumerate(items)}
    by_id = {d["id"]: d for d in manifest.get("branches", [])}
    spans = {s["id"]: (d["id"], s) for d in by_id.values()
             for s in d.get("shared", []) + d.get("sharedHolding", [])}
    after: dict[int, str] = {}
    for d in by_id.values():
        after[at[d["after"]]] = d["id"]
    out: dict[tuple[str, ...], list[str]] = {}

    def matches(when: list[Any], decision: dict, picks: dict) -> bool:
        return any(
            picks.get(decision["follows"]) == way[0] and all(
                picks.get(way[n]) == way[n + 1]
                for n in range(1, len(way), 2))
            for way in ([w] if isinstance(w, str) else w for w in when))

    def read(k: int | None, frames: tuple, picks: dict,
             said: tuple[str, ...], shown: tuple[str, ...], picture: str
             ) -> None:
        while k is not None and k < len(items):
            item = items[k]
            if item["type"] != "text":
                name = item["id"].rsplit("-", 1)[0]
                if name != picture:
                    picture, shown = name, (*shown, f"[{name}]")
            if item.get("text"):
                shown = (*shown, item["text"])
            decision = by_id.get(after.get(k, ""))
            if decision is not None:
                routes = decision["routes"]
                asked = "follows" not in decision
                if not asked:
                    routes = [r for r in routes
                              if matches(r["when"], decision, picks)]
                    assert len(routes) == 1, (decision["id"], said)
                for route in routes:
                    read(at[route["start"]],
                         (*frames, (decision["id"], route)),
                         {**picks, decision["id"]: route["id"]},
                         (*said, route["label"]) if asked else said,
                         shown, picture)
                return
            k += 1
            while frames and k is not None and (
                    k > at[frames[-1][1]["end"]]):
                owner, span = frames[-1]
                if span.get("then"):
                    owner, span = spans[span["then"]]
                    while frames[-1][0] != owner:
                        frames = frames[:-1]
                    frames = (*frames[:-1], (owner, span))
                    k = at[span["start"]]
                    break
                result = span.get("result", "ending")
                if result != "continue":
                    k = None
                    shown = (*shown, f"<{result}>")
                    break
                frames = frames[:-1]
                k = at[by_id[owner]["continueAt"]]
        out[said] = list(shown)

    read(0, (), {}, (), (), "")
    return out


def notes(ledger: dict) -> list[str]:
    """Why each chain read in the menu before it is no decision."""
    return [note["reason"] for note in detection(ledger)
            if note.get("reason", "").startswith(READ_IN)]


# --- read in the menu's choices --------------------------------------------

def test_a_chain_straight_after_its_menu_is_read_in_it(tmp_path: Path
                                                       ) -> None:
    script = DRINKS + STEAM + AFTER
    out, manifest, ledger = convert(tmp_path, script)
    assert readings(manifest) == {
        ("Mint",): ["[bg]", "Lead.", "Mint steam.", "You drink."],
        ("Lemon",): ["[bg]", "Lead.", "Lemon steam.", "You drink."]}
    assert len(manifest["branches"]) == 1
    # A route with a line needs none of the converter's.
    assert texts(manifest) == ["Lead.", "Mint steam.", "Lemon steam.",
                               "You drink."]
    at = line_of(STATE + LEAD + script, "menu:")
    (note,) = notes(ledger)
    assert note == (f"{READ_IN}menu at game/script.rpy:{at}, each of whose "
                    "choices goes on through the arm its value takes")
    assert ledger.get("conditions", []) == []
    check_folder(tmp_path, out, manifest)


def test_a_picture_and_a_sound_between_come_first(tmp_path: Path) -> None:
    sounds(tmp_path, "kettle")
    out, manifest, ledger = convert(
        tmp_path, DRINKS + '    play sound "audio/kettle.ogg"\n'
        '    scene yard\n    $ lamp = True\n' + STEAM + AFTER)
    assert readings(manifest) == {
        (name,): ["[bg]", "Lead.", "[yard]", f"{name} steam.", "You drink."]
        for name in ("Mint", "Lemon")}
    assert len(manifest["branches"]) == len(notes(ledger)) == 1
    # The kettle is heard once on each route.
    assert audio_of(manifest) == {
        f"{name} steam.": {"sfx": [{"track": "kettle", "channel": "sound"}]}
        for name in ("Mint", "Lemon")}
    check_folder(tmp_path, out, manifest)


def test_three_chained(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, menu(
        ("Mint", "$ tea = 1"), ("Lemon", '"A slice."\n$ tea = 2'),
        ("Plain", "$ tea = 3")) + test(
        ("if tea == 1", '"Mint steam."'), ("elif tea == 2", '"Lemon steam."'),
        ("else", '"Plain steam."')) + '    scene yard\n' + test(
        ("if tea == 1", '"You add honey."')) + test(
        ("if tea == 3", '"You add milk."\n"You stir."'),
        ("elif tea == 2", 'scene shore')) + AFTER)
    lead = ["[bg]", "Lead."]
    assert readings(manifest) == {
        ("Mint",): [*lead, "Mint steam.", "[yard]", "You add honey.",
                    "You drink."],
        ("Lemon",): [*lead, "A slice.", "Lemon steam.", "[shore]",
                     "You drink."],
        ("Plain",): [*lead, "Plain steam.", "[yard]", "You add milk.",
                     "You stir.", "You drink."]}
    assert len(manifest["branches"]) == 1 and len(notes(ledger)) == 3
    check_folder(tmp_path, out, manifest)


def test_an_arm_that_ends_the_story_ends_its_route(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, DRINKS + test(
        ("if tea == 1", '"Mint steam."'),
        ("else", '"It is cold."\nreturn')) + AFTER)
    assert readings(manifest) == {
        ("Mint",): ["[bg]", "Lead.", "Mint steam.", "You drink."],
        ("Lemon",): ["[bg]", "Lead.", "It is cold.", "<ending>"]}
    assert len(manifest["branches"]) == len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


def test_an_arm_that_jumps_goes_where_it_jumps(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, DRINKS + test(
        ("if tea == 1", '"Mint steam."'),
        ("else", '"You go out."\njump porch')) + '    "You drink."\n'
        + 'label porch:\n    "The porch."\n    return\n')
    assert readings(manifest) == {
        ("Mint",): ["[bg]", "Lead.", "Mint steam.", "You drink.",
                    "The porch."],
        ("Lemon",): ["[bg]", "Lead.", "You go out.", "The porch."]}
    assert len(manifest["branches"]) == len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


def test_two_choices_share_an_arm_laid_out_once(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, menu(
        ("Mint", "$ tea = 1"), ("Lemon", '"A slice."\n$ tea = 1'),
        ("Plain", "$ tea = 3")) + '    scene yard\n' + test(
        ("if tea == 1", '"Fresh steam."\n"You sniff."'),
        ("else", '"Plain steam."')) + AFTER)
    lead, fresh = ["[bg]", "Lead."], ["[yard]", "Fresh steam.", "You sniff.",
                                      "You drink."]
    assert readings(manifest) == {
        ("Mint",): [*lead, "Mint", *fresh],
        ("Lemon",): [*lead, "A slice.", *fresh],
        ("Plain",): [*lead, "[yard]", "Plain steam.", "You drink."]}
    assert texts(manifest).count("Fresh steam.") == 1
    (decision,) = manifest["branches"]
    assert len(decision["shared"]) == len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


def test_an_empty_arm_goes_on_to_the_join(tmp_path: Path) -> None:
    """Two choices take no arm, a sound between: each goes on by itself,
    with no scene to share, and each route hears the sound once."""
    sounds(tmp_path, "kettle")
    out, manifest, ledger = convert(tmp_path, menu(
        ("Mint", "$ tea = 1"), ("Lemon", '"A slice."\n$ tea = 2'),
        ("Plain", "$ tea = 3")) + '    play sound "audio/kettle.ogg"\n' + test(
        ("if tea == 1", '"Mint steam."')) + AFTER)
    assert readings(manifest) == {
        ("Mint",): ["[bg]", "Lead.", "Mint steam.", "You drink."],
        ("Lemon",): ["[bg]", "Lead.", "A slice.", "You drink."],
        ("Plain",): ["[bg]", "Lead.", "Plain", "You drink."]}
    assert "shared" not in manifest["branches"][0]
    assert audio_of(manifest) == {
        text: {"sfx": [{"track": "kettle", "channel": "sound"}]}
        for text in ("Mint steam.", "A slice.", "Plain")}
    assert len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


def test_a_nested_pick_decides_the_arm(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, menu(
        ("Tea", '"The kettle."\nmenu:\n    "Mint":\n        $ tea = 1\n'
         '    "Lemon":\n        $ tea = 2'),
        ("Water", "$ tea = 3")) + STEAM.replace("Lemon", "Other") + AFTER)
    lead = ["[bg]", "Lead."]
    assert readings(manifest) == {
        ("Tea", "Mint"): [*lead, "The kettle.", "Mint steam.", "You drink."],
        ("Tea", "Lemon"): [*lead, "The kettle.", "Lemon", "Other steam.",
                          "You drink."],
        ("Water",): [*lead, "Water", "Other steam.", "You drink."]}
    assert len(manifest["branches"]) == 2 and len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


def test_a_menu_in_an_arm_lies_in_the_route(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, DRINKS + test(
        ("if tea == 1", '"Mint steam."\nmenu:\n'
         '    "Honey":\n        "Sweet."\n    "None":\n        "Plain."'),
        ("else", '"Lemon steam."')) + AFTER)
    lead = ["[bg]", "Lead."]
    assert readings(manifest) == {
        ("Mint", "Honey"): [*lead, "Mint steam.", "Sweet.", "You drink."],
        ("Mint", "None"): [*lead, "Mint steam.", "Plain.", "You drink."],
        ("Lemon",): [*lead, "Lemon steam.", "You drink."]}
    assert len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


# --- the joins -------------------------------------------------------------

def test_a_chain_in_a_route_whose_join_has_no_item(tmp_path: Path) -> None:
    """The chain asks at the end of a route, straight after an inner
    decision's join; its own join is the outer menu's. Before, it was read
    in a row."""
    out, manifest, ledger = convert(tmp_path, ROLL + menu(
        ("Go in", 'menu:\n    "Mint":\n        "A leaf."\n'
         '    "Lemon":\n        "A slice."\n'
         'if dice == 1:\n    "It is lit."\nelse:\n    "It is dark."'),
        ("Stay", '"You stay."')) + AFTER)
    lead = ["[bg]", "Lead."]
    assert readings(manifest) == {
        **{("Go in", drink, lamp): [
            *lead, "Go in", first, "Another choice follows.", last,
            "You drink."]
           for drink, first in (("Mint", "A leaf."), ("Lemon", "A slice."))
           for lamp, last in (("dice exactly 1", "It is lit."),
                              (NOT_ONE, "It is dark."))},
        ("Stay",): [*lead, "You stay.", "You drink."]}
    assert not any(note["result"] == "skipped" for note in detection(ledger))
    check_folder(tmp_path, out, manifest)


def test_a_chain_in_a_route_that_goes_back_goes_back(tmp_path: Path
                                                     ) -> None:
    """The chain's join is the `jump` back to the menu: its routes end as
    the route holding it does. Before, it was read in a row."""
    out, manifest, ledger = convert(
        tmp_path, ROLL + '    label room:\n    "The room."\n' + menu(
            ("Look", '"You look."\nif dice == 1:\n    "It is lit."\n'
             'else:\n    "It is dark."\njump room'),
            ("Leave", '"You leave."')) + AFTER)
    lead = ["[bg]", "Lead.", "The room."]
    assert readings(manifest) == {
        ("Look", "dice exactly 1"): [*lead, "You look.", "It is lit.",
                                  "<return>"],
        ("Look", NOT_ONE): [*lead, "You look.", "It is dark.",
                                      "<return>"],
        ("Leave",): [*lead, "You leave.", "You drink."]}
    assert not any(note["result"] == "skipped" for note in detection(ledger))
    check_folder(tmp_path, out, manifest)


def test_a_decision_goes_on_past_one_with_nowhere_to_go(tmp_path: Path
                                                        ) -> None:
    """The last lines of the story are a route that goes back to its menu.
    The menu in it has no join, as nothing is laid out after it: its
    choices go back themselves, the last by a shared span (docs/plan.md
    Phase 69 item 8b). The one nested in its first choice still goes on
    past the end of that choice."""
    out, manifest, _ledger = convert(
        tmp_path, 'label hall:\n    "Hall."\n' + menu(
            ("Leave", "return"),
            ("Out", '"Outside."\n' + menu(
                ("Up", '"Up top."\n' + menu(
                    ("Sun", '"Sun."'), ("Rain", '"Rain."'), deep=0)),
                ("Down", '"Down low."'), deep=0)))
        + '    jump hall\n')
    shape = {tuple(r["label"] for r in d["routes"]):
             ({r["result"] for r in d["routes"]}, d.get("continueAt"))
             for d in manifest["branches"]}
    low = next(i["id"] for i in manifest["items"] if i.get("text") == "Down")
    assert shape == {("Leave", "Out"): ({"ending", "return"}, None),
                     ("Up", "Down"): ({"return", "ending"}, None),
                     ("Sun", "Rain"): ({"continue"}, low)}
    check_folder(tmp_path, out, manifest)


def test_a_chain_straight_after_a_join_whose_arm_leaves(tmp_path: Path
                                                        ) -> None:
    """A chain no menu decides, straight after a decision's join: a
    decision with the converter's line before it, an arm that jumps or not
    (before, its arms were read in a row)."""
    out, manifest, _ledger = convert(
        tmp_path, ROLL + menu(("Mint", '"Mint."'), ("Lemon", '"Lemon."'))
        + test(("if dice == 1", '"A one."\njump shed'), ("else", '"A two."'))
        + '    "On."\n    return\nlabel shed:\n    "Shed."\n    return\n')
    assert readings(manifest) == {
        (tea, roll): ["[bg]", "Lead.", tea + ".", NEXT, *lines,
                      "<ending>"]
        for tea in ("Mint", "Lemon")
        for roll, lines in (("dice exactly 1", ["A one.", "Shed."]),
                            (NOT_ONE, ["A two.", "On."]))}
    check_folder(tmp_path, out, manifest)


def test_a_chain_at_the_storys_end_ends_each_route(tmp_path: Path) -> None:
    out, manifest, ledger = convert(tmp_path, DRINKS + STEAM)
    assert readings(manifest) == {
        (name,): ["[bg]", "Lead.", f"{name} steam.", "<ending>"]
        for name in ("Mint", "Lemon")}
    assert len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


# --- the case no arm takes -------------------------------------------------

@pytest.mark.parametrize("change", ["hide yard",
                                    'play music "audio/slow.ogg"'])
def test_a_change_no_arm_takes_is_shown(tmp_path: Path, change: str) -> None:
    """A test further on with no `else`, whose arms jump past a picture
    taken off or a tune started: the case it leaves over is a route of its
    own, which holds the change. Before, the choice that takes it passed
    the test, and the change was lost."""
    sounds(tmp_path, "slow")
    out, manifest, _ledger = convert(tmp_path, menu(
        ("Mint", "$ tea = 1"), ("Lemon", "$ tea = 2"), ("Plain", "$ tea = 3")
    ) + '    show yard\n    "You wait."\n' + test(
        ("if tea == 1", '"Mint steam."\njump shed'),
        ("elif tea == 2", '"Lemon steam."\njump shed'))
        + f"    {change}\nlabel shed:\n" + AFTER)
    shape = decision_shape(manifest)
    assert [(r[0], r[1], r[4]) for r in shape["routes"]] == [
        ("If you chose: Mint", "Mint steam.", ["Mint"]),
        ("If you chose: Lemon", "Lemon steam.", ["Lemon"]),
        ("If you chose: Plain", "(If you chose: Plain)", ["Plain"])]
    label = next(i for i in manifest["items"]
                 if i.get("text") == "(If you chose: Plain)")
    if change.startswith("play"):
        assert "audio" in label
    else:
        assert readings(manifest)[("Plain",)][-3:] == [
            "[bg]", "(If you chose: Plain)", "You drink."]
    check_folder(tmp_path, out, manifest)


# --- near misses -----------------------------------------------------------

NEAR = {
    # A line between: the choice has long been made.
    "a-line": (DRINKS + '    "You wait."\n' + STEAM, 2),
    # Another way comes to the test, past the menu.
    "another-way": (
        ROLL + test(("if dice == 1", "jump after"), ("else", '"It is dark."'))
        + DRINKS + "label after:\n" + STEAM, 3),
    # The value changes on the way: the menu decides nothing.
    "a-roll": (DRINKS + "    $ tea = renpy.random.randint(1, 2)\n" + STEAM,
               2),
}


@pytest.mark.parametrize("shape", list(NEAR))
def test_a_near_miss_stays_a_decision(tmp_path: Path, shape: str) -> None:
    script, decisions = NEAR[shape]
    out, manifest, ledger = convert(tmp_path, script + AFTER)
    assert notes(ledger) == []
    assert len(manifest["branches"]) == decisions
    assert [r[1] for r in decision_shape(manifest)["routes"]] == [
        "Mint steam.", "Lemon steam."]
    check_folder(tmp_path, out, manifest)


def test_an_arm_two_choices_share_is_not_split(tmp_path: Path) -> None:
    """The second test parts the choices the first one's arm brought
    together, so it stays a decision that follows the menu."""
    out, manifest, ledger = convert(tmp_path, menu(
        ("Mint", "$ tea = 1"), ("Lemon", "$ tea = 2"), ("Plain", "$ tea = 3")
    ) + test(("if tea < 3", '"Fresh steam."'), ("else", '"Plain steam."'))
        + test(("if tea == 1", '"A leaf."'), ("elif tea == 2", '"A petal."'),
               ("else", '"A spoon."')) + AFTER)
    lead = ["[bg]", "Lead."]
    assert readings(manifest) == {
        ("Mint",): [*lead, "Mint", "Fresh steam.", FOLLOWS, "A leaf.",
                    "You drink."],
        ("Lemon",): [*lead, "Lemon", "Fresh steam.", FOLLOWS, "A petal.",
                    "You drink."],
        ("Plain",): [*lead, "Plain steam.", FOLLOWS, "A spoon.",
                     "You drink."]}
    assert len(notes(ledger)) == 1
    check_folder(tmp_path, out, manifest)


# --- ids -------------------------------------------------------------------

def test_the_arms_lines_keep_their_ids(tmp_path: Path) -> None:
    """A folder made while the chain was a decision (a line between them):
    the lines keep their ids once it is read in the menu."""
    old, before, _ledger = convert(tmp_path / "old", DRINKS
                                   + '    "You wait."\n' + STEAM + AFTER)
    _out, manifest, _ledger = convert(tmp_path / "new", DRINKS + STEAM
                                      + AFTER, "--previous", str(old))
    ids = {item["text"]: item["id"] for item in before["items"]
           if item.get("text")}
    now = by_id(manifest)
    for line in ("Lead.", "Mint steam.", "Lemon steam.", "You drink."):
        assert now[ids[line]]["text"] == line
    assert manifest["branches"][0]["id"] == before["branches"][0]["id"]
