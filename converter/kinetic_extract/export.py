"""`kinetic export <folder>`: a game folder's story as Markdown, the main
line and each route, so an agent can lay a route beside its Ren'Py source
(docs/plan.md Phase 57 item 7; CREATE.md, "kinetic export").

Usage:

    kinetic export <folder> [--lang TAG] [--out DIR]

The story is read in the branch map's order (kinetic routes): the main
line, and after each decision's `after` item the choice, then each of its
routes in turn, nested choices and routes inside the route that holds
them, then the line the decision carries on. Each item is:

- an anchor, `<a id="ITEM"></a>`, on its own line, so a search for an
  item id lands on it;
- its media as HTML comments: `<!-- image: FILE -->` (and its
  transition, an array's steps joined by ` then `; a layered picture's layers follow FILE as `, layers A, B`,
  in drawing order, an animated layer as `FIRST..LAST (N frames)` and a
  layer holding layers with them in brackets after it),
  `<!-- animation: FIRST .. LAST, N frames -->`,
  `<!-- video: FILE -->` (and its range and segments; an animation's or
  a video's layers follow its frames or its range the same way),
  `<!-- sprites over the picture: A, B -->` for a line with sprites over
  the reader's picture (`none` for an empty list, `, over its own` with
  `keepLayers`, and its transition), each
  ending
  `, does not carry on` for a picture with `carries: false` (the lines
  after it show the picture before it); a picture's motion as
  `<!-- motion: zoom 1 to 1.2 over 25 s; xalign 0.5 to 0 to 1 over 16 s,
  for ever; leave: alpha 1 to 0 over 1 s -->` and a layer's as `<!--
  motion of FILE: ... -->` (docs/content-format.md, "Motion"); its
  shake, on any item, as `<!-- shake: y 10 px over 0.275 s, period 0.1 s
  -->` (a path as `path (4, -6) (-4, 6)`, `, random` and `, fading` for
  the cookbook's shake, `, after 0.5 s` for one with a `delay`;
  "Shakes"); a timed item, which moves on by
  itself (`moveOn`, "Timing"), as `<!-- moves on by itself: after 0.04 s
  -->` or `when its frames end` (an animation's) or `when its passes
  end` (a video's) for `"media"`; and its
  audio
  cues (music, ambience, sound effects, voice, video sound) with the
  tracks' files;
- its line: `Speaker: text`, `Speaker (thinks): text` for a thought,
  narration as the bare text; a line drawn in a text box starts with
  its box and side, `[phone, out] Speaker: text`, and `, new run` after
  the side for a line starting a new run (`boxClear`). Text tags are read to the shown text
  (text_tags.plain_text): emphasis is dropped rather than written as
  Markdown `*`, since asterisks are common in the text of visual novels,
  and `{p}` is a line break. Nothing is escaped, so a line compares
  character for character with the shown text.

Each chapter the player shows (docs/content-format.md, "Chapters") starts
under a `## Chapter ID: label` heading where its start item comes (its
label as written: chapter labels read no text tags), ending ` (in route
DECISION/ROUTE)` or ` (in shared span DECISION/SPAN)` when it starts
inside one; one starting where a choice's line carries on takes the
place of the `Main line, after choice ID` heading (or the route's or
span's).

A choice is a `### Choice` heading with the prompt and a numbered list of
the route labels, each with its route's result and, for a route with a
picture on its choice row, `; picture FILE` (the manifest's path, as an
item's media comment gives it); a decision that follows
an earlier one (docs/content-format.md, "Branches") adds the pick each
route takes and a comment saying what it follows. A route starts at a
`## Route DECISION/ROUTE: label` heading and ends in a comment saying
where it leads. A decision's shared spans (docs/content-format.md,
"Branches") come once each, after its routes, under a `## Shared span
DECISION/SPAN: reached from routes ...` heading naming every route whose
`then` leads there, nested ones included; such a route's end says it
goes on to the span. Items on no line (kinetic routes lists them) close
the export under their own heading.

`--lang TAG` reads the texts, speaker names, prompts, labels, chapter
labels and title from that language file (docs/content-format.md, "Translations"), each
falling back on its own to the manifest's, marked `[base] ` where it
does. `--out DIR` writes one file per route in place of stdout:
`main.md`, the main line with each choice's labels linking to its
routes' files, `DECISION.ROUTE.md` for each route, the route's whole
line with the choices, routes and shared spans nested in it, so each
file reads start to finish like its label in the script, and
`DECISION.SPAN.md` for each shared span.

Exit codes, as `kinetic routes`: 0 when it ran; 1, writing nothing, when
a decision breaks the span rules (listed on stderr); 2 for bad
arguments, a folder without a readable manifest, or a `--lang` the
folder lacks.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from kinetic_extract import language_file, text_tags
from kinetic_extract.folder_model import audio_tracks, move_on, walk_layers
from kinetic_extract.report import (
    ReportError,
    _item_id,
    _listed_languages,
    _num,
    _str,
    malformed_branches,
    read_manifest,
)
from kinetic_extract.routes import (
    CONTINUES,
    RETURNS,
    ChapterMark,
    DecisionNode,
    Element,
    Model,
    Route,
    SpanNode,
    Stretch,
    _picks,
    build_model,
)
from kinetic_extract.version import kinetic_version

BASE_MARK = "[base] "
MAIN_FILE = "main.md"
_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")


# ---------------------------------------------------------------------------
# Words in the chosen language
# ---------------------------------------------------------------------------

class Words:
    """The manifest's strings in the chosen language: each from the
    language file when it has it, else the manifest's marked `[base] `.
    With no language file, the manifest's, unmarked."""

    def __init__(self, data: dict[str, Any] | None) -> None:
        self.data = data

    def _table(self, key: str) -> dict[str, Any]:
        table = self.data.get(key) if self.data else None
        return table if isinstance(table, dict) else {}

    @staticmethod
    def _translation(entry: Any) -> str | None:
        text = entry.get("text") if isinstance(entry, dict) else None
        return text if isinstance(text, str) and text.strip() else None

    def _pick(self, found: str | None, base: str) -> str:
        if self.data is None or found is not None:
            return found if found is not None else base
        return BASE_MARK + base

    def text(self, item_id: str, base: str) -> str:
        return self._pick(self._translation(self._table("items").get(item_id)),
                          base)

    def speaker(self, base: str) -> str:
        name = self._table("speakers").get(base)
        return self._pick(name if isinstance(name, str) and name.strip()
                          else None, base)

    def title(self, base: str) -> str:
        return self._pick(self._translation(self.data.get("title"))
                          if self.data else None, base)

    def _decision(self, decision_id: Any) -> dict[str, Any]:
        entry = self._table("decisions").get(decision_id) \
            if isinstance(decision_id, str) else None
        return entry if isinstance(entry, dict) else {}

    def prompt(self, decision_id: Any, base: str) -> str:
        return self._pick(self._translation(
            self._decision(decision_id).get("prompt")), base)

    def label(self, decision_id: Any, route_id: Any, base: str) -> str:
        routes = self._decision(decision_id).get("routes")
        entry = routes.get(route_id) if isinstance(routes, dict) \
            and isinstance(route_id, str) else None
        return self._pick(self._translation(entry), base)

    def chapter(self, chapter_id: str, base: str) -> str:
        return self._pick(self._translation(
            self._table("chapters").get(chapter_id)), base)

    def voice_file(self, item_id: str) -> str | None:
        """This language's own recording of the item, if it has one."""
        voice = self.data.get("voice") if self.data else None
        if not isinstance(voice, dict):
            return None
        items, tracks = voice.get("items"), voice.get("tracks")
        track_id = items.get(item_id) if isinstance(items, dict) else None
        track = tracks.get(track_id) if isinstance(tracks, dict) \
            and isinstance(track_id, str) else None
        return _str(track.get("file")) if isinstance(track, dict) else None


def read_language(folder: Path, manifest: dict[str, Any], tag: str
                  ) -> dict[str, Any] | None:
    """The language file for `tag`, or None for the base language.
    Raises ReportError for a tag the folder does not offer."""
    base = _str(manifest.get("language")) or language_file.DEFAULT_LANGUAGE
    if tag == base:
        return None
    listed = _listed_languages(manifest)
    if tag not in listed:
        offered = ", ".join([base, *listed])
        raise ReportError(f"--lang {tag}: the folder offers {offered}")
    path = folder / language_file.json_path(tag)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ReportError(f"cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ReportError(f"{path} is not a JSON object")
    return data


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------

def _seconds(value: float) -> str:
    return f"{value:g} s"


def _transition_step(tr: Any) -> str:
    """One transition as words: `dissolve 0.5 s`, `fade out 0.5 s, hold 0
    s, in 1 s` (`through #ffffff` with a colour), `wipe right 1 s`, `zoom
    in 0.5 s`, `imageDissolve through media/m.png 1 s`, `squares 1 s`,
    `pixellate 5 steps 1 s`; "" for one it does not know."""
    if not isinstance(tr, dict):
        return ""
    kind = tr.get("kind")
    if kind == "dissolve":
        return f"dissolve {_seconds(_num(tr, 'seconds', 0) or 0)}"
    if kind == "fade":
        out, hold, into = (_num(tr, key, 0) or 0
                           for key in ("out", "hold", "in"))
        color = tr.get("color")
        through = (f" through {color}" if isinstance(color, str)
                   and color.lower() != "#000000" else "")
        return f"fade out {out:g} s, hold {hold:g} s, in {into:g} s{through}"
    if kind in ("wipe", "slide", "slideaway", "push", "iris", "zoom"):
        return (f"{kind} {tr.get('direction')} "
                f"{_seconds(_num(tr, 'seconds', 0) or 0)}")
    seconds = _seconds(_num(tr, 'seconds', 0) or 0)
    if kind == "imageDissolve":
        ramp = tr.get("ramp", 8)
        extra = (f", ramp {ramp}" if ramp != 8 else "") \
            + (", reversed" if tr.get("reverse") is True else "")
        return f"imageDissolve through {tr.get('mask')} {seconds}{extra}"
    if kind in ("squares", "blinds"):
        return f"{kind} {seconds}"
    if kind == "pixellate":
        return f"pixellate {tr.get('steps')} steps {seconds}"
    return ""


def _shake(shake: Any) -> str | None:
    """A shake as words: `y 10 px over 0.275 s, period 0.1 s`, `both 15 px,
    random, fading over 1 s, period 0.0167 s`, `path (4, -6) (-4, 6) over
    0.5 s, period 0.06 s`, and `, after 0.5 s` for its `delay`
    (docs/content-format.md, "Shakes"); None without one."""
    if not isinstance(shake, dict):
        return None
    path = shake.get("path")
    if isinstance(path, list):
        how = "path " + " ".join(
            f"({p[0]:g}, {p[1]:g})" for p in path
            if isinstance(p, list) and len(p) == 2
            and all(isinstance(v, (int, float)) for v in p))
    else:
        amplitude = _num(shake, "amplitude", 0) or 0
        how = f"{shake.get('axis', 'both')} {amplitude:g} px"
        if shake.get("wave") == "random":
            how += ", random"
    if shake.get("decay") == "linear":
        how += ", fading"
    seconds = _num(shake, "seconds", 0) or 0
    period = _num(shake, "period", 0) or 0
    words = f"{how} over {seconds:g} s, period {period:g} s"
    delay = _num(shake, "delay", 0) or 0
    return f"{words}, after {delay:g} s" if delay > 0 else words


def _transition(item: dict[str, Any]) -> str:
    """`, ` and the item's transition, an array's steps joined by `
    then ` (docs/content-format.md, "Transitions"); "" without one."""
    tr = item.get("transition")
    steps = tr if isinstance(tr, list) else [tr]
    words = [w for w in (_transition_step(step) for step in steps) if w]
    return f", {' then '.join(words)}" if words else ""


def _layers(item: dict[str, Any]) -> str:
    """`, layers A, B`: a layered image's, animation's or video's layer
    files in drawing order (docs/content-format.md, "Layered pictures");
    "" without any."""
    files = [_layer_name(layer) for _loc, layer, depth
             in walk_layers(item.get("layers"), "") if depth == 1]
    files = [f for f in files if f]
    return f", layers {', '.join(files)}" if files else ""


def _layer_name(layer: dict[str, Any], depth: int = 1) -> str:
    """A layer as `_layers` lists it: its file; an animated layer's
    frames, `A..B (N frames)`; and the layers it holds in brackets
    (docs/content-format.md, "Layered pictures")."""
    name = str(layer["file"]) if _str(layer.get("file")) else ""
    frames = layer.get("frames")
    if isinstance(frames, list) and frames:
        name = f"{frames[0]}..{frames[-1]} ({len(frames)} frames)"
    inner = [_layer_name(child, depth + 1) for child in
             (layer.get("layers") if isinstance(layer.get("layers"), list)
              else []) if isinstance(child, dict) and depth < 32]
    inner = [n for n in inner if n]
    if inner:
        name = (name + " " if name else "") + f"[{', '.join(inner)}]"
    return name


def _value(value: Any) -> str:
    if isinstance(value, list):
        return "a colour matrix"
    return f"{value:g}" if isinstance(value, (int, float)) else "?"


def _track(name: str, track: Any) -> str:
    """`zoom 1 to 1.2 over 25 s`, `, 3 times` or `, for ever` for its
    repeat, a lead-in before its loop (`loopFrom`) as `..., then to 0.4
    to 0.6 over 8 s, for ever`; a still value as `alpha 0.5`."""
    if not isinstance(track, dict):
        return name
    steps = track.get("steps")
    steps = [st for st in steps if isinstance(st, dict)] \
        if isinstance(steps, list) else []
    text = f"{name} {_value(track.get('from'))}"
    if not steps:
        return text

    def run(part: list[dict[str, Any]]) -> str:
        seconds = sum(st["seconds"] for st in part
                      if isinstance(st.get("seconds"), (int, float)))
        return "".join(f" to {_value(st['to'])}" for st in part
                       if "to" in st) + f" over {seconds:g} s"
    split = track.get("loopFrom")
    if isinstance(split, int) and not isinstance(split, bool) \
            and 0 < split < len(steps) and "repeat" in track:
        text += run(steps[:split]) + ", then" + run(steps[split:])
    else:
        text += run(steps)
    repeat = track.get("repeat")
    if repeat is True:
        text += ", for ever"
    elif isinstance(repeat, int) and not isinstance(repeat, bool) \
            and repeat > 1:
        text += f", {repeat} times"
    return text


def _motion(motion: Any) -> str | None:
    """A motion's tracks, then its leave's: `zoom 1 to 1.2 over 25 s;
    leave: alpha 1 to 0 over 1 s`; None without a motion."""
    if not isinstance(motion, dict):
        return None

    def tracks_of(block: Any) -> list[str]:
        return [_track(str(name), track) for name, track in block.items()] \
            if isinstance(block, dict) else []

    parts = tracks_of(motion.get("tracks"))
    leave = motion.get("leave")
    gone = tracks_of(leave.get("tracks") if isinstance(leave, dict)
                     else None)
    if gone:
        parts.append("leave: " + "; ".join(gone))
    return "; ".join(parts) or None


def media_comments(item: dict[str, Any], tracks: dict[str, Any],
                   words: Words, item_id: str) -> list[str]:
    out: list[str] = []
    kind = item.get("type")
    if kind == "image" and _str(item.get("file")):
        out.append(f"image: {item['file']}{_layers(item)}"
                   f"{_transition(item)}")
    elif kind == "animation" and isinstance(item.get("frames"), list) \
            and item["frames"]:
        frames = [str(f) for f in item["frames"]]
        span = frames[0] if len(frames) == 1 \
            else f"{frames[0]} .. {frames[-1]}"
        dissolves = item.get("frameDissolveSeconds")
        fades = ", frames dissolve" if isinstance(dissolves, list) and any(
            isinstance(d, (int, float)) and d > 0 for d in dissolves) else ""
        out.append(f"animation: {span}, {len(frames)} frames{fades}"
                   f"{_layers(item)}{_transition(item)}")
    elif kind == "video" and _str(item.get("file")):
        extra = ""
        start = _num(item, "startSeconds", None)
        end = _num(item, "endSeconds", None)
        if start is not None or end is not None:
            whole = _num(item, "durationSeconds", None)
            extra += (f", {start or 0:g} to "
                      f"{end if end is not None else whole or 0:g} s")
        segments = item.get("segments")
        if isinstance(segments, list) and segments:
            extra += f", {len(segments)} segments"
        out.append(f"video: {item['file']}{extra}{_layers(item)}"
                   f"{_transition(item)}")
    elif kind == "text" and isinstance(item.get("layers"), list):
        # Sprites over the reader's picture (docs/content-format.md).
        files = _layers(item)[len(", layers "):] or "none"
        keep = ", over its own" if item.get("keepLayers") is True else ""
        out.append(f"sprites over the picture: {files}{keep}"
                   f"{_transition(item)}")

    def track_name(track_id: Any) -> str:
        track = tracks.get(track_id) if isinstance(track_id, str) else None
        name = _str(track.get("file")) if isinstance(track, dict) else None
        return name or str(track_id)

    if out and item.get("carries") is False:
        out[-1] += ", does not carry on"

    shaking = _shake(item.get("shake"))
    if shaking:
        out.append(f"shake: {shaking}")
    timed = move_on(item)
    if timed == "media":
        out.append("moves on by itself: when its "
                   f"{'frames' if kind == 'animation' else 'passes'} end")
    elif timed is not None:
        out.append(f"moves on by itself: after {timed:g} s")
    if kind in ("image", "animation", "video"):
        moving = _motion(item.get("motion"))
        if moving:
            out.append(f"motion: {moving}")
    for _loc, layer, _depth in walk_layers(item.get("layers"), ""):
        moving = _motion(layer.get("motion"))
        if moving:
            out.append(f"motion of {_layer_name(layer)}: {moving}")

    def frame_sounds(sounds: Any) -> str | None:
        if not isinstance(sounds, list) or not any(sounds):
            return None
        return "; ".join(
            f"frame {k + 1} " + ", ".join(track_name(t) for t in entry)
            for k, entry in enumerate(sounds)
            if isinstance(entry, list) and entry)

    sounds = frame_sounds(item.get("frameSounds")) \
        if kind == "animation" else None
    if sounds:
        out.append(f"frame sounds: {sounds}")
    for _loc, layer, _depth in walk_layers(item.get("layers"), ""):
        # An animated layer's (docs/plan.md Phase 65 item 9).
        sounds = frame_sounds(layer.get("frameSounds"))
        if sounds:
            out.append(f"frame sounds of {_layer_name(layer)}: {sounds}")

    audio = item.get("audio")
    if isinstance(audio, dict):
        if "music" in audio:
            music = audio["music"]
            out.append("music: " + ("stop" if music is None
                                    else track_name(music)))
        ambience = audio.get("ambience")
        waits = audio.get("ambienceAfter")
        waits = waits if isinstance(waits, dict) else {}

        def after(name: str, channel: Any) -> str:
            return f"{name} (after {channel})" if channel else name

        if isinstance(ambience, list):
            out.append("ambience: " + (", ".join(
                after(track_name(t), waits.get(t)) for t in ambience)
                or "stop"))
        sfx = audio.get("sfx")
        if isinstance(sfx, list) and sfx:
            out.append("sfx: " + ", ".join(
                after(track_name(s.get("track")), s.get("after"))
                for s in sfx if isinstance(s, dict)))
        sound = audio.get("videoSound")
        if isinstance(sound, dict):
            out.append(f"video sound: {track_name(sound.get('track'))}")
    own = words.voice_file(item_id)
    if own:
        out.append(f"voice: {own}")
    elif isinstance(audio, dict) and "voice" in audio:
        out.append(f"voice: {track_name(audio['voice'])}")
    return [f"<!-- {line} -->" for line in out]


def item_block(item: Any, index: int, tracks: dict[str, Any],
               words: Words) -> str:
    item_id = _item_id(item, index)
    lines = [f'<a id="{item_id}"></a>']
    if not isinstance(item, dict):
        return lines[0]
    lines.extend(media_comments(item, tracks, words, item_id))
    text = _str(item.get("text"))
    if text and text.strip():
        shown = text_tags.plain_text(words.text(item_id, text))
        speaker = _str(item.get("speaker"))
        thinks = " (thinks)" if item.get("thought") is True else ""
        box = _box(item)
        if speaker:
            lines.append(f"{box}{words.speaker(speaker)}{thinks}: {shown}")
        elif thinks:
            lines.append(f"{box}(thinks): {shown}")
        else:
            lines.append(f"{box}{shown}")
    return "\n".join(lines)


def _box(item: dict[str, Any]) -> str:
    """`[BOX, SIDE] `, or `[BOX, SIDE, new run] ` for a line starting a
    new run, before a line drawn in a text box (docs/content-format.md,
    "Text boxes"); "" for a line in the usual band."""
    box = _str(item.get("box"))
    if not box:
        return ""
    side = "out" if item.get("side") == "out" else "in"
    clear = ", new run" if item.get("boxClear") is True else ""
    return f"[{box}, {side}{clear}] "


# ---------------------------------------------------------------------------
# The document
# ---------------------------------------------------------------------------

def route_name(decision: DecisionNode, route: Route | SpanNode) -> str:
    """A route, or a shared span, by its decision (span ids are unique
    among the decision's route ids)."""
    own = route.span.id if isinstance(route, SpanNode) else route.id
    return f"{decision.decision.id}/{own}"


def route_file(decision: DecisionNode, route: Route | SpanNode) -> str:
    own = route.span.id if isinstance(route, SpanNode) else route.id
    return (f"{_UNSAFE.sub('_', str(decision.decision.id))}."
            f"{_UNSAFE.sub('_', str(own))}.md")


class Writer:
    """Renders lines of the model as Markdown blocks."""

    def __init__(self, model: Model, manifest: dict[str, Any],
                 words: Words) -> None:
        self.model = model
        self.items = model.items
        self.tracks = audio_tracks(manifest)
        self.words = words

    def iid(self, k: int) -> str:
        return _item_id(self.items[k], k)

    def span_name(self, route: Route | SpanNode) -> str:
        """The shared span a route's (or a span's) `then` names, by its
        decision."""
        assert route.then is not None
        holder = self.model.decisions[route.then[0]]
        return f"{holder.id}/{holder.shared[route.then[1]].id}"

    def leads(self, decision: DecisionNode, route: Route | SpanNode) -> str:
        """Where a route, or a shared span, leads once read."""
        if route.then is not None:
            return f"goes on to shared span {self.span_name(route)}"
        if route.outcome == CONTINUES:
            return f"joins at {self.iid(decision.decision.continue_at)}"
        if isinstance(route, Route) and route.return_to is not None:
            back = self.model.decisions[route.return_to].id
            filler = " (filler)" if route.filler else ""
            return f"goes back to the choice {back}{filler}"
        if route.outcome == RETURNS:
            return "returns to the choice"
        return "the choice is offered again"

    def carries_on(self, decision: DecisionNode) -> str:
        if decision.carries_on >= len(self.items):
            return "the story ends once every route has played"
        what = f"carries on at {self.iid(decision.carries_on)}"
        return f"{what} once every route has played" if decision.pure \
            else what

    def stretch(self, s: Stretch) -> list[str]:
        return [item_block(self.items[k], k, self.tracks, self.words)
                for k in range(s.start, s.end + 1)]

    def choice(self, node: DecisionNode, link_files: bool) -> list[str]:
        decision = node.decision
        prompt = text_tags.plain_text(
            self.words.prompt(decision.id, node.prompt))
        rows = []
        for route in node.routes:
            label = text_tags.plain_text(
                self.words.label(decision.id, route.id, route.label))
            where = f"[{route_name(node, route)}]" \
                f"({route_file(node, route)})" if link_files \
                else route_name(node, route)
            picture = f"; picture {route.picture}" if route.picture \
                else ""
            rows.append(f"{route.index + 1}. {label} ({where}, "
                        f"{route.result}: {self.leads(node, route)}"
                        f"{self.after(node, route)}{picture})")
        spans = []
        for span in node.spans:
            where = f"[{route_name(node, span)}]" \
                f"({route_file(node, span)})" if link_files \
                else route_name(node, span)
            kind = "between routes, not after the last" \
                if span.span.between else span.span.result
            spans.append(f"- shared span {where} ({kind}: "
                         f"{self.leads(node, span)}; {self.reached(span)})")
        return [f"### Choice {decision.id}: {prompt}",
                "\n".join(rows),
                *(["\n".join(spans)] if spans else []),
                *self.follows(node),
                f"<!-- choice {decision.id}: {self.carries_on(node)} -->"]

    @staticmethod
    def reached(span: SpanNode) -> str:
        names = ", ".join(route_name(node, route)
                          for node, route in span.leads)
        return f"reached from routes {names or 'none'}"

    @staticmethod
    def after(node: DecisionNode, route: Route) -> str:
        """On a following decision, the pick a route takes."""
        if node.follows is None:
            return ""
        if route.when is None:
            return f"; after any other pick at {node.follows}"
        return f"; after {_picks(route.when)} at {node.follows}"

    def follows(self, node: DecisionNode) -> list[str]:
        """What a following decision does in place of its choice screen
        (docs/content-format.md, "Branches")."""
        if node.follows is None:
            return []
        nested = list(dict.fromkeys(
            pick[k] for route in node.routes for pick in route.when or []
            if isinstance(pick, list) for k in range(1, len(pick), 2)))
        picks = (f"the pick at {node.follows}" if not nested else
                 f"the picks at {node.follows} and, inside its routes, at "
                 + " and ".join(map(str, nested)))
        what = (f"<!-- choice {node.decision.id} follows {node.follows}: "
                f"with Play all routes off it shows no choice and plays the "
                f"route taking {picks}")
        if node.passes:
            what += (f"; after {_picks(node.passes)} there: no route, "
                     f"carries on at "
                     f"{self.iid(node.decision.continue_at)}")
        return [what + " -->"]

    def route_heading(self, node: DecisionNode, route: Route) -> list[str]:
        label = text_tags.plain_text(
            self.words.label(node.decision.id, route.id, route.label))
        count = route.end - route.start + 1
        first, last = self.iid(route.start), self.iid(route.end)
        span = first if first == last else f"{first}..{last}"
        return [f"## Route {route_name(node, route)}: {label}",
                f"<!-- {count} item{'s' if count != 1 else ''}, {span}, "
                f"{route.result} -->"]

    def route(self, node: DecisionNode, route: Route) -> list[str]:
        """A route's heading, its whole line (nested routes inline), and
        where it leads."""
        name = f"Route {route_name(node, route)}"
        return [*self.route_heading(node, route),
                *self.line(route.line, name, inline=True),
                f"<!-- end of route {route_name(node, route)} "
                f"({route.result}): {self.leads(node, route)} -->"]

    def span(self, node: DecisionNode, span: SpanNode) -> list[str]:
        """A shared span's heading, its items, and where it leads."""
        name = route_name(node, span)
        first, last = self.iid(span.span.start), self.iid(span.span.end)
        count = span.span.end - span.span.start + 1
        return [f"## Shared span {name}: {self.reached(span)}",
                f"<!-- {count} item{'s' if count != 1 else ''}, "
                f"{first if first == last else f'{first}..{last}'}, "
                f"{span.span.result} -->",
                *self.line(span.line, f"Shared span {name}", inline=True),
                f"<!-- end of shared span {name} ({span.span.result}): "
                f"{self.leads(node, span)} -->"]

    def line(self, elements: list[Element], name: str,
             inline: bool) -> list[str]:
        """A line's blocks. With `inline`, each decision's routes follow
        its choice and the line resumes under `NAME, after choice ID`
        (or under the heading of a chapter starting there); without, the
        choice links to the routes' files. A chapter starts under its
        `## Chapter ID: label` heading, which names the route or span it
        lies in (`name`) off the main line."""
        out: list[str] = []
        for element in elements:
            if isinstance(element, Stretch):
                out.extend(self.stretch(element))
                continue
            if isinstance(element, ChapterMark):
                if inline and out and out[-1].startswith(f"## {name}, after "):
                    out.pop()  # the chapter's heading says where it resumes
                chapter = element.chapter
                where = "" if name == "Main line" \
                    else f" (in {name[0].lower()}{name[1:]})"
                out.append(f"## Chapter {chapter.id}: "
                           f"{self.words.chapter(chapter.id, chapter.label)}"
                           f"{where}")
                continue
            out.extend(self.choice(element, link_files=not inline))
            if inline:
                for route in element.routes:
                    out.extend(self.route(element, route))
                for span in element.spans:
                    out.extend(self.span(element, span))
                out.append(f"## {name}, after choice {element.decision.id}")
        if inline and out and out[-1].startswith(f"## {name}, after "):
            out.pop()  # nothing follows on this line
        return out

    def off_line(self) -> list[str]:
        indices = self.model.off_line()
        if not indices:
            return []
        return ["## On no line",
                "<!-- items the main line and the routes do not hold: no "
                "reading reaches them (kinetic routes) -->",
                *[item_block(self.items[k], k, self.tracks, self.words)
                  for k in indices]]


def _header(manifest: dict[str, Any], folder: Path, words: Words,
            tag: str | None, what: str) -> list[str]:
    title = _str(manifest.get("title"))
    base = _str(manifest.get("language")) or language_file.DEFAULT_LANGUAGE
    language = f"language {tag}" if tag and words.data is not None \
        else f"language {base} (the base)"
    return [f"# {words.title(title) if title else '(no title)'}",
            f"<!-- kinetic export of {folder}, {what}, {language}, "
            f"Kinetic {kinetic_version()} -->"]


def _document(blocks: list[str]) -> str:
    return "\n\n".join(blocks) + "\n"


def export_story(folder: Path, manifest: dict[str, Any], words: Words,
                 tag: str | None) -> str:
    """The whole story as one Markdown document."""
    model = build_model(manifest)
    writer = Writer(model, manifest, words)
    blocks = [*_header(manifest, folder, words, tag, "the whole story"),
              "## Main line", *writer.line(model.line, "Main line", True)]
    if model.story_end:
        blocks.append("<!-- the story ends here -->")
    blocks.extend(writer.off_line())
    return _document(blocks)


def export_files(folder: Path, manifest: dict[str, Any], words: Words,
                 tag: str | None) -> dict[str, str]:
    """File name -> Markdown: main.md and one file per route."""
    model = build_model(manifest)
    writer = Writer(model, manifest, words)
    main = [*_header(manifest, folder, words, tag, "the main line"),
            "## Main line", *writer.line(model.line, "Main line", False)]
    if model.story_end:
        main.append("<!-- the story ends here -->")
    main.extend(writer.off_line())
    files = {MAIN_FILE: _document(main)}
    for node in model.drawn:
        for route in node.routes:
            name = route_file(node, route)
            files[name] = _document([
                *_header(manifest, folder, words, tag,
                         f"route {route_name(node, route)}"),
                *writer.route(node, route)])
        for span in node.spans:
            files[route_file(node, span)] = _document([
                *_header(manifest, folder, words, tag,
                         f"shared span {route_name(node, span)}"),
                *writer.span(node, span)])
    return files


# ---------------------------------------------------------------------------
# The command
# ---------------------------------------------------------------------------

def run(args: argparse.Namespace) -> int:
    folder = Path(args.folder)
    try:
        manifest = read_manifest(folder)
        data = read_language(folder, manifest, args.lang) \
            if args.lang else None
    except ReportError as exc:
        print(f"kinetic export: {exc}", file=sys.stderr)
        return 2
    if malformed_branches("export", folder, manifest):
        return 1
    words = Words(data)
    if args.out is None:
        sys.stdout.write(export_story(folder, manifest, words, args.lang))
        return 0
    out = Path(args.out)
    files = export_files(folder, manifest, words, args.lang)
    try:
        out.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out / name).write_text(text, encoding="utf-8", newline="\n")
    except OSError as exc:
        print(f"kinetic export: cannot write {out}: {exc}", file=sys.stderr)
        return 2
    print(f"kinetic export: wrote {len(files)} files to {out}")
    return 0


def register(subcommands: Any) -> None:
    """Add `export` to the `kinetic` command (kinetic_cli)."""
    argp = subcommands.add_parser(
        "export", help="the story as Markdown, the main line and each route, "
                       "to lay beside the script",
        description="Export a game folder's story as Markdown, the main "
                    "line and each route, so an agent can lay a route "
                    "beside its Ren'Py source (CREATE.md, \"kinetic "
                    "export\").")
    argp.add_argument("folder", help="the game folder (its manifest.json)")
    argp.add_argument("--lang", metavar="TAG",
                      help="read the texts from this language file, the "
                           "base's marked [base] where it lacks one")
    argp.add_argument("--out", metavar="DIR",
                      help="write main.md and one file per route and "
                           "shared span here, in place of stdout")
    argp.set_defaults(run=run)
