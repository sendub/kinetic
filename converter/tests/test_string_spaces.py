"""Spaces in strings follow Ren'Py's lexer (docs/plan.md Phase 66 item 7;
docs/extracting.md, "Say statements").

Ren'Py 8.1 and later read a say statement's or a menu choice's string
with ``Lexer.string``: unless raw, every run of spaces and newlines
(``[ \\n]+``) becomes one space, and only then are the escapes read, so
``\\n`` stays a line break and an escaped space ``\\ `` a space no run
swallows; a tab is not collapsed. ``Lexer.triple_string`` makes each
paragraph's line breaks and runs of spaces one space. A raw string keeps
its text as written. A speaker's string and a ``translate strings``
block's ``old`` and ``new`` are Python expressions to Ren'Py, which keep
their spaces. Folders and PO files made before the change, which kept
every space, still match (test_previous_ids, test_ids_match and
tools/test_translations.py cover those).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from kinetic_extract import translations as tl
from kinetic_extract.parser import parse_file


def dialogue(script: str) -> list[tuple[str | None, str]]:
    """(speaker, text) of each line `script` (a label's body) says."""
    parsed = parse_file("label start:\n" + script + "    return\n",
                        "game/script.rpy")
    assert parsed.reports == []
    return [(e.speaker, e.text) for e in parsed.events
            if e.kind == "dialogue"]


@pytest.mark.parametrize(("literal", "text"), [
    # Runs of spaces are one space.
    ('"Well,  then.   Go."', "Well, then. Go."),
    ("'Single  quoted,  it\\'s  one.'", "Single quoted, it's one."),
    ("`Back  quoted.`", "Back quoted."),
    # A tab is no space to the rule (Ren'Py 8.1 and later): it stays.
    ('"A\ttab,\t\tkept."', "A\ttab,\t\tkept."),
    # An escaped space is read after the runs collapse: a space.
    ('"Two\\ \\ spaces."', "Two  spaces."),
    ('"One \\ more."', "One  more."),
    ('"Run\\  then."', "Run then."),
    # \n is a line break, read after the runs, so its spaces stay one.
    ('"First.  \\n  Second."', "First. \n Second."),
    ('"First.\\nSecond."', "First.\nSecond."),
    # A string over two lines: the break and the indentation one space.
    ('"Over two\n        lines,   then."', "Over two lines, then."),
    # A raw string keeps its text as written, backslashes too.
    ('r"Raw  string\\n kept."', "Raw  string\\n kept."),
])
def test_a_line_reads_its_spaces_as_ren_py_does(literal: str,
                                                text: str) -> None:
    assert dialogue(f"    e {literal}\n") == [("e", text)]
    assert dialogue(f"    {literal}\n") == [(None, text)]


def test_a_triple_quoted_string_is_one_line_per_paragraph() -> None:
    script = ('    """Triple   quoted,\n'
              '      over  two lines.\n'
              '\n'
              '    A second\\ \\ paragraph,\\n  broken."""\n'
              '    e r"""Raw  triple,\n'
              '    as written."""\n')
    assert dialogue(script) == [
        (None, "Triple quoted, over two lines."),
        (None, "A second  paragraph,\n broken."),
        ("e", "Raw  triple,\n    as written."),
    ]


def test_a_speakers_string_keeps_its_spaces() -> None:
    # Ren'Py evaluates a say statement's speaker as Python: no collapse.
    assert dialogue('    "Old  Man" "Good  evening."\n') == [
        ("Old  Man", "Good evening.")]


def test_choices_and_captions_read_their_spaces_as_lines_do() -> None:
    script = ('    menu:\n'
              '        "Which  way,  then?"\n'
              '        "Go  left":\n'
              '            e "Left."\n'
              '        "Go\\ \\ right" if True:\n'
              '            e "Right."\n'
              '        r"Raw  way":\n'
              '            e "Raw."\n')
    parsed = parse_file("label start:\n" + script + "    return\n",
                        "game/script.rpy")
    menu, = parsed.menus
    assert menu.caption == "Which way, then?"
    assert menu.prompt == "Which way, then?"
    assert menu.whole_choices == ["Go left", "Go  right", "Raw  way"]
    assert menu.choices == ["Go left", "Go  right", "Raw  way"]


def test_a_say_menuitem_prompt_reads_its_spaces() -> None:
    script = ('    menu:\n'
              '        e "Tea  or  cocoa?"\n'
              '        "Tea":\n'
              '            e "Tea."\n'
              '        "Cocoa":\n'
              '            e "Cocoa."\n')
    parsed = parse_file("label start:\n" + script + "    return\n",
                        "game/script.rpy")
    menu, = parsed.menus
    assert menu.caption == "Tea or cocoa?"


def test_translations_read_their_spaces_by_the_same_rule(
        tmp_path: Path) -> None:
    game = tmp_path / "game"
    path = game / "tl" / "de" / "script.rpy"
    path.parent.mkdir(parents=True)
    path.write_text(
        '# game/script.rpy:2\n'
        'translate de start_aaaa1111:\n'
        '\n'
        '    # e "Good  evening."\n'
        '    e "Guten  Abend,\\ \\ alle."\n'
        '\n'
        'translate de strings:\n'
        '\n'
        '    old "Go   left"\n'
        '    new "Nach  links"\n', encoding="utf-8")
    de = tl.read_tl(game)["de"]
    block, = de.blocks
    # A dialogue block's say statement is Ren'Py's say: collapsed.
    assert block.texts == ["Guten Abend,  alle."]
    # `translate strings` is Python: `new` keeps its spaces, `old`
    # matches with its whitespace runs one space.
    assert de.strings == {"Go left": "Nach  links"}


def test_a_translation_still_finds_a_line_with_runs_of_spaces(
        tmp_path: Path) -> None:
    """Ren'Py's identifier hashes the collapsed text, so a double space
    changes nothing for the tl block; the item and its translation both
    read collapsed."""
    from test_renpy_translations import ident, walk
    game = tmp_path / "game"
    (game / "tl" / "de").mkdir(parents=True)
    (game / "script.rpy").write_text(
        'label start:\n'
        '    scene black\n'
        '    e "Good  evening,   all."\n', encoding="utf-8")
    hello = ident("start", 'e "Good evening, all."')
    (game / "tl" / "de" / "script.rpy").write_text(
        f'# game/script.rpy:3\ntranslate de {hello}:\n'
        '    # e "Good  evening,   all."\n'
        '    e "Guten   Abend."\n', encoding="utf-8")
    records = walk(game)
    tl.read_project(game, records)
    texts = {r.item["text"]: r.translations.get("de") for r in records
             if r.item.get("text")}
    assert texts == {"Good evening, all.": "Guten Abend."}
