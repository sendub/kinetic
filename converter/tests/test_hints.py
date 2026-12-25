"""The hints file (docs/plan.md Phase 68 item 13; kinetic_extract.hints,
docs/extracting.md, "Free-roam games: the hints file").

Each key on a fixture project or a synthetic one, end to end through
`kinetic extract --hints FILE`, reading the manifest and the build
ledger: the entry (the build a later one goes on from, a question
following an `if` chain's decision), variable classes, interleaving one
chain at a time and pins, scenes kept and dropped, a roll's outcome,
decision prompts and labels, versions dropped, the adapter and the
branch rule; the ledger's `hints` and `settings` records and the
report's lines. Each refusal is a usage error naming what is wrong
(exit 2). The walks to the end are test_hints_walks.py.
"""

from __future__ import annotations

import json
import re
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest

from kinetic_extract import cli, coverage, hints
from kinetic_extract.cli import main as cli_main
from kinetic_extract.report import build_report, format_text
from test_hubs import FIXTURES, texts
from test_settings_editions import convert, dropped, project

# The parallel chains fixture with a clock the converter does not know
# by name (`turn` and `part` for its day and time slot): the trip home
# reads as a step of the story without the hints file's classes.
CLOCK = (FIXTURES / "parallel_chains" / "game" / "script.rpy").read_text(
    "utf-8")
for old, new in (("ana_day", "ana_seen"), ("bram_day", "bram_seen")):
    CLOCK = CLOCK.replace(old, new)
CLOCK = re.sub(r"\bday\b", "turn", CLOCK)
CLOCK = re.sub(r"\bslot\b", "part", CLOCK)

# A roll whose first arm (the converter's reading of a draw, or the
# reader's choice) is a poor outcome, and two menus: one whose choices
# show the same pictures, one whose choices lead to different ones.
ROLL = """\
define g = Character("Guide")
image bg hall = "#334455"
image bg yard = "#556677"
image bg roof = "#778899"

label start:
    scene bg hall
    g "Morning."
    menu:
        "Say hello":
            g "Hello to you too."
        "Nod":
            g "A nod back."
    g "Where now?"
    menu:
        "The yard":
            jump yard
        "The roof":
            jump roof
label after:
    $ roll = renpy.random.randint(1, 6)
    if roll == 1:
        g "You trip on the stairs."
    elif roll < 6:
        g "You walk in."
    else:
        g "You find a coin."
    g "The end."
    return

label yard:
    scene bg yard
    g "The yard is quiet."
    jump after

label roof:
    scene bg roof
    g "The roof is windy."
    jump after
"""

# Three builds: the second sets `met` otherwise than the first, the
# third reads it and never sets it.
BUILD_1 = """\
define g = Character("Guide")
default met = False

label start:
    g "We meet at the well."
    $ met = True
    return
"""

BUILD_2 = """\
define g = Character("Guide")
default met = False

label start:
    g "A side story far away."
    $ met = False
    return
"""

BUILD_3 = """\
define g = Character("Guide")

label start:
    if met:
        g "Good to see you again."
    else:
        g "Have we met?"
    g "The end."
    return
"""

# A later build's question about an earlier build's `if` chain decision
# (the meter fixture's `if kindness >= 1:` at its line 77).
QUESTION = """\
define g = Character("Gran")

label start:
    g "Back again, then."
    menu:
        "Did they ask you to stay on?"
        "They did":
            $ stayed = True
        "They did not":
            $ stayed = False
    if stayed:
        g "Good. The harvest needs hands."
    else:
        g "Their loss."
    return
"""


def applied(ledger: dict, key: str) -> list[dict]:
    return ledger["hints"]["applied"][key]


def refused(tmp_path: Path, hints_value: dict,
            where: Path | None = None) -> str:
    _m, _l, err = convert(tmp_path, where or FIXTURES / "closed_room",
                          hints=hints_value, code=2)
    return err


# -- the entry ---------------------------------------------------------------

def test_a_build_goes_on_from_the_one_the_file_names(tmp_path: Path) -> None:
    builds = [project(tmp_path, f"b{n}", script) for n, script in
              enumerate((BUILD_1, BUILD_2, BUILD_3), start=1)]
    manifest, _ledger, _out = convert(tmp_path, *builds)
    assert "Have we met?" in texts(manifest)
    manifest, _ledger, _out = convert(
        tmp_path, *builds, hints={"entry": {"from": {"ep3": "ep1"}}})
    lines = texts(manifest)
    assert "Good to see you again." in lines
    assert "Have we met?" not in lines


def test_a_question_follows_an_if_chains_decision(tmp_path: Path) -> None:
    later = project(tmp_path, "later", QUESTION)
    manifest, _ledger, _out = convert(
        tmp_path, FIXTURES / "meter", later, hints={"entry": {"follows": [
            {"question": "ep2:game/script.rpy:5",
             "decision": "ep1:game/script.rpy:77"}]}})
    by_id = {b["id"]: b for b in manifest["branches"]}
    asked = by_id["ep2-menu-start-5"]
    assert asked["follows"] == "ep1-if-gran_returns-77"
    assert [r["when"] for r in asked["routes"]] == [
        ["kindness-1-or-more-1"], ["kindness-under-1-2"]]


def test_entry_refusals(tmp_path: Path) -> None:
    builds = [project(tmp_path, f"b{n}", script) for n, script in
              enumerate((BUILD_1, BUILD_3), start=1)]
    _m, _l, err = convert(tmp_path, *builds,
                          hints={"entry": {"from": {"ep5": "ep1"}}}, code=2)
    assert "unknown build ep5" in err
    _m, _l, err = convert(tmp_path, *builds,
                          hints={"entry": {"from": {"ep1": "ep2"}}}, code=2)
    assert "goes on from a build after it" in err
    err = refused(tmp_path, {"entry": {"state": {"nobody": 1}}})
    assert "entry.state: unknown variable 'nobody'" in err


# -- variable classes --------------------------------------------------------

def test_a_class_given_by_the_file_replaces_the_guess(
        tmp_path: Path) -> None:
    clock = project(tmp_path, "clock", CLOCK)
    guessed, ledger, _out = convert(tmp_path, clock)
    assert ledger["scenes"]["variables"]["progress"]["turn"]
    # The trip home is a step of its own: its picture shows.
    assert any(i["id"].startswith("bg-home") for i in guessed["items"])
    manifest, ledger, _out = convert(
        tmp_path, clock, hints={"classes": {"turn": "clock",
                                            "part": "clock"}})
    assert not any(i["id"].startswith("bg-home") for i in manifest["items"])
    assert texts(manifest) == texts(guessed)
    assert "the hints file's class" in \
        ledger["scenes"]["variables"]["clock"]["turn"]
    assert {"variable": "turn", "class": "clock", "was": "progress"} \
        in applied(ledger, "classes")


def test_class_refusals(tmp_path: Path) -> None:
    assert "classes: unknown variable 'nobody'" in refused(
        tmp_path, {"classes": {"nobody": "clock"}})
    assert "unknown class 'weather'" in refused(
        tmp_path, {"classes": {"book_reads": "weather"}})


# -- interleaving ------------------------------------------------------------

ANA = ["You're the new one. You look like you need coffee.",
       "I'm painting a mural for the festival. Want to see the sketches?",
       "The mural's done. Come and see it before anyone else does."]
BRAM = ["Spot me? The last one dropped the bar on his foot.",
        "Ana showed you the mural first? Of course she did.",
        "I'm carrying the festival banner tomorrow. Help me practise."]


def firsts(manifest: dict) -> list[str]:
    """Each scene's first line, in the story's order."""
    wanted = set(ANA + BRAM)
    return [t for t in texts(manifest) if t in wanted]


def test_chains_one_at_a_time(tmp_path: Path) -> None:
    by_day, _ledger, _out = convert(tmp_path, FIXTURES / "parallel_chains")
    assert firsts(by_day) == [ANA[0], BRAM[0], ANA[1], ANA[2], BRAM[1],
                              BRAM[2]]
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "parallel_chains",
        hints={"interleave": {"by": "chain"}})
    assert firsts(manifest) == ANA + BRAM
    assert applied(ledger, "interleave") == [{"hub": "hub", "by": "chain"}]


def test_a_closed_set_one_chain_at_a_time(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "closed_room",
        hints={"interleave": {"by": "chain"}})
    # No rounds: each activity's scenes in turn, the card game's own
    # menu still a decision.
    assert [b["id"] for b in manifest["branches"]] == [
        "menu-cabin_cards-61", "if-cabin_cards-69"]
    lines = texts(manifest)
    assert lines.index("Chapter two. He builds a raft out of the ship's "
                       "doors.") < lines.index("Gin rummy. A penny a point.")
    assert [h["layout"] for h in ledger["hubs"]] == ["order"]


def test_a_pin_holds_a_scene_back(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "parallel_chains",
        hints={"interleave": {"pins": [{"scene": "bram_1",
                                        "after": "ana_2"}]}})
    assert firsts(manifest) == [ANA[0], ANA[1], BRAM[0], ANA[2], BRAM[1],
                                BRAM[2]]
    assert applied(ledger, "interleave") == [
        {"hub": "hub", "pin": "bram_1", "after": "ana_2"}]


def test_interleave_refusals(tmp_path: Path) -> None:
    err = refused(tmp_path, {"interleave": {"pins": [
        {"scene": "nowhere", "after": "cabin_radio"}]}})
    assert "interleave.pins: unknown scene 'nowhere'" in err
    order = ["cabin_book:49", "cabin_book:52", "cabin_cards:60",
             "cabin_cards:69", "cabin_radio", "storm_ends",
             "cabin_door:89", "cabin_door:91", "cabin_door:93"]
    err = refused(tmp_path, {"interleave": {"pins": [
        {"scene": b, "after": a} for a, b in zip(order, order[1:])]}})
    assert "no full scene order" in err
    assert "unknown order 'random'" in refused(
        tmp_path, {"interleave": {"by": "random"}})


# -- scenes kept and dropped -------------------------------------------------

def test_a_kept_refusal_follows_the_round_its_gate_first_holds(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "closed_room",
        hints={"scenes": {"keep": ["cabin_door:89"]}})
    by_id = {b["id"]: b for b in manifest["branches"]}
    first, second = by_id["hub-cabin_room-42-r1"], by_id[
        "hub-cabin_room-42-r2"]
    ids = [i["id"] for i in manifest["items"]]
    door = next(i for i in manifest["items"]
                if i.get("text") == "The wind nearly tears the door off "
                "its hinges.")
    # After round 1's routes, before round 2's decision.
    assert all(ids.index(door["id"]) > ids.index(r["end"])
               for r in first["routes"])
    assert ids.index(door["id"]) < ids.index(second["after"]) + 1
    assert dropped(ledger) == {coverage.REFUSAL: {"game/script.rpy":
                                                  "91-93"}}
    assert applied(ledger, "scenes") == [
        {"scene": "cabin_door:89", "hint": "keep", "lines": 1, "shown": 1}]


def test_a_kept_empty_visit_plays_by_story_day(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "parallel_chains",
        hints={"scenes": {"keep": ["cafe"]}})
    lines = texts(manifest)
    assert lines.index("The cafe hums along without anyone I know.") \
        == lines.index(ANA[0]) + 2
    assert dropped(ledger) == {coverage.EMPTY_VISIT: {"game/script.rpy":
                                                      "94"}}


def test_a_dropped_scene_keeps_its_effects(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "parallel_chains",
        hints={"scenes": {"drop": ["ana_2"]}})
    assert firsts(manifest) == [ANA[0], BRAM[0], ANA[2], BRAM[1], BRAM[2]]
    assert dropped(ledger)[coverage.HINTS] == {"game/script.rpy": "69-70"}
    assert applied(ledger, "scenes") == [
        {"scene": "ana_2", "hint": "drop", "lines": 2, "shown": 0}]


def test_a_dropped_scene_leaves_its_round(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "closed_room",
        hints={"scenes": {"drop": ["cabin_radio"]}})
    rounds = [b for b in manifest["branches"] if b["id"].startswith("hub-")]
    assert [[r["label"] for r in b["routes"]] for b in rounds] == [
        ["Read the book", "Play cards with Oona"],
        ["Read the book", "Play cards with Oona"]]
    assert dropped(ledger)[coverage.HINTS] == {"game/script.rpy": "78-79"}


def test_scene_refusals(tmp_path: Path) -> None:
    assert "scenes.keep: unknown scene 'attic'" in refused(
        tmp_path, {"scenes": {"keep": ["attic"]}})
    assert "both kept and dropped" in refused(
        tmp_path, {"scenes": {"keep": ["cabin_radio"],
                              "drop": ["cabin_radio"]}})
    assert "scenes.order: the hints file gives no full scene order" in \
        refused(tmp_path, {"scenes": {"order": ["cabin_radio"]}})


# -- outcomes ----------------------------------------------------------------

def test_a_roll_takes_the_outcome_the_file_names(tmp_path: Path) -> None:
    roll = project(tmp_path, "roll", ROLL)
    asked, _ledger, _out = convert(tmp_path, roll)
    assert "if-after-22" in [b["id"] for b in asked["branches"]]
    manifest, ledger, _out = convert(
        tmp_path, roll,
        hints={"outcomes": {"game/script.rpy:22": "game/script.rpy:24"}})
    lines = texts(manifest)
    assert "You walk in." in lines
    assert "You trip on the stairs." not in lines
    assert "if-after-22" not in [b["id"] for b in manifest["branches"]]
    assert dropped(ledger)[coverage.HINTS] == {"game/script.rpy": "23,27"}
    assert applied(ledger, "outcomes")[0]["what"] == \
        "the hints file's outcome: elif roll < 6:"


def test_outcome_refusals(tmp_path: Path) -> None:
    roll = project(tmp_path, "roll", ROLL)
    assert "no `if` chain at 'game/script.rpy:21'" in refused(
        tmp_path, {"outcomes": {"game/script.rpy:21": "game/script.rpy:23"}},
        roll)
    assert "'game/script.rpy:25' is no arm of the chain" in refused(
        tmp_path, {"outcomes": {"game/script.rpy:22": "game/script.rpy:25"}},
        roll)


# -- decisions ---------------------------------------------------------------

def test_the_converters_decisions_take_the_files_words(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(tmp_path, FIXTURES / "job_board", hints={
        "decisions": {"game/script.rpy:41": {
            "prompt": "Which job today?",
            "labels": {"Garden work": "Weed the garden"}}}})
    for branch in manifest["branches"]:
        assert branch["prompt"] == "Which job today?"
        labels = [r["label"] for r in branch["routes"]]
        assert "Garden work" not in labels
    first = next(b for b in manifest["branches"]
                 if b["id"] == "hub-board-41-1")
    assert [r["label"] for r in first["routes"]] == [
        "Courier run", "Kitchen shift", "Weed the garden"]
    # Route ids stay as converted.
    assert first["routes"][2]["id"] == "Garden-work-3"
    assert not [w for w in ledger.get("converterWords", [])
                if w["kind"] == "prompt"]


def test_the_games_own_words_stay(tmp_path: Path) -> None:
    out, err = StringIO(), StringIO()
    path = tmp_path / "hints.json"
    path.write_text(json.dumps({"decisions": {
        "menu-cabin_cards-61": {"prompt": "Cards?",
                                "labels": {"Let her win": "Lose"}},
        "menu-nowhere-1": {"prompt": "Gone"}}}), "utf-8")
    with redirect_stdout(out), redirect_stderr(err):
        assert cli_main([str(FIXTURES / "closed_room"), str(tmp_path / "o"),
                         "--hints", str(path)]) == 0
    manifest = json.loads((tmp_path / "o" / "manifest.json").read_text())
    ledger = json.loads((tmp_path / "o" / "build-ledger.json").read_text())
    cards = next(b for b in manifest["branches"]
                 if b["id"] == "menu-cabin_cards-61")
    # A menu with no caption: its prompt is the converter's; its labels
    # are the game's.
    assert cards["prompt"] == "Cards?"
    assert [r["label"] for r in cards["routes"]] == ["Let her win",
                                                     "Play to win"]
    assert applied(ledger, "decisions") == [{
        "decision": "menu-cabin_cards-61", "prompt": "Cards?",
        "labels": {"Let her win": "not renamed: the game's own words"}}]
    assert "decisions: no decision 'menu-nowhere-1'" in err.getvalue()


# -- versions ----------------------------------------------------------------

def test_a_dropped_version_leaves_the_switch(tmp_path: Path) -> None:
    every, _ledger, _out = convert(tmp_path, FIXTURES / "switches")
    assert "menu-start-46" in [b["id"] for b in every["branches"]]
    manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "switches",
        hints={"versions": {"drop": [{"side": "smugglers"}]}})
    lines = texts(manifest)
    assert "Welcome. Your badge, your ledger, your oath." in lines
    assert "Count these crates against the ledger. Every one." in lines
    assert not any("smugglers" in b["id"] or b["id"].startswith("hub-")
                   for b in manifest["branches"])
    assert "Welcome. Forget you ever saw my face." not in lines
    assert dropped(ledger)[coverage.HINTS] == {"game/script.rpy": "52,78-79"}
    assert applied(ledger, "versions")[0]["source"] == "game/script.rpy:46"


def test_version_refusals(tmp_path: Path) -> None:
    where = FIXTURES / "switches"
    assert "versions.drop: unknown version side = 'pirates'" in refused(
        tmp_path, {"versions": {"drop": [{"side": "pirates"}]}}, where)
    assert "versions.drop: unknown variable 'faction'" in refused(
        tmp_path, {"versions": {"drop": [{"faction": "guild"}]}}, where)


# -- the adapter -------------------------------------------------------------

def test_the_adapter_none_lays_no_world_out(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(tmp_path, FIXTURES / "closed_room",
                                     hints={"adapter": "none"})
    assert "hubs" not in ledger
    assert not any(b["id"].startswith("hub-")
                   for b in manifest["branches"])
    assert ledger["hints"]["adapter"] == "none"


def test_an_unknown_adapter_is_refused(tmp_path: Path) -> None:
    err = refused(tmp_path, {"adapter": "events"})
    assert "unknown adapter 'events'" in err and "screens" in err


NAMES = {"register": "pin_hook", "autorun": "play_on_entry"}


@pytest.mark.parametrize("given, words", [
    ({}, 'adapter: "hooks" needs the key hooks: {"register": NAME, '
     '"autorun": NAME}'),
    ({"hooks": {}}, "hooks.register: missing"),
    ({"hooks": {"register": "pin_hook"}}, "hooks.autorun: missing"),
    ({"hooks": {"autorun": "play_on_entry"}}, "hooks.register: missing"),
    ({"hooks": {**NAMES, "autorun": ""}},
     "hooks.autorun: '' is not a function's name"),
    ({"hooks": {**NAMES, "register": None}},
     "hooks.register: None is not a function's name"),
    ({"hooks": {**NAMES, "register": ["pin_hook"]}},
     "hooks.register: ['pin_hook'] is not a function's name"),
    ({"hooks": {**NAMES, "register": "engine.pin_hook"}},
     "hooks.register: 'engine.pin_hook' is not a function's name"),
    ({"hooks": {**NAMES, "autorun": "class"}},
     "hooks.autorun: 'class' is not a function's name"),
    ({"hooks": {**NAMES, "autorun": "pin_hook"}},
     "hooks: register and autorun are the same function"),
    ({"hooks": {**NAMES, "remove": "drop_hook"}},
     "hooks: unknown key 'remove'"),
    ({"hooks": "pin_hook"}, "hooks: not an object"),
])
def test_the_hooks_adapter_needs_both_names(tmp_path: Path, given: dict,
                                            words: str) -> None:
    err = refused(tmp_path, {"adapter": "hooks", **given})
    assert "--hints" in err and words in err, err


@pytest.mark.parametrize("given", [
    {}, {"adapter": "screens"}, {"adapter": "none"}])
def test_the_hooks_names_go_with_their_adapter_only(tmp_path: Path,
                                                    given: dict) -> None:
    err = refused(tmp_path, {**given, "hooks": NAMES})
    assert 'hooks: given without "adapter": "hooks"' in err


# -- the branch rule ---------------------------------------------------------

def test_the_branch_rule_reads_a_menu_of_like_pictures_as_its_first(
        tmp_path: Path) -> None:
    roll = project(tmp_path, "roll", ROLL)
    manifest, ledger, _out = convert(tmp_path, roll,
                                     hints={"branchRule": "pictures"})
    assert [b["id"] for b in manifest["branches"]] == ["menu-start-15",
                                                        "if-after-22"]
    lines = texts(manifest)
    assert "Hello to you too." in lines and "A nod back." not in lines
    assert dropped(ledger)[coverage.HINTS] == {"game/script.rpy": "13"}
    assert applied(ledger, "branchRule") == [{
        "source": "game/script.rpy:9", "statement": "menu:",
        "what": "the hints file's branch rule: its choices show no "
                "different pictures"}]
    assert "unknown rule 'words'" in refused(tmp_path,
                                             {"branchRule": "words"}, roll)


def test_the_branch_rule_keeps_a_menu_that_sets_values(
        tmp_path: Path) -> None:
    # The same pictures, but each choice sets a value a later test
    # reads: the menu stays a decision.
    script = ROLL.replace(
        '            g "Hello to you too."',
        '            $ polite = True\n            g "Hello to you too."'
    ).replace(
        '            g "A nod back."',
        '            $ polite = False\n            g "A nod back."')
    manifest, _ledger, _out = convert(
        tmp_path, project(tmp_path, "set", script),
        hints={"branchRule": "pictures"})
    assert "menu-start-9" in [b["id"] for b in manifest["branches"]]


# -- the file ----------------------------------------------------------------

@pytest.mark.parametrize("value, words", [
    ({"order": ["a", "b"]}, "order: the hints file gives no full scene "
     "order"),
    ({"stops": {}}, "unknown key 'stops'"),
    ({"entry": {"answer": {}}}, "entry: unknown key 'answer'"),
    ({"decisions": {"x": {"title": "y"}}}, "decisions.x: unknown key "
     "'title'"),
    ({"versions": {"keep": []}}, "versions: unknown key 'keep'"),
])
def test_the_files_shape_is_checked(tmp_path: Path, value: dict,
                                    words: str) -> None:
    err = refused(tmp_path, value)
    assert "--hints" in err and words in err


def test_parse_keeps_every_key() -> None:
    got = hints.parse({
        "settings": {"persistent.gore": False},
        "entry": {"from": {"ep2": None}},
        "classes": {"money": "progress"},
        "interleave": {"by": "chain", "pins": [{"scene": "b",
                                                "after": "a"}]},
        "scenes": {"keep": ["k"], "drop": ["d"]},
        "outcomes": {"game/x.rpy:3": "game/x.rpy:5"},
        "decisions": {"hub-x-1": {"prompt": "P", "labels": {"A": "B"}}},
        "versions": {"drop": [{"side": "guild"}]},
        "adapter": "screens", "branchRule": "pictures"})
    assert got.from_build == {2: None} and got.by == "chain"
    assert got.keep == ["k"] and got.drop == ["d"]
    assert got.decisions["hub-x-1"].labels == {"A": "B"}
    assert got.versions_dropped == [{"side": "guild"}]
    assert got.adapter == "screens" and got.branch_rule == "pictures"
    assert len(got.given) == 10 and got.hooks is None
    got = hints.parse({"adapter": "hooks", "hooks": NAMES})
    assert got.adapter == "hooks" and got.hooks == NAMES


# -- the ledger and the report -----------------------------------------------

def test_the_report_says_what_each_setting_hid(tmp_path: Path) -> None:
    _manifest, ledger, _out = convert(
        tmp_path, FIXTURES / "settings",
        hints={"settings": {"persistent.show_blood": False}})
    blood = next(s for s in ledger["settings"]
                 if s["name"] == "persistent.show_blood")
    assert blood["value"] is False and blood["kind"] == "hints"
    assert blood["hid"] == 2
    assert [p["source"] for p in blood["places"]] == [
        "game/script.rpy:39", "game/script.rpy:42"]
    report = build_report(tmp_path / "out")
    text = format_text(report)
    assert "Settings: 1" in text
    assert "persistent.show_blood = False (hints: the hints file's " \
        "setting): hid 2 lines at 2 places" in text
    assert "Hints file: settings" in text
    assert "settings: unknown variable 'persistent.gore'" in refused(
        tmp_path, {"settings": {"persistent.gore": False}},
        FIXTURES / "settings")


# -- a world a hint keeps -----------------------------------------------------

ISLAND = FIXTURES.parent / "island_demo"
# Tobias's chain begun past its last step: the key is never had.
PAST_THE_END = {"state": {"tobias_step": 9}}
# A pin the map's run runs out of states under.
TOO_EARLY = {"pins": [{"scene": "tobias_1", "after": "ines_2"}]}

# A yard with a button that returns a value only the game's code knows.
KEPT_ANYWAY = """\
define g = Character("Guide")
default wind = "north"

screen yard():
    vbox:
        textbutton "The weather vane" action Return(wind)
        textbutton "The gate" action Jump("gate")

label start:
    g "The yard is quiet."
    jump yard

label yard:
    call screen yard
    if _return == "north":
        g "It points at the hills."
    jump yard

label gate:
    g "The gate gives."
    return
"""


def kept_worlds(ledger: dict) -> list[tuple[str, list[str]]]:
    return [(one["hub"], one["hints"])
            for one in ledger["hints"].get("keptWorlds", [])]


def test_a_world_a_hint_keeps_is_reported(tmp_path: Path) -> None:
    """The summary, the ledger and the report name the hint, the hub and
    why (docs/plan.md Phase 68 item 17b)."""
    _manifest, ledger, out = convert(tmp_path, ISLAND,
                                     hints={"entry": PAST_THE_END})
    hub = next(h for h in ledger["hubs"] if h["hub"] == "island")
    assert ledger["hints"]["keptWorlds"] == [
        {"hub": "island", "source": hub["source"],
         "hints": ["entry.state"], "reason": hub["kept"]}]
    said = (f"hub island at {hub['source']} kept as before because of "
            f"entry.state, laid out without it: {hub['kept']}")
    assert f"hints file: {said}" in out.splitlines()
    report = build_report(tmp_path / "out")
    assert report["hints"]["keptWorlds"] == ledger["hints"]["keptWorlds"]
    assert f"  {said}" in format_text(report).splitlines()


def test_only_the_hint_that_keeps_a_world_is_named(tmp_path: Path) -> None:
    _manifest, ledger, _out = convert(
        tmp_path, ISLAND, hints={
            "entry": PAST_THE_END, "classes": {"work_day": "clock"},
            "scenes": {"keep": ["lighthouse:303"]}})
    assert kept_worlds(ledger) == [("island", ["entry.state"])]


def test_hints_that_each_keep_a_world_are_named_together(
        tmp_path: Path) -> None:
    _manifest, ledger, out = convert(
        tmp_path, ISLAND,
        hints={"entry": PAST_THE_END, "interleave": TOO_EARLY})
    assert kept_worlds(ledger) == [
        ("island", ["entry.state", "interleave.pins"])]
    assert "because of entry.state and interleave.pins, laid out without " \
        "them: " in out


@pytest.mark.parametrize("given, reads", [
    # Every world laid out, then one kept (read once more, without the
    # one hint given).
    ({"scenes": {"keep": ["lighthouse:303"]}}, 1),
    ({"decisions": {"hub-who_climbs-309": {"prompt": "Who?"}}}, 1),
    ({"entry": PAST_THE_END}, 2)])
def test_a_project_is_read_again_only_for_a_kept_world(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, given: dict,
        reads: int) -> None:
    calls = []
    real = cli.parse_project
    monkeypatch.setattr(cli, "parse_project", lambda *a, **k: (
        calls.append(a), real(*a, **k))[1])
    convert(tmp_path, ISLAND, hints=given)
    assert len(calls) == reads


def test_two_kept_worlds_are_read_again_once(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The reading again is one for the project, not one a kept world."""
    first = KEPT_ANYWAY.replace("    return\n", "    jump barn\n")
    second = (KEPT_ANYWAY.split("\n", 2)[2].replace("yard", "barn")
              .replace("wind", "lamp").replace("gate", "loft")
              .replace("label start:", "label unused:"))
    game = project(tmp_path, "two", first + "\n" + second)
    calls = []
    real = cli.parse_project
    monkeypatch.setattr(cli, "parse_project", lambda *a, **k: (
        calls.append(a), real(*a, **k))[1])
    _manifest, ledger, _out = convert(
        tmp_path, game, hints={"interleave": {"by": "chain"}})
    assert ["kept" in h for h in ledger["hubs"]] == [True, True]
    assert len(calls) == 2


def test_a_world_kept_without_the_hints_too_is_not_reported(
        tmp_path: Path) -> None:
    game = project(tmp_path, "kept", KEPT_ANYWAY)
    _manifest, ledger, out = convert(
        tmp_path, game, hints={"interleave": {"by": "chain"}})
    assert ["kept" in h for h in ledger["hubs"]] == [True]
    assert "keptWorlds" not in ledger["hints"]
    assert "hints file:" not in out


def test_no_hints_file_no_record(tmp_path: Path) -> None:
    _manifest, ledger, _out = convert(tmp_path, FIXTURES / "closed_room")
    assert "hints" not in ledger
