"""Free-roam screens written the ways the corpus writes them (docs/plan.md
Phase 68 item 14; kinetic_extract.hubs and kinetic_extract.arrivals;
docs/extracting.md, "Screen hubs").

Each case converts a synthetic project end to end and reads the
manifest and the build ledger: a town played by story day whose screen
is written `init 1 screen`, whose buttons come from a screen with
parameters, from `If` actions, from a phone screen a button opens with
`Show`, or carry actions that only change how they look; a scene that
shows a screen waiting for a click to go on; and a way in that only a
parameterized screen's button leads to. Before, each kept the town as
before and the walk read its scenes one after another. The walks to the
end are test_screen_forms_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import hub, synthetic, texts

_TOWN = """\
define c = Character("Cass")
default day = 1
default met_smith = False
default met_baker = False

label start:
    c "A town at the edge of the moor."
    jump town

label town:
    call screen town
    jump town

label sleep:
    $ day += 1
    jump town

label smithy:
    c "The smith looks up from the anvil."
    $ met_smith = True
    jump town

label bakery:
    c "Warm bread and gossip."
    $ met_baker = True
    jump town

label gate:
    c "I leave by the north gate on foot."
    c "The end of the road."
    return
"""

# The town's screens written at an init priority.
INIT_SCREEN = _TOWN + """
init 1 screen town():
    vbox:
        if not met_smith:
            textbutton "Smithy" action Jump("smithy")
        if not met_baker and day >= 2:
            textbutton "Bakery" action Jump("bakery")
        if met_smith and met_baker:
            textbutton "Gate" action Jump("gate")
        textbutton "Sleep" action Jump("sleep")
"""

# Its buttons from a screen with parameters, `use`d with each place.
PARAMETERS = _TOWN + """
screen place(where, caption, shown=True):
    if shown:
        textbutton caption action Jump(where)

screen town():
    vbox:
        if not met_smith:
            use place("smithy", "Smithy")
        if not met_baker:
            use place("bakery", "Bakery", shown=day >= 2)
        if met_smith and met_baker:
            use place(where="gate", caption="Gate")
        use place("sleep", "Sleep")
"""

# The bakery's button an `If` action: closed on the first day.
IF_ACTION = _TOWN + """
screen town():
    vbox:
        if not met_smith:
            textbutton "Smithy" action Jump("smithy")
        if not met_baker:
            textbutton "Bakery" action If(day >= 2, Jump("bakery"), Notify("Closed until tomorrow"))
        if met_smith and met_baker:
            textbutton "Gate" action If(True, true=Jump("gate"))
        textbutton "Sleep" action Jump("sleep")
"""

# A phone the town's button opens over it, buttons whose other actions
# only change how they look or count, and one setting only a value no
# test reads.
SHOWN = _TOWN.replace("""label smithy:""", """label call_home:
    c "Mother says the harvest is late."
    $ calls += 1
    jump town

label smithy:""") + """
default calls = 0

screen town():
    vbox:
        textbutton "Map" action SelectedIf(day > 0)
        textbutton "Slow" action SetVariable("anim_speed", 0.5)
        if not met_smith:
            textbutton "Smithy" action [SelectedIf(False), Function(renpy.jump, "smithy")]
        if not met_baker and day >= 2:
            textbutton "Bakery" action Jump("bakery")
        textbutton "Phone" action Show("phone")
        if met_smith and met_baker:
            textbutton "Gate" action Jump("gate")
        textbutton "Sleep" action [IncrementVariable("calls", 0), Jump("sleep")]

screen phone():
    textbutton "Call home" action [Hide("phone"), SensitiveIf(calls == 0), Jump("call_home")]
    textbutton "Close" action Hide("phone")
"""

# A map that folds away: a value only its buttons set and only its
# tests read; buttons whose actions are a tuple with no brackets, and a
# cheat menu whose own functions are not read.
PANEL = _TOWN + """
default folded = True

screen town():
    if folded == True:
        imagebutton auto "map_%s" action SetVariable ("folded", False)
    else:
        imagebutton auto "fold_%s" action SetVariable ("folded", True)
        if not met_smith:
            textbutton "Smithy" action Hide("hint"), Jump("smithy")
        if not met_baker and day >= 2:
            textbutton "Bakery" action [Show("hint"), [Hide("hint"), Jump("bakery")]]
        if met_smith and met_baker:
            textbutton "Gate" action Jump("gate")
    textbutton "Cheats" action Show("cheats")
    textbutton "Sleep" action Jump("sleep")

screen cheats():
    textbutton "Rich" action Function(make_rich)
"""

# Hotspots whose action an `if` chain among their properties sets.
ARMED = _TOWN + """
screen town():
    imagemap:
        auto "map_%s"
        hotspot (0, 0, 100, 100):
            if not met_smith:
                action Jump("smithy")
            elif not met_baker and day >= 2:
                action Jump("bakery")
            elif met_smith and met_baker:
                action Jump("gate")
        hotspot (100, 0, 100, 100) action Jump("sleep")
"""

# A town whose gate needs two visits where only one can be made: its run
# gets stuck after the smithy.
STUCK = """\
define c = Character("Cass")
default met_smith = False
default visits = 0

screen town():
    vbox:
        if not met_smith:
            textbutton "Smithy" action Jump("smithy")
        if visits >= 2:
            textbutton "Gate" action Jump("gate")

label start:
    c "A town at the edge of the moor."
    jump town

label town:
    call screen town
    jump town

label smithy:
    c "The smith looks up from the anvil."
    $ met_smith = True
    $ visits += 1
    jump town

label gate:
    c "I leave by the north gate on foot."
    c "The moor opens out."
    c "The end of the road."
    return
"""

# Its map's buttons made by the game's own displayable.
GAME_MADE = _TOWN + """
screen town():
    add MapButton("smithy.png", action=Jump("smithy"))
    textbutton "Sleep" action Jump("sleep")
"""

# A scene that waits on a screen of one button going on.
CLICK = INIT_SCREEN.replace("""    c "The smith looks up from the anvil."
""", """    c "The smith looks up from the anvil."
    call screen next_line(_("Ask about the road"))
    c "He draws me a map in the ash."
""") + """
screen next_line(caption, action=Return(True)):
    textbutton caption action action
"""

# The town entered from the prologue's menu and from a parameterized
# door button, each bringing its own day.
DOOR = """\
define c = Character("Cass")
default day = 1
default met_smith = False

screen door(where):
    imagebutton idle "door.png" action [Hide("door"), Jump(where)]

screen town():
    vbox:
        if not met_smith and day >= 2:
            textbutton "Smithy" action Jump("smithy")
        if met_smith:
            textbutton "Gate" action Jump("gate")
        textbutton "Sleep" action Jump("sleep")

label start:
    c "A cart stops at the edge of the moor."
    menu:
        "Walk in at once":
            jump town
        "Rest at the inn first":
            c "A night at the inn."
            $ day = 2
            call screen door("town")
    return

label town:
    call screen town
    jump town

label sleep:
    $ day += 1
    jump town

label smithy:
    c "The smith looks up from the anvil."
    $ met_smith = True
    jump town

label gate:
    c "I leave by the north gate on foot."
    return
"""

STORY = ["A town at the edge of the moor.",
         "The smith looks up from the anvil.", "Warm bread and gossip.",
         "I leave by the north gate on foot.", "The end of the road."]


def _played(ledger: dict) -> dict:
    record = hub(ledger)
    assert "kept" not in record, record.get("kept")
    assert record["layout"] == "days"
    return record


def test_a_screen_written_at_an_init_priority_is_read(
        tmp_path: Path) -> None:
    # Before: kept (screen town is not read).
    manifest, ledger = synthetic(tmp_path, INIT_SCREEN)
    _played(ledger)
    assert texts(manifest) == STORY
    assert ledger["coverage"]["unreached"] == 0


def test_a_screen_s_parameters_take_the_values_it_is_used_with(
        tmp_path: Path) -> None:
    # Before: kept (an action the converter does not read (Jump(where))).
    manifest, ledger = synthetic(tmp_path, PARAMETERS)
    _played(ledger)
    assert texts(manifest) == STORY


def test_an_if_action_goes_where_its_test_says(tmp_path: Path) -> None:
    # The bakery is closed on the first day: the run waits a day for it.
    manifest, ledger = synthetic(tmp_path, IF_ACTION)
    record = _played(ledger)
    assert record["simulation"]["clockMoves"] >= 1
    assert texts(manifest) == STORY


def test_a_screen_a_button_opens_offers_its_buttons_too(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, SHOWN)
    _played(ledger)
    assert texts(manifest) == [
        "A town at the edge of the moor.",
        "The smith looks up from the anvil.",
        "Mother says the harvest is late.", "Warm bread and gossip.",
        "I leave by the north gate on foot.", "The end of the road."]
    assert ledger["coverage"]["unreached"] == 0


def test_a_panel_s_buttons_are_offered_folded_or_not(
        tmp_path: Path) -> None:
    # Before: kept (button at ... only sets a value: the screen stays).
    manifest, ledger = synthetic(tmp_path, PANEL)
    _played(ledger)
    assert texts(manifest) == STORY
    assert ledger["coverage"]["unreached"] == 0


def test_a_button_s_action_an_if_chain_sets_is_read(tmp_path: Path) -> None:
    # Before: the hotspot had no action and was passed over; the walk
    # read the town's scenes one after another.
    manifest, ledger = synthetic(tmp_path, ARMED)
    _played(ledger)
    assert texts(manifest) == STORY


def test_a_scene_goes_on_past_a_screen_waiting_for_a_click(
        tmp_path: Path) -> None:
    # Before: kept (a scene shows screen next_line at ...).
    manifest, ledger = synthetic(tmp_path, CLICK)
    _played(ledger)
    assert texts(manifest) == [
        "A town at the edge of the moor.",
        "The smith looks up from the anvil.",
        "He draws me a map in the ash.", "Warm bread and gossip.",
        "I leave by the north gate on foot.", "The end of the road."]


def test_a_way_in_a_parameterized_button_leads_to_brings_its_values(
        tmp_path: Path) -> None:
    # The door's `Jump(where)` takes the story to the town: the inn's
    # way in brings day 2. Before: kept (the way in at the door's
    # statement ... which the story's flow does not reach).
    manifest, ledger = synthetic(tmp_path, DOOR)
    record = _played(ledger)
    assert record["entries"] == 2
    assert ledger["coverage"]["unreached"] == 0
    # Walking in waits a day for the smith, resting does not: both
    # routes join where the town's scenes start.
    assert texts(manifest) == [
        "A cart stops at the edge of the moor.", "Walk in at once",
        "A night at the inn.",
        "The smith looks up from the anvil.",
        "I leave by the north gate on foot."]


def test_a_screen_of_buttons_the_game_s_code_makes_is_kept_naming_it(
        tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, GAME_MADE)
    assert hub(ledger)["kept"] == (
        "screen town: a button the game's own code makes at "
        "game/script.rpy:34")
    # Kept: the walk reads its literal targets one after another.
    assert texts(manifest)[:2] == ["A town at the edge of the moor.",
                                   "The smith looks up from the anvil."]


def test_a_run_stuck_with_most_of_its_world_unplayed_keeps_it(
        tmp_path: Path) -> None:
    # Before: played, the story ending after the smithy (no way out) with
    # the gate's lines never read.
    manifest, ledger = synthetic(tmp_path, STUCK)
    assert hub(ledger)["kept"] == (
        "its run ends with no way out, 3 of its lines not played")
    assert "The end of the road." in texts(manifest)


def test_a_layout_naming_a_state_it_does_not_write_keeps_the_world():
    """A jump to a state label (`HUB~N`) the layout does not write would
    be a jump the walk cannot follow: the hub is kept, its lines read as
    the game has them."""
    from types import SimpleNamespace

    from kinetic_extract.hubs import _dangling, _jump_event
    from kinetic_extract.parser import Event, FileParse

    near = Event("label", "game/script.rpy:1", name="square")
    parsed = FileParse("game/script.rpy")
    parsed.events = [near, _jump_event("square~2", near)]
    world = SimpleNamespace(label="square",
                            prog=SimpleNamespace(parses=[("s", parsed)]))
    written = [("square~1", [_jump_event("square~2", near)]),
               ("square~2", [])]
    assert _dangling(world, written) is None
    assert _dangling(world, written[:1]) == "square~2"
    parsed.events[1] = _jump_event("square~3", near)
    assert _dangling(world, written) == "square~3"
