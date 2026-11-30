// The nearest item at or before a given one along the story's path back
// that answers a test, for each of a few tests at once (docs/plan.md
// Phase 47 item 4, the target sound; Phase 60 item 9r, the picture under a
// line). Pure: the machine (machine.ts) owns the story order and hands this
// module a `StoryPath`; machine/sound.ts asks it for the items setting the
// music and the ambience, the machine for the item whose picture a `text`
// item shows.
//
// Cost: most of a story's backward path is item i to item i - 1. Those
// stretches (runs) are static, so per item the nearest answering item
// inside its own run is precomputed once per test, and a resolution walks
// the path one RUN at a time: only a run's first item asks the machine for
// its step back, which depends on the last picks and the seen set. The
// answer at each run's first item is kept (`memo`) until the machine says
// those inputs changed (`invalidate`, `seen`), so reading on costs one
// lookup per arrival, and a jump costs the run starts between it and the
// nearest kept one, or the nearest run in which every test is answered.

/** The story order a resolution walks, from the machine. */
export interface StoryPath {
  /**
   * True when the step back from item `index` is item `index - 1` whatever
   * the last picks and the seen set: no route starts there, nothing joins
   * into it, and the step forward from `index - 1` is `index`. Static.
   */
  linear(index: number): boolean;
  /**
   * The item before item `index` on the path back (choice screens passed
   * through), or -1 at the start. Reads the current picks and seen set.
   */
  back(index: number): number;
}

export interface PathLookup {
  /**
   * For each test, the nearest item at or before item `index` on the path
   * now that answers it, or -1 when none does back to the start.
   */
  at(index: number): readonly number[];
  /** The picks changed, or the seen set was replaced: forget every answer. */
  invalidate(): void;
  /**
   * Item `index` has just been seen for the first time. The step back from
   * a run's first item reads the seen marks of the items at run edges (a
   * route's first and last item, a decision's `after` item, a join and the
   * item before it), so a first sight of one forgets every answer.
   */
  seen(index: number): void;
}

/**
 * The lookup for `tests` (each true of an item index that answers it) over
 * a story of `count` items. The tables are built here, once.
 */
export function createPathLookup(
  count: number,
  path: StoryPath,
  tests: readonly ((index: number) => boolean)[],
): PathLookup {
  const width = tests.length;
  /** The first item of each item's run. */
  const runStart = new Int32Array(count);
  /** Per test, the nearest item at or before each one, in its run. */
  const inRun = tests.map(() => new Int32Array(count));
  for (let i = 0; i < count; i += 1) {
    const linear = i > 0 && path.linear(i);
    runStart[i] = linear ? runStart[i - 1] : i;
    for (let t = 0; t < width; t += 1) {
      const table = inRun[t];
      table[i] = tests[t](i) ? i : linear ? table[i - 1] : -1;
    }
  }
  const none: readonly number[] = Object.freeze(tests.map(() => -1));
  /** The answers at a run's first item, for the picks and seen set now. */
  const memo = new Map<number, readonly number[]>();

  /** Whether every test is answered inside item `index`'s run. */
  function inside(index: number): boolean {
    for (let t = 0; t < width; t += 1) if (inRun[t][index] < 0) return false;
    return true;
  }

  /** The answers at item `index` given the answers at its run's start. */
  function within(index: number, start: readonly number[]): readonly number[] {
    const answers = new Array<number>(width);
    for (let t = 0; t < width; t += 1) {
      const own = inRun[t][index];
      answers[t] = own >= 0 ? own : start[t];
    }
    return answers;
  }

  /**
   * The answers at run start `start`: walks back run by run to a kept
   * answer, a run answering every test or the story's start, then fills
   * in every run start passed, farthest first. The walk is bounded by the
   * item count, so a malformed branch table whose steps loop ends with no
   * answer rather than hanging.
   */
  function atRunStart(start: number): readonly number[] {
    const known = memo.get(start);
    if (known !== undefined) return known;
    const starts: number[] = [];
    const befores: number[] = [];
    let tail = none;
    for (let at = start; ; ) {
      starts.push(at);
      const before = starts.length > count ? -1 : path.back(at);
      befores.push(before);
      if (before < 0 || inside(before)) break;
      at = runStart[before];
      const kept = memo.get(at);
      if (kept !== undefined) {
        tail = kept;
        break;
      }
    }
    for (let k = starts.length - 1; k >= 0; k -= 1) {
      const before = befores[k];
      const behind = before < 0 ? none : within(before, tail);
      const own = starts[k];
      const answers = within(own, behind);
      memo.set(own, answers);
      tail = answers;
    }
    return tail;
  }

  return {
    at(index) {
      if (inside(index)) return within(index, none);
      return within(index, atRunStart(runStart[index]));
    },
    invalidate() {
      memo.clear();
    },
    seen(index) {
      if (memo.size === 0) return;
      const edge =
        runStart[index] === index ||
        index === count - 1 ||
        runStart[index + 1] === index + 1;
      if (edge) memo.clear();
    },
  };
}
