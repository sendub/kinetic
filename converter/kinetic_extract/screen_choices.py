"""Choices made on a screen (docs/plan.md Phase 61 item 8;
docs/extracting.md, "Choices made on a screen").

A `call screen NAME` whose screen's buttons each return a literal
(`action Return("x")`), followed directly by an `if`/`elif`/`else`
chain on `_return` (only `$` lines between, which each route reads
first, item 9), is a menu: kinetic_extract.parser reads the screen
(read_screen, for every `screen` statement of the project) and, at the
`call screen`, makes a MenuRecord whose ``screen`` is a ScreenRecord and
a ``fork`` event whose bodies are the arms the returned values take, as
a menu's choices are read; kinetic_extract.flow and kinetic_extract.
timeline lay it out as any menu. The buttons read:

- `imagebutton` (its picture: `idle`, or `auto` with `%s` made `idle`),
- `textbutton` (its text, plain or in `_()`),
- `button` (the first literal `text` inside it, and the first literal
  `add` inside it as its picture),
- `hotspot` of an `imagemap` (no text, no picture).

A screen stays as before, its reason reported, when a button's action
is anything but `Return` of a literal (an expression, `Return()`, a
list of actions, another action), a button is inside an `if`, `elif`,
`else` or `showif` block or has `sensitive` (offered only sometimes, as
a conditional menu choice), a button is made in a `for` loop, the screen
`use`s another screen, a `timer` or a line other than a button returns a
value, a `key` returns a value no button returns, or fewer than two
buttons return distinct values. A button with no action is passed over
(it does nothing), and so is a `key` returning a value a button returns.

A `timer` whose action jumps to a label (the screen's own, or a
countdown's shown before the `call screen`) adds a last route with no
buttons, the time-out (docs/plan.md Phase 68 item 1c;
kinetic_extract.flow.add_timeouts), labelled in the converter's words.

Each route is the arm the values take: values taking one arm (an
`else`, `in (...)`) are one route, labelled by their words joined with
"or" and with no picture; the label of one value is its words in the
`--condition-names` file (``{"_return": {"x": "Words"}}``, one string or
an object of language tag to words), else a text button's text, else
the value as written.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from . import conditions, text_tags

BUTTONS = ("imagebutton", "textbutton", "button", "hotspot")
# Blocks a button inside is offered only sometimes.
_CONDITIONAL = ("if", "elif", "else", "showif")
# The `--condition-names` key whose object names returned values.
RETURN = "_return"
# A plain or dotted name: a call's function written apart from its
# bracket.
_NAME_RE = re.compile(r"[A-Za-z_][\w.]*")


@dataclass(frozen=True)
class Button:
    """One button of a screen that returns a literal."""

    value: Any
    kind: str              # imagebutton | textbutton | button | hotspot
    text: str | None       # its text (a textbutton's, a button's `text`)
    picture: str | None    # its idle picture as written (a displayable)
    source: str


@dataclass
class Screen:
    """A `screen` statement whose buttons each return a literal."""

    name: str
    source: str
    buttons: list[Button] = field(default_factory=list)


@dataclass
class ScreenRecord:
    """What made a MenuRecord a choice made on a screen: the screen, the
    `if` chain on `_return` after its `call screen`, and per route the
    buttons whose values take it and the arm (its head as written, ""
    for a missing `else`)."""

    screen: Screen
    chain_source: str
    routes: list[list[Button]]
    arms: list[str]
    # The say line before the `call screen` that is the prompt, whole
    # (None when the prompt is the converter's words).
    prompt_text: str | None = None
    prompt_source: str | None = None
    # Per route, where its label's words came from: `names` (the names
    # file), `text` (a button's text) or `value` (the value as written);
    # several joined with ", ".
    label_from: list[str] = field(default_factory=list)


def value_key(value: Any) -> str:
    """A returned value as written, the names file's key for it: a
    string's text, else the literal as Python writes it (`1`, `True`)."""
    return value if isinstance(value, str) else repr(value)


# --------------------------------------------------------------------------
# Reading a screen
# --------------------------------------------------------------------------

def _tokens(text: str) -> list[str]:
    """``text`` split at spaces outside quotes and brackets."""
    out: list[str] = []
    depth, quote, start, i = 0, "", None, 0
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = ""
        elif ch in "\"'`":
            quote = ch
            start = i if start is None else start
        elif ch in "([{":
            depth += 1
            start = i if start is None else start
        elif ch in ")]}":
            depth -= 1
            if depth == 0 and start is not None and i + 1 < len(text) \
                    and (text[i + 1].isalpha() or text[i + 1] == "_"):
                # A bracket closed with a word after it and no space
                # (`Jump("x")tooltip ...`, which Ren'Py reads as two;
                # docs/plan.md Phase 68 item 14b).
                out.append(text[start:i + 1])
                start = None
        elif ch.isspace() and depth <= 0:
            if start is not None:
                out.append(text[start:i])
                start = None
            i += 1
            continue
        elif start is None:
            start = i
        i += 1
    if start is not None:
        out.append(text[start:])
    return out


def _string(token: str | None) -> str | None:
    """A token's text when it is a string literal, plain or wrapped in
    Ren'Py's translation markers `_()` or `__()`; else None."""
    if not token:
        return None
    try:
        node = ast.parse(token.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
            and node.func.id in ("_", "__") and len(node.args) == 1 \
            and not node.keywords:
        node = node.args[0]
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _value_of(token: str | None, props: list[str], key: str) -> str | None:
    """The token after property ``key`` among ``props``. A name and the
    bracket after it are one call when written apart (`action Jump
    ("x")`, which Python allows; docs/plan.md Phase 68 item 7b)."""
    for k, word in enumerate(props[:-1]):
        if word == key:
            value, k = props[k + 1], k + 2
            if k < len(props) and props[k].startswith("(") \
                    and _NAME_RE.fullmatch(value):
                value += props[k]
                k += 1
            # A tuple written with no brackets, `action SetVariable("a",
            # 0), Jump("b")` (docs/plan.md Phase 68 item 14).
            while value.endswith(",") and k < len(props):
                value += " " + props[k]
                k += 1
            return value
    return token


def _action(text: str) -> tuple[Any, str | None]:
    """(the literal a `Return(...)` action returns, None), or (None, why
    it is no such action)."""
    try:
        node = ast.parse(text.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        return None, f"an action the converter does not read ({text})"

    def is_return(n: ast.AST) -> bool:
        return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) \
            and n.func.id == "Return"

    if is_return(node):
        args = list(node.args) + [k.value for k in node.keywords
                                  if k.arg == "value"]
        if not args:
            return None, "Return() returns no value"
        value = conditions.literal_node(args[0])
        if value is conditions.UNKNOWN or value is None:
            return None, (f"Return({ast.unparse(args[0])}) returns a "
                          "computed value, not a literal")
        return value, None
    if isinstance(node, (ast.List, ast.Tuple)):
        return None, f"a list of actions ({text}), not one Return"
    head = node.func if isinstance(node, ast.Call) else node
    name = ast.unparse(head) if isinstance(head, ast.AST) else text
    return None, f"an action other than Return ({name})"


def _children(block: list[tuple[int, str, int]], k: int
              ) -> list[tuple[int, str, int]]:
    """The lines deeper than block line ``k``, after it."""
    depth = block[k][2]
    out = []
    for entry in block[k + 1:]:
        if entry[2] <= depth:
            break
        out.append(entry)
    return out


def _button(kind: str, line: str, kids: list[tuple[int, str, int]],
            source: str) -> tuple[Button | None, str | None]:
    """The button a line (and its block ``kids``) makes: (the button,
    None), (None, None) for one with no action, (None, why) for one the
    converter does not read."""
    head = line[:-1] if line.endswith(":") else line
    tokens = _tokens(head)[1:]
    # The properties at the block's own depth, not inside a block of it
    # (an `at transform:`, a `hbox:` inside a `button`).
    own = min((d for _n, _t, d in kids), default=0)
    for _n, text, depth in kids:
        if depth == own and not text.endswith(":"):
            tokens += _tokens(text)
    first = tokens[0] if tokens else None
    props = tokens[1:] if kind in ("textbutton", "hotspot") else tokens
    if "sensitive" in props:
        return None, (f"button at {source} has `sensitive`: offered only "
                      "sometimes")
    action = _value_of(None, props, "action")
    if action is None:
        return None, None
    value, why = _action(action)
    if why is not None:
        return None, f"button at {source}: {why}"
    text = picture = None
    if kind == "textbutton":
        text = _string(first)
    elif kind == "imagebutton":
        picture = _string(_value_of(None, props, "idle"))
        auto = _string(_value_of(None, props, "auto"))
        if picture is None and auto is not None and "%s" in auto:
            picture = auto.replace("%s", "idle")
        if picture is None:
            # The older form names the idle picture first
            # (`imagebutton "a_idle.png" "a_hover.png" action ...`).
            picture = _string(first)
    elif kind == "button":
        for _n, text_line, _d in kids:
            words = _tokens(text_line.rstrip(":"))
            if len(words) >= 2 and words[0] == "text" and text is None:
                text = _string(words[1])
            if len(words) >= 2 and words[0] == "add" and picture is None:
                picture = _string(words[1])
    return Button(value, kind, text, picture, source), None


def read_screen(head: str, block: list[tuple[int, str, int]],
                relname: str, lineno: int) -> tuple[str, Screen | str] | None:
    """A `screen` statement (``head``, at ``lineno``; ``block`` its lines,
    ``(lineno, text, indent)``): (its name, the Screen of its buttons or
    why it is no choice). None for a line that names no screen."""
    words = head.split()
    if len(words) < 2 or words[0] != "screen":
        return None
    name = words[1].split("(")[0].rstrip(":")
    if not name.isidentifier():
        return None
    source = f"{relname}:{lineno}"
    screen = Screen(name, source)
    keys: list[tuple[Any, str]] = []
    stack: list[tuple[int, str]] = []
    k = 0
    while k < len(block):
        n, text, depth = block[k]
        while stack and stack[-1][0] >= depth:
            stack.pop()
        word = text.split()[0].rstrip(":") if text.split() else ""
        at = f"{relname}:{n}"
        if word in BUTTONS:
            kids = _children(block, k)
            outer = [w for _d, w in stack]
            if any(w in _CONDITIONAL for w in outer):
                return name, (f"button at {at} is inside an `if` or "
                              "`showif` block: offered only sometimes")
            if "for" in outer:
                return name, f"button at {at} is made in a `for` loop"
            button, why = _button(word, text, kids, at)
            if why is not None:
                return name, why
            if button is not None and all(b.value != button.value
                                          or type(b.value) is not
                                          type(button.value)
                                          for b in screen.buttons):
                screen.buttons.append(button)
            k += 1 + len(kids)
            continue
        if word == "use":
            return name, (f"it uses screen {text.split()[1]} at {at}, whose "
                          "buttons the converter does not read")
        if word == "key" and "Return" in text:
            props = _tokens(text)
            value, why = _action(_value_of(None, props, "action") or "")
            if why is not None:
                return name, f"key at {at}: {why}"
            keys.append((value, at))
        elif "Return" in text and "Return(" in text.replace(" (", "("):
            what = "a timer" if word == "timer" else f"`{word}`"
            return name, (f"{what} at {at} returns a value: not a button "
                          "the reader picks")
        if text.endswith(":"):
            stack.append((depth, word))
        k += 1
    values = [b.value for b in screen.buttons]
    for value, at in keys:
        if value not in values:
            return name, (f"key at {at} returns {value_key(value)!r}, which "
                          "no button returns")
    if len(screen.buttons) < 2:
        return name, "fewer than two buttons return a literal"
    return name, screen


# --------------------------------------------------------------------------
# Labels
# --------------------------------------------------------------------------

def value_words(names: dict[str, Any], value: Any, tag: str,
                base: str) -> str | None:
    """The names file's words for a returned value in ``tag`` (its one
    string, or its entry for the language, else the base language's),
    else None."""
    table = names.get(RETURN)
    entry = table.get(value_key(value)) if isinstance(table, dict) else None
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for want in (tag, base):
            found = conditions.match_tag(want, list(entry))
            if found is not None:
                return entry[found]
    return None


def button_label(button: Button, names: dict[str, Any], tag: str,
                 base: str, lookup: Callable[[str], str | None] | None = None,
                 ) -> tuple[str | None, str]:
    """A button's words in ``tag`` and where they came from: the names
    file's (`names`), its text (`text`, through ``lookup``, the
    language's `strings`, when given) or the value as written
    (`value`). With ``lookup`` (a language file), None for words it does
    not translate."""
    words = value_words(names, button.value, tag, base)
    if words is not None:
        return words, "names"
    if button.text is not None and button.text.strip():
        if lookup is not None:
            return lookup(button.text), "text"
        return button.text, "text"
    return (None if lookup is not None else value_key(button.value)), "value"


def route_label(record: Any, k: int, tag: str,
                lookup: Callable[[str], str | None] | None = None,
                ) -> tuple[str | None, str]:
    """Route ``k``'s label in ``tag``: its buttons' words, several joined
    with the converter's "or", cut at the label's limit; and where the
    words came from. With ``lookup``, None when no button's words
    translate (the base label stands)."""
    screen: ScreenRecord = record.screen
    words = conditions.Words(tag)
    parts: list[str] = []
    froms: list[str] = []
    found = False
    for button in screen.routes[k]:
        text, came = button_label(button, record.words_names, tag,
                                  record.words_base, lookup)
        if text is not None and lookup is not None:
            found = True
        if text is None:
            text = button_label(button, record.words_names,
                                record.words_base, record.words_base)[0]
        parts.append(text or value_key(button.value))
        froms.append(came)
    if lookup is not None and not found:
        return None, ", ".join(dict.fromkeys(froms))
    label = parts[0]
    for part in parts[1:]:
        label = words.say("or", first=label, second=part)
    return text_tags.cut(label, conditions.LABEL_MAX, "…"), \
        ", ".join(dict.fromkeys(froms))


def word(record: Any, base: str, names: dict[str, Any]) -> None:
    """Label a screen choice's routes in the ``base`` language with the
    ``names`` file's words, and its prompt when it has no line before it
    (the converter's words, as a menu with no caption's)."""
    record.worded = True
    record.words_base, record.words_names = base, names
    labels, froms = [], []
    for k in range(len(record.screen.routes)):
        if record.is_timeout(k):
            # A timed choice's time-out (docs/plan.md Phase 68 item 1c):
            # the converter's words.
            labels.append(conditions.timeout_label(base))
            froms.append("timeout")
            continue
        label, came = route_label(record, k, base)
        if k < len(record.choice_phrases) \
                and record.choice_phrases[k] is not None:
            # A button offered only on a test the converter cannot tell
            # there: its condition in words (docs/plan.md Phase 68 item
            # 10; conditions.word_menu).
            label = conditions.choice_label(record, k, base,
                                            label or "")[0] or label
        labels.append(label or "")
        froms.append(came)
    record.choices = list(labels)
    record.whole_choices = list(labels)
    record.route_labels = list(labels)
    record.screen.label_from = froms
    if record.prompt_defaulted:
        record.prompt = conditions.default_prompt(base)
        record.lead_text = conditions.Words(base).say(
            conditions.NEXT_MENU)
        record.lead_phrase = conditions.NEXT_MENU


def note(record: Any, decision: dict[str, Any]) -> str:
    """The `branchDetection` note's part for a screen choice."""
    screen: ScreenRecord = record.screen
    said = []
    for route, buttons in zip(decision["routes"], screen.routes):
        if not buttons:
            # A timed choice's time-out (Phase 68 item 1c).
            said.append(f"{route['id']} is the time-out")
            continue
        values = ", ".join(repr(b.value) for b in buttons)
        said.append(f"{route['id']} returns {values}")
    prompt = (f"its prompt the line at {screen.prompt_source}"
              if screen.prompt_source else "its prompt the converter's "
              "words (no line just before it)")
    return (f"a choice made on screen {screen.screen.name} "
            f"({screen.screen.source}), the if chain on _return at "
            f"{screen.chain_source}: " + "; ".join(said) + f"; {prompt}")


def ledger(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The build ledger's `screenChoices`: each decision made from a
    screen, its `call screen` and chain sources, the screen, its prompt's
    source (null for the converter's words) and per route its values,
    label, where the label's words came from and its picture."""
    out = []
    for cand in candidates:
        branch = cand.get("branch")
        record = cand["record"]
        screen = getattr(record, "screen", None)
        if branch is None or screen is None \
                or getattr(record, "hub", None) is not None:
            continue
        kept = cand.get("kept") or range(len(branch["routes"]))
        out.append({
            "decision": branch["id"],
            "source": record.source,
            "screen": screen.screen.name,
            "screenSource": screen.screen.source,
            "chain": screen.chain_source,
            "prompt": screen.prompt_source,
            "routes": [{
                "route": route["id"],
                "label": route["label"],
                "labelFrom": (screen.label_from[k]
                              if k < len(screen.label_from) else "value"),
                "values": [value_key(b.value)
                           for b in screen.routes[k]],
                "arm": screen.arms[k] or None,
                "picture": route.get("picture"),
            } for route, k in zip(branch["routes"], kept)],
        })
    return out
