"""Statement-subset parser for Ren'Py ``.rpy`` sources.

A line/indent based scanner over UTF-8 text (BOM tolerated). It recognizes
the statement subset in docs/stack.md §Converter decisions at label flow and
turns the script into a linear stream of events for the timeline builder.
Everything it does not recognize is reported (never fatal) so the build
ledger can list what was skipped.

Design notes:

- Comments are stripped outside quoted strings. The lines are Ren'Py's
  logical lines (renpy_lexer.story_lines, docs/plan.md Phase 60 item
  9m): a line runs on while a string or bracket is open, each at the
  index of its first physical line, the lines it runs onto blank.
- Say statements follow Ren'Py's grammar (renpy_lexer.parse_say): a
  lone string, or a speaker (a name, a dotted name or a string), image
  attributes and `@` temporary ones, then a string; each becomes a
  ``dialogue`` event carrying them, a triple-quoted string one per
  paragraph.
- A line ending in ":" opens a block: all following lines indented deeper
  than the opening line belong to it. ``label`` blocks continue the linear
  walk; blocks other than ``label`` and ``menu`` are skipped.
- ``menu`` is parsed structurally (docs/plan.md Phase 13; Phase 60 item
  4): the caption and the ``"label":`` choices are captured into a
  ``MenuRecord``, and each choice block is read as label flow into its
  own event list (its lines, audio, nested menus, `$` lines and the
  `jump`, `call` or `return` it ends in), carried by a ``fork`` event
  tagged with the record; kinetic_extract.flow walks each choice's path
  and lays it out between menu marker events, so the timeline can lay a
  branch decision over the items. The block's base lines are read as
  Ren'Py's parse_menu reads them (Phase 60 item 9o, _menu_line): choices
  in any quote, with arguments and an `if` test (each choice's test kept
  for kinetic_extract.conditions to word), a caption or say menuitem as
  the prompt, `set`, `with`, `$`, `pass` and later captions passed over;
  a `label` in a choice block is read as label flow. A menu whose shape
  the parser does not take (another line between choices, a statement
  before the first choice, an empty choice label, a lone conditional
  choice) is walked all the same, its ``parse_reason`` set, so its
  choices' lines are kept in a row and the timeline reports it; one
  with no choice at all is reported ``menu unsupported (...)`` and its
  block skipped, its jumps and calls followed — never fatal. A menu
  with one plain choice is no decision
  (Phase 60 item 3): its caption, if any, and its choice text become
  narration lines where the menu stood, and the choice block is read in
  place as label flow.
- An ``if``/``elif``/``else`` chain (docs/plan.md Phase 60 item 6, Phase
  69 item 7; kinetic_extract.conditions.read_chain, judged by every
  assignment of the project: _scan_assignments, else written_chain) is
  read as a menu is: a MenuRecord with its ``condition`` and a ``fork``
  event whose ``bodies`` hold each arm read as label flow, an absent
  ``else`` an empty arm. One of arms nobody could notice is passed over
  (_noticed). Before any of that, a label's chain on Ren'Py's
  `_in_replay` is rewritten as the story runs it, `_in_replay` None
  (Phase 68 item 2), and so is one on a settled setting, with its value
  (item 12; kinetic_extract.settings): _fold_runtime in parser_lines.
- A `call screen` whose screen's buttons each return a literal, with an
  `if` chain on `_return` directly after it (only `$` lines between,
  read at the start of each route, item 9), is read as a menu (docs/
  plan.md Phase 61 item 8; _handle_screen_choice, kinetic_extract.
  screen_choices): a MenuRecord with its ``screen`` and a ``fork`` event
  whose ``bodies`` hold the arms the values take.
- ``jump``, ``call`` and ``return`` become flow events (``Event.flow``, a
  ``FlowStep``), and so do the jumps and calls inside an ``if`` chain
  that is not read, a ``while`` or a menu that is no decision (a
  ``fork`` event, one alternative per block). kinetic_extract.flow
  follows them from ``label start`` (docs/plan.md Phase 57 item 4e);
  the blocks' other statements are skipped as before.
- Audio statements (``play``, ``queue``, ``stop``, ``voice`` and literal
  ``$ renpy.music``/``renpy.sound`` calls, docs/plan.md Phase 47 item 8)
  become ``audio`` events, in label flow and in choice blocks alike;
  kinetic_extract.audio_statements reads them. Audio the walk cannot
  convert is reported: inside a skipped block (a screen, a transform,
  Python, an ``if`` chain that is not read), inside an unsupported menu,
  or in a form that is not read. ``define audio.x``, ``register_channel`` and
  ``register_statement`` are read on every line, blocks included.
- A ``with`` clause on ``scene``/``show`` rides on its visual event; a
  bare ``with`` (and a ``hide``'s clause) is a ``with`` event and a
  bare ``pause`` (or a ``renpy.pause()`` call on a ``$`` line or at a
  story ``python:`` block's top level) an ``interact`` event and a timed
  one a ``pause`` event, its delay as written in ``delay`` (docs/plan.md
  Phase 66 item 3), so the timeline can give the item a
  ``transition`` (kinetic_extract.presentation reads the expression,
  the Character defines' colours and the ``define``d aliases kept in
  ``character_defs`` and ``simple_defines``).
"""

from __future__ import annotations

import ast
import fnmatch
import os
import re
import textwrap
import warnings
from dataclasses import dataclass, field, replace
from pathlib import Path
from collections.abc import Callable, Iterator
from typing import Any

from . import (conditions, cutscenes, handed_labels, interpolation,
               registered_movies, settings, sprites, statement_hooks,
               text_tags)
from . import screen_choices as screen_mod
from .audio_statements import (AudioChannel, AudioStatement, mentions_audio,
                               read_audio_define, read_channel, read_python,
                               read_statement)
from .cutscenes import Cutscene
from .renpy_lexer import (MONOLOGUE_CLEAR, STATEMENT_WORDS, Say, _Cursor,
                          _parse_quoted, item_text, name_text, parse_say,
                          renpy_newlines, say_string_at, say_texts,
                          story_lines)

# The report on audio in a block the walk skips; the timeline withdraws
# it for an `init python` function a frame plays (docs/plan.md Phase 61
# item 16b).
SKIPPED_AUDIO = "audio inside a skipped `{opener}` block: not converted"

# A Character made by `define e = Character(...)` (with or without an
# init priority, `define -2 e = ...`), by `$ e = Character(...)`, or by
# `e = Character(...)` in an `init python` block; `DynamicCharacter`,
# `ADVCharacter` and `NVLCharacter` too. The display name is read from
# the arguments by character_name. The variable may be dotted, a store
# namespace's (`define c.ann = Character(...)`, docs/plan.md Phase 60
# item 9m); `store.` names the main store (define_var).
_DEFINE_CHAR_RE = re.compile(
    r"(?:define\s+(?:[+-]?\d+\s+)?|\$\s*)?"
    r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*=\s*"
    r"(Character|DynamicCharacter|ADVCharacter|NVLCharacter)\s*\(")
# A name argument the converter can read: a string literal, plain or
# wrapped in Ren'Py's translation markers `_()` or `__()`.
_NAME_ARG_RE = re.compile(
    r"""(?:(__?)\s*\(\s*)?("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')"""
    r"""\s*(\))?""", re.DOTALL)
_KEYWORD_ARG_RE = re.compile(r"([A-Za-z_]\w*)\s*=(?!=)\s*(.*)", re.DOTALL)
_DOTTED_NAME_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
# The project settings that name the story (docs/plan.md Phase 21, Story
# ID): `define config.save_directory = "..."` (or the older
# `config.save_directory = "..."` inside an `init python` block), and
# `config.name`, plain or `_()`-wrapped. Only a string literal counts:
# `None` or an expression names nothing. Single or double quotes.
# `config.version` (the manifest `version`, docs/plan.md Phase 51) the
# same way, except that the literal must be the whole value: `"1." +
# str(build)` gives no version rather than its first part.
# The game's screen size (docs/plan.md Phase 64 item 9): `gui.init(w, h)`
# and `config.screen_width = N` / `config.screen_height = N`.
_GUI_INIT_RE = re.compile(r"\bgui\.init\(\s*(\d+)\s*,\s*(\d+)\s*\)")
_SCREEN_SIZE_RE = re.compile(
    r"\bconfig\.screen_(width|height)\s*=\s*(\d+)\s*$")
_CONFIG_STRING_RE = re.compile(
    r"""\s*(?:define\s+)?"""
    r"""config\.(save_directory|name|voice_filename_format|version)"""
    r"""\s*=\s*"""
    r"""(_\(\s*)?(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")
_WHOLE_VALUE_SETTINGS = frozenset({"version"})
# `config.search_prefixes`, the folders Ren'Py's loader looks a file name
# up under (docs/plan.md Phase 61 item 6b): a literal list of strings
# assigned to it (`define`, `$` or a python block) is read; any other
# line naming it is reported, and Ren'Py's default assumed.
_SEARCH_PREFIXES_RE = re.compile(r"(?<![\w.])config\.search_prefixes\b")
_SEARCH_PREFIXES_SET_RE = re.compile(
    r"(?:(?:define|\$)\s+)?config\.search_prefixes\s*=(?!=)\s*(.*)",
    re.DOTALL)
# `config.auto_voice`, the voice file Ren'Py plays for a line with no
# `voice` statement of its own (docs/plan.md Phase 63 item 11): each
# assignment to it (`define`, `$` or a python block) is read, a string
# literal as the pattern, `None` as off, anything else as a computed one.
_AUTO_VOICE_SET_RE = re.compile(
    r"(?:(?:define|\$)\s+)?config\.auto_voice\s*=(?!=)\s*(.*)",
    re.DOTALL)
# A say line the say grammar (renpy_lexer.parse_say) does not take, read
# as before: a narration line whose quoted text comes first, or any
# identifier at the line head followed by a quoted string. The space
# between them is optional: the corpus writes both `al "..."` and
# `al"..."` (docs/extracting.md BUG 3), and the keywords the walker knows
# (`image`, `scene`, ...) are matched before this runs, so the looser form
# cannot capture them.
_SPEAKER_SAY_RE = re.compile(r"([A-Za-z_]\w*)\s*\"")
# A speaker written as a string literal, `"Ann" "Hello."`.
_QUOTED_WHO_RE = re.compile(r"[rRuU]?[\"'`]")
# The first word of a statement, which says which statement it is
# (Ren'Py matches a keyword, so `if(x):` is an `if`).
_STATEMENT_WORD_RE = re.compile(r"\$|[^\W\d]\w*")
# A `from` clause alone on its line, after its `call` (_join_from_clauses).
_FROM_CLAUSE_RE = re.compile(r"from\s+[A-Za-z_][\w.]*")
# `init python in NAME:`, whose assignments set the store NAME's variables.
_PY_IN_RE = re.compile(r"init(?:\s+[+-]?\d+)?\s+python\b.*\bin\s+"
                       r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*:")
# `define NAME = value` with a plain name: transition aliases
# (kinetic_extract.presentation) are read from these.
_SIMPLE_DEFINE_RE = re.compile(
    r"define\s+(?:[+-]?\d+\s+)?([A-Za-z_]\w*)\s*=(?!=)\s*(.+)")
# The `with` clause ending a scene/show/hide statement.
_WITH_CLAUSE_RE = re.compile(r"(?:^|\s)with\s+(?=\S)")
_QUOTED_TEXT_RE = re.compile(r""""(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'""")
_LABEL_HEAD_RE = re.compile(r"^label\s+([A-Za-z_]\w*)")
# A label's whole name: a global one, `global.local`, or `.local` (a local
# label of the global label above it).
_LABEL_NAME_RE = re.compile(r"\.?[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?")
_LABEL_FULL_RE = re.compile(r"^label\s+(" + _LABEL_NAME_RE.pattern + ")")
# A screen's `Jump("x")` and `Call("x")` actions with a literal label
# (Python allows a space before the call's parenthesis, `Jump ("x")`:
# docs/plan.md Phase 68 item 7b), and the screens it includes with `use`.
_SCREEN_ACTION_RE = re.compile(
    r"""\b(Jump|Call)\s*\(\s*(?:"([^"]*)"|'([^']*)')\s*[,)]""")
_SCREEN_USE_RE = re.compile(r"use\s+([A-Za-z_]\w*)")


def spaced_action(step: FlowStep) -> bool:
    """Whether a screen's action step is written with a space before its
    bracket (`Jump ("x")`): read by the layouts of kinetic_extract.hubs,
    not by the walk's reading of a kept screen's targets one after
    another (docs/plan.md Phase 68 item 7b)."""
    for m in _SCREEN_ACTION_RE.finditer(step.statement):
        target = m.group(2) if m.group(2) is not None else m.group(3)
        if target.strip() == step.target \
                and m.group(1).lower() == step.kind:
            return not m.group(0)[len(m.group(1))] == "("
    return False


_SCREEN_HEAD_RE = re.compile(r"screen\s+([A-Za-z_]\w*)")
# A screen statement run at an init priority, Ren'Py's `init N statement`
# form (`init 1 screen town_map():`; docs/plan.md Phase 68 item 14).
_INIT_SCREEN_RE = re.compile(r"init\s+(?:[+-]?\d+\s+)?(screen\s.*)")


def init_screen(line: str) -> str:
    """A stripped line's screen statement without an `init N` before it
    (the line itself for any other)."""
    m = _INIT_SCREEN_RE.fullmatch(line) if line.startswith("init") \
        else None
    return m.group(1) if m else line

# An assignment to a plain name, and a screen's SetVariable action.
_ASSIGN_RE = re.compile(
    r"(?:\$\s*|define\s+(?:[+-]?\d+\s+)?|default\s+)?(?:store\.)?"
    r"([A-Za-z_]\w*)\s*=(?!=)\s*(.+)")
_SET_VARIABLE_RE = re.compile(
    r"""SetVariable\s*\(\s*["']([A-Za-z_]\w*)["']\s*,\s*([^)]*)\)""")
_DEF_RE = re.compile(r"def\s+([A-Za-z_]\w*)\s*\(")
# The assignments a condition's variable is read from (_scan_assignments):
# `$ x = ...` and its operators, `default`/`define x = ...`, a Python
# block's `x = ...`, a screen's SetVariable or ToggleVariable.
_SET_OPS = r"(\+=|-=|\*\*=|//=|[*/%&|^@]=|<<=|>>=|=)(?!=)"
_DOLLAR_SET_RE = re.compile(
    r"\$\s*(?:(?:renpy\.)?store\.)?([A-Za-z_]\w*)\s*" + _SET_OPS
    + r"\s*(.*)")
_STORE_DECL_RE = re.compile(
    r"(default|define)\s+(?:[+-]?\d+\s+)?((?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*)"
    r"\s*(\+=|\|=|=)(?!=)\s*(.*)")
_PY_SET_RE = re.compile(r"(?:store\.)?([A-Za-z_]\w*)\s*" + _SET_OPS)
_PY_BLOCK_RE = re.compile(r"(?:init\s+(?:[+-]?\d+\s+)?)?python\b[^:]*:")
_INIT_BLOCK_RE = re.compile(r"init(?:\s+[+-]?\d+)?\s*:")
# A `python:` block of the story's flow (not `python hide:` or `python in
# x:`, whose names are not the store's).
_PYTHON_BLOCK_RE = re.compile(r"python\s*:")
_ACTION_SET_RE = re.compile(
    r"""\b(?:(?:SetVariable|ToggleVariable|(VariableInputValue))\s*\(|"""
    r"""(?:SetField|ToggleField|(FieldInputValue))\s*\(\s*store\s*,)"""
    r"""\s*["']([A-Za-z_]\w*)["']""")
# A dotted name set (docs/plan.md Phase 60 item 9q): a `$` line's or a
# Python line's target, a screen's field action on an object, a dotted
# SetVariable, `setattr(obj, "x", ...)`.
_ATTR_SET_RE = re.compile(
    r"(?:\$\s*)?(?:(?:renpy\.)?store\.)?"
    r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+)\s*" + _SET_OPS)
_ATTR_ACTION_RE = re.compile(
    r"""\b(?:(?:SetField|ToggleField|(FieldInputValue))\s*\(\s*"""
    r"""((?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*)\s*,|"""
    r"""(?:SetVariable|ToggleVariable|(VariableInputValue))\s*\(|"""
    r"""setattr\s*\(\s*((?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*)\s*,)"""
    r"""\s*["']([A-Za-z_][\w.]*)["']""")
# A `$` line whose target may be a story value: a name, a dotted name or a
# part of one (kinetic_extract.values reads it).
_DOLLAR_ASSIGN_RE = re.compile(
    r"\$\s*[A-Za-z_][\w.]*\s*(?:\[.*?\]\s*)*" + _SET_OPS)
# `$ name(...)`: a call of a function by its plain name (item 9q2).
_DOLLAR_CALL_RE = re.compile(r"\$\s*[A-Za-z_]\w*\s*\(.*\)\s*")
# `$ name.method(...)`: a call of an object's method (docs/plan.md Phase
# 68 item 14b: a list changed in place).
_DOLLAR_METHOD_RE = re.compile(r"\$\s*[A-Za-z_][\w.]*\.\w+\s*\(.*\)\s*")
# A list changed in place by one of its own methods.
_LIST_CHANGE_RE = re.compile(
    r"\$\s*[A-Za-z_]\w*\.(?:remove|append|pop)\s*\(.*\)\s*")
# A dictionary changed by one of its own methods.
_DICT_CHANGE_RE = re.compile(
    r"\$\s*([A-Za-z_]\w*)\.(?:update|clear|setdefault|popitem)\s*\(.*\)\s*")
# Item 9k's places that set a variable the converter does not read: a
# label's parameters, a call's keyword arguments, a `while` test's names
# and Python's `for` targets (loop variables), `$ a, b = ...`, and
# `setattr(store, "x", ...)`.
_LABEL_PARAMS_RE = re.compile(
    r"label\s+(" + _LABEL_NAME_RE.pattern + r")\s*\((.*)\)\s*(?:hide\s*)?:")
_CALL_ARGS_RE = re.compile(
    r"call\s+(" + _LABEL_NAME_RE.pattern + r")\s*\((.*)\)"
    r"(?:\s+from\s+\S+)?")
_WHILE_RE = re.compile(r"while\s+(.+):")
_FLOW_SITE_RE = re.compile(
    r"(call|jump)\s+(" + _LABEL_NAME_RE.pattern + r")\s*(?:\((.*)\))?"
    r"(?:\s+from\s+\S+)?")
# A collection changed in place (docs/plan.md Phase 60 item 9p2): a part
# set (`$ flags["met"] = True`, `order[0] += 1` in Python), a method
# that changes it, `del`, a screen's `SetDict`/`ToggleDict`.
_ITEM_SET_RE = re.compile(
    r"(?:\$\s*)?(?:(?:renpy\.)?store\.)?([A-Za-z_]\w*)\s*(?:\[.*?\]\s*)+"
    + _SET_OPS)
_ITEM_CHANGE_RE = re.compile(
    r"(?<![\w.])(?:(?:renpy\.)?store\.)?([A-Za-z_]\w*)(?:\s*\[[^\]]*\])*"
    r"\s*\.(?:append|extend|insert|pop|popitem|remove|clear|update|"
    r"setdefault|sort|reverse|add|discard|difference_update|"
    r"intersection_update|symmetric_difference_update)\s*\(")
_ITEM_DEL_RE = re.compile(
    r"(?:\$\s*)?del\s+(?:(?:renpy\.)?store\.)?([A-Za-z_]\w*)\s*\[")
_ITEM_ACTION_RE = re.compile(
    r"\b(?:SetDict|ToggleDict)\s*\(\s*(?:(?:renpy\.)?store\.)?"
    r"([A-Za-z_]\w*)\s*,")
_GLOBAL_RE = re.compile(r"global\s+(.+)")
_CLASS_RE = re.compile(r"class\s+[A-Za-z_]\w*\s*(?:\(.*\))?\s*:")
_FOR_RE = re.compile(r"(?:async\s+)?for\s+(.+?)\s+in\s")
_UNPACK_RE = re.compile(
    r"\$\s*\(?\s*((?:(?:renpy\.)?store\.)?[A-Za-z_]\w*\s*"
    r"(?:,\s*(?:(?:renpy\.)?store\.)?[A-Za-z_]\w*\s*)+),?\s*\)?\s*=(?!=)")
_SETATTR_RE = re.compile(
    r"""\bsetattr\s*\(\s*(?:renpy\.)?store\s*,\s*["']([A-Za-z_]\w*)["']""")
# A variable set by its name (docs/plan.md Phase 69 item 5c), the name as
# written: an action or a bar's value given it, `setattr(store, name,
# ...)`, a part of `globals()`, `store.__dict__` or `vars(store)` set.
_STORE = r"(?:renpy\s*\.\s*)?store"
_NAME_SET_RE = re.compile(
    r"\b(?:(?:SetVariable|ToggleVariable|CycleVariable|IncrementVariable|"
    r"VariableInputValue|VariableValue)\s*\(|(?:SetField|ToggleField|"
    r"CycleField|IncrementField|FieldInputValue|FieldValue|setattr)"
    r"\s*\(\s*" + _STORE + r"\s*,)\s*([^,()]*)([,()]|$)")
_GLOBALS = (r"\b(?:globals\s*\(\s*\)|" + _STORE + r"\s*\.\s*__dict__|"
            r"vars\s*\(\s*" + _STORE + r"\s*\))\s*")
_GLOBALS_SET_RE = re.compile(
    _GLOBALS + r"\[\s*([^\]]*)\]\s*(?:[-+*/%|&]|//|\*\*)?=(?!=)")
# One that may set any variable: `globals().update(...)`, `exec(...)`; and
# one set inside an expression, `(name := value)`.
_ANY_SET_RE = re.compile(
    _GLOBALS + r"\.\s*update\s*\(|(?<![\w.])exec\s*\(")
# A name in quotes that goes no further than the call or part it names, not
# one some line hands on; nor the name of a label or screen.
_NAME_USED_RE = re.compile(
    r"(?:\b(?:Jump|Call|Start|Replay|Show|ShowTransient|ShowMenu|Hide|"
    r"ToggleScreen|renpy\s*\.\s*(?:jump|call|(?:show|hide|call|get|has)_"
    r"(?:screen|label)))\s*\(|"
    r"\b(?:(?:Set|Toggle|Cycle|Increment)Variable|VariableInputValue|"
    r"VariableValue)\s*\(|\b(?:(?:Set|Toggle|Cycle|Increment)Field|"
    r"FieldInputValue|FieldValue|(?:set|get|has|del)attr)\s*\(\s*" + _STORE
    + r"\s*,|" + _GLOBALS + r"\[)\s*([\"'])\w+\1")
_WALRUS_RE = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*:=")
# A named menu, `menu name:`, which is also a label.
_NAMED_MENU_RE = re.compile(r"menu\s+(" + _LABEL_NAME_RE.pattern + r")\s*:")
# `$ renpy.jump("x")` and `$ renpy.call("x")` with a literal label.
_PY_FLOW_RE = re.compile(
    r"""\$\s*renpy\.(jump|call)\(\s*(?:"([^"]*)"|'([^']*)'|(.*?))\s*[,)]""")
# `renpy.register_statement("name", ...)`: a creator-defined statement;
# the empty name replaces the say statement (SAY_STATEMENT).
_REGISTER_STATEMENT_RE = re.compile(
    r"register_statement\(\s*(?:name\s*=\s*)?[\"']([^\"']*)[\"']")
# The name `renpy.register_statement` gives the say statement: Ren'Py
# parses every line no statement's keyword starts as the creator's
# statement registered with it.
SAY_STATEMENT = ""
# Its arguments that shape Ren'Py's translation blocks: `translatable=
# True`; `post_execute=`/`post_label=` (a PostUserStatement follows the
# statement); `init=True` (an Init wraps it); `block="script"` or
# `"script-possible"` (its block is parsed as script).
_TRANSLATABLE_RE = re.compile(r"\btranslatable\s*=\s*True\b")
_POST_RE = re.compile(r"\bpost_(?:execute|label)\s*=\s*(?!None\b)\w")
_INIT_TRUE_RE = re.compile(r"\binit\s*=\s*True\b")
_SCRIPT_BLOCK_RE = re.compile(
    r"\bblock\s*=\s*[\"'](?:script|script-possible)[\"']")
_AUDIO_KEYWORDS = frozenset({"play", "queue", "stop", "voice"})
# The built-in text boxes the converter draws Ren'Py's NVL window and
# `show text` lines in (docs/plan.md Phase 64 item 11; kinetic_extract.
# text_boxes).
NVL_BOX = "nvl"
TEXT_BOX = "text"
# NVL mode (docs/plan.md Phase 64 item 11): `nvl clear` and its Python
# form `$ nvl_clear()`, which start a new page of the NVL window; `nvl
# show` and `nvl hide` only show or hide the window, which a run in the
# `nvl` box does by itself.
_NVL_CLEAR_RE = re.compile(r"nvl\s+clear\s*")
_NVL_CLEAR_CALL_RE = re.compile(r"\$\s*(?:renpy\.)?(?:store\.)?nvl_clear"
                                r"\(\s*\)\s*")
_NVL_WINDOW_RE = re.compile(r"nvl\s+(?:show|hide)\b.*")
# `$ renpy.pause(...)`: an interaction, as a `pause` statement is
# (docs/plan.md Phase 65 item 13b).
_PAUSE_CALL_RE = re.compile(r"\$\s*renpy\.pause\s*\(.*\)\s*")
# `$ renpy.call_screen(...)` or `$ ui.interact(...)`, its value kept or
# not: Ren'Py waits there, as at a `call screen` the converter does not
# convert (docs/plan.md Phase 65 item 13b).
_SCREEN_CALL_RE = re.compile(
    r"\$\s*(?:[\w.]+\s*=\s*)?(?:renpy\.call_screen|ui\.interact)\s*\(.*")
# `config.nvl_list_length` (or the older store variable
# `nvl_list_length`): the most NVL entries Ren'Py keeps on the page.
_NVL_LIST_LENGTH_RE = re.compile(
    r"(?:(?:define|\$)\s*(?:[+-]?\d+\s+)?)?(?:store\.)?(?:config\.)?"
    r"nvl_list_length\s*=(?!=)\s*(.*?)\s*")
NVL_LIST_LENGTH_UNREAD = ("nvl_list_length is not a literal number or None: "
                          "an nvl run keeps all its lines")
# `show text "..."`: Ren'Py's text image, a line shown centred on the
# screen (docs/plan.md Phase 64 item 11), its string plain or in `_()`.
_SHOW_TEXT_RE = re.compile(r"text\s+(?:(_)\s*\(\s*)?(?=[\"'])")
CREATOR_STATEMENT = "creator-defined statement: not converted"
SHOW_SCREEN = "show screen: a screen, not an image; not converted"
CALL_SCREEN = "call screen: a screen, not converted; the walk goes on after it"
# A `call screen` with an `if` chain on `_return` after it that is no
# choice made on a screen (docs/plan.md Phase 61 item 8): why.
SCREEN_NOT_CHOICE = ("screen choice not converted ({why}): the screen "
                     "and the if chain after it stay as before")
AUDIO_IN_MENU = "audio inside an unsupported menu: not converted"

# Block-opening keywords whose contents the walker skips silently (the
# statement itself is recognized).
_QUIET_BLOCK_KEYWORDS = frozenset({"init", "python", "screen", "transform"})
# Single-line statements skipped without a report.
_QUIET_STATEMENT_KEYWORDS = frozenset(
    {"window", "with", "pause", "return", "default", "$"})

# docs/content-format.md caps enforced by the validator.
PROMPT_MAX = 199       # prompt "shorter than 200 characters"
LABEL_MAX = 119        # route label "shorter than 120 characters"
ID_MAX = 64            # docs/content-schema.json $defs/id pattern

_SLUG_BAD_RE = re.compile(r"[^A-Za-z0-9_-]+")


def slug(text: str | None, fallback: str, lead: bool = False) -> str:
    """Id-safe slug of a name: non-[A-Za-z0-9_-] runs become `-` (the
    item-id scheme of kinetic_extract.timeline, reused for branch ids).
    ``lead``: the slug starts an id (a route's, an item's), which must
    start with a letter or digit, so a leading `_` goes too (docs/plan.md
    Phase 60 item 9o2e); a slug after a prefix keeps it, as before."""
    raw = _SLUG_BAD_RE.sub("-", (text or "").strip()).strip("-")
    if lead:
        raw = raw.lstrip("_-")
    return raw[:60] if raw else fallback



def _call_arguments(text: str, start: int) -> list[str] | None:
    """The arguments of the call whose `(` is just before `start`, split
    at the commas outside brackets and strings, each stripped; None when
    the call does not close."""
    out, depth, quote, i, begin = [], 0, "", start, start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                out.append(text[begin:i].strip())
                return [a for a in out if a]
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(text[begin:i].strip())
            begin = i + 1
        i += 1
    return None


# A whole string literal, double- or single-quoted.
_STRING_RE = re.compile(r""""(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'""")


def string_at(text: str, pos: int = 0) -> tuple[str, int] | None:
    """The double- or single-quoted string literal at ``text[pos]``:
    (its text, the index after it), else None (docs/plan.md Phase 60
    item 9n2: an ATL frame may be either)."""
    if text[pos:pos + 1] == "'":
        m = _STRING_RE.match(text, pos)
        value = _literal_value(m.group(0)) if m is not None else None
        return (value, m.end()) if m is not None and value is not None \
            else None
    return _parse_quoted(text, pos)


def string_literal(text: str) -> str | None:
    """``text``'s value when it is one string literal, either quote, and
    nothing else, else None."""
    m = _STRING_RE.fullmatch(text.strip())
    return _literal_value(m.group(0)) if m is not None else None


def _literal_value(literal: str) -> str | None:
    """A double- or single-quoted literal's text, as the converter reads
    say text (_parse_quoted)."""
    if literal[:1] == "'":
        inner = literal[1:-1].replace("\\'", "'")
        literal = '"' + inner.replace('"', '\\"') + '"'
    parsed = _parse_quoted(literal, 0)
    return parsed[0] if parsed else None


def character_kind(line: str) -> str | None:
    """The `kind=` name of a Character statement (_DEFINE_CHAR_RE) that
    gives no name argument, which Ren'Py then takes from its kind; None
    otherwise, or when `kind` is not a plain name."""
    m = _DEFINE_CHAR_RE.match(line)
    args = _call_arguments(line, m.end()) if m else None
    if args is None:
        return None
    kind = None
    for arg in args:
        kw = _KEYWORD_ARG_RE.fullmatch(arg)
        if kw is None or kw.group(1) == "name":
            return None
        if kw.group(1) == "kind":
            kind = kw.group(2).strip()
    return kind if kind and _DOTTED_NAME_RE.fullmatch(kind) else None


def character_name(line: str) -> tuple[str, str] | None:
    """``(variable, display name)`` of a Character statement
    (_DEFINE_CHAR_RE: `define x = Character(...)`, `$ x = ...` or an
    `init python` assignment, `DynamicCharacter(...)` and the others),
    or None when it is not one or its name is not a literal the
    converter can read. The name is the first
    positional argument or `name=`, a string literal, plain or wrapped in
    `_()` or `__()` (Ren'Py's translation markers, so the name is the
    text a `translate ... strings` block translates); a longer
    expression starting with such a literal (`"Ana" + x`) gives the
    literal, the part the converter can read. A dynamic
    character (`DynamicCharacter("var")`, or `dynamic=True`) names a
    variable whose value Ren'Py shows: its name reads `[var]`, as
    `Character("[var]")` does, kept literal like any interpolation. The
    literal is read as Python reads it (renpy_lexer.name_text)."""
    m = _DEFINE_CHAR_RE.match(line)
    if m is None:
        return None
    args = _call_arguments(line, m.end())
    if args is None:
        return None
    dynamic = m.group(2) == "DynamicCharacter"
    name_arg = None
    for arg in args:
        kw = _KEYWORD_ARG_RE.fullmatch(arg)
        if kw is None:
            if name_arg is None:
                name_arg = arg
        elif kw.group(1) == "name":
            name_arg = kw.group(2).strip()
        elif kw.group(1) == "dynamic":
            dynamic = kw.group(2).strip() == "True"
    if name_arg is None:
        return None
    # An expression starting with a literal (`"Ana " + str(n)`) gives
    # that literal, as the converter read names before item 9b.
    lit = _NAME_ARG_RE.match(name_arg)
    if lit is None or bool(lit.group(1)) != bool(lit.group(3)):
        return None
    # Python's string, as Ren'Py evaluates it (docs/plan.md Phase 67
    # item 9).
    value = name_text(lit.group(2))
    if dynamic:
        value = value.strip()
        if (lit.group(1) or lit.end() != len(name_arg)
                or not _DOTTED_NAME_RE.fullmatch(value)):
            return None
        value = f"[{value}]"
    return define_var(m), value


def define_var(m: re.Match[str]) -> str:
    """The variable a Character statement (_DEFINE_CHAR_RE) sets, as a
    say statement names it: `store.e` is `e`."""
    var = m.group(1)
    return var[len("store."):] if var.startswith("store.") else var


def character_image(line: str) -> str | None:
    """The image tag a Character statement gives with a literal `image=`
    (the tag its say statements' image attributes change, Ren'Py's
    ``image_tag``), or None."""
    m = _DEFINE_CHAR_RE.match(line)
    args = _call_arguments(line, m.end()) if m else None
    for arg in args or []:
        kw = _KEYWORD_ARG_RE.fullmatch(arg)
        if kw is not None and kw.group(1) == "image":
            tag = _literal_value(kw.group(2).strip()) \
                if kw.group(2).strip()[:1] in "\"'" else None
            return tag.strip() or None if tag is not None else None
    return None


def parser_lines(text: str,
                 notes: list[tuple[int, str, str]] | None = None,
                 settled: dict[str, settings.Setting] | None = None,
                 kinds: dict[int, str] | None = None,
                 answers: dict[int, str] | None = None,
                 assigned: dict[str, Any] | None = None,
                 folds: "FileFolds | None" = None) -> list[str]:
    """A script's lines as the statement walk reads them
    (renpy_lexer.story_lines: each logical line at its first physical
    line's index), with a `call`'s `from` clause written alone on the
    next line joined onto the call (_join_from_clauses) and a label's `if`
    chains on `_in_replay`, and on the settled settings (``settled``,
    kinetic_extract.settings), read as the story runs them
    (_fold_runtime; ``notes`` gets what it did, ``kinds`` each line it
    left out with why: REPLAY_KIND or SETTING_KIND), and so are a menu
    whose choices set a settled toggle and a menu the hints file answers
    (``answers``, its line to the choice's text: _fold_menu; ``assigned``
    gets what an answered choice sets), and the hints file's folds
    (``folds``: outcomes, versions dropped, the branch rule; FileFolds)."""
    lines = story_lines(text)
    _join_from_clauses(lines)
    if "_in_replay" in text or settled is not None or answers \
            or folds is not None and folds.any():
        _fold_runtime(lines, notes if notes is not None else [],
                      settled or {}, kinds if kinds is not None else {},
                      answers or {}, assigned, folds)
    return lines


# Blocks whose lines are not label flow (Python, screens, ATL and the
# like): _fold_runtime leaves them as written, and a quoted string in one
# is no say line. A `scene`, `show` or `camera` that opens a block opens
# an ATL one, whose strings name pictures (docs/plan.md Phase 68 item
# 16f).
_NOT_FLOW_WORDS = frozenset({"python", "init", "screen", "transform",
                             "image", "style", "translate", "define",
                             "default", "testcase", "layeredimage",
                             "scene", "show", "camera"})
REPLAY_FALSE = ("_in_replay is None in the story (a gallery's replay "
                "sets it)")
# Why _fold_runtime left a line out: an arm only a gallery's replay
# takes, or one a settled setting rules out.
REPLAY_KIND = "replay"
SETTING_KIND = "setting"
# A line the hints file leaves out (docs/plan.md Phase 68 item 13).
HINTS_KIND = "hints"


@dataclass
class FileFolds:
    """What the hints file folds in one file's lines (docs/plan.md Phase
    68 item 13; HintFolds.for_file): ``outcomes`` an `if` chain's line to
    the line of the arm taken (a roll's or minigame's outcome),
    ``dropped`` the versions dropped (each a variable to a value: a menu
    choice setting one is left out), ``first`` the lines of the menus
    the branch rule reads as their first choice. The fold fills
    ``chains`` (each outcome's chain found: its line to its arms' lines)
    and ``applied`` (what it did: (hint key, line, statement, words))."""

    outcomes: dict[int, int] = field(default_factory=dict)
    dropped: list[dict[str, Any]] = field(default_factory=list)
    first: set[int] = field(default_factory=set)
    chains: dict[int, list[int]] = field(default_factory=dict)
    applied: dict[tuple[str, int], tuple[str, str]] = field(
        default_factory=dict)
    # Each dropped version (its index in ``dropped``) a choice set.
    found: set[int] = field(default_factory=set)

    def any(self) -> bool:
        return bool(self.outcomes or self.dropped or self.first)


@dataclass
class HintFolds:
    """The hints file's folds of a project's lines (FileFolds): outcomes
    by source (`game/x.rpy:12` -> `game/x.rpy:14`), the versions dropped
    and whether the branch rule holds. ``for_file`` gives one file's;
    ``chains`` and ``applied`` gather what the folds found and did, by
    source."""

    outcomes: dict[str, str] = field(default_factory=dict)
    dropped: list[dict[str, Any]] = field(default_factory=list)
    branch_rule: bool = False
    files: dict[str, FileFolds] = field(default_factory=dict)

    def for_file(self, rel: str) -> FileFolds:
        if rel not in self.files:
            outcomes = {}
            for chain, arm in self.outcomes.items():
                at, _sep, line = chain.rpartition(":")
                if at == rel:
                    outcomes[int(line)] = int(arm.rpartition(":")[2])
            self.files[rel] = FileFolds(outcomes, list(self.dropped))
        return self.files[rel]

    def chains(self) -> dict[str, set[str]]:
        return {f"{rel}:{n}": {f"{rel}:{a}" for a in arms}
                for rel, one in self.files.items()
                for n, arms in one.chains.items()}

    def versions_found(self) -> set[int]:
        """The dropped versions (by index) some menu choice set."""
        return set().union(*(one.found for one in self.files.values())) \
            if self.files else set()

    def applied(self) -> list[dict[str, str]]:
        return [{"key": key, "source": f"{rel}:{n}", "statement": statement,
                 "what": what}
                for rel, one in sorted(self.files.items())
                for (key, n), (statement, what) in sorted(
                    one.applied.items(), key=lambda kv: kv[0][1])]


@dataclass(frozen=True)
class FlowChain:
    """An `if` chain of label flow as settings.settle weighs it: each arm
    its test (None for `else`), the say lines its block holds, whether it
    leaves (its block ends in a `jump` or `return`) and the label a
    literal `jump` ending it goes to; the say lines after the chain that
    an arm going on comes to (up to the end of the block the chain stands
    in, or a `jump` or `return` there) and the label such a `jump` there
    goes to, or the next label the story falls into; and the global label
    the chain is in."""

    arms: tuple[tuple[str | None, int, bool, str | None], ...]
    after: int
    after_target: str | None = None
    label: str | None = None


def _jump_target(text: str) -> str | None:
    """The global label a literal `jump` statement goes to, else None."""
    m = _FLOW_SITE_RE.fullmatch(text)
    if m is None or m.group(1) != "jump" or m.group(2) == "expression":
        return None
    return m.group(2).split(".")[0] or None


def flow_chains(lines: list[str]) -> list[FlowChain]:
    """Each `if` chain of label flow (_NOT_FLOW_WORDS aside), FlowChain."""
    out: list[FlowChain] = []
    labels = _global_labels(lines)
    for k, line, indent in _flow_ifs(lines):
        heads, j = _chain_heads(lines, k + 1, k + 1, line, indent)
        words = [statement_word(h) for _n, h in heads]
        arms: list[tuple[str | None, int, bool, str | None]] = []
        for a, (w, (n, h)) in enumerate(zip(words, heads)):
            stop = heads[a + 1][0] - 1 if a + 1 < len(heads) else j
            body = _flow_lines(lines, n, stop)
            # A label written inside the arm starts what jumps to it, not
            # the arm's own lines.
            body = body[:next((i for i, b in enumerate(body)
                               if statement_word(b) == "label"), len(body))]
            says = sum(1 for b in body if _says(b))
            leaves = bool(body) and statement_word(body[-1]) in (
                "jump", "return") or bool(body) and bool(
                re.match(r"\$\s*renpy\.jump\b", body[-1]))
            arms.append((None if w == "else"
                         else h[len(w):].rstrip()[:-1].strip(), says,
                         leaves, _jump_target(body[-1]) if body else None))
        after = 0
        target = None
        atl: int | None = None      # the indent of an ATL block's opener
        for m in range(j, len(lines)):
            content = strip_comment(lines[m])
            text = content.strip()
            if not text:
                continue
            depth = len(content) - len(content.lstrip(" \t"))
            if atl is not None and depth > atl:
                continue
            atl = depth if _opens_outside(text) else None
            if depth < indent or depth == indent and (
                    statement_word(text) in ("jump", "return", "label")):
                if depth == indent:
                    target = _jump_target(text)
                m = _LABEL_FULL_RE.match(text)
                if m and not m.group(1).startswith("."):
                    # The story falls through into the next label.
                    target = m.group(1).split(".")[0] or None
                break
            after += _says(text)
        out.append(FlowChain(tuple(arms), after, target, labels.get(k)))
    return out


def _opens_outside(head: str) -> bool:
    """Whether a stripped line opens a block that is not label flow
    (_NOT_FLOW_WORDS)."""
    return head.endswith(":") and statement_word(head) in _NOT_FLOW_WORDS


def _flow_lines(lines: list[str], start: int, stop: int) -> list[str]:
    """The lines of ``lines[start:stop]`` that are label flow, stripped,
    blank ones left out: those inside a block that is none (an ATL one,
    Python; _opens_outside) are not in it."""
    out: list[str] = []
    outside: int | None = None
    for raw in lines[start:stop]:
        content = strip_comment(raw)
        text = content.strip()
        if not text:
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        if outside is not None and indent > outside:
            continue
        outside = indent if _opens_outside(text) else None
        out.append(text)
    return out


def _global_labels(lines: list[str]) -> dict[int, str]:
    """Each line's global label (the last `label x:` at the left margin
    above it), by index; lines before the first are left out."""
    out: dict[int, str] = {}
    current: str | None = None
    for k, raw in enumerate(lines):
        if raw[:1] not in (" ", "\t"):
            m = _LABEL_FULL_RE.match(raw.strip())
            if m:
                current = m.group(1).split(".")[0] or current
            elif raw.strip():
                current = None
        if current is not None:
            out[k] = current
    return out


def label_graph(lines_of: list[tuple[str, list[str]]]
                ) -> dict[str, tuple[int, set[str]]]:
    """Each global label's say lines and the global labels its flow may go
    to: a literal `jump` or `call` in it, and the next label when it falls
    through into it (settings.settle weighs a setting's arms by what they
    lead to)."""
    graph: dict[str, tuple[int, set[str]]] = {}
    for _rel, lines in lines_of:
        current: str | None = None
        says = 0
        nexts: set[str] = set()
        last = ""
        body: int | None = None
        outside: int | None = None

        def close(following: str | None) -> None:
            if current is None:
                return
            if following is not None and last not in ("jump", "return"):
                nexts.add(following)
            old = graph.get(current, (0, set()))
            graph[current] = (old[0] + says, old[1] | nexts)

        for raw in lines:
            content = strip_comment(raw)
            head = content.strip()
            if not head:
                continue
            indent = len(content) - len(content.lstrip(" \t"))
            if outside is not None and indent <= outside:
                outside = None
            if indent == 0:
                m = _LABEL_FULL_RE.match(head)
                name = m.group(1).split(".")[0] if m else ""
                if m and name:
                    if name != current:
                        close(name)
                        current, says, nexts, last = name, 0, set(), ""
                        body = None
                    continue
                close(None)
                current, says, nexts, last = None, 0, set(), ""
                body = None
                continue
            if current is None or outside is not None:
                continue
            word = statement_word(head)
            if head.endswith(":") and word in _NOT_FLOW_WORDS:
                outside = indent
                continue
            m = _FLOW_SITE_RE.fullmatch(head)
            if m and m.group(2) not in ("expression", "screen"):
                target = m.group(2).split(".")[0]
                if target:
                    nexts.add(target)
            says += _says(head)
            # A `jump` or `return` nested in an `if` arm lets the label
            # fall on (gallery_labels).
            body = indent if body is None else body
            last = word if indent <= body else ""
        close(None)
    return graph


def _flow_ifs(lines: list[str]):
    """Each `if` head of label flow: (index, stripped line, indent)."""
    outside: int | None = None
    for k, raw in enumerate(lines):
        content = strip_comment(raw)
        head = content.strip()
        if not head:
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        if outside is not None and indent <= outside:
            outside = None
        word = statement_word(head)
        if outside is None and word == "if" and head.endswith(":"):
            yield k, head, indent
        if outside is None and head.endswith(":") \
                and word in _NOT_FLOW_WORDS:
            outside = indent


def _fold_runtime(lines: list[str], notes: list[tuple[int, str, str]],
                  settled: dict[str, settings.Setting],
                  kinds: dict[int, str],
                  answers: dict[int, str] | None = None,
                  assigned: dict[str, Any] | None = None,
                  folds: FileFolds | None = None) -> None:
    """Rewrite, in place, each `if` chain of label flow (any line but
    those of Python blocks, screens and the like: _NOT_FLOW_WORDS) a test
    of which names Ren'Py's `_in_replay` as the story runs it, where
    `_in_replay` is None (docs/plan.md Phase 68 item 2;
    conditions.fold_replay), or a settled setting (item 12;
    settings.fold): an arm whose test is then false is left out, its
    lines blank; the first arm whose test is then true (or an `else`) is
    the last; when no arm is left the chain is passed over, when the
    first left is always taken its block is read in line (its head blank,
    its lines at the chain's indent), else the arms left are the chain,
    each test the part that still decides it (`if _in_replay or met:` is
    `if met:`). Line numbers hold. A chain with a test naming one that
    the fold does not decide stays as written. ``notes`` gets (line,
    statement, reason) for each arm left out and each chain changed,
    ``kinds`` each blanked line's index with why (REPLAY_KIND,
    SETTING_KIND). A `menu:` of label flow whose choices each set one
    settled toggle, or one ``answers`` answers, is read as its choice
    (_fold_menu); so is the hints file's (``folds``): a chain given an
    outcome read as that arm (_fold_outcome), a menu's choices setting a
    version dropped left out, a menu the branch rule reads as its first
    choice."""
    # The indent of the block that is not label flow the line is in (a
    # label's lines may stand at its own indent, a top-level statement
    # is flow too).
    outside: int | None = None
    k = 0
    while k < len(lines):
        content = strip_comment(lines[k])
        head = content.strip()
        if not head:
            k += 1
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        if outside is not None and indent <= outside:
            outside = None
        word = statement_word(head)
        if outside is None and word == "if" and head.endswith(":") \
                and folds is not None and k + 1 in folds.outcomes \
                and _fold_outcome(lines, k, head, indent, notes, kinds,
                                  folds):
            continue
        if outside is None and word == "if" and head.endswith(":") \
                and _fold_chain(lines, k, head, indent, notes, settled,
                                kinds):
            continue  # the line is read again as rewritten
        if outside is None and word == "menu" and head.endswith(":") \
                and _fold_menu(lines, k, head, indent, notes, settled,
                               kinds, (answers or {}).get(k + 1),
                               assigned, folds):
            continue
        if outside is None and head.endswith(":") \
                and word in _NOT_FLOW_WORDS:
            outside = indent
        k += 1


_PERSISTENT_SET_RE = re.compile(
    r"\$\s*(?:store\.)?(persistent\.[A-Za-z_]\w*)\s*=(?!=)\s*(.+)")


# A choice's text marking it disabled (Phase 68 item 12, editions).
_DISABLED_RE = re.compile(r"\(disabled\)", re.IGNORECASE)


def _holds_label(lines: list[str], start: int, stop: int) -> bool:
    """Whether lines[start:stop] hold a `label` statement: a block the
    story may jump into though its arm or choice is never taken, so not
    one to leave out."""
    return any(statement_word(strip_comment(lines[m]).strip()) == "label"
               for m in range(start, stop))


def _fold_choice_tests(lines: list[str],
                       choices: list[tuple[int, int, str]],
                       tests: list[str | None],
                       notes: list[tuple[int, str, str]],
                       settled: dict[str, settings.Setting],
                       kinds: dict[int, str]) -> bool:
    """A menu's choices shown on a settled setting (`"Grab it" if
    persistent.rough:`): one the setting hides is left out (SETTING_KIND),
    one it always shows loses its test, and a test the setting decides
    only part of keeps the rest. A choice whose text is marked `(disabled)`
    is left out too, unless every choice is. Whether it changed any."""
    changed = False
    marked = [c for c, (head, stop, text) in enumerate(choices)
              if _DISABLED_RE.search(text)
              and not _holds_label(lines, head, stop)]
    if len(marked) < len(choices):
        for c in marked:
            # An option marked disabled (an edition's "for a later
            # update"): the game shows it greyed, never taken.
            head, stop, text = choices[c]
            written = strip_comment(lines[head]).strip()
            for m in range(head, stop):
                if strip_comment(lines[m]).strip():
                    kinds[m] = SETTING_KIND
            lines[head:stop] = [""] * (stop - head)
            notes.append((head + 1, written, "menu choice marked disabled: "
                          "never taken; its lines left out"))
            changed = True
    for c, ((head, stop, _text), test) in enumerate(zip(choices, tests)):
        if c in marked and len(marked) < len(choices):
            continue
        if test is None or not settings.mentions(test, settled):
            continue
        got, _kind = _fold_test(test, settled)
        if got is None or got == test:
            continue
        written = strip_comment(lines[head]).rstrip()
        why = _setting_words(test, settled)
        if got is False:
            if _holds_label(lines, head, stop):
                continue
            for m in range(head, stop):
                if strip_comment(lines[m]).strip():
                    kinds[m] = SETTING_KIND
            lines[head:stop] = [""] * (stop - head)
            notes.append((head + 1, written.strip(),
                          f"menu choice never shown: {why}; its lines left "
                          "out"))
            changed = True
            continue
        body = written[:-1].rstrip() if written.endswith(":") else ""
        pre = body[:-len(test)].rstrip() if body.endswith(test) else ""
        if not pre.endswith("if"):
            continue
        if got is True:
            lines[head] = pre[:-2].rstrip() + ":"
            notes.append((head + 1, written.strip(),
                          f"menu choice always shown: {why}"))
        else:
            # The test less what the settings decide.
            lines[head] = f"{pre} {got}:"
            notes.append((head + 1, written.strip(),
                          f"menu choice's test read without its settings: "
                          f"{why}"))
        changed = True
    return changed


_ANSWER_SET_RE = re.compile(
    r"\$\s*(?:store\.)?([A-Za-z_]\w*)\s*=(?!=)\s*(.+)")


def _fold_menu(lines: list[str], k: int, line: str, indent: int,
               notes: list[tuple[int, str, str]],
               settled: dict[str, settings.Setting], kinds: dict[int, str],
               answer: str | None,
               assigned: dict[str, Any] | None = None,
               folds: FileFolds | None = None) -> bool:
    """A `menu:` of label flow (no name, no arguments) at index ``k``
    read as the story runs it (docs/plan.md Phase 68 item 12): when the
    hints file answers it (``answer``, a choice's text), or when every
    choice sets one settled toggle to a literal (`$ persistent.gore =
    True`; settings.TOGGLE), the choices left out are those not answered
    or setting another value, their lines blank (SETTING_KIND); one left
    is read in line (the menu's, its captions' and the choice's heads
    blank, its block at the menu's indent), else the menu keeps the
    choices left. An answered choice's own `$ name = literal` lines go
    into ``assigned``: an entry questionnaire's answers are the story's
    state from its start. The hints file's folds (``folds``) leave out
    the choices that set a version it drops, and read a menu the branch
    rule names as its first choice, their lines blank (HINTS_KIND).
    Whether it rewrote the menu."""
    block, j = _gather_block(lines, k + 1, indent)
    if not block:
        return False
    base = block[0][2]
    choices: list[tuple[int, int, str]] = []   # (head index, stop, text)
    tests: list[str | None] = []
    captions: list[int] = []
    for n, (lineno, text, depth) in enumerate(block):
        if depth != base:
            continue
        read = _menu_line(text)
        if read.kind == "choice":
            choices.append((lineno - 1, -1, read.text.strip()))
            tests.append(read.test)
        elif read.kind in ("caption", "say") and not choices:
            captions.append(lineno - 1)
        elif read.kind != "ignore":
            return False
    if not choices:
        return False
    choices = [(head, choices[c + 1][0] if c + 1 < len(choices) else j, text)
               for c, (head, _stop, text) in enumerate(choices)]
    if _fold_choice_tests(lines, choices, tests, notes, settled, kinds):
        return True  # read again with the choices it leaves
    if len(choices) < 2 or line.strip() != "menu:":
        return False
    kind = SETTING_KIND
    hinted = _hinted_choices(lines, choices, tests, k, folds) \
        if answer is None and folds is not None else None
    if answer is not None:
        keep = [c for c, (_h, _s, text) in enumerate(choices)
                if text == answer]
        why = f"the hints file answers it: {answer}"
    elif hinted is not None:
        keep, why, key = hinted
        kind = HINTS_KIND
    else:
        sets: list[tuple[str, Any]] = []
        for head, stop, _text in choices:
            depth = None
            found = None
            for m in range(head + 1, stop):
                content = strip_comment(lines[m])
                body = content.strip()
                if not body:
                    continue
                here = len(content) - len(content.lstrip(" \t"))
                depth = here if depth is None else depth
                hit = _PERSISTENT_SET_RE.fullmatch(body) if here == depth \
                    else None
                if hit is not None:
                    found = (hit.group(1),
                             settings.literal_text(hit.group(2)))
            if found is None or found[1] is settings.UNSETTLED:
                return False
            sets.append(found)
        name = sets[0][0]
        one = settled.get(name)
        if one is None or one.kind not in (settings.TOGGLE, settings.HINTS) \
                or any(n != name for n, _v in sets):
            return False
        keep = [c for c, (_n, value) in enumerate(sets) if value == one.value]
        why = f"a setting: {name} is {one.value!r} ({one.why})"
    if not keep or len(keep) == len(choices) or any(
            c not in keep and _holds_label(lines, head, stop)
            for c, (head, stop, _text) in enumerate(choices)):
        return False
    if hinted is not None and folds is not None:
        folds.applied[(key, k + 1)] = (line.strip(), why)
    for c, (head, stop, _text) in enumerate(choices):
        if c in keep:
            continue
        written = strip_comment(lines[head]).strip()
        for m in range(head, stop):
            if strip_comment(lines[m]).strip():
                kinds[m] = kind
        lines[head:stop] = [""] * (stop - head)
        notes.append((head + 1, written, f"menu choice never taken: {why}; "
                      "its lines left out"))
    if len(keep) == 1 and answer is not None and assigned is not None:
        head, stop, _text = choices[keep[0]]
        for m in range(head + 1, stop):
            hit = _ANSWER_SET_RE.fullmatch(strip_comment(lines[m]).strip())
            if hit is not None:
                value = settings.literal_text(hit.group(2))
                if value is not settings.UNSETTLED:
                    assigned[hit.group(1)] = value
    if len(keep) == 1:
        head, stop, _text = choices[keep[0]]
        lines[k] = ""
        lines[head] = ""

        def dedent(m: int, cut: int) -> None:
            text = lines[m]
            lines[m] = text[min(cut, len(text) - len(text.lstrip(" \t"))):]

        for m in captions:
            # The menu's question goes with its choices.
            kinds[m] = kind
            lines[m] = ""
        body = [m for m in range(head + 1, stop)
                if strip_comment(lines[m]).strip()]
        if body:
            first = lines[body[0]]
            cut = max(len(first) - len(first.lstrip(" \t")) - indent, 0)
            for m in range(head + 1, stop):
                dedent(m, cut)
        notes.append((k + 1, line.strip(), f"menu read in line: {why}"))
    return True


def _choice_sets(lines: list[str], head: int, stop: int
                 ) -> dict[str, Any]:
    """What a menu choice's own block sets to a literal (`$ x = 1` at
    the block's first depth), by name."""
    out: dict[str, Any] = {}
    depth = None
    for m in range(head + 1, stop):
        content = strip_comment(lines[m])
        body = content.strip()
        if not body:
            continue
        here = len(content) - len(content.lstrip(" \t"))
        depth = here if depth is None else depth
        hit = _ANSWER_SET_RE.fullmatch(body) if here == depth else None
        if hit is not None:
            value = settings.literal_text(hit.group(2))
            if value is not settings.UNSETTLED:
                out[hit.group(1)] = value
    return out


def _same(a: Any, b: Any) -> bool:
    return type(a) is type(b) and a == b


def _hinted_choices(lines: list[str], choices: list[tuple[int, int, str]],
                    tests: list[str | None], k: int, folds: FileFolds
                    ) -> tuple[list[int], str, str] | None:
    """The choices of the menu at index ``k`` the hints file keeps, why
    and the hint's key (docs/plan.md Phase 68 item 13): those not setting
    a version it drops (every name of one of ``folds.dropped`` to its
    value), else, for a menu the branch rule names whose first choice
    has no test, the first; None when neither changes the menu."""
    if folds.dropped:
        keep: list[int] = []
        gone: list[str] = []
        for c, (head, stop, _text) in enumerate(choices):
            sets = _choice_sets(lines, head, stop)
            hit = next((v for v in folds.dropped if all(
                name in sets and _same(sets[name], value)
                for name, value in v.items())), None)
            if hit is None:
                keep.append(c)
            else:
                folds.found.add(folds.dropped.index(hit))
                gone.append(", ".join(f"{n} = {v!r}"
                                      for n, v in hit.items()))
        if gone and keep:
            return keep, ("the hints file drops the version "
                          + "; ".join(dict.fromkeys(gone))), "versions"
    if k + 1 in folds.first and tests and tests[0] is None:
        return [0], ("the hints file's branch rule: its choices show no "
                     "different pictures"), "branchRule"
    return None


def _fold_outcome(lines: list[str], k: int, line: str, indent: int,
                  notes: list[tuple[int, str, str]], kinds: dict[int, str],
                  folds: FileFolds) -> bool:
    """The `if` chain at index ``k`` read as the arm the hints file's
    `outcomes` takes (docs/plan.md Phase 68 item 13): the other arms'
    lines blank (HINTS_KIND), the arm's block read in line. The chain's
    arms go into ``folds.chains``; a chain whose given line is no arm,
    or another arm of which holds a label, is left as written. Whether
    it rewrote the chain."""
    heads, j = _chain_heads(lines, k + 1, k + 1, line, indent)
    arms = [n for n, _h in heads]
    folds.chains[k + 1] = arms
    take = folds.outcomes[k + 1]
    if take not in arms:
        return False
    spans = [(n - 1, heads[a + 1][0] - 1 if a + 1 < len(heads) else j)
             for a, (n, _h) in enumerate(heads)]
    chosen = arms.index(take)
    if any(a != chosen and _holds_label(lines, *spans[a])
           for a in range(len(heads))):
        folds.applied[("outcomes", k + 1)] = (
            line, "not applied: an arm not taken holds a label")
        return False
    why = f"the hints file's outcome: {heads[chosen][1]}"
    for a, (n, h) in enumerate(heads):
        if a == chosen:
            continue
        start, stop = spans[a]
        for m in range(start, stop):
            if strip_comment(lines[m]).strip():
                kinds[m] = HINTS_KIND
        lines[start:stop] = [""] * (stop - start)
        notes.append((n, h, f"if arm never taken: {why}; its lines left "
                            "out"))
    start, stop = spans[chosen]
    lines[start] = ""
    body = [m for m in range(start + 1, stop)
            if strip_comment(lines[m]).strip()]
    if body:
        first = lines[body[0]]
        cut = max(len(first) - len(first.lstrip(" \t")) - indent, 0)
        for m in range(start + 1, stop):
            text = lines[m]
            strip = min(cut, len(text) - len(text.lstrip(" \t")))
            lines[m] = text[strip:]
    notes.append((take, heads[chosen][1], f"if chain read in line: {why}"))
    folds.applied[("outcomes", k + 1)] = (line, why)
    return True


def _fold_test(test: str, settled: dict[str, settings.Setting]
               ) -> tuple[bool | str | None, str | None]:
    """One arm's test read as the story runs it: (its fold, the kind that
    decided it: REPLAY_KIND, SETTING_KIND or None when neither names
    it); a fold of None when one is named but does not decide."""
    kind = None
    got: bool | str | None = test
    if conditions.mentions_replay(test):
        got, kind = conditions.fold_replay(test), REPLAY_KIND
        if got is None and "_in_replay" in (settled or {}):
            # Compared with a label's name (Phase 69 item 7).
            got = test
        elif got is None or isinstance(got, bool):
            return got, kind
    if settled is not None and settings.mentions(got, settled):
        folded = settings.fold(got, settled)
        if folded is None:
            return None, SETTING_KIND
        return folded, SETTING_KIND
    return got, kind


# What decides a test such as `False`.
NO_VALUE = "a test that names no value"


def _setting_words(test: str, settled: dict[str, settings.Setting]) -> str:
    """The settings a test reads, in words for a report."""
    names = sorted(settings.tested_names(test) & set(settled))
    names += [name for name in settings.engine_names(test) if name in settled]
    parts = [f"{name} is {settled[name].value!r} ({settled[name].why})"
             for name in names]
    if "renpy.variant" in test:
        parts.append("renpy.variant is a desktop build's ("
                     + ", ".join(sorted(settings.DESKTOP_VARIANTS)) + ")")
    if not parts:
        return ("a setting: the reader's preferences as a new install has "
                "them" if "preferences." in test else NO_VALUE)
    return "a setting: " + "; ".join(parts)


def _fold_tests(tests: list[str | None],
                settled: dict[str, settings.Setting] | None
                ) -> tuple[list[bool | str], list[str | None],
                           dict[str, settings.Setting] | None] | None:
    """A chain's tests (an `else` None) as the story runs them: each one's
    fold, the kind that decided it (_fold_test) and the settings they were
    read by; None where they name none, or one the fold does not decide.
    Read first with Ren'Py's own state too (docs/plan.md Phase 69 item
    7)."""
    for held in ([] if settled is None else [settings.for_chains(settled)]) \
            + [settled]:
        if not any(t is not None and (conditions.mentions_replay(t) or (
                held is not None and settings.mentions(t, held)))
                for t in tests):
            return None
        read = [(True, None) if test is None else _fold_test(test, held)
                for test in tests]
        if all(got is not None for got, _kind in read):
            return [got for got, _k in read], [kind for _g, kind in read], held
    return None


def _fold_chain(lines: list[str], k: int, line: str, indent: int,
                notes: list[tuple[int, str, str]],
                settled: dict[str, settings.Setting],
                kinds: dict[int, str]) -> bool:
    """_fold_runtime on the chain whose `if` (``line``) is at index
    ``k``; whether it rewrote it."""
    heads, j = _chain_heads(lines, k + 1, k + 1, line, indent)
    words = [statement_word(h) for _n, h in heads]
    tests = [None if w == "else" else h[len(w):].rstrip()[:-1].strip()
             for w, (_n, h) in zip(words, heads)]
    got = _fold_tests(tests, settled)
    if got is None:
        return False
    folded, by, settled = got
    # Each arm's lines: from its head to the next head (index, stop).
    spans = [(n - 1, heads[a + 1][0] - 1 if a + 1 < len(heads) else j)
             for a, (n, _h) in enumerate(heads)]
    kept: list[int] = []
    for a, got in enumerate(folded):
        if got is False:
            continue
        kept.append(a)
        if got is True:
            break
    # Why an arm is left out: its own test's kind when that ruled it out,
    # else the kind of the arm always taken before it.
    deciding = next((by[a] for a in kept if folded[a] is True and by[a]),
                    None)
    reasons = {REPLAY_KIND: REPLAY_FALSE}

    def why(a: int) -> tuple[str, str]:
        kind = by[a] if folded[a] is False and by[a] else (
            deciding or next(b for b in by if b))
        if kind == SETTING_KIND:
            # The test that ruled it out, else the one always taken
            # before it, else the first a setting decides part of.
            test = tests[a] if folded[a] is False and by[a] else next(
                (tests[b] for b in kept if folded[b] is True and by[b]),
                next((t for t, b in zip(tests, by) if b == SETTING_KIND),
                     None))
            return kind, _setting_words(test or "", settled)
        return kind, reasons[REPLAY_KIND]

    lead = lines[k][:indent]
    if any(a not in kept and _holds_label(lines, *spans[a])
           for a in range(len(heads))):
        # An arm never taken that holds a label the story may jump to
        # (a quick-time menu's scene written under the chain's `else`):
        # the chain is read as written, its labels' lines not left out
        # (_labels_aside).
        return False
    for a, (n, h) in enumerate(heads):
        if a not in kept:
            kind, words_ = why(a)
            if kept:
                notes.append((n, h, f"if arm never taken: {words_}; "
                                    "its lines left out"))
            start, stop = spans[a]
            for m in range(start, stop):
                if strip_comment(lines[m]).strip():
                    kinds[m] = kind
            lines[start:stop] = [""] * (stop - start)
    kind_words = [why(a)[1] for a in range(len(heads))
                  if by[a]] or [REPLAY_FALSE]
    if not kept:
        notes.append((k + 1, line, f"if chain passed over: {kind_words[0]}, "
                                   "so no arm is taken; its lines left out"))
    elif folded[kept[0]] is True:
        start, stop = spans[kept[0]]
        lines[start] = ""
        body = [m for m in range(start + 1, stop)
                if strip_comment(lines[m]).strip()]
        if body:
            first = lines[body[0]]
            cut = max(len(first) - len(first.lstrip(" \t")) - indent, 0)
            for m in range(start + 1, stop):
                text = lines[m]
                strip = min(cut, len(text) - len(text.lstrip(" \t")))
                lines[m] = text[strip:]
        n, h = heads[kept[0]]
        words_ = why(kept[0])[1] if by[kept[0]] else kind_words[0]
        notes.append((n, h, f"if chain read in line: {words_}, so "
                            "this arm is always taken"))
    else:
        for place, a in enumerate(kept):
            got = folded[a]
            start, _stop = spans[a]
            lines[start] = lead + ("else:" if got is True else
                                   ("if " if place == 0 else "elif ")
                                   + f"{got}:")
        n, h = heads[kept[0]]
        if any(b == SETTING_KIND for b in by):
            notes.append((n, h, (
                "if chain read without its constant tests: "
                if kind_words[0] == NO_VALUE else
                "if chain read without its settings: ") + kind_words[0]))
        else:
            notes.append((n, h, f"if chain read without _in_replay: "
                                f"{REPLAY_FALSE}"))
    return True


def _join_from_clauses(lines: list[str]) -> None:
    """Join each `from NAME` line onto the `call` before it, in place. A
    `call x()` with its `from` clause alone on the next line is one
    statement, as the game's compiled script has it (Ren'Py itself
    refuses the indentation; docs/plan.md Phase 60 item 9m)."""
    prev = None
    for k, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if (prev is not None and _FROM_CLAUSE_RE.fullmatch(stripped)
                and lines[prev].strip().startswith("call ")
                and " from " not in lines[prev]):
            lines[prev] = lines[prev].rstrip() + " " + stripped
            lines[k] = ""
            continue
        prev = k


# A screen action naming a label (docs/plan.md Phase 68 item 12): a
# gallery's `Replay("x")` (and Python's `renpy.call_replay("x")`), and
# `Jump`, `Call` and `Start`; a screen another opens or includes.
_REPLAY_ACTION_RE = re.compile(
    r"""(?:\bReplay|\brenpy\.call_replay)\s*\(\s*["']([A-Za-z_][\w.]*)["']""")
_NAMING_ACTION_RE = re.compile(
    r"""\b(?:Jump|Call|Start)\s*\(\s*(?:label\s*=\s*)?"""
    r"""["']([A-Za-z_][\w.]*)["']""")
_START_ACTION_RE = re.compile(
    r"""\bStart\s*\(\s*(?:label\s*=\s*)?["']([A-Za-z_][\w.]*)["']""")
_OPENS_SCREEN_RE = re.compile(
    r"""\b(?:Show|ShowMenu|ToggleScreen|ShowTransient)\s*\(\s*["']"""
    r"""([A-Za-z_]\w*)["']|^use\s+([A-Za-z_]\w*)""")
_STORY_SCREEN_RE = re.compile(
    r"""^(?:call|show)\s+screen\s+([A-Za-z_]\w*)|"""
    r"""renpy\.(?:call|show)_screen\s*\(\s*["']([A-Za-z_]\w*)["']""")
_PY_FLOW_NAME_RE = re.compile(
    r"""renpy\.(?:jump|call)\s*\(\s*["']([A-Za-z_][\w.]*)["']""")
_QUOTED_NAME_RE = re.compile(r"""["']([A-Za-z_]\w*)["']""")
# One entry of a `config.label_overrides` mapping: the label played.
_OVERRIDE_PAIR_RE = re.compile(
    r"""["'][A-Za-z_][\w.]*["']\s*:\s*["']([A-Za-z_][\w.]*)["']""")
# `config.label_overrides` written at init (label_overrides): the whole
# mapping (`= {...}`, `define` too), one entry (`["a"] = "b"`), an
# `update({...})` or a `del` of one entry.
_OVERRIDES_SET_RE = re.compile(
    r"(?:define\s+(?:[+-]?\d+\s+)?)?config\.label_overrides\s*"
    r"(?:\[(.+)\])?\s*=(?!=)\s*(.*)", re.S)
_OVERRIDES_UPDATE_RE = re.compile(
    r"config\.label_overrides\.update\s*\((.*)\)\s*", re.S)
_OVERRIDES_DEL_RE = re.compile(r"del\s+config\.label_overrides\[(.+)\]\s*",
                               re.S)
_INIT_PRIORITY_RE = re.compile(r"init\s+([+-]?\d+)")
_DEFINE_PRIORITY_RE = re.compile(r"define\s+([+-]?\d+)\s")
# A label name an override may map (the global name, `a.b` too).
_OVERRIDE_NAME = r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?"
# The places Ren'Py looks a label up by its name, where an override
# plays another (with_label_overrides): a `jump` or `call` of label flow,
# and the Python and screen actions naming one.
_OVERRIDE_FLOW_RE = re.compile(
    r"^([ \t]*)((?:jump|call)[ \t]+)(" + _OVERRIDE_NAME
    + r")(?![\w.])", re.M)
_OVERRIDE_ACTION_RE = re.compile(
    r"""(\b(?:Jump|Call|Start|Replay|renpy\.(?:jump|call|call_replay|"""
    r"""call_in_new_context|jump_out_of_context))\s*\(\s*"""
    r"""(?:label\s*=\s*)?)(["'])("""
    + _OVERRIDE_NAME + r")\2")


@dataclass
class LabelOverride:
    """One `config.label_overrides` entry the scripts set at init
    (label_overrides): a jump or call of ``label`` plays ``plays``
    instead; ``source`` where the entry is written, ``sites`` the
    jumps, calls and actions it redirects (with_label_overrides)."""

    label: str
    plays: str
    source: str
    sites: int = 0


def _bracket_depth(text: str) -> int:
    """How many brackets ``text`` leaves open, strings and comments
    aside."""
    depth = 0
    quote = ""
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            while i < len(text) and text[i] != "\n":
                i += 1
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        i += 1
    return depth


def _override_statements(rel: str, text: str
                         ) -> list[tuple[int, str, str]]:
    """The `config.label_overrides` statements a script runs at init:
    ``(priority, source, statement)``, a statement over several lines
    joined; those of an `init python` block's top level (or `python
    early`, or a `python:` block of an `init:` block) and `define`
    lines. One inside a function, a class or an `if` is not read: it
    runs only when the game calls it."""
    raw = script_lines(text)
    out: list[tuple[int, str, str]] = []
    init_indent: int | None = None
    n = 0
    while n < len(raw):
        content = strip_comment(raw[n])
        stripped = content.strip()
        indent = len(content) - len(content.lstrip(" \t"))
        n += 1
        if not stripped:
            continue
        if init_indent is not None and indent <= init_indent:
            init_indent = None
        if _INIT_BLOCK_RE.fullmatch(stripped):
            init_indent = indent
            continue
        if stripped.startswith("define ") \
                and "config.label_overrides" in stripped:
            m = _DEFINE_PRIORITY_RE.match(stripped)
            source = f"{rel}:{n}"
            stmt, n = _joined_statement(raw, n - 1)
            out.append((int(m.group(1)) if m else 0, source, stmt))
            continue
        if not (_STORE_PY_RE.fullmatch(stripped)
                or (init_indent is not None
                    and _PYTHON_BLOCK_RE.fullmatch(stripped))):
            continue
        m = _INIT_PRIORITY_RE.match(stripped)
        priority = int(m.group(1)) if m else (
            -999 if "early" in stripped else 0)
        block, end = _gather_block(raw, n, indent)
        base = block[0][2] if block else 0
        k = 0
        while k < len(block):
            lineno, line, depth = block[k]
            k += 1
            if depth != base or "config.label_overrides" not in line:
                continue
            stmt, after = _joined_statement(raw, lineno - 1)
            out.append((priority, f"{rel}:{lineno}", stmt))
            while k < len(block) and block[k][0] <= after:
                k += 1
        n = end
    return out


def _joined_statement(raw: list[str], at: int) -> tuple[str, int]:
    """The statement starting at index ``at`` of ``raw``, its lines joined
    while a bracket stays open, and the line number of its last line."""
    parts = [strip_comment(raw[at]).strip()]
    k = at
    while _bracket_depth("\n".join(parts)) > 0 and k + 1 < len(raw):
        k += 1
        parts.append(strip_comment(raw[k]).strip())
    return " ".join(parts), k + 1


def label_overrides(texts: list[tuple[str, str]]
                    ) -> dict[str, LabelOverride]:
    """The `config.label_overrides` mapping the scripts leave once init
    has run (docs/plan.md Phase 68 item 16c): label -> LabelOverride. Its
    statements run by init priority, then in file order; a value that is
    not a literal string is left out."""
    found: list[tuple[int, int, str, str]] = []
    for f, (rel, text) in enumerate(texts):
        if "label_overrides" not in text:
            continue
        found += [(priority, f, source, stmt) for priority, source, stmt
                  in _override_statements(rel, text)]
    found.sort(key=lambda e: (e[0], e[1]))
    out: dict[str, LabelOverride] = {}

    def literal(text: str) -> Any:
        try:
            return ast.literal_eval(text.strip())
        except (ValueError, SyntaxError, TypeError, MemoryError,
                RecursionError):
            return None

    def put(mapping: Any, source: str) -> None:
        if not isinstance(mapping, dict):
            return
        for key, value in mapping.items():
            if isinstance(key, str) and isinstance(value, str) \
                    and re.fullmatch(_OVERRIDE_NAME, key) \
                    and re.fullmatch(_OVERRIDE_NAME, value):
                out[key] = LabelOverride(key, value, source)

    for _priority, _f, source, stmt in found:
        m = _OVERRIDES_DEL_RE.fullmatch(stmt)
        if m is not None:
            out.pop(literal(m.group(1)), None)
            continue
        m = _OVERRIDES_UPDATE_RE.fullmatch(stmt)
        if m is not None:
            put(literal(m.group(1)), source)
            continue
        m = _OVERRIDES_SET_RE.fullmatch(stmt)
        if m is None:
            continue
        if m.group(1) is not None:
            put({literal(m.group(1)): literal(m.group(2))}, source)
        else:
            out.clear()
            put(literal(m.group(2)), source)
    return out


def with_label_overrides(texts: list[tuple[str, str]],
                         overrides: dict[str, LabelOverride]
                         ) -> list[tuple[str, str]]:
    """The scripts with each jump, call and action naming a label
    ``overrides`` maps naming the label it plays (docs/plan.md Phase 68
    item 16c): Ren'Py looks the name up once, so `jump a` with `"a":
    "b"` plays `b`, and `jump b` with `"b": "a"` too plays `a`, not
    another override of `a`. A `label` line, falling into a label and a
    computed name are not looked up so (no line moves). Each override's
    ``sites`` counts what it redirected."""
    if not overrides:
        return texts

    def flow(m: re.Match[str]) -> str:
        found = overrides.get(m.group(3))
        if found is None:
            return m.group(0)
        found.sites += 1
        return f"{m.group(1)}{m.group(2)}{found.plays}"

    def action(m: re.Match[str]) -> str:
        found = overrides.get(m.group(3))
        if found is None:
            return m.group(0)
        found.sites += 1
        return f"{m.group(1)}{m.group(2)}{found.plays}{m.group(2)}"

    return [(rel, _OVERRIDE_ACTION_RE.sub(action, _OVERRIDE_FLOW_RE.sub(
        flow, renpy_newlines(text)))) for rel, text in texts]


# The share of a label's say lines that more original labels must hold for
# it to be a gallery's copy (gallery_labels).
COPY_SHARE = 0.8
# A copy holds at least this many distinct say lines that say something.
COPY_LEAST = 3
_BARE_SAYS = frozenset({'""', "''", '"..."', "'...'"})


@dataclass
class Gallery:
    """What gallery_facts finds (docs/plan.md Phase 68 items 12 and
    16c): ``fixed`` the labels only a gallery's replay names, ``needs``
    each other copy -> the more original labels holding its lines, of
    which one must be reached for it to be a copy, and ``flow_by`` and
    ``on_shown`` for the labels only copies lead to (copies)."""

    fixed: frozenset[str] = frozenset()
    needs: dict[str, frozenset[str]] = field(default_factory=dict)
    flow_by: dict[str, frozenset[str | None]] = field(default_factory=dict)
    on_shown: frozenset[str] = frozenset()

    def copies(self, reached: Any = None) -> frozenset[str]:
        """The gallery's copies: every label found, or with ``reached``
        (the labels the walk read) only the copies one of whose originals
        it read, the replays' and the labels only such copies lead to (a
        replayed scene's own menu, `jump scene_menu`). A label named only
        by a screen or a string whose original the story never reaches
        is a scene of its own, not a copy (item 16c)."""
        out = set(self.fixed)
        out.update(name for name, originals in self.needs.items()
                   if reached is None or originals & reached)
        grown = bool(out)
        while grown:
            grown = False
            for name, by in self.flow_by.items():
                if name not in out and name not in self.on_shown \
                        and by - {name} and all(
                            b is not None and (b in out or b == name)
                            for b in by):
                    out.add(name)
                    grown = True
        return frozenset(out)


def gallery_labels(lines_of: list[tuple[str, list[str]]]) -> frozenset[str]:
    """Every label gallery_facts finds a gallery's copy, before the walk
    says which originals it reaches."""
    return gallery_facts(lines_of).copies()


def gallery_facts(lines_of: list[tuple[str, list[str]]]) -> Gallery:
    """The labels only a gallery replays, copies of the story's scenes
    (docs/plan.md Phase 68 item 12; coverage `gallery copy`): a label
    that no `jump` or `call` of label flow names, that no label of the
    story falls into and that is not `start`, which a gallery's
    `Replay("x")` (or `renpy.call_replay`) alone names, or which a
    screen's `Jump`, `Call` or `Start` names (not one the story shows,
    nor one such a screen includes or opens), or nothing names but a
    string (a gallery's list of scenes it calls, `Call(ev.label)`), and
    whose say lines, for
    COPY_SHARE of them or more (and COPY_LEAST distinct ones saying
    something), more original labels hold too, labels label flow names
    for one nothing names; and a label only such labels' flow names or
    falls into. A label
    is more original than another when the story names it more directly
    (label flow; a screen the story shows, or one such a screen includes
    or opens; another screen; only a replay), then when it holds more
    say lines, then when it is written first. Global label names; lines
    compared as written, stripped."""
    flow_named: set[str] = {"start"}
    replayed: set[str] = set()
    # Screen -> the labels its actions name, and the screens it includes
    # or opens; the screens label flow shows.
    names_of: dict[str, set[str]] = {}
    opens: dict[str, set[str]] = {}
    shown: set[str] = set()
    says: dict[str, list[str]] = {}
    order: dict[str, int] = {}
    # A label the one above it falls into: label flow when that one is.
    fall_in: dict[str, str] = {}
    # Names written as strings (a gallery's list of its scenes).
    quoted: set[str] = set()
    # Label -> the labels whose flow names it (None: the game's Python
    # outside label flow, or no label); Python's `renpy.jump("x")` by
    # name, anywhere and in label flow.
    flow_by: dict[str, set[str | None]] = {"start": {None}}
    py_any: dict[str, int] = {}
    py_flow: dict[str, int] = {}
    for _rel, lines in lines_of:
        scope: str | None = None
        outside: int | None = None
        screen: str | None = None
        last_word = ""
        body: int | None = None
        prev_word, prev_indent = "", 0
        overrides = any("label_overrides" in raw for raw in lines)
        for raw in lines:
            content = strip_comment(raw)
            head = content.strip()
            if not head:
                continue
            if "'" in head or '"' in head:
                quoted.update(_QUOTED_NAME_RE.findall(head))
            # The game's own Python jumping by name, and a label another
            # replaces (`config.label_overrides`), are the story's.
            for m in _PY_FLOW_NAME_RE.finditer(head):
                name = m.group(1).split(".")[0]
                flow_named.add(name)
                py_any[name] = py_any.get(name, 0) + 1
            if overrides:
                for m in _OVERRIDE_PAIR_RE.finditer(head):
                    flow_named.add(m.group(1).split(".")[0])
                    flow_by.setdefault(m.group(1).split(".")[0],
                                       set()).add(None)
            indent = len(content) - len(content.lstrip(" \t"))
            if outside is not None and indent <= outside:
                outside = None
                screen = None
            word = statement_word(head)
            if indent == 0:
                m = _LABEL_FULL_RE.match(head)
                if m:
                    name = full_label(m.group(1), scope).split(".")[0]
                    if scope is not None and "." not in m.group(1) \
                            and last_word not in ("jump", "return"):
                        fall_in[name] = scope
                    scope = name
                    order.setdefault(name, len(order))
                    last_word = ""
                    body = None
                    continue
                scope = None
            for m in _REPLAY_ACTION_RE.finditer(head):
                replayed.add(m.group(1).split(".")[0])
            if outside is not None:
                if screen is not None:
                    names_of[screen].update(
                        m.group(1).split(".")[0]
                        for m in _NAMING_ACTION_RE.finditer(head))
                    opens[screen].update(
                        a or b for a, b in _OPENS_SCREEN_RE.findall(head))
                continue
            if head.endswith(":") and word in _NOT_FLOW_WORDS:
                outside = indent
                m = _SCREEN_HEAD_RE.match(_INIT_SCREEN_RE.sub(r"\1", head))
                if m is not None:
                    screen = m.group(1)
                    names_of.setdefault(screen, set())
                    opens.setdefault(screen, set())
                continue
            m = _LABEL_FULL_RE.match(head) if scope is not None else None
            if m is not None and "." not in m.group(1):
                # A label written inside a label's block (a menu choice's
                # scene a replay starts at): the story falls into it
                # unless a `jump` or `return` just above ends the block.
                name = m.group(1)
                order.setdefault(name, len(order))
                if not (prev_word in ("jump", "return")
                        and prev_indent == indent):
                    fall_in[name] = scope
            prev_word, prev_indent = word, indent
            m = _FLOW_SITE_RE.fullmatch(head)
            if m and m.group(2) not in ("expression", "screen"):
                name = full_label(m.group(2), scope).split(".")[0]
                flow_named.add(name)
                flow_by.setdefault(name, set()).add(scope)
            for m in _PY_FLOW_NAME_RE.finditer(head):
                name = m.group(1).split(".")[0]
                py_flow[name] = py_flow.get(name, 0) + 1
                flow_by.setdefault(name, set()).add(scope)
            for m in _NAMING_ACTION_RE.finditer(head):
                # An action written in label flow (`call screen x(Jump
                # ("y"))`) is the story's own.
                flow_named.add(m.group(1).split(".")[0])
                flow_by.setdefault(m.group(1).split(".")[0],
                                   set()).add(scope)
            shown.update(a or b for a, b in _STORY_SCREEN_RE.findall(head))
            # Only a `jump` or `return` of the label's own block ends it: one
            # in an `if` arm (`if replaying: return`) lets it fall on.
            body = indent if body is None else body
            last_word = ("return" if "renpy.end_replay(" in head else word) \
                if indent <= body else ""
            if scope is not None and _says(head):
                says.setdefault(scope, []).append(" ".join(head.split()))
    seen: set[str] = set()
    todo = [name for name in shown if name in names_of]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        todo += [o for o in opens.get(name, ()) if o in names_of]
    on_shown = {label for name in seen for label in names_of[name]}
    on_screen = {label for names in names_of.values() for label in names}
    # A fall-in is label flow but from a label only a gallery's replay
    # names (one replayed scene running into the next).
    replay_only = replayed - on_screen - flow_named
    flow_named |= {name for name, above in fall_in.items()
                   if above not in replay_only}
    for name, above in fall_in.items():
        flow_by.setdefault(name, set()).add(above)
    for name, count in py_any.items():
        if count > py_flow.get(name, 0):
            flow_by.setdefault(name, set()).add(None)
    # A label nothing names but a string (a gallery's `Call(ev.label)`
    # from a list of its scenes) is a copy only of labels label flow
    # names.
    # A label only its own flow names (a replayed scene's loop) is named
    # by nothing else.
    named = flow_named - {name for name, by in flow_by.items()
                          if by == {name}}
    orphans = (set(says) & quoted) - named - on_screen - replayed
    candidates = (on_screen | replayed | orphans) - named
    if not candidates:
        return Gallery()

    def rank(name: str) -> tuple[int, int, int]:
        direct = (3 if name in flow_named else 2 if name in on_shown
                  else 1 if name in on_screen else 0)
        return direct, len(says.get(name, [])), -order.get(name, 0)

    holders: dict[str, set[str]] = {}
    for name, lines in says.items():
        for line in lines:
            holders.setdefault(line, set()).add(name)
    out: set[str] = set()
    needs: dict[str, frozenset[str]] = {}
    for name in candidates:
        if name in on_shown:
            # A choice of a screen the story shows is story, however
            # much it shares with its sibling choices.
            continue
        lines = says.get(name, [])
        if name in replayed and name not in on_screen or not lines:
            # Only a replay reaches it (or it says nothing).
            if name in replayed:
                out.add(name)
            continue
        mine = rank(name)
        least = (3, 0, 0) if name in orphans else mine
        copied = sum(1 for line in lines
                     if any(rank(other) > mine and rank(other) >= least
                            for other in holders[line] - {name}))
        if copied >= COPY_SHARE * len(lines) \
                and len(set(lines) - _BARE_SAYS) >= COPY_LEAST:
            # A scene's copy, not a helper's lone `""` pause: a copy
            # only while the walk reaches one of the labels it copies
            # (Gallery.copies).
            needs[name] = frozenset(
                other for line in lines for other in holders[line] - {name}
                if rank(other) > mine and rank(other) >= least)
    return Gallery(frozenset(out), needs,
                   {name: frozenset(by) for name, by in flow_by.items()},
                   frozenset(on_shown))


def say_key(source: str, paragraph: int = 0) -> str:
    """The name of one say statement Ren'Py makes of a line: its source
    ("game/<rel>:LINE"), with `#k` added for paragraph k > 0 of a
    triple-quoted (monologue) string, whose paragraphs share the line
    (Event.paragraph). Item records' text parts and translation groups
    are matched by it."""
    return f"{source}#{paragraph}" if paragraph else source


def statement_word(line: str) -> str:
    """The keyword a stripped statement line starts with (`if(x):` is
    `if`), else its first space- or colon-separated part."""
    m = _STATEMENT_WORD_RE.match(line)
    return m.group(0) if m else line.split(" ", 1)[0].split(":", 1)[0]


def script_lines(text: str) -> list[str]:
    """A script's physical lines as Ren'Py numbers them (line ``n`` at
    index ``n - 1``), split at ``\\n``, ``\\r`` and ``\\r\\n`` only."""
    lines = renpy_newlines(text).split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


def strip_comment(line: str) -> str:
    """Remove a ``#`` comment that is not inside a quoted string, double-
    or single-quoted (`color='#fff'` keeps its colour)."""
    quote = ""
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and quote and i + 1 < len(line):
            i += 2
            continue
        if ch == "\"" or (ch == "'" and quote != "\""):
            if not quote:
                quote = ch
            elif quote == ch:
                quote = ""
        elif ch == "#" and not quote:
            return line[:i].rstrip()
        i += 1
    return line.rstrip()


@dataclass
class Report:
    """One ledger note: what was skipped/reported and where."""

    source: str          # "game/script.rpy:12"
    statement: str       # the source line text
    reason: str


@dataclass
class ScreenTimer:
    """A screen's `timer` whose action jumps to one label (docs/plan.md
    Phase 68 item 1): ``target`` that label, ``source`` and
    ``statement`` the `timer` line, and ``unconverted`` each ``(source,
    statement)`` of the screen's `timer` and `text` lines, which the
    converter does not show. A timer jumping to the label a variable
    names (`Jump(timer_jump)`, Phase 68 item 1b) has ``variable`` that
    name and ``target`` empty: the variable's value where the screen is
    shown names the label (kinetic_extract.flow.add_timeouts)."""

    screen: str
    target: str
    source: str
    statement: str
    unconverted: list[tuple[str, str]] = field(default_factory=list)
    variable: str | None = None
    # The `screen` statement (`screen countdown(timer_jump, time):`),
    # whose parameter the variable may be: the `show screen` statement's
    # argument for it names the label (add_timeouts).
    head: str = ""


@dataclass
class FlowStep:
    """A statement that moves the walk (kinetic_extract.flow): ``jump``,
    ``call`` (``target`` the label, None for `expression`, a computed
    target), ``return``, a ``label`` inside a block the walk does not
    convert (a place a jump can land), ``screen`` (`show screen` or `call
    screen`, ``target`` the screen, whose `Jump` and `Call` actions the
    walk follows), or a ``fork``: the blocks of an `if` chain, a `while`
    or a menu the walk does not convert, each block's own steps in
    ``alternatives`` (an empty one goes on after the fork). A menu that
    becomes a decision (docs/plan.md Phase 60 item 4) is a fork with
    ``menu`` its index in ``FileParse.menus`` and ``bodies`` each choice
    block's own events, story and flow alike, in place of
    ``alternatives``."""

    kind: str                 # jump | call | return | label | screen | fork
    source: str               # "game/script.rpy:12"
    statement: str = ""
    target: str | None = None
    alternatives: list[list["FlowStep"]] = field(default_factory=list)
    # A computed jump or call: the label-like string literals written in
    # its own expression (`call expression choice(["a", "b"])`), which
    # kinetic_extract.flow tries first, and the global label it is in
    # (whose assignments to its variables tie labels to it).
    candidates: list[str] = field(default_factory=list)
    scope: str | None = None
    menu: int | None = None
    bodies: list[list["Event"]] = field(default_factory=list)
    # A chain on its label's parameter that every call gives a literal
    # (docs/plan.md Phase 60 item 9k): the ChainCondition whose arm the
    # walk takes at each call (``bodies`` the arms), no decision.
    pick: Any = None
    # A `jump expression good` (or call) in a label every call of which
    # gives its parameter a label's name: that parameter (kinetic_extract.
    # challenges; docs/plan.md Phase 69 item 10).
    handed: str | None = None
    # An `if` chain the walk does not convert: each arm's head as written
    # (`if x:`, `elif y:`, `else:`; an `else` the parser adds goes on
    # after the fork, with no head), and whether its arms hold nothing
    # but `jump` and `pass` lines (kinetic_extract.follow_first reads a
    # storyline's end so; docs/plan.md Phase 61 item 10).
    heads: list[str] = field(default_factory=list)
    bare: bool = False


@dataclass
class Event:
    """A recognized statement in linear flow order.

    A menu that becomes a decision is a ``fork`` event (``flow.menu``,
    ``flow.bodies``); kinetic_extract.flow lays it out for the timeline
    as marker events: ``menu-open`` (name is the menu's index in
    ``FileParse.menus``), ``choice-open`` (name is ``"<menu index>:<choice
    index>"``), and ``menu-close`` (name is the menu index again,
    ``outcome`` how each choice's path ended). What a choice's path reads
    sits between its ``choice-open`` and the next boundary, so the
    timeline can attribute items to route spans by position; the walk
    adds ``choice-text`` (a choice with nothing of its own, its text a
    line when the menu is a decision; before a menu nested in a choice's
    path, that choice's text, a ``route-lead`` when the nested menu is a
    decision) and ``path-end`` (the join's path ended before any story
    event) markers."""

    kind: str            # visual | hide | video | dialogue | stop-movie |
                         # label |
                         # menu-open | choice-open | menu-close | audio |
                         # with (a bare `with`) | interact (a bare
                         # `pause`, or the implicit `with None` of a hide's
                         # clause) | pause (a timed `pause N`, which makes
                         # an item: docs/plan.md Phase 66 item 3) |
                         # wait (a screen Ren'Py waits on that the walk
                         # does not lay out: the timeline keeps the
                         # picture change before it) |
                         # jump | call | return | fork (``flow`` set) |
                         # set (a `$ x = ...` line of label flow, ``name``
                         # the variable, ``text`` the line; only
                         # kinetic_extract.flow's Resets and
                         # kinetic_extract.values read it) | assign (any
                         # other line or block of code that may set a
                         # variable: a `$` line in a block or setting a
                         # dotted name, a `python:` block, ``text`` its
                         # code; only kinetic_extract.values reads it)
    source: str
    text: str = ""       # dialogue text (dialogue events)
    speaker: str | None = None
    asset: str | None = None   # source image/video path relative to game/
    name: str | None = None    # image name (visual) or raw statement text
                               # (the `with` expression of a with event)
    cue: AudioStatement | None = None  # the statement (audio events)
    # The `with` clause's expression on a scene/show (visual events).
    transition: str | None = None
    # The flow statement (jump, call, return and fork events).
    flow: FlowStep | None = None
    # A dialogue event made from a one-choice menu's choice or caption
    # text, which Ren'Py translates in the language's `strings` block
    # (old/new), not in a dialogue block (kinetic_extract.translations).
    from_strings: bool = False
    # A `menu-close` marker's account of the walk (kinetic_extract.flow):
    # each choice's result and how it was proven, the join, or why the
    # menu stays linear.
    outcome: dict[str, Any] | None = None
    # A condition arm's label in parentheses (a `choice-text` marker of a
    # chain, docs/plan.md Phase 60 item 6): the arm's index, whose words
    # each language file gets in its own language.
    arm: int | None = None
    # A line in the converter's words (docs/plan.md Phase 60 item 9o: the
    # line before a menu that follows a decision's join), its key in
    # conditions.Words, which each language file says in its language.
    phrase: str | None = None
    # A say statement's image attributes, `-` ones removing, and its
    # temporary ones after `@` (docs/plan.md Phase 60 item 9m), which the
    # timeline applies to the speaker's picture.
    attributes: tuple[str, ...] = ()
    temporary: tuple[str, ...] = ()
    # The speaker is a name as written (`"Ann" "Hello."`), not a
    # Character's variable.
    speaker_named: bool = False
    # The paragraph of a triple-quoted (monologue) say string the line is,
    # from 0: Ren'Py makes a say statement, with its own translation, of
    # each (docs/plan.md Phase 60 item 9m2; say_key).
    paragraph: int = 0
    # A visual event of a `scene`, which clears the layer, so a name's
    # attributes choose with none kept from a picture shown before it
    # (docs/plan.md Phase 60 item 9n2); False for a `show`.
    scene: bool = False
    # A `scene` that names no image (`scene`, `scene with fade`), which
    # clears the layer to black whatever the game's own `image black` is
    # (docs/plan.md Phase 60 item 9n5); its name is still `black`.
    bare: bool = False
    # The ATL block of a `scene x:` or `show x:`, ``(lineno, text,
    # indent)`` per line (item 9n5 reads a solid colour's `alpha` in it).
    atl: list[tuple[int, str, int]] | None = None
    # An `assign` event of a `python:` block: the line number its code's
    # first line has (the block's code is ``text``, docs/plan.md Phase 60
    # item 9q).
    code_line: int = 0
    # A video event of a `renpy.movie_cutscene` call (docs/plan.md Phase
    # 61 item 14): the call's file, fields and notes; ``asset`` is its
    # file. None for a `movie` statement's video.
    cutscene: Cutscene | None = None
    # A `scene`/`show`'s clauses (docs/plan.md Phase 64 item 9): its `at`
    # list's expressions, the tag `as` names, the tags `behind` names, the
    # layer `onlayer` names and its `zorder` as written; a `hide`'s
    # `onlayer` too.
    at: tuple[str, ...] = ()
    tag: str | None = None
    behind: tuple[str, ...] = ()
    onlayer: str | None = None
    zorder: str | None = None
    # A dialogue event of a `show text "..."` statement: the built-in box
    # its line is drawn in (TEXT_BOX, docs/plan.md Phase 64 item 11); of a
    # line the statement hook made (docs/plan.md Phase 64 item 12), the
    # box it names, its bubble's side (`out`, else None) and whether it
    # starts a new run.
    box: str | None = None
    side: str | None = None
    box_clear: bool = False
    # A `with` event Ren'Py runs at the next interaction, not at once: a
    # `$ renpy.transition(x)` (docs/plan.md Phase 65 item 12).
    deferred: bool = False
    # A `pause` event, a `pause N` or a `renpy.pause(N)` call
    # (docs/plan.md Phase 66 item 3): its delay as written, whose seconds
    # the timeline reads (a bare pause, None, is an `interact` event); and
    # whether the call is `hard=True`.
    delay: str | None = None
    hard: bool = False
    # The choice line of a one-choice menu read as narration (its block
    # read on as label flow): the menu, which a countdown shown before it
    # makes a decision of its choice and its time-out (OneChoice;
    # kinetic_extract.flow.add_timeouts, docs/plan.md Phase 68 item 1b).
    one_choice: "OneChoice | None" = None


@dataclass
class OneChoice:
    """A one-choice menu the parser reads as narration lines, its caption
    and its choice text, the choice's block read on as label flow
    (_one_choice): the menu's ``source``, ``statement`` and
    ``decision_id`` as a menu's would be, its choice's ``text``, the
    ``caption`` and the line its narration line came from (None for
    none), and ``last``, the last line of the menu's block. A countdown
    whose time-out runs over it makes it a menu again (docs/plan.md Phase
    68 item 1b; kinetic_extract.flow.add_timeouts)."""

    source: str
    statement: str
    decision_id: str
    text: str
    last: int
    caption: str | None = None
    caption_line: int | None = None
    # The choice's arguments as written (`(label='x')`), None for none
    # (Phase 68 item 1c).
    arguments: str | None = None


@dataclass
class MenuRecord:
    """One ``menu:`` block parsed structurally, for branch detection.

    The parser fills the decision shape (id, prompt, choice labels and
    their lines) and rejects menus that fail the syntactic rules by
    setting ``skip_reason``; the walk and the timeline reject what they
    can only see after the walk (a choice's path rejoining content read
    elsewhere, every choice empty, no item before the menu); the CLI
    withdraws a candidate whose items the asset pass dropped. A record
    with ``skip_reason is None`` after the CLI pass became a manifest
    decision."""

    source: str            # "game/script.rpy:38"
    statement: str         # the `menu:` line text
    decision_id: str       # "menu-<label slug>-<line>", unique-checked
    prompt: str
    prompt_defaulted: bool  # no caption in the source; prompt synthesized
    choices: list[str] = field(default_factory=list)
    # A menu's choices as written, ``choices`` holding each one cut at
    # LABEL_MAX for its route's label (text_tags.cut): a long one's
    # translation is looked up by it (docs/plan.md Phase 60 item 9o3h),
    # and a line laid out of the choice is it whole (``line_of``, 9o3i).
    # Empty for an `if` chain; ``whole_choice`` reads it.
    whole_choices: list[str] = field(default_factory=list)
    # Each choice's line ("game/script.rpy:39"), whose text a choice with
    # no item of its own becomes.
    choice_sources: list[str] = field(default_factory=list)
    # Per choice, the `$ x = ...`, `+=` and `-=` lines written directly in
    # its block, ``(variable, operator, expression)`` (Phase 60 item 6
    # reads them); the walk treats them as noise.
    assignments: list[list[tuple[str, str, str]]] = field(
        default_factory=list)
    # Per choice, the source of each of those lines.
    assignment_sources: list[list[str]] = field(default_factory=list)
    skip_reason: str | None = None
    # Why the parser keeps the menu linear (a line it does not take, a
    # lone conditional choice): its choices are still walked, their lines
    # kept in a row, and the timeline reports it (docs/plan.md Phase 60
    # item 9o).
    parse_reason: str | None = None
    # Per choice, its test (`"x" if cond:`), None for a plain choice
    # (item 9o); kinetic_extract.conditions words each one, and the
    # route's label is the choice's text with those words.
    choice_tests: list[str | None] = field(default_factory=list)
    # Per choice, its arguments as written (`"x" (label='y'):`), None for
    # none: a menu's own choice screen may jump to a label one names
    # (docs/plan.md Phase 68 item 1c; kinetic_extract.flow.add_timeouts).
    choice_arguments: list[str | None] = field(default_factory=list)
    # Per choice, its condition's phrase (conditions.choice_phrase), None
    # for a plain choice, and its route label in the base language.
    choice_phrases: list[Any] = field(default_factory=list)
    route_labels: list[str] = field(default_factory=list)
    # Whether the caption is a string (translated in `strings`), not a
    # say menuitem (`e "Which?"`, a say statement of its own).
    caption_strings: bool = True
    caption_source: str = ""
    # The caption (or say menuitem) whole, None for a menu with none: the
    # prompt is it cut at PROMPT_MAX, the line laid out for it keeps it
    # whole, as Ren'Py shows it (docs/plan.md Phase 60 item 9o3d).
    caption: str | None = None
    # A say menuitem's speaker as written (None for a caption), whether it
    # is a name in quotes (`"Ann" "Which?"`), and its image attributes
    # and `@` temporary ones: the line laid out for the prompt is that
    # speaker's, as the say statement outside a menu (docs/plan.md Phase
    # 60 item 9o3b).
    caption_speaker: str | None = None
    caption_named: bool = False
    caption_attributes: tuple[str, ...] = ()
    caption_temporary: tuple[str, ...] = ()
    # A say menuitem's translation per language tag, from the game's
    # dialogue blocks as a say statement's (docs/plan.md Phase 60 item
    # 9o3): ``(text, the English it was made from)``.
    prompt_translations: dict[str, tuple[str, str]] = field(
        default_factory=dict)
    # The base-indent lines passed over (`set`, `with`, `$`, `pass`, a
    # caption among the choices), ``(source, text)`` each.
    passed: list[tuple[str, str]] = field(default_factory=list)
    # A menu every choice of which reads nothing and meets the others at
    # the join (a stat choice): a decision whose routes are its choice
    # lines (item 9o; kinetic_extract.flow sets it).
    stat_choice: bool = False
    # The line before the menu when it follows another decision's join
    # with no line between (item 9o): its caption, or the converter's
    # words (``lead_phrase``, conditions.Words) in the base language.
    lead_text: str | None = None
    lead_phrase: str | None = None
    lead_used: bool = False
    # Why that line is there: ``join``, the menu follows a join (item
    # 9o); or the menu (or chain: the converter's words) would otherwise
    # hang off a shared span's last item (``span``, item 9o2), follows a
    # join past a `return` or an `if` that shows nothing (``return``), or
    # would hang off another decision's last route (``region``, item
    # 9o2b).
    lead_kind: str = "join"
    # Whether kinetic_extract.conditions.prepare has worded it (once),
    # in which base language and with which `--condition-names` words.
    worded: bool = False
    words_base: str = "en"
    words_names: dict[str, Any] = field(default_factory=dict)
    # An `if` chain read as a fork (docs/plan.md Phase 60 item 6): its
    # arms are the "choices", ``choices`` their labels once
    # kinetic_extract.conditions.prepare has worded them.
    condition: conditions.ChainCondition | None = None
    # A choice made on a screen (docs/plan.md Phase 61 item 8): a `call
    # screen` of buttons returning literals and the `if` chain on
    # `_return` after it, its routes the arms the values take
    # (kinetic_extract.screen_choices).
    screen: screen_mod.ScreenRecord | None = None
    # The menu whose choice block this one (or this chain, or screen
    # choice) is written in, directly, and that choice's index; None and
    # -1 outside every menu (docs/plan.md Phase 61 item 11).
    parent_menu: MenuRecord | None = field(default=None, compare=False,
                                           repr=False)
    parent_choice: int = -1
    # A 'which path to follow first' menu (docs/plan.md Phase 61 item 10;
    # kinetic_extract.follow_first): the sources of the `if` chains its
    # storylines end in and the join's label, which the CLI makes a pure
    # choice of.
    follow_first: dict[str, Any] | None = None
    # A menu that looks like one but fails a later condition of the shape
    # (docs/plan.md Phase 63 item 4): `condition` (one of follow_first.
    # CONDITIONS) and `at`, where it first failed; the CLI adds the
    # `decision` it became (None when none) for the ledger.
    follow_first_miss: dict[str, Any] | None = None
    # The decision a 'which path to follow first' menu's join opens with
    # (docs/plan.md Phase 64 item 2): that menu's source, for the line the
    # timeline lays out before this menu or chain, which the pure choice
    # closes onto.
    follow_first_join: str | None = None
    # Whether its choices meet where they first can, a later place
    # (kinetic_extract.flow's past_shared; docs/plan.md Phase 69 item 8)
    # having left it no decision; None until a walk had to choose.
    meets_early: bool | None = None
    # The same of a menu a later one goes back to (asked_again; item 8c):
    # whether its choices meet all the same.
    keeps_join: bool | None = None
    # A menu that falls through once used up (docs/plan.md Phase 68 item
    # 16b; kinetic_extract.flow._fall_throughs): ``by``, `set` (a `menu:
    # set x`) or `tests` (each choice's test false once its block ran),
    # and ``at``, the statement after the menu where Ren'Py goes on once
    # no choice is left. None for any other menu.
    falls_through: dict[str, str] | None = None
    # A decision a literal screen hub became (docs/plan.md Phase 68 item
    # 7; kinetic_extract.hubs): ``hub`` the hub's label, ``layout``
    # (rounds, order or tree), ``round`` for a round; None for any other.
    hub: dict[str, Any] | None = None
    # A timed choice's time-out (docs/plan.md Phase 68 item 1b;
    # kinetic_extract.flow.add_timeouts): a countdown screen shown before
    # the menu, still showing when it opens, whose `timer` jumps to a
    # label no choice jumps to. The menu's last choice is the time-out,
    # labelled in the converter's words (TIMEOUT_PHRASE), its block a
    # `jump` to that label. ``choice`` its index, ``screen``, ``shown``
    # (the `show screen` statement), ``timer`` and ``timerStatement``,
    # ``goesTo`` the label, ``variable`` the name its value came from
    # (None for a literal) and ``notConverted`` the screen's `timer` and
    # `text` lines; the CLI adds ``decision`` (None when it stayed
    # linear) and ``walked``.
    timeout: dict[str, Any] | None = None
    # Its `show screen` statements, each ``(FileParse, source, the
    # timer's source)`` (FileParse.timeouts_taken), and its fork's step,
    # whose last block is the time-out's; for a one-choice menu made a
    # menu again, its fork event and the narration lines it replaced
    # (kinetic_extract.flow.settle_timeouts puts them back should the
    # walk keep the menu linear).
    timeout_shows: list[tuple[Any, str, str]] = field(
        default_factory=list, compare=False, repr=False)
    timeout_step: Any = field(default=None, compare=False, repr=False)
    one_choice: Any = field(default=None, compare=False, repr=False)

    def is_timeout(self, k: int) -> bool:
        """Whether choice ``k`` is a timed choice's time-out (item 1b)."""
        return self.timeout is not None and self.timeout["choice"] == k

    def line_of(self, k: int) -> tuple[str, bool]:
        """The line choice ``k`` with no item of its own becomes, and
        whether Ren'Py translates it in a `strings` block: its text whole,
        as Ren'Py shows it, not cut as its route label is (docs/plan.md
        Phase 60 item 9o3i), or a condition arm's label in parentheses
        or a time-out's (generated words)."""
        if self.condition is not None and k < len(self.condition.asides):
            return self.condition.asides[k], False
        if self.is_timeout(k):
            return self.choices[k], False
        return self.whole_choice(k), True

    def whole_choice(self, k: int) -> str:
        """Choice ``k``'s text as written, before its label's cut, as
        `strings` translate it (item 9o3h); the converter's words say it
        cut as the label is (conditions.render)."""
        if k < len(self.whole_choices):
            return self.whole_choices[k]
        return self.choices[k]

    def label_of(self, k: int) -> str:
        """Choice ``k``'s route label: its text, with its condition in
        words for a conditional choice (item 9o)."""
        if k < len(self.route_labels) and self.route_labels[k]:
            return self.route_labels[k]
        return self.choices[k]


@dataclass(frozen=True)
class PyDef:
    """A function or class an `init python` block defines at its top
    level (FileParse.py_defs, docs/plan.md Phase 60 item 9q2)."""

    kind: str        # "def" or "class"
    name: str
    text: str        # its lines, the `def` or `class` line first, dedented
    line: int        # that line's number
    source: str
    decorated: bool = False


@dataclass(frozen=True)
class AutoVoiceSetting:
    """An assignment to `config.auto_voice` (docs/plan.md Phase 63 item
    11): ``value`` the pattern when ``literal`` (None for a literal
    `None`, which turns auto-voice off); a value that is not a literal
    (a function, a computed name) has ``literal`` False."""

    value: str | None
    literal: bool
    source: str
    statement: str


@dataclass
class FileParse:
    """Result of parsing one .rpy file."""

    relname: str
    events: list[Event] = field(default_factory=list)
    # The file's lines as they were parsed (kinetic_extract.value_places
    # reads them again).
    lines: list[str] = field(default_factory=list, repr=False)
    # Structural menu records, indexed by the number carried in this
    # file's menu marker events (docs/plan.md Phase 13).
    menus: list[MenuRecord] = field(default_factory=list)
    # name -> ("file", quoted path) | ("expr", verbatim non-quoted value,
    # e.g. `Movie(play="x.webm")` — kinetic_extract.timeline classifies it)
    # | ("atl", AtlImage), an `image name:` block read as a frame list,
    # | ("atl-other", AtlOther), any other `image name:` block,
    # | ("layered", sprites.LayeredImage), a `layeredimage name:` block.
    image_defs: dict[str, tuple[str, Any]] = field(default_factory=dict)
    characters: dict[str, str] = field(default_factory=dict)   # var -> display
    # var -> (source, statement) of each Character define, the call
    # joined onto one line (kinetic_extract.presentation reads colours).
    character_defs: dict[str, tuple[str, str]] = field(default_factory=dict)
    # var -> its `kind=` name, for a Character with no name argument
    # (parse_project gives it the kind's display name).
    character_kinds: dict[str, str] = field(default_factory=dict)
    # name -> value text of every other `define NAME = value` with a
    # plain name (transition aliases).
    simple_defines: dict[str, str] = field(default_factory=dict)
    # name -> each `transform name(params):` statement (docs/plan.md Phase
    # 64 item 9), which an `at` list places a sprite by.
    transforms: dict[str, sprites.TransformDef] = field(default_factory=dict)
    # The game's screen size, `gui.init(w, h)` or `config.screen_width`
    # and `config.screen_height` with literal values: the pixels a
    # sprite's int positions count in.
    screen_size: dict[str, int] = field(default_factory=dict)
    reports: list[Report] = field(default_factory=list)
    # First string literal assigned to `config.save_directory`,
    # `config.name` (the manifest storyId and title), `config.version`
    # (the manifest version) or `config.voice_filename_format` in this
    # file, by setting name.
    config: dict[str, str] = field(default_factory=dict)
    # The last literal list assigned to `config.search_prefixes` in this
    # file, None when there is none (kinetic_extract.language_pictures).
    search_prefixes: list[str] | None = None
    # The last assignment to `config.auto_voice` in this file, None when
    # there is none (kinetic_extract.auto_voice).
    auto_voice: AutoVoiceSetting | None = None
    # The last assignment to `config.nvl_list_length` in this file
    # (docs/plan.md Phase 64 item 11): ``(lines, source)``, ``lines`` the
    # literal number, or None for `None` or a value the converter cannot
    # read (reported); None when there is none.
    nvl_list_length: tuple[int | None, str] | None = None
    # `define audio.NAME = "file"` names; None when the value is not a
    # string literal (an expression the converter cannot follow).
    audio_defs: dict[str, str | None] = field(default_factory=dict)
    # Channels registered with literal `register_channel` arguments.
    channels: dict[str, AudioChannel] = field(default_factory=dict)
    # Creator-defined statement names (`renpy.register_statement`)
    # known while parsing: this file's own and those parse_project found
    # in the project's other files.
    creator_statements: set[str] = field(default_factory=set)
    # The statement hook (`--statement-hook`, kinetic_extract.
    # statement_hooks), asked what each creator-defined statement shows;
    # None without one. And the statements it turned into events, each
    # ``(source, counts)``, the counts of its lines, pictures and sounds
    # (kinetic_extract.flow drops those in labels the walk does not
    # reach, as it drops their reports).
    statement_hook: Any = field(default=None, repr=False, compare=False)
    hook_converted: list[tuple[str, dict[str, int]]] = field(
        default_factory=list)
    # The project's creator-defined statements read from their
    # definitions (kinetic_extract.statement_reading; docs/plan.md Phase
    # 68 item 15d), asked about each statement the hook does not
    # convert; None for none. The statements it turned into events, each
    # ``(source, name, counts)``, dropped where the walk does not reach
    # as hook_converted is.
    statement_readings: Any = field(default=None, repr=False,
                                    compare=False)
    read_converted: list[tuple[str, str, dict[str, int]]] = field(
        default_factory=list)
    # The label-like string literals written anywhere in the file's code
    # (name_literals), candidates for a computed jump or call.
    literals: set[str] = field(default_factory=set)
    # Every assignment the code makes, ``(variable, scope, expression)``:
    # `$ x = ...`, `x = ...` in a python block, `define`/`default x =
    # ...` and a screen's `SetVariable("x", ...)`; the scope is the global
    # label the line is in, None outside labels (init and python blocks,
    # screens). kinetic_extract.flow follows a computed target's variable
    # through them.
    assignments: list[tuple[str, str | None, str]] = field(
        default_factory=list)
    # Function name -> the text of its body (`def name(...):` in Python).
    functions: dict[str, str] = field(default_factory=dict)
    # The `$` lines calling an object's method (`$ places.append(x)`),
    # which no event holds: hubs._literal_lists reads what changes a list
    # in place (docs/plan.md Phase 68 item 14b).
    method_calls: list[str] = field(default_factory=list)
    # Every place this file sets a dotted name (`$ persistent.name = ...`,
    # `p.name = ...` in Python, a screen's `SetField(persistent, "name",
    # ...)`), under the dotted name, for kinetic_extract.values (docs/plan.md
    # Phase 60 item 9q): the `if` chain reader does not read them.
    attribute_sets: list[conditions.Assignment] = field(
        default_factory=list)
    # The functions and classes an `init python` block (or `python
    # early`) defines at its top level, the store's own, for
    # kinetic_extract.values (docs/plan.md Phase 60 item 9q2).
    py_defs: list[PyDef] = field(default_factory=list)
    # How often each function of py_defs is named anywhere in the
    # project's scripts, its `def` lines aside (parse_project, shared by
    # every file; this file's own count when parsed alone).
    function_refs: dict[str, int] = field(default_factory=dict)
    # Every attribute a line writes, ``(holder, attribute, source)``:
    # `x.name = ...` anywhere in a line, `SetField(x, "name", ...)`,
    # `FieldInputValue`, `FieldValue`, `ToggleField` and `setattr(x,
    # "name", ...)`; and the sources of writes the converter cannot name
    # (a `setattr` of a computed name, `__dict__`, `vars(...)`), item 9q2.
    attr_writes: list[tuple[str, str, str]] = field(default_factory=list)
    dynamic_attrs: list[str] = field(default_factory=list)
    # This file's assignments as an `if` chain's variable is read from
    # (_scan_assignments), and the project's by variable, which the chain
    # reader judges a condition by (parse_project gathers them).
    assignment_scan: list[conditions.Assignment] = field(
        default_factory=list)
    known_variables: dict[str, list[conditions.Assignment]] = field(
        default_factory=dict)
    # The same with the persistent fields the story sets, for the chains
    # (conditions.with_fields).
    chain_variables: dict[str, list[conditions.Assignment]] = field(
        default_factory=dict)
    # Where this file sets variables by their names (_scan_name_sets).
    name_sets: conditions.NameSets = field(
        default_factory=conditions.NameSets)
    # Item 9k: each label's parameters (full name -> conditions.Param,
    # in order) and each `call` or `jump` of a literal label, ``(label,
    # its argument list or None, source)`` (_scan_labels).
    label_params: dict[str, list[conditions.Param]] = field(
        default_factory=dict)
    call_sites: list[tuple[str, str | None, str]] = field(
        default_factory=list)
    # The labels the file's screens start the story at (`Start("x")`),
    # each with its button's source (docs/plan.md Phase 68 item 16d).
    start_actions: list[tuple[str, str]] = field(default_factory=list)
    # Screen name -> its literal `Jump`/`Call` actions as jump and call
    # steps, in order, and the screens it includes with `use`.
    screens: dict[str, tuple[list[FlowStep], list[str]]] = field(
        default_factory=dict)
    # Screen name -> its `screen` line and its block's lines, ``(lineno,
    # text, indent)`` each, which kinetic_extract.hubs reads a hub's
    # buttons from (docs/plan.md Phase 68 item 7).
    screen_blocks: dict[str, tuple[str, list[tuple[int, str, int]]]] = \
        field(default_factory=dict)
    # The label-like string literals written in this file's screens (an
    # action's label, a `Replay` or a function's argument): a label the
    # walk does not reach that a screen names is reported so (the
    # coverage report, docs/plan.md Phase 68 item 5).
    screen_literals: set[str] = field(default_factory=set)
    # Screen name -> its `timer` whose action jumps to one label, and
    # each `hide screen` line, ``(line number, screen)``: a loop only
    # such a timer ends is read once (kinetic_extract.flow; docs/plan.md
    # Phase 68 item 1).
    screen_timers: dict[str, ScreenTimer] = field(default_factory=dict)
    screen_hides: list[tuple[int, str]] = field(default_factory=list)
    # Screen name -> the choice argument its buttons jump to (`Jump(i.
    # kwargs.get("label"))`, or a screen variable set to it that a `Jump`
    # reads): a menu shown on it goes, for a choice whose arguments give
    # it a label (`"x" (label="y"):`), to that label (docs/plan.md Phase
    # 68 item 1c; kinetic_extract.flow.add_timeouts).
    screen_argument_jumps: dict[str, str] = field(default_factory=dict)
    # The screens with an action other than their timers' (a button's or
    # key's, a `Return`): a `call screen` of a screen with a timer and no
    # such action, in it or a screen it `use`s, waits until the timer
    # ends it (item 1c; kinetic_extract.flow.add_timeouts).
    screen_acts: set[str] = field(default_factory=set)
    # Each loop such a timer ends, by the source of the `jump` closing it
    # (kinetic_extract.flow fills it in; the ledger's `timerLoops`).
    timer_loops: dict[str, dict[str, Any]] = field(default_factory=dict)
    # A timer jumping to a variable's label (Phase 68 item 1b): the label
    # its value names at each `show screen` statement, by that
    # statement's source (kinetic_extract.flow.add_timeouts fills it in;
    # every later walk's program reads it).
    timer_targets: dict[str, str] = field(default_factory=dict)
    # Each `call screen` of a countdown that waits for its timer (item
    # 1c), by its source: the label the timer jumps to, which the walk
    # reads as the statement's `jump` (add_timeouts fills it in).
    timer_waits: dict[str, str] = field(default_factory=dict)
    # Each `show screen` statement whose timer's time-out became a
    # menu's route (add_timeouts), by its source: the timer's source,
    # whose `Jump` the walk no longer reads as one of the screen's
    # actions (the menu's route reads it).
    timeouts_taken: dict[str, str] = field(default_factory=dict)
    # Whether add_timeouts has read the project (set on the first file's
    # parse): it runs once per run.
    timeouts_read: bool = False
    # Screen name -> its buttons when each returns a literal, else why it
    # is no choice (screen_choices.read_screen), the project's
    # (parse_project gathers them; this file's own when parsed alone).
    screen_choices: dict[str, screen_mod.Screen | str] = field(
        default_factory=dict)
    # Index of the first report the statement walk made: those before it
    # are settings read on every line, which hold whether or not the walk
    # reaches them (kinetic_extract.flow drops the walk's reports from
    # labels it does not reach).
    story_reports_from: int = 0
    # Every say statement of the file's story code, as the script is
    # written (before _fold_runtime), in line order (say_lines; the
    # coverage report, docs/plan.md Phase 68 item 5).
    say_lines: list[SayLine] = field(default_factory=list)
    # Each `elif` or `else` line -> the `if` line of its chain (say_lines).
    arm_heads: dict[int, int] = field(default_factory=dict)
    # Say key -> the kind (coverage.DROPPED_KINDS) a literal screen hub
    # drops the line by, and the hubs whose screen sits in this file
    # (kinetic_extract.hubs, docs/plan.md Phase 68 item 7).
    hub_drops: dict[str, str] = field(default_factory=dict)
    # The statements (sources) of screens whose roll or minigame result
    # kinetic_extract.chance settled, and whether it has read the file
    # (docs/plan.md Phase 68 item 11).
    chance_screens: set[str] = field(default_factory=set)
    chance_settled: bool = False
    hubs: list[dict[str, Any]] = field(default_factory=list)
    # The labels of this file a hub's layout reads in its copies: the walk
    # counts them as read, not unreached.
    hub_labels: set[str] = field(default_factory=set)
    # Those of them a world played by story day reads (docs/plan.md Phase
    # 68 item 9c): no candidate of a computed jump the walk meets.
    world_labels: set[str] = field(default_factory=set)
    # Say key -> (scene label, scene source, its gate) for a line of a
    # hub the simulation by story day never played (kinetic_extract.
    # simulation, docs/plan.md Phase 68 item 9): unreached, its gate
    # never held.
    hub_unreached: dict[str, tuple[str, str | None, str | None]] = field(
        default_factory=dict)
    # The project's settled settings (kinetic_extract.settings) and the
    # labels only a gallery replays (gallery_labels), shared by every
    # file (parse_project; docs/plan.md Phase 68 item 12).
    settled: dict[str, Any] = field(default_factory=dict)
    # The arms never taken that hold a label: each's lines (from, to), the
    # label it stands in and the global one (_labels_aside).
    asides: list[tuple[int, int, str | None, str | None]] = field(
        default_factory=list)
    gallery_labels: frozenset[str] = frozenset()
    # What gallery_facts found, for coverage to keep only the copies whose
    # originals the walk reaches (docs/plan.md Phase 68 item 16c).
    gallery: Gallery = field(default_factory=Gallery)
    # The labels the game hands its own Python, which jumps to them later
    # (kinetic_extract.handed_labels, docs/plan.md Phase 68 item 16e),
    # the project's, shared by every file (parse_project).
    handed: handed_labels.HandedLabels = field(
        default_factory=handed_labels.HandedLabels)
    # The labels a `config.label_overrides` entry replaces and none plays
    # (docs/plan.md Phase 68 item 16c): no jump or call reaches them.
    replaced_labels: frozenset[str] = frozenset()
    # The copies of labels called again (kinetic_extract.called_again.
    # Copies; docs/plan.md Phase 69 item 9), on the project's first file,
    # None before they are made.
    again: Any = field(default=None, repr=False, compare=False)
    # The labels with a challenge in them, or that call one with
    # (kinetic_extract.challenges.mark; docs/plan.md Phase 69 item 10), on
    # the project's first file.
    challenged: set[str] = field(default_factory=set, repr=False,
                                 compare=False)


@dataclass(frozen=True, slots=True)
class SayLine:
    """One say statement of a script (say_lines): its say_key, its line,
    the label whose body it is in (the whole name, None before the
    file's first label), the lines of the blocks it is in (a menu, an
    `if` arm, a `while`; those around a label inside a block too),
    outermost first, and
    whether _fold_runtime left it out as an arm of a chain on `_in_replay`
    only a gallery's replay takes (``replay_only``) or an arm a settled
    setting rules out (``setting_only``, docs/plan.md Phase 68 item
    12)."""

    key: str
    line: int
    label: str | None
    blocks: tuple[int, ...] = ()
    replay_only: bool = False
    setting_only: bool = False
    # Left out by the hints file (docs/plan.md Phase 68 item 13).
    hinted: bool = False


_TRANSITION_CALL_RE = re.compile(
    r"\$\s*renpy\.(transition|with_statement)\s*\(")


def _transition_call(line: str) -> tuple[str | None, bool, str | None] | None:
    """A `$ renpy.transition(x)` or `$ renpy.with_statement(x)` line: (x,
    whether it waits for the next interaction, why it is left out or
    None); None for any other line. A `layer=` other than the scene's
    (master) is left out, reported."""
    m = _TRANSITION_CALL_RE.match(line)
    if m is None:
        return None
    args = _call_arguments(line, m.end())
    if args is None or line[:m.end()].count("(") != 1:
        return None
    end = line.rfind(")")
    if line[end + 1:].strip():
        return None
    positional = [a for a in args if not _KEYWORD_ARG_RE.fullmatch(a)]
    keyword = {k.group(1): k.group(2).strip() for a in args
               if (k := _KEYWORD_ARG_RE.fullmatch(a))}
    expr = positional[0] if positional else keyword.get("trans")
    layer = keyword.get("layer", "None").strip()
    deferred = m.group(1) == "transition"
    if layer not in ("None", "'master'", '"master"'):
        return None, deferred, (f"renpy.{m.group(1)} for the layer {layer} "
                                "left out: only the scene's layer, master, "
                                "is drawn")
    return expr, deferred, None


_PAUSE_HEAD_RE = re.compile(r"renpy\.pause\s*\(")


def pause_call(code: str) -> tuple[str | None, bool]:
    """A `renpy.pause(...)` call's delay as written and whether it is
    `hard=True` (docs/plan.md Phase 66 item 3): its first positional
    argument or `delay=`; None for no delay (or `None`), a pause that
    waits for the reader. A call with `music=` (or a second positional
    argument), whose time a track's gives, or one that does not close at
    the end of ``code``, has ``code`` itself as its delay, which reads as
    no number: a stop, as a bare pause."""
    code = code.strip()
    m = _PAUSE_HEAD_RE.match(code)
    args = _call_arguments(code, m.end()) if m is not None else None
    if args is None or _call_end(code, m.end()) != len(code):
        return code, False
    positional = [a for a in args if not _KEYWORD_ARG_RE.fullmatch(a)]
    keyword = {k.group(1): k.group(2).strip() for a in args
               if (k := _KEYWORD_ARG_RE.fullmatch(a))}
    hard = keyword.get("hard", "False") == "True"
    if len(positional) > 1 or "music" in keyword:
        return code, hard
    delay = positional[0] if positional else keyword.get("delay")
    if delay is None or delay.strip() == "None":
        return None, hard
    return delay.strip(), hard


_PAUSE_TRANSITION_RE = re.compile(r"Pause\s*\(")


def with_event(source: str, expr: str, deferred: bool = False) -> Event:
    """The event of a `with expr` that runs at once: a `pause` event for a
    literal `Pause(N)` (docs/plan.md Phase 66 item 3), which holds the
    screen for N seconds as `pause N` does, else a `with` event (the
    timeline reads a `define`d `Pause` as a hold too)."""
    expr = expr.strip()
    m = _PAUSE_TRANSITION_RE.match(expr)
    if m is not None and not deferred \
            and _call_end(expr, m.end()) == len(expr):
        args = _call_arguments(expr, m.end()) or []
        positional = [a for a in args if not _KEYWORD_ARG_RE.fullmatch(a)]
        keyword = {k.group(1): k.group(2).strip() for a in args
                   if (k := _KEYWORD_ARG_RE.fullmatch(a))}
        delay = positional[0] if positional else keyword.get("delay")
        if delay is not None and len(positional) <= 1:
            return Event("pause", source, text=f"with {expr}", name=expr,
                         delay=delay.strip())
    return Event("with", source, name=expr, deferred=deferred)


def add_visual(events: list[Event], visual: Event) -> None:
    """Append a scene/show's visual event, and for a `with Pause(N)`
    clause the hold after it (docs/plan.md Phase 66 item 3): the clause
    is `with None`, the statement, `with Pause(N)`, so the picture shows
    at once, with no transition, and the pause holds it."""
    events.append(visual)
    if visual.transition is None:
        return
    hold = with_event(visual.source, visual.transition)
    if hold.kind == "pause":
        visual.transition = None
        events.append(hold)


def _call_end(text: str, start: int) -> int:
    """The index just past the `)` closing the call whose `(` is just
    before ``start``, else -1."""
    depth, quote, i = 0, "", start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                return i + 1
            depth -= 1
        i += 1
    return -1


def _block_pauses(code: str) -> list[tuple[int, str, str | None, bool]]:
    """The `renpy.pause(...)` calls of a `python:` block's ``code`` that
    stand alone at its top level (as a statement, or a value assigned),
    in order, as Phase 65 item 12b reads a transition call there
    (docs/plan.md Phase 66 item 3): (the code's line, from 1; the call as
    written; pause_call's delay and hard). A call inside control flow or
    a `def` is passed over with the rest of the block."""
    if "renpy.pause" not in code:
        return []
    code = textwrap.dedent(code)
    try:
        tree = ast.parse(code)
    except SyntaxError:
        tree = None
    found: list[tuple[int, str, str | None, bool]] = []
    if tree is not None:
        for stmt in tree.body:
            value = stmt.value if isinstance(
                stmt, (ast.Expr, ast.Assign)) else None
            func = value.func if isinstance(value, ast.Call) else None
            if not (isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "renpy" and func.attr == "pause"):
                continue
            segment = ast.get_source_segment(code, value) or ""
            written = " ".join(strip_comment(part).strip()
                               for part in segment.splitlines())
            found.append((stmt.lineno, written, *pause_call(written)))
        return found
    # Code Python 3 cannot parse whole (a Python 2 block): each unindented
    # line that is such a call on its own.
    raw = code.splitlines()
    n = 0
    while n < len(raw):
        line = strip_comment(raw[n]).rstrip()
        written, after = _continued(raw, n, line.strip())
        call = re.sub(r"^[A-Za-z_]\w*\s*=(?!=)\s*", "", written)
        if not line[:1].isspace() and _PAUSE_HEAD_RE.match(call):
            found.append((n + 1, call, *pause_call(call)))
        n = max(after, n + 1)
    return found


_TRANSITION_FUNCTIONS = ("renpy.transition", "renpy.with_statement")
TRANSITION_NESTED = ("{name} inside Python control flow or an expression: "
                     "not read")
TRANSITION_UNREAD = "{name} call not understood: not read"
TRANSITION_SKIPPED = "{name} inside a skipped `{opener}` block: not read"
_PYTHON_EARLY_RE = re.compile(r"python\s+early\b")
_TRANSITION_MENTION_RE = re.compile(
    r"\brenpy\.(transition|with_statement)\s*\(")


def _transition_function(node: ast.AST) -> str | None:
    """`renpy.transition` or `renpy.with_statement` when ``node`` calls
    it, else None."""
    if not isinstance(node, ast.Call):
        return None
    func = node.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) \
            and f"{func.value.id}.{func.attr}" in _TRANSITION_FUNCTIONS:
        return f"{func.value.id}.{func.attr}"
    return None


def _block_transitions(code: str
                       ) -> list[tuple[int, str, tuple[str | None, bool,
                                                        str | None]]]:
    """The `renpy.transition(x)` and `renpy.with_statement(x)` calls of a
    `python:` block's ``code`` (its lines, indented or not), in order:
    (the code's line, from 1; the statement as written; what
    `_transition_call` makes of it, or (None, False, why) for one not
    read). A call is read where it stands alone as a statement of the
    block's top level, as a `$` line's is (docs/plan.md Phase 65 item
    12b); one inside control flow (`if`, `for`, `while`, `try`, `with`, a
    `def`) or an expression is reported, `TRANSITION_NESTED`."""
    if _TRANSITION_MENTION_RE.search(code) is None:
        return []
    code = textwrap.dedent(code)
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return _block_transitions_by_line(code)
    lines = code.splitlines()
    found: list[tuple[int, str, tuple[str | None, bool, str | None]]] = []
    for stmt in tree.body:
        name = _transition_function(stmt.value) \
            if isinstance(stmt, ast.Expr) else None
        nested = [n for n in ast.walk(stmt) if _transition_function(n)]
        if name is not None:
            segment = ast.get_source_segment(code, stmt) or ""
            written = " ".join(strip_comment(part).strip()
                               for part in segment.splitlines())
            got = _transition_call("$ " + written)
            found.append((stmt.lineno, written, got if got is not None
                          else (None, False,
                                TRANSITION_UNREAD.format(name=name))))
            nested = nested[1:]
        for call in nested:
            found.append((call.lineno, lines[call.lineno - 1].strip(), (
                None, False, TRANSITION_NESTED.format(
                    name=_transition_function(call)))))
    return found


def _block_transitions_by_line(code: str
                               ) -> list[tuple[int, str,
                                               tuple[str | None, bool,
                                                     str | None]]]:
    """``_block_transitions`` for code Python 3 cannot parse whole (a
    Python 2 block): each top-level statement that calls one, on its
    own; one on an indented line is inside control flow."""
    found: list[tuple[int, str, tuple[str | None, bool, str | None]]] = []
    raw = code.splitlines()
    n = 0
    while n < len(raw):
        line = strip_comment(raw[n]).rstrip()
        written, after = _continued(raw, n, line.strip())
        m = _TRANSITION_MENTION_RE.search(written)
        if m is not None:
            name = f"renpy.{m.group(1)}"
            got = None if line[:1].isspace() \
                else _transition_call("$ " + written)
            found.append((n + 1, written, got if got is not None else (
                None, False, TRANSITION_NESTED.format(name=name))))
        n = max(after, n + 1)
    return found


def with_clause(rest: str) -> str | None:
    """The expression of the `with` clause ending a scene/show/hide
    statement's ``rest`` (an ATL block's `:` left off), or None. The
    clause is the last `with` outside quoted strings, so `show text
    "with you" with dissolve` gives `dissolve`."""
    masked = _QUOTED_TEXT_RE.sub(lambda q: "\"" + "x" * (len(q.group(0)) - 2)
                                 + "\"", rest)
    found = list(_WITH_CLAUSE_RE.finditer(masked))
    if not found:
        return None
    expr = rest[found[-1].end():].strip()
    if expr.endswith(":"):
        expr = expr[:-1].strip()
    return expr or None


# The clauses that end a scene/show statement's image name, as Ren'Py's
# parser reads them (docs/plan.md Phase 60 item 9n: `behind`, `onlayer`,
# `zorder` and `as` were read as part of the name).
_SHOW_CLAUSES = frozenset({"at", "as", "behind", "onlayer", "zorder",
                           "with"})


def _name_tokens(rest: str) -> str:
    """Image-name tokens of a scene/show statement, up to its first clause
    (`at`, `with`, `as`, `behind`, `onlayer`, `zorder`) or the `:` of an
    ATL block (`show x:` names `x`)."""
    parts: list[str] = []
    for tok in rest.split():
        if tok in _SHOW_CLAUSES or tok == ":":
            break
        if tok.endswith(":"):
            parts.append(tok[:-1])
            break
        parts.append(tok)
    return " ".join(p for p in parts if p)


def _split_image_def(rest: str) -> tuple[str, tuple[str, str] | None]:
    """Split an `image` statement into (name, (kind, value) | None).

    Ren'Py writes definitions three ways the corpus uses:
    `name "file"`, `name = "file"`, and `name = Movie(play="file.webm")`.
    The name is every token up to the first `=` when one precedes the
    first quote — the whole line up to the quote otherwise. Cutting at
    the quote instead registered `image x = Movie(play="m.webm")` under
    the key `x = Movie(play` (docs/extracting.md BUG 2). A quoted value
    is parsed and stored as `("file", path)`; anything else keeps the
    parens and is stored verbatim as `("expr", value)` for the timeline
    to read (it recognizes `Movie(play="…")`). None means the line
    carries no file at all.
    """
    quote_at = rest.find("\"")
    eq_at = rest.find("=")
    if eq_at != -1 and (quote_at == -1 or eq_at < quote_at):
        name = rest[:eq_at]
        value = rest[eq_at + 1:].strip()
        if not value:
            return " ".join(name.split()), None
        if value.startswith("\""):
            parsed = _parse_quoted(value, 0)
            return " ".join(name.split()), ("file", parsed[0]) if parsed \
                else None
        return " ".join(name.split()), ("expr", value)
    if quote_at == -1:
        return _name_tokens(rest), None
    name = rest[:quote_at]
    parsed = _parse_quoted(rest, quote_at)
    return " ".join(name.split()), ("file", parsed[0]) if parsed else None


def show_text(rest: str) -> str | None:
    """The string of a `show text "..."` statement's ``rest`` (the string
    plain or in `_()`), else None: Ren'Py's text image, shown centred
    (docs/plan.md Phase 64 item 11)."""
    m = _SHOW_TEXT_RE.match(rest)
    if m is None:
        return None
    got = string_at(rest, m.end())
    if got is None:
        return None
    text, end = got
    tail = rest[end:].strip()
    if m.group(1):
        if not tail.startswith(")"):
            return None
        tail = tail[1:].strip()
    words = tail.split()
    if words and words[0] not in _SHOW_CLAUSES and not tail.startswith(":"):
        return None
    return text


def _visual_event(source: str, rest: str, default: str | None) -> Event:
    """The visual event of a scene/show statement's ``rest``: its image
    name (``default`` when it names none), or for `expression "file"` (a
    literal string, which Ren'Py reads as a displayable) the string as
    the event's ``asset``; its `with` clause's expression."""
    transition = with_clause(rest)
    clauses = show_clauses(rest)
    if rest.startswith("expression "):
        tail = rest[len("expression "):].lstrip()
        quoted = _parse_quoted(tail, 0)
        after = tail[quoted[1]:].split() if quoted is not None else ["+"]
        if quoted is not None and quoted[0] and (
                not after or after[0] in _SHOW_CLAUSES
                or after[0].startswith(":")):
            return Event("visual", source, name=quoted[0], asset=quoted[0],
                         transition=transition, **clauses)
    return Event("visual", source, name=_name_tokens(rest) or default,
                 transition=transition, **clauses)


def _top_words(text: str) -> list[str]:
    """``text``'s words split at spaces outside brackets and quotes."""
    out: list[str] = []
    cur: list[str] = []
    depth = 0
    quote: str | None = None
    for ch in text:
        if quote is not None:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch.isspace() and depth == 0:
            if cur:
                out.append("".join(cur))
                cur = []
            continue
        cur.append(ch)
    if cur:
        out.append("".join(cur))
    return out


def show_clauses(rest: str) -> dict[str, Any]:
    """The clauses of a scene/show/hide statement's ``rest`` after its
    image name, as Event fields (docs/plan.md Phase 64 item 9): ``at``
    (the `at` list's expressions), ``tag`` (`as`), ``behind`` (its
    tags), ``onlayer`` and ``zorder`` (as written). An ATL block's `:`
    and the `with` clause are left off."""
    words = _top_words(rest)
    if words and words[-1].endswith(":"):
        words[-1] = words[-1][:-1]
        if not words[-1]:
            words.pop()
    out: dict[str, Any] = {}
    clause: str | None = None
    held: list[str] = []

    def close() -> None:
        text = " ".join(held).strip()
        if clause == "at" and text:
            out["at"] = tuple(out.get("at", ())) + tuple(
                sprites.split_top(text))
        elif clause == "behind" and text:
            out["behind"] = tuple(sprites.split_top(text))
        elif clause == "as" and held:
            out["tag"] = held[0]
        elif clause == "onlayer" and held:
            out["onlayer"] = held[0]
        elif clause == "zorder" and text:
            out["zorder"] = text

    for word in words:
        if word in _SHOW_CLAUSES:
            close()
            clause, held = word, []
            if word == "with":
                break
        elif clause is not None:
            held.append(word)
    if clause != "with":
        close()
    return out


@dataclass
class AtlOther:
    """An `image name:` ATL block that is not a frame list (docs/plan.md
    Phase 60 item 9n): the strings it shows, in order (each line or
    comma-joined clause that starts with a quoted string, at any depth),
    of which a `scene`/`show` shows the first that resolves; with none,
    the visual stays as it was."""

    source: str
    refs: list[str]
    # The block's lines, which the timeline reads as a picture with
    # motion (docs/plan.md Phase 65 item 7).
    block: list[tuple[int, str, int]] = field(default_factory=list)


def _atl_refs(block: list[tuple[int, str, int]]) -> list[str]:
    """The quoted strings an ATL block's statements start with."""
    refs: list[str] = []
    for _lineno, text, _depth in block:
        for clause in _call_arguments(text + ")", 0) or [text]:
            parsed = string_at(clause)
            if parsed is not None and parsed[0]:
                refs.append(parsed[0])
    return refs


def picture_with_motion(block: list[tuple[int, str, int]]) -> bool:
    """Whether an `image x:` block shows one picture, a quoted string or
    a `Solid(...)` at its top level and no other, with no `contains`:
    the timeline reads it as that picture with motion (docs/plan.md
    Phase 65 item 7)."""
    if not block:
        return False
    top = block[0][2]
    shown = 0
    for _lineno, text, depth in block:
        for clause in _call_arguments(text + ")", 0) or [text]:
            words = clause.strip()
            if string_at(words) is not None \
                    or re.match(r"Solid\s*\(", words):
                if depth != top:
                    return False
                shown += 1
            elif re.match(r"contains\b", words):
                return False
    return shown == 1


def group_block(block: list[tuple[int, str, int]], relname: str = "",
                source: str = "") -> list[list[tuple[int, str, int]]] | None:
    """The bodies of an `image x:` block made only of `contains:` blocks
    (docs/plan.md Phase 65 item 8), each a frame list (read_atl_image) or
    one picture with motion (picture_with_motion), which Ren'Py draws
    together in a box the size of the screen; None for any other
    block."""
    if not block:
        return None
    top = block[0][2]
    bodies: list[list[tuple[int, str, int]]] = []
    for line in block:
        if line[2] == top:
            if line[1] != "contains:":
                return None
            bodies.append([])
        else:
            bodies[-1].append(line)
    for body in bodies:
        if not body:
            return None
        if read_atl_image(body, relname, source)[0] is None \
                and not picture_with_motion(body):
            return None
    return bodies


def _image_statement(raw_lines: list[str], i: int, line: str, rest: str,
                     indent: int, relname: str, source: str,
                     result: FileParse) -> tuple[int, bool]:
    """Read an `image` statement (``line``, ``rest`` after the keyword,
    ``i`` the index after it) into ``result.image_defs``; the index after
    it, past an ATL block read with it, and whether it opens a block the
    caller skips."""
    head, defined = _split_image_def(rest)
    if defined is None and rest.endswith(":"):
        # `image name:` opens an ATL block: a frame list is an
        # animation (docs/plan.md Phase 60 item 8), other ATL is
        # reported with the statement named, and shows its first
        # picture (item 9n).
        head = _name_tokens(rest[:-1])
        block, i = _gather_block(raw_lines, i, indent)
        image, notes = read_atl_image(block, relname, source)
        if image is None and (picture_with_motion(block)
                              or group_block(block, relname, source)):
            # One picture with motion, or `contains` blocks of them: the
            # timeline reads it where it shows, and reports there what it
            # cannot (docs/plan.md Phase 65 items 7 and 8).
            notes = [n for n in notes
                     if not n.reason.startswith("image without a file")]
        for note in notes:
            note.statement = note.statement or line
        result.reports.extend(notes)
        if image is not None:
            result.image_defs[head] = ("atl", image)
        elif head:
            result.image_defs[head] = ("atl-other",
                                       AtlOther(source, _atl_refs(block),
                                                block))
        return i, False
    if defined is None:
        result.reports.append(Report(source, line, "image without a file"))
    else:
        result.image_defs[head] = defined
    return i, True


def _layeredimage_statement(raw_lines: list[str], i: int, rest: str,
                            indent: int, relname: str, source: str,
                            result: FileParse) -> int:
    """Read a `layeredimage name:` statement (``rest`` after the keyword,
    ``i`` the index after it) into ``result.image_defs``; the index after
    its block."""
    block, end = _gather_block(raw_lines, i, indent)
    name = " ".join(rest.rstrip(":").split())
    if name:
        result.image_defs[name] = ("layered", sprites.read_layeredimage(
            name, block, source, relname))
    return end


def _transform_statement(raw_lines: list[str], i: int, line: str,
                         indent: int, source: str,
                         result: FileParse) -> int:
    """Read a `transform name(params):` statement into
    ``result.transforms``; the index after its block."""
    block, end = _gather_block(raw_lines, i, indent)
    head = sprites.read_transform_head(line)
    if head is not None:
        name, params = head
        result.transforms[name] = sprites.TransformDef(
            name, source, tuple(block), params)
    return end


@dataclass
class AtlFrame:
    """One frame of an ATL frame list: the quoted string (a file when it
    has a dot, as Ren'Py's ``renpy.easy.displayable`` reads it, else an
    image name resolved as `show` resolves one) and how long it shows;
    the expression of its `with`, as written (``transition``, None for
    none), and the `function` statements run as it shows (``functions``:
    each expression, a name or a call binding arguments, and its
    ``file:line``), which kinetic_extract.timeline reads (docs/plan.md
    Phase 61 item 5, Phase 65 item 9)."""

    ref: str
    seconds: float
    source: str
    transition: str | None = None
    functions: list[tuple[str, str]] = field(default_factory=list)

    @property
    def is_file(self) -> bool:
        return "." in self.ref


@dataclass
class AtlImage:
    """An `image name:` ATL block read as a frame list (docs/plan.md
    Phase 60 item 8): an animation, or one frame shown as a still
    (``still``). ``loop_count`` and ``hold`` come from its `repeat`: a
    bare `repeat` loops (1, False), `repeat N` is (N, True), none (1,
    True)."""

    source: str
    frames: list[AtlFrame]
    loop_count: int = 1
    hold: bool = True
    still: bool = False
    # The last frame had no pause after it and took the block's shortest
    # (a block with no `repeat`, which Ren'Py holds on that frame).
    held_time: bool = False
    # A one-frame image's transform properties, ``(source, clause)`` each,
    # which the timeline applies as motion (docs/plan.md Phase 65 item
    # 7).
    props: list[tuple[str, str]] = field(default_factory=list)

    def timing(self, seconds: list[float] | None = None
               ) -> dict[str, Any]:
        """The animation item's timing fields (docs/content-format.md,
        Items): `fps` alone when every frame shows as long, else
        `frameSeconds` with `fps` their average; `loopCount`;
        `holdLastFrame` when it holds. ``seconds``: the frames' times
        (default their own)."""
        if seconds is None:
            seconds = [f.seconds for f in self.frames]
        out: dict[str, Any] = {"fps": len(seconds) / sum(seconds)}
        if len(set(seconds)) == 1:
            out["fps"] = 1 / seconds[0]
        else:
            out["frameSeconds"] = seconds
        out["loopCount"] = self.loop_count
        if self.hold:
            out["holdLastFrame"] = True
        return out


_ATL_NUMBER_RE = re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)")
_ATL_WORD_RE = re.compile(r"([A-Za-z_]\w*)(?:\s+(\S.*))?")
# ATL keywords that are motion or structure, never a frame list's part.
_ATL_OTHER = frozenset({"block", "parallel", "choice", "on", "contains",
                        "time", "event", "linear", "warp", "circles",
                        "clockwise", "counterclockwise", "knot"})
NOT_CONVERTED = "image without a file: ATL statement `{}` ({}) not converted"


def _atl_pause(clause: str) -> float | None:
    """The seconds of an ATL pause clause, else None: `pause N` or a
    bare `N`, the number in any parentheses (`pause (0.5)`,
    `pause(0.5)`, `(0.5)`: docs/plan.md Phase 60 item 9n2)."""
    text = clause.strip()
    if text.startswith("pause") and text[5:6] in ("", " ", "\t", "("):
        text = text[5:].strip()
        if not text:
            return None
    while text.startswith("(") and text.endswith(")"):
        text = text[1:-1].strip()
    return float(text) if _ATL_NUMBER_RE.fullmatch(text) else None


def _is_expression(text: str) -> bool:
    """Whether ``text`` is one Python expression (an ATL `function`'s:
    a name, or a call binding arguments, which the timeline reads)."""
    try:
        ast.parse(text, mode="eval")
    except (SyntaxError, ValueError):
        return False
    return True


def _is_motion(word: str) -> bool:
    """A warper (`linear`, `ease`, `easein_quad`, ...) or a structure
    keyword: ATL a frame list does not hold."""
    return word in _ATL_OTHER or word.startswith("ease")


AtlLine = tuple[int, str, int]
_ATL_REPEAT_RE = re.compile(r"repeat(?:\s+(\d+))?")
# The most lines a `repeat N` inside a frame list's `block:` is written
# out to (docs/plan.md Phase 65 item 9b); a longer one is not read.
_BLOCK_REPEAT_LINES = 2000


def _atl_statements(lines: list[AtlLine]
                    ) -> list[tuple[AtlLine, list[AtlLine]]] | None:
    """An ATL block's statements: each line at its first line's depth
    with the deeper lines after it; None when a line is shallower."""
    out: list[tuple[AtlLine, list[AtlLine]]] = []
    for line in lines:
        if out and line[2] > out[0][0][2]:
            out[-1][1].append(line)
        elif not out or line[2] == out[0][0][2]:
            out.append((line, []))
        else:
            return None
    return out


def _repeats(text: str) -> bool:
    """Whether an ATL line holds a `repeat` clause."""
    return any(clause.strip().split()[:1] == ["repeat"]
               for clause in _call_arguments(text + ")", 0) or [text])


def _block_level(stmts: list[tuple[AtlLine, list[AtlLine]]], top: bool
                 ) -> tuple[list[AtlLine], list[AtlLine] | None,
                            list[AtlLine]] | None:
    """A frame list's statements with each `block:` written out in place
    (docs/plan.md Phase 65 item 9b): ``(once, loop, never)``, the lines
    shown once, then those looping for ever after them (None when the
    block ends; the closing `repeat` its last line) and the statements
    that never run after a loop for ever. A nested block's closing
    `repeat N` writes its lines out N times and a bare `repeat` makes
    them the loop; the top level's `repeat` stays for read_atl_image.
    None for a nested block the converter cannot write out (a `repeat`
    before its end, `repeat 0`, too many lines): its `block:` line then
    stays, which the frame list reading reports."""
    closing = None
    if not top and stmts and _ATL_REPEAT_RE.fullmatch(stmts[-1][0][1]):
        stmts, closing = stmts[:-1], stmts[-1][0]
    once: list[AtlLine] = []
    never: list[AtlLine] = []
    for k, (head, children) in enumerate(stmts):
        if not top and _repeats(head[1]):
            return None
        sub = _atl_statements(children) \
            if head[1] == "block:" and children else None
        got = _block_level(sub, False) if sub else None
        if got is None:
            once += [head, *children]
            continue
        sub_once, sub_loop, sub_never = got
        once += sub_once
        never += sub_never
        if sub_loop is not None:
            never += [h for h, _c in stmts[k + 1:]]
            never += [closing] if closing is not None else []
            return once, sub_loop, never
    if closing is None:
        return once, None, never
    count = _ATL_REPEAT_RE.fullmatch(closing[1]).group(1)
    if count is None:
        return [], [*once, closing], never
    if int(count) == 0 or int(count) * len(once) > _BLOCK_REPEAT_LINES:
        return None
    return once * int(count), None, never


def _frames_unblocked(block: list[AtlLine], relname: str
                      ) -> tuple[list[AtlLine], list[Report]]:
    """An `image x:` block with its `block:` statements written out, for
    the frame list reading (docs/plan.md Phase 65 item 9b), and the
    reports of what that drops; ``block`` itself when it has none. One
    `block:` and nothing else is its body (its `repeat` the list's); a
    nested block runs once, N times or for ever as its `repeat` says. A
    loop for ever ends the list, the statements after it never running,
    reported; the frame list format loops all its frames, so frames shown
    once before such a loop are left out, reported."""
    stmts = _atl_statements(block)
    while stmts and len(stmts) == 1 and stmts[0][0][1] == "block:" \
            and stmts[0][1]:
        block = stmts[0][1]
        stmts = _atl_statements(block)
    if not stmts or not any(h[1] == "block:" for h, _c in stmts):
        return block, []
    got = _block_level(stmts, True)
    if got is None:
        return block, []
    once, loop, never = got
    notes: list[Report] = []
    lead = [line for line in once if _atl_refs([line])]
    if loop is not None and lead:
        notes.append(Report(f"{relname}:{lead[0][0]}", lead[0][1], (
            f"ATL frames before a `block:` that repeats for ever not "
            f"converted: left out ({len(lead)} shown once before the "
            "loop; the animation loops from the block's first frame)")))
        once = []
    for lineno, text, _depth in never:
        if not _ATL_REPEAT_RE.fullmatch(text):
            notes.append(Report(f"{relname}:{lineno}", text, (
                f"ATL `{text}` not converted: it never runs (a `block:` "
                "before it repeats for ever, as in Ren'Py)")))
    depth = block[0][2]
    return [(n, t, depth) for n, t, _d in [*once, *(loop or [])]], notes


def read_atl_image(block: list[tuple[int, str, int]], relname: str,
                   source: str) -> tuple[AtlImage | None, list[Report]]:
    """Read an `image name:` ATL block as a frame list, with its `block:`
    statements written out (_frames_unblocked, docs/plan.md Phase 65 item
    9b): the frame list and the reports of what it drops, or None with
    the report naming the first statement that is not a frame list's."""
    flat, notes = _frames_unblocked(block, relname)
    image, reports = _read_frame_list(flat, relname, source)
    if image is None:
        return image, reports
    return image, notes + reports


def _read_frame_list(block: list[tuple[int, str, int]], relname: str,
                     source: str) -> tuple[AtlImage | None, list[Report]]:
    """Read an `image name:` ATL block (``(lineno, text, indent)`` lines)
    as a frame list, or None with the report naming the first statement
    that is not one (docs/plan.md Phase 60 item 8). Frames are quoted
    strings, either quote, each followed by `pause N` or a bare number,
    in any parentheses (`pause (0.5)`, item 9n2), summed when
    several; a last `repeat` or `repeat N` sets the loops. A frame's
    `with` expression and the `function` statements run as it shows
    are kept on it for the timeline to read (Phase 61 item 5): a
    `function` before the frame's pause is the frame's, one after it
    the next frame's (Ren'Py runs it as that frame shows); one before
    any frame, one between two pauses of a frame and one after the last
    pause are dropped, reported. A frame with no time after it shows for
    none and is left out, except the last frame of a block with no
    `repeat`, which Ren'Py shows from then on: it takes the block's
    shortest pause and is the held frame. One frame is a still, its
    transform properties reported as not applied; over several frames a
    property is not converted."""
    reports: list[Report] = []
    frames: list[AtlFrame] = []
    props: list[tuple[str, str]] = []   # (source, clause)
    repeat: int | None = None
    repeated = False
    # The `function`s after a frame's pause: the next frame's, if one
    # comes before any further pause; (name, at, clause) each.
    waiting: list[tuple[str, str, str]] = []

    def reject(clause: str, at: str) -> tuple[None, list[Report]]:
        """The block stays `image without a file`, reported at its
        `image` statement, the statement that is not converted named."""
        return None, [Report(source, "", NOT_CONVERTED.format(clause, at))]

    def drop_function(at: str, clause: str, why: str) -> None:
        reports.append(Report(at, clause, (
            f"ATL `{clause}` not converted: dropped ({why})")))

    if not block:
        return None, [Report(source, "", "image without a file")]
    top = block[0][2]
    for lineno, text, depth in block:
        at = f"{relname}:{lineno}"
        if depth != top or text.endswith(":"):
            return reject(text, at)
        for clause in _call_arguments(text + ")", 0) or [text]:
            if repeated:
                return reject(clause, at)
            word_m = _ATL_WORD_RE.fullmatch(clause)
            word, value = (word_m.group(1), word_m.group(2) or "") \
                if word_m else ("", "")
            parsed = string_at(clause)
            pause = _atl_pause(clause) if parsed is None else None
            if parsed is not None:
                tail = clause[parsed[1]:].strip()
                frame = AtlFrame(parsed[0], 0.0, at)
                if tail.startswith("with ") and tail[5:].strip():
                    frame.transition = tail[5:].strip()
                elif tail == "with":
                    reports.append(Report(at, clause, (
                        f"ATL frame transition `{tail}` not converted: "
                        "a cut")))
                elif tail:
                    props.append((at, tail))
                frame.functions += [(name, fn_at)
                                    for name, fn_at, _c in waiting]
                waiting = []
                frames.append(frame)
            elif pause is not None:
                if not frames:
                    return reject(clause, at)
                for _name, fn_at, fn_clause in waiting:
                    drop_function(fn_at, fn_clause,
                                  "it runs partway through a frame")
                waiting = []
                frames[-1].seconds += pause
            elif word == "repeat" and (not value or value.isdigit()):
                repeated, repeat = True, int(value) if value else None
                if repeat == 0:
                    return reject(clause, at)
            elif word in ("pass", "animation") and not value:
                continue
            elif word == "function" and value:
                name = value.strip()
                if not frames:
                    drop_function(at, clause, "before any frame")
                elif not _is_expression(name):
                    drop_function(at, clause, "not a Python expression")
                elif frames[-1].seconds <= 0:
                    frames[-1].functions.append((name, at))
                else:
                    waiting.append((name, at, clause))
            elif word and value and not _is_motion(word) \
                    and word not in ("pause", "repeat"):
                props.append((at, clause))
            else:
                return reject(clause, at)
    for _name, fn_at, fn_clause in waiting:
        drop_function(fn_at, fn_clause, "after the last frame's pause")
    if not frames:
        return None, [Report(source, "", "image without a file")]
    if len(frames) == 1:
        # Its properties are the picture's motion where it shows (Phase
        # 65 item 7), reported there when the converter cannot draw them.
        frames[0].seconds = frames[0].seconds or 1.0
        return AtlImage(source, frames, still=True, props=props), reports
    if props:
        return reject(props[0][1], props[0][0])
    timed = [f.seconds for f in frames if f.seconds > 0]
    held = frames[-1] if repeated is False and not frames[-1].seconds \
        and timed else None
    if held is not None:
        held.seconds = min(timed)
    for frame in frames:
        if frame.seconds <= 0:
            reports.append(Report(frame.source, f"\"{frame.ref}\"", (
                "ATL frame with no pause after it shows for no time: "
                "left out")))
            for name, fn_at in frame.functions:
                drop_function(fn_at, f"function {name}",
                              "its frame is left out")
    frames = [f for f in frames if f.seconds > 0]
    if not frames:
        return reject(block[-1][1], f"{relname}:{block[-1][0]}")
    image = AtlImage(source, frames,
                     loop_count=repeat or 1,
                     hold=not repeated or repeat is not None,
                     still=len(frames) == 1,
                     held_time=held is not None and held in frames)
    return image, reports


# ATL statements whose end the converter cannot tell (docs/plan.md Phase
# 60 item 9n5): structure, a loop, an event or a function.
_ATL_UNREAD = frozenset({"block", "parallel", "choice", "on", "contains",
                         "time", "event", "function", "repeat"})
_ATL_ALPHA_RE = re.compile(r"(?<![\w.])alpha\s+(\S+)")


def atl_end_alpha(block: list[tuple[int, str, int]] | None
                  ) -> tuple[float | None, str | None]:
    """The `alpha` a `scene x:` or `show x:` block ends at (docs/plan.md
    Phase 60 item 9n5): the last `alpha N` it sets, bare or after a
    warper and its time (`linear 1.0 alpha 0.5`: the end value), as
    ``(alpha, None)``; ``(None, None)`` when it sets no `alpha`; ``(None,
    why)`` when it does in a way the converter cannot follow: a value
    that is not a number, a nested block, or `block`, `parallel`,
    `choice`, `on`, `contains`, `time`, `event`, `function` or
    `repeat`."""
    if not block or not any(_ATL_ALPHA_RE.search(text)
                            for _n, text, _d in block):
        return None, None
    top = block[0][2]
    alpha: float | None = None
    for _lineno, text, depth in block:
        if depth != top or text.endswith(":"):
            return None, f"`{text}` opens a block"
        for clause in _call_arguments(text + ")", 0) or [text]:
            word = clause.split()[0] if clause.split() else ""
            if word in _ATL_UNREAD:
                return None, f"`{clause}`"
            for m in _ATL_ALPHA_RE.finditer(clause):
                value = m.group(1)
                if not _ATL_NUMBER_RE.fullmatch(value):
                    return None, f"`alpha {value}` is not a number"
                alpha = min(1.0, float(value))
    return alpha, None


def _is_creator_statement(line: str, names: set[str]) -> bool:
    """True when ``line`` starts with a creator-defined statement's
    name. Ren'Py matches registered statements before a say statement,
    so `sfx "boom"` is the statement, not a line spoken by `sfx`."""
    words = line.replace(":", " ").split()
    return any(words[:len(name.split())] == name.split() for name in names)


def full_label(name: str, cur_global: str | None) -> str:
    """A label name as Ren'Py stores it: `.local` under the global label
    above it becomes `global.local`."""
    if name.startswith("."):
        return f"{cur_global}{name}" if cur_global else name[1:]
    return name


def flow_statement(line: str, source: str, cur_global: str | None
                   ) -> FlowStep | str | None:
    """The flow step of a `jump`, `call`, `return` or literal
    `$ renpy.jump/call(...)` line; a report reason for one the walk cannot
    read (`call screen`, no target); None for any other line."""
    keyword = statement_word(line)
    if keyword == "return" or line == "$ renpy.return_statement()":
        return FlowStep("return", source, line)
    if line.startswith("$"):
        m = _PY_FLOW_RE.match(line)
        if m is None:
            return None
        literal = m.group(2) if m.group(2) is not None else m.group(3)
        target = (literal.strip() if literal is not None
                  and _LABEL_NAME_RE.fullmatch(literal.strip()) else None)
        if target:
            return FlowStep(m.group(1), source, line,
                            full_label(target, cur_global))
        return FlowStep(m.group(1), source, line, None,
                        candidates=name_literals(line), scope=cur_global)
    if keyword not in ("jump", "call"):
        return None
    words = line[len(keyword):].strip().split()
    if not words:
        return f"{keyword} without a target"
    if words[0] == "expression":
        return FlowStep(keyword, source, line, None,
                        candidates=name_literals(line), scope=cur_global)
    if keyword == "call" and words[0] == "screen":
        return CALL_SCREEN
    m = _LABEL_NAME_RE.match(words[0])
    if m is None:
        return f"{keyword} without a target"
    return FlowStep(keyword, source, line, full_label(m.group(0), cur_global))


# A string literal, double- or single-quoted, with what precedes it (an
# `f` prefix makes it an f-string, whose text is not a name).
_LITERAL_RE = re.compile(r"""(\w?)(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")
# A say statement or a menu choice: its quoted text is not a name.
_SAY_LINE_RE = re.compile(
    r"""(?:[A-Za-z_][\w.]*(?:\s+-?[-\w]+)*(?:\s*@(?:\s*-?[-\w]+)+)?\s*)?"""
    r"""(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')(?:\s+with\s+\S+)?\s*$""")


def name_literals(line: str) -> list[str]:
    """The string literals on a line of code that could name a label
    (`"day_2"`, `'ch1.end'`), in order; none from a say statement, a menu
    choice or an f-string (kinetic_extract.flow's candidates for a
    computed jump or call)."""
    text = line.strip()
    if text.startswith(("\"", "'")) or _SAY_LINE_RE.fullmatch(text):
        return []
    return code_literals(text)


def code_literals(text: str) -> list[str]:
    """The label-like string literals in a piece of code (an expression,
    a function body), in order; none from an f-string."""
    out: list[str] = []
    for m in _LITERAL_RE.finditer(text):
        if m.group(1) in ("f", "F"):
            continue
        value = m.group(2) if m.group(2) is not None else m.group(3)
        if _LABEL_NAME_RE.fullmatch(value) and not value.startswith("."):
            out.append(value)
    return out


def screen_shown(line: str) -> str | None:
    """The screen a `show screen x` or `call screen x` line shows."""
    words = line.split()
    if len(words) >= 3 and words[0] in ("show", "call") \
            and words[1] == "screen":
        m = re.match(r"[A-Za-z_]\w*", words[2])
        return m.group(0) if m else None
    return None


def _screen_flow(head: str, block: list[tuple[int, str, int]],
                 relname: str, result: FileParse) -> None:
    """Record a `screen` statement's literal `Jump`/`Call` actions and
    `use`d screens (``block`` its lines)."""
    m = _SCREEN_HEAD_RE.match(head)
    if m is None:
        return
    actions: list[FlowStep] = []
    uses: list[str] = []
    for lineno, text, _indent in block:
        for act in _SCREEN_ACTION_RE.finditer(text):
            target = act.group(2) if act.group(2) is not None \
                else act.group(3)
            # A gallery's button is not followed: parse_project leaves out
            # each of a gallery's copies (gallery_labels).
            if _LABEL_NAME_RE.fullmatch(target.strip()):
                actions.append(FlowStep(act.group(1).lower(),
                                        f"{relname}:{lineno}", text,
                                        target.strip()))
        result.start_actions += [
            (act.group(1), f"{relname}:{lineno}")
            for act in _START_ACTION_RE.finditer(text)]
        use = _SCREEN_USE_RE.match(text)
        if use:
            uses.append(use.group(1))
        if "'" in text or "\"" in text:
            result.screen_literals.update(code_literals(text))
    result.screens.setdefault(m.group(1), (actions, uses))
    result.screen_blocks.setdefault(m.group(1), (head, block))
    timer = _screen_timer(m.group(1), block, relname)
    if timer is not None:
        timer.head = head
        result.screen_timers.setdefault(m.group(1), timer)
    whole = "\n".join(text for _n, text, _d in block)
    jumps = {j.group("key") for j in _ARGUMENT_JUMP_RE.finditer(whole)}
    jumps |= {j.group("key") for j in _ARGUMENT_SET_RE.finditer(whole)
              if re.search(r"\bJump\s*\(\s*" + j.group("var") + r"\s*[,)]",
                           whole)}
    if len(jumps) == 1:
        result.screen_argument_jumps.setdefault(m.group(1), jumps.pop())
    if not _waits(block):
        result.screen_acts.add(m.group(1))


# A screen's `Jump` to a label a menu choice's argument names (`Jump(i.
# kwargs.get("label"))`, `Jump(i.kwargs["label"])`), or a screen
# variable set to one (`ToggleScreenVariable("pick", i.kwargs.get(
# "label"))`) that a `Jump` reads (docs/plan.md Phase 68 item 1c).
_KWARG = (r"""[A-Za-z_]\w*\.kwargs(?:\.get\(\s*|\[\s*)"""
          r"""(?P<q>["'])(?P<key>\w+)(?P=q)""")
_ARGUMENT_JUMP_RE = re.compile(r"\bJump\s*\(\s*" + _KWARG)
_ARGUMENT_SET_RE = re.compile(
    r"""\b(?:Set|Toggle)ScreenVariable\(\s*["'](?P<var>\w+)["']\s*,\s*"""
    + _KWARG)
# A line of a screen that ends it or acts when the reader acts: a
# button's or key's action, a `Return`, `Jump` or `Call` (item 1c).
_SCREEN_ACTS_RE = re.compile(
    r"\b(?:action|clicked|activated|alternate)\b|\b(?:Return|Jump|Call)\s*\(")


def _waits(block: list[tuple[int, str, int]]) -> bool:
    """Whether a screen's lines hold no action but its `timer` lines' (and
    their blocks'): a `call screen` of it waits until a timer ends it
    (docs/plan.md Phase 68 item 1c)."""
    under: int | None = None
    for _n, text, depth in block:
        if under is not None and depth > under:
            continue
        under = None
        if statement_word(text) == "timer":
            under = depth
            continue
        if _SCREEN_ACTS_RE.search(text):
            return False
    return True


# A screen action's `Jump` to the label a variable names (`Jump(x)`,
# docs/plan.md Phase 68 item 1b).
_SCREEN_JUMP_NAME_RE = re.compile(r"\bJump\s*\(\s*([A-Za-z_]\w*)\s*[,)]")


def _screen_timer(name: str, block: list[tuple[int, str, int]],
                  relname: str) -> ScreenTimer | None:
    """The screen ``name``'s `timer` whose action jumps to one label
    (docs/plan.md Phase 68 item 1): `Jump("x")` alone, in a list beside
    `Hide(...)` or inside `If(...)`, read from the `timer` line and the
    lines under it (its block, or its action's continuation); None when
    no timer jumps, or the screen's timers jump to more than one label.
    A `Jump` of a variable (`Jump(timer_jump)`, item 1b) jumps to the
    label its value names: ``variable``, when it is the only one. A
    `Jump` of a variable of the screen's own (`default pick = None`), a
    button's pick it jumps to once the time is up, is no time-out
    (`If(pick == None, Jump(timeout_jump), Jump(pick))`, item 1c). Its
    `timer` and `text` lines are the screen's content the converter does
    not show."""
    targets: list[str] = []
    variables: list[str] = []
    own = {text.split()[1].split("=")[0] for _n, text, _d in block
           if statement_word(text) == "default" and len(text.split()) > 1}
    timer_at: tuple[int, str] | None = None
    unconverted: list[tuple[str, str]] = []
    for k, (lineno, text, depth) in enumerate(block):
        word = statement_word(text)
        if word == "text":
            unconverted.append((f"{relname}:{lineno}", text))
        if word != "timer":
            continue
        unconverted.append((f"{relname}:{lineno}", text))
        whole = [text]
        for _n, more, deeper in block[k + 1:]:
            if deeper <= depth:
                break
            whole.append(more)
        found = [a.group(2) if a.group(2) is not None else a.group(3)
                 for a in _SCREEN_ACTION_RE.finditer("\n".join(whole))
                 if a.group(1) == "Jump"]
        found = [t.strip() for t in found
                 if _LABEL_NAME_RE.fullmatch(t.strip())]
        named = [v.group(1) for v in
                 _SCREEN_JUMP_NAME_RE.finditer("\n".join(whole))
                 if v.group(1) not in ("True", "False", "None")
                 and v.group(1) not in own]
        if (found or named) and timer_at is None:
            timer_at = (lineno, text)
        targets += found
        variables += named
    if timer_at is None:
        return None
    if len(set(targets)) == 1 and not variables:
        return ScreenTimer(name, targets[0], f"{relname}:{timer_at[0]}",
                           timer_at[1], unconverted)
    if len(set(variables)) == 1 and not targets:
        return ScreenTimer(name, "", f"{relname}:{timer_at[0]}",
                           timer_at[1], unconverted, variables[0])
    return None


def _block_steps(entries: list[tuple[int, str, int]], relname: str,
                 cur_global: str | None) -> list[FlowStep]:
    """The flow steps of a block the walk does not convert, in order:
    ``entries`` holds ``(lineno, text, indent)`` for its lines. An `if`
    chain, a `while` and a menu inside become ``fork`` steps (an `if` with
    no `else`, and a `while`, also go on past it); other blocks
    (`python:` and the like) are not looked into. A fork with no flow in
    any block is left out."""
    steps: list[FlowStep] = []
    k = 0
    while k < len(entries):
        lineno, text, indent = entries[k]
        j = k + 1
        while j < len(entries) and entries[j][2] > indent:
            j += 1
        src = f"{relname}:{lineno}"
        keyword = statement_word(text)
        if keyword in ("if", "while") and text.endswith(":"):
            alts = [_block_steps(entries[k + 1:j], relname, cur_global)]
            ends = keyword == "while"
            while (keyword == "if" and j < len(entries)
                   and entries[j][2] == indent
                   and statement_word(entries[j][1])
                   in ("elif", "else")):
                head = j
                j += 1
                while j < len(entries) and entries[j][2] > indent:
                    j += 1
                alts.append(_block_steps(entries[head + 1:j], relname,
                                         cur_global))
                ends = entries[head][1].startswith("else")
            if keyword == "while" or not ends:
                alts.append([])
            if any(alts):
                heads = [] if keyword == "while" else [text] + [
                    t for _n, t, d in entries[k + 1:j]
                    if d == indent and statement_word(t) in ("elif", "else")]
                if heads and not ends:
                    heads.append("")
                bare = all(statement_word(t) in ("jump", "pass")
                           for _n, t, d in entries[k + 1:j] if d > indent)
                steps.append(FlowStep("fork", src, text, alternatives=alts,
                                      heads=heads, bare=bare))
        elif keyword == "menu" and text.endswith(":"):
            named = _NAMED_MENU_RE.match(text)
            if named:
                steps.append(FlowStep("label", src, text,
                                      full_label(named.group(1), cur_global)))
            alts = menu_alternatives(entries[k + 1:j], relname, cur_global)
            if any(alts):
                steps.append(FlowStep("fork", src, text, alternatives=alts))
        elif keyword == "label" and _LABEL_FULL_RE.match(text):
            # A label inside the block: a jump to it runs the rest of the
            # block from here, its own block first.
            name = _LABEL_FULL_RE.match(text).group(1)
            steps.append(FlowStep("label", src, text,
                                  full_label(name, cur_global)))
            steps += _block_steps(entries[k + 1:j], relname, cur_global)
        elif screen_shown(text) is not None:
            steps.append(FlowStep("screen", src, text, screen_shown(text)))
        else:
            step = flow_statement(text, src, cur_global)
            if isinstance(step, FlowStep):
                steps.append(step)
        k = j
    return steps


def menu_alternatives(block: list[tuple[int, str, int]], relname: str,
                      cur_global: str | None) -> list[list[FlowStep]]:
    """The flow steps of each choice of a menu block (its lines deeper
    than the `menu:` line), one list per choice in order."""
    if not block:
        return []
    base = min(indent for _n, _t, indent in block)
    alts: list[list[FlowStep]] = []
    k = 0
    while k < len(block):
        _lineno, text, indent = block[k]
        j = k + 1
        while j < len(block) and block[j][2] > indent:
            j += 1
        if indent == base and text.endswith(":"):
            alts.append(_block_steps(block[k + 1:j], relname, cur_global))
        k = j
    return alts


def _gather_block(raw_lines: list[str], start: int, indent: int,
                  ) -> tuple[list[tuple[int, str, int]], int]:
    """``(lineno, text, indent)`` of the non-blank lines from index
    ``start`` deeper than ``indent``, and the index after them."""
    block: list[tuple[int, str, int]] = []
    j = start
    while j < len(raw_lines):
        content = strip_comment(raw_lines[j])
        if not content.strip():
            j += 1
            continue
        depth = len(content) - len(content.lstrip(" \t"))
        if depth <= indent:
            break
        block.append((j + 1, content.strip(), depth))
        j += 1
    return block, j


# An `if` chain's Python reading (_chain_code): a statement whose effect
# it cannot stand for is a call of this name, a block of one a `while` on
# it (kinetic_extract.values runs an arm holding one as one that may set
# anything it sets).
CHAIN_SKIP = "__kinetic_skip__"
# Statements that move the walk, or whose blocks run otherwise than once
# in order: read as CHAIN_SKIP.
_CHAIN_SKIPPED = frozenset({"jump", "call", "return", "menu", "while",
                            "for", "label"})
# Statements that set nothing (a block after one is ATL).
_CHAIN_QUIET = frozenset({"scene", "show", "hide", "with", "play", "stop",
                          "queue", "voice", "pause", "window", "nvl",
                          "camera", "pass"})


def _chain_code(raw_lines: list[str], start: int, stop: int) -> str | None:
    """The `if` chain on raw lines ``start`` to ``stop`` (its head first)
    as the Python it runs, one line for each line so line numbers hold
    (docs/plan.md Phase 60 item 9q2): its heads as written, a `$` line's
    code, a `python:` block's code under `if True:`, a statement that
    sets nothing `pass` (`if True:` when it opens a block, as an ATL one
    or a menu's choice), one that moves the walk or runs its block
    otherwise than once (a jump, a call, a menu, a loop) CHAIN_SKIP.
    None when a block holds a statement it cannot read (a definition,
    `init`, `python hide`, a statement the game defines), or the result
    is not Python."""
    out: list[str] = []
    # Blocks read as they are written: Python, or ATL (sets nothing).
    modes: list[tuple[int, str]] = []
    for raw in raw_lines[start:stop]:
        text = strip_comment(raw).rstrip()
        stripped = text.strip()
        if not stripped:
            out.append("")
            continue
        indent = len(text) - len(text.lstrip(" \t"))
        lead = text[:indent]
        while modes and indent <= modes[-1][0]:
            modes.pop()
        mode = modes[-1][1] if modes else None
        opens = stripped.endswith(":")
        if mode == "python":
            # `renpy.jump(...)` in Python leaves the block there.
            out.append(lead + CHAIN_SKIP + "()" if re.search(
                r"\brenpy\.(?:jump|call|return)", stripped) else text)
            continue
        if mode == "atl":
            out.append(lead + ("if True:" if opens else "pass"))
            continue
        word = statement_word(stripped)
        if word in ("if", "elif", "else"):
            out.append(text)
        elif stripped.startswith("$"):
            code = stripped[1:].strip()
            if flow_statement(stripped, "", None) is not None \
                    or re.search(r"\brenpy\.(?:jump|call|return)", code):
                out.append(lead + CHAIN_SKIP + "()")
            else:
                out.append(lead + code)
        elif _PYTHON_BLOCK_RE.fullmatch(stripped):
            out.append(lead + "if True:")
            modes.append((indent, "python"))
        elif word in _CHAIN_SKIPPED:
            out.append(lead + (f"while {CHAIN_SKIP}():" if opens
                               else CHAIN_SKIP + "()"))
        elif word in _CHAIN_QUIET:
            if opens:
                out.append(lead + "if True:")
                modes.append((indent, "atl"))
            else:
                out.append(lead + "pass")
        elif stripped[:1] in "\"'" and opens:
            out.append(lead + "if True:")   # a menu's choice
        elif word not in STATEMENT_WORDS and not opens \
                and parse_say(stripped) is not None:
            out.append(lead + "pass")
        else:
            return None
    code = "\n".join(out)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            ast.parse(_dedent(code), mode="exec")
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            return None
    return code


def _dedent(code: str) -> str:
    """``code``'s lines less their least indent (blank lines blank)."""
    lines = code.split("\n")
    indents = [len(line) - len(line.lstrip(" \t"))
               for line in lines if line.strip()]
    cut = min(indents) if indents else 0
    return "\n".join(line[cut:] if line.strip() else "" for line in lines)


def _chain_fork(raw_lines: list[str], i: int, lineno: int, line: str,
                indent: int, relname: str, cur_global: str | None,
                ) -> FlowStep | None:
    """The fork step of the `if` chain or `while` whose head (``line``,
    raw line ``lineno``) was just read, ``i`` the index after it; None
    when none of its blocks moves the walk."""
    entries = [(lineno, line, indent)]
    block, j = _gather_block(raw_lines, i, indent)
    entries += block
    while line.startswith("if") and j < len(raw_lines):
        content = strip_comment(raw_lines[j])
        if not content.strip():
            j += 1
            continue
        depth = len(content) - len(content.lstrip(" \t"))
        head = content.strip()
        if depth != indent or statement_word(head) \
                not in ("elif", "else"):
            break
        entries.append((j + 1, head, depth))
        block, j = _gather_block(raw_lines, j + 1, indent)
        entries += block
    steps = _block_steps(entries, relname, cur_global)
    return steps[0] if steps else None


def _chain_heads(raw_lines: list[str], i: int, lineno: int, line: str,
                 indent: int) -> tuple[list[tuple[int, str]], int]:
    """The `if`, `elif` and `else` heads of the chain whose `if` (``line``,
    raw line ``lineno``) was just read, ``(lineno, text)`` each, and the
    index after the chain's last block."""
    heads = [(lineno, line)]
    _block, j = _gather_block(raw_lines, i, indent)
    while j < len(raw_lines):
        content = strip_comment(raw_lines[j])
        if not content.strip():
            j += 1
            continue
        depth = len(content) - len(content.lstrip(" \t"))
        head = content.strip()
        if depth != indent or statement_word(head) \
                not in ("elif", "else"):
            break
        heads.append((j + 1, head))
        _block, j = _gather_block(raw_lines, j + 1, indent)
    return heads, j


# Statements that show no line, which may stand between a label and the
# chain at its head (_loop_head).
_QUIET_WORDS = frozenset({"scene", "show", "hide", "with", "$", "play",
                          "stop", "queue", "window", "pause", "voice",
                          "pass"})


def _says(text: str) -> bool:
    """Whether a stripped line is a say statement (a line the reader
    sees), as the walk reads one."""
    if text.endswith(":") or statement_word(text) in STATEMENT_WORDS \
            or text.startswith("$"):
        return False
    try:
        return parse_say(text) is not None
    except Exception:  # noqa: BLE001 - a line the say grammar refuses
        return False


def say_paragraphs(text: str) -> list[int]:
    """The say statements a stripped line of story code makes, by
    paragraph (parser.say_key's `#k`; a `{clear}` paragraph makes none),
    as the statement walk reads one (its say grammar, then the plain
    quoted forms it reads as before); [] for any other line."""
    if text.endswith(":") or text.startswith("$") \
            or statement_word(text) in STATEMENT_WORDS:
        return []
    try:
        say = parse_say(text)
    except Exception:  # noqa: BLE001 - a line the say grammar refuses
        say = None
    if say is not None:
        return [k for k, clear in enumerate(say.clears()) if not clear]
    if text.startswith("\""):
        return [0] if say_string_at(text, 0) else []
    m = _SPEAKER_SAY_RE.match(text)
    if m and say_string_at(text, text.find("\"")):
        return [0]
    return []


def say_lines(written: list[str], read: list[str], relname: str,
              creator_statements: set[str],
              arm_heads: dict[int, int] | None = None,
              folded: dict[int, str] | None = None) -> list[SayLine]:
    """Every say statement of a script's story code (docs/plan.md Phase
    68 item 5): ``written`` its lines as story_lines gives them,
    ``read`` as the statement walk reads them (parser_lines: an arm of a
    chain on `_in_replay` only a replay takes, or one a settled setting
    rules out, left blank; ``folded`` says which by line index). Lines of
    Python, screens, `init`, ATL and the like (_NOT_FLOW_WORDS) and
    creator-defined statements are none; any other block, read or not,
    is searched. ``arm_heads`` gets each `elif` and `else` line's `if`
    line, where the walk reports the chain."""
    out: list[SayLine] = []
    outside: int | None = None
    blocks: list[tuple[int, int]] = []     # (indent, line) of each opener
    # The `if` line of the chain whose arms stand at an indent.
    chain_at: dict[int, int] = {}
    label: str | None = None
    cur_global: str | None = None
    for k, raw in enumerate(written):
        content = strip_comment(raw)
        head = content.strip()
        if not head:
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        if outside is not None:
            if indent > outside:
                continue
            outside = None
        while blocks and blocks[-1][0] >= indent:
            blocks.pop()
        word = statement_word(head)
        if word == "label":
            full = _LABEL_FULL_RE.match(head)
            if full:
                label = full_label(full.group(1), cur_global)
                if "." not in full.group(1):
                    cur_global = label
            # A label inside a block (`if x:` then `label .again:`) stays
            # in it: the blocks above it are still open.
            continue
        if head.endswith(":"):
            if word in _NOT_FLOW_WORDS:
                outside = indent
                continue
            blocks.append((indent, k + 1))
            if word == "if":
                chain_at[indent] = k + 1
            elif word in ("elif", "else") and indent in chain_at:
                if arm_heads is not None:
                    arm_heads[k + 1] = chain_at[indent]
            else:
                chain_at.pop(indent, None)
            continue
        chain_at.pop(indent, None)
        if _is_creator_statement(head, creator_statements):
            continue
        paragraphs = say_paragraphs(head)
        if not paragraphs:
            continue
        blank = k < len(read) and not strip_comment(read[k]).strip()
        setting = blank and (folded or {}).get(k) == SETTING_KIND
        hinted = blank and (folded or {}).get(k) == HINTS_KIND
        source = f"{relname}:{k + 1}"
        opened = tuple(line for _indent, line in blocks)
        out.extend(SayLine(say_key(source, p), k + 1, label, opened,
                           blank and not setting and not hinted, setting,
                           hinted)
                   for p in paragraphs)
    return out


def _leaves(blocks: list[list[tuple[int, str]]]) -> bool:
    """Whether a line of a chain's arms leaves it: a `jump`, `call` or
    `return`, or `$ renpy.jump(...)` and the like."""
    return any(statement_word(text) in ("jump", "call", "return")
               or re.match(r"\$\s*renpy\.(jump|call)\b", text)
               for block in blocks for _m, text in block)


def _loop_head(raw_lines: list[str], lineno: int, indent: int, end: int,
               cur_global: str | None, wide: bool = False) -> str | None:
    """The label a chain (its `if` at raw line ``lineno``, its blocks ending
    at index ``end``) is the head of, when it is a loop's: the label's
    first statement but ones showing no line (_QUIET_WORDS), and a `jump`
    or `call` to the label later in the file (docs/plan.md Phase 60 item
    9p). With ``wide`` (item 9p2), also past `if` blocks of only such
    statements (`if renpy.showing(...): show ...`), and a jump back from
    the chain's own arms. None for any other chain."""
    k = lineno - 2
    while k >= 0:
        content = strip_comment(raw_lines[k])
        k -= 1
        if not content.strip():
            continue
        depth = len(content) - len(content.lstrip(" \t"))
        head = content.strip()
        m = _LABEL_FULL_RE.match(head)
        if m and depth <= indent and head.endswith(":"):
            name = m.group(1)
            break
        word = statement_word(head)
        if not wide and (depth != indent or word not in _QUIET_WORDS):
            return None
        if depth < indent or (word not in _QUIET_WORDS and not (
                depth == indent and word in ("if", "elif", "else")
                and head.endswith(":"))):
            return None
    else:
        return None
    full = full_label(name, cur_global)
    names = {re.escape(name), re.escape(full)}
    back = re.compile(r"\s*(?:jump|call)\s+(?:" + "|".join(names)
                      + r")\s*(?:\(|$)")
    if any(back.match(strip_comment(raw))
           for raw in raw_lines[lineno if wide else end:]
           if raw.lstrip().startswith(("jump", "call"))):
        return full
    return None


def _drawn_chain(heads: list[tuple[int, str]], tests: list[str | None],
                 blocks: list[list[tuple[int, str]]], says: list[bool],
                 result: FileParse, source: str, line: str
                 ) -> list[tuple[int, str | None]] | None:
    """A chain some test of which draws at random (kinetic_extract.chance.
    drawn_tests): the arms left to read, each with its index and its test,
    each draw taken as holding but in an arm that hides the story's lines
    (_hides; ``says``: the arms with a say line); the say lines of the
    arms not read dropped as `losing outcome`, the chain reported. None
    for any other chain."""
    from . import chance, coverage
    hidden = [_hides(block, says[k], any(says[:k] + says[k + 1:]))
              for k, block in enumerate(blocks)]
    got = chance.drawn_tests(tests, hidden)
    if got is None:
        return None
    kept = {k for k, _test in got}
    gone = {n for k, (n, _head) in enumerate(heads) if k not in kept}
    for said in result.say_lines:
        if gone & set(said.blocks):
            result.hub_drops.setdefault(said.key, coverage.LOSING_OUTCOME)
    if any(hidden[k] and t is not None and chance.RANDOM_CALL_RE.search(t)
           for k, t in enumerate(tests[:len(hidden)])):
        taken = ("a draw that would keep the story's lines from the reader "
                 "taken as failing")
    elif got and got[0] == (0, None):
        taken = "its first arm read"
    else:
        taken = ("a draw taken as holding the first time the rest of its "
                 "test does")
    after = [n for k, (n, _head) in enumerate(heads)
             if k not in kept and k > max(kept, default=-1)]
    result.reports.append(Report(
        source, line, f"roll: {taken}"
        + (", the arms after it dropped" if got and after else "")))
    return got


def _hides(block: list[tuple[int, str]], says: bool, others: bool
           ) -> bool:
    """Whether a chain's arm, drawn into, would keep the story's lines
    from the reader: it shows no line, and it leaves (`return`, `jump`,
    skipping what follows the chain) or another arm shows lines."""
    if says:
        return False
    if others:
        return True
    if not block:
        return False
    text = block[-1][1]
    return statement_word(text) in ("jump", "return") \
        or re.match(r"\$\s*renpy\.jump\b", text) is not None


# Events a reader sees and hears nothing of.
_UNSEEN = frozenset({"set", "assign", "pause", "interact", "wait"})


def _noticed(events: list[Event], menus: list[Any]) -> bool:
    """Whether a reader may notice that ``events`` ran: anything shown,
    heard or said, or the story led elsewhere, an `if` chain among them by
    its arms (``menus``: the file's)."""
    return any(
        any(_noticed(body, menus) for body in event.flow.bodies)
        if event.flow is not None and event.flow.menu is not None
        and menus[event.flow.menu].condition is not None
        else event.kind not in _UNSEEN for event in events)


def _labels_aside(raw_lines: list[str], heads: list[tuple[int, str]],
                  tests: list[str | None], spans: list[tuple[int, int]],
                  result: FileParse, relname: str,
                  where: tuple[str | None, str | None]
                  ) -> list[tuple[int, str | None]] | str | None:
    """A chain with an arm that is never taken and holds a label (`if
    False:` over a label only a `call` comes to; docs/plan.md Phase 69 item
    7), which _fold_chain leaves as written: the arms left, as _drawn_chain
    gives them. The arm's lines are read after the file's last
    (FileParse.asides), where only a jump or call to its label comes. Why
    not, when the label's lines run on past the arm; None for any other
    chain."""
    dead = [k for k, (start, stop) in enumerate(spans)
            if _holds_label(raw_lines, start, stop)]
    got = _fold_tests(tests, result.settled) if dead else None
    if got is None:
        return None
    folded, _by, held = got
    kept: list[int] = []
    for k, test in enumerate(folded):
        if test is not False and (not kept or folded[kept[-1]] is not True):
            kept.append(k)
    dead = [k for k in dead if k not in kept]
    if not dead:
        return None
    for k in dead:
        if not _leaves_at_end(raw_lines, *spans[k]):
            return ("an arm never taken holds a label whose lines run on past "
                    "the arm")
    settled_by = next((words for test in tests if test is not None
                       and settings.mentions(test, held or {})
                       and (words := _setting_words(test, held or {}))),
                      REPLAY_FALSE)
    for k, (n, head) in enumerate(heads):
        if k not in kept:
            result.reports.append(Report(
                f"{relname}:{n}", head, f"if arm never taken: {settled_by}; "
                + ("its label's lines are read where the story jumps or "
                   "calls to it" if k in dead else "its lines left out")))
    result.asides += [(*spans[k], *where) for k in dead]
    return [(k, None if folded[k] is True else str(folded[k])) for k in kept]


def _leaves_at_end(raw_lines: list[str], start: int, stop: int) -> bool:
    """Whether lines[start:stop], an arm's, end in a `jump` or `return`
    under nothing but labels: nothing runs on past them."""
    indent = None
    for m in range(stop - 1, start - 1, -1):
        content = strip_comment(raw_lines[m])
        word = statement_word(content.strip())
        if not word:
            continue
        depth = len(content) - len(content.lstrip(" \t"))
        if indent is None:
            if word not in ("jump", "return"):
                return False
        elif depth < indent and word != "label":
            return False
        indent = depth if indent is None else min(indent, depth)
    return indent is not None


def _handle_chain(raw_lines: list[str], i: int, relname: str, lineno: int,
                  line: str, indent: int, result: FileParse,
                  events: list[Event], cur_label: str | None,
                  cur_global: str | None) -> int:
    """Read the `if` chain whose head was just read; the index the scan
    resumes at, after its last block.

    It becomes a MenuRecord with its ``condition`` (kinetic_extract.
    conditions.read_chain, by the project's assignments, or written_chain)
    and a ``fork`` event whose ``bodies`` hold each arm read as label flow,
    an absent `else` an empty arm (docs/plan.md Phase 60 item 6), a `label`
    in an arm read as label flow (item 9p). One whose tests are named
    whole, or that has a `label` in an arm, is no question at the head of a
    loop (_loop_head; prepare reads it, by ``loop``); one not converted
    before docs/plan.md Phase 69 item 7 (``as_written``) whose arms a
    reader would notice nothing of (_noticed) is passed over, what they set
    read as Python. One an arm's head of which does not end in a colon,
    which Ren'Py does not run, is reported, `if chain not converted`, its
    blocks skipped, their audio reported, their jumps and calls a fork the
    walk follows."""
    heads, j = _chain_heads(raw_lines, i, lineno, line, indent)
    source = f"{relname}:{lineno}"
    keywords = [statement_word(head)
                for _n, head in heads]
    spans = [(n, heads[k + 1][0] - 1 if k + 1 < len(heads) else j)
             for k, (n, _head) in enumerate(heads)]
    blocks = [[(m + 1, strip_comment(raw_lines[m]).strip())
               for m in range(start, stop)
               if strip_comment(raw_lines[m]).strip()]
              for start, stop in spans]
    tests = [None if kw == "else" else head[len(kw):].rstrip()[:-1].strip()
             for kw, (_n, head) in zip(keywords, heads)]
    says = [any(map(_says, _flow_lines(raw_lines, start, stop)))
            for start, stop in spans]
    aside = _labels_aside(raw_lines, heads, tests, spans, result, relname,
                          (cur_label, cur_global))
    drawn = _drawn_chain(heads, tests, blocks, says, result, source, line) \
        if aside is None else aside if isinstance(aside, list) else None
    if drawn is not None:
        # Each draw decided (docs/plan.md Phase 68 item 11): no arm left,
        # nothing read; the first left always holding, read in line.
        if not drawn:
            return j
        first, test = drawn[0]
        if test is None:
            _scan_lines(raw_lines, spans[first][0], spans[first][1],
                        relname, result, events, cur_label, cur_global)
            return j
        keep = [k for k, _test in drawn]
        tests = [test for _k, test in drawn]
        heads, keywords, spans, blocks, says = (
            [heads[k] for k in keep], [keywords[k] for k in keep],
            [spans[k] for k in keep], [blocks[k] for k in keep],
            [says[k] for k in keep])
        keywords[0] = "if"
        if tests[-1] is None:
            keywords[-1] = "else"
    read: conditions.ChainCondition | str
    if not all(head.endswith(":") for _n, head in heads):
        read = "an arm's head does not end in a colon"
    elif isinstance(aside, str):
        read = aside
    else:
        # A `label` inside an arm is label flow: Ren'Py falls through it,
        # and a jump to it runs the rest of the arm (docs/plan.md Phase
        # 60 item 9p; before, the chain was not converted).
        known = result.chain_variables
        read = conditions.read_chain(tests, known, True)
        if isinstance(read, str):
            read = conditions.written_chain(tests, known, read)
        label_in_arm = any(statement_word(text) == "label"
                           for block in blocks for _m, text in block)
        leaves = _leaves(blocks)
        if read.named is not None or label_in_arm:
            # Named whole with an arm that leaves (unconverted before item
            # 9p2), its loop is also found past a quiet `if` and by a jump
            # back from its own arms; any other keeps item 9p's reading.
            head = _loop_head(raw_lines, lineno, indent, j, cur_global,
                              wide=read.named is not None and leaves)
            read.loop = head
        else:
            read.head = _loop_head(raw_lines, lineno, indent, j, cur_global,
                                   wide=leaves)
        if read.named is not None and not any(says) or read.loop is not None \
                or read.variable.startswith("persistent."):
            read.as_written = True
    if isinstance(read, str):
        result.reports.append(Report(
            source, line, f"if chain not converted ({read}): its blocks "
            "skipped, the jumps and calls in them followed"))
        for kw, block in zip(keywords, blocks):
            result.reports.extend(
                Report(f"{relname}:{m}", text,
                       SKIPPED_AUDIO.format(opener=kw))
                for m, text in block if mentions_audio(text))
        code = _chain_code(raw_lines, lineno - 1, j)
        if code is not None:
            # What the skipped blocks set, as Python, for the values shown
            # in text (docs/plan.md Phase 60 item 9q2), before the jumps
            # and calls from them; the walk passes over it.
            events.append(Event("assign", source, text=code,
                                code_line=lineno))
        fork = _chain_fork(raw_lines, i, lineno, line, indent, relname,
                           cur_global)
        if fork is not None:
            events.append(Event("fork", source, text=line, flow=fork))
        return j
    menus = len(result.menus)
    bodies: list[list[Event]] = []
    for start, stop in spans:
        body: list[Event] = []
        _scan_lines(raw_lines, start, stop, relname, result, body,
                    cur_label, cur_global)
        bodies.append(body)
    if read.as_written and not any(
            _noticed(body, result.menus) for body in bodies):
        # Nothing to choose (docs/plan.md Phase 69 item 7): what the arms
        # set is read for the values as before.
        del result.menus[menus:]
        result.reports.append(Report(
            source, line, "if chain passed over: its arms only set values "
            "or call the game's own code, which show a reader nothing and "
            "lead nowhere, so there is nothing to choose"))
        code = _chain_code(raw_lines, lineno - 1, j)
        if code is not None:
            events.append(Event("assign", source, text=code,
                                code_line=lineno))
        return j
    read.heads = [head for _n, head in heads]
    read.label = cur_global
    read.written = list(read.heads)
    read.sources = [f"{relname}:{n}" for n, _head in heads]
    if keywords[-1] != "else":
        bodies.append([])
        read.tests.append(None)
        read.heads.append("")
        read.sources.append(source)
        read.absent_else = True
    record = MenuRecord(
        source=source, statement=line,
        decision_id=f"if-{slug(cur_label, Path(relname).stem)}"
                    f"-{lineno}"[:ID_MAX],
        prompt="", prompt_defaulted=False,
        choices=list(read.heads), choice_sources=list(read.sources),
        condition=read)
    step = FlowStep("fork", source, line, menu=len(result.menus),
                    bodies=bodies)
    read.step, read.record = step, record
    result.menus.append(record)
    events.append(Event("fork", source, text=line, flow=step))
    return j


def _scan_screens(raw_lines: list[str], relname: str
                  ) -> dict[str, screen_mod.Screen | str]:
    """Each `screen` statement of a file read as a choice's buttons
    (screen_choices.read_screen): its name -> its Screen, or why it is
    none; the first of a name kept."""
    out: dict[str, screen_mod.Screen | str] = {}
    for j, raw in enumerate(raw_lines):
        content = strip_comment(raw)
        head = init_screen(content.strip())
        if statement_word(head) != "screen" or not head.endswith(":"):
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        block, _end = _gather_block(raw_lines, j + 1, indent)
        read = screen_mod.read_screen(head, block, relname, j + 1)
        if read is not None:
            out.setdefault(read[0], read[1])
    return out


# Events that show nothing of their own, which may stand between the
# say line that is a screen choice's prompt and its `call screen`.
_QUIET_EVENTS = frozenset({"visual", "audio", "with", "interact", "pause",
                           "set", "assign"})


def _prompt_line(events: list[Event]) -> Event | None:
    """The say line just before a `call screen` in its block (only
    pictures, sound, `with`, `pause` and `$` lines between), the screen
    choice's prompt; None when there is none: another statement first, a
    line that is a monologue's later paragraph, an `extend` or no say
    statement's own."""
    for event in reversed(events):
        if event.kind in _QUIET_EVENTS:
            continue
        if event.kind == "dialogue" and not event.from_strings \
                and event.phrase is None and event.paragraph == 0 \
                and event.speaker != "extend" and event.text.strip():
            return event
        return None
    return None


def _handle_screen_choice(raw_lines: list[str], i: int, relname: str,
                          lineno: int, line: str, indent: int,
                          result: FileParse, events: list[Event],
                          cur_label: str | None, cur_global: str | None
                          ) -> int | None:
    """Read the `call screen` line just read (``i`` the index after it)
    as a choice made on a screen when it is one (docs/plan.md Phase 61
    item 8; screen_choices): the screen's buttons each return a literal,
    and an `if` chain on `_return` follows it directly. Then a MenuRecord
    with its ``screen`` and a ``fork`` event whose bodies are the arms
    the values take, each arm read as label flow; the index the scan
    resumes at, after the chain. None for any other `call screen`, which
    stays as before: reported, when the chain is there but the screen or
    chain does not fit or the screen fits but no such chain follows."""
    source = f"{relname}:{lineno}"
    name = screen_shown(line)
    gap, j = _screen_gap(raw_lines, i, indent, cur_global)
    content = strip_comment(raw_lines[j]) if j < len(raw_lines) else ""
    head = content.strip()
    chained = False
    if head and len(content) - len(content.lstrip(" \t")) == indent \
            and statement_word(head) == "if" and head.endswith(":"):
        test, _why = conditions.read_test(head[2:].rstrip()[:-1])
        chained = test is not None and test.var == "_return"
    screen = result.screen_choices.get(name) if name else None
    if not chained:
        if isinstance(screen, screen_mod.Screen):
            result.reports.append(Report(
                source, line, SCREEN_NOT_CHOICE.format(
                    why="no if chain on _return directly after it")))
        return None
    built = None
    if screen is None:
        why = (f"screen {name} is not defined by a `screen` statement the "
               "converter reads (one defined in Python, say)")
    elif isinstance(screen, str):
        why = f"screen {name}: {screen}"
    else:
        built = _screen_fork(raw_lines, j, relname, source, line, indent,
                             screen, result, events, cur_label, cur_global,
                             gap)
        why = built if isinstance(built, str) else None
    if why is not None:
        result.reports.append(Report(source, line,
                                     SCREEN_NOT_CHOICE.format(why=why)))
        return None
    return built


def _screen_gap(raw_lines: list[str], i: int, indent: int,
                cur_global: str | None) -> tuple[tuple[int, int], int]:
    """The `$` lines standing between a `call screen` (``i`` the index
    after it) and an `if` chain on `_return` (Phase 61 item 9): the span
    of raw line indexes they take and the index of the first line past
    them. Such a line runs once the reader has picked, so it is read at
    the start of each route; one that sets `_return` itself, or jumps or
    calls, ends the span, as any other statement does."""
    j = i
    while j < len(raw_lines) and not strip_comment(raw_lines[j]).strip():
        j += 1
    start = end = j
    while j < len(raw_lines):
        content = strip_comment(raw_lines[j])
        text = content.strip()
        if not text:
            j += 1
            continue
        if len(content) - len(content.lstrip(" \t")) != indent \
                or not text.startswith("$"):
            break
        whole, after = _continued(raw_lines, j, text)
        if isinstance(flow_statement(whole, "", cur_global), FlowStep) \
                or _sets_return(whole[1:]):
            break
        j = end = after
    return (start, end), j


def _sets_return(code: str) -> bool:
    """Whether Python ``code`` may set `_return` (unreadable code may)."""
    try:
        tree = ast.parse(code.strip())
    except (SyntaxError, ValueError):
        return True
    return any(isinstance(n, ast.Name) and n.id == "_return"
               and not isinstance(n.ctx, ast.Load) for n in ast.walk(tree))


def _screen_fork(raw_lines: list[str], j: int, relname: str, source: str,
                 line: str, indent: int, screen: screen_mod.Screen,
                 result: FileParse, events: list[Event],
                 cur_label: str | None, cur_global: str | None,
                 gap: tuple[int, int] = (0, 0)) -> int | str:
    """The choice made on ``screen`` whose `_return` chain's `if` is raw
    line index ``j`` (_handle_screen_choice): the index after the chain,
    or why the chain does not fit. The `$` lines of ``gap`` (raw line
    indexes, _screen_gap) open each route."""
    head = strip_comment(raw_lines[j]).strip()
    heads, end = _chain_heads(raw_lines, j + 1, j + 1, head, indent)
    if not all(text.endswith(":") for _n, text in heads):
        return "an arm's head of the if chain after it does not end in a colon"
    tests: list[conditions.Test | None] = []
    for _n, text in heads:
        keyword = statement_word(text)
        if keyword == "else":
            tests.append(None)
            continue
        test, _why = conditions.read_test(text[len(keyword):].rstrip()[:-1])
        if test is None or test.var != "_return":
            return ("the if chain after it tests more than _return against "
                    f"literals ({text})")
        tests.append(test)
    spans = [(n, heads[k + 1][0] - 1 if k + 1 < len(heads) else end)
             for k, (n, _text) in enumerate(heads)]

    def arm_of(value: Any) -> int | None:
        for k, test in enumerate(tests):
            if test is None or test.holds(value):
                return k
        return None

    # Each arm the values take, in the order of its first button.
    groups: dict[int | None, list[screen_mod.Button]] = {}
    for button in screen.buttons:
        groups.setdefault(arm_of(button.value), []).append(button)
    if len(groups) < 2:
        return "every button's value takes one arm of the if chain after it"
    dropped = [k for k in range(len(heads)) if k not in groups]
    for k in dropped:
        start, stop = spans[k]
        if any(statement_word(strip_comment(raw_lines[m]).strip())
               == "label" for m in range(start, stop)):
            return (f"a label inside the arm at {relname}:{heads[k][0]}, "
                    "which no button's value takes")
    for k in dropped:
        result.reports.append(Report(
            f"{relname}:{heads[k][0]}", heads[k][1],
            f"if arm never taken: no button of screen {screen.name} "
            "returns a value it takes; its lines left out"))
    bodies: list[list[Event]] = []
    assignments: list[list[tuple[str, str, str]]] = []
    assignment_sources: list[list[str]] = []
    for k, arm in enumerate(groups):
        body: list[Event] = []
        found: list[tuple[int, tuple[str, str, str]]] = []
        # The lines between the screen and the chain run after the pick:
        # each route reads them first, their reports once.
        heard = len(result.reports)
        _scan_lines(raw_lines, gap[0], gap[1], relname, result, body,
                    cur_label, cur_global)
        if k:
            del result.reports[heard:]
        if arm is not None:
            start, stop = spans[arm]
            _scan_lines(raw_lines, start, stop, relname, result, body,
                        cur_label, cur_global)
            found = _choice_assignments(
                _gather_block(raw_lines[:stop], start, indent)[0])
        bodies.append(body)
        assignments.append([a for _n, a in found])
        assignment_sources.append([f"{relname}:{n}" for n, _a in found])
    said = _prompt_line(events)
    routes = list(groups.values())
    lineno = int(source.rsplit(":", 1)[1])
    labels = [buttons[0].text or screen_mod.value_key(buttons[0].value)
              for buttons in routes]
    record = MenuRecord(
        source=source, statement=line,
        decision_id=f"screen-{slug(cur_label, Path(relname).stem)}"
                    f"-{lineno}"[:ID_MAX],
        # The say line before it, else the converter's words in the base
        # language once screen_choices.word knows it.
        prompt=(text_tags.cut(said.text, PROMPT_MAX) if said is not None
                else conditions.default_prompt(conditions.ENGLISH)),
        prompt_defaulted=said is None,
        choices=labels, whole_choices=list(labels),
        choice_sources=[buttons[0].source for buttons in routes],
        choice_tests=[None] * len(routes),
        assignments=assignments, assignment_sources=assignment_sources,
        # The line is a say statement, translated in its dialogue block.
        caption_strings=said is None,
        caption_source=said.source if said is not None else source,
        screen=screen_mod.ScreenRecord(
            screen, f"{relname}:{j + 1}", routes,
            [heads[arm][1] if arm is not None else "" for arm in groups],
            said.text if said is not None else None,
            said.source if said is not None else None))
    menu_idx = len(result.menus)
    result.menus.append(record)
    events.append(Event(
        "fork", source, text=line,
        flow=FlowStep("fork", source, line, menu=menu_idx, bodies=bodies)))
    return end


@dataclass
class _MenuLine:
    """One line at a menu block's base indent, as Ren'Py's parse_menu
    reads it (docs/plan.md Phase 60 item 9o): a ``choice`` (``text``, its
    ``test`` after `if` or None), a ``caption`` (a string on its own
    line), a ``say`` menuitem (``speaker`` and ``text``), a line the walk
    does not need (``ignore``: `set`, `with`, a `$` line, `pass`) or
    ``other``."""

    kind: str
    text: str = ""
    test: str | None = None
    speaker: str | None = None
    say: Say | None = None
    # A choice's arguments as written (`"x" (label='y'):`), None for
    # none (docs/plan.md Phase 68 item 1c reads them).
    arguments: str | None = None


def _menu_line(text: str) -> _MenuLine:
    """Read one base-indent line of a menu block. A choice or caption's
    string may be double-, single- or back-quoted (an `r` prefix too), a
    choice may carry arguments, `"x" (badge=1) if cond:`."""
    word = statement_word(text)
    if word in ("set", "with", "$", "pass"):
        return _MenuLine("ignore")
    cur = _Cursor(text)
    literal = cur.string()
    if literal is not None:
        said = item_text(literal)
        if cur.eol():
            return _MenuLine("caption", said)
        arguments = cur.parenthesised()
        test = None
        if cur.keyword("if"):
            rest = text[cur.pos:].strip()
            if not rest.endswith(":") or not rest[:-1].strip():
                return _MenuLine("other")
            return _MenuLine("choice", said, rest[:-1].strip(),
                             arguments=arguments)
        cur.ws()
        if text[cur.pos:].strip() == ":":
            return _MenuLine("choice", said, test, arguments=arguments)
    # A say menuitem (`e "Which one?"`; `"Name" "Which one?"`, said by
    # "Name", as a say statement outside a menu: docs/plan.md Phase 60
    # items 9m and 9o4b).
    say = parse_say(text, interact=False)
    if say is not None and say.who and not say.triple:
        return _MenuLine("say", item_text(say.literal), speaker=say.who,
                         say=say)
    return _MenuLine("other")


def _one_choice(block: list[tuple[int, str, int]], caption: str | None,
                menu_lineno: int) -> list[tuple[int, str]] | None:
    """The narration lines of a one-choice menu, ``(lineno, text)``: its
    caption, if it has one, then its choice text, the choice's line last
    (its block follows it). None for any other menu: two or more choices,
    a conditional choice (`"x" if cond:`), a statement before the choice,
    a say menuitem, or any line after the choice or between choices the
    menu reader does not take. A line the walk does not need (`set`,
    `with`, `$`, `pass`) before the choice is passed over."""
    if not block:
        return None
    base = block[0][2]
    lines: list[tuple[int, str]] = []
    choice = None
    for lineno, text, indent in block:
        if indent > base:
            if choice is None:
                return None
            continue
        if indent < base or choice is not None:
            return None
        read = _menu_line(text)
        if read.kind == "ignore":
            continue
        if read.kind == "choice" and _choice_test(read.test) is None:
            if not read.text.strip():
                return None
            choice = (lineno, read.text)
        elif read.kind == "caption" and caption is None and not lines:
            caption = read.text
            lines.append((lineno, read.text))
        else:
            return None
    if choice is None:
        return None
    if caption is not None and not lines:
        # The caption of a `menu "caption":` head, said on its line.
        lines.append((menu_lineno, caption))
    return lines + [choice]


# `$ x = ...`, `$ x += ...` or `$ x -= ...` on a plain or dotted name.
_CHOICE_ASSIGN_RE = re.compile(
    r"\$\s*([A-Za-z_][\w.]*)\s*(\+=|-=|=)(?!=)\s*(.+)")


@dataclass
class _MenuShape:
    """What _menu_choices reads of a menu block: why it stays linear (the
    first such reason, None for none), its caption, its choices
    ``(label, lineno)`` with each one's test (None when plain) and the
    lines passed over, ``(lineno, what)``, for the ledger."""

    reject: str | None
    caption: str | None
    caption_strings: bool
    caption_line: int | None
    choices: list[tuple[str, int]]
    tests: list[str | None]
    passed: list[tuple[int, str]]
    # The say menuitem that is the prompt, None for a caption.
    caption_say: Say | None = None
    # Each choice's text whole, its label cut (docs/plan.md Phase 60
    # item 9o3h).
    wholes: list[str] = field(default_factory=list)
    # Each choice's arguments as written, None for none (Phase 68 item
    # 1c).
    arguments: list[str | None] = field(default_factory=list)


def _choice_test(test: str | None) -> str | None:
    """A menu choice's test as the story runs it: `"x" if not
    _in_replay:` is a plain choice (None), `"x" if met and not
    _in_replay:` one on `met` (docs/plan.md Phase 68 item 2;
    conditions.fold_replay); a choice `_in_replay` hides keeps its test,
    as before."""
    got = conditions.fold_replay(test) if test else None
    if got is True:
        return None
    return got if isinstance(got, str) else test


def _menu_choices(block: list[tuple[int, str, int]], caption: str | None,
                  ) -> _MenuShape:
    """The structure of a menu block (``(lineno, text, indent)`` of its
    lines deeper than the `menu:` line), as Ren'Py's parse_menu reads it
    (docs/plan.md Phase 60 item 9o): the lines at the block's base indent
    are choices (`"text":`, `"text" if cond:`, either quote, arguments
    allowed), captions (a string alone: the first before any choice is
    the prompt, a later one is passed over), a say menuitem (`e "Which
    one?"`, the prompt wherever it comes, before, between or after the
    choices, unless a caption came first) and lines the walk does not
    need (`set`, `with`, a `$` line, `pass`), passed over. A `label`
    inside a choice block is read as label flow. Anything else at the
    base indent, a statement before the first choice, a dedented line or
    an empty choice label is a reason to stay linear; the block is still
    read to its end, so every choice is known."""
    base = block[0][2]
    shape = _MenuShape(None, caption, True, None, [], [], [])

    def reject(why: str) -> None:
        if shape.reject is None:
            shape.reject = why

    for lineno, text, indent in block:
        if indent > base:
            if not shape.choices:
                reject("statement before the first choice")
            continue
        if indent < base:
            reject(f"unexpected indent at line {lineno}")
            continue
        read = _menu_line(text)
        if read.kind == "choice":
            if not read.text.strip():
                reject("empty choice label")
            # Cut with its tags whole (docs/plan.md Phase 60 item 9o3g).
            shape.choices.append((text_tags.cut(read.text.strip(),
                                                LABEL_MAX), lineno))
            shape.wholes.append(read.text.strip())
            shape.tests.append(_choice_test(read.test))
            shape.arguments.append(read.arguments)
        elif shape.caption is None and (
                read.kind == "say"
                or (read.kind == "caption" and not shape.choices)):
            # A say menuitem anywhere in the block, as Ren'Py's
            # parse_menu takes it (docs/plan.md Phase 60 item 9o4c); a
            # caption only before the first choice.
            shape.caption = read.text
            shape.caption_strings = read.kind == "caption"
            shape.caption_line = lineno
            shape.caption_say = read.say
        elif read.kind in ("caption", "say", "ignore"):
            shape.passed.append((lineno, text))
        else:
            reject(f"unsupported line between choices: {text}")
    return shape


def _choice_assignments(block: list[tuple[int, str, int]]
                        ) -> list[tuple[int, tuple[str, str, str]]]:
    """The `$` assignments written directly in a choice block (not in a
    block inside it), each ``(lineno, (variable, operator,
    expression))`` in order."""
    if not block:
        return []
    depth = block[0][2]
    out: list[tuple[int, tuple[str, str, str]]] = []
    for lineno, text, indent in block:
        m = _CHOICE_ASSIGN_RE.fullmatch(text) if indent == depth else None
        if m is not None:
            out.append((lineno, (m.group(1), m.group(2),
                                 m.group(3).strip())))
    return out


def _handle_menu(raw_lines: list[str], i: int, relname: str,
                 menu_lineno: int, menu_line: str, menu_indent: int,
                 result: FileParse, events: list[Event],
                 cur_label: str | None,
                 cur_global: str | None = None) -> int:
    """Parse the menu block whose ``menu:`` line was just read.

    ``i`` is the index of the line after the ``menu:`` line; the answer is
    the index the outer scan resumes at. A menu with one plain choice
    gives narration lines (its caption, its choice text) and resumes the
    scan inside its choice block, read as label flow. A menu with
    choices (docs/plan.md Phase 60 items 4 and 9o) appends a MenuRecord
    and a ``fork`` event tagged with it whose ``bodies`` hold each choice
    block read as label flow (_scan_lines: its lines, audio, nested
    menus, labels, `$` lines and the `jump`, `call` or `return` it ends
    in); kinetic_extract.flow lays the choices out between menu markers.
    One whose shape the parser does not take (_menu_choices) has its
    ``parse_reason`` set: walked the same, it stays linear. A menu with no
    choice is reported ``menu unsupported (reason)`` and its block
    contributes nothing to the stream but a ``fork`` event of its jumps
    and calls (the walk follows those, docs/plan.md Phase 57 item 4e).
    Never fatal."""
    source = f"{relname}:{menu_lineno}"
    head_rest = menu_line[len("menu"):].strip()
    if head_rest.startswith(":"):
        head_rest = head_rest[1:].strip()
    caption = None
    if head_rest.startswith("\""):
        parsed = say_string_at(head_rest, 0)
        caption = parsed[0] if parsed else None

    block: list[tuple[int, str, int]] = []  # (lineno, text, indent)
    j = i
    while j < len(raw_lines):
        content = strip_comment(raw_lines[j])
        if not content.strip():
            j += 1
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        if indent <= menu_indent:
            break
        block.append((j + 1, content.strip(), indent))
        j += 1

    single = _one_choice(block, caption, menu_lineno)
    if single is not None:
        for lineno, text in single:
            events.append(Event("dialogue", f"{relname}:{lineno}",
                                text=text, from_strings=True))
        # The menu, should a countdown make it one again (Phase 68 item
        # 1b).
        events[-1].one_choice = OneChoice(
            source, menu_line,
            f"menu-{slug(cur_label, Path(relname).stem)}"
            f"-{menu_lineno}"[:ID_MAX],
            single[-1][1], block[-1][0],
            single[0][1] if len(single) > 1 else None,
            single[0][0] if len(single) > 1 else None,
            next(_menu_line(text).arguments for lineno, text, _d in block
                 if lineno == single[-1][0]))
        # The outer scan reads the choice block, the lines after the
        # choice line, as label flow.
        return single[-1][0]

    shape = _menu_choices(block, caption) if block else None
    choices = shape.choices if shape is not None else []
    reject = shape.reject if shape is not None else "empty menu"
    if reject is None and not choices:
        reject = "no choices"
    elif reject is None and len(choices) < 2:
        reject = "fewer than two choices"
    if shape is not None:
        caption = shape.caption
    record = MenuRecord(
        source=source, statement=menu_line,
        decision_id=f"menu-{slug(cur_label, Path(relname).stem)}"
                    f"-{menu_lineno}"[:ID_MAX],
        # A menu with no caption: the converter's words, in the base
        # language once conditions.word_menu knows it (docs/plan.md Phase
        # 60 item 9o3).
        # A caption over the limit cut with its tags whole (item 9o3f).
        prompt=(text_tags.cut(caption, PROMPT_MAX) if caption is not None
                else conditions.default_prompt(conditions.ENGLISH)),
        prompt_defaulted=caption is None,
        caption=caption,
        choices=[label for label, _lineno in choices],
        whole_choices=list(shape.wholes) if shape is not None else [],
        choice_sources=[f"{relname}:{lineno}" for _label, lineno in choices],
        choice_tests=list(shape.tests) if shape is not None else [],
        choice_arguments=list(shape.arguments) if shape is not None else [],
        caption_strings=shape is None or shape.caption_strings,
        caption_source=f"{relname}:{shape.caption_line}"
        if shape is not None and shape.caption_line is not None
        else source,
        passed=[(f"{relname}:{n}", text) for n, text in shape.passed]
        if shape is not None else [])
    said = shape.caption_say if shape is not None else None
    if said is not None and said.who is not None:
        named = bool(_QUOTED_WHO_RE.match(said.who))
        record.caption_speaker = name_text(said.who) if named else said.who
        record.caption_named = named
        record.caption_attributes = tuple(said.attributes)
        record.caption_temporary = tuple(said.temporary)
    menu_idx = len(result.menus)
    result.menus.append(record)
    if not choices:
        record.skip_reason = reject
        result.reports.append(Report(
            source, menu_line,
            f"menu unsupported ({reject}): branch skipped, linear flow kept"))
        result.reports.extend(
            Report(f"{relname}:{lineno}", text, AUDIO_IN_MENU)
            for lineno, text, _indent in block if mentions_audio(text))
        alts = menu_alternatives(block, relname, cur_global)
        if any(alts):
            events.append(Event(
                "fork", source, text=menu_line,
                flow=FlowStep("fork", source, menu_line, alternatives=alts)))
        return j
    # A menu that stays linear for its shape still has its choices walked
    # as a decision's are (docs/plan.md Phase 60 item 9o): each one's
    # lines are kept in a row, and the timeline reports the menu.
    record.parse_reason = reject

    # Each choice block, read as label flow into its own event list: the
    # raw lines after its choice line up to the next line at the block's
    # base indent (a choice, or a line passed over), the last up to the
    # menu's end.
    bodies: list[list[Event]] = []
    starts = [lineno for _label, lineno in choices]
    base = block[0][2]
    for k, start in enumerate(starts):
        stop = next((n - 1 for n, _text, indent in block
                     if n > start and indent <= base), j)
        body: list[Event] = []
        inside = len(result.menus)
        _scan_lines(raw_lines, start, stop, relname, result, body,
                    cur_label, cur_global)
        for nested in result.menus[inside:]:
            # The menus written in the choice's block, not in one of
            # theirs (docs/plan.md Phase 61 item 11: a variable set at
            # nested menus).
            if nested.parent_menu is None:
                nested.parent_menu, nested.parent_choice = record, k
        bodies.append(body)
        found = _choice_assignments(
            [entry for entry in block if start < entry[0] <= stop])
        record.assignments.append([a for _n, a in found])
        record.assignment_sources.append([f"{relname}:{n}"
                                          for n, _a in found])
    events.append(Event(
        "fork", source, text=menu_line,
        flow=FlowStep("fork", source, menu_line, menu=menu_idx,
                      bodies=bodies)))
    return j


def _bracket_depth(text: str) -> int:
    """Brackets ``text`` opens and leaves open, quoted strings aside."""
    depth, quote, i = 0, "", 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        i += 1
    return depth


def _continued(raw_lines: list[str], n: int, line: str,
               limit: int = 50) -> tuple[str, int]:
    """``line`` (raw line ``n``, stripped) joined with the lines its open
    brackets run onto, as Ren'Py joins them, and the index of the line
    after the last one used (at most ``limit`` more)."""
    depth = _bracket_depth(line)
    k = n
    while depth > 0 and k + 1 < len(raw_lines) and k - n < limit:
        k += 1
        more = strip_comment(raw_lines[k]).strip()
        line += " " + more
        depth += _bracket_depth(more)
    return line, k + 1


def _call_text(raw_lines: list[str], n: int) -> str:
    """Line ``n`` joined with the lines a call written over several
    lines runs onto."""
    return _continued(raw_lines, n, strip_comment(raw_lines[n]).strip())[0]


def _whole_enough(m: re.Match[str], text: str) -> bool:
    """Whether a config setting's literal counts: always, except for a
    setting in `_WHOLE_VALUE_SETTINGS`, whose literal must end the line
    (after the `)` of a `_()` wrapper)."""
    if m.group(1) not in _WHOLE_VALUE_SETTINGS:
        return True
    rest = text[m.end():].strip()
    return rest == (")" if m.group(2) else "")


def _scan_settings(raw_lines: list[str], relname: str,
                   result: FileParse) -> None:
    """Read the settings that live in `init` and `python` blocks the
    statement walk skips, so every line is scanned, block or not: the
    story id, title and version config, the voice file format,
    `define audio.x` names and registered channels. A Character made in
    an `init python in NAME:` block is the store NAME's (`NAME.var`)."""
    scope: str | None = None
    # The `init python in NAME:` block the line is in: (NAME, its indent).
    store: tuple[str, int] | None = None
    for n, raw in enumerate(raw_lines):
        text = strip_comment(raw)
        if "'" in text or "\"" in text:
            result.literals.update(name_literals(text))
        _scan_code(raw_lines, n, text, relname, result)
        stripped = text.strip()
        indent = len(text) - len(text.lstrip(" \t"))
        if stripped and store is not None and indent <= store[1]:
            store = None
        named_store = _PY_IN_RE.fullmatch(stripped)
        if named_store:
            store = (named_store.group(1), indent)
        if stripped and text[:1] not in " \t":  # Ren'Py's indent
            head = _LABEL_FULL_RE.match(stripped)
            scope = (None if head is None else
                     full_label(head.group(1), scope).split(".", 1)[0])
        if stripped:
            assigned = _ASSIGN_RE.fullmatch(stripped)
            if assigned:
                # A list or table may run over many lines.
                whole = _ASSIGN_RE.fullmatch(
                    _continued(raw_lines, n, stripped, 5000)[0])
                value = (whole or assigned).group(2)
                result.assignments.append((assigned.group(1), scope, value))
                # Its continued lines (`"label": "x",`) start with a
                # quote, as a say line does, so name_literals skips them.
                result.literals.update(code_literals(value))
            for act in _SET_VARIABLE_RE.finditer(stripped):
                result.assignments.append((act.group(1), None,
                                           act.group(2)))
        size = _GUI_INIT_RE.search(text)
        if size is not None:
            result.screen_size.setdefault("width", int(size.group(1)))
            result.screen_size.setdefault("height", int(size.group(2)))
        for axis in _SCREEN_SIZE_RE.finditer(text):
            result.screen_size.setdefault(axis.group(1), int(axis.group(2)))
        m = _CONFIG_STRING_RE.match(text)
        if m and m.group(1) not in result.config and _whole_enough(m, text):
            value = m.group(3) if m.group(3) is not None else m.group(4)
            result.config[m.group(1)] = value
        if _SEARCH_PREFIXES_RE.search(text):
            _read_search_prefixes(raw_lines, n, stripped, relname, result)
        if "config.auto_voice" in text:
            _read_auto_voice(raw_lines, n, stripped, relname, result)
        if "nvl_list_length" in text:
            _read_nvl_list_length(stripped, f"{relname}:{n + 1}", result)
        defined = read_audio_define(text)
        if defined is not None:
            result.audio_defs[defined[0]] = defined[1]
        if _DEFINE_CHAR_RE.match(stripped):
            line = _call_text(raw_lines, n)
            if store is not None and not line.startswith(("define", "$")):
                line = f"{store[0]}.{line}"
            _read_character(line, f"{relname}:{n + 1}", result)
        if "renpy.image" in text:
            _renpy_image(raw_lines, n, text, result)
        if "register_channel(" in text:
            channel = read_channel(_call_text(raw_lines, n))
            if channel is None:
                result.reports.append(Report(
                    f"{relname}:{n + 1}", text.strip(),
                    "register_channel with arguments that are not "
                    "literals: channel not read"))
            else:
                result.channels[channel.name] = channel


def _read_nvl_list_length(stripped: str, source: str,
                          result: FileParse) -> None:
    """Record an assignment to `config.nvl_list_length` (or the store's
    `nvl_list_length`): a literal number above 0 is the most lines an nvl
    run shows, `None` none; any other value is reported and read as
    none."""
    m = _NVL_LIST_LENGTH_RE.fullmatch(stripped)
    if m is None:
        return
    value = m.group(1)
    if value.isdigit() and int(value) > 0:
        result.nvl_list_length = (int(value), source)
        return
    if value != "None":
        result.reports.append(Report(source, stripped,
                                     NVL_LIST_LENGTH_UNREAD))
    result.nvl_list_length = (None, source)


def _read_search_prefixes(raw_lines: list[str], n: int, stripped: str,
                          relname: str, result: FileParse) -> None:
    """Record line ``n``'s literal list of strings assigned to
    `config.search_prefixes` (written over several lines or not); report
    any other line naming it, which the converter does not follow."""
    m = _SEARCH_PREFIXES_SET_RE.fullmatch(stripped)
    value = None
    if m is not None:
        whole = _SEARCH_PREFIXES_SET_RE.fullmatch(
            _continued(raw_lines, n, stripped)[0])
        try:
            value = ast.literal_eval((whole or m).group(1).strip())
        except (ValueError, SyntaxError, MemoryError, RecursionError):
            value = None
    if isinstance(value, (list, tuple)) and all(
            isinstance(v, str) for v in value):
        result.search_prefixes = list(value)
        return
    result.reports.append(Report(
        f"{relname}:{n + 1}", stripped,
        "config.search_prefixes not read (not a literal list of "
        "strings): per-language pictures are looked up with the "
        "prefixes of a literal one, else Ren'Py's default [\"\"]"))


def _read_auto_voice(raw_lines: list[str], n: int, stripped: str,
                     relname: str, result: FileParse) -> None:
    """Record line ``n``'s assignment to `config.auto_voice` (written
    over several lines or not), the last in the file winning; a line
    that only reads it is no assignment."""
    m = _AUTO_VOICE_SET_RE.fullmatch(stripped)
    if m is None:
        return
    whole = _AUTO_VOICE_SET_RE.fullmatch(_continued(raw_lines, n,
                                                    stripped)[0])
    text = (whole or m).group(1).strip()
    try:
        value = ast.literal_eval(text)
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        value = ...
    literal = value is None or isinstance(value, str)
    result.auto_voice = AutoVoiceSetting(
        value if isinstance(value, str) else None, literal,
        f"{relname}:{n + 1}", stripped)


# `renpy.image(` where a line's code calls it (docs/plan.md Phase 60 item
# 9n2).
_RENPY_IMAGE_RE = re.compile(r"(?<![\w.])renpy\.image\s*\(")


def _renpy_image(raw_lines: list[str], n: int, text: str,
                 result: FileParse) -> None:
    """Record a literal `renpy.image("name", d)` call on line ``n`` (in a
    `$` line or a Python block, over several lines too) as an `image`
    statement is recorded (docs/plan.md Phase 60 item 9n2): a name that
    is a string literal, or a tuple of them, and ``d`` a string literal
    (read as a displayable) or another expression kept verbatim. A call
    whose name is computed defines nothing the converter knows."""
    m = _RENPY_IMAGE_RE.search(text)
    if m is None:
        return
    line = _continued(raw_lines, n, text.strip())[0]
    m = _RENPY_IMAGE_RE.search(line)
    args = _call_arguments(line, m.end()) if m is not None else None
    if not args or len(args) != 2 or _KEYWORD_ARG_RE.fullmatch(args[0]):
        return
    head, value = args
    parts = ([head] if not head.startswith("(") else
             [a for a in (_call_arguments(head[1:] + ")", 0) or [])])
    words = [string_literal(part) for part in parts]
    if not words or None in words:
        return
    name = " ".join(" ".join(w for w in words if w).split())
    keyword = _KEYWORD_ARG_RE.fullmatch(value)
    if keyword is not None:
        value = keyword.group(2).strip()
    literal = string_literal(value)
    if name:
        result.image_defs[name] = (("file", literal) if literal is not None
                                   else ("expr", value))


def _scan_code(raw_lines: list[str], n: int, text: str, relname: str,
               result: FileParse) -> None:
    """Record a Python function's body (``def name(...):`` on line ``n``)
    as its lines joined, for kinetic_extract.flow's computed targets."""
    m = _DEF_RE.match(text.strip())
    if m is None:
        return
    indent = len(text) - len(text.lstrip(" \t"))
    block, _j = _gather_block(raw_lines, n + 1, indent)
    body = "\n".join(t for _l, t, _i in block)
    result.functions.setdefault(m.group(1), body)
    result.literals.update(code_literals(body))


def _read_character(line: str, source: str, result: FileParse) -> None:
    """Record a Character statement, in a block or not: `define`, `$` or
    an `init python` assignment (Phase 57 item 4c). A later one for the
    same variable replaces an earlier one, as running them would."""
    m = _DEFINE_CHAR_RE.match(line)
    var = define_var(m)
    result.character_defs[var] = (source, line)
    result.characters.pop(var, None)
    result.character_kinds.pop(var, None)
    named = character_name(line)
    if named is not None:
        result.characters[var] = named[1]
    else:
        kind = character_kind(line)
        if kind is not None:
            result.character_kinds[var] = kind


def _screen_event(events: list[Event], source: str, line: str) -> None:
    """A ``screen`` flow event for a `show screen`/`call screen` line."""
    name = screen_shown(line)
    if name is not None:
        events.append(Event("screen", source, text=line, flow=FlowStep(
            "screen", source, line, name)))


def _cutscene_events(result: FileParse, events: list[Event], code: str,
                     first: int, relname: str, line: str | None) -> None:
    """A video event for each `renpy.movie_cutscene` call ``code`` makes
    that plays (docs/plan.md Phase 61 item 14), a report for each that
    does not. ``first`` is the line number before the code's first line;
    ``line`` the statement reported (a `$` line), else each call's own
    line."""
    lines = code.splitlines()
    for got in cutscenes.read(code):
        source = f"{relname}:{first + got.line}"
        if isinstance(got, Cutscene):
            events.append(Event("video", source, asset=got.file,
                                cutscene=got))
        else:
            written = line if line is not None else (
                lines[got.line - 1].strip() if got.line <= len(lines)
                else cutscenes.NAME)
            result.reports.append(Report(source, written, got.reason))


def _audio_event(result: FileParse, events: list[Event], source: str,
                 line: str, read: AudioStatement | str | None) -> None:
    """Add an audio statement's event, or report why it is not read."""
    if isinstance(read, AudioStatement):
        events.append(Event("audio", source, cue=read))
    elif isinstance(read, str):
        result.reports.append(Report(source, line, read))


def statement_block(raw_lines: list[str], start: int,
                    indent: int) -> list[str]:
    """The lines of the block a statement at depth ``indent`` opens, from
    index ``start``: comments left out, their common indent removed."""
    lines = [(depth, strip_comment(raw_lines[n - 1]).rstrip())
             for n, _text, depth in _gather_block(raw_lines, start,
                                                  indent)[0]]
    least = min((depth for depth, _l in lines), default=0)
    return [text[least:] for _depth, text in lines]


def _hook_statement(raw_lines: list[str], i: int, line: str, indent: int,
                    relname: str, lineno: int, result: FileParse,
                    events: list[Event]) -> bool:
    """Ask the statement hook what the creator-defined statement ``line``
    (at ``lineno``, its block from index ``i``) shows (docs/plan.md Phase
    64 item 12): its lines, pictures, sounds and clears become the events
    a say, `show` or `scene`, `hide`, `play` and `nvl clear` statement
    make, where it stands (``counts``: its lines, its picture shows and
    hides, its sounds). False when the hook declines it (it is read
    from its definition, or reported, as without a hook); one it fails
    on is reported with why."""
    source = f"{relname}:{lineno}"
    hook = result.statement_hook
    name, rest = statement_hooks.split_statement(line,
                                                 result.creator_statements)
    block = statement_block(raw_lines, i, indent) if line.endswith(":") \
        else []
    got = statement_hooks.call(hook, name, rest, block, relname, lineno)
    if got is None:
        return False
    if isinstance(got, str):
        result.reports.append(Report(
            source, line, statement_hooks.failed_reason(hook, got)))
        return True
    result.hook_converted.append((source, _statement_events(
        got, source, line, result, events)))
    return True


def _read_statement(line: str, source: str, result: FileParse,
                    events: list[Event]) -> bool:
    """Read the creator-defined statement ``line`` from its definition
    (kinetic_extract.statement_reading; docs/plan.md Phase 68 item 15d):
    its events where it stands, or its report saying why it is not
    read. False when the project's readings do not know its name."""
    readings = result.statement_readings
    name, rest = statement_hooks.split_statement(line,
                                                 result.creator_statements)
    got = readings.read(name, rest) if name in readings.regs else None
    if got is None:
        return False
    if isinstance(got, str):
        result.reports.append(Report(source, line, got))
        return True
    result.read_converted.append((source, name, _statement_events(
        got, source, line, result, events)))
    return True


def _statement_events(got: list[Any], source: str, line: str,
                      result: FileParse, events: list[Event]
                      ) -> dict[str, int]:
    """Add the events a creator-defined statement makes (statement_hooks
    events, from the hook or its definition) as the say, `show` or
    `scene`, `hide`, `play` or `stop`, `nvl clear`, `pause` and `movie`
    statements make them; the counts of its lines, pictures, sounds,
    waits and videos."""
    counts = {"lines": 0, "pictures": 0, "sounds": 0, "waits": 0,
              "videos": 0}
    for event in got:
        if isinstance(event, statement_hooks.Line):
            events.append(Event(
                "dialogue", source, text=event.text, speaker=event.speaker,
                speaker_named=event.named, paragraph=counts["lines"],
                box=event.box, side=event.side if event.side == "out"
                else None, box_clear=event.clear))
            counts["lines"] += 1
        elif isinstance(event, statement_hooks.Hide):
            # As a `hide` statement: `hide x with t` is `with None`,
            # `hide x`, `with t`.
            hide = Event("hide", source, name=_name_tokens(event.image),
                         text=line)
            if event.with_ is not None:
                events.extend([Event("interact", source), hide,
                               with_event(source, event.with_)])
            else:
                events.append(hide)
            counts["pictures"] += 1
        elif isinstance(event, statement_hooks.Clear):
            events.append(Event("nvl-clear", source, name=event.box,
                                text=line))
        elif isinstance(event, statement_hooks.Show):
            rest = event.statement.split(" ", 1)[1]
            visual = _visual_event(source, rest, None)
            if event.scene:
                visual.scene = True
            add_visual(events, visual)
            counts["pictures"] += 1
        elif isinstance(event, statement_hooks.Pause):
            if event.seconds is None:
                events.append(Event("interact", source, text=line))
            else:
                events.append(Event("pause", source, text=line,
                                    delay=repr(event.seconds)))
            counts["waits"] += 1
        elif isinstance(event, statement_hooks.Video):
            events.append(Event("video", source, asset=event.file))
            counts["videos"] += 1
        else:
            _audio_event(result, events, source, event.statement,
                         read_statement(event.statement))
            counts["sounds"] += 1
    return counts


@dataclass(frozen=True)
class Registration:
    """What a `renpy.register_statement` call gives that shapes Ren'Py's
    translation blocks (docs/extracting.md, "Translations"; Ren'Py's
    ``renpy/statements.py`` ``register``, ``renpy/translation/
    __init__.py`` ``Restructurer.callback``)."""

    # `translatable=True`: the statement joins the say statement after
    # it in one translation block, its line hashed into the identifier.
    translatable: bool = False
    # `post_execute`/`post_label`: Ren'Py puts a PostUserStatement, not
    # translatable, after it, which ends its block there.
    post: bool = False
    # `init=True`: an Init wraps it, so it is a block of its own.
    init: bool = False
    # `block="script"`/`"script-possible"`: its block is script, whose
    # say statements Ren'Py gives identifiers too, before its own.
    script_block: bool = False


def statement_registrations(text: str) -> dict[str, Registration]:
    """The names a script registers with `renpy.register_statement`, each
    with the arguments that shape Ren'Py's translation blocks
    (Registration; docs/plan.md Phase 64 items 12 and 12b), the say
    statement's as SAY_STATEMENT. A name registered twice is as its last
    call registers it, as in Ren'Py."""
    raw_lines = parser_lines(text)
    names: dict[str, Registration] = {}
    for n, raw in enumerate(raw_lines):
        if "register_statement(" in raw:
            call = _call_text(raw_lines, n)
            m = _REGISTER_STATEMENT_RE.search(call)
            if m:
                rest = call[m.end():]
                names[m.group(1)] = Registration(
                    bool(_TRANSLATABLE_RE.search(rest)),
                    bool(_POST_RE.search(rest)),
                    bool(_INIT_TRUE_RE.search(rest)),
                    bool(_SCRIPT_BLOCK_RE.search(rest)))
    return names


def creator_statement_names(text: str) -> set[str]:
    """The names a script registers with `renpy.register_statement`, but
    the say statement's (SAY_STATEMENT): its lines are still read as
    say statements."""
    return set(statement_registrations(text)) - {SAY_STATEMENT}


def label_parameters(text: str) -> list[conditions.Param]:
    """A label's parameter list ``text`` as conditions.Param, in order:
    each name, its default when that is a literal (else UNKNOWN, and
    UNKNOWN for none), and whether a positional argument binds it."""
    try:
        args = ast.parse(f"def f({text}): pass").body[0].args
    except (SyntaxError, ValueError, IndexError, AttributeError):
        return [conditions.Param(name, conditions.UNKNOWN, False)
                for name in _parameters(text)]
    positional = args.posonlyargs + args.args
    defaults = [None] * (len(positional) - len(args.defaults)) \
        + list(args.defaults)
    out = [conditions.Param(a.arg, conditions.literal_node(d), True)
           for a, d in zip(positional, defaults)]
    out += [conditions.Param(a.arg, conditions.literal_node(d), False)
            for a, d in zip(args.kwonlyargs, args.kw_defaults)]
    out += [conditions.Param(a.arg, conditions.UNKNOWN, False)
            for a in (args.vararg, args.kwarg) if a is not None]
    return out


def _scan_labels(raw_lines: list[str], relname: str,
                 result: "FileParse | None" = None) -> list[str | None]:
    """Each line's global label (None outside labels), and into
    ``result`` the labels' parameters and the `call`/`jump` sites of
    literal labels (FileParse.label_params, call_sites; item 9k)."""
    scopes: list[str | None] = []
    scope: str | None = None
    py_indent: int | None = None
    for n, raw in enumerate(raw_lines):
        text = strip_comment(raw)
        stripped = text.strip()
        indent = len(text) - len(text.lstrip(" \t"))
        if stripped and py_indent is not None and indent <= py_indent:
            py_indent = None
        if stripped and indent == 0:
            m = _LABEL_FULL_RE.match(stripped)
            scope = (full_label(m.group(1), scope).split(".")[0]
                     if m else None)
        scopes.append(scope)
        if not stripped or result is None or py_indent is not None:
            continue
        if _PY_BLOCK_RE.fullmatch(stripped):
            py_indent = indent
            continue
        source = f"{relname}:{n + 1}"
        m = _LABEL_PARAMS_RE.fullmatch(stripped)
        if m:
            result.label_params[full_label(m.group(1), scope)] = \
                label_parameters(m.group(2))
            continue
        m = _FLOW_SITE_RE.fullmatch(stripped)
        if m and m.group(2) not in ("expression", "screen"):
            result.call_sites.append((full_label(m.group(2), scope),
                                      m.group(3), source))
    return scopes


def call_arguments(statement: str) -> str | None:
    """The argument list of a `call label(...)` statement, None without
    one."""
    m = _FLOW_SITE_RE.fullmatch(statement.strip())
    return m.group(3) if m else None


def _parameters(text: str) -> list[str]:
    """The names a label's parameter list ``text`` binds (`n`, `mood="x"`,
    `*args`, `**kw`)."""
    try:
        args = ast.parse(f"def f({text}): pass").body[0].args
    except (SyntaxError, ValueError, IndexError, AttributeError):
        return re.findall(r"(?:^|,)\s*\**([A-Za-z_]\w*)", text)
    every = args.posonlyargs + args.args + args.kwonlyargs
    every += [a for a in (args.vararg, args.kwarg) if a is not None]
    return [a.arg for a in every]


def _keywords(text: str) -> list[str]:
    """The keyword arguments' names of a call's argument list ``text``."""
    try:
        call = ast.parse(f"f({text})", mode="eval").body
    except (SyntaxError, ValueError):
        return re.findall(r"(?:^|,)\s*([A-Za-z_]\w*)\s*=(?!=)", text)
    return [k.arg for k in getattr(call, "keywords", []) if k.arg]


def _names_read(text: str) -> list[str]:
    """The variables a test ``text`` reads (not the functions it calls;
    `store.x` is `x`)."""
    try:
        node = ast.parse(text.strip(), mode="eval")
    except (SyntaxError, ValueError):
        return []
    called = {id(n.func) for n in ast.walk(node) if isinstance(n, ast.Call)}
    out: list[str] = []
    for n in ast.walk(node):
        if id(n) in called:
            continue
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) \
                and n.value.id == "store":
            out.append(n.attr)
        elif isinstance(n, ast.Name) and n.id != "store":
            out.append(n.id)
    return list(dict.fromkeys(out))


def _clip(code: str, limit: int) -> str:
    """A line of code cut for a note, with an ellipsis: not shown text,
    so cut where it falls (conditions.fit keeps a text's tags whole)."""
    return code if len(code) <= limit else code[:limit - 1] + "…"


def _scan_assignments(raw_lines: list[str], relname: str
                      ) -> list[conditions.Assignment]:
    """Every place the script sets a plain variable, for the `if` chain
    reader (kinetic_extract.conditions): `$ x = ...` (``=``, ``+=``,
    ``-=``; another is ``operator``; in an `init:` block a `$ x =` is a
    ``define``), `default`/`define x = ...`, and as ``python`` an
    assignment in a Python block (`python:`, `init python:`, functions in
    them; not a `class` body's attributes or a name a function sets
    without declaring it `global`, item 9p2), and the places item 9k
    names that the converter does not read (conditions.UNREAD_OPS): a
    label's parameters, a call's keyword arguments, loop variables (a
    `while` test's names, Python's `for` targets), `$ a, b = ...`,
    `setattr(store, ...)`, another operator, and a screen's `SetVariable`,
    `ToggleVariable`, `SetField(store, ...)`, `ToggleField(store, ...)` or
    input value. A collection's changes in place (`$ flags["met"] = True`,
    `flags.update(...)`, `del flags[...]`, a screen's `SetDict`) are filed
    under its name and conditions.ITEMS (item 9p2)."""
    out: list[conditions.Assignment] = []
    py_indent: int | None = None
    init_indent: int | None = None
    # A `class` body in a Python block: its names are the class's
    # attributes, not story variables (docs/plan.md Phase 60 item 9p2).
    class_indent: int | None = None
    # The functions a Python block's line is inside, innermost last, each
    # with the names it declares `global`: any other name it sets is its
    # own, not a story variable (item 9p2).
    defs: list[tuple[int, set[str]]] = []
    for n, raw in enumerate(raw_lines):
        text = strip_comment(raw)
        stripped = text.strip()
        if not stripped:
            continue
        indent = len(text) - len(text.lstrip(" \t"))
        if py_indent is not None and indent <= py_indent:
            py_indent = None
        while defs and (py_indent is None or indent <= defs[-1][0]):
            defs.pop()
        if class_indent is not None and (py_indent is None
                                         or indent <= class_indent):
            class_indent = None
        if init_indent is not None and indent <= init_indent:
            init_indent = None
        source = f"{relname}:{n + 1}"
        for m in _ACTION_SET_RE.finditer(stripped):
            # An input bound to the variable (`input value
            # VariableInputValue("x")`) starts with its value, which a
            # reader pressing Enter keeps (kinetic_extract.values).
            out.append(conditions.Assignment(
                m.group(3), "screen",
                "input" if m.group(1) or m.group(2) else "", source))
        for m in _SETATTR_RE.finditer(stripped):
            out.append(conditions.Assignment(m.group(1), "python", "",
                                             source))
        # A collection changed in place, filed under its name and
        # conditions.ITEMS (item 9p2): read when it sets a part by literal
        # keys to a literal. Each holds the statement whole, over the
        # lines its brackets run onto (Phase 64 item 14b: a dict of
        # Characters filled at init).
        items = conditions.ITEMS
        m = _ITEM_SET_RE.match(stripped)
        changed = [c.group(1) for c in _ITEM_CHANGE_RE.finditer(stripped)]
        d = _ITEM_DEL_RE.match(stripped)
        if d:
            changed.append(d.group(1))
        whole = _continued(raw_lines, n, stripped, 5000)[0] \
            if m or changed else stripped
        if m:
            op = m.group(2) if m.group(2) in ("=", "+=", "-=") \
                else "operator"
            out.append(conditions.Assignment(
                m.group(1) + items, op, whole.lstrip("$").strip(),
                source))
        for var in changed:
            out.append(conditions.Assignment(var + items, "operator",
                                             whole.lstrip("$").strip(),
                                             source))
        for m in _ITEM_ACTION_RE.finditer(stripped):
            out.append(conditions.Assignment(m.group(1) + items, "screen",
                                             "", source))
        m = _WHILE_RE.fullmatch(stripped)
        if m:
            for var in _names_read(m.group(1)):
                out.append(conditions.Assignment(
                    var, "loop", _clip(stripped, 60), source))
        if py_indent is not None and class_indent is not None:
            continue
        if py_indent is not None:
            if _CLASS_RE.match(stripped):
                class_indent = indent
                continue
            if _DEF_RE.match(stripped):
                defs.append((indent, set()))
                continue
            m = _GLOBAL_RE.fullmatch(stripped)
            if m and defs:
                defs[-1][1].update(re.findall(r"[A-Za-z_]\w*", m.group(1)))
                continue

            def story(var: str, line: str) -> bool:
                """Whether a function's line sets a story variable: one
                it declares `global`, or `store.x`."""
                return not defs or var in defs[-1][1] \
                    or line.startswith("store.")
            m = _FOR_RE.match(stripped)
            if m:
                for var in re.findall(r"[A-Za-z_]\w*", m.group(1)):
                    if story(var, ""):
                        out.append(conditions.Assignment(
                            var, "loop", _clip(stripped, 60), source))
            m = _PY_SET_RE.match(stripped)
            if m and story(m.group(1), stripped):
                out.append(conditions.Assignment(m.group(1), "python",
                                                 stripped, source))
            continue
        m = _LABEL_PARAMS_RE.fullmatch(stripped)
        if m:
            for var in _parameters(m.group(2)):
                out.append(conditions.Assignment(var, "parameter",
                                                 m.group(1), source))
            continue
        m = _CALL_ARGS_RE.fullmatch(stripped)
        if m:
            for var in _keywords(m.group(2)):
                out.append(conditions.Assignment(var, "argument",
                                                 m.group(1), source))
            continue
        m = _UNPACK_RE.match(stripped)
        if m:
            for var in m.group(1).split(","):
                out.append(conditions.Assignment(
                    var.strip().rpartition(".")[2], "unpack", stripped,
                    source))
            continue
        if _PY_BLOCK_RE.fullmatch(stripped):
            py_indent = indent
            continue
        if _INIT_BLOCK_RE.fullmatch(stripped):
            init_indent = indent
            continue
        m = _STORE_DECL_RE.fullmatch(stripped)
        if m:
            whole = _STORE_DECL_RE.fullmatch(
                _continued(raw_lines, n, stripped, 5000)[0]) or m
            op = m.group(1) if m.group(3) == "=" else "operator"
            out.append(conditions.Assignment(m.group(2), op, whole.group(4),
                                             source))
            continue
        m = _DOLLAR_SET_RE.fullmatch(stripped)
        if m:
            whole = _DOLLAR_SET_RE.fullmatch(
                _continued(raw_lines, n, stripped, 5000)[0]) or m
            op = m.group(2) if m.group(2) in ("=", "+=", "-=") \
                else "operator"
            if op == "=" and init_indent is not None:
                op = "define"
            out.append(conditions.Assignment(m.group(1), op, whole.group(3),
                                             source))
    scopes = _scan_labels(raw_lines, relname)
    return [replace(a, scope=scopes[int(a.source.rpartition(":")[2]) - 1])
            for a in out]


# What may stand around a dictionary's name where nothing is handed on
# what could change it: a part of it, one of its own methods that only
# read (a method that changes it is in _ITEM_CHANGE_RE), a line that sets
# it (scanned), a keyword's name; a test of it, a loop over it, a built-in
# that reads it.
_HELD_AFTER_RE = re.compile(
    r"\s*(?:\[|=(?!=)|\.(?:get|keys|values|items|copy|has_key|append|extend|"
    r"insert|pop|popitem|remove|clear|update|setdefault|sort|reverse|add|"
    r"discard|difference_update|intersection_update|"
    r"symmetric_difference_update)\s*\()")
_HELD_BEFORE_RE = re.compile(
    r"(?:\b(?:in|not|if|elif|while|global)"
    r"|\b(?:len|bool|str|repr|sorted|list|dict|set|tuple|any|all)\(|[=!]="
    r"|\b(?:SetDict|ToggleDict)\s*\(|^(?:if|elif|while)\b.*\b(?:and|or))\s*$")
_SHOWN_RE = re.compile(
    r"(?:scene|hide|image|play|queue|stop|voice|with|show(?!\s+screen))\b")


def _scan_held(raw_lines: list[str], relname: str, names: set[str]
               ) -> list[conditions.Assignment]:
    """The lines that use one of the dictionaries ``names`` whole, so that
    code the converter does not follow may change it (`$ save(flags)`, `$
    old = flags`, `use board(flags)`), filed under its name and
    conditions.HELD (docs/plan.md Phase 69 item 5b)."""
    if not names:
        return []
    word = re.compile(r"(?<![\w.])(?:(?:renpy\.)?store\.)?("
                      + "|".join(map(re.escape, sorted(names))) + r")\b")
    out: list[conditions.Assignment] = []
    for n, raw in enumerate(raw_lines):
        if not word.search(raw):
            continue
        text = _STRING_RE.sub('""', strip_comment(raw).strip())
        if _SHOWN_RE.match(text):
            continue
        for m in word.finditer(text):
            if not _HELD_AFTER_RE.match(text, m.end()) \
                    and not _HELD_BEFORE_RE.search(text[:m.start()]):
                out.append(conditions.Assignment(
                    m.group(1) + conditions.HELD, "held", "",
                    f"{relname}:{n + 1}"))
    scopes = _scan_labels(raw_lines, relname) if out else []
    return [replace(a, scope=scopes[int(a.source.rpartition(":")[2]) - 1])
            for a in out]


def _scan_attribute_sets(raw_lines: list[str], relname: str
                         ) -> list[conditions.Assignment]:
    """Every place a line sets a dotted name (FileParse.attribute_sets):
    a `$` or Python line's target (``op`` its operator, ``value`` what it
    sets), a screen's `SetField`/`ToggleField`/`FieldInputValue` on an
    object or a dotted `SetVariable`/`ToggleVariable`/`VariableInputValue`
    (``screen``, ``value`` "input" for an input bound to the name), and
    `setattr(obj, "x", ...)` (``python``). `store.x` is the plain name
    `x`, which _scan_assignments reads."""
    out: list[conditions.Assignment] = []
    for n, raw in enumerate(raw_lines):
        stripped = strip_comment(raw).strip()
        if "." not in stripped:
            continue
        source = f"{relname}:{n + 1}"
        m = _ATTR_SET_RE.match(stripped)
        if m and not stripped.startswith(("define ", "default ")):
            whole = _ATTR_SET_RE.match(
                _continued(raw_lines, n, stripped, 5000)[0]) or m
            op = m.group(2) if m.group(2) in ("=", "+=", "-=") \
                else "operator"
            out.append(conditions.Assignment(
                m.group(1), op, whole.string[whole.end():].strip(), source))
        for m in _ATTR_ACTION_RE.finditer(stripped):
            field_input, holder, var_input, setattr_on, name = m.groups()
            obj = holder or setattr_on
            if obj is not None:
                if obj == "store":
                    continue
                name = f"{obj}.{name}"
            elif "." not in name:
                continue
            out.append(conditions.Assignment(
                name, "python" if setattr_on else "screen",
                "input" if field_input or var_input else "", source))
    scopes = _scan_labels(raw_lines, relname)
    return [replace(a, scope=scopes[int(a.source.rpartition(":")[2]) - 1])
            for a in out]


# A Python block whose top-level names are the store's, run at init:
# `init python:`, `init -2 python:`, `python early:` (not `hide` or `in`).
_STORE_PY_RE = re.compile(
    r"(?:init\s+(?:[+-]?\d+\s+)?python|python\s+early)\s*:")
_DEF_OR_CLASS_RE = re.compile(r"(def|class)\s+([A-Za-z_]\w*)\b")
# An attribute written in a line (FileParse.attr_writes), its holder as
# written: `x.name = ...`, `a.b.c += ...`, `xs[0].name = ...`.
_ATTR_WRITE_RE = re.compile(
    r"([A-Za-z_][\w.]*(?:\[[^\]\n]*\])*)\.([A-Za-z_]\w*)\s*"
    + _SET_OPS)
_FIELD_WRITE_RE = re.compile(
    r"\b(?:SetField|ToggleField|FieldInputValue|FieldValue|setattr)\s*\(\s*"
    r"([^,()]+?)\s*,\s*(?:([\"'])([A-Za-z_]\w*)\2)?")
_DYNAMIC_ATTR_RE = re.compile(r"__dict__|\bvars\s*\(|__setattr__")


def _scan_py_defs(raw_lines: list[str], relname: str) -> list[PyDef]:
    """The functions and classes the store's Python blocks define at
    their top level (FileParse.py_defs): an `init python` block's (or
    `python early`, or a `python:` block in an `init:` block)."""
    out: list[PyDef] = []
    init_indent: int | None = None
    n = 0
    while n < len(raw_lines):
        text = strip_comment(raw_lines[n])
        stripped = text.strip()
        indent = len(text) - len(text.lstrip(" \t"))
        n += 1
        if not stripped:
            continue
        if init_indent is not None and indent <= init_indent:
            init_indent = None
        if _INIT_BLOCK_RE.fullmatch(stripped):
            init_indent = indent
            continue
        if not (_STORE_PY_RE.fullmatch(stripped)
                or (init_indent is not None
                    and _PYTHON_BLOCK_RE.fullmatch(stripped))):
            continue
        block, end = _gather_block(raw_lines, n, indent)
        if not block:
            continue
        base = block[0][2]
        decorated = False
        k = 0
        while k < len(block):
            lineno, content, depth = block[k]
            k += 1
            if depth != base:
                continue
            if content.startswith("@"):
                decorated = True
                continue
            m = _DEF_OR_CLASS_RE.match(content)
            if m is None:
                decorated = False
                continue
            last = lineno
            while k < len(block) and block[k][2] > base:
                last = block[k][0]
                k += 1
            lines = raw_lines[lineno - 1:last]
            out.append(PyDef(m.group(1), m.group(2), _dedent("\n".join(
                strip_comment(line) for line in lines)), lineno,
                f"{relname}:{lineno}", decorated))
            decorated = False
        n = end
    return out


def function_references(raw_lines: list[str], names: set[str]
                        ) -> dict[str, int]:
    """How often each of ``names`` is written in the lines (not after a
    `.`, nor as a `def` line's name): calls, a callback set, a screen's
    `Function(name)`, a string naming it (FileParse.function_refs)."""
    out: dict[str, int] = {}
    if not names:
        return out
    pattern = re.compile(r"(?<![\w.])(" + "|".join(
        sorted(map(re.escape, names), key=len, reverse=True)) + r")\b")
    for raw in raw_lines:
        if not raw.strip():
            continue
        for m in pattern.finditer(raw):
            if re.search(r"\bdef\s+$", raw[:m.start()]):
                continue
            out[m.group(1)] = out.get(m.group(1), 0) + 1
    return out


# A function that takes any keyword, and a call with one or more.
_ANY_KEYWORD_RE = re.compile(r"\bdef\s+(\w+)\s*\([^#]*\*\*\s*\w+")
_KEYWORD_RE = re.compile(r"[(,]\s*([A-Za-z_]\w*)\s*=(?!=)")
# A persistent field set by a name that is not written there.
_FIELD_BY_NAME_RE = re.compile(
    r"\bsetattr\s*\(\s*(?:store\s*\.\s*)?persistent\s*,\s*[^\"'\s]"
    r"|\bpersistent\s*\.\s*__dict__|\bvars\s*\(\s*persistent\b")
_CALLED_RE = re.compile(r"\b([A-Za-z_]\w*)\s*\(")


def _scan_name_sets(raw_lines: list[str], relname: str
                    ) -> conditions.NameSets:
    """Where Python or a screen sets variables by their names
    (FileParse.name_sets)."""
    out = conditions.NameSets()
    for n, raw in enumerate(raw_lines):
        if '"' not in raw and "'" not in raw and "(" not in raw \
                and "[" not in raw:
            continue
        text = strip_comment(raw)
        out.quoted.update(_QUOTED_NAME_RE.findall(
            _NAME_USED_RE.sub("", text)))
        source = f"{relname}:{n + 1}"
        if "(" in text and ("=" in text or "**" in text
                            or text.rstrip().endswith("(")):
            whole = text if text.count("(") <= text.count(")") else \
                _continued(raw_lines, n, text.strip(), 5000)[0]
            out.any_keyword.update(_ANY_KEYWORD_RE.findall(whole))
            if names := _KEYWORD_RE.findall(whole):
                for function in _CALLED_RE.findall(whole):
                    out.keywords.setdefault(function, set()).update(names)
        if "persistent" in text and _FIELD_BY_NAME_RE.search(text):
            out.fields = out.fields or source
        for m in _WALRUS_RE.finditer(text):
            out.written.setdefault(m.group(1), source)
        if _ANY_SET_RE.search(text):
            out.built = out.built or source
        for m in (*_NAME_SET_RE.finditer(text),
                  *_GLOBALS_SET_RE.finditer(text)):
            name = m.group(1).strip().replace("\\", "")
            written = _QUOTED_NAME_RE.fullmatch(name)
            if written:
                if not _ACTION_SET_RE.match(text, m.start()) \
                        and not _SETATTR_RE.match(text, m.start()):
                    out.written.setdefault(written.group(1), source)
            elif re.fullmatch(r"[\w.]+", name) \
                    and not m.group(0).endswith("("):
                out.handed = out.handed or source
            elif not re.fullmatch(r"""["'][\w.]*["']""", name):
                out.built = out.built or source
    return out


def _scan_attr_writes(raw_lines: list[str], relname: str
                      ) -> tuple[list[tuple[str, str, str]], list[str]]:
    """Every attribute a line writes and the lines writing ones the
    converter cannot name (FileParse.attr_writes, dynamic_attrs)."""
    writes: list[tuple[str, str, str]] = []
    dynamic: list[str] = []
    for n, raw in enumerate(raw_lines):
        if "." not in raw and "(" not in raw:
            continue
        source = f"{relname}:{n + 1}"
        for m in _ATTR_WRITE_RE.finditer(raw):
            writes.append((m.group(1), m.group(2), source))
        for m in _FIELD_WRITE_RE.finditer(raw):
            if m.group(3) is None:
                dynamic.append(source)
            else:
                writes.append((m.group(1).strip(), m.group(3), source))
        if _DYNAMIC_ATTR_RE.search(raw):
            dynamic.append(source)
    return writes, dynamic


def parse_file(text: str, relname: str,
               creator_statements: set[str] = frozenset(),
               variables: dict[str, list[conditions.Assignment]]
               | None = None,
               function_refs: dict[str, int] | None = None,
               screen_choices: dict[str, screen_mod.Screen | str]
               | None = None,
               statement_hook: Any = None,
               settled: dict[str, settings.Setting] | None = None,
               answers: dict[int, str] | None = None,
               folds: FileFolds | None = None,
               statement_readings: Any = None,
               chain_variables: dict[str, list[conditions.Assignment]]
               | None = None
               ) -> FileParse:
    """Parse one .rpy source; never raises on unknown statements.
    ``creator_statements`` are statement names other files register;
    ``variables`` every assignment of the project by variable (default:
    this file's own), which an `if` chain is read by; ``function_refs``
    how often the project names each store function (FileParse.
    function_refs; default: this file's own count); ``screen_choices``
    the project's screens read as choices (default: this file's own);
    ``statement_hook`` the `--statement-hook` (statement_hooks.
    StatementHook) asked what each creator-defined statement shows;
    ``settled`` the project's settled settings (kinetic_extract.settings),
    whose chains are read as the story runs them; ``answers`` the menus
    the hints file answers, by line, each read as its choice,
    ``folds`` the hints file's other folds (FileFolds), and
    ``statement_readings`` the project's creator-defined statements read
    from their definitions (statement_reading.Readings), for those the
    hook does not convert; ``chain_variables`` is ``variables`` with the
    persistent fields the story sets (conditions.with_fields; default:
    this file's own)."""
    result = FileParse(relname=relname,
                       creator_statements=set(creator_statements),
                       statement_hook=statement_hook,
                       statement_readings=statement_readings,
                       settled=settled or {})
    replay_notes: list[tuple[int, str, str]] = []
    folded: dict[int, str] = {}
    raw_lines = parser_lines(text, replay_notes, settled, folded, answers,
                             folds=folds)
    result.lines = raw_lines
    result.assignment_scan = _scan_assignments(raw_lines, relname)
    result.name_sets = _scan_name_sets(raw_lines, relname)
    result.attribute_sets = _scan_attribute_sets(raw_lines, relname)
    result.py_defs = _scan_py_defs(raw_lines, relname)
    result.attr_writes, result.dynamic_attrs = _scan_attr_writes(
        raw_lines, relname)
    result.function_refs = (function_refs if function_refs is not None
                            else function_references(
                                raw_lines, {d.name for d in result.py_defs
                                            if d.kind == "def"}))
    _scan_labels(raw_lines, relname, result)
    result.screen_choices = (screen_choices if screen_choices is not None
                             else _scan_screens(raw_lines, relname))
    result.known_variables = (variables if variables is not None else
                              conditions.by_variable(result.assignment_scan))
    dicts = conditions.dict_names(result.known_variables)
    held = _scan_held(raw_lines, relname, dicts)
    result.assignment_scan += held
    if variables is None:
        result.known_variables.update(conditions.by_variable(held))
    result.chain_variables = (
        chain_variables if chain_variables is not None else
        conditions.with_fields(result.known_variables, result.attribute_sets))
    _scan_settings(raw_lines, relname, result)
    result.story_reports_from = len(result.reports)
    # What _fold_runtime did, among the walk's reports: dropped with the
    # rest of a label the walk does not reach.
    result.reports.extend(Report(f"{relname}:{n}", statement, reason)
                          for n, statement, reason in replay_notes)
    result.creator_statements |= creator_statement_names(text)
    # The say statements as written: only _fold_runtime blanks any.
    result.say_lines = say_lines(
        story_lines(text) if replay_notes else raw_lines, raw_lines,
        relname, result.creator_statements, result.arm_heads, folded)

    _scan_lines(raw_lines, 0, len(raw_lines), relname, result,
                result.events, None, None)
    # The arms never taken whose labels the story may jump to, each after
    # what ends the lines before it (_labels_aside).
    for start, stop, label, holder in result.asides:
        source = f"{relname}:{start}"
        result.events.append(Event(
            "return", source, text="return",
            flow=FlowStep("return", source, "return")))
        _scan_lines(raw_lines, start, stop, relname, result, result.events,
                    label, holder)
    return result


def _scan_lines(raw_lines: list[str], start: int, stop: int, relname: str,
                result: FileParse, events: list[Event],
                cur_label: str | None, cur_global: str | None) -> None:
    """The statement walk over ``raw_lines[start:stop]``: its events go to
    ``events`` (the file's stream, or a menu choice block's own list),
    its reports, menus and definitions to ``result``. ``cur_label`` is the
    label whose body the lines are in, ``cur_global`` the global label
    local ones belong to."""
    skip_indent: int | None = None  # depth of the line that opened a block
    skip_opener = ""                # that line's keyword
    # The skipped block is an `init:` or `init N:` block, whose `image`
    # statements are read (docs/plan.md Phase 60 item 9n), and the depth
    # of its first line, where they stand.
    skip_init = False
    init_top: int | None = None
    # The skipped block is a `python:` block of the story's flow, whose
    # `renpy.movie_cutscene` calls were read.
    skip_read = False
    # The skipped block is a `python hide:` or `python in x:` block, which
    # runs where the story stands, unlike an `init python` or `python
    # early` block's code: its opening line, else None.
    skip_flow_python: str | None = None
    i = start
    while i < stop:
        raw = raw_lines[i]
        lineno = i + 1
        i += 1
        content = strip_comment(raw)
        if not content.strip():
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        line = content.strip()
        source = f"{relname}:{lineno}"
        if skip_indent is not None:
            if indent > skip_indent:
                if skip_init:
                    init_top = indent if init_top is None else init_top
                    if indent == init_top and statement_word(line) == "image":
                        # An ATL block under it is read with it; the
                        # init block's skip covers any other.
                        i, _opens = _image_statement(
                            raw_lines, i, line,
                            line[len("image"):].strip(), indent, relname,
                            source, result)
                        continue
                    if indent == init_top \
                            and statement_word(line) == "layeredimage":
                        i = _layeredimage_statement(
                            raw_lines, i,
                            line[len("layeredimage"):].strip(), indent,
                            relname, source, result)
                        continue
                    if indent == init_top \
                            and statement_word(line) == "transform":
                        i = _transform_statement(raw_lines, i, line, indent,
                                                 source, result)
                        continue
                if mentions_audio(line):
                    result.reports.append(Report(
                        source, line,
                        SKIPPED_AUDIO.format(opener=skip_opener)))
                if cutscenes.mentions(line) and not skip_read:
                    # A `python:` block of the story's flow read its own
                    # (docs/plan.md Phase 61 item 14).
                    result.reports.append(Report(
                        source, line,
                        cutscenes.SKIPPED.format(opener=skip_opener)))
                if skip_flow_python is not None and not skip_read and (
                        called := _TRANSITION_MENTION_RE.search(line)):
                    # A `python:` block of the story's flow read its own
                    # (docs/plan.md Phase 65 item 12b); an init block's
                    # calls are in functions run from elsewhere.
                    result.reports.append(Report(
                        source, line, TRANSITION_SKIPPED.format(
                            name=f"renpy.{called.group(1)}",
                            opener=skip_flow_python)))
                continue
            skip_indent = None
            skip_read = False
        line = init_screen(line)
        keyword = statement_word(line)
        rest = line[len(keyword):].strip()
        if rest.startswith(":"):
            rest = rest[1:].strip()

        def open_block() -> None:
            nonlocal skip_indent, skip_opener, skip_init, init_top
            nonlocal skip_flow_python
            if line.endswith(":"):
                skip_indent = indent
                skip_opener = keyword
                skip_init = bool(_INIT_BLOCK_RE.fullmatch(line))
                init_top = None
                skip_flow_python = " ".join(line[:-1].split()) if (
                    keyword == "python"
                    and not _PYTHON_EARLY_RE.match(line)) else None

        if _is_creator_statement(line, result.creator_statements):
            done = result.statement_hook is not None and _hook_statement(
                raw_lines, i, line, indent, relname, lineno, result, events)
            if not done and result.statement_readings is not None:
                done = _read_statement(line, source, result, events)
            if not done:
                result.reports.append(Report(source, line,
                                             CREATOR_STATEMENT))
            open_block()
            continue

        if keyword == "define":
            if _DEFINE_CHAR_RE.match(line):
                # A Character call may run over several lines; they are
                # not statements of their own. _scan_settings read it.
                line, i = _continued(raw_lines, lineno - 1, line)
            elif _SIMPLE_DEFINE_RE.match(line):
                line, i = _continued(raw_lines, lineno - 1, line)
                m = _SIMPLE_DEFINE_RE.match(line)
                result.simple_defines[m.group(1)] = m.group(2).strip()
            # other defines: skipped silently
            continue
        if line.startswith("$"):
            # A call may run over several lines (a playlist, a
            # Character); they are not statements of their own.
            line, i = _continued(raw_lines, lineno - 1, line)
            if _NVL_CLEAR_CALL_RE.fullmatch(line):
                events.append(Event("nvl-clear", source, text=line))
                continue
            if _PAUSE_CALL_RE.fullmatch(line):
                delay, hard = pause_call(line[1:])
                events.append(Event("interact" if delay is None else "pause",
                                    source, text=line, delay=delay,
                                    hard=hard))
                continue
            if _SCREEN_CALL_RE.fullmatch(line):
                # A wait the walk does not lay out (no `interact`, which
                # the flow's checks read): the timeline keeps the picture
                # change before it.
                events.append(Event("wait", source, text=line))
            step = flow_statement(line, source, cur_global)
            if isinstance(step, FlowStep):
                events.append(Event(step.kind, source, text=line,
                                           flow=step))
                continue
            transition_call = _transition_call(line)
            if transition_call is not None:
                # `renpy.with_statement(x)` is `with x`; `renpy.
                # transition(x)` runs x at the next interaction
                # (docs/plan.md Phase 65 item 12).
                expr, deferred, why = transition_call
                if why is not None:
                    result.reports.append(Report(source, line, why))
                elif expr is not None:
                    events.append(with_event(source, expr, deferred))
                continue
            _cutscene_events(result, events, line[1:], lineno - 1, relname,
                             line)
            assigned = _DOLLAR_SET_RE.fullmatch(line)
            if assigned and events is result.events:
                # Where label flow sets a variable, for the walk order of
                # an if chain's initial value (docs/plan.md Phase 60 item
                # 6c) and the values shown in text (item 9q); the walk
                # itself passes over it.
                events.append(Event("set", source, name=assigned.group(1),
                                    text=line))
            elif _DOLLAR_ASSIGN_RE.match(line):
                # Any other line that sets a value, in a block or a dotted
                # name: only the values shown in text read it (item 9q).
                events.append(Event("assign", source, text=line))
            elif _DOLLAR_CALL_RE.fullmatch(line):
                # A call of the game's own function, which may set what
                # the story shows (item 9q2): only the values read it.
                events.append(Event("assign", source, text=line))
            elif _DOLLAR_METHOD_RE.fullmatch(line):
                result.method_calls.append(line)
                changed = _DICT_CHANGE_RE.fullmatch(line)
                if _LIST_CHANGE_RE.fullmatch(line) or changed \
                        and conditions.is_dict(
                            changed.group(1), result.known_variables):
                    # A pool changed in place (`$ tales_left.remove(tale)`):
                    # the hubs follow it (docs/plan.md Phase 68 item 11);
                    # a dictionary whose parts a test may read (Phase 69
                    # item 5b).
                    events.append(Event("assign", source, text=line))
            _audio_event(result, events, source, line, read_python(line))
            continue
        if keyword == "default":
            continue
        if keyword == "with" and rest:
            events.append(with_event(source, rest))
            continue
        if keyword == "pause":
            # `pause N` is `renpy.pause(N)` (Ren'Py's 000statements.rpy):
            # a timed pause (docs/plan.md Phase 66 item 3).
            events.append(Event("pause" if rest else "interact", source,
                                text=line, delay=rest or None))
            continue
        if keyword == "return":
            events.append(Event(
                "return", source, text=line,
                flow=FlowStep("return", source, line)))
            continue
        if keyword in _QUIET_STATEMENT_KEYWORDS:
            continue
        if line == "pass":
            # Python's no-op, written where a block needs a line (a label
            # body, an `if` arm, a choice block): passed over as an empty
            # block is, with no report (docs/plan.md Phase 68 item 2b).
            continue
        if keyword == "nvl" and _NVL_CLEAR_RE.fullmatch(line):
            # A new page of the NVL window: the next nvl line starts a new
            # run of the `nvl` box (docs/plan.md Phase 64 item 11).
            events.append(Event("nvl-clear", source, text=line))
            continue
        if keyword == "nvl" and _NVL_WINDOW_RE.fullmatch(line):
            continue
        if keyword == "image":
            i, opens = _image_statement(raw_lines, i, line, rest, indent,
                                        relname, source, result)
            if opens:
                # `image x:` opens an ATL block, whose quoted frames are
                # not lines of dialogue.
                open_block()
            continue
        if keyword == "scene":
            visual = _visual_event(source, rest, None)
            visual.scene = True
            if visual.name is None:
                visual.name, visual.bare = "black", True
            add_visual(events, visual)
            if line.endswith(":"):
                # `scene x:`: an ATL block, whose lines are no statements.
                visual.atl = _gather_block(raw_lines, i, indent)[0]
                open_block()
            continue
        if keyword == "show":
            if rest.startswith("layer "):
                result.reports.append(
                    Report(source, line, "transform statement (reported, skipped)"))
                open_block()
                continue
            if rest.startswith("screen "):
                # `show screen x` shows a screen, which is not converted
                # (Phase 57 item 4d: it used to be read as image `screen
                # x` and dropped); the walk follows its Jump and Call
                # actions (kinetic_extract.flow).
                result.reports.append(Report(source, line, SHOW_SCREEN))
                _screen_event(events, source, line)
                continue
            shown_text = show_text(rest)
            if shown_text is not None:
                # Ren'Py's text image (docs/plan.md Phase 64 item 11): a
                # line of the built-in `text` box, centred whatever its
                # `at` clause; Ren'Py translates its string in a
                # `strings` block. It is no say text, which Ren'Py
                # formats with `%`: a `%(` in it shows as written
                # (interpolation.percent_quoted, Phase 67 item 9b).
                events.append(Event("dialogue", source,
                                    text=interpolation.percent_quoted(
                                        shown_text),
                                    from_strings=True, box=TEXT_BOX))
                if line.endswith(":"):
                    open_block()        # its ATL block places it
                continue
            visual = _visual_event(source, rest, None)
            if visual.name:
                add_visual(events, visual)
            else:
                result.reports.append(Report(source, line, "show without an image"))
            if line.endswith(":"):
                # `show x:` with an ATL block names x (docs/plan.md Phase
                # 60 item 9n); the block's lines are no statements.
                visual.atl = _gather_block(raw_lines, i, indent)[0]
                open_block()
            continue
        if keyword == "hide":
            # The walk removes a sprite's layer, or reports the hide when
            # it changes no picture the folder shows (docs/plan.md Phase
            # 64 item 9). `hide x with t` is `with None`, `hide x`, `with
            # t`.
            clause = with_clause(rest)
            if _name_tokens(rest) == "text":
                # `show text`'s line goes when the next line shows
                # (docs/plan.md Phase 64 item 11).
                continue
            if rest.startswith("screen ") or not _name_tokens(rest):
                hidden = screen_shown("show " + rest) \
                    if rest.startswith("screen ") else None
                if hidden is not None:
                    # A loop a timer of this screen ends is one only
                    # while it shows (kinetic_extract.flow).
                    result.screen_hides.append((lineno, hidden))
                result.reports.append(
                    Report(source, line, "hide skipped (visual unchanged)"))
                if clause is not None:
                    events.append(Event("interact", source))
                    events.append(with_event(source, clause))
                continue
            hide = Event("hide", source, name=_name_tokens(rest),
                         text=line,
                         onlayer=show_clauses(rest).get("onlayer"))
            if clause is not None:
                events.append(Event("interact", source))
                events.append(hide)
                events.append(with_event(source, clause))
            else:
                events.append(hide)
            continue
        if keyword == "layeredimage":
            # A layered image (docs/plan.md Phase 64 item 9): its layers,
            # which a `show` of its tag draws as a sprite.
            i = _layeredimage_statement(raw_lines, i, rest, indent,
                                        relname, source, result)
            continue
        if keyword == "transform":
            i = _transform_statement(raw_lines, i, line, indent, source,
                                     result)
            continue
        if keyword == "movie":
            quoted = _parse_quoted(rest, rest.find("\""))
            if quoted is None:
                result.reports.append(
                    Report(source, line, "movie without a file"))
            else:
                events.append(Event("video", source, asset=quoted[0]))
            continue
        if keyword == "stop" and rest == "movie":
            events.append(Event("stop-movie", source))
            continue
        if keyword in _AUDIO_KEYWORDS:
            # A playlist may run over several lines; its lines are not
            # statements of their own.
            line, i = _continued(raw_lines, lineno - 1, line)
            read = read_statement(line)
            if read is None:
                result.reports.append(
                    Report(source, line, f"unsupported statement: {line}"))
            _audio_event(result, events, source, line, read)
            continue
        if keyword == "menu":
            named = _NAMED_MENU_RE.match(line)
            if named:
                # `menu name:` is a label too: a jump to it shows the menu.
                events.append(Event(
                    "label", source, name=full_label(named.group(1),
                                                     cur_global)))
            i = _handle_menu(raw_lines, i, relname, lineno, line, indent,
                             result, events, cur_label, cur_global)
            continue
        if keyword == "label":
            # The label body is the linear flow itself: never skipped. The
            # event marks the position the walk goes to on a jump or call
            # to it, and starts at for `label start` or --label
            # (kinetic_extract.flow). Its name is the whole name, a local
            # label's under its global one.
            m = _LABEL_HEAD_RE.match(line)
            if m:
                cur_label = m.group(1)
            full = _LABEL_FULL_RE.match(line)
            if full:
                name = full_label(full.group(1), cur_global)
                if "." not in full.group(1):
                    cur_global = name
                events.append(Event("label", source, name=name))
            continue
        if keyword in {"jump", "call"}:
            step = flow_statement(line, source, cur_global)
            if step == CALL_SCREEN:
                # A choice made on a screen (docs/plan.md Phase 61 item
                # 8): the screen and the `_return` chain after it, a
                # menu.
                resume = _handle_screen_choice(
                    raw_lines, i, relname, lineno, line, indent, result,
                    events, cur_label, cur_global)
                if resume is not None:
                    i = resume
                    continue
            if isinstance(step, FlowStep):
                events.append(Event(keyword, source, text=line,
                                           flow=step))
            elif step is not None:
                result.reports.append(Report(source, line, step))
                if step == CALL_SCREEN:
                    # Ren'Py waits on the screen (docs/plan.md Phase 65
                    # item 13b): a `wait`, not an `interact`.
                    events.append(Event("wait", source, text=line))
                _screen_event(events, source, line)
            open_block()
            continue
        if keyword == "screen":
            block, _j = _gather_block(raw_lines, i, indent)
            _screen_flow(line, block, relname, result)
        if keyword == "if" and line.endswith(":"):
            # A chain on one variable the script sets is a fork of its
            # arms (docs/plan.md Phase 60 item 6); another is skipped as
            # before, its jumps and calls followed.
            i = _handle_chain(raw_lines, i, relname, lineno, line, indent,
                              result, events, cur_label, cur_global)
            continue
        if keyword == "while" and line.endswith(":"):
            # Its block is skipped (and reported) as before; the jumps
            # and calls in it are followed (kinetic_extract.flow).
            fork = _chain_fork(raw_lines, i, lineno, line, indent, relname,
                               cur_global)
            if fork is not None:
                events.append(Event("fork", source, text=line,
                                           flow=fork))
        if keyword == "python" and _PYTHON_BLOCK_RE.fullmatch(line):
            # A `python:` block where the story runs: its code, which the
            # values shown in text read (item 9q); the walk passes over.
            _block, end = _gather_block(raw_lines, i, indent)
            events.append(Event("assign", source,
                                text="\n".join(raw_lines[i:end]),
                                code_line=lineno + 1))
            # Its `renpy.movie_cutscene` calls play where they stand
            # (docs/plan.md Phase 61 item 14), and its `renpy.transition`
            # and `renpy.with_statement` calls are `with` events as on a
            # `$` line (Phase 65 item 12b), in the block's order.
            code = "\n".join(strip_comment(raw) for raw in raw_lines[i:end])
            block_events: list[Event] = []
            _cutscene_events(result, block_events, code, lineno, relname,
                             None)
            for at, written, (expr, deferred, why) in \
                    _block_transitions(code):
                call_source = f"{relname}:{lineno + at}"
                if why is not None:
                    result.reports.append(Report(call_source, written, why))
                elif expr is not None:
                    block_events.append(with_event(call_source, expr,
                                                   deferred))
            for at, written, delay, hard in _block_pauses(code):
                # Its `renpy.pause` calls wait where they stand, as on a
                # `$` line (docs/plan.md Phase 66 item 3).
                block_events.append(Event(
                    "interact" if delay is None else "pause",
                    f"{relname}:{lineno + at}", text=written, delay=delay,
                    hard=hard))
            block_events.sort(key=lambda e: int(e.source.rsplit(":", 1)[1]))
            events.extend(block_events)
            skip_read = True
        if keyword in _QUIET_BLOCK_KEYWORDS:
            open_block()
            continue

        # Dialogue: a say statement (docs/plan.md Phase 60 item 9m): a
        # lone string, or a speaker (a name, a dotted name or a string),
        # image attributes, `@` temporary ones, then a string; a
        # triple-quoted string is a line per paragraph. Never a
        # statement's keyword (Ren'Py tries those first).
        say = None if keyword in STATEMENT_WORDS else parse_say(line)
        if say is not None:
            speaker, named = say.who, False
            if speaker is not None and _QUOTED_WHO_RE.match(speaker):
                speaker, named = name_text(speaker), True
            clears = say.clears()
            for k, said in enumerate(say_texts(say)):
                if clears[k]:
                    # A `{clear}` paragraph is Ren'Py's `nvl clear`
                    # (docs/plan.md Phase 64 item 12c): no line, the next
                    # nvl line a new run. Later paragraphs keep their
                    # place `#k`, as their translation groups do.
                    events.append(Event("nvl-clear", source,
                                        text=MONOLOGUE_CLEAR))
                    continue
                events.append(Event(
                    "dialogue", source, text=said, speaker=speaker,
                    attributes=tuple(say.attributes),
                    temporary=tuple(say.temporary), speaker_named=named,
                    paragraph=k, transition=say.with_))
            continue
        # Lines the say grammar does not take, read as before.
        quoted_start = line.find("\"")
        if quoted_start == 0:
            parsed = say_string_at(line, 0)
            if parsed:
                events.append(
                    Event("dialogue", source, text=parsed[0]))
            continue
        m = _SPEAKER_SAY_RE.match(line)
        if m:
            parsed = say_string_at(line, quoted_start)
            if parsed:
                events.append(
                    Event("dialogue", source, text=parsed[0],
                          speaker=m.group(1)))
            continue

        result.reports.append(
            Report(source, line, f"unrecognized statement: {line}"))
        open_block()


def _rpyc_glob(files_glob: str | None) -> str:
    """Glob for candidate .rpyc twins of the .rpy pattern in ``files_glob``.

    Default (None) matches every .rpyc. A ``*.rpy``/``name.rpy`` pattern
    maps to the matching ``.rpyc`` so ``--files`` keeps restricting both
    kinds; any other pattern is used verbatim (a caller may target .rpyc
    directly).
    """
    if files_glob is None:
        return "*.rpyc"
    if files_glob.endswith(".rpy"):
        return files_glob[:-len(".rpy")] + ".rpyc"
    return files_glob


def _ledger_rel(path: Path, game_dir: Path) -> str:
    """The ledger location ``game/<rel>`` for a file under ``game_dir``.

    Paths come from ``game_dir`` globs, so they share their textual
    prefix with the directory itself. Resolving the file through a
    symlinked game dir — the game C case
    (docs/extracting.md BUG 4) — lands outside the project root and
    ``relative_to`` raised; the prefix is therefore taken unresolved
    first, with ``os.path.realpath`` applied to BOTH sides as the
    fallback so a real-vs-real comparison never escapes the tree.
    """
    try:
        return f"game/{path.relative_to(game_dir).as_posix()}"
    except ValueError:
        root = os.path.realpath(game_dir)
        real = os.path.realpath(path)
        if real.startswith(root + os.sep):
            return f"game/{real[len(root) + 1:]}"
        return f"game/{Path(real).name}"


def _in_tl(path: Path, game_dir: Path) -> bool:
    """Whether `path` (a glob result under `game_dir`) is under tl/."""
    try:
        return path.relative_to(game_dir).parts[:1] == ("tl",)
    except ValueError:
        return False


def _hidden(path: Path, game_dir: Path) -> bool:
    """Whether a name on `path` below `game_dir` starts with `.`: Ren'Py's
    loader (`walkdir` in renpy/loader.py) skips such files and folders."""
    try:
        parts = path.relative_to(game_dir).parts
    except ValueError:
        parts = (path.name,)
    return any(part.startswith(".") for part in parts)


@dataclass
class ScriptSource:
    """One script the walk reads: a loose file (``path``) or an archive
    member (``archive``, a kinetic_extract.rpa.RpaArchive, and its key)."""

    key: str                    # its path under game/, "x.rpy"
    rel: str                    # its ledger name, "game/x.rpy" or
                                # "game/<archive>.rpa!x.rpy"
    kind: str                   # "rpy" or "rpyc"
    path: Path | None = None
    archive: object | None = None


@dataclass
class WalkedScripts:
    """The scripts the walk reads and what was left out, for the ledger
    (parse_project's ``sources``)."""

    entries: list[ScriptSource]     # in walk order
    ignored_twins: list[dict]       # loose .rpyc skipped for a .rpy
    rpa_ignored: list[dict]         # archive members skipped
    rpa_failed: list[dict]          # archives whose index is unreadable


def walked_scripts(game_dir: Path,
                   files_glob: str | None = None) -> WalkedScripts:
    """Decide which scripts the walk reads (docs/extracting.md, "Which
    scripts are walked"); the walk and the translation identifiers both
    use this, so a script that is not walked neither shadows another nor
    feeds identifiers.

    The game's scripts, outside ``tl/`` (Ren'Py's translations, never
    story flow, whatever ``--files`` says): every loose ``.rpy`` and
    ``.rpyc`` under ``game/``, at any depth, as Ren'Py loads them (a file
    or folder whose name starts with ``.`` aside, as Ren'Py's loader
    skips it), and every script member of the ``game/*.rpa`` archives.
    One source per path: a loose file beats an archive member with the
    same key, an earlier archive (name order) a later one, and a ``.rpy``
    (loose or archived) beats the ``.rpyc`` with the same path, which may
    be stale. ``--files`` then chooses: a
    ``.rpy`` matching it and a ``.rpyc`` matching it with ``.rpy`` read
    as ``.rpyc`` (so ``*.rpy`` takes a compiled script that has no
    ``.rpy``), loose files by glob from ``game/``, archive members by
    their key or file name. Entries are in filename order (loose
    ``.rpy``, loose ``.rpyc``, then archive members in archive and key
    order, stably sorted by file name); a source left out that
    ``--files`` chose is listed with the reason."""
    from . import rpa as rpa_mod
    game_dir = Path(game_dir)

    def scripts(pattern: str) -> list[Path]:
        return [p for p in sorted(game_dir.glob(pattern))
                if p.name.endswith((".rpy", ".rpyc"))
                and not _in_tl(p, game_dir)
                and not _hidden(p, game_dir) and p.is_file()]

    def chosen(key: str) -> bool:
        """Whether ``--files`` chooses the script at this path."""
        if files_glob is None:
            return True
        pattern = files_glob if key.endswith(".rpy") \
            else _rpyc_glob(files_glob)
        return fnmatch.fnmatch(key, pattern) \
            or fnmatch.fnmatch(Path(key).name, pattern)

    def key_of(path: Path) -> str:
        return _ledger_rel(path, game_dir)[len("game/"):]

    loose: dict[str, Path] = {}
    for pattern in ["**/*.rpy", "**/*.rpyc"]:
        for path in scripts(pattern):
            loose.setdefault(key_of(path), path)
    archived: dict[str, object] = {}
    entries: list[ScriptSource] = []
    ignored_twins: list[dict] = []
    rpa_ignored: list[dict] = []
    rpa_failed: list[dict] = []
    for arc in rpa_mod.archives_in(game_dir):
        try:
            names = arc.names()
        except rpa_mod.RpaError as exc:
            rpa_failed.append({"archive": arc.path.name, "error": str(exc)})
            continue
        for key in names:
            if not rpa_mod.is_script(key):
                continue
            if key not in loose and key not in archived:
                archived[key] = arc
            elif chosen(key):
                rpa_ignored.append({
                    "member": key, "archive": _ledger_rel(arc.path, game_dir),
                    "reason": ("loose file with the same key" if key in loose
                               else "an earlier archive has the same key")})

    def rpy_twin(key: str) -> str | None:
        """The ledger name of the .rpy that beats a .rpyc, if any."""
        twin = key[:-1]
        if twin in loose:
            return _ledger_rel(loose[twin], game_dir)
        if twin in archived:
            return f"{_ledger_rel(archived[twin].path, game_dir)}!{twin}"
        return None

    # Loose files in glob order: the order the walk has always had for
    # files with the same name in different folders.
    for pattern, kind in ((files_glob or "**/*.rpy", "rpy"),
                          (_rpyc_glob(files_glob) if files_glob
                           else "**/*.rpyc", "rpyc")):
        for path in scripts(pattern):
            key = key_of(path)
            if not key.endswith(f".{kind}"):
                continue
            kept = rpy_twin(key) if kind == "rpyc" else None
            if kept is not None:
                ignored_twins.append({"rpyc": f"game/{key}", "kept": kept})
            else:
                entries.append(ScriptSource(key, f"game/{key}", kind, path))
    for key, arc in archived.items():   # archive order, then key order
        if not chosen(key):
            continue
        kind = "rpy" if key.endswith(".rpy") else "rpyc"
        where = _ledger_rel(arc.path, game_dir)
        kept = rpy_twin(key) if kind == "rpyc" else None
        if kept is not None:
            rpa_ignored.append({"member": key, "archive": where,
                                "reason": "a .rpy with the same path",
                                "kept": kept})
        else:
            entries.append(ScriptSource(key, f"{where}!{key}", kind,
                                        archive=arc))
    entries.sort(key=lambda e: Path(e.key).name)
    return WalkedScripts(entries, ignored_twins, rpa_ignored, rpa_failed)


def parse_project(game_dir: Path, files_glob: str | None = None,
                  cache_dir: Path | None = None,
                  statement_hook: Any = None,
                  setting_hints: dict[str, Any] | None = None,
                  entry_state: dict[str, Any] | None = None,
                  answers: dict[str, str] | None = None,
                  carried: dict[str, Any] | None = None,
                  hint_folds: HintFolds | None = None,
                  hooks: dict[str, str] | None = None,
                  ) -> tuple[list[tuple[str, FileParse]],
                             dict[str, str], dict[str, str], dict]:
    """Parse the project's script sources in filename order.

    The scripts are those walked_scripts chooses. ``.rpy`` sources are
    read directly; a ``.rpyc`` (a compiled-only script) is decompiled in
    memory through the vendored unrpyc and parsed from that text (nothing
    is written into the corpus; the text is cached — see
    kinetic_extract.rpyc); an archive member is read from its archive, a
    ``.rpyc`` member after being extracted to the shared cache dir, and
    the ledger names it ``game/<archive>!<key>``.

    ``files_glob`` restricts which files feed the walk (relative to
    ``game/``, filename order; default every loose ``.rpy``, every
    archived one, and each ``.rpyc`` without a ``.rpy``).
    ``statement_hook`` (parse_file) is asked what each creator-defined
    statement shows. The project's settings are settled first
    (kinetic_extract.settings, ``setting_hints`` the hints file's
    `settings`) and its gallery copies found (gallery_labels): each
    FileParse's ``settled`` and ``gallery_labels`` hold them, and a
    screen's `Jump` or `Call` of a gallery copy is not followed.
    ``entry_state`` (the hints file's `entry.state`, or what an earlier
    build leaves) gives variables their values as the story starts, in
    place of their `default` (with_entry_state); ``answers`` (`entry.
    answers`, by source) reads those menus as the choice answered
    (_fold_menu). ``carried`` is what an earlier build of the game left
    (end_state): each variable this project reads but never sets starts
    at that value. ``hint_folds`` (HintFolds) folds the hints file's
    outcomes, dropped versions and branch rule into the lines, and
    gathers what it found and did (docs/plan.md Phase 68 item 13).
    ``hooks`` (the hints file's `hooks`, given with `"adapter": "hooks"`)
    names the functions of the game's run-time hook engine, which its
    adapter then reads (kinetic_extract.hook_engine, item 15): the
    scripts rewritten with its world, its record in
    ``sources["adapter"]``.

    Returns ``(parses, image_defs, characters, sources)`` where ``parses``
    is the per-file parse list (the decompiled entries carry a
    ``.rpyc``-suffixed ``relname``) and ``sources`` records provenance for
    the ledger: ``decompiled`` (``.rpyc`` parsed via unrpyc),
    ``ignoredTwins`` (loose ``.rpyc`` skipped because a ``.rpy`` won),
    ``failed`` (``.rpyc`` that could not be decompiled), ``rpaScripts``
    (script members read from ``.rpa`` archives), ``rpaIgnoredTwins``
    (archive members skipped, with the reason: the key exists loose or in
    an earlier archive, or a ``.rpy`` has the same path), and
    ``rpaFailed`` (archives whose index could not be read), and
    ``unknownState`` (``entry_state`` names no script mentions). The story
    walk does not follow this order: kinetic_extract.flow reads the
    parses from `label start` (file-name order only without one).
    """
    from . import rpa as rpa_mod
    walked = walked_scripts(game_dir, files_glob)
    sources: dict = {"decompiled": [], "ignoredTwins": walked.ignored_twins,
                     "failed": [], "rpaScripts": [],
                     "rpaIgnoredTwins": walked.rpa_ignored,
                     "rpaFailed": walked.rpa_failed}
    texts: list[tuple[str, str]] = []
    for entry in walked.entries:
        path, kind, arc, member, rel = (entry.path, entry.kind,
                                        entry.archive, entry.key, entry.rel)
        if kind == "rpy":
            if path is not None:
                text = path.read_text(encoding="utf-8-sig")
            else:
                try:
                    text = arc.open(member).decode("utf-8-sig")
                except rpa_mod.RpaError as exc:
                    sources["failed"].append(
                        {"source": rel, "error": str(exc)})
                    continue
                sources["rpaScripts"].append(rel)
        else:
            from . import rpyc as rpyc_mod
            try:
                if path is not None:
                    text = rpyc_mod.decompile_text(path, cache_dir)
                else:
                    extracted = rpa_mod.extract_cached(arc, member)
                    text = rpyc_mod.decompile_text(extracted, cache_dir)
            except (rpyc_mod.RpycError, rpa_mod.RpaError) as exc:
                sources["failed"].append(
                    {"source": rel, "error": str(exc)})
                continue
            sources["decompiled"].append(rel)
            if path is None:
                sources["rpaScripts"].append(rel)
        texts.append((rel, text))
    # The run-time hook engine's world written out (docs/plan.md Phase
    # 68 item 15), before anything reads the scripts.
    from . import hook_engine

    def read_data(name: str) -> bytes | None:
        loose = game_dir / name
        if loose.is_file():
            return loose.read_bytes()
        for arc in rpa_mod.archives_in(game_dir):
            try:
                if name in arc:
                    return arc.open(name)
            except rpa_mod.RpaError:
                continue
        return None

    def read_all_data() -> Iterator[tuple[str, bytes]]:
        """The game's JSON and `.ini` files, by path under `game/`."""
        names = {path.relative_to(game_dir).as_posix()
                 for path in game_dir.rglob("*")
                 if path.suffix.lower() in handed_labels.DATA_SUFFIXES}
        for arc in rpa_mod.archives_in(game_dir):
            try:
                names.update(name for name in arc.names() if name.lower()
                             .endswith(handed_labels.DATA_SUFFIXES))
            except rpa_mod.RpaError:
                continue
        for name in sorted(names):
            raw = read_data(name)
            if raw is not None:
                yield name, raw

    texts, adapted = hook_engine.adapt(texts, hooks, read_data)
    if adapted is not None:
        sources["adapter"] = [adapted]
    # A say statement that looks its lines up in a JSON dictionary: the
    # scripts rewritten with the game's own text (docs/plan.md Phase 68
    # item 15d; kinetic_extract.text_dictionary).
    from . import statement_reading
    texts = _dictionary_text(texts, read_data, sources)
    # Creator-defined statements read from their definitions (item 15d).
    readings = statement_reading.find(
        texts, lambda: statement_reading.scan_files(
            game_dir, rpa_mod.archives_in(game_dir)))
    if readings is not None:
        sources["statementReadings"] = [{"_readings": readings}]
    # `config.label_overrides` honoured (docs/plan.md Phase 68 item 16c):
    # each jump, call and action naming a label it maps names the label
    # it plays, before anything reads the story's flow.
    overrides = label_overrides(texts)
    replaced = frozenset(overrides) - {o.plays for o in overrides.values()}
    if overrides:
        texts = with_label_overrides(texts, overrides)
        sources["labelOverrides"] = [
            {"label": o.label, "plays": o.plays, "source": o.source,
             "sites": o.sites} for o in overrides.values()]
    state = dict(entry_state or {})
    # The entry state's names no script mentions (the hints file names a
    # variable the project does not have; hints.check refuses them).
    sources["unknownState"] = [
        name for name in state
        if not any(re.search(rf"(?<![\w.]){re.escape(name)}(?![\w])", t)
                   for _r, t in texts)]
    if carried:
        written = {name for _r, t in texts
                   for pair in _WRITTEN_NAME_RE.findall(t)
                   for name in pair if name}
        state = {**{k: v for k, v in carried.items() if k not in written},
                 **state}
    if state:
        texts = with_entry_state(texts, state)
    answered: dict[str, dict[int, str]] = {}
    for source, choice in (answers or {}).items():
        rel, _sep, line = source.rpartition(":")
        answered.setdefault(rel, {})[int(line)] = choice
    if answered:
        # An entry questionnaire's answers start the story (_fold_menu).
        given: dict[str, Any] = {}
        for rel, text in texts:
            if rel in answered:
                parser_lines(text, answers=answered[rel], assigned=given)
        if given:
            texts = with_entry_state(texts, {**given, **state})
    # A statement is often registered in another file than its uses.
    creator = set().union(*(creator_statement_names(t) for _r, t in texts))
    # An `if` chain's variable may be set in any file.
    lines_of = [(rel, parser_lines(text)) for rel, text in texts]
    if hint_folds is not None and hint_folds.branch_rule:
        # The menus the branch rule reads as their first choice, by the
        # pictures their choices show (docs/plan.md Phase 68 item 13).
        for rel, first in alike_menus(lines_of).items():
            hint_folds.for_file(rel).first = first

    def folds_of(rel: str) -> FileFolds | None:
        return hint_folds.for_file(rel) if hint_folds is not None else None
    # The gallery's copies of scenes, and the settings settled to one
    # value (docs/plan.md Phase 68 item 12), before the chains are read.
    found_gallery = gallery_facts(lines_of)
    gallery = found_gallery.copies()
    settled = settings.settle(
        lines_of,
        conditions.by_variable([a for rel, lines in lines_of
                                for a in _scan_assignments(lines, rel)]),
        [a for rel, lines in lines_of
         for a in _scan_attribute_sets(lines, rel)],
        [(rel, arms) for rel, lines in lines_of
         for arms in flow_chains(lines)],
        setting_hints, gallery,
        frozenset(source for rel, lines in lines_of
                  for source in choice_lines(lines, rel)),
        lambda: label_graph(lines_of))
    for rel, lines in lines_of:
        _fold_runtime(lines, [], settled, {}, answered.get(rel),
                      folds=folds_of(rel))
    variables = conditions.by_variable(
        [a for rel, lines in lines_of
         for a in _scan_assignments(lines, rel)])
    # Where the dictionaries whose parts a test may read are used whole.
    dicts = conditions.dict_names(variables)
    variables.update(conditions.by_variable(
        [a for rel, lines in lines_of
         for a in _scan_held(lines, rel, dicts)]))
    chain_variables = conditions.with_fields(
        variables, [a for rel, lines in lines_of
                    for a in _scan_attribute_sets(lines, rel)])
    # How often the project names each store function (item 9q2).
    names = {d.name for rel, lines in lines_of
             for d in _scan_py_defs(lines, rel) if d.kind == "def"}
    function_refs: dict[str, int] = {}
    for _rel, lines in lines_of:
        for name, count in function_references(lines, names).items():
            function_refs[name] = function_refs.get(name, 0) + count
    # A `call screen` may name a screen of any file (docs/plan.md Phase
    # 61 item 8).
    screens: dict[str, screen_mod.Screen | str] = {}
    for rel, lines in lines_of:
        for name, read in _scan_screens(lines, rel).items():
            screens.setdefault(name, read)
    del lines_of
    handed = handed_labels.handed(texts, read_all_data)
    parses: list[tuple[str, FileParse]] = []
    image_defs: dict[str, tuple[str, Any]] = {}
    characters: dict[str, str] = {}
    kinds: dict[str, str] = {}
    for rel, text in texts:
        parsed = parse_file(text, rel, creator, variables, function_refs,
                            screens, statement_hook, settled,
                            answered.get(rel), folds_of(rel),
                            statement_readings=readings,
                            chain_variables=chain_variables)
        parsed.settled = settled
        parsed.gallery_labels = gallery
        parsed.gallery = found_gallery
        parsed.handed = handed
        parsed.replaced_labels = replaced
        for name, (actions, uses) in list(parsed.screens.items()):
            if any(a.target in gallery for a in actions):
                parsed.screens[name] = (
                    [a for a in actions if a.target not in gallery], uses)
        parses.append((rel, parsed))
        image_defs.update(parsed.image_defs)
        for var in parsed.character_defs:
            characters.pop(var, None)
            kinds.pop(var, None)
        characters.update(parsed.characters)
        kinds.update(parsed.character_kinds)
    # The movies the game's own Python registers in a loop over its files
    # (docs/plan.md Phase 68 item 16f); an `image` statement, which Ren'Py
    # runs later, wins.
    for name, defined in registered_movies.find(
            texts, lambda: _listed_files(game_dir)).items():
        image_defs.setdefault(name, defined)
    characters.update(kind_names(characters, kinds))
    return parses, image_defs, characters, sources


def _listed_files(game_dir: Path) -> list[str]:
    """The files `renpy.list_files()` answers: those under ``game_dir``,
    by path from it, and the archives' members."""
    from . import rpa as rpa_mod
    names: set[str] = set()
    for folder, _dirs, files in os.walk(game_dir):
        rel = Path(folder).relative_to(game_dir)
        names.update((rel / name).as_posix() for name in files)
    for arc in rpa_mod.archives_in(game_dir):
        try:
            names.update(arc.names())
        except rpa_mod.RpaError:
            continue
    return sorted(names)


def _dictionary_text(texts: list[tuple[str, str]],
                     read_data: Callable[[str], bytes | None],
                     sources: dict[str, Any]) -> list[tuple[str, str]]:
    """``texts`` with a text dictionary's lines read in (kinetic_extract.
    text_dictionary): ``sources["textDictionary"]`` holds what was found
    (text_dictionary.Found), or why the dictionary was not read."""
    from . import text_dictionary
    from .translations import language_tag
    try:
        found = text_dictionary.find(texts, read_data)
    except ValueError as exc:
        sources["textDictionary"] = [{"notRead": str(exc)}]
        return texts
    if found is None:
        return texts
    found.language = text_dictionary.pick_language(found, texts,
                                                   language_tag)
    creator = set().union(*(creator_statement_names(t) for _r, t in texts))
    out = text_dictionary.apply(texts, found, creator)
    # The object rides along for the translations; the ledger drops the
    # keys starting `_`.
    sources["textDictionary"] = [{"_found": found}]
    return out


# Statements that change the picture (the branch rule, docs/plan.md
# Phase 68 item 13), and the words after which a `show` names no more of
# its picture.
_PICTURE_WORDS = frozenset({"scene", "show", "hide"})
_PICTURE_STOPS = frozenset({"at", "with", "as", "behind", "onlayer",
                            "zorder"})
_LITERAL_FLOW_RE = re.compile(r"(jump|call)\s+([A-Za-z_][\w.]*)\s*(?:\(|$|\s)")


def _picture(head: str) -> str | None:
    """The picture a `scene`, `show` or `hide` statement changes (its
    word and the image's name), else None (`show screen` and `show text`
    show no picture of the story's)."""
    word = statement_word(head)
    if word not in _PICTURE_WORDS:
        return None
    rest = head[len(word):].strip().rstrip(":").split()
    if word != "scene" and rest and rest[0] in ("screen", "text"):
        return None
    name: list[str] = []
    for part in rest:
        if part in _PICTURE_STOPS:
            break
        name.append(part)
    return " ".join([word, *name])


def _alike_mark(head: str) -> str | None:
    """What a statement adds to a menu choice's look for the branch rule
    (alike_menus): the picture it changes (_picture), or a one-line `$`
    statement as written, spaces left out (a value set differently
    leads to different pictures later)."""
    got = _picture(head)
    if got is not None:
        return got
    if head.startswith("$"):
        return "$" + re.sub(r"\s+", "", head[1:])
    return None


def alike_menus(lines_of: list[tuple[str, list[str]]]
                ) -> dict[str, set[int]]:
    """The `menu:` lines of label flow, by file, whose choices show no
    different pictures (the hints file's branch rule, docs/plan.md Phase
    68 item 13): each choice's pictures are the `scene`, `show` and
    `hide` statements of its block and those of the labels its block
    jumps to or calls by name, up to their first `jump` or `return`. A
    menu whose choices set values differently (their one-line `$`
    statements) is no such menu: what it sets shows later."""
    bodies: dict[str, list[str]] = {}
    for _rel, lines in lines_of:
        for k, raw in enumerate(lines):
            head = strip_comment(raw).strip()
            if statement_word(head) != "label" or not head.endswith(":"):
                continue
            name = head[len("label"):].strip()[:-1].split("(")[0].strip()
            indent = len(raw) - len(raw.lstrip(" \t"))
            block, _j = _gather_block(lines, k + 1, indent)
            base = block[0][2] if block else 0
            out: list[str] = []
            for _n, text, depth in block:
                if depth == base and statement_word(text) in ("jump",
                                                              "return"):
                    break
                got = _alike_mark(text)
                if got is not None:
                    out.append(got)
            bodies.setdefault(name, out)
    found: dict[str, set[int]] = {}
    for rel, lines in lines_of:
        outside: int | None = None
        for k, raw in enumerate(lines):
            content = strip_comment(raw)
            head = content.strip()
            if not head:
                continue
            indent = len(content) - len(content.lstrip(" \t"))
            if outside is not None and indent <= outside:
                outside = None
            word = statement_word(head)
            if outside is None and head.endswith(":") \
                    and word in _NOT_FLOW_WORDS:
                outside = indent
                continue
            if outside is not None or head != "menu:":
                continue
            block, _j = _gather_block(lines, k + 1, indent)
            if not block:
                continue
            base = block[0][2]
            shown: list[set[str]] = []
            for lineno, text, depth in block:
                if depth == base:
                    if _menu_line(text).kind == "choice":
                        shown.append(set())
                    continue
                if not shown:
                    continue
                got = _alike_mark(text)
                if got is not None:
                    shown[-1].add(got)
                m = _LITERAL_FLOW_RE.match(text)
                if m is not None and m.group(2) != "expression":
                    shown[-1].update(bodies.get(m.group(2), []))
            if len(shown) >= 2 and all(one == shown[0] for one in shown):
                found.setdefault(rel, set()).add(k + 1)
    return found


# A name a script sets (`x =`, `x +=`, `default x =`, `SetVariable("x"`):
# an earlier build's value does not carry over to it.
_WRITTEN_NAME_RE = re.compile(
    r"([A-Za-z_]\w*)\s*(?:[-+*/%|&]|//)?=(?!=)"
    r"|(?:Set|Toggle)Variable\s*\(\s*[\"']([A-Za-z_]\w*)")


def choice_lines(lines: list[str], relname: str) -> set[str]:
    """The sources (`game/x.rpy:12`) of the lines a menu's choice runs
    directly: those at the first depth of a choice's block, the choice
    a line of a `menu:` block at its base indent (_menu_line)."""
    out: set[str] = set()
    # Open blocks: (indent, the line opening it).
    stack: list[tuple[int, str]] = []
    for k, raw in enumerate(lines):
        content = strip_comment(raw)
        head = content.strip()
        if not head:
            continue
        indent = len(content) - len(content.lstrip(" \t"))
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if len(stack) >= 2 and statement_word(stack[-2][1]) == "menu" \
                and _menu_line(stack[-1][1]).kind == "choice":
            out.add(f"{relname}:{k + 1}")
        if head.endswith(":"):
            stack.append((indent, head))
    return out


def end_state(parses: list[tuple[str, FileParse]]) -> dict[str, Any]:
    """What a build leaves for the next one (docs/plan.md Phase 68 item
    12): each variable it sets to one literal value only (its story's
    `=` lines, else its `default` or `define`), by name; a variable set
    to several values, or to one the converter cannot read, is left
    out (a later build's question about it is a decision)."""
    sets: dict[str, list[conditions.Assignment]] = {}
    for _rel, parsed in parses:
        for a in parsed.assignment_scan:
            sets.setdefault(a.var, []).append(a)
    out: dict[str, Any] = {}
    for var, found in sets.items():
        story = [a for a in found if a.op not in ("default", "define")]
        values = {repr(a.literal()) for a in story or found}
        one = (story or found)[0].literal()
        if len(values) == 1 and one is not conditions.UNKNOWN:
            out[var] = one
    return out


_DEFAULT_RE = re.compile(r"(?m)^([ \t]*)default[ \t]+([A-Za-z_]\w*)[ \t]*=.*$")


def with_entry_state(texts: list[tuple[str, str]], state: dict[str, Any]
                     ) -> list[tuple[str, str]]:
    """The scripts with each ``state`` variable starting at its value
    (docs/plan.md Phase 68 item 12): its `default` lines rewritten to it,
    or, for one without, a `default` added at the end of the last script
    (no line moves)."""
    found: set[str] = set()

    def rewrite(m: re.Match[str]) -> str:
        name = m.group(2)
        if name not in state:
            return m.group(0)
        found.add(name)
        return f"{m.group(1)}default {name} = {state[name]!r}"

    out = [(rel, _DEFAULT_RE.sub(rewrite, text)) for rel, text in texts]
    added = [f"default {name} = {value!r}" for name, value in state.items()
             if name not in found]
    if added and out:
        rel, text = out[-1]
        out[-1] = (rel, text.rstrip("\n") + "\n" + "\n".join(added) + "\n")
    return out


def _kind_argument(statement: str) -> str | None:
    """A Character statement's `kind=` value as written, stripped, or
    None when it gives none."""
    m = _DEFINE_CHAR_RE.match(statement)
    for arg in (_call_arguments(statement, m.end()) or []) if m else []:
        kw = _KEYWORD_ARG_RE.fullmatch(arg)
        if kw is not None and kw.group(1) == "kind":
            return kw.group(2).strip()
    return None


def _literal_kind(statement: str) -> str | None:
    """A Character statement's `kind=` when it is a plain (dotted) name,
    else None."""
    kind = _kind_argument(statement)
    return kind if kind and _DOTTED_NAME_RE.fullmatch(kind) else None


def character_images(parses: list[tuple[str, FileParse]]
                     ) -> dict[str, str]:
    """Variable -> the image tag of each Character define that gives one
    (character_image), a later define replacing an earlier one; a define
    without `image=` takes its literal `kind=`'s, as Ren'Py copies a
    kind's properties."""
    own: dict[str, str | None] = {}
    kinds: dict[str, str] = {}
    for _rel, parsed in parses:
        for var, (_source, statement) in parsed.character_defs.items():
            own[var] = character_image(statement)
            kinds.pop(var, None)
            kind = _literal_kind(statement)
            if kind is not None:
                kinds[var] = kind
    out: dict[str, str] = {}
    for var in own:
        seen, at = {var}, var
        while own.get(at) is None and at in kinds and kinds[at] not in seen:
            at = kinds[at]
            seen.add(at)
        if own.get(at) is not None:
            out[var] = own[at]
    return out


# Ren'Py's own Characters with no name (renpy/common): the kinds `adv`
# and `nvl`, and `narrator`, `nvl_narrator`, `centered` and `vcentered`,
# each `Character(None, ...)`. A game's own define of the name wins.
BUILTIN_NAMELESS = frozenset({"adv", "nvl", "narrator", "nvl_narrator",
                              "centered", "vcentered"})


def character_nameless(line: str) -> bool | None:
    """Whether a Character statement (_DEFINE_CHAR_RE) makes a Character
    with no name: True when its name (the first positional argument or
    `name=`) is `None`, False when it gives another name, None when it
    gives none, its name then its `kind=`'s (Ren'Py's default kind,
    `adv`, has none). Arguments the converter cannot read (`*args`,
    `**kwargs`, an unclosed call) are a name it does not know: False."""
    m = _DEFINE_CHAR_RE.match(line)
    args = _call_arguments(line, m.end()) if m else None
    if args is None:
        return False
    for arg in args:
        if arg.startswith("*"):
            return False
        kw = _KEYWORD_ARG_RE.fullmatch(arg)
        if kw is None:
            return arg == "None"
        if kw.group(1) == "name":
            return kw.group(2).strip() == "None"
    return None


def nameless_characters(parses: list[tuple[str, FileParse]]) -> set[str]:
    """The variables whose Character has no name (docs/plan.md Phase 60
    item 9m2), whose lines Ren'Py shows as narration: a define whose name
    is `None`; one with no name argument whose literal `kind=` is
    nameless, through a chain of kinds, or that gives no `kind=` (Ren'Py's
    default kind, `adv`, has no name); and Ren'Py's own nameless
    Characters (BUILTIN_NAMELESS) the game does not define. A later
    define replaces an earlier one; a `kind` the converter cannot read
    gives no answer."""
    own: dict[str, bool | None] = {}
    kinds: dict[str, str | None] = {}
    for _rel, parsed in parses:
        for var, (_source, statement) in parsed.character_defs.items():
            own[var] = character_nameless(statement)
            kinds[var] = _literal_kind(statement)
            if (own[var] is None and kinds[var] is None
                    and _kind_argument(statement) is not None):
                own[var] = False        # a kind the converter cannot read

    def nameless(var: str, seen: frozenset[str]) -> bool:
        if var not in own:
            return var in BUILTIN_NAMELESS
        if own[var] is not None:
            return own[var]
        kind = kinds[var]
        if kind is None:
            return True                 # Ren'Py's default kind, `adv`
        return kind not in seen and nameless(kind, seen | {kind})

    found = {var for var in own if nameless(var, frozenset({var}))}
    return found | {var for var in BUILTIN_NAMELESS if var not in own}


# Ren'Py's own NVL-mode Characters (renpy/common/00nvl_mode.rpy): the
# kind `nvl` and `nvl_narrator`. A game's own define of the name wins.
BUILTIN_NVL = frozenset({"nvl", "nvl_narrator"})


def nvl_characters(parses: list[tuple[str, FileParse]]) -> set[str]:
    """The variables whose Character speaks in NVL mode (docs/plan.md
    Phase 64 item 11), whose lines go into the built-in `nvl` box: an
    `NVLCharacter(...)`; a Character whose literal `kind=` is one, through
    a chain of kinds (`kind=nvl`); Ren'Py's own `nvl` and `nvl_narrator`
    the game does not define; and a plain `define x = y` naming one
    (`define narrator = nvl_narrator`, which makes narration NVL). An
    `ADVCharacter`, a Character with no `kind=` (Ren'Py's default kind,
    `adv`) and one whose `kind` the converter cannot read are not. A
    later define replaces an earlier one."""
    own: dict[str, bool | None] = {}
    kinds: dict[str, str | None] = {}
    aliases: dict[str, str] = {}
    for _rel, parsed in parses:
        for var, value in parsed.simple_defines.items():
            if _DOTTED_NAME_RE.fullmatch(value.strip()):
                aliases[var] = value.strip()
                own.pop(var, None)
        for var, (_source, statement) in parsed.character_defs.items():
            aliases.pop(var, None)
            m = _DEFINE_CHAR_RE.match(statement)
            kinds[var] = _literal_kind(statement)
            if m is not None and m.group(2) == "NVLCharacter":
                own[var] = True
            elif m is not None and m.group(2) == "ADVCharacter":
                own[var] = False
            else:
                # No literal kind: Ren'Py's default `adv`, or a kind the
                # converter cannot read.
                own[var] = None if kinds[var] is not None else False

    def nvl(var: str, seen: frozenset[str]) -> bool:
        if var in aliases:
            to = aliases[var]
            return to not in seen and nvl(to, seen | {to})
        if var not in own:
            return var in BUILTIN_NVL
        if own[var] is not None:
            return own[var]
        kind = kinds[var] or ""
        return kind not in seen and nvl(kind, seen | {kind})

    names = set(own) | set(aliases) | BUILTIN_NVL
    return {var for var in names if nvl(var, frozenset({var}))}


def nvl_list_length(parses: list[tuple[str, FileParse]]
                    ) -> tuple[int | None, str] | None:
    """The game's `config.nvl_list_length` (FileParse.nvl_list_length):
    the last file's that sets it, None when none does."""
    found = None
    for _rel, parsed in parses:
        if parsed.nvl_list_length is not None:
            found = parsed.nvl_list_length
    return found


def kind_names(characters: dict[str, str],
               kinds: dict[str, str]) -> dict[str, str]:
    """var -> display name for each Character with no name argument,
    taken from its `kind=` as Ren'Py does, through a chain of kinds;
    a kind with no name the converter knows gives none."""
    out: dict[str, str] = {}
    for var in kinds:
        seen, kind = {var}, kinds[var]
        while kind in kinds and kind not in characters and kind not in seen:
            seen.add(kind)
            kind = kinds[kind]
        if kind in characters:
            out[var] = characters[kind]
    return out
