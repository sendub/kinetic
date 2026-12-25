import { describe, expect, it } from "vitest";
import type { Item } from "../machine/types";
import { mayPass, skipFiles, skipStill, upcomingSkipFiles } from "./skipstill";

// What a skip shows of each item (docs/plan.md Phase 69 item 4).

const picture = (id: string, extra: Partial<Item> = {}): Item =>
  ({ id, type: "image", file: `${id}.jpg`, ...extra }) as Item;
const line = (id: string, extra: Partial<Item> = {}): Item =>
  ({ id, type: "text", text: "Rain on the quay.", ...extra }) as Item;
const box = { x: 0, y: 0, width: 10, height: 10 };
const blank = (path: string) => path.startsWith("black");

const FLIPS: Item = {
  id: "flips",
  type: "animation",
  frames: ["black.jpg", "f1.jpg", "f2.jpg"],
  fps: 10,
  loopCount: 1,
};

describe("skipStill and skipFiles", () => {
  it("an animation stands at its first frame, or its last where that is black", () => {
    expect(skipStill(FLIPS)).toBe("black.jpg");
    expect(skipStill(FLIPS, false, blank)).toBe("f2.jpg");
  });

  it("a video is its poster, never its file", () => {
    const clip = {
      id: "clip",
      type: "video",
      file: "clip.mp4",
      poster: "clip.jpg",
      durationSeconds: 3,
    } as Item;
    expect(skipFiles(clip)).toEqual(["clip.jpg"]);
  });

  it("a layered picture is its background and one picture of each layer, in the shown language", () => {
    const item = picture("room", {
      layers: [
        { file: "eve.png", ...box, layers: [{ file: "hat.png", ...box }] },
        { frames: ["w0.png", "w1.png"], fps: 5, loopCount: 1, ...box },
      ],
    } as Partial<Item>);
    const french = (path: string) =>
      path === "room.jpg" ? "lang/fr/room.jpg" : path;
    expect(skipFiles(item, false, french)).toEqual([
      "lang/fr/room.jpg",
      "eve.png",
      "hat.png",
      "w1.png",
    ]);
  });
});

describe("mayPass", () => {
  it("only a picture alone: no line of its own or after it, nothing over it", () => {
    const items = [
      picture("a"),
      picture("b"),
      line("b-1"),
      picture("c", { text: "Night." }),
      picture("d", { layers: [{ file: "eve.png", ...box }] } as Partial<Item>),
      picture("e"),
    ];
    expect(items.map((_, i) => mayPass(items, i))).toEqual([
      true,
      false,
      false,
      false,
      false,
      true,
    ]);
  });
});

describe("upcomingSkipFiles", () => {
  const items = [
    picture("a"),
    line("a-1"),
    picture("flash", { moveOn: 0 }),
    picture("black"),
    picture("f0", { moveOn: 0.1 }),
    picture("f1", { moveOn: 0.1 }),
    FLIPS,
    line("over", { layers: [{ file: "eve.png", ...box }] } as Partial<Item>),
    picture("b"),
  ];

  it("names only what the skip will show, that many pictures ahead", () => {
    expect(upcomingSkipFiles(items, 0, 3, undefined, blank)).toEqual([
      "f0.jpg",
      "f2.jpg",
      "eve.png",
    ]);
  });

  it("a flip-book under way has nothing more to show", () => {
    expect(upcomingSkipFiles(items, 4, 1, undefined, blank)).toEqual([
      "f2.jpg",
    ]);
  });

  it("a picture not known to be black is among them", () => {
    expect(upcomingSkipFiles(items, 0, 1)).toEqual(["black.jpg"]);
  });
});
