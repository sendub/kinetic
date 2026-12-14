"""A bare `hide` before a `jump` at a route's end (docs/plan.md Phase 67
item 3; docs/extracting.md, "Sprites and layered images", item 13d's
rule at a route's end).

A route's last line, then `hide x` and `jump join`: nothing waits
between the `hide` and the join's first statement, so Ren'Py never stops
on the screen the `hide` leaves. What the join does before its first
wait decides what becomes of it, as in a route:

- the join shows a picture of its own covering the screen (a `scene`,
  or a `show` of a full-screen picture, past a `hide` of another way
  in's picture): no item, as flush_covered drops one in a route;
- the join opens on a statement with a `with` clause: its `with None`
  takes that screen as the transition's first frame, an item moving on
  at once (`moveOn: 0`), or after its own transition where a `with`
  showed it (Phase 66 item 2);
- the join opens on a line alone: Ren'Py says the line over that
  screen, so the item moves on at once to the join's line, drawn over
  it.

Where the ways in disagree (the join's first line repeats a picture of
its own), the route keeps its stop, as before.
"""

from __future__ import annotations

from pathlib import Path

from test_with_clause_starts import DISSOLVE, OPENING, convert, outline


def branch(manifest: dict, k: int = 0) -> dict:
    return manifest["branches"][k]


def route_ends(manifest: dict, k: int = 0) -> list[str]:
    return [route["end"] for route in branch(manifest, k)["routes"]]


def test_a_join_opening_on_a_hide_then_a_covering_show(
        tmp_path: Path) -> None:
    """Several routes into one join that hides the last route's picture,
    then shows a full-screen picture before its line: the route that hid
    its own picture leaves no item, its `end` its last line's item."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            show hall\n'
        '            "In the hall."\n'
        '            hide hall\n'
        '            jump join\n'
        '        "Stay":\n'
        '            show porch\n'
        '            "On the porch."\n'
        '            jump join\n'
        'label join:\n'
        '    hide porch\n'
        '    show attic\n'
        '    "In the attic."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", "In the hall.", None),
                                 ("porch-003", "On the porch.", None),
                                 ("attic-004", "In the attic.", None)]
    assert route_ends(manifest) == ["hall-002", "porch-003"]
    assert branch(manifest)["continueAt"] == "attic-004"


def test_a_join_showing_the_tag_another_route_shows_as_its_picture(
        tmp_path: Path) -> None:
    """The other route shows the join's picture as its own full-screen
    picture before its last line, and the join shows it again: on every
    way in it covers the screen, so the route ending on `hide` leaves no
    item."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            show hall\n'
        '            "In the hall."\n'
        '            hide hall\n'
        '            jump join\n'
        '        "Stay":\n'
        '            show attic\n'
        '            "On the stairs."\n'
        '            jump join\n'
        'label join:\n'
        '    show attic\n'
        '    "In the attic."\n'))
    texts = [(item["id"].rsplit("-", 1)[0], item.get("text"),
              item.get("moveOn")) for item in manifest["items"]]
    assert ("bg-yard", None, None) not in texts
    assert route_ends(manifest)[0] == "hall-002"
    assert manifest["items"][-1]["text"] == "In the attic."
    assert manifest["items"][-1]["type"] == "image"


def test_a_shared_scene_also_reached_by_fall_through(tmp_path: Path) -> None:
    """A scene the first route falls through into, and a nested route
    jumps to after `hide`: a shared span opening on a full-screen
    picture, whose decision's join is the enclosing one's. The nested
    route leaves no item for the yard the `hide` shows again."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Leave":\n'
        '            jump leave\n'
        '        "Look":\n'
        '            jump look\n'
        'label leave:\n'
        '    "You leave."\n'
        'label hallway:\n'
        '    show hall\n'
        '    "In the hall."\n'
        '    jump after\n'
        'label look:\n'
        '    show porch\n'
        '    "You look."\n'
        '    menu:\n'
        '        "Go":\n'
        '            "You go."\n'
        '            hide porch\n'
        '            jump hallway\n'
        '        "Stay":\n'
        '            "You stay."\n'
        '            jump after\n'
        'label after:\n'
        '    show cellar\n'
        '    "After."\n'))
    assert all(item.get("text") for item in manifest["items"]), \
        outline(manifest)
    go = next(route for decision in manifest["branches"]
              for route in decision["routes"] if route["label"] == "Go")
    ends = {item["id"]: item for item in manifest["items"]}
    assert ends[go["end"]]["text"] == "You go."


def test_a_join_opening_on_a_sprite_with_a_clause(tmp_path: Path) -> None:
    """`show eve with dissolve` at the join: its `with None` takes the
    yard the route's `hide` left as the dissolve's first frame, an item
    moving on at once; the join's line dissolves Eve in over it."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            show hall\n'
        '            "In the hall."\n'
        '            hide hall\n'
        '            jump join\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            jump join\n'
        'label join:\n'
        '    show eve with dissolve\n'
        '    "Eve comes."\n'))
    assert outline(manifest)[:3] == [("bg-yard-001", "The yard.", None),
                                     ("hall-002", "In the hall.", None),
                                     ("bg-yard-003", None, 0)]
    assert route_ends(manifest)[0] == "bg-yard-003"
    last = manifest["items"][-1]
    assert last["text"] == "Eve comes."
    assert last["transition"] == DISSOLVE
    assert ledger["transitions"]["withNoneStarts"] == 1


def test_a_join_opening_on_a_line_alone(tmp_path: Path) -> None:
    """The join's first statement is a line: Ren'Py says it over the yard
    the route's `hide` left, so that item moves on at once to the line,
    a text item drawn over it."""
    manifest, ledger = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            show hall\n'
        '            "In the hall."\n'
        '            hide hall\n'
        '            jump join\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '            jump join\n'
        'label join:\n'
        '    "Later."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", "In the hall.", None),
                                 ("bg-yard-003", None, 0),
                                 ("bg-yard-004", "Staying.", None),
                                 ("line-005", "Later.", None)]
    assert manifest["items"][4]["type"] == "text"
    assert any("says the line over it" in n
               for n in ledger["items"]["bg-yard-003"]["notes"])


def test_a_routes_own_dissolve_before_a_join_opening_on_a_hide_clause(
        tmp_path: Path) -> None:
    """`hide hall with dissolve` ending the route, the join opening on
    `hide porch with dissolve`, a picture and a line: the yard the
    route's dissolve shows is on screen only for that dissolve, an item
    moving on after it (Phase 66 item 2)."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            show hall\n'
        '            "In the hall."\n'
        '            hide hall with dissolve\n'
        '            jump join\n'
        '        "Stay":\n'
        '            show porch\n'
        '            "On the porch."\n'
        '            jump join\n'
        'label join:\n'
        '    hide porch with dissolve\n'
        '    show attic\n'
        '    "In the attic."\n'))
    assert outline(manifest)[:3] == [("bg-yard-001", "The yard.", None),
                                     ("hall-002", "In the hall.", None),
                                     ("bg-yard-003", None, 0.5)]
    assert manifest["items"][2]["transition"] == DISSOLVE


def test_every_route_ending_on_hide(tmp_path: Path) -> None:
    """Both routes end on a `hide`, the first at the next route's start
    and the last at the menu's end: neither leaves an item, and each
    route's `end` is its line's."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            show hall\n'
        '            "In the hall."\n'
        '            hide hall\n'
        '            jump join\n'
        '        "Stay":\n'
        '            show porch\n'
        '            "On the porch."\n'
        '            hide porch\n'
        '            jump join\n'
        'label join:\n'
        '    hide porch\n'
        '    show attic\n'
        '    "In the attic."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", "In the hall.", None),
                                 ("porch-003", "On the porch.", None),
                                 ("attic-004", "In the attic.", None)]
    assert route_ends(manifest) == ["hall-002", "porch-003"]


def test_a_hide_then_return_from_a_called_label(tmp_path: Path) -> None:
    """A route's last statement calls a label that ends `hide hall`,
    `return`: the statement after the `call`, the join's sprite `show`
    with a clause, takes the yard as its first frame, as after a
    `jump`."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            call hallway\n'
        '        "Stay":\n'
        '            "Staying."\n'
        '    show eve with dissolve\n'
        '    "Eve comes."\n'
        '    return\n'
        'label hallway:\n'
        '    show hall\n'
        '    "In the hall."\n'
        '    hide hall\n'
        '    return\n'))
    assert outline(manifest)[:3] == [("bg-yard-001", "The yard.", None),
                                     ("hall-002", "In the hall.", None),
                                     ("bg-yard-003", None, 0)]
    assert manifest["items"][-1]["transition"] == DISSOLVE


def test_a_hide_then_return_into_a_covering_show(tmp_path: Path) -> None:
    """The same, the join hiding the other route's picture and showing a
    full-screen one: no item."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Go in":\n'
        '            call hallway\n'
        '        "Stay":\n'
        '            show porch\n'
        '            "On the porch."\n'
        '    hide porch\n'
        '    show attic\n'
        '    "In the attic."\n'
        '    return\n'
        'label hallway:\n'
        '    show hall\n'
        '    "In the hall."\n'
        '    hide hall\n'
        '    return\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("hall-002", "In the hall.", None),
                                 ("porch-003", "On the porch.", None),
                                 ("attic-004", "In the attic.", None)]


def test_a_shared_line_after_ways_in_of_different_pictures(
        tmp_path: Path) -> None:
    """A shared scene opening on a line, one way in falling through into
    it over the attic and a nested route jumping to it after `hide hall`:
    the line is a `text` item drawn over each way in's picture, so the
    porch the `hide` shows again moves on at once to it."""
    manifest, _ = convert(tmp_path, OPENING + (
        '    menu:\n'
        '        "Leave":\n'
        '            jump leave\n'
        '        "Look":\n'
        '            jump look\n'
        'label leave:\n'
        '    show attic\n'
        '    "You leave."\n'
        'label hallway:\n'
        '    "Down the hall."\n'
        '    jump after\n'
        'label look:\n'
        '    show porch\n'
        '    "You look."\n'
        '    menu:\n'
        '        "Go":\n'
        '            show hall\n'
        '            "You go."\n'
        '            hide hall\n'
        '            jump hallway\n'
        '        "Stay":\n'
        '            "You stay."\n'
        '            jump after\n'
        'label after:\n'
        '    show cellar\n'
        '    "After."\n'))
    assert outline(manifest) == [("bg-yard-001", "The yard.", None),
                                 ("attic-002", "You leave.", None),
                                 ("porch-003", "You look.", None),
                                 ("hall-004", "You go.", None),
                                 ("porch-005", None, 0),
                                 ("porch-006", "You stay.", None),
                                 ("line-007", "Down the hall.", None),
                                 ("cellar-008", "After.", None)]
    assert manifest["items"][6]["type"] == "text"
