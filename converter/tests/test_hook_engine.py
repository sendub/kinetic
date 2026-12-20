"""The run-time hook engine's adapter (docs/plan.md Phase 68 item 15;
kinetic_extract.hook_engine, docs/extracting.md, "Free-roam games: the
run-time hook engine").

The fixture project (fixtures/free_roam/hook_engine) and synthetic
variants of the engine's shape, end to end through `kinetic extract`:
the order the world plays in by story day, the ledger's `adapter`
record, detection (a game without the engine untouched, one with it
read as written unless the hints file asks for the adapter, as every
test here does by default), the hints file refusing the adapter, the older autorun form, a wrapper
that registers, a replacement, a removal by object, a store loaded from
a JSON data file, and a world with no way out ending the story when
nothing is left to play. The walks to the end are
test_hook_engine_walks.py.
"""

from __future__ import annotations

import json
from pathlib import Path

from kinetic_extract import hook_engine, hubs, simulation
from test_hubs import FIXTURES, texts
from test_settings_editions import convert as _convert
from test_settings_editions import project

FIXTURE = FIXTURES / "hook_engine"
def convert(tmp_path: Path, *projects: Path, hints: dict | None = None,
            code: int = 0) -> tuple[dict, dict, str]:
    """`kinetic extract` with the hints file asking for the adapter
    unless ``hints`` says otherwise ({} for no hints file)."""
    return _convert(tmp_path, *projects,
                    hints=({"adapter": hook_engine.NAME} if hints is None
                           else hints or None), code=code)

# The engine in another style: the room before the label in the
# autorun, a wrapper that registers, a replacement, removals by object
# and by label, a clock moved by a hook on the bed, and no way out of the
# world: the story ends when nothing is left to play.
OTHER = """\
define g = Character("Guide")
image bg hall = "#334455"
image bg attic = "#556677"

default world = {"hooks": {}, "auto": {}}
default day = 1
default time_of_day = "day"
default here = "hall"

init python:
    def add_hook(obj, label, room=None, **kw):
        place = world["hooks"].setdefault(room or here, {})
        place.setdefault(obj, []).append(dict(kw, label=label))

    def hook_later(label, when):
        add_hook("Calendar", label, room="everywhere", when=when)

    def remove_hooks(obj=None, room=None, label=None):
        for place in world["hooks"].values():
            for name in list(place):
                place[name] = [h for h in place[name]
                               if name != obj and h["label"] != label]

    def swap_hook(obj, old, new, room=None):
        remove_hooks(label=old)
        add_hook(obj, new, room=room)

    def autorun_to_object(room, label):
        world["auto"][room] = label

    def pass_time(to):
        global day, time_of_day
        if to == "night":
            day = day + 1
            time_of_day = "day"
        else:
            time_of_day = to

label start:
    scene bg hall
    g "Welcome to the hall."
    $ add_hook("Desk", "desk_1", room="hall")
    $ add_hook("Bed", "bed", room="attic")
    $ add_hook("Plant", "water_plant", room="hall")
    $ autorun_to_object("hall", "hall_intro")
    jump loop

label loop:
    $ clicked = ui.interact()
    call fire(clicked, here)
    jump loop

label fire(obj, room):
    $ name = world["hooks"][room][obj][0]["label"]
    call expression name
    return

label hall_intro:
    g "The hall smells of old paper."
    return

label bed:
    scene bg attic
    $ pass_time("night")
    return False

label desk_1:
    g "A ledger lies open on the desk."
    $ swap_hook("Desk", "desk_1", "desk_2", room="hall")
    $ hook_later("calendar_1", 2)
    return False

label desk_2:
    if day < 2:
        g "Tomorrow, the ledger says."
        return False
    g "The ledger is closed now, its last page signed."
    $ remove_hooks("Desk", room="hall")
    return False

label water_plant:
    $ watered = day
    if day > 1:
        $ wilted = False
    return False

label calendar_1:
    g "A page turns on the calendar by itself."
    $ remove_hooks(label="calendar_1")
    return
"""

# A later build starting from a store saved as a data file: the hooks
# and the autorun the file holds are registered, and desk_1, which only
# the first build registers, never plays.
SAVED = OTHER.replace(
    """    $ add_hook("Desk", "desk_1", room="hall")
    $ add_hook("Bed", "bed", room="attic")
    $ add_hook("Plant", "water_plant", room="hall")
    $ autorun_to_object("hall", "hall_intro")
""", """    $ world = json.loads(renpy.file("saved_world.json").read())
""")
SAVED_WORLD = {"hooks": {"hall": {"Desk": [{"label": "desk_2"}]},
                         "attic": {"Bed": [{"label": "bed"}]}},
               "auto": {"hall": "hall_intro"}}

# Not the engine: only one of its two registration functions.
HALF = """\
define g = Character("Guide")
init python:
    def add_hook(obj, label):
        pass

label start:
    g "Hello."
    $ add_hook("Desk", "desk")
    g "Goodbye."
    return

label desk:
    g "A desk."
    return
"""


def _record(ledger: dict) -> dict:
    return ledger["adapter"]


def _world(ledger: dict) -> dict:
    return next(h for h in ledger["hubs"] if h["hub"] == hook_engine.WORLD)


def test_fixture_plays_by_story_day(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(tmp_path, FIXTURE)
    assert texts(manifest) == [
        "The ferry leaves me on the quay with one bag and a letter of "
        "work.",
        "First job: find the baker. Second job: find somewhere to sleep.",
        # Day 1, morning: Mira's first step and its decision, whose
        # choices both hook the fisher's tale; the gossip, its decision
        # calling an aside and coming back.
        "You must be the new help. Can you knead?", "I can learn.",
        "I'd rather fish.",
        "An old fisher mends a net and tells me the lighthouse has a new "
        "keeper.",
        "He holds up a knot no one else in town can tie.",
        "Nod and walk on",
        "Another swears the keeper talks to the gulls.",
        # Day 1, evening: the tale its gate function waits for.
        "By lamplight the fisher tells the tale of the drowned bell.",
        # Day 2, morning: Mira's second step, its decision, the autorun.
        "Today you carry the bread up to the lighthouse.",
        "Tam? Gruff as a gull, kind as anything.",
        "Rye. He won't eat anything else.",
        "The lighthouse leans a little, as if listening to the sea.",
        # Day 2, evening, then the dawn's hook as the night passes, and
        # the scene hooked on day 3 itself.
        "Mira's bread. Put it there, and mind the lens.",
        "It's beautiful up here.",
        "A storm in the night. The whole quay is talking about the light "
        "that held.",
        "Market day: the square fills with carts before the gulls are up.",
        # Day 3.
        "The festival loaves are yours to shape. Don't make them square.",
        "They're round. Roughly.",
        "You kept the lamp going while I slept. The town owes you a "
        "festival.",
        "Lanterns on the quay, round loaves on every table.",
        "Roughly round.", "The light's on. Eat."]
    # The bed's menu is the simulation's pick (sleep, or not yet), no
    # decision.
    assert [b["prompt"] for b in manifest["branches"]] \
        == ["What happens next?"] * 3
    record = _record(ledger)
    assert record["name"] == "hooks" and record["store"] == "town"
    assert record["registers"] == ["add_hook", "hook_on_day", "talk_hook"]
    assert record["removes"] == ["drop_hook"]
    assert record["clock"] == ["set_part"]
    assert record["runners"] == ["run_hooks"]
    assert record["loop"] == ["town_loop"]
    # Laid out, it places (or drops) more lines than the scripts read as
    # written, so it is kept.
    assert (record["linesPlacedOrDropped"],
            record["linesPlacedAsWritten"]) == (28, 25)
    assert (record["scenes"], record["autoruns"], record["buttons"],
            record["firedByClock"]) == (12, 1, 11, 2)
    world = _world(ledger)
    assert world["layout"] == "days"
    clocks = [s["clock"]["day"] for s in world["simulation"]["steps"]]
    assert clocks == sorted(clocks) and clocks[-1] == 3
    assert not ledger["coverage"]["unreachedLines"]
    # The engine's own loop is no hub any more.
    assert [h["hub"] for h in ledger["hubs"]] == [hook_engine.WORLD]


def test_another_style_of_the_engine(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "other", OTHER))
    lines = texts(manifest)
    assert lines[:3] == ["Welcome to the hall.",
                         "The hall smells of old paper.",
                         "A ledger lies open on the desk."]
    # The replacement registered desk_2, which waits for day 2 (the bed
    # moves the clock), and the wrapper registered the calendar page.
    assert "A page turns on the calendar by itself." in lines
    assert lines.index("The ledger is closed now, its last page "
                       "signed.") > 2
    assert "Tomorrow, the ledger says." not in lines
    record = _record(ledger)
    assert record["registers"] == ["add_hook", "hook_later"]
    assert record["removes"] == ["remove_hooks", "swap_hook"]
    assert record["clock"] == ["pass_time"]
    # The plant's hook shows nothing and changes no registration: the
    # engine's bookkeeping, no button.
    assert record["quiet"] == 1
    assert "water_plant" not in json.dumps(_world(ledger))
    # No way out: the story ends where nothing is left to play.
    assert _world(ledger)["simulation"]["end"] == "nothing left to play"
    assert not ledger["coverage"]["unreachedLines"]


def test_a_store_loaded_from_a_data_file(tmp_path: Path) -> None:
    game = project(tmp_path, "saved", SAVED)
    (game / "game" / "saved_world.json").write_text(
        json.dumps(SAVED_WORLD), encoding="utf-8")
    manifest, ledger, _out = convert(tmp_path, game)
    lines = texts(manifest)
    assert lines[:2] == ["Welcome to the hall.",
                         "The hall smells of old paper."]
    assert "The ledger is closed now, its last page signed." in lines
    assert "A ledger lies open on the desk." not in lines
    assert _record(ledger)["rewritten"]["store set"] == 1


def test_a_missing_data_file_is_recorded(tmp_path: Path) -> None:
    _manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "saved", SAVED))
    assert _record(ledger)["notRead"] == [
        "game/script.rpy:42: data file saved_world.json not found"]


# A registration the story before the world makes only in an `if` arm on
# a value the converter cannot tell (a function's result).
MAYBE = OTHER.replace(
    """    $ autorun_to_object("hall", "hall_intro")
""", """    $ autorun_to_object("hall", "hall_intro")
    $ lucky = feeling_lucky()
    if lucky:
        $ add_hook("Shelf", "shelf_1", room="hall")
""").replace(
    """    def autorun_to_object(room, label):""",
    """    def feeling_lucky():
        return len(world["hooks"]) > 1

    def autorun_to_object(room, label):""") + """
label shelf_1:
    g "A dusty book on the shelf falls open at a map."
    $ remove_hooks()
    return
"""


def test_a_scene_the_story_may_register_is_offered(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "maybe", MAYBE))
    assert "A dusty book on the shelf falls open at a map." \
        in texts(manifest)
    assert _world(ledger)["layout"] == "days"


# A scene's menu whose choice calls a label and comes back, in a scene
# the hook runner calls: read as the walk reads it, the world laid out.
CALLS = OTHER.replace(
    """label desk_1:
    g "A ledger lies open on the desk."
""", """label desk_1:
    g "A ledger lies open on the desk."
    menu:
        "Read the last page":
            call last_page
        "Close it":
            pass
""") + """
label last_page:
    g "The last page is a list of names, mine at the bottom."
    return
"""


def test_a_menu_choice_that_calls_lays_out(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "calls", CALLS))
    assert "hookEngine" not in _record(ledger)
    assert _world(ledger)["layout"] == "days"
    shown = texts(manifest)
    assert "A ledger lies open on the desk." in shown
    assert "The last page is a list of names, mine at the bottom." in shown


# A world the hub stage keeps: entered from two places that bring two
# values of something its scenes read, with no value set at the start.
KEPT = OTHER.replace(
    """    $ autorun_to_object("hall", "hall_intro")
    jump loop
""", """    $ autorun_to_object("hall", "hall_intro")
    menu:
        "Take the stairs":
            $ steps = 0
            jump loop
        "Take the lift":
            $ steps = len(world["auto"])
            jump loop
""").replace("""label desk_2:
""", """label desk_2:
    if steps > 3:
        g "Out of breath, I lean on the desk."
""")


def test_a_kept_world_is_read_as_written(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "kept", KEPT))
    record = _record(ledger)
    assert record["name"] == "hooks"
    assert record["hookEngine"].startswith(
        "found, not used: its world was kept (")
    assert record["hookEngine"].endswith(
        "); the scripts are read as written")
    assert hook_engine.WORLD not in [h["hub"]
                                     for h in ledger.get("hubs", [])]
    assert "Welcome to the hall." in texts(manifest)


# The same with a value set at the start: the world takes that value
# where the ways in bring several, and says so.
GUESSED = "default steps = 0\n" + KEPT


def test_an_unknown_entry_value_takes_its_default(tmp_path: Path) -> None:
    _manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "guessed", GUESSED))
    world = _world(ledger)
    assert "hookEngine" not in _record(ledger)
    assert [(g["variable"], g["value"]) for g in world["entryGuesses"]] \
        == [("steps", 0)]


SCRIPT = (FIXTURE / "game" / "script.rpy").read_text("utf-8")

# A choice of Mira's menu hooks a scene on the dawn: the dawn's runner
# call tests a value a menu sets, which the world offers as the choice
# that sets it (the scene plays at the next dawn).
BREAD = SCRIPT.replace(
    """        "Ask about the bread":
            m "Rye. He won't eat anything else."
""", """        "Ask about the bread":
            m "Rye. He won't eat anything else."
            $ add_hook("Dawn", "rye_dawn", scene="everywhere")
""") + """
label rye_dawn:
    $ drop_hook(label="rye_dawn")
    n "At dawn the rye loaves come out of the oven, dark as peat."
    return
"""


def test_a_scene_a_choice_hooks_on_the_dawn(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "bread", BREAD))
    assert "hookEngine" not in _record(ledger)
    lines = texts(manifest)
    rye = lines.index("At dawn the rye loaves come out of the oven, dark "
                      "as peat.")
    assert lines.index("It's beautiful up here.") < rye \
        < lines.index("The festival loaves are yours to shape. Don't make "
                      "them square.")


# A scene whose menu the reader loops through (a choice jumping back to
# the scene's own label): left out of the world, which plays the rest.
SHELLS = SCRIPT.replace(
    """    $ add_hook("Counter", "mira_1", scene="bakery")
""", """    $ add_hook("Counter", "mira_1", scene="bakery")
    $ add_hook("Shelf", "count_shells", scene="home")
""") + """
label count_shells:
    n "A row of shells on the shelf."
    menu:
        "Count them again":
            jump count_shells
        "Leave them":
            pass
    return False
"""


def test_a_scene_it_cannot_read_is_left_out(tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "shells", SHELLS))
    world = _world(ledger)
    assert [(x["scene"], x["why"]) for x in world["leftOut"]] == [
        ("count_shells", "the menu at game/script.rpy:280 goes on inside "
         "the world two ways: a loop the reader drives")]
    lines = texts(manifest)
    assert "A row of shells on the shelf." not in lines
    assert lines[-1] == "The light's on. Eat."


# The scene left out registers another of fifteen lines: laid out, the
# world never reaches them, read as written the walk places them, so the
# scripts are read as written.
STRANDED = SHELLS.replace("""        "Leave them":
            pass
    return False""", """        "Leave them":
            $ add_hook("Window", "tide_pools", scene="home")
    return False""") + "label tide_pools:\n" + "".join(
    f'    n "The tide pool holds shell number {i}."\n'
    for i in range(1, 16)) + "    return False\n"


def test_a_world_placing_fewer_lines_is_read_as_written(
        tmp_path: Path) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "stranded", STRANDED))
    assert _record(ledger)["hookEngine"] == (
        "found, not used: its world places or drops 28 lines, the scripts "
        "as written place 41; the scripts are read as written")
    assert "The tide pool holds shell number 15." in texts(manifest)


# A test of the engine's bookkeeping the converter cannot tell (who is
# in the bakery, a Python helper's answer) is taken as failing, and the
# scene plays on.
CROWD = SCRIPT.replace(
    """    m "Today you carry the bread up to the lighthouse."
""", """    $ crowd = count_crowd()
    if crowd > 3 and day > 0:
        m "Too busy today. Wait your turn."
        return False
    m "Today you carry the bread up to the lighthouse."
""").replace("init python:", """default crowd = 0

init python:
    def count_crowd():
        return len(town)
""", 1)


def test_a_test_it_cannot_tell_is_taken_as_failing(tmp_path: Path
                                                   ) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "crowd", CROWD))
    world = _world(ledger)
    assert "layout" in world and world["testsTakenAsFailing"] == 1
    lines = texts(manifest)
    assert "Today you carry the bread up to the lighthouse." in lines
    assert "Too busy today. Wait your turn." not in lines


# The clock kept as a label instead (a part of the day asked for, a
# counter moved on until it is reached), the part's name set by a Python
# helper from the counter: the world follows the label and the helper. A
# Python function of the label's name is left over from an older clock;
# `call` reaches the label, so it never runs.
LABEL_CLOCK = SCRIPT.replace("""    def set_part(part):
        global day, day_part
        if part == day_part:
            return
        if part == "evening":
            day_part = "evening"
        else:
            day_part = "morning"
            day = day + 1
            renpy.call("dawn_hooks")
""", """    def change_part(part):
        global day_part
        day_part = part

    def name_part():
        global day_part
        if part_idx == 0:
            day_part = "morning"
        if part_idx == 1:
            day_part = "evening"
        return
""").replace('$ set_part("morning")', 'call change_part("morning")').replace(
    '$ set_part("evening")', 'call change_part("evening")').replace(
    'default day_part = "morning"\n',
    'default day_part = "morning"\ndefault part_idx = 0\n') + """
label change_part(part):
    if part == day_part:
        return
    $ part_idx += 1
    if part_idx > 1:
        $ part_idx = 0
        $ day += 1
    $ name_part()
    if part_idx == 0:
        call dawn_hooks
    if day_part == part:
        return
    jump change_part
"""


def test_a_clock_kept_as_a_label_with_a_helper_plays(tmp_path: Path
                                                     ) -> None:
    manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "label_clock", LABEL_CLOCK))
    assert "hookEngine" not in _record(ledger)
    assert "layout" in _world(ledger)
    # The same story as the fixture's Python clock plays.
    (tmp_path / "fixture").mkdir()
    fixture, _ledger, _out = convert(tmp_path / "fixture", FIXTURE)
    assert texts(manifest) == texts(fixture)


# The day as the story comes to the world depends on a choice before it:
# brought two ways, it takes its `default`, as the record says.
TWO_DAYS = SCRIPT.replace("""    j "First job: find the baker. Second job: find somewhere to sleep."
""", """    j "First job: find the baker. Second job: find somewhere to sleep."
    menu:
        "Find the baker":
            pass
        "Sleep off the crossing first":
            $ day += 1
""")


def test_a_value_brought_two_ways_takes_its_default(tmp_path: Path
                                                     ) -> None:
    _manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "two_days", TWO_DAYS))
    world = _world(ledger)
    assert "layout" in world
    assert {"variable": "day", "value": 1} in [
        {k: g[k] for k in ("variable", "value")}
        for g in world["entryGuesses"]]


def test_a_clock_value_not_known_is_listed_as_null() -> None:
    # A hook engine's world follows values the run may not know (a flag
    # set in a scene it cannot tell): the ledger's steps stay JSON.
    clock = simulation._clock_of(
        {"day": hubs.UNKNOWN, "day_part": "evening"}, {"day", "day_part"})
    assert json.loads(json.dumps(clock)) == {"day": None,
                                             "day_part": "evening"}


def test_no_engine_no_adapter(tmp_path: Path) -> None:
    _manifest, ledger, _out = convert(
        tmp_path, project(tmp_path, "half", HALF), hints={})
    assert "adapter" not in ledger
    texts_in = [("game/script.rpy", HALF)]
    assert hook_engine.adapt(texts_in, None, lambda name: None) \
        == (texts_in, None)


def test_an_engine_found_is_used_only_when_asked_for(tmp_path: Path
                                                    ) -> None:
    # The adapter runs only where the hints file asks for it (docs/plan.md
    # Phase 68 item 15c): without one, the ledger says the engine was
    # found, and the scripts are read as written.
    manifest, ledger, _out = convert(tmp_path, FIXTURE, hints={})
    assert _record(ledger) == {
        "name": "hooks",
        "hookEngine": "found, not used: the hints file's \"adapter\": "
                      "\"hooks\" asks for it"}
    assert hook_engine.WORLD not in [h["hub"]
                                     for h in ledger.get("hubs", [])]
    assert "We're closed, love. Come back in the morning." \
        in texts(manifest)


def test_hints_refuse_and_force_the_adapter(tmp_path: Path) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    manifest, ledger, _out = convert(tmp_path / "a", FIXTURE,
                                     hints={"adapter": "screens"})
    assert _record(ledger) == {
        "name": "screens",
        "hookEngine": "found, not used: the hints file names another "
                      "adapter"}
    assert hook_engine.WORLD not in [h["hub"]
                                     for h in ledger.get("hubs", [])]
    # The labels read as the walk reads them without the adapter: the
    # closed door's line is read with the rest.
    assert "We're closed, love. Come back in the morning." \
        in texts(manifest)
    _manifest, ledger, _out = convert(
        tmp_path / "b", project(tmp_path, "half", HALF),
        hints={"adapter": "hooks"})
    assert _record(ledger) == {
        "name": "hooks",
        "hookEngine": "not found: the scripts define no add_hook and "
                      "autorun_to_object"}


def test_lines_keep_their_numbers() -> None:
    text = (FIXTURE / "game" / "script.rpy").read_text("utf-8")
    out, record = hook_engine.adapt([("game/script.rpy", text)],
                                    hook_engine.NAME,
                                    lambda name: None)
    assert record is not None and out[1][0] == hook_engine.SCRIPT
    before, after = text.split("\n"), out[0][1].split("\n")
    assert len(after) == len(before)
    changed = [(a, b) for a, b in zip(before, after) if a != b]
    assert ('    $ add_hook("Counter", "mira_1", scene="bakery")',
            "    $ kinetic_hook_mira_1 = 1") in changed
    assert ("    $ drop_hook(group=\"gossip\")",
            "    call kinetic_hooks_off_1") in changed
    assert ('    $ set_part("evening")',
            "    call kinetic_hooks_clock_2") in changed
    # Every say line is where it was.
    assert all(not a.lstrip().startswith(("m ", "t ", "j ", "n "))
               for a, _b in changed)
