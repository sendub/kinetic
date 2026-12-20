"""The scene model (docs/plan.md Phase 68 item 8; kinetic_extract.scenes;
docs/extracting.md, "The scene model").

Each gate and effect form, each variable class, computed label names
resolved over the values their variables take, condition strings run
through `eval`, and dispatcher labels, each on a small invented project;
then each free-roam fixture's model against what its EXPECTED.md
implies, and the build ledger's `scenes` section with the summary line.
The model changes nothing the walk reads: a fixture's manifest is the
same with the model left out.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest

from helpers import REPO_ROOT
from kinetic_extract import scenes
from kinetic_extract.cli import main as cli_main
from kinetic_extract.flow import add_timeouts
from kinetic_extract.parser import parse_project

FIXTURES = REPO_ROOT / "fixtures" / "free_roam"

HEAD = """\
define e = Character("Eve")
image bg room = "#334455"
"""


def model_of(tmp_path: Path, script: str) -> scenes.Model:
    game = tmp_path / "proj" / "game"
    game.mkdir(parents=True)
    (game / "script.rpy").write_text(HEAD + script, encoding="utf-8")
    return build(game)


def build(game: Path) -> scenes.Model:
    parses, *_ = parse_project(game)
    add_timeouts(parses, None, None)
    return scenes.build(parses)


def fixture(name: str) -> scenes.Model:
    return build(FIXTURES / name / "game")


def gates(model: scenes.Model, sid: str) -> list[str]:
    return [way.gate() for way in model.scenes[sid].ways]


def sets(model: scenes.Model, sid: str) -> list[list[str]]:
    return [way.sets() for way in model.scenes[sid].ways]


def effects(model: scenes.Model, sid: str) -> list[str]:
    return [e.render() for e in model.scenes[sid].effects]


def classes(model: scenes.Model) -> dict[str, str]:
    return {name: v.cls for name, v in model.variables.items()}


def why(model: scenes.Model, name: str) -> str:
    return model.variables[name].why


# --------------------------------------------------------------------------
# Gates
# --------------------------------------------------------------------------

HUB_TESTS = """\
default met = False
default rank = 0
default chapter = 0
screen town():
    vbox:
        if not met:
            textbutton "Inn" action Jump("inn")
        elif rank > 1:
            textbutton "Keep" action Jump("keep")
        else:
            textbutton "Gate" action Jump("gate")
        showif chapter == 2:
            textbutton "Tower" action Jump("tower")
        textbutton "Well" action Jump("well") sensitive (chapter >= 1)

label start:
    scene bg room
    e "Morning."
    jump town

label town:
    call screen town
    jump town

label inn:
    e "The inn."
    $ met = True
    jump town

label keep:
    e "The keep."
    jump town

label gate:
    e "The gate."
    $ rank += 2
    jump town

label tower:
    e "The tower."
    return

label well:
    e "The well."
    $ chapter += 1
    jump town
"""


def test_a_hub_buttons_tests_are_the_scenes_gates(tmp_path: Path) -> None:
    model = model_of(tmp_path, HUB_TESTS)
    assert [(h.label, h.screen, h.buttons) for h in model.hubs] == [
        ("town", "town", 5)]
    assert gates(model, "inn") == ["not met"]
    assert gates(model, "keep") == ["(not (not met)) and (rank > 1)"]
    assert gates(model, "gate") == ["not (not met) and not (rank > 1)"]
    # showif and sensitive.
    assert gates(model, "tower") == ["chapter == 2"]
    assert gates(model, "well") == ["(chapter >= 1)"]
    way = model.scenes["inn"].ways[0]
    assert (way.by, way.at, way.via) == ("hub", "town", ("town",))
    assert model.scenes["tower"].ends == ["return"]
    assert model.scenes["inn"].ends == ["hub"]


RETURN_HUB = """\
default target = None
screen pick():
    textbutton "North" action [SetVariable("target", "north"), Return()]
    textbutton "South" action Return("south")
    textbutton "Stay" action Return("stay")

label start:
    scene bg room
    e "Which way?"
    jump crossroads

label crossroads:
    call screen pick
    if _return == "south":
        jump south
    elif target == "north":
        jump north
    jump crossroads

label north:
    e "North."
    jump crossroads

label south:
    e "South."
    return
"""


def test_a_return_and_a_set_are_read_through_the_chain_after_the_screen(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, RETURN_HUB)
    # The chain on `_return` after the screen is settled by the button's
    # Return: no test on it is left in the gate.
    assert gates(model, "south") == ["True"]
    assert sets(model, "south") == [["_return = 'south'"]]
    # "Stay" keeps the value an earlier "North" set: a second way in.
    assert gates(model, "north") == ["True", 'target == "north"']
    assert sets(model, "north") == [["target = 'north'", "_return = None"],
                                    ["_return = 'stay'"]]
    # Otherwise "Stay" plays nothing and goes back: no scene.
    assert sorted(model.scenes) == ["north", "south"]


LADDER = """\
default visits = 0
default kind = False
screen pier():
    textbutton "Pier" action Jump("pier")

label start:
    scene bg room
    e "Hello."
    jump seaside

label seaside:
    call screen pier
    jump seaside

label pier:
    scene bg room
    if visits == 0:
        e "One."
    elif visits == 1:
        e "Two."
        menu:
            "Be kind":
                $ kind = True
                e "Kind."
            "Be cold":
                e "Cold."
    else:
        if kind:
            e "You were kind."
        e "Again."
    $ visits += 1
    jump seaside
"""


def test_a_labels_own_arms_are_scenes_and_a_variant_stays_inside(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, LADDER)
    ids = sorted(model.scenes)
    # Each arm of the chain the label opens with is a scene; the `if
    # kind:` line inside the last arm is a variant of that scene, not a
    # split.
    assert ids == ["pier:20", "pier:22", "pier:30"]
    assert gates(model, "pier:20") == ["visits == 0"]
    assert gates(model, "pier:22") == ["not (visits == 0) and visits == 1"]
    assert gates(model, "pier:30") == [
        "not (visits == 0) and not (visits == 1)"]
    assert model.scenes["pier:30"].lines == 2
    assert model.scenes["pier:22"].menus == 1


CHAIN_CODE = """\
default slot = 0
default step = 0
default seen = 0
screen street():
    textbutton "Cafe" action Jump("cafe")

label start:
    scene bg room
    e "Hello."
    jump street

label street:
    call screen street
    jump street

label cafe:
    if slot == 0 and step < 2 and seen < 3:
        $ seen += 1
        $ step = step + 1
        jump expression "cafe_%d" % step
    e "Nobody here."
    jump street

label cafe_1:
    e "First."
    jump street

label cafe_2:
    e "Second."
    jump street
"""


def test_a_chain_the_walk_does_not_convert_is_read_from_its_code(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, CHAIN_CODE)
    assert gates(model, "cafe_1") == [
        "slot == 0 and step < 2 and seen < 3 and "
        "\"cafe_%d\" % step == 'cafe_1'"]
    assert sets(model, "cafe_1") == [["seen += 1", "step = step + 1"]]
    # The arm not taken: the label's own line, a scene of its own.
    assert gates(model, "cafe") == [
        "not (slot == 0 and step < 2 and seen < 3)"]
    assert model.scenes["cafe"].lines == 1
    (dispatcher,) = model.dispatchers
    assert dispatcher.label == "cafe"
    assert dispatcher.computed
    assert dispatcher.targets == ["cafe_1", "cafe_2"]


# --------------------------------------------------------------------------
# Effects
# --------------------------------------------------------------------------

EFFECTS = """\
default coins = 0
default bag = []
default mood = 0
default lit = False
screen hall():
    textbutton "Work" action Jump("work")

label start:
    scene bg room
    e "Hello."
    jump hall

label hall:
    call screen hall
    jump hall

label work:
    e "Work."
    $ coins += 10
    $ coins -= 2
    $ lit = True
    python:
        bag.append("rope")
        mood = 3
    if coins > 5:
        $ mood += 1
    menu:
        "Smile":
            $ mood += 2
            e "Smile."
        "Frown":
            e "Frown."
    jump hall
"""


def test_each_effect_form(tmp_path: Path) -> None:
    model = model_of(tmp_path, EFFECTS)
    got = effects(model, "work")
    assert got[:5] == ["coins += 10", "coins -= 2", "lit = True",
                       "bag call bag.append('rope')", "mood = 3"]
    assert "mood += 1 [if coins > 5]" in got
    assert any(e.startswith("mood += 2 [pick menu-work-") for e in got)
    assert model.scenes["work"].menus == 1


# --------------------------------------------------------------------------
# Variable classes
# --------------------------------------------------------------------------

CLASSES = """\
define edition = "full"
default persistent.gore = True
default day = 1
default met_day = 0
default stage = 0
default done = False
default money = 0
default love = 0
default route = None
default luck = 0
default outfit = "red"
default patch = False
default fixed = 0
default hidden = False
default song = None

screen options():
    textbutton "Hidden" action ToggleVariable("hidden")

screen map():
    if day > 1 and met_day < day:
        textbutton "Park" action Jump("park")
    if stage == 1 and done:
        textbutton "Bank" action Jump("bank")
    if money >= 30 and love > 1:
        textbutton "Date" action Jump("date")
    if route == "a" and luck > 3 and persistent.gore:
        textbutton "Arena" action Jump("arena")
    if edition == "full" and patch and fixed > 0 and hidden:
        textbutton "Extra" action Jump("extra")
    textbutton "Sleep" action Jump("sleep")

label start:
    scene bg room
    $ song = renpy.random.choice(["a waltz", "a march"])
    e "The band plays [song]."
    menu:
        "Route A":
            $ route = "a"
        "Route B":
            $ route = "b"
    jump map

label map:
    call screen map
    jump map

label sleep:
    $ day += 1
    $ luck = renpy.random.randint(1, 6)
    jump map

label park:
    $ met_day = day
    if outfit == "red":
        scene bg room
    else:
        scene bg room
    e "The park."
    $ stage = 1
    $ done = True
    menu:
        "Be sweet":
            $ love += 1
            e "Sweet."
        "Be sour":
            $ love -= 1
            e "Sour."
    jump map

label bank:
    e "Payday."
    $ money += 15
    $ stage = 2
    jump map

label date:
    $ money -= 30
    e "A date."
    jump map

label arena:
    e "The arena."
    jump map

label extra:
    e "Extra."
    jump map

label after_load:
    if fixed < 1:
        $ fixed = 1
    return
"""


def test_each_variable_class(tmp_path: Path) -> None:
    model = model_of(tmp_path, CLASSES)
    got = classes(model)
    assert got["day"] == scenes.CLOCK
    assert why(model, "day") == "named for the clock (day)"
    assert got["met_day"] == scenes.CLOCK
    assert got["stage"] == scenes.PROGRESS
    assert got["done"] == scenes.PROGRESS
    assert got["money"] == scenes.RESOURCE
    assert why(model, "money") == "spent with -="
    assert got["love"] == scenes.DISPOSITION
    assert why(model, "love") == "moved by the reader's picks (2 menu " \
        "choices)"
    assert got["route"] == scenes.SWITCH
    assert model.variables["route"].scope == "local"
    assert got["luck"] == scenes.RANDOM
    assert why(model, "luck") == "set by renpy.random.randint"
    assert got["persistent.gore"] == scenes.SETTING
    assert got["edition"] == scenes.SETTING
    assert why(model, "edition") == "a constant: only `define` sets it"
    assert got["patch"] == scenes.SETTING
    assert got["fixed"] == scenes.SETTING
    assert why(model, "fixed") == "changed only after a load (save " \
        "migration)"
    assert got["hidden"] == scenes.SETTING
    assert why(model, "hidden") == "set only by a screen the story does " \
        "not show (an option)"
    assert got["outfit"] == scenes.SETTING  # never changed: a constant
    assert got["song"] == scenes.COSMETIC
    assert why(model, "song") == "set by renpy.random.choice and read " \
        "only in text"


def test_a_picture_only_test_is_cosmetic_and_a_switch_tested_widely_global(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
default outfit = "red"
default side = None
screen map():
    textbutton "Shop" action Jump("shop")
    if side == "guild":
        textbutton "Guild" action Jump("guild")

label start:
    scene bg room
    menu:
        "Guild":
            $ side = "guild"
        "Thieves":
            $ side = "thieves"
    jump map

label map:
    call screen map
    jump map

label shop:
    menu:
        "Red":
            $ outfit = "red"
        "Blue":
            $ outfit = "blue"
    if outfit == "red":
        scene bg room
    else:
        scene bg room
    e "New clothes."
    if side == "guild":
        e "Guild discount."
    jump map

label guild:
    e "The guild."
    jump map
""")
    assert model.variables["side"].cls == scenes.SWITCH
    assert model.variables["side"].scope == "global"
    # Set by a pick, but tested only to pick a picture.
    assert model.variables["outfit"].cls == scenes.COSMETIC
    assert why(model, "outfit") == "tested only to pick pictures"


def test_a_counter_the_readers_screen_buttons_move_is_a_disposition(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
default hits = 0
screen spar():
    textbutton "Punch" action [SetVariable("hits", hits + 1), Return("p")]
    textbutton "Stop" action Return("stop")

label start:
    scene bg room
    jump spar

label spar:
    call screen spar
    if _return == "stop":
        jump done
    if hits >= 3:
        jump done
    e "Again."
    jump spar

label done:
    e "Done."
    return
""")
    assert model.variables["hits"].cls == scenes.DISPOSITION
    assert why(model, "hits") == "moved by the reader's screen buttons"


def test_a_variable_set_only_by_python_is_unclassed(tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
default heat = 0
init python:
    def warm():
        global heat
        heat = 3
screen map():
    if heat > 2:
        textbutton "Lake" action Jump("lake")
    textbutton "Wait" action Jump("map")

label start:
    scene bg room
    $ warm()
    jump map

label map:
    call screen map
    jump map

label lake:
    e "The lake."
    return
""")
    assert model.variables["heat"].cls == scenes.UNCLASSED


# --------------------------------------------------------------------------
# Computed names
# --------------------------------------------------------------------------

COMPUTED = """\
default day = 1
default pool = ["tale_a", "tale_b"]
default pick = None

label start:
    scene bg room
    e "Hello."
    jump next_day

label next_day:
    if day > 2:
        jump finale
    $ renpy.jump("day" + str(day))

label day1:
    e "Day one."
    $ pick = renpy.random.choice(pool)
    call expression pick
    $ day += 1
    jump next_day

label day2:
    e "Day two."
    $ day += 1
    jump next_day

label tale_a:
    e "Tale A."
    return

label tale_b:
    e "Tale B."
    return

label finale:
    e "The end."
    return
"""


def test_computed_names_are_resolved_over_their_variables_values(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, COMPUTED)
    by_source = {c.statement.split("(")[0].split()[-1]: c
                 for c in model.computed}
    jumped = next(c for c in model.computed if "renpy.jump" in c.statement)
    assert (jumped.by, jumped.resolved) == ("values", ["day1", "day2"])
    called = next(c for c in model.computed if "call" in c.statement)
    assert (called.by, called.resolved) == ("values", ["tale_a", "tale_b"])
    assert called.call
    assert by_source
    # The dispatcher's ways: the day's name made from day's value.
    assert gates(model, "day1") == [
        "not (day > 2) and 'day' + str(day) == 'day1'"]
    assert gates(model, "finale") == ["day > 2"]
    (dispatcher,) = model.dispatchers
    assert dispatcher.label == "next_day"
    assert dispatcher.computed


def test_a_name_from_an_unread_value_falls_back_to_the_pattern(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
init python:
    def today():
        return 2

label start:
    scene bg room
    $ d = today()
    jump expression "ch_%d_open" % d

label ch_1_open:
    e "One."
    return

label ch_2_open:
    e "Two."
    return
""")
    (got,) = model.computed
    assert got.by == "pattern"
    assert got.resolved == ["ch_1_open", "ch_2_open"]
    assert got.why == "d is set from a call to today"


def test_a_name_with_no_fixed_text_and_no_known_value_is_not_resolved(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
init python:
    def where():
        return "x"

label start:
    scene bg room
    $ place = where()
    jump expression place

label x:
    e "X."
    return
""")
    (got,) = model.computed
    assert (got.by, got.resolved) == ("none", [])
    assert "computed name not resolved: its variable is set from a call " \
        "to NAME" in model.unmodelled


# --------------------------------------------------------------------------
# Eval strings
# --------------------------------------------------------------------------

EVALS = """\
default day = 1
default rule = "day >= 2"
default rules = "day > 5"
default mood = 0
init python:
    class Event(object):
        def __init__(self, cond):
            self.cond = cond
        def ready(self):
            return eval(self.cond)

screen map():
    if eval("day == 1"):
        textbutton "Dawn" action Jump("dawn")
    if eval(rule):
        textbutton "Noon" action Jump("noon")
    textbutton "Sleep" action Jump("sleep")

label start:
    scene bg room
    jump map

label map:
    call screen map
    jump map

label sleep:
    $ day += 1
    jump map

label dawn:
    e "Dawn."
    jump map

label noon:
    if eval(rules) and mood > 0:
        e "Late."
    e "Noon."
    jump map
"""


def test_condition_strings_run_through_eval_are_read(tmp_path: Path) -> None:
    model = model_of(tmp_path, EVALS)
    assert gates(model, "dawn") == ["day == 1"]
    assert gates(model, "noon") == ["day >= 2"]
    found = {e.text: e for e in model.evals}
    assert found["eval('day == 1')"].conditions == ["day == 1"]
    assert found["eval(rule)"].conditions == ["day >= 2"]
    assert found["eval(rules)"].conditions == ["day > 5"]
    held = found["eval(self.cond)"]
    assert held.conditions == []
    assert held.why.startswith("a string an object holds")
    assert model.variables["day"].cls == scenes.CLOCK


def test_an_eval_of_a_variable_with_several_strings_is_recorded_not_read_in(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
default day = 1
default rule = "day > 1"
screen map():
    if eval(rule):
        textbutton "Lake" action Jump("lake")
    textbutton "Sleep" action Jump("sleep")

label start:
    scene bg room
    jump map

label map:
    call screen map
    jump map

label sleep:
    $ day += 1
    $ rule = "day > 3"
    jump map

label lake:
    e "The lake."
    return
""")
    (found,) = model.evals
    assert found.conditions == ["day > 1", "day > 3"]
    assert gates(model, "lake") == ["eval(rule)"]


# --------------------------------------------------------------------------
# Dispatchers
# --------------------------------------------------------------------------

def test_a_dispatcher_on_the_day_and_slot_is_read_as_gates(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
default day = 1
default slot = 0

label start:
    scene bg room
    e "Hello."
    jump plan

label plan:
    if day == 1 and slot == 0:
        jump d1_morning
    elif day == 1:
        jump d1_evening
    elif day == 2:
        jump d2
    jump the_end

label d1_morning:
    e "Morning one."
    $ slot = 1
    jump plan

label d1_evening:
    e "Evening one."
    $ day = 2
    $ slot = 0
    jump plan

label d2:
    e "Day two."
    $ day = 3
    jump plan

label the_end:
    e "The end."
    return
""")
    (dispatcher,) = model.dispatchers
    assert dispatcher.label == "plan"
    assert dispatcher.targets == ["d1_morning", "d1_evening", "d2",
                                  "the_end"]
    assert gates(model, "d1_morning") == ["day == 1 and slot == 0"]
    assert gates(model, "d1_evening") == [
        "not (day == 1 and slot == 0) and day == 1"]
    assert gates(model, "the_end") == [
        "not (day == 1 and slot == 0) and not (day == 1) and "
        "not (day == 2)"]
    assert effects(model, "d1_evening") == ["day = 2", "slot = 0"]
    assert model.scenes["d2"].ends == ["label plan"]
    assert model.variables["slot"].cls == scenes.CLOCK
    assert model.hubs == []


def test_a_linear_branch_is_no_dispatcher(tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
default brave = False

label start:
    scene bg room
    menu:
        "Fight":
            $ brave = True
        "Run":
            pass
    if brave:
        jump hero
    jump coward

label hero:
    e "Hero."
    return

label coward:
    e "Coward."
    return
""")
    assert model.dispatchers == []
    assert model.scenes == {}
    assert not model.free_roam()


# --------------------------------------------------------------------------
# The fixtures, against their EXPECTED.md
# --------------------------------------------------------------------------

def test_parallel_chains_model() -> None:
    model = fixture("parallel_chains")
    assert [d.label for d in model.dispatchers] == ["cafe", "gym"]
    # Ana's steps by the computed name, Bram's by the dispatcher.
    for n in (1, 2, 3):
        (gate,) = gates(model, f"ana_{n}")
        assert gate.endswith(f"\"ana_%d\" % ana_step == 'ana_{n}'")
        assert gate.startswith("slot == 0 and ana_step < 3 and ana_day <"
                               " day")
        assert sets(model, f"ana_{n}") == [["ana_day = day",
                                            "ana_step += 1"]]
    assert gates(model, "bram_2") == [
        "slot == 1 and bram_day < day and not (bram_step == 0) and "
        "bram_step == 1 and ana_step >= 3"]
    assert gates(model, "festival") == ["ana_step == 3 and bram_step == 3"]
    # The empty visits: the places' own lines, gated on nothing to play.
    assert model.scenes["cafe"].source == "game/script.rpy:60"
    assert model.scenes["gym"].source == "game/script.rpy:94"
    # Going home moves the clock and shows nothing.
    home = model.scenes["go_home"]
    assert home.lines == 0
    assert sets(model, "go_home") == [["slot = 1"], ["slot = 0",
                                                     "day += 1"]]
    assert classes(model) == {
        "day": scenes.CLOCK, "slot": scenes.CLOCK, "ana_day": scenes.CLOCK,
        "bram_day": scenes.CLOCK, "ana_step": scenes.PROGRESS,
        "bram_step": scenes.PROGRESS}
    (computed,) = model.computed
    assert computed.resolved == ["ana_1", "ana_2", "ana_3"]


def test_ladder_model() -> None:
    model = fixture("ladder")
    steps = [sid for sid in model.scenes if sid.startswith("pier")]
    assert steps == ["pier:36", "pier:40", "pier:49", "pier:55"]
    assert [model.scenes[s].lines for s in steps] == [3, 4, 4, 2]
    assert gates(model, "pier:55") == [
        "not (pier_visits == 0) and not (pier_visits == 1) and "
        "not (pier_visits == 2)"]
    assert effects(model, "pier:40") == [
        "fed_gulls = True [pick menu-pier-41:0]", "pier_visits += 1"]
    assert gates(model, "last_bus") == ["pier_visits >= 3"]
    assert classes(model) == {"pier_visits": scenes.PROGRESS,
                              "fed_gulls": scenes.SWITCH}
    assert model.variables["fed_gulls"].scope == "local"


def test_empty_visits_model() -> None:
    model = fixture("empty_visits")
    assert sorted(model.scenes) == [
        "attic:73", "attic:76", "garden", "kitchen:43", "kitchen:47",
        "study:54", "study:58", "study:60"]
    assert effects(model, "kitchen:43") == ["chapter = 1"]
    assert gates(model, "study:58") == ["not (chapter == 1) and chapter == 0"]
    assert gates(model, "attic:76") == ["not (chapter < 2)"]
    assert classes(model) == {"chapter": scenes.PROGRESS}


def test_meter_model() -> None:
    model = fixture("meter")
    (dispatcher,) = model.dispatchers
    assert dispatcher.label == "next_day"
    assert sorted(model.scenes) == ["day_1", "day_2", "day_3",
                                    "gran_returns"]
    assert gates(model, "day_2") == [
        "not (day > 3) and \"day_%d\" % day == 'day_2'"]
    assert classes(model) == {"day": scenes.CLOCK,
                              "kindness": scenes.DISPOSITION}


def test_switches_model() -> None:
    model = fixture("switches")
    assert gates(model, "guild_hall") == ['progress == 1 and side == "guild"']
    assert gates(model, "night_docks") == [
        'progress == 1 and side == "smugglers"']
    assert classes(model) == {"progress": scenes.PROGRESS,
                              "side": scenes.SWITCH,
                              "tamsin_trust": scenes.SWITCH}
    assert model.variables["side"].scope == "global"
    assert model.variables["tamsin_trust"].scope == "local"


def test_random_pool_model() -> None:
    model = fixture("random_pool")
    (computed,) = model.computed
    assert computed.resolved == ["tale_sailor", "tale_baker", "tale_twins"]
    assert all(way.call and way.after[0].text == "day += 1"
               for sid in ("tale_sailor", "tale_baker", "tale_twins")
               for way in model.scenes[sid].ways)
    assert classes(model) == {"day": scenes.CLOCK, "tale": scenes.RANDOM,
                              "song": scenes.COSMETIC}


def test_settings_model() -> None:
    model = fixture("settings")
    # The content toggle is settled before the walk (Phase 68 item 12):
    # its chain is read in line, so no test reads it any more.
    assert classes(model) == {"save_version": scenes.SETTING}
    assert not model.free_roam()


def test_grind_model() -> None:
    model = fixture("grind")
    assert model.variables["coins"].cls == scenes.RESOURCE
    assert effects(model, "diner_shift") == ["coins += 10", "day += 1"]
    assert gates(model, "ticket_office:54") == ["coins < 50"]


def test_hub_fixtures_models() -> None:
    visit = fixture("visit_all")
    assert sorted(visit.scenes) == ["leave_party", "talk_ida", "talk_rowan",
                                    "talk_sefa"]
    assert gates(visit, "leave_party") == ["guests_met == 3"]
    board = fixture("job_board")
    assert gates(board, "payday") == ["day > 2"]
    assert gates(board, "job_garden") == ["not (day > 2) and not did_garden"]
    room = fixture("closed_room")
    assert gates(room, "storm_ends") == [
        "book_reads == 2 and card_games == 2 and radio_done"]
    assert sorted(room.scenes) == [
        "cabin_book:49", "cabin_book:52", "cabin_cards:60", "cabin_cards:69",
        "cabin_door:89", "cabin_door:91", "cabin_door:93", "cabin_radio",
        "storm_ends"]
    fight = fixture("fight_loop")
    assert fight.variables["hits"].cls == scenes.DISPOSITION
    assert sorted(fight.scenes) == [
        "spar:33", "spar:36", "spar:40", "spar_give_up:44",
        "spar_give_up:46", "spar_won"]
    town = fixture("map_screen")
    assert sorted(town.scenes) == ["bakery", "harbour", "library",
                                   "lighthouse"]


def test_minigame_model_names_its_unread_screen() -> None:
    model = fixture("minigame")
    assert model.scenes == {}
    assert dict(model.unmodelled) == {
        "a screen on a loop whose buttons are not read: Return of a "
        "computed value": 1}


# --------------------------------------------------------------------------
# The ledger and the summary
# --------------------------------------------------------------------------

def convert(project: Path, out: Path) -> tuple[dict, dict, str]:
    stdout = StringIO()
    with redirect_stdout(stdout), redirect_stderr(StringIO()):
        assert cli_main([str(project), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return manifest, ledger, stdout.getvalue()


def test_the_ledger_and_summary_hold_the_model(tmp_path: Path) -> None:
    _manifest, ledger, out = convert(FIXTURES / "parallel_chains",
                                     tmp_path / "out")
    got = ledger["scenes"]
    assert got["counts"]["scenes"] == 10
    assert got["counts"]["computedNames"] == {"values": 1, "pattern": 0,
                                              "none": 0}
    assert got["variables"]["clock"]["day"] == "named for the clock (day)"
    bram = next(s for s in got["scenes"] if s["id"] == "bram_2")
    assert bram == {
        "id": "bram_2", "source": "game/script.rpy:103", "lines": 2,
        "ways": [{"by": "hub town_hub", "via": ["hub", "gym"],
                  "gate": "slot == 1 and bram_day < day and not (bram_step "
                          "== 0) and bram_step == 1 and ana_step >= 3",
                  "sets": ["bram_day = day", "bram_step = 2"]}],
        "ends": ["hub"]}
    assert got["dispatchers"][0] == {
        "label": "cafe", "source": "game/script.rpy:54",
        "tests": ["slot == 0 and ana_step < 3 and ana_day < day",
                  "not (slot == 0 and ana_step < 3 and ana_day < day)"],
        "targets": 3, "computed": True}
    assert ("scene model: 10 scenes (1 hubs, 2 dispatchers); computed "
            "names 1 resolved, 0 by pattern, 0 not; variables clock 4, "
            "progress 2") in out.splitlines()


def test_the_model_changes_items_only_through_the_simulation(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # The model's computed names, variable classes and gates feed only
    # the simulation by story day (Phase 68 item 9): a hub that needs
    # none of them reads the same without it.
    manifest, ledger, _out = convert(FIXTURES / "ladder", tmp_path / "with")
    assert "scenes" in ledger
    monkeypatch.setattr(scenes, "build_safely", lambda _p: scenes.Model())
    without, ledger2, _out = convert(FIXTURES / "ladder",
                                     tmp_path / "without")
    assert "scenes" not in ledger2
    assert manifest == without
    # Without the model, the chains' computed names are not known.
    _m, ledger3, _out = convert(FIXTURES / "parallel_chains",
                                tmp_path / "chains")
    assert "kept" in ledger3["hubs"][0]


def test_a_long_text_is_cut_in_the_ledger() -> None:
    assert scenes._cut("x" * 500) == "x" * (scenes.TEXT_MAX - 1) + "…"


def test_a_jump_to_a_label_inside_a_block_is_counted_not_followed(
        tmp_path: Path) -> None:
    model = model_of(tmp_path, """\
default seen = False
screen map():
    textbutton "Roof" action Jump("roof")
    textbutton "Wait" action Jump("map")

label start:
    scene bg room
    jump map

label map:
    call screen map
    jump map

label tower:
    if seen:
        e "Again."
        label roof:
            e "The roof."
    jump map
""")
    assert dict(model.unmodelled) == {"a jump to a label inside a block": 1}
    assert "roof" not in model.scenes
