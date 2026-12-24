// Text boxes (docs/content-format.md, "Text boxes"; docs/plan.md Phase 64
// item 10). A manifest's optional `boxes` names areas of the stage, in the
// manifest's `width` x `height` coordinates as layered pictures' boxes
// are (render/layers.ts), where a line naming one with `box` is drawn in
// place of the usual band: a game's phone screen with its chat bubbles,
// Ren'Py's NVL page. To every other feature (the wheel, skip, auto-forward,
// saves, voice, translations) such a line is a plain line; only where and
// how it is drawn differ.
//
// A run is the consecutive lines of one box on the reader's own path: read
// back from the line on screen along the path the wheel walks
// (`Machine.pathBack`), to a line that starts a new run (`boxClear`), a
// line in another box or in the band, or the start. Items with no line
// (a bare picture) are passed over, and so are band lines in a box with
// `throughBand` (Ren'Py's NVL page, hidden for an ADV line and back with
// its earlier lines at the next NVL line). With `history` the run's lines are
// drawn oldest first, the newest at the bottom; the area clips what no
// longer fits off its top, as a phone does. Without it the newest alone.
//
// Each side's bubble is a picture drawn nine-slice, as Ren'Py's `Frame`:
// CSS `border-image` with the picture's border insets as its slice and the
// same numbers, in stage pixels, as its widths, so the corners keep their
// size and only the edges and middle stretch. Every length is in stage
// pixels, scaled with the stage (`stageLength`), so the text and bubbles
// keep their size against the art at any window size.
//
// The pure half (`usableBoxes`, `boxRun`, `lineLook`) is tested in node;
// `createBoxLayer` builds the DOM from it.

import type {
  BoxBubble,
  BoxInsets,
  CharacterStyle,
  Item,
  Manifest,
  TextBox,
} from "../machine/types";
import { createGameWords, type GameWords, markLanguage } from "./gamewords";
import { layerBox } from "./layers";
import { mediaPathError } from "./manifest";
import { speakerColorsFor } from "./overlay";
import { BASE_PICTURES, type PictureResolver } from "./pictures";
import { drawTagged, partShown } from "./tagged.ts";

/** The most lines a run holds: more than any box shows at once. */
export const MAX_RUN = 50;

/**
 * The most items a run's walk back looks at (lines and the bare items
 * between them), so a long stretch with no line costs no more than this.
 */
const MAX_WALK = 400;

/** A bubble the player can draw. */
export interface UsableBubble {
  readonly file: string;
  readonly border: BoxInsets;
  readonly padding: BoxInsets;
  readonly color?: string;
  readonly maxWidth?: number;
}

/** A text box with every default filled in (`usableBoxes`). */
export interface UsableBox {
  readonly name: string;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  readonly size: number;
  readonly color?: string;
  readonly nameColor?: string;
  readonly align: "left" | "center" | "right";
  readonly valign: "top" | "center" | "bottom";
  readonly names: boolean;
  readonly history: boolean;
  /** The most lines of a run drawn, the newest (`maxLines`, else MAX_RUN). */
  readonly maxLines: number;
  readonly gap: number;
  /** Room from the area's edges to its lines (zero when absent or unusable). */
  readonly padding: BoxInsets;
  readonly shade: number;
  /** What the shade covers: the box's area or the whole stage. */
  readonly shadeArea: "box" | "stage";
  /** Whether a run passes over band lines (`throughBand`). */
  readonly throughBand: boolean;
  readonly bubbles: { readonly in?: UsableBubble; readonly out?: UsableBubble };
}

const COLOR = /^#[0-9a-fA-F]{6}$/;

const finite = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);
const atLeast0 = (value: unknown): value is number =>
  finite(value) && value >= 0;
const above0 = (value: unknown): value is number => finite(value) && value > 0;
const color = (value: unknown): string | undefined =>
  typeof value === "string" && COLOR.test(value) ? value : undefined;

function usableInsets(value: unknown): BoxInsets | null {
  if (typeof value !== "object" || value === null) return null;
  const { left, top, right, bottom } = value as Partial<BoxInsets>;
  return atLeast0(left) && atLeast0(top) && atLeast0(right) && atLeast0(bottom)
    ? { left, top, right, bottom }
    : null;
}

function usableBubble(value: unknown): UsableBubble | undefined {
  if (typeof value !== "object" || value === null) return undefined;
  const bubble = value as Partial<BoxBubble>;
  if (typeof bubble.file !== "string" || mediaPathError(bubble.file) !== null)
    return undefined;
  const border = usableInsets(bubble.border);
  if (border === null) return undefined;
  const textColor = color(bubble.color);
  return {
    file: bubble.file,
    border,
    padding: usableInsets(bubble.padding) ?? border,
    ...(textColor === undefined ? {} : { color: textColor }),
    ...(above0(bubble.maxWidth) ? { maxWidth: bubble.maxWidth } : {}),
  };
}

const NO_INSETS: BoxInsets = { left: 0, top: 0, right: 0, bottom: 0 };

/**
 * A box's `padding` as drawn: its insets when they leave the area some
 * room both ways, else none.
 */
function usablePadding(
  value: unknown,
  width: number,
  height: number,
): BoxInsets {
  const insets = usableInsets(value);
  return insets !== null &&
    insets.left + insets.right < width &&
    insets.top + insets.bottom < height
    ? insets
    : NO_INSETS;
}

const oneOf = <T extends string>(
  value: unknown,
  choices: readonly T[],
  fallback: T,
): T => (choices.includes(value as T) ? (value as T) : fallback);

/**
 * The text box `value` as the player draws it, every default filled in,
 * or null when its area is unusable (then its lines show in the band). A
 * bad optional field plays as if absent; a bad bubble leaves its side
 * bare. `stageHeight` is the manifest's `height`, whose thirtieth is the
 * default text size.
 */
export function usableBox(
  name: string,
  value: unknown,
  stageHeight: number,
): UsableBox | null {
  if (typeof value !== "object" || value === null) return null;
  const box = value as Partial<TextBox>;
  if (
    !finite(box.x) ||
    !finite(box.y) ||
    !above0(box.width) ||
    !above0(box.height)
  )
    return null;
  const size = above0(box.size) ? box.size : stageHeight / 30;
  const bubbles = (
    typeof box.bubbles === "object" && box.bubbles !== null ? box.bubbles : {}
  ) as { in?: unknown; out?: unknown };
  const sideIn = usableBubble(bubbles.in);
  const sideOut = usableBubble(bubbles.out);
  const textColor = color(box.color);
  const nameColor = color(box.nameColor);
  return {
    name,
    x: box.x,
    y: box.y,
    width: box.width,
    height: box.height,
    size,
    ...(textColor === undefined ? {} : { color: textColor }),
    ...(nameColor === undefined ? {} : { nameColor }),
    align: oneOf(box.align, ["left", "center", "right"] as const, "left"),
    valign: oneOf(box.valign, ["top", "center", "bottom"] as const, "bottom"),
    names: box.names !== false,
    history: box.history === true,
    maxLines:
      Number.isInteger(box.maxLines) && (box.maxLines as number) >= 1
        ? Math.min(box.maxLines as number, MAX_RUN)
        : MAX_RUN,
    gap: atLeast0(box.gap) ? box.gap : size / 2,
    padding: usablePadding(box.padding, box.width, box.height),
    shade: finite(box.shade) ? Math.min(1, Math.max(0, box.shade)) : 0,
    shadeArea: oneOf(box.shadeArea, ["box", "stage"] as const, "box"),
    throughBand: box.throughBand === true,
    bubbles: {
      ...(sideIn === undefined ? {} : { in: sideIn }),
      ...(sideOut === undefined ? {} : { out: sideOut }),
    },
  };
}

/** The manifest's usable text boxes by name (own entries only). */
export function usableBoxes(
  manifest: Pick<Manifest, "boxes" | "height">,
): ReadonlyMap<string, UsableBox> {
  const table: unknown = manifest.boxes;
  const boxes = new Map<string, UsableBox>();
  if (typeof table !== "object" || table === null || Array.isArray(table))
    return boxes;
  for (const [name, value] of Object.entries(table)) {
    const box = usableBox(name, value, manifest.height);
    if (box !== null) boxes.set(name, box);
  }
  return boxes;
}

/** Whether `item` has a line to draw (a non-empty `text`). */
function hasLine(item: Item | undefined): boolean {
  return typeof item?.text === "string" && item.text.trim() !== "";
}

/**
 * The name of the box `item`'s line is drawn in, or null for the band: an
 * item with a line whose `box` names a usable box.
 */
export function boxNameOf(
  item: Item | undefined,
  boxes: ReadonlyMap<string, UsableBox>,
): string | null {
  if (!hasLine(item)) return null;
  const name: unknown = item?.box;
  return typeof name === "string" && boxes.has(name) ? name : null;
}

/** The side `item`'s line is drawn on: `out`, else `in`. */
export function sideOf(item: Item | undefined): "in" | "out" {
  return item?.side === "out" ? "out" : "in";
}

/**
 * The run item `index` ends (docs/content-format.md, "Text boxes"): the
 * indexes of its box's lines on the reader's path, oldest first, `index`
 * last; just `[index]` for a box without `history`; empty when item
 * `index`'s line is not in a box. `back(i)` is the item before item `i`
 * on the reader's path, -1 at the start (`Machine.pathBack`). The walk
 * stops at a line that starts a new run (which is kept), a line in
 * another box or in the band, the start, `limit` lines or the box's
 * `maxLines` (as Ren'Py's `config.nvl_list_length`), or a step that
 * comes back to an item already passed (a malformed table); items with no
 * line are passed over, and so are band lines in a box with
 * `throughBand` (Ren'Py's NVL page, back after an ADV line with its
 * earlier lines).
 */
export function boxRun(
  index: number,
  items: readonly Item[],
  boxes: ReadonlyMap<string, UsableBox>,
  back: (index: number) => number,
  limit: number = MAX_RUN,
): number[] {
  const name = boxNameOf(items[index], boxes);
  if (name === null) return [];
  const run = [index];
  const box = boxes.get(name);
  if (box?.history !== true) return run;
  const most = Math.min(limit, box.maxLines);
  // An item the walk passes over: one with no line, or with `throughBand`
  // a line in the band.
  const passOver = (i: number): boolean =>
    !hasLine(items[i]) ||
    (box.throughBand && boxNameOf(items[i], boxes) === null);
  const passed = new Set([index]);
  let at = index;
  let steps = 0;
  while (run.length < most && items[at]?.boxClear !== true) {
    let before = back(at);
    while (
      before >= 0 &&
      !passed.has(before) &&
      passOver(before) &&
      steps < MAX_WALK
    ) {
      passed.add(before);
      steps += 1;
      before = back(before);
    }
    if (before < 0 || passed.has(before) || steps >= MAX_WALK) break;
    if (boxNameOf(items[before], boxes) !== name) break;
    passed.add(before);
    steps += 1;
    run.push(before);
    at = before;
  }
  return run.reverse();
}

/** How one line of a run is drawn (`lineLook`). */
export interface LineLook {
  readonly side: "in" | "out";
  /** The bubble behind it, or null for a bare line. */
  readonly bubble: UsableBubble | null;
  /** Where the line sits across the box: a flex `align-items`. */
  readonly place: "flex-start" | "center" | "flex-end";
  /** How its text is aligned. */
  readonly textAlign: "left" | "center" | "right";
  /** Its text colour; absent: the stylesheet's ink. */
  readonly textColor?: string;
  /** Its speaker's name colour; absent: the stylesheet's ink. */
  readonly nameColor?: string;
}

const MIRROR = { left: "right", center: "center", right: "left" } as const;
const PLACE = {
  left: "flex-start",
  center: "center",
  right: "flex-end",
} as const;

/**
 * How `item`'s line is drawn in `box`. A side with a bubble sits at the
 * box's left (`in`) or right (`out`) edge, its text aligned within it by
 * the box's `align`; a bare line sits and aligns by `align` on the `in`
 * side and by its mirror on the `out` side. The text is drawn in the
 * bubble's colour, else the box's, else the speaker's `textColor`; the
 * name in the speaker's `nameColor`, else the box's `nameColor`, else its
 * `color`, else the speaker's `textColor`.
 */
export function lineLook(
  item: Item | undefined,
  box: UsableBox,
  characters?: Readonly<Record<string, CharacterStyle>>,
): LineLook {
  const side = sideOf(item);
  const bubble = box.bubbles[side] ?? null;
  const speaker = speakerColorsFor(item, characters);
  const bare = side === "out" ? MIRROR[box.align] : box.align;
  const textColor = bubble?.color ?? box.color ?? speaker.text;
  const nameColor = speaker.name ?? box.nameColor ?? box.color ?? speaker.text;
  return {
    side,
    bubble,
    place:
      bubble === null
        ? PLACE[bare]
        : side === "out"
          ? "flex-end"
          : "flex-start",
    textAlign: bubble === null ? bare : box.align,
    ...(textColor === undefined ? {} : { textColor }),
    ...(nameColor === undefined ? {} : { nameColor }),
  };
}

/**
 * Where `box`'s lines are drawn, in stage coordinates: its area inset by
 * its padding.
 */
export function textArea(
  box: Pick<UsableBox, "x" | "y" | "width" | "height" | "padding">,
): { x: number; y: number; width: number; height: number } {
  const { left, top, right, bottom } = box.padding;
  return {
    x: box.x + left,
    y: box.y + top,
    width: box.width - left - right,
    height: box.height - top - bottom,
  };
}

/**
 * A length of `n` stage pixels as CSS, scaled with the stage: `100cqw` is
 * the fitted stage's width (`.box-stage` is the size container), so a
 * stage pixel is `100cqw / stageWidth`.
 */
export function stageLength(n: number, stageWidth: number): string {
  return `calc(${n} * 100cqw / ${stageWidth})`;
}

/** Four stage-pixel insets as one CSS shorthand (top right bottom left). */
function insetsCss(insets: BoxInsets, stageWidth: number): string {
  return [insets.top, insets.right, insets.bottom, insets.left]
    .map((n) => stageLength(n, stageWidth))
    .join(" ");
}

/** A bubble's nine-slice frame as inline style properties. */
export function frameStyle(
  bubble: UsableBubble,
  stageWidth: number,
  picture: PictureResolver = BASE_PICTURES,
): Record<string, string> {
  const { top, right, bottom, left } = bubble.border;
  return {
    borderStyle: "solid",
    borderColor: "transparent",
    borderWidth: insetsCss(bubble.border, stageWidth),
    // The path obeys the media path rules (no quotes, spaces or
    // backslashes), so it needs no escaping inside the string.
    borderImageSource: `url("${picture(bubble.file)}")`,
    borderImageSlice: `${top} ${right} ${bottom} ${left} fill`,
    borderImageWidth: "1",
    borderImageRepeat: "stretch",
  };
}

/** The shown line, the `h` toggle and the language's pictures. */
export interface BoxLayer {
  /**
   * Draw the run `run` (item indexes, oldest first, from `boxRun`) in its
   * box, in `words`' language; an empty run draws nothing. With `part`,
   * only that part of the newest line is seen (`MachineState.part`,
   * render/tagged.ts); the older lines stay whole.
   */
  update(run: readonly number[], words?: GameWords, part?: number): void;
  /** Hide or show the box (the `h` toggle, a choice, a skip burst). */
  setHidden(hidden: boolean): void;
  /** A new language's pictures: the bubbles drawn again in them. */
  setPictures(pictures: PictureResolver): void;
  /** Where the lines drawn are in the window, as the box clips them. */
  linesOnScreen(): {
    left: number;
    right: number;
    top: number;
    bottom: number;
  }[];
}

/** The manifest's own words, in English, for a caller that gives none. */
const BASE_WORDS = createGameWords({}, null);

/**
 * The text box layer in `root` (`#boxes`): a stage box contain-fitted as
 * a layered picture's is, holding the area of the box a run is drawn in.
 * `boxes` is `usableBoxes(manifest)`.
 */
export function createBoxLayer(
  root: HTMLElement,
  manifest: Pick<Manifest, "items" | "width" | "height" | "characters">,
  boxes: ReadonlyMap<string, UsableBox>,
  initialPictures: PictureResolver = BASE_PICTURES,
): BoxLayer {
  const doc = root.ownerDocument;
  const stageWidth = manifest.width;
  const stageHeight = manifest.height;
  const stage = doc.createElement("div");
  stage.className = "box-stage";
  // The fit rule of index.html's `.visual-layers` (render/fit.ts
  // `layerRect`), the manifest's aspect inline.
  stage.style.width = `min(100cqw, calc(100cqh * ${stageWidth} / ${stageHeight}))`;
  stage.style.height = `min(100cqh, calc(100cqw * ${stageHeight} / ${stageWidth}))`;
  root.replaceChildren(stage);
  root.hidden = true;

  let pictures = initialPictures;
  let run: readonly number[] = [];
  let words = BASE_WORDS;
  let part: number | undefined;
  let hidden = false;
  let drawn = false;
  let area: HTMLElement | null = null;
  let lines: readonly HTMLElement[] = [];
  // The bubble pictures, loaded once so a first bubble paints whole.
  const warmed: HTMLImageElement[] = [];
  function warm(): void {
    warmed.length = 0;
    const files = new Set<string>();
    for (const box of boxes.values())
      for (const bubble of [box.bubbles.in, box.bubbles.out])
        if (bubble !== undefined) files.add(pictures(bubble.file));
    const View = doc.defaultView?.Image;
    if (View === undefined) return;
    for (const file of files) {
      const img = new View();
      img.src = file;
      warmed.push(img);
    }
  }
  warm();

  function drawLine(item: Item, box: UsableBox, newest: boolean): HTMLElement {
    const look = lineLook(item, box, manifest.characters);
    const line = doc.createElement("div");
    line.className = "box-line";
    line.setAttribute("data-side", look.side);
    line.setAttribute(
      "data-mode",
      item.thought === true ? "thought" : "speech",
    );
    if (newest) line.setAttribute("data-newest", "");
    line.style.alignItems = look.place;
    line.style.textAlign = look.textAlign;
    const speaker = item.speaker;
    if (box.names && speaker) {
      const shownName = words.speaker(speaker);
      const name = doc.createElement("p");
      name.className = "box-speaker";
      name.textContent = shownName.text;
      markLanguage(name, shownName.lang);
      name.style.fontSize = stageLength(box.size * 0.75, stageWidth);
      name.style.color = look.nameColor ?? "";
      if (look.bubble !== null) {
        // The name lines up with the bubble's text, not its frame.
        const pad =
          look.side === "out"
            ? look.bubble.padding.right
            : look.bubble.padding.left;
        if (look.side === "out")
          name.style.paddingRight = stageLength(pad, stageWidth);
        else name.style.paddingLeft = stageLength(pad, stageWidth);
      }
      line.append(name);
    }
    const shown = words.itemText(item);
    const text = doc.createElement("p");
    text.className = "box-text";
    const written = shown?.text ?? "";
    drawTagged(text, written, newest ? partShown(written, part) : undefined);
    markLanguage(text, shown?.lang ?? words.base);
    text.style.color = look.textColor ?? "";
    if (look.bubble === null) {
      line.append(text);
      return line;
    }
    const bubble = doc.createElement("div");
    bubble.className = "box-bubble";
    bubble.style.padding = insetsCss(look.bubble.padding, stageWidth);
    bubble.style.maxWidth =
      look.bubble.maxWidth === undefined
        ? "80%"
        : `min(100%, ${stageLength(look.bubble.maxWidth, stageWidth)})`;
    const frame = doc.createElement("div");
    frame.className = "box-bubble-frame";
    frame.setAttribute("aria-hidden", "true");
    Object.assign(frame.style, frameStyle(look.bubble, stageWidth, pictures));
    bubble.append(frame, text);
    line.append(bubble);
    return line;
  }

  function draw(): void {
    const newest = manifest.items[run[run.length - 1] ?? -1];
    const name = typeof newest?.box === "string" ? newest.box : null;
    const box = name === null ? undefined : boxes.get(name);
    drawn = box !== undefined;
    root.hidden = hidden || !drawn;
    if (box === undefined) {
      stage.replaceChildren();
      area = null;
      return;
    }
    area = doc.createElement("div");
    area.id = "text-box";
    area.className = "text-box";
    area.setAttribute("data-box", box.name);
    area.setAttribute("data-valign", box.valign);
    // The lines' area: the box's, inset by its padding. It clips, so a run
    // too tall loses its oldest lines at the padding's edge, not the box's.
    const place = layerBox(textArea(box), stageWidth, stageHeight);
    area.style.left = `${place.left}%`;
    area.style.top = `${place.top}%`;
    area.style.width = `${place.width}%`;
    area.style.height = `${place.height}%`;
    area.style.fontSize = stageLength(box.size, stageWidth);
    area.style.gap = stageLength(box.gap, stageWidth);
    lines = run.flatMap((index, k) => {
      const item = manifest.items[index];
      return item === undefined
        ? []
        : [drawLine(item, box, k === run.length - 1)];
    });
    // Spacers hold a run that fits to its `valign`; a run too tall has no
    // room to spare, so the area's `flex-end` keeps the newest line at the
    // bottom and clips the oldest off the top.
    const spacer = (): HTMLElement => {
      const el = doc.createElement("div");
      el.className = "box-spacer";
      return el;
    };
    const before = box.valign === "center" ? [spacer()] : [];
    const after = box.valign === "bottom" ? [] : [spacer()];
    area.replaceChildren(...before, ...lines, ...after);
    const shade = shadeElement(box);
    stage.replaceChildren(...(shade === null ? [] : [shade]), area);
  }

  /** The shade under the lines, over the box's area or the whole stage. */
  function shadeElement(box: UsableBox): HTMLElement | null {
    if (box.shade <= 0) return null;
    const shade = doc.createElement("div");
    shade.className = "box-shade";
    shade.setAttribute("data-area", box.shadeArea);
    const place =
      box.shadeArea === "stage"
        ? { left: 0, top: 0, width: 100, height: 100 }
        : layerBox(box, stageWidth, stageHeight);
    shade.style.left = `${place.left}%`;
    shade.style.top = `${place.top}%`;
    shade.style.width = `${place.width}%`;
    shade.style.height = `${place.height}%`;
    shade.style.background = `rgba(0, 0, 0, ${box.shade})`;
    return shade;
  }

  return {
    linesOnScreen() {
      if (root.hidden || area === null) return [];
      const seen = area.getBoundingClientRect();
      return lines.map((line) => {
        const { left, right, top, bottom } = line.getBoundingClientRect();
        return {
          left,
          right,
          top: Math.max(top, seen.top),
          bottom: Math.min(bottom, seen.bottom),
        };
      });
    },
    update(next, nextWords, shownPart) {
      run = next;
      words = nextWords ?? BASE_WORDS;
      part = shownPart;
      draw();
    },
    setHidden(next) {
      hidden = next;
      root.hidden = hidden || !drawn;
    },
    setPictures(next) {
      pictures = next;
      warm();
      draw();
    },
  };
}
