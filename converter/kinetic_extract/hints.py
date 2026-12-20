"""The hints file, `--hints FILE` (docs/plan.md Phase 68 items 12 and
13; docs/extracting.md, "Settings, galleries and save migration").

A JSON object. Item 12 reads the keys it needs; item 13 gives the file
its full set of keys, their validation and its documentation:

- ``settings``: a setting's value, by the dotted name a test reads
  (`"persistent.gore": false`), in place of the one the converter
  settles (kinetic_extract.settings);
- ``entry``: where the story starts:
  - ``state``: a variable's value as the first build starts (`"helped":
    true`), in place of its `default` (a build converted alone that goes
    on from an earlier one);
  - ``answers``: a menu answered, by its source (`"game/script.rpy:12"`,
    `"ep2:game/script.rpy:12"` with several builds) to the text of the
    choice taken: read as that choice, the others left out (an entry
    questionnaire);
  - ``follows``: a later build's question about an earlier build's
    choice, each `{"question": SOURCE, "decision": SOURCE, "choices":
    {QUESTION CHOICE: DECISION CHOICE or [DECISION CHOICES]}}`: the
    question's decision follows the earlier one, each of its routes
    taken where the reader picked the choices it names (without
    `choices`, the choices in the same order).

Any other key is refused, named (exit 2).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

KEYS = ("settings", "entry")
ENTRY_KEYS = ("state", "answers", "follows")
FOLLOW_KEYS = ("question", "decision", "choices")
_NAME_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_SOURCE_RE = re.compile(r"(?:ep[1-9]\d*:)?game/.+:[1-9]\d*")


class HintsError(ValueError):
    """A hints file that cannot be used: why, naming the key."""


@dataclass
class Follow:
    """A later question that follows an earlier decision: the sources of
    both menus and, for each question choice, the decision's choices it
    stands for (None: the choices in order)."""

    question: str
    decision: str
    choices: dict[str, list[str]] | None = None


@dataclass
class Hints:
    settings: dict[str, Any] = field(default_factory=dict)
    state: dict[str, Any] = field(default_factory=dict)
    answers: dict[str, str] = field(default_factory=dict)
    follows: list[Follow] = field(default_factory=list)

    def answers_for(self, prefix: str) -> dict[str, str]:
        """The answers of one build: source without ``prefix`` (`ep2:`,
        empty for a single build) -> choice text."""
        return {source[len(prefix):]: text
                for source, text in self.answers.items()
                if source.startswith(prefix)
                and (prefix or not re.match(r"ep\d+:", source))}


def _plain(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def load(path: Path) -> Hints:
    """The hints file at ``path``; HintsError naming what is wrong."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HintsError(f"cannot read it as JSON ({exc})") from None
    return parse(data)


def parse(data: Any) -> Hints:
    """The hints from the file's JSON value."""
    if not isinstance(data, dict):
        raise HintsError("not a JSON object")
    for key in data:
        if key not in KEYS:
            raise HintsError(f"unknown key {key!r}")
    out = Hints()
    settings = data.get("settings", {})
    if not isinstance(settings, dict):
        raise HintsError("settings: not an object of names to values")
    for name, value in settings.items():
        if not _NAME_RE.fullmatch(name) or not _plain(value):
            raise HintsError(f"settings: {name!r} is not a name with a "
                             "plain value")
    out.settings = dict(settings)
    entry = data.get("entry", {})
    if not isinstance(entry, dict):
        raise HintsError("entry: not an object")
    for key in entry:
        if key not in ENTRY_KEYS:
            raise HintsError(f"entry: unknown key {key!r}")
    state = entry.get("state", {})
    if not isinstance(state, dict) or not all(
            _NAME_RE.fullmatch(k) and "." not in k and _plain(v)
            for k, v in state.items()):
        raise HintsError("entry.state: not an object of variables to "
                         "plain values")
    out.state = dict(state)
    answers = entry.get("answers", {})
    if not isinstance(answers, dict) or not all(
            _SOURCE_RE.fullmatch(k) and isinstance(v, str)
            for k, v in answers.items()):
        raise HintsError("entry.answers: not an object of menu sources "
                         "to choice texts")
    out.answers = dict(answers)
    follows = entry.get("follows", [])
    if not isinstance(follows, list):
        raise HintsError("entry.follows: not a list")
    for one in follows:
        if not isinstance(one, dict):
            raise HintsError("entry.follows: an entry is not an object")
        for key in one:
            if key not in FOLLOW_KEYS:
                raise HintsError(f"entry.follows: unknown key {key!r}")
        question, decision = one.get("question"), one.get("decision")
        if not (isinstance(question, str) and _SOURCE_RE.fullmatch(question)
                and isinstance(decision, str)
                and _SOURCE_RE.fullmatch(decision)):
            raise HintsError("entry.follows: question and decision must be "
                             "menu sources")
        choices = one.get("choices")
        mapped: dict[str, list[str]] | None = None
        if choices is not None:
            if not isinstance(choices, dict):
                raise HintsError("entry.follows: choices is not an object")
            mapped = {}
            for k, v in choices.items():
                v = [v] if isinstance(v, str) else v
                if not isinstance(v, list) or not v or not all(
                        isinstance(x, str) for x in v):
                    raise HintsError(f"entry.follows: choice {k!r} names "
                                     "no decision choice")
                mapped[k] = list(v)
        out.follows.append(Follow(question, decision, mapped))
    return out
