"""Fields filled from `_("...")` in each language (docs/plan.md Phase 68
item 4; docs/extracting.md, "Variables in text"; docs/translating.md).

A field whose value is a `_("...")` text shows, in each language the
game's `translate LANG` blocks give, that text's translation from the
language's `strings` block, as a menu choice's text does; with no
translation there the language shows the text as written. The main
language shows the text as written, as before. A value set from a plain
text, with no `_()`, stays as written in every language.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from kinetic_extract import po
from test_jump_menus import REPO_ROOT, ident
from test_renpy_translations import lang_file
from test_text_values import extract

pytestmark = pytest.mark.browser

HELLO = '"Hello, [Player]."'
WAVE = "Wave at [Player]"
WAVED = '"You wave."'
LEFT = '"You leave."'


def story(setting: str) -> str:
    """A line and a menu choice showing `[Player]`, set by ``setting``."""
    return (
        'label start:\n'
        '    scene bg\n'
        f'    {setting}\n'
        f'    {HELLO}\n'
        '    menu:\n'
        f'        "{WAVE}":\n'
        f'            {WAVED}\n'
        '        "Leave":\n'
        f'            {LEFT}\n'
        '    return\n')


def language(tag: str, hello: str, wave: str,
             name: tuple[str, str] | None) -> str:
    """A `translate TAG` file: the line, the choice, and ``name``'s
    (old, new) in its `strings` block when given."""
    strings = f'    old "{WAVE}"\n    new "{wave}"\n'
    if name is not None:
        strings += f'    old "{name[0]}"\n    new "{name[1]}"\n'
    return (f'translate {tag} {ident("start", HELLO)}:\n'
            f'    "{hello}"\n\n'
            f'translate {tag} strings:\n' + strings)


FRENCH = language("french", "Bonjour, [Player].", "Saluer [Player]",
                  ("Anonymous", "Anonyme"))
GERMAN = language("german", "Hallo, [Player].", "[Player] zuwinken",
                  ("Anonymous", "Namenlos"))


def shown(out: Path, manifest: dict, tag: str) -> tuple[str, str]:
    """The language's line and the waving route's label."""
    lang = lang_file(out, tag)
    hello = next(i["id"] for i in manifest["items"]
                 if i.get("text", "").startswith("Hello"))
    branch = manifest["branches"][0]
    route = branch["routes"][0]["id"]
    return (lang["items"][hello]["text"],
            lang["decisions"][branch["id"]]["routes"][route]["text"])


def base(manifest: dict) -> tuple[str, str]:
    """The main language's line and the waving route's label."""
    hello = next(i["text"] for i in manifest["items"]
                 if i.get("text", "").startswith("Hello"))
    return hello, manifest["branches"][0]["routes"][0]["label"]


def test_a_strings_translation_fills_the_field(tmp_path: Path) -> None:
    """The request's case: `[Player]` shows `Anonyme` in French, the
    main language still `Anonymous`."""
    out, manifest, ledger, _err = extract(
        tmp_path, story('$ Player = _("Anonymous")'), tl={"french": FRENCH})
    assert base(manifest) == ("Hello, Anonymous.", "Wave at Anonymous")
    assert shown(out, manifest, "fr") == ("Bonjour, Anonyme.",
                                          "Saluer Anonyme")
    assert ledger["interpolations"]["kept"] == []
    # The value's string counts as used, beside the choice's.
    fr = ledger["translations"]["languages"]["fr"]
    assert (fr["strings_used"], fr["string_pairs"]) == (2, 2)


def test_a_value_with_no_translation_shows_as_written(
        tmp_path: Path) -> None:
    french = language("french", "Bonjour, [Player].", "Saluer [Player]",
                      None)
    out, manifest, _ledger, _err = extract(
        tmp_path, story('$ Player = _("Anonymous")'), tl={"french": french})
    assert shown(out, manifest, "fr") == ("Bonjour, Anonymous.",
                                          "Saluer Anonymous")


def test_two_languages_each_show_their_own(tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, story('$ Player = _("Anonymous")'),
        tl={"french": FRENCH, "german": GERMAN})
    assert shown(out, manifest, "fr") == ("Bonjour, Anonyme.",
                                          "Saluer Anonyme")
    assert shown(out, manifest, "de") == ("Hallo, Namenlos.",
                                          "Namenlos zuwinken")


def test_a_getattr_default_is_translated(tmp_path: Path) -> None:
    """Item 3's `getattr(persistent, 'NAME', _("..."))` with nothing set:
    the default, in each language its translation."""
    out, manifest, _ledger, _err = extract(
        tmp_path,
        story("$ Player = getattr(persistent, 'Player', _(\"Anonymous\"))"),
        tl={"french": FRENCH, "german": GERMAN})
    assert base(manifest) == ("Hello, Anonymous.", "Wave at Anonymous")
    assert shown(out, manifest, "fr")[0] == "Bonjour, Anonyme."
    assert shown(out, manifest, "de")[0] == "Hallo, Namenlos."


def test_a_default_is_translated(tmp_path: Path) -> None:
    script = ('default Player = _("Anonymous")\n'
              + story('pass'))
    out, manifest, _ledger, _err = extract(tmp_path, script,
                                           tl={"french": FRENCH})
    assert base(manifest) == ("Hello, Anonymous.", "Wave at Anonymous")
    assert shown(out, manifest, "fr") == ("Bonjour, Anonyme.",
                                          "Saluer Anonyme")


def test_a_plain_text_value_stays_as_written(tmp_path: Path) -> None:
    """With no `_()` Ren'Py shows the value as it is in every language,
    even when the `strings` block has it."""
    out, manifest, _ledger, _err = extract(
        tmp_path, story('$ Player = "Anonymous"'), tl={"french": FRENCH})
    assert shown(out, manifest, "fr") == ("Bonjour, Anonymous.",
                                          "Saluer Anonymous")


def test_a_marked_and_a_plain_text_meeting_fill_as_written(
        tmp_path: Path) -> None:
    """Two ways setting the same text, one marked and one not: the main
    language fills it as before; the language shows it as written."""
    script = story('python:\n'
                   '        Player = "Anonymous"\n'
                   '        if renpy.random.random() < 0.5:\n'
                   '            Player = _("Anonymous")')
    out, manifest, ledger, _err = extract(tmp_path, script,
                                          tl={"french": FRENCH})
    assert base(manifest) == ("Hello, Anonymous.", "Wave at Anonymous")
    assert shown(out, manifest, "fr") == ("Bonjour, Anonymous.",
                                          "Saluer Anonymous")
    assert ledger["interpolations"]["kept"] == []


def test_a_po_export_carries_the_filled_translation(tmp_path: Path) -> None:
    out, manifest, _ledger, _err = extract(
        tmp_path, story('$ Player = _("Anonymous")'), tl={"french": FRENCH})
    tool = REPO_ROOT / "tools" / "translations.py"
    po_file = tmp_path / "fr.po"
    proc = subprocess.run(
        [sys.executable, str(tool), "export", str(out), "fr", "--out",
         str(po_file)], capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    entries = {e.msgctxt: e for e in po.read(po_file).entries
               if not e.obsolete}
    hello = next(i["id"] for i in manifest["items"]
                 if i.get("text", "").startswith("Hello"))
    branch = manifest["branches"][0]
    route = branch["routes"][0]["id"]
    line = entries[f"item:{hello}"]
    assert (line.msgid, line.msgstr, line.fuzzy) == (
        "Hello, Anonymous.", "Bonjour, Anonyme.", False)
    label = entries[f"label:{branch['id']}/{route}"]
    assert (label.msgid, label.msgstr, label.fuzzy) == (
        "Wave at Anonymous", "Saluer Anonyme", False)
    # Imported back unchanged, the language file is the same.
    before = (out / "lang" / "fr.json").read_bytes()
    proc = subprocess.run(
        [sys.executable, str(tool), "import", str(out), str(po_file)],
        capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    assert (out / "lang" / "fr.json").read_bytes() == before
