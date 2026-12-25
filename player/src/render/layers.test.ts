import { afterEach, describe, expect, it, vi } from "vitest";

import type { ImageItem, Item, Manifest } from "../machine/types";
import { cardPictures, type StackStill, stackStill } from "./bookmarks";
import { captureVisualThumbnail } from "./capture";
import { DECODED } from "./decoded.testkit";
import { layerRect } from "./fit";
import {
  drawStack,
  isLayered,
  type LayeredPicture,
  layerBox,
  layeredFiles,
  layeredKey,
  usableLayers,
} from "./layers";
import { pictureResolver } from "./pictures";
import {
  createVisualLayer,
  STACK_WAIT_MS,
  upcomingVisualFiles,
} from "./visual";

// Layered pictures (docs/plan.md Phase 64 item 8; docs/content-format.md,
// "Layered pictures"): an image item's `layers` drawn in order over its
// picture, in the manifest's stage coordinates.

const ines = { file: "ines.png", x: 100, y: 60, width: 200, height: 480 };
const mei = { file: "mei.png", x: 620, y: 40, width: 240, height: 500 };
const scene = (fields: Partial<ImageItem> = {}): ImageItem => ({
  id: "scene-1",
  type: "image",
  file: "room.jpg",
  layers: [ines, mei],
  ...fields,
});

describe("usableLayers", () => {
  it("reads an image item's layers in order", () => {
    expect(usableLayers(scene())).toEqual([ines, mei]);
    expect(isLayered(scene())).toBe(true);
  });

  it("has none for an image without them, or for a text item", () => {
    expect(usableLayers(scene({ layers: undefined }))).toEqual([]);
    expect(isLayered(scene({ layers: [] }))).toBe(false);
    const text = {
      id: "t",
      type: "text",
      text: "A line.",
      layers: [ines],
    } as unknown as Item;
    expect(usableLayers(text)).toEqual([]);
    expect(usableLayers(undefined)).toEqual([]);
  });

  it("reads a video's and an animation's layers too (Phase 65 item 2)", () => {
    const video = {
      id: "v",
      type: "video",
      file: "v.mp4",
      poster: "v.jpg",
      durationSeconds: 1,
      layers: [ines],
    } as Item;
    const animation = {
      id: "a",
      type: "animation",
      frames: ["a0.jpg", "a1.jpg"],
      fps: 2,
      loopCount: 1,
      layers: [mei, ines],
    } as Item;
    expect(usableLayers(video)).toEqual([ines]);
    expect(usableLayers(animation)).toEqual([mei, ines]);
  });

  it("leaves out a layer of the wrong shape on its own (a folder the validator refuses)", () => {
    const bad = [
      ines,
      { ...mei, width: 0 },
      { ...mei, height: -3 },
      { ...mei, x: "10" },
      { ...mei, file: "../outside.png" },
      { ...mei, y: Number.NaN },
      null,
      mei,
    ];
    expect(
      usableLayers(scene({ layers: bad as unknown as ImageItem["layers"] })),
    ).toEqual([ines, mei]);
    expect(
      usableLayers(scene({ layers: "x" as unknown as ImageItem["layers"] })),
    ).toEqual([]);
  });
});

describe("layered files and boxes", () => {
  it("lists the picture first, then each layer, in the shown language", () => {
    expect(layeredFiles(scene())).toEqual(["room.jpg", "ines.png", "mei.png"]);
    // A language replaces a layer's file by path as it replaces a picture.
    const german = pictureResolver({
      language: "de",
      files: { "mei.png": "lang/de/media/mei.png" },
    } as never);
    expect(layeredFiles(scene(), german)).toEqual([
      "room.jpg",
      "ines.png",
      "lang/de/media/mei.png",
    ]);
    expect(layeredKey(scene(), german)).not.toBe(layeredKey(scene()));
    expect(layeredFiles(scene({ layers: undefined }))).toEqual([]);
  });

  it("places a layer by percentages of the stage", () => {
    expect(layerBox(ines, 960, 540)).toEqual({
      left: (100 / 960) * 100,
      top: (60 / 540) * 100,
      width: (200 / 960) * 100,
      height: (480 / 540) * 100,
    });
    // Past the edge: negative and over 100%, clipped by the stage.
    const off = layerBox({ ...ines, x: -48, y: 270 }, 960, 540);
    expect(off.left).toBeCloseTo(-5);
    expect(off.top + off.height).toBeGreaterThan(100);
  });

  it("keys two stacks alike only when they draw the same pictures in the same boxes", () => {
    expect(layeredKey(scene({ id: "other" }))).toBe(layeredKey(scene()));
    expect(layeredKey(scene({ layers: [ines, { ...mei, x: 621 }] }))).not.toBe(
      layeredKey(scene()),
    );
    expect(layeredKey(scene({ layers: [mei, ines] }))).not.toBe(
      layeredKey(scene()),
    );
  });
});

describe("the stage geometry at several window sizes (layerRect)", () => {
  // The stage is the manifest's 960x540 contain-fitted; a layer scales
  // with it, so it stays registered with the background.
  it("a window of the stage's aspect: the stage fills it, scaled", () => {
    expect(layerRect(ines, 960, 540, 1920, 1080)).toEqual({
      x: 200,
      y: 120,
      width: 400,
      height: 960,
    });
    const { file: _file, ...box } = ines;
    expect(layerRect(ines, 960, 540, 960, 540)).toEqual(box);
  });

  it("a narrower window: bars above and below, the layer shifted down with the stage", () => {
    // 800x800: the stage is 800x450 at y 175.
    const r = layerRect(ines, 960, 540, 800, 800);
    const s = 800 / 960;
    expect(r.x).toBeCloseTo(100 * s);
    expect(r.y).toBeCloseTo(175 + 60 * s);
    expect(r.width).toBeCloseTo(200 * s);
    expect(r.height).toBeCloseTo(480 * s);
  });

  it("a wider window: bars at the sides, the layer shifted right with the stage", () => {
    // 2560x1080: the stage is 1920x1080 at x 320.
    expect(layerRect(mei, 960, 540, 2560, 1080)).toEqual({
      x: 320 + 1240,
      y: 80,
      width: 480,
      height: 1000,
    });
  });

  it("a box past the edge reaches past the fitted stage, unclipped", () => {
    const r = layerRect({ ...ines, x: -100 }, 960, 540, 1920, 1080);
    expect(r.x).toBe(-200);
  });
});

describe("preloading a layered picture", () => {
  it("warms its picture and every layer, counting it as one media item", () => {
    const items: Item[] = [
      { id: "a", type: "image", file: "a.jpg" },
      scene({ id: "b" }),
      { id: "t", type: "text", text: "A line." },
      { id: "c", type: "image", file: "c.jpg" },
      { id: "d", type: "image", file: "d.jpg" },
    ];
    expect(upcomingVisualFiles(items, 0, 2)).toEqual([
      "room.jpg",
      "ines.png",
      "mei.png",
      "c.jpg",
    ]);
    const german = pictureResolver({
      language: "de",
      files: { "ines.png": "lang/de/media/ines.png" },
    } as never);
    expect(upcomingVisualFiles(items, 0, 1, german)).toEqual([
      "room.jpg",
      "lang/de/media/ines.png",
      "mei.png",
    ]);
  });
});

// --- the stage: a small DOM standing in for the browser's ----------------

/** An element of the fake page: what the visual layer touches. */
class El {
  readonly tag: string;
  id = "";
  className = "";
  alt = "";
  draggable = true;
  src = "";
  children: El[] = [];
  parent: El | null = null;
  readonly style: Record<string, string> & {
    setProperty(name: string, value: string): void;
  };
  /** Image only: loaded whole (`complete` with a natural size). */
  complete = false;
  naturalWidth = 0;
  decode?: () => Promise<void>;
  animations: { keyframes: unknown; cancelled: boolean }[] = [];

  constructor(tag: string) {
    this.tag = tag;
    const style: Record<string, string> = {};
    this.style = Object.assign(style, {
      setProperty(name: string, value: string) {
        style[name] = value;
      },
    }) as El["style"];
  }

  append(...els: El[]): void {
    for (const el of els) {
      el.remove();
      el.parent = this;
      this.children.push(el);
    }
  }

  remove(): void {
    if (this.parent === null) return;
    this.parent.children = this.parent.children.filter((c) => c !== this);
    this.parent = null;
  }

  removeAttribute(): void {}
  pause(): void {}
  load(): void {}
  removeEventListener(): void {}

  animate(keyframes: unknown): Animation {
    const record = { keyframes, cancelled: false };
    this.animations.push(record);
    return {
      cancel() {
        record.cancelled = true;
      },
    } as unknown as Animation;
  }

  /** Every element under this one, depth first. */
  all(): El[] {
    return this.children.flatMap((c) => [c, ...c.all()]);
  }
}

interface Decoding {
  img: El;
  resolve(): void;
  reject(): void;
}

/**
 * A visual layer on the fake page. Every image created waits for its
 * decode to be settled by the test (`decodes`), unless `cached` names its
 * file: then it is whole at once, as a picture the memory cache holds.
 */
function stageHarness(items: Item[], cached: readonly string[] = []) {
  const decodes: Decoding[] = [];
  const doc = {
    createElement(tag: string) {
      const el = new El(tag);
      if (tag === "img") {
        el.decode = () => {
          if (cached.includes(el.src)) return DECODED;
          return new Promise<void>((resolve, reject) => {
            decodes.push({
              img: el,
              resolve: () => {
                el.complete = true;
                el.naturalWidth = 10;
                resolve();
              },
              reject: () => {
                el.complete = true;
                reject(new Error("broken"));
              },
            });
          });
        };
        // A cached file is whole as soon as its src is set.
        let src = "";
        Object.defineProperty(el, "src", {
          get: () => src,
          set: (value: string) => {
            src = value;
            if (cached.includes(value)) {
              el.complete = true;
              el.naturalWidth = 10;
            }
          },
        });
      }
      return el;
    },
    addEventListener() {},
    removeEventListener() {},
  };
  const stage = new El("div");
  Object.assign(stage, { ownerDocument: doc });
  const manifest = {
    schemaVersion: 1,
    width: 960,
    height: 540,
    items,
  } as unknown as Manifest;
  // Each stack that held the screen back and went in (`onStackDrawn`),
  // with the pictures drawn as it was told.
  const drawnTold: string[][] = [];
  const layer = createVisualLayer(stage as unknown as HTMLElement, manifest, {
    onVideoEnded() {},
    onStackDrawn() {
      drawnTold.push(drawn());
    },
  });
  let arrival = 0;
  const show = (
    index: number,
    {
      skipping = false,
      kind = "read" as "read" | "nav",
    }: { skipping?: boolean; kind?: "read" | "nav" } = {},
  ): void => {
    let visual = index;
    while (items[visual].type === "text") visual -= 1;
    arrival += 1;
    layer.update(
      items[visual],
      {
        cursor: index,
        frontier: index + 1,
        settled: false,
        skipping,
        transition: "advance",
      } as never,
      { number: arrival, kind } as never,
    );
  };
  const byId = (id: string): El | undefined =>
    stage.all().find((el) => el.id === id);
  /** The pictures drawn on the stage, in order: plain, or a stack's. */
  const drawn = (): string[] =>
    stage
      .all()
      .filter((el) => el.tag === "img" && el.style.visibility !== "hidden")
      .map((el) => el.src);
  /** The decodes of the stage's own pictures, not the preloader's. */
  const stageDecodes = (): Decoding[] =>
    decodes.filter((d) => d.img.className.startsWith("visual-layer"));
  const settleAll = async (): Promise<void> => {
    for (const d of decodes.splice(0)) d.resolve();
    await flush();
  };
  return {
    layer,
    stage,
    show,
    byId,
    drawn,
    stageDecodes,
    settleAll,
    drawnTold,
  };
}

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

describe("drawing a layered picture", () => {
  it("draws the stack in a stage box: the picture fills it, each layer placed by percentages", async () => {
    const { show, byId, settleAll, stage } = stageHarness([scene()]);
    show(0);
    await settleAll();
    const wrapper = byId("visual-layers");
    expect(wrapper?.className).toBe("visual visual-layered");
    expect(stage.children).toEqual([wrapper]);
    const box = wrapper?.children[0];
    expect(box?.className).toBe("visual-layers");
    expect(box?.style["--k-stage-w"]).toBe("960");
    expect(box?.style["--k-stage-h"]).toBe("540");
    const [bg, first, second] = box?.children ?? [];
    expect(bg.id).toBe("visual-image");
    expect(bg.src).toBe("room.jpg");
    expect(bg.className).toBe("visual-layer-background");
    expect([first.src, second.src]).toEqual(["ines.png", "mei.png"]);
    const at = layerBox(ines, 960, 540);
    expect(first.style).toMatchObject({
      left: `${at.left}%`,
      top: `${at.top}%`,
      width: `${at.width}%`,
      height: `${at.height}%`,
    });
  });

  it("is drawn only once its picture and every layer have decoded; the picture before stays meanwhile", async () => {
    const { show, drawn, stageDecodes, settleAll } = stageHarness([
      { id: "before", type: "image", file: "before.jpg" },
      scene(),
    ]);
    show(0);
    expect(drawn()).toEqual(["before.jpg"]);
    show(1);
    const decodes = stageDecodes();
    expect(decodes.map((d) => d.img.src)).toEqual([
      "room.jpg",
      "ines.png",
      "mei.png",
    ]);
    decodes[0].resolve();
    decodes[2].resolve();
    await flush();
    expect(drawn()).toEqual(["before.jpg"]); // no half-built scene
    await settleAll();
    expect(drawn()).toEqual(["room.jpg", "ines.png", "mei.png"]);
  });

  it("goes in at once when the cache holds every picture whole", () => {
    const { show, drawn } = stageHarness(
      [scene()],
      ["room.jpg", "ines.png", "mei.png"],
    );
    show(0);
    expect(drawn()).toEqual(["room.jpg", "ines.png", "mei.png"]);
  });

  it("a layer that fails to load is left out, the rest drawn", async () => {
    const { show, drawn, stageDecodes, settleAll } = stageHarness([scene()]);
    show(0);
    stageDecodes()[1].reject();
    await settleAll();
    expect(drawn()).toEqual(["room.jpg", "mei.png"]);
  });

  it("a stack still decoding is forgotten when another picture is drawn first", async () => {
    const { show, drawn, settleAll } = stageHarness([
      scene(),
      { id: "next", type: "image", file: "next.jpg" },
    ]);
    show(0);
    show(1);
    await settleAll();
    expect(drawn()).toEqual(["next.jpg"]);
  });

  it("reading on to a line over it changes nothing; one sprite changed draws a new stack", async () => {
    const changed = scene({
      id: "scene-2",
      layers: [ines, { ...mei, file: "mei-smile.png" }],
    });
    const { show, drawn, byId, settleAll } = stageHarness([
      scene(),
      { id: "line", type: "text", text: "A line." },
      changed,
    ]);
    show(0);
    await settleAll();
    const first = byId("visual-layers");
    show(1);
    await settleAll();
    expect(byId("visual-layers")).toBe(first);
    show(2);
    await settleAll();
    expect(byId("visual-layers")).not.toBe(first);
    expect(drawn()).toEqual(["room.jpg", "ines.png", "mei-smile.png"]);
  });

  it("a plain picture after it takes its place, the stack gone", async () => {
    const { show, drawn, byId, settleAll } = stageHarness(
      [scene(), { id: "plain", type: "image", file: "plain.jpg" }],
      ["plain.jpg"],
    );
    show(0);
    await settleAll();
    show(1);
    expect(byId("visual-layers")).toBeUndefined();
    expect(drawn()).toEqual(["plain.jpg"]);
    expect(byId("visual-image")?.src).toBe("plain.jpg");
  });

  it("a language switch redraws the stack with the language's layer", async () => {
    const { layer, show, drawn, settleAll } = stageHarness([scene()]);
    show(0);
    await settleAll();
    layer.setPictures(
      pictureResolver({
        language: "de",
        files: { "ines.png": "lang/de/media/ines.png" },
      } as never),
    );
    show(0);
    await settleAll();
    expect(drawn()).toEqual(["room.jpg", "lang/de/media/ines.png", "mei.png"]);
  });
});

describe("holding the screen back while a stack decodes (the one-item frame rule)", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("says a stack is pending until it goes in, then tells the shell in the task that drew it", async () => {
    const { layer, show, drawn, stageDecodes, settleAll, drawnTold } =
      stageHarness([
        { id: "before", type: "image", file: "before.jpg" },
        scene(),
      ]);
    show(0);
    expect(layer.stackPending()).toBe(false);
    show(1);
    expect(layer.stackPending()).toBe(true);
    stageDecodes()[0].resolve();
    await flush();
    expect(layer.stackPending()).toBe(true);
    expect(drawnTold).toEqual([]);
    await settleAll();
    expect(layer.stackPending()).toBe(false);
    // Told once, with the whole stack already on the stage.
    expect(drawnTold).toEqual([["room.jpg", "ines.png", "mei.png"]]);
    expect(drawn()).toEqual(["room.jpg", "ines.png", "mei.png"]);
  });

  it("a stack drawn at once, from pictures the cache holds whole, is never pending nor told", () => {
    const { layer, show, drawnTold } = stageHarness(
      [scene()],
      ["room.jpg", "ines.png", "mei.png"],
    );
    show(0);
    expect(layer.stackPending()).toBe(false);
    expect(drawnTold).toEqual([]);
  });

  it("a failing layer does not hold it: the stack goes in without it and the shell is told", async () => {
    const { layer, show, stageDecodes, settleAll, drawnTold } = stageHarness([
      scene(),
    ]);
    show(0);
    stageDecodes()[2].reject();
    await settleAll();
    expect(layer.stackPending()).toBe(false);
    expect(drawnTold).toEqual([["room.jpg", "ines.png"]]);
  });

  it("a layer still loading after STACK_WAIT_MS no longer holds it: the stack goes in as it stands", async () => {
    vi.useFakeTimers();
    const { layer, show, drawn, stageDecodes, drawnTold } = stageHarness([
      { id: "before", type: "image", file: "before.jpg" },
      scene(),
    ]);
    show(0);
    show(1);
    stageDecodes()[0].resolve();
    stageDecodes()[1].resolve();
    await vi.advanceTimersByTimeAsync(STACK_WAIT_MS - 1);
    expect(layer.stackPending()).toBe(true);
    expect(drawn()).toEqual(["before.jpg"]);
    await vi.advanceTimersByTimeAsync(1);
    expect(layer.stackPending()).toBe(false);
    expect(drawnTold).toHaveLength(1);
    expect(drawn()).toEqual(["room.jpg", "ines.png", "mei.png"]);
    // Its late decode changes nothing more.
    stageDecodes()[2].resolve();
    await vi.advanceTimersByTimeAsync(0);
    expect(drawnTold).toHaveLength(1);
  });

  it("a stack forgotten for another picture is no longer pending and is never told", async () => {
    vi.useFakeTimers();
    const { layer, show, settleAll, drawnTold } = stageHarness(
      [scene(), { id: "next", type: "image", file: "next.jpg" }],
      ["next.jpg"],
    );
    show(0);
    show(1);
    expect(layer.stackPending()).toBe(false);
    const settled = settleAll();
    await vi.advanceTimersByTimeAsync(STACK_WAIT_MS);
    await settled;
    expect(drawnTold).toEqual([]);
  });
});

describe("a transition into a layered picture", () => {
  const dissolving = scene({
    id: "scene-2",
    layers: [ines, { ...mei, file: "mei-smile.png" }],
    transition: { kind: "dissolve", seconds: 1 },
  });

  it("dissolves the whole stage once the new stack has decoded: old stack beneath, new on top", async () => {
    const { show, stage, byId, settleAll } = stageHarness([
      scene(),
      dissolving,
    ]);
    show(0);
    await settleAll();
    const old = byId("visual-layers");
    show(1);
    // Decoding: the old stack stays as it is, nothing ramps yet.
    expect(byId("visual-layers")).toBe(old);
    expect(old?.animations).toEqual([]);
    await settleAll();
    const incoming = byId("visual-layers");
    expect(incoming).not.toBe(old);
    expect(byId("visual-outgoing")).toBe(old);
    expect(stage.children).toEqual([old, incoming]);
    expect(incoming?.animations).toHaveLength(1);
    expect(incoming?.animations[0].keyframes).toEqual([
      { opacity: 0 },
      { opacity: 1 },
    ]);
    // One `#visual-image`: the incoming background.
    expect(stage.all().filter((el) => el.id === "visual-image")).toEqual([
      incoming?.children[0].children[0],
    ]);
    expect(old?.style.position).toBe("absolute");
  });

  it("a plain picture dissolving in takes the stack out as its outgoing picture", async () => {
    const { show, stage, byId, settleAll } = stageHarness(
      [
        scene(),
        {
          id: "plain",
          type: "image",
          file: "plain.jpg",
          transition: { kind: "dissolve", seconds: 1 },
        },
      ],
      ["plain.jpg"],
    );
    show(0);
    await settleAll();
    const old = byId("visual-layers");
    show(1);
    expect(byId("visual-outgoing")).toBe(old);
    expect(byId("visual-image")?.src).toBe("plain.jpg");
    expect(stage.children[0]).toBe(old);
  });

  it("cuts when skip runs while the stack decodes", async () => {
    const { show, byId, settleAll, stage } = stageHarness([
      scene(),
      dissolving,
    ]);
    show(0);
    await settleAll();
    show(1);
    show(1, { skipping: true });
    await settleAll();
    expect(byId("visual-outgoing")).toBeUndefined();
    expect(stage.children).toHaveLength(1);
    expect(byId("visual-layers")?.animations).toEqual([]);
  });

  it("cuts on a jump (a nav arrival), as every transition does", async () => {
    const { show, byId, settleAll } = stageHarness([scene(), dissolving]);
    show(0);
    await settleAll();
    show(1, { kind: "nav" });
    await settleAll();
    expect(byId("visual-outgoing")).toBeUndefined();
    expect(byId("visual-layers")?.animations).toEqual([]);
  });
});

describe("capturing a layered picture (the b thumbnail)", () => {
  /** A canvas that records what it draws. */
  function recordingCanvas() {
    const draws: { src: string; box: number[] }[] = [];
    const canvas = {
      width: 0,
      height: 0,
      getContext: () => ({
        drawImage(img: { src: string }, ...box: number[]) {
          draws.push({ src: img.src, box });
        },
      }),
      addEventListener() {},
      toBlob(done: (blob: Blob | null) => void) {
        done(new Blob(["jpeg"]));
      },
    };
    return { draws, canvas };
  }

  const part = (src: string, x: number, y: number, w: number, h: number) => ({
    element: { src, naturalWidth: 10 } as unknown as HTMLImageElement,
    x,
    y,
    width: w,
    height: h,
  });

  it("paints the picture then every layer, each scaled from the stage to the thumbnail", async () => {
    const { draws, canvas } = recordingCanvas();
    const stack: LayeredPicture = {
      kind: "layers",
      width: 960,
      height: 540,
      parts: [
        part("room.jpg", 0, 0, 960, 540),
        part("ines.png", 100, 60, 200, 480),
        part("mei.png", 620, 40, 240, 500),
      ],
    };
    const blob = await captureVisualThumbnail(stack, {
      createCanvas: () => canvas as unknown as HTMLCanvasElement,
      createImage: () => ({}) as HTMLImageElement,
    });
    expect(blob).not.toBeNull();
    expect([canvas.width, canvas.height]).toEqual([480, 270]);
    expect(draws).toEqual([
      { src: "room.jpg", box: [0, 0, 480, 270] },
      { src: "ines.png", box: [50, 30, 100, 240] },
      { src: "mei.png", box: [310, 20, 120, 250] },
    ]);
  });

  it("the visual layer hands capture the stack it draws", async () => {
    const { layer, show, settleAll } = stageHarness([scene()]);
    show(0);
    await settleAll();
    const visual = layer.currentVisual() as LayeredPicture;
    expect(visual.kind).toBe("layers");
    expect([visual.width, visual.height]).toEqual([960, 540]);
    expect(visual.parts.map((p) => [p.element?.src, p.x, p.y])).toEqual([
      ["room.jpg", 0, 0],
      ["ines.png", 100, 60],
      ["mei.png", 620, 40],
    ]);
  });

  it("leaves out a picture that did not load; nothing at all painted is no capture", () => {
    const draws: string[] = [];
    const ctx = {
      drawImage(img: HTMLImageElement) {
        draws.push(img.src);
      },
    };
    const broken = part("ines.png", 0, 0, 1, 1);
    Object.assign(broken.element, { naturalWidth: 0 });
    const stack: LayeredPicture = {
      kind: "layers",
      width: 960,
      height: 540,
      parts: [part("room.jpg", 0, 0, 960, 540), broken],
    };
    expect(drawStack(ctx, stack, 480, 270)).toBe(true);
    expect(draws).toEqual(["room.jpg"]);
    expect(drawStack(ctx, { ...stack, parts: [broken] }, 480, 270)).toBe(false);
  });
});

describe("a bookmark card's still of a layered picture", () => {
  it("is the whole stack in the stage's size, shrunk once per stack", async () => {
    const items: Item[] = [
      scene(),
      { id: "line", type: "text", text: "A line." },
      scene({ id: "again" }),
    ];
    expect(stackStill(items[0], { width: 960, height: 540 })).toEqual({
      width: 960,
      height: 540,
      parts: [
        { src: "room.jpg", x: 0, y: 0, width: 960, height: 540 },
        { src: "ines.png", x: 100, y: 60, width: 200, height: 480 },
        { src: "mei.png", x: 620, y: 40, width: 240, height: 500 },
      ],
    });
    const asked: { src: string; stack: StackStill | null | undefined }[] = [];
    const made = { tag: "canvas" } as unknown as HTMLElement;
    const doc = {
      createElement: () => ({ setAttribute() {} }),
    } as unknown as Document;
    const picture = cardPictures({
      doc,
      items,
      itemIndex: (row) => items.findIndex((it) => it.id === row.itemId),
      visualIndex: (index) => (items[index].type === "text" ? 0 : index),
      readCapture: () => Promise.resolve(null),
      stage: { width: 960, height: 540 },
      shrink: (src, stack) => {
        asked.push({ src, stack });
        return Promise.resolve(() =>
          Object.assign(Object.create(made), { setAttribute() {} }),
        );
      },
    });
    const row = (itemId: string) =>
      ({ itemId, hasThumb: false }) as unknown as Parameters<typeof picture>[0];
    await picture(row("scene-1"));
    await picture(row("line"));
    await picture(row("again"));
    expect(asked).toHaveLength(1);
    expect(asked[0].src).toBe("room.jpg");
    expect(asked[0].stack?.parts.map((p) => p.src)).toEqual([
      "room.jpg",
      "ines.png",
      "mei.png",
    ]);
  });

  it("is the picture alone for an item without layers", () => {
    expect(
      stackStill(
        { id: "p", type: "image", file: "p.jpg" },
        { width: 960, height: 540 },
      ),
    ).toBeNull();
  });
});
