import { describe, expect, it } from "vitest";

import { layersIndexFor } from "../machine/machine";
import type { ImageItem, Item, TextItem, VideoItem } from "../machine/types";
import { cardPictures, type StackStill } from "./bookmarks";
import { overLayers, stackItem, usableLayers } from "./layers";
import { upcomingVisualFiles } from "./visual";

// Sprites over the reader's picture (docs/plan.md Phase 65 item 4b;
// docs/content-format.md, "Sprites over the reader's picture"): a text
// item's `layers`, drawn over the picture its line resolves to on the
// reader's path, until a picture item.

const ines = { file: "ines.png", x: 100, y: 60, width: 200, height: 480 };
const mei = { file: "mei.png", x: 620, y: 40, width: 240, height: 500 };
const eve = { file: "eve.png", x: 360, y: 40, width: 240, height: 500 };

const room = (fields: Partial<ImageItem> = {}): ImageItem => ({
  id: "room",
  type: "image",
  file: "room.jpg",
  layers: [ines],
  ...fields,
});
const street = (fields: Partial<VideoItem> = {}): VideoItem => ({
  id: "street",
  type: "video",
  file: "street.mp4",
  poster: "street.poster.jpg",
  durationSeconds: 6,
  ...fields,
});
const line = (id: string, fields: Partial<TextItem> = {}): TextItem => ({
  id,
  type: "text",
  text: `${id} line`,
  ...fields,
});

describe("overLayers", () => {
  it("reads a text item's layers, an empty list included", () => {
    expect(overLayers(line("a", { layers: [eve, mei] }))).toEqual([eve, mei]);
    expect(overLayers(line("a", { layers: [] }))).toEqual([]);
  });

  it("is null for a plain line and for a picture item, whose own layers usableLayers reads", () => {
    expect(overLayers(line("a"))).toBeNull();
    expect(overLayers(room())).toBeNull();
    expect(overLayers(undefined)).toBeNull();
    // A text item's layers are not a picture's own.
    expect(usableLayers(line("a", { layers: [eve] }))).toEqual([]);
  });

  it("leaves out an entry of the wrong shape on its own", () => {
    const bad = { file: "x.png", x: 0, y: 0, width: 0, height: 9 };
    expect(overLayers(line("a", { layers: [eve, bad] }))).toEqual([eve]);
  });
});

describe("stackItem", () => {
  it("draws the picture under the text item's layers in place of its own, by the text item's id", () => {
    const over = line("join", { layers: [eve] });
    const stack = stackItem(room(), over);
    expect(stack).toMatchObject({
      id: "join",
      type: "image",
      file: "room.jpg",
      layers: [eve],
    });
  });

  it("with keepLayers draws them over the picture's own", () => {
    const over = line("join", { layers: [eve], keepLayers: true });
    expect(usableLayers(stackItem(room(), over))).toEqual([ines, eve]);
  });

  it("an empty list draws the picture without its own layers", () => {
    const stack = stackItem(room(), line("join", { layers: [] }));
    expect(stack?.id).toBe("join");
    expect(usableLayers(stack)).toEqual([]);
  });

  it("takes the text item's transition, never the picture's", () => {
    const dissolve = { kind: "dissolve", seconds: 0.5 } as const;
    const faded = room({
      transition: { kind: "fade", out: 1, hold: 0, in: 1 },
    });
    expect(
      stackItem(faded, line("j", { layers: [eve], transition: dissolve }))
        ?.transition,
    ).toEqual(dissolve);
    expect(stackItem(faded, line("k", { layers: [eve] }))).not.toHaveProperty(
      "transition",
    );
  });

  it("a video or an animation under it plays on into it (continues)", () => {
    const stack = stackItem(street(), line("j", { layers: [eve] }));
    expect(stack).toMatchObject({
      id: "j",
      type: "video",
      file: "street.mp4",
      continues: true,
      layers: [eve],
    });
    expect(stackItem(room(), line("j", { layers: [eve] }))).not.toHaveProperty(
      "continues",
    );
  });

  it("is the same object on every call for the same picture and text item", () => {
    const over = line("j", { layers: [eve] });
    const picture = street();
    expect(stackItem(picture, over)).toBe(stackItem(picture, over));
    expect(stackItem(room(), over)).not.toBe(stackItem(picture, over));
  });

  it("is the picture itself without a text item's layers, or with no picture", () => {
    const picture = room();
    expect(stackItem(picture, undefined)).toBe(picture);
    expect(stackItem(picture, line("plain"))).toBe(picture);
    expect(stackItem(picture, room({ id: "other" }))).toBe(picture);
    expect(stackItem(undefined, line("j", { layers: [eve] }))).toBeUndefined();
    const text = line("t");
    expect(stackItem(text, line("j", { layers: [eve] }))).toBe(text);
  });
});

describe("layersIndexFor (array order)", () => {
  const items: Item[] = [
    room(),
    line("plain"),
    line("over", { layers: [eve] }),
    line("after"),
    line("again", { layers: [] }),
    street(),
    line("later"),
  ];

  it("names the nearest text item with layers before any picture item", () => {
    expect(layersIndexFor(items, 1)).toBe(-1);
    expect(layersIndexFor(items, 2)).toBe(2);
    expect(layersIndexFor(items, 3)).toBe(2);
    expect(layersIndexFor(items, 4)).toBe(4);
  });

  it("a picture item ends them, and a picture item has none", () => {
    expect(layersIndexFor(items, 5)).toBe(-1);
    expect(layersIndexFor(items, 6)).toBe(-1);
    expect(layersIndexFor(items, 0)).toBe(-1);
    expect(layersIndexFor(items, 99)).toBe(-1);
  });
});

describe("preloading and stills", () => {
  it("warms a text item's sprites as an upcoming visual", () => {
    const items: Item[] = [
      room({ layers: undefined }),
      line("over", { layers: [eve, mei] }),
      line("plain"),
      room({ id: "next", file: "next.jpg", layers: undefined }),
    ];
    expect(upcomingVisualFiles(items, 0, 3)).toEqual([
      "eve.png",
      "mei.png",
      "next.jpg",
    ]);
  });

  it("a bookmark card on a line under them draws the reader's picture under the text item's layers", async () => {
    const items: Item[] = [room(), line("over", { layers: [eve] }), line("on")];
    const stacks: (StackStill | null)[] = [];
    const doc = {
      createElement: () => ({
        decode: () => Promise.resolve(),
        setAttribute() {},
      }),
    } as unknown as Document;
    const card = cardPictures({
      doc,
      items,
      itemIndex: () => 2,
      visualIndex: () => 0,
      layersIndex: () => 1,
      readCapture: async () => null,
      stage: { width: 960, height: 540 },
      shrink: async (_src, stack) => {
        stacks.push(stack ?? null);
        return () => ({ setAttribute() {} }) as unknown as HTMLElement;
      },
    });
    await card({ itemId: "on", key: "k", hasThumb: false } as never);
    expect(stacks).toHaveLength(1);
    expect(stacks[0]?.parts.map((part) => part.src)).toEqual([
      "room.jpg",
      "eve.png",
    ]);
  });
});
