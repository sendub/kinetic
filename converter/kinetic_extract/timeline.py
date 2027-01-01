"""Timeline builder: parse events -> ordered manifest items + ledger notes.

Model (docs/plan.md Phase 10): a linear walk of the script's flow. Each
``scene``/``show``/``movie`` sets the current visual; the first dialogue
line under a fresh visual attaches to that media item, and later lines
become ``text`` items over the same visual. ``stop movie`` ends a video
context. Media references use the ``<id>.<ext>`` naming convention of
docs/content-format.md; the real asset files arrive with the next task, so
the build ledger keeps the source asset paths. Audio statements attach to
the next item emitted through kinetic_extract.audio_cues (docs/plan.md
Phase 47 item 8): each record's ``audio`` and the result's
``audio_tracks``.

Menus (docs/plan.md Phase 13; Phase 60 item 4): the walk lays each
decision menu out between marker events (kinetic_extract.flow); the items
between them are the routes, menus nested in a route included, and the
first item of the join's path is the `continueAt`. A route may hold any
item (Phase 60 item 8b). A route with no item before a menu nested in it
gets its choice text as its first line (item 8c), so the nested decision
hangs inside the route; a menu straight after a decision's join, with no
item between, gets a line before it (item 9o: its caption, else the
converter's words), both decisions' join and `after`. A `text` item shows
the nearest earlier media item in array order, so a route after the first
whose first line is said over the visual on screen at the menu, when an
earlier route changed the visual, gets that line on a repeat of the
menu's visual: the same picture,
animation or video, an animation that holds its last frame as that
frame's picture, or a video that holds it as its `lastFrame` still
(item 9n6, ItemRecord.last_frame_of). Where the picture at the menu
is unknown, after a join whose routes left different pictures (item 9r),
and at a shared span its routes reach from different pictures (or first
read over an unknown one), there is no repeat: the line is a `text` item the player resolves on the reader's
path (item 9r2).

Conditions (docs/plan.md Phase 60 item 6): an `if` chain the walk lays
out as a menu becomes a candidate the same way. One on what a single
menu's choices set follows that menu's decision when it became one before
the chain opened (``follows``, each kept arm's ``when`` from
kinetic_extract.conditions); the absent `else` such a decision passes is
then never emitted. A line that is an arm's label in parentheses keeps
its arm (ItemRecord.condition_arm) for the language files' words.

ATL frame lists (docs/plan.md Phase 60 item 8): a `scene`/`show` of a
name the parser read as an `image name:` frame list (parser.AtlImage)
is an ``animation`` item whose frames resolve as ``show`` names do; its
record's ``frames`` are one image record per frame, which the asset pass
ships. One frame, or one picture throughout, is a still image item.

Pictures (docs/plan.md Phase 60 item 9n): a name resolves as Ren'Py
resolves it (``lookup``): its `image` definition, a string read as a
displayable (a file, a colour or another image name), another
displayable's first picture that resolves, then the implicit name
index; file names match whatever their case. A visual that still
resolves nowhere leaves the picture on screen as it was, its lines kept
over that picture and reported.

Solid colours (item 9n3): a shown colour (`"#rgb"` and the other hex
forms, `Solid(...)` of a literal colour, Ren'Py's built-in `black`) is a
still of that colour, made from nothing at the game's size
(``ItemRecord.generated``, one file per colour). A translucent one shown
over a picture cannot be laid over it: its lines are kept over the
picture, noted; on a `scene`, or with no picture before it, it shows
over the black of Ren'Py's empty scene. A colour replaced before any
line, pause, menu or transition showed it is no item.

Item 9n5: a bare `scene` (no image named) clears the layer, so it shows
the black still whatever the game's own `image black` is. A frame list's
solid-colour frames are generated stills too, a translucent one laid
over black, and an animation with one is held to item 9n3's rule for a
translucent colour. A solid colour's `scene x:` or `show x:` ATL block
that sets `alpha` (parser.atl_end_alpha: the value it ends at) gives the
colour that alpha, under the same rule; a block whose `alpha` the
converter cannot follow leaves the colour as it is, noted.

Transitions (docs/plan.md Phase 57 item 4): a scene/show's `with` clause
gives its visual's item the transition; a bare `with` gives it to the
visual still waiting to be emitted when that visual changed since the
last interaction (a line, a pause, a menu, an earlier `with`), as Ren'Py
applies a `with` to the changes since the last one. A `with` with no such
change gives nothing. kinetic_extract.presentation reads the expression.
A picture only a `with` showed (``_Pending.by_with``), replaced by
another picture change before anything waits, is no stop (Phase 66 item
2): a dissolve or fade to black is the start of the next item's `fade`
(``through``, go_on_from_black), any other an item that moves on after
its transition (``timed``, `moveOn`), one a `with None` showed no item;
a punch or move a `with` ran after it counts in that `moveOn`, or in the
fade's hold over black (``_Pending.with_extra``, item 5c). A shake a
`with` runs after the `with`s that showed the picture waiting starts
after them on that picture's item (`delay`, shown_so_far, take_shake;
Phase 67 item 10), as Ren'Py shakes once their transitions end.
A statement's `with` clause is `with None`, the statement, `with t` in
Ren'Py: its `with None` takes the screen as the transition's start, so a
picture changed since the last wait there is an item moving on at once,
the transition's first frame (``_Pending.with_none``, at_with_none;
Phase 67 item 2), and a picture of its own covering a change with no
such clause before anything waits leaves no item (flush_covered,
covered_unwaited), as a bare `with` runs from the last wait's screen.
A route's last change goes the same way by what the join or shared span
it goes on to opens on (drop_covered_end, goes_on_over; item 3): no
item under a picture of its own, a first frame before a clause, an item
moving on at once into a line said over it (says_over); a black picture
shown with no `with` on the black a dissolve or fade left (``through``)
is one that `with` showed there, an item moving on after it (item 4).
A `hide`'s clause whose `with None` the reader never sees (one that draws
no old screen, or finds the last wait's screen) is no wait, and a video
covers a change as a picture of its own does (item 2b).
A timed pause (a `pause` event: `pause N`, `renpy.pause(N)`, `with
Pause(N)`; item 3) makes the picture changed since the last stop an item
that moves on after the transition run before it and the pause
(``_Pending.paused``, ItemRecord.paused), or, with no change, an item
with no text over the picture on screen (timed_pause); a punch or move
transition run before it counts too (``with_extra``, item 5b). A pause
that waits for the reader (a bare `pause` or `renpy.pause()`, an
`interact` event with text; one whose time is not read or too long) makes
the picture changed since the last stop its own item, a stop with no
text, the next line said over it (wait_for_reader; Phase 67 item 1b).
Once the
walk is done, two or more such pictures in a row with nothing between
are one animation, a flip-book that plays once and moves on when its
frames end (fold_flip_books; item 4). A picture of another tag a `show` makes
the scene's picture keeps the screen it covers (``_Pending.under``, item
4b), as Ren'Py's master layer does: a `hide` of its tag shows that
again (hidden_picture), one of an image under it takes it from under it
with no item (without_tags, cover_changed), and the `with None` of a
`hide`'s clause waits for nothing (hide_clause). A `show` of a tag under
it changes it there, unseen (under_cover_target, shown_under; Phase 67
item 8), a sprite of a higher `zorder` stays over it (put_under), and
one shown at a join of different pictures is over each reader's own
(``_Pending.under_routes``, hide_to_routes).
A picture a menu or `if` chain emits as its decision's `after` item with
no line, nothing having waited on it since it changed, moves on into the
decision after its `with`, at once with none (into_decision; docs/plan.md
Phase 67 item 1), as Ren'Py shows the menu or the arm's first line over it.

Text boxes (docs/plan.md Phase 64 item 11): a line by an NVL-mode
Character names the built-in box `nvl`, the first after an `nvl clear`
with `boxClear`; a `show text` line names `text` (box_line;
kinetic_extract.text_boxes describes both).
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Iterable
from copy import copy as shallow_copy
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from . import (called_again, chance, conditions, interpolation, motion,
               parser, sprites)
from .audio_cues import (AudioFiles, AudioLog, AudioTrack, CueWalker,
                         NoFrameSound, collapse_copies, frame_sound)
from .flow import (add_timeouts, choice_marker, follow_labels, settle_straight,
                   settle_timeouts, take_up)
from .media import VIDEO_EXTS, probe_duration_seconds
from .parser import (_KEYWORD_ARG_RE, ID_MAX, NVL_BOX, SKIPPED_AUDIO,
                     Event, FileParse, Report, _call_arguments,
                     atl_end_alpha, character_images, nameless_characters,
                     nvl_characters, say_key, slug as _slug,
                     string_literal)
from .interpolation import Unknown
from .values import CharacterValue, Translated, Values
from .presentation import (EDGE_STATE, MASK, MASK_FILE, ZOOM_FROM,
                           CharacterColors, Resolved, TransitionCounts,
                           _cut_name, character_colors, from_black,
                           made_colors, resolve_transition, to_black,
                           transition_defines, transition_seconds)

_INTERPOLATION_RE = re.compile(r"\[[^][]*\]")
# A say statement's speaker that is a name or a dotted name, and the name
# an expression speaker starts with (`cast` of `cast["a"]`).
_DOTTED_SPEAKER_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_SPEAKER_ROOT_RE = re.compile(r"[A-Za-z_]\w*")
# How a line under a visual that resolves nowhere is kept (Phase 60 item
# 9n): its ledger note and the visual's report say so.
KEPT = "kept over the last visual"
# The screen a transform on the scene's picture is measured on when the
# scripts set no size and the picture's own is unknown (a video, an
# animation, a colour): any size serves to tell a transform that moves
# or zooms the picture from one that draws it where it stands.
NOMINAL_SCREEN = (1920, 1080)
# Where a `contains` block's picture stands before its own statements move
# it (docs/plan.md Phase 65 item 8): its box's top left corner, as Ren'Py
# places a child with no position of its own.
CONTAINED_STATE: dict[str, Any] = {
    **sprites.DEFAULT_STATE, "xpos": (0.0, True), "xanchor": (0.0, True),
    "ypos": (0.0, True), "yanchor": (0.0, True)}
_INTERPOLATION_NOTE = " interpolation(s) literal in text"
# `image X = Movie(play="f.webm", ...)` (parser stores the value verbatim
# as an expression): the play file is the item's video (BUG 2), either
# quote (Phase 60 item 9n2).
_MOVIE_PLAY_RE = re.compile(
    r"""\bplay\s*=\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")
# How a Movie's arguments the folder's video items cannot show are noted
# (Phase 60 item 9n2): the others are shown as the item plays (`play`,
# `channel`, `loop=True`, and `loop=False` as `holdLastFrame`, item 9n4)
# or change nothing the reader sees (`fps`).
_MOVIE_SHOWN_ARGS = frozenset({"play", "channel", "fps"})
_MOVIE_ARG_NOTES = {
    "loop": "not True or False: the video loops under its lines",
    "size": "the player fits the video to the screen",
    "mask": "the video shows without its mask",
    "image": "the picture Ren'Py shows once the movie ends",
    "start_image": "the picture Ren'Py shows before the movie starts",
}
# The black still a line before any picture shows over (Phase 60 item
# 9n2), and its item's ledger note.
BLACK = "black"
# The end of the ledger note on a picture a `hide` of the picture covering
# it shows again (docs/plan.md Phase 66 item 4b).
REVEALED_NOTE = ", shows again, as Ren'Py draws it under that one"
BLACK_NOTE = ("no picture before this line: it shows over black, as "
              "Ren'Py's empty scene does (a black still at the game's size)")
# A timed pause before any picture shows black (Phase 66 item 3).
BLACK_PAUSE_NOTE = ("no picture before this timed pause: it shows black, "
                    "Ren'Py's empty scene, until it ends")
# A story opening on a pause that waits for the reader stops on black
# (docs/plan.md Phase 67 item 1b).
BLACK_WAIT_NOTE = ("no picture before this pause: Ren'Py waits for the "
                   "reader on black, its empty scene")
# A menu before any picture hangs off a black still (Phase 60 item 9n3).
BLACK_MENU_NOTE = ("no picture before the menu at {}: its decision follows "
                   "a black still, as Ren'Py shows a menu over its empty "
                   "scene")
# Timed pauses (docs/plan.md Phase 66 item 3): one over no picture change
# shorter than this shows nothing a reader sees (the text box empties for
# a frame or two) and makes no item; one longer than PAUSE_LONGEST stands
# for "wait for the reader" (`pause 9999`) and stays a stop.
PAUSE_SHORTEST_STILL = 0.05
PAUSE_LONGEST = 60.0
_PAUSE_NUMBER_RE = re.compile(r"[+]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
# The ledger note of a caption laid out before the lines of a menu the
# walk keeps linear (Phase 60 item 9o4).
LINEAR_CAPTION_NOTE = ("the caption of the menu at {}, laid out as a line: "
                       "the menu stays linear, so its choices' lines are "
                       "read in a row")
# The ledger note of the converter's words before a decision (Phase 60
# items 9o, 9o2 and 9o2b), by MenuRecord.lead_kind.
LEAD_NOTES = {
    "join": ("the converter's words before a menu that follows a "
             "decision's join with no line between"),
    "span": ("the converter's words before a decision that would "
             "otherwise hang off a shared span's last item"),
    "return": ("the converter's words before a decision that follows a "
               "decision's join, past a return or an if that shows "
               "nothing, with no line between"),
    "region": ("the converter's words before a decision that would "
               "otherwise hang off another decision's last route"),
}
# The ledger note of a timed choice's time-out route that reads nothing
# of its own (docs/plan.md Phase 68 item 1b): its label as its line.
TIMEOUT_NOTE = ("the converter's words for a timed choice's time-out "
                "route, which reads nothing of its own")
_QUOTED_RE = re.compile(r"\"((?:[^\"\\]|\\.)*)\"")
# Any quoted string of an image expression, either quote.
_ANY_QUOTED_RE = re.compile(r"\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)'")
# The call an image expression starts with: `ConditionSwitch(`, `im.Scale(`.
_CALL_HEAD_RE = re.compile(r"\s*([A-Za-z_][\w.]*)\s*\(")
# Displayables made of (condition, displayable) pairs: their pictures are
# every second positional argument.
_SWITCHES = frozenset({"ConditionSwitch", "ShowingSwitch"})
# Deepest chain of image names naming image names followed.
_MAX_DEPTH = 8
# How many walk events after a picture named with a `[name]` are read for
# a change of its value while it shows (item 9q2).
_STEADY_MAX = 3000
# How a field-named picture's value goes on while it shows (follows).
STEADY, CHANGES, UNKNOWN = "steady", "changes", "unknown"

# The folder Ren'Py's loader also looks a file name up in
# (`config.search_prefixes` is `["", "images/"]`).
IMAGES_PREFIX = "images"

# Image names that are a solid colour with no definition: Ren'Py's
# built-in `black` (`image black = Solid("#000")`), and `white`, which
# Ren'Py does not define but the converter reads as its colour.
_SOLID_COLORS = {"black": (0, 0, 0, 255), "white": (255, 255, 255, 255)}
_HEX_RE = re.compile(r"#?([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")
# A `Solid(...)` keyword that sizes it: no longer a colour filling the
# screen.
_SIZED_RE = re.compile(r"(?:x|y|xy)?(?:size|maximum|minimum)$|area$|"
                       r"(?:width|height)$")


def hex_colour(text: str, hash_needed: bool = True
               ) -> tuple[int, int, int, int] | None:
    """``(r, g, b, a)`` of a colour string as Ren'Py's ``Color`` reads
    it: `#rgb`, `#rgba`, `#rrggbb` or `#rrggbbaa` (the `#` optional
    unless ``hash_needed``), else None."""
    text = text.strip()
    if hash_needed and not text.startswith("#"):
        return None
    m = _HEX_RE.fullmatch(text)
    if m is None:
        return None
    digits = m.group(1)
    if len(digits) <= 4:
        digits = "".join(d * 2 for d in digits)
    if len(digits) == 6:
        digits += "ff"
    r, g, b, a = (int(digits[k:k + 2], 16) for k in range(0, 8, 2))
    return r, g, b, a


def solid_call(value: str) -> tuple[tuple[int, int, int, int] | None, str]:
    """A `Solid(...)` expression's colour, ``(r, g, b, a)``, and ``""``;
    or None and why the converter cannot show it as a screen of one
    colour (a colour it cannot read, or a size given)."""
    head = _CALL_HEAD_RE.match(value)
    args = _call_arguments(value, head.end()) if head is not None else None
    if not args:
        return None, f"`{value}` names no colour the converter reads"
    colour_arg = None
    for k, arg in enumerate(args):
        m = _KEYWORD_ARG_RE.fullmatch(arg)
        if m is None and k == 0:
            colour_arg = arg
        elif m is not None and m.group(1) == "color":
            colour_arg = m.group(2).strip()
        elif m is not None and _SIZED_RE.match(m.group(1)):
            return None, (f"`{value}` is sized (`{m.group(1)}`), not a "
                          "screen of one colour")
    literal = (string_literal(colour_arg) if colour_arg is not None
               else None)
    colour = hex_colour(literal, hash_needed=False) \
        if literal is not None else None
    if colour is None and colour_arg is not None \
            and colour_arg.startswith("(") and colour_arg.endswith(")"):
        parts = _call_arguments(colour_arg[1:] + ")", 0) or []
        if len(parts) in (3, 4) and all(p.isdigit() and int(p) < 256
                                        for p in parts):
            values = [int(p) for p in parts] + [255]
            colour = (values[0], values[1], values[2], values[3])
    if colour is None:
        return None, f"`{value}` names no colour the converter reads"
    return colour, ""


def _named_file(ledger_rel: str, name: str) -> bool:
    """Whether a file the implicit index found (``game/<rel>``, or
    ``game/<archive>!<member>``) is one Ren'Py names ``name`` itself:
    ``<name>.<ext>`` at the top of game/, or under its images folder at
    any depth (its automatic image names)."""
    rel = ledger_rel.split("!", 1)[1] if "!" in ledger_rel \
        else ledger_rel.removeprefix("game/")
    path = Path(rel)
    if path.stem.lower() != name:
        return False
    return len(path.parts) == 1 or path.parts[0].lower() == IMAGES_PREFIX


def solid_key(rgb: tuple[int, ...]) -> str:
    """The name a generated still of ``rgb`` goes by (ItemRecord.generated
    and its ledger source): ``"black"`` for black, as item 9n2 named it,
    else ``"#rrggbb"``; a translucent colour (``rgb`` with an alpha under
    255, an animated layer's frame, docs/plan.md Phase 65 item 8)
    ``"#rrggbbaa"``."""
    if len(rgb) == 4 and rgb[3] < 255:
        return "#" + "".join(f"{c:02x}" for c in rgb)
    rgb = tuple(rgb[:3])
    return "black" if rgb == (0, 0, 0) else \
        "#" + "".join(f"{c:02x}" for c in rgb)


def over_black(colour: tuple[int, int, int, int]) -> tuple[int, int, int]:
    """A colour laid over black: its alpha applied."""
    r, g, b, a = colour
    return tuple(round(c * a / 255) for c in (r, g, b))  # type: ignore


def def_value_target(defined: tuple[str, str]) -> tuple[str, str | None]:
    """(kind, file) for a stored image-def value.

    A quoted file answers as an image; a `Movie(play="…")` expression
    answers as a video with that play file (docs/extracting.md BUG 2);
    any other expression falls back to its first quoted file, as before;
    an expression without a file answers (kind, None).
    """
    kind_tag, value = defined
    if kind_tag == "file":
        return "image", value
    m = _MOVIE_PLAY_RE.search(value)
    if m:
        return "video", m.group(1) if m.group(1) is not None else m.group(2)
    m = _QUOTED_RE.search(value)
    return "image", m.group(1) if m else None


def expression_refs(expr: str) -> list[str]:
    """The strings an image expression may show, in order (docs/plan.md
    Phase 60 item 9n): a `ConditionSwitch`'s (or `ShowingSwitch`'s)
    displayables, every second positional argument, skipping their
    conditions; else every quoted string in it."""
    m = _CALL_HEAD_RE.match(expr)
    if m is not None and m.group(1).rsplit(".", 1)[-1] in _SWITCHES:
        args = _call_arguments(expr, m.end()) or []
        positional = [a for a in args if not _KEYWORD_ARG_RE.fullmatch(a)]
        return [ref for arg in positional[1::2]
                for ref in expression_refs(arg)]
    return [q.group(1) if q.group(1) is not None else q.group(2)
            for q in _ANY_QUOTED_RE.finditer(expr)]


@dataclass
class _Live:
    """A picture whose name Ren'Py fills again at each line while it shows
    (DynamicImage's update at each interaction; docs/plan.md Phase 60
    item 9q3): the `scene`/`show` that showed it (``event``, of
    ``parsed``), each name it filled with the value shown (``fields``:
    (name as written, as filled)), and the walk's index of the next
    `scene` or picture of its tag (``until``), where it stops showing.
    ``tried`` holds the values a picture again resolved nowhere for."""

    parsed: Any
    event: Any
    fields: list[tuple[str, str]]
    until: int
    tried: set[tuple[str, ...]] = field(default_factory=set)


@dataclass
class _Target:
    """What an image name or a displayable string shows (docs/plan.md
    Phase 60 item 9n): a ``picture`` (``found`` the resolved ``(kind,
    ledger rel, file, source ref, candidates)``), an ``atl`` frame list
    (``found`` the parser.AtlImage), a ``solid`` colour (``found`` its
    ``(r, g, b, a)``, or None with ``reason`` when the converter cannot
    show it: item 9n3), ``unchanged`` (the visual stays as it was) or
    ``none`` (``reason`` says why)."""

    kind: str
    found: Any = None
    reason: str | None = None
    notes: list[str] = field(default_factory=list)
    # Notes for the item's ledger entry only, never reported (a Movie's
    # arguments not carried, item 9n2).
    extra: list[str] = field(default_factory=list)
    # A video item's fields from its Movie (`holdLastFrame` for
    # `loop=False`, item 9n4).
    timing: dict[str, Any] = field(default_factory=dict)
    # An `image x:` block's motion around its picture (docs/plan.md Phase
    # 65 item 7): its statements, the picture's own transform, and the
    # image's name for the report.
    image_motion: Any = None


def movie_call(value: str) -> dict[str, str] | None:
    """A `Movie(...)` expression's keyword arguments (docs/plan.md Phase
    60 item 9n2), else None for any other expression."""
    head = _CALL_HEAD_RE.match(value)
    if head is None or head.group(1).rsplit(".", 1)[-1] != "Movie":
        return None
    args = _call_arguments(value, head.end())
    if args is None:
        return None
    keywords: dict[str, str] = {}
    for arg in args:
        m = _KEYWORD_ARG_RE.fullmatch(arg)
        if m is not None:
            keywords[m.group(1)] = m.group(2).strip()
    return keywords


def movie_timing(keywords: dict[str, str]) -> dict[str, Any]:
    """A Movie's video item fields: `holdLastFrame` for one that plays
    once (`loop=False`, docs/plan.md Phase 60 item 9n4)."""
    return {"holdLastFrame": True} if keywords.get("loop") == "False" \
        else {}


def movie_notes(keywords: dict[str, str]) -> list[str]:
    """One note per Movie argument the video item does not carry."""
    notes = []
    for key, value in keywords.items():
        if key in _MOVIE_SHOWN_ARGS or (key == "loop"
                                        and value in ("True", "False")):
            continue
        why = _MOVIE_ARG_NOTES.get(key, "no video item field holds it")
        notes.append(f"Movie argument `{key}={value}` not carried: {why}")
    return notes


@dataclass(frozen=True)
class SpritePart:
    """One picture of a sprite (docs/plan.md Phase 64 item 9): its file
    (ledger rel, path, source ref), where it lies in the sprite (``x``,
    ``y`` in the sprite's pixels: a layered image's layer may be moved)
    and its pixel size."""

    rel: str | None
    path: Path | None
    ref: Any = field(compare=False, hash=False)
    x: float = 0
    y: float = 0
    width: int = 0
    height: int = 0
    # A still of one colour (ItemRecord.generated) that fills the stage:
    # a solid colour shown over the picture with alpha or motion
    # (docs/plan.md Phase 65 item 7).
    generated: str | None = None
    # An animated layer's frames (docs/plan.md Phase 65 item 8): (ledger
    # rel, path, generated) each, the first also the part's own file, the
    # frames' source refs beside them, and its pace fields as JSON.
    frames: tuple[tuple[str | None, Path | None, str | None], ...] = ()
    frame_refs: tuple[Any, ...] = field(default=(), compare=False,
                                        hash=False)
    timing: str = ""
    # A `contains` group's pictures (docs/plan.md Phase 65 item 8): each a
    # sprite placed in the group's box, the screen's size, with its own
    # motion; the part itself draws no picture.
    children: tuple["Sprite", ...] = ()


@dataclass(frozen=True)
class Sprite:
    """A sprite on screen over the scene's picture (docs/plan.md Phase 64
    item 9): its image tag, the image shown, its `zorder`, its placement
    (sprites.DEFAULT_STATE's keys, as sorted items), its pictures (one,
    or a layered image's chosen layers, ``layered`` its name and
    ``attrs`` its attributes), its size in pixels and the statement that
    showed it."""

    tag: str
    name: str
    zorder: int
    state: tuple[tuple[str, Any], ...]
    parts: tuple[SpritePart, ...]
    size: tuple[float, float]
    source: str = field(compare=False, hash=False)
    attrs: frozenset[str] = frozenset()
    layered: str | None = None
    # Its motion (docs/plan.md Phase 65 item 7; motion.Spec), its
    # ``state`` the pose it rests at, which its layer's box shows.
    motion: Any = None
    # The sprite of its tag whose running transform it took over, the
    # same motion on another picture (docs/plan.md Phase 65 item 7b): its
    # layer's motion goes on from that one's clock (`motionContinues`)
    # when an item showed it or one it took over from.
    motion_from: "Sprite | None" = field(default=None, compare=False,
                                         hash=False, repr=False)


@dataclass
class LayerPart:
    """One layer of an image item: the sprite and its picture, and the
    picture's own record, which the asset pass ships trimmed to its
    visible pixels."""

    sprite: Sprite
    part: SpritePart
    record: "ItemRecord"
    # Its motion goes on from the clock of the sprite's picture before
    # (`motionContinues`, docs/plan.md Phase 65 item 7b).
    motion_continues: bool = False
    # A `contains` group's layers (docs/plan.md Phase 65 item 8), one per
    # picture of ``part.children``.
    children: list["LayerPart"] = field(default_factory=list)

    def pictures(self) -> list["ItemRecord"]:
        """The records of the pictures this layer draws, in drawing
        order: its own picture or its frames (``record.frames``), then
        its layers'."""
        own = self.record.frames or (
            [self.record] if self.record.asset is not None
            or self.record.generated is not None else [])
        return [*own, *(r for child in self.children
                        for r in child.pictures())]


@dataclass
class ItemRecord:
    """One manifest item plus its ledger entry.

    The asset pass (assets.py) later sets the item's ``file`` (and a video's
    ``poster``) to the content-addressed shipped path, fills ``asset_meta``
    (sniffed format, ship decision, output ``file``/``poster``) and sets
    ``skipped`` for items whose asset is missing or unsupported; skipped items are kept in the ledger but dropped
    from the manifest.
    """

    item: dict[str, Any]
    source: str
    asset: str | None
    asset_abs: Path | None = None
    # Where the asset's bytes come from, relative to the project root:
    # {"path": "game/<rel>"} for a loose file or {"archive":
    # "game/<name>.rpa", "member": "<key>"} for an archive member (the
    # ledger's `media` source, docs/extracting.md "Build ledger").
    source_ref: dict[str, str] | None = None
    notes: list[str] = field(default_factory=list)
    asset_meta: dict[str, Any] = field(default_factory=dict)
    skipped: bool = False
    # Skipped as the converter's line before a decision the CLI withdrew
    # (docs/plan.md Phase 60 item 9o3c), not by the asset pass: it
    # withdraws no decision whose span holds it.
    lead_dropped: bool = False
    # A line whose picture or movie did not ship (docs/plan.md Phase 68
    # item 16f): the asset pass made it a `text` item, said over what is
    # on screen (kinetic_extract.assets.keep_line).
    picture_lost: bool = False
    # The item's audio cues in the content format's item `audio` shape,
    # naming ids of TimelineResult.audio_tracks (kinetic_extract.
    # audio_cues); kept out of `item` until the tracks ship.
    audio: dict[str, Any] | None = None
    # The say statement the item's text came from ("game/<rel>:LINE",
    # with `#k` for a monologue's paragraph k > 0: parser.say_key), which
    # Ren'Py's translations are matched to (``source`` is the visual's
    # line for a media item); None for an item without text.
    text_source: str | None = None
    # The say statements the text is made of, ``(say key, text)`` in order:
    # the line itself, then each ``extend`` line that continues it (Ren'Py
    # shows the line and its extensions in one box). Their translations
    # are joined the same way (kinetic_extract.translations).
    text_parts: list[tuple[str, str]] = field(default_factory=list)
    # The sources of the parts Ren'Py translates in a language's `strings`
    # block, not a dialogue block: a one-choice menu's choice and caption
    # (kinetic_extract.parser, Event.from_strings).
    string_sources: set[str] = field(default_factory=set)
    # Language tag -> the item's text in that language, read from the
    # game's tl/ folders (kinetic_extract.translations).
    translations: dict[str, str] = field(default_factory=dict)
    # Language tag -> the base text a translation was made from, when it
    # is not the item's text now (a translation of English that has
    # changed since, kept so the validator reports it stale).
    translation_bases: dict[str, str] = field(default_factory=dict)
    # An animation's frames, one image record each (``item`` holds only an
    # id and the type): the asset pass ships each as an image item's file
    # and gives the animation their shipped paths as its `frames`.
    frames: list["ItemRecord"] = field(default_factory=list)
    # A line that is a condition arm's label in parentheses (docs/plan.md
    # Phase 60 item 6): ``(chain, arm index)``, whose words each language
    # file gets in its own language (kinetic_extract.translations).
    condition_arm: tuple[Any, int] | None = None
    # The values the text's and speaker's fields are filled from
    # (kinetic_extract.values.Scope; docs/plan.md Phase 60 item 9q), and
    # both as the script writes them, once the CLI has filled them.
    scope: Any = None
    written_text: str | None = None
    written_speaker: str | None = None
    # The text as a converter before 1.22.0 showed it, its `%(name)s`
    # fields as written, where the CLI fills one (docs/plan.md Phase 67
    # item 9b): `--previous` matches a folder converted so on it.
    text_unformatted: str | None = None
    # A speaker expression kept as written (`chars["a"]` naming no
    # Character the converter reads, Phase 64 item 14b): its brackets
    # are code, not fields, so the CLI fills nothing in it.
    speaker_expression: bool = False
    # A line in the converter's words (docs/plan.md Phase 60 item 9o):
    # its conditions.Words key, said in each language file's language.
    converter_phrase: str | None = None
    # A picture made from nothing but its ledger entry, a still of one
    # colour (solid_key: ``"black"``, the black still a line before any
    # picture shows over, Phase 60 item 9n2, or ``"#rrggbb"``, a shown
    # solid colour, item 9n3), which kinetic_extract.assets.ship_generated
    # ships once the game's size is known; None for a picture from a
    # game file.
    generated: str | None = None
    # A still that repeats a held video's picture (a route's start,
    # Phase 60 item 9n6): that video's record. The still's source is the
    # video's, and the asset pass ships the video's `lastFrame` as its
    # `file` (kinetic_extract.assets._ship_held_still).
    last_frame_of: "ItemRecord | None" = None
    # A per-language picture (docs/plan.md Phase 61 item 6): the tag of
    # the language whose ``lang/<tag>/media/`` the asset pass ships this
    # image record's picture into, in place of the folder's media/; None
    # for every other record.
    language: str | None = None
    # A route picture (docs/plan.md Phase 63 item 10): the asset pass
    # crops this image record's picture to the box of its pixels with
    # any opacity before shipping it (assets.trim_image); a picture with
    # no transparent margin ships as it is.
    trim: bool = False
    # A layer picture's translated copies (docs/plan.md Phase 65 item 5):
    # image records of the ``tl/<language>/`` pictures that replace it
    # (kinetic_extract.language_pictures.mark_layer_copies). Its trim box
    # holds their visible pixels as well as its own (assets._trim_shared),
    # so each copy, cut to the same box, is drawn in the layer's box.
    trim_with: list["ItemRecord"] = field(default_factory=list)
    # The box a picture trimmed with its copies is cut to, and the pixel
    # size of the picture that box is in: ``((left, top, right, bottom),
    # (width, height))``. The asset pass sets it on a layer picture that
    # has ``trim_with`` (None when it ships whole); a copy is given its
    # layer's before it ships and is cut to that box, scaled to its own
    # size.
    trim_box: tuple[tuple[int, int, int, int], tuple[int, int]] | None = None
    # A `renpy.movie_cutscene` video called with `stop_music` (its
    # default, docs/plan.md Phase 61 item 14): its own sound, when it
    # ships, ducks the music to silence
    # (kinetic_extract.audio_ship._place_video_sound).
    stops_music: bool = False
    # An image, animation or video item's layers (docs/plan.md Phase 64
    # item 9, Phase 65 item 3): each sprite picture drawn over its
    # picture, frames or video, in drawing order, whose own record
    # the asset pass ships trimmed; sprites.place_layers gives the item
    # its `layers` once the game's size is known.
    layer_parts: list["LayerPart"] = field(default_factory=list)
    # The picture's motion (docs/plan.md Phase 65 item 7; motion.Spec),
    # which motion.item_motion writes as the item's `motion` once the
    # game's size is known, with `motionContinues` when
    # ``motion_continues`` (Phase 65 item 7b).
    motion: Any = None
    motion_continues: bool = False
    # An `imageDissolve` transition's masks (docs/plan.md Phase 65 item
    # 12): each (the item's step, an image record of the mask's picture),
    # which the asset pass ships as a picture and names in the step.
    masks: list[tuple[dict[str, Any], "ItemRecord"]] = field(
        default_factory=list)
    # An item a timed pause holds (docs/plan.md Phase 66 item 3): the
    # pause's seconds as written (the item's `moveOn` adds the transition
    # run before it), where it was, and whether it was `hard=True`; None
    # for any other item. A run of such items is what a flip-book drawn
    # in label flow becomes (item 4).
    paused: TimedPause | None = None
    # An item shown only by a `with` before the next picture change
    # (docs/plan.md Phase 66 item 2): where that `with` was; None for any
    # other item. Such items can be a flip-book's frames too (Phase 67
    # item 7).
    timed_by: str | None = None
    # The menu (or screen choice) whose decision this picture with no
    # line moves on into (docs/plan.md Phase 67 item 1; into_decision):
    # the CLI takes the `moveOn` back when that menu stays linear, as
    # Ren'Py waits there for the choice (keep_linear_menu_stops). None
    # for an `if` chain's, which waits for nothing either way.
    into_menu: Any = None


@dataclass(frozen=True)
class TimedPause:
    """A timed pause that holds an item (ItemRecord.paused): `pause N`,
    `renpy.pause(N)` or `with Pause(N)`."""

    seconds: float
    source: str
    hard: bool = False
    # Over no picture change since the last stop: an item with no text
    # over the picture on screen.
    still: bool = False


def sounding_records(record: ItemRecord) -> list[ItemRecord]:
    """``record`` and the records of its layers at any depth, in drawing
    order, whose items may hold `frameSounds` (an animation's, an
    animated layer's: docs/plan.md Phase 65 item 9)."""
    found = [record]
    layers = list(record.layer_parts)
    while layers:
        layer = layers.pop(0)
        found.append(layer.record)
        layers[:0] = layer.children
    return found


def set_video_duration(record: ItemRecord,
                       probe: Callable[[Path], float | None]
                       = probe_duration_seconds) -> None:
    """A video item's ``durationSeconds``, probed from its source file, or
    the placeholder 1.0 with a note when it cannot be probed (the asset
    pass re-probes a source a decoder hook changed). kinetic-extract's
    timeline and ``kinetic-media ship`` both set it here; `probe` is
    ``probe_duration_seconds`` or a memo of it."""
    path = record.asset_abs
    duration = (probe(path)
                if path is not None and path.exists() else None)
    if duration is None:
        duration = 1.0
        record.notes.append(
            "durationSeconds placeholder 1.0: ffprobe unavailable "
            "for source video")
    record.item["durationSeconds"] = duration


@dataclass
class TimelineResult:
    items: list[ItemRecord] = field(default_factory=list)
    source_images: list[Path] = field(default_factory=list)  # for size probe
    # Sizes of images a --decoder hook unwrapped (the raw files above do
    # not open); the asset pass adds them, the size probe counts them.
    decoded_sizes: list[tuple[int, int]] = field(default_factory=list)
    # Menu regions that passed the shape check, as
    # {"record": MenuRecord, "after_idx": int,
    #  "route_spans": [(label, start_idx, end_idx)],
    #  "results": [route result], "how": [how the walk proved it],
    #  "continuing": route index | None, "continue_idx": int | None,
    #  "join": the join's source | None}
    # with indices into ``items`` (docs/plan.md Phase 13; Phase 60 item 4
    # for the results and the join). The CLI turns these into manifest
    # `branches` once the asset pass is known.
    branch_candidates: list[dict[str, Any]] = field(default_factory=list)
    # Track id -> the track the items' audio cues name.
    audio_tracks: dict[str, AudioTrack] = field(default_factory=dict)
    # The audio written onto items that took a cue copied past a nested
    # decision, which the CLI collapses when it withdraws one the copy
    # passes through (docs/plan.md Phase 60 item 9o2l).
    audio_log: list[AudioLog] = field(default_factory=list)
    # Speaker display name -> the coloured Character defines whose lines
    # the walk gave that name (kinetic_extract.presentation).
    speaker_colors: dict[str, list[CharacterColors]] = field(
        default_factory=dict)
    # The `with` expressions met: how many read as a transition, and the
    # cuts by name.
    transitions: TransitionCounts = field(default_factory=TransitionCounts)
    # What the walk reached and left (kinetic_extract.flow): the ledger's
    # `walk` and the summary's lines.
    walk: dict[str, Any] = field(default_factory=dict)
    walk_summary: list[str] = field(default_factory=list)
    # Where the walk left each say statement (flow.WalkLines; None for a
    # file-order walk), for the coverage report (docs/plan.md Phase 68
    # item 5).
    walk_lines: Any = None
    # The values the texts show (kinetic_extract.values.Values; docs/
    # plan.md Phase 60 item 9q), which the CLI fills the fields from.
    values: Any = None
    # Each file a script or image definition named, by its path under
    # game/ (an archive member's key), -> the names it was looked up by,
    # in the order the walk met them: the names Ren'Py's loader tries
    # each language's replacements by (kinetic_extract.language_pictures;
    # docs/plan.md Phase 61 item 6b).
    loader_names: dict[str, list[str]] = field(default_factory=dict)
    # What became of the sprites shown (docs/plan.md Phase 64 item 9):
    # how many `show`s, `hide`s and say statements' attributes changed a
    # layer, and the sprites left out, by kind.
    sprites_placed: int = 0
    sprites_left_out: dict[str, int] = field(default_factory=dict)
    # The `scene`/`show` transforms on the scene's picture the converter
    # cannot read as motion, by kind (docs/plan.md Phase 65 items 1 and
    # 7; motion.NotMotion).
    transforms_not_applied: dict[str, int] = field(default_factory=dict)
    # The `scene`/`show` statements read as motion (docs/plan.md Phase 65
    # item 7), by construct, ``"\0total"`` the statements.
    motion_statements: dict[str, int] = field(default_factory=dict)
    # The game's screen size the scripts set (`gui.init`), else None: the
    # pixels sprites' int positions count in.
    screen_size: tuple[int, int] | None = None
    # Each item a later call of its label reads again -> its first
    # reading's id and what names the call (kinetic_extract.called_again).
    repeats: dict[str, dict[str, str]] = field(default_factory=dict)

    def _next_id(self, slug: str) -> str:
        """``slug`` then the item's place, within the 64-character id
        limit: from item 10,000 on the place takes five digits, and the
        slug loses characters from its end (item 9o2e)."""
        place = f"-{len(self.items) + 1:03d}"
        return slug[:ID_MAX - len(place)] + place


def picture_key(pend: "_Pending | None") -> tuple[Any, ...] | None:
    """What a visual shows, to tell whether two routes left the same
    picture on screen (docs/plan.md Phase 60 item 9r): its kind, image
    name, file, colour or frames, whether it is a held video's last
    frame, and its sprites, with those of the emitted picture a route's
    changed one stands on (``screen_key``). None for no visual."""
    if pend is None:
        return None
    return stack_key(pend) + (
        pend.base_of.layers if pend.base_of is not None else None,)


def stack_key(pend: "_Pending") -> tuple[Any, ...]:
    """screen_key with what Ren'Py's layer holds under a covering picture
    (``_Pending.under``, each screen down the chain, and ``under_routes``),
    to tell whether routes left the same: one cover over different
    screens is not one picture, as its `hide` shows them apart
    (docs/plan.md Phase 67 item 8). screen_key stays what the reader
    sees, for the tests of a change on screen."""
    keys: list[Any] = []
    level: _Pending | None = pend
    while level is not None:
        keys.append(screen_key(level))
        if level.under_routes is not None:
            keys.append(tuple(picture_key(r) for r in level.under_routes))
        level = level.under
    return tuple(keys)


def screen_key(pend: "_Pending") -> tuple[Any, ...]:
    """What a visual shows on screen, as Ren'Py draws it: picture_key
    without the sprites of the picture the player resolves it to
    (``_Pending.base_of``, docs/plan.md Phase 65 item 4b)."""
    return (pend.kind, pend.name, pend.asset_rel, pend.generated,
            tuple(frame[0] or frame[3] for frame in pend.frames),
            id(pend.held_video) if pend.held_video is not None else None,
            pend.motion, pend.layers)


def same_media(a: "_Pending", b: "_Pending") -> bool:
    """Whether two videos or two animations show the same media, as the
    player's `sameMedia` tells it (docs/content-format.md, "Playing on"):
    two videos the same file (the converter writes no range), two
    animations the same frames at the same pace."""
    if a.kind != b.kind:
        return False
    if a.kind == "video":
        return a.asset_rel is not None and a.asset_rel == b.asset_rel
    if a.kind == "animation":
        return bool(a.frames) and [f[0] or f[3] for f in a.frames] == [
            f[0] or f[3] for f in b.frames] and all(
            a.timing.get(k) == b.timing.get(k)
            for k in ("fps", "frameSeconds"))
    return False


def same_picture(a: "_Pending", b: "_Pending") -> bool:
    """Whether two pictures are the same: two stills of the same file or
    colour, else same_media's videos and animations."""
    if a.kind == b.kind == "image":
        return a.asset_rel == b.asset_rel and a.generated == b.generated
    return same_media(a, b)


def motion_source(existing: "Sprite | None", spec: Any) -> "Sprite | None":
    """The sprite whose clock a new sprite of the tag with motion ``spec``
    goes on from (docs/plan.md Phase 65 item 7b): ``existing``, the tag's
    sprite, when ``spec`` is its kept transform (``existing.motion``
    itself) as a `show` with no `at` or block, or a say statement's
    attributes, change its picture, as Ren'Py keeps the transform running
    (`config.keep_running_transform`); else None. A transform given again
    (`show eve sad at sway` while `sway` runs), or the image's own ATL
    block, is a new transform starting from its first statement: Ren'Py's
    `SceneLists.add` passes it only the old one's properties
    (`transform_state` with no `execution`, so `take_state` and not
    `take_execution_state`; docs/plan.md Phase 67 item 2f)."""
    if existing is not None and spec is not None \
            and existing.motion is not None and spec is existing.motion:
        return existing
    return None


class _Pending:
    """The current visual, before lines attach to it."""

    def __init__(self, kind: str, name: str | None, asset_rel: str | None,
                 asset_abs: Path | None, source: str,
                 source_ref: dict[str, str] | None = None):
        # image | video | animation, or text: sprites drawn over each
        # route's own picture after a join of different ones (docs/plan.md
        # Phase 65 item 4b), a text item with `layers`.
        self.kind = kind
        self.name = name
        self.asset_rel = asset_rel   # project-root-relative, for the ledger
        self.asset_abs = asset_abs   # on-disk path (may not exist)
        self.source = source
        self.source_ref = source_ref
        # True when the asset was resolved from an .rpa archive (asset_rel
        # is then "game/<archive>!<key>" and asset_abs the extracted
        # cache file).
        self.from_archive = bool(source_ref and "archive" in source_ref)
        self.consumed = False    # a dialogue line already formed the item
        # True when no file answers this visual (an ATL frame list with a
        # frame found nowhere): it is never the pending visual or shipped
        # as a placeholder (BUG 1); its lines are kept over the last
        # visual (item 9n).
        self.unresolved = False
        # Resolution notes carried onto the item's ledger entry (e.g. an
        # ambiguous implicit name).
        self.notes: list[str] = []
        # The item `transition` its `with` gave (docs/content-format.md,
        # "Transitions"); None: a cut.
        self.transition: dict[str, Any] | None = None
        # An animation's frames, (ledger rel, file path, source ref,
        # generated) each, a generated frame (a solid colour's still, item
        # 9n5) with no file but its ItemRecord.generated name, and its
        # timing fields (parser.AtlImage.timing).
        self.frames: list[tuple[str | None, Path | None,
                                dict[str, str] | None, str | None]] = []
        # The translucent solid-colour frames of a frame list (item 9n5),
        # laid over black: a `show` over a picture cannot show them.
        self.translucent: list[str] = []
        # Each frame's colour with its alpha (solid_key), None for a
        # picture frame: an animated layer's frames (docs/plan.md Phase 65
        # item 8), which keep their alpha.
        self.frame_colours: list[str | None] = []
        self.timing: dict[str, Any] = {}
        # The emitted visual this one repeats at a route's start (Phase
        # 60 item 8b), else None. A repeat no line takes is dropped.
        self.origin: _Pending | None = None
        # The picture a say statement's temporary attributes go back to
        # after their line (Phase 60 item 9m): dropped, too, when no line
        # takes it.
        self.quiet = False
        # Why an unresolved visual resolves nowhere (item 9n).
        self.reason: str | None = None
        # A picture made from nothing (ItemRecord.generated, item 9n2).
        self.generated: str | None = None
        # A solid colour no line, pause, menu or transition has shown yet
        # (item 9n3): replaced now, Ren'Py never shows it.
        self.unseen = False
        # The record emit_media made of it, once emitted.
        self.emitted: ItemRecord | None = None
        # For a still repeating a held video (item 9n6): that video's
        # record, whose `lastFrame` the still shows.
        self.held_video: ItemRecord | None = None
        # A picture whose name a value fills that changes while it shows
        # (item 9q3), else None.
        self.live: _Live | None = None
        # Replaced, before any line took it, by the picture again with a
        # value changed since (item 9q3): Ren'Py never shows it.
        self.superseded = False
        # A sprite change since the last interaction (a sprite shown,
        # moved or hidden, or the scene's own tag hidden) over the picture
        # the reader saw then (docs/plan.md Phase 65 item 13b): a new
        # picture shown before anything waits replaces it with no item of
        # its own, as Ren'Py draws both changes at once.
        self.over_seen = False
        # The picture a `renpy.movie_cutscene` went back to (docs/plan.md
        # Phase 61 item 14), waiting for a line: a menu opening before
        # one shows over it, so it is emitted for the decision to follow.
        self.after_cutscene = False
        # The image tag of the scene's picture (docs/plan.md Phase 64 item
        # 9): a `show` of it replaces the picture; any other tag's is a
        # sprite. None when no statement named it.
        self.tag: str | None = None
        # The sprites drawn over the picture, in drawing order.
        self.layers: tuple[Sprite, ...] = ()
        # A video or an animation that goes on from the same media on
        # screen before it: split from one already shown for a sprite
        # change after its lines (docs/plan.md Phase 65 item 3b), a say
        # statement's image attributes naming the same media, or a
        # route's first item repeating it (item 3c). Its item plays the
        # media on (`continues`, docs/content-format.md "Playing on"), as
        # Ren'Py plays the movie on; the text says why, for the ledger.
        self.continues: str | None = None
        # For the black a `hide` of the scene's own tag leaves (docs/plan.md
        # Phase 65 item 4): the picture it took away, whose size is the
        # stage a picture shown next must cover when the game sets none.
        self.stage: _Pending | None = None
        # Sprites over each route's own picture (kind text, docs/plan.md
        # Phase 65 item 4b): `keepLayers`, its ``layers`` drawn over that
        # picture's own rather than in their place.
        self.keep = False
        # A route's picture with the sprites changed since its join, as
        # Ren'Py shows it there (item 4b): the emitted picture the reader's
        # path resolves to, whose own layers a text item's sprites replace
        # or go over; None for a picture shown as it was emitted.
        self.base_of: _Pending | None = None
        # For the text item a say statement's temporary image attributes
        # go back to after their line at a join whose routes left
        # different pictures (docs/plan.md Phase 65 item 4c): the picture
        # each route shows then, which stays unknown.
        self.joined: list[_Pending] | None = None
        # What a route leaves on screen at its end when that is the
        # picture its last line's temporary image attributes went back
        # to, which no item on the route shows (docs/plan.md Phase 65 item
        # 4d): the join's line must show it (route_end_screen). Its
        # ``base_of`` is the route's emitted picture when they differ by
        # sprites only, else None: no sprites over that picture show it.
        self.way_back = False
        # For a picture put at a join or a shared span's start for such a
        # route (item 4d): the picture each way in left, as the route of a
        # reader through it shows it, for a route ending before a line
        # takes it (route_end_screen).
        self.paths: list[_Pending] | None = None
        # The picture's motion (docs/plan.md Phase 65 item 7; motion.Spec).
        self.motion: Any = None
        # The picture of its tag whose running transform it took over,
        # the same motion (docs/plan.md Phase 65 item 7b): its item's
        # motion goes on from that one's clock (`motionContinues`) when an
        # item showed it or one it took over from, another picture.
        # Cleared once an item shows it.
        self.motion_from: _Pending | None = None
        # A move transition's motion for some of its sprites (docs/plan.md
        # Phase 65 item 12), by the sprite's id: its item's layers only,
        # never copied to a picture made from this one.
        self.one_off: dict[int, Any] = {}
        # Where a `with` showed it, when nothing has waited since (a line,
        # a pause, a menu): replaced before anything waits, it is on
        # screen only for its transition (docs/plan.md Phase 66 item 2).
        self.by_with: str | None = None
        # A dissolve or fade to black shown only by its `with` and dropped
        # before this picture (item 2): ``(out, hold, black, absorbed)``,
        # the fade's `out` and `hold` this item's transition goes on
        # from, the black's own picture (an item moving on by itself
        # before this one when no fade can go on into this one's own
        # transition), and how many transitions read went into it.
        self.through: tuple[float, float, _Pending, int] | None = None
        # An item that moves on by itself after its transition (item 2),
        # `moveOn` its transition's seconds: where the `with` was.
        self.timed: str | None = None
        # Where the `with None` Ren'Py runs before a statement's `with`
        # clause found it, a change since the last wait (docs/plan.md
        # Phase 67 item 2; at_with_none): the clause's transition runs
        # from it, so replaced it is an item moving on at once, the
        # transition's first frame, not a stop and not dropped.
        self.with_none: str | None = None
        # Where the `with` clause whose `with None` took the picture this
        # one shows again was (docs/plan.md Phase 67 item 2d;
        # same_start): that clause's transition runs from the screen to
        # itself and draws nothing, so this one is that screen's one item
        # and the transition's seconds only a wait (give_clause). Also a
        # video shown again with a clause over the screen the reader saw
        # at the last wait, which cuts as both sides draw its one channel
        # (Phase 67 item 2f; replays_seen).
        self.same_start: str | None = None
        # The seconds the `with`s since ``by_with``'s waited beyond their
        # item transitions, its own included (a punch, a shake, a move, a
        # chain's `Pause` before its first change: Resolved.waits_beyond;
        # docs/plan.md Phase 66 item 5c): Ren'Py shows it that much
        # longer, so a `moveOn` it gets, or the hold of the fade it folds
        # into, counts them (shown_seconds).
        self.with_extra = 0.0
        # The shake a `with` left for it (pending_shake) when it is a
        # black folded into the next item's fade (item 5c): Ren'Py shakes
        # only black, which shows nothing, so the fade's item takes none;
        # the black's own item takes it if the fold falls through.
        self.black_shake: dict[str, Any] | None = None
        # The timed pause that holds it (docs/plan.md Phase 66 item 3) and
        # the seconds of the transition a `with` ran before that pause, a
        # punch's or move's included (item 5b), which its `moveOn` counts
        # too.
        self.paused: TimedPause | None = None
        self.paused_after = 0.0
        # A route's last change that the join's `show` of a picture
        # covering the screen replaces before anything waits (docs/plan.md
        # Phase 66 item 2b; drop_covered_end): the route's end picture,
        # which the join's `show` builds on, but never an item.
        self.covered_end = False
        # What a picture of another tag than the scene's, shown with
        # `show` in the scene's place, is drawn over (docs/plan.md Phase 66
        # item 4b): the screen before it, its picture and sprites and what
        # that one is drawn over in turn, all still on Ren'Py's master
        # layer under it, which a `hide` of its tag shows again (reveal).
        # None: nothing under it but Ren'Py's empty scene, black. Never
        # changed once set: a change under it is a copy (cover_changed).
        self.under: _Pending | None = None
        # For one shown so at a join whose routes left different pictures
        # (docs/plan.md Phase 67 item 8): the picture each reader's route
        # left under it, which its `hide` shows again on the reader's path
        # (a `text` item, hide_to_routes). Its items do not carry on
        # (`carries: false`), so that line shows each reader's own.
        self.under_routes: list[_Pending] | None = None
        # The `zorder` it was shown with in the scene's place over another
        # tag's (put_under; 0 by default): a new tag of a lower one goes
        # under it, a sprite of a higher one stays over it.
        self.cover_zorder = 0

    @property
    def drops_bare(self) -> bool:
        """Whether, with no line taking it, it is dropped rather than
        emitted bare. A first frame a clause's `with None` took
        (``with_none``) is emitted, a repeat after a cutscene included
        (docs/plan.md Phase 67 item 2d)."""
        return self.with_none is None and (
            self.origin is not None or self.quiet or self.unseen
            or self.superseded)

    def held_still(self) -> _Pending | None:
        """The picture this emitted video or animation shows once it
        holds its last frame (item 9n6): the video's `lastFrame` still
        (the asset pass ships it from the video's source,
        assets._ship_held_still), the animation's last frame; None for
        one that does not hold it, or a video not yet emitted."""
        if not self.timing.get("holdLastFrame"):
            return None
        if self.kind == "video" and self.emitted is not None:
            still = _Pending("image", self.name, self.asset_rel,
                             self.asset_abs, self.source, self.source_ref)
            still.held_video = self.emitted
        elif self.kind == "animation" and self.frames:
            rel, path, ref, generated = self.frames[-1]
            still = _Pending("image", self.name, rel, path, self.source, ref)
            still.generated = generated
        else:
            return None
        still.tag = self.tag
        still.layers = self.layers
        still.motion = self.motion
        still.under = self.under
        still.under_routes = self.under_routes
        still.cover_zorder = self.cover_zorder
        return still

    def repeat(self, menu_source: str, note: str | None = None,
               plays_on: bool = False) -> _Pending:
        """This emitted visual again, for a route's first line (or, with
        ``note``, a shared span's): no transition (no new entrance); an
        animation that holds its last frame is that frame's picture, and
        a video that holds it its `lastFrame` still (item 9n6), as
        Ren'Py shows them by then. With ``plays_on`` (a route's start,
        reached from the menu's item showing this visual), a video or an
        animation plays on (`continues`, docs/plan.md Phase 65 item 3c),
        as Ren'Py plays it on through the menu."""
        still = self.held_still()
        held = still is not None
        if still is not None:
            again = still
        else:
            again = _Pending(self.kind, self.name, self.asset_rel,
                             self.asset_abs, self.source, self.source_ref)
            again.frames, again.timing = self.frames, self.timing
            again.generated = self.generated
            again.held_video = self.held_video
        again.notes = list(self.notes) + [note or (
            f"repeats the visual on screen at the menu at {menu_source}"
            f"{' (its held last frame)' if held else ''}: a route's first "
            "line, which would otherwise show an earlier route's visual")]
        again.origin = self.origin or self
        again.live = self.live
        again.tag = self.tag
        again.layers = self.layers
        again.motion = self.motion
        again.stage = self.stage
        again.under = self.under
        again.under_routes = self.under_routes
        again.cover_zorder = self.cover_zorder
        # Sprites over each route's own picture, which temporary image
        # attributes went back to (docs/plan.md Phase 65 item 4c).
        again.keep, again.joined = self.keep, self.joined
        if plays_on and again.kind in ("video", "animation"):
            again.continues = (
                f"a route's first item, repeating the {again.kind} on "
                f"screen at the menu at {menu_source}, which a pick reads "
                "on from")
        return again


def _region_end(cand: dict[str, Any]) -> int:
    """The index of the last item of a candidate's region, its shared
    spans included."""
    return max([end for _label, _start, end in cand["route_spans"]]
               + [span["end"] for span in cand.get("shared", [])])


def _holders(candidates: list[dict[str, Any]]
             ) -> list[tuple[dict[str, Any], int] | None]:
    """For each candidate, the innermost one with a route or shared span
    holding it and that block's last item; None on the main line."""
    blocks = sorted([(start, -end, n) for n, cand in enumerate(candidates)
                     for start, end in [
                         *((s, e) for _label, s, e in cand["route_spans"]),
                         *((span["start"], span["end"])
                           for span in cand.get("shared", []))]])
    out: list[tuple[dict[str, Any], int] | None] = [None] * len(candidates)
    open_blocks: list[tuple[int, int, int]] = []
    k = 0
    for n in sorted(range(len(candidates)),
                    key=lambda n: candidates[n]["after_idx"]):
        after = candidates[n]["after_idx"]
        while k < len(blocks) and blocks[k][0] <= after:
            while open_blocks and -open_blocks[-1][1] < blocks[k][0]:
                open_blocks.pop()
            open_blocks.append(blocks[k])
            k += 1
        while open_blocks and -open_blocks[-1][1] < after:
            open_blocks.pop()
        if open_blocks:
            _start, end, holder = open_blocks[-1]
            out[n] = (candidates[holder], -end)
    return out


def finish_candidates(candidates: list[dict[str, Any]], items: int
                      ) -> None:
    """Each candidate's `continueAt` and continuing route (docs/plan.md
    Phase 60 item 4): a decision whose choices meet where an enclosing
    one's do takes that one's `continueAt`; the continuing route is the
    last that reaches the join. A decision with no join item is a pure
    choice: its routes that reached the join end there (`"ending"`), as
    every route did before the walk proved joins.

    A route may hold scenes the game shows one or another of, read one
    after another: those a kept screen's buttons call, or the arms of an
    `if` chain not converted. A decision in one of them that would go on
    past the route's end, skipping the scenes laid out after it, goes on
    at the next of them instead, as no other way reaches it (docs/plan.md
    Phase 68 item 16f); so does one ending a scene's last decision with
    it. One with no join item stays a pure choice: those read on into
    the next scene by themselves.

    A decision whose join shows nothing before the end of the route
    holding it (``stranded``) goes on as that route does, past its end
    (docs/plan.md Phase 69 item 6); ``items`` is how many there are."""
    holders = {id(cand): held
               for cand, held in zip(candidates, _holders(candidates))}

    def outer_of(cand: dict[str, Any]) -> dict[str, Any] | None:
        """The enclosing candidate whose `continueAt` this one takes."""
        state = cand["link"]
        return state.get("cand") if state is not None else None

    def continue_of(cand: dict[str, Any], depth: int = 0) -> int | None:
        if "link" not in cand:
            return cand["continue_idx"]
        outer = outer_of(cand)
        at = (continue_of(outer, depth + 1)
              if outer is not None and depth < 64 else None)
        held = holders[id(cand)]
        if at is None and held is not None and held[1] + 1 < items \
                and stranded(cand):
            # The enclosing decision has no join: any item past the end of
            # the route holding this one ends that route.
            return held[1] + 1
        return at

    def stranded(cand: dict[str, Any] | None) -> bool:
        """Whether ``cand`` goes on as the route holding it does, or meets
        where an enclosing one that does so meets (Phase 69 item 8c)."""
        while cand is not None and not cand.get("stranded"):
            cand = outer_of(cand) if "link" in cand else None
        return cand is not None

    def goes_on(cand: dict[str, Any], depth: int = 0) -> tuple[int, bool]:
        """Where a candidate with a join item continues, and whether that
        is a next scene."""
        own, held = joins[id(cand)], holders[id(cand)]
        assert own is not None
        if held is not None and "continue" in cand["results"] \
                and _region_end(cand) < held[1] < own:
            return _region_end(cand) + 1, True
        if "link" not in cand:
            return own, False
        outer = outer_of(cand)
        if held is not None and held[0] is not outer \
                and held[0].get("link") is cand["link"]:
            # The last thing in a route of one meeting there too.
            outer = held[0]
        # (One with no join has nowhere to go on; the end of its route does:
        # continue_of.)
        return (goes_on(outer, depth + 1)
                if outer is not None and depth < 64
                and joins[id(outer)] is not None else (own, False))

    joins = {id(cand): continue_of(cand) for cand in candidates}
    for cand in candidates:
        held = holders[id(cand)]
        if joins[id(cand)] is None and held is not None \
                and held[1] + 1 == items and stranded(cand):
            cand["at_last"] = [k for k, got in enumerate(cand["results"])
                               if got == "continue"]
    ways = [goes_on(cand) if joins[id(cand)] is not None else (None, False)
            for cand in candidates]
    for cand, (at, scene) in zip(candidates, ways):
        cand["continue_idx"] = at
        if scene:
            # An item of the enclosing route: it stays, should the CLI
            # withdraw the decision whose join this one's was.
            cand.pop("joins_with", None)
            cand["link"] = None
            cand["how"] = [
                how + "; read on at the scene laid out after it"
                if got == "continue" else how
                for how, got in zip(cand["how"], cand["results"])]
    for cand in candidates:
        state = cand.pop("link", None)
        if state is not None and state.get("cand") is not None:
            # The CLI drops this join too if it withdraws that decision.
            cand["joins_with"] = state["cand"]
        joining = [k for k, r in enumerate(cand["results"])
                   if r == "continue"]
        # The continuing route's `then` may name only a span of its own
        # decision that continues (docs/content-format.md, rule 30).
        own = {span["key"]: span for span in cand.get("shared", [])}
        then = cand.get("then") or [None] * len(cand["results"])

        def stays(key: str | None) -> bool:
            """The span ``key`` and each span its `then` goes on to (a
            cross-linked menus' scene, Phase 61 item 13) are this
            decision's own, each continuing."""
            for _hop in range(len(own) + 1):
                if key is None:
                    return True
                if key not in own or own[key]["result"] != "continue":
                    return False
                key = own[key].get("then")
            return False

        eligible = [k for k in joining if then[k] is None or (
            then[k] in own and stays(then[k]))]
        if cand["continue_idx"] is None or not eligible:
            cand["continue_idx"] = None
            for k in joining:
                cand["results"][k] = "ending"
                cand["how"][k] += (", which has no item of its own: a "
                                   "pure choice")
            for span in own.values():
                if span["result"] == "continue":
                    span["result"] = "ending"
                    span["how"] += (", which has no item of its own: a "
                                    "pure choice")
        else:
            cand["continuing"] = eligible[-1]


def go_back_at_the_end(result: TimelineResult,
                       choice_line: Callable[[Any, int], ItemRecord]
                       ) -> None:
    """The decisions whose choices go on past the end of the route holding
    them with nothing laid out after it (``at_last``), where that route goes
    back to an earlier decision (docs/plan.md Phase 69 item 8b): their
    `continueAt` has no item to name, and as pure choices they would end the
    story. Each choice goes back itself (`returnTo`), but for the last, as a
    decision needs one that does not (docs/content-format.md, rule 36): the
    story's last item, which it ends on, is a shared span of the decision
    gone back to. A choice with no other item gets its text as a line
    (``choice_line``). A scene that some of the choices share there is that
    span as it stands."""
    cands = result.branch_candidates
    waiting = {id(cand): cand.pop("at_last") for cand in cands
               if "at_last" in cand}
    holders = {id(cand): held for cand, held in zip(cands, _holders(cands))
               } if waiting else {}
    last = len(result.items) - 1

    def goes_back_to(cand: dict[str, Any]
                     ) -> tuple[dict[str, Any], tuple[Any, int]] | None:
        """The decision the route or shared span holding ``cand`` goes
        back to, and its menu."""
        held = holders[id(cand)]
        holder = held[0] if held is not None else None
        for span in holder["shared"] if holder is not None else ():
            if span["start"] <= cand["after_idx"] and span["end"] == last:
                return (holder, holder["menu"]) \
                    if span["result"] == "return" else None
        for k, (_label, _start, end) in enumerate(
                holder["route_spans"] if holder is not None else ()):
            if end != last:
                continue
            if holder["results"][k] == "return":
                menu = holder["return_to"][k] or holder["menu"]
                return next(((c, menu) for c in cands
                             if c["menu"] == menu), None)
            return goes_back_to(holder) if id(holder) in waiting else None
        return None

    split = None
    for cand in cands:
        back = goes_back_to(cand) if id(cand) in waiting else None
        if back is None or cand["shared"] \
                and [span["end"] for span in cand["shared"]] != [last]:
            continue
        outer, menu = back
        for k in waiting[id(cand)]:
            if cand["then"][k] is not None:
                split = cand, k, outer
                continue
            _label, start, end = cand["route_spans"][k]
            if end < last:
                cand["results"][k], cand["return_to"][k] = "return", menu
                cand["how"][k] = ("goes back to the choice at "
                                  f"{outer['record'].source}")
            elif not any(start <= c["after_idx"] for c in cands
                         if c is not cand and _region_end(c) == last):
                split = cand, k, outer
            # (Else a decision nested in it goes on for it.)
        k = len(cand["results"]) - 1
        if set(cand["results"]) == {"return"} and cand["return_to"][k] \
                and cand["route_spans"][k][2] == last:
            # The last goes back by itself, the choices that go on laid out
            # before it (docs/plan.md Phase 69 item 8c): it is the one that
            # keeps the decision.
            outer = next((c for c in cands
                          if c["menu"] == cand["return_to"][k]), None)
            if outer is not None:
                cand["results"][k], cand["return_to"][k] = "ending", None
                split = cand, k, outer
    if split is None:
        return
    cand, k, outer = split
    first = last
    going = [k]
    if cand["shared"]:
        span = cand["shared"].pop()
        first = span["start"]
        going = [k for k, key in enumerate(cand["then"]) if key is not None]
        for c in cands:
            # A decision inside one of them may go on there too.
            for k, key in enumerate(c["then"] if c is not cand else ()):
                if key == span["key"]:
                    c["then"][k], c["results"][k] = "at-last", "ending"
    elif cand["route_spans"][k][1] == last:
        result.items.insert(last, choice_line(cand["record"], k))
        first = last + 1
    end_at = max(first, last)
    for c in cands:
        if c["after_idx"] >= first:
            continue    # In the span.
        # What holds the decision gone back to holds its span.
        held = first - 1 if c["after_idx"] >= outer["after_idx"] else end_at
        c["route_spans"] = [(label, start, held if end == last else end)
                            for label, start, end in c["route_spans"]]
        for span in c["shared"]:
            if span["end"] == last:
                span["end"] = held
    source = result.items[first].source
    for k in going:
        cand["then"][k] = "at-last"
        cand["how"][k] = (f"goes on to the shared span at {source}, which "
                          "goes back to the choice at "
                          f"{outer['record'].source}")
    outer["shared"].append({
        "key": "at-last", "result": "return", "how": "jumps back to the menu",
        "label": None, "source": source, "start": first, "end": end_at})


class _SliceDone(Exception):
    """Raised internally to stop the walk once a slice is complete."""


# Flip-books (docs/plan.md Phase 66 item 4): the fewest pictures a run of
# pictures each held by a timed pause needs to become an animation item;
# one alone stays the timed picture item 3 made it.
FLIP_BOOK_FEWEST = 2
# The item keys a flip-book's picture may carry: its first picture's
# transition and shake are the animation's own; a later picture's
# transition is its frame dissolve, and it has no shake.
_FLIP_PICTURE_KEYS = frozenset({"id", "type", "transition", "moveOn",
                                "shake", "carries"})
_FLIP_HOLD_KEYS = frozenset({"id", "type", "moveOn"})
# How timed_by_pause's notes start, and emit_media's for a picture
# shown only by a `with`, which a flip-book's frame note replaces.
_PAUSE_NOTE_HELD = "held by the timed pause at "
_PAUSE_NOTE_STILL = "the timed pause at "
_WITH_NOTE_TIMED = "shown only by the transition at "


def _timed_seconds(item: dict[str, Any]) -> float | None:
    """An item's `moveOn` seconds, None when it has none or `"media"`."""
    value = item.get("moveOn")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _flip_picture(record: ItemRecord) -> bool:
    """Whether ``record`` can be a flip-book's picture: a still from a
    file the walk found or a solid colour, held only by a timed pause of
    some time or shown only by a `with` before the next picture change
    (``timed_by``, docs/plan.md Phase 67 item 7), with no line, motion,
    moving or playing sprites or other picture fields."""
    item = record.item
    seconds = _timed_seconds(item)
    found = record.generated is not None or (
        record.asset_abs is not None and record.asset_abs.exists())
    held = (record.paused is not None and not record.paused.still) \
        or record.timed_by is not None
    return (held
            and item.get("type") == "image" and seconds is not None
            and seconds > 0 and set(item) <= _FLIP_PICTURE_KEYS
            and found and _still_layers(record.layer_parts) is not None
            and record.motion is None
            and record.last_frame_of is None and not record.frames
            and not record.trim and not record.trim_with
            and record.language is None and not record.skipped
            and not record.lead_dropped)


def _still_layers(parts: list[LayerPart]) -> list[tuple[Any, ...]] | None:
    """``parts``, a picture's sprites, as what a flip-book compares
    between frames (docs/plan.md Phase 67 item 7): each sprite, its
    picture and its group's layers, the same over every frame when equal;
    None when one moves or plays (motion, an animated layer): such runs
    stay timed items, whose motion clocks the format already keeps."""
    key: list[tuple[Any, ...]] = []
    for layer in parts:
        children = _still_layers(layer.children)
        if layer.sprite.motion is not None or layer.part.frames \
                or layer.motion_continues or children is None:
            return None
        key.append((layer.sprite, layer.part, children))
    return key


def _flip_hold(record: ItemRecord) -> bool:
    """Whether ``record`` is a timed pause over no picture change that a
    flip-book's picture before it holds on for longer: no line, no sound,
    no shake."""
    seconds = _timed_seconds(record.item)
    return (record.paused is not None and record.paused.still
            and record.item.get("type") == "text"
            and set(record.item) <= _FLIP_HOLD_KEYS
            and seconds is not None and seconds > 0
            and not record.audio and not record.layer_parts
            and not record.skipped and not record.lead_dropped)


def _frame_dissolve(transition: Any) -> float | None:
    """A later picture's transition as its frame dissolve: 0 for none,
    a plain dissolve's seconds; None for any other kind, which the
    animation format cannot carry between frames."""
    if transition is None:
        return 0.0
    if isinstance(transition, dict) \
            and transition.get("kind") == "dissolve" \
            and set(transition) <= {"kind", "seconds"}:
        return float(transition["seconds"])
    return None


def _frame_fade(transition: Any, time: float
                ) -> tuple[tuple[float, float], float, float] | None:
    """A later picture's black fade (Ren'Py's `fade`, `Fade(out, hold,
    in)`) as frames: a black frame dissolving in from the picture before
    over the fade's `out` and shown for its `out` and `hold`, then the
    picture dissolving in from black over its `in`, shown for the rest of
    its ``time``: ``((black's seconds, black's dissolve), the picture's
    dissolve, the picture's seconds)``. None for any other transition, a
    coloured fade, or one whose black or picture would have no time."""
    if not isinstance(transition, dict) \
            or transition.get("kind") != "fade" \
            or set(transition) != {"kind", "out", "hold", "in"}:
        return None
    out, hold, fade_in = (float(transition[k])
                          for k in ("out", "hold", "in"))
    black = round(out + hold, 6)
    rest = round(time - black, 6)
    if black <= 0 or rest <= 0 or rest < fade_in:
        return None
    return (black, out), fade_in, rest


def _fade_black(picture: ItemRecord) -> ItemRecord:
    """The black frame a fade into ``picture`` goes through
    (_frame_fade): generated black, as Ren'Py's fade draws it."""
    return ItemRecord(item={"id": "", "type": "image"},
                      source=picture.source, asset=None, generated=BLACK)


def _frame_sounds(audio: dict[str, Any] | None) -> list[str] | None:
    """A later picture's audio as its frame's sounds: the tracks of its
    one-shots played at once (`frameSounds` play no channel); None when it
    holds anything else (music, ambience, a delayed or queued one-shot),
    which ends the run there."""
    if not audio:
        return []
    if set(audio) != {"sfx"}:
        return None
    tracks = []
    for shot in audio["sfx"]:
        if set(shot) - {"track", "channel"} or not shot.get("track"):
            return None
        tracks.append(shot["track"])
    return tracks


def fold_flip_books(result: TimelineResult) -> None:
    """Make each flip-book drawn in label flow one animation item
    (docs/plan.md Phase 66 item 4): two or more pictures in a row, each
    held only by a timed pause (``ItemRecord.paused``, item 3), with no
    line, menu, route edge or other item between them. The animation's
    frames are the pictures, each shown for its item's `moveOn` (the
    `with` before its pause and the pause) plus any timed pause over no
    picture change right after it; a later picture's dissolve is its
    frame dissolve (a black fade a black frame between, _frame_fade) and
    its one-shots its frame sounds. It plays once
    (`loopCount` 1), moves on when its frames end (`moveOn: "media"`) and
    holds its last frame, which stays on screen in Ren'Py until something
    replaces it. The first picture's record becomes the animation, so its
    id, audio, transition and shake stay; ``result``'s branch candidates
    are renumbered for the items folded away."""
    items = result.items
    starts: set[int] = set()
    ends: set[int] = set()
    for cand in result.branch_candidates:
        ends.add(cand["after_idx"])
        for _label, start, end in cand["route_spans"]:
            starts.add(start)
            ends.add(end)
        for span in cand.get("shared", []):
            starts.add(span["start"])
            ends.add(span["end"])
        if cand.get("continue_idx") is not None:
            starts.add(cand["continue_idx"])
    logged = {id(entry.record) for entry in result.audio_log}
    counts = result.transitions
    new_index: list[int] = []
    kept: list[ItemRecord] = []
    i = 0
    while i < len(items):
        record = items[i]
        run: list[tuple[ItemRecord, float, float, list[str]]] = []
        holds: list[list[ItemRecord]] = []
        j = i
        if _flip_picture(record):
            run.append((record, _timed_seconds(record.item) or 0.0, 0.0, []))
            holds.append([])
            # The sprites over every frame, the same on each (docs/plan.md
            # Phase 67 item 7): the animation's layers.
            sprites = _still_layers(record.layer_parts)
            while j + 1 < len(items) and j not in ends \
                    and j + 1 not in starts:
                nxt = items[j + 1]
                if id(nxt) in logged:
                    break
                if _flip_hold(nxt):
                    holds[-1].append(nxt)
                    j += 1
                    continue
                if not _flip_picture(nxt) or "shake" in nxt.item \
                        or _still_layers(nxt.layer_parts) != sprites:
                    break
                time = _timed_seconds(nxt.item) or 0.0
                sounds = _frame_sounds(nxt.audio)
                # Ren'Py's fade takes the sprites to black too, which a
                # black frame under them would not.
                through = None if sprites else _frame_fade(
                    nxt.item.get("transition"), time)
                if through is not None and sounds is not None:
                    # Out to black and in again: a black frame between.
                    black, dissolve, time = through
                    run.append((_fade_black(nxt), black[0], black[1], []))
                    holds.append([])
                else:
                    dissolve = _frame_dissolve(nxt.item.get("transition"))
                if dissolve is None or sounds is None:
                    break
                run.append((nxt, time, dissolve, sounds))
                holds.append([])
                j += 1
        if len(run) < FLIP_BOOK_FEWEST:
            new_index.append(len(kept))
            kept.append(record)
            i += 1
            continue
        new_index.extend([len(kept)] * (j - i + 1))
        kept.append(flip_book(record, run, holds, counts))
        i = j + 1
    if len(kept) == len(items):
        return
    result.items[:] = kept
    for cand in result.branch_candidates:
        cand["after_idx"] = moved_index(new_index, cand["after_idx"],
                                        len(kept))
        if cand.get("continue_idx") is not None:
            cand["continue_idx"] = moved_index(
                new_index, cand["continue_idx"], len(kept))
        cand["route_spans"] = [
            (label, moved_index(new_index, start, len(kept)),
             moved_index(new_index, end, len(kept)))
            for label, start, end in cand["route_spans"]]
        if "shared" in cand:
            cand["shared"] = [
                {**span, "start": moved_index(new_index, span["start"],
                                              len(kept)),
                 "end": moved_index(new_index, span["end"], len(kept))}
                for span in cand["shared"]]


def moved_index(new_index: list[int], old: int, length: int) -> int:
    """An item index after fold_flip_books: its item's new place; one past
    the end stays one past the end, and an empty route's end before its
    start (-1 at the story's start) stays before it."""
    if old < 0:
        return old
    if old >= len(new_index):
        return length + (old - len(new_index))
    return new_index[old]


def flip_book(first: ItemRecord,
              run: list[tuple[ItemRecord, float, float, list[str]]],
              holds: list[list[ItemRecord]],
              counts: TransitionCounts) -> ItemRecord:
    """``first``'s record made the animation of a flip-book's pictures
    (fold_flip_books): each ``run`` entry a picture, its seconds, its
    dissolve and its sounds; ``holds`` the timed pauses over no picture
    change after each. ``first``'s sprites, the same over every frame,
    stay its layers."""
    anim_id = first.item["id"]
    seconds: list[float] = []
    dissolves: list[float] = []
    sounds: list[list[str]] = []
    frames: list[ItemRecord] = []
    notes: list[str] = []
    sources = []
    paused_only = True
    for k, ((picture, time, dissolve, tracks), held) in enumerate(
            zip(run, holds)):
        time = round(time + sum(_timed_seconds(h.item) or 0.0
                                for h in held), 6)
        if dissolve > time:
            notes.append(f"frame {k}: its dissolve of {dissolve:g} s is "
                         f"longer than its {time:g} s: shortened to it")
            dissolve = time
        seconds.append(time)
        dissolves.append(round(dissolve, 6))
        sounds.append(tracks)
        frames.append(ItemRecord(
            item={"id": f"{anim_id}.f{k:03d}", "type": "image"},
            source=picture.source, asset=picture.asset,
            asset_abs=picture.asset_abs, source_ref=picture.source_ref,
            generated=picture.generated))
        if picture.paused is None and picture.timed_by is None:
            notes.append(f"frame {k}: {time:g} s of black, the fade into "
                         f"frame {k + 1} at {picture.source} going out to "
                         "black and holding it")
            continue
        sources.append(picture.paused.source if picture.paused is not None
                       else picture.timed_by)
        paused_only = paused_only and picture.paused is not None
        # Each pause's or `with`'s own note said the item moves on after
        # it: here its frame shows that long instead.
        notes.append(f"frame {k}: {time:g} s, " + ", ".join(
            [f"shown only by the transition at {picture.timed_by}"]
            * (picture.timed_by is not None) + [
                f"the timed pause at {one.paused.source}"
                + (" (hard=True)" if one.paused.hard else "")
                for one in [picture, *held] if one.paused is not None]))
        notes.extend(f"frame {k}: {note}" for one in [picture, *held]
                     for note in one.notes if not note.startswith(
                         (_PAUSE_NOTE_HELD, _PAUSE_NOTE_STILL,
                          _WITH_NOTE_TIMED)))
        if k > 0 and picture.item.get("transition") is not None:
            counts.frame_dissolves += 1
        if k > 0 and tracks and any("channel" in shot
                                    for shot in picture.audio["sfx"]):
            notes.append(f"frame {k}: its sound plays on no channel, as "
                         "an animation frame's sounds do: it overlaps a "
                         "sound still playing rather than stopping it")
    counts.flip_books += 1
    counts.flip_frames += len(sources)
    item: dict[str, Any] = {"id": anim_id, "type": "animation"}
    if len(set(seconds)) == 1:
        item["fps"] = 1 / seconds[0]
    else:
        item["fps"] = len(seconds) / sum(seconds)
        item["frameSeconds"] = seconds
    if any(dissolves):
        item["frameDissolveSeconds"] = dissolves
    if any(sounds):
        item["frameSounds"] = [tracks or None for tracks in sounds]
    item["loopCount"] = 1
    item["holdLastFrame"] = True
    for key in ("transition", "shake"):
        if key in first.item:
            item[key] = first.item[key]
    if run[-1][0].item.get("carries") is False:
        # Its last frame does not carry on (a covering picture over each
        # reader's route's own, docs/plan.md Phase 67 item 8): the line
        # after it shows that one, as after the frame's own item.
        item["carries"] = False
    item["moveOn"] = "media"
    total = round(sum(seconds), 6)
    held_by = ("a timed pause" if paused_only
               else "a timed pause or shown only by its transition")
    notes.insert(0, (
        f"a flip-book of {len(sources)} pictures, each held by {held_by} "
        f"({', '.join(sources)}): one animation playing once in {total:g} "
        "s and moving on by itself when its frames end, its last frame "
        "held, as Ren'Py shows each picture for its "
        + ("pause" if paused_only else "pause or transition")))
    if first.layer_parts:
        notes.insert(1, (
            f"its sprites, the same over every frame, are its layers "
            f"({len(first.layer_parts)}), drawn over the frames as Ren'Py "
            "draws them unchanged over each picture"))
    first.item = item
    first.asset = None
    first.asset_abs = None
    first.source_ref = None
    first.generated = None
    first.frames = frames
    first.notes = notes
    return first


def build_timeline(parses: list[tuple[str, FileParse]],
                   image_defs: dict[str, tuple[str, Any]],
                   characters: dict[str, str],
                   game_dir: Path,
                   start_label: str | None = None,
                   max_items: int | None = None,
                   asset_lookup=None,
                   implicit_lookup=None,
                   audio_files: AudioFiles | None = None,
                   also_labels: list[str] | None = None,
                   include_unreached: bool = False,
                   automatic_names: Callable[[], Iterable[str]] | None
                   = None,
                   given_values: dict[str, Any] | None = None,
                   auto_voice: Any = None,
                   picture_probe: Callable[[Path | None, Any],
                                           sprites.PictureInfo | None]
                   | None = None,
                   game_size: tuple[int, int] | None = None,
                   ) -> TimelineResult:
    """Walk the parsed files' story as Ren'Py runs it, from `label start`
    through jumps, calls and fall-through (kinetic_extract.flow; file-name
    order when there is no `label start`).

    Slice options (docs/plan.md Phase 11): ``start_label`` starts the walk
    at that label instead of `start`; ``max_items`` stops the walk after
    that many items. Both unset (default) means the whole project.
    ``also_labels`` are walked after the story, then, with
    ``include_unreached``, every label still unreached that holds
    dialogue (kinetic_extract.flow).

    ``asset_lookup(rel, kind) -> ("game/<archive>!<key>", extracted_path,
    source_ref) | None`` is
    the .rpa archive fallback (kinetic_extract.rpa.AssetArchives.lookup):
    consulted only when a referenced asset is not on disk next to the
    script; a hit ships the extracted member instead.

    ``implicit_lookup(name, kind) -> (ledger_rel, path, source_ref,
    candidate_count) | None`` is the implicit image index
    (kinetic_extract.images.ImplicitImages.lookup): consulted when a
    scene/show name has no definition, or its defined file exists
    nowhere. Explicit definitions win over it (docs/extracting.md BUG 5).

    Media items carry no ``file``/``poster`` yet: the shipped path is the
    hash of the shipped bytes, known only once the asset pass has made
    them (docs/plan.md Phase 25).

    ``audio_files`` (kinetic_extract.audio_cues.AudioFiles) finds the
    audio files the cues name; by default loose files under
    ``game_dir`` only.

    ``automatic_names()`` gives the names Ren'Py defines from the images
    folder (kinetic_extract.images.ImplicitImages.automatic_names), which
    a say statement's image attributes choose among with the `image`
    definitions (docs/plan.md Phase 60 item 9n); called once, when the
    first attributes are applied.

    ``given_values`` are values for names the converter does not know
    (`--values`, kinetic_extract.values.Values).

    ``auto_voice`` (kinetic_extract.auto_voice.AutoVoice) gives a line
    with no voice of its own its auto-voice file (docs/plan.md Phase 63
    item 11).

    ``picture_probe(path, source_ref)`` reads a picture's size and
    whether it is opaque (sprites.PictureProbe; the CLI's runs the
    `--decoder` hooks), which tells a sprite from a picture covering the
    scene (docs/plan.md Phase 64 item 9).

    ``game_size`` is the folder's size when it is given (`--width` and
    `--height`), which a picture covering the screen is measured against
    where the scripts set no screen size and the picture on screen has
    no size of its own (game_area; docs/plan.md Phase 66 item 2d).
    """
    result = TimelineResult()
    cues = CueWalker(parses, audio_files or AudioFiles(game_dir),
                     auto_voice)
    # Sprites (docs/plan.md Phase 64 item 9): the pictures' probe, the
    # transforms an `at` list names, the layered images by tag and the
    # game's screen size.
    probe = picture_probe or sprites.PictureProbe()
    transforms = sprites.Transforms(
        {name: tdef for _rel, p in parses for name, tdef
         in p.transforms.items()}, transition_defines(parses))
    layered_by_tag: dict[str, list[Any]] = {}
    for def_tag, def_value in image_defs.values():
        if def_tag == "layered":
            layered_by_tag.setdefault(def_value.tag, []).append(def_value)
    for _rel, p in parses:
        if {"width", "height"} <= set(p.screen_size):
            result.screen_size = (p.screen_size["width"],
                                  p.screen_size["height"])
            break
    # Every image name, for a layered image's `auto` groups.
    all_names: list[str] | None = None
    pending: _Pending | None = None
    # The first picture a `scene` showed on the walk, whose size is the
    # stage where the game's size is unknown (game_area).
    first_scene: _Pending | None = None
    colors = character_colors(parses)
    # Each Character's image tag, and the `image` definitions by tag with
    # their attributes, for say statements' image attributes (item 9m).
    image_tags = character_images(parses)
    # The Characters with no name, whose lines are narration (item 9m2).
    nameless = nameless_characters(parses)
    # The Characters that speak in NVL mode, whose lines go into the
    # built-in `nvl` box (docs/plan.md Phase 64 item 11).
    nvl_speakers = nvl_characters(parses)
    # The boxes cleared since their last line, whose next line starts a
    # new run: `nvl` after an `nvl clear`, any box after the statement
    # hook's `clear` (docs/plan.md Phase 64 item 12).
    nvl_clear: set[str] = set()
    # Tag -> each image name with the tag and its attributes: the `image`
    # definitions and the images folder's names (item 9n), built when
    # first needed.
    tagged: dict[str, list[tuple[str, frozenset[str]]]] | None = None
    # The parse whose statement say_picture is applying.
    parsed_now: FileParse | None = None
    # Every loose file under game/ by its path, and by its path in
    # lowercase, for names that match only in case (item 9n), built when
    # first needed.
    loose_lower: tuple[dict[str, str], dict[str, str]] | None = None
    # The unresolved visual whose lines are kept over the picture on
    # screen (item 9n): (name, source, whether a movie, why: the end of
    # its lines' note), else None.
    stale: tuple[str, str, bool, str] | None = None
    # Image names whose stand-in picture was reported.
    stand_ins: set[str] = set()
    # A channel that plays video -> the file it plays (`play movie "f"`),
    # and the channel and name of the `Movie` image on screen that shows
    # what its channel plays (item 9n2), with the tag it is shown as
    # (`show x as t`: `t`; docs/plan.md Phase 65 item 3c), else None.
    movie_files: dict[str, str] = {}
    movie_shown: tuple[str, str, str | None] | None = None
    # The channels a `Movie` image with no `play` file shows.
    movie_channels: set[str] = set()
    for def_tag, def_value in image_defs.values():
        movie_args = movie_call(def_value) if def_tag == "expr" else None
        if movie_args is not None and "play" not in movie_args:
            movie_channels.add(string_literal(
                movie_args.get("channel", '"movie"')) or "movie")
    defines = transition_defines(parses)
    # The store's functions, for a frame's `function` that plays a sound
    # (docs/plan.md Phase 61 item 5): a later `def` replaces an earlier.
    py_functions = {d.name: d for _rel, p in parses for d in p.py_defs
                    if d.kind == "def"}
    # And the parse each came from, whose report on the body's audio
    # (skipped with its `init` block) a converted frame sound withdraws.
    py_parses = {d.name: p for _rel, p in parses for d in p.py_defs
                 if d.kind == "def"}
    # Their sources, and every expression each store name is set to, which
    # a frame's `function` with bound arguments is read through (Phase 65
    # item 9).
    py_texts = {name: d.text for name, d in py_functions.items()}
    store_values: dict[str, list[str]] = {}
    for _rel, p in parses:
        for variable, _scope, expression in p.assignments:
            store_values.setdefault(variable, []).append(expression)
    # A game's own warpers, sampled where a motion uses one (docs/plan.md
    # Phase 65 item 7).
    game_warpers = motion.GameWarpers(py_functions)
    is_warper = motion.warper_test(game_warpers)
    # Each ATL frame list's item fields, read once (its reports with it).
    atl_fields: dict[int, dict[str, Any]] = {}
    # Whether the pending visual changed since the last interaction, so
    # a bare `with` applies to it.
    fresh = False
    # Whether the story has waited for the reader yet (a line, a pause,
    # an interaction): a menu before any picture and any wait shows over
    # Ren'Py's empty scene at once (into_decision).
    interacted = False
    # A shake read and not yet on an item: the next item emitted takes it
    # (docs/plan.md Phase 65 item 12); a `scene`/`show` clause's waits
    # until the pictures its statement replaces are emitted.
    pending_shake: dict[str, Any] | None = None
    clause_shake: dict[str, Any] | None = None
    # A shake read after the `with`s that showed the picture waiting
    # (docs/plan.md Phase 67 item 10), by the shake's id: the shake, that
    # picture and the seconds they had shown it, which the shake's
    # `delay` counts when that picture's item takes it (take_shake), as
    # Ren'Py shakes once its transition ends.
    shake_leads: dict[int, tuple[dict[str, Any], _Pending, float]] = {}
    # The seconds of a `scene`/`show` clause's hold that the parser did not
    # make a `pause` event (a `define`d `Pause`, a chain of `Pause`s alone:
    # docs/plan.md Phase 67 item 6), a timed pause once its statement is
    # walked (shown_events).
    clause_hold: float | None = None
    # The seconds the `with`s since the last interaction waited beyond
    # their item transitions (a punch, a shake, a move transition:
    # Resolved.waits_beyond), which a timed pause after them counts in
    # its `moveOn` (docs/plan.md Phase 66 item 5b); a clause's own `with
    # None` starts it again.
    with_extra = 0.0
    # The seconds of the `with`s since the last interaction that drew the
    # screen to itself (no picture change since the one before, no fade:
    # a dissolve from the hall to the hall), which Ren'Py still waits for
    # (docs/plan.md Phase 67 item 6), and the picture they held
    # (picture_now() then): a timed pause over that same picture counts
    # them; a picture change since leaves them to the picture they held.
    still_extra = 0.0
    still_for: _Pending | None = None
    # A transition Ren'Py runs at the next interaction (`renpy.
    # transition`, a layer dict): applied at the next line, pause, menu.
    deferred: Resolved | None = None
    # The picture on screen at the last interaction, which a move
    # transition moves sprites from; ``snap_next``: take it again at the
    # next event (after a clause's own interaction).
    shown_before: _Pending | None = None
    snap_next = False
    # Where the clause being applied was read: (parse, source).
    clause_at: tuple[Any, str] = (None, "")
    # Note -> (parse, first source, statement, uses) for how transitions
    # were read (a clamped time, a fade colour), reported once each.
    transition_notes: dict[str, list[Any]] = {}
    # Chains the CLI did not prepare (a direct call): English words, and
    # timed choices' time-outs (docs/plan.md Phase 68 item 1b).
    add_timeouts(parses, start_label)
    chance.settle(parses)
    # Labels called again, copied for each call (docs/plan.md Phase 69
    # item 9), unless the CLI did.
    copies = called_again.expand(parses, start_label, also_labels)
    conditions.prepare(parses)
    # A time-out kept only where its menu stays a decision (Phase 68 item
    # 1b): a trial walk, before the values are worked out.
    settle_timeouts(parses, start_label, also_labels, include_unreached)
    settled = settle_straight(parses, start_label, also_labels,
                              include_unreached)
    # The values the texts show at each statement (docs/plan.md Phase 60
    # item 9q): the lines' fields are filled by the CLI, image names here.
    result.values = Values(parses, characters, image_defs, start_label,
                           nameless, given_values, nvl_speakers)
    # The values at the statement the walk is at: a marker (a menu's)
    # keeps the last statement's, a menu's own from its `menu-open`.
    scope_now = result.values.scope(None)
    # While a `scene`/`show` is read, the names it fills with a value that
    # changes while the picture shows (item 9q3: each change is its own
    # picture), else None; and where that picture stops showing.
    live_fields: list[tuple[str, str]] | None = None
    live_until = 0
    # The values at each picture shown again for such a change, by the
    # copy of its `scene`/`show` the walk reads again.
    reshown: dict[int, Any] = {}
    walk = take_up(settled) if settled is not None else follow_labels(
        parses, start_label, also_labels, include_unreached)
    result.walk, result.walk_summary = walk.record, walk.summary
    result.walk_lines = walk.lines
    # The open menu regions, innermost last (Phase 13; nested since Phase
    # 60 item 4).
    menu_stack: list[dict[str, Any]] = []
    # Decisions whose `continueAt` is the join's first item, not yet seen:
    # each (candidate, item count at its `menu-close`).
    awaiting: list[tuple[dict[str, Any], int]] = []
    # Those a linear `if` chain held and let wait on (item 9l).
    released: set[int] = set()
    # The menus kept linear straight after a decision's join that got no
    # line of the converter's words there (menu_lead; item 9o3): each
    # holds the decision, as a chain there does.
    leadless: set[int] = set()
    # The `menu-lead` markers whose menu lays out a line (below).
    shows_line: set[int] = set()
    # Each caption line menu_lead gave a menu the walk keeps linear (item
    # 9o4) -> the menu's source, for its ledger note.
    linear_captions: dict[int, str] = {}
    # The item the last say statement's text went to, which an `extend`
    # line continues; None at a menu's boundaries (a route's line never
    # continues the lead-in's) and before the first line.
    last_line: ItemRecord | None = None
    # The visual of the last media item emitted: the one a `text` item
    # emitted now would show in array order (an older player's rule).
    on_screen: _Pending | None = None
    # The sprites an item has shown, by id (docs/plan.md Phase 65 item 7b;
    # kept so no id is reused).
    shown_sprites: dict[int, Sprite] = {}
    # At a decision's join whose routes left different pictures on screen
    # (docs/plan.md Phase 60 item 9r), the pending and emitted visuals
    # there and the pictures the routes left: while both visuals are
    # still those, the picture on screen depends on the reader's route
    # and is unknown here (``picture_now``).
    unknown_at: tuple[_Pending | None, _Pending | None,
                      list[_Pending]] | None = None
    # How many items there were at the last join that no route of its
    # decision reaches (nobody_here).
    dead_end: int | None = None
    # Each shared span's key -> the visual and ambience where the walk
    # first read it (its `shared-mark`), restored at its `shared-open`.
    span_marks: dict[str, dict[str, Any]] = {}
    # Each shared span's key -> the decisions whose choices meet at it.
    span_joins: dict[str, list[dict[str, Any]]] = {}
    # Each shared span's key -> what every route and span going on to it
    # (its `then`) left on screen, a nested decision's included: its ways
    # in (docs/plan.md Phase 61 item 13, Phase 65 items 3d and 3e;
    # span_lead_screens, span_plays_on).
    # Every way in has ended by the span's `shared-open` (Phase 65 item
    # 3f): a span is its owner's, the nearest decision enclosing every way
    # in, laid out after that decision's routes; and among the scenes of
    # cross-linked menus, flow's lay_out_scenes ranks a scene after the
    # innermost scene holding each way into it, which ranks after the
    # scene holding its own ways in, so every scene a way in lies in,
    # however deep, is laid out first (test_join_pictures, the late way
    # in). A nested decision close_menu keeps linear, or the CLI withdraws
    # after the walk (a chain by the `follows` rules: an item the asset
    # pass drops withdraws the span's owner too, whose range holds it),
    # keeps its routes here, ways in no reader takes, as they were filled
    # before. That only costs a repeat, never shows a wrong picture: the
    # repeat and `continues` need every way in to agree, and the route or
    # span holding the decision, which names the span only when all its
    # paths go on to it, records what its routes read in a row leave, the
    # way in a reader then takes.
    then_screens: dict[str, list[tuple[list[_Pending | None], Any]]] = {}
    # The index of each laid-out shared span's last item, which no
    # decision may hang off (item 9o2), and of each decision's last item
    # (its last route's or span's), which no later decision may hang off
    # either (item 9o2b).
    span_ends: set[int] = set()
    region_ends: set[int] = set()
    # Each decision's last item -> the last item of each of its routes
    # that goes on (through a nested decision ending such a route, that
    # one's), which a cue between its close and the end of the route
    # holding it reaches (docs/plan.md Phase 60 item 9o2i), and the
    # decisions those routes pass through, it first (item 9o2l).
    route_exits: dict[int, tuple[list[int], list[dict[str, Any]]]] = {}
    # Why menu_lead gave the line it last gave (MenuRecord.lead_kind).
    lead_kind = "join"
    # Each menu's outcome, as its `menu-lead` marker carries it.
    lead_outcomes: dict[tuple[int, str | None], Any] = {}
    # Each video source's duration, probed once however many items show
    # it (a route's start repeats a video, say).
    durations: dict[Path, float | None] = {}

    def probed_duration(path: Path) -> float | None:
        if path not in durations:
            durations[path] = probe_duration_seconds(path)
        return durations[path]

    def check_limit() -> None:
        if max_items is not None and len(result.items) >= max_items:
            raise _SliceDone()

    def note_transition(parsed: FileParse, source: str, expr: str,
                        note: str) -> None:
        """A note on how a transition was read, reported once with its
        uses."""
        seen = transition_notes.setdefault(
            note, [parsed, source, f"with {expr}", 0])
        seen[3] += 1

    def read_transition(parsed: FileParse, source: str,
                        expr: str) -> Resolved:
        """Read a `with` expression, counting it and noting how
        (docs/plan.md Phase 65 item 12): an `imageDissolve`'s mask is
        found as Ren'Py finds a displayable's picture, its step dropped
        (noted) when it is found nowhere."""
        got = resolve_transition(expr, defines)
        notes = list(got.notes)
        steps = got.transition if isinstance(got.transition, list) \
            else [got.transition] if got.transition is not None else []
        kept_steps = []
        for step in steps:
            if step.get("kind") == "imageDissolve":
                found = displayable(str(step[MASK]), 0)
                if found.kind != "picture":
                    notes.append(
                        f"ImageDissolve mask {step[MASK]!r} not found "
                        f"({found.reason or found.kind}): a cut")
                    continue
                _k, rel, path, ref, _n = found.found
                step[MASK_FILE] = (rel, path, ref)
            kept_steps.append(step)
        if len(kept_steps) != len(steps):
            got = replace(got, transition=(
                None if not kept_steps else kept_steps[0]
                if not isinstance(got.transition, list) or len(kept_steps)
                == 1 else kept_steps))
        got = replace(got, expr=expr)
        counts = result.transitions
        if got.transition is not None:
            counts.read += 1
        if got.shake is not None:
            counts.shakes += 1
        if got.hold is not None:
            counts.holds += 1
        if not got.read:
            counts.cut[got.cut or _cut_name(expr)] += 1
        for note in notes:
            note_transition(parsed, source, expr, note)
        return got

    def apply_move(got: Resolved, before: _Pending | None,
                   pend: _Pending | None, changed: bool,
                   parsed: FileParse, source: str) -> None:
        """A move transition (docs/plan.md Phase 65 item 12) on the
        picture ``pend`` that the changes since the last interaction made
        of ``before`` (``changed``: there are such changes): Ren'Py's
        zooms on a new scene of another tag are a `zoom` transition; else
        each sprite that moved goes from its old place to its new one,
        each that entered comes in from the stage's edge (or zooms in),
        and each that left goes out to it (or zooms out) as a layer's
        motion: a one-off for the sprites of ``pend``'s item, the `leave`
        of those of the item on screen. Nothing to move is counted and
        reported."""
        spec = got.move
        counts = result.transitions
        name = got.expr or "move"
        if spec is None:
            return
        if not changed or pend is None or pend.consumed:
            counts.moves += 1
            counts.unmoved[name] += 1
            note_transition(parsed, source, name, (
                f"{name}: nothing moves, enters or leaves here (no picture "
                "change): a cut"))
            return
        if spec.zoom is not None and pend.kind in ("image", "animation",
                                                   "video") and (
                before is None or (before.name, before.asset_rel)
                != (pend.name, pend.asset_rel)) and (
                before is None or before.tag is None
                or before.tag != pend.tag):
            # A new scene of another tag grows or shrinks whole.
            counts.read += 1
            pend.transition = {"kind": "zoom", "direction": spec.zoom,
                               "seconds": spec.seconds}
            return
        moved = False
        old_layers = {s.tag: s for s in (before.layers if before else ())}
        new_tags = {s.tag for s in pend.layers}
        one_off: dict[int, motion.Spec] = {}
        for sprite in pend.layers:
            if sprite.motion is not None:
                continue
            end = {**motion.START, **dict(sprite.state)}
            old = old_layers.get(sprite.tag)
            start: dict[str, Any] | None = None
            ease = None
            if old is not None:
                if spec.zoom is None and dict(old.state) != dict(
                        sprite.state):
                    start, ease = {**motion.START, **dict(old.state)}, \
                        spec.ease
            elif spec.zoom in ("in", "inout"):
                start = {**end, "zoom": end["zoom"] * ZOOM_FROM}
            elif spec.enter is not None:
                start, ease = {**end, **EDGE_STATE[spec.enter]}, \
                    spec.enter_ease
            if start is None:
                continue
            program = motion.Program(
                start, [motion.Move(0.0, spec.seconds, ease, start, end)],
                end, spec.seconds, constructs={"move transition"})
            one_off[id(sprite)] = motion.Spec.of(program, {})
            moved = True
        if one_off:
            pend.one_off = {**pend.one_off, **one_off}
        record = before.emitted if before is not None else None
        if record is not None and on_screen is before:
            for layer in record.layer_parts:
                sprite = layer.sprite
                own = sprite.motion
                if sprite.tag in new_tags or (
                        own is not None and own.program.leave is not None
                        or own is not None and "move transition"
                        not in own.program.constructs):
                    # Kept, or moving by its own transform.
                    continue
                rest = {**motion.START, **dict(sprite.state)}
                if spec.zoom in ("out", "inout"):
                    end = {**rest, "zoom": rest["zoom"] * ZOOM_FROM}
                    ease = None
                elif spec.leave is not None:
                    end = {**rest, **EDGE_STATE[spec.leave]}
                    ease = spec.leave_ease
                else:
                    continue
                leave = motion.Program(
                    rest, [motion.Move(0.0, spec.seconds, ease, rest, end)],
                    end, spec.seconds)
                base = own.program if own is not None else motion.Program(
                    rest, [], rest, 0.0)
                layer.sprite = replace(sprite, motion=motion.Spec.of(
                    motion.Program(base.start, base.moves, base.rest,
                                   base.duration, leave,
                                   constructs={"move transition"}), {}))
                moved = True
        counts.moves += 1
        if moved:
            counts.moved += 1
        else:
            counts.unmoved[name] += 1
            note_transition(parsed, source, name, (
                f"{name}: no sprite moves, enters or leaves here: a cut"))

    def give_transition(got: Resolved | None, pend: _Pending | None,
                        changed: bool, parsed: FileParse,
                        source: str,
                        lead: tuple[_Pending, float] | None = None) -> None:
        """What a `with` read gives the picture ``pend`` the changes since
        the last interaction made (``changed``): its transition, or a
        move transition's motion; a shake goes to the next item, after
        ``lead`` (shown_so_far, taken before this `with` ran) when that
        picture's item takes it."""
        nonlocal pending_shake
        if got is None:
            return
        if got.shake is not None:
            pending_shake = dict(got.shake)
            if lead is not None and lead[1] > 0:
                shake_leads[id(pending_shake)] = (pending_shake, *lead)
        if got.move is not None:
            apply_move(got, shown_before, pend, changed, parsed, source)
        elif changed and pend is not None and not pend.consumed and (
                got.transition is not None or not got.read):
            pend.transition = got.transition
        elif not changed and dips(got.transition):
            flash_repeat(got, source)

    def dips(transition: Any) -> bool:
        """Whether a transition shows with no picture change: a fade
        through its colour, or a chain of steps with one (Ren'Py's flashes
        and strobes); any other step from the screen to itself draws
        nothing, a chain's held `Pause` too (docs/plan.md Phase 66 item
        5c)."""
        if isinstance(transition, list):
            return any(dips(step) for step in transition)
        return isinstance(transition, dict) \
            and transition.get("kind") == "fade"

    def flash_repeat(got: Resolved, source: str) -> None:
        """A fade, or a chain with one, after no picture change
        (docs/plan.md Phase 65 item 12): Ren'Py still dips the screen to the colour and back,
        so the picture on screen is shown again, with the transition, as
        the next line's item (an item whose picture is the same file runs
        its transition: docs/content-format.md, "Transitions"). A picture
        only a `with` showed, not yet emitted (`show a with dissolve`, `with
        fade`), is first its own item, moving on after its transition
        (flush_bare), as Ren'Py dips it after that (docs/plan.md Phase 67
        item 6)."""
        nonlocal pending
        current = picture_now()
        if current is None or current.kind == "text":
            return
        again = current.repeat(source, (
            f"repeats the picture on screen for the transition at {source}, "
            "which Ren'Py runs with no picture change (a fade through its "
            "colour)"))
        if current is pending and not pending.consumed:
            if pending.by_with is None:
                # A change no `with` showed, which a line still takes.
                return
            flush_bare(again)
        # Shown at the `with` (an interaction): emitted bare if replaced
        # before a line, as any picture shown so.
        again.origin = None
        if again.kind in ("video", "animation"):
            again.continues = (f"the {again.kind} on screen again for the "
                               f"transition at {source}")
        again.transition = got.transition
        again.by_with = source
        pending = again

    def real_name(rel: str) -> str | None:
        """The loose file under game/ that ``rel`` names, as spelled on
        disk: ``rel`` itself, else the one whose path is ``rel`` but for
        case, as Ren'Py's loader matches a name (its ``lower_map``; item
        9n), else None. On a volume that ignores case a file found under
        another spelling is named as it is spelled on disk, so the ledger
        rebuilds on one that does not."""
        nonlocal loose_lower
        if loose_lower is None:
            loose_lower = ({}, {})
            for dirpath, _dirs, files in os.walk(game_dir):
                for fname in sorted(files):
                    found = Path(dirpath, fname).relative_to(
                        game_dir).as_posix()
                    loose_lower[0][found] = found
                    loose_lower[1].setdefault(found.lower(), found)
        exact, lower = loose_lower
        return exact.get(rel) or lower.get(rel.lower())

    def asset_paths(rel: str | None, kind: str,
                    ) -> tuple[str | None, Path | None,
                               dict[str, str] | None]:
        """find_asset's answer for ``rel``, keeping the name it was
        found by for the file it found (``loader_names``)."""
        got = find_asset(rel, kind)
        _ledger_rel, abs_path, src_ref = got
        if rel is None or src_ref is None:
            return got
        if "member" in src_ref:
            found = src_ref["member"]
        elif abs_path is not None and abs_path.is_file():
            found = src_ref["path"][len("game/"):]
        else:
            return got
        name = re.sub(r"/+", "/", rel).lstrip("/") or rel
        names = result.loader_names.setdefault(found, [])
        if name not in names:
            names.append(name)
        return got

    def find_asset(rel: str | None, kind: str,
                   ) -> tuple[str | None, Path | None,
                              dict[str, str] | None]:
        """(ledger rel, file path, source ref) for a script reference:
        the loose file under game/, else under game/images/, else an
        archive member, a name that differs only in case matching
        (item 9n). Ren'Py's loader looks a file name up under each of
        `config.search_prefixes`, `""` then `"images/"`, so `image x =
        "day1/x.jpg"` plays `game/images/day1/x.jpg` (docs/plan.md Phase
        57 item 4d), and drops a leading `/` and repeated ones."""
        if rel is None:
            return None, None, None
        rel = re.sub(r"/+", "/", rel).lstrip("/") or rel
        for prefix in ("", f"{IMAGES_PREFIX}/"):
            path = game_dir / prefix / rel
            if path.is_file() or (not prefix and path.exists()):
                found = real_name(Path(prefix + rel).as_posix()) \
                    or Path(prefix + rel).as_posix()
                return (f"game/{found}", game_dir / found,
                        {"path": f"game/{found}"})
        if asset_lookup is not None:
            hit = (asset_lookup(rel, kind)
                   or asset_lookup(f"{IMAGES_PREFIX}/{rel}", kind))
            if hit is not None:
                return hit
        for prefix in ("", f"{IMAGES_PREFIX}/"):
            found = real_name(prefix + rel)
            if found is not None:
                return (f"game/{found}", game_dir / found,
                        {"path": f"game/{found}"})
        ledger_rel = f"game/{Path(rel).as_posix()}"
        return ledger_rel, game_dir / rel, {"path": ledger_rel}

    def file_target(rel: str, kind: str) -> _Target:
        """The picture a file name shows, found as Ren'Py's loader finds
        it (asset_paths), or none."""
        ledger_rel, abs_path, src_ref = asset_paths(rel, kind)
        if (src_ref is not None and "archive" in src_ref) \
                or (abs_path is not None and abs_path.is_file()):
            return _Target("picture", (kind, ledger_rel, abs_path, src_ref, 1))
        return _Target("none", reason=f"defined source asset {rel!r} not "
                       "found")

    def implicit_target(name: str, kind: str, reason: str) -> _Target:
        """The implicit image index's picture for ``name``, or none for
        ``reason``. A movie file is a video whatever was looked for: a
        name that only a movie's file answers is one the game's Python
        registers (`renpy.image(name, Movie(...))`; docs/plan.md Phase
        68 item 16f)."""
        hit = (implicit_lookup(name, "video" if kind == "video" else "image")
               if implicit_lookup is not None else None)
        if hit is None:
            return _Target("none", reason=reason)
        ledger_rel, abs_path, src_ref, n = hit
        if Path(ledger_rel).suffix.lower().lstrip(".") in VIDEO_EXTS:
            kind = "video"
        return _Target("picture", (kind, ledger_rel, abs_path, src_ref, n))

    def displayable(text: str, depth: int) -> _Target:
        """What a string shows where Ren'Py takes a displayable (its
        ``renpy.easy.displayable``): one starting with `#` is a solid
        colour, one with a dot a file, any other an image name (item 9n:
        `image a = "b c"` is the image `b c`). A string with a `[`
        substitutes a variable when shown (item 9q): filled with the
        values where the picture shows, else none."""
        text = text.strip()
        if "[" in text:
            filled = scope_now.fill(text)
            if filled.kept:
                kept = ", ".join(f"[{f.expr}] {why}"
                                 for f, why in filled.kept[:3])
                return _Target("none", reason=(
                    f"image {text!r} names a variable the converter does "
                    f"not know here ({kept})"))
            how = follows(text, filled.text) if filled.filled else STEADY
            if how == UNKNOWN or (how == CHANGES and live_fields is None):
                return _Target("none", reason=(
                    f"image {text!r} names a variable that changes while "
                    "it shows, so Ren'Py shows another picture at a later "
                    "line" + (", one the converter does not know"
                              if how == UNKNOWN else "")))
            if how == CHANGES:
                # Each change is its own picture (item 9q3).
                live_fields.append((text, filled.text))
            if filled.filled and depth < _MAX_DEPTH:
                got = displayable(filled.text, depth + 1)
                got.extra.append(f"image {text!r} is {filled.text!r} with "
                                 "the values where it shows")
                return got
            text = filled.text
        if not text:
            return _Target("none", reason="an empty image name")
        if text.startswith("#"):
            colour = hex_colour(text)
            return _Target("solid", colour, reason=None if colour else (
                f"{text!r} is no colour Ren'Py reads"))
        if "." in text:
            return file_target(text, "image")
        if depth >= _MAX_DEPTH:
            return _Target("none", reason=f"image {text!r} names image "
                           f"names more than {_MAX_DEPTH} deep")
        return lookup(" ".join(text.split()), depth + 1)

    def first_picture(refs: list[str], depth: int, what: str,
                      empty: str) -> _Target:
        """The first of ``refs`` that shows a picture or a frame list,
        noted as standing in for ``what``; else ``empty`` (``none`` or
        ``unchanged``)."""
        for ref in refs:
            got = displayable(ref, depth)
            if got.kind in ("picture", "atl"):
                got.notes.append(f"{what}: shows its first picture that "
                                 f"resolves, {ref!r}")
                return got
        if empty == "unchanged":
            return _Target("unchanged", notes=[
                f"{what} and shows no picture that resolves: the visual "
                "stays as it was"])
        return _Target("none", reason=f"{what} and shows no picture that "
                       "resolves")

    def lookup(name: str, depth: int = 0) -> _Target:
        """What a scene/show name shows (docs/extracting.md, "Finding a
        script's files"): its `image` definition first, a frame list, a
        `Movie(play=...)` video, a string read as a displayable, another
        displayable's first picture that resolves (item 9n); else, or
        when the definition shows nothing, the implicit name index
        (BUG 5), a bare `black` or `white` a solid colour when no file of
        its name is (item 9n3)."""
        defined = image_defs.get(name)
        if defined is None:
            got = implicit_target(name, "image", "no image definition or "
                                  "asset answers the name")
            if name not in _SOLID_COLORS:
                return got
            if got.kind == "picture" and got.found[0] == "image" \
                    and _named_file(got.found[1], name):
                got.notes.append(f"image {name!r} is a solid colour: the "
                                 "file of its name shows in its place")
                return got
            # Not a file of another folder that only shares the basename
            # (a `gui/black.png`).
            return _Target("solid", _SOLID_COLORS[name])
        tag, value = defined
        if tag == "atl":
            return _Target("atl", value)
        if tag == "layered":
            # A layered image is drawn as a sprite (sprite_layered).
            return _Target("layered", value)
        kind = "image"
        if tag == "atl-other":
            # A picture with motion around it (docs/plan.md Phase 65 item
            # 7), else the block's first picture: Ren'Py shows the block,
            # never a file of the name.
            moving = image_block_target(value, depth)
            if moving is not None:
                return moving
            return first_picture(
                value.refs, depth,
                f"ATL image {name!r} ({value.source}) is not a frame list",
                "unchanged")
        movie = movie_call(value) if tag == "expr" else None
        if tag == "file":
            got = displayable(value, depth)
        elif movie is not None:
            # A Movie is its video (item 9n2): its `play` file, else what
            # its channel plays (``movie``).
            kind = "video"
            play = movie.get("play")
            played = string_literal(play) if play is not None else None
            if played is not None:
                got = file_target(played, "video")
            elif play is not None:
                got = _Target("none", reason=f"Movie `play={play}` names no "
                              "file the converter knows")
            else:
                channel = string_literal(movie.get("channel", '"movie"'))
                got = _Target("movie", found=channel or "movie")
            got.extra = movie_notes(movie)
            got.timing = movie_timing(movie)
        elif _MOVIE_PLAY_RE.search(value):
            kind, ref = def_value_target(defined)
            got = file_target(ref, kind)
        elif re.match(r"\s*Solid\s*\(", value):
            colour, why = solid_call(value)
            got = _Target("solid", colour, reason=why or None)
        else:
            head = _CALL_HEAD_RE.match(value)
            got = first_picture(
                expression_refs(value), depth,
                f"image {name!r} is {head.group(1) if head else 'an'} "
                "expression the converter cannot show", "none")
        if got.kind == "solid":
            # A file of the name (a black picture beside `image black =
            # "#000"`) shows in its place (item 9n), not a generated
            # still (item 9n3).
            fallback = implicit_target(name, kind, "")
            if fallback.kind == "picture" and fallback.found[0] == "image":
                fallback.notes.append(
                    f"image {name!r} is a solid colour: the file of its "
                    "name shows in its place")
                return fallback
        if got.kind != "none":
            return got
        fallback = implicit_target(name, kind, got.reason or "")
        return fallback if fallback.kind != "none" else got

    def image_block_target(block: Any, depth: int) -> _Target | None:
        """An `image x:` block that shows one picture (a string, or a
        `Solid(...)`) with motion around it (docs/plan.md Phase 65 item
        7): the picture, its ``image_motion`` the other statements; None
        for any other block. Only statements setting properties at once
        may come before the picture."""
        if not parser.picture_with_motion(block.block):
            # Reported where the image is defined.
            return None
        try:
            stmts = motion.parse_atl(block.block,
                                     block.source.rsplit(":", 1)[0],
                                     is_warper)
            for k, stmt in enumerate(stmts):
                if stmt.kind != "interp" or stmt.unread is not None:
                    raise motion.NotMotion(motion.TIMED_ATL, (
                        f"the image's block at {block.source} shows its "
                        "picture partway through"))
                if len(stmt.exprs) == 1 and not stmt.props \
                        and stmt.warper is None:
                    break
                if stmt.exprs or stmt.warper is not None:
                    raise motion.NotMotion(motion.TIMED_ATL, (
                        f"the image's block at {block.source} shows its "
                        "picture after time passes"))
            else:
                raise motion.NotMotion(motion.UNREAD, (
                    f"the image's block at {block.source} shows no "
                    "picture the converter reads"))
        except motion.NotMotion as why:
            # Its first picture, the motion reported where it shows.
            got = first_picture(block.refs, depth, "ATL image",
                                "unchanged")
            if got.kind in ("picture", "atl"):
                got.notes.clear()
                got.image_motion = why
                return got
            return None
        expr = stmt.exprs[0]
        literal = string_literal(expr)
        if literal is not None:
            got = displayable(literal, depth)
        elif re.match(r"\s*Solid\s*\(", expr):
            colour, why = solid_call(expr)
            got = _Target("solid", colour, reason=why or None)
        else:
            return None
        if got.kind not in ("picture", "solid", "atl"):
            return None
        rest = stmts[:k] + stmts[k + 1:]
        if rest:
            got.image_motion = rest
        return got

    def image_block(got: _Target) -> list[Any] | None:
        """The motion statements of the image a name showed: an `image
        x:` block's around its picture, or a one-frame block's
        properties (docs/plan.md Phase 65 item 7)."""
        if got.image_motion:
            return got.image_motion
        atl = got.found if got.kind == "atl" else None
        if atl is None or not atl.still or not atl.props:
            return None
        out: list[Any] = []
        for source, clause in atl.props:
            rel, _sep, line = source.rpartition(":")
            out += motion.parse_atl([(int(line) if line.isdigit() else 0,
                                      clause, 0)], rel, is_warper)
        return out

    def solid_still(got: _Target) -> _Target:
        """A one-frame `image x:` block of a solid colour as that colour,
        its properties its motion (docs/plan.md Phase 65 item 7), so a
        translucent or moving one goes over the picture; else ``got``."""
        atl = got.found if got.kind == "atl" else None
        if atl is None or not atl.still:
            return got
        hit = resolve_frame(atl.frames[0].ref)
        if hit is None or hit[0] != "solid":
            return got
        return _Target("solid", hit[1], notes=got.notes, extra=got.extra,
                       image_motion=image_block(got))

    def resolve_frame(ref: str, depth: int = 0) -> Any:
        """An ATL frame's picture, resolved as a displayable string is
        (``displayable``), or None: a file on disk, under images/ or in
        the archives, or an image name, a one-frame ATL image's frame
        included; a solid colour the converter shows is ``("solid", (r,
        g, b, a))`` (item 9n5). A video, a colour it cannot show or an
        animation is no frame."""
        got = displayable(ref, depth)
        if got.kind == "atl":
            atl = got.found
            return resolve_frame(atl.frames[0].ref, depth + 1) \
                if atl.still and depth < _MAX_DEPTH else None
        if got.kind == "picture" and got.found[0] == "image":
            return got.found
        if got.kind == "solid" and got.found is not None:
            return "solid", got.found
        return None

    def frame_dissolve(parsed: FileParse, atl: Any, k: int,
                       seconds: list[float]) -> float:
        """Frame ``k``'s dissolve (`frameDissolveSeconds`, docs/plan.md
        Phase 61 item 5): its `with`, a dissolve as an item's transition
        reads one (`dissolve`, `Dissolve(t)`, a name defined as one),
        else a cut, reported unless `None`. A dissolve longer than the
        frame is shortened to it, reported, except on a held last frame
        (Ren'Py shows it on), whose time grows to the dissolve's."""
        frame = atl.frames[k]
        expr = frame.transition
        if expr is None:
            return 0.0
        statement = f'"{frame.ref}" with {expr}'
        got = resolve_transition(expr, defines).transition
        if not isinstance(got, dict) or got.get("kind") != "dissolve":
            if expr != "None":
                parsed.reports.append(Report(frame.source, statement, (
                    f"ATL frame transition `with {expr}` not converted: a "
                    "cut (a frame takes only a dissolve)")))
            return 0.0
        dissolve = float(got["seconds"])
        if dissolve > seconds[k]:
            if k == len(seconds) - 1 and atl.held_time:
                seconds[k] = dissolve
            else:
                parsed.reports.append(Report(frame.source, statement, (
                    f"ATL frame dissolve {dissolve:g} s is longer than its "
                    f"frame's {seconds[k]:g} s: shortened to it")))
                dissolve = seconds[k]
        return dissolve

    def frame_sounds(parsed: FileParse, frame: Any) -> list[str]:
        """The tracks a frame's `function`s play (`frameSounds`,
        docs/plan.md Phase 61 item 5, Phase 65 item 9): each a store
        function, or one with constant arguments bound to it, that plays
        one literal file once on a sound channel (audio_cues.frame_sound);
        any other is dropped, reported."""
        ids: list[str] = []
        for expression, at in frame.functions:
            statement = f"function {expression}"
            try:
                play = frame_sound(expression, py_texts, store_values)
            except NoFrameSound as why:
                parsed.reports.append(Report(at, statement, (
                    f"ATL `{statement}` not converted: dropped ({why})")))
                continue
            track, reason = cues.one_shot(play.file, play.channel)
            if track is None:
                parsed.reports.append(Report(at, statement,
                                             f"ATL `{statement}`: {reason}"))
                continue
            ids.append(track)
            withdraw_body_audio(py_parses[play.function],
                                py_functions[play.function])
        return ids

    def withdraw_body_audio(parsed: FileParse, pydef: Any) -> None:
        """The play in a function a frame converted is not skipped
        audio: its report goes (docs/plan.md Phase 61 item 16b)."""
        rel = pydef.source.rsplit(":", 1)[0]
        body = {f"{rel}:{n}" for n in range(
            pydef.line, pydef.line + pydef.text.count("\n") + 1)}
        skipped = SKIPPED_AUDIO.split("{", 1)[0]
        parsed.reports[:] = [
            r for r in parsed.reports
            if not (r.source in body and r.reason.startswith(skipped))]

    def atl_item_fields(parsed: FileParse, atl: Any) -> dict[str, Any]:
        """An ATL frame list's animation fields (parser.AtlImage.timing)
        with its frames' dissolves and sounds (docs/plan.md Phase 61 item
        5), read once per frame list, which reports once."""
        key = id(atl)
        if key not in atl_fields:
            seconds = [f.seconds for f in atl.frames]
            dissolves = [frame_dissolve(parsed, atl, k, seconds)
                         for k in range(len(atl.frames))]
            sounds = [frame_sounds(parsed, f) for f in atl.frames]
            fields = atl.timing(seconds)
            if any(dissolves):
                fields["frameDissolveSeconds"] = dissolves
            if any(sounds):
                fields["frameSounds"] = [ids or None for ids in sounds]
            atl_fields[key] = fields
        fields = atl_fields[key]
        return {k: list(v) if isinstance(v, list) else v
                for k, v in fields.items()}

    def atl_still_reports(parsed: FileParse, atl: Any) -> None:
        """A frame list shown as a still plays none of its frames'
        sound functions: each is reported once."""
        key = id(atl)
        if key in atl_fields:
            return
        atl_fields[key] = {}
        for frame in atl.frames:
            for fn_name, at in frame.functions:
                statement = f"function {fn_name}"
                parsed.reports.append(Report(at, statement, (
                    f"ATL `{statement}` not converted: dropped (the frame "
                    "list shows as a still)")))

    def atl_pending(parsed: FileParse, source: str, name: str,
                    atl: Any) -> _Pending:
        """The visual an ATL frame list shows (parser.AtlImage): an
        animation of its frames; a still when it has one frame or every
        frame is one picture; unresolved, its ``reason`` naming the
        frame, when a frame resolves nowhere (item 9n: its lines are kept
        over the last visual). A solid-colour frame is a generated still
        of its colour (item 9n5), a translucent one laid over black and
        named in ``translucent``."""
        hits = []
        frames = []
        translucent = []
        colours: list[str | None] = []
        for frame in atl.frames:
            hit = resolve_frame(frame.ref)
            if hit is None:
                pend = _Pending("image", name, None, None, source)
                pend.unresolved = True
                pend.reason = (f"ATL frame {frame.ref!r} of image {name!r} "
                               f"({frame.source}): no image definition or "
                               "asset answers it")
                return pend
            if hit[0] == "solid":
                colour = hit[1]
                if colour[3] < 255:
                    translucent.append(frame.ref)
                frames.append((None, None, None,
                               solid_key(over_black(colour))))
                colours.append(solid_key(colour))
            else:
                hits.append(hit)
                frames.append((hit[1], hit[2], hit[3], None))
                colours.append(None)
        if atl.still or len({(f[0], f[3]) for f in frames}) == 1:
            ledger_rel, abs_path, src_ref, generated = frames[0]
            pend = _Pending("image", name, ledger_rel, abs_path, source,
                            src_ref)
            pend.generated = generated
            pend.notes.append(
                f"ATL image ({atl.source}) with one frame: a still"
                if atl.still else
                f"ATL frames ({atl.source}) all show one picture: a still")
            atl_still_reports(parsed, atl)
        else:
            pend = _Pending("animation", name, None, None, source)
            pend.frames = frames
            pend.frame_colours = colours
            pend.timing = atl_item_fields(parsed, atl)
            pend.notes.append(
                f"ATL frame list ({atl.source}): {len(frames)} frames")
        made = sorted({f[3] for f in frames if f[3] is not None})
        if made:
            pend.notes.append(
                "ATL solid-colour frames: a still of each colour at the "
                f"game's size ({', '.join(made)})")
        if translucent:
            pend.translucent = translucent
            pend.notes.append(
                "ATL frames " + ", ".join(repr(r) for r in translucent)
                + " are translucent: laid over black")
        for hit in hits:
            if hit[4] > 1:
                chosen = hit[1].rsplit("!", 1)[-1]
                pend.notes.append(
                    f"ATL frame of {name!r} is ambiguous: {hit[4]} assets "
                    f"answer it; using the first in sorted order "
                    f"({chosen})")
        return pend

    def target_pending(parsed: FileParse, source: str, name: str,
                       got: _Target) -> _Pending | None:
        """The visual a looked-up name shows (``lookup``): a picture, or a
        frame list's animation or still (unresolved when a frame is), or
        a solid colour's generated still (item 9n3), over black when it
        is translucent; None for a colour the converter cannot show, an
        unchanged visual or none."""
        if got.kind == "solid" and got.found is not None:
            pend = solid_pending(source, name, got.found)
        elif got.kind == "atl":
            pend = atl_pending(parsed, source, name, got.found)
        elif got.kind == "picture":
            kind, ledger_rel, abs_path, src_ref, n = got.found
            pend = _Pending(kind, name, ledger_rel, abs_path, source,
                            src_ref)
            if n > 1:
                chosen = ledger_rel.rsplit("!", 1)[-1]
                pend.notes.append(
                    f"image name {name!r} is ambiguous: {n} assets answer "
                    f"it; using the first in sorted order ({chosen})")
        else:
            return None
        pend.notes[:0] = got.notes + got.extra
        if pend.kind == "video":
            pend.timing = dict(got.timing)
        return pend

    def solid_pending(source: str, name: str,
                      colour: tuple[int, int, int, int]) -> _Pending:
        """A still of one colour (item 9n3), laid over black when
        translucent, as on Ren'Py's empty scene."""
        rgb = over_black(colour)
        pend = _Pending("image", name, None, None, source)
        pend.generated = solid_key(rgb)
        written = "#" + "".join(f"{c:02x}" for c in rgb)
        pend.notes.append(
            f"solid colour {written}"
            + (f" (alpha {colour[3]}, laid over black)"
               if colour[3] < 255 else "")
            + ": a still of that colour at the game's size")
        return pend

    def bare_scene(event: Event) -> _Target:
        """What a `scene` naming no image shows (item 9n5): black, as
        Ren'Py clears the layer, noted when the game's own `image black`
        is not the built-in solid black."""
        got = _Target("solid", _SOLID_COLORS[BLACK])
        own = lookup(BLACK)
        if own.kind != "solid" or own.found != _SOLID_COLORS[BLACK]:
            got.extra.append(
                "a bare `scene` clears the layer: black, as Ren'Py shows "
                "it, not the game's own image 'black'")
        return got

    def atl_alpha(parsed: FileParse, event: Event, name: str,
                  got: _Target) -> tuple[_Target, float | None]:
        """A solid colour with the `alpha` its `scene x:`/`show x:` ATL
        block ends at (item 9n5), and that alpha; the colour as it is,
        and None, when the block sets none, or sets one the converter
        cannot follow (noted and reported)."""
        alpha, why = atl_end_alpha(event.atl)
        if why is not None:
            note = (f"ATL `alpha` of {name!r} at {event.source} not read "
                    f"({why}): the colour shows as without the block")
            parsed.reports.append(Report(event.source, name, note))
            return _Target("solid", got.found, notes=got.notes,
                           extra=got.extra + [note]), None
        if alpha is None:
            return got, None
        r, g, b, a = got.found
        faded = (r, g, b, round(a * max(0.0, alpha)))
        return _Target("solid", faded, notes=got.notes, extra=got.extra + [
            f"ATL block at {event.source} ends at alpha {alpha:g}: the "
            "colour shown with that alpha"]), alpha

    def faded_solid(event: Event, got: _Target,
                    alpha: float) -> tuple[_Target, float | None]:
        """A solid colour with the still `alpha` its transforms give it
        (item 9n5; docs/plan.md Phase 65 item 7), and that alpha; the
        colour as it is, and None, at alpha 1."""
        if alpha >= 1:
            return got, None
        r, g, b, a = got.found
        return _Target("solid", (r, g, b, round(a * max(0.0, alpha))),
                       notes=got.notes, extra=got.extra + [
            f"ATL at {event.source} gives alpha {alpha:g}: the colour shown "
            "with that alpha"]), alpha

    def frames_solid_layer(parsed: FileParse, event: Event, name: str,
                           pend: _Pending, image: list[Any] | None,
                           was_fresh: bool, clause: Resolved | None) -> bool:
        """A `show` over the picture of a frame list whose every frame is
        a solid colour, a translucent one among them, as an animated
        layer filling the stage, each frame a still of its colour with
        its alpha, with the transforms' motion (docs/plan.md Phase 65
        item 8). False, changing nothing, when a frame is a picture, no
        picture is on screen or the motion cannot be read."""
        current = picture_now()
        if event.scene or current is None or not pend.frame_colours \
                or any(c is None for c in pend.frame_colours):
            return False
        tag = event.tag or (name.split() or [name])[0]
        existing = layer_of(current, tag)
        area = result.screen_size or NOMINAL_SCREEN
        spec = None
        if event.at or event.atl or image:
            try:
                program, outer = motion.compile_chain(
                    chain_of(event, image), {}, transforms, game_warpers,
                    event.source.rsplit(":", 1)[0],
                    "replace" if existing is not None else "show")
                if motion.derive(program, outer,
                                 motion.item_geometry(area)) is not None:
                    spec = motion.Spec.of(program, outer)
                zorder = zorder_of(event, existing)
            except (motion.NotMotion, sprites.Unplaced):
                return False
        else:
            zorder = zorder_of(event, existing)
        part = SpritePart(None, None, None, 0, 0, int(area[0]), int(area[1]),
                          generated=pend.frame_colours[0],
                          frames=tuple((None, None, c)
                                       for c in pend.frame_colours),
                          frame_refs=tuple(None for _c in pend.frames),
                          timing=layer_timing(pend.timing))
        sprite = Sprite(tag, name, zorder,
                        tuple(sorted(sprites.DEFAULT_STATE.items())),
                        (part,), area, event.source, motion=spec)
        note = (f"frame list {name!r} of solid colours at {event.source}: "
                "an animated layer over the picture, a still of each "
                "colour with its alpha ("
                + ", ".join(dict.fromkeys(pend.frame_colours)) + ")"
                + frames_note(pend) + sprite_motion_note(spec))
        put_sprite(parsed, event, current, sprite, existing, was_fresh,
                   clause, note)
        return True

    def group_of(name: str) -> tuple[list[Any], str] | None:
        """The `contains` blocks of the `image x:` block ``name`` names
        and the block's place (parser.group_block), else None."""
        defined = image_defs.get(name)
        if defined is None or defined[0] != "atl-other":
            return None
        value = defined[1]
        bodies = parser.group_block(value.block)
        return (bodies, value.source) if bodies else None

    def contained(parsed: FileParse, body: list[Any], source: str,
                  name: str, area: tuple[float, float]
                  ) -> tuple[Sprite | None, str]:
        """One `contains` block's picture (docs/plan.md Phase 65 item 8):
        a sprite placed in its group's box (``area``, the screen's size)
        from the box's top left corner, as Ren'Py places a child with no
        position of its own, moved by the block's other statements; an
        animated layer for a frame list. Else None and why."""
        rel = source.rsplit(":", 1)[0]
        atl, _reports = parser.read_atl_image(body, rel, source)
        stmts: list[Any] | None = None
        if atl is not None and not atl.still:
            got = _Target("atl", atl)
        else:
            got = image_block_target(parser.AtlOther(
                source, parser._atl_refs(body), body), 0)
            if got is None or isinstance(got.image_motion,
                                         motion.NotMotion):
                return None, ("shows no picture with motion the converter "
                              "reads")
            stmts = got.image_motion or None
        pend = target_pending(parsed, source, name, got) \
            if got.kind in ("picture", "atl") else None
        if pend is None or pend.unresolved or pend.generated is not None:
            return None, "shows no picture the converter draws"
        if pend.kind == "animation":
            part, _kind, why = frames_part(pend)
            if part is None:
                return None, why
        else:
            info = probe(pend.asset_abs, pend.source_ref)
            if info is None:
                return None, (f"shows {pend.asset_rel!r}, no picture the "
                              "converter reads")
            part = SpritePart(pend.asset_rel, pend.asset_abs,
                              pend.source_ref, 0, 0, info.width, info.height)
        size = (part.width, part.height)
        state, spec = dict(CONTAINED_STATE), None
        if stmts:
            try:
                program, outer = motion.compile_chain(
                    [motion.Element(stmts, label="the contains block")],
                    dict(CONTAINED_STATE), transforms, game_warpers, rel,
                    "show")
                state, spec = rest_and_spec(program, outer, area, size)
            except motion.NotMotion as why:
                return None, f"has motion the converter cannot read: {why.why}"
        if spec is not None:
            count_motion(spec.program)
        return Sprite(name, name, 0, tuple(sorted(state.items())), (part,),
                      size, source, motion=spec), ""

    def group_sprite(parsed: FileParse, event: Event, name: str,
                     group: tuple[list[Any], str], was_fresh: bool,
                     clause: Resolved | None) -> bool:
        """A `scene`/`show` of an `image x:` block of `contains` blocks
        (docs/plan.md Phase 65 item 8): a layer the screen's size holding
        a layer for each block's picture, each with its own motion, the
        group placed and moved as a sprite. False, reported, when a block
        is not one the converter draws: its first picture shows, as
        before."""
        nonlocal fresh
        bodies, where = group
        tag = event.tag or (name.split() or [name])[0]
        current = None if event.scene else picture_now()
        if current is None and not event.scene and joined_pictures(tag):
            return False
        area = result.screen_size or NOMINAL_SCREEN
        rel = where.rsplit(":", 1)[0]
        children = []
        for k, body in enumerate(bodies):
            child, why = contained(parsed, body, f"{rel}:{body[0][0]}",
                                   f"{name} ({k + 1})", area)
            if child is None:
                parsed.reports.append(Report(
                    event.source, event.text or name, (
                        f"`contains` image {name!r} ({where}) not drawn as "
                        f"layers: its block {k + 1} {why}; its first "
                        "picture shows")))
                return False
            children.append(child)
        existing = layer_of(current, tag)
        try:
            state, spec = sprite_placement(event, existing, None, area)
            zorder = zorder_of(event, existing)
        except (sprites.Unplaced, motion.NotMotion) as why:
            kind = why.kind if isinstance(why, motion.NotMotion) \
                else kind_of(str(why))
            sprite_left_out(parsed, event, kind, str(why))
            fresh = was_fresh
            return True
        part = SpritePart(None, None, None, 0, 0, int(area[0]), int(area[1]),
                          children=tuple(children))
        sprite = Sprite(tag, name, zorder, tuple(sorted(state.items())),
                        (part,), area, event.source, motion=spec,
                        motion_from=motion_source(existing, spec))
        moving = sum(1 for c in children if c.motion is not None)
        note = (f"sprite {tag!r}: `contains` image {name!r} ({where}) at "
                f"{event.source}, a layer the screen's size holding "
                f"{len(children)} layers ({moving} moving), "
                f"{sprites.describe(state)}" + sprite_motion_note(spec))
        put_sprite(parsed, event, current, sprite, existing, was_fresh,
                   clause, note)
        return True

    def solid_layer(parsed: FileParse, event: Event, name: str,
                    got: _Target, image: list[Any] | None, was_fresh: bool,
                    clause: Resolved | None) -> bool:
        """A `show` of a solid colour over the picture, translucent or with
        motion (a flash, a dimming), as a layer: a generated still of the
        colour filling the stage with the colour's alpha and the
        transforms' motion (docs/plan.md Phase 65 item 7). False, changing
        nothing, when there is no picture on screen, the colour is opaque
        and still, or its motion cannot be read."""
        current = picture_now()
        if event.scene or current is None:
            return False
        r, g, b, a = got.found
        extra = [motion.Element(props={"alpha": a / 255})] if a < 255 else []
        tag = event.tag or (name.split() or [name])[0]
        existing = layer_of(current, tag)
        try:
            program, outer = motion.compile_chain(
                chain_of(event, image) + extra, {}, transforms, game_warpers,
                event.source.rsplit(":", 1)[0],
                "replace" if existing is not None else "show")
            area = result.screen_size or NOMINAL_SCREEN
            if motion.derive(program, outer,
                             motion.item_geometry(area)) is None:
                return False
            zorder = zorder_of(event, existing)
        except (motion.NotMotion, sprites.Unplaced):
            return False
        spec = motion.Spec.of(program, outer)
        part = SpritePart(None, None, None, 0, 0, int(area[0]), int(area[1]),
                          generated=solid_key((r, g, b)))
        sprite = Sprite(tag, name, zorder,
                        tuple(sorted(sprites.DEFAULT_STATE.items())),
                        (part,), area, event.source, motion=spec)
        written = "#" + "".join(f"{c:02x}" for c in (r, g, b))
        note = (f"solid colour {name!r} ({written}) at {event.source}: a "
                "still of that colour over the picture, as a layer"
                + sprite_motion_note(spec))
        put_sprite(parsed, event, current, sprite, existing, was_fresh,
                   clause, note)
        return True

    def play_video(parsed: FileParse, source: str, asset: str | None,
                   name: str) -> _Pending | None:
        """The visual a video file shows, or None when the file is found
        nowhere: the visual then stays as it was, its lines kept over it
        until `stop movie`, reported (item 9n)."""
        nonlocal stale
        ledger_rel, abs_path, src_ref = asset_paths(asset, "video")
        if not (src_ref is not None and "archive" in src_ref) \
                and (abs_path is None or not abs_path.exists()):
            stale = (Path(asset or "movie").stem, source, True,
                     "resolves nowhere")
            parsed.reports.append(Report(
                source, f"movie {asset}",
                f"unresolvedVisual: video asset {asset!r} not found; its "
                f"lines {KEPT}"))
            return None
        return _Pending("video", name, ledger_rel, abs_path, source, src_ref)

    def cutscene_pending(parsed: FileParse, event: Event
                         ) -> _Pending | None:
        """The video item a `renpy.movie_cutscene` call plays (docs/plan.md
        Phase 61 item 14), its file found as other videos are; None when
        the file is found nowhere, reported: the call plays nothing."""
        call = event.cutscene
        assert call is not None
        ledger_rel, abs_path, src_ref = asset_paths(call.file, "video")
        if not (src_ref is not None and "archive" in src_ref) \
                and (abs_path is None or not abs_path.exists()):
            parsed.reports.append(Report(
                event.source, f"renpy.movie_cutscene {call.file}",
                f"unresolvedVisual: cutscene video {call.file!r} not "
                "found: it plays nothing"))
            return None
        pend = _Pending("video", Path(call.file).stem, ledger_rel, abs_path,
                        event.source, src_ref)
        pend.timing = {**call.fields, "carries": False}
        pend.notes = [
            f"renpy.movie_cutscene at {event.source}: a video item that "
            "does not carry on (carries false), as Ren'Py shows the scene "
            "again once the movie ends", *call.notes]
        if call.moves_on:
            # Ren'Py returns from the call by itself when the movie's
            # passes end, or after `delay` (docs/plan.md Phase 67 item
            # 11b): the item moves on at its media gate.
            pend.timing["moveOn"] = "media"
            pend.notes.append(
                "moves on when the movie ends (moveOn media), after "
                + (f"{call.fields['holdSeconds']:g} s, its delay"
                   if "holdSeconds" in call.fields
                   else f"its {call.fields.get('loopCount', 1)} pass"
                   + ("es" if call.fields.get("loopCount", 1) > 1 else ""))
                + ", as Ren'Py returns from the call with no wait")
        else:
            pend.notes.append(
                "waits for the reader: the movie loops until a click in "
                "Ren'Py, with no delay to end it")
        return pend

    def flush_bare(new: _Pending | None = None,
                   replaced: bool = False) -> None:
        """Emit an unconsumed visual (replaced or at end of flow) bare;
        a route start's repeat of the menu's visual that no line took is
        dropped. ``new`` (or ``replaced``, with no picture of its own):
        the picture replacing it before anything waited, so one only a
        `with` showed is on screen just for its transition
        (shown_by_with)."""
        nonlocal pending
        if pending is not None and not pending.consumed:
            if pending.covered_end:
                # Drawn with the join's covering `show` at once (item 2b).
                pass
            elif pending.drops_bare:
                if new is not None and new.through is None:
                    new.through = pending.through
            elif pending.by_with is not None and (
                    new is not None or replaced):
                shown_by_with(pending, new)
            else:
                emit_media(pending, speaker=None, text=None)
        pending = None

    def is_black(pend: _Pending) -> bool:
        """Whether ``pend`` shows nothing but black: Ren'Py's empty scene,
        a black solid colour, or a picture file every pixel of which is
        opaque black, with no sprites and no motion."""
        if pend.kind != "image" or pend.layers or pend.motion is not None \
                or pend.held_video is not None or pend.live is not None:
            return False
        if pend.generated is not None:
            return pend.generated == BLACK
        black = getattr(probe, "black", None)
        return black is not None and black(pend.asset_abs, pend.source_ref)

    def shown_by_with(old: _Pending, new: _Pending | None) -> None:
        """``old``, which only a `with` showed, replaced by ``new`` (None:
        by a cutscene) before anything waited (docs/plan.md Phase 66 item
        2): Ren'Py's `with` waits for the transition, not the reader. A
        dissolve or fade to black becomes the start of ``new``'s fade
        (``through``, emit_media); a `with None` showed it for no time,
        no item; any other is an item that moves on after its
        transition."""
        nonlocal pending_shake
        counts = result.transitions
        seconds = shown_seconds(old)
        if seconds <= 0 and old.through is None:
            counts.unshown += 1
            return
        if new is not None and new.kind != "text" and is_black(old):
            if old.through is not None:
                # Black after a black: its own transition goes from black
                # to black, a hold.
                out, hold, _black, absorbed = old.through
                into = (out, round(hold + seconds, 6))
                absorbed += old.transition is not None
            else:
                into = to_black(old.transition)
                if into is not None:
                    # A punch after the dissolve to black shakes only
                    # black, after it, so its time is the black's
                    # (docs/plan.md Phase 66 item 5c).
                    into = (into[0], round(into[1] + old.with_extra, 6))
                absorbed = 1
            if into is not None:
                new.through = (into[0], into[1], old, absorbed)
                # The shake waiting for the black shakes only black.
                old.black_shake, pending_shake = pending_shake, None
                return
        old.timed = old.by_with
        emit_media(old, speaker=None, text=None)

    def shown_so_far() -> tuple[_Pending, float] | None:
        """The picture waiting, when only `with`s have shown it since it
        changed, and the seconds they have shown it (folded_seconds): a
        shake a `with` runs now starts that long after its item shows
        (docs/plan.md Phase 67 item 10). None for any other screen: a
        change no `with` has shown yet, or none since the last wait."""
        if pending is None or pending.consumed or pending.by_with is None:
            return None
        return pending, folded_seconds(pending)

    def shown_seconds(pend: _Pending) -> float:
        """How long Ren'Py shows ``pend``, which only `with`s showed: its
        transition, and what its `with`s waited beyond that (a punch, a
        shake, a move; ``with_extra``, docs/plan.md Phase 66 item 5c)."""
        return round(transition_seconds(pend.transition) + pend.with_extra,
                     6)

    def folded_seconds(pend: _Pending) -> float:
        """shown_seconds before ``pend`` is emitted, with the time of the
        dissolve or fade to black its own transition goes on from
        (``through``) when go_on_from_black will fold it in: its item's
        transition then lasts that much longer (docs/plan.md Phase 67
        item 4)."""
        seconds = shown_seconds(pend)
        if pend.through is not None and pend.kind != "text" \
                and from_black(pend.through[:2], pend.transition) is not None:
            seconds = round(seconds + pend.through[0] + pend.through[1], 6)
        return seconds

    def black_with(pend: _Pending) -> str:
        """Where the `with` was that left the black ``pend`` shows on
        (its ``through``), through any black shown after it."""
        black = pend.through[2]
        while black.by_with is None and black.through is not None:
            black = black.through[2]
        return black.by_with or black.source

    def into_decision(pend: _Pending | None, record: Any) -> None:
        """``pend``, the picture a menu or `if` chain (``record``) just
        emitted as its decision's `after` item with no line, nothing
        having waited on it since it changed: Ren'Py shows the menu, or
        says the arm's first line, over it with no wait, so the item moves
        on by itself after its transition (`moveOn` its `with`s' seconds,
        shown_seconds), at once with none (docs/plan.md Phase 67 item 1).
        A following decision then enters its route, or passes on to its
        `continueAt`, with no key; any other shows its choice at once.
        Nothing for None, which the walk passes for a picture Ren'Py
        waited on since it changed (a bare `pause`, an interaction), or
        for a picture emitted before the menu (a line's, a timed pause's:
        not the last item)."""
        if pend is None or pend.emitted is None or not result.items \
                or result.items[-1] is not pend.emitted:
            return
        item = pend.emitted.item
        if item.get("text") or "moveOn" in item:
            return
        seconds = shown_seconds(pend)
        item["moveOn"] = seconds
        result.transitions.into_decision += 1
        if record.condition is None:
            pend.emitted.into_menu = record
        what = ("if chain" if record.condition is not None
                else "screen choice" if record.screen is not None
                else "menu")
        shows = ("says the next line (the first of the arm taken, or the "
                 "one after the chain)" if record.condition is not None
                 else f"shows the {what}")
        pend.emitted.notes.append(
            f"no line before the {what} at {record.source}: Ren'Py {shows} "
            "over this picture with no wait, so it moves on by itself "
            + (f"after {seconds:g} s, as its `with` waits for the transition"
               if seconds else "at once"))

    def pause_seconds(delay: str, depth: int = 0) -> float | None:
        """A timed pause's seconds (docs/plan.md Phase 66 item 3): a
        literal number, in any parentheses, or a name a `define` gives
        one; None for anything else (a variable, an expression)."""
        text = delay.strip()
        while text.startswith("(") and text.endswith(")"):
            text = text[1:-1].strip()
        if _PAUSE_NUMBER_RE.fullmatch(text):
            return float(text)
        name = text[6:] if text.startswith("store.") else text
        if depth < 5 and re.fullmatch(r"[A-Za-z_]\w*", name) \
                and name in defines:
            return pause_seconds(defines[name], depth + 1)
        return None

    def hold_for(seconds: float, source: str, hard: bool,
                 by_with: str | None, extra: float) -> None:
        """A pause whose time is read: timed_pause, except that one
        longer than PAUSE_LONGEST waits for the reader, a stop, as a bare
        pause does (docs/plan.md Phase 66 item 3)."""
        if seconds > PAUSE_LONGEST:
            result.transitions.pause_long += 1
            if pending is not None and not pending.consumed:
                pending.notes.append(
                    f"the pause at {source} waits for the reader here: "
                    f"{seconds:g} s is longer than {PAUSE_LONGEST:g} s, a "
                    "wait for a click")
            wait_for_reader(source)
            return
        timed_pause(seconds, source, hard, by_with, extra)

    def wait_for_reader(source: str) -> None:
        """A pause at ``source`` that waits for the reader: a bare `pause`
        or `renpy.pause()`, or one whose time is not read or too long
        (docs/plan.md Phase 67 item 1b). Ren'Py stops on the screen as it
        is, with no line, so the picture changed since the last stop is
        its own item there, a stop with no text, and the next line is said
        over it, a `text` item. With no change since (after a line, or
        the picture at a menu a route starts over, ``origin``), no item:
        Ren'Py waits a click on the screen the reader stopped on. At the
        story's start, a black still, Ren'Py's empty scene."""
        nonlocal pending
        if pending is None and on_screen is None and not result.items:
            pending = _Pending("image", BLACK, None, None, source)
            pending.generated = BLACK
            pending.notes.append(BLACK_WAIT_NOTE)
        if pending is None or pending.consumed or pending.superseded \
                or (pending.origin is not None
                    and not pending.after_cutscene):
            # The scene a `renpy.movie_cutscene` went back to is a change
            # the reader has not stopped on (the video moves on, docs/
            # plan.md Phase 67 item 11b), so a pause stops on it.
            return
        pending.unseen = False
        pending.notes.append(
            f"the pause at {source} waits for the reader on this picture, "
            "with no line, as Ren'Py stops there; the next line is said "
            "over it")
        emit_media(pending, speaker=None, text=None)
        pending.consumed = True
        result.transitions.pause_stops += 1

    def timed_pause(seconds: float, source: str, hard: bool,
                    by_with: str | None, extra: float) -> None:
        """A timed pause of ``seconds`` at ``source`` (docs/plan.md Phase
        66 item 3), which Ren'Py ends by itself. With a picture change
        since the last stop (``pending``, which ``by_with``, where a
        `with` showed it, ran a transition before the pause), that
        picture's item moves on by itself after the transition and the
        pause; with none, an item with no text over the picture on
        screen moves on after the pause, as Ren'Py shows the screen with
        no line until it ends. Either way the next line is said over the
        same picture, a `text` item. ``extra``: the seconds the `with`s
        before it waited beyond their transitions (a punch, a move
        transition; docs/plan.md Phase 66 item 5b), which Ren'Py runs
        before the pause too."""
        nonlocal pending
        if pending is None and on_screen is None:
            # Nothing shown yet: Ren'Py's empty scene, black.
            pending = _Pending("image", BLACK, None, None, source)
            pending.generated = BLACK
            pending.notes.append(BLACK_PAUSE_NOTE)
        if pending is not None and not pending.consumed:
            pending.paused = TimedPause(seconds, source, hard)
            pending.paused_after = (transition_seconds(pending.transition)
                                    if by_with is not None else 0.0) + extra
            pending.unseen = False
            emit_media(pending, speaker=None, text=None)
            pending.consumed = True
            return
        if result.items \
                and result.items[-1].item.get("box") == parser.TEXT_BOX:
            # A `show text` line is a picture in Ren'Py, which the pause
            # holds on screen: a line, which cannot move on by itself, so
            # it stays the stop it was.
            result.transitions.pause_on_text += 1
            result.items[-1].notes.append(
                f"the timed pause at {source} holds this `show text` line "
                f"for {seconds:g} s in Ren'Py: a line, it waits for the "
                "reader here")
            return
        if seconds + extra < PAUSE_SHORTEST_STILL:
            result.transitions.paused_unseen += 1
            return
        record = ItemRecord(item={"id": result._next_id("pause"),
                                  "type": "text"},
                            source=source, asset=None)
        timed_by_pause(record, TimedPause(seconds, source, hard, still=True),
                       extra)
        take_shake(record)
        cues.attach(record)
        result.items.append(record)
        check_limit()

    def timed_by_pause(record: ItemRecord, paused: TimedPause,
                       after: float) -> None:
        """``record``'s `moveOn` for the timed pause holding it: the
        pause's seconds after the ``after`` seconds of transition the
        `with` ran before it (docs/plan.md Phase 66 item 3), with its
        ledger note and counts."""
        seconds = round(after + paused.seconds, 6)
        record.item["moveOn"] = seconds
        record.paused = paused
        counts = result.transitions
        counts.paused += 1
        if paused.still:
            counts.paused_still += 1
            note = (f"the timed pause at {paused.source}: the picture on "
                    f"screen with no line for {seconds:g} s, moving on by "
                    "itself, as Ren'Py's pause ends by itself")
        else:
            note = (f"held by the timed pause at {paused.source} "
                    f"({paused.seconds:g} s"
                    + (f" after {after:g} s of transition" if after else "")
                    + f"): moves on by itself after {seconds:g} s, as "
                    "Ren'Py's pause ends by itself")
        if paused.hard:
            counts.paused_hard += 1
            note += ("; a hard pause (hard=True), which no click ends in "
                     "Ren'Py: Space ends it here, as it ends any timed item")
        record.notes.append(note)

    def restore_waiting() -> _Pending | None:
        """The picture a line's temporary image attributes go back to
        (say_picture), when no line has taken it yet, else None."""
        if pending is not None and pending.quiet and not pending.consumed:
            return pending
        return None

    def picture_known() -> bool:
        """Whether the walk knows the picture on screen: not at a join
        whose routes left different ones, with no picture since (item
        9r), sprites drawn over each of them since included (docs/plan.md
        Phase 65 item 4b)."""
        nonlocal unknown_at
        if unknown_at is None:
            return True
        if unknown_at[1] is on_screen and (
                unknown_at[0] is pending
                or (pending is None and unknown_at[0] is not None
                    and unknown_at[0].kind == "text")):
            # Sprites over each route's own picture (item 4b) leave it
            # unknown once emitted too: they are no picture.
            return False
        unknown_at = None
        return True

    def picture_now() -> _Pending | None:
        """The picture on screen for a `show`'s image attributes (item
        9n2) and a name's changing values (item 9q3): the pending visual,
        else the last emitted; None when there is none or it is unknown
        (``picture_known``)."""
        if not picture_known():
            return None
        return pending if pending is not None else on_screen

    def pictures_now() -> list[_Pending]:
        """The pictures that may be on screen: the one there, or at a join
        whose routes left different ones, each of those (item 9r)."""
        if not picture_known():
            return list(unknown_at[2])
        current = pending if pending is not None else on_screen
        return [] if current is None else [current]

    def route_way_back(kept: _Pending) -> _Pending:
        """The picture a route's last line's temporary image attributes
        went back to (``kept``), as the route leaves it for the join it
        reaches (docs/plan.md Phase 65 item 4d): itself when the route's
        emitted picture, which a reader's path resolves to, shows it;
        else a copy marked ``way_back``, standing on that picture
        (``base_of``) when the two differ by sprites only."""
        shown = on_screen
        if shown is None or screen_key(shown) == screen_key(kept):
            return kept
        mark = layered_copy(kept, kept.layers, kept.source, "")
        mark.notes = list(kept.notes)
        mark.way_back = True
        if screen_key(shown)[:-1] == screen_key(kept)[:-1]:
            mark.base_of = shown.base_of or shown
        return mark

    def distinct(pictures: Iterable[_Pending | None]) -> list[_Pending]:
        """``pictures`` once each (picture_key), in order, none left out."""
        kept: dict[Any, _Pending] = {}
        for picture in pictures:
            if picture is not None:
                kept.setdefault(picture_key(picture), picture)
        return list(kept.values())

    def ways_back_met(parsed: FileParse, pictures: list[_Pending],
                      between: bool = False,
                      last: _Pending | None = None) -> bool:
        """At a join or a shared span's start, ``pictures`` what each way
        in left: where a route among them ends on a line whose temporary
        image attributes went back with no item showing it (``way_back``;
        docs/plan.md Phase 65 item 4d), the first line there shows each
        route's own picture: an image item where every way in left the
        same (not past a scene between storylines, whose join's line the
        player resolves on the last route read), else a text item with
        `layers` (join_layers, by item 4c's rules), or, where one item
        cannot show it, the line as it was, reported. ``last``, the
        picture the last route's way back left waiting for the join's
        line (item 4e), stays that line's picture where one item cannot
        show it: a withdrawn decision's routes read in a row leave it.
        Whether it did."""
        nonlocal pending, unknown_at
        backs = [p for p in pictures if p.way_back]
        if not backs:
            return False
        source = backs[0].source
        if not between and len({stack_key(p) for p in pictures}) == 1:
            pending = layered_copy(
                backs[0], backs[0].layers, source,
                f"the picture every way in here left, a route's last line's "
                f"temporary image attributes at {source} gone back, which "
                "no item on that route shows")
            pending.quiet = True
            pending.paths = list(pictures)
            unknown_at = None
            return True
        got = None if any(p.base_of is None for p in backs) else \
            join_layers(source, pictures, pictures, over_own=False)
        if got is None and last is not None:
            parsed.reports.append(Report(
                source, "menu",
                "temporary image attributes at a route's end not shown at a "
                "join of different pictures: the line after it shows the "
                "picture the last route's temporary image attributes went "
                "back to on every route, as one item over each route's "
                "picture cannot show each route's own there"))
            return True
        if got is None:
            parsed.reports.append(Report(
                source, "menu",
                "temporary image attributes at a route's end not shown at a "
                "join of different pictures: the line after it shows that "
                "route's picture with the attributes, as one item over each "
                "route's picture cannot take them back there"))
            unknown_at = (pending, on_screen,
                          [shown_back(p) for p in pictures])
            return True
        pending, report = got
        if report is not None:
            parsed.reports.append(Report(source, "menu", report))
        pending.notes.append(
            f"each route's picture after the temporary image attributes at "
            f"{source} went back at its end")
        pending.quiet = True
        # A route ending before a line takes it leaves each route's own
        # still to show (route_end_screen); once a line has, each route's
        # picture is as that line drew it, over the picture the reader's
        # path resolves to.
        pending.joined = list(pictures)
        unknown_at = (pending, on_screen, [shown_back(p) for p in pictures])
        return True

    def shown_back(picture: _Pending) -> _Pending:
        """A route's picture marked ``way_back`` (route_way_back) once a
        line has shown it over the picture the reader's path resolves to:
        unmarked, on that picture still."""
        if not picture.way_back:
            return picture
        shown = layered_copy(picture, picture.layers, picture.source, "")
        shown.notes = list(picture.notes)
        shown.base_of = picture.base_of
        return shown

    def route_end_screen() -> tuple[list[_Pending | None], Any]:
        """What a route (or a shared span) leaves on screen as it ends
        here, for the join it reaches (item 9r): the pictures that may be
        on screen (one, or after a join of its own whose routes left
        different ones, each of those) and the unresolved visual its
        lines are kept under (``stale``). The picture a line's temporary
        attributes go back to is the one Ren'Py shows, marked when no item
        on the route shows it (route_way_back); a visual no line took that
        is dropped leaves the one before it."""
        kept = restore_waiting()
        if kept is not None and kept.joined is not None:
            return list(kept.joined), stale
        if kept is not None:
            if kept.paths is not None:
                return list(kept.paths), stale
            return [route_way_back(kept)], stale
        if not picture_known():
            return list(unknown_at[2]), stale
        shown = pending
        if shown is None or (not shown.consumed and shown.drops_bare):
            shown = on_screen
        return [shown], stale

    def screen_ended(ms: dict[str, Any]) -> None:
        """Record what the route or shared span ending at this boundary
        of menu region ``ms`` leaves on screen (route_end_screen): nothing
        where no reader comes to its end (nobody_here)."""
        outcome = ms.get("outcome") or {}
        way = way_ending(ms)
        if way is None or nobody_here():
            return
        ms["end_screens"][way] = screen = route_end_screen()
        if ms.get("spans"):
            onward = next((span.get("then") for span in
                           outcome.get("shared") or ()
                           if span["key"] == way), None)
        else:
            onward = (outcome.get("then") or {}).get(way)
        if onward is not None:
            then_screens.setdefault(onward, []).append(screen)

    def way_ending(ms: dict[str, Any]) -> int | str | None:
        """The part of menu region ``ms`` being laid out, for its end: a
        route's index, or a shared span's key; None before its first
        route."""
        if ms.get("spans"):
            key: str = ms["spans"][-1][0]
            return key
        return len(ms["starts"]) - 1 if ms["starts"] else None

    def nobody_here() -> bool:
        """Whether no reader comes here: past a decision none of whose
        routes reaches its join, no item since (docs/plan.md Phase 69
        item 8c)."""
        return dead_end == len(result.items)

    def ways_joining(ms: dict[str, Any], outcome: dict[str, Any] | None
                     ) -> list[int | str] | None:
        """The parts of menu region ``ms`` (way_ending) that reach its
        join: the routes that do on their own, and its shared spans that
        do, a route going on into a span reaching the join through it.
        None for a menu kept linear, whose routes are read in a row."""
        cand = ms.get("cand")
        if cand is None or outcome is None:
            return None
        between = spans_between(cand)
        ways: list[int | str] = [
            k for k, result_of, key in zip(cand["kept"], cand["results"],
                                           cand["then"])
            if result_of == "continue" and (key is None or key in between)]
        return ways + [span["key"] for span in cand.get("shared", [])
                       if span["result"] == "continue"
                       and span["key"] not in between]

    def spans_between(cand: dict[str, Any]) -> set[str]:
        """The scenes between storylines (docs/plan.md Phase 63 item 5)
        among a decision's shared spans: one never reaches the join, the
        last route read does, past it."""
        return {span["key"] for span in cand.get("shared", [])
                if span.get("between")}

    def join_screen(ms: dict[str, Any],
                    ways: list[int | str] | None) -> None:
        """At a decision's join (its `menu-close`), the picture on screen
        is the one every route reaching the join (``ways``, ways_joining)
        left, or unknown where they differ (item 9r: before, the last
        route's; docs/plan.md Phase 69 item 8c: the last one laid out's,
        where a route that ends the story or goes back was), as the player
        shows each reader the picture their route left
        (docs/content-format.md, "Text items"). A picture the last route's
        temporary attributes go back to waits for the join's line where
        every route left it, else that line shows each route's own
        (ways_back_met; docs/plan.md Phase 65 item 4e).
        The unresolved visual lines are kept under is the routes' common
        one, else none. A menu kept linear reads its routes in a row and
        keeps the last route's."""
        nonlocal stale, unknown_at, pending, on_screen, dead_end
        if ways is None:
            return
        between = spans_between(ms["cand"])
        ends = [ms["end_screens"][way] for way in ways
                if way in ms["end_screens"]]
        dead_end = None if ends else len(result.items)
        if not ends:
            return
        # Whether what the walk has on screen is what a way in left: the
        # part laid out last is one, or a scene between storylines.
        last = way_ending(ms) in ways or bool(between)
        if not last and restore_waiting() is not None:
            pending = None
        restore = restore_waiting()
        if last and len(ends) == 1:
            if restore is None:
                # The one route reaching the join may end on a line whose
                # temporary attributes went back (docs/plan.md Phase 65
                # item 4d).
                ways_back_met(ms["parsed"], distinct(ends[0][0]))
            return
        stales = {end[1] for end in ends}
        stale = stales.pop() if len(stales) == 1 else None
        shown: dict[Any, _Pending] = {}
        for pictures, _stale in ends:
            for picture in pictures:
                if picture is not None:
                    shown.setdefault(picture_key(picture), picture)
        # Past a scene between storylines the routes' one picture is not
        # the scene's last, on screen as the walk laid it out: the join's
        # line stays a `text` item the player resolves on the reader's
        # path, the last route read.
        if restore is not None and restore.joined is None:
            # A picture the last route's temporary attributes go back to
            # waits for the join's line where every route left it, and
            # past a scene between storylines: it is the one a withdrawn
            # decision's routes read in a row leave. Where every route
            # left it, a route ending before a line takes it leaves each
            # route's own (docs/plan.md Phase 65 item 4d). Where routes
            # left different pictures, the join's line shows each route's
            # own by item 4d's rules (item 4e: before, the last route's
            # for every reader), which a withdrawn decision's reader,
            # reading the routes in a row, resolves to the last route's.
            pictures = list(shown.values())
            if any(p.way_back for p in pictures) and not between:
                if len({stack_key(p) for p in pictures}) == 1:
                    restore.paths = pictures
                else:
                    ways_back_met(ms["parsed"], pictures, last=restore)
            return
        if ways_back_met(ms["parsed"], list(shown.values()), bool(between)):
            # A route ending on a line whose temporary attributes went
            # back, which no item on it shows (item 4d).
            return
        if len(shown) < 2 and not (between and shown):
            if not last and shown:
                on_screen = next(iter(shown.values()))
            return
        if restore is not None:
            # The last route's temporary attributes went back over each of
            # its own pictures (docs/plan.md Phase 65 item 4c): the join's
            # line shows every route's picture as it left it instead, its
            # sprites from its own path.
            got = join_layers(restore.source, list(shown.values()),
                              list(shown.values()), over_own=False)
            if got is not None:
                pending = got[0]
                pending.quiet = True
                pending.joined = list(shown.values())
            else:
                # The routes' sprites differ in a way one item cannot
                # show: the last route's stand for every route's.
                ms["parsed"].reports.append(Report(
                    restore.source, "menu",
                    "sprites at a join of different pictures not shown "
                    "exactly: the join's line shows the sprites the last "
                    "route's temporary image attributes went back to over "
                    "every route's picture"))
        unknown_at = (pending, on_screen, list(shown.values()))

    def span_lead_screens(key: str) -> tuple[list[_Pending], Any] | None:
        """At shared span ``key``'s `shared-open`, when the ways into it
        left different pictures on screen (route_end_screen): those
        pictures and the unresolved visual its lines are kept under, their
        common one or none (item 9r2). The ways in are every route and
        span going on to it (``then_screens``): its decision's own routes,
        a nested decision's routes, the routes and spans of cross-linked
        menus nested in other spans (Phase 61 item 13), all laid out
        before it (docs/plan.md Phase 65 item 3e: before, outside
        cross-linked menus, only its decision's own routes, so a nested
        route showing another picture before going on to the span saw the
        picture where the walk first read it). None when they left one
        picture, or fewer than two are known: the span's first line
        repeats the picture where the walk first read it."""
        ends = then_screens.get(key, [])
        if len(ends) < 2:
            return None
        shown: dict[Any, _Pending] = {}
        for pictures, _stale in ends:
            for picture in pictures:
                if picture is not None:
                    shown.setdefault(picture_key(picture), picture)
        if len(shown) < 2:
            return None
        stales = {end[1] for end in ends}
        return list(shown.values()), (stales.pop() if len(stales) == 1
                                      else None)

    def span_plays_on(ms: dict[str, Any], key: str,
                      screen: _Pending) -> bool:
        """Whether the first item of shared span ``key`` in menu region
        ``ms``, repeating ``screen``, plays its media on (`continues`,
        docs/plan.md Phase 65 item 3d): every route and span going on to
        it, a nested decision's routes included (``then_screens``), left
        a video or an animation showing the same media, so each reader
        reaches it reading on from that media. None known, or fewer than
        its decision's own routes naming it, is no."""
        ends = then_screens.get(key, [])
        then = (ms.get("outcome") or {}).get("then") or {}
        named = sum(1 for name in then.values() if name == key)
        if not ends or len(ends) < named:
            return False
        return all(pictures and all(
            picture is not None and same_media(picture, screen)
            for picture in pictures) for pictures, _stale in ends)

    def flush_keeping_restore() -> None:
        """flush_bare at a join or the end of a join's path, the picture
        a line's temporary attributes go back to kept for the next item:
        Ren'Py takes them back after their line on every path, so the
        join's item is said over it (docs/plan.md Phase 60 item 9o3h). A
        route's start drops it instead, each route starting from the
        picture at its menu (repeat_at_route_start), as a shared span's
        from where the walk first read it."""
        nonlocal pending
        kept = restore_waiting()
        flush_bare()
        pending = kept

    def repeat_at_route_start(ms: dict[str, Any]) -> None:
        """A route's first line is said over the visual on screen at the
        menu; when an earlier route emitted another visual since, that
        line's item repeats the menu's (Phase 60 item 8b). Where the
        picture at the menu is unknown, after a join whose routes left
        different pictures (item 9r), the route starts unknown again with
        no repeat: its first line is a `text` item, which the player
        resolves on the reader's path (item 9r2)."""
        nonlocal pending, unknown_at
        after = ms.get("after_picture")
        if after is not None:
            # A say statement's image attributes before the menu changed
            # the picture, which no item before the menu shows (a say
            # menuitem's, or a line's temporary ones gone): each route's
            # first line shows it (docs/plan.md Phase 60 item 9o3g).
            pending = after.repeat(ms["record"].source, (
                "repeats the picture the image attributes of the say "
                f"statement before the menu at {ms['record'].source} leave "
                "on screen: a route's first line, which would otherwise "
                "show the picture from before them"))
            if after.joined is not None:
                # Sprites over each route's own picture at a join whose
                # routes left different ones (docs/plan.md Phase 65 item
                # 4c): the picture stays unknown.
                unknown_at = (pending, on_screen, list(after.joined))
            return
        if ms["unknown"] is not None:
            unknown_at = (pending, on_screen, list(ms["unknown"]))
            return
        at_menu = ms["screen"]
        if at_menu is None or on_screen is None:
            return
        if (on_screen.origin or on_screen) is not (at_menu.origin
                                                   or at_menu):
            pending = at_menu.repeat(ms["record"].source, plays_on=True)

    def route_needs_lead() -> bool:
        """Whether a menu opening now, nested in a route, would hang off
        an item before that route (Phase 60 item 8c): the route has no
        item yet and no visual waiting that the `menu-open` would emit."""
        if not menu_stack or not menu_stack[-1]["starts"]:
            return False
        if len(result.items) > menu_stack[-1]["starts"][-1]:
            return False
        return pending is None or pending.consumed or pending.drops_bare

    def span_needs_lead() -> bool:
        """Whether a menu opening now stands at the head of the shared span
        being laid out, no item of the span before it (docs/plan.md Phase
        69 item 8): it hangs off an item of the span."""
        spans = menu_stack[-1].get("spans") if menu_stack else None
        return bool(spans) and len(result.items) <= spans[-1][1]

    def tags() -> dict[str, list[tuple[str, frozenset[str]]]]:
        """Tag -> each image name with the tag and its attributes: the
        `image` definitions, and the names Ren'Py gives the images
        folder's files (item 9n), which a definition of the same name
        replaces, as Ren'Py defines those only where none is."""
        nonlocal tagged
        if tagged is None:
            tagged = {}
            names = dict.fromkeys(image_defs)
            for auto in (automatic_names() if automatic_names else ()):
                names.setdefault(auto)
            for key in names:
                parts = key.split()
                if parts:
                    tagged.setdefault(parts[0], []).append(
                        (key, frozenset(parts[1:])))
        return tagged

    def attribute_name(tag: str, shown: list[str],
                       attrs: tuple[str, ...]) -> str:
        """The image a `show` of ``tag`` with ``attrs`` (`-x` removing x)
        picks while ``tag`` shows with the attributes ``shown``, as
        Ren'Py's ``choose_image`` picks among the `image` definitions
        and the images folder's names (``tags``): each of the name's
        attributes given or kept from the shown ones, every given one
        among them, the most attributes winning, a tie none. With no such definition, the name `show tag attrs` writes
        (the shown attributes, those removed aside, when none is given),
        which the files may answer."""
        remove = {a[1:] for a in attrs if a.startswith("-")}
        required = {a for a in attrs if not a.startswith("-")}
        allowed = required | {a for a in shown if a not in remove}
        best: list[str] = []
        size = -1
        for key, have in tags().get(tag, ()):
            if required <= have <= allowed:
                if len(have) > size:
                    best, size = [key], len(have)
                elif len(have) == size:
                    best.append(key)
        if len(best) == 1:
            return best[0]
        if required:
            return " ".join([tag] + [a for a in attrs
                                     if not a.startswith("-")])
        return " ".join([tag] + [a for a in shown if a not in remove])

    def say_name(tag: str, shown: list[str],
                 attrs: tuple[str, ...]) -> tuple[str, str | None]:
        """The image a say statement's attributes ``attrs`` show while
        ``tag`` shows with ``shown`` (item 9n3): the image named the tag
        and the attributes as written, when there is one and none removes
        (`-x`), as Ren'Py's ``apply_attributes`` takes it first; else the
        attribute choice (``attribute_name``). With it, the attribute
        choice the exact name won over, else None."""
        chosen = attribute_name(tag, shown, attrs)
        exact = " ".join((tag,) + attrs)
        if any(a.startswith("-") for a in attrs) or exact == chosen:
            return chosen, None
        if any(key == exact for key, _have in tags().get(tag, ())):
            return exact, chosen
        return chosen, None

    def show_name(name: str, scene: bool) -> str:
        """The image a `scene`/`show` of ``name`` that names no image
        shows, as Ren'Py's ``apply_attributes`` picks it (item 9n2): for
        a `show` of the tag of the picture on screen, the attribute
        choice of a say statement's attributes (``attribute_name``: the
        given ones, `-x` removing, the shown ones kept); for a `scene`,
        which clears the layer, the choice with none kept. ``name``
        itself when nothing else answers. At a join whose routes left
        different pictures (item 9r), the choice they all give, else the
        choice with none kept."""
        parts = name.split()
        if not parts:
            return name
        chosen = set()
        for current in ([] if scene else pictures_now()):
            # The attributes shown under the tag: a sprite's, or the
            # scene picture's when it shows as the tag, `as` included
            # (docs/plan.md Phase 65 item 3d).
            layer = layer_of(current, parts[0])
            if layer is not None:
                kept = layer.name.split()[1:]
            elif shown_tag(current) == parts[0]:
                kept = (current.name or "").split()[1:]
            else:
                kept = []
            chosen.add(attribute_name(parts[0], kept, tuple(parts[1:])))
        if len(chosen) == 1:
            return chosen.pop()
        return attribute_name(parts[0], [], tuple(parts[1:]))

    # -- sprites (docs/plan.md Phase 64 item 9) ----------------------------

    def shown_tag(current: _Pending) -> str | None:
        """The tag the scene's picture ``current`` shows as: the one its
        statement gave it (`show x as t`), else its image name's first
        word."""
        if current.tag is not None:
            return current.tag
        return ((current.name or "").split() or [None])[0]

    def layer_of(current: _Pending | None, tag: str) -> Sprite | None:
        """The sprite of ``tag`` drawn over ``current``, else None."""
        if current is None:
            return None
        return next((s for s in current.layers if s.tag == tag), None)

    def known_names() -> list[str]:
        """Every image name: the definitions and the images folder's."""
        nonlocal all_names
        if all_names is None:
            names = dict.fromkeys(image_defs)
            for auto in (automatic_names() if automatic_names else ()):
                names.setdefault(auto)
            all_names = list(names)
        return all_names

    def layered_for(name: str) -> tuple[Any, tuple[str, ...]] | None:
        """The layered image a `show` of ``name`` draws, and the
        attributes it gives it, else None: the one of the name's tag
        whose own attributes the name holds, the most of them; an image
        defined by exactly the name is not one."""
        words = name.split()
        if not words or words[0] not in layered_by_tag:
            return None
        if name in image_defs and image_defs[name][0] != "layered":
            return None
        best = None
        for image in layered_by_tag[words[0]]:
            own = image.name.split()[1:]
            if set(own) <= set(words[1:]) and (
                    best is None or len(own) > len(best.name.split())):
                best = image
        if best is None:
            return None
        own = set(best.name.split()[1:])
        return best, tuple(w for w in words[1:] if w not in own)

    def sprite_left_out(parsed: FileParse, event: Event, kind: str,
                        why: str) -> None:
        """Report a sprite the converter does not draw, counted by
        ``kind``; the picture stays as it was."""
        result.sprites_left_out[kind] = \
            result.sprites_left_out.get(kind, 0) + 1
        statement = event.text or (
            f"{'scene' if event.scene else 'show'} {event.name}")
        parsed.reports.append(Report(
            event.source, statement,
            f"sprite not drawn ({kind}): {why}; left out"))

    def chain_of(event: Event, image: list[Any] | None
                 ) -> list[motion.Element]:
        """The transforms a `scene`/`show` applies, innermost first (docs/
        plan.md Phase 65 item 7): its image's own `image x:` block, its
        `at` list, its ATL block; raises motion.NotMotion."""
        elements = []
        if isinstance(image, motion.NotMotion):
            raise image
        if image:
            elements.append(motion.Element(image, label="the image's block"))
        for expr in event.at:
            elements.append(motion.at_element(expr, transforms, is_warper))
        if event.atl:
            elements.append(motion.Element(motion.parse_atl(
                event.atl, event.source.rsplit(":", 1)[0], is_warper),
                label="the ATL block"))
        return elements

    def count_motion(program: motion.Program) -> None:
        """One statement read as motion, counted by its constructs."""
        stats = result.motion_statements
        stats["\0total"] = stats.get("\0total", 0) + 1
        for name in program.constructs:
            stats[name] = stats.get(name, 0) + 1

    def picture_canvas(pend: _Pending | None) -> tuple[int, int] | None:
        """A still picture's pixel size, which its motion draws it at
        when it differs from the screen."""
        if pend is not None and pend.kind == "image" \
                and pend.generated is None:
            info = probe(pend.asset_abs, pend.source_ref)
            if info is not None:
                return (info.width, info.height)
        return None

    def item_spec(event: Event, pend: _Pending | None,
                  image: list[Any] | None,
                  extra: list[motion.Element] | None = None,
                  event_name: str = "show") -> motion.Spec | None:
        """The motion of the scene's picture ``pend`` a `scene`/`show`
        gives (None when it moves and sets nothing); raises
        motion.NotMotion."""
        elements = chain_of(event, image) + list(extra or [])
        if not elements:
            return None
        program, outer = motion.compile_chain(
            elements, {}, transforms, game_warpers,
            event.source.rsplit(":", 1)[0], event_name)
        spec = motion.Spec.of(program, outer, picture_canvas(pend))
        # The game's size may be known only once the walk is done (the
        # most common picture size): a picture of another size that the
        # motion places keeps it.
        area = result.screen_size or NOMINAL_SCREEN
        if motion.item_motion(spec, area) is None and not (
                result.screen_size is None and spec.canvas is not None
                and motion.places(spec)):
            return None
        return spec

    def report_not_motion(parsed: FileParse, event: Event, name: str,
                          pend: _Pending | None,
                          why: motion.NotMotion) -> None:
        """Item 1's report of a transform not applied to the scene's
        picture, by the kind motion.NotMotion gives."""
        kind = why.kind
        result.transforms_not_applied[kind] = \
            result.transforms_not_applied.get(kind, 0) + 1
        what = ("colour" if pend is None or pend.generated is not None
                else "picture" if pend.kind == "image" else pend.kind)
        statement = event.text or (
            f"{'scene' if event.scene else 'show'} {event.name}")
        parsed.reports.append(Report(
            event.source, statement,
            f"transform not applied ({kind}): {why.why}; the {what} "
            f"{name!r} shows without it"))

    def attach_motion(pend: _Pending, spec: motion.Spec,
                      event: Event) -> None:
        pend.motion = spec
        pend.notes.append(f"motion from ATL at {event.source}: "
                          f"{motion.describe(spec.program)}")
        pend.notes.extend(spec.program.notes)
        count_motion(spec.program)

    def keep_motion(pend: _Pending, current: _Pending | None) -> None:
        """``pend`` shown in place of ``current``, a picture of its tag,
        under the tag's running transform (docs/plan.md Phase 65 item 7b):
        ``current``'s motion drawn at ``pend``'s own size, its clock going
        on (`motionContinues`) when the picture changes and ``current``'s
        motion was under way, shown by then."""
        if current is None or current.motion is None:
            return
        kept = current.motion
        pend.motion = motion.Spec.of(kept.program, kept.outer,
                                     picture_canvas(pend))
        pend.motion_from = current

    def picture_motion(parsed: FileParse, event: Event, name: str,
                       pend: _Pending, image: list[Any] | None,
                       replacing: bool = False,
                       current: _Pending | None = None) -> None:
        """Give the scene's picture ``pend`` the motion its `scene`/`show`
        and its image's block give it (docs/plan.md Phase 65 item 7), or
        report what the converter cannot read (item 1), the picture shown
        still. A `show` of the tag on screen (``replacing``, ``current``
        its picture) with no transform keeps the tag's motion, as Ren'Py
        keeps its transform running (item 7b)."""
        if not event.at and not event.atl and not image:
            if replacing:
                keep_motion(pend, current)
            return
        try:
            spec = item_spec(event, pend, image,
                             event_name="replace" if replacing else "show")
        except motion.NotMotion as why:
            report_not_motion(parsed, event, name, pend, why)
            return
        if spec is not None:
            # A transform given again starts from its first statement, as
            # Ren'Py's `show x at t` makes a new one, passed only the old
            # one's properties (docs/plan.md Phase 67 item 2f): no clock
            # goes on from the picture before.
            attach_motion(pend, spec, event)

    def sprite_placement(event: Event, existing: Sprite | None,
                         image: Any, size: tuple[float, float],
                         image_block: list[Any] | None = None
                         ) -> tuple[dict[str, Any], Any]:
        """A sprite's placement and motion (docs/plan.md Phase 65 item 7):
        the static placement when it has one, else the pose its motion
        rests at, which its layer's box shows, and the motion; raises
        sprites.Unplaced or motion.NotMotion."""
        unplaced: sprites.Unplaced | None = None
        if not image_block:
            try:
                state = placement(event, existing, image)
                # A tag shown again with no transform keeps its motion,
                # as Ren'Py keeps its transform.
                kept = existing.motion if existing is not None \
                    and not event.at and not event.atl \
                    and not (image is not None
                             and (image.props or image.at)) else None
                return state, kept
            except sprites.Unplaced as why:
                if not event.at and not event.atl:
                    raise
                if kind_of(str(why)) != "timed ATL":
                    unplaced = why
        try:
            return sprite_motion(event, existing, image, size, image_block)
        except motion.NotMotion:
            # A static transform the converter cannot read: its own
            # report, unless motion reads it.
            if unplaced is not None:
                raise unplaced from None
            raise

    def sprite_motion(event: Event, existing: Sprite | None, image: Any,
                      size: tuple[float, float],
                      image_block: list[Any] | None
                      ) -> tuple[dict[str, Any], Any]:
        """sprite_placement's motion: the pose it rests at and the
        motion.Spec; raises motion.NotMotion."""
        start = dict(existing.state) if existing is not None \
            else dict(sprites.DEFAULT_STATE)
        elements = []
        if image is not None and (image.props or image.at):
            elements.append(motion.Element(
                props=sprites.image_transform(image, transforms)))
        elements += chain_of(event, image_block)
        program, outer = motion.compile_chain(
            elements, start, transforms, game_warpers,
            event.source.rsplit(":", 1)[0],
            "replace" if existing is not None else "show")
        return rest_and_spec(program, outer,
                             result.screen_size or NOMINAL_SCREEN, size)

    def rest_and_spec(program: Any, outer: Any, area: tuple[float, float],
                      size: tuple[float, float]
                      ) -> tuple[dict[str, Any], Any]:
        """A picture of ``size`` in a box of ``area`` moved by ``program``:
        the pose it rests at and the motion.Spec (None when nothing
        moves); raises motion.NotMotion."""
        rest = None
        for pose in (program.rest, program.start):
            state = {k: pose[k] for k in sprites.DEFAULT_STATE}
            state["xzoom"], state["yzoom"] = (abs(state["xzoom"]),
                                              abs(state["yzoom"]))
            if state["zoom"] * state["xzoom"] * state["yzoom"] > 0:
                rest = state
                break
        if rest is None:
            raise motion.NotMotion(motion.UNREAD,
                                   "the picture shows at a zoom of 0")
        got = motion.derive(program, outer, motion.layer_geometry(
            rest, area, size, (0, 0, *size)))
        return rest, (motion.Spec.of(program, outer) if got else None)

    def sprite_motion_note(spec: Any) -> str:
        """A sprite's note's words on its motion, counted once."""
        if spec is None:
            return ""
        count_motion(spec.program)
        return (", resting there; motion from ATL: "
                + motion.describe(spec.program)
                + "".join(f"; {n}" for n in spec.program.notes))

    def placement(event: Event, existing: Sprite | None,
                  image: Any = None) -> dict[str, Any]:
        """A sprite's placement: the tag's earlier one (a new tag: the
        default transform's) with the layered ``image``'s own transform,
        the `at` list and the ATL block over it, as Ren'Py's new
        transforms take the old one's state; raises sprites.Unplaced."""
        start = dict(existing.state) if existing is not None \
            else dict(sprites.DEFAULT_STATE)
        props: dict[str, Any] = {}
        if image is not None and (image.props or image.at):
            props = sprites.image_transform(image, transforms)
        timed = sprites.timed_statement(event.at, event.atl, transforms)
        if timed is not None:
            raise sprites.Unplaced(timed)
        if event.at:
            props = sprites.nest(props, sprites.at_list(list(event.at),
                                                        transforms))
        if event.atl:
            props = sprites.nest(props, sprites.atl_properties(
                event.atl, None, transforms))
        if not event.at and not event.atl and existing is not None:
            # The tag keeps its transform.
            return start
        return {**start, **props}

    def zorder_of(event: Event, existing: Sprite | None) -> int:
        """A `show`'s `zorder`, else the tag's own (0 for a new tag);
        raises sprites.Unplaced for one that is not an int."""
        if event.zorder is None:
            return existing.zorder if existing is not None else 0
        got = sprites.literal(event.zorder)
        if isinstance(got, bool) or not isinstance(got, int):
            raise sprites.Unplaced(f"`zorder {event.zorder}` is not a "
                                   "literal int")
        return got

    def stacked(layers: tuple[Sprite, ...], sprite: Sprite,
                existing: Sprite | None, event: Event, base_tag: str | None
                ) -> tuple[Sprite, ...] | None:
        """The sprites over the scene with ``sprite`` placed among them as
        Ren'Py's scene list places a tag: in its old place when it shows
        again with no `zorder` or `behind`, else under the first tag it
        is `behind`, else over every sprite of its `zorder` or lower.
        None when it goes under the scene's picture (`behind` its tag,
        or a negative `zorder`), which hides it."""
        rest = [s for s in layers if s is not existing]
        if existing is not None and event.zorder is None \
                and not event.behind:
            return tuple(sprite if s is existing else s for s in layers)
        if event.behind:
            for k, other in enumerate(rest):
                if other.tag in event.behind:
                    return tuple(rest[:k] + [sprite] + rest[k:])
            if base_tag is not None and base_tag in event.behind:
                return None
        if sprite.zorder < 0:
            return None
        at = len(rest)
        while at > 0 and rest[at - 1].zorder > sprite.zorder:
            at -= 1
        return tuple(rest[:at] + [sprite] + rest[at:])

    def layered_copy(base: _Pending, layers: tuple[Sprite, ...],
                     source: str, note: str) -> _Pending:
        """The picture of ``base`` with ``layers`` drawn over it, as the
        item ``source`` shows."""
        new = _Pending(base.kind, base.name, base.asset_rel,
                       base.asset_abs, source, base.source_ref)
        new.generated = base.generated
        new.held_video = base.held_video
        # An animation's frames and timing, a video's (docs/plan.md Phase
        # 65 item 3).
        new.frames, new.timing = base.frames, base.timing
        new.translucent = base.translucent
        new.frame_colours = base.frame_colours
        new.tag = base.tag
        new.layers = layers
        new.motion = base.motion
        new.motion_from = base.motion_from
        new.stage = base.stage
        new.under = base.under
        new.under_routes = base.under_routes
        new.cover_zorder = base.cover_zorder
        # A video or an animation a line has shown plays on under the
        # sprite change; so does one replacing such a split before any
        # line took it (docs/plan.md Phase 65 item 3b).
        if base.kind in ("video", "animation") and (
                base.emitted is not None or base.continues):
            new.continues = ("split from it for a sprite change after its "
                             "lines")
        new.notes = [n for n in base.notes
                     if not n.startswith(("repeats ", "sprite ",
                                          "sprites "))]
        new.notes.append(note)
        return new

    def keep_layers(parsed: FileParse, event: Event, chosen: str,
                    pend: _Pending, current: _Pending | None) -> None:
        """Give a video or an animation ``pend`` shown as the scene's
        picture its tag and, shown with `show` in the scene's own tag's
        place, the sprites over the picture it replaces, as Ren'Py keeps
        them (docs/plan.md Phase 65 item 3); a `scene` clears them, and
        another tag's picture covers them. At a join whose routes left
        different pictures, the sprites every route keeps
        (scene_tag_layers; docs/plan.md Phase 66 item 2c)."""
        if event.bare:
            return
        pend.tag = event.tag or (chosen.split() or [None])[0]
        if not event.scene and current is not None \
                and current.tag is not None and pend.tag == current.tag \
                and layer_of(current, pend.tag) is None:
            pend.layers = current.layers
        elif not event.scene and current is None \
                and scene_tag_at_join(pend.tag):
            pend.layers = scene_tag_layers(parsed, event, pend.tag, pend,
                                           lambda _route: True)

    def sprite_base(current: _Pending) -> _Pending:
        """The picture a sprite change over ``current`` is drawn on:
        ``current`` itself (a video or an animation not yet shown plays
        with the sprite from its start, a shown looping one again with
        it), or for a video or an animation that holds its last frame,
        once a line has shown it, that frame's still, as Ren'Py shows it
        by then and as a route's start repeats it (item 9n6)."""
        if current.kind == "image" or current.emitted is None:
            return current
        still = current.held_still()
        if still is None:
            return current
        still.notes = list(current.notes) + [
            f"the held last frame of the {current.kind} {current.name!r}, "
            "which the sprite change after its lines is drawn over"]
        return still

    def black_base(source: str) -> _Pending:
        """Ren'Py's empty scene, black, which a sprite shown before any
        picture stands on."""
        black = _Pending("image", BLACK, None, None, source)
        black.generated = BLACK
        black.notes.append("no picture before this sprite: it stands on "
                           "black, as on Ren'Py's empty scene")
        return black

    def merged_layers(lower: tuple[Sprite, ...], upper: tuple[Sprite, ...]
                      ) -> tuple[Sprite, ...]:
        """The sprites of a picture that goes, ``upper``, with those of the
        screen it covered, ``lower``, as Ren'Py's master layer holds them
        once it goes (docs/plan.md Phase 66 item 4b): a tag in both in the
        lower one's place, as Ren'Py keeps one image of a tag where it
        stands, the rest after, all in `zorder` order (a stable sort, as
        each list is already)."""
        ups = {s.tag: s for s in upper}
        kept = [ups.pop(s.tag, s) for s in lower]
        kept += [s for s in upper if s.tag in ups]
        return tuple(sorted(kept, key=lambda s: s.zorder))

    def shown_on(below: _Pending | None, layers: tuple[Sprite, ...],
                 gone: _Pending, source: str, note: str) -> _Pending:
        """The screen once the picture ``gone`` is hidden at ``source``,
        its sprites ``layers`` standing on what it covered (``below``): that
        screen with them over its own (merged_layers), or with nothing
        under it, black with them over it, as Ren'Py's scene shows once
        the picture goes (docs/plan.md Phase 65 item 4). A colour shown
        again is a colour no line, pause, menu or transition shows yet,
        no item if replaced before one does (item 9n3)."""
        if below is None:
            black = _Pending("image", BLACK, None, None, source)
            black.generated = BLACK
            black.layers = layers
            black.stage = gone.stage or gone
            black.unseen = True
            black.notes.append(note + (
                ": the sprites over it stand on black" if layers
                else ": black") + ", as Ren'Py's scene shows once the "
                "picture goes")
            return black
        again = layered_copy(sprite_base(below),
                             merged_layers(below.layers, layers), source,
                             note + f": the picture it covered, "
                             f"{below.name!r}{REVEALED_NOTE}")
        # One such note, this hide's: a flip-book's frames each show the
        # picture again.
        again.notes[:-1] = [n for n in again.notes[:-1]
                            if not n.endswith(REVEALED_NOTE)]
        again.unseen = again.generated is not None
        return again

    def without_tags(top: _Pending | None, tags: set[str],
                     source: str) -> _Pending | None:
        """The screen ``top`` with every image of ``tags`` gone however
        deep under a covering picture it lies (``_Pending.under``), as a
        `hide` takes an image off Ren'Py's master layer wherever it
        stands (docs/plan.md Phase 66 item 4b): ``top`` itself when none
        of them shows there; a picture of one of them leaves its sprites
        on what it covered (shown_on). Each screen changed is a copy, as
        the ones there may be any item's or route's."""
        chain: list[_Pending] = []
        while top is not None:
            chain.append(top)
            top = top.under
        if not any(level.tag in tags or any(s.tag in tags
                                            for s in level.layers)
                   for level in chain):
            return chain[0] if chain else None
        below: _Pending | None = None
        changed = False
        for level in reversed(chain):
            layers = tuple(s for s in level.layers if s.tag not in tags)
            if level.tag in tags:
                below = shown_on(below, layers, level, source, (
                    f"the picture {level.name!r} under the screen hidden "
                    f"at {source}"))
                changed = True
            elif changed or layers != level.layers:
                again = shallow_copy(level)
                again.notes = list(level.notes)
                again.layers, again.under = layers, below
                below, changed = again, True
            else:
                below = level
        return below

    def cover_changed(current: _Pending, under: _Pending | None) -> None:
        """``current``, the picture on screen, drawn over ``under`` now,
        as an image under it changed (docs/plan.md Phase 66 item 4b): the
        screen the reader sees is the same, so no item. A copy takes its
        place, never ``current`` changed: one emitted or consumed stays
        on screen as its item, the copy only telling what is under it."""
        nonlocal pending, on_screen
        again = shallow_copy(current)
        again.notes = list(current.notes)
        again.under = under
        if current is not pending or current.consumed \
                or current.emitted is not None:
            again.consumed = True
        if current is on_screen:
            # The item on screen, with what is under it now: a menu next
            # keeps it as the screen each route starts from, and a route's
            # start tells it from another route's picture by its origin
            # (docs/plan.md Phase 67 item 8).
            again.origin = current.origin or current
            on_screen = again
        pending = again

    def put_under(event: Event, pend: _Pending,
                  current: _Pending | None) -> None:
        """What ``pend``, the scene's picture a `show` makes of it over
        ``current``, is drawn over (``_Pending.under``; docs/plan.md Phase
        66 item 4b): what ``current`` is drawn over when ``pend`` replaces
        it in its place (the same tag), else ``current`` itself. An image
        of ``pend``'s tag left under it goes with it at its `hide`
        (hidden_picture), as Ren'Py's layer holds one image of a tag. A
        `scene` clears the layer, nothing under."""
        if not event.scene and current is None and not picture_known() \
                and all(c.tag != pend.tag for c in unknown_at[2]) \
                and hidden_ahead(pend.tag):
            # Over the picture each reader's route left at a join of
            # different pictures (docs/plan.md Phase 67 item 8).
            pend.under_routes = list(unknown_at[2])
            pend.notes.append(
                "over the picture each reader's route left (the routes "
                "meeting here left different pictures): its items do not "
                "carry on (carries false), so the line after its `hide` "
                "shows each reader's own")
        if event.scene or current is None or current.kind == "text":
            return
        if pend.tag is not None and pend.tag == current.tag:
            pend.under = current.under
            pend.under_routes = current.under_routes
            pend.cover_zorder = current.cover_zorder
            return
        pend.under = current
        # The sprites whose `zorder` is above its own stay over it, as
        # Ren'Py's layer keeps them after it in `zorder` order (docs/
        # plan.md Phase 67 item 8): a copy of each over it, which its
        # `hide` takes back to its place (merged_layers).
        try:
            zorder = zorder_of(event, None)
        except sprites.Unplaced:
            zorder = 0
        pend.cover_zorder = zorder
        over = tuple(s for s in current.layers if s.zorder > zorder)
        if over:
            pend.layers = tuple(sorted(over + pend.layers,
                                       key=lambda s: s.zorder))

    def over_routes_again(source: str) -> _Pending | None:
        """For a line at ``source`` over a covering picture shown over each
        reader's route's picture (``under_routes``) once an item has shown
        it: that picture again, its own item, as a `text` item would show
        the picture under it, passing over one that does not carry on
        (docs/plan.md Phase 67 item 8). A video or an animation plays on.
        Else None."""
        shown = picture_now()
        if shown is None or shown.under_routes is None \
                or shown.kind == "text" or not picture_known():
            return None
        return shown.repeat(source, (
            f"repeats the picture on screen for the line at {source}: it "
            "does not carry on (carries false), so a `text` item here "
            "would show the picture under it"), plays_on=True)

    def hide_to_routes(parsed: FileParse, event: Event, cover: _Pending,
                       was_fresh: bool) -> None:
        """A `hide` of ``cover``'s tag, a covering picture over each
        reader's route's picture (``under_routes``; docs/plan.md Phase 67
        item 8): the picture each route left shows again, with the
        sprites over the cover over it, as one `text` item over the
        picture each reader's path resolves to (join_over), the cover's
        items passed over as they do not carry on."""
        routes = list(cover.under_routes or ())
        note = (f"the picture {cover.name!r} of tag {cover.tag!r} hidden at "
                f"{event.source}: the picture each reader's route left "
                "under it shows again")
        results = [layered_copy(sprite_base(r),
                                merged_layers(r.layers, cover.layers),
                                event.source, note) for r in routes]
        result.transitions.revealed += 1
        join_over(parsed, event, routes, results, was_fresh, None)

    def hidden_picture(current: _Pending, tag: str,
                       source: str) -> _Pending | None:
        """What a `hide` of ``tag`` at ``source`` leaves of ``current``:
        without the sprite of the tag (docs/plan.md Phase 64 item 9); for
        the tag that drew the scene's picture, the screen it covered,
        when a `show` drew it over one (``under``), with its sprites over
        that (docs/plan.md Phase 66 item 4b), else black with the sprites
        over it, as Ren'Py's scene shows once the picture goes (Phase 65
        item 4), a black no line, pause, menu or transition shows being
        no item; None when it changes nothing."""
        layer = layer_of(current, tag)
        if layer is not None:
            hidden = layered_copy(
                sprite_base(current),
                tuple(s for s in current.layers if s is not layer), source,
                f"sprite {layer.tag!r} hidden at {source}")
            # A sprite over a covering picture by its `zorder` stands in
            # its place under it too (put_under): it goes from both.
            hidden.under = without_tags(current.under, {tag}, source)
            return hidden
        if current.tag != tag:
            return None
        if current.under is not None:
            return shown_on(without_tags(current.under, {tag}, source),
                            current.layers, current, source,
                            f"the picture {current.name!r} of tag {tag!r} "
                            f"hidden at {source}")
        if current.kind == "image" and current.generated == BLACK:
            return None
        return shown_on(None, current.layers, current, source,
                        f"the scene's picture {current.name!r} hidden at "
                        f"{source}")

    def place_pending(new: _Pending, was_fresh: bool,
                      clause: Resolved | None) -> None:
        """Make ``new`` the pending picture. A change since the last
        interaction that no line showed yet replaces the pending picture
        with no item of its own (Ren'Py draws both changes at once),
        keeping its transition; else the pending picture is emitted as
        any replaced picture is, one the `with None` of ``new``'s
        statement's clause found as its transition's first frame
        (``with_none``, docs/plan.md Phase 67 item 2) included. ``new``
        is a sprite change over the picture the reader saw at the last
        interaction (``over_seen``) unless it replaces a picture no
        interaction showed."""
        nonlocal pending, stale
        if same_start(new, clause):
            pass
        elif pending is not None and not pending.consumed and was_fresh \
                and pending.with_none is None:
            new.transition = pending.transition
            new.through = pending.through
            new.over_seen = pending.over_seen
        else:
            flush_bare(new)
            new.over_seen = True
        stale = None
        pending = new
        give_clause(clause)

    def flush_covered(new: _Pending, was_fresh: bool,
                      clause: Resolved | None = None) -> None:
        """flush_bare for ``new``, a picture of its own (a `scene`, or a
        `show` of the scene's picture) replacing the pending one: a sprite
        change since the last interaction over the picture the reader
        saw then (``over_seen``) is no item, as Ren'Py draws it with the
        new picture at once, never showing it (docs/plan.md Phase 65 item
        13b); ``new`` keeps its transition, as place_pending does. So is
        any other picture changed since the last wait (docs/plan.md Phase
        67 item 2): Ren'Py shows only the screen at a wait, and ``new``
        covers it before one. One the `with None` of ``new``'s clause
        found (``with_none``) is the first frame of its transition, an
        item moving on at once (flush_bare), unless ``new`` shows that
        same screen again (same_start)."""
        nonlocal pending
        if same_start(new, clause, shown=True):
            pending = None
            return
        replays_seen(new, clause)
        if was_fresh and pending is not None and not pending.consumed \
                and pending.with_none is None and (
                    pending.over_seen or covered_unwaited(pending)):
            if not pending.over_seen:
                result.transitions.covered_unwaited += 1
                new.notes.append(
                    f"covers the picture of {pending.source} before "
                    "anything waits: Ren'Py never shows that one, so it is "
                    "no item")
            if new.transition is None:
                new.transition = pending.transition
            if new.through is None:
                new.through = pending.through
            pending = None
            return
        flush_bare(new)

    def same_start(new: _Pending, clause: Resolved | None,
                   shown: bool = False) -> bool:
        """Whether ``new``, the picture a statement with the `with` clause
        ``clause`` shows, is the screen that clause's `with None` took as
        its first frame (the pending picture's ``with_none``): Ren'Py's
        transition then runs from that screen to itself and draws nothing
        (docs/plan.md Phase 67 item 2d). ``new`` takes the pending
        picture's place as its one item, no first frame before it, and
        give_clause makes the clause's seconds a wait. A fade, or a chain
        with one, still dips the screen to its colour and back (dips), so
        its first frame stays an item; so does a clause run at the next
        interaction (a layer dict's), which this one is not.

        ``shown``: the statement shows the picture itself (flush_covered),
        not a sprite over it. Ren'Py's `show` of an ATL image starts a new
        copy from its first frame, while the copy the `with None` took
        runs on from when an interaction first drew it (docs/plan.md Phase
        67 item 2e): the scene drawn under a `renpy.movie_cutscene`
        (``after_cutscene``) has run through the movie, so the dissolve
        runs from that frame to the first and the animation is its first
        frame and then an item that starts it again. A Movie image plays
        its file again too, but both sides draw its one channel, so it
        stays one item; so does an animation nothing drew before."""
        if clause is None or clause.transition is None or clause.deferred \
                or dips(clause.transition) or pending is None \
                or pending.consumed or pending.with_none is None \
                or screen_key(new) != screen_key(pending):
            return False
        if shown and new.kind == "animation" and pending.after_cutscene:
            new.notes.append(
                f"shows again the animation the `with None` before the "
                f"`with` clause at {pending.with_none} took "
                f"({pending.source}), drawn under the renpy.movie_cutscene "
                "since: Ren'Py's `show` starts it again from its first "
                "frame, so the transition runs from the one to the other")
            return False
        new.transition = pending.transition
        new.through = pending.through
        new.over_seen = pending.over_seen
        new.same_start = pending.with_none
        new.notes.append(
            f"shows again the picture the `with None` before the `with` "
            f"clause at {pending.with_none} took as its transition's start "
            f"({pending.source}): that transition runs from the screen to "
            "itself and draws nothing, so the picture is one item")
        return True

    def replays_seen(new: _Pending, clause: Resolved | None) -> None:
        """``new``, a video shown again with the `with` clause ``clause``
        over the same screen the reader saw at the last wait (the pending
        picture a line took): Ren'Py's `show` of a Movie image draws it
        anew at time 0, which plays its file again on its one channel
        (`Movie.render` and `config.replay_movie_sprites`), and both sides
        of the transition draw that channel, so the screen cuts to the
        video starting again (docs/plan.md Phase 67 item 2f). ``new``
        keeps no transition (same_start), and give_clause makes the
        clause's seconds a wait. A fade, or a chain with one, still dips
        to its colour and back (dips); a clause run at the next
        interaction (a layer dict's) is not this one. An animation shown
        again so keeps its transition: the copy the `with None` took runs
        on, the new one starts from its first frame. A Movie image with a
        `channel` and no file of its own (``continues`` set) has nothing
        to replay: its channel plays on, which both sides draw, so it
        cuts to the video playing on (docs/plan.md Phase 67 item 2g)."""
        if new.kind != "video" or clause is None \
                or clause.transition is None or clause.deferred \
                or dips(clause.transition) or pending is None \
                or not pending.consumed or pending.kind == "text" \
                or screen_key(new) != screen_key(pending):
            return
        new.same_start = clause_at[1]
        if new.continues:
            new.notes.append(
                f"shows again the video the reader saw at the last wait "
                f"({pending.source}) with the `with` clause at "
                f"{clause_at[1]}: a Movie image with no file of its own "
                "shows what its channel plays on, which both sides of the "
                "transition draw, so it cuts to the video playing on")
            return
        new.notes.append(
            f"shows again the video the reader saw at the last wait "
            f"({pending.source}) with the `with` clause at {clause_at[1]}: "
            "Ren'Py plays its file again on its one channel, which both "
            "sides of the transition draw, so it cuts to the video "
            "starting again")

    def covered_unwaited(pend: _Pending, colour: bool = False) -> bool:
        """Whether ``pend``, a change since the last wait no line took, is
        a picture flush_covered drops when a picture of its own covers it
        before anything waits (docs/plan.md Phase 67 item 2): not one a
        `with` showed (shown_by_with times it), a timed pause held, a
        bare item flush_bare drops anyway, a route's end a join's `show`
        covers (item 2b) or sprites over each route's picture at a join
        (kind text), which stay as before. With ``colour``, a solid
        colour no wait showed yet (``unseen``, item 9n3) counts too: a
        `renpy.movie_cutscene` covers it as any picture, and it is still
        the scene Ren'Py shows again after the movie (docs/plan.md Phase
        67 item 11c)."""
        drops = pend.drops_bare and not (
            colour and pend.unseen and pend.with_none is None
            and pend.origin is None and not pend.quiet
            and not pend.superseded)
        return (pend.kind != "text" and pend.by_with is None
                and pend.paused is None and not drops
                and not pend.covered_end)

    def at_with_none(source: str, was_fresh: bool, draws: bool) -> bool:
        """The `with None` Ren'Py runs before a statement with a `with`
        clause at ``source`` (renpy/parser.py parses `show b with t` as
        `with None`, `show b`, `with t`): it takes the screen as it is
        then as the transition's start (``with_none`` in
        renpy/display/core.py), so a picture changed since the last wait
        (``was_fresh``), different from the screen the reader saw there,
        is the transition's first frame when the clause draws one
        (``draws``: an item transition). Marked, it is an item moving on
        at once when the statement replaces it (flush_bare, media_record)
        rather than a stop, or no item (docs/plan.md Phase 67 item 2). A
        picture a `with None` statement showed for no time
        (``by_with``) is such a change too: that `with None` takes the
        same screen.

        True when the `with None` shows such a change nowhere: a clause
        that draws no old screen (a `Pause`, which shows the new screen
        only, a punch, a move, a cut, a layer dict with no transition for
        master), or a screen the same as the one at the last wait (a
        picture shown again unchanged), so a `hide` after it builds on
        the change as on any not yet shown, no item (docs/plan.md Phase
        67 item 2b)."""
        if pending is None or pending.consumed \
                or pending.kind == "text" or pending.quiet \
                or pending.superseded or pending.covered_end \
                or (pending.origin is not None
                    and not pending.after_cutscene):
            return False
        if not draws:
            return True
        unshown = pending.by_with is not None and pending.through is None \
            and shown_seconds(pending) <= 0
        if not (was_fresh or unshown) or (pending.by_with is not None
                                          and not unshown):
            return False
        # The screen at the last wait: the black a dissolve or fade to
        # black left, when it goes on into this one's transition
        # (``through``), else the last item's.
        seen = pending.through[2] if pending.through is not None \
            else on_screen
        if pending.after_cutscene:
            # The scene Ren'Py shows again once the movie ends, a repeat
            # of the picture before it included: the reader last saw the
            # movie, so this screen is the transition's start
            # (docs/plan.md Phase 67 item 2d).
            seen = None
        if seen is not None and (
                screen_key(pending) == screen_key(seen)
                or (is_black(pending) and is_black(seen))):
            return was_fresh and pending.by_with is None \
                and pending.through is None
        pending.with_none = source
        pending.by_with = None
        # A solid colour shown at it is seen (item 9n3).
        pending.unseen = False
        return False

    def give_clause(clause: Resolved | None) -> None:
        """A `scene`/`show` clause's transition on the picture its
        statement made pending, or its move transition's motion
        (docs/plan.md Phase 65 item 12)."""
        if clause is None or pending is None:
            return
        if pending.same_start is None:
            pending.transition = clause.transition
        if clause.transition is not None or clause.cut == "None":
            # Shown at its `with` (docs/plan.md Phase 66 item 2), the
            # clause's punch or chain's lead-in counted (item 5c).
            pending.by_with = clause_at[1]
            pending.with_extra = 0.0 if clause.deferred \
                else clause.waits_beyond
            if pending.same_start is not None:
                # Drawn from the screen to itself (same_start), the
                # transition is only a wait (docs/plan.md Phase 67 item
                # 2d).
                pending.with_extra = round(
                    pending.with_extra
                    + transition_seconds(clause.transition), 6)
        if clause.move is not None:
            apply_move(clause, shown_before, pending, True, *clause_at)

    def sprite_parts(parsed: FileParse, event: Event, refs: list[tuple[
            str, float, float]], what: str) -> list[SpritePart] | None:
        """The pictures of a layered image's chosen layers (``refs``:
        displayable, x, y), each read as a displayable, an animated one
        an animated layer (docs/plan.md Phase 65 item 8); None (reported)
        when one resolves nowhere or is no picture the probe reads."""
        parts = []
        for ref, x, y in refs:
            got = displayable(ref, 0)
            pend = (target_pending(parsed, event.source, ref, got)
                    if got.kind in ("picture", "atl") else None)
            if pend is not None and pend.kind == "animation" \
                    and not pend.unresolved:
                part, kind, why = frames_part(pend)
                if part is None:
                    sprite_left_out(parsed, event, kind, (
                        f"{what}: layer {ref!r} is an animation: {why}"))
                    return None
                parts.append(replace(part, x=x, y=y))
                continue
            if pend is None or pend.unresolved or pend.kind != "image" \
                    or pend.generated is not None:
                sprite_left_out(parsed, event, "layered image", (
                    f"{what}: layer {ref!r} resolves to no picture"))
                return None
            info = probe(pend.asset_abs, pend.source_ref)
            if info is None:
                sprite_left_out(parsed, event, "unreadable", (
                    f"{what}: layer {ref!r} ({pend.asset_rel}) is no "
                    "picture the converter reads"))
                return None
            # An animated GIF, WebP or PNG ships as it is, which the
            # browser plays (docs/plan.md Phase 65 item 8).
            parts.append(SpritePart(pend.asset_rel, pend.asset_abs,
                                    pend.source_ref, x, y, info.width,
                                    info.height))
        return parts

    def layer_timing(timing: dict[str, Any]) -> str:
        """An animated layer's pace fields (docs/content-format.md,
        "Layered pictures") from a frame list's animation fields, as
        JSON: `fps` or `frameSeconds`, `frameDissolveSeconds`,
        `frameSounds` (docs/plan.md Phase 65 item 9), and `loopCount`
        when it plays a count of times and holds its last frame (with a
        bare `repeat`, none: it loops as long as it shows)."""
        out = {k: timing[k] for k in ("fps", "frameSeconds",
                                      "frameDissolveSeconds", "frameSounds")
               if k in timing}
        if timing.get("holdLastFrame"):
            out["loopCount"] = int(timing.get("loopCount", 1))
        return json.dumps(out, sort_keys=True)

    def frames_part(pend: _Pending) -> tuple[SpritePart | None, str, str]:
        """An animation's frames as one animated layer's picture
        (docs/plan.md Phase 65 item 8): every frame a picture of one
        size, shipped whole in one box; else None, the kind it is left
        out by and why."""
        if not pend.frames or any(f[3] is not None for f in pend.frames):
            return None, "placement", ("its frames are not all pictures, "
                                       "which a sprite's layer cannot "
                                       "place")
        sizes = set()
        for rel, path, ref, _gen in pend.frames:
            info = probe(path, ref)
            if info is None:
                return None, "unreadable", (f"its frame {rel!r} is no "
                                            "picture the converter reads")
            sizes.add((info.width, info.height))
        if len(sizes) != 1:
            return None, "placement", ("its frames are not all one size, "
                                       "which one layer's box cannot show")
        (width, height), = sizes
        rel, path, ref, _gen = pend.frames[0]
        return SpritePart(rel, path, ref, 0, 0, width, height,
                          frames=tuple((f[0], f[1], None)
                                       for f in pend.frames),
                          frame_refs=tuple(f[2] for f in pend.frames),
                          timing=layer_timing(pend.timing)), "", ""

    def frames_note(pend: _Pending) -> str:
        """A sprite note's words on an animation drawn as an animated
        layer: its frames."""
        return f", an animated layer of {len(pend.frames)} frames"

    def put_sprite(parsed: FileParse, event: Event, current: _Pending | None,
                   sprite: Sprite, existing: Sprite | None,
                   was_fresh: bool, clause: Resolved | None,
                   note: str, extra: list[str] | None = None) -> None:
        """Draw ``sprite`` over the picture on screen (black when there is
        none: a video or an animation included, docs/plan.md Phase 65
        item 3), in place of ``existing``. ``extra``: the picture's own
        notes, for the item's ledger entry."""
        nonlocal fresh
        base = sprite_base(current) if current is not None \
            else black_base(event.source)
        layers = stacked(base.layers, sprite, existing, event, base.tag)
        if layers is None:
            sprite_left_out(parsed, event, "hidden", (
                f"sprite {sprite.name!r} is under the scene's picture "
                "(`behind` its tag or a negative `zorder`)"))
            fresh = was_fresh
            return
        if current is not None and layers == current.layers:
            # Nothing on screen changes.
            fresh = was_fresh
            return
        result.sprites_placed += 1
        new = layered_copy(base, layers, event.source, note)
        new.notes.extend(extra or [])
        place_pending(new, was_fresh, clause)

    def joined_pictures(tag: str) -> list[_Pending]:
        """At a join whose routes left different pictures (item 9r), the
        pictures a sprite of ``tag`` is drawn over, one per route
        (docs/plan.md Phase 65 item 4b); none when the picture is known,
        or when ``tag`` drew one of those pictures, whose change the
        sprites over each route's picture cannot show."""
        if picture_known():
            return []
        joined = pictures_now()
        if any(layer_of(c, tag) is None and c.tag == tag for c in joined):
            return []
        return joined

    def put_joined(parsed: FileParse, event: Event,
                   made: list[tuple[_Pending, Sprite, Sprite | None]],
                   was_fresh: bool, clause: Resolved | None,
                   note: str, extra: list[str] | None = None) -> None:
        """put_sprite at a join whose routes left different pictures:
        ``made`` gives each route's picture the sprite and the one of its
        tag it replaces (docs/plan.md Phase 65 item 4b)."""
        nonlocal fresh
        results = []
        for current, sprite, existing in made:
            base = sprite_base(current)
            layers = stacked(base.layers, sprite, existing, event, base.tag)
            if layers is None:
                sprite_left_out(parsed, event, "hidden", (
                    f"sprite {sprite.name!r} is under the scene's picture "
                    "(`behind` its tag or a negative `zorder`)"))
                fresh = was_fresh
                return
            new = layered_copy(base, layers, event.source, note)
            new.notes.extend(extra or [])
            results.append(new)
        if all(r.layers == c.layers for r, (c, _s, _e) in zip(results, made)):
            # Nothing on screen changes.
            fresh = was_fresh
            return
        result.sprites_placed += 1
        join_over(parsed, event, [c for c, _s, _e in made], results,
                  was_fresh, clause)

    def join_over(parsed: FileParse, event: Event,
                  candidates: list[_Pending], results: list[_Pending],
                  was_fresh: bool, clause: Resolved | None) -> None:
        """A sprite change at a join whose routes left different pictures
        (item 9r), ``results`` each route's picture in ``candidates`` with
        it, as Ren'Py draws it (docs/plan.md Phase 65 item 4b). Where they
        all show the same, that picture is known again and becomes the
        pending picture. Else the change is a text item with `layers`
        (join_layers), drawn over the picture each reader's route left.
        The picture on screen stays unknown, each route's being its
        result."""
        nonlocal unknown_at
        if len({stack_key(r) for r in results}) == 1:
            place_pending(results[0], was_fresh, clause)
            return
        got = join_layers(event.source, candidates, results)
        assert got is not None
        over, report = got
        if report is not None:
            parsed.reports.append(Report(
                event.source, event.text or event.name or "", report))
        place_pending(over, was_fresh, clause)
        unknown_at = (over, on_screen, joined_bases(candidates, results))

    def join_layers(source: str, candidates: list[_Pending],
                    results: list[_Pending], over_own: bool = True
                    ) -> tuple[_Pending, str | None] | None:
        """The text item with `layers` (docs/content-format.md, "Sprites
        over the reader's picture") that draws ``results``, each route's
        picture in ``candidates`` changed, over the picture each reader's
        route left, which the player resolves on the reader's path
        (docs/plan.md Phase 65 item 4b), and the report when it cannot
        show every route exactly, else None: in place of that picture's
        own sprites when every route shows the same sprites, else over
        them (`keepLayers`) when every route shows its own sprites with
        the same ones over them, else, reported, in place of them as the
        last route shows them when every route shows the same tags in the
        same order, else over them with the sprites the last route shows
        that its own picture lacks, reported; that last only with
        ``over_own``, else None (a say statement's image attributes, item
        4c, which would draw a sprite twice or where its tag is not)."""
        bases = [c.base_of or c for c in candidates]
        owns = [b.layers for b in bases]
        drawn = [r.layers for r in results]
        over = _Pending("text", None, None, None, source)
        tops = {d[len(o):] for d, o in zip(drawn, owns)
                if d[:len(o)] == o}
        report = None
        if len(set(drawn)) == 1:
            over.layers = drawn[0]
            how = ("in place of the sprites of the picture each route "
                   "left, every route showing the same sprites")
        elif len(tops) == 1 and all(d[:len(o)] == o
                                    for d, o in zip(drawn, owns)):
            over.layers, over.keep = tops.pop(), True
            how = ("over the sprites of the picture each route left, "
                   "every route keeping its own")
        elif len({tuple(sprite.tag for sprite in d) for d in drawn}) == 1:
            # The same tags in the same order on every route, shown
            # differently (a layered image's attributes kept by route).
            over.layers = drawn[-1]
            how = ("in place of the sprites of the picture each route "
                   "left, as the last route shows them: the routes show "
                   "the same sprites differently, which one item cannot "
                   "show")
            report = ("sprites at a join of different pictures not shown "
                      "exactly: the routes show the same sprites "
                      "differently; every route is drawn with the last "
                      "route's")
        elif over_own:
            over.layers = tuple(sprite for sprite in drawn[-1]
                                if sprite not in owns[-1])
            over.keep = True
            how = ("over the sprites of the picture each route left, "
                   "with the sprites the last route shows that its picture "
                   "lacks: the routes' sprites differ in a way one item "
                   "cannot show")
            report = ("sprites at a join of different pictures not shown "
                      "exactly: drawn over each route's own sprites, which "
                      "the change replaces or hides on some routes")
        else:
            return None
        over.notes.append(
            f"sprites at {source} over the picture each reader's "
            f"route left (the routes meeting here left different "
            f"pictures): {how}")
        return over, report

    def joined_bases(candidates: list[_Pending],
                     results: list[_Pending]) -> list[_Pending]:
        """The pictures on screen after a change at a join of different
        pictures (join_layers), one per route as Ren'Py shows it: each
        result changed from its route's picture standing on the emitted
        picture the reader's path resolves to (``base_of``; docs/plan.md
        Phase 65 item 4b), once each."""
        kept: dict[Any, _Pending] = {}
        for current, new in zip(candidates, results):
            if new is not current:
                # A route's picture unchanged stays as it was.
                new.base_of = current.base_of or current
            kept.setdefault(picture_key(new), new)
        return list(kept.values())

    def sprite_layered(parsed: FileParse, event: Event, name: str,
                       found: tuple[Any, tuple[str, ...]], was_fresh: bool,
                       clause: Resolved | None) -> None:
        """A `scene`/`show` of a layered image: its chosen layers, as one
        sprite of its tag."""
        nonlocal fresh
        image, given = found
        tag = event.tag or image.tag
        current = None if event.scene else picture_now()
        what = f"layeredimage {image.name!r}"
        # At a join whose routes left different pictures, the sprite over
        # each of them, its attributes and place each route's (docs/plan.md
        # Phase 65 item 4b).
        joined = joined_pictures(tag) \
            if current is None and not event.scene else []
        made = []
        try:
            for here in (joined or [current]):
                existing = layer_of(here, tag)
                shown = existing.attrs if existing is not None \
                    and existing.layered == image.name else frozenset()
                attrs, refs = image.choose(given, shown, known_names,
                                           layered_condition)
                made.append((here, existing, attrs, refs,
                             zorder_of(event, existing)))
        except sprites.Unplaced as why:
            sprite_left_out(parsed, event, kind_of(str(why)), str(why))
            fresh = was_fresh
            return
        sprites_made = []
        read: dict[Any, list[SpritePart] | None] = {}
        state: dict[str, Any] = {}
        for here, existing, attrs, refs, zorder in made:
            key = tuple(refs)
            if key not in read:
                read[key] = sprite_parts(parsed, event, refs, what)
            parts = read[key]
            if parts is None:
                fresh = was_fresh
                return
            size = (max((p.x + p.width for p in parts), default=0),
                    max((p.y + p.height for p in parts), default=0))
            try:
                # Its place, and its motion (docs/plan.md Phase 65 item 7).
                state, spec = sprite_placement(event, existing, image, size)
            except (sprites.Unplaced, motion.NotMotion) as why:
                kind = why.kind if isinstance(why, motion.NotMotion) \
                    else kind_of(str(why))
                sprite_left_out(parsed, event, kind, str(why))
                fresh = was_fresh
                return
            sprites_made.append((here, Sprite(
                tag, " ".join([image.name, *sorted(attrs)]), zorder,
                tuple(sorted(state.items())), tuple(parts), size,
                event.source, frozenset(attrs), image.name, spec,
                motion_source(existing, spec)),
                existing))
        _here, _existing, attrs, _refs, _zorder = made[-1]
        spec = sprites_made[-1][1].motion
        note = (f"sprite {tag!r}: {what} with "
                f"{', '.join(sorted(attrs)) or 'no attributes'} at "
                f"{event.source}, {sprites.describe(state)}"
                + sprite_motion_note(spec))
        if joined:
            put_joined(parsed, event, sprites_made, was_fresh, clause, note)
            return
        _here, sprite, existing = sprites_made[0]
        put_sprite(parsed, event, current, sprite, existing, was_fresh,
                   clause, note)

    def layered_condition(cond: str) -> bool | None:
        """A layered image's condition with the values where it shows,
        None when the converter does not know them."""
        got = scope_now.resolve(cond)
        if isinstance(got, Unknown):
            return None
        return bool(got)

    def kind_of(why: str) -> str:
        """The kind a placement's failure is counted by."""
        if "runs over time" in why or "opens a block" in why:
            return "timed ATL"
        if "layeredimage" in why:
            return "layered image"
        return "placement"

    def scene_tag_at_join(tag: str) -> bool:
        """Whether, at a join whose routes left different pictures (item
        9r), ``tag`` drew some route's picture with no sprite of the tag
        over it: a `show` of it is that route's scene picture replaced in
        its place (scene_tag_layers)."""
        return not picture_known() and any(
            layer_of(c, tag) is None and c.tag == tag
            for c in pictures_now())

    def scene_tag_layers(parsed: FileParse, event: Event, tag: str,
                         pend: _Pending,
                         covering: Callable[[_Pending], bool]
                         ) -> tuple[Sprite, ...]:
        """The sprites over ``pend``, a `show` of a picture of ``tag`` at a
        join whose routes left different pictures where ``tag`` drew
        some route's (scene_tag_at_join; docs/plan.md Phase 66 item 2c).
        Ren'Py replaces such a route's picture in its place, its sprites
        staying over the new one, and on a route whose picture is of
        another tag adds the new one on top, which hides that route's
        sprites where it covers them (``covering(picture)``). Where every
        route keeps the same sprites (tags, pictures, places and motion),
        those. Else none, as before, reported and counted with the
        sprites left out: one item cannot show the new picture under each
        route's own sprites (a text item's `layers` are drawn over the
        picture the reader's route left, never under a new one, docs/
        content-format.md "Sprites over the reader's picture")."""
        kept: list[tuple[Sprite, ...] | None] = []
        for route in pictures_now():
            if layer_of(route, tag) is not None:
                # The tag is a sprite there, which the `show` changes in
                # its place, under any sprites over it.
                kept.append(None)
            elif route.tag == tag:
                kept.append(route.layers)
            else:
                kept.append(() if not route.layers or covering(route)
                            else None)
        if kept and None not in kept and len(set(kept)) == 1:
            if kept[0]:
                pend.notes.append(
                    f"keeps the sprites every route meeting at the join "
                    f"before {event.source} left over its picture: "
                    + ", ".join(repr(s.tag) for s in kept[0]))
            return kept[0] or ()
        dropped = sorted({s.tag for layers in kept if layers
                          for s in layers}
                         | {s.tag for route, layers in
                            zip(pictures_now(), kept) if layers is None
                            for s in route.layers})
        why = (f"the routes meeting here left different sprites over their "
               f"pictures ({', '.join(repr(t) for t in dropped)}), which "
               f"Ren'Py keeps over the new picture of the scene's tag "
               f"{tag!r} on each route; one item cannot show that picture "
               "under each route's own sprites, so it shows alone")
        pend.notes.append(f"sprites at the join dropped: {why}")
        sprite_left_out(parsed, event, "route sprites at a join", why)
        return ()

    def sprite_picture(parsed: FileParse, event: Event, chosen: str,
                       pend: _Pending, was_fresh: bool,
                       clause: Resolved | None,
                       image_block: list[Any] | None = None) -> bool:
        """A `show` of a still picture: True when it is a sprite (drawn
        over the scene, or left out and reported); False when it is the
        scene's picture (its tag, or an opaque picture covering the
        scene), which replaces the picture as before, taking the
        sprites over it with it only when it is the scene's tag."""
        nonlocal fresh
        tag = event.tag or (chosen.split()[0] if chosen.split() else chosen)
        current = picture_now()
        existing = layer_of(current, tag)
        if current is not None and existing is None \
                and tag == current.tag:
            pend.tag, pend.layers = tag, current.layers
            return False
        if current is None and scene_tag_at_join(tag):
            # The tag of a route's scene picture at a join whose routes
            # left different pictures (docs/plan.md Phase 66 item 2c).
            info = probe(pend.asset_abs, pend.source_ref)

            def covering(route: _Pending) -> bool:
                # Over the sprites of a route whose picture is another
                # tag's, the whole screen covered (covers_now).
                if info is None or not info.opaque or event.behind \
                        or event.zorder is not None:
                    return False
                try:
                    state = sprite_placement(event, None, None, (
                        info.width, info.height), image_block)[0]
                except (sprites.Unplaced, motion.NotMotion):
                    state = None
                return covers_now(info, None, [route], state)

            pend.tag = tag
            pend.layers = scene_tag_layers(parsed, event, tag, pend,
                                           covering)
            return False
        part: SpritePart | None = None
        if pend.kind == "animation":
            # An animated layer (docs/plan.md Phase 65 item 8), placed by
            # its first frame.
            part, left_kind, left_why = frames_part(pend)
            first = pend.frames[0] if pend.frames \
                else (None, None, None, None)
            info = probe(first[1], first[2]) if first[3] is None else None
        else:
            info = probe(pend.asset_abs, pend.source_ref)
        if info is None:
            pend.tag = tag
            return False
        # At a join whose routes left different pictures, the sprite over
        # each of them (docs/plan.md Phase 65 item 4b).
        joined = joined_pictures(tag) if current is None else []
        # No sprite of the tag on screen, on any route.
        new_tag = existing is None and all(layer_of(c, tag) is None
                                           for c in joined)
        size = (info.width, info.height)
        try:
            # Its place, and its motion (docs/plan.md Phase 65 item 7).
            state, spec = sprite_placement(event, existing, None, size,
                                           image_block)
            zorder = zorder_of(event, existing)
            placed = [(c, *sprite_placement(event, layer_of(c, tag), None,
                                            size, image_block),
                       zorder_of(event, layer_of(c, tag))) for c in joined]
        except (sprites.Unplaced, motion.NotMotion) as why:
            if new_tag and info.opaque and covers_now(info, current,
                                                      joined, None):
                # An opaque picture covering the scene, its transform not
                # read, replaces the picture as before.
                pend.tag = tag
                return False
            kind = why.kind if isinstance(why, motion.NotMotion) \
                else kind_of(str(why))
            sprite_left_out(parsed, event, kind, str(why))
            fresh = was_fresh
            return True
        if new_tag and info.opaque and not event.behind \
                and event.zorder is None \
                and covers_now(info, current, joined, state):
            # A picture covering the scene, as a `scene` would.
            pend.tag = tag
            return False
        if pend.kind == "animation" and part is None:
            sprite_left_out(parsed, event, left_kind, (
                f"sprite {chosen!r} is an animation ({len(pend.frames)} "
                f"frames): {left_why}"))
            fresh = was_fresh
            return True
        # An animated GIF, WebP or PNG ships as it is, which the browser
        # plays (docs/plan.md Phase 65 item 8).
        parts = (part,) if part is not None else (
            SpritePart(pend.asset_rel, pend.asset_abs, pend.source_ref,
                       0, 0, info.width, info.height),)
        note = (f"sprite {tag!r}: {chosen!r} at {event.source}, "
                f"{sprites.describe(state)}"
                + (frames_note(pend) if part is not None else "")
                + sprite_motion_note(spec))
        if joined:
            put_joined(parsed, event, [
                (c, Sprite(tag, chosen, z, tuple(sorted(st.items())), parts,
                           (info.width, info.height), event.source,
                           motion=sp, motion_from=motion_source(
                               layer_of(c, tag), sp)),
                 layer_of(c, tag)) for c, st, sp, z in placed],
                was_fresh, clause, note, pend.notes)
            return True
        sprite = Sprite(tag, chosen, zorder, tuple(sorted(state.items())),
                        parts, (info.width, info.height), event.source,
                        motion=spec, motion_from=motion_source(
                            existing, spec))
        put_sprite(parsed, event, current, sprite, existing, was_fresh,
                   clause, note, pend.notes)
        return True

    def animated_layer(parsed: FileParse, event: Event, chosen: str,
                       pend: _Pending, was_fresh: bool,
                       clause: Resolved | None) -> bool:
        """A `show` of an animation over a picture, a tag not the
        scene's (docs/plan.md Phase 65 item 8): True when it is an
        animated layer, drawn or left out and reported (sprite_picture);
        False when it is the scene's picture, as before."""
        tag = event.tag or (chosen.split() or [chosen])[0]
        current = picture_now()
        if current is None or (tag == current.tag
                               and layer_of(current, tag) is None):
            return False
        return sprite_picture(parsed, event, chosen, pend, was_fresh,
                              clause)

    def covers_now(info: sprites.PictureInfo, current: _Pending | None,
                   joined: list[_Pending],
                   state: dict[str, Any] | None) -> bool:
        """covers for a `show` of a new tag over ``current``, or at a join
        whose routes left different pictures (``joined``, current None)
        over each of them: there against the game's size (game_area),
        which covering_show measures by too, and with none known not
        covering (docs/plan.md Phase 66 item 2d: before, with no
        `gui.init`, against the picture's own size, so any opaque picture
        covered every route's, a 16x30 sprite too)."""
        if joined:
            return game_area() is not None and covers(info, None, state)
        return covers(info, current, state)

    def game_area() -> tuple[int, int] | None:
        """The game's screen size (covers): the scripts' (`gui.init`,
        `config.screen_width` and `_height`), else the folder's given one
        (``game_size``), else the size of the first picture a `scene`
        showed on the walk (``first_scene``), else None (docs/plan.md
        Phase 66 item 2d)."""
        if result.screen_size or game_size:
            return result.screen_size or game_size
        if first_scene is None:
            return None
        got = probe(first_scene.asset_abs, first_scene.source_ref)
        return (got.width, got.height) if got is not None else None

    def covers(info: sprites.PictureInfo, current: _Pending | None,
               state: dict[str, Any] | None) -> bool:
        """Whether an opaque picture placed by ``state`` (None: where it
        stands, unread) covers the picture on screen: at least its size
        (the game's for a colour, a video or an animation, or when nothing
        is on screen) and, placed, over all of it. On the black a `hide`
        of the scene's tag left, the stage is the size of the picture it
        took away (docs/plan.md Phase 65 item 4). The game's size is
        game_area's; with none known, a video, an animation or a picture
        of unknown size on screen is covered by nothing (docs/plan.md
        Phase 66 item 2d: before, the picture was measured against its own
        size, so any opaque one covered), and on a screen holding nothing
        or only a colour, before any `scene` showed a picture, the picture
        is the stage, as before."""
        area = None
        if current is not None and current.stage is not None:
            current = current.stage
        if current is not None and current.generated is None \
                and current.kind == "image":
            got = probe(current.asset_abs, current.source_ref)
            area = (got.width, got.height) if got is not None else None
        area = area or game_area()
        if area is None:
            if current is not None and current.generated is None:
                return False
            area = (info.width, info.height)
        if info.width < area[0] or info.height < area[1]:
            return False
        if state is None:
            return True
        x, y, zx, zy = sprites.sprite_box(state, (info.width, info.height),
                                          area)
        return x <= 0.5 and y <= 0.5 \
            and x + info.width * zx >= area[0] - 0.5 \
            and y + info.height * zy >= area[1] - 0.5

    def say_sprite(parsed: FileParse, event: Event, tag: str,
                   current: _Pending) -> tuple[_Pending | None, str | None]:
        """Apply a say statement's image attributes to the sprite of the
        speaker's tag (as say_picture does to the scene's picture): its
        picture changes in its place, temporary attributes for the one
        line."""
        nonlocal pending
        words = " ".join(event.attributes + (
            ("@",) + event.temporary if event.temporary else ()))
        got = sprite_said(parsed, event, tag, current)
        if isinstance(got, str):
            return None, f"image attributes {words!r} ignored: {got}"
        new, back = got
        if new is None:
            return back, None
        result.sprites_placed += 1
        if pending is not None and not pending.consumed:
            new.transition = pending.transition
            new.through = pending.through
        else:
            flush_bare()
        pending = new
        return back, None

    def sprite_said(parsed: FileParse, event: Event, tag: str,
                    current: _Pending
                    ) -> tuple[_Pending | None, _Pending | None] | str:
        """``current`` with a say statement's image attributes applied to
        the sprite of the speaker's tag (say_sprite), None when they
        change nothing, and the picture after the line, which temporary
        attributes go back to, None when it is that one; or why the
        attributes cannot apply."""
        layer = layer_of(current, tag)
        assert layer is not None
        base = sprite_base(current)

        def changed(attrs: tuple[str, ...]) -> Sprite | None | str:
            # A layered image's own attributes while it shows as its own
            # tag; shown as another (`show x as t`), the attributes pick
            # an image of that tag, as Ren'Py's do (docs/plan.md Phase
            # 65 item 3d).
            if layer.layered is not None \
                    and layer.layered.split()[0] == tag:
                group = layered_by_tag[layer.layered.split()[0]]
                image = next(i for i in group if i.name == layer.layered)
                try:
                    got, refs = image.choose(attrs, layer.attrs, known_names,
                                             layered_condition)
                except sprites.Unplaced as why:
                    return str(why)
                parts = sprite_parts(parsed, event, refs,
                                     f"layeredimage {image.name!r}")
                if parts is None:
                    return "a layer resolves to no picture"
                return Sprite(layer.tag, " ".join([image.name, *sorted(got)]),
                              layer.zorder, layer.state, tuple(parts),
                              layer.size, event.source, frozenset(got),
                              image.name, layer.motion, motion_source(
                                  layer, layer.motion))
            kept = layer.name.split()[1:]
            name = say_name(tag, kept, attrs)[0]
            if name in (layer.name, " ".join([tag, *kept])):
                return None
            got_pend = say_pending(name, event.source)
            info = probe(got_pend.asset_abs, got_pend.source_ref) \
                if got_pend is not None and got_pend.kind == "image" \
                and got_pend.generated is None else None
            if info is None:
                return f"no picture answers {name!r}"
            parts = (SpritePart(got_pend.asset_rel, got_pend.asset_abs,
                                got_pend.source_ref, 0, 0, info.width,
                                info.height),)
            return Sprite(layer.tag, name, layer.zorder, layer.state, parts,
                          (info.width, info.height), event.source,
                          motion=layer.motion, motion_from=motion_source(
                              layer, layer.motion))

        new_sprite = changed(event.attributes + event.temporary)
        if isinstance(new_sprite, str):
            return new_sprite
        back = None
        if event.temporary:
            back_sprite = changed(event.attributes)
            if isinstance(back_sprite, Sprite) or (
                    back_sprite is None and new_sprite is not None):
                use = back_sprite if isinstance(back_sprite, Sprite) \
                    else layer
                if use is layer and new_sprite is not None \
                        and layer.motion is not None:
                    # Back to its picture under the transform running
                    # through the line (docs/plan.md Phase 65 item 7b).
                    use = replace(layer, motion_from=new_sprite)
                elif isinstance(use, Sprite) and new_sprite is not None \
                        and use.motion_from is not None:
                    use = replace(use, motion_from=new_sprite)
                back = layered_copy(base, tuple(
                    use if s is layer else s for s in current.layers),
                    event.source, f"sprite {tag!r} back after the temporary "
                    f"attributes at {event.source}")
                back.quiet = True
        if new_sprite is None:
            return None, back
        layers = tuple(new_sprite if s is layer else s
                       for s in current.layers)
        return layered_copy(base, layers, event.source,
                            f"sprite {tag!r}: {new_sprite.name!r} from the "
                            f"image attributes of the say statement at "
                            f"{event.source}"), back

    def attributes_ignored(parsed: FileParse, event: Event, words: str,
                           why: str) -> tuple[None, str]:
        """A say statement's image attributes ``words`` not applied at a
        join whose routes left different pictures, which one item cannot
        show changed: reported, with the note for the line saying why
        (docs/plan.md Phase 65 item 4c)."""
        parsed.reports.append(Report(
            event.source, event.text or "",
            "image attributes at a join of different pictures not "
            f"applied: {why}"))
        return None, f"image attributes {words!r} ignored: {why}"

    def say_joined(parsed: FileParse, event: Event, tag: str,
                   candidates: list[_Pending], words: str
                   ) -> tuple[_Pending | None, str | None]:
        """say_sprite at a join whose routes left different pictures
        (item 9r), ``candidates`` the picture each route left, the
        speaker's tag a sprite on one at least (docs/plan.md Phase 65
        item 4c): the attributes are worked out per route, as Ren'Py
        applies them to each route's own sprite, and a route not showing
        the tag is left as it is. Where every route then shows the same,
        the picture is known again (an image item, as say_sprite makes);
        else the line is a text item with `layers` (join_layers, the
        sprites as item 4b draws a `show` there), and temporary
        attributes go back after their line the same way, a text item
        or a known picture, the answer for the caller to make the
        pending picture once the line has shown. Where one item cannot
        show every route (the tag shown on some routes only, or drawing
        the scene's picture on one, or other sprites differing in a way
        item 4b reports), the attributes are not applied, reported."""
        nonlocal pending, unknown_at

        def not_applied(why: str) -> tuple[None, str]:
            return attributes_ignored(parsed, event, words, why)

        results, afters = [], []
        for current in candidates:
            if layer_of(current, tag) is None:
                if shown_tag(current) == tag:
                    return not_applied(
                        f"{tag!r} is the scene's picture on some routes and "
                        "a sprite on others, which one item cannot change "
                        "on both")
                results.append(current)
                afters.append(current)
                continue
            got = sprite_said(parsed, event, tag, current)
            if isinstance(got, str):
                return None, f"image attributes {words!r} ignored: {got}"
            new, back = got
            results.append(new or current)
            afters.append(back or new or current)
        if all(r is c and a is c for r, a, c
               in zip(results, afters, candidates)):
            return None, None
        if any(layer_of(c, tag) is None for c in candidates):
            return not_applied(
                f"{tag!r} is shown on some of the routes meeting here only; "
                "one item cannot change it there without showing it on "
                "the others")
        same = len({stack_key(r) for r in results}) == 1
        same_after = len({stack_key(a) for a in afters}) == 1
        during = None
        if not same or not same_after:
            # A known picture for the line would be the reader's path's
            # picture after it, so temporary attributes going back to
            # different pictures need a text item for the line too.
            during = join_layers(event.source, candidates, results,
                                 over_own=False)
            if during is None:
                return not_applied(
                    "the routes show other sprites in ways one item cannot "
                    "keep")
        back_over = None
        if event.temporary and not same_after:
            back_over = join_layers(event.source, candidates, afters,
                                    over_own=False)
            if back_over is None:
                return not_applied(
                    "the routes show other sprites in ways one item cannot "
                    "keep after the line")
        note = (f"sprite {tag!r} changed by the image attributes of the say "
                f"statement at {event.source} on each route's picture")

        def fresh_of(pictures: list[_Pending]) -> _Pending:
            """One of ``pictures``, all showing the same, that is no
            route's own picture, as a picture of its own."""
            for got, current in zip(pictures, candidates):
                if got is not current:
                    return got
            return layered_copy(sprite_base(pictures[0]),
                                pictures[0].layers, event.source, note)

        reports = [r for r in (during, back_over)
                   if r is not None and r[1] is not None]
        for _over, report in reports[:1]:
            parsed.reports.append(Report(event.source, event.text or "",
                                         report))
        result.sprites_placed += 1
        if during is None:
            new = fresh_of(results)
            kept = None
        else:
            new = during[0]
            new.notes.append(note)
            kept = joined_bases(candidates, results)
        if pending is not None and not pending.consumed:
            new.transition = pending.transition
            new.through = pending.through
        else:
            flush_bare()
        pending = new
        if kept is not None:
            unknown_at = (new, on_screen, kept)
        back = None
        if event.temporary:
            if back_over is None:
                if during is not None \
                        or screen_key(afters[0]) != screen_key(new):
                    back = fresh_of(afters)
            else:
                back = back_over[0]
                back.notes.append(
                    f"sprite {tag!r} back after the temporary attributes "
                    f"at {event.source} on each route's picture")
                back.joined = joined_bases(candidates, afters)
            if back is not None:
                back.quiet = True
        return back, None

    def say_pending(name: str, source: str) -> _Pending | None:
        """The picture an image name shows, resolved as a `show` of it is,
        or None when nothing answers it (nothing reported: the picture on
        screen stays)."""
        pend = target_pending(parsed_now, source, name, lookup(name))
        if pend is None or pend.unresolved:
            return None
        pend.notes.append(f"picture {name!r} from the image attributes of "
                          f"the say statement at {source}")
        return pend

    def say_picture(parsed: FileParse, event: Event, joined: bool = True
                    ) -> tuple[_Pending | None, str | None]:
        """Apply a say statement's image attributes (Phase 60 item 9m):
        when the speaker's Character names an image tag and the picture
        on screen has it, the attributes change that picture as `show tag
        attrs` would, and temporary (`@`) ones last for the one line: the
        answer is then the picture to go back to after it (None when it
        is the same), with no note. Otherwise the picture stays, and the
        note says why the attributes were ignored. At a join whose routes
        left different pictures, a sprite's attributes are worked out per
        route (say_joined; docs/plan.md Phase 65 item 4c), unless
        ``joined`` is False (a menu's caption line, held for the menu):
        then, as where one item cannot show the change, they are ignored,
        reported."""
        nonlocal pending, parsed_now
        parsed_now = parsed
        words = " ".join(event.attributes + (
            ("@",) + event.temporary if event.temporary else ()))
        tag = (None if event.speaker_named or event.speaker is None
               else image_tags.get(speaker_var(event.speaker)))
        if tag is None:
            return None, (f"image attributes {words!r} ignored: speaker "
                          f"{event.speaker!r} has no image tag the "
                          "converter reads (Character `image=`)")
        def join_ignored(why: str) -> tuple[None, str]:
            return attributes_ignored(parsed, event, words, why)

        # At a join whose routes left different pictures (item 9r), each
        # of them: the attributes apply when they give every one the same
        # picture, or, to a sprite, as each route's (say_joined).
        candidates = pictures_now()
        if any(layer_of(c, tag) is not None for c in candidates):
            # The speaker's sprite (docs/plan.md Phase 64 item 9), at a
            # join whose routes left different pictures each route's
            # (Phase 65 item 4c).
            if len(candidates) > 1:
                if not joined:
                    return join_ignored(
                        "the routes meeting here left different pictures on "
                        "screen, which the attributes would change "
                        "differently")
                return say_joined(parsed, event, tag, candidates, words)
            return say_sprite(parsed, event, tag, candidates[0])
        # The picture's tag is the one it was shown as (`show x as t`),
        # not its image name's first word, as Ren'Py keeps the shown
        # attributes under that tag (docs/plan.md Phase 65 item 3d): the
        # attributes pick an image of the tag, the name's own attributes
        # kept.
        with_tag = [(c.name or "").split() for c in candidates
                    if shown_tag(c) == tag]
        if not with_tag:
            return None, (f"image attributes {words!r} ignored: no {tag!r} "
                          "picture on screen (Ren'Py then shows them in a "
                          "side image only)")
        names = dict(say_name(tag, shown[1:],
                              event.attributes + event.temporary)
                     for shown in with_tag)
        backs = {say_name(tag, shown[1:], event.attributes)[0]
                 for shown in with_tag} if event.temporary else set()
        if len(with_tag) < len(candidates) or len(names) > 1 \
                or len(backs) > 1:
            # The scene's own picture changed differently by route, or on
            # some routes only, which no item over each route's picture
            # shows (docs/plan.md Phase 65 item 4c).
            return join_ignored(
                "the routes meeting here left different pictures on screen, "
                "which the attributes would change differently")
        ((name, passed),) = names.items()
        current = candidates[0]
        if len(candidates) == 1 and current.name is not None:
            # The picture on screen named by its tag and attributes (`t
            # happy` while `eve happy` shows as `t`): itself.
            alias = " ".join([tag, *with_tag[0][1:]])
            name = current.name if name == alias else name
            backs = {current.name if b == alias else b for b in backs}
        if len({c.layers for c in candidates}) > 1:
            return join_ignored(
                "the routes meeting here left different sprites on screen, "
                "which the changed picture would keep")

        def in_place(pend: _Pending, before: list[_Pending]) -> _Pending:
            """``pend`` in the scene picture's place: the sprites over it
            stay, as Ren'Py keeps them (docs/plan.md Phase 65 item 3c),
            and a video or an animation showing the same media as each
            picture in ``before``, each shown by a line by then, plays
            on (`continues`)."""
            pend.tag = current.tag if current.tag is not None else tag
            pend.layers = current.layers
            pend.under = current.under
            pend.under_routes = current.under_routes
            pend.cover_zorder = current.cover_zorder
            # The tag's transform keeps running (docs/plan.md Phase 65
            # item 7b).
            keep_motion(pend, current)
            if pend.kind in ("video", "animation") and before and all(
                    same_media(b, pend) for b in before):
                pend.continues = (
                    f"the image attributes of the say statement at "
                    f"{event.source} name the same {pend.kind}")
            return pend

        shown = [c for c in candidates
                 if c.emitted is not None or c.continues]
        back = None
        if event.temporary:
            (back_name,) = backs
            if back_name != name:
                back = say_pending(back_name, event.source)
                if back is not None:
                    back.quiet = True
        if len(candidates) == 1 and name == current.name:
            if back is not None:
                # After the line, which shows the picture on screen.
                in_place(back, [current])
            return back, None
        new = say_pending(name, event.source)
        if new is None:
            return None, (f"image attributes {words!r} ignored: no image "
                          f"answers {name!r}")
        in_place(new, shown if len(shown) == len(candidates) else [])
        if back is not None:
            # After the line, which shows the changed picture: the
            # motion goes on from its clock (item 7b).
            in_place(back, [new])
            if back.motion is not None and new.motion is not None:
                back.motion_from = new
        if passed is not None:
            new.notes.append(
                f"picture {name!r} is the image named as the attributes are "
                "written (the exact name), which Ren'Py takes before its "
                f"attribute choice ({passed!r})")
        if pending is not None and not pending.consumed:
            # Replaced before any line showed it: the line shows the
            # changed picture in its place, with its transition.
            new.transition = pending.transition
            new.through = pending.through
        else:
            flush_bare()
        pending = new
        return back, None

    def linear_caption(event: Event, record: Any) -> bool:
        """Whether the menu of a `menu-lead` marker stays linear (the
        walk's or the parser's reason) with a caption or say menuitem of
        its own, which menu_lead lays out as a line before its choices'
        lines (docs/plan.md Phase 60 items 9o4, 9o4b)."""
        return bool(((event.outcome or {}).get("linear")
                     or record.parse_reason)
                    and record.condition is None
                    and not record.prompt_defaulted
                    and record.lead_text is not None)

    def menu_lead(parsed: FileParse, event: Event) -> Event | None:
        """The line before a menu that opens straight after a decision's
        join, no item since that decision closed (docs/plan.md Phase 60
        item 9o): the menu's caption, else the converter's words, as a
        narration line both decisions hang off, the earlier one's
        `continueAt` and the menu's `after`, as item 8c gives a nested
        menu its route's choice text; before a chain, the converter's
        words (docs/plan.md Phase 60 item 9p: before, none, and the chain
        stayed linear). None when an item came since (or a visual waits
        that the `menu-open` emits).

        A menu or chain that would hang off a shared span's last item
        (docs/plan.md Phase 60 item 9o2: a span holds no decision), or
        off another decision's last item, no item since it closed (item
        9o2b: past its region, not in its last route), gets the line too,
        a chain the converter's words: an earlier decision still waiting
        on its join's path, past an `if` or `return` that shows nothing
        (item 9l), takes it as its `continueAt`, as Ren'Py's flow goes on
        into the menu. None for one that stays linear, or opens a route
        with no item yet, which hangs off the route's choice text (item
        8c); but a menu the walk keeps linear with a caption or say
        menuitem gets it as a line before its choices' lines, as Ren'Py
        shows it (item 9o4), said over a visual that waits (item
        9o4c)."""
        nonlocal lead_kind
        record = parsed.menus[int(event.name or 0)]
        lead_kind = "join"
        waiting = [cand for cand, count in awaiting
                   if len(result.items) <= count]
        last = len(result.items) - 1
        if any(id(cand) not in released for cand in waiting):
            if record.condition is not None:
                # A chain straight after a join (a stat choice, then an
                # `if` on what it set; or a chain after a chain) is a
                # decision of its own, as one past a crossed `return` is
                # (below; docs/plan.md Phase 60 item 9p): the converter's
                # words before it, unless a visual waits that the
                # `menu-open` emits as an item, or it stays linear.
                if not (pending is None or pending.consumed
                        or pending.drops_bare) or record.parse_reason \
                        or (event.outcome or {}).get("linear") \
                        or route_needs_lead():
                    return None
                record.lead_kind = lead_kind
                phrase = (conditions.FOLLOWS_MENU
                          if followed_for(record) is not None
                          else conditions.NEXT_MENU)
                record.lead_text = conditions.Words(
                    record.condition.base or conditions.ENGLISH).say(phrase)
                record.lead_phrase = phrase
                record.lead_used = True
                return Event("dialogue", event.source, text=record.lead_text,
                             phrase=record.lead_phrase)
            if record.lead_text is None:
                return None
            # A repeat or a temporary attributes' restore (item 9o3h)
            # is no visual of its own: the line takes it.
            if not (pending is None or pending.consumed or (
                    (pending.origin is not None or pending.quiet)
                    and not pending.unresolved)):
                if not linear_caption(event, record):
                    return None
                # A visual waits that the `menu-open` would emit as the
                # decision's item, but the menu stays linear: its caption
                # is a line said over that visual, as Ren'Py shows it
                # with the choices (item 9o4c; before, gone), and the
                # waiting decision goes on at it.
                lead_kind = "linear"
            elif record.lead_phrase is not None and (
                    record.parse_reason
                    or (event.outcome or {}).get("linear")) \
                    and id(event) in shows_line:
                # A menu with no caption that stays linear offers no
                # choice: no line saying one follows (docs/plan.md Phase
                # 60 item 9o3). It holds the decision (resolve_awaiting),
                # which goes on at its first line; one that lays out no
                # line of its own keeps the line, which the decision goes
                # on at, as before.
                leadless.add(id(record))
                return None
        elif result.items and (waiting or last in span_ends
                               or last in region_ends
                               or span_needs_lead()) and (
                pending is None or pending.consumed or pending.drops_bare) \
                and not record.parse_reason \
                and not (event.outcome or {}).get("linear") \
                and not route_needs_lead():
            lead_kind = ("span" if last in span_ends or span_needs_lead()
                         else "return" if waiting else "region")
            record.lead_kind = lead_kind
            if record.condition is not None or record.lead_text is None:
                base = (record.condition.base if record.condition
                        is not None else record.words_base)
                # A chain following an earlier decision shows no choice
                # while the pick there is known: its line says that pick
                # decides what follows (item 9o3).
                phrase = (conditions.FOLLOWS_MENU
                          if followed_for(record) is not None
                          else conditions.NEXT_MENU)
                record.lead_text = conditions.Words(
                    base or conditions.ENGLISH).say(phrase)
                record.lead_phrase = phrase
        elif linear_caption(event, record):
            # A menu the walk keeps linear shows its caption (or say
            # menuitem) with the choices in Ren'Py: it is a line before
            # their lines, read in a row (docs/plan.md Phase 60 item 9o4;
            # before, gone). So does one the parser keeps linear for its
            # shape (one choice after a say menuitem, say; item 9o4b).
            lead_kind = "linear"
        else:
            return None
        record.lead_used = True
        if record.lead_phrase is None:
            # The caption, narration; a say menuitem the line of its
            # speaker, as the say statement outside a menu (item 9o3b).
            line = Event("dialogue", record.caption_source or event.source,
                         text=record.lead_text,
                         from_strings=record.caption_strings,
                         speaker=record.caption_speaker,
                         speaker_named=record.caption_named,
                         attributes=record.caption_attributes,
                         temporary=record.caption_temporary)
            if lead_kind == "linear":
                linear_captions[id(line)] = record.source
            return line
        return Event("dialogue", event.source, text=record.lead_text,
                     phrase=record.lead_phrase)

    def caption_line(parsed: FileParse, record: Any
                     ) -> tuple[ItemRecord, list[Path], _Pending | None
                                ] | None:
        """The line a menu's caption (or say menuitem, its speaker's)
        would be where none is laid out for it, as the line menu_lead
        gives one straight after a join, kept off the items: the CLI
        lays it out before the first route when it withdraws the
        decision, whose routes are then read in a row and the caption,
        which Ren'Py shows, would be gone (docs/plan.md Phase 60 item
        9o3e). Built at the menu's `menu-open`, after the lead-in's
        visual is settled, as that lead line is said: a say menuitem's
        image attributes change the picture on screen there as the say
        path's do (say_picture; item 9o3f), the line then that picture's
        item, with the files it adds to the display-size probe; the
        walk's own picture stays as it was, no item before the menu
        showing the change. With the line, the picture the attributes
        leave on screen after it, the temporary ones gone, which every
        route's first line repeats (repeat_at_route_start; item 9o3g),
        else None. The voice before the menu is the CLI's to give it
        (CueWalker.menu_open), other cues stay where they went. Its id
        is the CLI's to give. None for a chain, a menu with no caption
        or one whose line is laid out."""
        nonlocal last_line, pending
        if record.condition is not None or record.caption is None \
                or record.lead_used:
            return None
        source = record.caption_source or record.source
        was, picture, note, back = last_line, None, None, None
        if record.caption_attributes or record.caption_temporary:
            before = pending
            back, note = say_picture(parsed, Event(
                "dialogue", source, text=record.caption,
                speaker=record.caption_speaker,
                speaker_named=record.caption_named,
                attributes=record.caption_attributes,
                temporary=record.caption_temporary), joined=False)
            if pending is not before:
                picture = pending
            pending = before
        probe: list[Path] = []
        if picture is not None:
            held = media_record(picture, "", record.caption_speaker,
                                record.caption, say_key(source),
                                record.caption_named, probe)
        else:
            held = ItemRecord(item={"id": "", "type": "text"},
                              source=source, asset=None,
                              text_source=say_key(source))
            apply_line(held.item, held, record.caption_speaker,
                       record.caption, record.caption_named)
        last_line = was
        if stale is not None:
            held.notes.append(f"{KEPT}: visual {stale[0]!r} at {stale[1]} "
                              f"{stale[3]}")
        if note is not None:
            held.notes.append(note)
        if record.caption_strings:
            held.string_sources.add(source)
        return held, probe, back if back is not None else picture

    def item_transition(transition: Any, record: ItemRecord) -> Any:
        """An item's `transition` from a picture's (one step or a list),
        each step its own copy; an `imageDissolve` step's mask becomes a
        picture record of ``record``'s (``masks``), which the asset pass
        ships and names in the step (docs/plan.md Phase 65 item 12)."""
        steps = transition if isinstance(transition, list) \
            else [transition]
        out = []
        for k, step in enumerate(steps):
            step = dict(step)
            found = step.pop(MASK_FILE, None)
            if found is not None:
                rel, path, ref = found
                mask = ItemRecord(
                    item={"id": f"{record.item['id']}.mask{k}",
                          "type": "image"},
                    source=record.source, asset=rel, asset_abs=path,
                    source_ref=ref)
                record.masks.append((step, mask))
            out.append(step)
        return out if isinstance(transition, list) else out[0]

    def take_shake(record: ItemRecord,
                   pend: _Pending | None = None) -> None:
        """The shake waiting for the next item (docs/plan.md Phase 65 item
        12), in the game's pixels until place_presentation scales it. On
        the item of ``pend``, the picture the `with`s before the shake
        showed, it starts after them (`delay`, Phase 67 item 10)."""
        nonlocal pending_shake
        if pending_shake is not None:
            shake = pending_shake
            lead = shake_leads.pop(id(shake), None)
            if lead is not None and pend is not None and lead[1] is pend:
                shake = {**shake, "delay": round(
                    float(shake.get("delay", 0)) + lead[2], 6)}
            record.item["shake"] = shake
            pending_shake = None

    def emit_media(pend: _Pending, speaker: str | None,
                   text: str | None,
                   line_source: str | None = None,
                   named: bool = False) -> dict[str, Any]:
        nonlocal on_screen
        before = transition_seconds(pend.transition)
        folded = go_on_from_black(pend) if pend.through is not None \
            else None
        if pend.paused is not None:
            # A fade from black dropped before it ran before the pause too.
            pend.paused_after += transition_seconds(pend.transition) - before
        if pend.kind == "text":
            # Sprites over each route's own picture (docs/plan.md Phase 65
            # item 4b): a line, the picture on screen still each route's.
            item_id = result._next_id("line")
        else:
            on_screen = pend
            item_id = result._next_id(_slug(pend.name or pend.asset_rel,
                                            "scene" if pend.kind == "image"
                                            else "movie", lead=True))
        record = media_record(pend, item_id, speaker, text, line_source,
                              named, result.source_images)
        if folded is not None:
            record.notes.append(folded)
        take_shake(record, pend)
        cues.attach(record)
        result.items.append(record)
        check_limit()
        return record.item

    def go_on_from_black(pend: _Pending) -> str | None:
        """``pend``'s transition going on from the dissolve or fade to
        black dropped before it (``through``, shown_by_with): one fade,
        out over the black's time and in over ``pend``'s own dissolve or
        fade in (docs/plan.md Phase 66 item 2), and its item's ledger
        note. When none can (``pend``'s own is another kind), the black
        is an item before it that moves on after its transition: None."""
        nonlocal pending_shake
        out, hold, black, absorbed = pend.through
        pend.through = None
        fade = from_black((out, hold), pend.transition)
        counts = result.transitions
        if fade is None or pend.kind == "text":
            black.timed = black.by_with
            if black.black_shake is not None:
                # Its own shake (docs/plan.md Phase 66 item 5c), not one
                # left for the item after it.
                waiting, pending_shake = pending_shake, black.black_shake
                emit_media(black, speaker=None, text=None)
                pending_shake = waiting
            else:
                emit_media(black, speaker=None, text=None)
            return None
        counts.folded += 1
        counts.joined += absorbed - (pend.transition is None)
        pend.transition = fade
        note = (f"the transition to black at {black.by_with} goes on into "
                "this item's fade, with no black item: Ren'Py's `with` waits "
                "for the transition, not the reader")
        if black.with_extra:
            note += (f"; the {black.with_extra:g} s the `with`s after it "
                     "waited beyond their transitions (a punch, a move, a "
                     "transition from black to black), over black, is in "
                     "the fade's hold")
        if black.black_shake is not None:
            note += ("; the shake after it shook only black in Ren'Py, which "
                     "shows nothing: this item takes none")
        return note

    def media_record(pend: _Pending, item_id: str, speaker: str | None,
                     text: str | None, line_source: str | None,
                     named: bool, probe: list[Path]) -> ItemRecord:
        """The item a visual makes with the line said over it, not yet
        laid out: the image files of the display-size probe go to
        ``probe``."""
        item: dict[str, Any] = {"id": item_id, "type": pend.kind}
        record = ItemRecord(item=item, source=pend.source,
                            asset=pend.asset_rel, asset_abs=pend.asset_abs,
                            source_ref=pend.source_ref,
                            text_source=line_source,
                            generated=pend.generated,
                            last_frame_of=pend.held_video)
        pend.emitted = record
        record.notes.extend(pend.notes)
        if pend.kind != "text":
            record.motion = pend.motion
            record.motion_continues = picture_goes_on(pend)
        if pend.kind == "animation":
            item.update(pend.timing)
            for k, (rel, path, ref, generated) in enumerate(pend.frames):
                record.frames.append(ItemRecord(
                    item={"id": f"{item_id}.f{k:03d}", "type": "image"},
                    source=pend.source, asset=rel, asset_abs=path,
                    source_ref=ref, generated=generated))
                if ref is not None and "archive" in ref:
                    record.notes.append(
                        f"frame {k} extracted from .rpa archive ({rel})")
            # The first frame stands for the animation in the size probe,
            # as an image item's one file does (a repeat is counted once).
            if pend.frames and pend.frames[0][1] is not None \
                    and pend.frames[0][1].exists() and pend.origin is None:
                probe.append(pend.frames[0][1])
        elif pend.from_archive:
            # Provenance for assets resolved out of an .rpa archive
            # (kinetic_extract.rpa.AssetArchives): the ledger asset reads
            # "game/<archive>!<key>"; the `media` entry's source names the
            # archive and member with the member's sha256 and size.
            record.notes.append(
                f"asset extracted from .rpa archive ({pend.asset_rel})")
        if pend.kind in ("animation", "text") or pend.generated is not None:
            pass
        elif pend.asset_abs is not None:
            if not pend.asset_abs.exists():
                record.notes.append(
                    f"source asset {pend.asset_rel!r} not found yet")
            elif pend.kind == "image" and pend.origin is None \
                    and pend.held_video is None:
                probe.append(pend.asset_abs)
        else:
            record.notes.append("no source asset resolved")
        if pend.kind == "video":
            item.update(pend.timing)  # a Movie's `holdLastFrame`
            set_video_duration(record, probed_duration)
        if pend.under_routes is not None and pend.kind != "text":
            # A covering picture over each reader's route's own (docs/
            # plan.md Phase 67 item 8): the line after its `hide` shows
            # that one, passing over it.
            item["carries"] = False
            record.notes.append(
                "does not carry on (carries false): over the picture each "
                "reader's route left at a join of different pictures, which "
                "the line after its `hide` shows")
        if pend.continues:
            item["continues"] = True
            record.notes.append(
                f"plays the {pend.kind} on from the item before "
                f"(continues): {pend.continues}")
        if pend.layers:
            # Its sprites (docs/plan.md Phase 64 item 9; over a video or
            # an animation, Phase 65 item 3), each picture a record of
            # its own, shipped trimmed to its visible pixels.
            parts = [(sprite, part) for sprite in pend.layers
                     for part in sprite.parts]
            goes_on = {id(sprite): sprite_goes_on(sprite)
                       for sprite in pend.layers}
            for k, (sprite, part) in enumerate(parts):
                layer = layer_part(sprite, part, f"{item_id}.l{k:03d}",
                                   goes_on[id(sprite)])
                if id(sprite) in pend.one_off:
                    # A move transition's motion, for this item only
                    # (docs/plan.md Phase 65 item 12).
                    layer.sprite = replace(sprite,
                                           motion=pend.one_off[id(sprite)])
                    layer.motion_continues = False
                record.layer_parts.append(layer)
        apply_line(item, record, speaker, text, named)
        if pend.transition is not None:
            item["transition"] = item_transition(pend.transition, record)
        if pend.paused is not None and "text" not in item:
            timed_by_pause(record, pend.paused, pend.paused_after)
        elif pend.with_none and "text" not in item:
            # The first frame of the transition of the `with` clause at
            # ``with_none`` (docs/plan.md Phase 67 item 2).
            seconds = shown_seconds(pend)
            item["moveOn"] = seconds
            result.transitions.with_none_starts += 1
            record.notes.append(
                f"on screen at the `with None` before the `with` clause at "
                f"{pend.with_none}, changed since the last wait: that "
                "transition runs from it, as Ren'Py's does, so it moves on "
                + (f"by itself after {seconds:g} s" if seconds
                   else "at once, its first frame"))
        elif pend.timed and "text" not in item:
            # Shown only by its transition before the next picture change
            # (docs/plan.md Phase 66 item 2).
            seconds = shown_seconds(pend)
            item["moveOn"] = seconds
            record.timed_by = pend.timed
            result.transitions.timed += 1
            record.notes.append(
                f"shown only by the transition at {pend.timed} before the "
                f"next picture change: moves on by itself after {seconds:g} "
                "s, as Ren'Py's `with` waits for the transition, not the "
                "reader")
        if pend.kind == "text":
            # Sprites over each route's own picture (docs/plan.md Phase 65
            # item 4b): in place of its own, or over them; with none, an
            # empty list, which the layer pass leaves as it is.
            if pend.keep:
                item["keepLayers"] = True
            if not pend.layers:
                item["layers"] = []
        # Shown now (docs/plan.md Phase 65 item 7b): a picture or a
        # sprite replacing these under the same transform goes on from
        # their clock; copies of the picture shown after it take none.
        pend.motion_from = None
        for sprite in pend.layers:
            shown_sprites[id(sprite)] = sprite
        return record

    def layer_part(sprite: Sprite, part: SpritePart, layer_id: str,
                   goes_on: bool = False) -> LayerPart:
        """A sprite picture's layer and its records: a picture shipped
        trimmed to its visible pixels; an animated layer's frames, each
        shipped whole (docs/plan.md Phase 65 item 8); a `contains`
        group's layers, one per picture."""
        if part.frames:
            record = ItemRecord(item={"id": layer_id, "type": "animation"},
                                source=sprite.source, asset=None)
            sounds = json.loads(part.timing or "{}").get("frameSounds")
            if sounds:
                # Its frame sounds (docs/plan.md Phase 65 item 9), on its
                # record as on an animation item's, which the sound pass
                # ships and keeps to the tracks that shipped.
                record.item["frameSounds"] = sounds
            for j, ((rel, path, generated), ref) in enumerate(
                    zip(part.frames, part.frame_refs)):
                record.frames.append(ItemRecord(
                    item={"id": f"{layer_id}.f{j:03d}", "type": "image"},
                    source=sprite.source, asset=rel, asset_abs=path,
                    source_ref=ref, generated=generated))
        else:
            record = ItemRecord(
                item={"id": layer_id, "type": "image"},
                source=sprite.source, asset=part.rel, asset_abs=part.path,
                source_ref=part.ref, generated=part.generated,
                trim=part.generated is None and part.rel is not None)
        layer = LayerPart(sprite, part, record, goes_on)
        n = 0
        for child in part.children:
            for child_part in child.parts:
                layer.children.append(layer_part(
                    child, child_part, f"{layer_id}.c{n:03d}"))
                n += 1
        return layer

    def picture_goes_on(pend: _Pending) -> bool:
        """Whether ``pend``'s item's motion goes on from the clock of the
        picture shown before it (`motionContinues`, docs/plan.md Phase 65
        item 7b): it took over the running transform of a picture of its
        tag that an item showed (through pictures replaced before any
        item showed them), and its picture is another."""
        src, hops = pend.motion_from, 0
        while src is not None and src.emitted is None and hops < 64:
            src, hops = src.motion_from, hops + 1
        return src is not None and src.emitted is not None \
            and src.motion is not None and not same_picture(src, pend)

    def sprite_goes_on(sprite: Sprite) -> bool:
        """picture_goes_on for a sprite's layers: not shown by an item
        yet, it took over the transform of a sprite an item showed, whose
        pictures were others."""
        if id(sprite) in shown_sprites:
            return False
        src, hops = sprite.motion_from, 0
        while src is not None and id(src) not in shown_sprites and hops < 64:
            src, hops = src.motion_from, hops + 1
        return src is not None and id(src) in shown_sprites \
            and src.parts != sprite.parts

    def speaker_var(speaker: str) -> str:
        """The Character variable a say statement's speaker names: itself,
        or the `character` store's (`define character.e = ...`), which
        Ren'Py's say statement also looks in."""
        store = f"character.{speaker}"
        if (speaker not in characters and speaker not in nameless
                and (store in characters or store in nameless)):
            return store
        return speaker

    def speaker_value(speaker: str, var: str) -> Any:
        """What a say statement's speaker holds here: a (dotted) name's
        value, or an expression's (`cast["a"]`, which Ren'Py's say
        statement evaluates, Phase 64 item 14)."""
        if _DOTTED_SPEAKER_RE.fullmatch(var):
            return scope_now.get(var)
        return scope_now.resolve(speaker)

    def apply_line(item: dict[str, Any], record: ItemRecord,
                   speaker: str | None, text: str | None,
                   named: bool = False) -> None:
        nonlocal last_line
        if text is None:
            return
        # The values its fields are filled from (item 9q; the CLI).
        record.scope = scope_now
        if speaker is not None and named:
            # `"Ann" "Hello."`: the speaker's name as written; `"" "Hello."`
            # names no one, so it is narration (item 9o2e).
            if speaker:
                item["speaker"] = speaker
            else:
                record.notes.append(
                    "speaker '' is an empty name: narration, with no name "
                    "shown")
        elif speaker is not None and (
                (var := speaker_var(speaker)) in nameless
                or characters.get(var) == ""):
            # `Character(None, ...)`: Ren'Py shows the line as narration
            # (item 9m2), which is never coloured. `Character("")` shows
            # no name either, and an empty speaker is no name (item 9o2e).
            why = ("is a nameless Character" if var in nameless
                   else "has an empty name")
            record.notes.append(
                f"speaker {speaker!r} {why}: narration, as Ren'Py shows it")
            color = colors[var].text_color if var in colors else None
            if color is not None:
                record.notes.append(
                    f"speaker {speaker!r} text colour {color} not carried: "
                    "narration is never coloured")
        elif speaker is not None and type(
                held := speaker_value(speaker, var)) in (str, Translated) \
                and held.strip() and held != characters.get(var):
            # The variable holds a text here (`$ e = "Ann"`, set after
            # its Character): Ren'Py shows the text as the name, with no
            # Character's look (item 9q).
            item["speaker"] = held = str(held)
            record.notes.append(f"speaker {speaker!r} holds the text "
                                f"{held!r} here: Ren'Py shows it as the "
                                "name")
        elif speaker is not None and var not in characters \
                and isinstance(held, CharacterValue):
            # `c.c "Hello."`: an object's attribute holding a Character
            # (item 9q3), as Ren'Py's say statement evaluates the
            # speaker: its name (filled with the line), its colours. A
            # name or a part of a dict holding one (`$ bo = person("Bo")`,
            # `cast["a"]`, Phase 64 item 14) the same.
            if not held.name:
                record.notes.append(
                    f"speaker {speaker!r} is a Character with an empty "
                    "name: narration, with no name shown")
            else:
                name = str(held.name)
                item["speaker"] = name
                root = _SPEAKER_ROOT_RE.match(var)
                made = made_colors(var, (result.values.set_at(root.group(0))
                                         if root else None)
                                   or record.source, held.colors)
                if made is not None:
                    known = result.speaker_colors.setdefault(name, [])
                    if made not in known:
                        known.append(made)
                record.notes.append(
                    f"speaker {speaker!r} is the Character {name!r} its "
                    "object holds" if "." in var
                    and _DOTTED_SPEAKER_RE.fullmatch(var) else
                    f"speaker {speaker!r} holds the Character {name!r} "
                    "here")
        elif speaker is not None:
            item["speaker"] = characters.get(var, speaker)
            if var in colors:
                known = result.speaker_colors.setdefault(item["speaker"], [])
                if colors[var] not in known:
                    known.append(colors[var])
            if var in characters:
                record.notes.append(
                    f"speaker {speaker!r} display name from Character define")
            elif not _DOTTED_SPEAKER_RE.fullmatch(speaker):
                record.speaker_expression = True
                record.notes.append(
                    f"speaker expression {speaker!r}: no Character the "
                    "converter reads; its name kept as written")
            elif "." in speaker:
                record.notes.append(
                    f"dotted speaker {speaker!r}: no Character the converter "
                    "reads; its name kept as written")
        item["text"] = text
        if record.text_source is not None:
            record.text_parts = [(record.text_source, text)]
        note_interpolations(record)
        last_line = record

    def speaks_nvl(speaker: str | None) -> bool:
        """Whether a line's speaker speaks in NVL mode (docs/plan.md Phase
        64 items 11 and 14b): the Character apply_line shows, when it is
        one the values hold (an object of a Character subclass, one made
        in Python, a dict's part, an expression), by its own mode; else
        a define's, as parser.nvl_characters reads it (narration by
        `narrator`'s)."""
        if speaker is None:
            return "narrator" in nvl_speakers
        var = speaker_var(speaker)
        if var not in characters and var not in nameless:
            held = speaker_value(speaker, var)
            if isinstance(held, CharacterValue):
                return held.nvl
        return var in nvl_speakers

    def choice_line(menu: Any, k: int) -> ItemRecord:
        """The text of choice ``k`` of ``menu`` as a line of its own."""
        marker = choice_marker(menu, k)
        record = ItemRecord(
            item={"id": result._next_id("line"), "type": "text"},
            source=marker.source, asset=None,
            text_source=say_key(marker.source, marker.paragraph))
        apply_line(record.item, record, None, marker.text)
        if marker.from_strings:
            record.string_sources.add(marker.source)
        if marker.arm is not None:
            record.condition_arm = (menu.condition, marker.arm)
        return record

    def box_line(record: ItemRecord, event: Event,
                 speaker: str | None) -> None:
        """Put the line just made in its built-in text box (docs/plan.md
        Phase 64 item 11): a `show text` line in its event's box; a line
        by an NVL-mode Character (narration when `narrator` is one) in
        the `nvl` box, a new run after an `nvl clear`. The converter's
        own lines (a choice's or caption's text, its words) stay in the
        band."""
        nonlocal nvl_clear
        text = record.item.get("text")
        if not isinstance(text, str) or not text.strip():
            return
        if event.box is not None:
            record.item["box"] = event.box
            # A line the statement hook made names its side and a new run
            # (docs/plan.md Phase 64 item 12).
            if event.side == "out":
                record.item["side"] = "out"
            if event.box_clear or event.box in nvl_clear:
                record.item["boxClear"] = True
            nvl_clear.discard(event.box)
            return
        if event.from_strings or event.phrase is not None \
                or event.arm is not None or event.speaker_named:
            return
        if not speaks_nvl(speaker):
            return
        record.item["box"] = NVL_BOX
        if NVL_BOX in nvl_clear:
            record.item["boxClear"] = True
            nvl_clear.discard(NVL_BOX)

    def is_extend(event: Event) -> bool:
        """Ren'Py's `extend` speaker, unless the game defines its own."""
        return event.speaker == "extend" and "extend" not in characters

    def note_interpolations(record: ItemRecord) -> None:
        record.notes = [n for n in record.notes
                        if not n.endswith(_INTERPOLATION_NOTE)]
        count = len(_INTERPOLATION_RE.findall(record.item["text"]))
        if count:
            record.notes.append(f"kept {count}{_INTERPOLATION_NOTE}")

    def extend_line(record: ItemRecord, event: Event) -> None:
        """An `extend` line continues `record`, the last line's item:
        Ren'Py shows the line with this text added, as written, in one
        box with the same speaker (``_Extend`` in
        renpy/common/00library.rpy; its ``{fast}`` only shows the earlier
        part at once). Ren'Py formats the joined text with `%` (its
        ``_Extend`` says the two texts as written), so a `%(` in either
        puts both in that form (interpolation.percent_join)."""
        cues.extend_line()
        record.item["text"] = interpolation.percent_join(
            record.item["text"], event.text)
        record.text_parts.append((say_key(event.source, event.paragraph),
                                  event.text))
        record.notes.append(f"extended by the extend line at {event.source}")
        note_interpolations(record)

    def nvl_route_end(state: dict[str, Any], ended: bool) -> None:
        """At a route's or shared span's start in the menu ``state``: an
        `nvl clear` waiting at the end of the route before (``ended``) is
        recorded, and the new one starts with the menu's own (docs/plan.md
        Phase 64 item 11), since each route is read from the menu."""
        nonlocal nvl_clear, dead_end
        dead_end = None
        if ended:
            state["nvl_ends"].append(frozenset(nvl_clear))
        nvl_clear = set(state["nvl_clear"])

    def resolve_awaiting(follows: dict[str, Any] | None = None,
                         boundary: dict[str, Any] | None = None) -> None:
        """The decisions waiting for their join's first item get it when
        an item came since their `menu-close`, else none. A menu opening
        (``follows``) right after one that got none would hang off that
        one's last route: it stays linear. An `if` chain doing so also
        holds the waiting decision (docs/plan.md Phase 60 item 9l), whose
        join's first item is then the first that follows: the chain's,
        or its join's. So does a menu or chain that stays linear past a
        `return` or an `if` that shows nothing, which got no line there
        (menu_lead; item 9o2g): the decision goes on into it, as Ren'Py
        does. At the end of a route of the open menu ``boundary`` (or of a
        shared span of it), one closed inside that route that got no item
        waits on that menu: should it stay linear, the decision goes on as
        its lines read in a row do (item 9p2), else past the end of that
        route (docs/plan.md Phase 69 item 6; close_menu). Not one at whose
        join the story ends (``at_end``): a pure choice."""
        for cand, count in awaiting:
            if len(result.items) > count:
                cand["continue_idx"] = count
            elif boundary is not None and count > boundary["after"] \
                    and not cand.get("at_end"):
                boundary.setdefault("stranded", []).append((cand, count))
            elif follows is not None and id(cand) in released:
                follows.setdefault("held", []).append(
                    (cand, count, "follows"))
            elif follows is not None and id(follows["record"]) in leadless:
                # A menu kept linear for a reason of its own, with no line
                # (menu_lead; item 9o3): the decision goes on into it.
                follows.setdefault("held", []).append(
                    (cand, count, "follows"))
            elif follows is not None:
                follows["reject"] = (
                    f"the menu follows the menu at "
                    f"{cand['record'].source} with no line between")
                if follows["record"].condition is not None:
                    follows.setdefault("held", []).append(
                        (cand, count, "follows"))
        awaiting.clear()

    def release_held(ms: dict[str, Any], outcome: dict[str, Any] | None
                     ) -> None:
        """At a linear menu's close, the decisions it held (above) take
        its first item, else wait on with its join's path when the walk
        lays that out next (the outcome's ``awaits``), taking the line
        before a menu that path meets before any item (menu_lead), else
        go on where the enclosing menu does whose choices meet where this
        one's lines do (the outcome's ``link``; docs/plan.md Phase 60 item
        9o2m: before, a pure choice), else wait for the first item that
        follows (item 9o4d, Phase 69 item 6: before, a pure choice), unless
        the story ends there. Each says which menu held it and how
        (``held_by``, for its ledger note), as its join names another
        statement than where it continues."""
        for cand, count, kind in ms.get("held", ()):
            cand["held_by"] = (ms["record"], kind)
            if len(result.items) > count:
                cand["continue_idx"] = count
            elif (outcome or {}).get("awaits"):
                awaiting.append((cand, count))
                released.add(id(cand))
            elif (up := open_menu((outcome or {}).get("link"))) is not None \
                    and up is not ms:
                cand["link"] = up
                up.setdefault("linked", []).append((cand, count))
            elif not (outcome or {}).get("at_end"):
                awaiting.append((cand, count))

    def open_menu(link: tuple[FileParse, int] | None
                  ) -> dict[str, Any] | None:
        """The open menu region a walk outcome's ``link`` names, if any."""
        if link is None:
            return None
        return next((open_ms for open_ms in reversed(menu_stack)
                     if open_ms["parsed"] is link[0]
                     and open_ms["index"] == link[1]), None)

    def route_picture(parsed: FileParse, record: Any, k: int
                      ) -> ItemRecord | None:
        """Route ``k`` of a choice made on a screen (docs/plan.md Phase
        61 item 8): its button's idle picture, found as an ATL frame's
        is (resolve_frame), as an image record kept off the items for
        the CLI to ship; None for a route of several buttons, a button
        with no picture, or one that shows no picture file (reported)."""
        buttons = record.screen.routes[k]
        if len(buttons) != 1 or buttons[0].picture is None:
            return None
        button = buttons[0]
        found = resolve_frame(button.picture)
        if not (isinstance(found, tuple) and found and found[0] == "image"):
            parsed.reports.append(Report(
                button.source, button.picture,
                f"screen choice picture {button.picture!r} shows no picture "
                "file the converter finds: its route has no picture"))
            return None
        _kind, ledger_rel, abs_path, src_ref, _n = found
        return ItemRecord(
            item={"id": f"{record.decision_id}-picture-{k + 1}",
                  "type": "image"},
            source=button.source, asset=ledger_rel, asset_abs=abs_path,
            source_ref=src_ref, trim=True)

    def close_menu(parsed: FileParse, ms: dict[str, Any],
                   outcome: dict[str, Any] | None) -> None:
        """Judge an opened menu region when its `menu-close` arrives.

        The region's items are exactly those emitted between the choice
        boundaries (every boundary flushes the pending visual first), so
        adjacency is index arithmetic: each choice block must own a
        non-empty contiguous run of items (a choice with nothing of its
        own has its text, kinetic_extract.flow), of any type (Phase 60
        item 8b), and an item must precede the menu. The walk's
        ``outcome`` gives each route's result and how it was proven, or
        why the menu stays linear (a path rejoining content read
        elsewhere, every choice empty). A failure keeps the emitted items
        in the linear flow (as always) and records the menu as
        unsupported; it is never fatal."""
        record = ms["record"]
        starts = ms["starts"]
        # Shared spans follow the last route (Phase 60 item 9i).
        span_starts = ms.get("spans", [])
        region_end = span_starts[0][1] if span_starts else len(result.items)
        ends = starts[1:] + [region_end]
        dropped = ms.get("drop", set())
        outcome = outcome or {}
        reason = (record.parse_reason or ms.get("reject")
                  or outcome.get("linear"))
        if reason is None and ms["after"] < 0:
            reason = "no item precedes the menu in the walked flow"
        elif reason is None and len(menu_stack) > 1 \
                and ms["after"] < menu_stack[-2]["starts"][-1]:
            reason = "no item of its enclosing route precedes the menu"
        elif reason is None and len(menu_stack) > 1 \
                and menu_stack[-2].get("spans") \
                and ms["after"] < menu_stack[-2]["spans"][-1][1]:
            # A menu a span holds (docs/plan.md Phase 61 item 13): its
            # `after` item inside that span.
            reason = "no item of its enclosing span precedes the menu"
        elif reason is None and len(starts) != len(record.choices):
            reason = "choice count does not match the walked blocks"
        elif reason is None:
            for k, (s, e) in enumerate(zip(starts, ends)):
                if s >= e and k not in dropped:
                    reason = f"choice {k + 1} produced no item"
                    break
        if reason is not None:
            record.skip_reason = reason
            for cand, count in ms.pop("linked", ()):
                # A decision nested in a route of this menu, meeting where
                # its choices do (below), goes on as the menu's lines kept
                # in a row do: held, as a linear menu after a join holds
                # one (release_held; docs/plan.md Phase 60 item 9o2j).
                cand.pop("link", None)
                ms.setdefault("held", []).append((cand, count, "nested"))
            for cand, count in ms.pop("stranded", ()):
                # One closed in a route of this menu whose join got no item
                # before the route ended (its join content read elsewhere,
                # say): it goes on as the menu's lines read in a row do,
                # at the first item after it (release_held; docs/plan.md
                # Phase 60 item 9p2: before, a pure choice).
                ms.setdefault("held", []).append((cand, count, "stranded"))
            what = ("if chain" if record.condition is not None
                    else "screen choice" if record.screen is not None
                    else "menu")
            parsed.reports.append(Report(
                record.source, record.statement,
                f"{what} unsupported ({reason}): branch skipped, "
                + ("its choices' lines kept in a row"
                   if record.condition is None else "linear flow kept")))
            return
        for cand, _count in ms.pop("stranded", ()):
            # One closed in a route of this decision whose join got no item
            # before the route ended: it goes on as that route does (docs/
            # plan.md Phase 69 item 6: before, a pure choice, or a chain
            # read in a row).
            cand["link"], cand["stranded"] = ms, True
        kept = [k for k in range(len(starts)) if k not in dropped]
        results = list(outcome.get("results")
                       or ["ending"] * len(starts))
        how = list(outcome.get("how") or [""] * len(starts))
        shared = []
        bounds = [start for _key, start in span_starts[1:]] + [
            len(result.items)]
        laid = {span["key"]: span for span in outcome.get("shared", [])}
        for (key, start), stop in zip(span_starts, bounds):
            if key in laid and start < stop:
                # A span whose items were all dropped is none: its
                # routes act on their own result, and a decision joining
                # at it has no join item.
                shared.append({**laid[key], "start": start, "end": stop - 1})
                span_ends.add(stop - 1)
            else:
                for joined in span_joins.get(key, []):
                    joined["continue_idx"] = None
        gone = set(laid) - {span["key"] for span in shared}
        then_of = {k: key for k, key in (outcome.get("then") or {}).items()
                   if key not in gone}
        cand = ms.pop("ahead", {})
        cand.pop("lost", None)
        cand |= {
            "record": record,
            "menu": (parsed, ms["index"]),
            "after_idx": ms["after"],
            "route_spans": [(record.label_of(k), starts[k], ends[k] - 1)
                            for k in kept],
            "kept": kept,
            "results": [results[k] for k in kept],
            "how": [how[k] for k in kept],
            "continuing": None,
            "continue_idx": None,
            "join": outcome.get("join"),
            # Whether the story ends at its join, nothing shown.
            "at_end": bool(outcome.get("at_end")),
            "shared": shared,
            "then": [then_of.get(k) for k in kept],
            # Each route going back to an enclosing decision's menu, as
            # (parse, menu index), else None (docs/plan.md Phase 63 item
            # 9): the CLI names that decision in its `returnTo`.
            "return_to": [(outcome.get("return_to") or {}).get(k)
                          for k in kept],
            # Each route going back that holds only its choice's text as
            # its line (docs/plan.md Phase 64 item 4): the CLI marks it
            # `filler` alongside its `returnTo`.
            "filler": [k in (outcome.get("filler") or ())
                       and ends[k] - starts[k] == 1 for k in kept],
        }
        if record.condition is not None:
            # Decision made from a condition (Phase 60 item 6): its arms
            # kept, the decision it follows (when that one is a
            # candidate) and whether an arm was left out for it.
            cand["arms"] = kept
            cand["follows"] = ms.get("follows")
            cand["follows_nested"] = ms.get("follows_nested") or {}
            cand["dropped"] = bool(dropped)
        for key in ("caption_line", "caption_probe", "caption_voice"):
            if key in ms:
                cand[key] = ms[key]
        if getattr(record, "screen", None) is not None:
            # A choice made on a screen (docs/plan.md Phase 61 item 8):
            # each route's button picture, for the CLI to ship.
            cand["pictures"] = [route_picture(parsed, record, k)
                                for k in kept]
        result.branch_candidates.append(cand)
        ms["cand"] = cand
        region_ends.add(len(result.items) - 1)
        span_of = {span["key"]: span for span in shared}
        exits: list[int] = []
        through = [cand]
        for k, (_label, _start, end) in zip(kept, cand["route_spans"]):
            span = span_of.get(then_of.get(k))
            hops = 0
            while span is not None and span.get("then") in span_of \
                    and hops < len(span_of):
                # A scene going on into the next (Phase 61 item 13).
                span, hops = span_of[span["then"]], hops + 1
            if span is not None:
                end = span["end"] if span["result"] == "continue" else -1
            if results[k] == "continue" and end >= 0:
                inner, passed = route_exits.get(end, ([end], []))
                exits += inner
                through += [c for c in passed
                            if all(c is not t for t in through)]
        if exits:
            route_exits[len(result.items) - 1] = (
                list(dict.fromkeys(exits)), through)
        for span in shared:
            for joined in span_joins.get(span["key"], []):
                # The CLI drops that join too if it withdraws this one.
                joined["joins_with"] = cand
        link = outcome.get("link")
        if outcome.get("join_span") is not None:
            # Its choices meet at a shared tail (Phase 60 item 9i): its
            # `continueAt` is the span's first item.
            span_joins.setdefault(outcome["join_span"], []).append(cand)
        elif link is not None:
            # The choices meet where an enclosing menu's do: its
            # `continueAt`, past the enclosing route's end, is theirs.
            cand["link"] = open_menu(link)
            if cand["link"] is not None:
                cand["link"].setdefault("linked", []).append(
                    (cand, len(result.items)))
        elif "continue" in results and outcome.get("join"):
            awaiting.append((cand, len(result.items)))

    def followed_for(record: Any) -> dict[str, Any] | None:
        """The candidate a chain on what one menu's choices set follows
        (Phase 60 item 6): that menu's decision, when it became one
        before the chain opened (closed, a candidate, not enclosing the
        chain), or when the chain is in a shared span of it, which every
        way to passed its choice (docs/plan.md Phase 69 item 8: before,
        the reader was asked): its candidate then is made at its close;
        else None."""
        cond = record.condition
        if cond is None or cond.kind != "follows" or cond.follow is None:
            return None
        followed = next((c for c in reversed(result.branch_candidates)
                         if c["record"] is cond.follow), None)
        around = next((open_ms for open_ms in menu_stack
                       if open_ms["record"] is cond.follow), None)
        if around is not None:
            return holding_span(around)
        return followed

    def holding_span(ms: dict[str, Any]) -> dict[str, Any] | None:
        """The candidate the open menu region ``ms`` becomes at its close
        (close_menu), as far as its routes go, once a shared span of it is
        read; None in a route of it, and where it becomes none."""
        if not ms.get("spans") or ms.get("reject") \
                or ms["record"].parse_reason \
                or (ms.get("outcome") or {}).get("linear"):
            return None
        starts, left_out = ms["starts"], ms.get("drop", set())
        ends = starts[1:] + [ms["spans"][0][1]]
        kept = [k for k in range(len(starts)) if k not in left_out]
        ahead = ms.setdefault("ahead", {"lost": True})
        ahead.update(kept=kept, route_spans=[
            (ms["record"].label_of(k), starts[k], ends[k] - 1)
            for k in kept])
        return ahead

    def nested_for(record: Any, followed: dict[str, Any]
                   ) -> dict[tuple[int, ...], dict[str, Any]] | None:
        """The candidates of the menus inside the followed one that the
        chain's `when` paths go through (docs/plan.md Phase 61 item 11),
        by the choice indices leading to each: each a candidate laid out
        inside the route of the choice before it; None when one is not,
        and the chain is an ordinary decision."""
        out: dict[tuple[int, ...], dict[str, Any]] = {}
        for prefix, menu in record.condition.nested_menus():
            holder = out[prefix[:-1]] if len(prefix) > 1 else followed
            inner = next((c for c in reversed(result.branch_candidates)
                          if c["record"] is menu), None)
            kept = holder.get("kept") or []
            if inner is None or prefix[-1] not in kept:
                return None
            _label, start, end = holder["route_spans"][
                kept.index(prefix[-1])]
            if not start <= inner["after_idx"] <= end:
                return None
            out[prefix] = inner
        return out

    def follows_menu(ms: dict[str, Any]) -> None:
        """A chain following a decision (followed_for) leaves out the
        absent `else` such a decision passes, unless that ends the story
        or reads lines of its own (docs/plan.md Phase 69 item 5c); else the
        chain is an ordinary decision, every arm a route."""
        followed = followed_for(ms["record"])
        if followed is None:
            return
        nested = nested_for(ms["record"], followed)
        if nested is None:
            return
        ms["follows"] = followed
        ms["follows_nested"] = nested
        if not ms["outcome"].get("leftover_stays"):
            ms["drop"] = {k for k, drop in enumerate(
                ms["record"].condition.drop_when_following) if drop}

    def end_route(ms: dict[str, Any]) -> None:
        """Close the route block (or shared span) before the boundary
        just reached."""
        way = way_ending(ms)
        if way is None:
            return
        spans = ms.get("spans")
        has_item = len(result.items) > (spans[-1][1] if spans
                                        else ms["starts"][-1])
        # A nested decision ending the route or span, no item since: its
        # routes going on pass the cues waiting (item 9o2i; those of one in
        # a span, docs/plan.md Phase 69 item 8c), unless the CLI withdraws
        # a decision they pass through (9o2l).
        got = route_exits.get(len(result.items) - 1) if has_item else None
        exits, through = got or ([], [])
        copy = cues.route_end(result.items[-1] if has_item else None,
                              keep_state=not spans,
                              exits=[result.items[i] for i in exits])
        if copy is not None:
            copy.through = through
        ms["end_sounds"][way] = cues.playing()

    def drop_covered_end(ms: dict[str, Any], was_fresh: bool,
                         by_with: str | None) -> _Pending | None:
        """At the end of a route or shared span of menu region ``ms``: a
        sprite change since its last interaction over the picture the
        reader saw then (``over_seen``) is no item when what it goes on to
        (the join, or a shared span) opens on a `scene` before anything
        waits (opens_on_scene), as flush_covered drops one in a route
        (docs/plan.md Phase 65 item 13d): Ren'Py draws it with the scene
        at once, on every way in alike. The route ends on its last item.
        Kept: a route or span with no other item (a route needs one), a
        change with a transition of its own (the scene is every way in's,
        so it cannot take one way's), and one ending anywhere else (back
        to a menu, at an enclosing decision's join, a scene between
        storylines, the story's end, or a menu kept linear, whose routes
        are read in a row). A picture only a `with` showed (``by_with``,
        where it was) goes the same way when its `with` was `None`, and
        is an item moving on after its transition otherwise
        (docs/plan.md Phase 66 item 2). The same where what it goes on to
        opens on a `show` of a picture covering the screen
        (covering_show; item 2b), except that the change stays the
        route's end picture, which that `show` builds on (``covered_end``,
        never an item): returned, for the join to keep it pending. So too
        before a `scene` with a `with` clause that a `hide` or `show`
        comes before (docs/plan.md Phase 67 item 2), as that clause's
        `with None` shows what they make of the change. Where what it
        goes on to shows no picture of its own first, opening on a line
        or a statement with a `with` clause, the change is an item
        moving on (goes_on_over; Phase 67 item 3). A route going on to a
        shared span ends there, wherever the span's decision's join goes
        on (its `link`)."""
        nonlocal pending
        if pending is None or pending.consumed or pending.quiet:
            return None
        if by_with is None and pending.through is not None \
                and pending.transition is None:
            # A black picture shown with no `with` after a dissolve or
            # fade to black (``through``): the screen is still the black
            # that `with` left, on screen only for its transition, as one
            # it showed itself (docs/plan.md Phase 67 item 4). The join
            # is every way in's, so the fade cannot go on into its item:
            # the black is an item moving on after it.
            by_with = black_with(pending)
        if by_with is None and (not was_fresh or not pending.over_seen
                                or pending.transition is not None):
            return None
        outcome = ms.get("outcome") or {}
        if (ms.get("reject") or ms["record"].parse_reason
                or outcome.get("linear")
                or outcome.get("join_span") is not None):
            return None
        if ms.get("spans"):
            key, start = ms["spans"][-1]
            span = next((s for s in outcome.get("shared") or ()
                         if s["key"] == key), None)
            if span is None or span.get("between"):
                return None
            onward = span.get("then")
            reaches = span.get("result") == "continue"
        elif ms["starts"]:
            k, start = len(ms["starts"]) - 1, ms["starts"][-1]
            if (outcome.get("return_to") or {}).get(k) is not None:
                return None
            onward = (outcome.get("then") or {}).get(k)
            results = outcome.get("results") or []
            reaches = k < len(results) and results[k] == "continue"
        else:
            return None
        if len(result.items) <= start:
            return None
        if onward is not None:
            # A shared span it goes on to opens where the route ends,
            # wherever that span's decision's join goes on (docs/plan.md
            # Phase 67 item 3: before, a decision whose join went on at an
            # enclosing decision's, its `link`, kept every route's change).
            between = any(s["key"] == onward and s.get("between")
                          for s in outcome.get("shared") or ())
            covered = None if between else span_opens_scene.get(onward)
            show = None if between else span_opens_show.get(onward)
            begin = None if between else span_starts.get(onward)
        elif outcome.get("link") or not reaches:
            return None
        else:
            covered = ms["join_opens_scene"]
            show = ms["join_opens_show"]
            begin = ms["join_start"]
        if not covered and (show is None or not covering_show(ms, *show)):
            opening = opens_on_wait(begin) if begin is not None else None
            if opening is not None:
                goes_on_over(*opening, was_fresh, by_with)
            return None
        if by_with is not None and (
                shown_seconds(pending) > 0
                or pending.through is not None):
            pending.timed = by_with
            return None
        if covered and covered[1] and covered[0].transition is not None \
                and resolve_transition(covered[0].transition,
                                       defines).transition is not None:
            # A `hide` or `show` before the `scene`, whose clause's `with
            # None` takes the screen they make as its transition's first
            # frame (docs/plan.md Phase 67 item 2): they build on this
            # change, which stays the route's end picture
            # (``covered_end``, never an item), so a sprite it hid does
            # not come back there.
            if pending.through is None:
                if by_with is not None:
                    result.transitions.unshown += 1
                pending.covered_end = True
                return pending
        if covered:
            if by_with is not None:
                result.transitions.unshown += 1
            pending = None
            return None
        if pending.through is not None:
            # A fade from black dropped before it is this way in's only.
            return None
        if by_with is not None:
            result.transitions.unshown += 1
        pending.covered_end = True
        return pending

    def goes_on_over(kind: str, event: Event, was_fresh: bool,
                     by_with: str | None) -> None:
        """A route's last change (drop_covered_end), before a join or
        shared span opening on ``event`` (opens_on_wait), which shows no
        picture of its own over it (docs/plan.md Phase 67 item 3). A
        statement with a `with` clause (``kind`` "clause"): its `with
        None` takes the change as the transition's first frame, an item
        moving on at once (``with_none``, as at_with_none marks one in a
        route); one a `with` showed is on screen for that transition,
        an item moving on after it (``timed``, Phase 66 item 2). A line
        (``kind`` "line"): Ren'Py says it over the change, so the item
        moves on to it at once, or after its own transition
        (says_over), where the line is a `text` item drawn over each
        way in's picture; where the line shows a picture of its own on
        some way in, the item stays a stop. A clause that draws no old
        screen (a punch, a move, a cut) leaves it as before."""
        if kind == "line":
            line_over.append((pending, event.source,
                              folded_seconds(pending) if by_with is not None
                              else 0.0))
            return
        expr = event.transition if event.kind == "visual" else event.name
        if resolve_transition(expr or "None", defines).transition is None:
            return
        if by_with is not None:
            if shown_seconds(pending) > 0 or pending.through is not None:
                pending.timed = by_with
            return
        if not was_fresh or (on_screen is not None and screen_key(
                pending) == screen_key(on_screen)):
            return
        pending.with_none = event.source
        pending.unseen = False

    def says_over() -> None:
        """Each route's last change that a join's or shared span's first
        line is said over (goes_on_over), once the walk is done: an item
        moving on at once, or after the transition a `with` showed it by
        (`moveOn`), where that line is a `text` item with no sprites of
        its own, drawn over the picture the reader's way in left
        (docs/plan.md Phase 67 item 3). Where the line shows a picture
        of its own (one where the walk first read a shared span, say),
        the ways in disagree, and the change stays a stop."""
        if not line_over:
            return
        at = {id(record): k for k, record in enumerate(result.items)}
        for pend, line_source, seconds in line_over:
            record = pend.emitted
            if record is None or id(record) not in at or record.skipped \
                    or record.item.get("text") or "moveOn" in record.item:
                continue
            line = next((r for r in result.items[at[id(record)] + 1:]
                         if r.source == line_source), None)
            if line is None or line.item.get("type") != "text" \
                    or "layers" in line.item:
                continue
            record.item["moveOn"] = seconds
            record.notes.append(
                f"its route's last change, with nothing waiting before the "
                f"line at {line_source} where the route goes on: Ren'Py "
                "says the line over it, so it moves on "
                + (f"by itself after {seconds:g} s, its transition"
                   if seconds else "at once"))

    def covering_show(ms: dict[str, Any], event: Event,
                      shown: dict[str, list[Event]]) -> bool:
        """Whether the `show` ``event`` that the join or shared span a
        route of menu region ``ms`` goes on to opens on (opens_on_show)
        draws, on every way in, a picture of its own covering the whole
        screen, which an image item shows whatever the reader's route
        (docs/plan.md Phase 66 item 2b): an opaque still at least the
        stage's size, with no motion of its own, of the tag of the
        scene's picture the route leaves (sprite_picture keeps that
        picture's sprites), or of a tag no way in shows as a sprite
        (``shown``, the `show`s in the region by tag, unless each draws
        a full-screen picture of its own, own_cover, and the pictures at
        its menu), which covers the scene as a `scene` would.
        Not one the converter would draw as a sprite over each route's own
        picture, resolved on the reader's path: dropping the route's last
        change there would show the picture before it."""
        name = event.name or ""
        tag = event.tag or name.split()[0]
        if layer_of(pending, tag) is not None or layered_for(name) \
                is not None or group_of(name) is not None:
            return False
        got = lookup(name)
        if got.kind != "picture" or got.found[0] != "image" \
                or image_block(got) is not None:
            return False
        info = probe(got.found[2], got.found[3])
        if info is None or not info.opaque \
                or not covers(info, pending, None):
            return False
        if pending.tag == tag:
            return covers(info, None, None)
        if not covers_now(info, None, [pending], None):
            # Measured as the join's `show` is (sprite_picture), against
            # the game's size, none known covering nothing (docs/plan.md
            # Phase 66 item 2d).
            return False
        at_menu = ms["unknown"] if ms["unknown"] is not None \
            else [ms["screen"]]
        return all(own_cover(ev) for ev in shown.get(tag, ())) \
            and all(layer_of(p, tag) is None for p in at_menu)

    def own_cover(event: Event) -> bool:
        """Whether ``event``, a `show` on a way into a join, draws its tag
        as a picture of its own covering the screen, never a sprite: a
        plain name (plain_show) of an opaque still at least the game's
        size, with no motion of its own (covering_show; docs/plan.md
        Phase 67 item 3: before, any `show` of the tag on a way in kept
        the join's `show` of it from covering the others)."""
        if not plain_show(event) or game_area() is None:
            return False
        name = event.name or ""
        if layered_for(name) is not None or group_of(name) is not None:
            return False
        got = lookup(name)
        if got.kind != "picture" or got.found[0] != "image" \
                or image_block(got) is not None:
            return False
        info = probe(got.found[2], got.found[3])
        return info is not None and info.opaque \
            and covers(info, None, None)

    # Each `menu-lead` marker whose menu lays out a line of its own
    # between its `menu-open` and `menu-close` (a linear menu's lines read
    # in a row), by the marker's id: a decision a linear menu there holds
    # goes on at that line (menu_lead; item 9o3).
    open_leads: list[int | None] = []
    lead_id = None
    for _parsed, event in walk.events:
        if event.kind == "menu-lead":
            lead_id = id(event)
        elif event.kind == "menu-open":
            open_leads.append(lead_id)
            lead_id = None
        elif event.kind == "menu-close" and open_leads:
            open_leads.pop()
        elif event.kind == "dialogue":
            shows_line.update(k for k in open_leads if k is not None)

    def opens_on_scene(at: int) -> tuple[Event, bool] | None:
        """Whether the story after walk event ``at`` (a `menu-close` or
        `shared-open`) shows a new scene, a `scene` of the scene's layer,
        at the next statement that waits: only labels, audio, `nvl clear`,
        code, `with None`, a `hide` and a `show` with no `with` before it,
        which that `scene` covers (drop_covered_end; docs/plan.md Phase 65
        item 13d, Phase 66 item 2). That `scene`'s event, and whether a
        `hide` or `show` came before it (its clause's `with None` takes
        the screen those changes make of the route's as its transition's
        start, Phase 67 item 2); None when it opens on none."""
        changed = False
        for k in range(at + 1, len(walk.events)):
            ev = walk.events[k][1]
            if ev.kind in ("label", "audio", "set", "assign", "nvl-clear",
                           "hide") or (ev.kind == "with" and (
                               ev.name or "None") == "None"):
                changed = changed or ev.kind == "hide"
                continue
            if ev.kind != "visual":
                return None
            if ev.scene and ev.onlayer in (None, "master"):
                return ev, changed
            if ev.transition is not None:
                return None
            changed = True
        return None

    def plain_show(ev: Event) -> bool:
        """Whether ``ev`` is a `show` of a plain name on the scene's
        layer, with no `at`, ATL, `behind` or `zorder`, which
        covering_show reads."""
        return ev.kind == "visual" and not ev.scene and not ev.bare \
            and bool(ev.name) and "[" not in (ev.name or "") \
            and ev.asset is None and not ev.at and ev.atl is None \
            and not ev.behind and ev.zorder is None \
            and ev.onlayer in (None, "master")

    def opens_on_show(at: int) -> Event | None:
        """The `show` the story after walk event ``at`` (a `menu-close` or
        `shared-open`) opens on, on the scene's layer before anything
        waits, as opens_on_scene passes over (only labels, audio, `nvl
        clear`, code and `hide`s with no `with` before it): a plain name
        (plain_show), which covering_show reads (drop_covered_end;
        docs/plan.md Phase 66 item 2b). A `hide` before it builds on what
        each way in left, which the `show` then covers: a join hiding one
        way in's picture before showing its own (docs/plan.md Phase 67
        item 3). Else None."""
        for k in range(at + 1, len(walk.events)):
            ev = walk.events[k][1]
            if ev.kind in ("label", "audio", "set", "assign", "nvl-clear",
                           "hide"):
                continue
            return ev if plain_show(ev) else None
        return None

    def opens_on_wait(at: int) -> tuple[str, Event] | None:
        """What the story after walk event ``at`` (a `menu-close` or
        `shared-open`) opens on, past only labels, audio, `nvl clear`
        and code (drop_covered_end; docs/plan.md Phase 67 item 3):
        ``("clause", event)``, a statement with a `with` clause on the
        scene's layer (a `show` or `scene` with one, or the `with None`
        of a `hide`'s, ``event`` the `with` after it), whose `with None`
        takes the screen a route left as its transition's start;
        ``("line", event)``, a line, which Ren'Py says over that screen;
        else None."""
        for k in range(at + 1, len(walk.events)):
            ev = walk.events[k][1]
            if ev.kind in ("label", "audio", "set", "assign", "nvl-clear"):
                continue
            if ev.kind == "visual" and ev.transition is not None \
                    and ev.onlayer in (None, "master"):
                return "clause", ev
            if hide_clause(k, ev) and k + 2 < len(walk.events) \
                    and walk.events[k + 1][1].kind == "hide" \
                    and walk.events[k + 2][1].kind == "with":
                return "clause", walk.events[k + 2][1]
            if ev.kind == "dialogue" and ev.transition is None \
                    and not is_extend(ev):
                return "line", ev
            return None
        return None

    def hidden_ahead(tag: str | None) -> bool:
        """Whether a `hide` of ``tag`` may come on the path from the walk
        event being walked (put_under's covering picture over each
        reader's route's own, docs/plan.md Phase 67 item 8): one comes
        before a `scene` clears the layer and before the path ends (a
        route's end, a join, a shared span, a file's end), or a menu
        comes first, whose routes may hide it. One a `scene` replaces, or
        still shown where its path ends, is not hidden on it, so its items
        carry on as any."""
        if tag is None:
            return False
        for _parsed, ev in walk.events[at_index + 1:]:
            if ev.kind == "visual" and ev.scene \
                    and ev.onlayer in (None, "master"):
                return False
            if ev.kind == "hide" and ev.onlayer in (None, "master") \
                    and (ev.name or "").split()[:1] == [tag]:
                return True
            if ev.kind == "menu-open":
                return True
            if ev.kind in ("choice-open", "menu-close", "shared-open",
                           "path-end", "flush"):
                return False
        return False

    def shown_tags(start: int, end: int) -> dict[str, list[Event]]:
        """The tags a `show` among walk events ``start`` to ``end`` names,
        which may draw a sprite on a way into a join (covering_show), each
        with those `show`s."""
        tags: dict[str, list[Event]] = {}
        for _parsed, ev in walk.events[start:end]:
            if ev.kind == "visual" and not ev.scene:
                tags.setdefault(ev.tag or (ev.name or "").split(" ", 1)[0],
                                []).append(ev)
        return tags

    # Whether each menu's join opens on a `scene` (opens_on_scene), or the
    # `show` it opens on (opens_on_show) and the tags its region shows, by
    # its `menu-open` event's index in the walk, and each shared span, by
    # its key; and where each starts, its `menu-close` or `shared-open`
    # event's index, for what it opens on (opens_on_wait).
    join_opens_scene: dict[int, tuple[Event, bool] | None] = {}
    span_opens_scene: dict[str, tuple[Event, bool] | None] = {}
    join_opens_show: dict[int, tuple[Event, dict[str, list[Event]]]] = {}
    span_opens_show: dict[str, tuple[Event, dict[str, list[Event]]]] = {}
    join_starts: dict[int, int] = {}
    span_starts: dict[str, int] = {}
    # Each route's last change a join's or span's first line is said over
    # (goes_on_over): its picture, the line's source and the seconds it
    # moves on after (says_over).
    line_over: list[tuple[_Pending, str, float]] = []
    opened: list[int] = []
    for index, (_parsed, event) in enumerate(walk.events):
        if event.kind == "menu-open":
            opened.append(index)
        elif event.kind == "menu-close" and opened:
            begun = opened.pop()
            join_starts[begun] = index
            join_opens_scene[begun] = opens_on_scene(index)
            show = opens_on_show(index)
            if show is not None:
                join_opens_show[begun] = (show, shown_tags(begun, index))
        elif event.kind == "shared-open":
            span_starts[event.name or ""] = index
            span_opens_scene[event.name or ""] = opens_on_scene(index)
            show = opens_on_show(index)
            if show is not None:
                span_opens_show[event.name or ""] = (show, shown_tags(
                    opened[-1] if opened else 0, index))

    def follows(text: str, shown: str) -> str:
        """How ``text`` fills, shown as ``shown`` at the visual at
        ``at_index``, at every line while its picture may still show, up
        to the next `scene` or picture of its tag (docs/plan.md Phase 60
        items 9q2 and 9q3): Ren'Py fills an image's `[name]` again at
        each line. STEADY: as ``shown`` throughout; CHANGES: to other
        values the converter knows, each its own picture from its line
        on (``live_until`` the index where the picture stops showing);
        UNKNOWN: to one it does not know, or at an `extend`, which
        continues a line one item shows."""
        nonlocal live_until
        events = walk.events
        tag = (event.name or "").split(" ", 1)[0]
        how, last = STEADY, shown
        end = min(len(events), at_index + 1 + _STEADY_MAX)
        for k in range(at_index + 1, end):
            ev = events[k][1]
            if ev.kind == "flush" or (ev.kind == "visual" and (
                    ev.scene or (ev.name or "").split(" ", 1)[0] == tag)):
                end = k
                break
            if ev.kind != "dialogue":
                continue
            scope = result.values.at(ev)
            if scope is None:
                continue
            got = scope.fill(text)
            if got.kept or (got.text != last and is_extend(ev)):
                return UNKNOWN
            if got.text != shown:
                how = CHANGES
            last = got.text
        if how == CHANGES:
            live_until = end
        return how

    def hide_clause(at_index: int, event: Event) -> bool:
        """Whether walk event ``at_index``, ``event``, is the `with None`
        the parser puts before a `hide` with a `with` clause (`hide x with
        t` is `with None`, `hide x`, `with t`), an `interact` with no text
        right before its `hide`, or before the `with` of a `hide` the walk
        has no event for (`hide screen x with t`). Ren'Py's `with None`
        waits for nothing,
        so a picture only a `with` showed before it is still shown only by
        that `with` (``by_with``; docs/plan.md Phase 66 items 2 and 4b):
        `show black with dissolve`, `hide black with dissolve` dips to
        black and back with no stop on black."""
        if event.kind != "interact" or event.text \
                or at_index + 1 >= len(walk.events):
            return False
        after = walk.events[at_index + 1][1]
        return after.kind in ("hide", "with") \
            and after.source == event.source

    def reshow(at_index: int, event: Event
               ) -> tuple[_Pending, FileParse, Event] | None:
        """The picture on screen again, when a value its name fills has
        changed by the line ``event`` (item 9q3): (the picture, and the
        parse and copy of its `scene`/`show` for the walk to read again
        with the values at the line), else None."""
        current = picture_now()
        live = current.live if current is not None else None
        if live is None or at_index >= live.until:
            return None
        scope = result.values.at(event)
        if scope is None:
            return None
        now = tuple(scope.fill(text) for text, _shown in live.fields)
        values = tuple(f.text for f in now)
        if any(f.kept for f in now) or values in live.tried or all(
                f.text == shown for f, (_t, shown) in zip(now, live.fields)):
            return None
        again = replace(live.event, transition=None)
        reshown[id(again)] = scope
        current.superseded = current is pending and not current.consumed
        live.tried.add(values)
        return current, live.parsed, again

    def under_cover_target(event: Event) -> tuple[_Pending,
                                                  _Pending] | None:
        """For a `show` of a tag Ren'Py's master layer holds under a
        covering picture (docs/plan.md Phase 67 item 8): the picture on
        screen and the screen under it (a level of its ``under`` chain)
        the `show` changes, unseen until the cover goes; else None, the
        `show` drawn on the screen as any is. Ren'Py's scene list keeps
        a tag shown again in its place (renpy/display/scenelists.py,
        `find_index`) unless a new `zorder` moves it; a new tag goes on
        top of its `zorder` unless `behind` names a tag of that `zorder`
        under it, the lowest such, which it goes just under. None after a
        visual that resolves nowhere (``stale``), which may have been a
        `scene` clearing the layer."""
        if event.kind != "visual" or event.scene or event.bare \
                or event.onlayer not in (None, "master") \
                or (event.asset is not None and event.tag is None) \
                or not picture_known() or stale is not None:
            # A visual that resolves nowhere stands in for the picture on
            # screen (``stale``): what Ren'Py's layer holds is unknown.
            return None
        current = picture_now()
        if current is None or current.under is None \
                or current.kind == "text":
            return None
        tag = event.tag or ((event.name or "").split() or [""])[0]
        if not tag or "[" in tag or tag == current.tag \
                or layer_of(current, tag) is not None:
            return None
        try:
            zorder = None if event.zorder is None \
                else zorder_of(event, None)
        except sprites.Unplaced:
            return None
        chain: list[_Pending] = []
        level: _Pending | None = current.under
        while level is not None:
            chain.append(level)
            level = level.under
        for level in chain:
            sprite = layer_of(level, tag)
            if level.tag == tag or sprite is not None:
                # Shown again: in its place, unless a `zorder` other than
                # its own moves it, over the cover unless below its own.
                own = sprite.zorder if sprite is not None \
                    else level.cover_zorder
                if zorder is not None and zorder != own \
                        and zorder >= current.cover_zorder:
                    return None
                return current, level
        new_zorder = 0 if zorder is None else zorder
        if new_zorder < current.cover_zorder:
            # A new tag of a `zorder` below the cover's (one shown with
            # its own `zorder`, such as `show black zorder 5`) goes under
            # it, over what is there.
            return current, chain[0]
        if not event.behind:
            return None
        # A new tag `behind` one under the cover: the lowest of its
        # `zorder` (Ren'Py's list from the bottom), a picture's tag under
        # that picture, a sprite's in its own screen.
        for level in reversed(chain):
            if level.tag in event.behind \
                    and level.cover_zorder == new_zorder:
                below = level.under
                return (current, below) if below is not None else None
            if any(s.tag in event.behind and s.zorder == new_zorder
                   for s in level.layers):
                return current, level
        if current.tag in event.behind \
                and current.cover_zorder == new_zorder:
            return current, chain[0]
        return None

    def with_level(top: _Pending, target: _Pending,
                   new: _Pending) -> _Pending:
        """The screen under ``top`` (``_Pending.under``) with the level
        ``target`` replaced by ``new``, each level above it a copy, as the
        ones there may be any item's or route's."""
        above: list[_Pending] = []
        level = top.under
        while level is not target and level is not None:
            above.append(level)
            level = level.under
        below = new
        for level in reversed(above):
            again = shallow_copy(level)
            again.notes = list(level.notes)
            again.under = below
            below = again
        return below

    def shown_under(at_index: int, step: tuple[FileParse, Event],
                    cover: _Pending, target: _Pending
                    ) -> Iterable[tuple[int, tuple[FileParse, Event]]]:
        """Walk the `show` of ``step`` on ``target``, the screen under the
        covering picture ``cover`` that it changes (under_cover_target),
        as if that screen were on screen, then put the result back under
        the cover, the screen the reader sees the same (cover_changed;
        docs/plan.md Phase 67 item 8). A `with` clause is the `with None`,
        the statement and the `with` Ren'Py runs it as (renpy/parser.py):
        the transition draws the screen to itself."""
        nonlocal pending, fresh, stale, movie_shown
        parsed, event = step
        clause = event.transition
        if clause is not None:
            yield at_index, (parsed, Event("with", event.source,
                                           text="with None", name="None"))
            event = replace(event, transition=None)
            got = under_cover_target(event)
            if got is None:
                # The `with None` changed what is on screen: the `show`
                # is walked as any.
                yield at_index, (parsed, event)
                yield at_index, (parsed, Event("with", event.source,
                                               text=f"with {clause}",
                                               name=clause))
                return
            cover, target = got
        saved = (pending, fresh, stale, movie_shown)
        stand_in = shallow_copy(target)
        stand_in.notes = list(target.notes)
        stand_in.consumed = True
        pending = stand_in
        yield at_index, (parsed, event)
        new = pending
        pending, fresh, stale, movie_shown = saved
        if new is not None and new is not stand_in:
            new.consumed = False
            new.notes.append(
                f"changed under the picture {cover.name!r} by the `show` "
                f"at {event.source}, which covers it: unseen until it goes")
            cover_changed(cover, with_level(cover, target, new))
        if clause is not None:
            yield at_index, (parsed, Event("with", event.source,
                                           text=f"with {clause}",
                                           name=clause))

    def shown_events() -> Iterable[tuple[int, tuple[FileParse, Event]]]:
        """The walk's events, a `scene`/`show` read again before each line
        whose values change the picture on screen (item 9q3), and after a
        `scene`/`show` whose clause is a hold the parser did not read
        (``clause_hold``), that hold's `pause` event."""
        nonlocal clause_hold
        for at_index, step in enumerate(walk.events):
            event = step[1]
            if event.kind == "dialogue" and not is_extend(event):
                got = reshow(at_index, event)
                if got is not None:
                    old, parsed, again = got
                    before = pending
                    yield at_index, (parsed, again)
                    # Read again for its name, not run again: no hold.
                    clause_hold = None
                    if pending is not None and pending is not before:
                        if old.live is not None:
                            old.live.tried.clear()
                        if old.superseded and pending.transition is None:
                            # The show's transition, which no line showed.
                            pending.transition = old.transition
                        pending.notes.append(
                            f"the picture of {again.source} again from "
                            "this line, as a value its name fills has "
                            "changed: Ren'Py fills an image's name at each "
                            "line")
                    else:
                        old.superseded = False
            under = under_cover_target(event)
            if under is not None:
                yield from shown_under(at_index, step, *under)
            else:
                yield at_index, step
            if clause_hold is not None:
                # The hold of the clause of the visual just walked, a
                # timed pause after it (docs/plan.md Phase 67 item 6).
                held, clause_hold = clause_hold, None
                yield at_index, (step[0], Event(
                    "pause", event.source, text=f"with {event.transition}",
                    name=event.transition, delay=format(held, "f")))

    try:
        for at_index, (parsed, event) in shown_events():
            live_fields = None
            at = result.values.at(event)
            if at is None:
                at = reshown.pop(id(event), None)
            if at is not None:
                scope_now = at
            elif event.kind in ("menu-lead", "menu-open", "choice-open") \
                    and (event.name or "").split(":")[0].isdigit():
                # A menu's caption and choices show its own values.
                scope_now = result.values.at_menu(
                    parsed.menus[int(event.name.split(":")[0])])
            if event.kind == "flush":
                # A file's end, in a file-order walk.
                flush_bare()
                continue
            check_limit()
            if clause_shake is not None:
                # A clause's shake, once its statement's replaced pictures
                # are emitted (docs/plan.md Phase 65 item 12).
                pending_shake, clause_shake = clause_shake, None
            if snap_next:
                shown_before, snap_next = picture_now(), False
            if menu_stack and menu_stack[-1].get("suppress") \
                    and event.kind not in ("choice-open", "menu-close"):
                # The absent `else` a following decision leaves out
                # (Phase 60 item 6): its one line, never shown; kept as a
                # route when no other arm reaches the join to pass to.
                top = menu_stack[-1]
                if (event.outcome or {}).get("others_join", True):
                    continue
                top["suppress"] = False
                top["drop"].discard(len(top["starts"]) - 1)
            if event.kind == "wait":
                # A screen Ren'Py waits on (docs/plan.md Phase 65 item
                # 13b): it shows the change before it, which a new picture
                # then replaces as any shown one (flush_covered keeps it).
                if pending is not None:
                    pending.over_seen = False
                    pending.by_with = None
                    pending.with_none = None
                # Nothing changed since it (docs/plan.md Phase 67 item 2:
                # a picture it showed is no change a covering one drops).
                fresh = False
                continue
            if event.kind == "menu-lead":
                lead_outcomes[(id(parsed), event.name)] = event.outcome
                event = menu_lead(parsed, event)
                if event is None:
                    continue
            if event.kind == "route-lead":
                if not route_needs_lead():
                    continue
                # The enclosing route's choice text, as a line (Phase 60
                # item 8c): the nested decision hangs off it.
                event = Event("dialogue", event.source, text=event.text,
                              from_strings=event.from_strings,
                              arm=event.arm)
            if event.kind == "dialogue" and event.transition is not None:
                # A say statement's `with`: Ren'Py runs it at the line's own
                # interaction (its say_menu_with), as `renpy.transition`
                # (docs/plan.md Phase 65 item 12).
                deferred = read_transition(parsed, event.source,
                                           event.transition)
            # Whether nothing waited since the last change, or since a
            # `with` showed it, as a route ends here (drop_covered_end).
            ended_fresh = fresh
            ended_by_with = pending.by_with if pending is not None \
                and not pending.consumed else None
            ended_extra = with_extra
            if still_extra and picture_now() is still_for:
                ended_extra = round(ended_extra + still_extra, 6)
            ended_interacted = interacted
            if event.kind in ("dialogue", "interact", "pause", "menu-open",
                              "choice-open", "menu-close",
                              "stop-movie", "path-end", "shared-open"):
                if deferred is not None and event.kind in (
                        "dialogue", "interact", "pause", "menu-open"):
                    # A transition waiting for this interaction.
                    give_transition(deferred, pending, fresh, parsed,
                                    event.source, shown_so_far())
                deferred = None
                if event.kind not in ("dialogue", "interact", "pause"):
                    # A shake before a decision's marker reaches no item
                    # (a route's first item is no place for it).
                    pending_shake = None
                fresh = False
                if event.kind in ("dialogue", "interact", "pause"):
                    interacted = True
                after = walk.events[at_index + 2][1] \
                    if at_index + 2 < len(walk.events) else None
                if hide_clause(at_index, event) \
                        and walk.events[at_index + 1][1].kind == "hide" \
                        and after is not None \
                        and after.kind in ("with", "pause") \
                        and at_with_none(event.source, ended_fresh, (
                            after.kind == "with" and resolve_transition(
                                after.name or "None",
                                defines).transition is not None)):
                    # The `with None` of a `hide`'s clause (docs/plan.md
                    # Phase 67 item 2) shows the change since the last
                    # wait nowhere (item 2b): the `hide` builds on it as
                    # on any change not yet shown.
                    fresh = ended_fresh
                    shown_before = picture_now()
                    continue
                if pending is not None:
                    # A solid colour this shows is an item (item 9n3).
                    pending.unseen = False
                    if not hide_clause(at_index, event):
                        pending.by_with = None
                        pending.with_none = None
                if not hide_clause(at_index, event):
                    with_extra = 0.0
                still_extra, still_for = 0.0, None
                shown_before = picture_now()
            if event.kind == "with":
                got = read_transition(parsed, event.source,
                                      event.name or "None")
                if event.deferred or got.deferred:
                    # `renpy.transition` or a layer dict: at the next
                    # interaction, which this is not.
                    deferred = got
                    continue
                if pending is not None and (event.name or "None") != "None":
                    pending.unseen = False
                # What the `with`s before this one showed, which a shake
                # it runs comes after (item 10).
                with_lead = shown_so_far()
                held_by_with = pending.by_with if pending is not None \
                    and not pending.consumed else None
                if pending is not None and not pending.consumed:
                    if got.hold is not None:
                        # A `Pause` holds it: a timed pause (docs/plan.md
                        # Phase 66 item 3).
                        pending.by_with = None
                    elif fresh and got.move is None and (
                            got.transition is not None or got.cut == "None"):
                        # Shown at this `with` only (item 2).
                        pending.by_with = event.source
                # With no picture change since the last interaction, a
                # transition other than a fade draws the screen to itself,
                # nothing to see, but Ren'Py's `with` still waits for it
                # (docs/plan.md Phase 67 item 6): `show a with dissolve`,
                # `with dissolve` shows a for 1 s. A fade dips the screen
                # (give_transition, flash_repeat).
                still = 0.0 if fresh or dips(got.transition) else round(
                    got.waits - got.waits_beyond, 6)
                give_transition(got, pending, fresh, parsed, event.source,
                                with_lead)
                with_extra = round(with_extra + got.waits_beyond, 6)
                if still:
                    held = picture_now()
                    if held is not still_for:
                        still_extra, still_for = 0.0, held
                    still_extra = round(still_extra + still, 6)
                if pending is not None and not pending.consumed \
                        and pending.by_with is not None:
                    # What Ren'Py waits for beyond the transitions while
                    # only `with`s show it (docs/plan.md Phase 66 item 5c),
                    # and a `with` drawing it to itself (item 6): from the
                    # `with` that showed it on.
                    waited = round(got.waits_beyond + still, 6)
                    pending.with_extra = waited \
                        if pending.by_with == event.source else round(
                            pending.with_extra + waited, 6)
                deferred = None
                fresh = False
                shown_before = picture_now()
                if got.hold is not None:
                    hold_for(got.hold, event.source, False, held_by_with,
                             round(with_extra + (
                                 still_extra if picture_now() is still_for
                                 else 0.0), 6))
                    with_extra = 0.0
                    still_extra, still_for = 0.0, None
                continue
            if event.kind == "visual":
                # A `with` clause: `with None`, the statement, then
                # the clause's `with`, so the visual takes it and the
                # changes before it are settled.
                was_fresh = fresh
                clause = (read_transition(parsed, event.source,
                                          event.transition)
                          if event.transition is not None else None)
                if clause is not None and clause.hold is not None \
                        and not clause.deferred and clause.transition is None \
                        and clause.shake is None and clause.move is None:
                    # A hold the parser did not read as one (a `define`d
                    # `Pause`, a chain of `Pause`s alone: docs/plan.md
                    # Phase 67 item 6): as add_visual makes a literal
                    # `Pause(N)` clause, the picture shows at once, with no
                    # transition, and the hold after it is a timed pause
                    # (shown_events, clause_hold).
                    clause_hold, clause = clause.hold, None
                if clause is not None:
                    # The clause's `with None` is an interaction.
                    shown_before = picture_now()
                if clause is not None and event.onlayer in (None, "master"):
                    # It takes the screen as the transition's start
                    # (docs/plan.md Phase 67 item 2).
                    at_with_none(event.source, was_fresh,
                                 clause.transition is not None)
                if clause is not None:
                    clause_at = (parsed, event.source)
                    snap_next = True
                    if clause.shake is not None:
                        clause_shake = dict(clause.shake)
                    if not clause.deferred:
                        with_extra = clause.waits_beyond
                fresh = clause is None
                if event.onlayer not in (None, "master"):
                    # Another layer than the scene's (docs/plan.md Phase
                    # 64 item 9): the picture stays.
                    sprite_left_out(parsed, event, "other layer", (
                        f"shown on the layer {event.onlayer!r}, not the "
                        "scene's (master)"))
                    fresh = was_fresh
                    continue
                name = event.name or "black"
                live_fields = []
                if "[" in name:
                    # A name with the values where it shows (item 9q),
                    # each change while it shows its own picture (item
                    # 9q3).
                    filled = scope_now.fill(name)
                    how = UNKNOWN if filled.kept \
                        else follows(name, filled.text)
                    if how != UNKNOWN:
                        if how == CHANGES:
                            live_fields.append((name, filled.text))
                        name = filled.text
                found_layered = (layered_for(name)
                                 if event.asset is None and not event.bare
                                 else None)
                if found_layered is not None:
                    # A layered image: a sprite of its chosen layers
                    # (docs/plan.md Phase 64 item 9), over a Movie
                    # image that stays (Phase 65 item 3).
                    if event.scene:
                        movie_shown = None
                    sprite_layered(parsed, event, name, found_layered,
                                   was_fresh, clause)
                    continue
                # `show expression "file"` shows the string as Ren'Py
                # reads a displayable (item 9n); a name, the image
                # Ren'Py's attribute choice picks (item 9n2).
                got = (displayable(event.asset, 0) if event.asset is not None
                       else bare_scene(event) if event.bare
                       else lookup(name))
                chosen = name
                if event.asset is None and got.kind == "none":
                    # No image of the exact name (Ren'Py's first pick).
                    alt = show_name(name, event.scene)
                    alt_got = lookup(alt) if alt != name else got
                    if alt_got.kind != "none":
                        chosen, got = alt, alt_got
                current = picture_now()
                if chosen != name and current is not None \
                        and current.name == chosen:
                    # `show eve` while `eve casual` shows: the picture
                    # stays.
                    fresh = False
                    continue
                group = group_of(chosen) if event.asset is None \
                    and not event.bare else None
                if group is not None and group_sprite(
                        parsed, event, chosen, group, was_fresh, clause):
                    # `contains` blocks of pictures: a layer holding
                    # layers (docs/plan.md Phase 65 item 8), over a Movie
                    # image that stays.
                    if event.scene:
                        movie_shown = None
                    continue
                # The image's own motion (docs/plan.md Phase 65 item 7).
                got = solid_still(got)
                image = image_block(got)
                replacing = not event.scene and current is not None \
                    and current.tag is not None and current.tag == (
                        event.tag or (chosen.split() or [None])[0])
                if got.kind == "movie":
                    # A Movie with no `play` file shows what its channel
                    # plays (item 9n2), nothing while it plays nothing.
                    shown_as = None if event.bare else (
                        event.tag or (chosen.split() or [None])[0])
                    playing = movie_files.get(got.found)
                    if playing is None:
                        fresh = False
                        movie_shown = (got.found, chosen, shown_as)
                        continue
                    pend = play_video(parsed, event.source, playing, chosen)
                    if pend is None:
                        fresh = False
                        movie_shown = (got.found, chosen, shown_as)
                        continue
                    pend.timing = dict(got.timing)
                    pend.notes[:0] = got.extra + [
                        f"Movie image {chosen!r} shows the {got.found!r} "
                        f"channel's video ({playing})"]
                    if movie_shown is not None \
                            and movie_shown[0] == got.found \
                            and current is not None \
                            and same_media(current, pend) and (
                                current.emitted is not None
                                or current.continues):
                        # Shown again over the channel's video a line
                        # showed: with no file of its own to replay, its
                        # channel plays on (docs/plan.md Phase 67 item 2g).
                        pend.continues = (
                            f"Movie image {chosen!r} shown again at "
                            f"{event.source} has no file of its own to "
                            f"play again, so its channel plays on")
                    keep_layers(parsed, event, chosen, pend, current)
                    picture_motion(parsed, event, chosen, pend, None,
                                   replacing, current)
                    put_under(event, pend, current)
                    flush_covered(pend, was_fresh, clause)
                    stale = None
                    pending = pend
                    movie_shown = (got.found, chosen, shown_as)
                    give_clause(clause)
                    continue
                # A sprite leaves a Movie image on screen (Phase 65 item
                # 3): what its channel plays next still shows under it.
                movie_under = movie_shown
                movie_shown = None
                faded = None
                solid = got.kind == "solid" and got.found is not None
                solid_spec: motion.Spec | None = None
                solid_why: motion.NotMotion | None = None
                if solid and (event.at or event.atl or image
                              or got.found[3] < 255):
                    # A solid colour over the picture with alpha or motion
                    # is a still of the colour as a layer (docs/plan.md
                    # Phase 65 item 7).
                    if solid_layer(parsed, event, name, got, image,
                                   was_fresh, clause):
                        movie_shown = movie_under
                        continue
                if solid and (event.at or event.atl or image):
                    try:
                        solid_spec = item_spec(event, None, image)
                    except motion.NotMotion as why:
                        solid_why = why
                    still_alpha = motion.still_alpha(solid_spec)
                    if still_alpha is not None:
                        # Still values only: the colour shown with its
                        # alpha, laid over black (item 9n5).
                        solid_spec = None
                        got, faded = faded_solid(event, got, still_alpha)
                if solid and event.atl is not None and solid_spec is None \
                        and faded is None and solid_why is not None:
                    got, faded = atl_alpha(parsed, event, name, got)
                if got.kind == "solid" and (
                        got.found is None
                        or (got.found[3] < 255 and not event.scene
                            and (pending is not None
                                 or on_screen is not None))):
                    # A colour the converter cannot show, or a translucent
                    # one shown over a picture, which a still cannot lay
                    # over it (item 9n3): the picture stays, its lines
                    # kept over it, reported. A `scene` clears to black,
                    # which a translucent colour is laid over.
                    fresh = False
                    why = (f"is a solid colour the converter cannot show "
                           f"({got.reason})" if got.found is None else
                           "is a translucent solid colour (#"
                           + "".join(f"{c:02x}" for c in got.found)
                           + (f", its ATL `alpha` ending at {faded:g}"
                              if faded is not None else "")
                           + "), which a still cannot lay over the "
                           "picture")
                    stale = (name, event.source, False, why)
                    parsed.reports.append(Report(
                        event.source, name, f"solid colour: {name!r} {why}; "
                        f"its lines {KEPT}"))
                    if solid_why is not None:
                        # A flash's motion the converter cannot read,
                        # which the colour's report does not name
                        # (docs/plan.md Phase 65 items 1 and 7).
                        report_not_motion(parsed, event, name, None,
                                          solid_why)
                    continue
                if got.kind == "unchanged":
                    # An ATL image showing no picture (a flash): the
                    # visual stays as it was (item 9n).
                    fresh = False
                    if name not in stand_ins:
                        stand_ins.add(name)
                        parsed.reports.append(Report(
                            event.source, name, got.notes[0]))
                    continue
                pend = target_pending(parsed, event.source, chosen, got)
                if pend is not None and chosen != name:
                    pend.notes.append(
                        f"picture {chosen!r} chosen by the attributes of "
                        f"`{'scene' if event.scene else 'show'} {name}`, "
                        "as Ren'Py chooses an image")
                if pend is not None and pend.translucent \
                        and not event.scene \
                        and (pending is not None or on_screen is not None):
                    # A frame list of solid colours, a translucent one
                    # among them, shown over a picture: an animated layer
                    # filling the stage (docs/plan.md Phase 65 item 8).
                    if frames_solid_layer(parsed, event, name, pend, image,
                                          was_fresh, clause):
                        movie_shown = movie_under
                        continue
                    # With a picture frame among them (item 9n5), as a
                    # translucent colour is (item 9n3): the picture stays.
                    fresh = False
                    why = ("is a frame list whose solid-colour frames "
                           + ", ".join(repr(r) for r in pend.translucent)
                           + " are translucent, which a still cannot lay "
                           "over the picture")
                    stale = (name, event.source, False, why)
                    parsed.reports.append(Report(
                        event.source, name, f"solid colour: {name!r} {why}; "
                        f"its lines {KEPT}"))
                    continue
                if pend is None or pend.unresolved:
                    # Item 9n: a visual that resolves nowhere leaves the
                    # picture on screen as it was, and its lines are kept
                    # over that one, reported (BUG 1 dropped them; it is
                    # still never shipped as a missing-file placeholder).
                    fresh = False
                    stale = (name, event.source, False, "resolves nowhere")
                    why = (pend.reason if pend is not None else got.reason)
                    parsed.reports.append(Report(
                        event.source, name,
                        f"unresolvedVisual: {why}; its lines {KEPT}"))
                    continue
                if got.notes and name not in stand_ins:
                    # A stand-in picture, reported once per image.
                    stand_ins.add(name)
                    parsed.reports.append(Report(event.source, name,
                                                 got.notes[0]))
                if not event.scene and pend.kind == "image" \
                        and pend.generated is None:
                    # A sprite over the scene (docs/plan.md Phase 64 item
                    # 9), or the scene's picture.
                    if sprite_picture(parsed, event, chosen, pend,
                                      was_fresh, clause, image):
                        movie_shown = movie_under
                        continue
                elif not event.scene and pend.kind == "animation" \
                        and animated_layer(parsed, event, chosen, pend,
                                           was_fresh, clause):
                    movie_shown = movie_under
                    continue
                # The scene's picture's motion (docs/plan.md Phase 65 item
                # 7), or the report of what is not drawn (item 1).
                if solid and pend.generated is not None:
                    if solid_spec is not None:
                        attach_motion(pend, solid_spec, event)
                    elif solid_why is not None:
                        report_not_motion(parsed, event, chosen, pend,
                                          solid_why)
                else:
                    picture_motion(parsed, event, chosen, pend, image,
                                   replacing, current)
                if pend.kind != "image":
                    keep_layers(parsed, event, chosen, pend, current)
                if pend.tag is None and not event.bare:
                    pend.tag = event.tag or (chosen.split() or [None])[0]
                put_under(event, pend, current)
                flush_covered(pend, was_fresh, clause)
                stale = None
                pending = pend
                if event.scene and first_scene is None \
                        and pend.kind == "image" and pend.generated is None:
                    # The stage a picture shown later covers where the
                    # game's size is unknown (game_area, which reads its
                    # size only then; docs/plan.md Phase 66 item 2d).
                    first_scene = pend
                if live_fields:
                    pend.live = _Live(parsed, event, live_fields, live_until)
                # A solid colour replaced before anything shows it is no
                # item (item 9n3).
                pending.unseen = pend.generated is not None and clause is None
                give_clause(clause)
            elif event.kind == "hide":
                # A sprite's layer goes (docs/plan.md Phase 64 item 9);
                # the scene's own tag takes its picture away, the sprites
                # left standing on black (Phase 65 item 4); any other hide
                # changes no picture the folder shows.
                was_fresh = fresh
                tag = (event.name or "").split()[0]
                if event.onlayer not in (None, "master"):
                    parsed.reports.append(Report(
                        event.source, event.text,
                        "hide skipped (visual unchanged)"))
                    continue
                if movie_shown is not None and movie_shown[2] == tag:
                    # A hidden Movie image shows nothing a `play movie`
                    # gives its channel after.
                    movie_shown = None
                # At a join whose routes left different pictures (item
                # 9r), each of them: the hide applies when it leaves every
                # one the same picture.
                candidates = pictures_now()
                if len(candidates) == 1 and picture_known() \
                        and candidates[0].tag == tag \
                        and candidates[0].under is None \
                        and candidates[0].under_routes is not None \
                        and layer_of(candidates[0], tag) is None:
                    hide_to_routes(parsed, event, candidates[0], was_fresh)
                    fresh = True
                    continue
                hidden = [hidden_picture(c, tag, event.source)
                          for c in candidates]
                if hidden == [None] and picture_known():
                    # An image under a covering picture (docs/plan.md
                    # Phase 66 item 4b): it goes from under it, the
                    # screen as it was.
                    under = without_tags(candidates[0].under, {tag},
                                         event.source)
                    if under is not candidates[0].under:
                        cover_changed(candidates[0], under)
                        continue
                if all(h is None for h in hidden):
                    parsed.reports.append(Report(
                        event.source, event.text,
                        "hide skipped (visual unchanged)"))
                    continue
                after = [h if h is not None else c
                         for c, h in zip(candidates, hidden)]
                if len({stack_key(a) for a in after}) > 1:
                    if len(candidates) > 1 and all(
                            h is None or screen_key(h)[:-1] == screen_key(
                                sprite_base(c))[:-1]
                            for c, h in zip(candidates, hidden)):
                        # Only sprites go, differently by route: a text
                        # item with the sprites over each route's own
                        # picture (docs/plan.md Phase 65 item 4b).
                        result.sprites_placed += 1
                        join_over(parsed, event, candidates, after,
                                  was_fresh, None)
                        fresh = True
                        continue
                    if all(c.tag == tag and c.under is not None
                           and layer_of(c, tag) is None
                           for c in candidates):
                        # Every route left this covering picture, over
                        # different screens (docs/plan.md Phase 67 item 8):
                        # each route's own items show it and carry on, so
                        # no item after it can show each route's screen
                        # under it. The last route's stands for all.
                        parsed.reports.append(Report(
                            event.source, event.text,
                            "covering picture's hide not shown exactly: "
                            "the routes meeting here left it over different "
                            "screens, which one item cannot show again; "
                            "every reader sees the screen the last route "
                            "left under it"))
                        result.transitions.revealed += 1
                        place_pending(hidden[-1], was_fresh, None)
                        fresh = True
                        continue
                    parsed.reports.append(Report(
                        event.source, event.text,
                        "hide not applied: the routes meeting here left "
                        "different pictures on screen, which it would "
                        "change differently"))
                    continue
                if any(c.tag == tag and c.under is not None
                       and layer_of(c, tag) is None for c in candidates):
                    # The picture a `show` drew it over shows again
                    # (docs/plan.md Phase 66 item 4b).
                    result.transitions.revealed += 1
                place_pending(next(h for h in hidden if h is not None),
                              was_fresh, None)
                fresh = True
            elif event.kind == "video" and event.cutscene is not None:
                # `renpy.movie_cutscene` (docs/plan.md Phase 61 item 14):
                # the movie plays full screen, then Ren'Py shows the scene
                # as it was. A video item that does not carry on, emitted
                # where it stands; the picture before it waits again for
                # the next line, as a route start's repeat does.
                was_fresh, fresh = fresh, False
                movie_files.pop("movie", None)
                pend = cutscene_pending(parsed, event)
                if pend is None:
                    continue
                back = picture_now()
                if was_fresh and pending is not None \
                        and not pending.consumed \
                        and pending.with_none is None \
                        and covered_unwaited(pending, colour=True):
                    # A change since the last wait, which the movie covers
                    # before anything shows it (docs/plan.md Phase 67 item
                    # 2b), a solid colour included (`scene black`, item
                    # 11c): no item before it; it is the scene Ren'Py shows
                    # again once the movie ends, waiting for the next line.
                    result.transitions.covered_unwaited += 1
                    pending.notes.append(
                        f"not shown before the renpy.movie_cutscene at "
                        f"{event.source}, which covers it before anything "
                        "waits: Ren'Py shows it once the movie ends")
                    pending.unseen = False
                    pending.after_cutscene = True
                    # Still a change no wait has shown: a picture of its
                    # own covering it before the next line drops it too.
                    fresh = True
                elif pending is not None:
                    # The picture waiting shows before the movie, as a
                    # picture replaced before a line does, a solid colour
                    # included (item 9n3); a repeat no line took yet (a
                    # route start's) waits on for the line after it.
                    pending.unseen = False
                    if pending.consumed or not pending.drops_bare:
                        flush_bare(replaced=True)
                kept = on_screen
                emit_media(pend, speaker=None, text=None)
                on_screen = kept
                assert pend.emitted is not None
                pend.emitted.stops_music = event.cutscene.stop_music
                last_line = None
                if pending is None and back is not None:
                    pending = back.repeat(event.source, (
                        "repeats the picture on screen before the "
                        f"renpy.movie_cutscene at {event.source}: Ren'Py "
                        "shows it again once the movie ends"))
                    pending.after_cutscene = True
                    # A change no wait has shown yet, as the picture the
                    # movie covered is (item 2b): a menu straight after
                    # shows over it at once, and a bare `with` runs to it
                    # (docs/plan.md Phase 67 item 2c).
                    fresh = True
            elif event.kind == "video":
                movie_shown = None
                pend = play_video(parsed, event.source, event.asset,
                                  Path(event.asset or "movie").stem)
                if pend is None:
                    fresh = False
                    continue
                # Full screen, it covers a change since the last wait
                # before anything shows it, as a picture of its own does
                # (docs/plan.md Phase 67 item 2b).
                flush_covered(pend, fresh)
                fresh = True
                stale = None
                pending = pend
            elif event.kind == "audio" and movie_channels \
                    and (movie := cues.movie_play(event)) is not None \
                    and movie[0] in movie_channels:
                # `play movie "f"`: what a Movie image of the channel shows
                # (item 9n2), at once when one is on screen.
                channel, playing = movie
                if playing is None:
                    movie_files.pop(channel, None)
                    continue
                movie_files[channel] = playing
                if movie_shown is None or movie_shown[0] != channel:
                    continue
                was = picture_now()
                pend = play_video(parsed, event.source, playing,
                                  movie_shown[1])
                if pend is None:
                    fresh = False
                    continue
                # The tag it was shown as, `show x as t`'s `t` (Phase 65
                # item 3c).
                pend.tag = movie_shown[2]
                if was is not None and (
                        was.name == movie_shown[1]
                        or (was.tag is not None and was.tag == pend.tag
                            and layer_of(was, pend.tag) is None)):
                    # The Movie image shows the new file in its place (or
                    # in that of the picture of its tag), under the same
                    # sprites (Phase 65 item 3), over what that one
                    # covered (docs/plan.md Phase 66 item 4b).
                    pend.layers = was.layers
                    pend.under = was.under
                    pend.under_routes = was.under_routes
                    pend.cover_zorder = was.cover_zorder
                image = image_defs.get(movie_shown[1])
                pend.notes[:0] = (movie_notes(movie_call(image[1]) or {})
                                  if image is not None else []) + [
                    f"Movie image {movie_shown[1]!r} shows the {channel!r} "
                    f"channel's video ({playing})"]
                # In place of the Movie image's picture, it covers a change
                # since the last wait as its picture would (docs/plan.md
                # Phase 67 item 2b).
                flush_covered(pend, fresh)
                fresh = True
                stale = None
                pending = pend
            elif event.kind == "stop-movie":
                movie_files.pop("movie", None)
                flush_bare()
                if stale is not None and stale[2]:
                    # The movie that resolved nowhere ends.
                    stale = None
            elif (event.kind == "dialogue" and is_extend(event)
                  and last_line is not None):
                extend_line(last_line, event)
            elif event.kind == "dialogue":
                speaker = event.speaker
                if is_extend(event):
                    # No line before it in the walk: Ren'Py's
                    # narrator says it.
                    speaker = None
                restore, attribute_note = None, None
                if event.attributes or event.temporary:
                    restore, attribute_note = say_picture(parsed, event)
                if pending is None or pending.consumed:
                    again_over = over_routes_again(event.source)
                    if again_over is not None:
                        pending = again_over
                if pending is None and on_screen is None:
                    # No picture before it (item 9n2): it shows over
                    # black, Ren'Py's empty scene, one black still for
                    # every such line (BUG 1 and item 9n dropped one
                    # whose visual resolved nowhere).
                    pending = _Pending("image", BLACK, None, None,
                                       event.source)
                    pending.generated = BLACK
                    pending.notes.append(BLACK_NOTE)
                if pending is not None and not pending.consumed:
                    emit_media(pending, speaker, event.text,
                               say_key(event.source, event.paragraph),
                               event.speaker_named)
                    pending.consumed = True
                else:
                    item_id = result._next_id("line")
                    item: dict[str, Any] = {"id": item_id,
                                            "type": "text"}
                    record = ItemRecord(item=item, source=event.source,
                                        asset=None,
                                        text_source=say_key(
                                            event.source, event.paragraph))
                    if pending is None:
                        record.notes.append(
                            "dialogue with no preceding visual in flow")
                    apply_line(item, record, speaker, event.text,
                               event.speaker_named)
                    take_shake(record)
                    cues.attach(record)
                    result.items.append(record)
                    check_limit()
                if stale is not None and last_line is not None:
                    last_line.notes.append(
                        f"{KEPT}: visual {stale[0]!r} at {stale[1]} "
                        f"{stale[3]}")
                if attribute_note is not None and last_line is not None:
                    last_line.notes.append(attribute_note)
                if restore is not None:
                    # The picture the temporary attributes go back to.
                    pending = restore
                    if restore.joined is not None:
                        # Each route's own, at a join whose routes left
                        # different pictures (docs/plan.md Phase 65 item
                        # 4c): still unknown.
                        unknown_at = (restore, on_screen, restore.joined)
                if event.from_strings and last_line is not None:
                    last_line.string_sources.add(event.source)
                if event.arm is not None and last_line is not None \
                        and menu_stack:
                    last_line.condition_arm = (
                        menu_stack[-1]["record"].condition, event.arm)
                if event.phrase is not None and last_line is not None:
                    last_line.converter_phrase = event.phrase
                    last_line.notes.append(
                        TIMEOUT_NOTE if event.phrase == conditions.TIMEOUT
                        else LEAD_NOTES[lead_kind])
                if id(event) in linear_captions and last_line is not None:
                    last_line.notes.append(LINEAR_CAPTION_NOTE.format(
                        linear_captions.pop(id(event))))
                if last_line is not None:
                    box_line(last_line, event, speaker)
            elif event.kind == "pause" and event.delay is not None:
                # `pause N`, `renpy.pause(N)` (docs/plan.md Phase 66 item
                # 3): Ren'Py ends it by itself.
                seconds = pause_seconds(event.delay)
                if seconds is None:
                    result.transitions.pause_unread += 1
                    if pending is not None and not pending.consumed:
                        pending.notes.append(
                            f"the pause at {event.source} waits for the "
                            f"reader here: its time {event.delay!r} is not "
                            "a number the converter reads")
                    wait_for_reader(event.source)
                else:
                    hold_for(seconds, event.source, event.hard,
                             ended_by_with, ended_extra)
            elif event.kind == "interact" and event.text:
                # A bare `pause`, `renpy.pause()` (an `interact` the parser
                # gives its statement's text; a `hide` clause's `with None`
                # has none): Ren'Py waits for the reader (docs/plan.md
                # Phase 67 item 1b).
                wait_for_reader(event.source)
            elif event.kind == "nvl-clear":
                # `nvl clear`, or the statement hook's `clear` of a box.
                nvl_clear.add(event.name or NVL_BOX)
            elif event.kind == "path-end" and event.name == "crossed":
                # The join's path went on through a `return` or past an
                # `if` that shows nothing to a menu (item 9l): the
                # decisions waiting on it wait on as a linear chain's
                # held ones do, taking the menu's line (item 9o2b), or
                # held by a menu or chain that stays linear (item 9o2g).
                flush_keeping_restore()
                last_line = None
                for cand, count in awaiting:
                    if len(result.items) <= count:
                        released.add(id(cand))
            elif event.kind == "path-end":
                # The join's path ended before an item of its own: at an
                # enclosing menu's join, the decisions waiting on it go
                # on where that menu's routes do (item 9o2k), as one
                # whose choices meet there does (close_menu).
                flush_keeping_restore()
                last_line = None
                outer = open_menu((event.outcome or {}).get("link"))
                if outer is not None:
                    for cand, count in awaiting:
                        if len(result.items) <= count:
                            cand["link"] = outer
                            outer.setdefault("linked", []).append(
                                (cand, count))
                waiting_on = [
                    (cand, count) for cand, count in awaiting
                    if len(result.items) <= count
                    and not (event.outcome or {}).get("at_end")] \
                    if not menu_stack and outer is None else []
                resolve_awaiting(
                    boundary=menu_stack[-1] if menu_stack
                    and not (event.outcome or {}).get("at_end") else None)
                # On the main line the story goes on at a place laid out
                # already: they go on at what is laid out next, as lines
                # read in a row do (docs/plan.md Phase 69 item 6).
                awaiting.extend(waiting_on)
                released.update(id(cand) for cand, _count in waiting_on)
            elif event.kind == "menu-open":
                # The lead-in ends here: a trailing visual becomes the
                # decision's `after` item, and the region starts empty.
                # The picture a line's temporary image attributes go back
                # to (say_picture) is what every route starts over (item
                # 9o3g), as Ren'Py restores it before the menu shows.
                restored = restore_waiting()
                # The picture nothing has waited on since it changed (no
                # line, pause or interaction; a `with` waits only for its
                # transition), which the menu emits as its `after` item
                # (into_decision).
                waiting = pending if pending is not None \
                    and not pending.consumed and (
                        ended_fresh or ended_by_with is not None) else None
                if pending is not None and pending.after_cutscene \
                        and not pending.consumed:
                    # The picture a cutscene went back to: the menu shows
                    # over it, not over the movie (Phase 61 item 14).
                    emit_media(pending, speaker=None, text=None)
                    pending.consumed = True
                flush_bare()
                last_line = None
                if not result.items:
                    # No item before it (item 9n3): a black still, Ren'Py's
                    # empty scene, is the item the decision follows.
                    black = _Pending("image", BLACK, None, None,
                                     event.source)
                    black.generated = BLACK
                    black.notes.append(BLACK_MENU_NOTE.format(event.source))
                    emit_media(black, speaker=None, text=None)
                    waiting = None if ended_interacted else black
                into_decision(waiting, parsed.menus[int(event.name)])
                state = {
                    "record": parsed.menus[int(event.name)],
                    "parsed": parsed,
                    "index": int(event.name),
                    "after": len(result.items) - 1,
                    "starts": [],
                    # The visual on screen at the menu, which every
                    # route's first line is said over, and the one that
                    # resolved nowhere after it (item 9n).
                    "screen": on_screen,
                    "stale": stale,
                    # The pictures that may be on screen at the menu when
                    # it opens after a join whose routes left different
                    # ones (item 9r), each route starting from them with
                    # no repeat (item 9r2), else None.
                    "unknown": (None if picture_known()
                                else list(unknown_at[2])),
                    # What each route and shared span left on screen at
                    # its end, for the join (join_screen; item 9r).
                    "end_screens": {},
                    # And what each left playing (end_route).
                    "end_sounds": {},
                    # Its outcome, whose `then` names the routes going on
                    # to each shared span (span_plays_on).
                    "outcome": lead_outcomes.get(
                        (id(parsed), event.name)) or {},
                    # Whether an `nvl clear` waits at the menu, which each
                    # route starts with, and whether one waits at each
                    # route's end (nvl_route_end).
                    "nvl_clear": frozenset(nvl_clear),
                    "nvl_ends": [],
                    # Whether its join opens on a `scene` before anything
                    # waits (drop_covered_end).
                    "join_opens_scene": join_opens_scene.get(at_index),
                    # Or the `show` it opens on, and the tags its region
                    # shows (opens_on_show).
                    "join_opens_show": join_opens_show.get(at_index),
                    # Where its join starts, its `menu-close` (opens_on_wait).
                    "join_start": join_starts.get(at_index),
                }
                resolve_awaiting(state)
                follows_menu(state)
                # A say menuitem's attributes apply to that picture.
                pending = restored
                caption = caption_line(parsed, state["record"])
                pending = None
                state["after_picture"] = restored
                voice = cues.menu_open(caption[0] if caption is not None
                                       else None)
                if caption is not None:
                    state["caption_line"], state["caption_probe"] = \
                        caption[:2]
                    state["after_picture"] = caption[2] or restored
                    if voice is not None:
                        state["caption_voice"] = voice
                menu_stack.append(state)
            elif event.kind == "choice-open":
                if menu_stack:
                    drop_covered_end(menu_stack[-1], ended_fresh,
                                     ended_by_with)
                    screen_ended(menu_stack[-1])
                    flush_bare()
                    last_line = None
                    resolve_awaiting(boundary=menu_stack[-1])
                    end_route(menu_stack[-1])
                    top = menu_stack[-1]
                    top["suppress"] = len(top["starts"]) in top.get(
                        "drop", ())
                    nvl_route_end(top, bool(top["starts"]))
                    top["starts"].append(len(result.items))
                    cues.route_start()
                    repeat_at_route_start(top)
                    stale = top["stale"]
            elif event.kind == "shared-mark":
                # Where the walk first read a shared span (Phase 60 item
                # 9i): what is on screen there, and what plays.
                span_marks[event.name or ""] = {
                    "screen": (pending if pending is not None
                               and not pending.consumed else on_screen),
                    "stale": stale,
                    # Unknown there, after a join whose routes left
                    # different pictures (item 9r2): those pictures.
                    "unknown": (None if picture_known()
                                else list(unknown_at[2])),
                    "ambience": cues.snapshot()}
            elif event.kind == "shared-open":
                if menu_stack:
                    drop_covered_end(menu_stack[-1], ended_fresh,
                                     ended_by_with)
                    screen_ended(menu_stack[-1])
                    flush_bare()
                    last_line = None
                    resolve_awaiting(boundary=menu_stack[-1])
                    end_route(menu_stack[-1])
                    nvl_route_end(menu_stack[-1], True)
                    menu_stack[-1].setdefault("spans", []).append(
                        (event.name or "", len(result.items)))
                    for joined in span_joins.get(event.name or "", []):
                        joined["continue_idx"] = len(result.items)
                    mark = span_marks.get(event.name or "", {})
                    cues.span_start(mark.get("ambience"))
                    screen = mark.get("screen")
                    stale = mark.get("stale")
                    leads = span_lead_screens(event.name or "")
                    if leads is None and mark.get("unknown") is not None:
                        leads = mark["unknown"], stale
                    ways = then_screens.get(event.name or "", [])
                    if len(ways) >= 2 and ways_back_met(parsed, distinct(
                            p for pictures, _stale in ways
                            for p in pictures)):
                        # A way in ending on a line whose temporary
                        # attributes went back, which no item on it shows
                        # (docs/plan.md Phase 65 item 4d): the span's first
                        # line shows each way in's own picture.
                        stales = {way[1] for way in ways}
                        stale = stales.pop() if len(stales) == 1 else None
                    elif leads is not None:
                        # Its routes left different pictures, or the
                        # picture where the walk first read it is unknown
                        # (item 9r2): unknown, its first line a `text`
                        # item the player resolves on the reader's path.
                        pictures, stale = leads
                        unknown_at = (pending, on_screen, list(pictures))
                    elif screen is not None and (
                            on_screen is None
                            or (on_screen.origin or on_screen)
                            is not (screen.origin or screen)):
                        pending = screen.repeat(
                            event.source,
                            f"repeats the visual on screen where the walk "
                            f"first read the shared span at {event.source}: "
                            "the span's first line, which would otherwise "
                            "show its decision's last route's visual")
                        if pending.kind in ("video", "animation") \
                                and span_plays_on(menu_stack[-1],
                                                  event.name or "", screen):
                            pending.continues = (
                                f"a shared span's first item, repeating the "
                                f"{pending.kind} every route going on to the "
                                f"span at {event.source} left on screen")
            elif event.kind == "menu-close":
                if menu_stack:
                    covered_end = drop_covered_end(
                        menu_stack[-1], ended_fresh, ended_by_with)
                    screen_ended(menu_stack[-1])
                    flush_keeping_restore()
                    if covered_end is not None and pending is None:
                        # The join's covering `show` builds on the last
                        # route's end picture, never an item (docs/plan.md
                        # Phase 66 item 2b).
                        pending = covered_end
                    last_line = None
                    resolve_awaiting(boundary=menu_stack[-1])
                    end_route(menu_stack[-1])
                    nvl_route_end(menu_stack[-1], bool(
                        menu_stack[-1]["starts"]))
                    ends = menu_stack[-1]["nvl_ends"]
                    # After the menu one waits only if every way out of it
                    # left one waiting.
                    nvl_clear = set(frozenset.intersection(*ends)) \
                        if ends else set(menu_stack[-1]["nvl_clear"])
                    close_menu(parsed, menu_stack[-1], event.outcome)
                    ways = ways_joining(menu_stack[-1], event.outcome)
                    join_screen(menu_stack[-1], ways)
                    release_held(menu_stack[-1], event.outcome)
                    # The cues before it on its later routes' first items
                    # (item 9o3g): its decision's, or read in a row. A
                    # copy of an enclosing menu's too is its decision's
                    # and that menu's (item 9o3h).
                    cand = menu_stack[-1].get("cand")
                    for copy in cues.menu_close(
                            [menu_stack[-1]["end_sounds"][way]
                             for way in ways or ()
                             if way in menu_stack[-1]["end_sounds"]]):
                        if cand is not None:
                            copy.through.append(cand)
                        else:
                            copy.in_a_row = True
                    menu_stack.pop()
            elif event.kind == "audio":
                cues.statement(parsed, event)
        flush_bare()
    except _SliceDone:
        pass
    resolve_awaiting()
    finish_candidates(result.branch_candidates, len(result.items))
    go_back_at_the_end(result, choice_line)
    for cand in result.branch_candidates:
        # The values its prompt and labels show: its menu's (item 9q).
        cand["scope"] = result.values.at_menu(cand["record"])
    for note, (parsed, source, statement, uses) in transition_notes.items():
        parsed.reports.append(Report(
            source, statement,
            f"transition: {note} ({uses} use{'s' if uses != 1 else ''}; "
            "this is the first)"))
    for known in result.speaker_colors.values():
        known.sort(key=lambda c: c.order)
    cues.finish()
    if any(copy is not None and copy.in_a_row
           for entry in cues.log for copy, _alone, _audio in entry.pieces):
        # A menu kept linear reads its routes in a row: the cues before
        # it play once, on the first route's first item (item 9o3g).
        collapse_copies(cues.log, lambda copy: copy.in_a_row)
    result.audio_tracks = cues.tracks
    result.audio_log = cues.log
    says_over()
    fold_flip_books(result)

    if not result.items and start_label is None and max_items is None:
        raise SystemExit("kinetic-extract: script produced no items")
    called_again.restore(result, copies, ID_MAX)
    called_again.merge(parses, copies)
    return result
