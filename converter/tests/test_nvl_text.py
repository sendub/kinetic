"""NVL mode and `show text` in the built-in text boxes (docs/plan.md
Phase 64 item 11; docs/extracting.md, "NVL mode and show text").

- A line by an NVL-mode Character (`kind=nvl`, through a chain of kinds,
  `NVLCharacter`, Ren'Py's `nvl_narrator`, and narration once `define
  narrator = nvl_narrator`) names the box `nvl`; `nvl clear` (or `$
  nvl_clear()`, or a monologue paragraph that is exactly `{clear}`)
  makes the next nvl line start a new run (`boxClear`).
  An ADV line between nvl lines is in the band; the `nvl` box's
  `throughBand` brings the page back with its earlier lines at the next
  nvl line, as Ren'Py does. The box covers the whole stage, shaded
  (`shadeArea: "stage"`), its text inset by `padding`.
- `config.nvl_list_length` set to a literal number is the `nvl` box's
  `maxLines`.
- `show text "..."` is a narration line in the box `text`, centred
  whatever its `at` clause; `hide text` needs nothing.
- A translated nvl line takes its dialogue block, a `show text` line the
  language's `strings` block.
- Each box is in the manifest's `boxes` only when a line names it; the
  ledger's `textBoxes` and the summary count the lines.
"""

from __future__ import annotations

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import text_boxes
from kinetic_extract.cli import main as cli_main
from kinetic_extract.parser import (NVL_LIST_LENGTH_UNREAD, nvl_characters,
                                    nvl_list_length, parse_file)

from test_jump_menus import run_kinetic
from test_renpy_translations import ident

pytestmark = pytest.mark.browser

STAGE = (320, 180)


def convert(tmp_path: Path, script: str,
            tl: dict[str, str] | None = None) -> tuple[Path, dict, dict, str]:
    """Extract SCRIPT (a 320x180 `bg` picture beside it, and each tl/
    file) and validate the folder `--strict`, silently: (folder,
    manifest, ledger, summary)."""
    game = tmp_path / "proj" / "game"
    (game / "images").mkdir(parents=True)
    Image.new("RGB", STAGE, (40, 60, 80)).save(game / "images" / "bg.png")
    (game / "script.rpy").write_text(script, encoding="utf-8")
    for tag, text in (tl or {}).items():
        (game / "tl" / tag).mkdir(parents=True)
        (game / "tl" / tag / "script.rpy").write_text(text, encoding="utf-8")
    out = tmp_path / "out"
    buf = StringIO()
    with redirect_stdout(buf):
        assert cli_main([str(game.parent), str(out)]) == 0
    proc = run_kinetic("validate", str(out), "--strict")
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", ""), \
        proc.stdout + proc.stderr
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger, buf.getvalue()


def lines(manifest: dict) -> list[tuple]:
    """(speaker, text, box, boxClear) of each item with a line."""
    return [(i.get("speaker"), i["text"], i.get("box"), i.get("boxClear"))
            for i in manifest["items"] if i.get("text")]


def nvl_vars(script: str) -> set[str]:
    return nvl_characters([("game/script.rpy",
                            parse_file(script, "game/script.rpy"))])


# --------------------------------------------------------------------------
# The parser
# --------------------------------------------------------------------------

def test_which_characters_speak_in_nvl_mode() -> None:
    script = (
        'define n = Character("Nora", kind=nvl)\n'
        'define n2 = Character(kind=n, what_color="#ccccff")\n'
        'define v = NVLCharacter("Vic")\n'
        'define a = Character("Ann")\n'
        'define a2 = Character("Abe", kind=adv)\n'
        'define w = ADVCharacter("Wes")\n'
        'define x = Character("Xan", kind=kinds[0])\n'
        'define nn = Character(None, kind=nvl)\n'
        'init python:\n'
        '    p = Character("Pia", kind=nvl)\n')
    assert nvl_vars(script) == {"n", "n2", "v", "nn", "p", "nvl",
                                "nvl_narrator"}


def test_narrator_made_nvl_and_a_game_redefining_nvl_narrator() -> None:
    assert "narrator" in nvl_vars("define narrator = nvl_narrator\n")
    assert "narrator" in nvl_vars(
        "define narrator = Character(None, kind=nvl)\n")
    assert "narrator" not in nvl_vars('define e = Character("E")\n')
    assert "nvl_narrator" not in nvl_vars(
        "define nvl_narrator = Character(None)\n")


def test_nvl_statements() -> None:
    parsed = parse_file(
        'label start:\n'
        '    nvl clear\n'
        '    $ nvl_clear()\n'
        '    nvl show dissolve\n'
        '    nvl hide\n'
        '    "Done."\n', "game/script.rpy")
    assert [e.kind for e in parsed.events] == [
        "label", "nvl-clear", "nvl-clear", "dialogue"]
    assert parsed.reports == []


@pytest.mark.parametrize(("line", "text"), [
    ('show text "Chapter One"', "Chapter One"),
    ("show text 'Chapter One' at truecenter", "Chapter One"),
    ('show text _("Chapter One") with dissolve', "Chapter One"),
    ('show text "Chapter One" at top as title zorder 2', "Chapter One"),
])
def test_show_text_is_a_line_in_the_text_box(line: str, text: str) -> None:
    parsed = parse_file(f'label start:\n    {line}\n    hide text\n'
                        '    hide text with dissolve\n', "game/script.rpy")
    (event,) = [e for e in parsed.events if e.kind != "label"]
    assert (event.kind, event.text, event.box, event.from_strings,
            event.speaker) == ("dialogue", text, "text", True, None)
    assert parsed.reports == []


def test_show_text_with_an_atl_block_skips_the_block() -> None:
    parsed = parse_file('label start:\n    show text "Late that night":\n'
                        '        xalign 0.2\n        "frame"\n'
                        '    "After."\n', "game/script.rpy")
    assert [(e.kind, e.text, e.box) for e in parsed.events
            if e.kind != "label"] == [("dialogue", "Late that night", "text"),
                                      ("dialogue", "After.", None)]


def test_an_image_named_like_text_is_still_a_picture() -> None:
    parsed = parse_file('label start:\n    show textbox\n'
                        '    show text_card big\n', "game/script.rpy")
    assert [(e.kind, e.name) for e in parsed.events if e.kind != "label"] \
        == [("visual", "textbox"), ("visual", "text_card big")]


@pytest.mark.parametrize(("setting", "read", "reported"), [
    ("define config.nvl_list_length = 6", 6, False),
    ("define config.nvl_list_length = None", None, False),
    ("init python:\n    config.nvl_list_length = 4", 4, False),
    ("define config.nvl_list_length = persistent.page", None, True),
])
def test_nvl_list_length(setting: str, read: int | None,
                         reported: bool) -> None:
    parsed = parse_file(setting + "\n", "game/options.rpy")
    assert nvl_list_length([("game/options.rpy", parsed)]) == (
        read, f"game/options.rpy:{setting.count(chr(10)) + 1}")
    assert [r.reason for r in parsed.reports] == (
        [NVL_LIST_LENGTH_UNREAD] if reported else [])
    assert nvl_list_length([]) is None


# --------------------------------------------------------------------------
# Converted folders
# --------------------------------------------------------------------------

NVL = (
    'define config.name = "Pages"\n'
    'define n = Character("Nora", kind=nvl)\n'
    'define m = Character("Max")\n'
    'label start:\n'
    '    scene bg\n'
    '    n "The rain had not stopped for days."\n'
    '    nvl_narrator "The streets were empty."\n'
    '    n "Then the letter came."\n'
    '    nvl clear\n'
    '    n "I opened it at the window."\n'
    '    m "Who is it from?"\n'
    '    n "It had no name on it."\n'
    '    return\n')


def test_the_nvl_box_is_renpys_window() -> None:
    """On Ren'Py's 1920x1080 default the text starts 360 pixels in, as
    its GUI's NVL text does, under a shade over the whole screen; the
    page passes over ADV lines in the band."""
    box = text_boxes.nvl_box(1920, 1080, 6)
    assert box == {
        "x": 0, "y": 0, "width": 1920, "height": 1080,
        "padding": {"left": 360, "top": 54, "right": 360, "bottom": 54},
        "valign": "top", "names": True, "history": True,
        "throughBand": True, "shade": 0.6, "shadeArea": "stage",
        "maxLines": 6}
    # The `show text` box keeps the stage less the margin, unshaded.
    assert text_boxes.text_box(1920, 1080) == {
        "x": 54, "y": 54, "width": 1812, "height": 972, "size": 45.0,
        "color": "#ffffff", "align": "center", "valign": "center",
        "names": False}


def test_an_nvl_run_a_clear_and_an_adv_line(tmp_path: Path) -> None:
    out, manifest, ledger, summary = convert(tmp_path, NVL)
    assert lines(manifest) == [
        ("Nora", "The rain had not stopped for days.", "nvl", None),
        (None, "The streets were empty.", "nvl", None),
        ("Nora", "Then the letter came.", "nvl", None),
        ("Nora", "I opened it at the window.", "nvl", True),
        ("Max", "Who is it from?", None, None),
        ("Nora", "It had no name on it.", "nvl", None)]
    side, edge = round(STAGE[0] * 3 / 16), round(STAGE[1] / 20)
    assert manifest["boxes"] == {"nvl": {
        "x": 0, "y": 0, "width": STAGE[0], "height": STAGE[1],
        "padding": {"left": side, "top": edge, "right": side,
                    "bottom": edge},
        "valign": "top", "names": True, "history": True,
        "throughBand": True, "shade": text_boxes.NVL_SHADE,
        "shadeArea": "stage"}}
    assert ledger["textBoxes"] == {"nvlLines": 5, "nvlClears": 1,
                                   "showTextLines": 0}
    assert ("text boxes: nvl 5 lines (1 after nvl clear); show text 0 "
            "lines") in summary
    # The player plays it to the end, every item shown.
    play = tmp_path / "play"
    proc = run_kinetic("assemble", str(out), str(play))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    proc = run_kinetic("check", str(play), "--steps", "all",
                       "--no-media-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "story ended" in proc.stdout


def test_nvl_narration_and_list_length(tmp_path: Path) -> None:
    _out, manifest, ledger, summary = convert(tmp_path, (
        'define narrator = nvl_narrator\n'
        'define config.nvl_list_length = 3\n'
        'define e = Character("Eve")\n'
        'label start:\n'
        '    scene bg\n'
        '    "Morning came slowly."\n'
        '    $ nvl_clear()\n'
        '    "The kettle sang."\n'
        '    centered "Later"\n'
        '    e "You are up early."\n'
        '    extend " Again."\n'
        '    return\n'))
    assert lines(manifest) == [
        (None, "Morning came slowly.", "nvl", None),
        (None, "The kettle sang.", "nvl", True),
        (None, "Later", None, None),
        ("Eve", "You are up early. Again.", None, None)]
    assert manifest["boxes"]["nvl"]["maxLines"] == 3
    assert "text" not in manifest["boxes"]
    assert ledger["textBoxes"]["nvlListLength"] == {
        "maxLines": 3, "source": "game/script.rpy:2"}
    assert "(1 after nvl clear, at most 3 shown)" in summary


def test_a_clear_before_a_menu_starts_each_routes_run(
        tmp_path: Path) -> None:
    """A clear before the menu starts each route's first nvl line's run;
    one at the end of only one route waits on no line after the join.
    The nvl menu itself stays an ordinary choice."""
    _out, manifest, _ledger, _summary = convert(tmp_path, (
        'define n = Character("Nora", kind=nvl)\n'
        'define menu = nvl_menu\n'
        'label start:\n'
        '    scene bg\n'
        '    n "A knock at the door."\n'
        '    nvl clear\n'
        '    menu:\n'
        '        "Open it":\n'
        '            n "I opened it."\n'
        '            nvl clear\n'
        '        "Wait":\n'
        '            n "I waited."\n'
        '    n "The knocking stopped."\n'
        '    return\n'))
    assert lines(manifest) == [
        ("Nora", "A knock at the door.", "nvl", None),
        ("Nora", "I opened it.", "nvl", True),
        ("Nora", "I waited.", "nvl", True),
        ("Nora", "The knocking stopped.", "nvl", None)]
    (decision,) = manifest["branches"]
    assert [r["label"] for r in decision["routes"]] == ["Open it", "Wait"]


def test_a_clear_paragraph_in_an_nvl_monologue(tmp_path: Path) -> None:
    """A monologue paragraph that is exactly `{clear}` is Ren'Py's `nvl
    clear` (docs/plan.md Phase 64 item 12c): no line, and the next nvl
    line starts a new run; the paragraph after it keeps its place
    (`#2`) and its translation, its identifier Ren'Py's."""
    script = (
        'define config.name = _("Pages")\n'
        'define n = Character(_("Nora"), kind=nvl)\n'
        'label start:\n'
        '    scene bg\n'
        '    n """\n'
        '    The rain had stopped.\n'
        '\n'
        '    {clear}\n'
        '\n'
        '    A new page.\n'
        '    """\n'
        '    n "The letter waited."\n'
        '    return\n')
    # Ren'Py's identifiers: the `{clear}` paragraph is never hashed.
    rain = ident("start", 'n "The rain had stopped."')
    page = ident("start", 'n "A new page."')
    letter = ident("start", 'n "The letter waited."')
    assert page == "start_031b6497"
    tl = (f'translate de {rain}:\n'
          '    n "Der Regen war vorbei."\n\n'
          f'translate de {page}:\n'
          '    n "Eine neue Seite."\n\n'
          f'translate de {letter}:\n'
          '    n "Der Brief wartete."\n\n'
          'translate de strings:\n'
          '    old "Pages"\n    new "Seiten"\n'
          '    old "Nora"\n    new "Nora"\n')
    out, manifest, ledger, _summary = convert(tmp_path, script, {"de": tl})
    assert lines(manifest) == [
        ("Nora", "The rain had stopped.", "nvl", None),
        ("Nora", "A new page.", "nvl", True),
        ("Nora", "The letter waited.", "nvl", None)]
    assert ledger["textBoxes"]["nvlClears"] == 1
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    assert [de["items"][i["id"]]["text"] for i in manifest["items"]] == [
        "Der Regen war vorbei.", "Eine neue Seite.",
        "Der Brief wartete."]


def test_a_clear_paragraph_in_an_adv_monologue(tmp_path: Path) -> None:
    """Spoken by an ADV Character, the `{clear}` paragraph still shows
    nothing and changes no band line, as Ren'Py's `nvl clear` only
    empties the NVL page; the next nvl line starts a new run."""
    _out, manifest, _ledger, _summary = convert(tmp_path, (
        'define n = Character("Nora", kind=nvl)\n'
        'define m = Character("Max")\n'
        'label start:\n'
        '    scene bg\n'
        '    n "The rain had stopped."\n'
        '    m """\n'
        '    Are you there?\n'
        '\n'
        '    {clear}\n'
        '\n'
        '    Nora?\n'
        '    """\n'
        '    n "I did not answer."\n'
        '    return\n'))
    assert lines(manifest) == [
        ("Nora", "The rain had stopped.", "nvl", None),
        ("Max", "Are you there?", None, None),
        ("Max", "Nora?", None, None),
        ("Nora", "I did not answer.", "nvl", True)]


def test_show_text_is_a_centred_line(tmp_path: Path) -> None:
    _out, manifest, ledger, summary = convert(tmp_path, (
        'define e = Character("Eve")\n'
        'label start:\n'
        '    scene bg\n'
        '    show text "Chapter One" at truecenter with dissolve\n'
        '    pause 2\n'
        '    hide text with dissolve\n'
        '    e "Where were we?"\n'
        '    return\n'))
    assert lines(manifest) == [(None, "Chapter One", "text", None),
                               ("Eve", "Where were we?", None, None)]
    margin = round(STAGE[1] / 20)
    assert manifest["boxes"] == {"text": {
        "x": margin, "y": margin, "width": STAGE[0] - 2 * margin,
        "height": STAGE[1] - 2 * margin, "size": 7.5, "color": "#ffffff",
        "align": "center", "valign": "center", "names": False}}
    assert ledger["textBoxes"] == {"nvlLines": 0, "nvlClears": 0,
                                   "showTextLines": 1}
    assert "show text 1 line" in summary
    assert not any("text" in r["statement"] for r in ledger["report"])


def test_no_boxes_without_nvl_or_show_text(tmp_path: Path) -> None:
    _out, manifest, ledger, summary = convert(
        tmp_path, 'label start:\n    scene bg\n    "Plain."\n    return\n')
    assert "boxes" not in manifest
    assert "textBoxes" not in ledger
    assert "text boxes:" not in summary


def test_translated_nvl_and_show_text_lines(tmp_path: Path) -> None:
    script = (
        'define config.name = _("Pages")\n'
        'define n = Character(_("Nora"), kind=nvl)\n'
        'label start:\n'
        '    scene bg\n'
        '    show text "Chapter One"\n'
        '    pause\n'
        '    n "The rain had not stopped."\n'
        '    nvl clear\n'
        '    n "Then the letter came."\n'
        '    return\n')
    rain = ident("start", 'n "The rain had not stopped."')
    letter = ident("start", "nvl clear", 'n "Then the letter came."')
    tl = (
        f'translate de {rain}:\n'
        '    n "Es regnete immer noch."\n\n'
        f'translate de {letter}:\n'
        '    nvl clear\n'
        '    n "Dann kam der Brief."\n\n'
        'translate de strings:\n'
        '    old "Chapter One"\n    new "Erstes Kapitel"\n'
        '    old "Pages"\n    new "Seiten"\n'
        '    old "Nora"\n    new "Nora"\n')
    out, manifest, _ledger, _summary = convert(tmp_path, script, {"de": tl})
    assert lines(manifest) == [
        (None, "Chapter One", "text", None),
        ("Nora", "The rain had not stopped.", "nvl", None),
        ("Nora", "Then the letter came.", "nvl", True)]
    de = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    assert [de["items"][i["id"]]["text"] for i in manifest["items"]] == [
        "Erstes Kapitel", "Es regnete immer noch.",
        "Dann kam der Brief."]


# --------------------------------------------------------------------------
# NVL speakers built by the game's Python (Phase 64 item 14b)
# --------------------------------------------------------------------------

def test_an_nvl_character_subclass_speaks_in_the_nvl_box(
        tmp_path: Path) -> None:
    """A subclass of `NVLCharacter`, directly or through the game's own
    class with an `__init__` passing its name on, names its Character and
    puts its lines in the `nvl` box, a new run after `nvl clear`; a
    property made with `kind=self` is NVL too. A subclass of
    `ADVCharacter` stays in the band even made with `kind=nvl`, as
    Ren'Py's class decides the mode."""
    script = (
        'init python:\n'
        '    class Diary(NVLCharacter):\n'
        '        @property\n'
        '        def th(self):\n'
        '            return Character(self.name + " (thinking)", kind=self)\n'
        '    class Journal(Diary):\n'
        '        def __init__(self, name, **kwargs):\n'
        '            super().__init__(name, **kwargs)\n'
        '    class Voiced(ADVCharacter):\n'
        '        pass\n'
        'define d = Diary("Dee", color="#00aa00")\n'
        'define j = Journal("Jo")\n'
        'define v = Voiced("Vic", kind=nvl)\n'
        + 'label start:\n    scene bg\n' +
        '    d "The first page."\n'
        '    j "A second hand."\n'
        '    nvl clear\n'
        '    d.th "A new page."\n'
        '    v "Out loud."\n'
        '    return\n')
    _out, manifest, ledger, _summary = convert(tmp_path, script)
    assert lines(manifest) == [
        ("Dee", "The first page.", "nvl", None),
        ("Jo", "A second hand.", "nvl", None),
        ("Dee (thinking)", "A new page.", "nvl", True),
        ("Vic", "Out loud.", None, None)]
    assert manifest["characters"] == {
        "Dee": {"nameColor": "#00aa00"},
        "Dee (thinking)": {"nameColor": "#00aa00"}}
    assert ledger["textBoxes"] == {"nvlLines": 3, "nvlClears": 1,
                                   "showTextLines": 0}


def test_nvl_characters_held_in_dicts_and_made_in_python(
        tmp_path: Path) -> None:
    """A Character the converter resolves as the story runs speaks in NVL
    mode by its own kind: a dict literal's part (`kind=nvl`, an
    `NVLCharacter`, a kind naming a nameless NVL define), a copy of one,
    one the game's function makes, a dict filled by key at init; an ADV
    one beside them stays in the band."""
    script = (
        'define page = Character(None, kind=nvl)\n'
        'define cast = {"a": Character("Ann", kind=nvl),\n'
        '               "b": NVLCharacter("Bo"),\n'
        '               "c": Character("Cy"),\n'
        '               "e": Character("Eve", kind=page)}\n'
        'init python:\n'
        '    def writer(name):\n'
        '        return Character(name, kind=nvl)\n'
        '    chars = {}\n'
        '    chars["f"] = writer("Fay")\n'
        + 'label start:\n    scene bg\n' +
        '    cast["a"] "One."\n'
        '    $ b = cast["b"]\n'
        '    b "Two."\n'
        '    cast["c"] "Three."\n'
        '    nvl clear\n'
        '    cast["e"] "Four."\n'
        '    chars["f"] "Five."\n'
        '    return\n')
    _out, manifest, _ledger, _summary = convert(tmp_path, script)
    assert lines(manifest) == [
        ("Ann", "One.", "nvl", None),
        ("Bo", "Two.", "nvl", None),
        ("Cy", "Three.", None, None),
        ("Eve", "Four.", "nvl", True),
        ("Fay", "Five.", "nvl", None)]
