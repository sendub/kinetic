// Mask and tile transitions (docs/content-format.md, "Transitions";
// docs/plan.md Phase 65 item 11b): Ren'Py's `ImageDissolve` (a mask
// picture's shades bring the new picture in, white first), its `squares`
// and `blinds` (an `ImageDissolve` of a tiled mask) and `Pixellate` (the
// old picture coarsens in steps, then the new one sharpens back).
//
// Pure maths first, so the rules are unit-tested without a DOM: a mask's
// share of the new picture at a moment (`maskAlpha`, Ren'Py's
// `renpy.imagedissolve` shader), the tiles the player makes for `squares`
// and `blinds` (`patternValue`), the canvas operations that make that
// share from the mask without reading a pixel back (`maskOps`), and which
// picture a pixellation shows how coarse (`pixellateAt`). Then the run
// (`startCanvasStep`), drawn on canvases laid over the stage while the
// incoming picture stays on the page, live (a video plays, motion runs):
//
// - A mask kind lays two canvases over the incoming picture: the first
//   holds the share `a` as grey and multiplies the picture under it (the
//   new picture times `a`), the second holds the old picture times
//   `1 - a` and adds itself (`plus-lighter`), so the stage shows
//   `new * a + old * (1 - a)`, Ren'Py's `mix(old, new, a)`. The share is
//   made from the mask with compositing operations alone (difference,
//   lighter), never `getImageData`, so a mask from a `file://` folder,
//   which Chrome treats as another origin, still draws.
// - A pixellation lays one opaque canvas over both pictures and draws the
//   old picture, then the new, scaled down to one pixel per block and back
//   up unsmoothed.
//
// A Web Animation on the first canvas is the run's clock (its
// `currentTime` read each frame), so pausing the stage's animations holds
// a mask transition too, as it holds every other kind.

import type { TransitionBox } from "./transition";

/** Ren'Py's tiles for `squares` and `blinds` are 50 pixels square. */
export const MASK_TILE = 50;
/** Ren'Py's `ImageDissolve` default ramp. */
export const DEFAULT_RAMP = 8;
/** The longest ramp the validator allows: the mask's 256 shades. */
export const MAX_RAMP = 256;
/** The most steps a pixellation takes each way. */
export const MAX_PIXELLATE_STEPS = 16;

/** The player's tiled masks. */
export type MaskPattern = "squares" | "blinds";

const clamp01 = (v: number): number => Math.min(1, Math.max(0, v));

/**
 * The share of the new picture (0 to 1) at a pixel whose mask shade is
 * `shade` (0 black to 1 white), `complete` (0 to 1) of the way through:
 * Ren'Py's `ImageDissolve` shader, `clamp((shade + offset) * 256 / ramp)`
 * with the offset going from -1 to `ramp / 256` evenly. White comes in
 * first, black last (first with `reverse`), and a pixel takes `ramp`
 * shades' worth of the time to come in.
 */
export function maskAlpha(
  shade: number,
  complete: number,
  ramp: number,
  reverse: boolean,
): number {
  const r = ramp / 256;
  const m = reverse ? 1 - shade : shade;
  return clamp01((m + maskOffset(complete, ramp)) / r);
}

/** The offset added to every shade `complete` of the way through. */
export function maskOffset(complete: number, ramp: number): number {
  return -1 + (1 + ramp / 256) * clamp01(complete);
}

/**
 * The shade (0 to 1) of the player's tile for `pattern` at stage pixel
 * (`x`, `y`), the tiles `tile` stage pixels square from the stage's
 * top-left corner, as Ren'Py's `squarestile.png` and `blindstile.png`
 * shade theirs: `squares` from black at a tile's top-left corner to white
 * at its bottom-right, so each square fills from its bottom-right corner;
 * `blinds` from white at a tile's left edge to black at its right, so
 * each strip opens rightwards.
 */
export function patternValue(
  pattern: MaskPattern,
  x: number,
  y: number,
  tile: number,
): number {
  const xm = ((x % tile) + tile) % tile;
  const ym = ((y % tile) + tile) % tile;
  if (pattern === "blinds") return clamp01(1 - (xm + 0.5) / tile);
  return tile <= 1 ? 1 : clamp01((xm + ym) / (2 * (tile - 1)));
}

/**
 * One canvas operation of `maskOps`, on a grey canvas: `invert` draws
 * white over it with `difference` (v -> 1 - v), `add` draws grey `grey`
 * over it with `lighter` (v -> min(1, v + grey)), `scale` draws the canvas
 * over itself with `lighter` at alpha `by - 1` (v -> min(1, v * by), `by`
 * at most 2).
 */
export type MaskOp =
  | { readonly op: "invert" }
  | { readonly op: "add"; readonly grey: number }
  | { readonly op: "scale"; readonly by: number };

/**
 * The operations that turn a grey canvas of the mask's shades into the
 * new picture's share `complete` of the way through (`maskAlpha`), with
 * no pixel read back: invert for `reverse`; add the offset when it is
 * above 0, or subtract it as `1 - min(1, (1 - v) + k)`; then multiply by
 * `256 / ramp` in doublings. Every step clamps to 0 to 1 as the shader
 * does.
 */
export function maskOps(
  complete: number,
  ramp: number,
  reverse: boolean,
): MaskOp[] {
  const ops: MaskOp[] = [];
  if (reverse) ops.push({ op: "invert" });
  const offset = maskOffset(complete, ramp);
  if (offset < 0) {
    ops.push({ op: "invert" }, { op: "add", grey: -offset }, { op: "invert" });
  } else if (offset > 0) {
    ops.push({ op: "add", grey: offset });
  }
  let factor = 256 / ramp;
  while (factor > 1 + 1e-9) {
    const by = Math.min(2, factor);
    ops.push({ op: "scale", by });
    factor /= by;
  }
  return ops;
}

/**
 * What a pixellation over `ms` in `steps` steps each way shows `t` ms in,
 * as Ren'Py's `Pixellate`: the old picture in blocks of 2, 4, ... 2^steps
 * stage pixels, each for `ms / (2 * steps)`, then the new one in blocks
 * of 2^steps down to 2; null from `ms` on (the new picture whole).
 */
export function pixellateAt(
  t: number,
  ms: number,
  steps: number,
): { readonly picture: "old" | "new"; readonly block: number } | null {
  if (!(t < ms)) return null;
  const quantum = ms / (2 * steps);
  let step = Math.floor(Math.max(0, t) / quantum) + 1;
  let picture: "old" | "new" = "old";
  if (step > steps) {
    step = Math.max(1, 2 * steps - step + 1);
    picture = "new";
  }
  return { picture, block: 2 ** step };
}

// --- the run ---------------------------------------------------------------

/** A rectangle in CSS pixels. */
interface Rect {
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

/**
 * A picture a canvas transition draws: its own pixel size (a layered
 * stack's is the manifest's) and how to paint it filling a rectangle of a
 * canvas; `paint` paints nothing while it has nothing to paint (a picture
 * not decoded yet).
 */
export interface Painter {
  readonly width: number;
  readonly height: number;
  paint(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    w: number,
    h: number,
  ): void;
}

/** A canvas step as transitionPlan hands it to the visual layer. */
export type CanvasStep =
  | {
      readonly kind: "mask";
      readonly ms: number;
      /** A mask picture's path, or one of the player's tiles. */
      readonly mask:
        | { readonly file: string }
        | { readonly pattern: MaskPattern; readonly tile: number };
      readonly ramp: number;
      readonly reverse: boolean;
    }
  | { readonly kind: "pixellate"; readonly ms: number; readonly steps: number };

export interface CanvasRunInput {
  readonly doc: Document;
  /** The stage element: the canvases go in it, over both pictures. */
  readonly stage: HTMLElement;
  readonly box: TransitionBox;
  readonly step: CanvasStep;
  /** The manifest's width x height: what a tile's stage pixels count in. */
  readonly stageSize: { readonly width: number; readonly height: number };
  /** The picture going out, or null for none (black). */
  readonly old: Painter | null;
  /** The picture coming in (a pixellation draws it). */
  readonly incoming: Painter | null;
  /** A mask picture, decoded; required for a mask with a `file`. */
  readonly maskImage: CanvasImageSource | null;
}

export interface CanvasRun {
  readonly elements: readonly HTMLElement[];
  /** The clock: pausing it holds the drawing where it is. */
  readonly animation: Animation;
  /** Ends the run: its canvases go and the stage is as it was. */
  stop(): void;
}

/** The most pixels a run's canvases hold (2560 x 1440). */
const MAX_BACKING_PIXELS = 2560 * 1440;

/**
 * The canvas pixels per CSS pixel for a box `width` x `height`: the
 * screen's density up to 2, less where the canvas would hold more than
 * MAX_BACKING_PIXELS.
 */
export function backingScale(
  width: number,
  height: number,
  density: number,
): number {
  const wanted = Math.min(
    2,
    Number.isFinite(density) && density > 0 ? density : 1,
  );
  const area = Math.max(1, width * height);
  return Math.min(wanted, Math.sqrt(MAX_BACKING_PIXELS / area));
}

/** Whether this browser can draw a canvas step at all. */
export function canDrawCanvasSteps(doc: Document, kind: CanvasStep["kind"]) {
  const css = doc.defaultView?.CSS;
  if (
    kind === "mask" &&
    (css === undefined ||
      typeof css.supports !== "function" ||
      !css.supports("mix-blend-mode", "plus-lighter"))
  ) {
    return false;
  }
  try {
    const canvas = doc.createElement("canvas");
    return (
      typeof canvas.getContext === "function" &&
      canvas.getContext("2d") !== null &&
      typeof canvas.animate === "function"
    );
  } catch {
    return false;
  }
}

/** The picture's rectangle in the box: its own aspect contain-fitted. */
function fitRect(painter: Painter, box: TransitionBox): Rect {
  const scale = Math.min(
    box.width / painter.width,
    box.height / painter.height,
  );
  const width = painter.width * scale;
  const height = painter.height * scale;
  return {
    x: (box.width - width) / 2,
    y: (box.height - height) / 2,
    width,
    height,
  };
}

const grey = (v: number): string => {
  const c = Math.round(clamp01(v) * 255);
  return `rgb(${c}, ${c}, ${c})`;
};

/** The player's tile for `pattern`, `size` pixels square, as a canvas. */
function tileCanvas(
  doc: Document,
  pattern: MaskPattern,
  size: number,
): HTMLCanvasElement | null {
  const canvas = doc.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx === null) return null;
  const image = ctx.createImageData(size, size);
  const data = image.data;
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const v = Math.round(patternValue(pattern, x, y, size) * 255);
      const i = (y * size + x) * 4;
      data[i] = v;
      data[i + 1] = v;
      data[i + 2] = v;
      data[i + 3] = 255;
    }
  }
  ctx.putImageData(image, 0, 0);
  return canvas;
}

/**
 * Starts `input.step` over the stage, or returns null when it cannot be
 * drawn (no canvas, no `plus-lighter`, a mask picture not decoded): the
 * caller cuts.
 */
export function startCanvasStep(input: CanvasRunInput): CanvasRun | null {
  const { doc, stage, box, step } = input;
  if (!canDrawCanvasSteps(doc, step.kind)) return null;
  if (box.width <= 0 || box.height <= 0) return null;
  const scale = backingScale(
    box.width,
    box.height,
    doc.defaultView?.devicePixelRatio ?? 1,
  );
  const bw = Math.max(1, Math.round(box.width * scale));
  const bh = Math.max(1, Math.round(box.height * scale));
  const canvas = (onStage: boolean): HTMLCanvasElement => {
    const c = doc.createElement("canvas");
    c.width = bw;
    c.height = bh;
    if (onStage) {
      c.className = "visual-mask";
      c.style.position = "absolute";
      c.style.left = "0";
      c.style.top = "0";
      c.style.width = `${box.width}px`;
      c.style.height = `${box.height}px`;
      c.style.zIndex = "2";
      c.style.pointerEvents = "none";
    }
    return c;
  };
  const scaled = (r: Rect): Rect => ({
    x: r.x * scale,
    y: r.y * scale,
    width: r.width * scale,
    height: r.height * scale,
  });
  const paintInto = (
    ctx: CanvasRenderingContext2D,
    painter: Painter | null,
  ): void => {
    ctx.fillStyle = "#000";
    ctx.fillRect(0, 0, bw, bh);
    if (painter === null) return;
    const r = scaled(fitRect(painter, box));
    try {
      painter.paint(ctx, r.x, r.y, r.width, r.height);
    } catch {
      // A picture the canvas cannot take: black, as nothing.
    }
  };
  const drawn = step.kind === "mask" ? maskRun(input) : pixelRun();
  if (drawn === null) return null;
  const { elements, draw } = drawn;
  for (const el of elements) stage.append(el);
  // The run's clock, on the first canvas: a no-op keyframe pair.
  const animation = elements[0].animate([{ opacity: 1 }, { opacity: 1 }], {
    duration: step.ms,
    fill: "forwards",
  });
  animation.id = "kinetic-canvas-step";
  let frame: number | null = null;
  let last = Number.NaN;
  let done = false;
  const view = doc.defaultView;
  const tick = (): void => {
    frame = null;
    if (done) return;
    const t = Number(animation.currentTime ?? 0);
    if (t >= step.ms || animation.playState === "finished") {
      for (const el of elements) el.style.display = "none";
      return;
    }
    if (t !== last) {
      last = t;
      draw(t);
    }
    frame = view?.requestAnimationFrame(tick) ?? null;
  };
  draw(0);
  last = 0;
  frame = view?.requestAnimationFrame(tick) ?? null;
  return {
    elements,
    animation,
    stop() {
      done = true;
      if (frame !== null) view?.cancelAnimationFrame(frame);
      frame = null;
      animation.cancel();
      for (const el of elements) el.remove();
      drawn.stop();
    },
  };

  function maskRun(
    run: CanvasRunInput,
  ): { elements: HTMLElement[]; draw(t: number): void; stop(): void } | null {
    if (step.kind !== "mask") return null;
    const shares = canvas(true);
    const old = canvas(true);
    const oldPicture = canvas(false);
    const shades = canvas(false);
    const sharesCtx = shares.getContext("2d");
    const oldCtx = old.getContext("2d");
    const pictureCtx = oldPicture.getContext("2d");
    const shadesCtx = shades.getContext("2d");
    if (
      sharesCtx === null ||
      oldCtx === null ||
      pictureCtx === null ||
      shadesCtx === null
    ) {
      return null;
    }
    paintInto(pictureCtx, run.old);
    // The mask's shades over the incoming picture's stage, white (the new
    // picture) around it.
    const area = scaled(box.stage);
    shadesCtx.fillStyle = "#fff";
    shadesCtx.fillRect(0, 0, bw, bh);
    shadesCtx.fillStyle = "#000";
    shadesCtx.fillRect(area.x, area.y, area.width, area.height);
    if ("file" in step.mask) {
      if (run.maskImage === null) return null;
      try {
        shadesCtx.drawImage(
          run.maskImage,
          area.x,
          area.y,
          area.width,
          area.height,
        );
      } catch {
        return null;
      }
    } else {
      const perStage = area.width / Math.max(1, run.stageSize.width);
      const size = Math.max(2, Math.round(step.mask.tile));
      const tile = tileCanvas(doc, step.mask.pattern, size);
      const pattern = tile && shadesCtx.createPattern(tile, "repeat");
      if (!pattern) return null;
      shadesCtx.save();
      shadesCtx.beginPath();
      shadesCtx.rect(area.x, area.y, area.width, area.height);
      shadesCtx.clip();
      shadesCtx.translate(area.x, area.y);
      const k = (perStage * step.mask.tile) / size;
      shadesCtx.scale(k, k);
      shadesCtx.fillStyle = pattern;
      shadesCtx.fillRect(0, 0, area.width / k + size, area.height / k + size);
      shadesCtx.restore();
    }
    shares.style.mixBlendMode = "multiply";
    old.style.mixBlendMode = "plus-lighter";
    // The multiply needs an opaque backdrop: black, as the stage shows.
    const background = stage.style.backgroundColor;
    stage.style.backgroundColor = "#000";
    const { ramp, reverse, ms } = step;
    const draw = (t: number): void => {
      const ctx = sharesCtx;
      ctx.save();
      ctx.globalCompositeOperation = "copy";
      ctx.globalAlpha = 1;
      ctx.drawImage(shades, 0, 0);
      ctx.beginPath();
      ctx.rect(area.x, area.y, area.width, area.height);
      ctx.clip();
      for (const op of maskOps(t / ms, ramp, reverse)) apply(op);
      ctx.restore();
      function apply(op: MaskOp): void {
        if (op.op === "invert") {
          ctx.globalCompositeOperation = "difference";
          ctx.globalAlpha = 1;
          ctx.fillStyle = "#fff";
          ctx.fillRect(0, 0, bw, bh);
        } else if (op.op === "add") {
          ctx.globalCompositeOperation = "lighter";
          ctx.globalAlpha = 1;
          ctx.fillStyle = grey(op.grey);
          ctx.fillRect(0, 0, bw, bh);
        } else {
          ctx.globalCompositeOperation = "lighter";
          ctx.globalAlpha = op.by - 1;
          ctx.drawImage(shares, 0, 0);
        }
      }
      // The old picture times 1 - a.
      oldCtx.save();
      oldCtx.globalCompositeOperation = "copy";
      oldCtx.drawImage(shares, 0, 0);
      oldCtx.globalCompositeOperation = "difference";
      oldCtx.fillStyle = "#fff";
      oldCtx.fillRect(0, 0, bw, bh);
      oldCtx.globalCompositeOperation = "multiply";
      oldCtx.drawImage(oldPicture, 0, 0);
      oldCtx.restore();
    };
    return {
      elements: [shares, old],
      draw,
      stop() {
        stage.style.backgroundColor = background;
      },
    };
  }

  function pixelRun(): {
    elements: HTMLElement[];
    draw(t: number): void;
    stop(): void;
  } | null {
    if (step.kind !== "pixellate") return null;
    const shown = canvas(true);
    const ctx = shown.getContext("2d");
    if (ctx === null) return null;
    // Each picture halved again and again, every pixel of a level the
    // mean of four of the level before (an exact half-size draw), as the
    // mipmaps Ren'Py's pixellation samples: level k holds one pixel per
    // block of 2^k.
    const levelsOf = (painter: Painter): HTMLCanvasElement[] | null => {
      const w = Math.max(1, Math.round(painter.width));
      const h = Math.max(1, Math.round(painter.height));
      // Halvings stay exact on a picture padded to a multiple of the
      // largest block that is not past it, its edges repeated into the
      // padding, so the last blocks are not darkened by nothing.
      const top = Math.min(step.steps, Math.ceil(Math.log2(Math.max(w, h))));
      const most = 2 ** Math.max(0, top);
      const picture = doc.createElement("canvas");
      picture.width = w;
      picture.height = h;
      const pictureCtx = picture.getContext("2d");
      const first = doc.createElement("canvas");
      first.width = Math.ceil(w / most) * most;
      first.height = Math.ceil(h / most) * most;
      const firstCtx = first.getContext("2d");
      if (pictureCtx === null || firstCtx === null) return null;
      try {
        painter.paint(pictureCtx, 0, 0, w, h);
      } catch {
        // Nothing to paint yet: transparent, so black.
      }
      firstCtx.imageSmoothingEnabled = false;
      firstCtx.drawImage(picture, 0, 0);
      const padW = first.width - w;
      const padH = first.height - h;
      if (padW > 0) {
        firstCtx.drawImage(picture, w - 1, 0, 1, h, w, 0, padW, h);
      }
      if (padH > 0) {
        firstCtx.drawImage(picture, 0, h - 1, w, 1, 0, h, w, padH);
      }
      if (padW > 0 && padH > 0) {
        firstCtx.drawImage(picture, w - 1, h - 1, 1, 1, w, h, padW, padH);
      }
      const levels = [first];
      for (let k = 1; k <= top; k += 1) {
        const prev = levels[k - 1];
        const next = doc.createElement("canvas");
        next.width = prev.width / 2;
        next.height = prev.height / 2;
        const nextCtx = next.getContext("2d");
        if (nextCtx === null) return null;
        nextCtx.imageSmoothingEnabled = true;
        nextCtx.drawImage(prev, 0, 0, next.width, next.height);
        levels.push(next);
      }
      return levels;
    };
    const oldLevels = input.old === null ? null : levelsOf(input.old);
    let newLevels: HTMLCanvasElement[] | null = null;
    let newAt = Number.NEGATIVE_INFINITY;
    let drawnKey = "";
    // The new picture is read again this often, so a video plays on under
    // its blocks; the old one is still.
    const NEW_EVERY_MS = 100;
    const draw = (t: number): void => {
      const at = pixellateAt(t, step.ms, step.steps);
      if (at === null) return;
      const painter = at.picture === "old" ? input.old : input.incoming;
      const key = `${at.picture}:${at.block}`;
      let levels = oldLevels;
      if (at.picture === "new") {
        const stale = newLevels === null || Math.abs(t - newAt) >= NEW_EVERY_MS;
        if (key === drawnKey && !stale) return;
        if (stale && painter !== null) {
          newLevels = levelsOf(painter);
          newAt = t;
        }
        levels = newLevels;
      } else if (key === drawnKey) {
        return;
      }
      drawnKey = key;
      ctx.save();
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = "#000";
      ctx.fillRect(0, 0, bw, bh);
      if (painter !== null && levels !== null) {
        const r = scaled(fitRect(painter, box));
        const k = Math.min(levels.length - 1, Math.log2(at.block));
        const level = levels[k];
        const block = 2 ** k;
        ctx.imageSmoothingEnabled = false;
        // Whole blocks: the last column and row may run past the picture,
        // so the drawing is clipped to its rectangle.
        ctx.beginPath();
        ctx.rect(r.x, r.y, r.width, r.height);
        ctx.clip();
        ctx.drawImage(
          level,
          r.x,
          r.y,
          (level.width * block * r.width) / painter.width,
          (level.height * block * r.height) / painter.height,
        );
      }
      ctx.restore();
    };
    return { elements: [shown], draw, stop() {} };
  }
}
