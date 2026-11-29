"""Ren'Py's interpolation, `[name]`, filled in where the converter knows
the value (docs/plan.md Phase 60 item 9q; docs/extracting.md, "Variables
in text").

Ren'Py substitutes `[...]` in every text it shows (a line, a speaker's
name, a menu's caption and choices, an image's file name) as it shows
it, from the game's variables then (``renpy/substitutions.py``,
``interpolate``): `[[` is a literal `[`; a field is an expression (a
name, `p.name`, `names[0]`, any Python with ``config.interpolate_exprs``,
on since Ren'Py 7.4), then `!` and conversion flags (`r` repr, `s` str,
`t` the value translated, `i` the value interpolated again, `q` its `{`
doubled, `u` upper case, `l` lower case, `c` its first letter
capitalised), then `:` and a format spec (`[x:.2f]`); `x=` shows the
expression before its value. This module reads a text's fields as that
parser does (``fields``) and fills them from a resolver (``substitute``):
a field the resolver cannot answer is kept as written, `[[` always
becomes `[`, as Ren'Py shows it. kinetic_extract.values finds the
values; kinetic_extract.cli fills the manifest's texts and the language
files'. Standard library only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

FLAGS = frozenset("rstiqulc!")
# Values shown as Python formats them; any other (a Character, a text
# the reader types) goes through the caller's ``show``.
_PLAIN = (str, int, float, bool, type(None), list, tuple, dict)
# How deep `!i` and a Character's own name interpolate again.
DEPTH_MAX = 8


@dataclass(frozen=True)
class Field:
    """One `[...]` of a text: ``start`` and ``end`` its span (brackets
    included), ``expr`` the expression, ``conv`` the conversion flags
    (None for none) and ``fmt`` the format spec (None for none)."""

    start: int
    end: int
    expr: str
    conv: str | None = None
    fmt: str | None = None

    def written(self, text: str) -> str:
        return text[self.start:self.end]


@dataclass(frozen=True)
class Parsed:
    """A text read for its fields: ``pieces`` the literal text (`[[`
    read as `[`) and Fields in order; ``error`` why Ren'Py would refuse
    the text (an open field), in which case the text is not filled."""

    pieces: tuple[str | Field, ...]
    error: str | None = None

    @property
    def fields(self) -> tuple[Field, ...]:
        return tuple(p for p in self.pieces if isinstance(p, Field))


def parse(text: str) -> Parsed:
    """``text``'s literal runs and fields as Ren'Py's parser reads them
    (``renpy.substitutions.parse``): a `[` starts a field unless another
    follows (a literal `[`); inside, brackets nest, parentheses and
    quoted strings are passed over, `!` (not `!=`) starts the flags and
    `:` the format spec, and the field ends at its `]`."""
    pieces: list[str | Field] = []
    lit: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c != "[":
            lit.append(c)
            i += 1
            continue
        if text.startswith("[[", i):
            lit.append("[")
            i += 2
            continue
        got = _field(text, i)
        if isinstance(got, str):
            return Parsed(tuple(pieces) + ("".join(lit) + text[i:],), got)
        if lit:
            pieces.append("".join(lit))
            lit = []
        pieces.append(got)
        i = got.end
    if lit:
        pieces.append("".join(lit))
    return Parsed(tuple(pieces))


def _field(text: str, start: int) -> Field | str:
    """The field opened by the `[` at ``start``, else why Ren'Py refuses
    it (it never ends, or `!` is followed by no conversion flag)."""
    n = len(text)
    pos = start + 1
    cut = mark = pos
    brackets = parens = 0
    expr: str | None = None
    conv: str | None = None
    fmt: str | None = None
    state = "expr"
    while pos < n:
        c = text[pos]
        if state == "expr":
            if c == "(":
                parens += 1
            elif c == ")" and parens:
                parens -= 1
            elif c in "\"'":
                # A string: passed over, a triple-quoted one too.
                chars = 3 if text.startswith(c * 3, pos) else 1
                pos += chars
                while pos < n and not text.startswith(c * chars, pos):
                    pos += 2 if text[pos] == "\\" else 1
                pos += chars - 1
            elif parens:
                pass
            elif c == "[":
                brackets += 1
            elif c == "]":
                if brackets:
                    brackets -= 1
                else:
                    return Field(start, pos + 1, text[cut:pos])
            elif brackets:
                pass
            elif c == "!":
                if text.startswith("!=", pos):
                    pos += 1
                else:
                    expr, state, cut = text[cut:pos], "conv", pos + 1
            elif c == ":":
                expr, state, cut = text[cut:pos], "fmt", pos + 1
        elif state == "conv":
            if c == "]":
                return Field(start, pos + 1, expr or "", text[cut:pos], fmt)
            if c == ":":
                conv, state, cut = text[cut:pos], "fmt", pos + 1
            elif c not in FLAGS:
                if fmt is None:
                    return f"{c!r} is no conversion flag"
                # The `!` was part of the format spec.
                state, pos, cut = "fmt", cut, mark
                continue
        else:  # the format spec
            if c == "]":
                return Field(start, pos + 1, expr or "", conv,
                             text[cut:pos])
            if conv is None and c == "!":
                state, fmt, mark, cut = "conv", text[cut:pos], cut, pos + 1
        pos += 1
    return "the field never ends"


def fields(text: str) -> tuple[Field, ...]:
    """The fields of ``text`` (none when Ren'Py would refuse it)."""
    got = parse(text)
    return () if got.error else got.fields


@dataclass
class Unknown:
    """A value the converter does not know, and why."""

    reason: str

    def __bool__(self) -> bool:
        return False


@dataclass
class Filled:
    """A text with its fields filled: ``text`` as Ren'Py would show it
    where every field is known, the unknown ones kept as written;
    ``kept`` each field kept, with why; ``filled`` each one filled, with
    the text it became."""

    text: str
    kept: list[tuple[Field, str]] = field(default_factory=list)
    filled: list[tuple[Field, str]] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return bool(self.filled)


Resolve = Callable[[str], Any]


def substitute(text: str, resolve: Resolve,
               translate: Callable[[str], str] | None = None,
               show: Callable[[Any, int], Any] | None = None,
               depth: int = 0) -> Filled:
    """``text`` with each field filled from ``resolve(expr)`` (a value,
    or an Unknown: the field is kept as written), its flags and format
    applied as Ren'Py applies them (``renpy.substitutions.convert``):
    `!t` through ``translate`` (the value itself without one), `!i` by
    filling the value's own fields. ``show(value, depth)`` gives the
    text a value shows as (a Character's name filled in: values.shown),
    an Unknown when it cannot. A text Ren'Py would refuse is kept whole.
    `[[` becomes `[`."""
    got = parse(text)
    if got.error:
        return Filled(text, [(f, got.error) for f in got.fields])
    out: list[str] = []
    result = Filled("")
    for piece in got.pieces:
        if isinstance(piece, str):
            out.append(piece)
            continue
        text_of = _fill(piece, resolve, translate, show, depth)
        if isinstance(text_of, Unknown):
            out.append(piece.written(text))
            result.kept.append((piece, text_of.reason))
        else:
            out.append(text_of)
            result.filled.append((piece, text_of))
    result.text = "".join(out)
    return result


def _fill(f: Field, resolve: Resolve, translate: Callable[[str], str] | None,
          show: Callable[[Any, int], Any] | None, depth: int) -> Any:
    code = f.expr.strip()
    if not code:
        return Unknown("an empty field")
    prefix = ""
    conv, fmt = f.conv or "", f.fmt
    if code.endswith("=") and not code.endswith(("==", "!=", "<=", ">=")):
        prefix, code = f.expr, code[:-1].strip()
        if not conv and fmt is None:
            conv = "r"
    value = resolve(code)
    if isinstance(value, Unknown):
        return value
    flags = set(conv)
    if type(value) not in _PLAIN and show is not None:
        # A Character shows its name, a typed or translated text itself.
        value = show(value, depth)
        if isinstance(value, Unknown):
            return value
    if "r" in flags or "s" in flags:
        value = repr(value) if "r" in flags else str(value)
        flags -= {"r", "s"}
    if flags - {"!"}:
        value = str(value) if not isinstance(value, str) else value
        if "t" in flags:
            value = translate(value) if translate is not None else value
        if "i" in flags:
            if depth >= DEPTH_MAX:
                return Unknown("interpolates itself too deep")
            again = substitute(value, resolve, translate, show, depth + 1)
            if again.kept:
                return Unknown(again.kept[0][1])
            value = again.text
        if "q" in flags:
            value = value.replace("{", "{{")
        if "u" in flags:
            value = value.upper()
        if "l" in flags:
            value = value.lower()
        if "c" in flags:
            value = value[:1].capitalize() + value[1:]
    try:
        return prefix + format(value, fmt or "")
    except (ValueError, TypeError) as exc:
        return Unknown(f"its format {fmt!r} does not fit the value ({exc})")
