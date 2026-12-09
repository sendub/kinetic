"""Variables shown in text (docs/plan.md Phase 60 item 9q;
docs/extracting.md, "Variables in text").

Ren'Py fills `[name]` in a line, a speaker's name, a menu's caption and
choices and an image's file name with the variable's value as it shows
them. The converter fills a field where it knows the value at that point,
the same on every way the story reaches it: a `define` or `default` never
changed, a value set along the story's flow (`$` lines, `python:` blocks,
`renpy.input` with its default), a Character's name. An unknown field
stays as written, listed in the build ledger and by `kinetic report`;
`--values FILE` gives values for them. Each case is a synthetic project
extracted end to end.
"""

from __future__ import annotations

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import interpolation
from kinetic_extract.cli import main as cli_main

from test_jump_menus import check_folder, ident, run_kinetic, texts
from test_renpy_translations import lang_file

pytestmark = pytest.mark.browser


def extract(tmp_path: Path, script: str, *args: str,
            tl: dict[str, str] | None = None,
            images: dict[str, tuple[int, int, int]] | None = None,
            ) -> tuple[Path, dict, dict, str]:
    """Extract a one-script project; (folder, manifest, ledger, stderr)."""
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 18), (40, 60, 80)).save(game / "images" / "bg.png")
    for name, colour in (images or {}).items():
        Image.new("RGB", (32, 18), colour).save(game / "images" / name)
    (game / "script.rpy").write_text(script, encoding="utf-8")
    for name, text in (tl or {}).items():
        (game / "tl" / name).mkdir(parents=True)
        (game / "tl" / name / "script.rpy").write_text(text,
                                                       encoding="utf-8")
    out = tmp_path / "out"
    err = StringIO()
    with redirect_stdout(StringIO()), redirect_stderr(err):
        assert cli_main([str(game.parent), str(out), *args]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger, err.getvalue()


def lines(manifest: dict) -> list[tuple[str | None, str]]:
    return [(i.get("speaker"), i["text"]) for i in manifest["items"]
            if "text" in i]


def kept(ledger: dict) -> dict[str, tuple[int, str]]:
    """The ledger's kept expressions: count and why."""
    return {e["expression"]: (e["count"], e["why"])
            for e in ledger["interpolations"]["byVariable"]}


START = 'label start:\n    scene bg\n'


# --- Ren'Py's reading of a field --------------------------------------------

@pytest.mark.parametrize(("text", "pieces"), [
    ("Hi [name]!", ["Hi ", ("name", None, None), "!"]),
    ("[[not a field] [x]", ["[not a field] ", ("x", None, None)]),
    ("[p.name!c]", [("p.name", "c", None)]),
    ("[names[0]] [d['a]b']]", [("names[0]", None, None), " ",
                               ("d['a]b']", None, None)]),
    ("[x:.2f] [y:>5!u] [z!=w]", [("x", None, ".2f"), " ",
                                 ("y", "u", ">5"), " ",
                                 ("z!=w", None, None)]),
    ("[f(a, ']')]", [("f(a, ']')", None, None)]),
])
def test_fields_read_as_renpy_reads_them(text: str, pieces: list) -> None:
    got = interpolation.parse(text)
    assert got.error is None
    assert [p if isinstance(p, str) else (p.expr, p.conv, p.fmt)
            for p in got.pieces] == pieces


@pytest.mark.parametrize("text", ["An open [field", "[x!z]"])
def test_a_field_renpy_refuses_keeps_the_text(text: str) -> None:
    got = interpolation.substitute(text, lambda expr: "value")
    assert got.text == text and not got.filled


@pytest.mark.parametrize(("field", "shown"), [
    ("[who]", "ann lee"), ("[who!u]", "ANN LEE"), ("[who!c]", "Ann lee"),
    ("[shout!l]", "loud"), ("[who!r]", "'ann lee'"), ("[n!s]", "3"),
    ("[brace!q]", "{{b}"), ("[pi:.2f]", "3.14"), ("[n:03d]", "003"),
    ("[who:>9]", "  ann lee"), ("[n=]", "n=3"), ("[who!t]", "ann lee"),
    ("[again!i]", "ann lee!"), ("[n + 1]", "4"), ("[who.title()]",
                                                  "Ann Lee"),
    ("[[who]", "[who]"),
])
def test_flags_and_formats_apply_as_renpy_applies_them(
        field: str, shown: str) -> None:
    values = {"who": "ann lee", "shout": "LOUD", "n": 3, "pi": 3.14159,
              "brace": "{b}", "again": "[who]!"}

    def resolve(expr: str):
        if expr in values:
            return values[expr]
        if expr == "n + 1":
            return 4
        if expr == "who.title()":
            return "Ann Lee"
        return interpolation.Unknown("unknown")

    assert interpolation.substitute(field, resolve).text == shown


# --- one value everywhere ----------------------------------------------------

def test_define_and_default_fill_lines_choices_and_prompts(
        tmp_path: Path) -> None:
    script = (
        'define town = "Brookvale"\n'
        'default pet = "Rex"\n'
        'define e = Character("Eileen")\n'
        + START +
        '    e "Welcome to [town], I am [e]."\n'
        '    menu:\n'
        '        "Where is [pet]?"\n'
        '        "Walk [pet]":\n'
        '            "You walk [pet]."\n'
        '        "Stay in [town]":\n'
        '            "You stay."\n'
        '    "A [[bracketed] aside, [[town]."\n'
        '    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [
        ("Eileen", "Welcome to Brookvale, I am Eileen."),
        (None, "You walk Rex."), (None, "You stay."),
        (None, "A [bracketed] aside, [town].")]
    branch = manifest["branches"][0]
    assert branch["prompt"] == "Where is Rex?"
    assert [r["label"] for r in branch["routes"]] == ["Walk Rex",
                                                      "Stay in Brookvale"]
    assert "interpolations" in ledger
    assert ledger["interpolations"]["kept"] == []
    check_folder(tmp_path, out, manifest)


def test_an_unknown_field_stays_and_is_listed(tmp_path: Path) -> None:
    script = (
        'init python:\n'
        '    def roll():\n'
        '        return renpy.random.randint(1, 6)\n'
        + START +
        '    $ luck = roll()\n'
        '    "You rolled [luck], [stranger]."\n'
        '    "Again [luck]."\n'
        '    return\n')
    out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [(None, "You rolled [luck], [stranger]."),
                               (None, "Again [luck].")]
    assert kept(ledger) == {
        "luck": (2, "is set from a call to roll, whose value is set from "
                    "a call to renpy.random.randint"),
        "stranger": (1, "is never set by the script")}
    proc = run_kinetic("report", str(out), "--json")
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)["interpolations"]
    assert report["kept"] == 3
    assert [(e["expression"], e["count"], e["kinds"])
            for e in report["expressions"]] == [
        ("luck", 2, {"line": 2}), ("stranger", 1, {"line": 1})]
    proc = run_kinetic("report", str(out))
    assert "Interpolations kept as written: 3 (2 expressions;" in \
        proc.stdout
    assert "  [luck]: 2 (lines 2); luck is set from a call to roll, whose " \
        "value is set from a call to renpy.random.randint; e.g." \
        in proc.stdout


# --- the value where it is shown ---------------------------------------------

def test_a_value_set_on_one_way_only_stays(tmp_path: Path) -> None:
    """A choice changes the title: after the join the value differs on
    the two ways there, so it stays; inside each route it is known."""
    script = (
        'default title = "Doctor"\n'
        + START +
        '    "Hello, [title]."\n'
        '    menu:\n'
        '        "Be a captain":\n'
        '            $ title = "Captain"\n'
        '            "Aye, [title]."\n'
        '        "Stay":\n'
        '            "Still [title]."\n'
        '    "Now [title]."\n'
        '    $ title = "Chief"\n'
        '    "At last [title]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == [
        "Hello, Doctor.", "Aye, Captain.", "Still Doctor.", "Now [title].",
        "At last Chief."]
    assert kept(ledger) == {
        "title": (1, "differs on the ways the story reaches this point")}


def test_every_way_setting_the_same_value_fills(tmp_path: Path) -> None:
    script = (
        'default mood = "calm"\n'
        + START +
        '    menu:\n'
        '        "Rest":\n'
        '            $ mood = "glad"\n'
        '            "You rest."\n'
        '        "Read":\n'
        '            $ mood = "glad"\n'
        '            "You read."\n'
        '    "You feel [mood]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest)[-1] == (None, "You feel glad.")


def test_a_called_label_sets_the_value_shown_after_it(
        tmp_path: Path) -> None:
    script = (
        'default place = "home"\n'
        + START +
        '    "At [place]."\n'
        '    call travel\n'
        '    "Now at [place]."\n'
        '    return\n'
        'label travel:\n'
        '    $ place = "the coast"\n'
        '    "Travelling to [place]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == [
        "At home.", "Travelling to the coast.", "Now at the coast."]


def test_an_if_the_values_decide_runs_one_way(tmp_path: Path) -> None:
    """`if name == "":` after an input with no default: the reader who
    presses Enter gets the name the script puts in its place."""
    script = (
        'default name = ""\n'
        'define n = Character("[name]")\n'
        + START +
        '    $ name = renpy.input("Your name?").strip()\n'
        '    if name == "":\n'
        '        $ name = "Robin"\n'
        '    n "I am [name]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Robin", "I am Robin.")]


# --- renpy.input -------------------------------------------------------------

def test_input_shows_its_default(tmp_path: Path) -> None:
    script = (
        'define mc = Character("[mc_name]", color="#ff8800")\n'
        'default mc_name = "Player"\n'
        + START +
        '    mc "Before: [mc_name]."\n'
        '    $ mc_name = renpy.input("Name?", default="Sam", length=12)\n'
        '    $ mc_name = mc_name.strip().capitalize()\n'
        '    mc "After: [mc_name]."\n'
        '    return\n')
    out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Player", "Before: Player."),
                               ("Sam", "After: Sam.")]
    # The Character's colour follows its name, filled.
    assert set(manifest["characters"]) == {"Player", "Sam"}
    assert manifest["characters"]["Sam"]["nameColor"] == "#ff8800"
    check_folder(tmp_path, out, manifest)


def test_input_in_a_python_block_with_a_fallback(tmp_path: Path) -> None:
    script = (
        START +
        '    python:\n'
        '        hero = renpy.input("Name? (Default: Quinn)")\n'
        '        hero = hero.strip()\n'
        '        if not hero:\n'
        '            hero = "Quinn"\n'
        '    "Hi [hero]."\n'
        '    $ pal = renpy.input("Friend?") or "Pip"\n'
        '    "And [pal]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == ["Hi Quinn.", "And Pip."]


def test_input_with_no_default_stays_and_values_give_it(
        tmp_path: Path) -> None:
    """What the reader types stays as written; `--values` gives it, and
    never replaces a value the converter knows."""
    script = (
        'default pet = "Rex"\n'
        + START +
        '    $ hero = renpy.input("Your name?")\n'
        '    "Hi [hero], meet [pet]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [(None, "Hi [hero], meet Rex.")]
    assert kept(ledger) == {"hero": (1, "is what the reader types "
                                        "(renpy.input with no default)")}
    given = tmp_path / "values.json"
    given.write_text(json.dumps({"hero": "Kim", "pet": "Fido",
                                 "nobody": "x"}), encoding="utf-8")
    _out, manifest, ledger, err = extract(tmp_path / "given", script,
                                          "--values", str(given))
    assert lines(manifest) == [(None, "Hi Kim, meet Rex.")]
    assert ledger["interpolations"]["kept"] == []
    assert "--values: no text the converter read shows 'nobody'" in err


def test_an_input_bound_on_a_screen_keeps_its_value(tmp_path: Path) -> None:
    script = (
        'default hero = "Lee"\n'
        'screen ask():\n'
        '    input value VariableInputValue("hero")\n'
        + START +
        '    call screen ask\n'
        '    "Hi [hero]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [(None, "Hi Lee.")]


# --- forms -------------------------------------------------------------------

def test_attributes_subscripts_flags_and_formats(tmp_path: Path) -> None:
    script = (
        'default persistent.hero = "Ada"\n'
        'default crew = ["Bo", "Cy"]\n'
        'default ranks = {"cook": "Dee"}\n'
        'default gold = 2.5\n'
        + START +
        '    $ persistent.hero = renpy.input("Name?",'
        ' default=persistent.hero).strip() or persistent.hero\n'
        '    "[persistent.hero!u] sails with [crew[1]] and '
        '[ranks[\'cook\']!l], [gold:.2f] gold, [gold!r]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [
        (None, "ADA sails with Cy and dee, 2.50 gold, 2.5.")]


def test_a_character_shows_its_name_filled(tmp_path: Path) -> None:
    script = (
        'default sis_name = "Mia"\n'
        'define s = Character("[sis_name]")\n'
        'define g = Character(_("Guard"))\n'
        + START +
        '    g "Halt, [s]! I am [g!u]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Guard", "Halt, Mia! I am GUARD.")]


# --- image names -------------------------------------------------------------

def test_image_names_with_a_value_show_the_right_picture(
        tmp_path: Path) -> None:
    script = (
        'default outfit = "red"\n'
        'image dress = "dress_[outfit].png"\n'
        'label start:\n'
        '    scene expression "room_[outfit].png"\n'
        '    "The room."\n'
        '    show dress\n'
        '    "The dress."\n'
        '    $ outfit = "blue"\n'
        '    scene expression "room_[outfit].png"\n'
        '    "Another room."\n'
        '    scene expression "room_[colour].png"\n'
        '    "An unknown room."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(
        tmp_path, script, images={"room_red.png": (200, 0, 0),
                                  "room_blue.png": (0, 0, 200),
                                  "dress_red.png": (150, 0, 0)})
    items = manifest["items"]
    assert [(i["type"], i.get("text")) for i in items] == [
        ("image", "The room."), ("image", "The dress."),
        ("image", "Another room."), ("text", "An unknown room.")]
    # The media requests name the right files.
    assert [ledger["items"][i["id"]]["asset"] for i in items] == [
        "game/images/room_red.png", "game/images/dress_red.png",
        "game/images/room_blue.png", None]
    named = [r["statement"] for r in ledger["report"]
             if r["reason"].startswith("unresolvedVisual")]
    assert named == ["room_[colour].png"]
    notes = ledger["items"][items[0]["id"]]["notes"]
    assert any("'room_[outfit].png' is 'room_red.png'" in n for n in notes)


# --- translations ------------------------------------------------------------

def test_translations_fill_their_fields_and_translate_t_values(
        tmp_path: Path) -> None:
    script = (
        'default pet = "Rex"\n'
        'default food = _("apple")\n'
        + START +
        '    "Feed [pet] an [food!t]."\n'
        '    menu:\n'
        '        "Pet [pet]":\n'
        '            "Good [pet]."\n'
        '        "Leave":\n'
        '            "Bye."\n'
        '    return\n')
    feed = ident("start", '"Feed [pet] an [food!t]."')
    good = ident("start", '"Good [pet]."')
    tl = ('translate de strings:\n'
          '    old "apple"\n    new "Apfel"\n'
          '    old "Pet [pet]"\n    new "[pet] streicheln"\n\n'
          f'translate de {feed}:\n'
          '    "Gib [pet] einen [food!t]."\n\n'
          f'translate de {good}:\n'
          '    "Guter [pet]."\n')
    out, manifest, _ledger, _err = extract(tmp_path, script, tl={"de": tl})
    assert [t for _s, t in lines(manifest)] == ["Feed Rex an apple.",
                                                "Good Rex.", "Bye."]
    de = lang_file(out, "de")
    by_text = {i["id"]: i["text"] for i in manifest["items"]}
    assert {by_text[k]: v["text"] for k, v in de["items"].items()} == {
        "Feed Rex an apple.": "Gib Rex einen Apfel.",
        "Good Rex.": "Guter Rex."}
    routes = de["decisions"][manifest["branches"][0]["id"]]["routes"]
    assert [v["text"] for v in routes.values()] == ["Rex streicheln"]
    proc = run_kinetic("validate", str(out), "--json")
    data = json.loads(proc.stdout)
    assert data["problems"] == []
    assert data["coverage"]["de"]["stale"] == 0


def test_a_speaker_variable_holding_a_text_shows_it(tmp_path: Path) -> None:
    """A Character's variable set to a text later: Ren'Py shows the text
    as the name (a plain name, no Character's look)."""
    script = (
        'define u = Character("You", color="#00ff00")\n'
        + START +
        '    u "Before."\n'
        '    python:\n'
        '        u = renpy.input("Name? (Default: Quinn)")\n'
        '        u = u.strip()\n'
        '        if not u:\n'
        '            u = "Quinn"\n'
        '    u "After, [u]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("You", "Before."),
                               ("Quinn", "After, Quinn.")]
    assert set(manifest["characters"]) == {"You"}


def test_a_story_too_large_to_follow_keeps_what_it_sets(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Past the values' walk's step limit, a value set as the story runs
    stays as written, with why; one value everywhere still shows."""
    from kinetic_extract import values
    monkeypatch.setattr(values, "CALL_VISITS_MAX", 3)
    script = (
        'default place = "home"\n'
        'define town = "Oakham"\n'
        + START +
        '    call travel\n'
        '    "Now at [place] in [town]."\n'
        '    return\n'
        'label travel:\n'
        '    $ place = "the coast"\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == ["Now at [place] in Oakham."]
    assert kept(ledger) == {"place": (1, "is set as the story runs, in a "
                                         "story too large to follow")}


def test_a_story_with_no_fields_converts_as_before(tmp_path: Path) -> None:
    script = ('define e = Character("Eileen")\n' + START +
              '    e "Plain."\n    "No fields [[here]."\n    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Eileen", "Plain."),
                               (None, "No fields [here].")]
    assert ledger["interpolations"]["kept"] == []


def test_a_label_the_story_never_reaches_changes_nothing(
        tmp_path: Path) -> None:
    """`after_load` (run when a save loads) and a label nothing reaches
    set the name in code the converter does not run; the story never
    runs them, so the name the story sets shows. A `splashscreen` runs
    before label start: what it sets the converter does not know."""
    script = (
        'default hero = "Ann"\n'
        'default pal = "Bo"\n'
        'label after_load:\n'
        '    python:\n'
        '        try:\n'
        '            hero = hero.title()\n'
        '        except NameError:\n'
        '            pass\n'
        '    return\n'
        'label splashscreen:\n'
        '    python:\n'
        '        for k in range(2):\n'
        '            pal = "Cy"\n'
        '    return\n'
        + START +
        '    "Hi [hero] and [pal]."\n'
        '    return\n'
        'label unused:\n'
        '    $ hero = some_function()\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [(None, "Hi Ann and [pal].")]
    assert kept(ledger)["pal"][1].startswith("is set in Python code")


def test_a_character_made_as_the_story_runs_shows_its_name(
        tmp_path: Path) -> None:
    script = (
        'default boss = "Vee"\n'
        'default title = "the chief"\n'
        + START +
        '    $ v = Character("[boss]")\n'
        '    $ t = renpy.translate_string(title)\n'
        '    "[v] is [t]."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [(None, "Vee is the chief.")]


@pytest.mark.parametrize(("text", "why"), [
    ("[1, 2]", "not a JSON object"),
    ('{"a b": "x"}', "is not a variable's name"),
    ('{"hero": ["x"]}', "is not a text or a number"),
    ('{"hero": true}', "is not a text or a number"),
    ("{nope", "cannot read it as JSON"),
])
def test_a_values_file_that_is_not_names_to_values_stops_the_run(
        tmp_path: Path, text: str, why: str) -> None:
    import argparse
    from kinetic_extract.cli import values_option
    given = tmp_path / "values.json"
    given.write_text(text, encoding="utf-8")
    with pytest.raises(argparse.ArgumentTypeError, match=why):
        values_option(str(given))
    proc = run_kinetic("extract", str(tmp_path / "nowhere"),
                       str(tmp_path / "out"), "--values", str(given))
    assert proc.returncode == 2 and why in proc.stderr


# --- values set in code the walk does not run (item 9q2) ---------------------

def test_a_dict_read_by_a_literal_key_follows_its_changes(
        tmp_path: Path) -> None:
    """A dict of names changed by literal keys to literals: each line
    shows its value there (before, its first value showed throughout)."""
    script = (
        'default names = {"mc": "Ann", "pal": "Bo"}\n'
        + START +
        '    "Hi [names[mc]], [names[\'mc\']] and [names[\'pal\']]."\n'
        '    $ names["mc"] = "Cy"\n'
        '    "Now [names[\'mc\']]."\n'
        '    python:\n'
        '        names["pal"] = renpy.input("Pal?", default="Dee").strip()\n'
        '    "And [names[\'pal\']]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == [
        "Hi [names[mc]], Ann and Bo.", "Now Cy.", "And Dee."]
    assert set(kept(ledger)) == {"names[mc]"}


def test_a_dict_changed_by_a_computed_key_stays(tmp_path: Path) -> None:
    script = (
        'default names = {"mc": "Ann"}\n'
        'default who = "mc"\n'
        + START +
        '    menu:\n'
        '        "Me":\n'
        '            $ who = "mc"\n'
        '            "Me, then."\n'
        '        "You":\n'
        '            $ who = "pal"\n'
        '            "You, then."\n'
        '    $ names[who] = "Cy"\n'
        '    "Now [names[\'mc\']]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == [
        "Me, then.", "You, then.", "Now [names['mc']]."]
    assert "names['mc']" in kept(ledger)


def test_a_function_setting_a_global_sets_it_where_it_is_called(
        tmp_path: Path) -> None:
    """`$ ask_name()` runs a function that sets the name, `global`
    declared: the name shows as it is after the call."""
    script = (
        'default hero = "Me"\n'
        'define h = Character("[hero]")\n'
        'init python:\n'
        '    def ask_name():\n'
        '        global hero\n'
        '        hero = renpy.input("Your name? (Enter for Rook)", length=32)\n'
        '        hero = hero.strip().capitalize()\n'
        '        if not hero:\n'
        '            hero = "Rook"\n'
        + START +
        '    h "Before, [hero]."\n'
        '    $ ask_name()\n'
        '    h "After, [hero]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Me", "Before, Me."),
                               ("Rook", "After, Rook.")]
    assert ledger["interpolations"]["kept"] == []


def test_a_function_returning_a_literal_gives_it(tmp_path: Path) -> None:
    script = (
        'init python:\n'
        '    def pet_name(kind="dog"):\n'
        '        name = "Rex"\n'
        '        if kind == "cat":\n'
        '            name = "Tom"\n'
        '        return name\n'
        + START +
        '    $ pet = pet_name()\n'
        '    $ other = pet_name("cat")\n'
        '    "[pet] and [other], or [pet_name(\'cat\')]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == ["Rex and Tom, or Tom."]


def test_a_function_branching_on_run_time_state_stays(
        tmp_path: Path) -> None:
    """A function whose value differs as the game runs, and one called
    where the walk does not run it (a screen's action): kept; a plain
    one beside them fills."""
    script = (
        'default hero = "Me"\n'
        'default pal = "Bo"\n'
        'default town = "Oak"\n'
        'init python:\n'
        '    def move():\n'
        '        global town\n'
        '        town = "Elm"\n'
        '    def roll_name():\n'
        '        global hero\n'
        '        if renpy.random.randint(0, 1):\n'
        '            hero = "Ann"\n'
        '        else:\n'
        '            hero = "Cy"\n'
        '    def rename():\n'
        '        global pal\n'
        '        pal = "Dee"\n'
        'screen pick():\n'
        '    textbutton "Rename" action Function(rename)\n'
        + START +
        '    $ roll_name()\n'
        '    $ move()\n'
        '    "[hero] and [pal] in [town]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == ["[hero] and [pal] in Elm."]
    assert set(kept(ledger)) == {"hero", "pal"}


def test_a_copy_in_a_block_the_walk_skips_is_followed(
        tmp_path: Path) -> None:
    """An `if` chain the walk does not convert (a test of Ren'Py's own
    state): what its blocks set is worked out as Ren'Py runs them for a
    reader of a new game, `if _in_replay:` never, another both ways."""
    script = (
        'default persistent.hero = None\n'
        'default hero = "Ann"\n'
        'default pal = "Bo"\n'
        + START +
        '    if _in_replay:\n'
        '        if persistent.hero != None:\n'
        '            $ hero = persistent.hero\n'
        '        scene bg with dissolve\n'
        '        menu:\n'
        '            "Replay which?"\n'
        '            "The first.":\n'
        '                $ pal = "Zed"\n'
        '                jump start\n'
        '    "Hi [hero]."\n'
        '    if renpy.variant("small") or pal == "Bo":\n'
        '        python:\n'
        '            pal = renpy.input("Pal? (default Bo)", length=9)\n'
        '            pal = pal.strip()\n'
        '            if not pal:\n'
        '                pal = "Bo"\n'
        '    "And [pal]."\n'
        '    if renpy.variant("touch"):\n'
        '        $ pal = "Cy"\n'
        '        jump sulk\n'
        '    "Still [pal]?"\n'
        '    return\n'
        'label sulk:\n'
        '    "Sulking."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert sorted(t for _s, t in lines(manifest)) == [
        "And Bo.", "Hi Ann.", "Still [pal]?", "Sulking."]
    # An arm that may run and jumps: what it sets is unknown after it.
    assert set(kept(ledger)) == {"pal"}


def test_an_after_load_copy_does_not_fill_a_new_game(
        tmp_path: Path) -> None:
    """Top-level lines a label with no block falls into (`label
    after_load:`, run when a save loads): a reader of a new game never
    runs them, so the value the story gives shows."""
    script = (
        'default persistent.hero = "Ann"\n'
        'label after_load:\n'
        '$ persistent.hero = "Zed"\n'
        'if not main_menu:\n'
        '    python:\n'
        '        try:\n'
        '            if hero != None:\n'
        '                persistent.hero = hero\n'
        '                del hero\n'
        '        except NameError:\n'
        '            pass\n'
        'return\n'
        + START +
        '    $ persistent.hero = renpy.input("Name? (Ann if empty)")'
        '.strip() or "Ann"\n'
        '    "Hi [persistent.hero]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == ["Hi Ann."]
    assert ledger["interpolations"]["kept"] == []


def test_an_object_attribute_its_class_sets_shows(tmp_path: Path) -> None:
    script = (
        'init python:\n'
        '    class Person:\n'
        '        def __init__(self, name, color, short=None):\n'
        '            self.c = Character(name, color=color)\n'
        '            self.name = name\n'
        '            self.short = short if short else name\n'
        '        def greet(self):\n'
        '            return "Hi"\n'
        'define ann = Person("Ann", color="#ff0000", short="An")\n'
        'define bo = Person("Bo", "#00ff00")\n'
        + START +
        '    "[ann.c] ([ann.short]) meets [bo.name] ([bo.short])."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == ["Ann (An) meets Bo (Bo)."]
    assert ledger["interpolations"]["kept"] == []


def test_an_object_attribute_changed_elsewhere_stays(tmp_path: Path) -> None:
    """An attribute a screen sets (`SetField`), or another method of the
    class: kept; one nothing changes fills."""
    script = (
        'init python:\n'
        '    class Person:\n'
        '        def __init__(self, name):\n'
        '            self.name = name\n'
        '            self.mood = "calm"\n'
        '            self.kind = "human"\n'
        '        def upset(self):\n'
        '            self.mood = "cross"\n'
        'define ann = Person("Ann")\n'
        'screen rename():\n'
        '    textbutton "Rename" action SetField(ann, "name", "Cy")\n'
        + START +
        '    "[ann.name] is [ann.mood], a [ann.kind]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert [t for _s, t in lines(manifest)] == [
        "[ann.name] is [ann.mood], a human."]
    assert set(kept(ledger)) == {"ann.name", "ann.mood"}


def test_a_picture_whose_value_changes_while_it_shows_shows_each_change(
        tmp_path: Path) -> None:
    """Ren'Py fills an image's `[name]` again at each line (DynamicImage's
    per-interaction update): each value the script sets while the picture
    shows is its own picture from the next line on, its file named in the
    media requests; one whose value holds shows its picture."""
    script = (
        'default pose = "a"\n'
        'image pic = "pic_[pose].png"\n'
        'label start:\n'
        '    scene bg\n'
        '    show pic\n'
        '    "First."\n'
        '    $ pose = "b"\n'
        '    "Second."\n'
        '    "Second again."\n'
        '    $ pose = "c"\n'
        '    "Third."\n'
        '    scene bg\n'
        '    $ pose = "a"\n'
        '    show pic\n'
        '    "Fourth."\n'
        '    scene bg\n'
        '    "Fifth."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(
        tmp_path, script, images={"pic_a.png": (200, 0, 0),
                                  "pic_b.png": (0, 0, 200),
                                  "pic_c.png": (0, 200, 0)})
    assets = [(i["type"], i["text"], ledger["items"][i["id"]]["asset"])
              for i in manifest["items"] if "text" in i]
    assert assets == [("image", "First.", "game/images/pic_a.png"),
                      ("image", "Second.", "game/images/pic_b.png"),
                      ("text", "Second again.", None),
                      ("image", "Third.", "game/images/pic_c.png"),
                      ("image", "Fourth.", "game/images/pic_a.png"),
                      ("image", "Fifth.", "game/images/bg.png")]
    # No picture shows bare: only the `scene bg` each `show` follows at
    # once, as before.
    assert [ledger["items"][i["id"]]["asset"] for i in manifest["items"]
            if "text" not in i] == ["game/images/bg.png"] * 2
    assert not [r for r in ledger["report"]
                if r["reason"].startswith("unresolvedVisual")]
    second = next(i for i in manifest["items"] if i.get("text") == "Second.")
    notes = ledger["items"][second["id"]]["notes"]
    assert any("'pic_[pose].png' is 'pic_b.png'" in n for n in notes)
    assert any("again from this line" in n for n in notes)


def test_a_picture_changed_in_routes_shows_each_routes_value(
        tmp_path: Path) -> None:
    """In a menu's routes, each route's lines show the picture of the
    value on that route: a route after the first starts from the picture
    at the menu, then shows its own change."""
    script = (
        'default pose = "a"\n'
        'image pic = "pic_[pose].png"\n'
        'label start:\n'
        '    scene bg\n'
        '    "Zero."\n'
        '    show pic\n'
        '    "One."\n'
        '    menu:\n'
        '        "Left":\n'
        '            $ pose = "b"\n'
        '            "Left line."\n'
        '        "Right":\n'
        '            "Right line."\n'
        '            $ pose = "b"\n'
        '            "Right again."\n'
        '    "Join."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(
        tmp_path, script, images={"pic_a.png": (200, 0, 0),
                                  "pic_b.png": (0, 0, 200)})
    assert [(i["text"], ledger["items"][i["id"]]["asset"])
            for i in manifest["items"]] == [
        ("Zero.", "game/images/bg.png"),
        ("One.", "game/images/pic_a.png"),
        ("Left line.", "game/images/pic_b.png"),
        ("Right line.", "game/images/pic_a.png"),
        ("Right again.", "game/images/pic_b.png"),
        ("Join.", None)]


def test_a_picture_changed_before_its_first_line_shows_the_new_value(
        tmp_path: Path) -> None:
    """A value changed after the `show` and before any line: the first
    line shows the new picture, the old one never shown, and the show's
    transition goes with it."""
    script = (
        'default pose = "a"\n'
        'image pic = "pic_[pose].png"\n'
        'label start:\n'
        '    scene bg\n'
        '    "Zero."\n'
        '    show pic with dissolve\n'
        '    $ pose = "b"\n'
        '    "First."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(
        tmp_path, script, images={"pic_a.png": (200, 0, 0),
                                  "pic_b.png": (0, 0, 200)})
    items = manifest["items"]
    assert [(i["type"], i.get("text"), ledger["items"][i["id"]]["asset"])
            for i in items] == [
        ("image", "Zero.", "game/images/bg.png"),
        ("image", "First.", "game/images/pic_b.png")]
    assert items[1]["transition"]["kind"] == "dissolve"


def test_a_picture_whose_new_value_is_unknown_stays_unresolved(
        tmp_path: Path) -> None:
    """A value changed while the picture shows to one the converter does
    not know: Ren'Py shows another picture there, which the converter
    cannot name, so its lines stay over the last visual, as before."""
    script = (
        'default pose = "a"\n'
        'image pic = "pic_[pose].png"\n'
        'label start:\n'
        '    scene bg\n'
        '    show pic\n'
        '    "First."\n'
        '    $ pose = renpy.random.choice(["a", "b"])\n'
        '    "Second."\n'
        '    scene bg\n'
        '    $ pose = "a"\n'
        '    show pic\n'
        '    "Third."\n'
        '    $ pose = "b"\n'
        '    "Fourth."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(
        tmp_path, script, images={"pic_a.png": (200, 0, 0),
                                  "pic_b.png": (0, 0, 200)})
    assets = [(i["text"], ledger["items"][i["id"]]["asset"])
              for i in manifest["items"] if "text" in i]
    assert assets == [("First.", "game/images/bg.png"),
                      ("Second.", None),
                      ("Third.", "game/images/pic_a.png"),
                      ("Fourth.", "game/images/pic_b.png")]
    named = [r["reason"] for r in ledger["report"]
             if r["reason"].startswith("unresolvedVisual")]
    assert any("changes while it shows" in r for r in named)


# --- dotted speakers (item 9q3) ----------------------------------------------

PERSON = (
    'init python:\n'
    '    class Person:\n'
    '        def __init__(self, name, color, short=None):\n'
    '            self.c = Character(name, color=color, what_color="#eeeeee")\n'
    '            self.t = short if short else name\n'
    '            self.name = name\n')


def test_a_dotted_speaker_holding_a_character_shows_its_name_and_colours(
        tmp_path: Path) -> None:
    """`ann.c "Hello."`: Ren'Py's say statement evaluates the speaker,
    an object's attribute holding a Character: its name shows, in the
    colours it was made with."""
    script = (
        PERSON
        + 'default mood = "glad"\n'
        'define ann = Person("Ann", color="#ff0000")\n'
        'define bo = Person("[mood] Bo", "#00ff00")\n'
        + START +
        '    ann.c "Hello."\n'
        '    bo.c "Hi, [ann.name]."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Ann", "Hello."), ("glad Bo", "Hi, Ann.")]
    assert manifest["characters"] == {
        "Ann": {"nameColor": "#ff0000", "textColor": "#eeeeee"},
        "glad Bo": {"nameColor": "#00ff00", "textColor": "#eeeeee"}}
    notes = ledger["items"][manifest["items"][0]["id"]]["notes"]
    assert any("is the Character 'Ann' its object holds" in n
               for n in notes)


def test_a_dotted_speaker_holding_a_text_shows_it(tmp_path: Path) -> None:
    """An attribute holding a text: Ren'Py shows the text as the name,
    with no Character's look."""
    script = (
        PERSON
        + 'define ann = Person("Ann", "#ff0000", short="An")\n'
        + START +
        '    ann.t "Hello."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("An", "Hello.")]
    assert manifest.get("characters", {}) == {}


def test_a_dotted_speaker_a_screen_changes_stays(tmp_path: Path) -> None:
    """An attribute a screen's action sets (`SetField`) may hold another
    value by the line: its name stays as written; one nothing changes
    shows."""
    script = (
        PERSON
        + 'define ann = Person("Ann", "#ff0000")\n'
        'screen rename():\n'
        '    textbutton "Rename" action SetField(ann, "t", "Cy")\n'
        + START +
        '    ann.t "Hello."\n'
        '    ann.c "Hi."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("ann.t", "Hello."), ("Ann", "Hi.")]


# --- speakers built by the game's Python (Phase 64 item 14) -----------------

def item_notes(manifest: dict, ledger: dict, text: str) -> list[str]:
    """The ledger notes of the item showing ``text``."""
    item = next(i for i in manifest["items"] if i.get("text") == text)
    return ledger["items"][item["id"]]["notes"]


def test_a_character_subclass_and_its_properties_show_their_names(
        tmp_path: Path) -> None:
    """A subclass of `ADVCharacter`: its object is a Character, named
    from its call as Ren'Py's ADVCharacter is; a property returning a
    Character gives that Character, its literal name or one made from
    the object's own (`kind=self` takes the object's colours). A plain
    class's property the same."""
    script = (
        'init python:\n'
        '    class Voiced(ADVCharacter):\n'
        '        @property\n'
        '        def t(self):\n'
        '            return Character("Tess", color="#cc0000")\n'
        '        @property\n'
        '        def th(self):\n'
        '            return Character(self.name + " (thinking)", kind=self,\n'
        '                             what_italic=True)\n'
        '    class Person:\n'
        '        def __init__(self, name):\n'
        '            self.name = name\n'
        '        @property\n'
        '        def c(self):\n'
        '            return Character(self.name, what_color="#dddddd")\n'
        'define d = Voiced("Dan", color="#0000cc")\n'
        'define ann = Person("Ann")\n'
        + START +
        '    d "Hi."\n'
        '    d.t "Hello."\n'
        '    d.th "Hmm."\n'
        '    ann.c "Oh."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Dan", "Hi."), ("Tess", "Hello."),
                               ("Dan (thinking)", "Hmm."), ("Ann", "Oh.")]
    assert manifest["characters"] == {
        "Dan": {"nameColor": "#0000cc"},
        "Tess": {"nameColor": "#cc0000"},
        "Dan (thinking)": {"nameColor": "#0000cc"},
        "Ann": {"textColor": "#dddddd"}}
    assert any("is the Character 'Tess' its object holds" in n
               for n in item_notes(manifest, ledger, "Hello."))


def test_a_character_subclass_init_sets_a_character(tmp_path: Path) -> None:
    """A subclass whose `__init__` passes its name on to ADVCharacter's
    and sets `self.t = Character(...)` from its own arguments, given
    literally where the object is made."""
    script = (
        'init python:\n'
        '    class Pair(ADVCharacter):\n'
        '        def __init__(self, name, inner, **kwargs):\n'
        '            super(Pair, self).__init__(name, **kwargs)\n'
        '            self.t = Character(inner, what_color="#999999")\n'
        'define p = Pair("Pia", "Pia, inside", color="#aa00aa")\n'
        + START +
        '    p "Out loud."\n'
        '    p.t "Quietly."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Pia", "Out loud."),
                               ("Pia, inside", "Quietly.")]
    assert manifest["characters"] == {
        "Pia": {"nameColor": "#aa00aa"},
        "Pia, inside": {"textColor": "#999999"}}


def test_characters_a_function_makes_show_their_names(tmp_path: Path) -> None:
    """`ann = person(...)` in `init python`, `$ cy = person(...)` in an
    `init` block and `$ bo = person(...)` before the first line: the
    game's function returns a Character, whose name and colours the lines
    show."""
    script = (
        'init python:\n'
        '    def person(name, color):\n'
        '        return Character(name, color=color)\n'
        '    ann = person("Ann", "#ff0000")\n'
        'init:\n'
        '    $ cy = person("Cy", "#0000ff")\n'
        + START +
        '    $ bo = person("Bo", color="#00ff00")\n'
        '    ann "Hi."\n'
        '    bo "Hello."\n'
        '    cy "Hey."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Ann", "Hi."), ("Bo", "Hello."),
                               ("Cy", "Hey.")]
    assert manifest["characters"] == {"Ann": {"nameColor": "#ff0000"},
                                      "Bo": {"nameColor": "#00ff00"},
                                      "Cy": {"nameColor": "#0000ff"}}
    assert any("holds the Character 'Bo' here" in n
               for n in item_notes(manifest, ledger, "Hello."))


def test_characters_in_a_dict_show_their_names(tmp_path: Path) -> None:
    """A dict of Characters with literal keys: a say statement whose
    speaker is the dict's part (`cast["a"] "Hi."`, which Ren'Py's say
    statement evaluates) and a variable copied from it show the name."""
    script = (
        'define cast = {"a": Character("Ann", color="#ff0000"),\n'
        '               "b": Character(_("Bo"))}\n'
        + START +
        '    cast["a"] "Hi."\n'
        '    $ b = cast["b"]\n'
        '    b "Hello."\n'
        '    return\n')
    _out, manifest, _ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Ann", "Hi."), ("Bo", "Hello.")]
    assert manifest["characters"] == {"Ann": {"nameColor": "#ff0000"}}


def test_a_translated_name_in_double_underscores_shows(
        tmp_path: Path) -> None:
    """`Character(__(name))` in an object's `__init__`: the name is the
    text inside, translated by the game's `strings` as a define's
    `_()` name is."""
    script = (
        'init python:\n'
        '    class Person:\n'
        '        def __init__(self, name):\n'
        '            self.c = Character(__(name), color="#123456")\n'
        'define ann = Person("Ann")\n'
        + START +
        '    ann.c "Hi."\n'
        '    "[ann.c] waves."\n'
        '    return\n')
    tl = ('translate de strings:\n'
          '    old "Ann"\n    new "Anni"\n')
    out, manifest, _ledger, _err = extract(tmp_path, script, tl={"de": tl})
    assert lines(manifest) == [("Ann", "Hi."), (None, "Ann waves.")]
    assert manifest["characters"] == {"Ann": {"nameColor": "#123456"}}
    assert lang_file(out, "de")["speakers"] == {"Ann": "Anni"}


def test_a_computed_speaker_name_stays_as_written(tmp_path: Path) -> None:
    """A property or a dict part whose Character's name the converter
    cannot work out keeps the speaker as written, noted."""
    script = (
        'init python:\n'
        '    import random\n'
        '    class Voiced(ADVCharacter):\n'
        '        @property\n'
        '        def r(self):\n'
        '            return Character(random.choice(["A", "B"]))\n'
        'define d = Voiced("Dan")\n'
        'define cast = {"a": Character("Ann")}\n'
        'default k = "a"\n'
        + START +
        '    d.r "Hi."\n'
        '    $ k = renpy.random.choice(["a"])\n'
        '    cast[k] "Hello."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("d.r", "Hi."), ('cast[k]', "Hello.")]
    assert any("dotted speaker 'd.r'" in n
               for n in item_notes(manifest, ledger, "Hi."))
    assert any("speaker expression 'cast[k]'" in n
               and "kept as written" in n
               for n in item_notes(manifest, ledger, "Hello."))


def test_a_dict_of_characters_filled_by_key_at_init(tmp_path: Path) -> None:
    """A dict made empty and filled key by key at init (`chars = {}` then
    `chars["a"] = Character(...)` in `init python`, over two lines too;
    `chars.update(...)`; `define more = {}` then `$ more["c"] = ...` in
    an `init:` block): its parts, and a variable copied from one, show
    the Character's name and colours; a part the story sets again later
    shows the new Character from there."""
    script = (
        'init python:\n'
        '    chars = {}\n'
        '    chars["a"] = Character("Ann",\n'
        '                           color="#ff0000")\n'
        '    chars.update({"b": Character("Bo")}, d=Character("Dee"))\n'
        'define more = {}\n'
        'init:\n'
        '    $ more["c"] = Character("Cy")\n'
        + START +
        '    chars["a"] "Hi."\n'
        '    $ a = chars["a"]\n'
        '    a "Again."\n'
        '    chars["b"] "Hello."\n'
        '    chars["d"] "Hey."\n'
        '    more["c"] "Yo."\n'
        '    $ chars["a"] = Character("Zed")\n'
        '    chars["a"] "Bye."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [("Ann", "Hi."), ("Ann", "Again."),
                               ("Bo", "Hello."), ("Dee", "Hey."),
                               ("Cy", "Yo."), ("Zed", "Bye.")]
    assert manifest["characters"] == {"Ann": {"nameColor": "#ff0000"}}
    assert any("""speaker 'chars["a"]' holds the Character 'Ann' here"""
               in n for n in item_notes(manifest, ledger, "Hi."))


def test_a_dict_filled_in_a_function_stays_as_written(
        tmp_path: Path) -> None:
    """A dict whose parts a function sets runs when the game calls it,
    which the converter does not follow at init: the speaker stays as
    written, its brackets code rather than fields, and noted."""
    script = (
        'init python:\n'
        '    chars = {}\n'
        '    def fill():\n'
        '        chars["a"] = Character("Ann")\n'
        '    fill()\n'
        + START +
        '    chars["a"] "Hi."\n'
        '    return\n')
    _out, manifest, ledger, _err = extract(tmp_path, script)
    assert lines(manifest) == [('chars["a"]', "Hi.")]
    assert any("""speaker expression 'chars["a"]'""" in n
               and "kept as written" in n
               for n in item_notes(manifest, ledger, "Hi."))
