"""Ren'Py's presentation the converter carries (docs/plan.md Phase 57
item 4; docs/extracting.md, "Colours and transitions").

Two readings, both of literals only:

- Speaker colours: a `define x = Character(...)`'s literal `color`,
  `who_color` and `what_color`, inherited through a literal `kind=`, as
  the manifest's `characters` entries (docs/content-format.md,
  "Characters").
- Transitions: a `with` expression (a clause on `scene`/`show`/`hide` or
  a bare `with` statement) as an item `transition`
  (docs/content-format.md, "Transitions"): Ren'Py's `dissolve` and
  `fade`, `Dissolve(t)`, `Fade(out, hold, in)` and names `define`d as
  any of those. Anything else is a cut, counted by name.

The parser keeps the raw statements (kinetic_extract.parser); this
module reads them, and the timeline applies them.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from . import text_tags
from .parser import (_DEFINE_CHAR_RE, _KEYWORD_ARG_RE, FileParse, Report,
                     _call_arguments, _literal_value, define_var)
from .sprites import split_top

# The colour forms Ren'Py's Color reads from a string, `#` optional:
# rgb, rgba, rrggbb, rrggbbaa.
_HEX_RE = re.compile(r"#?([0-9A-Fa-f]{3,4}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})")
_STRING_RE = re.compile(r"""("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')""")
_NUMBER_RE = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_NAME_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_CALL_RE = re.compile(r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*\(")

_COLOR_KEYS = ("color", "who_color", "what_color")
_BLACK = "#000000"


def normalize_color(text: str) -> str | None:
    """`#rrggbb` in lowercase for a colour string as Ren'Py's Color reads
    it (`#rgb`, `#rgba`, `#rrggbb`, `#rrggbbaa`, the `#` optional), its
    alpha dropped; None for anything else."""
    m = _HEX_RE.fullmatch(text.strip())
    if m is None:
        return None
    digits = m.group(1).lower()
    if len(digits) in (3, 4):
        digits = "".join(ch * 2 for ch in digits[:3])
    return "#" + digits[:6]


def _string_literal(value: str) -> str | None:
    """The text of a whole-value string literal, else None."""
    if _STRING_RE.fullmatch(value.strip()) is None:
        return None
    return _literal_value(value.strip())


# --- speaker colours ------------------------------------------------------

@dataclass(frozen=True)
class CharacterColors:
    """A Character define's colours, after `kind=` inheritance."""

    var: str
    source: str          # "game/script.rpy:3"
    order: int           # definition order across the walked files
    name_color: str | None
    text_color: str | None

    def entry(self) -> dict[str, str]:
        """The manifest `characters` entry."""
        out: dict[str, str] = {}
        if self.name_color:
            out["nameColor"] = self.name_color
        if self.text_color:
            out["textColor"] = self.text_color
        return out


@dataclass
class _Define:
    source: str
    statement: str
    order: int
    kind: str | None
    own: dict[str, str]          # "name" / "text" -> #rrggbb


def _read_define(statement: str, source: str, order: int,
                 reports: list[Report]) -> tuple[str, _Define] | None:
    """A Character define's own literal colours and `kind=` name; the
    colours it cannot read are reported."""
    m = _DEFINE_CHAR_RE.match(statement)
    if m is None:
        return None
    args = _call_arguments(statement, m.end())
    if args is None:
        return None
    found: dict[str, str] = {}
    kind = None
    for arg in args:
        kw = _KEYWORD_ARG_RE.fullmatch(arg)
        if kw is None:
            continue
        key, value = kw.group(1), kw.group(2).strip()
        if key == "kind":
            kind = value if _NAME_RE.fullmatch(value) else None
        elif key in _COLOR_KEYS:
            text = _string_literal(value)
            color = normalize_color(text) if text is not None else None
            if color is None:
                reports.append(Report(source, statement, (
                    f"Character {key}={value} is not a literal colour: "
                    "not converted")))
            else:
                found[key] = color
    own: dict[str, str] = {}
    name = found.get("who_color") or found.get("color")
    if name:
        own["name"] = name
    if "what_color" in found:
        own["text"] = found["what_color"]
    return define_var(m), _Define(source, statement, order, kind, own)


def character_colors(parses: list[tuple[str, FileParse]],
                     ) -> dict[str, CharacterColors]:
    """Variable -> colours of every Character define in the walked
    files, a later define of a variable replacing an earlier one (as
    Ren'Py's `define` does). A literal `kind=` naming another define
    inherits its colours under the define's own; any other `kind`
    (Ren'Py's `adv`, `nvl`, an expression) gives nothing. Unreadable
    colours are reported in their file's parse."""
    defines: dict[str, _Define] = {}
    order = 0
    for _rel, parsed in parses:
        for var, (source, statement) in parsed.character_defs.items():
            read = _read_define(statement, source, order, parsed.reports)
            order += 1
            if read is not None:
                defines[read[0]] = read[1]

    resolved: dict[str, dict[str, str]] = {}

    def colors_of(var: str, seen: frozenset[str]) -> dict[str, str]:
        if var in resolved:
            return resolved[var]
        define = defines[var]
        inherited: dict[str, str] = {}
        if define.kind in defines and define.kind not in seen:
            inherited = colors_of(define.kind, seen | {var})
        resolved[var] = {**inherited, **define.own}
        return resolved[var]

    out: dict[str, CharacterColors] = {}
    for var, define in defines.items():
        colors = colors_of(var, frozenset({var}))
        if colors:
            out[var] = CharacterColors(var, define.source, define.order,
                                       colors.get("name"),
                                       colors.get("text"))
    return out


# Where an object's Character comes in the definition order: after every
# define, so a define of the same name gives the colours.
OBJECT_ORDER = 1 << 30


def made_colors(var: str, source: str, arguments: tuple[tuple[str, str],
                                                       ...]
                ) -> CharacterColors | None:
    """The colours of a Character made as the story runs (an object's
    `self.c = Character(name, color=color)`, docs/plan.md Phase 60 item
    9q3) from its colour arguments worked out to texts, read as a
    define's are; None when it gives none."""
    found: dict[str, str] = {}
    for key, text in arguments:
        color = normalize_color(text) if key in _COLOR_KEYS else None
        if color is not None:
            found[key] = color
    name = found.get("who_color") or found.get("color")
    text = found.get("what_color")
    if not name and not text:
        return None
    return CharacterColors(var, source, OBJECT_ORDER, name, text)


def characters_table(candidates: list[dict[str, list[CharacterColors]]],
                     speakers: set[str], reports: list[Report],
                     name_colors: dict[str, str] | None = None,
                     ) -> dict[str, dict[str, str]]:
    """The manifest's `characters`: for each speaker an item shows, the
    colours of the first define (in definition order; several projects
    in project order) with that display name and a colour. A later
    define with the same name and other colours is reported.
    ``name_colors`` (speaker -> #rrggbb, SpeakerNameTags.name_colors)
    are the `{color}` tags over whole names, which give `nameColor` over
    any define's (`speaker_name_tags`)."""
    table: dict[str, dict[str, str]] = {}
    tagged = name_colors or {}
    for speaker in sorted(speakers):
        found = [c for per_project in candidates
                 for c in sorted(per_project.get(speaker, []),
                                 key=lambda c: c.order)]
        entry = found[0].entry() if found else {}
        if speaker in tagged:
            entry = {"nameColor": tagged[speaker],
                     **{k: v for k, v in entry.items() if k != "nameColor"}}
        if not entry:
            continue
        table[speaker] = entry
        if not found:
            continue
        first = found[0]
        for other in found[1:]:
            if other.entry() != first.entry():
                reports.append(Report(other.source, f"define {other.var}", (
                    f"speaker {speaker!r} has other colours here than at "
                    f"{first.source}: the first define is kept")))
    return table


# --- text tags in speaker names -------------------------------------------
#
# docs/plan.md Phase 66 item 8b; docs/extracting.md, "Colours and
# transitions", "Text tags in a name". Ren'Py draws a Character's name
# with its text tags, as it draws a line; the player draws `speaker` as
# written. So the converter reads a name's tags: a `{color}` over the
# whole name is the speaker's `nameColor`, and every other tag is left
# out, its text kept, as `characters` carries no other style.

# What a name's tag became.
NAME_COLOR = "nameColor"
STRIPPED = "stripped"


@dataclass(frozen=True)
class NameTag:
    """One tag of a speaker name, as written (`{b}`, `{color=#f00}`; a
    closer is not one of its own), what it became (NAME_COLOR or
    STRIPPED) and why."""

    tag: str
    became: str
    why: str

    def record(self) -> dict[str, str]:
        return {"tag": self.tag, "became": self.became, "why": self.why}


@dataclass(frozen=True)
class NameRead:
    """A speaker name read for its tags: the name shown (text_tags'
    plain text: the tags out, `{{` a brace), the `{color}` over the
    whole of it (#rrggbb, else None) and each tag."""

    shown: str
    color: str | None
    tags: tuple[NameTag, ...]


_NO_STYLE = ("stripped, its text kept: `characters` carries a name's "
             "colour only")


def read_name_tags(name: str, translated: bool = False) -> NameRead | None:
    """``name``'s text tags read (None when it shows as written, with no
    tag and no `{{`). A `{color=...}` whose colour covers every character
    the name shows but its spaces, with no other `{color}` inside it, is
    the name's colour; Ren'Py's colour forms are read (normalize_color),
    the alpha dropped. A colour over part of the name, one the converter
    cannot read, and every other tag (`{b}`, `{i}`, `{size}`, `{font}`,
    a pause, a game's own) are stripped, their text kept. A
    ``translated`` name (a language file's `speakers`) has every tag
    stripped: a translated name keeps its base name's colours
    (docs/content-format.md, "Characters")."""
    if text_tags.plain_text(name) == name:
        return None
    # Each tag opened: [tag as written, name, value]; for a `{color}`, the
    # index of its colour in `colours` (None for an unreadable one).
    opened: list[tuple[str, str, int | None]] = []
    colours: list[tuple[str, str | None]] = []   # (tag, #rrggbb or None)
    stack: list[int] = []      # the `{color}`s open, innermost last
    alt = 0
    done = False
    # The `{color}` in effect for each character shown but spaces.
    covering: list[int | None] = []
    i, n = 0, len(name)
    while i < n:
        ch = name[i]
        if ch == "{" and name[i + 1:i + 2] == "{":
            if not alt and not done:
                covering.append(stack[-1] if stack else None)
            i += 2
            continue
        end = name.find("}", i + 1) if ch == "{" else -1
        if ch != "{" or end < 0:
            if ch == "{":
                break          # starts no tag: the rest shows as written
            if not alt and not done and not ch.isspace():
                covering.append(stack[-1] if stack else None)
            i += 1
            continue
        tag = name[i:end + 1]
        body = name[i + 1:end]
        i = end + 1
        closer = body.startswith("/")
        tag_name = (body[1:] if closer else body).split("=", 1)[0]
        if closer:
            if tag_name == "color" and stack:
                stack.pop()
            elif tag_name == text_tags.ALT and alt:
                alt -= 1
            continue
        if tag_name == "color":
            colour = normalize_color(body.split("=", 1)[1]) \
                if "=" in body else None
            colours.append((tag, colour))
            stack.append(len(colours) - 1)
            opened.append((tag, tag_name, len(colours) - 1))
            continue
        if tag_name == text_tags.ALT:
            alt += 1
        elif tag_name == text_tags.DONE:
            done = True
        opened.append((tag, tag_name, None))
    whole: int | None = None
    if covering and covering[0] is not None \
            and all(c == covering[0] for c in covering) \
            and colours[covering[0]][1] is not None and not translated:
        whole = covering[0]
    tags: list[NameTag] = []
    for tag, tag_name, index in opened:
        if index is not None and index == whole:
            tags.append(NameTag(tag, NAME_COLOR, (
                "a colour over the whole name: the speaker's name colour, "
                "over a Character's who_color or color, as Ren'Py draws a "
                "text tag over its style's colour")))
        elif index is not None and translated:
            tags.append(NameTag(tag, STRIPPED, (
                "stripped, its text kept: a translated name keeps the base "
                "name's colours")))
        elif index is not None and colours[index][1] is None:
            tags.append(NameTag(tag, STRIPPED, (
                "not a colour the converter reads: stripped, its text "
                "kept")))
        elif index is not None:
            tags.append(NameTag(tag, STRIPPED, (
                "a colour over part of the name: stripped, its text kept, "
                "as `characters` colours a name whole")))
        elif tag.startswith("{#"):
            tags.append(NameTag(tag, STRIPPED, "a comment: left out"))
        else:
            tags.append(NameTag(tag, STRIPPED, _NO_STYLE))
    return NameRead(text_tags.plain_text(name),
                    colours[whole][1] if whole is not None else None,
                    tuple(tags))


@dataclass
class SpeakerNameTags:
    """What speaker_name_tags made of the names' tags: the manifest's
    names (``names``, the ledger's entries in item order), the colours
    for `characters` (shown name -> #rrggbb) and the language files'
    names (``languages``: tag -> entries)."""

    names: list[dict[str, Any]] = field(default_factory=list)
    name_colors: dict[str, str] = field(default_factory=dict)
    languages: dict[str, list[dict[str, Any]]] = field(default_factory=dict)

    def record(self) -> dict[str, Any] | None:
        """The build ledger's ``speakerNameTags``, None with no tag."""
        if not self.names and not self.languages:
            return None
        out: dict[str, Any] = {"names": self.names}
        if self.languages:
            out["languages"] = self.languages
        return out

    def summary(self) -> list[str]:
        """The run summary's line, none with no tag."""
        if not self.names and not self.languages:
            return []
        tags = [t for e in self.names for t in e["tags"]]
        coloured = sum(t["became"] == NAME_COLOR for t in tags)
        parts = [f"{len(tags)} in {len(self.names)} "
                 f"name{'s' if len(self.names) != 1 else ''} "
                 f"({coloured} a name colour, {len(tags) - coloured} "
                 "stripped)"] if self.names else []
        lang_tags = sum(len(e["tags"]) for entries in self.languages.values()
                        for e in entries)
        if self.languages:
            parts.append(f"{lang_tags} in translated names, stripped")
        return ["speaker name tags: " + "; ".join(parts)]


def speaker_name_tags(records: list[Any],
                      tables: list[dict[str, list[CharacterColors]]],
                      reports: list[Report]) -> SpeakerNameTags:
    """Read the text tags of every item's `speaker` (records: the item
    records, their `[name]` fields filled), in place: the speaker becomes
    the name shown (read_name_tags), a name showing nothing narration;
    each record keeps the name as written in ``written_speaker`` (unless
    it holds one already, the name before its fields were filled), which
    the translations are looked up by. Each project's speaker colours
    (``tables``) move to the name shown. A `{color}` over the whole name
    gives the name's colour; another such colour for the same name shown
    is reported, the first kept, as is a Character's other `who_color`
    or `color`, which the tag's colour wins over."""
    out = SpeakerNameTags()
    entries: dict[str, dict[str, Any]] = {}
    colour_at: dict[str, tuple[str, str]] = {}   # shown -> (colour, source)
    untagged: set[str] = set()
    for record in records:
        name = record.item.get("speaker")
        if not isinstance(name, str):
            continue
        read = read_name_tags(name)
        if read is None:
            untagged.add(name)
            continue
        entry = entries.get(name)
        if entry is None:
            entry = {"name": name, "speaker": read.shown if read.shown.strip()
                     else None, "source": record.source, "lines": 0,
                     "tags": [t.record() for t in read.tags]}
            if read.color is not None:
                entry[NAME_COLOR] = read.color
            entries[name] = entry
            out.names.append(entry)
            _note_name_colour(name, read, record.source, tables, colour_at,
                              out, entry, reports)
        if not record.skipped:
            entry["lines"] += 1
        if record.written_speaker is None:
            record.written_speaker = name
        if read.shown.strip():
            record.item["speaker"] = read.shown
            record.notes.append(
                f"speaker {name!r} drawn as {read.shown!r}: its text tags "
                "read (ledger speakerNameTags)")
        else:
            del record.item["speaker"]
            record.notes.append(
                f"speaker {name!r} shows no text without its tags: "
                "narration, with no name shown")
    for entry in out.names:
        shown = entry["speaker"]
        if entry.get(NAME_COLOR) is not None and shown in untagged \
                and colour_at.get(shown, ("", ""))[1] == entry["source"]:
            # One `characters` key for both: the untagged lines take the
            # colour too.
            reports.append(Report(entry["source"], f"speaker {shown!r}", (
                f"speaker {shown!r} also speaks with no colour tag: its "
                f"lines there take the name colour {entry[NAME_COLOR]} "
                "too, as `characters` colours a name everywhere")))
    for table in tables:
        for name, entry in entries.items():
            if name not in table or entry["speaker"] is None:
                continue
            known = table.setdefault(entry["speaker"], [])
            for colours in table.pop(name):
                if colours not in known:
                    known.append(colours)
            known.sort(key=lambda c: c.order)
    return out


def _note_name_colour(name: str, read: NameRead, source: str,
                      tables: list[dict[str, list[CharacterColors]]],
                      colour_at: dict[str, tuple[str, str]],
                      out: SpeakerNameTags, entry: dict[str, Any],
                      reports: list[Report]) -> None:
    """Keep a name's whole-name colour for `characters`
    (speaker_name_tags)."""
    if read.color is None or not read.shown.strip():
        return
    first = colour_at.get(read.shown)
    if first is not None:
        if first[0] != read.color:
            entry["note"] = (f"another colour than {first[0]} at "
                             f"{first[1]}: the first is kept")
            reports.append(Report(source, f"speaker {name!r}", (
                f"speaker {read.shown!r} has another colour in its name's "
                f"tags here than at {first[1]}: the first is kept")))
        return
    colour_at[read.shown] = (read.color, source)
    out.name_colors[read.shown] = read.color
    defined = sorted((c for table in tables for c in table.get(name, [])
                      if c.name_color is not None), key=lambda c: c.order)
    if defined and defined[0].name_color != read.color:
        own = defined[0]
        entry["note"] = (f"the Character's name colour {own.name_color} "
                         f"({own.source}) gives way to the tag's, as "
                         "Ren'Py draws a text tag over who_color")


def translated_name_tags(lang_files: list[dict[str, Any]],
                         out: SpeakerNameTags) -> None:
    """Read the text tags of each language file's `speakers` in place,
    as speaker_name_tags reads the manifest's, every tag stripped (a
    translated name keeps the base name's colours); a name showing
    nothing is left out, so the base name shows."""
    for data in lang_files:
        speakers = data.get("speakers")
        if not isinstance(speakers, dict):
            continue
        for key in list(speakers):
            name = speakers[key]
            read = read_name_tags(name, translated=True) \
                if isinstance(name, str) else None
            if read is None:
                continue
            entry = {"speaker": key, "name": name,
                     "shown": read.shown if read.shown.strip() else None,
                     "tags": [t.record() for t in read.tags]}
            out.languages.setdefault(data["language"], []).append(entry)
            if read.shown.strip():
                speakers[key] = read.shown
            else:
                del speakers[key]
        if not speakers:
            del data["speakers"]


# --- transitions ----------------------------------------------------------
#
# docs/content-format.md, "Transitions" and "Shakes", holds the table of
# Ren'Py's own transitions as Kinetic writes them, which this reads (from
# renpy/common/00definitions.rpy, renpy/display/transition.py,
# movetransition.py and motion.py).

# Ren'Py's own transitions as its definitions write them; a game's own
# `define` of the same name wins, as in Ren'Py.
_DIRECTIONS = ("right", "left", "up", "down")
_CROP_MODES: dict[str, tuple[str, str]] = {
    **{f"{kind}{d}": (kind, d) for kind in ("wipe", "slide", "slideaway")
       for d in _DIRECTIONS},
    "irisout": ("iris", "out"), "irisin": ("iris", "in")}
_PUSH_MODES = {f"push{d}": ("push", d) for d in _DIRECTIONS}
_EDGE_NAMES = ("right", "left", "top", "bottom")
# The transforms Ren'Py's move transitions enter from and leave to.
_EDGES = {"_moveright": "right", "offscreenright": "right",
          "_moveleft": "left", "offscreenleft": "left",
          "_movetop": "top", "_movebottom": "bottom"}
# Ren'Py's warpers as motion's easings (None: linear).
_WARPS = {"None": None, "_warper.linear": None, "_warper.ease": "ease",
          "_warper.easein": "easein", "_warper.easeout": "easeout",
          "_ease_time_warp": "ease", "_ease_in_time_warp": "easein",
          "_ease_out_time_warp": "easeout"}
_ZOOM_CALL = "_kinetic_zoom"   # Ren'Py's zoomin, zoomout and zoominout


def _builtin_defines() -> dict[str, str]:
    out = {
        "dissolve": "Dissolve(0.5)",
        "fade": "Fade(0.5, 0.0, 0.5)",
        "pixellate": "Pixellate(1.0, 5)",
        **{name: f'CropMove(1.0, "{name}")' for name in _CROP_MODES},
        **{name: f'PushMove(1.0, "{name}")' for name in _PUSH_MODES},
        "zoomin": f'{_ZOOM_CALL}("in")',
        "zoomout": f'{_ZOOM_CALL}("out")',
        "zoominout": f'{_ZOOM_CALL}("inout")',
        "vpunch": ("Move((0, 10), (0, -10), .10, bounce=True, repeat=True, "
                   "delay=.275)"),
        "hpunch": ("Move((15, 0), (-15, 0), .10, bounce=True, repeat=True, "
                   "delay=.275)"),
        "blinds": 'ImageDissolve(Tile("blindstile.png"), 1.0, 8)',
        "squares": 'ImageDissolve(Tile("squarestile.png"), 1.0, 256)',
    }
    for prefix, (warp, warp_in, warp_out) in (
            ("move", ("None", "None", "None")),
            ("ease", ("_warper.ease", "_warper.easein", "_warper.easeout"))):
        out[prefix] = f"MoveTransition(0.5, time_warp={warp})"
        for edge in _EDGE_NAMES:
            out[f"{prefix}in{edge}"] = (
                f"MoveTransition(0.5, enter=_move{edge}, time_warp={warp}, "
                f"enter_time_warp={warp_in})")
            out[f"{prefix}out{edge}"] = (
                f"MoveTransition(0.5, leave=_move{edge}, time_warp={warp}, "
                f"leave_time_warp={warp_out})")
    return out


BUILTIN_DEFINES = _builtin_defines()
DISSOLVE_SECONDS = 0.5
MAX_SECONDS = 5.0       # docs/content-schema.json, $defs/transitionSeconds
SHAKE_MAX_SECONDS = 10.0   # $defs/shake
SHAKE_MIN_PERIOD = 0.01
# Ren'Py's tiles are 50 of the game's pixels (squarestile.png,
# blindstile.png); place_presentation scales them to the stage.
GAME_TILE = 50
_TILES = {"squarestile.png": ("squares", 256), "blindstile.png": ("blinds", 8)}
# A key the timeline replaces: an imageDissolve step's mask as written
# (a file or an image name), until the picture is found and shipped.
MASK = "mask"
# The key the timeline puts the mask's file under in such a step, until
# the item is emitted: (ledger rel, path, source ref).
MASK_FILE = "\0maskFile"
# Ren'Py's ZoomInOut zooms an entering picture from 0.01 and a leaving one
# to it.
ZOOM_FROM = 0.01
# Where Ren'Py's move transitions bring a sprite in from and take it out
# to (renpy/common/00definitions.rpy's _moveright and the rest): its
# position and anchor past that edge of the screen.
EDGE_STATE: dict[str, dict[str, Any]] = {
    "right": {"xpos": (1.0, True), "xanchor": (0.0, True)},
    "left": {"xpos": (0.0, True), "xanchor": (1.0, True)},
    "top": {"ypos": (0.0, True), "yanchor": (1.0, True)},
    "bottom": {"ypos": (1.0, True), "yanchor": (0.0, True)},
}
_FRAME_SECONDS = round(1 / 60, 4)


@dataclass(frozen=True)
class MoveSpec:
    """A move transition read (docs/plan.md Phase 65 item 12): the
    sprites a `show` puts somewhere else move there from their old place,
    those that enter come in from ``enter``'s stage edge (`right`, `left`,
    `top`, `bottom`) and those that leave go out to ``leave``'s, over
    ``seconds``, each with its easing (motion's names, None linear); for
    Ren'Py's zooms, ``zoom`` (`in`, `out`, `inout`): a new scene grows or
    shrinks (a `zoom` transition), a sprite that enters zooms in and one
    that leaves zooms out."""

    seconds: float
    ease: str | None = None
    enter: str | None = None
    enter_ease: str | None = None
    leave: str | None = None
    leave_ease: str | None = None
    zoom: str | None = None


@dataclass(frozen=True)
class Resolved:
    """A `with` expression read: the item `transition` (one step, or a
    list of steps), the `shake` (offsets in the game's pixels), the hold
    a `Pause` makes, the move a MoveTransition makes, or the name it is
    cut under, and any notes about how it was read. ``deferred``: the
    layer dict form, which Ren'Py applies at the next interaction, as
    `renpy.transition` does."""

    transition: Any = None
    cut: str | None = None
    notes: tuple[str, ...] = ()
    shake: dict[str, Any] | None = None
    hold: float | None = None
    move: MoveSpec | None = None
    deferred: bool = False
    # The expression as written (the timeline's counts and notes).
    expr: str = ""
    # How long Ren'Py's `with` waits for it, where a chain's rule differs
    # from ``waits``'s sum (docs/plan.md Phase 66 item 5b): a
    # ComposeTransition waits for its `trans` only, a MultipleTransition
    # for each part in turn, its `Pause` holds included.
    seconds: float | None = None

    @property
    def read(self) -> bool:
        """Whether anything was read (not a cut)."""
        return (self.transition is not None or self.shake is not None
                or self.hold is not None or self.move is not None)

    @property
    def waits(self) -> float:
        """How long Ren'Py's `with` waits for it (docs/plan.md Phase 66
        item 5b): ``seconds`` where a chain sets it, else its
        transition's, shake's and move's seconds; a `Pause`'s hold is a
        timed pause of its own, not counted here."""
        if self.seconds is not None:
            return self.seconds
        total = transition_seconds(self.transition)
        if self.shake is not None:
            total += float(self.shake.get("seconds", 0))
        if self.move is not None:
            total += self.move.seconds
        return round(total, 6)

    @property
    def waits_beyond(self) -> float:
        """The seconds Ren'Py's `with` waits beyond its item `transition`:
        a punch's or shake's, a move transition's (docs/plan.md Phase 66
        item 5b)."""
        return max(round(self.waits - transition_seconds(self.transition),
                         6), 0.0)


def _number(value: str | None) -> float | None:
    if value is None or _NUMBER_RE.fullmatch(value.strip()) is None:
        return None
    return float(value)


def _bool(value: str | None, default: bool) -> bool | None:
    """A `True`/`False` literal (or 1/0), ``default`` when absent; None
    for anything else."""
    if value is None:
        return default
    text = value.strip()
    if text in ("True", "1"):
        return True
    if text in ("False", "0", "None"):
        return False
    return None


def _literal(value: str | None) -> Any:
    """A Python literal (a number, a tuple of numbers), else None."""
    if value is None:
        return None
    try:
        return ast.literal_eval(value.strip())
    except (ValueError, SyntaxError, TypeError, MemoryError,
            RecursionError):
        return None


def _call_args(expr: str) -> tuple[str, list[str], dict[str, str]] | None:
    """(callee, positional, keyword) of a whole-expression call."""
    m = _CALL_RE.match(expr)
    if m is None:
        return None
    args = _call_arguments(expr, m.end())
    if args is None:
        return None
    # The call must be the whole expression.
    depth_end = _call_end(expr, m.end())
    if depth_end is None or expr[depth_end:].strip():
        return None
    positional: list[str] = []
    keyword: dict[str, str] = {}
    for arg in args:
        kw = _KEYWORD_ARG_RE.fullmatch(arg)
        if kw is None:
            positional.append(arg)
        else:
            keyword[kw.group(1)] = kw.group(2).strip()
    callee = m.group(1)
    if callee.startswith("renpy.") or callee.startswith("store."):
        callee = callee.split(".", 1)[1]
    return callee, positional, keyword


def _call_end(text: str, start: int) -> int | None:
    """The index after the `)` closing the call opened before `start`."""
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
    return None


def _arg(positional: list[str], keyword: dict[str, str], index: int,
         *names: str) -> str | None:
    if index < len(positional):
        return positional[index]
    for name in names:
        if name in keyword:
            return keyword[name]
    return None


def _clamp(value: float, low: float, what: str,
           notes: list[str], high: float = MAX_SECONDS) -> float:
    clamped = min(max(value, low), high)
    if clamped != value:
        notes.append(f"{what} {value:g} s clamped to {clamped:g} s")
    return clamped


def _seconds(text: str | None, name: str, notes: list[str],
             default: float | None = None) -> float | None:
    """A transition's time above 0, clamped to 5 s; None for a time that
    is not a number literal or not above 0."""
    seconds = _number(text) if text is not None else default
    if seconds is None or seconds <= 0:
        return None
    return _clamp(seconds, 0, f"{name} time", notes)


def _dissolve(positional: list[str], keyword: dict[str, str],
              name: str) -> Resolved:
    seconds = _number(_arg(positional, keyword, 0, "time"))
    if seconds is None:
        return Resolved(None, name)
    if seconds <= 0:
        return Resolved(None, f"{name}({seconds:g})")
    notes: list[str] = []
    seconds = _clamp(seconds, 0, f"{name} time", notes)
    return Resolved({"kind": "dissolve", "seconds": seconds}, None,
                    tuple(notes))


def _fade(positional: list[str], keyword: dict[str, str],
          name: str) -> Resolved:
    times = [_number(_arg(positional, keyword, 0, "out_time")),
             _number(_arg(positional, keyword, 1, "hold_time")),
             _number(_arg(positional, keyword, 2, "in_time"))]
    if any(t is None for t in times):
        return Resolved(None, name)
    notes: list[str] = []
    out, hold, fade_in = (_clamp(t, 0, f"{name} {part}", notes)
                          for t, part in zip(times, ("out", "hold", "in")))
    if out == 0 and fade_in == 0:
        return Resolved(None, f"{name}(0, {hold:g}, 0)")
    step: dict[str, Any] = {"kind": "fade", "out": out, "hold": hold,
                            "in": fade_in}
    color_arg = keyword.get("color")
    if color_arg is None and len(positional) > 3:
        color_arg = positional[3]
    if color_arg is not None:
        color = _colour(color_arg)
        if color is None:
            notes.append(f"{name} colour {color_arg} drawn as black (not a "
                         "colour the converter reads)")
        elif color != _BLACK:
            step["color"] = color
    return Resolved(step, None, tuple(notes))


def _colour(text: str) -> str | None:
    """A literal colour (`"#fff"`, `Color("#fff")`, `(255, 255, 255)`) as
    `#rrggbb`, else None."""
    text = text.strip()
    call = _call_args(text)
    if call is not None and call[0] == "Color" and len(call[1]) == 1:
        text = call[1][0]
    literal = _string_literal(text)
    if literal is not None:
        return normalize_color(literal)
    got = _literal(text)
    if isinstance(got, tuple) and len(got) in (3, 4) and all(
            isinstance(v, int) and 0 <= v <= 255 for v in got):
        return "#" + "".join(f"{v:02x}" for v in got[:3])
    return None


def _crop(positional: list[str], keyword: dict[str, str], name: str,
          modes: dict[str, tuple[str, str]]) -> Resolved:
    """CropMove's and PushMove's modes as their kinds."""
    notes: list[str] = []
    seconds = _seconds(_arg(positional, keyword, 0, "time"), name, notes)
    mode_arg = _arg(positional, keyword, 1, "mode")
    mode = _string_literal(mode_arg) if mode_arg is not None else (
        "slideright" if name == "CropMove" else "pushright")
    if seconds is None or mode not in modes:
        return Resolved(None, name)
    kind, direction = modes[mode]
    return Resolved({"kind": kind, "direction": direction,
                     "seconds": seconds}, None, tuple(notes))


def _pixellate(positional: list[str], keyword: dict[str, str],
               name: str) -> Resolved:
    notes: list[str] = []
    seconds = _seconds(_arg(positional, keyword, 0, "time"), name, notes)
    steps = _number(_arg(positional, keyword, 1, "steps"))
    if seconds is None or steps is None or steps != int(steps) or steps < 1:
        return Resolved(None, name)
    if steps > 16:
        notes.append(f"{name} steps {steps:g} drawn as 16")
    return Resolved({"kind": "pixellate", "seconds": seconds,
                     "steps": min(int(steps), 16)}, None, tuple(notes))


def _image_dissolve(positional: list[str], keyword: dict[str, str],
                    name: str) -> Resolved:
    """ImageDissolve: Ren'Py's own tiles as `squares` and `blinds`, any
    other picture as `imageDissolve` with its mask as written (``MASK``,
    which the timeline finds and the asset pass ships)."""
    notes: list[str] = []
    image = _arg(positional, keyword, 0, "image")
    seconds = _seconds(_arg(positional, keyword, 1, "time"), name, notes)
    ramp = _number(_arg(positional, keyword, 2, "ramplen"))
    reverse = _bool(keyword.get("reverse"), False)
    if image is None or seconds is None or reverse is None or (
            ramp is not None and (ramp != int(ramp) or ramp < 1)):
        return Resolved(None, name)
    ramp_len = 8 if ramp is None else int(ramp)
    if "ramp" in keyword or keyword.get("ramptype", "'linear'").strip(
            "\"'") != "linear":
        return Resolved(None, name)
    if "time_warp" in keyword and keyword["time_warp"] != "None":
        notes.append(f"{name} time_warp not carried: its time runs evenly")
    tile = _call_args(image.strip())
    if tile is not None and tile[0] in ("Tile", "im.Tile"):
        inner = _string_literal(tile[1][0]) if len(tile[1]) == 1 else None
        kind_ramp = _TILES.get(inner or "")
        if kind_ramp is None or kind_ramp[1] != ramp_len or reverse:
            return Resolved(None, name)
        return Resolved({"kind": kind_ramp[0], "seconds": seconds,
                         "tile": GAME_TILE}, None, tuple(notes))
    mask = _string_literal(image)
    if not mask:
        return Resolved(None, name)
    if ramp_len > 256:
        notes.append(f"{name} ramplen {ramp_len} drawn as 256")
    step: dict[str, Any] = {"kind": "imageDissolve", MASK: mask,
                            "seconds": seconds}
    if ramp_len != 8:
        step["ramp"] = min(ramp_len, 256)
    if reverse:
        step["reverse"] = True
    return Resolved(step, None, tuple(notes))


def _offset(value: Any) -> tuple[float, float] | None:
    """A Move position as a stage offset in the game's pixels: `(x, y)`
    or `(x, y, 0, 0)` of ints (a float is a fraction of the screen, not
    read; 0.0 is 0)."""
    if not isinstance(value, tuple) or len(value) not in (2, 4):
        return None
    if len(value) == 4 and any(v != 0 for v in value[2:]):
        return None
    out = []
    for v in value[:2]:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        if isinstance(v, float) and v != 0:
            return None
        out.append(float(v))
    return out[0], out[1]


def _num_out(v: float) -> int | float:
    return int(v) if float(v).is_integer() else round(v, 4)


def _move_shake(positional: list[str], keyword: dict[str, str],
                name: str) -> Resolved:
    """`Move(a, b, period, repeat=, bounce=, delay=)` as a transition: the
    screen moved between offsets ``a`` and ``b`` for ``delay`` seconds, a
    `shake` (docs/content-format.md, "Shakes"): a triangle wave when the
    offsets mirror each other on one axis (or both alike), else a path."""
    notes: list[str] = []
    a = _offset(_literal(_arg(positional, keyword, 0, "startpos")))
    b = _offset(_literal(_arg(positional, keyword, 1, "endpos")))
    period = _number(_arg(positional, keyword, 2, "time"))
    repeat = _bool(keyword.get("repeat"), False)
    bounce = _bool(keyword.get("bounce"), False)
    delay = _number(keyword.get("delay"))
    if a is None or b is None or period is None or period <= 0 \
            or repeat is None or bounce is None:
        return Resolved(None, name)
    if delay is None:
        if repeat:
            return Resolved(None, name)
        delay = period
    if delay <= 0 or (not repeat and delay > period + 1e-9):
        # It would hold at its end, which a shake does not draw.
        return Resolved(None, name)
    if keyword.get("time_warp", "None") != "None":
        notes.append(f"{name} time_warp not carried: the shake runs evenly")
    seconds = _clamp(delay, 0, f"{name} delay", notes, SHAKE_MAX_SECONDS)
    shake: dict[str, Any] = {}
    (ax, ay), (bx, by) = a, b
    if bounce and ax == -bx and ay == -by and ax != 0 and (ay == 0 or ay == ax):
        shake.update(amplitude=_num_out(abs(ax)),
                     axis="x" if ay == 0 else "both")
        if ax < 0:
            shake = {"path": [[_num_out(ax), _num_out(ay)],
                              [_num_out(bx), _num_out(by)],
                              [_num_out(ax), _num_out(ay)]]}
    elif bounce and ax == 0 and bx == 0 and ay == -by and ay > 0:
        shake.update(amplitude=_num_out(ay), axis="y")
    elif a == b:
        return Resolved(None, name)
    else:
        points = [a, b, a] if bounce else [a, b]
        shake["path"] = [[_num_out(x), _num_out(y)] for x, y in points]
    shake["seconds"] = seconds
    shake["period"] = max(period, SHAKE_MIN_PERIOD)
    return Resolved(None, None, tuple(notes), shake=shake)


def _cookbook_shake(positional: list[str], keyword: dict[str, str],
                    name: str) -> Resolved:
    """The Ren'Py cookbook's `Shake(start, time, dist=d)`: a new random
    offset of up to ``d`` pixels on both axes each frame, fading out over
    ``time``, from a start of `(0, 0, 0, 0)`."""
    notes: list[str] = []
    start = _literal(_arg(positional, keyword, 0, "start"))
    seconds = _number(_arg(positional, keyword, 1, "time"))
    dist = _number(keyword.get("dist", "100.0"))
    if start is None or not isinstance(start, tuple) or any(
            v != 0 for v in start) or seconds is None or seconds <= 0 \
            or dist is None or dist <= 0:
        return Resolved(None, name)
    seconds = _clamp(seconds, 0, f"{name} time", notes, SHAKE_MAX_SECONDS)
    return Resolved(None, None, tuple(notes), shake={
        "amplitude": _num_out(dist), "axis": "both", "wave": "random",
        "decay": "linear", "seconds": seconds, "period": _FRAME_SECONDS})


def _move_transition(positional: list[str], keyword: dict[str, str],
                     name: str) -> Resolved:
    """`MoveTransition(delay, enter=, leave=, time_warp=, enter_time_warp=,
    leave_time_warp=)`: sprites' layer motion (MoveSpec)."""
    notes: list[str] = []
    seconds = _seconds(_arg(positional, keyword, 0, "delay"), name, notes)
    if seconds is None:
        return Resolved(None, name)
    warps = {}
    for key in ("time_warp", "enter_time_warp", "leave_time_warp"):
        text = keyword.get(key, "None")
        if text not in _WARPS:
            notes.append(f"{name} {key}={text} drawn as linear")
        warps[key] = _WARPS.get(text)
    edges = {}
    for key in ("enter", "leave"):
        text = keyword.get(key, "None")
        if text != "None" and text not in _EDGES:
            notes.append(f"{name} {key}={text} not carried: no edge the "
                         "converter reads")
        edges[key] = _EDGES.get(text)
    if keyword.get("layers", "['master']").replace('"', "'") not in (
            "['master']", "('master',)"):
        notes.append(f"{name} layers={keyword['layers']} read as the "
                     "scene's layer only")
    return Resolved(None, None, tuple(notes), move=MoveSpec(
        seconds, warps["time_warp"], edges["enter"],
        warps["enter_time_warp"], edges["leave"], warps["leave_time_warp"]))


def _steps_of(got: Resolved) -> list[dict[str, Any]]:
    tr = got.transition
    if tr is None:
        return []
    return list(tr) if isinstance(tr, list) else [tr]


def _joined(steps: list[dict[str, Any]]) -> Any:
    if not steps:
        return None
    return steps[0] if len(steps) == 1 else steps


def _compose(positional: list[str], keyword: dict[str, str], name: str,
             defines: dict[str, str], depth: int) -> Resolved:
    """`ComposeTransition(trans, before=, after=)`: its shake (a punch
    before or after) and its transition (``trans``'s, else another
    part's), the parts that are neither noted."""
    parts = [("trans", _arg(positional, keyword, 0, "trans")),
             ("before", _arg(positional, keyword, 1, "before")),
             ("after", _arg(positional, keyword, 2, "after"))]
    if parts[0][1] is None:
        return Resolved(None, name)
    notes: list[str] = []
    shake = None
    steps: list[dict[str, Any]] = []
    # Ren'Py waits for `trans` alone: `before` and `after` run inside it.
    waits: float | None = None
    for role, text in parts:
        if text is None or text.strip() == "None":
            continue
        got = resolve_transition(text, defines, depth + 1)
        notes.extend(got.notes)
        if role == "trans" and got.read:
            waits = got.waits
        if got.shake is not None and shake is None:
            shake = got.shake
        if got.transition is not None and not steps:
            steps = _steps_of(got)
        elif got.transition is not None or got.move is not None \
                or (got.shake is None and got.hold is None):
            notes.append(f"{name} part {role}={text} not carried")
    if shake is None and not steps:
        return Resolved(None, name, tuple(notes))
    return Resolved(_joined(steps), None, tuple(notes), shake=shake,
                    seconds=waits)


def _scene(text: str) -> str | None:
    """A MultipleTransition scene: `old`, `new`, or a solid colour as
    `#rrggbb`; None for anything else."""
    text = text.strip()
    if text == "False":
        return "old"
    if text == "True":
        return "new"
    call = _call_args(text)
    if call is not None and call[0] == "Solid" and call[1]:
        return _colour(call[1][0])
    literal = _string_literal(text)
    if literal is not None:
        if literal == "black":
            return _BLACK
        if literal == "white":
            return "#ffffff"
        return normalize_color(literal) if literal.startswith("#") else None
    return None


def _multiple(positional: list[str], keyword: dict[str, str], name: str,
              defines: dict[str, str], depth: int) -> Resolved:
    """`MultipleTransition([scene, transition, scene, ...])`: a dissolve
    to a solid colour, any `Pause` on it, and a dissolve away become a
    fade through that colour; a transition between two pictures is kept
    as it is; a punch between them is the shake, its `delay` the parts
    before it (Phase 67 item 10); a `Pause` on a picture after the first
    change is a later `dissolve` step of its seconds,
    which draws nothing (docs/plan.md Phase 66 item 5c). A strobe
    becomes a chain of fades (docs/content-format.md, "Transitions").
    `Pause`s alone on the new screen are a hold of their seconds, as one
    `Pause` is (Phase 67 item 6)."""
    if len(positional) != 1 or keyword:
        return Resolved(None, name)
    text = positional[0].strip()
    if not (text.startswith(("[", "(")) and text.endswith(("]", ")"))):
        return Resolved(None, name)
    elements = [e for e in split_top(text[1:-1]) if e]
    if len(elements) < 3 or len(elements) % 2 == 0:
        return Resolved(None, name)
    scenes = [_scene(e) for e in elements[0::2]]
    trans = [resolve_transition(e, defines, depth + 1)
             for e in elements[1::2]]
    if any(s is None for s in scenes):
        return Resolved(None, name)
    notes: list[str] = [n for t in trans for n in t.notes]

    def picture(s: str | None) -> bool:
        return s in ("old", "new")

    def dissolve_seconds(got: Resolved) -> float | None:
        tr = got.transition
        if isinstance(tr, dict) and tr.get("kind") == "dissolve":
            return float(tr["seconds"])
        return None

    steps: list[dict[str, Any]] = []
    # The steps that are a `Pause` on a picture after the first step
    # (docs/plan.md Phase 66 item 5c), by identity, and the hold waiting
    # to be written as one.
    holds: list[dict[str, Any]] = []
    held = 0.0
    leading = 0.0
    # How many `Pause`s come before the first change, and whether each
    # shows the new screen (a `True` scene after it): a chain of them
    # alone is a hold of it.
    leading_pauses = 0
    leading_new = True
    shake = None

    def put_held() -> None:
        nonlocal held
        while held > 0:
            part = min(held, MAX_SECONDS)
            step = {"kind": "dissolve", "seconds": round(part, 6)}
            steps.append(step)
            holds.append(step)
            held = round(held - part, 6)

    k = 0
    while k < len(trans):
        got, before, after = trans[k], scenes[k], scenes[k + 1]
        out = dissolve_seconds(got)
        if got.hold is not None and picture(before) and picture(after) \
                and got.transition is None and got.shake is None:
            # A `Pause` on a picture: once a step has changed the picture,
            # the screen held, a later step of the chain that draws
            # nothing (the same picture on both sides); before any, no
            # step can hold the picture before (the first step is the
            # change), so the change starts at once.
            if steps:
                held = round(held + got.hold, 6)
            else:
                leading = round(leading + got.hold, 6)
                leading_pauses += 1
                leading_new = leading_new and after == "new"
            k += 1
            continue
        put_held()
        if out is not None and picture(before) and not picture(after):
            colour, hold, j = after, 0.0, k + 1
            while j < len(trans) and trans[j].hold is not None \
                    and scenes[j + 1] == colour:
                hold += trans[j].hold
                j += 1
            fade_in = dissolve_seconds(trans[j]) if j < len(trans) else None
            if fade_in is None or not picture(scenes[j + 1]):
                return Resolved(None, name, tuple(notes))
            step: dict[str, Any] = {"kind": "fade", "out": out,
                                    "hold": min(hold, MAX_SECONDS),
                                    "in": fade_in}
            if colour != _BLACK:
                step["color"] = colour
            steps.append(step)
            k = j + 1
            continue
        if not (picture(before) and picture(after)):
            return Resolved(None, name, tuple(notes))
        if got.shake is not None:
            if shake is None:
                # Ren'Py runs the parts in turn: a punch after a dissolve
                # starts once the dissolve ends (docs/plan.md Phase 67
                # item 10), its `delay` the seconds of the parts before.
                shake = _shake_after(got.shake, round(sum(
                    t.waits + (t.hold or 0.0) for t in trans[:k]), 6))
        elif got.transition is not None:
            steps.extend(_steps_of(got))
        elif got.hold is None:
            return Resolved(None, name, tuple(notes))
        k += 1
    put_held()
    if holds and len(steps) > 16:
        # The chain's own steps first: its holds go, as before item 5c.
        steps = [s for s in steps if not any(s is h for h in holds)]
        notes.append(f"{name}: its Pause holds not carried as steps (more "
                     "than 16 steps); a moveOn still counts their time")
    elif leading and steps:
        notes.append(f"{name}: a Pause of {leading:g} s before its first "
                     "change not carried (the change starts at once); a "
                     "moveOn still counts its time")
    if len(steps) > 16:
        return Resolved(None, name, tuple(notes))
    if not steps and shake is None and leading_pauses and leading_new:
        # `Pause`s alone, each showing the new screen (`[False, Pause(1),
        # True]`): Ren'Py shows it for their seconds, as `Pause(1)` does,
        # a timed pause (docs/plan.md Phase 67 item 6).
        return Resolved(None, None, tuple(notes), hold=leading)
    if not steps and shake is None:
        return Resolved(None, name, tuple(notes))
    # Ren'Py runs each part in turn: it waits for all of them.
    waits = round(sum(t.waits + (t.hold or 0.0) for t in trans), 6)
    return Resolved(_joined(steps), None, tuple(notes), shake=shake,
                    seconds=waits)


def _shake_after(shake: dict[str, Any], seconds: float) -> dict[str, Any]:
    """``shake`` starting ``seconds`` later: its `delay`
    (docs/content-format.md, "Shakes") grown by them."""
    if seconds <= 0:
        return shake
    return {**shake, "delay": round(float(shake.get("delay", 0)) + seconds,
                                    6)}


def _layer_dict(expr: str, defines: dict[str, str],
                depth: int) -> Resolved | None:
    """`{"master": X, ...}`: X, which Ren'Py runs at the next interaction
    (``deferred``), the other layers' entries noted as left out; None
    when ``expr`` is no dict literal. A `None` entry (`{None: Y, ...}`)
    is Y run at once, as a plain `with Y`: Ren'Py's `with_statement` sets
    the layers' entries and then runs `do_with(Y)`, an interaction that
    starts them all and waits for Y, the whole screen's (docs/plan.md
    Phase 67 item 2c); a `None` value there is no transition, the other
    entries waiting for the next interaction as without it."""
    if not (expr.startswith("{") and expr.endswith("}")):
        return None
    entries = [e for e in split_top(expr[1:-1]) if e]
    master: str | None = None
    whole: str | None = None
    others: list[str] = []
    for entry in entries:
        pair = split_top(entry, ":")
        if len(pair) != 2:
            return Resolved(None, _cut_name(expr))
        key, value = pair
        layer = _string_literal(key)
        if layer == "master":
            master = value
        elif key.strip() == "None" and value.strip() != "None":
            whole = value
        elif key.strip() != "None":
            others.append(layer or key.strip())
    if whole is not None:
        got = resolve_transition(whole, defines, depth + 1)
        if master is not None:
            others.insert(0, "master")
        notes = list(got.notes) + [
            f"transition for the layer {layer!r} left out (the whole "
            "screen's, the None entry, runs over it)" for layer in others]
        return Resolved(got.transition, got.cut, tuple(notes), got.shake,
                        got.hold, got.move, seconds=got.seconds)
    if master is None:
        return Resolved(None, _cut_name(expr))
    got = resolve_transition(master, defines, depth + 1)
    notes = list(got.notes) + [
        f"transition for the layer {layer!r} left out (only the scene's "
        "layer, master, is drawn)" for layer in others]
    return Resolved(got.transition, got.cut, tuple(notes), got.shake,
                    got.hold, got.move, deferred=True, seconds=got.seconds)


def _cut_name(expr: str) -> str:
    """The name a cut is counted under: the name as written, a call's
    callee, or the expression itself, shortened."""
    m = _CALL_RE.match(expr)
    if m is not None:
        return m.group(1)
    return expr if len(expr) <= 40 else expr[:37] + "..."


def resolve_transition(expr: str, defines: dict[str, str],
                       depth: int = 0) -> Resolved:
    """What a `with` expression gives (docs/content-format.md,
    "Transitions" and "Shakes"; docs/extracting.md, "Colours and
    transitions"). ``defines`` are the walked files' `define NAME =
    value` texts; a name defined there wins over Ren'Py's built-in of the
    same name, as in Ren'Py. `None`, a game's own (shader) transition and
    anything not read are cuts; a define aliasing one is cut under its own
    name."""
    expr = expr.strip()
    while expr.startswith("(") and _call_end(expr, 1) == len(expr):
        expr = expr[1:-1].strip()
    if expr == "None" or depth > 10:
        return Resolved(None, "None" if expr == "None" else _cut_name(expr))
    if _NAME_RE.fullmatch(expr):
        bare = expr.split(".", 1)[1] if expr.startswith("store.") else expr
        source = defines.get(bare)
        if source is None and bare not in defines:
            source = BUILTIN_DEFINES.get(bare)
        if source is None:
            return Resolved(None, expr)
        got = resolve_transition(source, defines, depth + 1)
        if not got.read:
            return Resolved(None, expr, got.notes)
        return got
    dict_form = _layer_dict(expr, defines, depth)
    if dict_form is not None:
        return dict_form
    call = _call_args(expr)
    if call is not None:
        callee, positional, keyword = call
        readers = {
            "Dissolve": _dissolve, "Fade": _fade, "Pixellate": _pixellate,
            "ImageDissolve": _image_dissolve, "Move": _move_shake,
            "Shake": _cookbook_shake, "MoveTransition": _move_transition}
        if callee in readers:
            return readers[callee](positional, keyword, callee)
        if callee == "CropMove":
            return _crop(positional, keyword, callee, _CROP_MODES)
        if callee == "PushMove":
            return _crop(positional, keyword, callee, _PUSH_MODES)
        if callee == "Pause":
            seconds = _number(_arg(positional, keyword, 0, "delay"))
            if seconds is not None and seconds >= 0:
                return Resolved(None, None, hold=seconds)
            return Resolved(None, callee)
        if callee == "ComposeTransition":
            return _compose(positional, keyword, callee, defines, depth)
        if callee == "MultipleTransition":
            return _multiple(positional, keyword, callee, defines, depth)
        if callee == _ZOOM_CALL and len(positional) == 1:
            direction = _string_literal(positional[0]) or "in"
            # A `zoom` transition on a new scene, else sprites' motion
            # (the timeline's apply_move).
            return Resolved(None, None,
                            move=MoveSpec(DISSOLVE_SECONDS, zoom=direction))
    return Resolved(None, _cut_name(expr))


def transition_defines(parses: list[tuple[str, FileParse]]
                       ) -> dict[str, str]:
    """Every plain `define NAME = value` of the walked files, a later one
    replacing an earlier one."""
    out: dict[str, str] = {}
    for _rel, parsed in parses:
        out.update(parsed.simple_defines)
    return out


@dataclass
class TransitionCounts:
    """What the walk made of the `with` expressions it met."""

    # Expressions read as a transition, applied or not.
    read: int = 0
    # Name -> times cut (`None`, an unsupported transition).
    cut: Counter[str] = field(default_factory=Counter)
    # Shakes read (a punch, a Move or Shake), applied to an item or not.
    shakes: int = 0
    # `Pause(t)` transitions: a hold, as a `pause` is.
    holds: int = 0
    # Move transitions (and zooms of sprites) read; those that moved a
    # sprite (layer motion) and those that found none to move.
    moves: int = 0
    moved: int = 0
    unmoved: Counter[str] = field(default_factory=Counter)
    # Pictures only a `with` showed before the next picture change
    # (docs/plan.md Phase 66 item 2): a dissolve or fade to black made
    # part of the next item's fade (``folded``), any other an item that
    # moves on after its transition (``timed``), one a `with None`
    # showed for no time no item (``unshown``). ``joined``: the folds
    # whose next item had a transition of its own, two read and one kept.
    folded: int = 0
    joined: int = 0
    timed: int = 0
    unshown: int = 0
    # Timed pauses (`pause N`, `renpy.pause(N)`, `with Pause(N)`;
    # docs/plan.md Phase 66 item 3): the items they hold (``paused``),
    # those of them `hard=True` and those over no picture change (an item
    # with no text over the picture on screen); those over no picture
    # change too short to make one (``paused_unseen``); and those kept as
    # stops, their time not read (``pause_unread``) or longer than the
    # timeline's PAUSE_LONGEST (``pause_long``).
    paused: int = 0
    paused_hard: int = 0
    paused_still: int = 0
    paused_unseen: int = 0
    pause_unread: int = 0
    pause_long: int = 0
    # Timed pauses holding a `show text` line, a stop as before.
    pause_on_text: int = 0
    # Flip-books (docs/plan.md Phase 66 item 4): runs of pictures each
    # held by a timed pause made one animation item each (``flip_books``),
    # the pictures they hold (``flip_frames``), and the dissolves between
    # their pictures now frame dissolves, no item's transition
    # (``frame_dissolves``).
    flip_books: int = 0
    flip_frames: int = 0
    frame_dissolves: int = 0
    # Hides of a picture a `show` drew over another (docs/plan.md Phase 66
    # item 4b) that show the picture under it again, not black.
    revealed: int = 0
    # Pictures with no line a decision hangs off, which Ren'Py shows the
    # menu, or an `if` arm's first line, over with no wait (docs/plan.md
    # Phase 67 item 1): items that move on into the decision after their
    # transition, at once with none.
    into_decision: int = 0
    # Pictures changed since the last stop that a pause with no time read
    # (a bare `pause`, `renpy.pause()`, one whose time is not read or too
    # long) waits on: each its own stop with no line, the next line said
    # over it (docs/plan.md Phase 67 item 1b).
    pause_stops: int = 0
    # Pictures changed since the last wait that the `with None` before a
    # statement's `with` clause found (docs/plan.md Phase 67 item 2): the
    # clause's transition runs from each, an item moving on at once.
    with_none_starts: int = 0
    # Pictures changed since the last wait that a picture of its own
    # covered before anything waited (item 2): Ren'Py never shows them,
    # no item.
    covered_unwaited: int = 0

    def add(self, other: TransitionCounts) -> None:
        self.read += other.read
        self.paused += other.paused
        self.paused_hard += other.paused_hard
        self.paused_still += other.paused_still
        self.paused_unseen += other.paused_unseen
        self.pause_unread += other.pause_unread
        self.pause_long += other.pause_long
        self.pause_on_text += other.pause_on_text
        self.flip_books += other.flip_books
        self.flip_frames += other.flip_frames
        self.frame_dissolves += other.frame_dissolves
        self.revealed += other.revealed
        self.into_decision += other.into_decision
        self.pause_stops += other.pause_stops
        self.with_none_starts += other.with_none_starts
        self.covered_unwaited += other.covered_unwaited
        self.folded += other.folded
        self.joined += other.joined
        self.timed += other.timed
        self.unshown += other.unshown
        self.cut.update(other.cut)
        self.shakes += other.shakes
        self.holds += other.holds
        self.moves += other.moves
        self.moved += other.moved
        self.unmoved.update(other.unmoved)


def kept_kind(transition: Any) -> str | None:
    """The kind a transition is counted under: its `kind`, or `chain` for
    an array of steps; None for none."""
    if isinstance(transition, dict):
        return transition.get("kind")
    if isinstance(transition, list) and transition:
        return "chain"
    return None


def transition_seconds(transition: Any) -> float:
    """How long an item `transition` (one step or a list) runs: a fade's
    `out`, `hold` and `in`, any other kind's `seconds`, a list's sum; 0
    for none."""
    steps = transition if isinstance(transition, list) \
        else [transition] if transition else []
    total = 0.0
    for step in steps:
        if step.get("kind") == "fade":
            total += step["out"] + step["hold"] + step["in"]
        else:
            total += step.get("seconds", 0)
    return round(total, 6)


def to_black(transition: Any) -> tuple[float, float] | None:
    """A transition to black as the ``(out, hold)`` of a fade going on
    from that black (docs/plan.md Phase 66 item 2): a dissolve's seconds
    with no hold; a black fade's `out`, its black lasting its `hold` and
    `in`; a chain whose first step is one of those, its later steps black
    on black with no colour of their own, their time added to the hold (a
    chain's `Pause` held: item 5c). None for any other (a coloured fade,
    a wipe), which draws more than black coming in."""
    if isinstance(transition, list):
        first = to_black(transition[0]) if transition else None
        if first is None or any("color" in step for step in transition[1:]):
            return None
        return first[0], round(first[1] + transition_seconds(
            transition[1:]), 6)
    if not isinstance(transition, dict):
        return None
    if transition.get("kind") == "dissolve":
        return float(transition["seconds"]), 0.0
    if transition.get("kind") == "fade" and "color" not in transition:
        return (float(transition["out"]),
                float(transition["hold"]) + float(transition["in"]))
    return None


def from_black(through: tuple[float, float], transition: Any
               ) -> dict[str, Any] | None:
    """The fade an item shown after a dropped black takes: out over the
    black's `out`, the black held its `hold` (with a black fade's own
    `out` and `hold`, which go from black to black), in over the item's
    own dissolve or fade in, 0 with none (docs/plan.md Phase 66 item 2).
    None when the item's own transition is another kind, or a time
    would pass the schema's limit, or nothing would move."""
    out, hold = through
    if transition is None:
        fade_in = 0.0
    elif isinstance(transition, dict) and transition.get(
            "kind") == "dissolve":
        fade_in = float(transition["seconds"])
    elif isinstance(transition, dict) and transition.get("kind") == "fade" \
            and "color" not in transition:
        hold += float(transition["out"]) + float(transition["hold"])
        fade_in = float(transition["in"])
    else:
        return None
    if max(out, hold, fade_in) > MAX_SECONDS or (out <= 0 and fade_in <= 0):
        return None
    return {"kind": "fade", "out": round(out, 6), "hold": round(hold, 6),
            "in": round(fade_in, 6)}


def transition_summary(items: list[dict[str, Any]],
                       counts: TransitionCounts) -> tuple[str, dict]:
    """The run summary's line and the ledger's `transitions` record: the
    transitions kept on the manifest's items by kind (an array as
    `chain`), those read that changed no picture the folder shows, the
    shakes on items and those that landed on none, the `Pause` holds,
    the move transitions read as layer motion and those with nothing to
    move, the pictures only a `with` showed (folded to black into the
    next item's fade, moving on after their transition, or shown for no
    time; docs/plan.md Phase 66 item 2), the pictures with no line a
    decision hangs off that move on into it (Phase 67 item 1), and the
    cuts by name."""
    kept = Counter(k for item in items
                   if (k := kept_kind(item.get("transition"))) is not None)
    unused = max(counts.read - sum(kept.values()) - counts.joined
                 - counts.frame_dissolves, 0)
    shaken = sum(1 for item in items if isinstance(item.get("shake"), dict))
    kept_text = ", ".join(f"{kind} {kept[kind]}" for kind in sorted(kept))
    cut_text = ", ".join(f"{name} x{n}" for name, n in
                         sorted(counts.cut.items(),
                                key=lambda kv: (-kv[1], kv[0])))
    extra = ""
    if counts.shakes or shaken:
        lost = max(counts.shakes - shaken, 0)
        extra += f"; shakes {shaken}" + (f" ({lost} on no item)"
                                         if lost else "")
    if counts.holds:
        extra += f"; Pause holds {counts.holds}"
    if counts.moves:
        extra += (f"; move transitions {counts.moved} as layer motion, "
                  f"{counts.moves - counts.moved} with no sprite to move")
    if counts.folded:
        extra += f"; to black and into the next item's fade {counts.folded}"
    if counts.timed:
        extra += f"; moving on after their transition {counts.timed}"
    if counts.unshown:
        extra += f"; shown by `with None` for no time {counts.unshown}"
    if counts.into_decision:
        extra += (f"; moving on into the decision after them "
                  f"{counts.into_decision}")
    if counts.pause_stops:
        extra += f"; stops at a pause with no time {counts.pause_stops}"
    if counts.with_none_starts:
        extra += (f"; first frames of a `with` clause's transition "
                  f"{counts.with_none_starts}")
    if counts.covered_unwaited:
        extra += (f"; covered before anything waited "
                  f"{counts.covered_unwaited}")
    pauses = pause_record(counts)
    if pauses:
        extra += (f"; timed pauses {counts.paused} ({counts.paused_hard} "
                  f"hard, {counts.paused_still} over no picture change)")
        if counts.paused_unseen:
            extra += (f", {counts.paused_unseen} too short to show over no "
                      "picture change")
        if counts.pause_unread or counts.pause_long or counts.pause_on_text:
            extra += (f", kept as stops: {counts.pause_unread} with a time "
                      f"not read, {counts.pause_long} too long, "
                      f"{counts.pause_on_text} holding a `show text` line")
    if counts.flip_books:
        extra += (f"; flip-books {counts.flip_books} as animations of "
                  f"{counts.flip_frames} pictures")
    if counts.revealed:
        extra += (f"; hides showing the picture under again "
                  f"{counts.revealed}")
    line = (f"transitions: kept {kept_text or 'none'}; "
            f"with no picture change {unused}{extra}; "
            f"cut: {cut_text or 'none'}")
    record: dict[str, Any] = {
        "kept": dict(sorted(kept.items())), "noPictureChange": unused,
        "cut": dict(sorted(counts.cut.items()))}
    if counts.shakes or shaken:
        record["shakes"] = {"kept": shaken,
                            "onNoItem": max(counts.shakes - shaken, 0)}
    if counts.holds:
        record["holds"] = counts.holds
    if counts.moves:
        record["moves"] = {"layerMotion": counts.moved,
                           "noSprite": dict(sorted(counts.unmoved.items()))}
    if counts.folded:
        record["foldedToBlack"] = counts.folded
    if counts.timed:
        record["timedItems"] = counts.timed
    if counts.unshown:
        record["unshown"] = counts.unshown
    if counts.into_decision:
        record["intoDecision"] = counts.into_decision
    if counts.pause_stops:
        record["pauseStops"] = counts.pause_stops
    if counts.with_none_starts:
        record["withNoneStarts"] = counts.with_none_starts
    if counts.covered_unwaited:
        record["coveredUnwaited"] = counts.covered_unwaited
    if pauses:
        record["pauses"] = pauses
    if counts.flip_books:
        record["flipBooks"] = {"animations": counts.flip_books,
                               "pictures": counts.flip_frames,
                               "frameDissolves": counts.frame_dissolves}
    if counts.revealed:
        record["revealed"] = counts.revealed
    return line, record


def pause_record(counts: TransitionCounts) -> dict[str, int]:
    """The ledger's `transitions.pauses` record (docs/plan.md Phase 66
    item 3), empty when the walk met no timed pause."""
    record = {"timed": counts.paused, "hard": counts.paused_hard,
              "overNoChange": counts.paused_still,
              "tooShort": counts.paused_unseen,
              "unread": counts.pause_unread, "tooLong": counts.pause_long,
              "onShowText": counts.pause_on_text}
    return record if any(record.values()) else {}


def _scaled(value: float, factor: float) -> int | float:
    return _num_out(round(value * factor, 3))


def place_presentation(records: list[Any], stage: tuple[int, int],
                       game: tuple[int, int] | None) -> None:
    """Each item's `shake` offsets and `squares`/`blinds` tiles, written
    in the game's pixels, in the stage's (docs/content-format.md,
    "Shakes" and "Transitions"), on a screen of ``game`` pixels (the
    stage's when None)."""
    screen = game or stage
    sx, sy = stage[0] / screen[0], stage[1] / screen[1]
    for record in records:
        item = record.item
        shake = item.get("shake")
        if isinstance(shake, dict) and (sx, sy) != (1, 1):
            if "amplitude" in shake:
                axis = shake.get("axis", "both")
                factor = sx if axis == "x" else sy if axis == "y" \
                    else (sx + sy) / 2
                shake["amplitude"] = _scaled(shake["amplitude"], factor)
            if "path" in shake:
                shake["path"] = [[_scaled(x, sx), _scaled(y, sy)]
                                 for x, y in shake["path"]]
        tr = item.get("transition")
        for step in (tr if isinstance(tr, list) else [tr] if tr else []):
            if step.get("kind") in ("squares", "blinds") and "tile" in step:
                tile = max(1, round(step["tile"] * (sx + sy) / 2))
                if tile == 50:
                    del step["tile"]
                else:
                    step["tile"] = tile
