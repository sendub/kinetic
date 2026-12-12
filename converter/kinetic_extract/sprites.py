"""Sprites shown over a scene, as an image, animation or video item's
layers (docs/plan.md Phase 64 item 9 and Phase 65 item 3;
docs/extracting.md, "Sprites and layered images").

Ren'Py draws a `show` of an image tag over the scene: the `scene`'s
picture stays, each tag shown since is drawn over it at its place, a
`show` of a tag again replaces that tag's picture, `hide` removes it and
`scene` clears them all. The converter keeps the scene's picture as the
item's `file` and makes each sprite a layer (docs/content-format.md,
"Layered pictures"). This module holds the parts that need no walk:

- **Placement.** A sprite's place is Ren'Py's transform properties,
  read from the built-in positions (``BUILTIN``), an `at` list of
  transforms the converter can read (a `transform name:` block of
  literal properties with no timing, a `Transform(...)`/`Position(...)`
  of literals, a name `define`d as one, a transform with parameters
  given literal arguments) and a `show x:` block with no timing.
  ``at_list`` gathers the properties and ``sprite_box`` turns them into
  a box,
  by Ren'Py's rules: an int position is pixels, a float a fraction of
  the screen (of the image's zoomed size, for an anchor); `xalign`
  sets `xpos` and `xanchor` to the same fraction; unset properties keep
  the tag's earlier ones, or for a new tag the default transform's
  (centred, standing on the bottom edge).
- **Transforms on the scene's picture.** motion.py reads a
  `scene`/`show` transform as the picture's or the layer's motion
  (docs/plan.md Phase 65 item 7); what it cannot read is reported by
  kind (item 1), and ``transform_summary`` counts those.
- **Layered images.** ``read_layeredimage`` reads a `layeredimage`
  block, ``LayeredImage.choose`` picks its layers for a set of
  attributes as Ren'Py does (a group's attributes exclude each other,
  a group's `default` shows while it has none, `if_any`/`if_all`/
  `if_not`, `if`/`elif`/`else` conditions on values the caller
  evaluates).
- **The picture probe.** ``PictureProbe`` reads a picture's size and
  whether every pixel is opaque, through the `--decoder` hooks, which
  tells a sprite from a picture that covers the scene.
- **The layer boxes.** ``place_layers`` gives each item's layers their
  boxes in stage coordinates once the game's size is known, each box
  moved by its file's trim (assets.trim_image) so the visible pixels
  stay where Ren'Py draws them, and a moving sprite's layers their
  motion against those boxes (motion.py; docs/plan.md Phase 65 item 7).
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

# A position as Ren'Py keeps it: (value, whether a fraction). An int is
# pixels, a float a fraction of the area (an anchor: of the image).
Pos = tuple[float, bool]

# Ren'Py's default transform (config.default_transform, `center`), which
# a tag shown for the first time takes its unset properties from.
DEFAULT_STATE: dict[str, Any] = {
    "xpos": (0.5, True), "xanchor": (0.5, True),
    "ypos": (1.0, True), "yanchor": (1.0, True),
    "xoffset": 0.0, "yoffset": 0.0,
    "zoom": 1.0, "xzoom": 1.0, "yzoom": 1.0,
}


def _align(x: float | None, y: float | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if x is not None:
        out["xpos"] = out["xanchor"] = (x, True)
    if y is not None:
        out["ypos"] = out["yanchor"] = (y, True)
    return out


# Ren'Py's built-in positions (renpy/common/00definitions.rpy): each sets
# xpos, xanchor, ypos and yanchor as fractions.
BUILTIN: dict[str, dict[str, Any]] = {
    "left": _align(0.0, 1.0),
    "right": _align(1.0, 1.0),
    "center": _align(0.5, 1.0),
    "default": _align(0.5, 1.0),
    "truecenter": _align(0.5, 0.5),
    "topleft": _align(0.0, 0.0),
    "topright": _align(1.0, 0.0),
    "top": _align(0.5, 0.0),
    "offscreenleft": {"xpos": (0.0, True), "xanchor": (1.0, True),
                      "ypos": (1.0, True), "yanchor": (1.0, True)},
    "offscreenright": {"xpos": (1.0, True), "xanchor": (0.0, True),
                       "ypos": (1.0, True), "yanchor": (1.0, True)},
    # `reset` puts the transform properties back to their defaults.
    "reset": {"xpos": (0.0, False), "xanchor": (0.0, False),
              "ypos": (0.0, False), "yanchor": (0.0, False),
              "xoffset": 0.0, "yoffset": 0.0,
              "zoom": 1.0, "xzoom": 1.0, "yzoom": 1.0},
}

# Properties that place a sprite, which the converter reads.
PLACING = frozenset({
    "xpos", "ypos", "xanchor", "yanchor", "xalign", "yalign", "align",
    "pos", "anchor", "xcenter", "ycenter", "xycenter", "zoom", "xzoom",
    "yzoom", "xoffset", "yoffset", "offset"})
# Properties that change nothing the converter draws.
HARMLESS = frozenset({"subpixel", "transform_anchor", "nearest"})
# A property with this value is the default, which changes nothing.
NEUTRAL = {"alpha": 1.0, "rotate": 0.0, "additive": 0.0}
# ATL that runs over time, or that the converter does not place: its
# first word.
TIMED = frozenset({
    "linear", "ease", "easein", "easeout", "pause", "repeat", "block",
    "parallel", "choice", "on", "contains", "time", "event", "function",
    "animation", "warp", "knot", "circles", "clockwise",
    "counterclockwise"})
_NUMBER_RE = re.compile(r"\(*\s*[-+]?(\d+\.?\d*|\.\d+)\s*\)*")
_IDENT_RE = re.compile(r"[A-Za-z_]\w*")
_CALL_RE = re.compile(r"([A-Za-z_][\w.]*)\s*\(")


class Unplaced(Exception):
    """Why a sprite cannot be placed (reported; the sprite left out)."""


@dataclass(frozen=True)
class Absolute:
    """Ren'Py's `absolute(n)`: pixels, written as a float."""

    value: float


def tokens(text: str) -> list[str]:
    """The top-level words of an ATL or property line: split at spaces
    and commas outside brackets and quotes."""
    out: list[str] = []
    cur: list[str] = []
    depth = 0
    quote: str | None = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote is not None:
            cur.append(ch)
            if ch == "\\" and i + 1 < len(text):
                cur.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch in "([{":
            depth += 1
            cur.append(ch)
        elif ch in ")]}":
            depth -= 1
            cur.append(ch)
        elif depth == 0 and (ch.isspace() or ch == ","):
            if cur:
                out.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
        i += 1
    if cur:
        out.append("".join(cur))
    return out


def split_top(text: str, sep: str = ",") -> list[str]:
    """``text`` split at ``sep`` outside brackets and quotes."""
    parts: list[str] = []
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
        elif ch == sep and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail or parts:
        parts.append(tail)
    return [p for p in parts if p]


def literal(text: str, params: dict[str, Any] | None = None) -> Any:
    """``text`` as a literal value: a number, a string, a tuple or list of
    them, `absolute(n)`, `-n`, or a parameter's value; raises Unplaced
    for anything computed."""
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        raise Unplaced(f"`{text}` is no value the converter reads") \
            from None
    return _literal(node, text, params or {})


def _literal(node: ast.AST, text: str, params: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant) and isinstance(
            node.value, (int, float, str)) and not isinstance(
            node.value, bool):
        return node.value
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(
            node.op, (ast.USub, ast.UAdd)):
        value = _literal(node.operand, text, params)
        if isinstance(value, Absolute):
            return Absolute(-value.value if isinstance(node.op, ast.USub)
                            else value.value)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(_literal(e, text, params) for e in node.elts)
    if isinstance(node, ast.Name) and node.id in params:
        return params[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id == "absolute" and len(node.args) == 1 \
            and not node.keywords:
        value = _literal(node.args[0], text, params)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return Absolute(float(value))
    raise Unplaced(f"`{text}` is computed, not a literal")


def _pos(value: Any, name: str) -> Pos:
    if isinstance(value, Absolute):
        return (value.value, False)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Unplaced(f"`{name}` is not a number")
    return (float(value), isinstance(value, float))


def _fraction(value: Any, name: str) -> float:
    if isinstance(value, Absolute) or isinstance(value, bool) \
            or not isinstance(value, (int, float)):
        raise Unplaced(f"`{name}` is not a number")
    return float(value)


def _pixels(value: Any, name: str) -> float:
    if isinstance(value, Absolute):
        return value.value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise Unplaced(f"`{name}` is not a number")
    return float(value)


def _pair(value: Any, name: str) -> tuple[Any, Any]:
    if not isinstance(value, tuple) or len(value) != 2:
        raise Unplaced(f"`{name}` is not a pair")
    return value


def property_values(name: str, value: Any) -> dict[str, Any]:
    """The state a transform property sets: ``name`` with its literal
    ``value`` (literal), Ren'Py's way (`xalign` both `xpos` and
    `xanchor` as fractions, `pos` a pair, `xcenter` `xpos` with the
    anchor at the middle, `zoom` a factor). Raises Unplaced for a value
    the property does not take (a negative zoom flips the picture,
    which a layer cannot)."""
    if name in ("xpos", "ypos", "xanchor", "yanchor"):
        return {name: _pos(value, name)}
    if name in ("xalign", "yalign"):
        axis = name[0]
        v = _fraction(value, name)
        return {f"{axis}pos": (v, True), f"{axis}anchor": (v, True)}
    if name == "align":
        x, y = _pair(value, name)
        return property_values("xalign", x) | property_values("yalign", y)
    if name in ("pos", "anchor"):
        x, y = _pair(value, name)
        return {f"x{name}": _pos(x, name), f"y{name}": _pos(y, name)}
    if name in ("xcenter", "ycenter"):
        axis = name[0]
        return {f"{axis}pos": _pos(value, name),
                f"{axis}anchor": (0.5, True)}
    if name == "xycenter":
        x, y = _pair(value, name)
        return property_values("xcenter", x) | property_values("ycenter", y)
    if name in ("xoffset", "yoffset"):
        return {name: _pixels(value, name)}
    if name == "offset":
        x, y = _pair(value, name)
        return {"xoffset": _pixels(x, name), "yoffset": _pixels(y, name)}
    if name in ("zoom", "xzoom", "yzoom"):
        v = _fraction(value, name)
        if v <= 0:
            raise Unplaced(f"`{name} {value}` (a zoom of 0 or less flips "
                           "or hides the picture)")
        return {name: v}
    raise Unplaced(f"property `{name}` is not one the converter places")


def neutral(name: str, value: Any) -> bool:
    """Whether a property that places nothing has its default value, or
    changes nothing a layer draws (`subpixel`)."""
    if name in HARMLESS:
        return True
    if name in NEUTRAL:
        try:
            return float(value) == NEUTRAL[name]
        except (TypeError, ValueError):
            return False
    return False


def apply(state: dict[str, Any], props: dict[str, Any]) -> dict[str, Any]:
    """``state`` with ``props`` set over it."""
    return {**state, **props}


@dataclass(frozen=True)
class TransformDef:
    """A `transform name(params):` statement: its ATL block (``(lineno,
    text, indent)`` per line) and parameters (name, default as written
    or None)."""

    name: str
    source: str
    block: tuple[tuple[int, str, int], ...]
    params: tuple[tuple[str, str | None], ...] = ()


_TRANSFORM_HEAD_RE = re.compile(
    r"transform\s+(?:[+-]?\d+\s+)?([A-Za-z_][\w.]*)\s*(\((.*)\))?\s*:\s*$")


def read_transform_head(line: str) -> tuple[str, tuple[tuple[str, str | None],
                                                       ...]] | None:
    """A `transform` statement's name and parameters, else None."""
    m = _TRANSFORM_HEAD_RE.match(line)
    if m is None:
        return None
    params: list[tuple[str, str | None]] = []
    for part in split_top(m.group(3) or ""):
        name, eq, default = part.partition("=")
        name = name.strip().lstrip("*")
        if not _IDENT_RE.fullmatch(name):
            return None
        params.append((name, default.strip() if eq else None))
    return m.group(1), tuple(params)


class Transforms:
    """What an `at` list places (``resolve``): the built-in positions, the
    game's `transform` statements and the names it `define`s as a
    `Transform(...)` or `Position(...)`, the game's own first."""

    def __init__(self, defs: dict[str, TransformDef],
                 defines: dict[str, str]) -> None:
        self.defs = defs
        self.defines = defines

    def resolve(self, expr: str, depth: int = 0) -> dict[str, Any]:
        """The properties one `at` expression sets (in order: positions
        overriding, zooms multiplying); raises Unplaced."""
        expr = expr.strip()
        if depth > 8:
            raise Unplaced(f"transform `{expr}` names transforms too deep")
        call = _CALL_RE.match(expr)
        if call is not None and expr.endswith(")"):
            name = call.group(1)
            args = split_top(expr[call.end():-1])
            if name.rsplit(".", 1)[-1] in ("Transform", "Position"):
                return self._keywords(expr, args)
            if name in self.defs:
                return self._atl(self.defs[name], args, depth)
            raise Unplaced(f"transform `{expr}` is a call the converter "
                           "cannot evaluate")
        if not _IDENT_RE.fullmatch(expr.replace(".", "_")):
            raise Unplaced(f"transform `{expr}` is computed")
        if expr in self.defs:
            return self._atl(self.defs[expr], [], depth)
        if expr in self.defines:
            return self.resolve(self.defines[expr], depth + 1)
        if expr in BUILTIN:
            return dict(BUILTIN[expr])
        raise Unplaced(f"transform `{expr}` is not one the converter "
                       "reads")

    def timed(self, expr: str, depth: int = 0) -> str | None:
        """The first statement of the transform one `at` expression
        names that runs over time or opens a block (first_timed), else
        None: also None for one the converter cannot resolve, which
        ``resolve`` reports."""
        expr = expr.strip()
        if depth > 8:
            return None
        call = _CALL_RE.match(expr)
        name = call.group(1) if call is not None and expr.endswith(")") \
            else expr
        if name in self.defs:
            return first_timed(self.defs[name].block, self, depth + 1)
        if name == expr and name in self.defines:
            return self.timed(self.defines[name], depth + 1)
        return None

    def _keywords(self, expr: str, args: list[str]) -> dict[str, Any]:
        props: dict[str, Any] = {}
        for arg in args:
            name, eq, value = arg.partition("=")
            name = name.strip()
            if not eq or not _IDENT_RE.fullmatch(name):
                raise Unplaced(f"`{expr}` shows a picture of its own")
            got = literal(value)
            if name in PLACING:
                props = _merge_one(props, property_values(name, got))
            elif not neutral(name, got):
                raise Unplaced(f"`{expr}`: property `{name}` is not one "
                               "the converter places")
        return props

    def _atl(self, tdef: TransformDef, args: list[str],
             depth: int) -> dict[str, Any]:
        params: dict[str, Any] = {}
        positional = [a for a in args if not re.match(r"\s*\w+\s*=[^=]", a)]
        keywords = dict(
            (a.split("=", 1)[0].strip(), a.split("=", 1)[1])
            for a in args if a not in positional)
        names = [p[0] for p in tdef.params]
        if len(positional) > len(names):
            raise Unplaced(f"transform `{tdef.name}` given more arguments "
                           "than it takes")
        for (name, default), arg in zip(tdef.params,
                                        positional + [None] * len(names)):
            text = keywords.get(name, arg)
            if text is None:
                text = default
            if text is None:
                raise Unplaced(f"transform `{tdef.name}` needs `{name}`, "
                               "which is not given")
            params[name] = literal(text)
        return atl_properties(tdef.block, params, self, depth + 1,
                              f"transform `{tdef.name}`")


def _merge_one(props: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """Properties of one transform: a later one overrides an earlier."""
    return {**props, **new}


def atl_properties(block: tuple[tuple[int, str, int], ...] | list[
        tuple[int, str, int]], params: dict[str, Any] | None,
                   transforms: Transforms | None, depth: int = 0,
                   what: str = "the ATL block") -> dict[str, Any]:
    """The properties an ATL block with no timing sets, in order; raises
    Unplaced at the first statement that runs over time, opens a block,
    shows a picture or sets a property the converter cannot place."""
    props: dict[str, Any] = {}
    for _lineno, text, _indent in block:
        if text.endswith(":"):
            raise Unplaced(f"{what}: `{text}` opens a block")
        words = tokens(text)
        if not words:
            continue
        first = words[0]
        if first == "pass":
            continue
        if first in TIMED or first.startswith(("ease", "linear")) \
                or _NUMBER_RE.fullmatch(first):
            raise Unplaced(f"{what} runs over time (`{text}`)")
        if first[:1] in "\"'":
            raise Unplaced(f"{what} shows a picture of its own (`{text}`)")
        if len(words) == 1 and transforms is not None:
            props = _merge_one(props, transforms.resolve(first, depth + 1))
            continue
        if len(words) % 2:
            raise Unplaced(f"{what}: `{text}` is not property and value "
                           "pairs")
        for name, value in zip(words[::2], words[1::2]):
            got = literal(value, params)
            if name in PLACING:
                props = _merge_one(props, property_values(name, got))
            elif not neutral(name, got):
                raise Unplaced(f"{what}: property `{name}` is not one the "
                               "converter places")
    return props


def _timed_word(first: str) -> bool:
    """Whether an ATL statement's first word makes it run over time."""
    return first in TIMED or first.startswith(("ease", "linear")) \
        or _NUMBER_RE.fullmatch(first) is not None


def first_timed(block: tuple[tuple[int, str, int], ...] | list[
        tuple[int, str, int]], transforms: Transforms | None,
                depth: int = 0) -> str | None:
    """The first statement of an ATL block that runs over time (a warper
    and its time, `pause`, `repeat` and the rest of TIMED) or opens a
    block (`parallel:`, `on show:`, `contains:`), looking into the
    transforms it names; None when it has none."""
    for _lineno, text, _indent in block:
        if text.endswith(":"):
            return text
        words = tokens(text)
        if not words:
            continue
        if _timed_word(words[0]):
            return text
        if len(words) == 1 and transforms is not None:
            got = transforms.timed(words[0], depth + 1)
            if got is not None:
                return got
    return None


def timed_statement(at: tuple[str, ...] | list[str],
                    atl: tuple[tuple[int, str, int], ...] | list[
                        tuple[int, str, int]] | None,
                    transforms: Transforms) -> str | None:
    """Why a `scene`/`show`'s `at` list or ATL block runs over time, as
    a report's words, else None."""
    for expr in at:
        got = transforms.timed(expr)
        if got is not None:
            return f"the `at` transform `{expr}` runs over time (`{got}`)"
    got = first_timed(atl or (), transforms)
    if got is not None:
        return f"the ATL block runs over time (`{got}`)"
    return None


def nest(inner: dict[str, Any], outer: dict[str, Any]) -> dict[str, Any]:
    """The properties of a transform ``outer`` applied over ``inner``:
    positions from the outer where it sets them, zooms multiplied."""
    out = dict(inner)
    for key, value in outer.items():
        if key in ("zoom", "xzoom", "yzoom") and key in out:
            out[key] = out[key] * value
        else:
            out[key] = value
    return out


# What a `scene`/`show` transform on the scene's picture (an image,
# video, animation or solid colour item) is counted by when the
# converter cannot read it as motion (docs/extracting.md, "Transforms on
# the scene's picture"; motion.py adds `warper`, `contains` and
# `function`).
TIMED_ATL = "timed ATL"
PROPERTY = "property"
UNREAD = "unread"


def transform_summary(not_applied: dict[str, int]
                      ) -> tuple[list[str], dict[str, Any] | None]:
    """The summary line and the ledger's ``transforms`` record for the
    transforms on the scene's picture not applied, by kind; no line and
    no record when there are none."""
    total = sum(not_applied.values())
    if not total:
        return [], None
    counts = dict(sorted(not_applied.items()))
    line = (f"transforms: {total} not applied to the scene's picture ("
            + ", ".join(f"{kind} {n}" for kind, n in counts.items())
            + "; the ledger's report says why)")
    return [line], {"notApplied": counts}


def at_list(exprs: list[str], transforms: Transforms) -> dict[str, Any]:
    """The properties an `at` list sets: positions from the outermost
    (last) transform that sets them, zooms multiplied; raises Unplaced."""
    props: dict[str, Any] = {}
    for expr in exprs:
        one = transforms.resolve(expr)
        for key in ("zoom", "xzoom", "yzoom"):
            if key in one and key in props:
                one[key] = one[key] * props[key]
        props.update(one)
    return props


def is_default(state: dict[str, Any]) -> bool:
    """Whether ``state`` places a picture as the default transform does."""
    return all(state.get(k) == v for k, v in DEFAULT_STATE.items())


def sprite_box(state: dict[str, Any], size: tuple[float, float],
               game: tuple[float, float]
               ) -> tuple[float, float, float, float]:
    """The box (x, y, scale x, scale y) in game pixels where Ren'Py draws
    a picture of ``size`` pixels placed by ``state`` on a screen of
    ``game`` pixels: the top-left corner and the zoom."""
    full = {**DEFAULT_STATE, **state}
    zx = full["zoom"] * full["xzoom"]
    zy = full["zoom"] * full["yzoom"]
    width, height = size[0] * zx, size[1] * zy

    def at(pos: Pos, total: float) -> float:
        return pos[0] * total if pos[1] else pos[0]

    x = at(full["xpos"], game[0]) - at(full["xanchor"], width) \
        + full["xoffset"]
    y = at(full["ypos"], game[1]) - at(full["yanchor"], height) \
        + full["yoffset"]
    return x, y, zx, zy


def describe(state: dict[str, Any]) -> str:
    """A placement as the ledger names it: the properties not at their
    defaults."""
    full = {**DEFAULT_STATE, **state}
    parts = []
    for key, default in DEFAULT_STATE.items():
        value = full[key]
        if value == default:
            continue
        if isinstance(value, tuple):
            shown = f"{value[0]:g}" if not value[1] else repr(value[0])
        else:
            shown = f"{value:g}"
        parts.append(f"{key} {shown}")
    return ", ".join(parts) or "the default place (centred, on the bottom)"


# ---------------------------------------------------------------------------
# Layered images
# ---------------------------------------------------------------------------

@dataclass
class LayerDef:
    """One layer of a `layeredimage`: an ``always`` layer, an
    ``attribute`` of a ``group`` (None: of its own), or a ``condition``
    chain (``arms``: (condition, displayable) each, the condition None
    for `else`). ``ref`` is the displayable as written (a string, `None`
    for a computed name, ``NULL`` for `Null()`); ``problem`` why the
    layer cannot be drawn."""

    kind: str
    source: str
    attribute: str | None = None
    group: str | None = None
    variant: str | None = None
    default: bool = False
    ref: str | None = None
    arms: list[tuple[str | None, str | None]] = field(default_factory=list)
    if_any: tuple[str, ...] = ()
    if_all: tuple[str, ...] = ()
    if_not: tuple[str, ...] = ()
    x: float = 0
    y: float = 0
    problem: str | None = None


NULL = "\0null"


@dataclass
class GroupDef:
    name: str
    auto: bool = False
    multiple: bool = False
    prefix: str | None = None
    variant: str | None = None
    source: str = ""


@dataclass
class LayeredImage:
    """A `layeredimage` statement, read (``read_layeredimage``)."""

    name: str
    source: str
    layers: list[LayerDef] = field(default_factory=list)
    groups: dict[str, GroupDef] = field(default_factory=dict)
    # Its own transform properties (`xalign`, `zoom`, ...) and `at` list.
    props: list[tuple[str, str]] = field(default_factory=list)
    at: list[str] = field(default_factory=list)
    # Why the image as a whole cannot be drawn (`attribute_function`...).
    problems: list[str] = field(default_factory=list)

    @property
    def tag(self) -> str:
        return self.name.split()[0]

    @property
    def conditions(self) -> list[str]:
        """The condition expressions its layers test, whose names the
        values module tracks (values.Values)."""
        return [cond for layer in self.layers for cond, _ref in layer.arms
                if cond is not None]

    def attribute_groups(self, names: Callable[[], list[str]]
                         ) -> dict[str, str | None]:
        """Attribute -> its group (None for one of its own), the `auto`
        groups' attributes found among the image ``names`` included."""
        out: dict[str, str | None] = {}
        for layer in self.layers:
            if layer.kind == "attribute" and layer.attribute is not None:
                out.setdefault(layer.attribute, layer.group)
        for group in self.groups.values():
            if not group.auto:
                continue
            for attr in self.auto_attributes(group, names):
                out.setdefault(attr, group.name)
        return out

    def auto_attributes(self, group: GroupDef,
                        names: Callable[[], list[str]]) -> list[str]:
        """The attributes of an `auto` group: each image named
        `<image>_<group>_<attribute>` (spaces as underscores)."""
        head = "_".join(p for p in (self.name.replace(" ", "_"),
                                    group.name, group.variant) if p) + "_"
        found = []
        for image in names():
            if image.startswith(head) and " " not in image \
                    and len(image) > len(head):
                attr = image[len(head):]
                if group.prefix:
                    attr = f"{group.prefix}_{attr}"
                found.append(attr)
        return sorted(set(found))

    def image_name(self, group: str | None, variant: str | None,
                   attribute: str) -> str:
        """Ren'Py's name for an attribute's picture written with none:
        the image's name, its group and variant and the attribute, joined
        by underscores (spaces as underscores)."""
        return "_".join(p for p in (self.name.replace(" ", "_"), group,
                                    variant, attribute) if p)

    def choose(self, given: tuple[str, ...], shown: frozenset[str],
               names: Callable[[], list[str]],
               evaluate: Callable[[str], bool | None]
               ) -> tuple[frozenset[str], list[tuple[str, float, float]]]:
        """The attributes a `show` of the image's tag with ``given`` (`-x`
        removing x) keeps over ``shown``, and the pictures drawn, in
        order: (displayable string, x, y) each. Raises Unplaced for an
        attribute the image does not have, a layer it cannot draw or a
        condition ``evaluate`` cannot tell (None)."""
        if self.problems:
            raise Unplaced(f"layeredimage {self.name!r} ({self.source}): "
                           f"{self.problems[0]}")
        groups = self.attribute_groups(names)
        own = set(self.name.split()[1:])
        remove = {a[1:] for a in given if a.startswith("-")}
        add = [a for a in given if not a.startswith("-") and a not in own]
        state = set(shown)
        for attr in add:
            if attr not in groups:
                raise Unplaced(f"layeredimage {self.name!r} has no "
                               f"attribute {attr!r}")
            group = groups[attr]
            if group is not None and not self._multiple(group):
                state = {a for a in state if groups.get(a) != group}
            state.add(attr)
        state -= remove
        shown_now = set(state)
        for layer in self.layers:
            if layer.kind == "attribute" and layer.default \
                    and layer.attribute not in remove:
                group = layer.group
                if group is None:
                    taken = layer.attribute in state
                else:
                    taken = any(groups.get(a) == group for a in state)
                if not taken:
                    shown_now.add(layer.attribute)
        drawn: list[tuple[str, float, float]] = []
        for layer in self.layers:
            if not self._wanted(layer, shown_now):
                continue
            if layer.kind == "condition":
                ref = None
                picked = False
                for cond, arm_ref in layer.arms:
                    if cond is None:
                        ref, picked = arm_ref, True
                        break
                    got = evaluate(cond)
                    if got is None:
                        raise Unplaced(
                            f"layeredimage {self.name!r}: condition "
                            f"`{cond}` ({layer.source}) is not known where "
                            "it shows")
                    if got:
                        ref, picked = arm_ref, True
                        break
                if picked and ref is None:
                    raise Unplaced(f"layeredimage {self.name!r} "
                                   f"({layer.source}): {layer.problem}")
                if ref is None or ref == NULL:
                    continue
                drawn.append((ref, layer.x, layer.y))
                continue
            if layer.problem is not None:
                raise Unplaced(f"layeredimage {self.name!r} ({layer.source}"
                               f"): {layer.problem}")
            if layer.ref == NULL:
                continue
            ref = layer.ref
            if ref is None:
                if layer.kind != "attribute" or layer.attribute is None:
                    continue
                ref = self.image_name(layer.group, layer.variant,
                                      layer.attribute)
            drawn.append((ref, layer.x, layer.y))
        for group in self.groups.values():
            if not group.auto:
                continue
            listed = {layer.attribute for layer in self.layers
                      if layer.group == group.name}
            for attr in self.auto_attributes(group, names):
                if attr in shown_now and attr not in listed:
                    plain = attr[len(group.prefix) + 1:] if group.prefix \
                        and attr.startswith(group.prefix + "_") else attr
                    drawn.append((self.image_name(group.name, group.variant,
                                                  plain), 0, 0))
        return frozenset(state), drawn

    def _multiple(self, group: str) -> bool:
        g = self.groups.get(group)
        return bool(g and g.multiple)

    @staticmethod
    def _wanted(layer: LayerDef, attrs: set[str]) -> bool:
        if layer.kind == "attribute" and layer.attribute not in attrs:
            return False
        if layer.if_all and not all(a in attrs for a in layer.if_all):
            return False
        if layer.if_any and not any(a in attrs for a in layer.if_any):
            return False
        if layer.if_not and any(a in attrs for a in layer.if_not):
            return False
        return True


# Layered image properties the converter reads on a layer, and on the
# image as a whole those it takes as a transform.
_LAYER_CONDITIONS = ("if_any", "if_all", "if_not")
_IMAGE_IGNORED = frozenset({"offer_screen"})
_IMAGE_UNREAD = frozenset({"attribute_function", "format_function",
                           "image_format"})


def _attr_list(value: str) -> tuple[str, ...]:
    got = literal(value)
    if isinstance(got, str):
        return (got,)
    if isinstance(got, tuple) and all(isinstance(a, str) for a in got):
        return got
    raise Unplaced(f"`{value}` is not a list of attributes")


def _displayable(word: str) -> str | None:
    """A layer's displayable as written: a string's text, ``NULL`` for
    `Null()`, else None (computed)."""
    if word.replace(" ", "") == "Null()":
        return NULL
    if word[:1] in "\"'":
        try:
            got = ast.literal_eval(word)
        except (SyntaxError, ValueError):
            return None
        return got if isinstance(got, str) else None
    return None


def _layer_words(layer: LayerDef, words: list[str], what: str) -> None:
    """Read a layer line's displayable and properties into ``layer``."""
    i = 0
    while i < len(words):
        word = words[i]
        if word[:1] in "\"'" or word.replace(" ", "").startswith("Null("):
            layer.ref = _displayable(word)
            if layer.ref is None:
                layer.problem = f"{what}'s displayable `{word}` is computed"
            i += 1
            continue
        if i + 1 >= len(words):
            if _CALL_RE.match(word) or _IDENT_RE.fullmatch(word):
                layer.problem = f"{what}'s displayable `{word}` is an " \
                    "expression the converter does not draw"
            else:
                layer.problem = f"{what}: `{word}` is not read"
            return
        name, value = word, words[i + 1]
        i += 2
        try:
            if name in _LAYER_CONDITIONS:
                setattr(layer, name, _attr_list(value))
            elif name in ("xpos", "ypos"):
                got = literal(value)
                if isinstance(got, bool) or not isinstance(got, int):
                    raise Unplaced(f"`{name} {value}` is not pixels")
                setattr(layer, name[0], float(got))
            elif name == "pos":
                x, y = _pair(literal(value), name)
                if not all(isinstance(v, int) and not isinstance(v, bool)
                           for v in (x, y)):
                    raise Unplaced(f"`pos {value}` is not pixels")
                layer.x, layer.y = float(x), float(y)
            elif name == "variant":
                got = literal(value)
                layer.variant = got if isinstance(got, str) else None
            elif not neutral(name, literal(value) if name in NEUTRAL
                             else None):
                raise Unplaced(f"{what}: property `{name}` is not drawn")
        except Unplaced as why:
            layer.problem = str(why)
            return


def read_layeredimage(name: str, block: list[tuple[int, str, int]],
                      source: str, relname: str) -> LayeredImage:
    """A `layeredimage name:` statement's block (``(lineno, text,
    indent)`` lines), read: its `always`, `group` (with `auto`,
    `multiple`, `prefix`, `variant`), `attribute` (with `default`, a
    displayable, `if_any`, `if_all`, `if_not`, pixel `pos`) and
    `if`/`elif`/`else` layers, and its own transform properties. What
    the converter cannot read is kept on the layer (``problem``) or the
    image (``problems``), so only a sprite that would draw it is
    reported."""
    image = LayeredImage(name, source)
    if not block:
        image.problems.append("an empty block")
        return image
    top = block[0][2]
    i = 0

    def children(k: int, depth: int) -> tuple[list[tuple[int, str, int]],
                                              int]:
        out = []
        j = k + 1
        while j < len(block) and block[j][2] > depth:
            out.append(block[j])
            j += 1
        return out, j

    def where(lineno: int) -> str:
        return f"{relname}:{lineno}"

    def attribute(text: str, lineno: int, depth: int, k: int,
                  group: GroupDef | None) -> int:
        body, after = children(k, depth)
        words = tokens(text.rstrip(":").strip())
        layer = LayerDef("attribute", where(lineno),
                         group=group.name if group else None,
                         variant=group.variant if group else None)
        if len(words) < 2:
            layer.problem = "an attribute with no name"
            image.layers.append(layer)
            return after
        attr = words[1]
        if group is not None and group.prefix:
            attr = f"{group.prefix}_{attr}"
        layer.attribute = attr
        rest = words[2:]
        if rest[:1] == ["default"]:
            layer.default = True
            rest = rest[1:]
        _layer_words(layer, rest, f"attribute {attr!r}")
        for _n, line, _d in body:
            _layer_words(layer, tokens(line), f"attribute {attr!r}")
        image.layers.append(layer)
        return after

    while i < len(block):
        lineno, text, depth = block[i]
        if depth != top:
            i += 1
            continue
        words = tokens(text.rstrip(":").strip())
        head = words[0] if words else ""
        if head == "always":
            body, i = children(i, depth)
            layer = LayerDef("always", where(lineno))
            _layer_words(layer, words[1:], "always")
            for _n, line, _d in body:
                _layer_words(layer, tokens(line), "always")
            image.layers.append(layer)
            continue
        if head == "attribute":
            i = attribute(text, lineno, depth, i, None)
            continue
        if head == "group":
            body, end = children(i, depth)
            group = GroupDef(words[1] if len(words) > 1 else "",
                             source=where(lineno))
            rest = words[2:]
            j = 0
            while j < len(rest):
                word = rest[j]
                if word == "auto":
                    group.auto = True
                elif word == "multiple":
                    group.multiple = True
                elif word in ("prefix", "variant") and j + 1 < len(rest):
                    try:
                        got = literal(rest[j + 1])
                    except Unplaced:
                        got = None
                    setattr(group, word, got if isinstance(got, str)
                            else None)
                    j += 1
                elif word in _LAYER_CONDITIONS or word in PLACING:
                    j += 1
                j += 1
            image.groups[group.name] = group
            k = i + 1
            inner_top = block[k][2] if k < end else 0
            while k < end:
                n, line, d = block[k]
                if d == inner_top and statement(line) == "attribute":
                    k = attribute(line, n, d, k, group)
                    continue
                k += 1
            i = end
            continue
        if head in ("if", "elif", "else"):
            body, i = children(i, depth)
            cond = None if head == "else" else \
                text[len(head):].rstrip(":").strip()
            ref: str | None = None
            problem = None
            for _n, line, _d in body:
                words_b = tokens(line)
                if words_b and (words_b[0][:1] in "\"'"
                                or words_b[0].startswith("Null(")):
                    ref = _displayable(words_b[0])
                    if ref is None:
                        problem = f"condition layer's displayable " \
                            f"`{words_b[0]}` is computed"
                elif words_b:
                    problem = f"condition layer: `{line}` is not read"
            if head == "if" or not image.layers \
                    or image.layers[-1].kind != "condition":
                image.layers.append(LayerDef("condition", where(lineno)))
            layer = image.layers[-1]
            layer.arms.append((cond, ref))
            if problem is not None and layer.problem is None:
                layer.problem = problem
            continue
        # A property of the image itself.
        if head == "at":
            image.at.extend(split_top(text[2:].strip()))
        elif head in _IMAGE_UNREAD:
            image.problems.append(f"`{head}` is not read")
        elif head in _IMAGE_IGNORED:
            pass
        elif len(words) % 2 == 0 and words:
            image.props.extend(zip(words[::2], words[1::2]))
        else:
            image.problems.append(f"`{text}` is not read")
        i += 1
    return image


def statement(line: str) -> str:
    words = line.split()
    return words[0].rstrip(":") if words else ""


def image_transform(image: LayeredImage, transforms: Transforms
                    ) -> dict[str, Any]:
    """The properties a layered image's own transform sets (its literal
    properties, then its `at` list); raises Unplaced."""
    props: dict[str, Any] = {}
    for name, value in image.props:
        got = literal(value)
        if name in PLACING:
            props = _merge_one(props, property_values(name, got))
        elif not neutral(name, got):
            raise Unplaced(f"layeredimage {image.name!r}: property "
                           f"`{name}` is not one the converter places")
    if image.at:
        props = _merge_one(props, at_list(image.at, transforms))
    return props


# ---------------------------------------------------------------------------
# The picture probe
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PictureInfo:
    """A picture's pixel size, whether every pixel is opaque and whether
    it holds more than one frame (an animated GIF, WebP or PNG)."""

    width: int
    height: int
    opaque: bool
    animated: bool = False


class PictureProbe:
    """``probe(path, source_ref)``: a picture's PictureInfo (decoded
    through the `--decoder` hooks), once per file; None when it is no
    picture Pillow opens."""

    def __init__(self, decoders: list[Any] | None = None) -> None:
        self.decoders = list(decoders or ())
        self._memo: dict[Path, PictureInfo | None] = {}
        self._black: dict[Path, bool] = {}

    def __call__(self, path: Path | None,
                 source_ref: dict[str, Any] | None) -> PictureInfo | None:
        if path is None:
            return None
        if path not in self._memo:
            self._memo[path] = self._read(path, source_ref)
        return self._memo[path]

    def black(self, path: Path | None,
              source_ref: dict[str, Any] | None) -> bool:
        """Whether every pixel of the picture is opaque black (a black
        picture a dissolve to black shows, docs/plan.md Phase 66 item 2),
        once per file; False when it is no picture Pillow opens."""
        if path is None:
            return False
        if path not in self._black:
            self._black[path] = self._all_black(path, source_ref)
        return self._black[path]

    def _all_black(self, path: Path, source_ref: dict[str, Any] | None
                   ) -> bool:
        from PIL import Image

        opened = self._open(path, source_ref)
        if opened is None:
            return False
        try:
            with Image.open(opened) as img:
                if int(getattr(img, "n_frames", 1)) > 1:
                    return False
                low_high = img.convert("RGBA").getextrema()
        except (OSError, ValueError, Image.DecompressionBombError):
            return False
        return low_high == ((0, 0), (0, 0), (0, 0), (255, 255))

    def _open(self, path: Path, source_ref: dict[str, Any] | None
              ) -> Any:
        """The picture's bytes as a file Pillow opens (through the
        `--decoder` hooks), or None for no picture."""
        from io import BytesIO

        from . import decoders as decoder_hooks
        from .assets import sniff_image

        try:
            data = path.read_bytes()
        except OSError:
            return None
        if self.decoders:
            ref = {k: v for k, v in (source_ref or {"path": str(path)}
                                     ).items() if k != "project"}
            data, _steps = decoder_hooks.apply(self.decoders, data, ref)
        fmt, offset = sniff_image(data)
        if fmt is None or fmt == "jxl":
            return None
        return BytesIO(data[offset:])

    def _read(self, path: Path, source_ref: dict[str, Any] | None
              ) -> PictureInfo | None:
        from PIL import Image

        opened = self._open(path, source_ref)
        if opened is None:
            return None
        try:
            with Image.open(opened) as img:
                width, height = img.size
                animated = int(getattr(img, "n_frames", 1)) > 1
                if img.mode in ("RGBA", "LA", "PA", "RGBa", "La") \
                        or "transparency" in img.info:
                    mode = "LA" if img.mode in ("LA", "La") else "RGBA"
                    low = img.convert(mode).getchannel("A").getextrema()[0]
                    opaque = low == 255
                else:
                    opaque = True
        except (OSError, ValueError, Image.DecompressionBombError):
            return None
        return PictureInfo(width, height, opaque, animated)


# ---------------------------------------------------------------------------
# The layer boxes
# ---------------------------------------------------------------------------

def _num(value: float) -> int | float:
    """A box number for the manifest: an int when whole, else rounded to
    three places."""
    rounded = round(value, 3)
    return int(rounded) if rounded == int(rounded) else rounded


def layer_box(state: dict[str, Any], sprite_size: tuple[float, float],
              part: tuple[float, float, float, float],
              trim: tuple[int, int, int, int] | None,
              game: tuple[float, float], stage: tuple[float, float]
              ) -> dict[str, int | float]:
    """One shipped picture's box in stage coordinates: a sprite of
    ``sprite_size`` placed by ``state`` on a ``game``-sized screen, the
    picture ``part`` (x, y, width, height in the sprite's pixels) of it,
    cut to its ``trim`` box (left, top, right, bottom in its own pixels;
    None when shipped whole), scaled to the ``stage``."""
    x, y, zx, zy = sprite_box(state, sprite_size, game)
    px, py, pw, ph = part
    left, top, right, bottom = trim if trim is not None else (0, 0, pw, ph)
    sx, sy = stage[0] / game[0], stage[1] / game[1]
    return {"x": _num((x + (px + left) * zx) * sx),
            "y": _num((y + (py + top) * zy) * sy),
            "width": _num((right - left) * zx * sx),
            "height": _num((bottom - top) * zy * sy)}


def place_layers(records: list[Any], stage: tuple[int, int],
                 game: tuple[int, int] | None) -> None:
    """Give each image, animation or video item whose sprites shipped
    its `layers`, right after its pictures (`file`, `frames`, `poster`,
    `lastFrame`; docs/content-format.md, "Layered pictures"), and each
    text item with sprites over the reader's picture its `layers` after
    its line ("Sprites over the reader's picture"), and its
    ledger entry's ``layers``: each shipped picture's box in the
    ``stage``'s coordinates, placed on a screen of ``game`` pixels (the
    game's own size; the stage's when None), moved by its trim, with a
    moving sprite's `motion` (docs/plan.md Phase 65 item 7) worked out
    against that box, and a solid colour's still filling the stage.
    Records are timeline.ItemRecord; their ``layer_parts`` are the
    sprites the asset pass shipped."""
    screen = game or stage
    for record in records:
        anchor = next((key for key in ("lastFrame", "poster", "file",
                                       "frames") if record.item.get(key)),
                      None)
        text = record.item.get("type") == "text"
        if record.skipped or not record.layer_parts or (anchor is None
                                                        and not text):
            continue
        layers = []
        ledger = []
        for layer in record.layer_parts:
            one, entry = _place_layer(layer, record, screen, stage)
            layers.append(one)
            ledger.append(entry)
        item = record.item
        rest = {k: v for k, v in item.items() if k != "layers"}
        item.clear()
        for key, value in rest.items():
            item[key] = value
            if key == anchor:
                item["layers"] = layers
        if text:
            # A text item's sprites over the reader's picture
            # (docs/content-format.md), after its line.
            item["layers"] = layers
        record.asset_meta["layers"] = ledger


def _place_layer(layer: Any, record: Any, screen: tuple[float, float],
                 stage: tuple[float, float],
                 scale: tuple[float, float] = (1, 1)
                 ) -> tuple[dict[str, Any], dict[str, Any]]:
    """One layer of ``record`` (a timeline.LayerPart) for place_layers:
    its manifest entry and its ledger entry. A `contains` group's layers
    (docs/plan.md Phase 65 item 8) are placed in its box, which is the
    screen's size: their boxes in its coordinates, scaled by its zoom
    (``scale``, for theirs), relative to its corner."""
    from . import motion

    part, sprite, shipped = layer.part, layer.sprite, layer.record
    sx, sy = stage[0] / screen[0], stage[1] / screen[1]
    trim = shipped.asset_meta.get("trimBox")
    group = bool(part.children) and part.rel is None
    if part.generated is not None:
        # A solid colour filling the stage (docs/plan.md Phase 65 item
        # 7).
        box: dict[str, Any] = {"x": 0, "y": 0, "width": stage[0],
                               "height": stage[1]}
    elif group:
        # A `contains` group: a box the screen's size, placed as a
        # sprite of that size (docs/plan.md Phase 65 item 8).
        box = layer_box(dict(sprite.state), screen, (0, 0, *screen), None,
                        screen, stage)
    else:
        box = layer_box(dict(sprite.state), sprite.size,
                        (part.x, part.y, part.width, part.height),
                        tuple(trim) if trim else None, screen, stage)
    if scale != (1, 1):
        box = {"x": _num(box["x"] * scale[0]), "y": _num(box["y"] * scale[1]),
               "width": _num(box["width"] * scale[0]),
               "height": _num(box["height"] * scale[1])}
    one: dict[str, Any] = {}
    entry: dict[str, Any] = {"tag": sprite.tag, "image": sprite.name,
                             "source": sprite.source}
    if shipped.frames:
        # An animated layer (docs/plan.md Phase 65 item 8): its frames,
        # shipped whole, and its pace.
        files = [frame.item["file"] for frame in shipped.frames]
        one["frames"] = files
        one.update(json.loads(part.timing or "{}"))
        # Its frame sounds as the sound pass kept them (docs/plan.md
        # Phase 65 item 9).
        one.pop("frameSounds", None)
        if shipped.item.get("frameSounds"):
            one["frameSounds"] = shipped.item["frameSounds"]
        entry["frames"] = files
        entry["assets"] = [frame.asset for frame in shipped.frames]
    elif "file" in shipped.item:
        one["file"] = shipped.item["file"]
        entry["asset"] = shipped.asset
        entry["file"] = shipped.item["file"]
    one.update(box)
    entry["placement"] = describe(dict(sprite.state))
    if part.generated is not None:
        entry["generated"] = part.generated
    if sprite.motion is not None:
        # Its motion against this part's box (docs/plan.md Phase 65 item
        # 7), the part trimmed as shipped.
        left, top, right, bottom = trim if trim else (
            0, 0, part.width, part.height)
        rect = (part.x + left, part.y + top, right - left, bottom - top)
        try:
            geo = (motion.item_geometry(screen)
                   if part.generated is not None else
                   motion.layer_geometry(dict(sprite.state), screen,
                                         screen, (0, 0, *screen))
                   if group else
                   motion.layer_geometry(dict(sprite.state), screen,
                                         sprite.size, rect))
            got = motion.derive(sprite.motion.program, sprite.motion.outer,
                                geo)
        except motion.NotMotion as why:
            record.notes.append(f"layer motion left out: {why.why}")
            got = None
        if got is not None:
            one["motion"] = motion.scaled(got, sx * scale[0],
                                          sy * scale[1])
            if layer.motion_continues:
                # Its picture changed under the running transform
                # (docs/plan.md Phase 65 item 7b).
                one["motionContinues"] = True
            entry["motion"] = motion.describe(sprite.motion.program)
    if layer.children:
        # Its layers, placed in its box (the screen's size) as Ren'Py
        # places a `contains` block's children, moved with it.
        _x, _y, zx, zy = sprite_box(dict(sprite.state), screen, screen)
        inner = [_place_layer(child, record, screen, stage,
                              (scale[0] * zx, scale[1] * zy))
                 for child in layer.children]
        one["layers"] = [i for i, _e in inner]
        entry["layers"] = [e for _i, e in inner]
    if sprite.zorder:
        entry["zorder"] = sprite.zorder
    if trim:
        entry["trimBox"] = list(trim)
    return one, entry


def summary(records: list[Any], placed: int,
            left_out: dict[str, int]) -> tuple[list[str], dict[str, Any]]:
    """The summary line and the ledger's ``sprites`` record: the sprite
    changes drawn as layers, the items drawn with layers and their
    sprite files, and the sprites left out by kind. No line when the
    walk met no sprite."""
    from .folder_model import layer_pictures, walk_layers

    layered = [r for r in records if not r.skipped and r.item.get("layers")]
    files = {value for r in layered
             for loc, layer, _d in walk_layers(r.item["layers"], "")
             for _l, value in layer_pictures(layer, loc)}
    # Lines drawing sprites over each reader's own picture after a join of
    # different pictures (docs/plan.md Phase 65 item 4b).
    lines = sum(1 for r in records if not r.skipped
                and r.item.get("type") == "text" and "layers" in r.item)
    out = sum(left_out.values())
    record = {"placed": placed, "layeredItems": len(layered),
              "overLines": lines, "spriteFiles": len(files),
              "leftOut": dict(sorted(left_out.items()))}
    if not placed and not out:
        return [], record
    line = (f"sprites: {placed} shown as layers ({len(layered)} items "
            f"with layers, {len(files)} sprite files"
            + (f"; {lines} over the picture each route left"
               if lines else "") + ")")
    if out:
        line += f"; {out} left out (" + ", ".join(
            f"{kind} {n}" for kind, n in sorted(left_out.items())) \
            + "; the ledger's report says why)"
    return [line], record
