"""A game's custom text tags (docs/plan.md Phase 64 item 13;
docs/extracting.md, "Custom text tags").

Ren'Py games define text tags of their own in Python
(``config.custom_text_tags``, ``config.self_closing_custom_text_tags``),
which the converter cannot run. Their lines keep the tags as written: the
player leaves an unknown tag out and shows its text, and the validator
warns. A statement hook's module (kinetic_extract.statement_hooks) may
say what each one becomes, in a table:

    TEXT_TAGS = {
        "shout": "b",            # {shout}x{/shout} -> {b}x{/b}
        "red": "color=#ff0000",  # {red}x{/red} -> {color=#ff0000}x{/color}
        "big": "size",           # {big=40}x{/big} -> {size=40}x{/size}
        "shake": None,           # {shake}x{/shake} -> x
        "aside": "drop",         # {aside}x{/aside} -> nothing
    }

- A Kinetic tag (docs/content-format.md, "Text tags": one the player
  knows, ``{b}``, ``{color}``, ``{w}``, ...), with or without a value:
  the tag is written as that one, its closer as that one's closer. A tag
  given without a value keeps the custom tag's own (``{big=40}`` above).
- ``None``: the tag and its closer are left out, their text kept.
- ``"drop"``: the tag is left out with its text, through its closer (a
  tag of the same name inside counts, so nesting holds); a tag with no
  closer after it (a self-closing one) is left out alone.

A name is a custom tag's (letters, digits, ``_`` and ``-``, not one of
the tags the player knows); a bad table stops the run before any work
(a usage error). The table applies to every text the converter writes
that may hold tags: item text, decision prompts and route labels, and
their translations in the language files, with each translation's
``from`` following its base. A prompt or label made longer is cut to its
limit again, its tags whole (text_tags.cut).

A tag the table does not name is kept as written and counted by name in
the summary and the ledger's ``customTextTags`` (``kinetic report``
counts them in a folder too).
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from . import text_tags
from .conditions import LABEL_MAX, PROMPT_MAX
from .language_file import base_hash

DROP = "drop"

_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")


class TextTagsError(ValueError):
    """A TEXT_TAGS table that is not one."""


def check_table(table: Any) -> dict[str, str | None]:
    """``table`` (a module's TEXT_TAGS) when each entry is a custom tag's
    name and an action; else TextTagsError naming the first problem."""
    if not isinstance(table, dict):
        raise TextTagsError(f"TEXT_TAGS is {type(table).__name__}, not a "
                            "dict of tag names")
    for name, action in table.items():
        where = f"TEXT_TAGS[{name!r}]"
        if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
            raise TextTagsError(f"{where}: a tag name is letters, digits, "
                                "_ and -, starting with a letter or _")
        if name in text_tags.KNOWN:
            raise TextTagsError(f"{where}: {{{name}}} is one of the tags "
                                "the player knows, not a custom tag")
        if action is None or action == DROP:
            continue
        if not isinstance(action, str):
            raise TextTagsError(
                f"{where} is {type(action).__name__}: give a Kinetic tag "
                "(\"b\", \"color=#ff0000\"), None or \"drop\"")
        to = action.partition("=")[0]
        if to not in text_tags.KNOWN:
            raise TextTagsError(
                f"{where}: {action!r} is not a tag the player knows (b, "
                "i, u, s, color, size, ...; docs/content-format.md, "
                "\"Text tags\"), None or \"drop\"")
        if any(ch in action for ch in "{}") or "\n" in action:
            raise TextTagsError(f"{where}: {action!r} holds a brace or a "
                                "line break")
    return table


def _closer_end(text: str, start: int, name: str) -> int | None:
    """The index just past the closer of a ``{name}`` opened before
    ``start``, counting ``{name}`` tags opened in between; None when it
    has none."""
    depth = 1
    i, n = start, len(text)
    while i < n:
        if text[i] != "{":
            i += 1
            continue
        if text.startswith("{{", i):
            i += 2
            continue
        end = text.find("}", i + 1)
        if end < 0:
            return None
        content = text[i + 1:end]
        i = end + 1
        if content.startswith("#"):
            continue
        closer = content.startswith("/")
        if text_tags.tag_name(content) != name:
            continue
        depth += -1 if closer else 1
        if depth == 0:
            return i
    return None


def rewrite(text: str, table: dict[str, str | None]
            ) -> tuple[str, frozenset[str]]:
    """``text`` with the table's tags rewritten or left out, and the
    names of those it met."""
    if "{" not in text or not table:
        return text, frozenset()
    out: list[str] = []
    met: set[str] = set()
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch != "{":
            out.append(ch)
            i += 1
            continue
        if text.startswith("{{", i):
            out.append("{{")
            i += 2
            continue
        end = text.find("}", i + 1)
        if end < 0:
            out.append(text[i:])
            break
        content = text[i + 1:end]
        tag = text[i:end + 1]
        i = end + 1
        name = text_tags.tag_name(content)
        if content.startswith("#") or name not in table:
            out.append(tag)
            continue
        met.add(name)
        action = table[name]
        closer = content.startswith("/")
        if action is None:
            continue
        if action == DROP:
            if not closer:
                after = _closer_end(text, i, name)
                i = after if after is not None else i
            continue
        to, eq, _value = action.partition("=")
        if closer:
            out.append("{/" + to + "}")
        elif eq:
            out.append("{" + action + "}")
        else:
            _name, own_eq, own_value = content.partition("=")
            out.append("{" + to + own_eq + own_value + "}")
    return "".join(out), frozenset(met)


class Applied:
    """What the table did, and the custom tags left as written, counted
    per name in texts."""

    def __init__(self, table: dict[str, str | None]) -> None:
        self.table = table
        self.mapped: Counter[str] = Counter()
        self.unmapped: Counter[str] = Counter()

    def text(self, text: str, limit: int | None = None) -> str:
        """``text`` rewritten (cut to ``limit`` again when it grew past
        it), counted."""
        new, met = rewrite(text, self.table)
        self.mapped.update(met)
        if limit is not None and len(new) > limit:
            new = text_tags.cut(new, limit)
        self.unmapped.update(text_tags.unknown_names(new))
        return new

    def record(self) -> dict[str, Any] | None:
        """The ledger's ``customTextTags``, or None with nothing to say."""
        if not self.table and not self.unmapped:
            return None
        out: dict[str, Any] = {}
        if self.table:
            out["mapped"] = {name: {"to": self.table[name],
                                    "texts": self.mapped[name]}
                             for name in sorted(self.table)}
        out["unmapped"] = dict(_by_count(self.unmapped))
        return out

    def summary(self) -> list[str]:
        """The summary's lines."""
        lines = []
        if self.table:
            parts = []
            for name in sorted(self.table):
                action = self.table[name]
                what = ("left out, text kept" if action is None else
                        "left out with its text" if action == DROP else
                        "{" + action + "}")
                parts.append(f"{{{name}}} {what}: {_n(self.mapped[name])}")
            lines.append("custom text tags (TEXT_TAGS): " + "; ".join(parts))
        if self.unmapped:
            names = ", ".join(f"{{{name}}} {_n(count)}"
                              for name, count in _by_count(self.unmapped))
            lines.append(
                f"custom text tags kept as written: {len(self.unmapped)} "
                f"name{'' if len(self.unmapped) == 1 else 's'} ({names}); "
                "the player leaves the tag out and shows its text "
                "(TEXT_TAGS in a statement hook's module maps them)")
        return lines


def _n(count: int) -> str:
    return f"{count} text{'' if count == 1 else 's'}"


def _by_count(counts: Counter[str]) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def apply(manifest: dict[str, Any], languages: list[dict[str, Any]],
          table: dict[str, str | None]) -> Applied:
    """Rewrite the table's tags in ``manifest`` and its ``languages``
    files in place: item text, prompts, route labels and their
    translations, each translation's ``from`` moved with its base when it
    matched it. Counts every text, so the tags no entry names are
    counted with or without a table."""
    applied = Applied(table)
    # Each base text's `from` before and after, by where it is.
    moved: dict[tuple[str, ...], tuple[str, str]] = {}

    def base(key: tuple[str, ...], old: str, limit: int | None = None
             ) -> str:
        new = applied.text(old, limit)
        moved[key] = (base_hash(old), base_hash(new))
        return new

    for item in manifest.get("items", []):
        if isinstance(item.get("text"), str):
            item["text"] = base(("item", item.get("id", "")), item["text"])
    for branch in manifest.get("branches", []):
        if isinstance(branch.get("prompt"), str):
            branch["prompt"] = base(("prompt", branch.get("id", "")),
                                    branch["prompt"], PROMPT_MAX)
        for route in branch.get("routes", []):
            if isinstance(route.get("label"), str):
                route["label"] = base(
                    ("route", branch.get("id", ""), route.get("id", "")),
                    route["label"], LABEL_MAX)

    def entry(key: tuple[str, ...], value: Any,
              limit: int | None = None) -> None:
        if not isinstance(value, dict) or not isinstance(
                value.get("text"), str):
            return
        value["text"] = applied.text(value["text"], limit)
        old, new = moved.get(key, (None, None))
        if old is not None and value.get("from") == old:
            value["from"] = new

    for data in languages:
        for item_id, value in (data.get("items") or {}).items():
            entry(("item", item_id), value)
        for decision_id, value in (data.get("decisions") or {}).items():
            if not isinstance(value, dict):
                continue
            entry(("prompt", decision_id), value.get("prompt"), PROMPT_MAX)
            for route_id, route in (value.get("routes") or {}).items():
                entry(("route", decision_id, route_id), route, LABEL_MAX)
    return applied
