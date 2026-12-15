"""Escapes and tabs in strings as Ren'Py reads them (docs/plan.md Phase 67
item 9; docs/extracting.md, "Spaces in strings").

Ren'Py 8's ``Lexer.string`` (``renpy/lexer.py``, 8.5 read) reads a say
statement's or a menu's string: unless raw, every run of spaces and line
breaks one space, a tab kept, beside a line break too; then its escapes
(``dequote``): ``\\n`` a line break, ``\\{`` ``{{``, ``\\[`` ``[[``,
``\\%`` ``%%``, ``\\uXXXX`` its character and any other character itself,
so ``\\t`` is ``t`` and ``\\'`` a quote. ``renpy.say`` and ``renpy.menu``
then format the text with ``%`` (``config.old_substitutions``), so
``%%`` shows ``%``, a raw string's too. A speaker's string, a
Character's name and a ``translate strings`` block's ``old`` and ``new``
are Python: ``\\t`` a tab, ``\\'`` a quote, an unknown escape kept with
its backslash, ``%%`` as written. Folders, ids and PO files made by
1.21.0, which kept those escapes with their backslash, still match.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Any

import pytest

from kinetic_extract import kinetic_cli
from kinetic_extract import translations as tl
from kinetic_extract.cli import main as extract_main
from kinetic_extract.parser import parse_file
from kinetic_extract.previous_ids import match

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = REPO_ROOT / "fixtures" / "renpy_demo"
# The release whose converter kept the escapes with their backslash.
BEFORE = "v1.21.0"


def dialogue(script: str) -> list[tuple[str | None, str]]:
    """(speaker, text) of each line `script` (a label's body) says."""
    parsed = parse_file("label start:\n" + script + "    return\n",
                        "game/script.rpy")
    assert parsed.reports == []
    return [(e.speaker, e.text) for e in parsed.events
            if e.kind == "dialogue"]


@pytest.mark.parametrize(("literal", "text"), [
    # An escape Ren'Py has no meaning for is the bare character.
    ('"Tab\\tor not."', "Tabtor not."),
    ('"It\\\'s late."', "It's late."),
    ("'It\\'s late.'", "It's late."),
    ('"A \\qiet \\}night."', "A qiet }night."),
    # \% is %%, shown %; a %% written so is shown % too.
    ('"Fully 100\\% sure."', "Fully 100% sure."),
    ('"Half 50%% off."', "Half 50% off."),
    # \{ and \[ are {{ and [[, which the item texts keep as literal.
    ('"A \\{brace\\} here."', "A {{brace} here."),
    ('"A \\[bracket] here."', "A [[bracket] here."),
    # \uXXXX is its character.
    ('"Caf\\u00e9 \\u41."', "Café A."),
    # A tab beside a line break stays; the break and spaces one space.
    ('"Tab at the end\t\n        of a line."',
     "Tab at the end\t of a line."),
    ('"Tab at the start\n\t of a line."', "Tab at the start \t of a line."),
    # A raw string keeps its backslashes and line breaks; %% is %.
    ('r"Raw 100%% \\t kept."', "Raw 100% \\t kept."),
    ('r"Raw over\n    two lines."', "Raw over\n    two lines."),
])
def test_a_line_reads_its_escapes_as_ren_py_does(literal: str,
                                                 text: str) -> None:
    assert dialogue(f"    e {literal}\n") == [("e", text)]
    assert dialogue(f"    {literal}\n") == [(None, text)]


def test_a_triple_quoted_string_reads_them_too() -> None:
    script = ('    """It\\\'s 100\\% \\{so\\}.\n'
              '\n'
              '    Second\\tone, 50%% left."""\n'
              '    e r"""Raw 10%% \\t."""\n')
    assert dialogue(script) == [
        (None, "It's 100% {{so}."),
        (None, "Secondtone, 50% left."),
        ("e", "Raw 10% \\t."),
    ]


def test_a_speakers_string_is_python() -> None:
    # A say statement's speaker is a Python expression to Ren'Py.
    assert dialogue('    "Old\\tMan\\\'s \\x41 \\%%" "Evening."\n') == [
        ("Old\tMan's A \\%%", "Evening.")]


def test_a_characters_name_is_python(tmp_path: Path) -> None:
    from test_renpy_translations import walk
    game = tmp_path / "game"
    game.mkdir()
    (game / "script.rpy").write_text(
        'define e = Character("Eve\\\'s\\tghost")\n'
        'label start:\n'
        '    scene black\n'
        '    e "Boo."\n', encoding="utf-8")
    speakers = {r.item.get("speaker") for r in walk(game)
                if r.item.get("text")}
    assert speakers == {"Eve's\tghost"}


def test_choices_and_captions_read_their_escapes_as_lines_do() -> None:
    script = ('    menu:\n'
              '        "Which\\tway, it\\\'s 100\\%?"\n'
              '        "Go \\{left\\}":\n'
              '            e "Left."\n'
              '        "Go 50%% right" if True:\n'
              '            e "Right."\n')
    parsed = parse_file("label start:\n" + script + "    return\n",
                        "game/script.rpy")
    menu, = parsed.menus
    assert menu.caption == "Whichtway, it's 100%?"
    assert menu.choices == ["Go {{left}", "Go 50% right"]


def test_a_say_menuitem_prompt_reads_its_escapes() -> None:
    script = ('    menu:\n'
              '        e "Tea\\tor 100\\% cocoa?"\n'
              '        "Tea":\n'
              '            e "Tea."\n'
              '        "Cocoa":\n'
              '            e "Cocoa."\n')
    parsed = parse_file("label start:\n" + script + "    return\n",
                        "game/script.rpy")
    menu, = parsed.menus
    assert menu.caption == "Teator 100% cocoa?"


def ident(label: str, code: str) -> str:
    """Ren'Py's translation identifier of one say statement's code."""
    digest = hashlib.md5((code + "\r\n").encode("utf-8")).hexdigest()[:8]
    return f"{label}_{digest}"


def test_translations_read_their_escapes_as_ren_py_does(
        tmp_path: Path) -> None:
    """A dialogue block's say statement reads as a line does; `translate
    strings` is Python, and its `old` is the choice's text as Ren'Py
    shows it, so it finds the choice."""
    game = tmp_path / "proj" / "game"
    (game / "tl" / "de").mkdir(parents=True)
    (game / "script.rpy").write_text(
        'define e = Character("Eve")\n'
        'label start:\n'
        '    scene black\n'
        '    e "It\\\'s 100\\% done."\n'
        '    menu:\n'
        '        "Pick\\tone, it\\\'s 50%% off":\n'
        '            e "Picked."\n'
        '        "Leave":\n'
        '            e "Left."\n'
        '    return\n', encoding="utf-8")
    done = ident("start", 'e "It\'s 100%% done."')
    (game / "tl" / "de" / "script.rpy").write_text(
        f'# game/script.rpy:4\n'
        f'translate de {done}:\n'
        '\n'
        '    # e "It\\\'s 100\\% done."\n'
        '    e "Es\\tist zu 100\\% fertig."\n'
        '\n'
        'translate de strings:\n'
        '\n'
        '    old "Picktone, it\'s 50% off"\n'
        '    new "Nimm\\teins, es\\\'s g\\u00fcnstig"\n', encoding="utf-8")
    de = tl.read_tl(game)["de"]
    block, = de.blocks
    assert block.texts == ["Estist zu 100% fertig."]
    assert de.strings == {
        "Picktone, it's 50% off": "Nimm\teins, es's günstig"}
    out = tmp_path / "out"
    with redirect_stdout(StringIO()):
        assert extract_main([str(game.parent), str(out)]) == 0
    manifest = json.loads((out / "manifest.json").read_text("utf-8"))
    lang = json.loads((out / "lang" / "de.json").read_text("utf-8"))
    said = {i["text"]: i["id"] for i in manifest["items"] if "text" in i}
    assert lang["items"][said["It's 100% done."]]["text"] == \
        "Estist zu 100% fertig."
    route, = [r for b in manifest["branches"] for r in b["routes"]
              if r["label"] == "Picktone, it's 50% off"]
    routes = {r: v for d in lang.get("decisions", {}).values()
              for r, v in d.get("routes", {}).items()}
    assert routes[route["id"]]["text"] == "Nimm\teins, es's günstig"


# --------------------------------------------------------------------------
# Matching what an older converter wrote
# --------------------------------------------------------------------------

def text(item_id: str, said: str, speaker: str | None = None
         ) -> dict[str, Any]:
    item: dict[str, Any] = {"id": item_id, "type": "text", "text": said}
    if speaker is not None:
        item["speaker"] = speaker
    return item


def test_texts_match_with_their_escapes_read() -> None:
    """Two lines by one speaker swapped, written before with the escapes
    kept: each finds its own, where matching on the exact text would
    have paired them by place, the wrong way round."""
    old = {"schemaVersion": 1, "items": [
        text("a", "It\\'s 100\\% \\{done\\}, caf\\u00e9.", "e"),
        text("b", "Tab\\tor 50%% not.", "e")]}
    new = {"schemaVersion": 1, "items": [
        text("n-b", "Tabtor 50% not.", "e"),
        text("n-a", "It's 100% {{done}, café.", "e")]}
    ids = match(new, old)
    ids.apply_manifest(new)
    assert [i["id"] for i in new["items"]] == ["b", "a"]
    assert ids.tallies["items"].new == 0


def test_speakers_match_with_their_escapes_read() -> None:
    """A Character name written before with `\\'` and `\\t` kept (Python
    reads a quote and a tab) is the speaker it is now."""
    old = {"schemaVersion": 1, "items": [
        text("a", "One.", "Eve\\'s\\tghost"), text("b", "Two.", "Ana"),
        text("c", "Three.", "Eve\\'s\\tghost")]}
    new = {"schemaVersion": 1, "items": [
        text("n-x", "Added.", "Ana"),
        text("n-a", "One.", "Eve's\tghost"), text("n-b", "Two.", "Ana"),
        text("n-c", "Three.", "Eve's\tghost")]}
    ids = match(new, old)
    ids.apply_manifest(new)
    assert [i["id"] for i in new["items"]] == ["n-x", "a", "b", "c"]
    assert ids.tallies["items"].new == 1


# The demo game's lines and choice with escapes and a tab beside a line
# break, and a Character's name with an escaped quote.
ESCAPE_EDITS = [
    ('    a "Welcome to the house."\n',
     '    a "Welcome to Ana\\\'s house, 100\\% \\warm, 50%% \\lit\t\n'
     '       tonight."\n'),
    ('        "Walk the garden path":\n',
     '        "Walk the garden\\\'s path\\tway":\n'),
    ('define d = Character("Dmitri")\n',
     'define d = Character("Dmitri\\\'s ghost")\n'),
    # The story ends at the late night: the small hours (Phase 67 item
    # 12) hold the stops 1.21.0 made and this converter does not, which
    # would change the items these tests match by id.
    ('    jump small_hours\n', '    return\n'),
]
LINE_NOW = "Welcome to Ana's house, 100% warm, 50% lit\t tonight."
LINE_BEFORE = "Welcome to Ana\\'s house, 100\\% \\warm, 50%% \\lit tonight."
LABEL_NOW = "Walk the garden's pathtway"
LABEL_BEFORE = "Walk the garden\\'s path\\tway"
SPEAKER_NOW = "Dmitri's ghost"
SPEAKER_BEFORE = "Dmitri\\'s ghost"
ADDED = "The harbour lights are out tonight."


def project(root: Path, name: str, edits: list[tuple[str, str]]) -> Path:
    """A copy of the demo game under `root/name` with each (old, new)
    replacement made once in its script."""
    dest = root / name
    shutil.copytree(FIXTURE, dest)
    script = dest / "game" / "script.rpy"
    source = script.read_text("utf-8")
    for old, new in edits:
        assert old in source, old
        source = source.replace(old, new, 1)
    script.write_text(source, "utf-8")
    return dest


def extract(game: Path, out: Path, *more: str) -> str:
    """Extract `game` into `out` with this converter; the summary."""
    buf = StringIO()
    with redirect_stdout(buf):
        assert extract_main([str(game), str(out), *more]) == 0
    return buf.getvalue()


def extract_before(release: Path, game: Path, out: Path) -> None:
    """Extract `game` into `out` with the converter of `release`, a copy
    of that release's files, its package first on the path."""
    code = ("import sys\n"
            f"sys.path.insert(0, {str(release / 'converter')!r})\n"
            "import kinetic_extract\n"
            f"assert kinetic_extract.__file__.startswith({str(release)!r})\n"
            "from kinetic_extract.cli import main\n"
            f"sys.exit(main([{str(game)!r}, {str(out)!r}]))\n")
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True,
                          text=True, timeout=600)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]


@pytest.fixture(scope="module")
def before(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """(the escape game, its folder as 1.21.0's converter wrote it)."""
    root = tmp_path_factory.mktemp("escapes")
    release = root / "release"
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
    game = project(root, "harbour", ESCAPE_EDITS)
    old = root / "old"
    extract_before(release, game, old)
    return game, old


def read(out: Path, name: str = "manifest.json") -> Any:
    return json.loads((out / name).read_text("utf-8"))


def line_of(manifest: dict, said: str) -> dict[str, Any]:
    found = [i for i in manifest["items"] if i.get("text") == said]
    assert len(found) == 1, said
    return found[0]


def route_labels(manifest: dict) -> dict[str, str]:
    return {r["id"]: r["label"] for b in manifest["branches"]
            for r in b["routes"]}


def test_the_older_converter_kept_the_escapes(before) -> None:
    """The folder the tests below match against is what 1.21.0 wrote."""
    _game, old = before
    manifest = read(old)
    assert line_of(manifest, LINE_BEFORE)
    assert LABEL_BEFORE in route_labels(manifest).values()
    assert SPEAKER_BEFORE in {i.get("speaker") for i in manifest["items"]}


def test_previous_keeps_a_folder_converted_by_1_21_0(
        before, tmp_path: Path) -> None:
    game, old = before
    out = tmp_path / "next"
    said = extract(game, out, "--previous", str(old))
    shipped, new = read(old), read(out)
    assert [i["id"] for i in new["items"]] == \
        [i["id"] for i in shipped["items"]]
    assert line_of(new, LINE_NOW)["id"] == line_of(shipped, LINE_BEFORE)["id"]
    assert route_labels(new) == {
        k: v.replace(LABEL_BEFORE, LABEL_NOW)
        for k, v in route_labels(shipped).items()}
    speakers = {i["id"]: i.get("speaker") for i in new["items"]}
    assert speakers == {
        i["id"]: (SPEAKER_NOW if i.get("speaker") == SPEAKER_BEFORE
                  else i.get("speaker")) for i in shipped["items"]}
    record = read(out, "build-ledger.json")["previousIds"]
    assert record["items"] == {"matched": len(shipped["items"]), "new": 0,
                               "dropped": [], "reworded": 0, "moved": 0}
    assert "reworded" not in said


def test_ids_match_keeps_a_folder_converted_by_1_21_0(
        before, tmp_path: Path, capsys) -> None:
    """NEW, the game with a line added near the start, takes every id of
    OLD, converted by 1.21.0: the lines with escapes as themselves, not
    reworded in place, and Dmitri's lines by the speaker he is now."""
    game, old = before
    added = ESCAPE_EDITS[0][1]
    (tmp_path / "next").mkdir()
    edits = [*ESCAPE_EDITS, (added, f'{added}    a "{ADDED}"\n')]
    new = tmp_path / "new"
    extract(project(tmp_path / "next", "harbour", edits), new)
    out = tmp_path / "out"
    try:
        code = kinetic_cli.main(["ids", "match", str(old), str(new),
                                 "--out", str(out)])
    except SystemExit as stopped:
        code = stopped.code
    got = capsys.readouterr()
    assert code == 0, got.err
    shipped, matched = read(old), read(out)
    assert f"items {len(shipped['items'])} matched, 1 new, 0 dropped" \
        in got.out
    assert "reworded" not in got.out
    line_id = line_of(shipped, LINE_BEFORE)["id"]
    assert line_of(matched, LINE_NOW)["id"] == line_id
    assert {r["id"] for b in matched["branches"] for r in b["routes"]} \
        == {r["id"] for b in shipped["branches"] for r in b["routes"]}
    by_id = {i["id"]: i for i in matched["items"]}
    for item in shipped["items"]:
        if item.get("speaker") == SPEAKER_BEFORE:
            assert by_id[item["id"]]["speaker"] == SPEAKER_NOW
            assert by_id[item["id"]].get("text") == item.get("text")


def test_a_po_exported_from_1_21_0_imports_as_current(
        before, tmp_path: Path) -> None:
    """A PO file exported from the folder 1.21.0 wrote has the line's
    and the route label's old texts as msgids: imported into the folder
    converted now, each is the same text, translated and not stale."""
    game, old = before
    tool = REPO_ROOT / "tools" / "translations.py"
    po_file = tmp_path / "ja.po"
    proc = subprocess.run(
        [sys.executable, str(tool), "export", str(old), "ja", "--out",
         str(po_file)], capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    po = po_file.read_text("utf-8")
    line_id = line_of(read(old), LINE_BEFORE)["id"]
    for before_text in (LINE_BEFORE, LABEL_BEFORE):
        msgid = 'msgid "' + before_text.replace("\\", "\\\\") + '"'
        assert msgid in po, before_text
        po = po.replace(msgid + '\nmsgstr ""',
                        msgid + '\nmsgstr "訳した文。"')
    po_file.write_text(po, "utf-8")
    new = tmp_path / "new"
    extract(game, new, "--previous", str(old))
    proc = subprocess.run(
        [sys.executable, str(tool), "import", str(new), str(po_file)],
        capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    assert "has changed since this PO file was exported" not in proc.stderr
    lang = read(new, "lang/ja.json")
    from kinetic_extract.language_file import base_hash
    assert lang["items"][line_id] == {"text": "訳した文。",
                                      "from": base_hash(LINE_NOW)}
    route_id = next(k for k, v in route_labels(read(new)).items()
                    if v == LABEL_NOW)
    labels = {r: v for d in lang["decisions"].values()
              for r, v in d.get("routes", {}).items()}
    assert labels[route_id] == {"text": "訳した文。",
                                "from": base_hash(LABEL_NOW)}
