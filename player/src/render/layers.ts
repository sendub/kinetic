// Layered pictures (docs/content-format.md, "Layered pictures"; docs/plan.md
// Phase 64 item 8). An image item's optional `layers` are pictures drawn in
// order over its `file`: the file fills the stage, a box the manifest's
// `width` x `height` fitted to the screen as any picture is (render/fit.ts),
// and each layer fills its own box, given in those stage coordinates. The
// stage clips what lies past its edge. Pure: the visual layer
// (render/visual.ts) draws with these, the preloader warms `layeredFiles`,
// and the `b` capture and the bookmark stills paint the same stack
// (render/capture.ts, render/bookmarks.ts).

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
 * The layers `item` draws over its picture, in order: an image item's
 * well-formed `layers` entries; none for any other item, or when the
 * field is absent or not an array. An entry of the wrong shape (a folder
 * the validator refuses) is left out on its own.
 */
export function usableLayers(item: Item | undefined): readonly Layer[] {
  if (item?.type !== "image") return [];
  const layers: unknown = item.layers;
  if (!Array.isArray(layers)) return [];
  return layers.every(isUsableLayer) ? layers : layers.filter(isUsableLayer);
}

/** Whether `item` is drawn as a layered picture. */
export function isLayered(item: Item | undefined): boolean {
  return usableLayers(item).length > 0;
}

/**
 * The pictures a layered item draws, background first, each the one the
 * shown language draws (`picture`, render/pictures.ts: a language
 * replaces a layer's file by path as it replaces a picture). Empty for an
 * item with no layers.
 */
export function layeredFiles(
  item: Item | undefined,
  picture: PictureResolver = BASE_PICTURES,
): string[] {
  const layers = usableLayers(item);
  if (item?.type !== "image" || layers.length === 0) return [];
  return [picture(item.file), ...layers.map((layer) => picture(layer.file))];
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
 * The key of what a layered item draws: its resolved pictures and boxes.
 * Two items with the same key draw the same pixels.
 */
export function layeredKey(
  item: Item | undefined,
  picture: PictureResolver = BASE_PICTURES,
): string {
  const layers = usableLayers(item);
  if (item?.type !== "image" || layers.length === 0) return "";
  return JSON.stringify([
    picture(item.file),
    ...layers.map((layer) => [
      picture(layer.file),
      layer.x,
      layer.y,
      layer.width,
      layer.height,
    ]),
  ]);
}

/** One picture of a drawn stack, in stage coordinates. */
export interface StackPart {
  readonly element: HTMLImageElement;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
}

/**
 * A layered picture as drawn (`VisualLayer.currentVisual`): the stage's
 * size (the manifest's) and its pictures in drawing order, the
 * background first, filling the stage.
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
    image: HTMLImageElement,
    x: number,
    y: number,
    width: number,
    height: number,
  ): void;
}

/**
 * Paints `stack` into a `width` x `height` canvas context, every part
 * scaled from stage coordinates to it, in order; a part whose picture did
 * not load (no natural size) is left out, as the stage leaves it out.
 * False when nothing at all could be painted.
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
    if (!(part.element.naturalWidth > 0)) continue;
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
