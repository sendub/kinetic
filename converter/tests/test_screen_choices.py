"""A choice made on a screen (docs/plan.md Phase 61 item 8;
docs/extracting.md, "Choices made on a screen").

A `call screen` whose screen's buttons each return a literal, followed
directly by an `if` chain on `_return`, becomes a menu decision: the say
line before it the prompt, each arm a route labelled from the names
file (`{"_return": {"x": "Words"}}`), else by a text button's text, else
by the value as written, an image button's idle picture on its row. A
choice jumping back to the screen's label is a `"return"` route. A
screen of another form stays as before, its reason reported.

Each case is a synthetic project with generated pictures, extracted end
to end and validated as the other extract tests do.
"""

from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import conditions, report, screen_choices, translations
from kinetic_extract.cli import main as cli_main

from test_jump_menus import check_folder, run_kinetic

pytestmark = pytest.mark.browser

COLOURS = {"north": (200, 30, 30), "south": (30, 200, 30),
           "east": (30, 30, 200), "west": (200, 200, 30)}


def project(tmp_path: Path, script: str, tl: dict[str, str] | None = None,
            files: dict[str, tuple[int, int, int]] | None = None) -> Path:
    """A project of ``script``, a background and button pictures
    (``files``: path under game/ -> colour; default one per way, named
    `images/way_<name>_idle.png`), with ``tl`` files (language folder
    -> its script)."""
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 36), (40, 60, 80)).save(game / "images" / "bg.png")
    if files is None:
        files = {f"images/way_{name}_idle.png": colour
                 for name, colour in COLOURS.items()}
    for rel, colour in files.items():
        path = game / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (24, 12), colour).save(path)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    for folder, text in (tl or {}).items():
        (game / "tl" / folder).mkdir(parents=True, exist_ok=True)
        (game / "tl" / folder / "script.rpy").write_text(text,
                                                         encoding="utf-8")
    return game.parent


def extract(tmp_path: Path, proj: Path, *args: str
            ) -> tuple[Path, dict, dict, str]:
    out = tmp_path / "out"
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main([str(proj), str(out), *args]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger, buf.getvalue()


def validate(out: Path, strict: bool = True) -> None:
    proc = run_kinetic("validate", str(out), *(["--strict"] if strict
                                               else []))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.stdout == ""
    if strict:
        assert proc.stderr == ""


def texts(manifest: dict) -> list[str | None]:
    return [i.get("text") for i in manifest["items"]]


def routes_of(manifest: dict) -> list[tuple[str, str, str | None]]:
    """Each route of the one decision: (label, first text, result)."""
    text_of = {i["id"]: i.get("text") for i in manifest["items"]}
    (branch,) = manifest["branches"]
    return [(r["label"], text_of[r["start"]], r.get("result"))
            for r in branch["routes"]]


def reasons(ledger: dict) -> list[str]:
    return [r["reason"] for r in ledger["report"]]


def ship_source(ledger: dict, shipped: str) -> str:
    """The source path a shipped media file was made from."""
    entry = ledger["media"][shipped]
    source = entry["source"]
    return source.get("path") or f"{source['archive']}!{source['member']}"


def lang(out: Path, tag: str) -> dict:
    return json.loads((out / "lang" / f"{tag}.json").read_text("utf-8"))


def dialogue_blocks(script: str, tag: str, words: dict[str, str]) -> str:
    """Ren'Py dialogue blocks translating each say statement of
    ``script`` whose text is a key of ``words``, identifiers the
    converter's own (translations.source_groups)."""
    out = ""
    for group in translations.source_groups([("game/script.rpy", script)]):
        code = group.codes[-1]
        if group.say_line is None:
            continue
        start = code.index('"')
        said = json.loads(code[start:])
        if said in words:
            out += (f"translate {tag} {group.identifier}:\n"
                    f"    {code[:start]}"
                    f"{json.dumps(words[said], ensure_ascii=False)}\n\n")
    return out


# --- image buttons: pictures, labels, a return route -------------------------

IMAGE_SCREEN = '''\
screen pick_way():
    add "bg.png"
    imagebutton auto "way_north_%s.png" action Return("north") xpos 10
    imagebutton:
        idle "way_south_idle.png"
        hover "way_south_idle.png"
        insensitive "way_east_idle.png"
        action Return("south")

label start:
    scene bg
    "A lead line."
label crossroads:
    "Which way now?"
    call screen pick_way
    if _return == "north":
        "You walk north and come back."
        jump crossroads
    elif _return == "south":
        "You walk south."
    "The road goes on."
'''


def test_image_buttons_become_a_decision_with_pictures(tmp_path: Path
                                                       ) -> None:
    proj = project(tmp_path, IMAGE_SCREEN)
    out, manifest, ledger, printed = extract(tmp_path, proj)
    (branch,) = manifest["branches"]
    assert branch["prompt"] == "Which way now?"
    assert texts(manifest)[branch_index(manifest, branch["after"])] \
        == "Which way now?"
    assert routes_of(manifest) == [
        ("north", "You walk north and come back.", "return"),
        ("south", "You walk south.", "continue")]
    north, south = branch["routes"]
    # The idle pictures (auto resolved to idle; hover and insensitive
    # ignored), shipped as any picture; the screen's background is not.
    assert ship_source(ledger, north["picture"]) \
        == "game/images/way_north_idle.png"
    assert ship_source(ledger, south["picture"]) \
        == "game/images/way_south_idle.png"
    assert (out / north["picture"]).is_file()
    assert not any(i.get("file") == north["picture"]
                   for i in manifest["items"])
    assert "branches: 1 detected" in printed
    assert not any("call screen" in r for r in reasons(ledger))
    (note,) = [n for n in ledger["branchDetection"]
               if n["result"] == "detected"]
    assert "a choice made on screen pick_way" in note["note"]
    (made,) = ledger["screenChoices"]
    assert made["screen"] == "pick_way"
    assert made["prompt"] == "game/script.rpy:14"
    assert [(r["values"], r["labelFrom"]) for r in made["routes"]] == [
        (["north"], "value"), (["south"], "value")]
    check_folder(tmp_path, out, manifest)


def branch_index(manifest: dict, item_id: str) -> int:
    return next(k for k, i in enumerate(manifest["items"])
                if i["id"] == item_id)


def test_the_report_lists_a_screen_choice(tmp_path: Path) -> None:
    proj = project(tmp_path, IMAGE_SCREEN)
    out, manifest, _ledger, _printed = extract(tmp_path, proj)
    data = report.build_report(out)
    (made,) = data["screenChoices"]
    assert made["decision"] == manifest["branches"][0]["id"]
    assert made["source"] == "game/script.rpy:15"
    assert [r["values"] for r in made["routes"]] == [["north"], ["south"]]
    proc = run_kinetic("report", str(out))
    assert proc.returncode == 0, proc.stderr
    assert "Choices made on a screen: 1" in proc.stdout
    assert ('"north" -> "north" (value), picture '
            + manifest["branches"][0]["routes"][0]["picture"]) in proc.stdout


# --- named values ------------------------------------------------------------

def names_file(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "names.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_values_named_for_every_language_and_per_language(tmp_path: Path
                                                          ) -> None:
    script = IMAGE_SCREEN
    german = {"A lead line.": "Eine Zeile.", "Which way now?": "Wohin?",
              "You walk north and come back.": "Nach Norden und zurück.",
              "You walk south.": "Nach Süden.",
              "The road goes on.": "Die Straße geht weiter."}
    tl = dialogue_blocks(script, "german", german) + (
        'translate german strings:\n    old "proj"\n    new "Projekt"\n')
    proj = project(tmp_path, script, {"german": tl})
    names = names_file(tmp_path, {"_return": {
        "north": "Take the north road",
        "south": {"en": "Take the south road", "de": "Die Südstraße"}}})
    out, manifest, ledger, _printed = extract(
        tmp_path, proj, "--language-map", "german=de",
        "--condition-names", str(names))
    assert [label for label, _t, _r in routes_of(manifest)] == [
        "Take the north road", "Take the south road"]
    de = lang(out, "de")
    branch = manifest["branches"][0]
    entry = de["decisions"][branch["id"]]
    assert entry["prompt"]["text"] == "Wohin?"
    assert [entry["routes"][r["id"]]["text"] for r in branch["routes"]] \
        == ["Take the north road", "Die Südstraße"]
    assert [r["labelFrom"] for r in ledger["screenChoices"][0]["routes"]] \
        == ["names", "names"]
    validate(out)
    check_folder(tmp_path, out, manifest)
    proc = run_kinetic("check", str(tmp_path / "play"), "--steps", "all",
                       "--no-media-check", "--lang", "de")
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_a_value_no_screen_returns_is_warned(tmp_path: Path) -> None:
    proj = project(tmp_path, IMAGE_SCREEN)
    names = names_file(tmp_path, {"_return": {"up": "Up"}})
    proc = run_kinetic("extract", str(proj), str(tmp_path / "out"),
                       "--condition-names", str(names))
    assert proc.returncode == 0, proc.stderr
    assert "no screen choice returns 'up'" in proc.stderr
    assert "no if chain the converter read tests '_return'" \
        not in proc.stderr


@pytest.mark.parametrize("data, error", [
    ({"_return": {"x": ""}}, "'_return' value 'x' must be named"),
    ({"_return": {"x": {"en": 3}}}, "'_return' value 'x' must be named"),
    ({"_return": {}}, "'_return' must name the variable"),
])
def test_a_bad_value_name_stops_the_run(tmp_path: Path, data: dict,
                                        error: str) -> None:
    with pytest.raises(ValueError, match=error):
        conditions.names_option(str(names_file(tmp_path, data)))


def test_value_names_leave_a_variable_name_alone() -> None:
    names = {"_return": {"en": "Up"}, "love": {"de": "Liebe"}}
    assert conditions.name_for(names, "_return", "en", "en") == "_return"
    assert conditions.name_for(names, "love", "de", "en") == "Liebe"


# --- text buttons and button blocks ------------------------------------------

TEXT_SCREEN = '''\
screen ask():
    vbox:
        textbutton "Stay a while" action Return(1)
        textbutton _("Leave now") action Return(2)
        button:
            action Return(3)
            hbox:
                text "Wait"
                add "way_east_idle.png"

label start:
    scene bg
    "Will you stay?"
    call screen ask()
    if _return == 1:
        "You stay."
    elif _return == 2:
        "You leave."
    else:
        "You wait."
    "Night falls."
'''


def test_text_buttons_label_their_routes(tmp_path: Path) -> None:
    german = {"Will you stay?": "Bleibst du?", "You stay.": "Du bleibst.",
              "You leave.": "Du gehst.", "You wait.": "Du wartest.",
              "Night falls.": "Es wird Nacht."}
    tl = dialogue_blocks(TEXT_SCREEN, "german", german) + (
        'translate german strings:\n    old "proj"\n    new "Projekt"\n'
        '    old "Stay a while"\n    new "Bleib eine Weile"\n'
        '    old "Leave now"\n    new "Geh jetzt"\n'
        '    old "Wait"\n    new "Warte"\n')
    proj = project(tmp_path, TEXT_SCREEN, {"german": tl})
    out, manifest, ledger, _printed = extract(tmp_path, proj,
                                              "--language-map", "german=de")
    assert routes_of(manifest) == [
        ("Stay a while", "You stay.", "continue"),
        ("Leave now", "You leave.", "continue"),
        ("Wait", "You wait.", "continue")]
    branch = manifest["branches"][0]
    # A text button has no picture; a button's `add` inside it is its.
    assert ["picture" in r for r in branch["routes"]] == [False, False, True]
    entry = lang(out, "de")["decisions"][branch["id"]]
    assert [entry["routes"][r["id"]]["text"] for r in branch["routes"]] \
        == ["Bleib eine Weile", "Geh jetzt", "Warte"]
    assert [r["labelFrom"] for r in ledger["screenChoices"][0]["routes"]] \
        == ["text", "text", "text"]
    validate(out)


# --- an imagemap's hotspots --------------------------------------------------

def test_hotspots_of_an_imagemap(tmp_path: Path) -> None:
    script = '''\
screen map_pick:
    imagemap:
        ground "bg.png"
        hover "bg.png"
        hotspot (0, 0, 32, 36) action Return("left")
        hotspot (32, 0, 32, 36) action Return("right")

label start:
    scene bg
    "Pick a side."
    call screen map_pick
    if _return == "left":
        "Left it is."
    else:
        "Right it is."
    "Done."
'''
    proj = project(tmp_path, script)
    names = names_file(tmp_path, {"_return": {"left": "The left side"}})
    out, manifest, ledger, _printed = extract(
        tmp_path, proj, "--condition-names", str(names))
    assert routes_of(manifest) == [
        ("The left side", "Left it is.", "continue"),
        ("right", "Right it is.", "continue")]
    assert not any("picture" in r for r in manifest["branches"][0]["routes"])
    validate(out)


# --- an else arm taken by several values; a missing else ---------------------

def test_values_sharing_an_arm_are_one_route(tmp_path: Path) -> None:
    script = '''\
screen four():
    imagebutton idle "way_north_idle.png" action Return("north")
    imagebutton idle "way_south_idle.png" action Return("south")
    imagebutton idle "way_east_idle.png" action Return("east")
    imagebutton idle "way_west_idle.png" action Return("west")

label start:
    scene bg
    "Four roads."
    call screen four
    if _return == "north":
        "North."
    elif _return in ("south", "east"):
        "South or east."
    elif _return == "up":
        "Never read."
    "Onward."
'''
    proj = project(tmp_path, script)
    out, manifest, ledger, _printed = extract(tmp_path, proj)
    assert routes_of(manifest) == [
        ("north", "North.", "continue"),
        ("south or east", "South or east.", "continue"),
        # West takes no arm: a route of its label alone.
        ("west", "west", "continue")]
    north, shared, west = manifest["branches"][0]["routes"]
    assert "picture" in north and "picture" not in shared
    assert ship_source(ledger, west["picture"]) \
        == "game/images/way_west_idle.png"
    assert "Never read." not in texts(manifest)
    assert any(r.startswith("if arm never taken: no button of screen four")
               for r in reasons(ledger))
    (made,) = ledger["screenChoices"]
    assert [r["values"] for r in made["routes"]] == [
        ["north"], ["south", "east"], ["west"]]
    assert made["routes"][2]["arm"] is None
    validate(out)


# --- a tl/ replacement of a button picture -----------------------------------

def test_a_tl_replacement_of_a_button_picture_ships(tmp_path: Path) -> None:
    files = {f"images/way_{name}_idle.png": colour
             for name, colour in COLOURS.items()}
    files["tl/german/images/way_north_idle.png"] = (250, 250, 250)
    tl = dialogue_blocks(IMAGE_SCREEN, "german",
                         {"A lead line.": "Eine Zeile."})
    proj = project(tmp_path, IMAGE_SCREEN, {"german": tl}, files)
    out, manifest, ledger, _printed = extract(tmp_path, proj,
                                              "--language-map", "german=de")
    north = manifest["branches"][0]["routes"][0]
    replaced = lang(out, "de")["files"]
    assert list(replaced) == [north["picture"]]
    assert replaced[north["picture"]].startswith("lang/de/media/")
    assert ship_source(ledger, replaced[north["picture"]]) \
        == "game/tl/german/images/way_north_idle.png"
    validate(out, strict=False)


# --- screens that stay as before ---------------------------------------------

def stays(tmp_path: Path, screen: str, why: str,
          after: str | None = None) -> dict:
    """A project of ``screen`` called before a `_return` chain (or
    ``after`` in its place): no screen choice; the reason reported."""
    chain = after if after is not None else (
        '    if _return == "a":\n        "Took a."\n'
        '    else:\n        "Took b."\n')
    script = (screen + "\nlabel start:\n    scene bg\n    \"Pick.\"\n"
              "    call screen pick\n" + chain + '    "End."\n')
    proj = project(tmp_path, script)
    out, manifest, ledger, _printed = extract(tmp_path, proj)
    assert not any(b["id"].startswith("screen-")
                   for b in manifest.get("branches", []))
    assert "screenChoices" not in ledger
    found = [r for r in reasons(ledger)
             if r.startswith("screen choice not converted")]
    assert found == [f"screen choice not converted ({why}): the screen and "
                     "the if chain after it stay as before"], reasons(ledger)
    assert ("call screen: a screen, not converted; the walk goes on after "
            "it") in reasons(ledger)
    validate(out, strict=False)
    return manifest


BUTTONS = ('    textbutton "A" action Return("a")\n'
           '    textbutton "B" action Return("b")\n')


@pytest.mark.parametrize("screen, why", [
    ("screen pick():\n    textbutton \"A\" action Return(pick_a)\n"
     "    textbutton \"B\" action Return(\"b\")\n",
     "screen pick: button at game/script.rpy:2: Return(pick_a) returns a "
     "computed value, not a literal"),
    ("screen pick():\n    textbutton \"A\" action Jump(\"there\")\n"
     "    textbutton \"B\" action Return(\"b\")\n",
     "screen pick: button at game/script.rpy:2: an action other than "
     "Return (Jump)"),
    ("screen pick():\n    textbutton \"A\" action [Play(\"sound\", "
     "\"x.ogg\"), Return(\"a\")]\n    textbutton \"B\" action "
     "Return(\"b\")\n",
     "screen pick: button at game/script.rpy:2: a list of actions "
     "([Play(\"sound\", \"x.ogg\"), Return(\"a\")]), not one Return"),
    ("screen pick():\n    textbutton \"A\" action Return()\n" + BUTTONS,
     "screen pick: button at game/script.rpy:2: Return() returns no "
     "value"),
    ("screen pick():\n    if seen:\n        textbutton \"A\" action "
     "Return(\"a\")\n    textbutton \"B\" action Return(\"b\")\n",
     "screen pick: button at game/script.rpy:3 is inside an `if` or "
     "`showif` block: offered only sometimes"),
    ("screen pick():\n    showif seen:\n        textbutton \"A\" action "
     "Return(\"a\")\n    textbutton \"B\" action Return(\"b\")\n",
     "screen pick: button at game/script.rpy:3 is inside an `if` or "
     "`showif` block: offered only sometimes"),
    ("screen pick():\n    textbutton \"A\" action Return(\"a\") "
     "sensitive seen\n    textbutton \"B\" action Return(\"b\")\n",
     "screen pick: button at game/script.rpy:2 has `sensitive`: offered "
     "only sometimes"),
    ("screen pick():\n    for v in ways:\n        textbutton v action "
     "Return(v)\n",
     "screen pick: button at game/script.rpy:3 is made in a `for` loop"),
    ("screen pick():\n    use ways\n" + BUTTONS,
     "screen pick: it uses screen ways at game/script.rpy:2, whose buttons "
     "the converter does not read"),
    ("screen pick():\n    timer 3.0 action Return(\"a\")\n" + BUTTONS,
     "screen pick: a timer at game/script.rpy:2 returns a value: not a "
     "button the reader picks"),
    ("screen pick():\n    key \"K_ESCAPE\" action Return(\"c\")\n" + BUTTONS,
     "screen pick: key at game/script.rpy:2 returns 'c', which no button "
     "returns"),
    ("screen pick():\n    textbutton \"A\" action Return(\"a\")\n",
     "screen pick: fewer than two buttons return a literal"),
    ("init python:\n    renpy.define_screen(\"pick\", None)\n",
     "screen pick is not defined by a `screen` statement the converter "
     "reads (one defined in Python, say)"),
])
def test_a_screen_of_another_form_stays_as_before(
        tmp_path: Path, screen: str, why: str) -> None:
    manifest = stays(tmp_path, screen, why)
    # The chain on `_return` is read as before: a words decision.
    (branch,) = manifest["branches"]
    assert branch["id"].startswith("if-")
    assert branch["routes"][0]["label"] == "_return is a"


def test_a_chain_not_directly_after_the_screen(tmp_path: Path) -> None:
    after = ('    "A line between."\n'
             '    if _return == "a":\n        "Took a."\n'
             '    else:\n        "Took b."\n')
    stays(tmp_path, "screen pick():\n" + BUTTONS,
          "no if chain on _return directly after it", after)


def test_a_chain_testing_more_than_return(tmp_path: Path) -> None:
    after = ('    if _return == "a":\n        "Took a."\n'
             '    elif seen:\n        "Seen."\n'
             '    else:\n        "Took b."\n')
    stays(tmp_path, "default seen = False\nscreen pick():\n" + BUTTONS,
          "the if chain after it tests more than _return against literals "
          "(elif seen:)", after)


def test_a_key_returning_a_button_value_is_passed_over() -> None:
    block = [(2, 'key "K_a" action Return("a")', 4),
             (3, 'textbutton "A" action Return("a")', 4),
             (4, 'textbutton "B" action Return("b")', 4),
             (5, 'textbutton "Help" xpos 3', 4)]
    name, screen = screen_choices.read_screen("screen pick():", block,
                                              "game/s.rpy", 1)
    assert name == "pick"
    assert [(b.value, b.text) for b in screen.buttons] == [("a", "A"),
                                                           ("b", "B")]


def test_an_older_image_button_names_its_picture_first() -> None:
    block = [(2, 'imagebutton "x_idle.png" "x_hover.png" action '
                 'Return("x")', 4),
             (3, 'imagebutton "y_idle.png" "y_hover.png" action '
                 'Return("y")', 4)]
    _name, screen = screen_choices.read_screen("screen pick:", block,
                                               "game/s.rpy", 1)
    assert [b.picture for b in screen.buttons] == ["x_idle.png",
                                                   "y_idle.png"]


# --- fields copied from `_return` (item 9) -----------------------------------

def kept(ledger: dict) -> dict[str, tuple[int, str]]:
    """The ledger's kept expressions: count and why."""
    return {e["expression"]: (e["count"], e["why"])
            for e in ledger["interpolations"]["byVariable"]}


COLOUR_SCREEN = '''\
screen paint():
    textbutton "Red" action Return("red")
    textbutton "Blue" action Return("blue")
'''


def test_a_copy_of_return_takes_each_routes_value(tmp_path: Path) -> None:
    """`$ x = _return` directly after the screen, before the chain: each
    route shows its own button's value; after the join the two differ,
    so the field stays, reported."""
    script = COLOUR_SCREEN + '''
label start:
    scene bg
    "Pick a colour."
    call screen paint
    $ shade = _return
    if _return == "red":
        "Warm [shade]."
    elif _return == "blue":
        "Cool [shade]."
    "Painted [shade]."
'''
    out, manifest, ledger, _printed = extract(tmp_path,
                                              project(tmp_path, script))
    (branch,) = manifest["branches"]
    assert branch["id"].startswith("screen-")
    assert routes_of(manifest) == [("Red", "Warm red.", "continue"),
                                   ("Blue", "Cool blue.", "continue")]
    assert texts(manifest)[-1] == "Painted [shade]."
    assert kept(ledger) == {
        "shade": (1, "differs on the ways the story reaches this point")}
    assert not any(r.startswith("screen choice not converted")
                   for r in reasons(ledger))
    validate(out)


def test_a_copy_inside_a_route_and_return_itself(tmp_path: Path) -> None:
    """A copy made inside an arm, and `[_return]` read directly: each is
    the value that route's button returned."""
    script = COLOUR_SCREEN + '''
label start:
    scene bg
    "Pick a colour."
    call screen paint
    if _return == "red":
        $ shade = _return
        "Warm [shade], [_return!u]."
    else:
        "Cool [_return]."
    "Painted [_return]."
'''
    out, manifest, ledger, _printed = extract(tmp_path,
                                              project(tmp_path, script))
    assert routes_of(manifest) == [("Red", "Warm red, RED.", "continue"),
                                   ("Blue", "Cool blue.", "continue")]
    assert texts(manifest)[-1] == "Painted [_return]."
    assert kept(ledger) == {
        "_return": (1, "differs on the ways the story reaches this point")}
    validate(out)


def test_routes_that_agree_fill_the_field_after_the_join(tmp_path: Path
                                                         ) -> None:
    """The red route goes back to the screen: only the blue route
    reaches the join, so the copy is known there."""
    script = COLOUR_SCREEN + '''
label start:
    scene bg
label easel:
    "Pick a colour."
    call screen paint
    $ shade = _return
    if _return == "red":
        "Too warm. Again."
        jump easel
    "Painted [shade], [_return]."
'''
    out, manifest, ledger, _printed = extract(tmp_path,
                                              project(tmp_path, script))
    assert routes_of(manifest)[0] == ("Red", "Too warm. Again.", "return")
    assert texts(manifest)[-1] == "Painted blue, blue."
    assert "interpolations" not in ledger or not kept(ledger)
    validate(out)


def test_number_and_bool_values_show_as_renpy_shows_them(tmp_path: Path
                                                         ) -> None:
    script = '''\
screen count():
    textbutton "Seven" action Return(7)
    textbutton "Yes" action Return(True)
    textbutton "Half" action Return(0.5)

label start:
    scene bg
    "How many?"
    call screen count
    $ got = _return
    if _return == 7:
        "Seven: [got]."
    elif _return is True:
        "Yes: [got]."
    else:
        "Half: [got], [got + 1]."
'''
    out, manifest, _ledger, _printed = extract(tmp_path,
                                               project(tmp_path, script))
    assert [t for _l, t, _r in routes_of(manifest)] == [
        "Seven: 7.", "Yes: True.", "Half: 0.5, 1.5."]
    validate(out)


def test_return_after_a_called_label_is_unknown_again(tmp_path: Path
                                                      ) -> None:
    """A label called inside a route returns: `_return` is what it
    returned from there, which the converter does not know."""
    script = COLOUR_SCREEN + '''
label start:
    scene bg
    "Pick a colour."
    call screen paint
    if _return == "red":
        "Warm [_return]."
        call mix
        "Mixed [_return]."
    else:
        "Cool [_return]."
    "Done."
    return

label mix:
    "Stirring."
    return
'''
    _out, manifest, ledger, _printed = extract(tmp_path,
                                               project(tmp_path, script))
    assert "Warm red." in texts(manifest)
    assert "Mixed [_return]." in texts(manifest)
    assert kept(ledger)["_return"][1] == (
        "is the value a call or `call screen` returned, which the "
        "converter does not know here")


def test_a_copy_after_a_screen_not_converted_stays(tmp_path: Path) -> None:
    """A screen that stays as before (a Jump action): the copy's value is
    not known, as before item 9."""
    script = '''\
screen paint():
    textbutton "Red" action Return("red")
    textbutton "Away" action Jump("elsewhere")

label start:
    scene bg
    "Pick a colour."
    call screen paint
    $ shade = _return
    "Painted [shade] ([_return])."
    return

label elsewhere:
    "Gone."
    return
'''
    _out, manifest, ledger, _printed = extract(tmp_path,
                                               project(tmp_path, script))
    assert "Painted [shade] ([_return])." in texts(manifest)
    why = ("is the value a call or `call screen` returned, which the "
           "converter does not know here")
    assert kept(ledger) == {"shade": (1, why), "_return": (1, why)}


def test_a_line_setting_return_between_keeps_the_screen(tmp_path: Path
                                                        ) -> None:
    """A `$` line that sets `_return` itself between the screen and the
    chain: the chain no longer tests what the screen returned."""
    after = ('    $ _return = "a"\n'
             '    if _return == "a":\n        "Took a."\n'
             '    else:\n        "Took b."\n')
    stays(tmp_path, "screen pick():\n" + BUTTONS,
          "no if chain on _return directly after it", after)
