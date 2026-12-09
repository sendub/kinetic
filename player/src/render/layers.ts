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
import { BASE_PICTURES, type PictureResolver } from "./pictures";

const finite = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

/** Whether `value` is a layer the player can draw. */
function isUsableLayer(value: unknown): value is Layer {
  if (typeof value !== "object" || value === null) return false;
  const layer = value as Partial<Layer>;
  return (
    typeof layer.file === "string" &&
    mediaPathError(layer.file) === null &&
    finite(layer.x) &&
    finite(layer.y) &&
    finite(layer.width) &&
    finite(layer.height) &&
    layer.width > 0 &&
    layer.height > 0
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

/** Whether `item` is drawn as a layered picture. */
export function isLayered(item: Item | undefined): boolean {
  return usableLayers(item).length > 0;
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
  return usableLayers(item).map((layer) => picture(layer.file));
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
  const layers = layerFiles(item, picture);
  if (layers.length === 0 || background === null) return [];
  return [picture(background), ...layers];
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
  const layers = usableLayers(item);
  if (layers.length === 0 || background === null) return "";
  return JSON.stringify([picture(background), ...layerParts(layers, picture)]);
}

/** Each layer's resolved picture and box, in order: what a key compares. */
export function layerParts(
  layers: readonly Layer[],
  picture: PictureResolver = BASE_PICTURES,
): (string | number)[][] {
  return layers.map((layer) => [
    picture(layer.file),
    layer.x,
    layer.y,
    layer.width,
    layer.height,
  ]);
}

/**
 * One picture of a drawn stack, in stage coordinates: a picture, or the
 * playing `<video>` under a layered video's layers.
 */
export interface StackPart {
  readonly element: HTMLImageElement | HTMLVideoElement;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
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
    image: HTMLImageElement | HTMLVideoElement,
    x: number,
    y: number,
    width: number,
    height: number,
  ): void;
}

/**
 * Whether `element` has pixels to paint: a picture that loaded (a natural
 * size), or a video with its current frame decoded.
 */
export function paintable(
  element: HTMLImageElement | HTMLVideoElement,
): boolean {
  if (isVideoElement(element)) {
    return element.readyState >= 2 && element.videoWidth > 0;
  }
  return element.naturalWidth > 0;
}

/** Whether `element` is a `<video>` (it has a decoder state). */
export function isVideoElement(
  element: HTMLImageElement | HTMLVideoElement,
): element is HTMLVideoElement {
  return "videoWidth" in element && "readyState" in element;
}

/**
 * Paints `stack` into a `width` x `height` canvas context, every part
 * scaled from stage coordinates to it, in order; a part with nothing to
 * paint (a picture that did not load, a video with no decoded frame) is
 * left out, as the stage leaves it out. False when nothing at all could
 * be painted.
 */
export function drawStack(
  ctx: StackContext,
  stack: LayeredPicture,
  width: number,
  height: number,
): boolean {
  const sx = width / stack.width;
  const sy = height / stack.height;
  let painted = false;
  for (const part of stack.parts) {
    if (!paintable(part.element)) continue;
    try {
      ctx.drawImage(
        part.element,
        part.x * sx,
        part.y * sy,
        part.width * sx,
        part.height * sy,
      );
      painted = true;
    } catch {
      // A picture the canvas cannot take: the rest still paints.
    }
  }
  return painted;
}
