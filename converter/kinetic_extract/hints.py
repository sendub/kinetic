"""The hints file, `--hints FILE` (docs/plan.md Phase 68 items 12 and
13; docs/extracting.md, "Free-roam games: the hints file").

A JSON object of hints for a free-roam or episodic game. Each key
changes one mechanical thing the converter decides, where the item
that decides it applies it; any other key is refused, named (exit 2),
and no key gives a full scene order:

- ``settings``: a setting's value by the dotted name a test reads
  (`"persistent.gore": false`), in place of the one the converter
  settles (kinetic_extract.settings);
- ``entry``: where the story starts:
  - ``state``: a variable's value as the first build starts, in place
    of its `default`;
  - ``answers``: a menu answered, by its source (`"game/script.rpy:12"`,
    `"ep2:game/script.rpy:12"` with several builds) to the text of the
    choice taken (an entry questionnaire);
  - ``follows``: a later build's question about an earlier build's
    choice, each `{"question": SOURCE, "decision": SOURCE, "choices":
    {QUESTION CHOICE: DECISION CHOICE or [DECISION CHOICES]}}` (without
    `choices`, the choices in the same order); either may be an `if`
    chain's decision, by its `if` line;
  - ``from``: which earlier build a later one goes on from, `{"ep3":
    "ep1"}` (`null`: from its own defaults), in place of the build just
    before it;
- ``classes``: a variable's class where the converter's guess is wrong
  (`"money": "progress"`; kinetic_extract.scenes.CLASSES);
- ``interleave``: `{"by": "chain"}` plays a world's chains one at a time
  instead of by story day (`"day"`, the default); `"pins"`, a list of
  `{"scene": ID, "after": ID}`, holds a scene back until another has
  played (scene ids as the build ledger's `scenes` names them);
- ``scenes``: `{"keep": [ID...], "drop": [ID...]}`: a scene the
  converter drops (a refusal, an empty visit, a repeat) played after the
  round in which its gate first holds; a scene it plays left out, its
  effects kept;
- ``outcomes``: a roll's or minigame's `if` chain, by its `if` line, to
  the arm taken, by that arm's `if`, `elif` or `else` line;
- ``decisions``: a decision the converter makes itself (a pick from a
  pool, a round, one worded by its condition), by its id or by the
  source it is made at, to `{"prompt": TEXT, "labels": {LABEL: TEXT}}`;
- ``versions``: `{"drop": [{NAME: VALUE, ...}]}`: the versions of a
  global switch left out, the choices that set them with them;
- ``adapter``: the framework adapter (kinetic_extract.adapters);
- ``hooks``: `{"register": NAME, "autorun": NAME}`, given with the
  adapter `"hooks"` and only with it: the game's function that registers
  a scene on an object, and the one that has a scene run by itself
  (kinetic_extract.hook_engine);
- ``branchRule``: `"pictures"`, a menu whose options show no different
  pictures read as its first option, the others dropped.

``load``/``parse`` check the file's shape (HintsError, a usage error);
``check`` checks the names it gives against the parsed project before
the walk (scenes, variables, versions, sources: HintsError, exit 2).
``Hints.ledger`` is the build ledger's `hints` record, ``applied`` what
the run did with each, and ``kept_worlds`` the worlds a hint keeps from
being laid out (``Hints.note_kept``).
"""

from __future__ import annotations

import json
import keyword
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from . import adapters

KEYS = ("settings", "entry", "classes", "interleave", "scenes", "outcomes",
        "decisions", "versions", "adapter", "hooks", "branchRule")
ENTRY_KEYS = ("state", "answers", "follows", "from")
FOLLOW_KEYS = ("question", "decision", "choices")
INTERLEAVE_KEYS = ("by", "pins")
PIN_KEYS = ("scene", "after")
SCENE_KEYS = ("keep", "drop")
DECISION_KEYS = ("prompt", "labels")
VERSION_KEYS = ("drop",)
HOOK_KEYS = ("register", "autorun")
BY = ("day", "chain")
BRANCH_RULES = ("pictures",)
# The variable classes a hint may give (kinetic_extract.scenes.CLASSES).
CLASSES = ("clock", "progress", "resource", "disposition", "switch",
           "random", "setting", "cosmetic")
# Keys that would give a full scene order: refused with why.
_ORDER_KEYS = ("order", "sceneOrder", "scene_order", "sequence")
NO_ORDER = ("the hints file gives no full scene order: pin single scenes "
            "(interleave.pins) or play chains one at a time "
            "(interleave.by)")
# The hints that change how a free-roam world reads, as the summary names
# them -> the Hints field each fills.
WORLD_PARTS = {
    "settings": "settings", "entry.state": "state",
    "entry.answers": "answers", "classes": "classes",
    "interleave.by": "by", "interleave.pins": "pins",
    "scenes.keep": "keep", "scenes.drop": "drop", "outcomes": "outcomes",
    "versions.drop": "versions_dropped", "branchRule": "branch_rule"}
_NAME_RE = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_SOURCE_RE = re.compile(r"(?:ep[1-9]\d*:)?game/.+:[1-9]\d*")
_BUILD_RE = re.compile(r"ep([1-9]\d*)")
_PREFIX_RE = re.compile(r"ep([1-9]\d*):")


class HintsError(ValueError):
    """A hints file that cannot be used: why, naming the key."""


@dataclass
class Follow:
    """A later question that follows an earlier decision: the sources of
    both menus (or `if` chains) and, for each question choice, the
    decision's choices it stands for (None: the choices in order)."""

    question: str
    decision: str
    choices: dict[str, list[str]] | None = None


@dataclass
class Pin:
    """A scene held back until another has played."""

    scene: str
    after: str


@dataclass
class Rename:
    """A decision's new prompt and labels (by the label as converted)."""

    prompt: str | None = None
    labels: dict[str, str] = field(default_factory=dict)


@dataclass
class Hints:
    settings: dict[str, Any] = field(default_factory=dict)
    state: dict[str, Any] = field(default_factory=dict)
    answers: dict[str, str] = field(default_factory=dict)
    follows: list[Follow] = field(default_factory=list)
    # Build number -> the build it goes on from (None: its defaults).
    from_build: dict[int, int | None] = field(default_factory=dict)
    classes: dict[str, str] = field(default_factory=dict)
    by: str = "day"
    pins: list[Pin] = field(default_factory=list)
    keep: list[str] = field(default_factory=list)
    drop: list[str] = field(default_factory=list)
    outcomes: dict[str, str] = field(default_factory=dict)
    decisions: dict[str, Rename] = field(default_factory=dict)
    versions_dropped: list[dict[str, Any]] = field(default_factory=list)
    adapter: str | None = None
    # The hook engine's functions by HOOK_KEYS, with the adapter `hooks`.
    hooks: dict[str, str] | None = None
    branch_rule: str | None = None
    # The keys the file gave, in its order (the ledger's record).
    given: list[str] = field(default_factory=list)
    # What the run did with each hint: key -> list of records.
    applied: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    # The worlds these hints keep as before that the converter lays out
    # without them (note_kept).
    kept_worlds: list[dict[str, Any]] = field(default_factory=list)

    def world_parts(self) -> list[str]:
        """The hints given that change how a free-roam world reads
        (WORLD_PARTS)."""
        none = Hints()
        return [part for part, name in WORLD_PARTS.items()
                if getattr(self, name) != getattr(none, name)]

    def without(self, parts: list[str]) -> Hints:
        """These hints with ``parts`` (world_parts) left out, nothing yet
        applied."""
        none = Hints()
        return replace(self, applied={}, kept_worlds=[], **{
            WORLD_PARTS[part]: getattr(none, WORLD_PARTS[part])
            for part in parts})

    def note_kept(self, record: dict[str, Any], parts: list[str],
                  prefix: str) -> None:
        """Record a world kept as before (its hub record) because of the
        hints ``parts``."""
        self.kept_worlds.append({
            "hub": record["hub"], "source": prefix + record["source"],
            "hints": list(parts), "reason": record["kept"]})

    def summary(self) -> list[str]:
        """The extract summary's lines: each world a hint keeps."""
        return [f"hints file: {kept_line(one)}" for one in self.kept_worlds]

    def answers_for(self, prefix: str) -> dict[str, str]:
        """The answers of one build: source without ``prefix`` (`ep2:`,
        empty for a single build) -> choice text."""
        return _of_build(self.answers, prefix)

    def outcomes_for(self, prefix: str) -> dict[str, str]:
        """The outcomes of one build, chain source -> arm source, both
        without ``prefix``."""
        return {k: _strip(v, prefix)
                for k, v in _of_build(self.outcomes, prefix).items()}

    def scenes_for(self, prefix: str) -> tuple[set[str], set[str]]:
        """The scene ids of one build kept and dropped, without
        ``prefix``."""
        return (set(_ids_of_build(self.keep, prefix)),
                set(_ids_of_build(self.drop, prefix)))

    def pins_for(self, prefix: str) -> list[Pin]:
        out = []
        for pin in self.pins:
            scene = _ids_of_build([pin.scene], prefix)
            after = _ids_of_build([pin.after], prefix)
            if scene and after:
                out.append(Pin(scene[0], after[0]))
        return out

    def note(self, key: str, record: dict[str, Any]) -> None:
        """Record what the run did with a hint (the ledger's `applied`)."""
        self.applied.setdefault(key, []).append(record)

    def empty(self) -> bool:
        return not self.given

    def ledger(self) -> dict[str, Any]:
        """The build ledger's `hints` record: the keys given and what the
        run did with each."""
        out: dict[str, Any] = {"keys": list(self.given)}
        if self.adapter is not None:
            out["adapter"] = self.adapter
        if self.by != "day":
            out["interleave"] = self.by
        if self.applied:
            out["applied"] = {k: v for k, v in self.applied.items()}
        if self.kept_worlds:
            out["keptWorlds"] = list(self.kept_worlds)
        return out


def kept_line(record: dict[str, Any]) -> str:
    """A world a hint keeps as before (Hints.note_kept), in words."""
    parts = record["hints"]
    return (f"hub {record['hub']} at {record['source']} kept as before "
            f"because of {' and '.join(parts)}, laid out without "
            f"{'it' if len(parts) == 1 else 'them'}: {record['reason']}")


def _of_build(found: dict[str, Any], prefix: str) -> dict[str, Any]:
    return {key[len(prefix):]: value for key, value in found.items()
            if key.startswith(prefix)
            and (prefix or not _PREFIX_RE.match(key))}


def _ids_of_build(ids: list[str], prefix: str) -> list[str]:
    return [i[len(prefix):] for i in ids
            if i.startswith(prefix) and (prefix or not _PREFIX_RE.match(i))]


def _strip(text: str, prefix: str) -> str:
    return text[len(prefix):] if prefix and text.startswith(prefix) \
        else text


def _plain(value: Any) -> bool:
    return value is None or isinstance(value, (bool, int, float, str))


def load(path: Path) -> Hints:
    """The hints file at ``path``; HintsError naming what is wrong."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HintsError(f"cannot read it as JSON ({exc})") from None
    return parse(data)


def _object(data: Any, key: str, allowed: tuple[str, ...]) -> dict:
    if not isinstance(data, dict):
        raise HintsError(f"{key}: not an object")
    for one in data:
        if one in _ORDER_KEYS:
            raise HintsError(f"{key}.{one}: {NO_ORDER}")
        if one not in allowed:
            raise HintsError(f"{key}: unknown key {one!r}")
    return data


def _scene_id(value: Any, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HintsError(f"{key}: {value!r} is not a scene id")
    return value


def parse(data: Any) -> Hints:
    """The hints from the file's JSON value."""
    if not isinstance(data, dict):
        raise HintsError("not a JSON object")
    for key in data:
        if key in _ORDER_KEYS:
            raise HintsError(f"{key}: {NO_ORDER}")
        if key not in KEYS:
            raise HintsError(f"unknown key {key!r}")
    out = Hints(given=list(data))
    _settings(data, out)
    _entry(data, out)
    classes = data.get("classes", {})
    if not isinstance(classes, dict):
        raise HintsError("classes: not an object of variables to classes")
    for name, cls in classes.items():
        if not _NAME_RE.fullmatch(name):
            raise HintsError(f"classes: {name!r} is not a variable's name")
        if cls not in CLASSES:
            raise HintsError(f"classes: {name!r}: unknown class {cls!r} "
                             f"(one of {', '.join(CLASSES)})")
    out.classes = dict(classes)
    _interleave(data, out)
    scenes = _object(data.get("scenes", {}), "scenes", SCENE_KEYS)
    for key in SCENE_KEYS:
        ids = scenes.get(key, [])
        if not isinstance(ids, list):
            raise HintsError(f"scenes.{key}: not a list of scene ids")
        setattr(out, key, [_scene_id(i, f"scenes.{key}") for i in ids])
    both = set(out.keep) & set(out.drop)
    if both:
        raise HintsError(f"scenes: {sorted(both)[0]!r} both kept and "
                         "dropped")
    outcomes = data.get("outcomes", {})
    if not isinstance(outcomes, dict) or not all(
            _SOURCE_RE.fullmatch(k) and isinstance(v, str)
            and _SOURCE_RE.fullmatch(v) for k, v in outcomes.items()):
        raise HintsError("outcomes: not an object of `if` chain sources to "
                         "arm sources")
    for chain, arm in outcomes.items():
        if _PREFIX_RE.match(chain) and not arm.startswith(
                _PREFIX_RE.match(chain).group(0)) \
                or chain.rsplit(":", 1)[0] != arm.rsplit(":", 1)[0]:
            raise HintsError(f"outcomes: {chain!r}: the arm {arm!r} is "
                             "not in the chain's file")
    out.outcomes = dict(outcomes)
    _decisions(data, out)
    versions = _object(data.get("versions", {}), "versions", VERSION_KEYS)
    dropped = versions.get("drop", [])
    if not isinstance(dropped, list) or not all(
            isinstance(v, dict) and v and all(
                _NAME_RE.fullmatch(k) and _plain(x) for k, x in v.items())
            for v in dropped):
        raise HintsError("versions.drop: not a list of objects of "
                         "variables to values")
    out.versions_dropped = [dict(v) for v in dropped]
    adapter = data.get("adapter")
    if adapter is not None:
        if not isinstance(adapter, str):
            raise HintsError("adapter: not a name")
        if adapter not in adapters.ADAPTERS:
            raise HintsError(f"adapter: unknown adapter {adapter!r} (one of "
                             f"{', '.join(sorted(adapters.ADAPTERS))})")
        out.adapter = adapter
    _hooks(data, out)
    rule = data.get("branchRule")
    if rule is not None:
        if rule not in BRANCH_RULES:
            raise HintsError(f"branchRule: unknown rule {rule!r} (one of "
                             f"{', '.join(BRANCH_RULES)})")
        out.branch_rule = rule
    return out


def _hooks(data: dict, out: Hints) -> None:
    """The hook engine's functions, which its adapter needs and no other
    reads."""
    if out.adapter != "hooks":
        if "hooks" in data:
            raise HintsError('hooks: given without "adapter": "hooks"')
        return
    if "hooks" not in data:
        raise HintsError('adapter: "hooks" needs the key hooks: '
                         '{"register": NAME, "autorun": NAME}')
    names = _object(data["hooks"], "hooks", HOOK_KEYS)
    for key in HOOK_KEYS:
        if key not in names:
            raise HintsError(f"hooks.{key}: missing")
        name = names[key]
        if not isinstance(name, str) or not name.isidentifier() \
                or keyword.iskeyword(name):
            raise HintsError(f"hooks.{key}: {name!r} is not a function's "
                             "name")
    if names["register"] == names["autorun"]:
        raise HintsError("hooks: register and autorun are the same function")
    out.hooks = dict(names)


def _settings(data: dict, out: Hints) -> None:
    settings = data.get("settings", {})
    if not isinstance(settings, dict):
        raise HintsError("settings: not an object of names to values")
    for name, value in settings.items():
        if not _NAME_RE.fullmatch(name) or not _plain(value):
            raise HintsError(f"settings: {name!r} is not a name with a "
                             "plain value")
    out.settings = dict(settings)


def _entry(data: dict, out: Hints) -> None:
    entry = _object(data.get("entry", {}), "entry", ENTRY_KEYS)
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
    froms = entry.get("from", {})
    if not isinstance(froms, dict):
        raise HintsError("entry.from: not an object of builds to builds")
    for later, earlier in froms.items():
        m = _BUILD_RE.fullmatch(later) if isinstance(later, str) else None
        e = _BUILD_RE.fullmatch(earlier) if isinstance(earlier, str) \
            else None
        if m is None or earlier is not None and e is None:
            raise HintsError(f"entry.from: {later!r}: builds are named "
                             "ep1, ep2, ... (null: none)")
        n = int(m.group(1))
        k = int(e.group(1)) if e is not None else None
        if k is not None and k >= n:
            raise HintsError(f"entry.from: {later} goes on from a build "
                             f"after it ({earlier})")
        out.from_build[n] = k


def _interleave(data: dict, out: Hints) -> None:
    inter = _object(data.get("interleave", {}), "interleave",
                    INTERLEAVE_KEYS)
    by = inter.get("by", "day")
    if by not in BY:
        raise HintsError(f"interleave.by: unknown order {by!r} (one of "
                         f"{', '.join(BY)})")
    out.by = by
    pins = inter.get("pins", [])
    if not isinstance(pins, list):
        raise HintsError("interleave.pins: not a list")
    for one in pins:
        if not isinstance(one, dict):
            raise HintsError("interleave.pins: a pin is not an object")
        for key in one:
            if key not in PIN_KEYS:
                raise HintsError(f"interleave.pins: unknown key {key!r}")
        scene = _scene_id(one.get("scene"), "interleave.pins")
        after = _scene_id(one.get("after"), "interleave.pins")
        if scene == after:
            raise HintsError(f"interleave.pins: {scene!r} after itself")
        out.pins.append(Pin(scene, after))


def _decisions(data: dict, out: Hints) -> None:
    decisions = data.get("decisions", {})
    if not isinstance(decisions, dict):
        raise HintsError("decisions: not an object of decisions to "
                         "prompts and labels")
    for key, one in decisions.items():
        one = _object(one, f"decisions.{key}", DECISION_KEYS)
        prompt = one.get("prompt")
        if prompt is not None and (not isinstance(prompt, str)
                                   or not prompt.strip()):
            raise HintsError(f"decisions.{key}.prompt: not a text")
        labels = one.get("labels", {})
        if not isinstance(labels, dict) or not all(
                isinstance(v, str) and v.strip() for v in labels.values()):
            raise HintsError(f"decisions.{key}.labels: not an object of "
                             "labels to texts")
        out.decisions[key] = Rename(prompt, dict(labels))


# --------------------------------------------------------------------------
# The names checked against the project
# --------------------------------------------------------------------------

def check(hints: Hints, builds: list[tuple[str, Any, Any]],
          versions_found: set[int] = frozenset(),
          unknown_state: list[str] = ()) -> None:
    """HintsError naming the first scene, variable, version, menu or
    chain the hints file gives that the project does not have:
    ``builds`` each build's prefix (`ep2:`, empty for one build alone),
    its parses and its scene model (kinetic_extract.scenes);
    ``versions_found`` the dropped versions (by index) whose choices the
    parse left out (parser.HintFolds); ``unknown_state`` the entry
    state's names no script mentions (parser.parse_project)."""
    names: set[str] = set()
    values: dict[str, list[Any]] = {}
    for _prefix, parses, model in builds:
        for _rel, parsed in parses:
            for a in getattr(parsed, "assignment_scan", []):
                names.add(a.var)
                values.setdefault(a.var, []).append(a.literal())
            for a in getattr(parsed, "attribute_sets", []):
                names.add(a.var)
        if model is not None:
            names.update(getattr(model, "variables", {}))
    for name in hints.classes:
        if name not in names:
            raise HintsError(f"classes: unknown variable {name!r}")
    # The settings a test reads (settle settles a name the hints file
    # gives whether or not one does).
    settled = {n for _prefix, parses, _model in builds
               for _rel, parsed in parses[:1]
               for n, one in (getattr(parsed, "settled", None)
                              or {}).items() if one.kind != "hints"}
    tested = {n for _prefix, parses, _model in builds
              for _rel, parsed in parses
              for n in getattr(parsed, "known_variables", None) or {}}
    for name in hints.settings:
        if name not in names and name not in settled \
                and name not in tested:
            raise HintsError(f"settings: unknown variable {name!r}")
    for name in unknown_state:
        raise HintsError(f"entry.state: unknown variable {name!r}")
    for k, one in enumerate(hints.versions_dropped):
        if k in versions_found:
            continue
        for name, value in one.items():
            if name not in names:
                raise HintsError(f"versions.drop: unknown variable "
                                 f"{name!r}")
            if not any(type(v) is type(value) and v == value
                       for v in values.get(name, [])):
                raise HintsError(f"versions.drop: unknown version "
                                 f"{name} = {value!r} (no line sets it)")
    several = len(builds) > 1
    for n in hints.from_build:
        if not several or n > len(builds):
            raise HintsError(f"entry.from: unknown build ep{n} (the run "
                             f"converts {len(builds)})")
    scene_ids: set[str] = set()
    for prefix, _parses, model in builds:
        scene_ids |= {prefix + s for s in getattr(model, "scenes", {})}
    for key, ids in (("scenes.keep", hints.keep), ("scenes.drop",
                                                   hints.drop)):
        for one in ids:
            if one not in scene_ids:
                raise HintsError(f"{key}: unknown scene {one!r}")
    for pin in hints.pins:
        for one in (pin.scene, pin.after):
            if one not in scene_ids:
                raise HintsError(f"interleave.pins: unknown scene {one!r}")
    _no_full_order(hints, builds)


def check_outcomes(hints: Hints, chains: dict[str, set[str]]) -> None:
    """HintsError naming the first outcome whose chain or arm the parse
    did not find: ``chains`` each `if` chain's source (`epN:` first with
    several builds) -> its arms' sources, as the parse read them."""
    for chain, arm in hints.outcomes.items():
        if chain not in chains:
            raise HintsError(f"outcomes: no `if` chain at {chain!r}")
        if arm not in chains[chain]:
            raise HintsError(f"outcomes: {arm!r} is no arm of the chain "
                             f"at {chain!r}")


def _no_full_order(hints: Hints, builds: list[tuple[str, Any, Any]]
                   ) -> None:
    """Pins that order every scene of one world (three or more) one after
    another are a full scene order: refused."""
    if len(hints.pins) < 2:
        return
    after: dict[str, set[str]] = {}
    for pin in hints.pins:
        after.setdefault(pin.scene, set()).add(pin.after)
    for prefix, _parses, model in builds:
        worlds: dict[str, set[str]] = {}
        for sid, scene in getattr(model, "scenes", {}).items():
            for way in scene.ways:
                worlds.setdefault(f"{way.by} {way.at}", set()).add(
                    prefix + sid)
        for world, ids in worlds.items():
            if len(ids) < 3:
                continue
            # Ordered when the pins among its scenes leave one first and
            # every other scene after exactly one of them, in one line.
            inside = {s: {a for a in after.get(s, ()) if a in ids}
                      for s in ids}
            firsts = [s for s, a in inside.items() if not a]
            nexts = [a for one in inside.values() for a in one]
            if len(firsts) == 1 and len(nexts) == len(set(nexts)) \
                    and all(len(a) == 1 for s, a in inside.items()
                            if s != firsts[0]):
                raise HintsError(f"interleave.pins: they order every scene "
                                 f"of {world}: {NO_ORDER}")


# --------------------------------------------------------------------------
# What the hub stage reads
# --------------------------------------------------------------------------

@dataclass
class WorldHints:
    """The hints the hub stage applies to one build's free-roam worlds
    (kinetic_extract.hubs, simulation, versions): how chains interleave
    (``by``), the pins, the scenes kept and dropped as their say keys
    (scene_lines), the versions dropped, and ``hints`` to note what was
    applied (Hints.note)."""

    by: str = "day"
    # (scene id, its keys, the id it waits for, that scene's keys).
    pins: list[tuple[str, frozenset[str], str, frozenset[str]]] = field(
        default_factory=list)
    keep: dict[str, frozenset[str]] = field(default_factory=dict)
    drop: dict[str, frozenset[str]] = field(default_factory=dict)
    versions_dropped: list[dict[str, Any]] = field(default_factory=list)
    hints: Hints | None = None
    prefix: str = ""

    def keep_keys(self) -> frozenset[str]:
        return frozenset().union(*self.keep.values()) if self.keep \
            else frozenset()

    def drop_keys(self) -> frozenset[str]:
        return frozenset().union(*self.drop.values()) if self.drop \
            else frozenset()

    def note(self, key: str, record: dict[str, Any]) -> None:
        if self.hints is not None \
                and record not in self.hints.applied.get(key, []):
            self.hints.note(key, record)

    def any(self) -> bool:
        return self.by != "day" or bool(self.pins or self.keep or self.drop
                                        or self.versions_dropped)


def scene_lines(model: Any, parses: list[tuple[str, Any]]
                ) -> dict[str, frozenset[str]]:
    """Each scene of the model (kinetic_extract.scenes) -> the say keys
    of its lines: a line of a scene's label belongs to the scene of that
    label (in its file) that starts last at or before it."""
    starts: dict[str, list[tuple[int, str, str]]] = {}
    for sid, scene in getattr(model, "scenes", {}).items():
        rel, _sep, line = scene.source.rpartition(":")
        starts.setdefault(scene.label, []).append((int(line), rel, sid))
    out: dict[str, set[str]] = {sid: set() for sid in
                                getattr(model, "scenes", {})}
    for _rel, parsed in parses:
        for say in parsed.say_lines:
            found = [s for s in starts.get(say.label, [])
                     if s[1] == parsed.relname and s[0] <= say.line]
            if found:
                out[max(found)[2]].add(say.key)
    return {sid: frozenset(keys) for sid, keys in out.items()}


def world_hints(hints: Hints, prefix: str, model: Any,
                parses: list[tuple[str, Any]]) -> WorldHints | None:
    """One build's WorldHints, None when the file gives none for it."""
    keep, drop = hints.scenes_for(prefix)
    pins = hints.pins_for(prefix)
    if hints.by == "day" and not (keep or drop or pins
                                  or hints.versions_dropped):
        return None
    lines = scene_lines(model, parses)
    return WorldHints(
        by=hints.by,
        pins=[(p.scene, lines.get(p.scene, frozenset()), p.after,
               lines.get(p.after, frozenset())) for p in pins],
        keep={s: lines.get(s, frozenset()) for s in sorted(keep)},
        drop={s: lines.get(s, frozenset()) for s in sorted(drop)},
        versions_dropped=list(hints.versions_dropped),
        hints=hints, prefix=prefix)


def apply_classes(hints: Hints, model: Any) -> None:
    """The hints file's variable classes in place of the model's guesses
    (kinetic_extract.scenes.Variable), each noted with the class it
    replaced; the hub stage reads the classes from the model."""
    if not hints.classes or model is None:
        return
    from .scenes import Variable
    variables = getattr(model, "variables", None)
    if variables is None:
        return
    for name, cls in sorted(hints.classes.items()):
        was = variables.get(name)
        why = "the hints file's class"
        if was is not None:
            why += f" (the converter's: {was.cls}, {was.why})"
        variables[name] = Variable(name, cls, why,
                                   was.scope if was is not None else None)
        hints.note("classes", {"variable": name, "class": cls,
                               "was": was.cls if was is not None
                               else None})


def mark_dropped(world: WorldHints | None,
                 parses: list[tuple[str, Any]]) -> None:
    """The lines of the scenes the hints file drops, dropped (coverage.
    HINTS) wherever nothing shows them."""
    if world is None or not world.drop:
        return
    from .coverage import HINTS
    by_file = {parsed.relname: parsed for _rel, parsed in parses}
    for keys in world.drop.values():
        for key in keys:
            parsed = by_file.get(key.rsplit(":", 1)[0].split("#", 1)[0])
            if parsed is not None:
                parsed.hub_drops[key] = HINTS


def note_scenes(hints: Hints, worlds: list[WorldHints | None],
                placed: set[str]) -> None:
    """What became of each scene the hints file keeps or drops: its lines
    shown or not (``placed``, say keys with each build's prefix)."""
    for world in worlds:
        if world is None:
            continue
        for key, found in (("keep", world.keep), ("drop", world.drop)):
            for scene, keys in found.items():
                shown = sorted(k for k in keys if world.prefix + k in placed)
                hints.note("scenes", {
                    "scene": world.prefix + scene, "hint": key,
                    "lines": len(keys), "shown": len(shown)})


def mark_versions(hints: Hints, parses: list[tuple[str, Any]]) -> None:
    """A free-roam scene never played whose gate tests a dropped version
    (its variable against its value), dropped (coverage.HINTS) rather
    than unreached."""
    if not hints.versions_dropped:
        return
    from .coverage import HINTS
    tests = []
    for one in hints.versions_dropped:
        for name, value in one.items():
            texts = {repr(value), json.dumps(value)}
            tests.append((re.compile(rf"(?<![\w.]){re.escape(name)}"
                                     rf"(?![\w])"), texts))
    for _rel, parsed in parses:
        for key, (_label, _scene, gate) in list(
                getattr(parsed, "hub_unreached", {}).items()):
            if gate and any(word.search(gate) and any(t in gate
                                                      for t in texts)
                            for word, texts in tests):
                parsed.hub_drops.setdefault(key, HINTS)
