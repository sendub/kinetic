"""Computed jumps and calls whose names the scripts give in order
(docs/plan.md Phase 68 item 16d; kinetic_extract.computed_names,
flow.other_starts; docs/extracting.md, "Computed targets" and "Other
starts").

A story kept as a list of days, each entry naming its label, was read
only where the walk came to the loop that calls them, in file order; a
main menu's button that starts the story at that loop (`Start("days")`)
was not followed, so none of it was read. A jump to the next chapter by
a format string (`"part_{}".format(n)`) was not followed at all: no
string of the game holds the names it makes. Now the days are read in
the list's order, from the button that starts them, and the chapters in
the order the script counts them.

Each case converts a synthetic project and reads the manifest and the
build ledger; the walks to the end are test_computed_names_walks.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract.computed_names import ComputedNames, expression
from kinetic_extract.parser import parse_file
from test_hubs import branch, synthetic, texts

# A main menu offering the map or the story told day by day. The days'
# labels are written out of order, one of them (`market_day`) with a
# choice the last day asks about.
DAY_LIST = """\
define m = Character("Mara")
default free_play = True
default bought = False

init python:
    days = [
        {"label": "arrival_day", "mood": "calm"},
        {"label": "market_day", "mood": "busy"},
        {"label": "festival_day", "mood": "loud"},
    ]

screen how_to_play():
    textbutton "Explore" action Start()
    textbutton "Story" action [SetVariable("free_play", False), Start(label="run_day")]
    textbutton "Skip to the market" action Start("market_day")

label start:
    scene black
    m "The road ends at the harbour."
    return

label run_day(day=1):
    if day <= len(days):
        $ scene_name = days[day - 1]["label"]
        $ renpy.call(scene_name)
        $ renpy.call("run_day", day=day + 1)
    else:
        jump last_night
    return

label festival_day:
    m "Drums sound in every street."
    if bought:
        m "The lamp from the market lights the way."
    else:
        m "We walk in the dark."
    m "Everyone sings."
    return

label market_day:
    m "The market opens at dawn."
    menu:
        "Buy the lamp":
            $ bought = True
            m "It glows blue."
        "Keep the coins":
            $ bought = False
            m "Coins are heavy enough."
    return

label arrival_day:
    m "A room over the bakery is free."
    return

label last_night:
    m "The boat leaves at midnight."
    m "The end."
    return
"""

# Chapters each ending at one label that jumps to the next by its
# number; written out of order, the last (`part_4`) named by no line
# that sets the counter. An old draft (`part_9`) is one no count
# reaches.
CHAPTERS = """\
define r = Character("Rook")
default part = 0

label start:
    scene black
    $ part = 1
    r "The letter came on a Monday."
    jump part_over

label part_9:
    r "This draft was never finished."
    return

label part_3:
    $ part = 3
    r "The third key turns."
    jump part_over

label part_2:
    $ part = 2
    r "The second door is painted red."
    jump part_over

label part_4:
    r "The fourth room is empty."
    jump part_over

label part_over:
    r "So ends a part."
    $ part += 1
    if renpy.has_label("part_{}".format(part)):
        $ renpy.jump("part_{}".format(part))
    r "Thank you for reading."
    r "The end."
    return
"""


def walk(ledger: dict) -> dict:
    return ledger["walk"]


def unreached(ledger: dict) -> list[str]:
    return [u["label"] for u in walk(ledger)["labelsUnreached"]]


def names(script: str, statement: str, scope: str | None = "here"
          ) -> list[str]:
    parsed = parse_file(script, "script.rpy")
    labels = {e.name for e in parsed.events if e.kind == "label"}
    return ComputedNames([parsed], labels).of(statement, scope)


def test_a_day_list_is_read_in_its_own_order(tmp_path: Path) -> None:
    manifest, ledger = synthetic(tmp_path, DAY_LIST)
    shown = texts(manifest)
    assert shown == [
        "The road ends at the harbour.",
        "A room over the bakery is free.",
        "The market opens at dawn.",
        "It glows blue.",
        "Coins are heavy enough.",
        "Drums sound in every street.",
        "The lamp from the market lights the way.",
        "We walk in the dark.",
        "Everyone sings.",
        "The boat leaves at midnight.",
        "The end.",
    ]
    assert unreached(ledger) == []
    # A label the story comes to anyway is no second start.
    assert walk(ledger)["startWays"] == [
        {"label": "run_day", "source": "game/script.rpy:14"}]
    assert ledger["coverage"]["unreached"] == 0


def test_a_later_day_follows_an_earlier_days_choice(tmp_path: Path) -> None:
    manifest, _ledger = synthetic(tmp_path, DAY_LIST)
    ids = {b["id"]: b for b in manifest["branches"]}
    assert len(ids) == 2
    (asked,) = [b for b in ids.values() if "follows" in b]
    menu = branch(manifest, asked["follows"])
    assert [r["label"] for r in menu["routes"]] \
        == ["Buy the lamp", "Keep the coins"]


def test_chapters_are_read_in_the_order_they_are_counted(tmp_path: Path
                                                         ) -> None:
    manifest, ledger = synthetic(tmp_path, CHAPTERS)
    assert texts(manifest) == [
        "The letter came on a Monday.",
        "So ends a part.",
        "The second door is painted red.",
        "The third key turns.",
        "The fourth room is empty.",
        "Thank you for reading.",
        "The end.",
    ]
    assert unreached(ledger) == ["part_9"]


def test_a_start_that_tells_nothing_new_is_left_out(tmp_path: Path
                                                    ) -> None:
    script = """\
define m = Character("Mara")

screen extras():
    textbutton "The pier" action Start(label="pier_again")
    textbutton "Replay" action Replay("pier")
    textbutton "Move saves" action Start("move_saves")

label start:
    scene black
    call pier
    m "The end."
    return

label pier:
    m "The pier creaks."
    m "Gulls circle overhead."
    m "A bell rings twice."
    return

label move_saves:
    scene white
    pause
    call pier
    $ renpy.full_restart()
    return

label pier_again:
    m "The pier creaks."
    m "Gulls circle overhead."
    m "A bell rings twice."
    return
"""
    manifest, ledger = synthetic(tmp_path, script)
    assert texts(manifest).count("The pier creaks.") == 1
    assert len(manifest["items"]) == 4
    assert walk(ledger)["startWays"] == []
    assert unreached(ledger) == ["move_saves", "pier_again"]
    assert ledger["coverage"]["droppedBy"] == {"gallery copy": 3}


LABELS = "".join(f"label {n}:\n    return\n" for n in (
    "here", "east", "west", "north", "road_1", "road_2", "road_3",
    "road_7", "way_home", "way_out"))


@pytest.mark.parametrize("code,statement,made", [
    # A list of names, a dict of entries, `.get`, one fixed entry.
    ('define stops = ["west", "east", "nowhere", "north"]\n',
     "jump expression stops[n]", ["west", "east", "north"]),
    ('define stops = {1: {"to": "north"}, 2: {"to": "west"}}\n',
     'call expression stops[n]["to"] from _call_1', ["north", "west"]),
    ('define stops = {"a": {"to": "north"}, "b": {"to": "west"}}\n',
     '$ renpy.call(stops.get(k).get("to"), 3)', ["north", "west"]),
    ('define stops = [("west", 1), ("east", 2)]\n',
     "jump expression stops[n][0]", ["west", "east"]),
    # An entry kept in a variable set in the site's own label.
    ('define stops = [{"to": "east"}, {"to": "west"}]\n'
     "label here:\n    $ stop = stops[n]\n    $ to = stop['to']\n"
     "    $ to = prefix + to\n    return\n",
     "$ renpy.jump(to)", ["east", "west"]),
    # Set in another label: not this site's.
    ('define stops = ["east"]\nlabel west:\n    $ to = stops[n]\n'
     "    return\n", "$ renpy.jump(to)", []),
    # Format strings: values in script order, a counter in counting
    # order, a button's value.
    ('label here:\n    $ d = "out"\n    return\nlabel east:\n'
     '    $ d = "home"\n    return\n',
     'jump expression "way_{}".format(d)', ["way_out", "way_home"]),
    ("default n = 0\nlabel here:\n    $ n = 2\n    $ n += 1\n"
     "    $ n = 1\n    return\n",
     'call expression "road_%d" % n', ["road_1", "road_2", "road_3"]),
    ('screen s():\n    textbutton "7" action SetVariable("n", 7)\n'
     '    textbutton "2" action SetVariable("n", 2)\n',
     'jump expression f"road_{n}"', ["road_7", "road_2"]),
    # Nothing says which: an attribute, a function, two variables.
    ('define n = 1\n', 'jump expression "road_{}".format(who.n)', []),
    ('define n = 1\n', 'jump expression "road_{}".format(pick(n))', []),
    ('define n = 1\ndefine a = "road"\n',
     'jump expression "{}_{}".format(a, n)', []),
])
def test_the_names_a_statement_makes(code: str, statement: str,
                                     made: list[str]) -> None:
    assert names(code + LABELS, statement) == made


@pytest.mark.parametrize("statement,read", [
    ("jump expression a + 'b'", "a + 'b'"),
    ("call expression day pass (1, x=2) from _call_2", "day"),
    ("$ renpy.jump(target)", "target"),
    ("$ renpy.call(label=target)", "target"),
    ("jump expression )", None),
    ("jump there", None),
])
def test_the_expression_of_a_computed_statement(statement: str,
                                                read: str | None) -> None:
    assert expression(statement) == read
