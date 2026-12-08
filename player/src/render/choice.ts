// The `#choice` decision overlay (docs/plan.md Phase 13, docs/player.md
// "Decisions"; rules in docs/content-format.md "Branches"): while the machine holds a
// pending decision (`MachineState.choice`) this panel shows the prompt over
// a numbered list of routes — label plus a `seen` marker for routes already
// played — and, when the machine offers it, a final "Return to main route"
// row. A row click or a 1..9 press answers the decision (`choose(routeIdx)`);
// `0` — the return row's drawn number — answers `chooseContinue()` when the
// offer is up (docs/plan.md Phase 18, "Key help simplified"). The panel is the
// machine's `choice` view drawn as DOM: the rows, numbers and offer all come
// from the pure `choiceRows` below, which only applies `ChoiceView` data.
//
// PRECEDENCE (the v1 rule, stated once here — main.ts wires it):
// - The key help wins over everything, including a pending choice: Escape
//   opens it over the open decision; the choice stays open underneath
//   (help's machine pause/resume is inert while the decision's item is
//   settled) and reappears when help closes.
// - The settings live on that same Esc screen (Phase 26; `c` is gone):
//   over a choice the digits are inert until it closes, and a play-all
//   countdown pauses with it (main.ts).
// - A pending choice owns everything else: while it is open `h` and `b`
//   are inert — informational overlays cannot stack over a decision
//   waiting for an answer — and Space is suspended (the machine is inert
//   to it too; the gate keeps the renderer from trying). The wheel and `e`
//   walk on, and the mode keys `a` and Tab switch their mode for after the
//   answer, each with its pill (docs/plan.md Phase 43).
// - Digits (1..9 and 0) reach the choice only with help closed; `0` acts
//   only when the return row is drawn. Clicks land on the top panel anyway.
//
// With `Play all routes` on, the machine answers the choice itself
// (`ChoiceView.autoPick`, docs/plan.md Phase 18): a status line under the
// prompt says so — after a jump back, which route just ended — with a
// draining bar and the seconds left; then the picked row lights up until
// the route starts — the only change at the pick: the status line, its
// seconds and the hint stay as the countdown's last frame left them
// (docs/progress.md Phase 24). The row it will pick is marked from the
// countdown's first moment (`.choice-next`, docs/plan.md Phase 20), then
// lights up as `.choice-picked`. Space takes the pick at once; a digit or click picks
// another route instead.
//
// A choice screen the wheel walks through (docs/plan.md Phase 27) marks the
// route the walk takes (`ChoiceView.walkRoute`) with that same `.choice-next`
// look, and shows no status line: nothing counts down, and a digit or click
// is a real pick.
//
// LONG LISTS (docs/progress.md, long choice lists): the panel never grows
// past the window. The title, the play-all status and the hint keep their
// size; the row list takes the rest and scrolls inside itself when the rows
// do not fit (index.html `.choice-list`). Every row stays reachable:
// - by keyboard, the digits reach rows 1..9 and 0 the return row; ArrowUp /
//   ArrowDown move a row cursor (`.choice-cursor`) over every row, the
//   return row included, and Enter picks the row under it. The first
//   ArrowDown lands on the first row, the first ArrowUp on the last. Enter
//   with no cursor does nothing. The hint names the arrows once a choice
//   has more than nine routes.
// - by mouse, the wheel over an overflowing list scrolls the list (the
//   browser's own scroll) and walks nothing; anywhere else on the screen,
//   or over a list that fits, it walks the story as before (Phase 27). So
//   a wheel event has one meaning at a time, decided by where the pointer
//   is (`ownsWheel`).
// The cursor row, and the highlighted pick (play-all's next row, the walk's
// route) when it changes, are scrolled into the list's view
// (`scrollIntoListDelta`). A newly opened decision starts scrolled to the
// top with no cursor.
//
// PICTURES ON CHOICE ROWS (docs/plan.md Phase 61 item 7, large since
// Phase 63 item 12d): a route may name a `picture`, drawn on its row in the
// shown language (`pictures`, render/pictures.ts). A choice with any
// pictured route is laid out by its pictures' shapes (render/choicelayout.ts):
// landscape pictures as rows, each picture between the number and the
// label and as tall as the window allows with every row fitting; portrait
// and square ones as columns side by side, each picture over its number
// and label and as wide as the window allows with all of them fitting.
// Every frame is one size; a plain route keeps an empty one, so labels
// line up, and the return row is a plain row (under the columns). The
// shapes come from the pictures' natural sizes, so the panel waits, drawn
// but invisible (`.choice-pending`), until every picture has loaded or
// failed (`PICTURE_WAIT_MS` at most), and then keeps that layout for the
// decision; a resize sizes the frames again (index.html, "Pictures on
// choice rows"). The row is the same button: digits, the cursor (Left and
// Right too across columns), the play-all marks and the seen marker work
// on it as on any row, and a list that still does not fit scrolls as ever.
// A picture adds no countdown time (machine/choicetext.ts).
//
// Like every panel here, the decisions are pure exports and the DOM half
// only applies them; the verify walk proves the screen (its branch steps
// arrive with the branch fixture, docs/plan.md Phase 13).

// `.ts` on purpose: the verify scenarios load this file under plain node,
// which resolves no extensionless relative import.
import { localized, t } from "../i18n/catalogue.ts";
import {
  autoPickStatus,
  continueLabel,
  seenMarker,
} from "../machine/choicetext.ts";
import type { ChoiceView } from "../machine/types";
import {
  type ChoiceLayout,
  choiceLayout,
  columnsFrame,
  type PictureSize,
  rowsFrame,
  sidewaysStep,
} from "./choicelayout.ts";
import { type GameWords, markLanguage } from "./gamewords.ts";
import { mediaPathError } from "./manifest.ts";
import type { PictureResolver } from "./pictures.ts";
import { drawTagged } from "./tagged.ts";

// The screen's strings live with the machine, which counts them for the
// play-all countdown (docs/plan.md Phase 20).
export { autoPickStatus, continueLabel, seenMarker };

/** The routes a digit can reach: `1`..`9`. */
export const DIGIT_ROUTES = 9;

/** The return row's number badge: its key, `0`. */
export const CONTINUE_NUMBER = 0;

/**
 * The hint for one view: the route keys always (the arrows and Enter too
 * once the digits run out, more than nine routes), `0` only when a
 * "Return to main route" row exists (docs/plan.md Phase 18 — the user had
 * read a return hint on views where nothing could answer it), and while
 * play-all is about to answer, that Space takes the pick now. That extra
 * stays through the picked phase, where Space still enters the route at
 * once, so the pick changes no word (docs/progress.md Phase 24).
 */
export function choiceHint(choice: ChoiceView): string {
  const routes =
    choice.routes.length > DIGIT_ROUTES
      ? t("choice.hintLong", { enter: "Enter" })
      : t("choice.hint");
  const base =
    choice.continueOption === true ? routes + t("choice.hintContinue") : routes;
  return choice.autoPick !== undefined
    ? base + t("choice.hintAutoPick", { space: "Space" })
    : base;
}

/**
 * The whole seconds the status line shows, `leftMs` before the pick: the
 * countdown rounded up, never under 1 — the `1 s` the bar empties on is
 * what the picked phase keeps showing, so the number never jumps to 0 at
 * the pick (docs/progress.md Phase 24).
 */
export function autoPickSeconds(picked: boolean, leftMs: number): number {
  return picked ? 1 : Math.max(1, Math.ceil(leftMs / 1000));
}

/** One row as drawn: a numbered route, or the return offer numbered 0. */
export interface ChoiceRowModel {
  readonly kind: "route" | "continue";
  /** Index for `choose()`; -1 on the continue row (it takes none). */
  readonly routeIdx: number;
  /**
   * The number shown, equal to the route's key (`1` -> route 0). Route
   * `n` keeps its number past nine — it simply has no key: nine is every
   * key the board has, and the row stays clickable. The continue row
   * shows `0`, its key (`CONTINUE_NUMBER`).
   */
  readonly number: number;
  readonly label: string;
  readonly seen: boolean;
  /**
   * The play-all pick on this row: `next` while the countdown runs (the
   * row it will take), `picked` once it has run out, `none` otherwise. On a
   * walked choice screen the walk's route is `next` too.
   */
  readonly pick: "none" | "next" | "picked";
  /**
   * The picture drawn beside the label (docs/plan.md Phase 61 item 7), the
   * route's `picture` as the manifest names it when it is a usable picture
   * path (`rowPicture`); null on a plain row and on the return row. The
   * overlay draws it in the shown language (`PictureResolver`).
   */
  readonly picture: string | null;
}

/**
 * How long a pictured choice waits for its pictures' sizes before it is
 * laid out by those it has (docs/plan.md Phase 63 item 12d). Pictures are
 * warmed before the choice opens (render/visual.ts), so it rarely waits.
 */
export const PICTURE_WAIT_MS = 1500;

/** The probe frame's height while a layout measures its rows. */
const MIN_FRAME_PROBE = 32;

/** The room a label keeps beside a landscape picture, in its own ems. */
const LABEL_MIN_EM = 9;

/** The least width inside a column, for its number and label, in ems. */
const CELL_MIN_EM = 8;

/** The width inside a column a label may take to wrap less, in ems. */
const CELL_COMFORT_EM = 14;

/** The list's custom properties a pictured layout sets. */
const FRAME_PROPERTIES = [
  "--choice-frame-w",
  "--choice-frame-h",
  "--choice-cell-w",
  "--choice-line-w",
];

/** The picture extensions the schema allows (`imagePath`), as written there. */
const PICTURE_EXTENSION = /\.(png|jpg|jpeg|webp|gif|jxl)$/;

/**
 * A route's `picture` when it can be drawn: a media path the folder could
 * hold (`mediaPathError`) with a picture extension. Anything else, which
 * the validator reports, draws the label alone, as an older player does.
 */
export function rowPicture(value: unknown): string | null {
  return typeof value === "string" &&
    PICTURE_EXTENSION.test(value) &&
    mediaPathError(value) === null
    ? value
    : null;
}

/**
 * Whether the choice draws pictures: any route has one. Then every row,
 * a plain one and the return row too, keeps the picture's column, so the
 * labels line up (index.html, "Pictures on choice rows").
 */
export function choicePictured(choice: ChoiceView | undefined): boolean {
  return (
    choice?.routes.some((route) => rowPicture(route.picture) !== null) === true
  );
}

/**
 * The overlay's content as rows: every route, in manifest order, numbered
 * from 1, then the "Return to main route" row iff `continueOption` is set.
 * `undefined` (no pending decision) draws nothing.
 */
export function choiceRows(choice: ChoiceView | undefined): ChoiceRowModel[] {
  if (choice === undefined) return [];
  const auto = choice.autoPick;
  const rows: ChoiceRowModel[] = choice.routes.map((route) => ({
    kind: "route",
    routeIdx: route.routeIdx,
    number: route.routeIdx + 1,
    label: route.label,
    seen: route.seen,
    pick:
      auto === undefined
        ? choice.walkRoute === route.routeIdx
          ? "next"
          : "none"
        : auto.routeIdx !== route.routeIdx
          ? "none"
          : auto.picked
            ? "picked"
            : "next",
    picture: rowPicture(route.picture),
  }));
  if (choice.continueOption === true) {
    rows.push({
      kind: "continue",
      routeIdx: -1,
      number: CONTINUE_NUMBER,
      label: continueLabel(),
      seen: false,
      pick: "none",
      picture: null,
    });
  }
  return rows;
}

/**
 * Where the row cursor goes on an arrow press, over `count` rows: from no
 * cursor, `next` lands on the first row and `prev` on the last (so the
 * bottom of a long list is one press away); otherwise one row, stopping at
 * either end. Null when there are no rows.
 */
export function moveCursor(
  current: number | null,
  count: number,
  direction: "prev" | "next",
): number | null {
  if (count <= 0) return null;
  if (current === null || current < 0 || current >= count) {
    return direction === "next" ? 0 : count - 1;
  }
  return direction === "next"
    ? Math.min(count - 1, current + 1)
    : Math.max(0, current - 1);
}

/** A vertical extent on screen (a client rect's top and bottom). */
export interface Extent {
  readonly top: number;
  readonly bottom: number;
}

/**
 * How far to scroll a list (`view`, its visible box) so `row` is fully in
 * view, plus `margin` px of air: 0 when it already is, negative to scroll
 * up, positive down. A row taller than the view aligns its top.
 */
export function scrollIntoListDelta(
  view: Extent,
  row: Extent,
  margin = 0,
): number {
  if (row.top < view.top + margin) return row.top - view.top - margin;
  if (row.bottom > view.bottom - margin) {
    const down = row.bottom - view.bottom + margin;
    return Math.min(down, row.top - view.top - margin);
  }
  return 0;
}

/**
 * Which screen owns key input (the precedence rule of the header, as
 * data): help over everything, a pending choice over the story, and the
 * story otherwise. Escape is the declared exception — it opens help even
 * over a pending choice, which is how help wins.
 */
export type InputOwner = "help" | "choice" | "story";

export function inputOwnerFor(
  helpOpen: boolean,
  choiceOpen: boolean,
): InputOwner {
  if (helpOpen) return "help";
  if (choiceOpen) return "choice";
  return "story";
}

export interface ChoiceOverlay {
  isOpen(): boolean;
  /** Fills and shows the panel for this pending decision. */
  render(choice: ChoiceView): void;
  close(): void;
  /** ArrowUp / ArrowDown: move the row cursor, scrolling its row into view. */
  moveCursor(direction: "prev" | "next"): void;
  /**
   * ArrowLeft / ArrowRight: across a pictured choice's columns, the column
   * to that side (mirrored right to left); nothing on rows.
   */
  moveSideways(key: "left" | "right"): void;
  /** Enter: answer with the row under the cursor; false when there is none. */
  pickCursor(): boolean;
  /**
   * True when a wheel event over `target` is the list's own scroll: the
   * panel is open, its rows overflow the list, and the pointer is over it.
   */
  ownsWheel(target: EventTarget | null): boolean;
}

export interface ChoiceOverlayOptions {
  /** The `#app` element; the panel is a sibling of the other panels. */
  root: HTMLElement;
  /** A route row was picked: the caller runs `machine.choose(routeIdx)`. */
  onPick(routeIdx: number): void;
  /** The "Return to main route" row: `machine.chooseContinue()`. */
  onContinue(): void;
  /**
   * The pictures shown (docs/plan.md Phase 61 items 6 and 7): a route's
   * picture is drawn as the shown language draws that path. Absent: the
   * manifest's own.
   */
  pictures?: () => PictureResolver;
  /**
   * The words shown (docs/plan.md Phase 56 item 3): the machine already
   * hands over the prompt and labels in the shown language; this says
   * which language each is in, so the prompt and every label are marked
   * with their own `lang` (a label the language file lacks carries the
   * base's) and `dir`. Absent: no marks.
   */
  words?: () => GameWords;
}

export function mountChoiceOverlay({
  root,
  onPick,
  onContinue,
  pictures,
  words,
}: ChoiceOverlayOptions): ChoiceOverlay {
  const doc = root.ownerDocument;

  const panel = doc.createElement("div");
  panel.id = "choice";
  panel.className = "choice";
  panel.hidden = true; // only the machine's open decision shows it

  const prompt = doc.createElement("h2");
  prompt.className = "choice-title";

  const hint = doc.createElement("p");
  hint.className = "choice-hint";
  hint.textContent = t("choice.hint");

  const list = doc.createElement("div");
  list.className = "choice-list";

  // The play-all status: a line and a draining bar, shown only while the
  // machine is about to answer.
  const auto = doc.createElement("div");
  auto.className = "choice-auto";
  auto.hidden = true;
  const autoText = doc.createElement("p");
  autoText.className = "choice-auto-text";
  const autoBar = doc.createElement("div");
  autoBar.className = "choice-auto-bar";
  const autoFill = doc.createElement("div");
  autoFill.className = "choice-auto-fill";
  autoBar.appendChild(autoFill);
  auto.append(autoText, autoBar);

  panel.append(prompt, auto, hint, list);
  root.appendChild(panel);

  // One listener for the panel (as in bookmarks.ts): a row answers the
  // decision, any other click is inert — a decision waiting for an answer
  // is not dismissed by clicking past it.
  function answer(row: Element): void {
    if (row.hasAttribute("data-choice-continue")) {
      onContinue();
      return;
    }
    const routeIdx = Number(row.getAttribute("data-choice-idx"));
    if (Number.isInteger(routeIdx) && routeIdx >= 0) onPick(routeIdx);
  }
  panel.addEventListener("click", (event) => {
    const target = event.target;
    const row =
      target instanceof Element ? target.closest(".choice-row") : null;
    if (row !== null) answer(row);
  });

  // The row cursor (an index into the drawn rows) and the decision it
  // belongs to: a different decision, or the panel closing, drops it.
  let cursor: number | null = null;
  let shownDecision: string | null = null;
  // The highlighted pick last scrolled into view, so a re-render for the
  // same pick leaves a reader's own scrolling alone.
  let scrolledPick: string | null = null;
  // Air above and below a row scrolled into view: the picked row's 2 px
  // ring stays inside the list's clip.
  const SCROLL_MARGIN = 6;
  function rowElements(): HTMLElement[] {
    return Array.from(list.querySelectorAll<HTMLElement>(".choice-row"));
  }
  function revealRow(row: Element): void {
    const delta = scrollIntoListDelta(
      list.getBoundingClientRect(),
      row.getBoundingClientRect(),
      SCROLL_MARGIN,
    );
    if (delta !== 0) list.scrollTop += delta;
  }
  function drawCursor(): void {
    rowElements().forEach((row, index) => {
      const on = index === cursor;
      row.classList.toggle("choice-cursor", on);
      if (on) row.setAttribute("data-choice-cursor", "");
      else row.removeAttribute("data-choice-cursor");
    });
  }

  // Large pictures (Phase 63 item 12d, render/choicelayout.ts). Every
  // picture's natural size once known, by its `src` (null: it failed), for
  // every decision; the shown pictured choice's key (its decision and
  // pictures' srcs, so a new language's picture counts as new) and srcs,
  // one per route (null: no picture); the sizes it is laid out by, fixed
  // once every picture has settled or the wait ran out (null while
  // waiting), so a late picture never flips the layout under the reader;
  // and the layout drawn.
  const sizes = new Map<string, PictureSize | null>();
  let pictureKey: string | null = null;
  let pictureSrcs: (string | null)[] = [];
  let shapes: (PictureSize | null)[] | null = null;
  let layoutShown: ChoiceLayout | null = null;
  let waitTimer: ReturnType<typeof setTimeout> | null = null;
  function stopWait(): void {
    if (waitTimer !== null) clearTimeout(waitTimer);
    waitTimer = null;
  }
  function picturesKnown(): boolean {
    return pictureSrcs.every((src) => src === null || sizes.has(src));
  }
  function noteSize(src: string, img: HTMLImageElement): void {
    sizes.set(
      src,
      img.naturalWidth > 0 && img.naturalHeight > 0
        ? { width: img.naturalWidth, height: img.naturalHeight }
        : null,
    );
  }
  /** Lays the choice out by the sizes known now; shows the panel. */
  function settlePictures(): void {
    stopWait();
    if (pictureKey === null) return;
    shapes = pictureSrcs.map((src) =>
      src === null ? null : (sizes.get(src) ?? null),
    );
    panel.classList.remove("choice-pending");
    layoutPictures();
  }
  function clearPictureLayout(): void {
    stopWait();
    pictureKey = null;
    pictureSrcs = [];
    shapes = null;
    layoutShown = null;
    panel.classList.remove("choice-pending", "choice-measure");
    panel.removeAttribute("data-choice-layout");
    for (const name of FRAME_PROPERTIES) list.style.removeProperty(name);
  }
  const px = (value: string): number => Number.parseFloat(value) || 0;
  function setFrame(width: number, height: number, cell?: number): void {
    list.style.setProperty("--choice-frame-w", `${width}px`);
    list.style.setProperty("--choice-frame-h", `${height}px`);
    if (cell === undefined) list.style.removeProperty("--choice-cell-w");
    else list.style.setProperty("--choice-cell-w", `${cell}px`);
  }
  /**
   * Sizes the frames for the room the window gives: the list's room at its
   * largest (`.choice-measure` lets the list take every pixel the panel can
   * spare), the layout from the pictures' shapes, then the frame from each
   * layout's own parts as drawn (row padding, the number and seen marker,
   * the label line under a column, which wraps with the column's width, so
   * columns measure twice).
   */
  function layoutPictures(): void {
    if (shapes === null || panel.hidden) return;
    panel.classList.add("choice-measure");
    const listStyle = getComputedStyle(list);
    const padX = px(listStyle.paddingLeft) + px(listStyle.paddingRight);
    const padY = px(listStyle.paddingTop) + px(listStyle.paddingBottom);
    // The measure shows the list's scroll bar, so the room leaves it out
    // and a line of columns keeps it spare: where a bar takes room across
    // (WebKit), one appearing never wraps a line. Two pixels spare down, so
    // rounding never tips the list into scrolling.
    const scrollBar = list.offsetWidth - list.clientWidth;
    const roomWidth = list.clientWidth - padX;
    const roomHeight = list.clientHeight - padY - 2;
    panel.classList.remove("choice-measure");
    const { layout, aspect } = choiceLayout(shapes, roomWidth);
    layoutShown = layout;
    panel.setAttribute("data-choice-layout", layout);
    const rows = rowElements();
    const framed = (row: Element): Element | null => {
      const frame = row.querySelector(".choice-picture");
      return frame === null ||
        frame.classList.contains("choice-picture-none") ||
        row.hasAttribute("data-choice-continue")
        ? null
        : frame;
    };
    const height = (el: Element): number => el.getBoundingClientRect().height;
    const width = (el: Element): number => el.getBoundingClientRect().width;
    if (layout === "rows") {
      setFrame(Math.round(MIN_FRAME_PROBE * aspect), MIN_FRAME_PROBE);
      list.style.removeProperty("--choice-line-w");
      let pictured = 0;
      let plainCount = 0;
      let plainHeight = 0;
      let rowChromeHeight = 0;
      let rowChromeWidth = 0;
      let labelMin = 0;
      for (const row of rows) {
        const frame = framed(row);
        const label = row.querySelector(".choice-label");
        if (frame === null || label === null) {
          plainCount += 1;
          plainHeight += height(row);
          continue;
        }
        pictured += 1;
        const style = getComputedStyle(row);
        rowChromeHeight = Math.max(
          rowChromeHeight,
          px(style.paddingTop) +
            px(style.paddingBottom) +
            px(style.borderTopWidth) +
            px(style.borderBottomWidth),
        );
        rowChromeWidth = Math.max(
          rowChromeWidth,
          width(row) - width(frame) - width(label),
        );
        labelMin = Math.max(
          labelMin,
          px(getComputedStyle(label).fontSize) * LABEL_MIN_EM,
        );
      }
      const frame = rowsFrame({
        roomWidth,
        roomHeight,
        gap: px(listStyle.rowGap),
        pictured,
        plainCount,
        plainHeight,
        rowChromeHeight,
        rowChromeWidth,
        labelMin,
        aspect,
      });
      setFrame(frame.width, frame.height);
      return;
    }
    const cells = rows.filter(
      (row) => !row.hasAttribute("data-choice-continue"),
    );
    const extra = rows.find((row) => row.hasAttribute("data-choice-continue"));
    const columnGap = px(listStyle.columnGap);
    const rowGap = px(listStyle.rowGap);
    const first = cells[0];
    if (first === undefined) return;
    const cellStyle = getComputedStyle(first);
    const cellChromeWidth =
      px(cellStyle.paddingLeft) +
      px(cellStyle.paddingRight) +
      px(cellStyle.borderLeftWidth) +
      px(cellStyle.borderRightWidth);
    const firstLabel = first.querySelector(".choice-label");
    const labelEm =
      firstLabel === null ? 0 : px(getComputedStyle(firstLabel).fontSize);
    const cellMinWidth = labelEm * CELL_MIN_EM;
    const apply = (
      frameWidth: number,
      perLine: number,
      cellWidth = Math.max(frameWidth, Math.ceil(cellMinWidth)),
    ): void => {
      const cell = Math.ceil(cellWidth + cellChromeWidth);
      setFrame(frameWidth, Math.floor(frameWidth / aspect), cell);
      // A pixel to spare, so sub-pixel rounding never wraps a full line.
      const line =
        perLine * cell + (perLine - 1) * columnGap + padX + scrollBar + 1;
      list.style.setProperty("--choice-line-w", `${Math.ceil(line)}px`);
    };
    // A first guess from the width alone, then from the columns as drawn
    // at the last size (a label wraps with its column's width).
    const guess = Math.max(
      MIN_FRAME_PROBE,
      Math.floor(
        (roomWidth - columnGap * (cells.length - 1)) / cells.length -
          cellChromeWidth,
      ),
    );
    apply(guess, cells.length);
    for (let pass = 0; pass < 3; pass += 1) {
      let cellChromeHeight = 0;
      for (const cell of cells) {
        const frame = cell.querySelector(".choice-picture");
        cellChromeHeight = Math.max(
          cellChromeHeight,
          height(cell) - (frame === null ? 0 : height(frame)),
        );
      }
      const frame = columnsFrame({
        // Each column's width is rounded up to a whole pixel: room for it.
        roomWidth: roomWidth - cells.length - 1,
        roomHeight,
        columnGap,
        rowGap,
        cells: cells.length,
        extraHeight: extra === undefined ? 0 : height(extra) + rowGap,
        cellChromeWidth,
        cellMinWidth,
        cellComfortWidth: labelEm * CELL_COMFORT_EM,
        cellChromeHeight,
        aspect,
      });
      apply(frame.width, frame.perLine, frame.cellWidth);
    }
  }
  // A resize (a window drag, fullscreen) sizes the frames for the new room.
  doc.defaultView?.addEventListener("resize", () => {
    if (!panel.hidden && shapes !== null) layoutPictures();
  });

  // The countdown in whole seconds, ticked by the page clock from the
  // moment a phase was armed (a new `armId` restarts it).
  let shownArm = -1;
  let armedAt = 0;
  let ticker: ReturnType<typeof setInterval> | null = null;
  function stopTicker(): void {
    if (ticker !== null) clearInterval(ticker);
    ticker = null;
  }
  function renderAuto(choice: ChoiceView): void {
    const pick = choice.autoPick;
    if (pick === undefined) {
      stopTicker();
      shownArm = -1;
      auto.hidden = true;
      return;
    }
    auto.hidden = false; // before the bar restarts (see render below)
    if (pick.armId !== shownArm) {
      shownArm = pick.armId;
      armedAt = performance.now();
      // Restart the bar: full, then drain over the phase (a picked phase
      // shows it empty).
      autoFill.style.transition = "none";
      autoFill.style.width = pick.picked ? "0%" : "100%";
      void autoFill.offsetWidth;
      if (!pick.picked) {
        autoFill.style.transition = `width ${pick.ms}ms linear`;
        autoFill.style.width = "0%";
      }
    }
    const update = () => {
      const left = Math.max(0, pick.ms - (performance.now() - armedAt));
      autoText.textContent = autoPickStatus(
        pick,
        autoPickSeconds(pick.picked, left),
      );
    };
    update();
    stopTicker();
    if (!pick.picked) ticker = setInterval(update, 200);
  }

  // The view on show, drawn again in a new UI language.
  let shown: ChoiceView | null = null;

  function close(): void {
    shown = null;
    clearPictureLayout();
    stopTicker();
    shownArm = -1;
    cursor = null;
    shownDecision = null;
    scrolledPick = null;
    panel.hidden = true;
  }

  const overlay: ChoiceOverlay = {
    isOpen() {
      return !panel.hidden;
    },
    render(choice: ChoiceView) {
      shown = choice;
      const opening = panel.hidden || shownDecision !== choice.decisionId;
      if (opening) {
        cursor = null;
        scrolledPick = null;
        shownDecision = choice.decisionId;
      }
      // Game text: its tags read (docs/plan.md Phase 57 item 2).
      drawTagged(prompt, choice.prompt);
      const shownWords = words?.();
      if (shownWords !== undefined) {
        markLanguage(
          prompt,
          shownWords.prompt(choice.decisionId, choice.prompt).lang,
        );
      }
      // The `0` hint follows the row: shown only when `continueOption`
      // is set, so the panel never promises a return it does not offer.
      hint.textContent = choiceHint(choice);
      // Pictures on choice rows (Phase 61 item 7; Phase 63 item 12d): the
      // panel's look, and the pictures this decision is laid out by.
      const pictured = choicePictured(choice);
      const picture: PictureResolver = pictures?.() ?? ((path) => path);
      const rowModels = choiceRows(choice);
      panel.classList.toggle("choice-pictured", pictured);
      if (pictured) {
        const srcs = rowModels
          .filter((row) => row.kind === "route")
          .map((row) => (row.picture === null ? null : picture(row.picture)));
        const key = `${choice.decisionId}\n${srcs.join("\n")}`;
        if (key !== pictureKey) {
          clearPictureLayout();
          pictureKey = key;
          pictureSrcs = srcs;
        }
      } else {
        clearPictureLayout();
      }
      const rows = rowModels.map((row) => {
        const line = doc.createElement("button");
        line.className = "choice-row";
        line.type = "button";
        if (row.pick === "next") {
          line.classList.add("choice-next");
          line.setAttribute("data-choice-next", "");
        } else if (row.pick === "picked") {
          line.classList.add("choice-picked");
          line.setAttribute("data-choice-picked", "");
        }
        if (row.kind === "continue") {
          line.classList.add("choice-continue");
          line.setAttribute("data-choice-continue", "");
        } else {
          line.setAttribute("data-choice-idx", String(row.routeIdx));
        }
        const number = doc.createElement("span");
        number.className = "choice-num";
        number.textContent = String(row.number);
        const label = doc.createElement("span");
        label.className = "choice-label";
        if (row.kind === "route") drawTagged(label, row.label);
        else label.textContent = row.label;
        if (shownWords !== undefined && row.kind === "route") {
          const route = choice.routes[row.routeIdx];
          if (route !== undefined) {
            markLanguage(
              label,
              shownWords.label(choice.decisionId, route.id, row.label).lang,
            );
          }
        }
        if (pictured) {
          // Every row keeps the column (an empty one on a plain row and the
          // return row), so the labels line up.
          const frame = doc.createElement("span");
          frame.className = "choice-picture";
          if (row.picture === null) {
            frame.classList.add("choice-picture-none");
          } else {
            const img = doc.createElement("img");
            const src = picture(row.picture);
            img.alt = ""; // the label beside it says what the row is
            img.draggable = false;
            img.decoding = "async";
            // Its size tells the layout; a failed one leaves its frame
            // empty, the frame's ground standing in for it.
            const settled = (): void => {
              noteSize(src, img);
              frame.classList.toggle(
                "choice-picture-failed",
                sizes.get(src) === null,
              );
              if (shapes === null && pictureSrcs.includes(src)) {
                if (picturesKnown()) settlePictures();
              }
            };
            img.addEventListener("load", settled);
            img.addEventListener("error", settled);
            img.src = src;
            if (img.complete) noteSize(src, img);
            if (sizes.get(src) === null) {
              frame.classList.add("choice-picture-failed");
            }
            frame.appendChild(img);
          }
          line.append(number, frame, label);
        } else {
          line.append(number, label);
        }
        if (row.seen) {
          const marker = doc.createElement("span");
          marker.className = "choice-seen";
          marker.textContent = seenMarker();
          line.appendChild(marker);
        }
        return line;
      });
      list.replaceChildren(...rows);
      if (cursor !== null && cursor >= rows.length) cursor = null;
      drawCursor();
      // Shown first: a bar transition started under `display: none` never
      // runs, and nothing hidden has a box to scroll to.
      panel.hidden = false;
      renderAuto(choice);
      // The pictures' layout, once the shapes are known: until then the
      // panel is drawn but not seen, so it never jumps from one layout to
      // the other.
      if (pictured) {
        if (shapes !== null) layoutPictures();
        else if (picturesKnown()) settlePictures();
        else {
          panel.classList.add("choice-pending");
          if (waitTimer === null) {
            waitTimer = setTimeout(settlePictures, PICTURE_WAIT_MS);
          }
        }
      }
      if (opening) list.scrollTop = 0;
      const pickRow = rows.find(
        (row) =>
          row.hasAttribute("data-choice-next") ||
          row.hasAttribute("data-choice-picked"),
      );
      const pickKey =
        pickRow === undefined
          ? null
          : `${choice.decisionId}:${pickRow.getAttribute("data-choice-idx") ?? ""}`;
      if (pickRow !== undefined && pickKey !== scrolledPick) revealRow(pickRow);
      scrolledPick = pickKey;
    },
    close,
    moveCursor(direction) {
      if (panel.hidden) return;
      const rows = rowElements();
      cursor = moveCursor(cursor, rows.length, direction);
      drawCursor();
      if (cursor !== null) revealRow(rows[cursor]);
    },
    moveSideways(key) {
      if (panel.hidden) return;
      const rtl = getComputedStyle(list).direction === "rtl";
      const step = sidewaysStep(layoutShown, key, rtl);
      if (step !== null) overlay.moveCursor(step);
    },
    pickCursor() {
      if (panel.hidden || cursor === null) return false;
      const row = rowElements()[cursor];
      if (row === undefined) return false;
      answer(row);
      return true;
    },
    ownsWheel(target) {
      if (panel.hidden) return false;
      if (list.scrollHeight <= list.clientHeight) return false;
      return target instanceof Node && list.contains(target);
    },
  };
  // A new UI language redraws the open decision's words in it.
  localized(() => {
    if (shown !== null && !panel.hidden) overlay.render(shown);
  });
  return overlay;
}
