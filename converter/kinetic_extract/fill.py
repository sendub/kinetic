"""The manifest's interpolations filled in (docs/plan.md Phase 60 item 9q;
docs/extracting.md, "Variables in text").

After the walk (kinetic_extract.timeline, which gives each item record
and decision the values at its statement: kinetic_extract.values) and
before the manifest is built, ``fill_story`` fills each line's text and
speaker, and each decision's prompt and route labels, as Ren'Py shows
them (kinetic_extract.interpolation): a field the converter knows the
value of shows it, `[[` shows `[`, a line's and a menu's `%(name)s`
fields are filled first as Ren'Py formats them with `%` (Phase 67 item
9b), and an unknown field stays as written, with why, in the build
ledger's ``interpolations`` (which `kinetic report` lists). The records
keep the texts as written (``written_text``, ``written_speaker``; a
candidate's ``written``) for the translations, looked up by the texts
as the script has them and filled language by language
(kinetic_extract.translations).
"""

from __future__ import annotations

from typing import Any, Callable

from . import interpolation, text_tags
from .parser import LABEL_MAX, PROMPT_MAX

# The timeline's note of the fields a line keeps as written.
_TIMELINE_NOTE = " interpolation(s) literal in text"
# Why a text the walk gave no values keeps its fields.
NO_VALUES = "is not known: the converter has no values for this text"
# How many examples of one variable the ledger's summary keeps.
EXAMPLES = 5


def _scope_of(owner: Any, values: Any) -> Any:
    scope = owner.get("scope") if isinstance(owner, dict) \
        else getattr(owner, "scope", None)
    if scope is None and values is not None:
        scope = values.scope(None)
    return scope


def fill_text(text: str, scope: Any,
              translate: Callable[[str], str] | None = None,
              percent: bool = False) -> Any:
    """``text`` filled from ``scope`` (interpolation.Filled), or None for
    a text with nothing to fill (no `[`, nor with ``percent`` a `%(`);
    with no ``scope`` its fields are kept and its `[[` (and `%%`) read.
    ``percent``: a line's or a menu's text, which Ren'Py formats with `%`
    first (docs/plan.md Phase 67 item 9b), not a speaker's name."""
    if not isinstance(text, str):
        return None
    percent = percent and interpolation.PERCENT_MARK in text
    if "[" not in text and not percent:
        return None
    if scope is None:
        return interpolation.substitute(
            text, lambda _expr: interpolation.Unknown(NO_VALUES),
            percent=percent)
    return scope.fill(text, translate, percent=percent)


def is_percent(f: interpolation.Field, text: str) -> bool:
    """Whether a filled or kept field of ``text`` is a `%(name)s` one."""
    return f.written(text).startswith(interpolation.PERCENT_MARK)


def _kept(filled: Any, text: str, kind: str, owner_key: str,
          owner_id: str, source: str | None) -> dict[str, Any]:
    """The ledger's entry for a text that keeps fields as written."""
    return {"kind": kind, owner_key: owner_id, "source": source,
            "fields": [{"field": f.written(text),
                        "expression": f.expr.strip(), "why": why}
                       for f, why in filled.kept]}


def fill_story(items: list[Any], candidates: list[dict[str, Any]],
               branches: list[dict[str, Any]],
               colours: list[dict[str, list[Any]]],
               values: Any = None) -> dict[str, Any]:
    """Fill the walked items' texts and speakers and the manifest
    ``branches``' prompts and labels in place (``candidates`` the
    branch candidates, whose ``branch`` each decision is), and give each
    filled speaker name its Character's colours in ``colours`` (each
    project's speaker colours). Returns the build ledger's
    ``interpolations``: how many fields were filled and kept per kind,
    and each item or decision that keeps one, with the field, its
    expression and why."""
    kept: list[dict[str, Any]] = []
    counts: dict[str, dict[str, int]] = {}
    names: dict[str, set[str]] = {}

    def count(kind: str, filled: Any) -> None:
        got = counts.setdefault(kind, {"filled": 0, "kept": 0, "texts": 0})
        got["filled"] += len(filled.filled)
        got["kept"] += len(filled.kept)
        got["texts"] += 1

    for record in items:
        item = record.item
        scope = _scope_of(record, values)
        text = item.get("text")
        notes: list[str] = []
        filled = fill_text(text, scope, percent=True)
        if filled is not None:
            record.written_text = text
            item["text"] = filled.text
            if any(is_percent(f, text) for f, _shown in filled.filled):
                # As shown before 1.22.0, `%(name)s` kept (`--previous`).
                before = fill_text(text, scope)
                record.text_unformatted = text if before is None \
                    else before.text
            count("line", filled)
            record.notes = [n for n in record.notes
                            if not n.endswith(_TIMELINE_NOTE)]
            if filled.filled:
                notes.append("filled " + ", ".join(
                    f"{f.written(text)} as {shown!r}"
                    for f, shown in filled.filled))
            if filled.kept:
                notes.append("kept as written: " + "; ".join(
                    f"{f.written(text)} ({f.expr.strip()} {why})"
                    for f, why in filled.kept))
                if not record.skipped:
                    kept.append(_kept(filled, text, "line", "item",
                                      item["id"],
                                      record.text_source or record.source))
        speaker = item.get("speaker")
        filled = None if getattr(record, "speaker_expression", False) \
            else fill_text(speaker, scope)
        if filled is not None:
            record.written_speaker = speaker
            count("speaker", filled)
            if filled.kept:
                notes.append("speaker kept as written: " + "; ".join(
                    f"{f.written(speaker)} ({f.expr.strip()} {why})"
                    for f, why in filled.kept))
                if not record.skipped:
                    kept.append(_kept(filled, speaker, "speaker", "item",
                                      item["id"],
                                      record.text_source or record.source))
            elif not filled.text.strip():
                del item["speaker"]
                notes.append(f"speaker {speaker!r} shows an empty name "
                             "here: narration, as Ren'Py shows no name")
            else:
                item["speaker"] = filled.text
                names.setdefault(speaker, set()).add(filled.text)
                notes.append(f"speaker {speaker!r} is {filled.text!r} here")
        record.notes += notes
    for cand in candidates:
        branch = cand.get("branch")
        if branch is None:
            continue
        scope = _scope_of(cand, values)
        written: dict[str, Any] = {"prompt": branch["prompt"],
                                   "labels": {}}
        cand["written"] = written
        prompt = branch["prompt"]
        filled = fill_text(prompt, scope, percent=True)
        if filled is not None:
            count("prompt", filled)
            branch["prompt"] = text_tags.cut(filled.text, PROMPT_MAX)
            if filled.kept:
                kept.append(_kept(filled, prompt, "prompt", "decision",
                                  branch["id"],
                                  cand["record"].source))
        for route in branch["routes"]:
            written["labels"][route["id"]] = route["label"]
            label = route["label"]
            # A choice made on a screen is a button's text, which Ren'Py
            # does not format with `%`.
            filled = fill_text(label, scope,
                               percent=getattr(cand["record"], "screen",
                                               None) is None)
            if filled is None:
                continue
            count("label", filled)
            route["label"] = text_tags.cut(filled.text, LABEL_MAX)
            if filled.kept:
                kept.append({**_kept(filled, label, "label", "decision",
                                     branch["id"], cand["record"].source),
                             "route": route["id"]})
    for table in colours:
        for name, shown in names.items():
            if name not in table:
                continue
            for other in sorted(shown):
                known = table.setdefault(other, [])
                for colour in table[name]:
                    if colour not in known:
                        known.append(colour)
    still = {record.item.get("speaker") for record in items}
    for table in colours:
        for name in names:
            if name in table and name not in still:
                del table[name]
    return {"counts": counts, "kept": kept,
            "byVariable": by_variable(kept)}


def by_variable(kept: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The kept fields counted per expression, the most first: each with
    its count per kind, why (the first reason met) and the first few
    items or decisions holding it."""
    out: dict[str, dict[str, Any]] = {}
    for entry in kept:
        for f in entry["fields"]:
            got = out.setdefault(f["expression"], {
                "expression": f["expression"], "count": 0, "kinds": {},
                "why": f["why"], "examples": []})
            got["count"] += 1
            got["kinds"][entry["kind"]] = got["kinds"].get(entry["kind"],
                                                           0) + 1
            where = entry.get("item") or entry.get("decision")
            if len(got["examples"]) < EXAMPLES \
                    and where not in got["examples"]:
                got["examples"].append(where)
    return sorted(out.values(), key=lambda v: (-v["count"],
                                               v["expression"]))
