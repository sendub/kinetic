"""Motion from ATL: Ren'Py's transforms as an item's or a layer's
`motion` (docs/plan.md Phase 65 item 7; docs/extracting.md, "Motion
from ATL"; the format is docs/content-format.md, "Motion").

Ren'Py's ATL moves a displayable's transform properties over time: each
statement sets properties at once or over its time with a warper, and
`parallel`, `block`, `repeat`, `choice` and `on` arrange the
statements. The converter reads an ATL block, with its transform's
arguments bound from constants at the call, in two steps:

- **The program** (``compile_chain``): the block run as Ren'Py runs it,
  on Ren'Py's own properties (`xpos`, `xanchor`, `zoom`, ...), as a list
  of moves, each the properties' values before and after one statement
  over its time, with the clock it starts at. A `parallel` block's
  moves run on the same clock as its siblings'; a `repeat` at the end of
  a block with nothing after it is a loop, the statements before the
  block its lead-in (a track's `loopFrom`), any other `repeat` with a
  count is unrolled; a loop for ever ends its block, the statements
  after it never running (noted); `choice` takes its first branch
  (noted); `on show`
  (or `on replace`), `on appear` or `on start`, then `on default`, is
  the body, and `on hide` the leave tracks.
- **The tracks** (``derive``): each move in the format's properties,
  `zoom`, `xzoom`, `yzoom`, `xalign`, `yalign`, `xoffset`, `yoffset`,
  `rotate`, `alpha`, `blur` and `color`, against the box the picture is
  drawn in: the stage for an item's picture, the layer's box for a
  layer. Ren'Py places a picture's anchor point at its position; the
  format places the picture's align point at the same fraction of its
  box, so a picture's `xanchor` becomes `xalign` (for a layer's part,
  the anchor's point as a fraction of the part) and the position less
  the box's matching point becomes `xoffset`, which keeps a zoom about
  the anchor exact whatever its timing. `rotate_pad`'s growth of the box
  is folded into the offsets; `matrixcolor`'s named matrices are
  multiplied out as Ren'Py does and moved off premultiplied colour.

What the converter cannot read raises ``NotMotion`` with the kind item
1's report counts it by (docs/extracting.md, "Transforms on the scene's
picture"): `timed ATL` (two parallel blocks moving one property, a
counted loop too long to write out), `property` (a property the
format does not draw), `unread` (a computed value, a transform the
converter cannot read), `warper` (a game's warper that is not
arithmetic in its argument), and `contains` and `function`, which later
items read.
"""

from __future__ import annotations

import ast
import math
import operator
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from . import sprites
from .sprites import Absolute, Unplaced, split_top, tokens

# The kinds a statement the converter cannot move is reported by.
TIMED_ATL = sprites.TIMED_ATL
PROPERTY = sprites.PROPERTY
UNREAD = sprites.UNREAD
CONTAINS = "contains"
FUNCTION = "function"
WARPER = "warper"

EPS = 1e-9
# Unrolled steps above this are not written out.
MAX_UNROLLED = 400
# How many points a sampled warper keeps.
SAMPLES = 65


class NotMotion(Exception):
    """Why an ATL block is not motion the converter writes, by kind."""

    def __init__(self, kind: str, why: str) -> None:
        super().__init__(why)
        self.kind = kind
        self.why = why


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------

_BINOPS: dict[type, Callable[[Any, Any], Any]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow}


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def value(text: str, params: dict[str, Any] | None = None) -> Any:
    """``text`` as a constant: a number, a string, a tuple, `absolute(n)`,
    arithmetic on numbers and the transform's parameters, `None`, or a
    product of Ren'Py's named colour matrices; raises NotMotion (unread)
    for anything else."""
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        raise NotMotion(UNREAD, f"`{text}` is no value the converter "
                        "reads") from None
    return _value(node, text, params or {})


def _value(node: ast.AST, text: str, params: dict[str, Any]) -> Any:
    if isinstance(node, ast.Constant) and (
            node.value is None or isinstance(node.value, (int, float, str,
                                                          bool))):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op,
                                                    (ast.USub, ast.UAdd)):
        got = _value(node.operand, text, params)
        sign = -1 if isinstance(node.op, ast.USub) else 1
        if isinstance(got, Absolute):
            return Absolute(sign * got.value)
        if _number(got):
            return sign * got
    if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
        left = _value(node.left, text, params)
        right = _value(node.right, text, params)
        if isinstance(left, Mat) and isinstance(right, Mat) \
                and isinstance(node.op, ast.Mult):
            return left * right
        absolute = isinstance(left, Absolute) or isinstance(right, Absolute)
        a = left.value if isinstance(left, Absolute) else left
        b = right.value if isinstance(right, Absolute) else right
        if _number(a) and _number(b):
            try:
                got = _BINOPS[type(node.op)](a, b)
            except (ZeroDivisionError, OverflowError, ValueError):
                raise NotMotion(UNREAD, f"`{text}` cannot be worked out") \
                    from None
            return Absolute(float(got)) if absolute else got
    if isinstance(node, (ast.Tuple, ast.List)):
        return tuple(_value(e, text, params) for e in node.elts)
    if isinstance(node, ast.Name) and node.id in params:
        return params[node.id]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and not any(k.arg is None for k in node.keywords):
        name = node.func.id
        args = [_value(a, text, params) for a in node.args]
        kwargs = {k.arg: _value(k.value, text, params)
                  for k in node.keywords}
        if name == "absolute" and len(args) == 1 and not kwargs \
                and _number(args[0]):
            return Absolute(float(args[0]))
        if name in ("float", "int") and len(args) == 1 and not kwargs \
                and _number(args[0]):
            return float(args[0]) if name == "float" else int(args[0])
        if name in _MATRICES:
            return _matrix_call(name, args, kwargs, text)
    raise NotMotion(UNREAD, f"`{text}` is computed, not a constant")


# ---------------------------------------------------------------------------
# Colour matrices (renpy/common/00matrixcolor.rpy)
# ---------------------------------------------------------------------------

_LUMA = (0.2126, 0.7152, 0.0722)


def colour(value_: Any, text: str) -> tuple[float, float, float, float]:
    """Ren'Py's `Color(...)` of a `#rgb`, `#rgba`, `#rrggbb` or
    `#rrggbbaa` string or a tuple of 0..255 channels, as 0..1 floats."""
    if isinstance(value_, str):
        hexes = value_.strip().lstrip("#")
        if len(hexes) in (3, 4):
            hexes = "".join(c * 2 for c in hexes)
        if len(hexes) in (6, 8) and re.fullmatch(r"[0-9a-fA-F]+", hexes):
            channels = [int(hexes[k:k + 2], 16) for k in range(0, len(hexes),
                                                                2)]
            if len(channels) == 3:
                channels.append(255)
            return tuple(c / 255  # type: ignore[return-value]
                         for c in channels)
    if isinstance(value_, tuple) and len(value_) in (3, 4) \
            and all(_number(c) for c in value_):
        channels = list(value_) + ([255] if len(value_) == 3 else [])
        return tuple(float(c) / 255  # type: ignore[return-value]
                     for c in channels)
    raise NotMotion(UNREAD, f"`{text}`: no colour the converter reads")


def _matrix_call(name: str, args: list[Any], kwargs: dict[str, Any],
                 text: str) -> "Mat":
    def arg(k: int, key: str, default: Any = None) -> Any:
        got = args[k] if k < len(args) else kwargs.get(key, default)
        if got is None:
            raise NotMotion(UNREAD, f"`{text}`: {name} needs `{key}`")
        return got

    def num(k: int, key: str, default: Any = None) -> float:
        got = arg(k, key, default)
        if not _number(got):
            raise NotMotion(UNREAD, f"`{text}`: `{key}` is not a number")
        return float(got)

    def desat(k: int) -> tuple[float, float, float]:
        got = arg(k, "desat", _LUMA)
        if not (isinstance(got, tuple) and len(got) == 3
                and all(_number(c) for c in got)):
            raise NotMotion(UNREAD, f"`{text}`: `desat` is not three numbers")
        return tuple(float(c) for c in got)  # type: ignore[return-value]

    if name == "IdentityMatrix":
        return Mat((("Identity", ()),))
    if name == "SaturationMatrix":
        return Mat((("Saturation", (num(0, "value"), desat(1))),))
    if name == "TintMatrix":
        return Mat((("Tint", colour(arg(0, "color"), text)),))
    if name == "SepiaMatrix":
        tint = colour(arg(0, "tint", "#ffeec2"), text)
        return Mat((("Tint", tint), ("Saturation", (0.0, desat(1)))))
    if name == "ColorizeMatrix":
        black = colour(arg(0, "black_color"), text)[:3]
        white = colour(arg(1, "white_color"), text)[:3]
        return Mat((("Colorize", (black, white)),))
    kind = name[:-len("Matrix")]
    return Mat(((kind, (num(0, "value", 1.0),)),))


_MATRICES = frozenset({
    "IdentityMatrix", "SaturationMatrix", "TintMatrix", "SepiaMatrix",
    "BrightnessMatrix", "ContrastMatrix", "InvertMatrix", "OpacityMatrix",
    "HueMatrix", "ColorizeMatrix"})


def _lerp(a: Any, b: Any, done: float) -> Any:
    if isinstance(a, tuple):
        return tuple(_lerp(x, y, done) for x, y in zip(a, b))
    return a + (b - a) * done


def _factor(kind: str, params: tuple) -> list[list[float]]:
    """One named matrix's 4x4, as Ren'Py's ``get``."""
    if kind == "Identity":
        return [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    if kind == "Saturation":
        v, (r, g, b) = params

        def i(a: float, bb: float) -> float:
            return a + (bb - a) * v
        return [[i(r, 1), i(g, 0), i(b, 0), 0], [i(r, 0), i(g, 1), i(b, 0), 0],
                [i(r, 0), i(g, 0), i(b, 1), 0], [0, 0, 0, 1]]
    if kind == "Tint":
        r, g, b, a = params
        r, g, b = (1 - (1 - c) * a for c in (r, g, b))
        return [[r, 0, 0, 0], [0, g, 0, 0], [0, 0, b, 0], [0, 0, 0, 1]]
    if kind == "Colorize":
        (br, bg, bb), (wr, wg, wb) = params
        return [[wr - br, 0, 0, br], [0, wg - bg, 0, bg],
                [0, 0, wb - bb, bb], [0, 0, 0, 1]]
    (v,) = params
    if kind == "Brightness":
        return [[1, 0, 0, v], [0, 1, 0, v], [0, 0, 1, v], [0, 0, 0, 1]]
    if kind == "Opacity":
        return [[v, 0, 0, 0], [0, v, 0, 0], [0, 0, v, 0], [0, 0, 0, v]]
    if kind == "Contrast":
        o = v / -2.0 + .5
        return [[v, 0, 0, o], [0, v, 0, o], [0, 0, v, o], [0, 0, 0, 1]]
    if kind == "Invert":
        d = 1.0 - 2 * v
        return [[d, 0, 0, v], [0, d, 0, v], [0, 0, d, v], [0, 0, 0, 1]]
    if kind == "Hue":
        h = math.pi * v / 180.0
        c, s = math.cos(h), math.sin(h)
        lr, lg, lb = 0.213, 0.715, 0.072
        return [
            [lr + c * (1 - lr) + s * (-lr), lg + c * (-lg) + s * (-lg),
             lb + c * (-lb) + s * (1 - lb), 0.0],
            [lr + c * (-lr) + s * 0.143, lg + c * (1 - lg) + s * 0.140,
             lb + c * (-lb) + s * (-0.283), 0.0],
            [lr + c * (-lr) + s * (-(1 - lr)), lg + c * (-lg) + s * lg,
             lb + c * (1 - lb) + s * lb, 0.0],
            [0, 0, 0, 1.0]]
    raise NotMotion(UNREAD, f"matrix {kind}Matrix is not read")


def _matmul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)]
            for i in range(4)]


@dataclass(frozen=True)
class Mat:
    """A `matrixcolor` value: a product of Ren'Py's named matrices, each
    (kind, parameters), left to right as written (the rightmost applied
    first, as Ren'Py's ``_MultiplyMatrix`` does)."""

    factors: tuple[tuple[str, tuple], ...]

    def __mul__(self, other: "Mat") -> "Mat":
        return Mat(self.factors + other.factors)

    def same_shape(self, other: "Mat | None") -> bool:
        """Whether Ren'Py interpolates from ``other`` to this matrix
        (each factor of the same kind), rather than jumping to it."""
        return other is not None and len(other.factors) == len(
            self.factors) and all(a[0] == b[0] for a, b in
                                  zip(self.factors, other.factors))

    def matrix(self) -> list[list[float]]:
        out = _factor("Identity", ())
        for kind, params in self.factors:
            out = _matmul(out, _factor(kind, params))
        return out


IDENTITY = [1.0, 0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 0, 1.0, 0, 0,
            0, 0, 0, 1.0, 0]


def colour_matrix(mat: Mat | None) -> list[float]:
    """The format's 4x5 colour matrix for a `matrixcolor` (None: none):
    Ren'Py applies its 4x4 to premultiplied colour, so with its alpha row
    (0, 0, 0, s) the straight colour is the colour rows over s, the alpha
    column (Ren'Py's offset times alpha) moved into the fifth."""
    if mat is None:
        return list(IDENTITY)
    m = mat.matrix()
    if any(abs(m[3][j]) > 1e-9 for j in range(3)):
        raise NotMotion(PROPERTY, "`matrixcolor` makes alpha from colour, "
                        "which a colour matrix on straight colour cannot")
    s = m[3][3]
    div = s if abs(s) > 1e-9 else 1.0
    out: list[float] = []
    for i in range(3):
        out += [m[i][0] / div, m[i][1] / div, m[i][2] / div, 0.0,
                m[i][3] / div]
    return out + [0.0, 0.0, 0.0, s, 0.0]


# ---------------------------------------------------------------------------
# Warpers (renpy/common/000atl.rpy)
# ---------------------------------------------------------------------------

NAMED_EASES = {"linear": None, "ease": "ease", "easein": "easein",
               "easeout": "easeout"}


def _penner(out: Callable[[float], float]) -> tuple[Callable, Callable,
                                                    Callable]:
    """Ren'Py's easeout_X, easein_X and ease_X from easeout_X."""
    def easein(t: float) -> float:
        return 1 - out(1 - t)

    def both(t: float) -> float:
        return out(t * 2.0) / 2.0 if t < .5 else 1 - out((1 - t) * 2.0) / 2.0
    return out, easein, both


def _bounce_in(t: float) -> float:
    p = 2.75
    s = p * p
    if t < 1.0 / p:
        return s * t * t
    if t < 2.0 / p:
        return 1 + s * ((t - 1.5 / p) ** 2 - (-.5 / p) ** 2)
    if t < 2.5 / p:
        return 1 + s * ((t - 2.25 / p) ** 2 - (-.25 / p) ** 2)
    return 1 + s * ((t - 2.625 / p) ** 2 - (-.125 / p) ** 2)


def _elastic_in(t: float) -> float:
    p = .3
    return 1 + 2 ** (-10 * t) * math.sin((t - p / 4.0) * (2.0 * math.pi) / p)


EXTRA_WARPERS: dict[str, Callable[[float], float]] = {}
for _name, _out in (("quad", lambda t: t ** 2), ("cubic", lambda t: t ** 3),
                    ("quart", lambda t: t ** 4), ("quint", lambda t: t ** 5),
                    ("expo", lambda t: 2 ** (10 * (t - 1))),
                    ("circ", lambda t: 1 - math.sqrt(max(0.0, 1 - t * t))),
                    ("back", lambda t: t * t * ((1.7015 + 1) * t - 1.7015))):
    _o, _i, _b = _penner(_out)
    EXTRA_WARPERS[f"easeout_{_name}"] = _o
    EXTRA_WARPERS[f"easein_{_name}"] = _i
    EXTRA_WARPERS[f"ease_{_name}"] = _b
EXTRA_WARPERS["easein_elastic"] = _elastic_in
EXTRA_WARPERS["easeout_elastic"] = lambda t: 1 - _elastic_in(1 - t)
EXTRA_WARPERS["ease_elastic"] = lambda t: (
    EXTRA_WARPERS["easeout_elastic"](t * 2.0) / 2.0 if t < .5
    else 1 - EXTRA_WARPERS["easeout_elastic"]((1 - t) * 2.0) / 2.0)
EXTRA_WARPERS["easein_bounce"] = _bounce_in
EXTRA_WARPERS["easeout_bounce"] = lambda t: 1 - _bounce_in(1 - t)
EXTRA_WARPERS["ease_bounce"] = lambda t: (
    EXTRA_WARPERS["easeout_bounce"](t * 2.0) / 2.0 if t < .5
    else 1 - EXTRA_WARPERS["easeout_bounce"]((1 - t) * 2.0) / 2.0)
_BUILTIN_CALLS: dict[str, Callable[[float], float]] = {
    "linear": lambda t: t,
    "ease": lambda t: .5 - math.cos(math.pi * t) / 2.0,
    "easein": lambda t: math.cos((1.0 - t) * math.pi / 2.0),
    "easeout": lambda t: 1.0 - math.cos(t * math.pi / 2.0),
    **EXTRA_WARPERS}


def sample(fn: Callable[[float], float], name: str) -> list[float]:
    """A warper as the format's samples: SAMPLES even steps from 0 to 1,
    the first 0 and the last 1."""
    try:
        got = [float(fn(k / (SAMPLES - 1))) for k in range(SAMPLES)]
    except (ArithmeticError, ValueError, TypeError) as exc:
        raise NotMotion(WARPER, f"warper `{name}` fails ({exc})") from None
    if not all(math.isfinite(v) for v in got):
        raise NotMotion(WARPER, f"warper `{name}` is not finite")
    if abs(got[0]) > 1e-6 or abs(got[-1] - 1) > 1e-6:
        raise NotMotion(WARPER, f"warper `{name}` does not run from 0 at "
                        f"the start to 1 at the end ({got[0]:g} .. "
                        f"{got[-1]:g})")
    out = [round(v, 5) for v in got]
    out[0], out[-1] = 0, 1
    return out


# A game's own warper, read without running game code: the function's
# AST is walked by a small evaluator that knows numbers, arithmetic,
# comparisons, `if`, local names, `math`'s functions and constants and
# Ren'Py's warpers, and nothing else.
_MATH = {name: getattr(math, name) for name in (
    "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sqrt", "exp",
    "log", "log10", "log2", "pow", "fabs", "floor", "ceil", "hypot",
    "radians", "degrees", "copysign", "fmod", "pi", "e", "tau")}
_CALLS = {"abs": abs, "min": min, "max": max, "pow": pow, "float": float,
          "int": int, "round": round}
_COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
            ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}


class _Return(Exception):
    def __init__(self, value_: Any) -> None:
        self.value = value_


class _Refuse(Exception):
    pass


def _arith_function(text: str, name: str,
                    others: Callable[[str], Callable[[float], float] | None]
                    ) -> Callable[[float], float]:
    """``text``, a `def name(t):`, as a function of a float evaluated by
    the restricted walker; raises _Refuse with why it is not one."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        raise _Refuse("it does not parse") from None
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        raise _Refuse("it is not one function")
    fn = tree.body[0]
    a = fn.args
    if len(a.args) != 1 or a.vararg or a.kwarg or a.kwonlyargs \
            or a.defaults or getattr(a, "posonlyargs", []):
        raise _Refuse("it does not take one argument")
    arg = a.args[0].arg
    imported: dict[str, Any] = {}

    def is_math(node: ast.AST) -> bool:
        # `math.x`: the module a game imports in its own `init python`,
        # or in the function.
        return isinstance(node, ast.Attribute) \
            and isinstance(node.value, ast.Name) \
            and node.value.id == "math" and node.attr in _MATH \
            and imported.get("math", math) is math

    def expr(node: ast.AST, env: dict[str, Any]) -> Any:
        if isinstance(node, ast.Constant) and _number(node.value):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in env:
                return env[node.id]
            if node.id in imported:
                return imported[node.id]
            raise _Refuse(f"it reads `{node.id}`")
        if is_math(node):
            return _MATH[node.attr]  # type: ignore[attr-defined]
        if isinstance(node, ast.UnaryOp) and isinstance(
                node.op, (ast.USub, ast.UAdd, ast.Not)):
            v = expr(node.operand, env)
            return (-v if isinstance(node.op, ast.USub) else
                    v if isinstance(node.op, ast.UAdd) else not v)
        if isinstance(node, ast.BinOp) and type(node.op) in _BINOPS:
            return _BINOPS[type(node.op)](expr(node.left, env),
                                          expr(node.right, env))
        if isinstance(node, ast.BoolOp):
            vals = [expr(v, env) for v in node.values]
            out = vals[0]
            for v in vals[1:]:
                out = (out and v) if isinstance(node.op, ast.And) \
                    else (out or v)
            return out
        if isinstance(node, ast.Compare) and all(
                type(op) in _COMPARE for op in node.ops):
            left = expr(node.left, env)
            for op, right_node in zip(node.ops, node.comparators):
                right = expr(right_node, env)
                if not _COMPARE[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            return expr(node.body if expr(node.test, env) else node.orelse,
                        env)
        if isinstance(node, ast.Call) and not node.keywords:
            args = [expr(x, env) for x in node.args]
            func = node.func
            if isinstance(func, ast.Name) and func.id in _CALLS \
                    and func.id not in env:
                return _CALLS[func.id](*args)
            if isinstance(func, ast.Name):
                other = others(func.id)
                if other is not None and len(args) == 1:
                    return other(args[0])
            target = expr(func, env) if is_math(func) \
                else imported.get(func.id) if isinstance(func, ast.Name) \
                else None
            if callable(target) and target in _MATH.values():
                return target(*args)
            raise _Refuse(f"it calls `{ast.unparse(func)}`")
        raise _Refuse(f"`{ast.unparse(node)}` is not arithmetic")

    def run(body: list[ast.stmt], env: dict[str, Any]) -> None:
        for stmt in body:
            if isinstance(stmt, ast.Return):
                raise _Return(expr(stmt.value, env) if stmt.value else None)
            if isinstance(stmt, ast.Assign) and all(
                    isinstance(t, ast.Name) for t in stmt.targets):
                v = expr(stmt.value, env)
                for target in stmt.targets:
                    env[target.id] = v  # type: ignore[attr-defined]
            elif isinstance(stmt, ast.AugAssign) and isinstance(
                    stmt.target, ast.Name) and type(stmt.op) in _BINOPS:
                env[stmt.target.id] = _BINOPS[type(stmt.op)](
                    expr(stmt.target, env), expr(stmt.value, env))
            elif isinstance(stmt, ast.If):
                run(stmt.body if expr(stmt.test, env) else stmt.orelse, env)
            elif isinstance(stmt, ast.Import) and all(
                    al.name == "math" and al.asname is None
                    for al in stmt.names):
                imported["math"] = math
            elif isinstance(stmt, ast.ImportFrom) and stmt.module == "math" \
                    and all(al.name in _MATH for al in stmt.names):
                for al in stmt.names:
                    imported[al.asname or al.name] = _MATH[al.name]
            elif isinstance(stmt, ast.Pass) or (
                    isinstance(stmt, ast.Expr)
                    and isinstance(stmt.value, ast.Constant)
                    and isinstance(stmt.value.value, str)):
                continue
            else:
                raise _Refuse(f"`{ast.unparse(stmt).splitlines()[0]}` is not "
                              "arithmetic")

    for deco in fn.decorator_list:
        if ast.unparse(deco) not in ("renpy.atl_warper", "atl_warper"):
            raise _Refuse(f"it has the decorator `@{ast.unparse(deco)}`")

    def call(t: float) -> float:
        try:
            run(fn.body, {arg: t})
        except _Return as done:
            if not _number(done.value):
                raise _Refuse("it returns no number") from None
            return float(done.value)
        except (ArithmeticError, ValueError, TypeError, RecursionError) as exc:
            raise _Refuse(f"it fails at {t:g} ({type(exc).__name__})") \
                from None
        raise _Refuse("it returns nothing")
    call(0.5)
    return call


class GameWarpers:
    """A game's own warpers, from its store's functions (``py_functions``:
    name -> parser.PyDef), each sampled into the format's array once."""

    def __init__(self, py_functions: dict[str, Any] | None = None) -> None:
        self.functions = dict(py_functions or {})
        self._memo: dict[str, list[float] | NotMotion] = {}
        self._calls: dict[str, Callable[[float], float] | None] = {}

    def names(self) -> set[str]:
        return set(self.functions)

    def _callable(self, name: str, depth: int = 0
                  ) -> Callable[[float], float] | None:
        if name in _BUILTIN_CALLS:
            return _BUILTIN_CALLS[name]
        if depth > 4 or name not in self.functions:
            return None
        if name not in self._calls:
            self._calls[name] = None
            try:
                self._calls[name] = _arith_function(
                    self.functions[name].text, name,
                    lambda other: self._callable(other, depth + 1))
            except _Refuse:
                self._calls[name] = None
        return self._calls[name]

    def curve(self, name: str) -> list[float]:
        """Warper ``name``'s samples; raises NotMotion (warper)."""
        if name not in self._memo:
            pydef = self.functions.get(name)
            try:
                if pydef is None:
                    raise _Refuse("no function of that name")
                fn = _arith_function(pydef.text, name, self._callable)
                self._memo[name] = sample(fn, name)
            except _Refuse as why:
                self._memo[name] = NotMotion(
                    WARPER, f"warper `{name}` is not read ({why})")
            except NotMotion as exc:
                self._memo[name] = exc
        got = self._memo[name]
        if isinstance(got, NotMotion):
            raise got
        return got


def warper_test(warpers: GameWarpers) -> Callable[[str], bool]:
    """Whether a word starts an ATL statement as a warper: Ren'Py's, or
    a function of the game's (which Ren'Py takes only when registered as
    one)."""
    names = warpers.names()

    def test(word: str) -> bool:
        return word in NAMED_EASES or word in EXTRA_WARPERS \
            or word in ("pause", "instant") or word in names
    return test


# ---------------------------------------------------------------------------
# ATL statements
# ---------------------------------------------------------------------------

# Ren'Py's transform properties and their aliases
# (renpy/display/transform.py), so a statement's words are read as
# Ren'Py's parser reads them.
RENPY_PROPERTIES = frozenset("""
additive alpha blend blur corner1 corner2 crop crop_relative debug delay
events fit fps matrixanchor matrixcolor matrixtransform maxsize mesh
mesh_pad nearest perspective rotate rotate_pad point_to orientation xrotate
yrotate zrotate shader show_cancels_hide subpixel transform_anchor zoom
xanchoraround xanchor xaround xoffset xpan xpos xsize xtile xzoom
yanchoraround yanchor yaround yoffset ypan ypos ysize ytile yzoom zpos
zzoom xalign yalign align pos anchor xcenter ycenter xycenter offset
xysize size around alignaround angle radius anchorangle anchorradius
""".split())
# Properties that change nothing the format draws.
HARMLESS = frozenset({"subpixel", "nearest", "transform_anchor",
                      "show_cancels_hide", "events", "debug", "fps",
                      "delay"})
_OPERATORS = frozenset({"+", "-", "*", "/", "//", "%", "**"})


@dataclass
class Stmt:
    """One ATL statement, as Ren'Py's parser reads it (``kind``: interp
    (a warper with its time, or none, then properties and expressions),
    repeat, block, parallel, choice, on, contains, function, time,
    event, other)."""

    kind: str
    source: str
    text: str
    warper: str | None = None
    duration: str = "0"
    props: list[tuple[str, str]] = field(default_factory=list)
    exprs: list[str] = field(default_factory=list)
    count: str | None = None
    body: list["Stmt"] = field(default_factory=list)
    branches: list[list["Stmt"]] = field(default_factory=list)
    handlers: dict[str, list["Stmt"]] = field(default_factory=dict)
    unread: str | None = None


def _take(words: list[str], k: int) -> tuple[str, int]:
    """The value starting at word ``k``, operators joining the words
    around them (`0.5 + d`), and the index after it."""
    parts = [words[k]]
    k += 1
    while k < len(words) and (words[k] in _OPERATORS
                              or parts[-1] in _OPERATORS
                              or parts[-1].endswith(tuple(_OPERATORS))):
        parts.append(words[k])
        k += 1
    return " ".join(parts), k


def _clause(text: str, source: str, warpers: Callable[[str], bool],
            extra: list[str] | None = None) -> Stmt | None:
    """One simple statement (Ren'Py's RawMultipurpose and the keyword
    statements on one line), ``extra`` the lines of a warper's block."""
    words = tokens(text)
    if not words:
        return None
    first = words[0]
    if first == "pass" and len(words) == 1:
        return None
    if first == "animation" and len(words) == 1:
        return None
    if first == "repeat":
        return Stmt("repeat", source, text, count=" ".join(words[1:]) or None)
    if first in ("contains", "function", "time", "event"):
        return Stmt(first, source, text)
    stmt = Stmt("interp", source, text)
    k = 0
    if first == "warp":
        stmt.unread = f"`{text}`: a `warp` function is not read"
        return stmt
    if first in RENPY_PROPERTIES:
        pass
    elif len(words) >= 2 and warpers(first):
        stmt.warper = first
        stmt.duration, k = _take(words, 1)
    for line in extra or []:
        words += tokens(line)
    last_expr = False
    while k < len(words):
        word = words[k]
        if word == "pass":
            k += 1
            continue
        if word in ("clockwise", "counterclockwise", "circles", "knot"):
            stmt.unread = f"`{text}`: motion along a circle or a spline " \
                "is not read"
            return stmt
        if word in RENPY_PROPERTIES or word.startswith(("u_", "gl_")):
            if k + 1 >= len(words):
                stmt.unread = f"`{text}`: `{word}` has no value"
                return stmt
            val, k = _take(words, k + 1)
            if k < len(words) and words[k] == "knot":
                stmt.unread = f"`{text}`: a spline (`knot`) is not read"
                return stmt
            stmt.props.append((word, val))
            last_expr = False
            continue
        if last_expr:
            stmt.unread = f"`{text}` is not read"
            return stmt
        val, k = _take(words, k)
        if k < len(words) and words[k] == "with":
            stmt.unread = f"`{text}`: a picture shown with a transition " \
                "is not read"
            return stmt
        stmt.exprs.append(val)
        last_expr = True
    return stmt


def parse_atl(block: Iterable[tuple[int, str, int]], relname: str,
              warpers: Callable[[str], bool]) -> list[Stmt]:
    """An ATL block's statements (``(lineno, text, indent)`` lines),
    consecutive `parallel`, `choice` and `on` blocks merged as Ren'Py
    merges them."""
    lines = list(block)
    out: list[Stmt] = []
    if not lines:
        return out
    top = min(d for _n, _t, d in lines)
    i = 0
    while i < len(lines):
        lineno, text, depth = lines[i]
        j = i + 1
        while j < len(lines) and lines[j][2] > depth:
            j += 1
        children = lines[i + 1:j]
        i = j
        if depth != top:
            continue
        source = f"{relname}:{lineno}"
        if text.endswith(":"):
            head = text[:-1].strip()
            words = head.split()
            first = words[0] if words else ""
            body = parse_atl(children, relname, warpers)
            if first == "block" and len(words) == 1:
                out.append(Stmt("block", source, text, body=body))
            elif first == "parallel" and len(words) == 1:
                if out and out[-1].kind == "parallel":
                    out[-1].branches.append(body)
                else:
                    out.append(Stmt("parallel", source, text,
                                    branches=[body]))
            elif first == "choice":
                if out and out[-1].kind == "choice":
                    out[-1].branches.append(body)
                else:
                    out.append(Stmt("choice", source, text, branches=[body]))
            elif first == "on":
                names = [n.strip() for n in split_top(head[2:], ",")]
                if out and out[-1].kind == "on":
                    stmt = out[-1]
                else:
                    stmt = Stmt("on", source, text)
                    out.append(stmt)
                for name in names:
                    stmt.handlers[name] = body
            elif first == "contains":
                out.append(Stmt("contains", source, text))
            elif len(words) >= 2 and warpers(first):
                got = _clause(head, source, warpers,
                              [t for _n, t, _d in children])
                if got is not None:
                    out.append(got)
            else:
                out.append(Stmt("other", source, text))
            continue
        for clause in split_top(text, ","):
            got = _clause(clause, source, warpers)
            if got is not None:
                out.append(got)
    return out


# ---------------------------------------------------------------------------
# Ren'Py's transform state
# ---------------------------------------------------------------------------

START: dict[str, Any] = {
    **sprites.DEFAULT_STATE, "rotate": None, "rotate_pad": True,
    "alpha": 1.0, "blur": 0.0, "matrix": None}


def set_property(state: dict[str, Any], name: str, got: Any,
                 text: str) -> None:
    """Set Ren'Py property ``name`` to ``got`` in ``state``; raises
    NotMotion for a property the format does not draw."""
    if name in ("zoom", "xzoom", "yzoom"):
        if not _number(got) or (name == "zoom" and got < 0):
            raise NotMotion(PROPERTY if _number(got) else UNREAD,
                            f"`{name} {text}`: a zoom below 0" if
                            _number(got) else f"`{name}` is not a number")
        state[name] = float(got)
        return
    if name in sprites.PLACING:
        try:
            state.update(sprites.property_values(name, got))
        except Unplaced as why:
            raise NotMotion(UNREAD, str(why)) from None
        return
    if name in ("alpha", "blur", "rotate"):
        if got is None and name != "alpha":
            state[name] = None if name == "rotate" else 0.0
            return
        if not _number(got):
            raise NotMotion(UNREAD, f"`{name} {text}` is not a number")
        if name == "alpha":
            state[name] = min(1.0, max(0.0, float(got)))
        elif name == "blur":
            state[name] = max(0.0, float(got))
        else:
            state[name] = float(got)
        return
    if name == "rotate_pad":
        state[name] = bool(got)
        return
    if name == "matrixcolor":
        if got is not None and not isinstance(got, Mat):
            raise NotMotion(UNREAD, f"`matrixcolor {text}` is no product of "
                            "Ren'Py's named matrices")
        state["matrix"] = got
        return
    if name == "additive" and _number(got) and got == 0:
        return
    if name in HARMLESS or name.startswith("gl_"):
        return
    raise NotMotion(PROPERTY, f"property `{name}` is not drawn")


# ---------------------------------------------------------------------------
# The program
# ---------------------------------------------------------------------------

@dataclass
class Move:
    """One statement's change: Ren'Py's state before and after, from
    ``t`` over ``dur`` seconds with ``ease`` (None: linear). ``fold``: a
    change at the clock's start, before any time passes, which sets the
    tracks' `from`; ``loop``: (repeat, period, start) for the loop it
    plays in, ``loop_pass`` 1 for its first pass (from the state the
    loop starts in) and 2 for the pass every later one plays as (from
    where a pass ends); ``jumps``: whether the colour matrix jumps
    rather than moves."""

    t: float
    dur: float
    ease: Any
    before: dict[str, Any]
    after: dict[str, Any]
    fold: bool = False
    loop: tuple[Any, float, float] | None = None
    jumps: bool = False
    loop_pass: int = 0


@dataclass
class Program:
    """An ATL block run as Ren'Py runs it: its start state, moves, the
    state at the reduced-motion pose (``rest``: the end, or the start for
    a motion that loops for ever), its length (``math.inf`` for ever) and
    the leave program (`on hide`)."""

    start: dict[str, Any]
    moves: list[Move]
    rest: dict[str, Any]
    duration: float
    leave: "Program | None" = None
    constructs: set[str] = field(default_factory=set)
    notes: list[str] = field(default_factory=list)

    def key(self) -> str:
        """The program as a string, equal for equal programs."""
        def one(p: Program) -> Any:
            return (sorted(p.start.items(), key=lambda kv: kv[0]),
                    [(m.t, m.dur, m.ease, sorted(m.after.items(),
                                                 key=lambda kv: kv[0]),
                      m.fold, m.loop, m.jumps, m.loop_pass)
                     for m in p.moves])
        return repr((one(self), one(self.leave) if self.leave else None))


@dataclass
class _Ctx:
    """How a block runs: whether nothing comes after it (a `repeat` at
    its end is then a loop, what ran before it the loop's lead-in),
    whether a change before any time passes sets `from`, the loop it
    plays in, and the transform's parameters."""

    terminal: bool
    fold: bool
    loop: tuple[Any, float, float] | None
    params: dict[str, Any]
    depth: int = 0


class _Compiler:
    def __init__(self, transforms: sprites.Transforms,
                 warpers: GameWarpers, relname: str,
                 event: str = "show") -> None:
        self.event = event
        self.transforms = transforms
        self.warpers = warpers
        self.relname = relname
        self.moves: list[Move] = []
        self.constructs: set[str] = set()
        self.notes: list[str] = []
        self.leave: list[Stmt] | None = None
        self.leave_params: dict[str, Any] = {}
        # Each loop for ever: the state its first pass starts from (with
        # the changes at the clock's start that set `from`) and the
        # properties its later passes move, the reduced-motion pose's.
        self.loop_starts: list[tuple[dict[str, Any], set[str]]] = []

    def is_warper(self, word: str) -> bool:
        return warper_test(self.warpers)(word)

    def ease(self, warper: str) -> Any:
        if warper in NAMED_EASES:
            return NAMED_EASES[warper]
        self.constructs.add("warper")
        if warper in EXTRA_WARPERS:
            return sample(EXTRA_WARPERS[warper], warper)
        return self.warpers.curve(warper)

    def number(self, text: str, params: dict[str, Any], what: str) -> float:
        got = value(text, params)
        if not _number(got) or got < 0:
            raise NotMotion(UNREAD, f"{what} `{text}` is not a time")
        return float(got)

    # -- blocks -----------------------------------------------------------

    def run(self, stmts: list[Stmt], t: float, state: dict[str, Any],
            ctx: _Ctx) -> tuple[float, dict[str, Any]]:
        if ctx.depth > 12:
            raise NotMotion(UNREAD, "transforms nested too deep")
        stmts = self.until_endless(stmts, note=True)
        on = next((k for k, s in enumerate(stmts) if s.kind == "on"), None)
        if on is not None:
            # Statements after an `on` never run: it never ends.
            stmts = self.handlers(stmts[:on], stmts[on], ctx)
            # Nor does `default` after an event's handler that loops for
            # ever.
            stmts = self.until_endless(stmts, note=False)
        if stmts and stmts[-1].kind == "repeat":
            body, rep = stmts[:-1], stmts[-1]
            if any(s.kind == "repeat" for s in body):
                raise NotMotion(UNREAD, "`repeat` before the block's end")
            count = None
            if rep.count is not None:
                got = value(rep.count, ctx.params)
                if not isinstance(got, int) or isinstance(got, bool) \
                        or got < 1:
                    raise NotMotion(UNREAD, f"`{rep.text}` is no count")
                count = got
            return self.loop(body, count, t, state, ctx)
        for k, stmt in enumerate(stmts):
            if stmt.kind == "repeat":
                raise NotMotion(UNREAD, "`repeat` before the block's end")
            last = k == len(stmts) - 1
            inner = _Ctx(ctx.terminal and last,
                         ctx.fold, ctx.loop, ctx.params, ctx.depth)
            t, state = self.statement(stmt, t, state, inner)
            if math.isinf(t):
                break
        return t, state

    def until_endless(self, stmts: list[Stmt], note: bool) -> list[Stmt]:
        """``stmts`` up to the first that never ends (docs/plan.md Phase
        65 item 7e): in Ren'Py what follows a loop for ever never runs,
        a `repeat` closing the block included, so the loop is the
        block's end; ``note`` names what is dropped in the ledger."""
        end = next((k for k, s in enumerate(stmts) if self.endless(s)),
                   None)
        if end is None or end == len(stmts) - 1:
            return stmts
        if note:
            loop, dropped = stmts[end], stmts[end + 1:]
            named = [f"`{s.text}` ({s.source})" for s in dropped[:4]]
            if len(dropped) > 4:
                named.append(f"and {len(dropped) - 4} more")
            words = (f"ATL `{loop.text}` at {loop.source} loops for ever, "
                     "so what follows it never runs, as in Ren'Py: "
                     + ", ".join(named))
            if words not in self.notes:
                self.notes.append(words)
        return stmts[:end + 1]

    def endless(self, stmt: Stmt, depth: int = 0) -> bool:
        """Whether ``stmt`` never ends in Ren'Py: a bare `repeat`, a
        block holding a statement that never ends, a `parallel` with
        such a block (it ends with its last block), `choice`'s first
        branch (the one the converter takes), an `on`, or a transform
        the game defines whose block never ends."""
        if depth > 12:
            return False
        kind = stmt.kind
        if kind == "repeat":
            return stmt.count is None
        if kind == "on":
            return True
        if kind == "block":
            return any(self.endless(s, depth + 1) for s in stmt.body)
        if kind == "parallel":
            return any(self.endless(s, depth + 1)
                       for branch in stmt.branches for s in branch)
        if kind == "choice":
            return bool(stmt.branches) and any(
                self.endless(s, depth + 1) for s in stmt.branches[0])
        if kind == "interp" and len(stmt.exprs) == 1 and not stmt.props \
                and stmt.warper is None and stmt.unread is None:
            expr = stmt.exprs[0]
            call = sprites._CALL_RE.match(expr)
            name = call.group(1) if call is not None \
                and expr.endswith(")") else expr
            tdef = self.transforms.defs.get(name)
            if tdef is not None:
                body = parse_atl(tdef.block, tdef.source.rsplit(":", 1)[0],
                                 self.is_warper)
                return any(self.endless(s, depth + 1) for s in body)
        return False

    def handlers(self, before: list[Stmt], on: Stmt,
                 ctx: _Ctx) -> list[Stmt]:
        """The statements an `on` runs as the picture shows: the event's
        handler (`show`, `appear` or `start`) then `default`; its `hide`
        handler is the leave."""
        events = on.handlers
        body = None
        # Ren'Py starts an `on` in `start` and goes to the handler of the
        # event the picture is shown with (`show`, or `replace` for a tag
        # already shown) when it has one; `appear` is read as `show`.
        order = [self.event] + (["appear"] if self.event == "show" else [])
        for name in order + ["start"]:
            if name in events:
                body = events[name]
                self.constructs.add("on show")
                break
        if "hide" in events and self.leave is None:
            self.leave = events["hide"]
            self.leave_params = ctx.params
            self.constructs.add("on hide")
        out = list(before)
        if body is not None:
            out.append(Stmt("block", on.source, on.text, body=body))
        if "default" in events:
            out.append(Stmt("block", on.source, on.text,
                            body=events["default"]))
        return out

    def loop(self, body: list[Stmt], count: int | None, t: float,
             state: dict[str, Any], ctx: _Ctx
             ) -> tuple[float, dict[str, Any]]:
        """A block ending in `repeat`: a loop when nothing comes after it
        (what ran before it, from ``t`` seconds, its lead-in), else
        unrolled (a count) or unread."""
        self.constructs.add("repeat")
        if count == 1:
            return self.run(body, t, state, ctx)
        mark = len(self.moves)
        inner = _Ctx(False, ctx.fold, ctx.loop, ctx.params, ctx.depth + 1)
        t1, s1 = self.run(body, t, state, inner)
        period = t1 - t
        if period <= EPS:
            # A loop that takes no time changes nothing after its first
            # pass.
            return t1, s1
        if ctx.terminal and ctx.loop is None:
            # Its first pass's changes at the clock's start set `from`; the
            # rest of the first pass, from the state the loop starts in,
            # and the moves of a pass from where the first ended, the one
            # every later pass plays as, become the track's loop
            # (`_tracks`).
            info = (count or True, period, t)
            begins = dict(state)
            for move in self.moves[mark:]:
                if move.fold:
                    begins.update(move.after)
                else:
                    move.loop, move.loop_pass = info, 1
            again = _Ctx(False, False, info, ctx.params, ctx.depth + 1)
            mark = len(self.moves)
            t2, s2 = self.run(body, t, s1, again)
            for move in self.moves[mark:]:
                move.loop_pass = 2
            if count is None:
                self.loop_starts.append((begins, {
                    k for m in self.moves[mark:] for k in m.after
                    if not _same(m.after.get(k), m.before.get(k))}))
            return (math.inf if count is None else t + count * period), s2
        if count is None:
            raise NotMotion(TIMED_ATL,
                            "a loop inside a block that goes on after it")
        steps = (len(self.moves) - mark) * count
        if steps > MAX_UNROLLED:
            raise NotMotion(TIMED_ATL, f"`repeat {count}` inside a block "
                            "that goes on after it, too long to write out")
        for _pass in range(count - 1):
            t1, s1 = self.run(body, t1, s1, inner)
        return t1, s1

    def statement(self, stmt: Stmt, t: float, state: dict[str, Any],
                  ctx: _Ctx) -> tuple[float, dict[str, Any]]:
        kind = stmt.kind
        if kind == "block":
            return self.run(stmt.body, t, state, ctx)
        if kind == "parallel":
            return self.parallel(stmt, t, state, ctx)
        if kind == "choice":
            self.constructs.add("choice")
            self.notes.append(
                f"ATL `choice` at {stmt.source}: its first branch of "
                f"{len(stmt.branches)}, as the converter takes it")
            return self.run(stmt.branches[0], t, state, ctx)
        if kind == "contains":
            raise NotMotion(CONTAINS, f"`{stmt.text}` at {stmt.source} holds "
                            "pictures with motion of their own")
        if kind == "function":
            raise NotMotion(FUNCTION, f"`{stmt.text}` at {stmt.source} runs "
                            "a function")
        if kind in ("time", "event", "other"):
            raise NotMotion(UNREAD, f"`{stmt.text}` at {stmt.source} is "
                            "not read")
        return self.interp(stmt, t, state, ctx)

    def parallel(self, stmt: Stmt, t: float, state: dict[str, Any],
                 ctx: _Ctx) -> tuple[float, dict[str, Any]]:
        """`parallel` blocks: each runs from the same moment and state;
        the statement ends with the longest. Two blocks setting one
        property are not read."""
        self.constructs.add("parallel")
        ends: list[float] = []
        merged = dict(state)
        changed: dict[str, int] = {}
        for k, branch in enumerate(stmt.branches):
            end, after = self.run(branch, t, dict(state),
                                  _Ctx(ctx.terminal, ctx.fold, ctx.loop,
                                       ctx.params, ctx.depth + 1))
            ends.append(end)
            for key, val in after.items():
                if not _same(val, state.get(key)):
                    if key in changed and not _same(merged[key], val):
                        raise NotMotion(TIMED_ATL, (
                            f"two `parallel` blocks at {stmt.source} set "
                            f"`{key}`"))
                    changed[key] = k
                    merged[key] = val
        return max(ends, default=t), merged

    def interp(self, stmt: Stmt, t: float, state: dict[str, Any],
               ctx: _Ctx) -> tuple[float, dict[str, Any]]:
        if stmt.unread is not None:
            raise NotMotion(UNREAD, f"{stmt.unread} ({stmt.source})")
        params = ctx.params
        dur = self.number(stmt.duration, params, "time") \
            if stmt.warper else 0.0
        if stmt.exprs:
            if stmt.props or stmt.warper or len(stmt.exprs) != 1:
                raise NotMotion(UNREAD, f"`{stmt.text}` ({stmt.source}) "
                                "shows a picture or names a transform with "
                                "other words")
            return self.expression(stmt, stmt.exprs[0], t, state, ctx)
        new = dict(state)
        for name, text in stmt.props:
            set_property(new, name, value(text, params), text)
        jumps = isinstance(new.get("matrix"), Mat) and not new[
            "matrix"].same_shape(state.get("matrix")) \
            and new["matrix"] != state.get("matrix")
        if stmt.warper in (None, "instant") or dur <= EPS:
            self.add(t, 0.0, None, state, new, ctx)
        elif stmt.warper == "pause":
            self.add(t + dur, 0.0, None, state, new, ctx)
        else:
            if stmt.props:
                self.constructs.add("steps")
            self.add(t, dur, self.ease(stmt.warper), state, new, ctx, jumps)
        if dur > EPS and not stmt.props:
            self.constructs.add("pause")
        return t + dur, new

    def expression(self, stmt: Stmt, expr: str, t: float,
                   state: dict[str, Any], ctx: _Ctx
                   ) -> tuple[float, dict[str, Any]]:
        """A statement that is one expression: a number (a pause), a
        transform the game defines with ATL (run in place, its arguments
        bound), or one the converter places (its properties at once)."""
        try:
            got = value(expr, ctx.params)
        except NotMotion:
            got = None
        if _number(got):
            if got < 0:
                raise NotMotion(UNREAD, f"`{expr}` is no time")
            self.constructs.add("pause")
            return t + float(got), state
        if isinstance(got, str):
            raise NotMotion(UNREAD, f"`{stmt.text}` ({stmt.source}) shows "
                            "another picture")
        call = sprites._CALL_RE.match(expr)
        name = call.group(1) if call is not None and expr.endswith(")") \
            else expr
        tdef = self.transforms.defs.get(name)
        if tdef is not None:
            args = split_top(expr[call.end():-1]) if call is not None \
                and expr.endswith(")") else []
            params = bind(tdef, args, ctx.params)
            stmts = parse_atl(tdef.block, tdef.source.rsplit(":", 1)[0],
                              self.is_warper)
            return self.run(stmts, t, state, _Ctx(
                ctx.terminal, ctx.fold, ctx.loop, params, ctx.depth + 1))
        try:
            props = self.transforms.resolve(expr)
        except Unplaced as why:
            raise NotMotion(UNREAD, str(why)) from None
        new = {**state, **props}
        self.add(t, 0.0, None, state, new, ctx)
        return t, new

    def add(self, t: float, dur: float, ease: Any, before: dict[str, Any],
            after: dict[str, Any], ctx: _Ctx, jumps: bool = False) -> None:
        if all(_same(after.get(k), before.get(k)) for k in after):
            return
        self.moves.append(Move(t, dur, ease, dict(before), dict(after),
                               fold=ctx.fold and t <= EPS and dur <= EPS,
                               loop=ctx.loop, jumps=jumps))


def bind(tdef: sprites.TransformDef, args: list[str],
         outer: dict[str, Any] | None = None) -> dict[str, Any]:
    """A transform's parameters bound from the call's arguments (each a
    constant, or a parameter of the transform calling it), the rest from
    their defaults; raises NotMotion (unread) for a computed one."""
    positional = [a for a in args if not re.match(r"\s*\w+\s*=[^=]", a)]
    keywords = {a.split("=", 1)[0].strip(): a.split("=", 1)[1]
                for a in args if a not in positional}
    names = [p[0] for p in tdef.params]
    if len(positional) > len(names):
        raise NotMotion(UNREAD, f"transform `{tdef.name}` given more "
                        "arguments than it takes")
    params: dict[str, Any] = {}
    for (name, default), arg in zip(tdef.params,
                                    positional + [None] * len(names)):
        text = keywords.get(name, arg)
        given = text is not None
        if text is None:
            text = default
        if text is None:
            raise NotMotion(UNREAD, f"transform `{tdef.name}` needs "
                            f"`{name}`, which is not given")
        try:
            params[name] = value(text, (outer or {}) if given else params)
        except NotMotion:
            raise NotMotion(UNREAD, (
                f"transform `{tdef.name}`'s argument `{name}` is `{text}`, "
                "computed, not a constant")) from None
    return params


def _same(a: Any, b: Any) -> bool:
    if _number(a) and _number(b):
        return abs(a - b) <= 1e-9
    return a == b


# ---------------------------------------------------------------------------
# The chain of transforms a statement applies
# ---------------------------------------------------------------------------

@dataclass
class Element:
    """One transform a `scene`/`show` applies, innermost first: an ATL
    block (``stmts`` with its ``params``) or static properties
    (``props``)."""

    stmts: list[Stmt] | None = None
    params: dict[str, Any] = field(default_factory=dict)
    props: dict[str, Any] | None = None
    label: str = ""


def at_element(expr: str, transforms: sprites.Transforms,
               warpers: Callable[[str], bool]) -> Element:
    """The transform one `at` expression names, as an Element; raises
    NotMotion (unread) for one the converter cannot read."""
    expr = expr.strip()
    call = sprites._CALL_RE.match(expr)
    name = call.group(1) if call is not None and expr.endswith(")") \
        else expr
    tdef = transforms.defs.get(name)
    if tdef is not None:
        args = split_top(expr[call.end():-1]) if call is not None \
            and expr.endswith(")") else []
        params = bind(tdef, args)
        if args:
            params["\0args"] = True
        return Element(parse_atl(tdef.block, tdef.source.rsplit(":", 1)[0],
                                 warpers), params, label=f"`at {expr}`")
    try:
        return Element(props=transforms.resolve(expr), label=f"`at {expr}`")
    except Unplaced as why:
        text = str(why)
        kind = PROPERTY if "not one the converter places" in text else UNREAD
        if "runs over time" in text:
            kind = TIMED_ATL
        raise NotMotion(kind, text) from None


_MULTIPLY = ("zoom", "xzoom", "yzoom", "alpha")


def compile_chain(elements: list[Element], start: dict[str, Any],
                  transforms: sprites.Transforms, warpers: GameWarpers,
                  relname: str, event: str = "show"
                  ) -> tuple[Program, dict[str, Any]]:
    """The program of a chain of transforms (innermost first) on a
    picture whose state starts at ``start``, and the static properties
    of the transforms outside the timed one (``outer``: placement
    properties override, zooms and alpha multiply, a matrix multiplies),
    which ``derive`` applies over its states. At most one transform may
    run over time."""
    compiler = _Compiler(transforms, warpers, relname, event)
    state = {**START, **start}
    timed: Element | None = None
    outer: dict[str, Any] = {}
    for element in elements:
        if element.stmts is None:
            props = element.props or {}
            if timed is None:
                state = sprites.nest(state, props) if any(
                    k in _MULTIPLY for k in props) else {**state, **props}
            else:
                _outer(outer, props)
            continue
        probe = _Compiler(transforms, warpers, relname, event)
        end, after = probe.run(element.stmts, 0.0, dict(state),
                               _Ctx(True, True, None, element.params))
        moving = any(not m.fold for m in probe.moves) or probe.leave
        if element.params.get("\0args"):
            compiler.constructs.add("arguments")
        if not moving:
            if timed is None:
                state = after
            else:
                changed = {k: v for k, v in after.items()
                           if not _same(v, state.get(k))}
                _outer(outer, changed)
            compiler.notes += probe.notes
            compiler.constructs |= probe.constructs - {"repeat", "pause"}
            continue
        if timed is not None:
            raise NotMotion(TIMED_ATL, f"two transforms that run over time "
                            f"({timed.label} and {element.label})")
        timed = element
    if timed is None:
        program = Program(dict(state), [], dict(state), 0.0,
                          constructs=compiler.constructs | {"static"},
                          notes=compiler.notes)
        return program, outer
    end, after = compiler.run(timed.stmts or [], 0.0, dict(state),
                              _Ctx(True, True, None, timed.params))
    # The reduced-motion pose: where the motion ends; a property a loop
    # moves for ever at that loop's start, after its lead-in.
    rest = dict(after)
    for begins, keys in compiler.loop_starts:
        rest.update({k: begins[k] for k in keys if k in begins})
    leave = None
    if compiler.leave:
        hide = _Compiler(transforms, warpers, relname)
        lend, lafter = hide.run(compiler.leave, 0.0, dict(rest),
                                _Ctx(True, True, None,
                                     compiler.leave_params))
        if math.isinf(lend):
            compiler.notes.append("ATL `on hide` loops for ever: no leave "
                                  "tracks")
        else:
            leave = Program(dict(rest), hide.moves, lafter, lend)
    program = Program(dict(state), compiler.moves, rest, end, leave,
                      compiler.constructs, compiler.notes)
    return program, outer


def _outer(outer: dict[str, Any], props: dict[str, Any]) -> None:
    for key, val in props.items():
        if key in _MULTIPLY and key in outer:
            outer[key] = outer[key] * val
        elif key == "matrix" and isinstance(val, Mat) and isinstance(
                outer.get(key), Mat):
            outer[key] = val * outer[key]
        else:
            outer[key] = val


def _effective(state: dict[str, Any], outer: dict[str, Any]
               ) -> dict[str, Any]:
    if not outer:
        return state
    out = dict(state)
    for key, val in outer.items():
        if key in _MULTIPLY:
            out[key] = out[key] * val
        elif key == "rotate":
            out[key] = (out.get(key) or 0.0) + (val or 0.0)
        elif key == "matrix" and isinstance(val, Mat):
            out[key] = val * out[key] if isinstance(out.get(key), Mat) \
                else val
        else:
            out[key] = val
    return out


# ---------------------------------------------------------------------------
# The tracks
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Geometry:
    """Where the format draws a picture: the game's ``screen`` (pixels),
    the picture's own ``canvas`` size, the ``part`` of it shipped (x, y,
    width, height in the canvas's pixels), the ``box`` the part is drawn
    in (x, y, width, height in screen pixels) and the zoom the box shows
    the canvas at (``zoom``: Ren'Py's `zoom` there; ``kx``, ``ky``: the
    box's pixels per canvas pixel)."""

    screen: tuple[float, float]
    canvas: tuple[float, float]
    part: tuple[float, float, float, float]
    box: tuple[float, float, float, float]
    zoom: float = 1.0
    kx: float = 1.0
    ky: float = 1.0

    def __post_init__(self) -> None:
        if not (self.zoom and self.kx and self.ky):
            raise NotMotion(UNREAD, "the picture rests at a zoom of 0")


def item_geometry(screen: tuple[float, float],
                  canvas: tuple[float, float] | None = None) -> Geometry:
    """An item's picture, which fills the stage: a canvas of the
    screen's size unless given."""
    w, h = canvas or screen
    return Geometry(screen, (w, h), (0, 0, w, h), (0, 0, *screen), 1.0,
                    screen[0] / w, screen[1] / h)


def layer_geometry(state: dict[str, Any], screen: tuple[float, float],
                   canvas: tuple[float, float],
                   part: tuple[float, float, float, float]) -> Geometry:
    """A layer's part of a sprite placed by ``state`` (its rest pose)."""
    full = {**sprites.DEFAULT_STATE, **state}
    plain = {**full, "xzoom": abs(full["xzoom"]), "yzoom": abs(full["yzoom"])}
    x, y, zx, zy = sprites.sprite_box(plain, canvas, screen)
    px, py, pw, ph = part
    return Geometry(screen, canvas, part,
                    (x + px * zx, y + py * zy, pw * zx, ph * zy),
                    full["zoom"], zx, zy)


def _pixels(pos: tuple[float, bool], total: float) -> float:
    return pos[0] * total if pos[1] else pos[0]


def derived(state: dict[str, Any], geo: Geometry) -> dict[str, Any]:
    """Ren'Py's state as the format's properties for ``geo``."""
    W, H = geo.screen
    w, h = geo.canvas
    px, py, pw, ph = geo.part
    bx, by, bw, bh = geo.box
    zx = state["zoom"] * state["xzoom"]
    zy = state["zoom"] * state["yzoom"]
    aw, ah = abs(zx) * w, abs(zy) * h

    def anchor(pos: tuple[float, bool], size: float) -> float:
        return pos[0] if pos[1] else (pos[0] / size if size else 0.0)
    ax = anchor(state["xanchor"], aw)
    ay = anchor(state["yanchor"], ah)
    # The part's left edge lies at the canvas's (mirrored when the zoom
    # is) plus its place in it: the canvas's anchor point as a fraction
    # of the part is the align that keeps a zoom about it exact.
    ex = (w - px - pw) if zx < 0 else px
    ey = (h - py - ph) if zy < 0 else py
    alx = (ax * w - ex) / pw if pw else ax
    aly = (ay * h - ey) / ph if ph else ay
    xo = _pixels(state["xpos"], W) + state["xoffset"] - bx - alx * bw
    yo = _pixels(state["ypos"], H) + state["yoffset"] - by - aly * bh
    if state.get("rotate") is not None and state.get("rotate_pad", True):
        # Ren'Py pads a rotated picture's box to its diagonal, placed by
        # the anchor; the format turns the picture about its centre.
        d = math.hypot(aw, ah)
        xo += (d - aw) * (0.5 - ax)
        yo += (d - ah) * (0.5 - ay)
    z0 = geo.zoom or 1.0
    return {
        "zoom": state["zoom"] / z0,
        "xzoom": state["xzoom"] * z0 / geo.kx,
        "yzoom": state["yzoom"] * z0 / geo.ky,
        "xalign": alx, "yalign": aly, "xoffset": xo, "yoffset": yo,
        "rotate": state.get("rotate") or 0.0, "alpha": state["alpha"],
        "blur": state["blur"], "color": colour_matrix(state.get("matrix"))}


NEUTRAL: dict[str, Any] = {
    "zoom": 1.0, "xzoom": 1.0, "yzoom": 1.0, "xalign": 0.5, "yalign": 0.5,
    "xoffset": 0.0, "yoffset": 0.0, "rotate": 0.0, "alpha": 1.0,
    "blur": 0.0, "color": IDENTITY}
ORDER = list(NEUTRAL)
PLACEMENT = frozenset({"zoom", "xzoom", "yzoom", "xalign", "yalign",
                       "xoffset", "yoffset", "rotate"})


def _close(a: Any, b: Any, tol: float = 1e-6) -> bool:
    if isinstance(a, list):
        return all(abs(x - y) <= tol for x, y in zip(a, b))
    return abs(a - b) <= tol


def _fmt(key: str, val: Any) -> Any:
    def num(v: float, places: int) -> int | float:
        r = round(v, places)
        r = 0.0 if r == 0 else r
        return int(r) if r == int(r) else r
    if key == "color":
        return [num(v, 5) for v in val]
    return num(val, 3 if key in ("xoffset", "yoffset", "rotate", "blur")
               else 5)


_Seg = tuple[float, float, Any, Any]


def _steps(key: str, segs: list[_Seg], start: float,
           end: float | None = None) -> tuple[list[dict[str, Any]], float]:
    """``segs`` (time, seconds, value, ease) of ``key`` as a track's steps
    from ``start`` seconds, a pause before each that starts later, and
    one to ``end`` when given; with the time they reach."""
    steps: list[dict[str, Any]] = []
    cursor = start
    for t, dur, to, ease in sorted(segs, key=lambda s: s[0]):
        if t < cursor - 1e-6:
            raise NotMotion(TIMED_ATL, f"two moves of `{key}` overlap "
                            "in time")
        if t > cursor + 1e-6:
            steps.append({"seconds": round(t - cursor, 4)})
            cursor = t
        step: dict[str, Any] = {"to": _fmt(key, to),
                                "seconds": round(dur, 4)}
        if ease is not None:
            step["ease"] = ease
        steps.append(step)
        cursor += dur
    if end is not None and end > cursor + 1e-6:
        steps.append({"seconds": round(end - cursor, 4)})
        cursor = end
    return steps, cursor


def _played(steps: list[dict[str, Any]], value_: Any) -> list[Any]:
    """``steps`` as played from ``value_``: each move to a new value, and
    the time between them holding (a step to the value it is at holds),
    so two lists that play alike compare equal."""
    out: list[Any] = []
    for step in steps:
        if "to" in step and not _close(step["to"], value_):
            out.append(("to", step["to"], step["seconds"],
                        repr(step.get("ease"))))
            value_ = step["to"]
        elif step["seconds"] > 1e-6:
            if out and out[-1][0] == "hold":
                out[-1] = ("hold", round(out[-1][1] + step["seconds"], 4))
            else:
                out.append(("hold", step["seconds"]))
    return out


def _plays_alike(a: list[dict[str, Any]], b: list[dict[str, Any]],
                 value_: Any) -> bool:
    """Whether steps ``a`` and ``b`` played from ``value_`` move alike."""
    pa, pb = _played(a, value_), _played(b, value_)
    if len(pa) != len(pb):
        return False
    for x, y in zip(pa, pb):
        if x[0] != y[0] or not _close(x[1], y[1]) \
                or (x[0] == "to" and (abs(x[2] - y[2]) > 1e-6
                                      or x[3] != y[3])):
            return False
    return True


def _looped(key: str, lead: list[dict[str, Any]], cursor: float,
            initial: Any, loop: tuple[Any, float, float],
            first: list[_Seg], again: list[_Seg]
            ) -> tuple[list[dict[str, Any]], Any, int]:
    """A track's steps around its loop (docs/plan.md Phase 65 item 7c):
    the lead-in ``lead`` (reaching ``cursor`` seconds), a pause to the
    loop's start, then the loop. Ren'Py's first pass starts from the
    state the loop starts in, every later one from where a pass ends:
    when the format's pass, which repeats the later passes' steps from
    the lead-in's end, plays the first pass alike, the loop is those
    steps; else the first pass is written out before them; and a
    property the later passes hold is the first pass alone, no loop.
    With the repeat and `loopFrom` (None, 0: none)."""
    count, period, start = loop
    if cursor > start + 1e-6:
        raise NotMotion(TIMED_ATL, f"`{key}` moves while its loop runs")
    once, _ = _steps(key, first, start, start + period)
    passes, _ = _steps(key, again, start, start + period)
    if start > cursor + 1e-6:
        lead = lead + [{"seconds": round(start - cursor, 4)}]
    if not again:
        return lead + once, None, 0
    begins = next((s["to"] for s in reversed(lead) if "to" in s), initial)
    if _plays_alike(once, passes, begins):
        return lead + passes, count, len(lead)
    rest = True if count is True else count - 1
    if rest is True or rest > 1:
        return lead + once + passes, rest, len(lead) + len(once)
    return lead + once + passes, None, 0


def _tracks(program: Program, geo: Geometry, outer: dict[str, Any],
            leave_of: dict[str, Any] | None = None) -> dict[str, Any]:
    def d(state: dict[str, Any]) -> dict[str, Any]:
        return derived(_effective(state, outer), geo)
    initial = d(program.start)
    # A property's moves before its loop (all of them without one), its
    # loop's first pass and the pass every later one plays as.
    segs: dict[str, list[_Seg]] = {}
    firsts: dict[str, list[_Seg]] = {}
    agains: dict[str, list[_Seg]] = {}
    loops: dict[str, tuple[Any, float, float]] = {}
    for move in program.moves:
        before, after = d(move.before), d(move.after)
        for key in ORDER:
            if _close(before[key], after[key]):
                continue
            if move.fold and key not in segs and key not in firsts \
                    and key not in agains:
                initial[key] = after[key]
                continue
            if move.loop is not None:
                if loops.get(key, move.loop) != move.loop:
                    raise NotMotion(TIMED_ATL, f"two loops move `{key}`")
                loops[key] = move.loop
                into = firsts if move.loop_pass == 1 else agains
            elif key in loops:
                raise NotMotion(TIMED_ATL, f"`{key}` moves after its loop")
            else:
                into = segs
            jump = key == "color" and move.jumps
            into.setdefault(key, []).append(
                (move.t, 0.0 if jump else move.dur, after[key],
                 None if jump else move.ease))
            if jump and move.dur > EPS:
                into[key].append((move.t + move.dur, 0.0, after[key], None))
    out: dict[str, Any] = {}
    for key in ORDER:
        steps, cursor = _steps(key, segs.get(key, []), 0.0)
        loop = loops.get(key)
        repeat, loop_from = None, 0
        if loop is not None:
            steps, repeat, loop_from = _looped(
                key, steps, cursor, initial[key], loop,
                firsts.get(key, []), agains.get(key, []))
        if repeat is None:
            while steps and "to" not in steps[-1]:
                steps.pop()
        if leave_of is not None:
            # A leave track: what the hide handler moves or sets.
            if not steps and _close(initial[key], leave_of[key]):
                continue
        elif not steps and _close(initial[key], NEUTRAL[key]):
            continue
        track: dict[str, Any] = {"from": _fmt(key, initial[key])}
        if steps:
            track["steps"] = steps
            if repeat is not None:
                track["repeat"] = repeat
                if loop_from:
                    track["loopFrom"] = loop_from
        out[key] = track
    if leave_of is None:
        for axis in "xy":
            align = f"{axis}align"
            if align in out and "zoom" not in out \
                    and f"{axis}zoom" not in out:
                del out[align]
            elif align in out and "steps" not in out[align] \
                    and _close(out[align]["from"], 0.5):
                del out[align]
    return out


def derive(program: Program, outer: dict[str, Any], geo: Geometry,
           placement: bool = True) -> dict[str, Any] | None:
    """The format's `motion` for ``program`` drawn in ``geo`` (offsets
    and blur in the screen's pixels), or None when it moves nothing and
    sets nothing the picture does not already show. ``placement``: False
    drops the placement tracks (an item whose canvas differs from the
    screen moves only its alpha, blur and colour)."""
    tracks = _tracks(program, geo, outer)
    if not placement:
        tracks = {k: v for k, v in tracks.items() if k not in PLACEMENT}
    motion: dict[str, Any] = {}
    if tracks:
        motion["tracks"] = tracks
    if program.leave is not None:
        rest = derived(_effective(program.rest, outer), geo)
        leave = _tracks(program.leave, geo, outer, rest)
        if leave:
            motion["leave"] = {"tracks": leave}
    return motion or None


_PLACING = ("xpos", "ypos", "xanchor", "yanchor", "xoffset", "yoffset",
            "rotate")


def places(spec: "Spec") -> bool:
    """Whether a motion places its picture: a position, anchor, offset or
    turn other than Ren'Py's default anywhere in it (a zoom alone does
    not)."""
    program = spec.program
    states = [program.start, program.rest] + [
        s for m in program.moves for s in (m.before, m.after)]
    if program.leave is not None:
        states += [program.leave.start, program.leave.rest] + [
            s for m in program.leave.moves for s in (m.before, m.after)]
    for state in states:
        here = _effective(state, spec.outer)
        if any(here.get(k) != START[k] for k in _PLACING):
            return True
    return False


def scaled(motion: dict[str, Any], sx: float, sy: float) -> dict[str, Any]:
    """``motion`` with its offsets and blur from screen pixels to stage
    pixels (``sx``, ``sy`` stage pixels per screen pixel)."""
    def one(key: str, v: Any) -> Any:
        f = sx if key in ("xoffset", "blur") else sy if key == "yoffset" \
            else None
        return _fmt(key, v * f) if f is not None and f != 1 else v

    def tracks(block: dict[str, Any]) -> dict[str, Any]:
        out = {}
        for key, track in block.items():
            new = {"from": one(key, track["from"])}
            if "steps" in track:
                new["steps"] = [
                    {**s, "to": one(key, s["to"])} if "to" in s else dict(s)
                    for s in track["steps"]]
            for kept in ("repeat", "loopFrom"):
                if kept in track:
                    new[kept] = track[kept]
            out[key] = new
        return out
    out: dict[str, Any] = {}
    if "tracks" in motion:
        out["tracks"] = tracks(motion["tracks"])
    if "leave" in motion:
        out["leave"] = {"tracks": tracks(motion["leave"]["tracks"])}
    return out


@dataclass(frozen=True)
class Spec:
    """A picture's or layer's motion as the walk keeps it: the program,
    the static transforms outside it, and for an item's picture its
    canvas size (None: the screen's); equal by ``key``."""

    key: str
    program: Program = field(compare=False, hash=False)
    outer: dict[str, Any] = field(compare=False, hash=False)
    canvas: tuple[float, float] | None = field(default=None, compare=False,
                                               hash=False)

    @staticmethod
    def of(program: Program, outer: dict[str, Any],
           canvas: tuple[float, float] | None = None) -> "Spec":
        return Spec(program.key() + repr(sorted(outer.items())), program,
                    outer, canvas)


def item_motion(spec: Spec, screen: tuple[float, float]
                ) -> dict[str, Any] | None:
    """An item's picture's `motion` on a game of ``screen`` pixels: drawn
    at the canvas's size when it differs from the screen and the motion
    places the picture (Ren'Py shows such a picture at its own size),
    else filling the stage."""
    plain = derive(spec.program, spec.outer, item_geometry(screen))
    if spec.canvas is None or tuple(spec.canvas) == tuple(screen) \
            or not places(spec):
        return plain
    return derive(spec.program, spec.outer, item_geometry(screen,
                                                          spec.canvas))


# ---------------------------------------------------------------------------
# Counting
# ---------------------------------------------------------------------------

def summary(statements: dict[str, int], records: list[Any]
            ) -> tuple[list[str], dict[str, Any] | None]:
    """The summary line and the ledger's ``motion`` record: the
    statements read as motion by construct, and the items and layers
    shipped with motion; none when there is no motion."""
    kept = [r for r in records if not r.skipped]
    items = sum(1 for r in kept if r.item.get("motion"))
    layers = sum(1 for r in kept for layer in r.item.get("layers") or []
                 if layer.get("motion"))
    total = statements.get("\0total", 0)
    if not total and not items and not layers:
        return [], None
    counts = {k: v for k, v in sorted(statements.items()) if k != "\0total"}
    line = (f"motion: {total} statement{'' if total == 1 else 's'} read as "
            f"motion ({items} items and "
            f"{layers} layers with motion"
            + ("; " + ", ".join(f"{k} {v}" for k, v in counts.items())
               if counts else "") + ")")
    return [line], {"statements": total, "items": items, "layers": layers,
                    "constructs": counts}


def describe(program: Program) -> str:
    """A ledger note's words for a program."""
    names = sorted(program.constructs - {"static"}) or ["still values"]
    length = ("for ever" if math.isinf(program.duration) else
              f"{program.duration:g} s")
    return f"{', '.join(names)}; {length}"


def still_alpha(spec: Spec | None) -> float | None:
    """For a motion of still values only (no steps, no leave), its
    alpha; None for no motion or one that moves."""
    if spec is None:
        return None
    if any(m.dur > EPS or not m.fold for m in spec.program.moves) \
            or spec.program.leave is not None:
        return None
    got = derive(spec.program, spec.outer, item_geometry((100, 100)))
    tracks = (got or {}).get("tracks", {})
    if any("steps" in track for track in tracks.values()):
        return None
    alpha = tracks.get("alpha", {}).get("from", 1)
    return float(alpha)


def place(records: list[Any], stage: tuple[int, int],
          game: tuple[int, int] | None) -> None:
    """Give each item whose picture moves its `motion` (docs/plan.md
    Phase 65 item 7), and `motionContinues` where the walk set it (item
    7b), on a screen of ``game`` pixels (the stage's when
    None), its offsets and blur in the stage's pixels; a motion that
    cannot be drawn there is left out, noted."""
    screen = game or stage
    sx, sy = stage[0] / screen[0], stage[1] / screen[1]
    for record in records:
        spec = getattr(record, "motion", None)
        if record.skipped or spec is None or record.item.get("type") not in (
                "image", "video", "animation"):
            continue
        try:
            got = item_motion(spec, screen)
        except NotMotion as why:
            record.notes.append(f"motion left out: {why.why}")
            continue
        if got is not None:
            record.item["motion"] = scaled(got, sx, sy)
            if getattr(record, "motion_continues", False):
                # Its clock goes on from the picture before (docs/plan.md
                # Phase 65 item 7b).
                record.item["motionContinues"] = True
