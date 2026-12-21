"""A say statement that looks its lines up in a JSON dictionary
(docs/plan.md Phase 68 item 15d; kinetic_extract.text_dictionary,
docs/extracting.md, "A say statement that looks lines up in a
dictionary").

The fixture project (fixtures/text_dictionary), written in German with a
dictionary of German, English and French, converts with the dictionary's
English as the story's text: its lines, choices, speakers' names, a
value filled into a line and the title, the French column as the game's
French, and the ledger's `textDictionary` record. Synthetic variants:
detection (no say statement of the game's own, or one that looks
nothing up, leaves the scripts alone), a line the dictionary lacks kept
as written, Python 2 code read, a dictionary the game does not hold
reported, `--language-map None=TAG` giving the script's own column a
tag, `--no-translations`, and the game's `config.language` picking the
column when the dictionary has no English. The walk to the end is
test_text_dictionary_walks.py; the game's own statements are
test_statement_reading.py.
"""

from __future__ import annotations

import json
import shutil
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from kinetic_extract import text_dictionary
from kinetic_extract.cli import main as cli_main
from kinetic_extract.translations import language_tag
from test_settings_editions import project

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "fixtures" / "text_dictionary"

ENGLISH = [
    (None, "The harbour lies still in the morning fog."),
    ("Lena", "I have been waiting an hour for the boat."),
    ("The captain", "The Gull is always late."),
    ("Lena", "Where are we going today?"),
    ("The captain", "Then hold on tight."),
    ("The captain", "As you wish."),
    (None, "By evening the harbour is empty again."),
]


def run(tmp_path: Path, *args: str, code: int = 0
        ) -> tuple[dict, dict, str]:
    """`kinetic extract` of ``args`` (projects, then options) into
    tmp_path/out: the manifest, the ledger and what it printed."""
    out_dir = tmp_path / "out"
    projects = [a for a in args if not a.startswith("-")
                and not a.startswith("None=")]
    options = [a for a in args if a not in projects]
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        got = cli_main([*projects, str(out_dir), *options])
    assert got == code, out.getvalue() + err.getvalue()
    return (json.loads((out_dir / "manifest.json").read_text("utf-8")),
            json.loads((out_dir / "build-ledger.json").read_text("utf-8")),
            out.getvalue())


def lines(manifest: dict) -> list[tuple[str | None, str]]:
    return [(i.get("speaker"), i["text"]) for i in manifest["items"]
            if i.get("text")]


def test_fixture_reads_the_dictionarys_english(tmp_path: Path) -> None:
    manifest, ledger, summary = run(tmp_path, str(FIXTURE))
    assert lines(manifest) == ENGLISH
    assert manifest["title"] == "The quiet harbour"
    assert "language" not in manifest       # English, the default
    assert manifest["languages"] == ["fr"]
    [branch] = manifest["branches"]
    assert [r["label"] for r in branch["routes"]] == [
        "To the island.", "Back to the village."]
    # The ledger says what was read.
    record = ledger["textDictionary"]
    assert {k: record[k] for k in (
        "file", "store", "columns", "sayStatement", "lookups",
        "choiceLookup", "nameLookup", "language", "translations")} == {
        "file": "phrasebook.json", "store": "phrasebook",
        "columns": {"None": 0, "english": 1, "french": 2},
        "sayStatement": "say_execute", "lookups": ["phrase"],
        "choiceLookup": "phrase", "nameLookup": "phrase",
        "language": "english", "translations": {"french": "fr"}}
    assert {k: record[k] for k in (
        "sayLines", "linesRead", "linesNotInDictionary",
        "linesUnreadable", "choices", "choicesRead", "names", "namesRead",
        "values", "valuesRead")} == {
        "sayLines": 7, "linesRead": 7, "linesNotInDictionary": 0,
        "linesUnreadable": 0, "choices": 2, "choicesRead": 2, "names": 2,
        "namesRead": 2, "values": 2, "valuesRead": 2}
    assert ("text dictionary phrasebook.json: 7 of 7 say lines read in "
            "english") in summary
    # The French column is the game's French, the filled value too.
    french = json.loads((tmp_path / "out" / "lang" / "fr.json").read_text(
        "utf-8"))
    texts = {key: value["text"] for key, value in french["items"].items()}
    assert "La Mouette est toujours en retard." in texts.values()
    assert "Où allons-nous aujourd'hui ?" in texts.values()
    assert french["speakers"] == {"Lena": "Lena",
                                  "The captain": "Le capitaine"}
    assert french["title"]["text"] == "Le port tranquille"
    routes = french["decisions"][branch["id"]]["routes"]
    assert [routes[r["id"]]["text"] for r in branch["routes"]] == [
        "Vers l'île.", "Retour au village."]


def test_find_reads_the_games_code() -> None:
    texts = [("game/script.rpy",
              (FIXTURE / "game" / "script.rpy").read_text("utf-8"))]
    found = text_dictionary.find(
        texts, lambda name: (FIXTURE / "game" / name).read_bytes())
    assert found is not None
    assert (found.file, found.store, found.columns_var) == (
        "phrasebook.json", "phrasebook", "phrase_columns")
    assert found.columns == {None: 0, "english": 1, "french": 2}
    assert (found.say_parse, found.say_execute) == ("say_parse",
                                                    "say_execute")
    assert text_dictionary.pick_language(found, texts, language_tag) \
        == "english"


SAY = '''\
init python:
    import json
    book = json.loads(renpy.file("book.json").read())
    cols = {None: 0, "english": 1, "dutch": 2}

    def look(s):
        lang = _preferences.language
        if lang not in cols:
            lang = "english"
        if book.has_key(s):
            return book[s][cols[lang]]
        return s

    def p(lex):
        who = lex.simple_expression()
        what = lex.simple_expression()
        if what is None:
            return (None, who)
        return (who, what)

    def e(parsed):
        who, what = parsed
        print "line", what
        renpy.say(who, look(what[1:-1]))

    renpy.register_statement("", parse=p, execute=e)

label start:
    scene bg
    "Eins."
    "Zwei, das kennt das Buch nicht."
    "Drei."
    return
'''
BOOK = {"Eins.": ["Eins.", "One.", "Een."],
        "Drei.": ["Drei.", "Three.", "Drie."]}


def say_project(tmp_path: Path, script: str = SAY,
                book: dict | None = BOOK) -> Path:
    root = project(tmp_path, "book", script)
    if book is not None:
        (root / "game" / "book.json").write_text(
            json.dumps(book), encoding="utf-8")
    return root


def test_python_2_code_and_a_line_the_dictionary_lacks(tmp_path: Path
                                                       ) -> None:
    manifest, ledger, _summary = run(tmp_path, str(say_project(tmp_path)))
    assert [t for _s, t in lines(manifest)] == [
        "One.", "Zwei, das kennt das Buch nicht.", "Three."]
    record = ledger["textDictionary"]
    assert (record["sayLines"], record["linesRead"],
            record["linesNotInDictionary"],
            record["linesNotInDictionaryWithWords"]) == (3, 2, 1, 1)
    # The Dutch column, a known language name, is the game's Dutch.
    assert manifest["languages"] == ["nl"]
    dutch = json.loads((tmp_path / "out" / "lang" / "nl.json").read_text(
        "utf-8"))
    assert sorted(v["text"] for v in dutch["items"].values()) == [
        "Drie.", "Een."]


def test_a_tl_language_with_strings_only_takes_the_dictionarys_lines(
        tmp_path: Path) -> None:
    # tl/dutch holds the interface's strings and no dialogue: the
    # dictionary's Dutch lines are the language's lines.
    root = say_project(tmp_path)
    tl = root / "game" / "tl" / "dutch"
    tl.mkdir(parents=True)
    (tl / "common.rpy").write_text(
        'translate dutch strings:\n    old "Back"\n    new "Terug"\n',
        encoding="utf-8")
    manifest, ledger, summary = run(tmp_path, str(root))
    assert manifest["languages"] == ["nl"]
    assert ledger["textDictionary"]["translations"] == {"dutch": "nl"}
    dutch = json.loads((tmp_path / "out" / "lang" / "nl.json").read_text(
        "utf-8"))
    assert sorted(v["text"] for v in dutch["items"].values()) == [
        "Drie.", "Een."]
    assert "nl (tl/dutch, book.json): dialogue blocks 2: matched to " \
        "items 2" in summary


def test_a_name_looked_up_where_it_is_defined(tmp_path: Path) -> None:
    # The speaker's name goes through the looking-up function in its
    # definition and in the say screen: the dictionary's English name
    # is the speaker's, and the Dutch one its translation.
    name = "Erz\u00e4hler"
    script = SAY.replace(
        "label start:",
        f'define e = Character(look("{name}"))\n\n'
        "screen say(who, what):\n"
        "    window:\n"
        "        text look(who)\n"
        "        text what\n\n"
        "label start:").replace('    "Eins."', '    e "Eins."')
    book = {**BOOK, name: [name, "Narrator", "Verteller"]}
    manifest, ledger, summary = run(
        tmp_path, str(say_project(tmp_path, script, book)))
    assert lines(manifest)[0] == ("Narrator", "One.")
    assert (ledger["textDictionary"]["names"],
            ledger["textDictionary"]["namesRead"]) == (1, 1)
    dutch = json.loads((tmp_path / "out" / "lang" / "nl.json").read_text(
        "utf-8"))
    assert dutch["speakers"] == {"Narrator": "Verteller"}


def test_the_scripts_own_column_needs_a_tag(tmp_path: Path) -> None:
    manifest, ledger, _summary = run(tmp_path, str(say_project(tmp_path)),
                                     "--language-map", "None=de")
    assert manifest["languages"] == ["de", "nl"]
    assert ledger["textDictionary"]["translations"] == {"None": "de",
                                                        "dutch": "nl"}
    german = json.loads((tmp_path / "out" / "lang" / "de.json").read_text(
        "utf-8"))
    assert sorted(v["text"] for v in german["items"].values()) == [
        "Drei.", "Eins."]


def test_no_translations_writes_no_language(tmp_path: Path) -> None:
    manifest, ledger, _summary = run(tmp_path, str(say_project(tmp_path)),
                                     "--no-translations")
    assert "languages" not in manifest
    assert [t for _s, t in lines(manifest)][0] == "One."
    assert "translations" not in ledger["textDictionary"]


def test_a_dictionary_the_game_lacks_is_reported(tmp_path: Path) -> None:
    manifest, ledger, summary = run(
        tmp_path, str(say_project(tmp_path, book=None)))
    assert [t for _s, t in lines(manifest)][0] == "Eins."
    assert ledger["textDictionary"] == {
        "notRead": "its say statement looks lines up in book.json, which "
                   "the game does not hold"}
    assert "text dictionary: not read: its say statement looks lines up " \
        "in book.json" in summary


def test_without_the_games_say_statement_nothing_changes(tmp_path: Path
                                                         ) -> None:
    script = SAY.replace(
        '    renpy.register_statement("", parse=p, execute=e)\n', "")
    manifest, ledger, _summary = run(
        tmp_path, str(say_project(tmp_path, script)))
    assert [t for _s, t in lines(manifest)][0] == "Eins."
    assert "textDictionary" not in ledger
    # A say statement of its own that looks nothing up: the same.
    other = tmp_path / "other"
    other.mkdir()
    script = SAY.replace("look(what[1:-1])", "what[1:-1]")
    manifest, ledger, _summary = run(
        other, str(say_project(other, script)))
    assert [t for _s, t in lines(manifest)][0] == "Eins."
    assert "textDictionary" not in ledger


def test_with_no_english_the_games_language_is_read(tmp_path: Path
                                                    ) -> None:
    script = SAY.replace('"english": 1, "dutch": 2',
                         '"spanish": 1, "dutch": 2').replace(
        'lang = "english"', 'lang = "spanish"') + \
        'define config.language = "dutch"\n'
    texts = [("game/script.rpy", script)]
    found = text_dictionary.find(
        texts, lambda name: json.dumps(BOOK).encode())
    assert found is not None
    assert text_dictionary.pick_language(found, texts, language_tag) \
        == "dutch"
    # Neither English nor a game language: the script's own column.
    texts = [("game/script.rpy", script.replace(
        'define config.language = "dutch"\n', ""))]
    assert text_dictionary.pick_language(found, texts, language_tag) \
        is None


def test_the_fixture_is_left_as_it_is(tmp_path: Path) -> None:
    """Reading the dictionary rewrites the scripts in memory only."""
    copy = tmp_path / "copy"
    shutil.copytree(FIXTURE, copy)
    before = {p.relative_to(copy): p.read_bytes()
              for p in copy.rglob("*") if p.is_file()}
    run(tmp_path, str(copy), "--no-translations")
    after = {p.relative_to(copy): p.read_bytes()
             for p in copy.rglob("*") if p.is_file()}
    assert before == after
