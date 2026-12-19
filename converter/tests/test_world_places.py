"""Free-roam worlds whose screens, menus and code the converter reads more
of (docs/plan.md Phase 68 item 14d; kinetic_extract.hubs; docs/extracting.md,
"Screen hubs" and "The simulation by story day").

Each case converts a synthetic project end to end and reads the manifest
and the build ledger:

- a second room after the first, testing the flags the first one set,
  which the way out of the first no longer copies into (before: kept,
  the copy read on into the second room's screen);
- a scene's menu whose choice cuts the scene short, jumping to its last
  part where the other choice comes too (before: kept, `the menu at ...
  goes on inside the world two ways: a loop the reader drives`);
- a scene's menu one of whose choices asks again, jumping back to the
  menu's own label (before: the reading of its way out recursed without
  end and the conversion stopped);
- the same scene's menu asking again (a choice jumping back to the label
  above it) stays a loop the reader drives, the world kept, with no
  endless reading of its ways;
- a map's label whose `if` chain only sets a flag once every place is
  done, the flag's clearing written in a later chapter (before: the
  flag was never set, the run stuck with no way out).

The walks to the end are test_world_places_walks.py.
"""

from __future__ import annotations

from pathlib import Path

from test_hubs import synthetic, texts

# Two shifts, each a room of tables: the second room tests the first
# room's flags (the game never clears them).
SHIFTS = """\
define c = Character("Cass")
default table1 = False
default table2 = False

label start:
    c "The first shift."
    jump floor_one

label floor_one:
    call screen floor_one

label serve1:
    c "Table one gets its tea."
    $ table1 = True
    jump check_one

label serve2:
    c "Table two gets its cake."
    $ table2 = True
    jump check_one

label check_one:
    if table1 and table2:
        c "The first shift is over."
        jump home
    jump floor_one

label home:
    c "At home I count the tips."
    c "The second shift."
    jump floor_two

label floor_two:
    call screen floor_two

label serve1_again:
    if table1:
        c "Table one remembers me."
    c "Table one orders again."
    jump done_two

label done_two:
    c "The day ends."
    return

screen floor_one():
    vbox:
        if not table1:
            textbutton "Table one" action Jump("serve1")
        if not table2:
            textbutton "Table two" action Jump("serve2")

screen floor_two():
    vbox:
        textbutton "Table one" action Jump("serve1_again")
        textbutton "Rest" action Jump("floor_two")
"""

# A town played by story day whose bar scene holds a menu: one choice
# leaves the scene early, jumping to its last part, where the other
# choice's way falls too.
SHORTCUT = """\
define c = Character("Cass")
default day = 1
default bar_done = False
default mill_done = False
default stayed = False

label start:
    c "A town at the edge of the moor."
    jump town

label town:
    call screen town

label sleep:
    $ day += 1
    jump town

label bar:
    c "The bar is loud tonight."
    menu:
        "Stay for a song":
            $ stayed = True
            c "I sing along with the crowd."
        "Leave early":
            c "I slip out before the singing."
            jump bar_end
    c "The song goes on past midnight."

label bar_end:
    if stayed:
        c "My voice is gone."
    c "The night air is cold."
    $ bar_done = True
    jump town

label mill:
    c "The miller shows me the stones."
    $ mill_done = True
    jump town

label gate:
    c "I leave by the north gate."
    return

screen town():
    vbox:
        if not bar_done:
            textbutton "Bar" action Jump("bar")
        if not mill_done and day >= 2:
            textbutton "Mill" action Jump("mill")
        if bar_done and mill_done:
            textbutton "Gate" action Jump("gate")
        textbutton "Sleep" action Jump("sleep")
"""

# The two shifts with a menu between them that asks again until the
# reader picks the allowed choice (a choice jumping back to the menu's own
# label).
ASK_AGAIN = SHIFTS.replace("""\
    c "At home I count the tips."
""", """\
    c "At home I count the tips."
label ask:
    menu:
        "Sleep early":
            $ late = False
        "Stay up" if late:
            jump ask
""").replace("""\
default table2 = False
""", """\
default table2 = False
default late = False
""")

# The town's bar scene asking again: a choice jumping back to the label
# above its menu, where the scene's other way falls through to its end.
ASK_BAR = SHORTCUT.replace("""\
label bar:
    c "The bar is loud tonight."
    menu:
        "Stay for a song":""", """\
label bar:
    c "The bar is loud tonight."
label bar_ask:
    c "What now?"
    menu:
        "Look around again":
            jump bar_ask
        "Stay for a song":""")

# A map whose label sets a flag once every place is done, in an `if`
# chain that only sets values; the flag is cleared in a later chapter.
MAP_FLAG = """\
define c = Character("Cass")
default pier = True
default pier_done = False
default hill = True
default hill_done = False
default finale = False
default finale_done = False

label start:
    c "Summer at the coast."
    jump map_return

label map_return:
    if pier_done and hill_done and not finale_done:
        $ finale = True
    call screen map

label go_pier:
    c "Gulls over the pier."
    $ pier = False
    $ pier_done = True
    jump map_return

label go_hill:
    c "Wind on the hill."
    $ hill = False
    $ hill_done = True
    jump map_return

label go_finale:
    c "The bonfire on the beach."
    jump chapter_two

label chapter_two:
    $ finale = False
    $ finale_done = True
    c "Autumn comes."
    return

screen map():
    vbox:
        if pier:
            textbutton "Pier" action Jump("go_pier")
        if hill:
            textbutton "Hill" action Jump("go_hill")
        if finale:
            textbutton "Beach" action Jump("go_finale")
"""


def _hub(ledger: dict, label: str) -> dict:
    return next(r for r in ledger["hubs"] if r["hub"] == label)


def test_a_second_room_reads_what_the_first_left(tmp_path: Path) -> None:
    # Before: the first room's way out was read into a copy of the story
    # after it (the second room tests its flags), which read on into the
    # second room's screen and kept the first.
    manifest, ledger = synthetic(tmp_path, SHIFTS)
    first = _hub(ledger, "floor_one")
    assert "kept" not in first, first.get("kept")
    story = texts(manifest)
    assert story.index("Table one gets its tea.") \
        < story.index("The first shift is over.") \
        < story.index("The second shift.")
    # The second room's test of the first's flag is read as the first
    # room left it: the line plays.
    assert "Table one remembers me." in story


def test_a_menu_cutting_a_scene_short_is_a_decision(tmp_path: Path
                                                    ) -> None:
    # Before: kept (the menu at ... goes on inside the world two ways: a
    # loop the reader drives).
    manifest, ledger = synthetic(tmp_path, SHORTCUT)
    town = _hub(ledger, "town")
    assert town.get("layout") == "days", town.get("kept")
    menus = [b for b in manifest["branches"]
             if b["id"].startswith("menu-")]
    assert len(menus) == 1
    (menu,) = menus
    assert [r["label"] for r in menu["routes"]] == ["Stay for a song",
                                                     "Leave early"]
    story = texts(manifest)
    # The scene's last part once, after both choices.
    assert story.count("The night air is cold.") == 1
    assert story.index("The song goes on past midnight.") \
        < story.index("The night air is cold.")
    assert story.index("The miller shows me the stones.") \
        < story.index("I leave by the north gate.")


def test_a_flag_set_in_code_opens_the_finale(tmp_path: Path) -> None:
    # Before: the map's `if` chain (code with no fork) was not run, the
    # beach never opened and the run stuck with no way out, kept.
    manifest, ledger = synthetic(tmp_path, MAP_FLAG)
    record = _hub(ledger, "map_return")
    assert "kept" not in record, record.get("kept")
    story = texts(manifest)
    assert story.index("Gulls over the pier.") \
        < story.index("The bonfire on the beach.")
    assert story.index("Wind on the hill.") \
        < story.index("The bonfire on the beach.") \
        < story.index("Autumn comes.")


def test_a_menu_asking_again_ends(tmp_path: Path) -> None:
    # Before: RecursionError (the room's way out read the menu's way on
    # again and again).
    manifest, ledger = synthetic(tmp_path, ASK_AGAIN)
    assert all("kept" not in r for r in ledger["hubs"]), ledger["hubs"]
    story = texts(manifest)
    assert story.index("At home I count the tips.") \
        < story.index("The second shift.") < story.index("The day ends.")


def test_a_menu_asking_again_in_a_scene_stays_a_loop(tmp_path: Path
                                                     ) -> None:
    # Before the guard in _skip_ahead: RecursionError (each way of the
    # menu read the menu again). A loop the reader drives keeps the world.
    _manifest, ledger = synthetic(tmp_path, ASK_BAR)
    town = _hub(ledger, "town")
    assert "loop the reader drives" in town.get("kept", ""), town
