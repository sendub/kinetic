// Bookmarks' pure helpers (docs/plan.md Phases 8, 18, 29, 35): what a
// bookmark restores and how, its timestamp text, and its thumbnail —
// the `b` capture, else the manifest still, shrunk. Since Phase 35 the
// bookmarks show as cards on the branch map (render/branchmap.ts); the `t`
// screen that once listed them is gone.
//
// Speed (the Safari bookmark-screen item, Phase 29, carried to the map): a
// card without a capture shows its manifest still SHRUNK. The still is the
// game's full-size file (1920x1080 and up, a lossless PNG or JXL video
// poster), and a board of those in the page is what kept Safari from
// painting until every visible one had decoded at full size — then all at
// once. So a still is decoded once off the page and drawn into a canvas no
// bigger than a capture (`shrinkStill`), and that small copy is what the
// card shows. A canvas, not a re-encoded image: over `file://` the still
// taints it, and a tainted canvas can be drawn but not read back.
//
// A bookmark names its item by id (docs/plan.md Phase 18, "Saves keyed by
// id, not position"): it resolves to wherever that item sits in the
// manifest being played, and a bookmark whose item is no longer in it is
// simply not drawn — there is nothing left to show or restore.

import {
  animationStillFrame,
  isTimed,
  videoStillFrame,
  visualIndexFor,
} from "../machine/machine";
import type { Item, Layer, MachineContext } from "../machine/types";
import type { Bookmark, BookmarkSummary, SavedContext } from "../storage/types";
import { thumbSize } from "./capture";
import {
  childLayers,
  drawStack,
  isLayered,
  type LayeredPicture,
  layerStill,
  type StackPart,
  stackBackground,
  stackItem,
  usableLayers,
} from "./layers";
import {
  itemMotion,
  layerMotion,
  type Pose,
  reducedPose,
  type UsableMotion,
} from "./motion";
import { BASE_PICTURES, type PictureResolver } from "./pictures";

/**
 * The delete control's x (its accessible name is the catalogue's
 * `map.card.delete`). The x is drawn, not a
 * font's "×", whose ink sits off its circle's centre (by a different
 * amount in each font and size): an SVG path in a 24-unit box, symmetric
 * about the box's centre, which is the circle's (index.html `.bm-del`).
 */
export const DELETE_CROSS = "M8.75 8.75 15.25 15.25M15.25 8.75 8.75 15.25";

/**
 * What a card click asks the player to do: restore the context captured
 * with the bookmark, landing on the bookmarked item — `ctx.lastShown` is
 * the bookmark's `itemId`. Still id-keyed: the restore wiring converts it
 * against the manifest (`storage/ids.ts`) and hands it to
 * `machine.importContext`. Pure.
 */
export interface BookmarkRestore {
  readonly itemId: string;
  readonly ctx: SavedContext;
}

/**
 * What a bookmark taken now names (`b`, docs/player.md "Bookmarks"): the
 * item on screen (`onScreen`, the cursor's; a choice offered again is
 * drawn over another item than its saved place), and whether the picture
 * on screen is its thumbnail. On a timed item (`moveOn`, never a place to
 * stop) it names the stop before it, the saved place's `lastShown`
 * (`machine.exportPlace`), with no thumbnail: the card draws that stop's
 * own still.
 */
export function bookmarkSubject(
  onScreen: Item | undefined,
  saved: SavedContext,
): { readonly itemId: string; readonly thumb: boolean } {
  if (onScreen === undefined) return { itemId: saved.lastShown, thumb: true };
  if (isTimed(onScreen)) return { itemId: saved.lastShown, thumb: false };
  return { itemId: onScreen.id, thumb: true };
}

export function bookmarkRestoreTarget(record: Bookmark): BookmarkRestore {
  // The bookmarked ITEM is the time point: the restore lands on it, not on
  // any other `lastShown` a stored context might carry.
  return {
    itemId: record.itemId,
    ctx: { ...record.ctx, lastShown: record.itemId },
  };
}

/**
 * A bookmark restore never forgets progress (docs/plan.md Phase 18): the
 * landing and route frames come from the bookmark, but the seen set and the
 * played / completed routes are the UNION of the bookmark's and the
 * reader's current ones, so opening an old bookmark cannot make content
 * read since then count as unseen again. The played-this-pass record is
 * NOT merged: it is the bookmark's own, so the route flow (play-all's next
 * pick, re-offer or close) continues as of the bookmark (docs/plan.md
 * Phase 22). The last picks are the reader's current ones, the bookmark's
 * filling only decisions picked at nowhere since (docs/plan.md Phase 27):
 * the wheel keeps following the path last taken. A bookmark taken while
 * Play all routes followed whole routes keeps its own: the later decisions
 * on its way test them.
 */
export function mergeProgress(
  bookmark: MachineContext,
  current: MachineContext,
): MachineContext {
  const unionRoutes = (
    a: MachineContext["completedRoutes"],
    b: MachineContext["completedRoutes"],
  ) => {
    const byDecision = new Map<number, Set<number>>();
    for (const entry of [...(a ?? []), ...(b ?? [])]) {
      const set = byDecision.get(entry.decision) ?? new Set<number>();
      for (const route of entry.routes) set.add(route);
      byDecision.set(entry.decision, set);
    }
    return [...byDecision.entries()]
      .sort((x, y) => x[0] - y[0])
      .map(([decision, routes]) => ({
        decision,
        routes: [...routes].sort((x, y) => x - y),
      }));
  };
  const picks = [bookmark.lastPicks ?? [], current.lastPicks ?? []];
  const [first, rest] =
    bookmark.following === undefined ? picks.reverse() : picks;
  return {
    ...bookmark,
    visited: [...new Set([...bookmark.visited, ...current.visited])].sort(
      (a, b) => a - b,
    ),
    playedRoutes: unionRoutes(bookmark.playedRoutes, current.playedRoutes),
    completedRoutes: unionRoutes(
      bookmark.completedRoutes,
      current.completedRoutes,
    ),
    // The route FLOW is the bookmark's own (docs/plan.md Phase 22): its
    // played-this-pass record — for a bookmark from before that record, the
    // routes it had played — so continuing from it plays on as it did then.
    passRoutes: bookmark.passRoutes ?? bookmark.playedRoutes,
    lastPicks: [
      ...rest.filter(
        (pick) => !first.some((kept) => kept.decision === pick.decision),
      ),
      ...first,
    ].sort((a, b) => a.decision - b.decision),
  };
}

/** Where a bookmark's item now sits in `items`; -1 when it is gone. */
export function bookmarkItemIndex(
  bookmark: { readonly itemId: string },
  items: readonly Item[],
): number {
  return items.findIndex((item) => item.id === bookmark.itemId);
}

/**
 * `YYYY-MM-DD HH:MM:SS` in the reader's local time, zero-padded — the
 * timestamp a bookmark's card shows under its thumbnail.
 */
export function formatTimestamp(ms: number): string {
  const date = new Date(ms);
  const pad = (value: number, width = 2): string =>
    String(value).padStart(width, "0");
  return (
    `${pad(date.getFullYear(), 4)}-${pad(date.getMonth() + 1)}-` +
    `${pad(date.getDate())} ${pad(date.getHours())}:` +
    `${pad(date.getMinutes())}:${pad(date.getSeconds())}`
  );
}

/**
 * What a bookmark's thumbnail shows. The `b` capture when there is one
 * (`thumbDataUrl`); otherwise the still of the content that was visible at
 * that index — image file, animation `frames[0]`, video poster, and for a
 * `text` item the still of the media item `visualOf` names for it (the
 * last frame of one that holds it, `holdLastFrame`). The player passes
 * `machine.visualIndexAt`, the reader's path, so the card shows what a
 * restore shows; the default is the array order. A still is the picture
 * the shown language draws for it (`picture`, render/pictures.ts); a
 * capture keeps what it captured, in whatever language that was. Null
 * when nothing resolvable exists (an item no longer in the manifest).
 */
export function entryThumbSrc(
  bookmark: { readonly itemId: string; readonly thumbDataUrl?: string | null },
  items: readonly Item[],
  index: number = bookmarkItemIndex(bookmark, items),
  visualOf: (index: number) => number = (at) => visualIndexFor(items, at),
  picture: PictureResolver = BASE_PICTURES,
): string | null {
  const dataUrl = bookmark.thumbDataUrl;
  if (typeof dataUrl === "string" && dataUrl !== "") return dataUrl;
  if (index < 0) return null;
  const visual = visualOf(index);
  const item: Item | undefined = items[visual];
  if (item === undefined) return null;
  if (item.type === "image") return picture(item.file);
  if (item.type === "animation") {
    const still = animationStillFrame(item, visual !== index);
    return still === undefined ? null : picture(still);
  }
  if (item.type === "video") {
    return picture(videoStillFrame(item, visual !== index));
  }
  return null;
}

/**
 * A manifest still shrunk to thumbnail size: each call makes a fresh
 * element showing it (a card per bookmark, and two bookmarks can share a
 * still), already drawn.
 */
export type StillPicture = () => HTMLElement;

/**
 * A layered picture's still (render/layers.ts): the stage's size (the
 * manifest's) and each picture with its box in stage coordinates, the
 * background first, filling the stage.
 */
export interface StackStill {
  readonly width: number;
  readonly height: number;
  readonly parts: readonly StillPart[];
}

/**
 * One picture of a `StackStill`, its box in stage coordinates (a layer
 * inside another, relative to that one's box).
 */
export interface StillPart {
  /** Its picture; null for a layer only holding layers. */
  readonly src: string | null;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  /** A moving part's pose: its reduced-motion pose (render/motion.ts). */
  readonly pose?: Pose;
  /** The layers it holds (since 1.20.0), over it and moved with it. */
  readonly children?: readonly StillPart[];
}

/**
 * The stack a card's still draws when the item under it is a layered
 * picture (`visual`, in the shown language's pictures), in a stage of
 * `stage`'s size: `src` (the still `entryThumbSrc` names, already in the
 * shown language: an animation's first or held last frame, a video's
 * poster or held `lastFrame`; by default an image's file, an animation's
 * first frame, a video's poster) under the item's layers. Null for an
 * item without layers.
 */
export function stackStill(
  visual: Item | undefined,
  stage: { readonly width: number; readonly height: number },
  picture: PictureResolver = BASE_PICTURES,
  src: string | null = null,
): StackStill | null {
  const layers = usableLayers(visual);
  const background = stackBackground(visual);
  if (!isLayered(visual) || background === null) return null;
  const { width, height } = stage;
  // A moving part shows its reduced-motion pose, as the item's own
  // previews do (docs/content-format.md, "Motion").
  const posed = (motion: UsableMotion | null) =>
    motion === null || Object.keys(motion.tracks).length === 0
      ? {}
      : { pose: reducedPose(motion.tracks) };
  return {
    width,
    height,
    parts: [
      {
        src: src ?? picture(background),
        x: 0,
        y: 0,
        width,
        height,
        ...posed(itemMotion(visual)),
      },
      ...stillLayers(layers, picture, posed, 1),
    ],
  };
}

/**
 * `layers` as a still draws them: each its still picture (an animated
 * layer's resting frame, render/layers.ts `layerStill`), its pose, and
 * the layers it holds.
 */
function stillLayers(
  layers: readonly Layer[],
  picture: PictureResolver,
  posed: (motion: UsableMotion | null) => { pose?: Pose },
  depth: number,
): StillPart[] {
  return layers.map((layer) => {
    const still = layerStill(layer);
    const children = childLayers(layer, depth);
    return {
      src: still === null ? null : picture(still),
      x: layer.x,
      y: layer.y,
      width: layer.width,
      height: layer.height,
      ...posed(layerMotion(layer)),
      ...(children.length === 0
        ? {}
        : { children: stillLayers(children, picture, posed, depth + 1) }),
    };
  });
}

/** Decodes each part's picture off the page; a failed one stays undrawn. */
async function decodedStack(
  doc: Document,
  stack: StackStill,
): Promise<LayeredPicture> {
  const parts = await decodedParts(doc, stack.parts);
  return { kind: "layers", width: stack.width, height: stack.height, parts };
}

async function decodedParts(
  doc: Document,
  parts: readonly StillPart[],
): Promise<StackPart[]> {
  return Promise.all(
    parts.map(async (part) => {
      let element: HTMLImageElement | null = null;
      if (part.src !== null) {
        element = doc.createElement("img");
        element.decoding = "async";
        element.src = part.src;
        await element.decode().catch(() => undefined);
      }
      const { pose, children, src: _src, ...rest } = part;
      const inner =
        children === undefined
          ? {}
          : { children: await decodedParts(doc, children) };
      return pose === undefined
        ? { ...rest, element, ...inner }
        : { ...rest, element, pose: () => pose, ...inner };
    }),
  );
}

/**
 * The browser's still shrinker: loads `src`, decodes it off the page, and
 * draws it once into a canvas no wider than a capture (`thumbSize`); each
 * card then gets a copy of that small canvas. With `stack`, a layered
 * picture's, it draws the whole stack (`drawStack`) at the stage's aspect
 * instead. Null when it cannot (no 2D canvas, or the file does not
 * decode) — the card then shows the file as an image, as before.
 */
export async function shrinkStill(
  doc: Document,
  src: string,
  stack: StackStill | null = null,
): Promise<StillPicture | null> {
  const image = doc.createElement("img");
  image.decoding = "async";
  image.src = src;
  try {
    await image.decode();
  } catch {
    return null;
  }
  const layered = stack === null ? null : await decodedStack(doc, stack);
  const { width, height } =
    layered === null
      ? thumbSize(image.naturalWidth, image.naturalHeight)
      : thumbSize(layered.width, layered.height);
  if (width === 0 || height === 0) return null;
  const canvasOf = (): HTMLCanvasElement | null => {
    const canvas = doc.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    return canvas.getContext("2d") === null ? null : canvas;
  };
  const small = canvasOf();
  const smallCtx = small?.getContext("2d");
  if (small === null || smallCtx === null || smallCtx === undefined) {
    return null;
  }
  smallCtx.imageSmoothingQuality = "high";
  if (layered !== null) {
    if (!drawStack(smallCtx, layered, width, height)) return null;
  } else {
    try {
      smallCtx.drawImage(image, 0, 0, width, height);
    } catch {
      return null;
    }
  }
  // The full-size image is dropped here; only the small copy is kept.
  return () => {
    const canvas = canvasOf();
    if (canvas === null) return doc.createElement("canvas");
    canvas.getContext("2d")?.drawImage(small, 0, 0);
    return canvas;
  };
}

/**
 * Where a card's picture comes from (the branch map's bookmark cards,
 * Phase 35; the `t` screen's before it, Phases 26 and 29): its `b` capture,
 * read from storage only when the summary says it has one and decoded
 * before it goes in; else the manifest still (`entryThumbSrc`) SHRUNK, once
 * per file for the page's life, so two cards on one still share the work
 * and a reopen draws at once; the file itself when it cannot be shrunk. A
 * layered picture's still is its whole stack (`stackStill`), shrunk once
 * per stack. A capture that cannot be read falls back to the still. Null
 * when there is nothing to show.
 */
export function cardPictures({
  doc,
  items,
  itemIndex,
  visualIndex,
  layersIndex = () => -1,
  readCapture,
  pictures = () => BASE_PICTURES,
  stage = null,
  shrink = (src, stack) => shrinkStill(doc, src, stack ?? null),
}: {
  doc: Document;
  items: readonly Item[];
  /** Where the bookmark's item sits in `items`; -1 when it is gone. */
  itemIndex(row: BookmarkSummary): number;
  /**
   * The item whose visual item `index` shows (`machine.visualIndexAt`),
   * asked when the card's picture is made.
   */
  visualIndex(index: number): number;
  /**
   * The text item whose sprites item `index` shows over that visual
   * (`machine.layersIndexAt`, render/layers.ts `stackItem`), or -1;
   * absent, none.
   */
  layersIndex?: (index: number) => number;
  /** The capture's data URL, read from storage (null: none). */
  readCapture(row: BookmarkSummary): Promise<string | null>;
  /**
   * The shown language's pictures (render/pictures.ts), asked when the
   * card's picture is made; absent, the manifest's own.
   */
  pictures?: () => PictureResolver;
  /**
   * The stage's size (the manifest's `width` and `height`), which a
   * layered picture's layers are placed in; absent, its background alone
   * is the still.
   */
  stage?: { readonly width: number; readonly height: number } | null;
  shrink?: (
    src: string,
    stack?: StackStill | null,
  ) => Promise<StillPicture | null>;
}): (row: BookmarkSummary) => Promise<HTMLElement | null> {
  const stills = new Map<string, Promise<StillPicture | null>>();
  const image = (src: string): HTMLImageElement => {
    const img = doc.createElement("img");
    img.alt = "";
    img.decoding = "async";
    img.src = src; // a file is relative to the content folder
    return img;
  };
  return async (row) => {
    const capture = row.hasThumb
      ? await readCapture(row).catch(() => null)
      : null;
    const index = itemIndex(row);
    const shown = pictures();
    // The visual is asked once, and only when the card has no capture.
    let at: number | undefined;
    const visualOf = (i: number): number => {
      at ??= visualIndex(i);
      return at;
    };
    const src = entryThumbSrc(
      { itemId: row.itemId, thumbDataUrl: capture },
      items,
      index,
      visualOf,
      shown,
    );
    if (src === null) return null;
    if (src.startsWith("data:")) {
      const img = image(src);
      await img.decode().catch(() => undefined);
      return img;
    }
    const visual =
      index < 0
        ? undefined
        : stackItem(items[visualOf(index)], items[layersIndex(index)]);
    const stack = stage === null ? null : stackStill(visual, stage, shown, src);
    const key = stack === null ? src : JSON.stringify(stack.parts);
    let shrunk = stills.get(key);
    if (shrunk === undefined) {
      shrunk = (stack === null ? shrink(src) : shrink(src, stack)).catch(
        () => null,
      );
      stills.set(key, shrunk);
    }
    const make = await shrunk;
    const picture = make === null ? image(src) : make();
    picture.setAttribute("data-still-src", src);
    return picture;
  };
}
