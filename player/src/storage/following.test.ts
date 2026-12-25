import { describe, expect, it } from "vitest";
import type { FollowRecord, MachineContext } from "../machine/types";
import { type SavedFollowing, sanitizeFollowing } from "./following";
import { sanitizeContext } from "./idb";
import { createContextCodec } from "./ids";
import { createMemoryStorage } from "./memory";
import type { SavedContext } from "./types";

// What Play all routes is following, as a save holds it (docs/plan.md Phase
// 69 item 2): the same record by ids, each piece dropped that names
// something the manifest lacks or that is malformed.

const ITEMS = ["s0", "a0", "b0", "m0", "x0", "y0", "e0"].map((id) => ({
  id,
  type: "text" as const,
  text: id,
}));
const BRANCHES = [
  {
    id: "door",
    after: "s0",
    prompt: "door",
    routes: [
      { id: "a", label: "a", start: "a0", end: "a0", result: "continue" },
      { id: "b", label: "b", start: "b0", end: "b0" },
    ],
    continuingRoute: "b",
    continueAt: "m0",
  },
  {
    id: "hall",
    after: "m0",
    prompt: "hall",
    follows: "door",
    routes: [
      {
        id: "x",
        label: "x",
        start: "x0",
        end: "x0",
        result: "continue",
        when: ["a"],
      },
      { id: "y", label: "y", start: "y0", end: "y0" },
    ],
    continuingRoute: "y",
    continueAt: "e0",
  },
] as const;

const DETOUR = {
  decision: 1,
  route: 0,
  since: 3,
  reading: 2,
  entered: true,
  exit: -1,
  picks: [
    { decision: 0, route: 1 },
    { decision: 1, route: -1 },
  ],
  at: 5,
  stack: [{ decision: 1, route: 1 }],
} as const;
const RECORD: FollowRecord = {
  turn: 3,
  reading: 3,
  choices: [
    { decision: 0, route: 1, first: 1, since: 2, done: true },
    { decision: 0, route: 0, first: 1, since: 3, again: true },
  ],
  reads: [
    { from: 0, to: 0, turn: 0 },
    { from: 1, to: 3, turn: 2 },
  ],
  detours: [DETOUR],
  exits: [
    {
      decision: 0,
      route: 0,
      index: 6,
      offer: 1,
      stack: [],
      picks: [{ decision: 0, route: 0 }],
    },
  ],
  jumps: [
    {
      from: 1,
      to: 3,
      reading: 2,
      picks: [{ decision: 1, route: -1 }],
      detours: [DETOUR],
    },
  ],
  over: 6,
  asked: { decision: 1, route: 0 },
};
const context = (following?: FollowRecord): MachineContext => ({
  lastShown: 4,
  visited: [0, 1, 3, 4],
  stack: [],
  playedRoutes: [],
  ...(following === undefined ? {} : { following }),
});

const codec = createContextCodec(ITEMS, BRANCHES);
const viaStore = (saved: unknown): SavedContext => {
  const kept = sanitizeContext(JSON.parse(JSON.stringify(saved)));
  if (kept === undefined) throw new Error("the context did not come back");
  return kept;
};

describe("the routes being followed, saved by ids", () => {
  it("come back as they were, through the store's own check", () => {
    const saved = codec.toSaved(context(RECORD));
    expect(saved.following?.detours[0]).toMatchObject({
      decision: "hall",
      route: "x",
      at: "y0",
      exit: null, // the machine's -1: as far as it goes
      picks: [
        { decision: "door", route: "b" },
        { decision: "hall", route: null }, // no pick there
      ],
    });
    expect(codec.fromSaved(viaStore(saved))?.following).toEqual(RECORD);
  });

  it("come back with Play all routes off, where it was turned off and what was in force", () => {
    const parked = { at: 4, picks: [{ decision: 1, route: -1 }] };
    for (const off of [parked, { at: 4 }]) {
      const saved = codec.toSaved(context({ ...RECORD, parked: off }));
      expect(saved.following?.parked?.at).toBe("x0");
      const back = codec.fromSaved(viaStore(saved))?.following;
      expect(back).toEqual({ ...RECORD, parked: off });
    }
    // An item no longer there, or no text: only that piece goes.
    const { following } = codec.toSaved(context({ ...RECORD, parked }));
    const { parked: _, ...rest } = following as SavedFollowing;
    for (const at of ["gone", 7]) {
      const saved = {
        ...codec.toSaved(context()),
        following: { ...rest, parked: { at } },
      };
      expect(codec.fromSaved(viaStore(saved))?.following).toEqual(RECORD);
    }
  });

  it("are left out of a save that has none, and of one read from an older version", () => {
    const saved = codec.toSaved(context());
    expect(saved).not.toHaveProperty("following");
    expect(viaStore(saved)).not.toHaveProperty("following");
    expect(codec.fromSaved(viaStore(saved))).not.toHaveProperty("following");
  });

  it("are copied by the in-memory store, not shared", async () => {
    const store = createMemoryStorage();
    const saved = codec.toSaved(context(RECORD));
    await store.saveState({ ctx: saved });
    const back = (await store.loadState())?.ctx?.following;
    expect(back).toEqual(saved.following);
    expect(back).not.toBe(saved.following);
  });

  it("keep what a changed manifest still has", () => {
    const saved = codec.toSaved(context(RECORD));
    // The new version has no `hall`, and no `b0`.
    const fewer = createContextCodec(
      ITEMS.filter(({ id }) => id !== "b0"),
      [
        {
          ...BRANCHES[0],
          routes: [
            { id: "a", label: "a", start: "a0", end: "a0" },
            { id: "c", label: "c", start: "x0", end: "x0" },
          ],
          continuingRoute: "c",
          continueAt: "y0",
        },
      ],
    );
    expect(fewer.fromSaved(viaStore(saved))?.following).toEqual({
      turn: 3,
      reading: 3,
      // Route b is gone, and `m0` moved up one.
      choices: [{ decision: 0, route: 0, first: 1, since: 3, again: true }],
      reads: [
        { from: 0, to: 0, turn: 0 },
        { from: 1, to: 2, turn: 2 },
      ],
      detours: [],
      exits: [],
      jumps: [],
      over: 5,
    });
  });
});

describe("a stored record that is malformed", () => {
  const good = codec.toSaved(context(RECORD)).following as SavedFollowing;

  it("is none at all without its turns, or when it is no object", () => {
    for (const raw of [
      null,
      7,
      "x",
      [],
      { ...good, turn: "3" },
      { ...good, turn: -1 },
      { ...good, reading: undefined },
      { ...good, reading: 1.5 },
    ])
      expect(sanitizeFollowing(raw)).toBeUndefined();
  });

  it("loses each bad piece and keeps the rest", () => {
    const [detour] = good.detours;
    const [exit] = good.exits;
    const [jump] = good.jumps;
    const read = sanitizeFollowing({
      ...good,
      choices: [...good.choices, null, { decision: "door" }, 3],
      reads: [...good.reads, { from: "s0", to: 4, turn: 1 }],
      detours: [
        detour,
        { ...detour, picks: "none" },
        { ...detour, stack: [{ decision: 1 }] },
        { ...detour, at: 5 },
        { ...detour, since: null },
      ],
      exits: [exit, { ...exit, index: 6 }, { ...exit, picks: [null] }],
      jumps: [jump, { ...jump, to: undefined }, { ...jump, detours: [{}] }],
      over: 9,
      asked: { decision: "hall" },
    });
    const { over, asked, ...rest } = good;
    expect(asked).toEqual({ decision: "hall", route: "x" });
    expect(over).toBe("e0");
    expect(read).toEqual(rest);
    expect(sanitizeFollowing({ turn: 0, reading: 0 })).toEqual({
      turn: 0,
      reading: 0,
      choices: [],
      reads: [],
      detours: [],
      exits: [],
      jumps: [],
    });
  });
});
