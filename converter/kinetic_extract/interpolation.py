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

Before that, ``renpy.say`` and ``renpy.menu`` format a line's and a
menu's texts with Python's `%` against the store while
``config.old_substitutions`` is on (the default; Ren'Py 8.5's
``exports/sayexports.py``, ``tag_quoting_dict``): `%(name)s` shows the
store variable ``name``, a text value's `{` doubled, `%%` one `%`; the
`[` fields are filled in what that gives (docs/plan.md Phase 67 item
9b). The parser keeps such a text in that form, its `%%` as written,
when it holds a `%(` (``PERCENT_MARK``), and shows any other one's `%%`
as `%` at once (renpy_lexer.percent_shown), so a text in the story's
texts is formatted with `%` exactly when it holds `%(`.
"""

from __future__ import annotations

import keyword
import re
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
    # The field as written, where its span is of another text (a `[`
    # field of the text its `%` fields were filled in first).
    as_written: str | None = None

    def written(self, text: str) -> str:
        if self.as_written is not None:
            return self.as_written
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


# --------------------------------------------------------------------------
# `%` fields: Ren'Py's old substitutions
# --------------------------------------------------------------------------

# What marks a story text formatted with `%`: one holding it is in
# Python's format form (its `%%` as written), any other shown already.
PERCENT_MARK = "%("
# A `%` field's flags, width, precision and length after its `(key)`, as
# Python's `%` reads them; then its conversion.
_SPEC_RE = re.compile(r"[-+ #0]*(\*|\d+)?(?:\.(\*|\d*))?[hlL]?")
_CONVERSIONS = frozenset("diouxXeEfFgGcrsa")


def percent_quoted(text: str) -> str:
    """A text Ren'Py shows as it is (a `show text` string, a `strings`
    block's translation) in the story texts' form: one holding a `%(`
    with its `%` doubled, so formatting it gives it back; any other as it
    is."""
    return text.replace("%", "%%") if PERCENT_MARK in text else text


def percent_join(first: str, then: str) -> str:
    """Two story texts joined, as Ren'Py joins an `extend` line's text to
    its line's as written, before formatting the whole: where the join
    holds a `%(`, a part in shown form is put in format form first."""
    joined = first + then
    if PERCENT_MARK not in joined:
        return joined
    return "".join(p if PERCENT_MARK in p else p.replace("%", "%%")
                   for p in (first, then))


def percent_parse(text: str) -> Parsed:
    """``text`` read as Python's `%` reads it against a mapping, Ren'Py's
    store: `%%` a literal `%`, `%(key)` then flags, width, precision and
    a conversion a Field (``expr`` the key, ``conv`` the rest after it,
    such as ``s`` or ``-6.2f``). A `%` that starts neither stays as
    written (Ren'Py would refuse the text; docs/plan.md Phase 67 item 9
    keeps it). ``error`` says why Python refuses a `%(` field (its key
    never closes, a `*` width, no conversion), that field the last."""
    pieces: list[str | Field] = []
    lit: list[str] = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        nxt = text[i + 1:i + 2]
        if c != "%" or nxt not in "%(" or not nxt:
            lit.append(c)
            i += 1
            continue
        if nxt == "%":
            lit.append("%")
            i += 2
            continue
        got, error = _percent_field(text, i)
        if lit:
            pieces.append("".join(lit))
            lit = []
        pieces.append(got)
        if error is not None:
            return Parsed(tuple(pieces) + (text[got.end:],), error)
        i = got.end
    if lit:
        pieces.append("".join(lit))
    return Parsed(tuple(pieces))


def _percent_field(text: str, start: int) -> tuple[Field, str | None]:
    """The `%(` field at ``start`` as Python reads it, and why Python
    refuses it (None when it does not)."""
    n = len(text)
    pos, depth = start + 2, 1
    while pos < n and depth:
        depth += {"(": 1, ")": -1}.get(text[pos], 0)
        pos += 1
    if depth:
        return Field(start, n, text[start + 2:]), \
            "its key never closes (incomplete format key)"
    key = text[start + 2:pos - 1]
    spec = _SPEC_RE.match(text, pos)
    assert spec is not None
    end = spec.end()
    if "*" in spec.group(0):
        return Field(start, end, key, text[pos:end]), \
            "a `*` takes a width from no argument"
    if end >= n:
        return Field(start, n, key, text[pos:]), \
            "it ends with no conversion (incomplete format)"
    conv = text[pos:end + 1]
    got = Field(start, end + 1, key, conv)
    if text[end] not in _CONVERSIONS:
        return got, f"{text[end]!r} is no conversion of Python's `%`"
    return got, None


def percent_names(text: str | None) -> set[str]:
    """The store names ``text``'s `%(name)s` fields show."""
    if not text or PERCENT_MARK not in text:
        return set()
    return {f.expr for f in percent_parse(text).fields
            if _store_name(f.expr)}


def _store_name(key: str) -> bool:
    return key.isidentifier() and not keyword.iskeyword(key)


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
               depth: int = 0, percent: bool = False) -> Filled:
    """``text`` with each field filled from ``resolve(expr)`` (a value,
    or an Unknown: the field is kept as written), its flags and format
    applied as Ren'Py applies them (``renpy.substitutions.convert``):
    `!t` through ``translate`` (the value itself without one), `!i` by
    filling the value's own fields. ``show(value, depth)`` gives the
    text a value shows as (a Character's name filled in: values.shown),
    an Unknown when it cannot. A text Ren'Py would refuse is kept whole.
    `[[` becomes `[`. With ``percent`` (a line's or a menu's text, which
    Ren'Py formats with `%` first), a text holding a `%(` has its `%`
    fields filled first (percent_fill)."""
    if percent and PERCENT_MARK in text:
        return _percent_then_fields(text, resolve, translate, show, depth)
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


def _percent_then_fields(text: str, resolve: Resolve,
                         translate: Callable[[str], str] | None,
                         show: Callable[[Any, int], Any] | None,
                         depth: int) -> Filled:
    """``text`` formatted with `%` as Ren'Py's ``renpy.say`` formats it
    (percent_fill), then its `[` fields filled in what that gives, as
    Ren'Py fills them after (a value's own `[` fields too)."""
    first = percent_fill(text, resolve, show, depth)
    if percent_parse(text).error:
        # A text Python refuses, kept whole.
        return first
    rest = substitute(first.text, resolve, translate, show, depth)

    def moved(f: Field) -> Field:
        return Field(f.start, f.end, f.expr, f.conv, f.fmt,
                     f.written(first.text))

    return Filled(rest.text,
                  first.kept + [(moved(f), why) for f, why in rest.kept],
                  first.filled + [(moved(f), got)
                                  for f, got in rest.filled])


def percent_fill(text: str, resolve: Resolve,
                 show: Callable[[Any, int], Any] | None = None,
                 depth: int = 0) -> Filled:
    """``text`` formatted as Ren'Py formats a line's and a menu's texts
    (``what % tag_quoting_dict``, Ren'Py 8.5's ``exports/sayexports.py``
    and ``menuexports.py``): `%%` one `%`, each `%(name)s` field the
    store variable ``name`` from ``resolve`` (a text's `{` doubled, as
    ``TagQuotingDict`` doubles it), formatted by its flags, width,
    precision and conversion as Python formats it. A field the converter
    cannot fill (an unknown value, a key that is no variable's name, a
    format that does not fit the value) is kept as written, its `[`
    doubled for the `[` fields read after; a text Python refuses is kept
    whole."""
    got = percent_parse(text)
    if got.error:
        return Filled(text, [(f, got.error) for f in got.fields[-1:]])
    out: list[str] = []
    result = Filled("")
    for piece in got.pieces:
        if isinstance(piece, str):
            out.append(piece)
            continue
        shown = _percent_value(piece, resolve, show, depth)
        if isinstance(shown, Unknown):
            out.append(piece.written(text).replace("[", "[["))
            result.kept.append((piece, shown.reason))
        else:
            out.append(shown)
            result.filled.append((piece, shown))
    result.text = "".join(out)
    return result


def _percent_value(f: Field, resolve: Resolve,
                   show: Callable[[Any, int], Any] | None,
                   depth: int) -> Any:
    key, spec = f.expr, "%" + (f.conv or "")
    if not _store_name(key):
        return Unknown(f"is no variable's name: Ren'Py shows "
                       f"<{key} unbound>")
    value = resolve(key)
    if isinstance(value, Unknown):
        return value
    is_text = isinstance(value, str)
    if type(value) not in _PLAIN:
        # A Character shows its name, a translated text itself.
        shown = show(value, depth) if show is not None else \
            value if is_text else Unknown("is no text or number")
        if isinstance(shown, Unknown):
            return shown
        if not is_text and spec[-1] != "s":
            return Unknown(f"is no text or number, which {spec!r} "
                           "formats as the converter cannot tell")
        value = str(shown)
    if is_text:
        value = value.replace("{", "{{")
    try:
        return spec % (value,)
    except (TypeError, ValueError, OverflowError) as exc:
        return Unknown(f"its format {spec!r} does not fit the value "
                       f"({exc})")
