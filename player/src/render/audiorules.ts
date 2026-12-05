// The sound's rules (docs/plan.md Phase 47, items 5, 18 and 19), apart from
// the engine that plays it (render/audio.ts): the volume product and the
// gain nodes it is split into, fades on a gain, the one-shot pool, how a
// track plays and loops and where a play stands, how a video follows its
// sound, and the director, which turns the machine's arrivals into what
// should sound and when. DOM-free: time enters through the global timers, which tests fake,
// and the context times callers pass.
//
// By arrival kind (`Machine.arrival`):
// - `read`: the item's one-shots fire after their `delayMs`, then the
//   target applies at once with the item's `fadeMs` and its voice starts; a
//   one-shot still waiting for its delay when the cursor leaves the item is
//   dropped, but a queued one (`after`, docs/plan.md Phase 61 item 4) is
//   not. A loop the item's `ambienceAfter` names waits for its channel's
//   one-shots (`loopWaits`).
// - `walk` and `jump`: once the cursor has rested `REST_MS`, the target
//   applies with a `REST_FADE_MS` fade and the voice starts; no one-shots
//   fire, those playing fade out and the queued ones are dropped; no loop
//   waits.
// - `skip`: nothing changes while skip runs (a pick play-all makes inside a
//   burst included); when it stops, the item it stopped on applies as
//   after a rest.
// Leaving an item stops its voice, whatever the arrival.

import type { Machine } from "../machine/machine";
import type {
  AnimationItem,
  AudioTrack,
  Item,
  MachineSettings,
  SfxCue,
  TargetSound,
} from "../machine/types";

/** How long the cursor rests after a walk or jump before its sound applies. */
export const REST_MS = 250;
/** The fade a rested arrival, or the item a skip stopped on, applies with. */
export const REST_FADE_MS = 250;
/** An item's music and ambience fade when it sets no `fadeMs`. */
export const DEFAULT_FADE_MS = 1000;
/** One-shots that can sound at once; a seventh steals the oldest. */
export const SFX_POOL_SIZE = 6;
/**
 * How far a video may stray from its sound before it is sought back onto
 * it (docs/plan.md Phase 47, items 6 and 19). The converting agent measured
 * a steady 16-43 ms behind, and 200-340 ms off right after a seek in
 * Chrome.
 */
export const VIDEO_SYNC_S = 0.08;
/**
 * How long a seek of a playing video takes to land and run on, until learnt
 * (`learnSeekLead`): the video is sought this long before it must show the
 * place, ahead of each wrap of its sound and onto the sound when it strays.
 * 33-41 ms for a wrap's restart in headless Chrome and the WebKit driver
 * alike (macOS 27.2, 2026-11-10, item 6); item 16's trial learnt 20-53 ms
 * seeking a video ahead of a buffer loop's wrap, the same in both engines
 * (2026-11-11). Under a load average of 15 a restart landed 85 ms late
 * (2026-11-13).
 */
export const VIDEO_SEEK_S = 0.04;
/** The most a seek's lead may grow to. */
export const VIDEO_SEEK_MAX_S = 0.25;
/**
 * How many frames of a restart's run teach its seek's lead, after the
 * seek's own first frame (WebKit shows it at once and runs on later).
 */
export const SEEK_LEARN_FRAMES = 4;
/**
 * The most one restart shortens a seek's lead: a run the engine held back
 * once (a load spike) moves it only so far.
 */
export const SEEK_LEARN_STEP_S = 0.03;
/**
 * The most one restart lengthens a seek's lead. Under load the browser's
 * seeks land in 20-30 ms or 90-140 ms, by turns (Chrome at load average 20,
 * 2026-11-13): a lead grown to the slow ones lands each fast seek up to
 * 90 ms early, where a slow seek's late landing is put right at once
 * (`followVideo`). Grown slowly, it follows a browser that is slow every
 * time in a few wraps.
 */
export const SEEK_LEARN_UP_S = 0.01;
/**
 * How many of the latest frames shown the drift is judged on, as their
 * median: one frame shown late is a moment the engine was late (twice in
 * five WebKit runs a frame showed 156 ms off and the next in step, macOS
 * 27.2, 2026-11-13), and chasing it makes the picture jump; frames of a
 * 25 fps video on a 60 Hz screen jitter by a vsync about the drift, so a
 * drift past the bound shows one frame in three under it, and still
 * counts. Three at 25 fps are 120 ms.
 */
export const VIDEO_STRAY_FRAMES = 3;
/**
 * How long the video may go without showing a frame before the next one is
 * judged afresh (`shownAfter`): a stall, not a frame shown late. A 25 fps
 * video shows one every 40 ms, a frame dropped makes 80; Chrome at load
 * average 13 showed none for 820 ms (2026-11-13).
 */
export const VIDEO_FRAME_GAP_MS = 150;
/**
 * How far a frame shown may stray from its video's drift: a 25 fps video
 * on a 60 Hz screen shows each frame on the vsync after its time, up to
 * 17 ms late, so frames of one steady drift scatter over 10-15 ms (69, 76
 * and 82 ms in a row, Chrome at load 26, 2026-11-13). Judged on frames, the
 * video is sought once its drift passes `VIDEO_SYNC_S` less this, so every
 * frame stays within `VIDEO_SYNC_S`.
 */
export const VIDEO_FRAME_JITTER_S = 0.01;
/**
 * How far ahead of its moment the restart before a wrap is set on a timer
 * (`followVideo`): set on the last frame before it, a frame that came late
 * on a busy page made it late (a restart 94 ms behind its sound, Chrome at
 * load 13-18, 2026-11-13); set this far ahead only the timer's own
 * lateness is left, which render/audio.ts records for the test hook.
 */
export const VIDEO_RESTART_ARM_MS = 300;
/**
 * How long after a seek of the video lands its distance from the sound is
 * left unjudged, in an engine that reports no frames (judged on the frames
 * it shows, a frame shown since the seek landed suffices): WebKit shows a
 * seek's frame at once and runs on from it tens of ms later (item 16's
 * trial).
 */
export const VIDEO_SETTLE_MS = 250;
/**
 * How long a video takes to run once asked to play from paused (a start):
 * 0 ms in headless Chrome and 6-12 ms in the WebKit driver after a menu,
 * sought to where it stands (macOS 27.2, 2026-11-11). Its sound, started
 * at the same moment, is heard after the output's latency; the video waits
 * the difference (render/audio.ts `videoStartDelay`).
 */
export const VIDEO_START_S = 0.01;
/**
 * The duck's fade: music and ambience going down as a video's sound
 * starts, and back up.
 */
export const DUCK_FADE_MS = 250;

/**
 * How long the Volumes sheet's sample of an Effects or Voice change plays
 * at most (docs/plan.md Phase 47 item 7).
 */
export const SAMPLE_MS = 2000;

/**
 * What a sound plays (the test hook's `slot`): `sample` is the Volumes
 * sheet's sample of a one-shot or a voice line, `video` a video's own
 * sound.
 */
export type AudioSlot =
  | "music"
  | "ambience"
  | "sfx"
  | "voice"
  | "video"
  | "sample";

/**
 * The reader's volume for a slot's group: Music for music and ambience,
 * Effects for one-shots and video sound, Voice for voice. A sample takes
 * the group of what it samples.
 */
export function groupVolume(
  slot: Exclude<AudioSlot, "sample">,
  settings: MachineSettings,
): number {
  switch (slot) {
    case "music":
    case "ambience":
      return settings.musicVolume;
    case "sfx":
    case "video":
      return settings.effectsVolume;
    case "voice":
      return settings.voiceVolume;
  }
}

/** What, beside the slot, decides whether an element may sound now. */
export interface SoundGate {
  readonly soundOn: boolean;
  /** The page is hidden. */
  readonly hidden: boolean;
  /** The Esc screen (or the reset box over it) is up. */
  readonly esc: boolean;
  /** The branch map is up. */
  readonly map: boolean;
  /** The Esc screen's Volumes pop-out (item 7) is open. */
  readonly volumesOpen: boolean;
}

/**
 * Whether an element of `slot` may sound (docs/plan.md Phase 47, items 5
 * and 7): nothing with sound off or the page hidden; under the Esc screen
 * nothing, except music, ambience and a volume's sample while its Volumes
 * pop-out is open; under the branch map everything but the voice; over the
 * story and a choice screen everything. An element held here pauses where
 * it is and plays on once it may again.
 */
export function maySound(slot: AudioSlot, gate: SoundGate): boolean {
  if (!gate.soundOn || gate.hidden) return false;
  if (gate.esc) {
    return (
      gate.volumesOpen &&
      (slot === "music" || slot === "ambience" || slot === "sample")
    );
  }
  return !(gate.map && slot === "voice");
}

/**
 * Whether a key or click unlocks sound (docs/plan.md Phase 47, item 5):
 * any click or touch (`key` null), and any key but Esc and a Cmd, Ctrl or
 * Alt shortcut, which by the HTML rules are no user activation.
 */
export function gestureCounts(
  key: {
    readonly key: string;
    readonly metaKey: boolean;
    readonly ctrlKey: boolean;
    readonly altKey: boolean;
  } | null,
): boolean {
  return (
    key === null ||
    !(key.key === "Escape" || key.metaKey || key.ctrlKey || key.altKey)
  );
}

/**
 * The sound's unlock (item 5: "in a browser, nothing plays after a reload
 * before a gesture"; the apps play at launch). `inApp`: a game app's host
 * bridge was on the page at mount; `gestured`: a key or click that counts
 * (`gestureCounts`) came; `contextRuns`: the AudioContext runs; `refused`:
 * something wanted to sound and could not; `graceOver`: the app's context
 * has had its time to start on its own.
 * - `mayPlay` (the hook's `data-unlocked`, an audible voice): a gesture
 *   came, or the page is in an app.
 * - `mayStart` (a source may start now): a gesture came (the context runs a
 *   moment after it resumes it), or in an app the context runs. In a
 *   browser a context running before the gesture plays nothing: the WebKit
 *   test driver with the key rule ran one on its own (2026-11-13).
 * - `hint` ("Press any key for sound"): sound on, and in a browser until
 *   the gesture; in an app only while its context, refused, does not run.
 */
export function soundUnlock(now: {
  inApp: boolean;
  gestured: boolean;
  contextRuns: boolean;
  soundOn: boolean;
  refused: boolean;
  graceOver: boolean;
}): { mayPlay: boolean; mayStart: boolean; hint: boolean } {
  const { inApp, gestured, contextRuns } = now;
  return {
    mayPlay: gestured || inApp,
    mayStart: gestured || (inApp && contextRuns),
    hint:
      now.soundOn &&
      (inApp ? now.refused && !contextRuns && now.graceOver : !gestured),
  };
}

/**
 * What the Volumes sheet samples for a change of `group` (item 7): for
 * Effects the last one-shot fired (`lastSfx`), else the game's first
 * one-shot track in story order; for Voice the item at `cursor`'s voice
 * line, else the game's first. Only tracks the manifest has; null when
 * there is none.
 */
export function sampleTrack(
  group: "effects" | "voice",
  game: {
    items: readonly Item[];
    tracks: Readonly<Record<string, AudioTrack>>;
    cursor: number;
    lastSfx: string | null;
    /**
     * The voice line of the item at `cursor` in the language shown
     * (render/linevoice.ts); absent: its own `audio.voice`.
     */
    voice?: string | null;
  },
): string | null {
  const known = (id: string | null | undefined): id is string =>
    id != null && game.tracks[id] !== undefined;
  if (group === "effects") {
    if (known(game.lastSfx)) return game.lastSfx;
    for (const item of game.items) {
      const cue = item.audio?.sfx?.find((c) => known(c.track));
      if (cue !== undefined) return cue.track;
    }
    return null;
  }
  const own =
    game.voice !== undefined
      ? game.voice
      : game.items[game.cursor]?.audio?.voice;
  if (known(own)) return own;
  for (const item of game.items) {
    if (known(item.audio?.voice)) return item.audio?.voice ?? null;
  }
  return null;
}

const unit = (value: number): number => Math.min(1, Math.max(0, value));

/** What a sound's volume is made of (`elementVolume`, `gainStages`). */
export interface VolumeParts {
  /** The track's own `volume` (default 1). */
  readonly track: number | undefined;
  /** The reader's volume for its group (`groupVolume`). */
  readonly group: number;
  /** The duck on music and ambience (`duckFor`); 1 for the rest. */
  readonly duck: number;
  /** Its fade, 0 to 1 (`fadeLevel`). */
  readonly fade: number;
}

/**
 * A sound's volume: the track's `volume` (default 1) x its group's x the
 * duck x the fade, each held to [0, 1] so a stored setting outside it (an
 * imported file can hold any number) never makes `element.volume` throw.
 * The test hook reports it for every sound.
 */
export function elementVolume(parts: VolumeParts): number {
  const stages = gainStages(parts);
  return stages.sound * stages.group * stages.duck;
}

/**
 * `elementVolume` split over the gain nodes a sound passes through: its own
 * (the track's volume x its fade, so a fade is one ramp on it), its group's
 * (the reader's volume) and, for music and ambience, the duck's.
 */
export function gainStages(parts: VolumeParts): {
  sound: number;
  group: number;
  duck: number;
} {
  return {
    sound: unit(parts.track ?? 1) * unit(parts.fade),
    group: unit(parts.group),
    duck: unit(parts.duck),
  };
}

/**
 * A gain moving in a straight line from `from` to `to` over `seconds`,
 * begun at context time `at`; `at` is NaN while it is held where it is
 * (`holdFade`), `seconds` then being what is left of it.
 */
export interface Fade {
  readonly from: number;
  readonly to: number;
  readonly at: number;
  readonly seconds: number;
}

/** A gain that stays at `level`. */
export function still(level: number): Fade {
  return { from: level, to: level, at: Number.NaN, seconds: 0 };
}

/** `fade`'s level at context time `now`. */
export function fadeLevel(fade: Fade, now: number): number {
  if (Number.isNaN(fade.at)) return fade.from;
  const progress = fade.seconds <= 0 ? 1 : unit((now - fade.at) / fade.seconds);
  return fade.from + (fade.to - fade.from) * progress;
}

/**
 * `fade` held at context time `now`, where it is, keeping what is left of
 * it for `runFade`: a fade waits while its sound is held (a menu, a hidden
 * page) or has not started (still decoding, or sound still locked).
 */
export function holdFade(fade: Fade, now: number): Fade {
  if (Number.isNaN(fade.at)) return fade;
  return {
    from: fadeLevel(fade, now),
    to: fade.to,
    at: Number.NaN,
    seconds: Math.max(0, fade.at + fade.seconds - now),
  };
}

/** A held `fade` running on from context time `now`. */
export function runFade(fade: Fade, now: number): Fade {
  return Number.isNaN(fade.at) ? { ...fade, at: now } : fade;
}

/**
 * The duck on music and ambience (item 6): the video sound's `duck` while
 * its video plays and the sound can be heard (Effects above 0), else 1.
 */
export function duckFor(
  videoSound: TargetSound["videoSound"],
  plays: boolean,
  effectsVolume: number,
): number {
  return videoSound !== null && plays && effectsVolume > 0
    ? unit(videoSound.duck)
    : 1;
}

/** Where a play of a track starts, loops and ends, in seconds. */
export interface PlayPlan {
  /**
   * Restarts at `loopStartSeconds` when it reaches `endSeconds` (an
   * AudioBufferSourceNode's own loop, sample-exact).
   */
  loops: boolean;
  startSeconds: number;
  loopStartSeconds: number;
  /**
   * The track's `durationSeconds`, or its decoded buffer's length when that
   * is shorter: an element's own duration is never read.
   */
  endSeconds: number;
}

/**
 * How `track` plays: `looping` for music and ambience, which loop unless
 * the track says `loop: false`; one-shots and voice play once. With its
 * decoded `buffer`, the end is the buffer's when that comes first, and the
 * three times sit on whole samples of it: `durationSeconds` is a sample
 * count written to 6 decimals, and a loop whose ends fall between samples
 * would move by a fraction of one at every wrap. A loop too short for its
 * restart point loops the whole of it.
 */
export function playPlan(
  track: AudioTrack,
  looping: boolean,
  buffer?: { duration: number; sampleRate: number },
): PlayPlan {
  const snap =
    buffer === undefined
      ? (t: number) => t
      : (t: number) => Math.round(t * buffer.sampleRate) / buffer.sampleRate;
  const loops = looping && track.loop !== false;
  const endSeconds = snap(
    Math.min(
      track.durationSeconds,
      buffer?.duration ?? Number.POSITIVE_INFINITY,
    ),
  );
  let startSeconds = snap(track.startSeconds ?? 0);
  let loopStartSeconds = snap(
    track.loopStartSeconds ?? track.startSeconds ?? 0,
  );
  if (loops && loopStartSeconds >= endSeconds) loopStartSeconds = 0;
  if (loops && startSeconds >= endSeconds) startSeconds = loopStartSeconds;
  return { loops, startSeconds, loopStartSeconds, endSeconds };
}

/**
 * Where a play of `plan` stands `elapsed` seconds after it played from
 * track time `from`: a loop wraps from its end to its restart point; a
 * play that does not loop stops at its end. A sound paused there resumes
 * from this place, so a pause splits its timeline without moving it.
 */
export function playPosition(
  plan: PlayPlan,
  from: number,
  elapsed: number,
): number {
  const at = from + Math.max(0, elapsed);
  if (at < plan.endSeconds) return at;
  if (!plan.loops) return plan.endSeconds;
  const span = plan.endSeconds - plan.loopStartSeconds;
  if (span <= 0) return plan.loopStartSeconds;
  return plan.loopStartSeconds + ((at - plan.endSeconds) % span);
}

/**
 * How a video's sound plays the pass under way (docs/plan.md Phase 47, item
 * 19): the track's time is the video's media time, and a pass that wraps
 * loops the sound from its restart point to its end, on whole samples of
 * the decoded `buffer` as `playPlan` puts them, so the sound is the clock
 * the video follows. A pass that holds at its end (the last of a counted
 * video, or one that plays once) plays once up to it. The end is the
 * pass's, or the track's when that is shorter (the validator allows 0.05 s).
 */
export function videoSoundPlan(
  track: AudioTrack,
  pass: { end: number; restart: number | null },
  buffer?: { duration: number; sampleRate: number },
): PlayPlan {
  const from = pass.restart ?? 0;
  return playPlan(
    {
      file: track.file,
      durationSeconds: Math.min(track.durationSeconds, pass.end),
      startSeconds: from,
      loopStartSeconds: from,
      loop: pass.restart !== null,
    },
    true,
    buffer,
  );
}

/**
 * How far a video's time `video` is from its sound's `sound` (seconds,
 * positive when the video is ahead), the short way round a loop of `plan`:
 * a video that went back to its restart point just before or after its
 * sound is that far off, not a pass.
 */
export function videoDrift(plan: PlayPlan, video: number, sound: number) {
  const off = video - sound;
  const span = plan.endSeconds - plan.loopStartSeconds;
  if (!plan.loops || span <= 0) return off;
  if (off > span / 2) return off - span;
  if (off < -span / 2) return off + span;
  return off;
}

/**
 * Where a video's sound starts playing (item 19): where it stopped
 * (`stoppedAt`, its `playPosition` then), however far its video stands,
 * as the sound is the master: a pause of both resumes in place with
 * neither a gap nor a repeat, and the video is sent to it
 * (`videoResumeTarget`). With nothing to resume (null: a seek or a jump
 * into the video, a sound that never played, the unlock while the video
 * plays alone) where the video is as the sound is heard (`videoAt`). A
 * time past a loop's end is inside the loop.
 */
export function videoSoundStart(
  plan: PlayPlan,
  stoppedAt: number | null,
  videoAt: number,
): number {
  return stoppedAt ?? playPosition(plan, videoAt, 0);
}

/**
 * Where a video is sought as its sound resumes in place (`videoSoundStart`):
 * where the sound is heard as the seek lands (`heard`), when the video
 * would then stand (`videoAt`) more than `VIDEO_SYNC_S` less
 * `VIDEO_FRAME_JITTER_S` from it, the bound frames are judged on
 * (`followVideo`); null when it is near enough. Under load a menu paused
 * the video 82-113 ms behind its sound (2026-11-13).
 */
export function videoResumeTarget(
  plan: PlayPlan,
  heard: number,
  videoAt: number,
): number | null {
  const bound = VIDEO_SYNC_S - VIDEO_FRAME_JITTER_S;
  return Math.abs(videoDrift(plan, videoAt, heard)) > bound ? heard : null;
}

/**
 * Whether a seek of the video to `to` moves its sound there (item 19,
 * "Seeks"): one more than `VIDEO_SYNC_S` from where the sound will be heard
 * as it lands (`soundAt`, the short way round a loop; null for a sound that
 * never played) is a seek or a jump into the video, and the sound follows
 * it; a wrap's or a resume's lands with the sound and leaves it. The
 * player's own seek (`own`, the place it sent the video: a restart, a seek
 * onto the sound, a resume it judged as it started the sound) never moves
 * it: its event can be handled a main-thread stall late, when the sound has
 * played on and the seek only looks far from it, and moving the sound then
 * would play its last moments, a click among them, twice.
 */
export function seekMovesSound(
  plan: PlayPlan,
  to: number,
  soundAt: number | null,
  own: number | null,
): boolean {
  if (own !== null && Math.abs(to - own) < 0.002) return false;
  if (soundAt === null) return true;
  return Math.abs(videoDrift(plan, to, soundAt)) > VIDEO_SYNC_S;
}

/** What `stageRunsAfter` reads of the stage's video element. */
export interface StageVideoState {
  readonly paused: boolean;
  readonly ended: boolean;
  readonly seeking: boolean;
  readonly readyState: number;
}

/** HTMLMediaElement.HAVE_FUTURE_DATA: enough to play on. */
const HAVE_FUTURE_DATA = 3;

/**
 * Whether the stage's video really plays after its `event` (render/
 * audio.ts: its sound plays only then), from whether it did (`runs`) and
 * the element's state then. `playing` starts it; a `pause` stops it, but
 * the pause at the end of a pass that `wraps`; a `waiting` stops it, but a
 * seek's. Any other event starts it if the element plays on with data to
 * play: WebKit can leave `playing` out, after `play`, `waiting`, a seek and
 * its `seeked` (1 run in 20, four at a time, 2026-11-13), and the sound
 * then never joined.
 */
export function stageRunsAfter(
  runs: boolean,
  event: string,
  el: StageVideoState,
  wraps: boolean,
): boolean {
  switch (event) {
    case "playing":
      return true;
    case "pause":
      return el.ended && wraps ? runs : false;
    case "waiting":
      return el.seeking ? runs : false;
    default:
      return (
        runs ||
        (!el.paused &&
          !el.ended &&
          !el.seeking &&
          el.readyState >= HAVE_FUTURE_DATA)
      );
  }
}

/** What one look at a video and its sound asks for (`followVideo`). */
export type VideoStep =
  | { readonly step: "none" }
  /** End the pass under way and play on from its restart point, in `inMs`. */
  | { readonly step: "restart"; readonly inMs: number }
  /** Seek the video to track time `to` now. */
  | { readonly step: "seek"; readonly to: number };

const NO_STEP: VideoStep = { step: "none" };

/**
 * One look at a video against its sound (docs/plan.md Phase 47, item 19),
 * on each animation frame while both play: the sound is the master, its
 * buffer looping the video's range on the audio clock, and the video
 * follows it. `heard` is where the reader hears the sound now (track time,
 * on the output's clock), `video` the video's time, whether it runs and
 * whether a seek of it is still landing; `shown`, when the engine reports
 * its frames, the drift (`videoDrift`) of each frame shown since a seek of
 * it last landed, against where the sound was heard as it showed, oldest
 * first. `lead` is how long a seek takes to land (`learnSeekLead`,
 * `VIDEO_SEEK_S` by default).
 * - A pass that wraps: within `VIDEO_RESTART_ARM_MS` of the moment a seek
 *   must start to land as the sound wraps (`lead` before it), a restart
 *   timed to that moment, unless the video is already back in the first
 *   half of its pass.
 * - Otherwise, a video more than `VIDEO_SYNC_S` from its sound, the short
 *   way round a loop, is sought to where the sound will be heard as the
 *   seek lands; judged on the frames shown when there are, else on its
 *   clock; none while a seek of it lands. On frames the bound is
 *   `VIDEO_FRAME_JITTER_S` tighter, so every frame stays within
 *   `VIDEO_SYNC_S`: in steady play the median of the last
 *   `VIDEO_STRAY_FRAMES` is judged, so one frame shown late does not count;
 *   in the first frames after a seek landed or a stall (`shownAfter`), the
 *   video is sought as soon as every frame shown since is past it, as that
 *   is where the seek or the stall left the video.
 */
export function followVideo(now: {
  plan: PlayPlan;
  heard: number;
  video: { time: number; runs: boolean; settling: boolean };
  shown?: { offs: readonly number[] } | null;
  lead?: number;
  frameMs: number;
}): VideoStep {
  const { plan, heard, video } = now;
  const lead = now.lead ?? VIDEO_SEEK_S;
  if (!video.runs) return NO_STEP;
  const span = plan.endSeconds - plan.loopStartSeconds;
  if (plan.loops && span > 0) {
    const inMs = (plan.endSeconds - heard - lead) * 1000;
    const late = video.time > plan.endSeconds - span / 2;
    if (inMs < Math.max(now.frameMs, VIDEO_RESTART_ARM_MS) && late) {
      return { step: "restart", inMs: Math.max(0, inMs) };
    }
  }
  if (video.settling) return NO_STEP;
  const { shown } = now;
  let off = videoDrift(plan, video.time, heard);
  let bound = VIDEO_SYNC_S;
  if (shown != null) {
    bound = VIDEO_SYNC_S - VIDEO_FRAME_JITTER_S;
    if (shown.offs.length === 0) return NO_STEP;
    if (shown.offs.length < VIDEO_STRAY_FRAMES) {
      const astray = shown.offs.every((o) => Math.abs(o) > bound);
      return astray
        ? { step: "seek", to: playPosition(plan, heard, lead) }
        : NO_STEP;
    }
    const last = [...shown.offs.slice(-VIDEO_STRAY_FRAMES)].sort(
      (a, b) => a - b,
    );
    off = last[Math.floor(last.length / 2)];
  }
  if (Math.abs(off) <= bound) return NO_STEP;
  return { step: "seek", to: playPosition(plan, heard, lead) };
}

/**
 * The frames `followVideo` judges after one more shows at page time `at`
 * with drift `off`: the latest `VIDEO_STRAY_FRAMES`, started afresh when
 * the video showed none for more than `VIDEO_FRAME_GAP_MS` (a stall). The
 * caller starts them afresh too when a seek of the video lands.
 */
export function shownAfter(
  prev: { offs: readonly number[]; at: number } | null,
  off: number,
  at: number,
): { offs: number[]; at: number } {
  const keep =
    prev !== null && at - prev.at <= VIDEO_FRAME_GAP_MS ? prev.offs : [];
  return { offs: [...keep, off].slice(-VIDEO_STRAY_FRAMES), at };
}

/**
 * A seek's lead after a restart (`followVideo`), from `offs`, the drift
 * (video less sound, seconds, `videoDrift`) of the `SEEK_LEARN_FRAMES`
 * frames its run showed after the seek's own: the lead moves by 0.8 of how
 * far they lagged or led (their median, so one frame held back does not
 * count), as in item 16's trial, growing by at most `SEEK_LEARN_UP_S` and
 * shrinking by at most `SEEK_LEARN_STEP_S`, within 0 and
 * `VIDEO_SEEK_MAX_S`. Fewer frames teach nothing.
 */
export function learnSeekLead(lead: number, offs: readonly number[]) {
  if (offs.length < SEEK_LEARN_FRAMES) return lead;
  const sorted = [...offs].sort((a, b) => a - b);
  const mid = sorted.length / 2;
  const median = Number.isInteger(mid)
    ? (sorted[mid - 1] + sorted[mid]) / 2
    : sorted[Math.floor(mid)];
  const step = Math.min(
    SEEK_LEARN_UP_S,
    Math.max(-SEEK_LEARN_STEP_S, -0.8 * median),
  );
  return Math.min(VIDEO_SEEK_MAX_S, Math.max(0, lead + step));
}

/**
 * When (context time) a playing video sound hands over to its pass's new
 * `next` plan, standing at `position` under `old` at context time `at`: a
 * loop that becomes a play once with its wrap less than half a pass away
 * (the video's last pass, reported as the video was sought ahead of the
 * wrap) loops that once more and hands over at the wrap, so the last pass
 * plays whole; any other change at `soonest`.
 */
export function planSwitchAt(
  old: PlayPlan,
  next: PlayPlan,
  position: number,
  at: number,
  soonest: number,
): number {
  if (old.loops && !next.loops) {
    const toWrap = old.endSeconds - position;
    if (toWrap < (old.endSeconds - old.loopStartSeconds) / 2) {
      return Math.max(soonest, at + toWrap);
    }
  }
  return soonest;
}

/** Which pool element a one-shot takes, and the ones it stops first. */
export interface SfxTake {
  slot: number;
  /** Elements whose one-shot stops: its channel's, or the oldest stolen. */
  stop: number[];
}

export interface SfxPool {
  /** A one-shot on `channel` (or none) starts now. */
  take(channel: string | undefined): SfxTake;
  /** The one-shot on element `slot` ended or was stopped. */
  release(slot: number): void;
}

/**
 * The one-shot pool's bookkeeping over `size` elements. A one-shot on a
 * channel stops the one playing on that channel, as Ren'Py's `play sound`
 * does; one-shots without a channel overlap. Each takes the first free
 * element, and with none free it steals the one that started longest ago.
 */
export function createSfxPool(size: number): SfxPool {
  /** Per element: when its one-shot started (a counter), or -1 when free. */
  const started = new Array<number>(size).fill(-1);
  const channels = new Array<string | undefined>(size).fill(undefined);
  let clock = 0;
  return {
    take(channel) {
      const stop: number[] = [];
      if (channel !== undefined) {
        for (let slot = 0; slot < size; slot += 1) {
          if (started[slot] >= 0 && channels[slot] === channel) {
            stop.push(slot);
            started[slot] = -1;
          }
        }
      }
      let slot = started.indexOf(-1);
      if (slot < 0) {
        slot = 0;
        for (let other = 1; other < size; other += 1) {
          if (started[other] < started[slot]) slot = other;
        }
        stop.push(slot);
      }
      started[slot] = clock;
      clock += 1;
      channels[slot] = channel;
      return { slot, stop };
    },
    release(slot) {
      started[slot] = -1;
      channels[slot] = undefined;
    },
  };
}

/** A one-shot to start now (`OneShots`): its cue, its pool slot, the slots it stops first. */
export interface ShotStart extends SfxTake {
  cue: SfxCue;
}

/**
 * The one-shots' channels and queues (docs/content-format.md, "Item
 * audio"), over a pool of `size` elements (`createSfxPool`).
 */
export interface OneShots {
  /**
   * `cue` fires: the one-shots that start now, in order (none when it waits
   * in its channel's queue). A queued one (`after`) waits while a one-shot
   * plays or is queued on its channel, and starts at once on an idle one;
   * one with a `channel` drops that channel's queue and stops the one-shot
   * playing there, as Ren'Py's `play` does; one with neither overlaps.
   */
  fire(cue: SfxCue): ShotStart[];
  /**
   * The one-shot on `slot` played to its end (or could not load): the next
   * one queued on its channel starts.
   */
  ended(slot: number): ShotStart[];
  /** The one-shot on `slot` was stopped (a fade-out, sound off): its slot frees, no queue moves. */
  release(slot: number): void;
  /** A one-shot plays or is queued on `channel`. */
  busy(channel: string): boolean;
  /** Every queue dropped: a walk or a jump, sound turned off. */
  clearQueues(): void;
}

/** `OneShots` over a pool of `size` elements. */
export function createOneShots(size: number): OneShots {
  const pool = createSfxPool(size);
  const queues = new Map<string, SfxCue[]>();
  /** Per slot: the channel of the one-shot on it. */
  const channelOf = new Map<number, string | undefined>();

  function start(cue: SfxCue, channel: string | undefined): ShotStart[] {
    const before = new Map(channelOf);
    const take = pool.take(channel);
    for (const slot of take.stop) channelOf.delete(slot);
    channelOf.set(take.slot, channel);
    const starts: ShotStart[] = [{ cue, ...take }];
    // A stolen slot's channel, idle now, plays its queue on.
    for (const slot of take.stop) {
      const stolen = before.get(slot);
      if (stolen !== undefined && stolen !== channel) {
        starts.push(...next(stolen));
      }
    }
    return starts;
  }

  function playing(channel: string): boolean {
    for (const held of channelOf.values()) if (held === channel) return true;
    return false;
  }

  function next(channel: string): ShotStart[] {
    if (playing(channel)) return [];
    const queue = queues.get(channel);
    const cue = queue?.shift();
    if (queue !== undefined && queue.length === 0) queues.delete(channel);
    return cue === undefined ? [] : start(cue, channel);
  }

  return {
    fire(cue) {
      if (cue.after !== undefined) {
        if (playing(cue.after) || queues.has(cue.after)) {
          const queue = queues.get(cue.after) ?? [];
          queue.push(cue);
          queues.set(cue.after, queue);
          return [];
        }
        return start(cue, cue.after);
      }
      if (cue.channel !== undefined) queues.delete(cue.channel);
      return start(cue, cue.channel);
    },
    ended(slot) {
      const channel = channelOf.get(slot);
      pool.release(slot);
      channelOf.delete(slot);
      return channel === undefined ? [] : next(channel);
    },
    release(slot) {
      pool.release(slot);
      channelOf.delete(slot);
    },
    busy(channel) {
      return playing(channel) || queues.has(channel);
    },
    clearQueues() {
      queues.clear();
    },
  };
}

/**
 * The channel an ambience loop waits for before it sounds, or null when it
 * sounds at once (docs/content-format.md, "Item audio", `ambienceAfter`).
 * `after` is the arrived item's `ambienceAfter` on a read arrival, null on
 * any other apply (a walk, a jump, a reload, the item a skip stopped on,
 * sound turned on): then no loop waits. On a read, a loop joining the set
 * (`joining`) that `after` names waits while a one-shot plays or is queued
 * on that channel (`busy`); one already waiting (`waiting`, its channel)
 * keeps waiting while it is still in the set.
 */
export function loopWaits(
  id: string,
  joining: boolean,
  waiting: string | null,
  after: Readonly<Record<string, string>> | null,
  busy: (channel: string) => boolean,
): string | null {
  if (after === null) return null;
  const channel = joining ? (after[id] ?? null) : waiting;
  return channel !== null && busy(channel) ? channel : null;
}

/**
 * The track ids frame `frame` of an animation plays as it shows
 * (`frameSounds`, docs/content-format.md "Items"): its entry's strings, or
 * none for null, a missing entry or a malformed list.
 */
export function frameSoundTracks(
  item: Pick<AnimationItem, "frames" | "frameSounds">,
  frame: number,
): readonly string[] {
  const sounds = item.frameSounds;
  if (!Array.isArray(sounds) || sounds.length !== item.frames.length) {
    return [];
  }
  const entry = sounds[frame];
  return Array.isArray(entry)
    ? entry.filter((id): id is string => typeof id === "string")
    : [];
}

/** What the director drives: the elements (render/audio.ts). */
export interface SoundOutput {
  /**
   * Make `target` sound: music and ambience change with a `fadeMs` fade,
   * and with `voice` the target's voice starts, unless it is already this
   * item's (playing or played out). `after`: on a read arrival the item's
   * `ambienceAfter` (`{}` without one), null otherwise (`loopWaits`).
   */
  apply(
    target: TargetSound,
    fadeMs: number,
    voice: boolean,
    after: Readonly<Record<string, string>> | null,
  ): void;
  /** Fire a one-shot now: it starts, or joins its channel's queue. */
  fire(cue: SfxCue): void;
  /** The cursor left the item: its voice stops. */
  leave(): void;
  /**
   * Fade out the one-shots playing and drop the queued ones (a walk or a
   * jump left their item).
   */
  fadeOutEffects(): void;
  /** Sound was turned off: stop everything. */
  silence(): void;
}

export interface SoundDirector {
  /**
   * Sound on or off: off silences everything and applies nothing until it
   * is on again; on applies the screen's sound with no voice and no
   * one-shots.
   */
  setSoundOn(on: boolean): void;
  destroy(): void;
}

/**
 * Follows `machine` and drives `out` by the rules in this file's header.
 * The load is an arrival like any other (a jump: a rest, then its sound).
 */
export function createSoundDirector(options: {
  machine: Machine;
  items: readonly Item[];
  out: SoundOutput;
  soundOn: boolean;
}): SoundDirector {
  const { machine, items, out } = options;
  let soundOn = options.soundOn;
  let lastArrival = 0;
  let lastCursor = -1;
  /** An arrival was let pass while skip ran: apply when it stops. */
  let skipHeld = false;
  let rest: ReturnType<typeof setTimeout> | null = null;
  /** One-shots waiting for their `delayMs`, dropped when the cursor leaves. */
  let pending: ReturnType<typeof setTimeout>[] = [];
  /**
   * Queued one-shots (`after`) waiting for their `delayMs`: kept when the
   * cursor reads on, dropped by a walk or a jump away, as the queues are.
   */
  let queued: ReturnType<typeof setTimeout>[] = [];

  const cancelRest = (): void => {
    if (rest !== null) clearTimeout(rest);
    rest = null;
  };
  const dropPending = (): void => {
    for (const timer of pending) clearTimeout(timer);
    pending = [];
  };
  const dropQueued = (): void => {
    for (const timer of queued) clearTimeout(timer);
    queued = [];
  };
  const applyRested = (voice: boolean): void => {
    out.apply(machine.targetSound(), REST_FADE_MS, voice, null);
  };

  /**
   * A read arrival; its one-shots fire only on reaching a new item, before
   * its target applies, so a loop waiting for their channel sees them.
   */
  function read(cursor: number, moved: boolean): void {
    const audio = items[cursor]?.audio;
    if (moved) {
      for (const cue of audio?.sfx ?? []) {
        const delay = cue.delayMs ?? 0;
        if (delay <= 0) {
          out.fire(cue); // in the same task: inside the key's own handler
          continue;
        }
        const keep = cue.after !== undefined;
        const timer = setTimeout(() => {
          if (keep) queued = queued.filter((other) => other !== timer);
          else pending = pending.filter((other) => other !== timer);
          out.fire(cue);
        }, delay);
        if (keep) queued.push(timer);
        else pending.push(timer);
      }
    }
    out.apply(
      machine.targetSound(),
      audio?.fadeMs ?? DEFAULT_FADE_MS,
      true,
      moved ? (audio?.ambienceAfter ?? {}) : {},
    );
  }

  function onState(): void {
    const state = machine.getState();
    const arrival = machine.arrival();
    if (arrival.number === lastArrival) {
      // No arrival: a burst that stopped where it stood, or a re-emit.
      if (skipHeld && !state.skipping) {
        skipHeld = false;
        if (soundOn) applyRested(true);
      }
      return;
    }
    lastArrival = arrival.number;
    // The load arrives from nowhere: nothing to leave.
    const left = lastCursor >= 0 && state.cursor !== lastCursor;
    const moved = state.cursor !== lastCursor;
    lastCursor = state.cursor;
    cancelRest();
    if (moved) dropPending();
    if (!soundOn) return;
    if (left) out.leave();
    if (state.skipping) {
      skipHeld = true;
      return;
    }
    skipHeld = false;
    if (arrival.kind === "skip") {
      applyRested(true); // the burst's last step: it ended here
      return;
    }
    if (arrival.kind === "read") {
      read(state.cursor, moved);
      return;
    }
    if (left) {
      dropQueued();
      out.fadeOutEffects();
    }
    rest = setTimeout(() => {
      rest = null;
      applyRested(true);
    }, REST_MS);
  }

  const unsubscribe = machine.subscribe(onState);
  onState(); // the load's arrival

  return {
    setSoundOn(on) {
      if (on === soundOn) return;
      soundOn = on;
      cancelRest();
      dropPending();
      dropQueued();
      skipHeld = false;
      if (!on) {
        out.silence();
        return;
      }
      if (!machine.getState().skipping) applyRested(false);
      else skipHeld = true;
    },
    destroy() {
      unsubscribe();
      cancelRest();
      dropPending();
      dropQueued();
    },
  };
}
