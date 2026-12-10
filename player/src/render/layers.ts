// Layered pictures (docs/content-format.md, "Layered pictures"; docs/plan.md
// Phase 64 item 8, Phase 65 item 2). An item's optional `layers` are
// pictures drawn in order over its picture: an image item's `file`, an
// animation's playing frames or a video as it plays (and the poster or
// held `lastFrame` standing for it). That picture fills the stage, a box
// the manifest's `width` x `height` fitted to the screen as any picture is
// (render/fit.ts), and each layer fills its own box, given in those stage
// coordinates. The stage clips what lies past its edge. Pure: the visual
// layer (render/visual.ts) draws with these, the preloader warms
// `layerFiles`, and the `b` capture and the bookmark stills paint the same
// stack (render/capture.ts, render/bookmarks.ts).

import type { Item, Layer } from "../machine/types";
import { mediaPathError } from "./manifest";
import {
  applyColor,
  itemMotion,
  layerMotion,
  type Pose,
  placement,
  STILL_POSE,
  sameMotion,
} from "./motion";
import { BASE_PICTURES, type PictureResolver } from "./pictures";

const finite = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

/**
 * How deep layers nest (docs/content-format.md, "Layered pictures"): an
 * item's own layers are depth 1; layers deeper than this are not drawn.
 */
export const MAX_LAYER_DEPTH = 4;

const isPath = (value: unknown): value is string =>
  typeof value === "string" && mediaPathError(value) === null;

/**
 * The frames an animated layer plays (docs/content-format.md, "Layered
 * pictures"; since 1.20.0): its `frames` when they are at least two good
 * paths with a pace (`frameSeconds` fitting them, or `fps` above 0); null
 * for a layer that is no animation the player can play.
 */
export function layerFrames(layer: Layer): readonly string[] | null {
  const frames: unknown = layer.frames;
  if (!Array.isArray(frames) || frames.length < 2 || !frames.every(isPath)) {
    return null;
  }
  const seconds: unknown = layer.frameSeconds;
  const paced =
    (Array.isArray(seconds) &&
      seconds.length === frames.length &&
      seconds.every((s) => finite(s) && s > 0)) ||
    (finite(layer.fps) && layer.fps > 0);
  return paced ? frames : null;
}

/** Whether `value` is a layer the player can draw. */
function isUsableLayer(value: unknown): value is Layer {
  if (typeof value !== "object" || value === null) return false;
  const layer = value as Partial<Layer>;
  if (
    !(
      finite(layer.x) &&
      finite(layer.y) &&
      finite(layer.width) &&
      finite(layer.height) &&
      layer.width > 0 &&
      layer.height > 0
    )
  ) {
    return false;
  }
  if (layer.file !== undefined) return isPath(layer.file);
  if (layer.frames !== undefined) return layerFrames(layer as Layer) !== null;
  return Array.isArray(layer.layers) && layer.layers.length > 0;
}

/**
 * The layers `layer` holds (since 1.20.0), each box relative to its own:
 * its well-formed `layers` entries, none past `MAX_LAYER_DEPTH` (`depth`
 * is `layer`'s own, 1 for an item's layer).
 */
export function childLayers(layer: Layer, depth: number): readonly Layer[] {
  const layers: unknown = layer.layers;
  if (!Array.isArray(layers) || depth >= MAX_LAYER_DEPTH) return [];
  return layers.every(isUsableLayer) ? layers : layers.filter(isUsableLayer);
}

/**
 * The picture `layer` draws as a still (a card, a thumbnail, a pose):
 * its `file`; for an animated layer the frame it rests on, its last for
 * one that plays a counted `loopCount` and stops there, else its first;
 * null for a layer only holding layers.
 */
export function layerStill(layer: Layer): string | null {
  if (layer.file !== undefined) return layer.file;
  const frames = layerFrames(layer);
  if (frames === null) return null;
  return layer.loopCount !== undefined ? frames[frames.length - 1] : frames[0];
}

/** The picture `layer` draws first: its `file`, or its first frame. */
export function layerFirst(layer: Layer): string | null {
  return layer.file ?? layerFrames(layer)?.[0] ?? null;
}

/**
 * Whether `a` and `b` draw the same layer: the same picture or frames at
 * the same pace, the same motion and the same layers inside it, wherever
 * their boxes lie. A layer read on to from the same layer goes on from its
 * clocks (render/visual.ts).
 */
export function sameLayer(a: Layer, b: Layer): boolean {
  if (a.file !== b.file || !sameMotion(a.motion, b.motion)) return false;
  const pace = (layer: Layer) => [
    layer.frames ?? null,
    layer.fps ?? null,
    layer.frameSeconds ?? null,
    layer.frameDissolveSeconds ?? null,
    layer.loopCount ?? null,
    layer.layers ?? null,
  ];
  return sameMotion(pace(a), pace(b));
}

/**
 * Whether anything in `layer` plays over time: its own frames or motion,
 * or those of a layer inside it.
 */
export function layerPlays(layer: Layer, depth = 1): boolean {
  return (
    layerFrames(layer) !== null ||
    layerMotion(layer) !== null ||
    childLayers(layer, depth).some((child) => layerPlays(child, depth + 1))
  );
}

/**
 * The layers `item` draws over its picture, in order: an image, animation
 * or video item's well-formed `layers` entries; none for a text item, or
 * when the field is absent or not an array. An entry of the wrong shape
 * (a folder the validator refuses) is left out on its own.
 */
export function usableLayers(item: Item | undefined): readonly Layer[] {
  if (item === undefined || item.type === "text") return [];
  const layers: unknown = item.layers;
  if (!Array.isArray(layers)) return [];
  return layers.every(isUsableLayer) ? layers : layers.filter(isUsableLayer);
}

/**
 * The sprites a text item draws over the picture on screen on the
 * reader's path (docs/content-format.md, "Sprites over the reader's
 * picture"): its well-formed `layers` entries, possibly none (`[]`: the
 * picture without its own layers); null for an item that is not a text
 * item or has no `layers` array.
 */
export function overLayers(item: Item | undefined): readonly Layer[] | null {
  if (item?.type !== "text") return null;
  const layers: unknown = item.layers;
  if (!Array.isArray(layers)) return null;
  return layers.every(isUsableLayer) ? layers : layers.filter(isUsableLayer);
}

// One stack item per picture and text item with layers, so the visual
// layer is handed the same object on every line under it.
const stacks = new WeakMap<Item, WeakMap<Item, Item>>();

/**
 * What a line shows when a text item's `layers` apply to it (`over`, the
 * text item `Machine.layersIndexAt` names) over `visual`, its picture
 * (`Machine.visualIndexAt`): `visual`'s media under `over`'s layers, in
 * place of `visual`'s own or, with `keepLayers`, over them. The stack
 * goes by `over`'s id, so it is a picture of its own: `over`'s
 * `transition` brings it in when the reader reads on to `over`, and a
 * video or an animation plays on into it (`continues`, render/carryon.ts)
 * from the picture the reader's route left, as Ren'Py plays a movie on
 * under a sprite change. `visual` itself when `over` has no layers (or is
 * undefined) or `visual` is no picture.
 */
export function stackItem(
  visual: Item | undefined,
  over: Item | undefined,
): Item | undefined {
  const layers = overLayers(over);
  if (visual === undefined || visual.type === "text" || layers === null) {
    return visual;
  }
  const text = over as Item & { type: "text" };
  let byOver = stacks.get(visual);
  if (byOver === undefined) {
    byOver = new WeakMap();
    stacks.set(visual, byOver);
  }
  const known = byOver.get(text);
  if (known !== undefined) return known;
  const drawn =
    text.keepLayers === true ? [...usableLayers(visual), ...layers] : layers;
  const stack: Item = { ...visual, id: text.id, layers: drawn };
  if (text.transition === undefined) delete stack.transition;
  else stack.transition = text.transition;
  if (stack.type !== "image") stack.continues = true;
  byOver.set(text, stack);
  return stack;
}

/**
 * Whether `item` is drawn as a layered picture: it has layers, or a
 * motion of its own (docs/content-format.md, "Motion"), which moves its
 * picture inside the stage's box, clipped there as layers are.
 */
export function isLayered(item: Item | undefined): boolean {
  return usableLayers(item).length > 0 || itemMotion(item) !== null;
}

/**
 * The manifest path of the picture a layered item's still stack draws
 * under its layers: an image's `file`, an animation's first frame, a
 * video's poster. Null for a text item (or an animation with no frames).
 */
export function stackBackground(item: Item | undefined): string | null {
  switch (item?.type) {
    case "image":
      return item.file;
    case "animation":
      return item.frames[0] ?? null;
    case "video":
      return item.poster;
    default:
      return null;
  }
}

/**
 * The files of `item`'s layers, in drawing order, each the one the shown
 * language draws (`picture`, render/pictures.ts: a language replaces a
 * layer's file by path as it replaces a picture). Empty for an item with
 * no layers.
 */
export function layerFiles(
  item: Item | undefined,
  picture: PictureResolver = BASE_PICTURES,
): string[] {
  return treeFiles(usableLayers(item), picture, 1);
}

/**
 * Every picture of `layers` and the layers inside them, in drawing order
 * (a layer's file or each of its frames, then its own layers), each the
 * one the shown language draws: what the player loads for them.
 */
export function treeFiles(
  layers: readonly Layer[],
  picture: PictureResolver = BASE_PICTURES,
  depth = 1,
): string[] {
  return layers.flatMap((layer) => [
    ...(layer.file !== undefined
      ? [picture(layer.file)]
      : (layerFrames(layer) ?? []).map(picture)),
    ...treeFiles(childLayers(layer, depth), picture, depth + 1),
  ]);
}

/**
 * The pictures a layered item draws as a still, the background first
 * (`background`, a manifest path: by default `stackBackground`, so an
 * image's file, an animation's first frame or a video's poster), each the
 * one the shown language draws. Empty for an item with no layers.
 */
export function layeredFiles(
  item: Item | undefined,
  picture: PictureResolver = BASE_PICTURES,
  background: string | null = stackBackground(item),
): string[] {
  if (!isLayered(item) || background === null) return [];
  return [picture(background), ...layerFiles(item, picture)];
}

/** A layer's box as percentages of the stage box (CSS `left`, `top`, ...). */
export interface LayerBox {
  left: number;
  top: number;
  width: number;
  height: number;
}

/**
 * Where `layer` sits in a stage of `stageWidth` x `stageHeight` (the
 * manifest's size), as percentages of the stage box: positioned so, it
 * stays registered with the background at any size the box is drawn.
 */
export function layerBox(
  layer: Pick<Layer, "x" | "y" | "width" | "height">,
  stageWidth: number,
  stageHeight: number,
): LayerBox {
  return {
    left: (layer.x / stageWidth) * 100,
    top: (layer.y / stageHeight) * 100,
    width: (layer.width / stageWidth) * 100,
    height: (layer.height / stageHeight) * 100,
  };
}

/**
 * The key of what a layered item draws as a still over `background` (a
 * manifest path, by default `stackBackground`): its resolved pictures and
 * boxes. Two items with the same key draw the same pixels.
 */
export function layeredKey(
  item: Item | undefined,
  picture: PictureResolver = BASE_PICTURES,
  background: string | null = stackBackground(item),
): string {
  if (!isLayered(item) || background === null) return "";
  return JSON.stringify([
    picture(background),
    motionPart(item),
    ...layerParts(usableLayers(item), picture),
  ]);
}

/** `item`'s own motion as a key compares it; null for none. */
export function motionPart(item: Item | undefined): unknown {
  return item === undefined || item.type === "text"
    ? null
    : (item.motion ?? null);
}

/**
 * Each layer's resolved picture, box and motion, in order: what a key
 * compares.
 */
export function layerParts(
  layers: readonly Layer[],
  picture: PictureResolver = BASE_PICTURES,
  depth = 1,
): unknown[][] {
  return layers.map((layer) => {
    const part: unknown[] = [
      layer.file === undefined ? null : picture(layer.file),
      layer.x,
      layer.y,
      layer.width,
      layer.height,
      layer.motion ?? null,
    ];
    // An animated layer's frames and pace, and the layers it holds
    // (since 1.20.0): only when present, so a plain layer's key is as
    // before.
    const frames = layerFrames(layer);
    if (frames !== null) {
      part.push(frames.map(picture), [
        layer.fps ?? null,
        layer.frameSeconds ?? null,
        layer.frameDissolveSeconds ?? null,
        layer.loopCount ?? null,
      ]);
    }
    const children = childLayers(layer, depth);
    if (children.length > 0) {
      part.push(layerParts(children, picture, depth + 1));
    }
    return part;
  });
}

/**
 * One picture of a drawn stack, in stage coordinates: a picture, or the
 * playing `<video>` under a layered video's layers; for a layer inside
 * another (`children`), its box is relative to that layer's top-left
 * corner, in stage pixels.
 */
export interface StackPart {
  /**
   * What it paints: an `<img>` (an animated layer's shows the frame on
   * screen), a `<video>`, or null for a layer only holding layers.
   */
  readonly element: HTMLImageElement | HTMLVideoElement | null;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  /**
   * Its pose now, for a part that moves (docs/content-format.md,
   * "Motion"): where `drawStack` paints it in its box, as the stage draws
   * it at that moment. Absent: as placed.
   */
  readonly pose?: () => Pose;
  /**
   * The layers it holds (since 1.20.0), drawn over its picture in order,
   * moved with it.
   */
  readonly children?: readonly StackPart[];
}

/**
 * A layered picture as drawn (`VisualLayer.currentVisual`): the stage's
 * size (the manifest's) and its pictures in drawing order, the
 * background first, filling the stage: a picture, an animation's frame on
 * screen, or a video's element (its current frame).
 */
export interface LayeredPicture {
  readonly kind: "layers";
  readonly width: number;
  readonly height: number;
  readonly parts: readonly StackPart[];
}

/** The minimal 2D context `drawStack` paints with. */
export interface StackContext {
  drawImage(
    image: HTMLImageElement | HTMLVideoElement | HTMLCanvasElement,
    x: number,
    y: number,
    width: number,
    height: number,
  ): void;
  // What a moving part needs (a real canvas has them all): absent, it is
  // painted as placed.
  save?(): void;
  restore?(): void;
  translate?(x: number, y: number): void;
  rotate?(radians: number): void;
  scale?(x: number, y: number): void;
  globalAlpha?: number;
  filter?: string;
}

/**
 * Whether `element` has pixels to paint: a picture that loaded (a natural
 * size), or a video with its current frame decoded; never null (a layer
 * only holding layers).
 */
export function paintable(
  element: HTMLImageElement | HTMLVideoElement | null,
): boolean {
  if (element === null || element === undefined) return false;
  if (isVideoElement(element)) {
    return element.readyState >= 2 && element.videoWidth > 0;
  }
  return element.naturalWidth > 0;
}

/** Whether `element` is a `<video>` (it has a decoder state). */
export function isVideoElement(
  element: HTMLImageElement | HTMLVideoElement | null,
): element is HTMLVideoElement {
  return (
    element !== null &&
    typeof element === "object" &&
    "videoWidth" in element &&
    "readyState" in element
  );
}

/**
 * Paints `stack` into a `width` x `height` canvas context, every part
 * scaled from stage coordinates to it, in order, the layers a layer holds
 * over it and moved with it; a part with nothing to paint (a picture
 * that did not load, a video with no decoded frame) is left out, as the
 * stage leaves it out. False when nothing at all could be painted.
 */
export function drawStack(
  ctx: StackContext,
  stack: LayeredPicture,
  width: number,
  height: number,
): boolean {
  return drawParts(
    ctx,
    stack.parts,
    width / stack.width,
    height / stack.height,
    0,
    0,
  );
}

/**
 * Paints `parts` with their boxes scaled by `sx`, `sy` from stage pixels
 * and placed from `ox`, `oy` (canvas pixels: the parent box's top-left
 * corner, or the canvas's).
 */
function drawParts(
  ctx: StackContext,
  parts: readonly StackPart[],
  sx: number,
  sy: number,
  ox: number,
  oy: number,
): boolean {
  let painted = false;
  for (const part of parts) {
    const children = part.children ?? [];
    if (!paintable(part.element) && children.length === 0) continue;
    try {
      const pose = part.pose?.();
      if (pose !== undefined && pose !== STILL_POSE && canMove(ctx)) {
        painted = drawPosed(ctx, part, pose, sx, sy, ox, oy) || painted;
        continue;
      }
      const x = ox + part.x * sx;
      const y = oy + part.y * sy;
      if (part.element !== null && paintable(part.element)) {
        ctx.drawImage(part.element, x, y, part.width * sx, part.height * sy);
        painted = true;
      }
      if (children.length > 0) {
        painted = drawParts(ctx, children, sx, sy, x, y) || painted;
      }
    } catch {
      // A picture the canvas cannot take: the rest still paints.
    }
  }
  return painted;
}

type MovingContext = StackContext &
  Required<
    Pick<StackContext, "save" | "restore" | "translate" | "rotate" | "scale">
  >;

function canMove(ctx: StackContext): ctx is MovingContext {
  return (
    typeof ctx.save === "function" &&
    typeof ctx.restore === "function" &&
    typeof ctx.translate === "function" &&
    typeof ctx.rotate === "function" &&
    typeof ctx.scale === "function"
  );
}

/**
 * Paints `part` in its box (scaled by `sx`, `sy` from stage pixels, from
 * `ox`, `oy`) as `pose` places it (render/motion.ts `placement`): moved,
 * turned and zoomed about the box's centre, at its alpha, blurred, and
 * through its colour matrix, which is applied to a copy's pixels where
 * the canvas lets them be read (else left out); the layers it holds go
 * with it (its colour matrix aside). Whether anything painted.
 */
function drawPosed(
  ctx: MovingContext,
  part: StackPart,
  pose: Pose,
  sx: number,
  sy: number,
  ox: number,
  oy: number,
): boolean {
  const w = part.width * sx;
  const h = part.height * sy;
  const at = placement(pose, part.width, part.height);
  const element =
    part.element !== null && paintable(part.element) ? part.element : null;
  const source =
    element === null || pose.color === null
      ? element
      : colored(element, pose, w, h);
  let painted = false;
  ctx.save();
  try {
    if (typeof ctx.globalAlpha === "number") ctx.globalAlpha *= at.alpha;
    if (pose.blur > 0 && typeof ctx.filter === "string") {
      ctx.filter = `blur(${pose.blur * sx}px)`;
    }
    ctx.translate(
      ox + part.x * sx + w / 2 + at.tx * w,
      oy + part.y * sy + h / 2 + at.ty * h,
    );
    ctx.rotate((at.rotate * Math.PI) / 180);
    ctx.scale(at.sx, at.sy);
    if (source !== null) {
      ctx.drawImage(source, -w / 2, -h / 2, w, h);
      painted = true;
    }
    const children = part.children ?? [];
    if (children.length > 0) {
      painted = drawParts(ctx, children, sx, sy, -w / 2, -h / 2) || painted;
    }
  } finally {
    ctx.restore();
  }
  return painted;
}

/** `element` at `w` x `h` through `pose`'s colour matrix. */
function colored(
  element: HTMLImageElement | HTMLVideoElement,
  pose: Pose,
  w: number,
  h: number,
): HTMLImageElement | HTMLVideoElement | HTMLCanvasElement {
  const doc = element.ownerDocument;
  const matrix = pose.color;
  if (matrix === null || doc === undefined || doc === null) return element;
  try {
    const canvas = doc.createElement("canvas");
    canvas.width = Math.max(1, Math.round(w));
    canvas.height = Math.max(1, Math.round(h));
    const ctx = canvas.getContext("2d");
    if (ctx === null) return element;
    ctx.drawImage(element, 0, 0, canvas.width, canvas.height);
    const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const data = image.data;
    for (let i = 0; i < data.length; i += 4) {
      const [r, g, b, a] = applyColor(matrix, [
        data[i] / 255,
        data[i + 1] / 255,
        data[i + 2] / 255,
        data[i + 3] / 255,
      ]);
      data[i] = r * 255;
      data[i + 1] = g * 255;
      data[i + 2] = b * 255;
      data[i + 3] = a * 255;
    }
    ctx.putImageData(image, 0, 0);
    return canvas;
  } catch {
    return element; // pixels the canvas may not read: no matrix
  }
}
