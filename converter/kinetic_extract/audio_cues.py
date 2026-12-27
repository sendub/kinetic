"""Ren'Py audio cues -> per-item Kinetic audio (docs/plan.md Phase 47,
item 8; docs/content-format.md "Audio").

The timeline hands every ``audio`` event and every emitted item to a
``CueWalker``. The walker resolves the statement's names and files the
way Ren'Py does, keeps the channels' state, and gives each item an
``audio`` dict in the content format's item shape (``music``,
``ambience``, ``fadeMs``, ``sfx``, ``voice``) whose values are track ids.
The tracks themselves (``AudioTrack``: the source file, where a play
starts and loops, the volume, whether music loops) are what the shipping
step (kinetic_extract.audio_ship, item 9) ships, measures and writes as
``audio.tracks``, moving the cues into the manifest items.

Mapping (Ren'Py 8.3 rules, read from its renpy/audio and renpy/common):

- the ``music`` channel is the item's music; ``stop music`` is null;
- a looping play on any other channel puts that channel's loop in the
  ambience set and a stop takes it out. A play stops what its channel
  was playing, so a one-shot on a looping channel ends the loop;
- a play that does not loop is a one-shot whose ``channel`` is the Ren'Py
  channel, except on ``audio``: each sound there gets a fresh
  sub-channel, so its one-shots overlap and ``stop audio`` stops nothing;
- ``voice`` (and a play on the voice channel) is the voice of the next
  item that carries a line;
- loop defaults: ``music`` loops, ``sound``, ``voice`` and ``audio`` do
  not, a registered channel loops unless registered with ``loop=False``;
- each cue attaches to the next item emitted, with the whole ambience
  set when it changed. ``fadein``/``fadeout`` become ``fadeMs`` (the
  longest given, for the item's music and ambience changes);
- ``queue`` (docs/plan.md Phase 61 item 4; renpy/audio/music.py
  ``queue``: the file plays when the one playing on the channel ends,
  at once on an idle channel, and files queued within one interaction
  chain): on a channel where a one-shot may still play or wait, a
  one-shot queues there (``after``) and a loop joins the ambience set
  once the channel is idle (``ambienceAfter``), whether the play came
  before the same item or an earlier one; on an idle channel, or one
  whose loop plays, it plays like ``play``. On ``audio`` each sound
  takes an idle sub-channel, so a queue there overlaps like a play.
  ``queue music`` changes the music at its item, after ``stop music
  fadeout N`` with that fade; while music plays (Ren'Py waits for the
  track's end) it is reported.

Menus: a cue read before a menu reaches the first item of every route,
each route starts from the state before the menu, and a cue after a
route's last item stays on that item. When the routes are read in a row
(a menu kept linear, a decision the CLI withdraws), the cue plays once,
on the first route's first item: the later routes' first items hold it
as a copy ``collapse_copies`` takes back (docs/plan.md Phase 60 item
9o3g). After the menu the last route's
state goes on; when the routes left different ambience sets, the next
ambience change says so. A shared span laid out after the routes plays on
from what played where the walk first read it. A cue after a nested
decision that ends its enclosing route, no item between, goes on the last
item of each of its routes that goes on, with that route's ambience
(docs/plan.md Phase 60 item 9o2i). When the CLI withdraws a decision
those routes pass through, they are read in a row, so the copies give
way to the cue on the route's last item alone (``collapse_copies``; item
9o2l).
"""

from __future__ import annotations

import ast
import os
import re
from collections.abc import Callable, Container, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .audio_statements import (EXPRESSION, PLAYLIST, UNPARSEABLE,
                               AudioChannel, AudioRef, AudioStatement)
from .parser import Event, FileParse, Report
from .rpa import AssetArchives, RpaArchive, extract_cached

if TYPE_CHECKING:
    from .auto_voice import AutoVoice
    from .timeline import ItemRecord

__all__ = ["AudioFiles", "AudioSource", "AudioTrack", "CueWalker",
           "carry_dropped_audio", "drop_tracks", "fresh_track_id",
           "frame_sound_ids", "merge_audio", "rename_tracks",
           "FrameSound", "NoFrameSound", "frame_sound",
           "sound_function", "track_ids"]

# renpy/common/00audio.rpy `_scan_audio_directory`: the files under
# game/audio/ that get an automatic `audio.<name>`.
AUDIO_NAME_EXTS = frozenset({".wav", ".mp2", ".mp3", ".ogg", ".opus",
                             ".flac"})
# From this Ren'Py on, `register_channel(loop=None)` no longer loops: the
# absent default became a sentinel and an explicit None reads as False.
NONE_STOPS_LOOPING = (8, 4)
_VERSION_RE = re.compile(r"""^version\s*=\s*['"](\d+)\.(\d+)""", re.M)
_SPEC_RE = re.compile(r"<(.*)>(.*)")  # Ren'Py's own split_filename rule
_ID_BAD_RE = re.compile(r"[^A-Za-z0-9_-]+")

_BUILTIN_CHANNELS = {
    "music": AudioChannel("music", "music", True),
    "sound": AudioChannel("sound", "sfx", False),
    "voice": AudioChannel("voice", "voice", False),
    "audio": AudioChannel("audio", "sfx", False),
    "movie": AudioChannel("movie", "music", False, movie=True),
}
_KEY_ORDER = ("music", "ambience", "ambienceAfter", "fadeMs", "sfx",
              "voice", "videoSound")

MISSING = "audio file {file!r} missing: cue dropped"
MISSING_VOICE = "voice file {file!r} missing: cue dropped"
AFTER_LAST = "audio cue after the last item: not converted"
QUEUED_MUSIC = ("queue music while music plays: it changes at its item, "
                "not when the track playing ends")
SILENCE = "<silence> not converted"
TO_SPEC = "<to N> not converted: the track plays to its end"
UNDEFINED = "audio name {name!r} is not defined: not converted"
UNKNOWN_CHANNEL = ("audio channel {channel!r} is not registered in the "
                   "scripts: not converted")
MOVIE = "the movie channel plays video: not converted"
VOICE_MENU = "voice before a menu: not converted"
VOICE_EXTEND = ("voice before an extend line: not converted (the line "
                "joins the item before it, which keeps its own voice)")
VOICE_NO_LINE = "voice with no line after it in its route: not converted"
EMPTY_ROUTE = "audio cue in a choice block with no item: not converted"
AMBIGUOUS = ("ambience after a menu whose routes leave different sets: "
             "computed from the last route's")


@dataclass(frozen=True)
class AudioSource:
    """Where an audio file's bytes are: a loose file under game/
    (``path``) or an archive member (``archive`` and ``member``).
    ``asset`` is the ledger's display name and ``source_ref`` the media
    source (docs/extracting.md, "Build ledger")."""

    asset: str
    source_ref: dict[str, str]
    path: Path | None = None
    archive: RpaArchive | None = None
    member: str | None = None


@dataclass
class AudioTrack:
    """One track the cues name: one source file played one way.

    Several tracks may share a file (another start, loop point, volume,
    or music that does not loop). The shipping step (audio_ship) ships
    ``local_path()`` and writes ``fields()`` with the measured
    duration."""

    id: str
    source: AudioSource
    start_seconds: float = 0.0
    loop_start_seconds: float | None = None
    volume: float = 1.0
    loop: bool = True

    @property
    def asset(self) -> str:
        return self.source.asset

    @property
    def source_ref(self) -> dict[str, str]:
        return self.source.source_ref

    def local_path(self) -> Path:
        """The file to ship; an archive member is extracted on first
        need into the shared extraction cache."""
        if self.source.path is not None:
            return self.source.path
        assert self.source.archive is not None and self.source.member
        return extract_cached(self.source.archive, self.source.member)

    def fields(self) -> dict[str, Any]:
        """The track's content-format fields that differ from their
        defaults (``file`` and ``durationSeconds`` come with shipping)."""
        out: dict[str, Any] = {}
        if self.start_seconds:
            out["startSeconds"] = self.start_seconds
        if self.loop_start_seconds is not None:
            out["loopStartSeconds"] = self.loop_start_seconds
        if self.volume != 1.0:
            out["volume"] = self.volume
        if not self.loop:
            out["loop"] = False
        return out


class AudioFiles:
    """The game's audio files as Ren'Py's loader sees them: loose under
    game/, then in the ``.rpa`` archives, each name tried as given and
    then under game/audio/ (``renpy.loader.load(name, directory=
    "audio")``)."""

    def __init__(self, game_dir: Path,
                 archives: AssetArchives | None = None) -> None:
        self.game_dir = Path(game_dir)
        self.archives = archives
        self._names: dict[str, str] | None = None

    def find(self, name: str) -> AudioSource | None:
        rel = re.sub(r"/+", "/", name).lstrip("/")
        for cand in (rel, f"audio/{rel}"):
            found = self.find_at(cand)
            if found is not None:
                return found
        return None

    def find_at(self, rel: str) -> AudioSource | None:
        """The file at exactly `rel` under game/, loose or archived."""
        loose = self.game_dir / rel
        if loose.is_file():
            ref = f"game/{rel}"
            return AudioSource(ref, {"path": ref}, path=loose)
        hit = self.archives.member(rel) if self.archives else None
        if hit is not None:
            arc, key = hit
            archive = f"game/{arc.path.name}"
            return AudioSource(f"{archive}!{key}",
                               {"archive": archive, "member": key},
                               archive=arc, member=key)
        return None

    def names(self) -> dict[str, str]:
        """The automatic ``audio.`` names: each file under game/audio/
        (any depth, loose or archived) with an audio extension is named
        by its base name lowercased; the first path in sorted order wins
        a clash (renpy/common/00audio.rpy)."""
        if self._names is None:
            found: set[str] = set()
            for dirpath, _dirs, files in os.walk(self.game_dir / "audio"):
                found.update(
                    (Path(dirpath) / f).relative_to(self.game_dir).as_posix()
                    for f in files)
            if self.archives is not None:
                found.update(k for k in self.archives.keys()
                             if k.startswith("audio/"))
            names: dict[str, str] = {}
            for rel in sorted(found):
                base, ext = os.path.splitext(os.path.basename(rel))
                if ext.lower() in AUDIO_NAME_EXTS:
                    names.setdefault(base.lower(), rel)
            self._names = names
        return self._names

    def renpy_version(self) -> tuple[int, int] | None:
        """(major, minor) of the Ren'Py shipped beside game/, if any."""
        path = self.game_dir.parent / "renpy" / "vc_version.py"
        try:
            m = _VERSION_RE.search(path.read_text("utf-8", "replace"))
        except OSError:
            return None
        return (int(m.group(1)), int(m.group(2))) if m else None


@dataclass
class _Group:
    """The cues read since the last item, waiting for the next one."""

    music: str | None = None
    music_set: bool = False
    ambience_set: bool = False
    fades: list[float] = field(default_factory=list)
    sfx: list[dict[str, str]] = field(default_factory=list)
    channels: set[str] = field(default_factory=set)  # named a track here
    origins: list[tuple[FileParse, str, str]] = field(default_factory=list)
    # Each change to the ambience set, in order: (slot, track), a track
    # None taking the slot out; replayed on another route's set.
    changes: list[tuple[str, str | None]] = field(default_factory=list)
    # Loops a `queue` put in the set to wait for their channel's one-shots:
    # track id -> channel (rendered for those still in the set).
    after: dict[str, str] = field(default_factory=dict)
    # A route's copy of the cues before its menu (CueWalker.route_start):
    # those cues' one-shots, and what the route's own cues set since, for
    # the item that takes them without the menu's (render_own; item
    # 9o3g). None for any other group.
    inherited: list[dict[str, str]] | None = None
    music_own: bool = False
    ambience_own: bool = False
    own_fades: list[float] = field(default_factory=list)

    def render(self, ambience: dict[str, str]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if self.music_set:
            out["music"] = self.music
        if self.ambience_set:
            out["ambience"] = list(dict.fromkeys(ambience.values()))
            waits = {track: channel for track, channel in self.after.items()
                     if track in out["ambience"]}
            if waits:
                out["ambienceAfter"] = waits
        if self.fades and (self.music_set or self.ambience_set):
            out["fadeMs"] = round(max(self.fades) * 1000)
        if self.sfx:
            out["sfx"] = [dict(entry) for entry in self.sfx]
        return out

    def render_own(self, ambience: dict[str, str]) -> dict[str, Any]:
        """A route copy's render (``inherited`` set) without the cues of
        its menu's lead: the music and ambience set when the route's own
        cues set them, their fades, its own one-shots."""
        assert self.inherited is not None
        own = replace(self, music_set=self.music_own,
                      ambience_set=self.ambience_own, fades=self.own_fades,
                      sfx=[e for e in self.sfx
                           if all(e is not i for i in self.inherited)])
        return own.render(ambience)

    def copy(self) -> _Group:
        return replace(self, fades=list(self.fades),
                       sfx=[dict(e) for e in self.sfx],
                       channels=set(self.channels),
                       origins=list(self.origins),
                       changes=list(self.changes),
                       after=dict(self.after),
                       own_fades=list(self.own_fades))

    def route_copy(self) -> _Group:
        """This menu lead's copy for a route's start, marked as one."""
        group = self.copy()
        group.inherited = list(group.sfx)
        group.music_own = group.ambience_own = False
        group.own_fades = []
        return group

    def split_inherited(self) -> tuple[_Group, _Group]:
        """A route copy (``inherited`` set) as two leads: the cues before
        its menu alone, and the route's own since (render_own's), as a
        nested menu opening the route takes them (docs/plan.md Phase 60
        item 9o3h)."""
        assert self.inherited is not None
        inherited = self.inherited
        before = len(self.fades) - len(self.own_fades)
        outer = replace(self.copy(), inherited=None,
                        music_set=self.music_set and not self.music_own,
                        ambience_set=(self.ambience_set
                                      and not self.ambience_own),
                        fades=self.fades[:before],
                        sfx=[dict(e) for e in self.sfx
                             if any(e is i for i in inherited)],
                        music_own=False, ambience_own=False, own_fades=[])
        own = replace(self.copy(), inherited=None,
                      music_set=self.music_own,
                      ambience_set=self.ambience_own,
                      fades=list(self.own_fades),
                      sfx=[dict(e) for e in self.sfx
                           if all(e is not i for i in inherited)],
                      music_own=False, ambience_own=False, own_fades=[])
        return outer, own


def merge_audio(earlier: dict[str, Any] | None,
                later: dict[str, Any] | None) -> dict[str, Any] | None:
    """Two items' audio as one: the later music, ambience and voice win,
    one-shots add up, the longest fade stays. A loop waiting for its
    channel (``ambienceAfter``) keeps waiting while the later set keeps
    it."""
    if not earlier or not later:
        return dict(earlier or later) if (earlier or later) else None
    out = dict(earlier)
    for key in ("music", "ambience", "voice"):
        if key in later:
            out[key] = later[key]
    if "ambience" in later:
        waits = {t: c for t, c in earlier.get("ambienceAfter", {}).items()
                 if t in later["ambience"]}
        waits.update(later.get("ambienceAfter", {}))
        out.pop("ambienceAfter", None)
        if waits:
            out["ambienceAfter"] = waits
    if "fadeMs" in later:
        out["fadeMs"] = max(later["fadeMs"], earlier.get("fadeMs", 0))
    if "sfx" in later:
        out["sfx"] = earlier.get("sfx", []) + later["sfx"]
    return {key: out[key] for key in _KEY_ORDER if key in out}


def rename_tracks(audio: dict[str, Any],
                  new_id: dict[str, str]) -> dict[str, Any]:
    """An item's audio with every track id mapped through ``new_id``."""
    out = dict(audio)
    for key in ("music", "voice"):
        if out.get(key) is not None:
            out[key] = new_id[out[key]]
    if "ambience" in out:
        out["ambience"] = [new_id[t] for t in out["ambience"]]
    if "ambienceAfter" in out:
        out["ambienceAfter"] = {new_id[t]: c
                                for t, c in out["ambienceAfter"].items()}
    if "sfx" in out:
        out["sfx"] = [{**e, "track": new_id[e["track"]]} for e in out["sfx"]]
    return out


def track_ids(audio: dict[str, Any]) -> list[str]:
    """Every track id an item's audio names, in field order."""
    ids = [audio[key] for key in ("music", "voice")
           if audio.get(key) is not None]
    ids += audio.get("ambience", [])
    ids += [entry["track"] for entry in audio.get("sfx", [])]
    if "videoSound" in audio:
        ids.append(audio["videoSound"]["track"])
    return ids


def drop_tracks(audio: dict[str, Any],
                gone: set[str]) -> dict[str, Any] | None:
    """An item's audio without the cues of the tracks in ``gone``, as a
    missing file's cue is dropped: their music change, voice and
    one-shots go, and they leave the ambience set (the rest of the set
    stays). A fade with no change left goes too; None when nothing is
    left."""
    out = {key: value for key, value in audio.items()
           if not (key in ("music", "voice") and value in gone)}
    if "ambience" in out:
        out["ambience"] = [t for t in out["ambience"] if t not in gone]
    if "ambienceAfter" in out:
        out["ambienceAfter"] = {t: c for t, c in out["ambienceAfter"].items()
                                if t not in gone}
        if not out["ambienceAfter"]:
            del out["ambienceAfter"]
    if "sfx" in out:
        out["sfx"] = [e for e in out["sfx"] if e["track"] not in gone]
        if not out["sfx"]:
            del out["sfx"]
    if "music" not in out and "ambience" not in out:
        out.pop("fadeMs", None)
    return out or None


def carry_dropped_audio(records: list[ItemRecord]) -> None:
    """Give a dropped item's audio to the next item kept, so a cue still
    reaches the next item the reader sees. Its voice goes with its line,
    which is dropped too."""
    carried: dict[str, Any] | None = None
    givers: list[ItemRecord] = []
    for record in records:
        if record.skipped:
            if record.audio:
                audio = dict(record.audio)
                if audio.pop("voice", None) is not None:
                    record.notes.append("voice dropped with the item")
                carried = merge_audio(carried, audio)
                givers.append(record)
                record.audio = None
            continue
        if carried:
            record.audio = merge_audio(carried, record.audio)
            for giver in givers:
                giver.notes.append(f"audio moved to {record.item['id']}")
        carried, givers = None, []
    for giver in givers:
        giver.notes.append("audio dropped: no later item is kept")


def fresh_track_id(stem: str, taken: Container[str]) -> str:
    """A fresh id of the item-id shape from a file's base name."""
    base = _ID_BAD_RE.sub("-", stem).strip("-_")[:56] or "track"
    candidate, n = base, 2
    while candidate in taken:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


@dataclass(eq=False)
class CopiedCues:
    """The cues one route's end passed to each route of the nested
    decision ending it that goes on (docs/plan.md Phase 60 item 9o2i).
    ``through``: the decisions those routes pass through, the nested one
    first (the timeline's candidates, set by the timeline). When the CLI
    withdraws any of them, ``collapse_copies`` gives the cues to the
    route's last item alone, as for a route ending with no decision
    (item 9o2l).

    Also the cues before a menu on the first item of one of its routes
    after the first to take them (item 9o3g): ``through`` that menu's
    decision, or ``in_a_row`` when the walk kept the menu linear. Once
    collapsed, the item keeps its route's own cues alone, as the routes
    are read in a row and the first already played them."""

    through: list[Any] = field(default_factory=list)
    in_a_row: bool = False


@dataclass
class AudioLog:
    """The audio written onto one item after it was emitted, in order:
    its audio before (``base``) and each piece, with the copy it belongs
    to and whether it is that copy's cue for the route's last item, given
    only when the copy is collapsed (``alone``). Whatever rewrites the
    items' audio before ``collapse_copies`` runs rewrites these too (the
    CLI's track ids per project)."""

    record: ItemRecord
    base: dict[str, Any] | None
    pieces: list[tuple[CopiedCues | None, bool, dict[str, Any]]] = field(
        default_factory=list)


def collapse_copies(log: list[AudioLog],
                    collapsed: Callable[[CopiedCues], bool]) -> None:
    """Rewrite the audio of every item a collapsed copy wrote to: its
    audio before, then each piece in order, a copy's pieces only when it
    stays and its last-item cue only when it is collapsed (item 9o2l)."""
    for entry in log:
        if not any(copy is not None and collapsed(copy)
                   for copy, _alone, _audio in entry.pieces):
            continue
        audio = entry.base
        for copy, alone, piece in entry.pieces:
            if copy is None or collapsed(copy) == alone:
                audio = merge_audio(audio, piece)
        entry.record.audio = audio


class CueWalker:
    """Attaches the audio cues of one walk to its items (module doc)."""

    def __init__(self, parses: list[tuple[str, FileParse]],
                 files: AudioFiles,
                 auto_voice: AutoVoice | None = None) -> None:
        self.files = files
        # The game's auto-voice files (kinetic_extract.auto_voice;
        # docs/plan.md Phase 63 item 11), asked for each line with no
        # voice of its own, and whether a `voice` statement came since
        # the last line, which wins even when its file is missing.
        self._auto = auto_voice
        self._voice_stated = False
        self.tracks: dict[str, AudioTrack] = {}
        self._ids: dict[tuple[Any, ...], str] = {}
        self._defs: dict[str, str | None] = {}
        self._channels = dict(_BUILTIN_CHANNELS)
        self._voice_format = "{filename}"
        for _rel, parsed in parses:
            self._defs.update(parsed.audio_defs)
            self._channels.update(parsed.channels)
        for _rel, parsed in reversed(parses):
            self._voice_format = parsed.config.get(
                "voice_filename_format", self._voice_format)
        version = files.renpy_version()
        self._none_loops = version is None or version < NONE_STOPS_LOOPING
        self._group = _Group()
        self._ambience: dict[str, str] = {}   # slot -> track id
        self._audio_loops = 0
        self._voice: tuple[str, FileParse, str, str] | None = None
        self._lead: tuple[_Group, dict[str, str]] | None = None
        self._route_states: list[dict[str, str]] = []
        # Whether the open menu's lead holds cues, whether an item took
        # them yet, and the copies the later routes' first items took
        # (docs/plan.md Phase 60 item 9o3g).
        self._lead_cues = False
        self._lead_given = False
        self._lead_copies: list[CopiedCues] = []
        # When the open menu opened a route of the enclosing one before
        # any item of that route, after an earlier route took the cues
        # before the enclosing menu: those cues, which the first item of
        # each of the open menu's routes takes as a copy of the
        # enclosing menu's lead, with the enclosing menu's copies; and
        # whether an item took them yet (item 9o3h).
        self._carried: tuple[_Group, list[CopiedCues]] | None = None
        self._carried_given = False
        # The enclosing menus' lead, route states and lead copies while a
        # menu inside one of their routes is open (item 4).
        self._outer: list[tuple[Any, ...]] = []
        self._ambiguous = False
        # Channels where a one-shot may still play or wait (docs/plan.md
        # Phase 61 item 4): a `queue` there waits. Each open menu keeps
        # the channels before it and those each route left; after it, a
        # channel any route left busy may be.
        self._shots: set[str] = set()
        self._shot_stack: list[tuple[set[str], list[set[str]]]] = []
        # Music plays (a play since the last stop): a `queue music` then
        # waits in Ren'Py for the track's end.
        self._music_on = False
        # Each route's or shared span's last item (by id) -> the ambience
        # set there, which a cue past a nested decision's routes is
        # replayed on (docs/plan.md Phase 60 item 9o2i).
        self._end_state: dict[int, dict[str, str]] = {}
        # The audio written onto emitted items once one of them takes a
        # copy (item 9o2l), by id; ``log`` lists them for the CLI.
        self._logs: dict[int, AudioLog] = {}
        self.log: list[AudioLog] = []

    def movie_play(self, event: Event) -> tuple[str, str | None] | None:
        """``(channel, file)`` of a `play` or `queue` on a channel that
        plays video (the `movie` channel, or one registered with
        ``movie=True``), for a `Movie` image of that channel to show
        (docs/plan.md Phase 60 item 9n2): its first file with the
        channel's prefix and suffix, None when it names none the
        converter reads; ``(channel, None)`` for a stop. None for any
        other statement."""
        stmt = event.cue
        channel = self._channels.get(stmt.channel) if stmt else None
        if stmt is None or channel is None or not channel.movie:
            return None
        if stmt.action == "stop":
            return channel.name, None
        ref = stmt.refs[0] if stmt.refs else None
        value = (ref.value if ref is not None and ref.kind == "file" else
                 self._defs.get(ref.value) if ref is not None else None)
        if not value:
            return channel.name, None
        return channel.name, f"{channel.file_prefix}{value}" \
            f"{channel.file_suffix}"

    # --- reading -------------------------------------------------------------

    def statement(self, parsed: FileParse, event: Event) -> None:
        """Read one audio statement into the waiting cues."""
        stmt = event.cue
        assert stmt is not None
        for note in stmt.notes:
            self._report(parsed, event.source, stmt.statement, note)
        channel = self._channels.get(stmt.channel)
        if stmt.action != "voice" and channel is None:
            self._report(parsed, event.source, stmt.statement,
                         UNKNOWN_CHANNEL.format(channel=stmt.channel))
            return
        if channel is not None and channel.movie:
            self._report(parsed, event.source, stmt.statement, MOVIE)
            return
        if stmt.action == "stop":
            self._stop(parsed, event, stmt)
        elif stmt.action == "voice" or stmt.channel == "voice":
            if stmt.action == "voice":
                self._voice_stated = True
            self._read_voice(parsed, event, stmt)
        else:
            assert channel is not None
            self._play(parsed, event, stmt, channel)

    def _play(self, parsed: FileParse, event: Event, stmt: AudioStatement,
              channel: AudioChannel) -> None:
        group, name = self._group, stmt.channel
        loop = stmt.loop if stmt.loop is not None else (
            self._none_loops if channel.loop is None else channel.loop)
        track = self._track(parsed, event, stmt, channel,
                            loop=loop or name != "music")
        if track is None:
            return
        group.channels.add(name)
        group.origins.append((parsed, event.source, stmt.statement))
        if name == "music":
            if stmt.action == "queue" and self._music_on:
                self._report(parsed, event.source, stmt.statement,
                             QUEUED_MUSIC)
            self._music_on = True
            group.music, group.music_set = track, True
            group.music_own = True
            self._fade(stmt)
            return
        # A queue on a channel where a one-shot may still play waits for
        # it; on an idle channel it plays like a play.
        queued = (stmt.action == "queue" and name != "audio"
                  and name in self._shots)
        if queued and loop:
            self._ambience[name] = track
            group.after[track] = name
            group.changes.append((name, track))
            self._ambience_changed(parsed, event, stmt)
            return
        if queued:
            group.sfx.append({"track": track, "after": name})
            return
        if name != "audio":
            group.changes.append((name, None))
            if self._ambience.pop(name, None) is not None:
                self._ambience_changed(parsed, event, stmt)
        if loop:
            self._shots.discard(name)
            slot = name
            if name == "audio":
                self._audio_loops += 1
                slot = f"audio {self._audio_loops}"
            self._ambience[slot] = track
            group.changes.append((slot, track))
            self._ambience_changed(parsed, event, stmt)
            return
        if name == "audio":
            group.sfx.append({"track": track})
            return
        self._shots.add(name)
        # A play cuts the channel's one-shot and drops its queue.
        group.sfx = [e for e in group.sfx
                     if name not in (e.get("channel"), e.get("after"))]
        group.sfx.append({"track": track, "channel": name})

    def _stop(self, parsed: FileParse, event: Event,
              stmt: AudioStatement) -> None:
        group, name = self._group, stmt.channel
        group.channels.discard(name)
        self._shots.discard(name)
        if name == "music":
            self._music_on = False
            group.music, group.music_set = None, True
            group.music_own = True
            group.origins.append((parsed, event.source, stmt.statement))
            self._fade(stmt)
            return
        # A sound the same channel started or queued since the last item
        # never reached the reader.
        group.sfx = [e for e in group.sfx
                     if name not in (e.get("channel"), e.get("after"))]
        if name in ("audio", "voice"):
            return
        group.changes.append((name, None))
        if self._ambience.pop(name, None) is not None:
            group.origins.append((parsed, event.source, stmt.statement))
            self._ambience_changed(parsed, event, stmt)

    def _read_voice(self, parsed: FileParse, event: Event,
                    stmt: AudioStatement) -> None:
        track = self._track(parsed, event, stmt, self._channels["voice"],
                            loop=True, voice=stmt.action == "voice")
        if track is not None:
            self._voice = (track, parsed, event.source, stmt.statement)

    def _ambience_changed(self, parsed: FileParse, event: Event,
                          stmt: AudioStatement) -> None:
        self._group.ambience_set = self._group.ambience_own = True
        self._fade(stmt)
        if self._ambiguous:
            self._ambiguous = False
            self._report(parsed, event.source, stmt.statement, AMBIGUOUS)

    def _fade(self, stmt: AudioStatement) -> None:
        fades = [v for v in (stmt.fadein, stmt.fadeout) if v is not None]
        self._group.fades += fades
        self._group.own_fades += fades

    # --- names and files -----------------------------------------------------

    def _track(self, parsed: FileParse, event: Event, stmt: AudioStatement,
               channel: AudioChannel, loop: bool,
               voice: bool = False) -> str | None:
        """The track id a play names, made on first use; None (after a
        report) when nothing can play."""
        def report(reason: str) -> None:
            self._report(parsed, event.source, stmt.statement, reason)

        if len(stmt.refs) > 1:
            report(PLAYLIST)
        for ref in stmt.refs:
            value = self._resolve(ref, report)
            if value is None:
                return None
            if voice:
                value = self._voice_format.replace("{filename}", value)
            spec = _split_spec(value)
            if spec is None:
                report(UNPARSEABLE)
                return None
            filename, start, loop_start, to, silence = spec
            if silence:
                report(SILENCE)
                continue
            if to:
                report(TO_SPEC)
            name = channel.file_prefix + filename + channel.file_suffix
            source = self.files.find(name)
            if source is None:
                report((MISSING_VOICE if stmt.channel == "voice"
                        else MISSING).format(file=name))
                return None
            if loop_start == start:
                loop_start = None
            volume = 1.0 if stmt.volume is None else stmt.volume
            return self._track_for(source, start, loop_start, volume, loop)
        return None

    def _resolve(self, ref: AudioRef, report: Any) -> str | None:
        if ref.kind == "file":
            return ref.value
        if ref.value in self._defs:
            value = self._defs[ref.value]
            if value is None:
                report(EXPRESSION)
            return value
        value = self.files.names().get(ref.value)
        if value is None:
            report(UNDEFINED.format(name=ref.value))
        return value

    def _track_for(self, source: AudioSource, start: float,
                   loop_start: float | None, volume: float,
                   loop: bool) -> str:
        key = (source.asset, start, loop_start, volume, loop)
        if key not in self._ids:
            stem = Path(source.asset.rsplit("!", 1)[-1]).stem
            track_id = fresh_track_id(stem, self.tracks)
            self.tracks[track_id] = AudioTrack(track_id, source, start,
                                               loop_start, volume, loop)
            self._ids[key] = track_id
        return self._ids[key]

    def one_shot(self, name: str, channel: str) -> tuple[str | None,
                                                         str | None]:
        """The track of a sound a frame plays as it shows (docs/plan.md
        Phase 61 item 5): file ``name`` played once on ``channel``, as
        ``sound_function`` read it, with the channel's prefix and suffix;
        ``(track id, None)``, or ``(None, why)`` when nothing can play."""
        chan = self._channels.get(channel)
        if chan is None:
            return None, UNKNOWN_CHANNEL.format(channel=channel)
        spec = _split_spec(name)
        if spec is None:
            return None, UNPARSEABLE
        filename, start, _loop, _to, silence = spec
        if silence:
            return None, SILENCE
        file = chan.file_prefix + filename + chan.file_suffix
        source = self.files.find(file)
        if source is None:
            return None, MISSING.format(file=file)
        # `loop` applies only to music and ambience, so a one-shot's track
        # carries the flag every track played off the music channel does
        # (_play): the same file played by a cue is the same track
        # (docs/plan.md Phase 61 item 16b).
        return self._track_for(source, start, None, 1.0, True), None

    # --- items ---------------------------------------------------------------

    def attach(self, record: ItemRecord) -> None:
        """An item was emitted: it takes the waiting cues, and the voice
        when it carries a line. A route's first item takes the cues
        before its menu too; on any but the first item to take them, a
        copy (CopiedCues) whose collapse leaves the route's own cues
        (docs/plan.md Phase 60 item 9o3g). Those before an enclosing
        menu whose route opens with this menu come first, a copy of the
        enclosing menu's lead, and of this menu's too past its first
        route (item 9o3h)."""
        group = self._group
        audio = group.render(self._ambience)
        voice = {}
        if "text" in record.item:
            voice = self._line_voice(record)
            audio.update(voice)
        self._group = _Group()
        if group.inherited is not None and self._carried is not None:
            carried, enclosing = self._carried
            piece = carried.render(self._ambience)
            if piece:
                copy = CopiedCues()
                enclosing.append(copy)
                if self._carried_given:
                    self._lead_copies.append(copy)
                self._carried_given = True
                self._write(record, piece, copy)
        if group.inherited is not None and self._lead_cues:
            if self._lead_given:
                copy = CopiedCues()
                self._lead_copies.append(copy)
                self._write(record, audio, copy)
                self._write(record, {**group.render_own(self._ambience),
                                     **voice}, copy, alone=True)
                return
            self._lead_given = True
        if audio:
            self._write(record, audio)

    def _line_voice(self, record: ItemRecord) -> dict[str, str]:
        """The voice of a line item: the voice waiting, else, with no
        `voice` statement since the last line, its auto-voice file."""
        voice: dict[str, str] = {}
        if self._voice is not None:
            voice = {"voice": self._voice[0]}
            self._voice = None
            if self._auto is not None:
                self._auto.explicit(record)
        elif self._voice_stated:
            if self._auto is not None:
                self._auto.explicit(record)
        elif self._auto is not None:
            track = self._auto_track(record)
            if track is not None:
                voice = {"voice": track}
        self._voice_stated = False
        return voice

    def _auto_track(self, record: ItemRecord) -> str | None:
        """The track of a line's auto-voice file, None for none."""
        assert self._auto is not None
        source = self._auto.voice_for(record)
        if source is None:
            return None
        return self._track_for(source, 0.0, None, 1.0, True)

    def extend_line(self) -> None:
        """An `extend` line joined the item before it
        (kinetic_extract.timeline): a voice waiting for it reaches no
        item of its own. Other waiting cues stay for the next item."""
        self._voice_stated = False
        if self._voice is not None:
            self._report_voice(VOICE_EXTEND)

    def finish(self) -> None:
        """The walk ended: cues still waiting reached no item."""
        for parsed, source, statement in self._group.origins:
            self._report(parsed, source, statement, AFTER_LAST)
        if self._voice is not None:
            self._report_voice(AFTER_LAST)
        self._voice_stated = False
        self._group = _Group()

    # --- menus ---------------------------------------------------------------

    def menu_open(self, caption: ItemRecord | None = None
                  ) -> Report | None:
        """A detected menu starts: the waiting cues lead every route. A
        voice waiting reaches none (reported). ``caption``: the line the
        menu's caption would be, which the timeline keeps off the items
        for the CLI to lay out where it withdraws the decision
        (docs/plan.md Phase 60 items 9o3e, 9o3f). The voice is that
        line's, as it is a lead line's said before the menu, and the
        report is returned, for the CLI to take back when it lays the
        line out."""
        report = None
        if self._voice is not None:
            if caption is not None and "text" in caption.item:
                caption.audio = merge_audio(caption.audio,
                                            {"voice": self._voice[0]})
                if self._auto is not None:
                    self._auto.explicit(caption)
            report = self._report_voice(VOICE_MENU)
        elif (caption is not None and "text" in caption.item
              and self._auto is not None):
            if self._voice_stated:
                self._auto.explicit(caption)
            elif (track := self._auto_track(caption)) is not None:
                caption.audio = merge_audio(caption.audio,
                                            {"voice": track})
        self._voice_stated = False
        lead, carried = self._group, None
        if lead.inherited is not None and self._lead_cues:
            # It opens a route of the enclosing menu, no item before it
            # (item 9o3h): its routes' first items take the cues before
            # the enclosing menu, which the first route to take them
            # plays and a later one copies, collapsed when the enclosing
            # menu's routes are read in a row.
            if self._lead_given:
                outer, lead = lead.split_inherited()
                carried = (outer, self._lead_copies)
            self._lead_given = True
        self._outer.append((self._lead, self._route_states,
                            self._lead_cues, self._lead_given,
                            self._lead_copies, self._carried,
                            self._carried_given))
        self._lead = (lead, dict(self._ambience))
        self._shot_stack.append((set(self._shots), []))
        self._route_states = []
        self._lead_cues = bool(lead.render(self._ambience))
        self._lead_given = False
        self._lead_copies = []
        self._carried, self._carried_given = carried, False
        self._group = _Group()
        return report

    def route_start(self) -> None:
        self._voice_stated = False
        if self._lead is not None:
            self._group = self._lead[0].route_copy()
            self._ambience = dict(self._lead[1])
        if self._shot_stack:
            self._shots = set(self._shot_stack[-1][0])

    def route_end(self, last: ItemRecord | None,
                  keep_state: bool = True,
                  exits: list[ItemRecord] | None = None,
                  ) -> CopiedCues | None:
        """A route's block ended; ``last`` is its last item, if any. A
        shared span's end (``keep_state`` False) leaves the routes'
        states as they were. ``exits``: when the route ends with a nested
        decision, no item since it closed, the last item of each of its
        routes that goes on (docs/plan.md Phase 60 item 9o2i). Each
        passes the cues waiting, as Ren'Py's flow does, so each takes
        them, with the ambience its route left changed as they change
        it, in place of ``last`` alone; the copy returned names them, for
        the caller to say which decisions they pass through."""
        if self._lead is None:
            return None
        trailing = self._group.render(self._ambience)
        copy = None
        if exits and last is not None:
            copy = CopiedCues()
            for record in exits:
                self._pass_on(record, copy)
            if trailing:
                # Kept for a withdrawn decision's routes read in a row.
                self._write(last, trailing, copy, alone=True)
        elif trailing and last is not None:
            self._write(last, trailing)
        elif trailing:
            for parsed, source, statement in self._group.origins:
                self._report(parsed, source, statement, EMPTY_ROUTE)
        if self._voice is not None:
            self._report_voice(VOICE_NO_LINE)
        self._voice_stated = False
        if keep_state:
            self._route_states.append(dict(self._ambience))
            if self._shot_stack:
                self._shot_stack[-1][1].append(set(self._shots))
        if last is not None and not exits:
            self._end_state[id(last)] = dict(self._ambience)
        self._group = _Group()
        return copy

    def _pass_on(self, record: ItemRecord, copy: CopiedCues) -> None:
        """The waiting cues on ``record``, a nested route's last item:
        its ambience set (as its route left it) changed as they change
        the set, given when it differs or they changed the set."""
        before = self._end_state.get(id(record), self._ambience)
        after = dict(before)
        for slot, track in self._group.changes:
            if track is None:
                after.pop(slot, None)
            else:
                after[slot] = track
        group = replace(self._group, ambience_set=(
            self._group.ambience_set or after != before))
        audio = group.render(after)
        if audio:
            self._write(record, audio, copy)
        self._end_state[id(record)] = after

    def _write(self, record: ItemRecord, audio: dict[str, Any],
               copy: CopiedCues | None = None, alone: bool = False) -> None:
        """Merge ``audio`` onto an emitted item, logged once the item
        takes a piece of a copy (``alone``: only if the copy collapses,
        so not merged now)."""
        entry = self._logs.get(id(record))
        if entry is None and copy is not None:
            entry = self._logs[id(record)] = AudioLog(record, record.audio)
            self.log.append(entry)
        if entry is not None:
            entry.pieces.append((copy, alone, audio))
        if not alone:
            record.audio = merge_audio(record.audio, audio)

    def snapshot(self) -> dict[str, str]:
        """What plays now: where the walk first read a shared span."""
        return dict(self._ambience)

    def span_start(self, ambience: dict[str, str] | None) -> None:
        """A shared span starts (docs/plan.md Phase 60 item 9i): it plays
        on from what played where the walk first read it (``ambience``),
        with no cue waiting; a cue before it stayed on its route's last
        item."""
        if self._lead is None:
            return
        self._group = _Group()
        if ambience is not None:
            self._ambience = dict(ambience)

    def playing(self) -> tuple[dict[str, str], set[str]]:
        """What plays at the end of a route or shared span, for
        menu_close: the ambience, and the channels a one-shot may still
        play on."""
        return dict(self._ambience), set(self._shots)

    def menu_close(self, joining: Sequence[tuple[
            dict[str, str], set[str]]] = ()) -> list[CopiedCues]:
        """After the menu goes on what plays at the end of the last of the
        routes and shared spans that reach its join (``joining``: what
        each left playing; docs/plan.md Phase 69 item 8c: before, of the
        last route, reaching it or not), or of the last route where none
        is given, inside the enclosing menu's route when it is nested in
        one. Returns the copies of the cues before it (attach), for the
        caller to say which decision they lead the routes of (item
        9o3g)."""
        if self._lead is None:
            return []
        copies = self._lead_copies
        states = [state for state, _shots in joining] or \
            self._route_states or [self._lead[1]]
        self._ambiguous = any(set(s.values()) != set(states[-1].values())
                              for s in states)
        self._ambience = dict(states[-1])
        if self._shot_stack:
            before, left = self._shot_stack.pop()
            left = [shots for _state, shots in joining] or left
            self._shots = set().union(*left) if left else before
        (self._lead, self._route_states, self._lead_cues, self._lead_given,
         self._lead_copies, self._carried, self._carried_given) = (
            self._outer.pop() if self._outer
            else (None, [], False, False, [], None, False))
        self._group = _Group()
        return copies

    # --- reports -------------------------------------------------------------

    @staticmethod
    def _report(parsed: FileParse, source: str, statement: str,
                reason: str) -> Report:
        report = Report(source, statement, reason)
        parsed.reports.append(report)
        return report

    def _report_voice(self, reason: str) -> Report:
        assert self._voice is not None
        _track, parsed, source, statement = self._voice
        self._voice = None
        return self._report(parsed, source, statement, reason)


# The calls a frame's sound function may be (docs/plan.md Phase 61 item 5;
# Ren'Py 8: renpy/audio/sound.py `play(filename, channel="sound", ...,
# loop=False)`, renpy/exports `play(filename, channel=None)` on
# `config.play_channel`, "audio", and renpy/audio/music.py `play(filenames,
# channel="music", loop=None, ...)`), each with its default channel; None:
# the channel must be given.
_SOUND_CALLS = {"renpy.sound.play": "sound", "renpy.play": "audio",
                "renpy.music.play": None}
_SOUND_CHANNELS = ("sound", "audio")


def _dotted(node: ast.expr) -> str | None:
    """`a.b.c` as written, else None."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = _dotted(node.value)
        return None if head is None else f"{head}.{node.attr}"
    return None


def sound_function(text: str) -> tuple[str, str] | None:
    """``(file, channel)`` when ``text``, a function's source (the `def`
    line first, as parser.PyDef keeps it), called by ATL with no bound
    arguments, plays one literal file once on a sound channel and goes
    on (frame_sound's rules); None for anything else."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
        return None
    try:
        return _function_play(tree.body[0], (), {})
    except NoFrameSound:
        return None


@dataclass(frozen=True)
class FrameSound:
    """What an ATL `function` statement plays as its frame shows
    (frame_sound): ``file`` once on ``channel``; ``function`` is the
    store `def` whose body plays it."""

    file: str
    channel: str
    function: str


class NoFrameSound(Exception):
    """Why an ATL `function` is no frame sound (its ``args[0]``)."""


# How Ren'Py binds arguments ahead of ATL's `(trans, st, at)`:
# `renpy.partial(f, *a, **k)` and `functools.partial` call `f(*a, trans,
# st, at, **k)`; `renpy.curry(f)` takes the arguments in a first call
# (renpy/curry.py).
_PARTIALS = frozenset({"renpy.partial", "functools.partial", "partial"})
_CURRY = "renpy.curry"
# Store names nested this deep are not followed.
_MAX_NAME_DEPTH = 4
# A value the converter cannot know: ATL's `trans`, `st` and `at`, a
# default that is not a constant, an expression it does not evaluate.
_UNKNOWN = object()


@dataclass(frozen=True)
class _Bound:
    """A store function and the arguments bound ahead of ATL's, with
    ``curried`` True for `renpy.curry(f)` not yet given them."""

    name: str
    args: tuple[Any, ...] = ()
    kwargs: tuple[tuple[str, Any], ...] = ()
    curried: bool = False


def frame_sound(expression: str, defs: dict[str, str],
                assigned: dict[str, list[str]]) -> FrameSound:
    """What ATL's `function EXPRESSION` at a frame plays (docs/plan.md
    Phase 61 item 5, Phase 65 item 9), or NoFrameSound naming why it
    plays no one sound. ``defs``: each store `def`'s source by name;
    ``assigned``: each store name's assigned expressions.

    The expression is a store function's name, or binds constant
    arguments to one: `renpy.partial(f, ...)`, `functools.partial(f,
    ...)`, `renpy.curry(f)(...)`, or `g(...)` where the store sets `g =
    renpy.curry(f)`, a name set once in the store standing for any of
    these. Ren'Py calls it with the bound positional arguments, then
    `(trans, st, at)`, then the bound keywords (renpy/atl.py `Function`):
    returning None it is called once and the frame list goes on; a number
    makes Ren'Py call it again every frame, the frame list waiting on it,
    so it is no frame sound. Its body, after a docstring, may test its
    arguments with `if` (the branch the constants pick is read) and must
    run exactly one `renpy.sound.play`, `renpy.play` or
    `renpy.music.play` of a constant file on the sound or audio channel,
    `loop` false, no fade-in and its own volume, then return None."""
    try:
        node = ast.parse(expression.strip(), mode="eval").body
    except (SyntaxError, ValueError):
        raise NoFrameSound("it is not a Python expression") from None
    bound = _bound(node, defs, assigned, 0)
    if bound.curried:
        raise NoFrameSound(
            f"`renpy.curry({bound.name})` is not given its arguments, so "
            "ATL's call only binds them")
    tree = ast.parse(defs[bound.name])
    fn = tree.body[0]
    assert isinstance(fn, ast.FunctionDef)
    if fn.decorator_list:
        raise NoFrameSound(f"`{bound.name}` is decorated")
    file, channel = _function_play(fn, bound.args, dict(bound.kwargs))
    return FrameSound(file, channel, bound.name)


def _bound(node: ast.expr, defs: dict[str, str],
           assigned: dict[str, list[str]], depth: int) -> _Bound:
    """The store function ``node`` calls and its bound arguments
    (frame_sound), else NoFrameSound."""
    if depth > _MAX_NAME_DEPTH:
        raise NoFrameSound("its store names nest too deep to follow")
    name = _dotted(node)
    if name is not None:
        name = name.removeprefix("store.")
        if name in defs:
            return _Bound(name)
        values = sorted(set(assigned.get(name, [])))
        if len(values) > 1:
            raise NoFrameSound(f"`{name}` is set more than once")
        if not values:
            raise NoFrameSound("no `init python` function of that name")
        try:
            value = ast.parse(values[0].strip(), mode="eval").body
        except (SyntaxError, ValueError):
            raise NoFrameSound(f"`{name}` is set to no expression the "
                               "converter reads") from None
        return _bound(value, defs, assigned, depth + 1)
    if not isinstance(node, ast.Call):
        raise NoFrameSound(f"the converter does not follow "
                           f"`{ast.unparse(node)}`")
    head = _dotted(node.func)
    if head == "Function":
        raise NoFrameSound("Ren'Py's `Function` action takes no arguments, "
                           "so ATL cannot call it")
    if head in _PARTIALS or head == _CURRY:
        if not node.args:
            raise NoFrameSound(f"`{head}` is given no function")
        inner = _bound(node.args[0], defs, assigned, depth + 1)
        if inner.curried:
            raise NoFrameSound("the converter does not follow a partial "
                               "of a curried function")
        return _bind(inner, node.args[1:], node.keywords,
                     curried=head == _CURRY)
    target = _bound(node.func, defs, assigned, depth + 1)
    if not target.curried:
        raise NoFrameSound(
            f"it calls `{target.name}` as the image is made and runs "
            "what that returns, which the converter does not follow")
    return _bind(target, node.args, node.keywords, curried=False)


def _bind(bound: _Bound, args: list[ast.expr],
          keywords: list[ast.keyword], curried: bool) -> _Bound:
    """``bound`` with constant ``args`` and ``keywords`` added."""
    values = [_constant(a) for a in args]
    kwargs = dict(bound.kwargs)
    for keyword in keywords:
        if keyword.arg is None:
            raise NoFrameSound("it passes `**` arguments, which the "
                               "converter does not follow")
        kwargs[keyword.arg] = _constant(keyword.value)
    return _Bound(bound.name, bound.args + tuple(values),
                  tuple(kwargs.items()), curried)


def _constant(node: ast.expr) -> Any:
    """A bound argument's value, else NoFrameSound."""
    if isinstance(node, ast.Starred):
        raise NoFrameSound("it passes `*` arguments, which the converter "
                           "does not follow")
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError,
            RecursionError):
        raise NoFrameSound(f"its argument `{ast.unparse(node)}` is not a "
                           "constant") from None


def _function_play(fn: ast.FunctionDef, args: tuple[Any, ...],
                   kwargs: dict[str, Any]) -> tuple[str, str]:
    """``(file, channel)`` of the one sound ``fn`` plays called with
    ``args``, ATL's `(trans, st, at)`, then ``kwargs`` (frame_sound),
    else NoFrameSound."""
    env = _arguments(fn, (*args, _UNKNOWN, _UNKNOWN, _UNKNOWN), kwargs)
    body = list(fn.body)
    if body and isinstance(body[0], ast.Expr) \
            and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    plays: list[ast.Call] = []
    _run(body, env, plays)
    if not plays:
        raise NoFrameSound("it plays no sound")
    if len(plays) > 1:
        raise NoFrameSound("it plays more than one sound")
    return _play(plays[0], env)


def _arguments(fn: ast.FunctionDef, args: tuple[Any, ...],
               kwargs: dict[str, Any]) -> dict[str, Any]:
    """``fn``'s parameters bound as Python binds the call, a default that
    is no constant unknown; NoFrameSound when the call does not fit."""
    spec = fn.args
    params = [a.arg for a in spec.posonlyargs + spec.args]
    if len(args) > len(params) and spec.vararg is None:
        raise NoFrameSound("it takes fewer arguments than it is given")
    env: dict[str, Any] = dict(zip(params, args, strict=False))
    if spec.vararg is not None:
        env[spec.vararg.arg] = _UNKNOWN
    keyword_params = {a.arg for a in spec.args + spec.kwonlyargs}
    for key, value in kwargs.items():
        if key in env:
            raise NoFrameSound(f"its argument `{key}` is given twice")
        if key not in keyword_params and spec.kwarg is None:
            raise NoFrameSound(f"it has no parameter `{key}`")
        env[key] = value
    if spec.kwarg is not None:
        env[spec.kwarg.arg] = _UNKNOWN
    defaults = dict(zip(params[len(params) - len(spec.defaults):],
                        spec.defaults, strict=True))
    defaults.update((a.arg, d) for a, d in zip(spec.kwonlyargs,
                                               spec.kw_defaults, strict=True)
                    if d is not None)
    for param in params + [a.arg for a in spec.kwonlyargs]:
        if param in env:
            continue
        if param not in defaults:
            raise NoFrameSound(f"its parameter `{param}` is not given")
        try:
            env[param] = ast.literal_eval(defaults[param])
        except (ValueError, TypeError, SyntaxError, MemoryError,
                RecursionError):
            env[param] = _UNKNOWN
    return env


def _run(body: list[ast.stmt], env: dict[str, Any],
         plays: list[ast.Call]) -> bool:
    """Run ``body`` as far as the converter can (frame_sound): the sound
    calls go to ``plays``, an `if` takes the branch its constants pick;
    True once it returned. NoFrameSound for anything else."""
    for stmt in body:
        if isinstance(stmt, ast.Pass):
            continue
        if isinstance(stmt, ast.Return):
            value = None if stmt.value is None else _value(stmt.value, env)
            if value is _UNKNOWN:
                raise NoFrameSound("what it returns is not known, and a "
                                   "number makes Ren'Py call it again")
            if value is not None:
                raise NoFrameSound(
                    f"it returns {value!r}, so Ren'Py calls it again every "
                    "frame and the frame list waits on it")
            return True
        if isinstance(stmt, ast.If):
            test = _value(stmt.test, env)
            if test is _UNKNOWN:
                raise NoFrameSound(f"its `if {ast.unparse(stmt.test)}` "
                                   "tests what the converter cannot know")
            if _run(stmt.body if test else stmt.orelse, env, plays):
                return True
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call) \
                and _dotted(stmt.value.func) in _SOUND_CALLS:
            plays.append(stmt.value)
            continue
        line = ast.unparse(stmt).splitlines()[0]
        raise NoFrameSound(f"it runs `{line}`, which is no sound play")
    return False


def _value(node: ast.expr, env: dict[str, Any]) -> Any:
    """``node``'s value from constants and ``env``, else _UNKNOWN."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return env.get(node.id, _UNKNOWN)
    if isinstance(node, (ast.List, ast.Tuple)):
        items = [_value(e, env) for e in node.elts]
        if any(i is _UNKNOWN for i in items):
            return _UNKNOWN
        return items if isinstance(node, ast.List) else tuple(items)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        inner = _value(node.operand, env)
        return _UNKNOWN if inner is _UNKNOWN else not inner
    if isinstance(node, ast.BoolOp):
        values = [_value(v, env) for v in node.values]
        if any(v is _UNKNOWN for v in values):
            return _UNKNOWN
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.Compare) and len(node.ops) == 1:
        left = _value(node.left, env)
        right = _value(node.comparators[0], env)
        if left is _UNKNOWN or right is _UNKNOWN:
            return _UNKNOWN
        compare = _COMPARE.get(type(node.ops[0]))
        if compare is None:
            return _UNKNOWN
        try:
            return compare(left, right)
        except TypeError:
            return _UNKNOWN
    return _UNKNOWN


_COMPARE: dict[type, Callable[[Any, Any], bool]] = {
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
    ast.Is: lambda a, b: a is b, ast.IsNot: lambda a, b: a is not b,
    ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
}
# A sound call's keywords that change nothing at these values (Ren'Py 8
# renpy/audio/music.py `play`): no fade-in, its own volume, no loop
# (None: the sound channel's own, which does not loop).
_NEUTRAL: dict[str, Callable[[Any], bool]] = {
    "fadein": lambda v: v == 0,
    "relative_volume": lambda v: v == 1,
    "loop": lambda v: v is False or v is None,
}
# One that only ends the sound before (any known value), and the names
# of the file argument.
_IGNORED = frozenset({"fadeout"})
_FILE_KEYWORDS = frozenset({"filenames", "filename"})


def _play(call: ast.Call, env: dict[str, Any]) -> tuple[str, str]:
    """``(file, channel)`` of one sound call (`play(file, channel, ...)`
    for all three), else NoFrameSound."""
    name = _dotted(call.func)
    assert name is not None
    if len(call.args) > 2:
        raise NoFrameSound(f"its `{name}` has arguments the converter "
                           "does not read")
    channel: Any = _SOUND_CALLS[name]
    file: Any = _value(call.args[0], env) if call.args else _UNKNOWN
    if len(call.args) == 2:
        channel = _value(call.args[1], env)
    for keyword in call.keywords:
        key = keyword.arg
        value = _UNKNOWN if key is None else _value(keyword.value, env)
        if key in _FILE_KEYWORDS and not call.args:
            file = value
        elif key == "channel" and len(call.args) < 2:
            channel = value
        elif key in _IGNORED and value is not _UNKNOWN:
            continue
        elif key in _NEUTRAL and value is not _UNKNOWN:
            if not _NEUTRAL[key](value):
                raise NoFrameSound(f"it plays with `{key}={value!r}`, "
                                   "which a frame sound does not")
        else:
            raise NoFrameSound(f"its `{ast.unparse(keyword)}` is not "
                               "converted")
    if file is _UNKNOWN or not isinstance(file, str) or not file:
        raise NoFrameSound("the file it plays is not one constant name")
    if name == "renpy.play" and channel is None:
        channel = "audio"
    if channel not in _SOUND_CHANNELS:
        raise NoFrameSound(
            f"it plays on the {channel!r} channel, not the sound or audio "
            "channel" if isinstance(channel, str) else
            "it plays on the music channel or one the converter cannot "
            "tell, not the sound or audio channel")
    return file, channel


def frame_sound_ids(item: dict[str, Any]) -> list[str]:
    """Every track id an animation item's `frameSounds` names."""
    sounds = item.get("frameSounds")
    return [t for entry in (sounds if isinstance(sounds, list) else [])
            if isinstance(entry, list) for t in entry]


def _split_spec(value: str) -> tuple[str, float, float | None, bool,
                                     bool] | None:
    """Ren'Py's partial-playback prefix: (file, from, loop, has `to`,
    is silence), or None when the prefix does not parse."""
    m = _SPEC_RE.match(value)
    if not m:
        return value, 0.0, None, False, False
    words = m.group(1).split()
    start, loop_start, to, silence = 0.0, None, False, False
    while words:
        word = words.pop(0)
        if word == "sync" and words:
            words.pop(0)  # a start taken from a playing channel: ignored
            continue
        if word not in ("from", "to", "loop", "silence") or not words:
            return None
        try:
            number = float(words.pop(0))
        except ValueError:
            return None
        if word == "from":
            start = number
        elif word == "loop":
            loop_start = number
        elif word == "to":
            to = True
        else:
            silence = True
    return m.group(2), start, loop_start, to, silence
