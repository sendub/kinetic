// The shell that binds machine state to the DOM (docs/plan.md Phase 5). The
// subscribe/notify seam is the only coupling to the machine: this module reads
// state, it never mutates it, and the leaf renderers stay independent of each
// other and of the machine's commands.

import { onUiLanguageChange } from "../i18n/catalogue.ts";
import { isTimed, type Machine } from "../machine/machine";
import type { Item, JumpView, MachineState, Manifest } from "../machine/types";
import { boxRun, createBoxLayer, usableBoxes } from "./boxes";
import { endCardText } from "./endcard";
import { createGameWords, type GameWords } from "./gamewords";
import { type LayeredPicture, stackItem } from "./layers";
import { createTextOverlayLayer } from "./overlay";
import type { PictureResolver } from "./pictures";
import { createShakeStage } from "./shake";
import { createVisualLayer, type FrameSounds, type StageVideo } from "./visual";

/** A route announcement pill's visible hold (docs/plan.md Phase 18). */
export const ROUTE_PILL_MS = 1600;

/**
 * The hold of a notice the reader must read to the end or act on (an
 * Import refusal, a tab that will not close itself): longer than a mode
 * pill's, which names one word of state.
 */
export const NOTICE_LONG_MS = 4000;

/** The reader's next key, press or wheel notch, which some words go on. */
const INPUTS = ["keydown", "pointerdown", "wheel"];

/** The #flash pill's top edge, as a share of the window's height. */
export const PILL_TOP = "8%";

/** The room between the end card's box and a pill drawn under it. */
export const PILL_CARD_GAP_PX = 8;

/**
 * The #flash pill's `top` (docs/plan.md Phase 56 item 5b). Both it and the
 * end card are centred near the top of the window, and the card, which
 * wraps to two or three lines in a narrow window or a long language, can
 * reach past the pill's 8%. While the card shows (`cardBottom`, its box's
 * bottom edge in pixels) the pill stands under it, `PILL_CARD_GAP_PX`
 * below, or at its usual 8% when that is lower still; otherwise (null) at
 * 8%. The card and every other element keep their places: the pill is the
 * one transient thing there, and its news reads as well under the card.
 */
export function pillTop(cardBottom: number | null): string {
  if (cardBottom === null) return PILL_TOP;
  const below = Math.ceil(cardBottom + PILL_CARD_GAP_PX);
  return `max(${PILL_TOP}, ${below}px)`;
}

/** A box on screen, in the window's pixels (a client rect). */
export interface Box {
  readonly left: number;
  readonly right: number;
  readonly top: number;
  readonly bottom: number;
}

/**
 * The `top` that keeps `pill`, standing where it usually does, off the
 * game's text (`text`, the lines on screen): the nearest place clear of
 * every line, under or over them, inside the window's `height`. Null when
 * it covers none, or when no place is clear.
 */
export function pillClearOf(
  pill: Box,
  text: readonly Box[],
  height: number,
): number | null {
  const tall = pill.bottom - pill.top;
  const over = text.filter(
    (box) =>
      box.left < pill.right && box.right > pill.left && box.bottom > box.top,
  );
  const clear = (top: number): boolean =>
    over.every((box) => box.bottom <= top || box.top >= top + tall);
  if (clear(pill.top)) return null;
  const places = over
    .flatMap((box) => [
      Math.ceil(box.bottom) + PILL_CARD_GAP_PX,
      Math.floor(box.top) - PILL_CARD_GAP_PX - tall,
    ])
    .filter((top) => top >= 0 && top + tall <= height && clear(top))
    .sort((a, b) => Math.abs(a - pill.top) - Math.abs(b - pill.top));
  return places[0] ?? null;
}

/**
 * The pill never covers a choice screen with news the reader did not ask
 * for (docs/progress.md): `#choice` fills the window, so no spot is clear
 * of its title, hint and rows. A choice opening drops the pill on screen
 * and any route message still queued — the leftover "Route: <label>" of a
 * short route that has just ended — and no route pill shows while the
 * choice is open; a pick closes it before its route pill shows, and `b` is
 * inert there. The MODE pills are the exception (docs/plan.md Phase 43):
 * `a` and Tab work on a choice screen, and a skip burst can stop at one, so
 * "Auto-forward on/off" and "Skip on/off" (`mode`) show over it — the
 * brief cover answers the reader's own key, or says honestly that skip
 * stopped there. The branch map is covered for every pill (docs/plan.md
 * Phase 31): opening it drops a pill still holding, none shows while it is
 * up, and a map jump closes it before its route pill.
 */
export interface PillGate {
  /** Report the choice screen's state; true when the pill must go now. */
  choiceChanged(open: boolean): boolean;
  /**
   * Report whether a panel the pill must not cover (the branch map) is up;
   * true when the pill must go now.
   */
  coverChanged(covered: boolean): boolean;
  /**
   * Whether a pill may show now; a `mode` pill may show over an open
   * choice, never over the map.
   */
  mayShow(mode?: boolean): boolean;
}

export function createPillGate(): PillGate {
  let choiceOpen = false;
  let coveredNow = false;
  return {
    choiceChanged(open) {
      const opened = open && !choiceOpen;
      choiceOpen = open;
      return opened;
    },
    coverChanged(covered) {
      const opened = covered && !coveredNow;
      coveredNow = covered;
      return opened;
    },
    mayShow(mode = false) {
      return !coveredNow && (mode || !choiceOpen);
    },
  };
}

/**
 * One queued pill: its text, and whether it is a mode pill ("Skip on",
 * "Auto-forward off"…) or a notice answering the reader's own click on the
 * Esc screen ("Progress exported"), either of which may cover a choice and
 * leads its sequence.
 */
export interface PillMessage extends PillHold {
  readonly text: string;
  readonly mode: boolean;
}

/** How long a pill stays. */
export interface PillHold {
  /** Its hold before the next message shows (the queue's hold otherwise). */
  readonly holdMs?: number;
  /** It goes on the reader's next key, press or wheel notch too. */
  readonly untilInput?: boolean;
}

/** What `flashSequence` is told of its messages. */
export interface PillOptions extends PillHold {
  /** A mode pill, which may show over a choice (`PillGate`). */
  readonly mode?: boolean;
}

/** The timers and the pill itself, injected so the queue is testable. */
export interface PillQueueIo {
  /** Run `fn` once the current task's own work is done (a microtask). */
  defer(fn: () => void): void;
  setTimer(fn: () => void, ms: number): unknown;
  clearTimer(handle: unknown): void;
  show(message: PillMessage): void;
}

/**
 * The route pill's queue (`flashSequence`). Announcements made in the same
 * task (docs/plan.md Phase 43) join ONE sequence, each message holding
 * `holdMs` before the next, rather than the later wiping the earlier
 * unseen. The mode pills lead, in the order made, then the route pills: a
 * mode pill answers the key just pressed, so it shows at once — Space
 * stopping a skip burst in auto-forward says "Skip off" then "Auto-forward
 * off", and a pick whose armed skip cannot run says "Skip off" then its
 * "Route: <label>". A later task's announcement still wins over whatever
 * is queued (Phase 18). A message given its own hold keeps the next one
 * waiting that long.
 */
export interface PillQueue {
  add(messages: readonly string[], mode: boolean, hold?: PillHold): void;
  /** A choice opened: drop every queued message but the mode pills. */
  dropGated(): void;
  /** Drop every queued message (the map opened, unmount). */
  dropAll(): void;
}

export function createPillQueue(
  io: PillQueueIo,
  holdMs: number = ROUTE_PILL_MS,
): PillQueue {
  // This task's announcements, until the deferred start schedules them.
  let batch: PillMessage[] | null = null;
  // Scheduled messages not shown yet.
  let queued: { handle: unknown; message: PillMessage }[] = [];

  function cancel(keep: (message: PillMessage) => boolean): void {
    queued = queued.filter((entry) => {
      if (keep(entry.message)) return true;
      io.clearTimer(entry.handle);
      return false;
    });
  }

  function start(): void {
    const messages = batch ?? [];
    batch = null;
    if (messages.length === 0) return;
    cancel(() => false); // the newest announcement wins
    const ordered = [
      ...messages.filter((message) => message.mode),
      ...messages.filter((message) => !message.mode),
    ];
    let at = 0;
    for (const message of ordered) {
      const entry = { handle: null as unknown, message };
      entry.handle = io.setTimer(() => {
        queued = queued.filter((other) => other !== entry);
        io.show(message);
      }, at);
      queued.push(entry);
      at += message.holdMs ?? holdMs;
    }
  }

  return {
    add(messages, mode, hold = {}) {
      if (batch === null) {
        batch = [];
        io.defer(start);
      }
      for (const text of messages) batch.push({ text, mode, ...hold });
    },
    dropGated() {
      if (batch !== null) batch = batch.filter((message) => message.mode);
      cancel((message) => message.mode);
    },
    dropAll() {
      if (batch !== null) batch = [];
      cancel(() => false);
    },
  };
}

export interface Shell {
  /** The `h` toggle: hide or show the text overlay, visual untouched. */
  toggleText(): void;
  setTextVisible(visible: boolean): void;
  isTextVisible(): boolean;
  /**
   * The key help's black screen (docs/plan.md Phase 13b): false hides the
   * whole stage — media included, playing elements — while the help is up;
   * true restores it. The hidden attribute, with `.stage[hidden]` declared
   * in index.html so the panel-level rule beats `.display` of `.stage`.
   */
  setStageVisible(visible: boolean): void;
  /**
   * The Esc screen's and the branch map's timeline pause (docs/plan.md Phase 18): true
   * holds a playing video in place, false lets it play on.
   */
  setMediaPaused(paused: boolean): void;
  /** The stage's video for its sound (render/visual.ts `watchVideo`). */
  watchVideo(listener: (video: StageVideo | null) => void): void;
  /** Each animation frame shown, for its sounds (visual.ts `watchFrames`). */
  watchFrames(listener: (item: FrameSounds, frame: number) => void): void;
  /** How long a video's start waits for its sound (visual.ts `setStartDelay`). */
  setVideoStartDelay(
    delay: ((element: HTMLVideoElement) => number) | null,
  ): void;
  /**
   * The visual element currently painted, or a layered picture's stack,
   * for `b`-key thumbnail capture.
   */
  currentVisual(): HTMLImageElement | HTMLVideoElement | LayeredPicture | null;
  /**
   * A small transient notice — the `b` confirmation flash (Phase 8). It is
   * its own element, outside `#overlay`, so `h` never touches it, and it
   * fades and removes itself; nothing lingers on screen.
   */
  flash(message: string): void;
  /**
   * Show several pills in order — the route announcements' "Back to try
   * another route" before its "Route: <label>". Each message holds for
   * ROUTE_PILL_MS (~1.6 s, docs/plan.md Phase 18) before the next replaces
   * it; calls made in the same task join one sequence (`createPillQueue`).
   * `mode` marks a mode pill, which may show over an open choice
   * (`PillGate`) and leads its task's sequence. A pill `untilInput` goes on
   * the reader's next key too, with what is queued behind it.
   */
  flashSequence(messages: readonly string[], options?: PillOptions): void;
  /**
   * A notice answering the reader's own click on the Esc screen ("Progress
   * exported", an Import refusal, a tab that will not close): the pill,
   * queued as a mode pill is (it may show over the choice the screen
   * covers, and leads its task's sequence), held `holdMs` (ROUTE_PILL_MS
   * by default; NOTICE_LONG_MS for text to read to the end). The pill is
   * hidden from assistive tech, so a polite status region says it too.
   * Nothing on the Esc screen moves for it.
   */
  notify(message: string, options?: { holdMs?: number }): void;
  /**
   * A full-screen panel that the pill must not cover (the branch map) has
   * opened (true): the pill and its queued messages go, and no pill shows
   * until it closes (false).
   */
  setPillsCovered(covered: boolean): void;
  /**
   * A quiet standing notice (`#notice`, the resume notice of docs/plan.md
   * Phase 18): it stays until the reader's next key, click or wheel notch,
   * and yields to the end card, which already offers the same key.
   */
  showNotice(message: string): void;
  /**
   * A new language shown (docs/plan.md Phase 56 item 3): the line on
   * screen is drawn again in it, nothing else moves.
   */
  setWords(words: GameWords): void;
  /**
   * A new language's pictures (docs/plan.md Phase 61 item 6,
   * render/pictures.ts): the picture on screen is drawn again in it, a
   * running animation and a playing video going on as they were.
   */
  setPictures(pictures: PictureResolver): void;
  unmount(): void;
}

export interface ShellOptions {
  /** The `#app` element from index.html. */
  root: HTMLElement;
  manifest: Manifest;
  machine: Machine;
  /** The words shown at mount; absent: the manifest's own. */
  words?: GameWords;
  /** The pictures shown at mount; absent: the manifest's own. */
  pictures?: PictureResolver;
}

export function mountShell({
  root,
  manifest,
  machine,
  words: initialWords,
  pictures,
}: ShellOptions): Shell {
  let words = initialWords ?? createGameWords(manifest, null);
  const doc = root.ownerDocument;
  const stage = doc.createElement("div");
  stage.id = "stage";
  stage.className = "stage";
  const overlay = doc.createElement("div");
  overlay.id = "overlay";
  overlay.className = "overlay";
  // The text boxes (docs/content-format.md, "Text boxes"; render/boxes.ts):
  // a line naming one is drawn there, over the stage, in place of the band.
  const boxRoot = doc.createElement("div");
  boxRoot.id = "boxes";
  boxRoot.className = "boxes";
  // The end card (docs/plan.md Phase 18, "End card"): a small quiet panel
  // while an ending shows — how many routes (and other content) are still
  // unseen and the `u` key to the next, or that everything has been seen.
  // Outside `#overlay` so the caption layer never repaints it; `h` hides it
  // with the captions.
  const quietStyle = {
    position: "fixed",
    top: "3%",
    left: "50%",
    transform: "translateX(-50%)",
    maxWidth: "min(90vw, 36em)",
    textAlign: "center",
    color: "rgba(244, 239, 230, 0.86)",
    textShadow: "0 1px 3px rgba(0, 0, 0, 0.9)",
    font: "400 clamp(12px, 1.5vh, 16px)/1.35 var(--k-script) ui-sans-serif, system-ui, sans-serif",
    letterSpacing: "0.03em",
    pointerEvents: "none",
    userSelect: "none",
    zIndex: "5",
  };
  const endCard = doc.createElement("div");
  endCard.id = "end-card";
  endCard.hidden = true;
  Object.assign(endCard.style, quietStyle, {
    padding: "8px 16px",
    borderRadius: "8px",
    background: "rgba(10, 10, 12, 0.5)",
    border: "1px solid rgba(244, 239, 230, 0.14)",
  });
  const endCardTitle = doc.createElement("div");
  endCardTitle.className = "end-card-title";
  const endCardHint = doc.createElement("div");
  // Italic by its class, `ui-aside` (index.html), upright in Chinese,
  // Japanese, Korean, the Arabic-script languages, Hebrew, Thai and the
  // Indian scripts, whose faces have no italic.
  endCardHint.className = "end-card-hint ui-aside";
  Object.assign(endCardHint.style, {
    marginTop: "2px",
    color: "rgba(244, 239, 230, 0.66)",
  });
  endCard.append(endCardTitle, endCardHint);
  // The resume notice (`showNotice`): one quiet italic line (`ui-aside`),
  // no panel.
  const notice = doc.createElement("div");
  notice.id = "notice";
  notice.className = "ui-aside";
  notice.hidden = true;
  Object.assign(notice.style, quietStyle, {
    color: "rgba(244, 239, 230, 0.78)",
  });
  // The notices' words for assistive tech (`notify`): a polite status
  // region present from the start (one added with its text is not reliably
  // read), visually hidden, so it takes no room anywhere.
  const status = doc.createElement("div");
  status.id = "flash-status";
  status.setAttribute("role", "status");
  Object.assign(status.style, {
    position: "absolute",
    width: "1px",
    height: "1px",
    overflow: "hidden",
    clipPath: "inset(50%)",
    whiteSpace: "nowrap",
  });
  root.replaceChildren(stage, boxRoot, overlay, endCard, notice, status);

  // What the stage draws under the cursor: the picture on the reader's
  // path, with a text item's sprites over it when one applies (docs/
  // content-format.md, "Sprites over the reader's picture").
  const visualItem = (): Item | undefined =>
    stackItem(
      manifest.items[machine.visualIndex()],
      manifest.items[machine.layersIndex()],
    );
  const visuals = createVisualLayer(stage, manifest, {
    // A standalone video's `ended` (or an autoplay rejection, see
    // render/visual.ts) is the machine's media-end signal.
    onVideoEnded: () => machine.mediaEnded(),
    // A layered stack that held the screen back went in: the rest of the
    // screen follows in the same task (`render`).
    onStackDrawn: () => paintScreen(machine.getState()),
    // Skip moves on once its picture has been painted, and passes a blank.
    onSkipPainted: (at) => machine.skipPainted(at),
    ...(pictures === undefined ? {} : { pictures }),
  });
  // The machine's segment step reads where the stage's video is (docs/
  // plan.md Phase 49): its time while the stage plays the video of the
  // item on screen (a menu's hold counts), null for a still or no video.
  machine.setVideoClock(() => visuals.videoTime(visualItem()));
  machine.setSkipStage(visuals.skipStage);
  // An item's shake moves the stage, the text boxes and the band still
  // (docs/content-format.md, "Shakes"; render/shake.ts).
  let reducedMotionQuery: MediaQueryList | null | undefined;
  const shakes = createShakeStage(stage, {
    width: manifest.width,
    height: manifest.height,
    reducedMotion: () => {
      if (reducedMotionQuery === undefined) {
        reducedMotionQuery =
          doc.defaultView?.matchMedia?.("(prefers-reduced-motion: reduce)") ??
          null;
      }
      return reducedMotionQuery?.matches === true;
    },
  });
  const captions = createTextOverlayLayer(overlay, manifest.characters);
  const boxes = usableBoxes(manifest);
  const boxLayer = createBoxLayer(boxRoot, manifest, boxes, pictures);
  const pathBack = (index: number): number => machine.pathBack(index);
  let textVisible = true;
  // The decision overlay hides the story text while it waits for an
  // answer (docs/plan.md Phase 13): a caption under the prompt would be
  // the item the decision hangs off, not anything the reader can act on.
  // `h` keeps its own state underneath — closing the choice restores it.
  let choiceOpen = false;
  // A skip burst paces by pictures (docs/plan.md Phase 18): its lines take
  // zero time, so the caption hides while `skipping` and the line the burst
  // stops on shows the moment it ends.
  let skipping = false;
  let endCardDue = false;
  /** The jump last seen (`state.jumped`) and how many there were (`data-jump`). */
  let landed: JumpView | undefined;
  let landings = 0;
  let noticeDue = false;

  function applyCaptions(): void {
    captions.setHidden(!textVisible || choiceOpen || skipping);
    // A line in a text box hides as the band's line does.
    boxLayer.setHidden(!textVisible || choiceOpen || skipping);
    endCard.hidden = !textVisible || !endCardDue;
    notice.hidden = !textVisible || !noticeDue || endCardDue;
    placeFlash();
  }

  // The pill clear of the end card (`pillTop`): placed when it shows, when
  // the card shows, hides or changes its words, when the stage hides for
  // the Esc screen (whose opaque ground covers the card, so the pill keeps
  // its 8% there and nothing on that screen moves), and when the window or
  // the card changes size. Reads layout only while a pill is up.
  //
  // Where a line of the game's text is on screen there (a text box near the
  // top, a long line in a narrow window), the pill stands clear of it
  // (`pillClearOf`), wherever the line changes while it is up.
  function placeFlash(): void {
    if (flashElement === null) return;
    const cardShown = !endCard.hidden && !stage.hidden;
    const card = cardShown ? endCard.getBoundingClientRect() : null;
    flashElement.style.top = pillTop(card?.bottom ?? null);
    if (stage.hidden) return;
    const lines = overlay.hidden ? [] : Array.from(overlay.children);
    const top = pillClearOf(
      flashElement.getBoundingClientRect(),
      [
        ...lines.map((line) => line.getBoundingClientRect()),
        ...boxLayer.linesOnScreen(),
        ...(card === null ? [] : [card]),
      ],
      view?.innerHeight ?? Number.POSITIVE_INFINITY,
    );
    if (top !== null) flashElement.style.top = `${top}px`;
  }
  const view = doc.defaultView;
  view?.addEventListener("resize", placeFlash);
  const cardSize =
    view?.ResizeObserver === undefined
      ? null
      : new view.ResizeObserver(placeFlash);
  cardSize?.observe(endCard);

  function dismissNotice(): void {
    if (!noticeDue) return;
    noticeDue = false;
    for (const type of INPUTS) {
      doc.removeEventListener(type, dismissNotice, true);
    }
    applyCaptions();
  }

  function showNotice(message: string): void {
    notice.textContent = message;
    noticeDue = true;
    for (const type of INPUTS) {
      doc.addEventListener(type, dismissNotice, true);
    }
    applyCaptions();
  }

  function render(state: MachineState): void {
    // The visual is the machine's, so a `text` item keeps the earlier media
    // on screen; the caption is the cursor's own line. Playback mode
    // (still / loop-once / loop-forever) derives from the same state, and
    // the arrival says whether the picture comes in through its transition
    // (reading on) or cuts (render/transition.ts).
    const arrival = machine.arrival();
    // A fresh arrival ends a shake under way; the cursor item's own starts
    // as the screen goes in (`paintScreen`), with its picture.
    shakes.update(manifest.items[state.cursor], arrival, state.skipping);
    visuals.update(visualItem(), state, arrival);
    // A layered picture still decoding off the page keeps the previous
    // picture on screen (render/layers.ts), and with it the previous line
    // and id: the rest of the screen goes in with the stack, in the task
    // that draws it (`onStackDrawn`), as a plain picture's goes in with it.
    // Meanwhile the stage is `aria-busy`, which a test reading the screen
    // waits out (scripts/testing/kinetic.mjs).
    if (visuals.stackPending()) stage.setAttribute("aria-busy", "true");
    else paintScreen(state);
    schedulePreload(state);
  }

  /** The screen but its picture: the line, the stage's ids, the end card. */
  function paintScreen(state: MachineState): void {
    stage.removeAttribute("aria-busy");
    shakes.paint();
    const shown = manifest.items[state.cursor];
    // A line in a text box is drawn there with its run (the box's lines
    // read back along the reader's path), and the band draws nothing.
    const run =
      boxes.size === 0
        ? []
        : boxRun(state.cursor, manifest.items, boxes, pathBack);
    // A line shown in parts (`state.part`) draws the part on screen.
    const part = state.part?.index;
    captions.update(run.length === 0 ? shown : undefined, words, part);
    boxLayer.update(run, words, part);
    // Skipping, for tests (docs/plan.md Phase 69 item 2c): `read` while Play
    // all routes skips by itself through what it has read already, `on`
    // while Tab's skip runs, `end` on the item a skip stopped at; else no
    // attribute.
    const skip = state.skipping
      ? state.readAgain === true
        ? "read"
        : "on"
      : machine.arrival().kind === "skip"
        ? "end"
        : null;
    if (skip === null) stage.removeAttribute("data-skip");
    else stage.setAttribute("data-skip", skip);
    // Each time Play all routes took the reader elsewhere by itself, for
    // tests: `n kind`, the nth jump since the load and its kind (`JumpView`),
    // set before the item's id and kept until the next.
    if (state.jumped !== landed) {
      landed = state.jumped;
      if (landed !== undefined) {
        landings += 1;
        stage.setAttribute("data-jump", `${landings} ${landed.kind}`);
      }
    }
    // The item whose screen this is, for tests (docs/plan.md Phase 46): the
    // cursor's, whose line and picture were just applied, so no painted
    // frame pairs one item's screen with another's id. Under a choice it is
    // the item the choice is drawn over (the decision's `after`, at a
    // `"return"` route's or shared span's re-offer too; the route's or
    // span's last item at another re-offer); the Esc screen and the map
    // leave it alone. No item (an empty manifest): no attribute.
    if (shown === undefined) stage.removeAttribute("data-item");
    else stage.setAttribute("data-item", shown.id);
    // The active video segment, for tests (docs/plan.md Phase 49, item 4):
    // `n/m`, segment n (from 1) of the item's m, set in the same render as
    // the step; no attribute while none is active.
    if (state.segment === undefined) stage.removeAttribute("data-segment");
    else {
      const { index, count } = state.segment;
      stage.setAttribute("data-segment", `${index + 1}/${count}`);
    }
    // The part of a line on screen, for tests (docs/plan.md Phase 66 item
    // 6): `n/m`, part n (from 1) of the line's m; no attribute while the
    // line shows whole.
    if (state.part === undefined) stage.removeAttribute("data-part");
    else {
      const { index, count } = state.part;
      stage.setAttribute("data-part", `${index + 1}/${count}`);
    }
    choiceOpen = state.choice !== undefined;
    if (pillGate.choiceChanged(choiceOpen)) {
      // The pill on screen is old news; a mode pill still queued may show
      // over the choice (`PillGate`).
      pills.dropGated();
      clearFlash();
    }
    skipping = state.skipping;
    endCardDue = state.endCard !== undefined;
    if (state.endCard !== undefined) {
      const text = endCardText(state.endCard);
      endCardTitle.textContent = text.title;
      endCardHint.textContent = text.hint ?? "";
      endCardHint.hidden = text.hint === undefined;
    }
    applyCaptions();
  }

  // Decode preload (docs/plan.md Phase 12, docs/perf.md): warm the next
  // media files when the machine is idle — the item settled (it waits on
  // the reader) or skip is dwelling — so a file's fetch + decode never
  // lands on the navigation frame. One idle task at a time, reading the
  // cursor WHEN IT RUNS: a fast run of state changes stays one preload, and
  // requestIdleCallback keeps it off busy frames (a ~0 ms timer where the
  // host has no idle API).
  let preloadQueued = false;
  const requestIdle: (fn: () => void) => void =
    typeof globalThis.requestIdleCallback === "function"
      ? (fn) => {
          globalThis.requestIdleCallback(fn, { timeout: 200 });
        }
      : (fn) => {
          globalThis.setTimeout(fn, 0);
        };

  function schedulePreload(state: MachineState): void {
    if (state.skipping) {
      // A burst leaves no idle time: at each picture it stops on.
      if (state.passed !== true) visuals.preloadSkip(state.cursor);
      return;
    }
    // A timed item, and the item before one, does not wait for the reader:
    // the items after it are warmed as it shows (`moveOn`).
    const timed =
      isTimed(manifest.items[state.cursor]) ||
      isTimed(manifest.items[state.cursor + 1]);
    if (!(state.settled || timed) || preloadQueued) return;
    preloadQueued = true;
    requestIdle(() => {
      preloadQueued = false;
      visuals.preloadUpcoming(machine.getState().cursor);
    });
  }

  function setTextVisible(visible: boolean): void {
    textVisible = visible;
    applyCaptions();
  }

  // The confirmation flash (docs/plan.md Phase 8): a pill centred near the
  // top that fades itself away. Styled inline because the player's contract
  // is "index.html + app.js + manifest.js" — no new file, and `h` never
  // reaches it because it is not the overlay. `#flash` is the driver's
  // selector for "a bookmark was taken".
  let flashElement: HTMLElement | null = null;
  let flashTimers: ReturnType<typeof setTimeout>[] = [];
  const pillGate = createPillGate();
  // The `flashSequence` queue. Its timers live apart from `flashTimers` on
  // purpose: `flash` clears its own pill's timers, and must never cancel
  // the message still queued behind it.
  const pills = createPillQueue({
    defer: (fn) => queueMicrotask(fn),
    setTimer: (fn, ms) => globalThis.setTimeout(fn, ms),
    clearTimer: (handle) =>
      globalThis.clearTimeout(handle as ReturnType<typeof setTimeout>),
    show: (message) => {
      flash(message.text, message.holdMs ?? ROUTE_PILL_MS, message.mode);
      if (message.untilInput !== true || flashElement === null) return;
      for (const type of INPUTS) doc.addEventListener(type, dismissFlash, true);
    },
  });

  /** The next key takes the pill, and any news queued behind it, away. */
  function dismissFlash(event: Event): void {
    // A key held down since before the pill is not a new one.
    if ((event as KeyboardEvent).repeat) return;
    pills.dropGated();
    clearFlash();
  }

  function clearFlash(): void {
    for (const timer of flashTimers) globalThis.clearTimeout(timer);
    flashTimers = [];
    for (const type of INPUTS) {
      doc.removeEventListener(type, dismissFlash, true);
    }
    if (flashElement !== null) {
      flashElement.remove();
      flashElement = null;
    }
  }

  function flash(message: string, holdMs = 900, mode = false): void {
    // Never over the map; over a choice screen only a mode pill.
    if (!pillGate.mayShow(mode)) return;
    clearFlash(); // a second `b` replaces the first pill, mid-fade included
    const pill = doc.createElement("div");
    pill.id = "flash";
    pill.setAttribute("aria-hidden", "true"); // a machine echo, not a caption
    pill.textContent = message;
    Object.assign(pill.style, {
      position: "fixed",
      top: PILL_TOP,
      left: "50%",
      transform: "translateX(-50%)",
      // As wide as its words up to the window's sides, then on a second
      // line (left at 50%, half the window would be the most it took).
      boxSizing: "border-box",
      width: "max-content",
      maxWidth: "min(92vw, 40em)",
      textAlign: "center",
      textWrap: "balance",
      padding: "8px 18px",
      borderRadius: "20px",
      // Glass over the story; index.html sets --k-pill-bg to a solid
      // chip over the Esc screen, where the pill may cross its title.
      background: "var(--k-pill-bg, rgba(10, 10, 12, 0.72))",
      border: "1px solid rgba(244, 239, 230, 0.22)",
      color: "#f4efe6",
      font: "500 clamp(13px, 1.6vh, 17px)/1.3 var(--k-script) ui-sans-serif, system-ui, sans-serif",
      letterSpacing: "0.04em",
      pointerEvents: "none", // clicks pass through to what is under it
      userSelect: "none",
      zIndex: "10",
      opacity: "1",
      transition: "opacity 400ms ease",
    });
    root.appendChild(pill);
    flashElement = pill;
    placeFlash();
    flashTimers.push(
      globalThis.setTimeout(() => {
        pill.style.opacity = "0";
        flashTimers.push(globalThis.setTimeout(clearFlash, 450));
      }, holdMs),
    );
  }

  function flashSequence(
    messages: readonly string[],
    { mode = false, ...hold }: PillOptions = {},
  ): void {
    // A new announcement wins over the previous sequence's queued messages
    // (they would otherwise land on top of its fresher pill); the same
    // task's announcements play one after another (`createPillQueue`).
    pills.add(messages, mode, hold);
  }

  let statusTimer: ReturnType<typeof setTimeout> | undefined;
  function notify(message: string, options: { holdMs?: number } = {}): void {
    pills.add([message], true, options);
    // Emptied first and refilled a moment later, so the same notice twice
    // (a second Export) is read out twice.
    globalThis.clearTimeout(statusTimer);
    status.textContent = "";
    statusTimer = globalThis.setTimeout(() => {
      status.textContent = message;
    }, 100);
  }

  const unsubscribe = machine.subscribe(render);
  render(machine.getState());
  // A new UI language redraws the screen's player words: the end card and
  // a notice in place of a picture.
  const stopWords = onUiLanguageChange(() => render(machine.getState()));

  return {
    toggleText() {
      setTextVisible(!textVisible);
    },
    setTextVisible,
    isTextVisible() {
      return textVisible;
    },
    setStageVisible(visible: boolean) {
      stage.hidden = !visible; // `.stage[hidden]` in index.html paints black
      placeFlash();
    },
    setMediaPaused(paused: boolean) {
      visuals.setPaused(paused);
      shakes.setHeld(paused);
    },
    watchVideo(listener) {
      visuals.watchVideo(listener);
    },
    watchFrames(listener) {
      visuals.watchFrames(listener);
    },
    setVideoStartDelay(delay) {
      visuals.setStartDelay(delay);
    },
    currentVisual() {
      return visuals.currentVisual();
    },
    flash,
    flashSequence,
    notify,
    setPillsCovered(covered: boolean) {
      if (pillGate.coverChanged(covered)) {
        pills.dropAll();
        clearFlash();
      }
    },
    showNotice,
    setWords(next) {
      words = next;
      render(machine.getState());
    },
    setPictures(next) {
      visuals.setPictures(next);
      boxLayer.setPictures(next);
      render(machine.getState());
    },
    unmount() {
      dismissNotice();
      unsubscribe();
      stopWords();
      machine.setVideoClock(null);
      machine.destroy();
      visuals.destroy();
      shakes.destroy();
      clearFlash();
      pills.dropAll();
      view?.removeEventListener("resize", placeFlash);
      cardSize?.disconnect();
      globalThis.clearTimeout(statusTimer);
      root.replaceChildren();
    },
  };
}

/** Renders a load failure in place of content. Never touches the console. */
export function mountError(root: HTMLElement, message: string): void {
  const notice = root.ownerDocument.createElement("div");
  notice.id = "error-state";
  notice.className = "notice";
  notice.textContent = message;
  root.replaceChildren(notice);
}
