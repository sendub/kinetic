// Ren'Py text tags in Kinetic text (docs/content-format.md, "Text tags";
// docs/plan.md Phase 57 item 2). Item text, decision prompts, route labels
// and their translations may hold Ren'Py's own text tags, as a converted
// game's lines already do. The player draws `{i}`, `{b}`, `{u}` and `{s}`
// as emphasis, leaves out the tags that only time the text, shows `{p}`
// as a line break, hides the text inside `{alt}` and after `{done}` as
// Ren'Py does, and keeps the inner text of every other tag; `{{` is a
// literal brace. The tags that pace a line (docs/plan.md Phase 66 item 6)
// cut it into parts (`textParts`): `{w}` and `{p}` wait for a key, `{w=N}`
// and `{p=N}` for N seconds, and `{nw}` moves the line on by itself.
//
// This is the player's reading of that rule; the converter's
// (converter/kinetic_extract/text_tags.py) is the Python one, and both
// pass the shared cases in docs/text-tags.json. Pure, no DOM: the overlay
// and the choice screen build elements from `parseTextTags`'s runs
// (render/tagged.ts), and every summary, count and hold reads
// `shownText`.

/** The honoured tags, in the order a run's `style` lists them. */
const HONOURED = ["i", "b", "u", "s"] as const;
/** One of the honoured tags: italic, bold, underlined, struck through. */
export type Emphasis = (typeof HONOURED)[number];
/** Tags that only time the text: left out of the drawn text. */
const TIMING = new Set(["w", "nw", "fast", "cps"]);
/** `{p}` waits for a click in Ren'Py, then breaks the line. */
const BREAK = "p";
/** The tags that end a part: `{w}` and `{p}`, with or without a time. */
const PAUSE = "w";
/** A pause's time: seconds, digits with an optional fraction. */
const SECONDS = /^(?:\d+(?:\.\d*)?|\.\d+)$/;
/** Text for screen readers only: nothing between `{alt}` and `{/alt}` shows. */
const ALT = "alt";
/** Nothing after `{done}` shows. */
const DONE = "done";
/** Every other tag Ren'Py defines: the tag goes, its inner text stays. */
const OTHER = new Set([
  "a",
  "alpha",
  "axis",
  "clear",
  "color",
  "feature",
  "font",
  "image",
  "instance",
  "k",
  "noalt",
  "outlinecolor",
  "plain",
  "rb",
  "rt",
  "shader",
  "size",
  "space",
  "vspace",
]);
/** The paired tags that count opens and closes. */
const CHECKED = new Set<string>([...HONOURED, ALT]);
/** How many code points of an unterminated tag a problem quotes. */
const UNTERMINATED_QUOTE = 20;

/**
 * A stretch of shown text in one style: `style` holds the letters of the
 * honoured tags in effect, in the order i, b, u, s ("" for none). A `{p}`
 * is a "\n" in the text.
 */
export interface TextRun {
  readonly text: string;
  readonly style: string;
}

/** Something in the tags a writer would want to know about. */
export interface TagProblem {
  readonly kind:
    | "unknown"
    | "unclosed"
    | "not-open"
    | "crossed"
    | "unterminated"
    | "bad-time";
  /** The tag as written; an unterminated one is cut to 20 code points. */
  readonly tag: string;
  /** For a crossed closer: the tag it leaves open, as written. */
  readonly other?: string;
}

/** A text read for its tags: the runs drawn and the problems met. */
export interface ParsedText {
  readonly runs: readonly TextRun[];
  /** In text order, unclosed tags last. */
  readonly problems: readonly TagProblem[];
}

/**
 * What ends a part of a line (`textParts`): a key (Space, or auto-forward's
 * text hold), a number of seconds (`{w=N}`, `{p=N}`, or on a `{nw}` line's
 * last part a timed pause at its end), or on a `{nw}` line's last part
 * `"hold"`: it moves on by itself after its text hold.
 */
export type PartWait = "key" | "hold" | number;

/**
 * One part of a line: the text up to `end` (an index into the text, the
 * `{` of the tag that ends the part; the text's length for the last part),
 * which shows `length` code points, and what ends it.
 */
export interface TextPart {
  readonly end: number;
  readonly length: number;
  readonly wait: PartWait;
}

/** A pause tag met while reading (`readTags`). */
interface Mark {
  /** The index of the tag's `{` in the text. */
  readonly at: number;
  /** The code points shown before it. */
  readonly count: number;
  wait: "key" | number;
}

/** Everything one reading of a text finds (`readTags`). */
interface Reading extends ParsedText {
  /** The shown text, one code point per entry. */
  readonly shown: readonly string[];
  /** The pause tags after the last `{fast}`, outside `{done}`. */
  readonly marks: readonly Mark[];
  /** The code points shown at the last `{fast}` (0 for none). */
  readonly base: number;
  /** The code points shown at the last `{nw}` after it, or -1 for none. */
  readonly noWait: number;
}

/**
 * Pure: `text` read for its tags, as docs/content-format.md "Text tags"
 * says. Adjacent runs differ in style and none is empty.
 */
export function parseTextTags(text: string): ParsedText {
  const { runs, problems } = readTags(text);
  return { runs, problems };
}

/** One reading of `text`'s tags: `parseTextTags` and `textParts`. */
function readTags(text: string): Reading {
  const runs: TextRun[] = [];
  const problems: TagProblem[] = [];
  const counts = new Map<string, number>([...CHECKED].map((n) => [n, 0]));
  const stack: { name: string; tag: string }[] = [];
  const shown: string[] = [];
  let marks: Mark[] = [];
  let base = 0;
  let noWait = -1;
  let done = false;
  let buf = "";

  const show = (chars: string): void => {
    if (done || counts.get(ALT) !== 0) return;
    buf += chars;
    for (const char of chars) shown.push(char);
  };
  const style = (): string =>
    HONOURED.filter((name) => (counts.get(name) ?? 0) > 0).join("");
  const flush = (): void => {
    if (buf === "") return;
    const current = style();
    const last = runs[runs.length - 1];
    if (last !== undefined && last.style === current) {
      runs[runs.length - 1] = { text: last.text + buf, style: current };
    } else {
      runs.push({ text: buf, style: current });
    }
    buf = "";
  };

  let i = 0;
  const n = text.length;
  while (i < n) {
    const open = text.indexOf("{", i);
    if (open < 0) {
      show(text.slice(i));
      break;
    }
    if (open > i) show(text.slice(i, open));
    i = open;
    if (text[i + 1] === "{") {
      show("{");
      i += 2;
      continue;
    }
    const end = text.indexOf("}", i + 1);
    if (end < 0) {
      const quoted = Array.from(text.slice(i))
        .slice(0, UNTERMINATED_QUOTE)
        .join("");
      problems.push({ kind: "unterminated", tag: quoted });
      show(text.slice(i));
      break;
    }
    const content = text.slice(i + 1, end);
    const tag = text.slice(i, end + 1);
    i = end + 1;
    if (content.startsWith("#")) continue; // a comment
    const closer = content.startsWith("/");
    const body = closer ? content.slice(1) : content;
    const eq = body.indexOf("=");
    const name = eq < 0 ? body : body.slice(0, eq);
    if (CHECKED.has(name)) {
      flush();
      const count = counts.get(name) ?? 0;
      if (!closer) {
        counts.set(name, count + 1);
        stack.push({ name, tag });
      } else if (count === 0) {
        problems.push({ kind: "not-open", tag });
      } else {
        counts.set(name, count - 1);
        let at = stack.length - 1;
        while (stack[at].name !== name) at -= 1;
        if (at < stack.length - 1) {
          problems.push({
            kind: "crossed",
            tag,
            other: stack[stack.length - 1].tag,
          });
        }
        stack.splice(at, 1);
      }
      continue;
    }
    if ((name === PAUSE || name === BREAK) && !closer) {
      // A part ends here (`textParts`); after `{done}` nothing shows, so
      // nothing waits, as in Ren'Py.
      let wait: "key" | number = "key";
      if (eq >= 0) {
        const value = body.slice(eq + 1);
        if (SECONDS.test(value)) wait = Number(value);
        else problems.push({ kind: "bad-time", tag });
      }
      if (!done) marks.push({ at: open, count: shown.length, wait });
      if (name === BREAK) show("\n");
      continue;
    }
    if (name === "fast" && !closer) {
      // The text before it shows at once: its pauses and `{nw}` go.
      marks = [];
      base = shown.length;
      noWait = -1;
      continue;
    }
    if (name === "nw" && !closer) {
      noWait = shown.length;
      continue;
    }
    if (name === DONE && !closer) {
      flush();
      done = true;
      continue;
    }
    // Timing and other tags, a closing `{/p}` or `{/done}`, and the style
    // tag `{=name}`: left out.
    if (TIMING.has(name) || OTHER.has(name)) continue;
    if (name === BREAK || name === DONE || (name === "" && eq >= 0)) continue;
    problems.push({ kind: "unknown", tag });
  }
  flush();
  for (const open of stack) problems.push({ kind: "unclosed", tag: open.tag });
  return { runs, problems, shown, marks, base, noWait };
}

/**
 * Pure: the parts reading on shows `text` in (docs/content-format.md,
 * "Text tags"), at least one. Each `{w}`, `{w=N}`, `{p}` or `{p=N}` ends a
 * part, as in Ren'Py, except:
 *
 * - the pauses before the last `{fast}`, and those after `{done}`, end
 *   none: the text before `{fast}` shows at once;
 * - pauses with nothing shown between them are one: a key wait if any of
 *   them waits for a key, else their times added;
 * - a part shows something new: a pause with only spaces and line breaks
 *   shown since the part before (or the text's start, or its `{fast}`) ends
 *   no part, and nor does one with only those after it.
 *
 * The last part waits for a key, unless a `{nw}` has no code point shown
 * after it (and no `{fast}`): then it moves on after its text hold
 * (`"hold"`), or after a timed pause at the end of the text, whose seconds
 * it waits. A `{nw}` with text after it is the end of a line an `extend`
 * line continues (the converter joins the two into one item), and Ren'Py
 * shows that continuation at once.
 */
export function textParts(text: string): readonly TextPart[] {
  if (!text.includes("{")) {
    let length = 0;
    for (const _ of text) length += 1;
    return [{ end: text.length, length, wait: "key" }];
  }
  const { shown, marks, base, noWait } = readTags(text);
  const blank = (from: number, to: number): boolean =>
    shown.slice(from, to).join("").trim() === "";
  const kept: Mark[] = [];
  for (const mark of marks) {
    const last = kept[kept.length - 1];
    if (last !== undefined && last.count === mark.count) {
      last.wait =
        last.wait === "key" || mark.wait === "key"
          ? "key"
          : last.wait + mark.wait;
      continue;
    }
    if (blank(last?.count ?? base, mark.count)) continue;
    kept.push({ ...mark });
  }
  let wait: PartWait = noWait === shown.length ? "hold" : "key";
  const tail = kept[kept.length - 1];
  if (tail !== undefined && blank(tail.count, shown.length)) {
    kept.pop();
    if (wait === "hold" && typeof tail.wait === "number") wait = tail.wait;
  }
  return [
    ...kept.map((mark) => ({
      end: mark.at,
      length: mark.count,
      wait: mark.wait,
    })),
    { end: text.length, length: shown.length, wait },
  ];
}

/**
 * Pure: the code points the hold of part `index` of `parts` counts: those
 * it shows that no earlier hold counted, its own and those of the timed
 * parts just before it (docs/content-format.md, "Timing").
 */
export function heldLength(parts: readonly TextPart[], index: number): number {
  let from = 0;
  for (let k = index - 1; k >= 0; k -= 1) {
    if (typeof parts[k].wait !== "number") {
      from = parts[k].length;
      break;
    }
  }
  return parts[index].length - from;
}

/**
 * Pure: `text` as shown, without style: tags read, `{p}` a "\n". What a
 * summary draws (the branch map, a route pill) and what tools compare
 * with the drawn line. A text with no `{` is returned as it is.
 */
export function shownText(text: string): string {
  if (!text.includes("{")) return text;
  return parseTextTags(text)
    .runs.map((run) => run.text)
    .join("");
}

/**
 * Pure: the code points `text` shows, the count the hold rule uses
 * (docs/content-format.md, "Timing"): a tag counts nothing, `{p}` one.
 */
export function shownLength(text: string): number {
  let count = 0;
  for (const _ of shownText(text)) count += 1;
  return count;
}
