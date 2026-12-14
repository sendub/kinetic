"""`%(name)s` fields in text (docs/plan.md Phase 67 item 9b;
docs/extracting.md, "Variables in text").

Ren'Py formats a line's and a menu's texts with Python's `%` against the
store while ``config.old_substitutions`` is on, the default
(``renpy.say`` and ``renpy.menu``, ``what % tag_quoting_dict``): a
`%(name)s` shows the store variable `name`, a text's `{` doubled, `%%` is
one `%` (and `%%(name)s` a literal `%(name)s`), then the `[` fields are
filled. The converter fills them as it fills `[name]` fields, from the
same values (`define`, `default`, the story's own lines, `--values`), and
keeps one it cannot work out as written, reported. A `tl` dialogue
block's line is formatted as the line is; a `show text` string and a
`translate strings` block's `new` are not. Each case is a synthetic
project extracted end to end, with no browser.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

import pytest
from PIL import Image

from kinetic_extract import interpolation
from kinetic_extract.cli import main as cli_main

from test_renpy_translations import ident, lang_file

REPO_ROOT = Path(__file__).resolve().parents[2]
# The release whose converter showed `%(name)s` as written.
BEFORE = "v1.21.0"
START = 'label start:\n    scene bg\n'


def write_game(root: Path, script: str,
               tl: dict[str, str] | None = None) -> Path:
    """A one-script project under ``root``; its folder."""
    game = root / "proj" / "game"
    (game / "images").mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 18), (40, 60, 80)).save(game / "images" / "bg.png")
    (game / "script.rpy").write_text(script, encoding="utf-8")
    for name, text in (tl or {}).items():
        (game / "tl" / name).mkdir(parents=True)
        (game / "tl" / name / "script.rpy").write_text(text,
                                                       encoding="utf-8")
    return game.parent


def extract(tmp_path: Path, script: str, *args: str,
            tl: dict[str, str] | None = None
            ) -> tuple[Path, dict, dict, str]:
    """Extract a one-script project; (folder, manifest, ledger, stdout
    and stderr)."""
    project = write_game(tmp_path, script, tl)
    out = tmp_path / "out"
    said = StringIO()
    with redirect_stdout(said), redirect_stderr(said):
        assert cli_main([str(project), str(out), *args]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    ledger = json.loads((out / "build-ledger.json").read_text("utf-8"))
    return out, manifest, ledger, said.getvalue()


def lines(manifest: dict) -> list[tuple[str | None, str]]:
    return [(i.get("speaker"), i["text"]) for i in manifest["items"]
            if "text" in i]


def kept(ledger: dict) -> dict[str, tuple[int, str]]:
    """The ledger's kept expressions: count and why."""
    return {e["expression"]: (e["count"], e["why"])
            for e in ledger["interpolations"]["byVariable"]}


def notes_of(ledger: dict) -> list[str]:
    return [n for i in ledger["items"].values() for n in i.get("notes", [])]


# --- Python's reading of the text --------------------------------------------

@pytest.mark.parametrize(("text", "shown"), [
    ("Hi %(name)s.", "Hi Ann."),
    ("100%% %(name)s", "100% Ann"),
    # `%%(name)s` is a literal `%(name)s`: Python reads the text in one
    # pass, so `%%` first, then `(`.
    ("%%(name)s and %(name)s", "%(name)s and Ann"),
    ("%%%(name)s", "%Ann"),
    # Flags, width, precision and the conversion, as Python applies them.
    ("%(n)03d|%(x).2f|%(name)-5s|%(n)+d|%(x)e",
     "007|2.50|Ann  |+7|2.500000e+00"),
    ("%(name)r %(n)x %(n)o %(n)c", "'Ann' 7 7 \x07"),
    # A text's `{` doubled, as Ren'Py's TagQuotingDict doubles it.
    ("%(brace)s %(brace)r", "A{{b} 'A{{b}'"),
    # The `[` fields are filled after, in what that gives too.
    ("[n] %(name)s %(again)s", "7 Ann Ann!"),
])
def test_a_text_is_formatted_as_python_formats_it(text: str,
                                                  shown: str) -> None:
    values = {"name": "Ann", "n": 7, "x": 2.5, "brace": "A{b}",
              "again": "[name]!"}
    got = interpolation.substitute(
        text, lambda key: values.get(key, interpolation.Unknown("unset")),
        percent=True)
    assert got.text == shown
    assert got.kept == []


@pytest.mark.parametrize(("text", "why"), [
    ("Broken %(name 100%%", "its key never closes"),
    ("A %(n)*d width", "takes a width from no argument"),
    ("Ends %(n)", "no conversion"),
    ("A %(n)z here", "'z' is no conversion"),
])
def test_a_text_python_refuses_is_kept_whole(text: str, why: str) -> None:
    got = interpolation.substitute(text, lambda key: 7, percent=True)
    assert got.text == text
    assert why in got.kept[0][1]


# --- Extracted -----------------------------------------------------------

def test_a_field_from_a_default_shows_its_value(tmp_path: Path) -> None:
    script = (
        'default name = "Ann"\n'
        'define e = Character("Eve")\n'
        + START +
        '    e "Hi %(name)s, I\'m 100%% sure."\n'
        '    "%%(name)s is how it is written; %(name)s is how it shows."\n'
        '    "Only 50%% off."\n'
        '    return\n')
    _out, manifest, ledger, _said = extract(tmp_path, script)
    assert lines(manifest) == [
        ("Eve", "Hi Ann, I'm 100% sure."),
        (None, "%(name)s is how it is written; Ann is how it shows."),
        (None, "Only 50% off.")]
    assert ledger["interpolations"]["kept"] == []
    assert "filled %(name)s as 'Ann'" in notes_of(ledger)


def test_a_value_set_along_the_story_and_a_character(tmp_path: Path) -> None:
    script = (
        'define e = Character("Eve")\n'
        'default gold = 0\n'
        + START +
        '    $ gold = 12\n'
        '    "%(e)s has %(gold)03d coins, [gold] in all."\n'
        '    return\n')
    _out, manifest, ledger, _said = extract(tmp_path, script)
    assert lines(manifest) == [(None, "Eve has 012 coins, 12 in all.")]
    assert ledger["interpolations"]["kept"] == []


def test_one_it_cannot_work_out_is_kept_and_reported(tmp_path: Path) -> None:
    script = (
        'default count = "many"\n'
        + START +
        '    $ hero = renpy.input("Your name?")\n'
        '    "Hi %(hero)s, 50%% done, %(a.b)s and %(count)d, [count]."\n'
        '    return\n')
    _out, manifest, ledger, _said = extract(tmp_path, script)
    assert lines(manifest) == [
        (None, "Hi %(hero)s, 50% done, %(a.b)s and %(count)d, many.")]
    why = kept(ledger)
    assert why["hero"] == (1, "is what the reader types (renpy.input "
                              "with no default)")
    assert why["a.b"][1] == ("is no variable's name: Ren'Py shows "
                             "<a.b unbound>")
    assert why["count"][1].startswith("its format '%d' does not fit")
    entry, = ledger["interpolations"]["kept"]
    assert [f["field"] for f in entry["fields"]] == [
        "%(hero)s", "%(a.b)s", "%(count)d"]


def test_values_gives_one_it_cannot_work_out(tmp_path: Path) -> None:
    script = (
        START +
        '    $ hero = renpy.input("Your name?")\n'
        '    "Hi %(hero)s."\n'
        '    return\n')
    given = tmp_path / "values.json"
    given.write_text(json.dumps({"hero": "Kim"}), encoding="utf-8")
    _out, manifest, ledger, said = extract(tmp_path, script,
                                           "--values", str(given))
    assert lines(manifest) == [(None, "Hi Kim.")]
    assert ledger["interpolations"]["kept"] == []
    assert "no text the converter read shows 'hero'" not in said


def test_menu_captions_and_choices_are_formatted(tmp_path: Path) -> None:
    script = (
        'default name = "Ann"\n'
        + START +
        '    menu:\n'
        '        "Where to, %(name)s? 100%% sure?"\n'
        '        "Go with %(name)s":\n'
        '            "Went."\n'
        '        "Stay, 100%%":\n'
        '            "Stayed."\n'
        '    return\n')
    _out, manifest, ledger, _said = extract(tmp_path, script)
    branch, = manifest["branches"]
    assert branch["prompt"] == "Where to, Ann? 100% sure?"
    assert [r["label"] for r in branch["routes"]] == ["Go with Ann",
                                                      "Stay, 100%"]
    assert ledger["interpolations"]["kept"] == []


def test_an_extend_joins_before_it_formats(tmp_path: Path) -> None:
    """Ren'Py's `extend` says the line's text and its own as written,
    joined, and formats the whole."""
    script = (
        'default name = "Ann"\n'
        'define e = Character("Eve")\n'
        + START +
        '    e "Hi %(name)s,"\n'
        '    extend " 50%% more."\n'
        '    e "Off 50%%, "\n'
        '    extend "%(name)s."\n'
        '    return\n')
    _out, manifest, _ledger, _said = extract(tmp_path, script)
    assert lines(manifest) == [("Eve", "Hi Ann, 50% more."),
                               ("Eve", "Off 50%, Ann.")]


def test_a_show_text_string_is_not_formatted(tmp_path: Path) -> None:
    script = (
        'default name = "Ann"\n'
        + START +
        '    show text "Rate %(name)s 100%%"\n'
        '    "After."\n'
        '    return\n')
    _out, manifest, _ledger, _said = extract(tmp_path, script)
    assert lines(manifest)[0] == (None, "Rate %(name)s 100%%")


def test_a_tl_line_is_formatted_and_strings_new_is_not(
        tmp_path: Path) -> None:
    """A dialogue block's line is a say statement, formatted as the line
    is. A choice holding a field is formatted before Ren'Py looks it up
    in `strings`, so its `old`, as written, translates nothing; a choice
    without one is translated, its `new` shown as written."""
    script = (
        'default name = "Ann"\n'
        'define e = Character("Eve")\n'
        + START +
        '    e "Hi %(name)s, 100%% sure."\n'
        '    menu:\n'
        '        "Go with %(name)s":\n'
        '            "Went."\n'
        '        "Stay %%(name)s":\n'
        '            "Stayed."\n'
        '    return\n')
    hi = ident("start", 'e "Hi %(name)s, 100%% sure."')
    tl = (f'translate de {hi}:\n'
          '    e "Hallo %(name)s, 100%% sicher."\n\n'
          'translate de strings:\n'
          '    old "Go with %(name)s"\n    new "Mit %(name)s gehen"\n'
          '    old "Stay %(name)s"\n    new "Bleib %(name)s, 5%%"\n')
    out, manifest, _ledger, _said = extract(tmp_path, script, tl={"de": tl})
    assert lines(manifest)[0] == ("Eve", "Hi Ann, 100% sure.")
    de = lang_file(out, "de")
    said = {i["id"]: i["text"] for i in manifest["items"] if "text" in i}
    assert {said[k]: v["text"] for k, v in de["items"].items()} == {
        "Hi Ann, 100% sure.": "Hallo Ann, 100% sicher."}
    branch, = manifest["branches"]
    assert [r["label"] for r in branch["routes"]] == ["Go with Ann",
                                                      "Stay %(name)s"]
    routes = de["decisions"][branch["id"]]["routes"]
    stay = branch["routes"][1]["id"]
    assert {k: v["text"] for k, v in routes.items()} == {
        stay: "Bleib %(name)s, 5%%"}


# --- Matching a folder converted before ---------------------------------

LINES = (
    'default name = "Ann"\n'
    'define e = Character("Eve")\n'
    + START +
    '    e "Morning."\n'
    '    e "Hi %(name)s."\n'
    '    e "Bye %(name)s, 100%% sure."\n'
    '    e "Evening."\n'
    '    return\n')


def test_previous_matches_a_folder_converted_before(
        tmp_path: Path) -> None:
    """A folder an older converter wrote, with `%(name)s` as written,
    gives each line its id, each matched as itself, none reworded."""
    release = tmp_path / "release"
    release.mkdir()
    files = ["VERSION", "player/package.json", "converter/pyproject.toml",
             "converter/kinetic_extract", "converter/media-tools.json",
             "converter/condition-words.json", "converter/vendor",
             "docs/content-schema.json", "docs/lang.schema.json",
             "docs/part-holds.json", "docs/text-tags.json"]
    archive = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "archive", BEFORE, *files],
        capture_output=True, check=True, timeout=120).stdout
    subprocess.run(["tar", "-x", "-C", str(release)], input=archive,
                   check=True, timeout=120)
    project = write_game(tmp_path / "game", LINES)
    old = tmp_path / "old"
    code = ("import sys\n"
            f"sys.path.insert(0, {str(release / 'converter')!r})\n"
            "import kinetic_extract\n"
            f"assert kinetic_extract.__file__.startswith({str(release)!r})\n"
            "from kinetic_extract.cli import main\n"
            f"sys.exit(main([{str(project)!r}, {str(old)!r}]))\n")
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True,
                          text=True, timeout=600)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    shutil.rmtree(release)
    shipped = json.loads((old / "manifest.json").read_text("utf-8"))
    assert [t for _s, t in lines(shipped)] == [
        "Morning.", "Hi %(name)s.", "Bye %(name)s, 100%% sure.", "Evening."]
    # The lines swapped, so matching by place would pair them wrongly.
    swapped = LINES.replace('    e "Hi %(name)s."\n', "").replace(
        '    e "Evening."\n', '    e "Evening."\n    e "Hi %(name)s."\n')
    _out, manifest, ledger, said = extract(
        tmp_path / "next", swapped, "--previous", str(old))
    ids = {t: i["id"] for i in shipped["items"] if "text" in i
           for t in [i["text"]]}
    now = {i["text"]: i["id"] for i in manifest["items"] if "text" in i}
    assert now["Hi Ann."] == ids["Hi %(name)s."]
    assert now["Bye Ann, 100% sure."] == ids["Bye %(name)s, 100%% sure."]
    record = ledger["previousIds"]["items"]
    assert record["new"] == 0 and record["reworded"] == 0, record
