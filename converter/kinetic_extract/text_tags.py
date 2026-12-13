"""Ren'Py text tags in Kinetic text (docs/content-format.md, "Text tags";
docs/plan.md Phase 57).

Item text, decision prompts, route labels and their translations may hold
Ren'Py's own text tags, as a converted game's lines already do. The
player honours `{i}`, `{b}`, `{u}` and `{s}` with their closing tags,
drops the tags that only time the text, shows `{p}` as a line break,
hides the text inside `{alt}` and after `{done}` as Ren'Py does, and
keeps the inner text of every other tag; `{{` is a literal brace. The
tags that pace a line cut it into parts (`parts`, docs/plan.md Phase 66
item 6): `{w}` and `{p}` wait for a key, `{w=N}` and `{p=N}` for N
seconds, and `{nw}` moves the line on by itself. This
module is the one Python reading of that rule: the validator warns with
it, and the converter and the author checks count and print shown text
with it. The player has its own TypeScript parser; both pass the shared
cases in docs/text-tags.json.

Standard library only, like the rest of the converter's helpers the
validator imports.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

# The honoured tags, in the order a run's `style` lists them.
HONOURED = ("i", "b", "u", "s")
# Tags that only time the text: the player leaves them out of the drawn
# text (`{w}` ends a part, `{nw}` and `{fast}` change the parts: `parts`).
TIMING = frozenset({"w", "nw", "fast", "cps"})
# `{p}` waits for a click in Ren'Py, then breaks the line: the player ends
# a part there and shows it as a line break.
BREAK = "p"
# The other tag that ends a part.
PAUSE = "w"
# A pause's time: seconds, digits with an optional fraction.
_SECONDS = re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)")
# Text for screen readers only: as in Ren'Py, the player shows nothing
# between `{alt}` and `{/alt}`.
ALT = "alt"
# As in Ren'Py, nothing after `{done}` is shown.
DONE = "done"
# Every other tag Ren'Py defines: the player leaves the tag out and shows
# its inner text. A tag in none of these sets is unknown (a warning): a
# typo, or a game's own custom tag.
OTHER = frozenset({
    "a", "alpha", "axis", "clear", "color", "feature", "font", "image",
    "instance", "k", "noalt", "outlinecolor", "plain", "rb", "rt",
    "shader", "size", "space", "vspace",
})
# The paired tags whose opening and closing the validator checks.
CHECKED = (*HONOURED, ALT)
KNOWN = frozenset(CHECKED) | TIMING | {BREAK, DONE} | OTHER

# Problem kinds, as docs/text-tags.json names them.
UNKNOWN = "unknown"
UNCLOSED = "unclosed"
NOT_OPEN = "not-open"
CROSSED = "crossed"
UNTERMINATED = "unterminated"
BAD_TIME = "bad-time"


@dataclass(frozen=True)
class Run:
    """A stretch of shown text in one style: `style` holds the letters of
    the honoured tags in effect, in the order i, b, u, s ("" for none)."""

    text: str
    style: str = ""


@dataclass(frozen=True)
class Problem:
    """Something in the tags a writer would want to know about. `tag` is
    the tag as written (`{foo}`, `{/b}`); `other` is the tag a crossed
    closer leaves open; `offset` is the index of the tag's `{` in the
    text."""

    kind: str
    tag: str
    offset: int
    other: str = ""

    def message(self) -> str:
        """The validator's wording."""
        if self.kind == UNKNOWN:
            if self.tag in ("{}", "{/}"):
                return (f"empty text tag {self.tag!r}: the player leaves it "
                        "out")
            return (f"unknown text tag {self.tag!r}: the player leaves out "
                    "the tag and shows its text")
        if self.kind == UNCLOSED:
            return f"{self.tag!r} is never closed"
        if self.kind == NOT_OPEN:
            return (f"{self.tag!r} closes a tag that is not open: the player "
                    "leaves it out")
        if self.kind == CROSSED:
            return (f"{self.tag!r} closes {_opener(self.tag)!r} while "
                    f"{self.other!r}, opened after it, is still open")
        if self.kind == BAD_TIME:
            return (f"{self.tag!r} gives no time in seconds: the player "
                    "waits for a key there")
        return (f"{self.tag!r} starts a text tag that never ends: the player "
                "shows it as text")


def _opener(closer: str) -> str:
    return "{" + closer[2:]


@dataclass(frozen=True)
class Parsed:
    """A text read for its tags: the runs the player draws, and the
    problems met, in text order (an unclosed tag at the end)."""

    runs: tuple[Run, ...]
    problems: tuple[Problem, ...] = field(default=())

    @property
    def plain(self) -> str:
        """The text as shown, without style: tags read, `{p}` a newline."""
        return "".join(run.text for run in self.runs)

    @property
    def unknown(self) -> tuple[str, ...]:
        """The unknown tags met, as written, in text order."""
        return tuple(p.tag for p in self.problems if p.kind == UNKNOWN)


# What ends a part of a line (`parts`): a key, a number of seconds, or on
# a `{nw}` line's last part "hold", its text hold.
Wait = Literal["key", "hold"] | float


@dataclass(frozen=True)
class Part:
    """One part of a line: the text up to `end` (an index into the text,
    the `{` of the tag that ends the part; the text's length for the last
    part), which shows `length` code points, and what ends it (`Wait`)."""

    end: int
    length: int
    wait: Wait


@dataclass
class _Mark:
    at: int  # the index of the pause tag's `{`
    count: int  # the code points shown before it
    wait: Literal["key"] | float


@dataclass(frozen=True)
class _Reading:
    parsed: Parsed
    shown: str  # the shown text
    marks: tuple[_Mark, ...]  # pause tags after the last `{fast}`
    base: int  # code points shown at the last `{fast}`, else 0
    no_wait: int  # code points shown at the last `{nw}` after it, else -1


def parse(text: str) -> Parsed:
    """Read `text`'s tags as the player does.

    `{{` is one literal `{`. A `}` outside a tag is literal, so `}}` shows
    as two, as in Ren'Py. A `{` with no `}` after it starts no tag: it and
    the rest of the text show as written (an `unterminated` problem). A
    tag is everything between `{` and the next `}`: a leading `/` makes it
    a closer, a leading `#` a comment (left out), and its name runs to the
    first `=`. A content of `=style` is Ren'Py's style tag (left out, its
    text kept).

    The honoured tags and `{alt}` count: `{i}` turns italic on, its
    closer turns one `{i}` off, so nesting and crossed closers still draw
    sensibly; a closer with nothing open is left out (`not-open`); a
    closer that closes a tag while one opened after it is still open
    draws as written and is reported (`crossed`); a tag still open at the
    end is reported (`unclosed`) and styles, or for `{alt}` hides, the
    rest of the text. Text inside `{alt}` and after `{done}` is not
    shown, but its tags are still read, so a closer after `{done}` still
    closes.

    A `{w}` or `{p}` with a value that is not digits with an optional
    fraction (`{w=abc}`) is a `bad-time` problem: it waits for a key.
    """
    return _read(text).parsed


def _read(text: str) -> _Reading:
    """One reading of `text`'s tags: `parse` and `parts`."""
    runs: list[Run] = []
    problems: list[Problem] = []
    counts = dict.fromkeys(CHECKED, 0)
    done = False
    stack: list[tuple[str, str, int]] = []  # (name, tag as written, offset)
    buf: list[str] = []
    shown: list[str] = []
    marks: list[_Mark] = []
    base = 0
    no_wait = -1
    shown_count = 0

    def show(chars: str) -> None:
        nonlocal shown_count
        if not done and counts[ALT] == 0:
            buf.append(chars)
            shown.append(chars)
            shown_count += len(chars)

    def style() -> str:
        return "".join(name for name in HONOURED if counts[name])

    def flush() -> None:
        if not buf:
            return
        current = style()
        chunk = "".join(buf)
        buf.clear()
        if runs and runs[-1].style == current:
            runs[-1] = Run(runs[-1].text + chunk, current)
        else:
            runs.append(Run(chunk, current))

    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch != "{":
            show(ch)
            i += 1
            continue
        if i + 1 < n and text[i + 1] == "{":
            show("{")
            i += 2
            continue
        end = text.find("}", i + 1)
        if end < 0:
            problems.append(Problem(UNTERMINATED, text[i:i + 20], i))
            show(text[i:])
            break
        content = text[i + 1:end]
        tag = text[i:end + 1]
        offset = i
        i = end + 1
        if content.startswith("#"):
            continue  # a comment
        closer = content.startswith("/")
        body = content[1:] if closer else content
        name, has_value = body.split("=", 1)[0], "=" in body
        if name in CHECKED:
            flush()
            if not closer:
                counts[name] += 1
                stack.append((name, tag, offset))
            elif counts[name] == 0:
                problems.append(Problem(NOT_OPEN, tag, offset))
            else:
                counts[name] -= 1
                at = max(k for k, entry in enumerate(stack)
                         if entry[0] == name)
                if at < len(stack) - 1:
                    problems.append(Problem(CROSSED, tag, offset,
                                            stack[-1][1]))
                del stack[at]
            continue
        if name in (PAUSE, BREAK) and not closer:
            # A part ends here (`parts`); after `{done}` nothing shows, so
            # nothing waits, as in Ren'Py.
            wait: Literal["key"] | float = "key"
            if has_value:
                value = body.split("=", 1)[1]
                if _SECONDS.fullmatch(value):
                    wait = float(value)
                else:
                    problems.append(Problem(BAD_TIME, tag, offset))
            if not done:
                marks.append(_Mark(offset, shown_count, wait))
            if name == BREAK:
                show("\n")
            continue
        if name == "fast" and not closer:
            # The text before it shows at once: its pauses and `{nw}` go.
            marks.clear()
            base = shown_count
            no_wait = -1
            continue
        if name == "nw" and not closer:
            no_wait = shown_count
            continue
        if name == DONE and not closer:
            flush()
            done = True
            continue
        if name in KNOWN or (name == "" and has_value):
            continue  # timing, other and style tags: left out
        problems.append(Problem(UNKNOWN, tag, offset))
    flush()
    for _name, tag, offset in stack:
        problems.append(Problem(UNCLOSED, tag, offset))
    return _Reading(Parsed(tuple(runs), tuple(problems)), "".join(shown),
                    tuple(marks), base, no_wait)


def parts(text: str) -> tuple[Part, ...]:
    """The parts reading on shows `text` in, as the player cuts it
    (docs/content-format.md, "Text tags"), at least one. Each `{w}`,
    `{w=N}`, `{p}` or `{p=N}` ends a part, as in Ren'Py, except:

    - the pauses before the last `{fast}`, and those after `{done}`, end
      none: the text before `{fast}` shows at once;
    - pauses with nothing shown between them are one: a key wait if any
      of them waits for a key, else their times added;
    - a part shows something new: a pause with only spaces and line
      breaks shown since the part before (or the text's start, or its
      `{fast}`) ends no part, and nor does one with only those after it.

    The last part waits for a key, unless a `{nw}` has no code point
    shown after it (and no `{fast}`): then it moves on after its text
    hold ("hold"), or after a timed pause at the end of the text, whose
    seconds it waits. A `{nw}` with text after it is the end of a line an
    `extend` line continues (the converter joins the two into one item),
    and Ren'Py shows that continuation at once."""
    if "{" not in text:
        return (Part(len(text), len(text), "key"),)
    reading = _read(text)
    shown = reading.shown

    def blank(start: int, stop: int) -> bool:
        return shown[start:stop].strip() == ""

    kept: list[_Mark] = []
    for mark in reading.marks:
        if kept and kept[-1].count == mark.count:
            last = kept[-1]
            last.wait = "key" if "key" in (last.wait, mark.wait) \
                else float(last.wait) + float(mark.wait)
            continue
        if blank(kept[-1].count if kept else reading.base, mark.count):
            continue
        kept.append(_Mark(mark.at, mark.count, mark.wait))
    wait: Wait = "hold" if reading.no_wait == len(shown) else "key"
    if kept and blank(kept[-1].count, len(shown)):
        tail = kept.pop()
        if wait == "hold" and tail.wait != "key":
            wait = tail.wait
    return (*(Part(m.at, m.count, m.wait) for m in kept),
            Part(len(text), len(shown), wait))


def held_length(line: tuple[Part, ...], index: int) -> int:
    """The code points the hold of part `index` of `line` counts: those
    it shows that no earlier hold counted, its own and those of the timed
    parts just before it (docs/content-format.md, "Timing")."""
    start = 0
    for part in reversed(line[:index]):
        if not isinstance(part.wait, float):
            start = part.length
            break
    return line[index].length - start


def cut(text: str, limit: int, ellipsis: str = "") -> str:
    """`text` cut to at most `limit` code points with its tags whole, as
    the converter cuts a menu's caption for its decision's prompt
    (docs/plan.md Phase 60 item 9o3f), a choice's text for its route's
    label and its own words (`conditions.fit`, with ``ellipsis`` after
    the text kept, before the closers; item 9o3g); `text` itself when it
    fits.

    The cut never falls inside a tag (`{b}`, `{color=#fff}`), a literal
    `{{` or `[[`, a Ren'Py interpolation (`[name]`) or a `{` or `[` that
    never ends, which all count from their opening character to their
    end. Each tag opened before the cut whose closer the text has after
    it is closed there with that closer as written, the latest opened
    first, inside the limit, so the cut text leaves no tag open that the
    whole one closes: the cut moves back until the closers fit. A tag
    opened right at the cut, with nothing of its text kept, is cut with
    the rest. A text whose tags need no closing is cut where it would be
    with no tags, at `limit` (less the ellipsis), unless that falls
    inside one."""
    if len(text) <= limit:
        return text
    spans: list[tuple[int, int]] = []  # [start, end): no cut inside
    # (opener start, opener end, closer as written, closer start)
    pairs: list[tuple[int, int, str, int]] = []
    stack: list[tuple[str, int, int]] = []  # (name, start, end) still open
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in "{[" and text.startswith(ch * 2, i):
            spans.append((i, i + 2))
            i += 2
            continue
        if ch == "[":
            end = text.find("]", i + 1)
            end = n - 1 if end < 0 else end
            spans.append((i, end + 1))
            i = end + 1
            continue
        if ch != "{":
            i += 1
            continue
        end = text.find("}", i + 1)
        if end < 0:
            spans.append((i, n))
            break
        spans.append((i, end + 1))
        content = text[i + 1:end]
        if not content.startswith("#"):
            closer = content.startswith("/")
            name = (content[1:] if closer else content).split("=", 1)[0]
            if not closer:
                stack.append((name, i, end + 1))
            else:
                at = next((k for k in range(len(stack) - 1, -1, -1)
                           if stack[k][0] == name), None)
                if at is not None:
                    _name, start, stop = stack.pop(at)
                    pairs.append((start, stop, text[i:end + 1], i))
        i = end + 1
    room = limit - len(ellipsis)
    p = room
    while p > 0:
        inside = next((s for s, e in spans if s < p < e), None)
        if inside is not None:
            p = inside
            continue
        still = sorted((start, stop, closer) for start, stop, closer, at
                       in pairs if start < p <= at)
        if still and still[-1][1] == p:
            p = still[-1][0]
            continue
        closing = "".join(closer for _s, _e, closer in reversed(still))
        if p + len(closing) <= room:
            return text[:p] + ellipsis + closing
        p -= 1
    return ellipsis[:limit]


def tag_name(tag: str) -> str:
    """The name of a tag as written: `{/shake=2}` -> `shake`."""
    content = tag[1:-1] if tag.startswith("{") and tag.endswith("}") \
        else tag
    return content.removeprefix("/").split("=", 1)[0]


def unknown_names(text: str) -> frozenset[str]:
    """The names of the unknown tags in `text` (a game's custom tags, or
    typos), openers and closers alike; an empty tag has none."""
    return frozenset(name for name in map(tag_name, parse(text).unknown)
                     if name)


def pause_tags(text: str) -> tuple[tuple[str, int], ...]:
    """The tags in `text` that pace a line (`{w}`, `{w=N}`, `{p}`,
    `{p=N}`, `{nw}`), each as written with the offset of its `{`, in
    text order. Only an item's text is shown in parts; a prompt or a
    route label shows whole (the validator warns of these there). `{{`
    and comments hold none, and a `{` with no `}` after it ends the
    search."""
    found: list[tuple[str, int]] = []
    i = 0
    while (i := text.find("{", i)) >= 0:
        if text.startswith("{{", i):
            i += 2
            continue
        end = text.find("}", i + 1)
        if end < 0:
            break
        content = text[i + 1:end]
        if content.split("=", 1)[0] in (PAUSE, BREAK, "nw"):
            found.append((text[i:end + 1], i))
        i = end + 1
    return tuple(found)


def whole_pause_message(tag: str) -> str:
    """The warning for a tag that paces a line (`pause_tags`) in a prompt
    or a route label, which the player shows whole."""
    left = ("shows it as a line break" if tag_name(tag) == BREAK
            else "leaves it out")
    return (f"{tag!r} paces only an item's line: a prompt or a route label "
            f"shows whole, so the player {left}")


def plain_text(text: str) -> str:
    """`text` as shown: tags read, styles dropped, `{p}` a newline."""
    return parse(text).plain


def shown_length(text: str) -> int:
    """The code points `text` shows, the count the hold rule uses
    (docs/content-format.md, "Timing")."""
    return len(plain_text(text))
