// What a skip shows of each item (docs/plan.md Phase 69 item 4): one whole
// picture, still. Pure: the visual layer (render/visual.ts) decodes these
// files before it draws them and the ones ahead as a burst runs, and tells
// the machine which items are blank (`Machine.setSkipStage`).

import {
  animationStillFrame,
  isTimed,
  videoStillFrame,
} from "../machine/machine";
import type { Item, Layer } from "../machine/types";
import {
  childLayers,
  isLayered,
  layerStill,
  overLayers,
  usableLayers,
} from "./layers";
import { BASE_PICTURES, type PictureResolver } from "./pictures";

/** Whether the picture at a manifest path is known to be all black. */
export type BlankPicture = (path: string) => boolean;

const NONE_BLANK: BlankPicture = () => false;

/**
 * The manifest path of the picture a skip shows of `item`, under its layers:
 * an image's file, a video's still, an animation's still, or its last frame
 * where the first is black (a flip-book that opens on black). `onText`: on a
 * line after it. Null for a text item.
 */
export function skipStill(
  item: Item,
  onText = false,
  blank: BlankPicture = NONE_BLANK,
): string | null {
  switch (item.type) {
    case "image":
      return item.file;
    case "video":
      return videoStillFrame(item, onText);
    case "animation": {
      const first = animationStillFrame(item, onText);
      return blank(first) ? item.frames[item.frames.length - 1] : first;
    }
    default:
      return null;
  }
}

/** The one picture each of `layers`, and each layer inside, stands at. */
function stillFiles(
  layers: readonly Layer[],
  picture: PictureResolver,
  depth = 1,
): string[] {
  return layers.flatMap((layer) => {
    const still = layerStill(layer);
    return [
      ...(still === null ? [] : [picture(still)]),
      ...stillFiles(childLayers(layer, depth), picture, depth + 1),
    ];
  });
}

/** Every file a skip draws `item` with, its layers' included. */
export function skipFiles(
  item: Item,
  onText = false,
  picture: PictureResolver = BASE_PICTURES,
  blank: BlankPicture = NONE_BLANK,
): string[] {
  const still = skipStill(item, onText, blank);
  if (still === null) return [];
  return [
    ...new Set([picture(still), ...stillFiles(usableLayers(item), picture)]),
  ];
}

/**
 * Whether a skip passes item `index` without showing it if its picture is
 * all black: a picture alone, with no line of its own or after it and
 * nothing drawn over it.
 */
export function mayPass(items: readonly Item[], index: number): boolean {
  const item = items[index];
  if (item === undefined || item.type === "text" || isLayered(item)) {
    return false;
  }
  if ((item.text ?? "").trim() !== "") return false;
  return items[index + 1]?.type !== "text" || item.carries === false;
}

/**
 * The files of the next `ahead` pictures a skip shows after `cursor`, in
 * array order as `upcomingVisualFiles` has it, and no others: none for a
 * plain line, a timed item of no time, a run of timed items past its first
 * picture, or a blank item (the machine's `skipStopsAt`).
 */
export function upcomingSkipFiles(
  items: readonly Item[],
  cursor: number,
  ahead: number,
  picture: PictureResolver = BASE_PICTURES,
  blank: BlankPicture = NONE_BLANK,
): string[] {
  const files = new Set<string>();
  let shown = 0;
  let timedShown = isTimed(items[cursor]);
  for (let i = cursor + 1; i < items.length && shown < ahead; i += 1) {
    const item = items[i];
    if (item.type === "text") {
      timedShown = false;
      const over = overLayers(item);
      if (over === null) continue;
      for (const file of stillFiles(over, picture)) files.add(file);
      shown += 1;
      continue;
    }
    if (!isTimed(item)) timedShown = false;
    else if (item.moveOn === 0 || timedShown) continue;
    const still = skipStill(item, false, blank);
    if (still !== null && blank(still) && mayPass(items, i)) continue;
    if (isTimed(item)) timedShown = true;
    for (const file of skipFiles(item, false, picture, blank)) files.add(file);
    shown += 1;
  }
  return [...files];
}

/** The most a black picture's brightest sample may be, of 255. */
const BLACK = 3;
const SAMPLE = { width: 160, height: 90 };

/**
 * Whether `image`, decoded, is black all over (or shows nothing over the
 * stage's black), read from a small copy; null where the page may not read
 * its pixels (a folder opened from disk in Chrome or Safari). The copy is
 * made by `createImageBitmap`, which takes the picture as decoded: WebKit
 * decodes it again, on the main thread, to draw it on a canvas (some 50 ms
 * for a 4K one). It must be a high quality one, or a small light thing on
 * black falls between its samples.
 */
export async function isBlack(
  image: HTMLImageElement,
  doc: Document,
): Promise<boolean | null> {
  const canvas = doc.createElement("canvas");
  if (
    typeof canvas.getContext !== "function" ||
    typeof createImageBitmap !== "function"
  ) {
    return null;
  }
  const { width, height } = SAMPLE;
  try {
    const small = await createImageBitmap(image, {
      resizeWidth: width,
      resizeHeight: height,
      resizeQuality: "high",
    });
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d", { willReadFrequently: true });
    if (context === null) return null;
    context.fillStyle = "#000";
    context.fillRect(0, 0, width, height);
    context.drawImage(small, 0, 0);
    small.close();
    const { data } = context.getImageData(0, 0, width, height);
    return data.every((value, i) => i % 4 === 3 || value <= BLACK);
  } catch {
    return null;
  }
}
