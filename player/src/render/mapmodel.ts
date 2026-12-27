// The branch map's pure half (docs/plan.md Phase 31): the decision tree laid
// out once per manifest, the reader's marks laid over it on each open, the
// arithmetic of its two views (Full size and Fit, docs/plan.md Phase 41) and
// the remembered view, and the click-to-jump rule. No DOM: the screen
// (render/branchmap.ts) only draws what these return.
//
// Layout, a "subway map": the story runs left to right along a line. A
// stretch of screens with no decision is ONE edge with its screen count. A
// decision is a box; its routes stack downward from the decision's own row,
// each a pill followed by the route's own line (nested decisions included,
// recursively), so a route that holds a nested decision is as tall as that
// decision's routes. Routes that continue (the continuing route, and every
// `continue` route) meet at a join on the decision's row, and the line
// carries on from there: at `continueAt` for a decision with a continuing
// route, past the whole menu region for a pure choice (the machine's own
// flow, docs/content-format.md "Branches"). The join is drawn as a dot
// only where lines meet (Phase 63 item 12g): where a single line arrives
// it runs on through it, and when that line runs straight along the
// decision's own row, the stretches either side share one count line
// (`MapCount`). An ending route stops in an end mark. Every way back to a choice (a `return` route, one whose `returnTo`
// names an enclosing choice, a `return` span, a between-only span) is a
// line of its own over the top (docs/plan.md Phase 63 item 12e): up from
// where it ends, left along a lane above the choice's routes, down onto the
// top of its node with an arrowhead (`waysBack` in `layOutStrip`).
//
// A decision's shared spans (docs/content-format.md, "Branches", `shared`
// and `then`) are drawn once each, after its routes: a box like a pill, on
// a row of its own below every route of the decision, in a column right of
// every route's line, its items one stretch on from it. Each route with
// `then` feeds it: the route's line runs on along its row, then turns down
// to the box (a `feed` line), a route nested in another decision as well
// (its line feeds out past its own decision to the span's). A span's
// result is drawn as a route's is: it joins at its decision's join, goes
// back over the top, or stops in an end mark; a between-only span
// (`between`) goes back, its end offering the choice again whenever reading
// enters it, drawn on its choice's lane, each route going on to it forking
// there. A decision a span holds is drawn on the
// span's line as one inside a route, and the span takes as many rows as
// that needs; a span whose own `then` names another feeds that one's box
// as a route does. A span fed by another, or by a route inside one, is
// laid out on a row below it, its box right of the feeder's end (lines
// are then spaced by what lies between them, so it may share a height
// with a line it does not overlap).
//
// Two rules keep a large game screen-shaped and its connectors short:
//
// - Bands like the systems of a music score (docs/plan.md Phase 41, "Band
//   layout"). The tree is laid out once as one long strip (`layOutStrip`),
//   then cut into bands of a given width (`cutBands`): every parallel line
//   cut at the same x, each band under the one before, `wrapGap` apart
//   between what they draw, as tall as what it draws. A band only moves
//   what it holds: every line keeps the height below the main line it has
//   on the strip, so the two sides of a cut would join edge to edge. A cut
//   falls only where everything crossing it is a straight
//   horizontal line (a stretch, or the straight run of a join or return
//   line): never through a node, a pill, a card, a count, an end mark, a
//   station or a curve, though between two cards of a stretch is fine.
//   Each line a cut crosses leaves its band in a
//   "continues" tick (a stub out past the band's edge, crossed by a slash in
//   the line's colour and weight) and resumes from a matching tick at the
//   next band's left edge (`MapModel.ticks`); a stretch it crosses is drawn
//   as a piece per band (`MapRun.pieces`), and everything else, the "you are
//   here" point and the cards included, follows its piece into its band.
//   Where no cut lies within the width, the band runs on to the first one
//   past it; long rows side by side are laid out with gates between what is
//   on them so that one does (`GATE`, Phase 69 item 3b). The two views pass
//   the width: Full size the map view's own width, so nothing runs off its
//   sides; Fit the width at which the whole map shows largest in the view
//   (`fitWidth`).
// - Endings tuck in. Everything a route nests lies right of its nested
//   decision's box, so the column under a tall route's pill is empty. An
//   ending route (it draws no line to the join) goes on the first row under
//   its decision where it fits in that empty column, instead of under the
//   tallest sibling. Every pill shows its choice number, so the order
//   stays legible either way.
//
// Bookmarks ride on the lines (docs/plan.md Phase 35): each bookmark's card
// sits centred on the line at its screen's place, like beads on a string,
// in story order. A stretch holding bookmarks is as long as its cards side
// by side; stretches without bookmarks keep the compact geometry.
//
// Chapters head the lines (docs/plan.md Phase 61 item 3, Phase 63 item 1):
// a line's stretches are split at each chapter's start, on the line the
// start is on (the main line, a route's, a shared span's), and a chapter's
// heading, a box with its label on a short lead of line at each side,
// sits on the line between the stretch before its start and the one it
// opens, like a station. It takes the same room whatever the reader has
// seen, so the layout never moves as they read; a band cut never falls
// through one.
//
// Lines are spaced by what lies between them (docs/plan.md Phase 42). The
// layout stacks every route's line on a row of the decision it leaves,
// then gives each line, once for the whole strip, its height below the
// main line (`lineOffsets`): `rowH` below the lowest line above it that
// overlaps it in x, more only where a card on one of the two lies over the
// other (`CARD_ABOVE`, `CARD_BELOW`). A card anywhere along a line sets
// that line's height along its whole length, in every band; a card under
// one decision moves nothing under another.
//
// Every position is computed once, from the resolved decision table the
// machine itself uses (`resolveDecisions`), so map indices ARE machine
// indices; the cost is linear in decisions and routes (times nesting depth
// for the tuck shifts, and a logarithm for the lines' spacing), never in
// items, whatever the game's size. Cutting the strip into bands is linear
// in what it draws, at any width.

import { everyWording, formatNumber, t } from "../i18n/catalogue.ts";
import {
  endOutcome,
  type Holder,
  joinsAtContinue,
  type ResolvedDecision,
  resolveDecisions,
  type SpanRef,
} from "../machine/machine";
import { shownText } from "../machine/texttags.ts";
import type { Branch, ContextFrame, Item, RouteSet } from "../machine/types";
import type { MapPlace, SavedMapView } from "../storage/types";
import {
  BUNDLE,
  type Bundle,
  continuationOf,
  type Lane,
  type RouteLines,
  routeLines,
  STRAND,
} from "./routelines";

export type { MapPlace, SavedMapView };

/** A map text as drawn: its text and the language it is in. */
export interface MapShownText {
  readonly text: string;
  readonly lang: string;
}

/**
 * The game's words in the shown language for the map (docs/plan.md Phase
 * 54 item 3), by the machine's decision index and a route's index in it;
 * `base` is the manifest's text, the fallback.
 */
export interface MapWords {
  prompt(decision: number, base: string): MapShownText;
  label(decision: number, route: number, base: string): MapShownText;
  /** A chapter's label, by its index among the resolved chapters. */
  chapter?(chapter: number, base: string): MapShownText;
  /** The first words shown between two items; null when there are none. */
  opening?(start: number, end: number): MapShownText | null;
}

/**
 * Geometry in world units (CSS pixels at scale 1, Full size). Compact
 * (docs/plan.md Phase 35; a size up in Phase 40, the figures 13 px in
 * index.html): at Full size a world unit is a screen pixel sized by the
 * bookmark cards, so a
 * decision is a small "played/total" node and a route a numbered pill;
 * their full text is in the hover tooltip.
 */
export const MAP_GEOMETRY = {
  pad: 40,
  rowH: 42,
  runW: 44,
  decW: 52,
  decH: 28,
  routeW: 32,
  routeH: 24,
  gap: 22,
  /** Space between bands: from what one draws to what the next draws. */
  wrapGap: 40,
} as const;

/**
 * A bookmark's card (Phase 35), world units: at Full size the old `t`
 * screen's thumbnail, 280 x 158, and nothing else (Phase 40: no caption;
 * its time is in the hover tooltip and its label). Cards sit centred on
 * their stretch's line, side by side in story order, `gap` apart, `inset`
 * in from the stretch's ends.
 */
export const CARD = {
  w: 280,
  h: 158,
  thumbH: 158,
  gap: 10,
  pitch: 290,
  inset: 14,
} as const;

/**
 * The room a line's cards take past a row's height (`lineOffsets`): above
 * the line, half a card and a margin; below it, half a card, a margin and
 * the stretch's count line under the cards. Two lines `rowH` apart get
 * this much more between them where a card on one lies over the other.
 */
export const CARD_ABOVE = CARD.h / 2 + 10;
export const CARD_BELOW = CARD.h / 2 + 24;
/** Where a carded stretch's count line sits, below its line. */
export const CARD_COUNT_DY = CARD.h / 2 + 15;

/**
 * A chapter's heading on the main line (Phase 61 item 3), world units: `w`
 * along the line, a `lead` of line at each side and the box between, `h`
 * tall, its label in `font` px type with `pad` inside the box's ends.
 */
export const CHAPTER = { w: 200, h: 24, lead: 10, pad: 8, font: 12 } as const;

/** How far right of a line's end its end mark reaches. */
const END_REACH = 17;
/** How far right of a line's end its end mark's centre sits. */
const END_MARK_DX = 10;

/**
 * A "continues" tick (docs/plan.md Phase 41, "Band layout"), where a band
 * cut crosses a line: the line runs `reach` on past the band's edge, out
 * into its margin, and a slash crosses it there, `rise` above and below the
 * line and `lean` to each side. Out at a band's right edge, the matching
 * one in at the next band's left; both lie outside what the band holds, so
 * they touch nothing in it (`tickPaths`).
 */
export const TICK = { reach: 5, rise: 6, lean: 3 } as const;

/**
 * How far a band cut keeps from a node, a station, an end mark, a curve or
 * a count; between two cards it falls in the middle of their gap.
 */
const CUT_CLEAR = 4;
/** How far a band cut keeps from where two lines meet on one row. */
const CUT_JOINT = 3;
/** The room gates keep past a line's end for its end mark, and a join's. */
const END_MARK_ROOM = END_MARK_DX + 7 + CUT_CLEAR;
const JOIN_ROOM = 5 + CUT_CLEAR;
/** A count's width per character, a share of its type size (a wide digit). */
const COUNT_EM = 0.62;
/**
 * Where long rows run side by side (Phase 69 item 3b), what is on them
 * seldom leaves a place to cut on all of them at once. A main-line decision
 * holding a stretch wider than `GATE.wide` (what a band holds at Full size
 * in a view 1,280 wide) with no such place is laid out with gates: a column
 * each `GATE.step`, two cards' pitches, that everything but a straight line
 * keeps out of, what would lie over one starting past it.
 */
export const GATE = { step: 2 * CARD.pitch, wide: 1152 } as const;
/** The least room a band gets for what it holds, whatever width is asked. */
const MIN_BAND_ROOM = 120;

/**
 * How far things reach above and below their row's line as drawn at scale 1,
 * which is what a band's top and bottom are (bands sit `wrapGap` apart
 * between what they draw). The "you are here" ring (index.html
 * `.map-here-ring`: r 15, a 4 px stroke) can sit on any stretch, end mark
 * or the start dot; a card's hover ring and the newest's outline are 3 px
 * out of it (`.bm-card`); a reached decision's outline is 3 px, a
 * chapter heading's 2.5 px (hover and focus change only their colour); a
 * tick's slash has round caps half a stretch's 5 px.
 */
export const DRAWN_REACH = {
  here: 17,
  card: CARD.h / 2 + 3,
  cardCount: CARD_COUNT_DY + 4,
  decision: MAP_GEOMETRY.decH / 2 + 1.5,
  chapter: CHAPTER.h / 2 + 1.25,
  join: 6.5,
  tick: TICK.rise + 2.5,
} as const;

/** One collapsed stretch of screens between decisions. */
export interface MapRun {
  /** First and last item index of the stretch, inclusive. */
  readonly start: number;
  readonly end: number;
  /**
   * Its first piece's left end, right end and line: the whole stretch,
   * unless a band cut falls inside it (then `pieces` has the rest).
   */
  readonly x0: number;
  readonly x1: number;
  readonly y: number;
  /**
   * The item indices of the bookmarks drawn on this stretch, ascending
   * (one per bookmark: two on one screen appear twice). Empty: the compact
   * `runW` stretch; else it is as long as its cards side by side.
   */
  readonly bookmarks: readonly number[];
  /** How long it is along its line, all pieces together. */
  readonly length: number;
  /**
   * The pieces it is drawn as, in story order: one, or one per band where
   * band cuts fall inside it (a "continues" tick at each cut,
   * `MapModel.ticks`). Points along it map onto them (`pointAlong`).
   */
  readonly pieces: readonly MapPiece[];
  /**
   * The count line it carries (`MapCount`), or null where another stretch
   * carries its count: one a join with no dot runs straight on from
   * (Phase 63 item 12g).
   */
  readonly count: MapCount | null;
  /** The routes' lines it is drawn as; absent: one ordinary line. */
  readonly bundle?: Bundle;
  /** How much further along its cards start, so that gates miss them. */
  readonly lead?: number;
}

/**
 * A count line (Phase 63 item 12g): the screens and bookmarks of the
 * stretches it counts (`runs`, by position in `MapModel.runs`, story
 * order: one, or the stretches either side of joins with no dot, where a
 * single line runs straight on), at a world point on their line: a
 * compact count's centre (the text sits above it), or with cards the
 * first card's left edge (the text sits under the cards).
 */
export interface MapCount {
  readonly x: number;
  readonly y: number;
  readonly screens: number;
  readonly bookmarks: number;
  readonly runs: readonly number[];
}

/** One band's piece of a stretch, world units. */
export interface MapPiece {
  readonly x0: number;
  readonly x1: number;
  readonly y: number;
  /** How far along its stretch it starts (0 for the first piece). */
  readonly at: number;
}

/** One decision node. `index` is the machine's resolved-table position. */
export interface MapDecision {
  readonly index: number;
  readonly prompt: string;
  readonly afterIndex: number;
  /**
   * The decision whose route or shared span holds this one (machine index,
   * `ResolvedDecision.parent`); -1 for one on the main line.
   */
  readonly parent: number;
  /** Left edge and row centre of the node box. */
  readonly x: number;
  readonly y: number;
  /** Positions in `MapModel.routes` of this decision's routes, in order. */
  readonly routes: readonly number[];
  /** Positions in `MapModel.spans` of its shared spans, in order. */
  readonly spans: readonly number[];
  /**
   * The item the story carries on at after it, from its join (its
   * `continueAt`, or past its menu region for a pure choice); its line
   * ends at the join when this is not past `afterIndex` or lies outside
   * the line holding the decision.
   */
  readonly next: number;
  /**
   * True for a test of an earlier choice (docs/plan.md Phase 69 item 3):
   * not drawn, its lines part from (x, y) and its routes are parts.
   */
  readonly test?: true;
  /** Its box's height where the lines through it need more (`nodeBox`). */
  readonly h?: number;
  /** The routes' lines leaving it for its routes; absent for none. */
  readonly bundle?: Bundle;
}

/**
 * A connector's kind: a decision's curve out to a route pill (`branch`),
 * a route's (or a shared span's) line into its decision's join (`join`),
 * a route's line on into the shared span its `then` names (`feed`), and a
 * way back to a choice (`return`, Phase 63 item 12e: over the top, in a
 * lane above the routes) with the arrowhead it lands with (`head`).
 */
export type LinkKind = "branch" | "join" | "return" | "feed" | "head";

/**
 * What a connector belongs to, for the hover's path (`litPath`): the route
 * whose pill a branch curve leads to, or whose end a join or feed line
 * leaves; the shared span whose end one leaves; or a way back, by position
 * in `MapModel.returns`.
 */
export type LinkOwner =
  | { readonly kind: "route"; readonly key: number }
  | { readonly kind: "span"; readonly key: number }
  | { readonly kind: "return"; readonly key: number }
  /** The lines passing a test by, by the test's machine index. */
  | { readonly kind: "test"; readonly key: number };

/** One connector's SVG path data, its kind and its bounding box. */
export interface MapLink {
  readonly kind: LinkKind;
  readonly d: string;
  readonly x0: number;
  readonly y0: number;
  readonly x1: number;
  readonly y1: number;
  /** What it belongs to; absent for none (a test's hand-made link). */
  readonly of?: LinkOwner;
  /**
   * A join line with no dot at its end, the one line arriving, along the
   * join's own line (Phase 63 item 12h): drawn in the look of this
   * stretch (by position in `MapModel.runs`), the one it runs straight on
   * from (else into), and lit with it, so the line reads as one with no
   * connector piece where the dot would be. Absent for any other.
   */
  readonly run?: number;
  /**
   * The routes' lines it is drawn as, each with a path of its own (`d` is
   * empty then); absent: one ordinary line.
   */
  readonly bundle?: Bundle;
  readonly legs?: readonly MapLeg[];
}

/**
 * One line along a connector, as drawn (`Lane`): a route's own
 * (`RouteLine.id`) or the strand of folded ones, with its path data.
 */
export interface MapLeg extends Pick<Lane, "line" | "holds"> {
  /** All the strand holds there, where this is one line's way along it. */
  readonly among?: readonly number[];
  readonly d: string;
}

/**
 * A way back to a choice (Phase 63 item 12e): from where a route or shared
 * span ends (`of`), up, left along a lane above the routes, and down onto
 * the top of its choice's node with an arrowhead (`head`). A route that
 * goes on into a between-only span (`fork`) leaves its forward line for
 * the lane and runs into that span's line on it (no head); the span's
 * own way back (`box`) starts at its box, on the lane.
 */
export interface MapReturn {
  /** The choice it goes back to (machine index). */
  readonly target: number;
  readonly of: { readonly kind: "route" | "span"; readonly key: number };
  readonly fork: boolean;
  readonly box: boolean;
  readonly head: boolean;
}

/**
 * How a route's span ends (docs/content-format.md, "Branches"):
 * `continues` for the continuing route and a `continue` route (both join
 * at `continueAt`), `returns` for a `return` route (one going back to an
 * enclosing decision, `returnTo`, draws its way back to that decision's
 * node instead of its own: `MapReturn`), `shared` for a route
 * going on into a shared span (`then`), `ends` otherwise. A shared span's
 * is one of the first three, by its `result`. One that would end where a
 * route inside it ends too has that one's outcome where the story goes on
 * from there (docs/plan.md Phase 69 item 8d): it has no end mark, and the
 * line on, or the way back, is the inner route's.
 */
export type RouteOutcome = "continues" | "returns" | "ends" | "shared";

/** One route pill and the line after it. */
export interface MapRoute {
  readonly decision: number;
  /** Index into the decision's routes: what `choose()` takes. */
  readonly route: number;
  readonly label: string;
  readonly startIndex: number;
  readonly endIndex: number;
  readonly outcome: RouteOutcome;
  /** Left edge and row centre of the pill. */
  readonly x: number;
  readonly y: number;
  /**
   * Where the route's own line ends: on the pill's row, in a later band
   * when a band cut crosses the line.
   */
  readonly endX: number;
  readonly endY: number;
  /** The shared span it feeds, by position in `MapModel.spans`; else -1. */
  readonly span: number;
  /**
   * True on a filler route going back (`returnTo` with `filler`, since
   * 1.19.0): its tooltip says so. Absent on any other route.
   */
  readonly filler?: true;
  /**
   * True on a route of a test (`MapDecision.test`): a part of the story
   * that some routes of an earlier choice read, drawn as a plain mark.
   */
  readonly part?: true;
  /** Its pill's or mark's height where its lines need more (`pillBox`). */
  readonly h?: number;
  /** The routes' lines into it, and out of its end; absent for none. */
  readonly bundle?: Bundle;
  readonly out?: Bundle;
}

/** One shared span's box and the line after it. */
export interface MapSpan {
  /** Its decision (machine index) and its place in that one's `shared`. */
  readonly decision: number;
  readonly span: number;
  readonly id: string;
  readonly startIndex: number;
  readonly endIndex: number;
  /** By its `result`; `shared` when its `then` goes on into another span. */
  readonly outcome: RouteOutcome;
  /** Left edge and row centre of the box. */
  readonly x: number;
  readonly y: number;
  /** Where its line ends, as a route's (`MapRoute.endX`). */
  readonly endX: number;
  readonly endY: number;
  /**
   * The routes leading in, by position in `MapModel.routes`: the ones
   * feeding it and, through a span's `then`, the ones leading into that.
   */
  readonly leads: readonly number[];
  /** The shared span its `then` feeds, by position in `MapModel.spans`; else -1. */
  readonly feeds: number;
  /** As `MapRoute`'s. */
  readonly h?: number;
  readonly bundle?: Bundle;
  readonly out?: Bundle;
}

/**
 * A chapter's heading (`CHAPTER`) on the line its start is on: the chapter
 * as the player resolved it (render/chapters.ts) and where its heading's
 * left end (its left lead's start) and line are.
 */
export interface MapChapter {
  /** Its index among the resolved chapters (what `MapWords.chapter` takes). */
  readonly index: number;
  readonly id: string;
  /** The manifest's label (the base `MapWords.chapter` translates). */
  readonly label: string;
  /** The item it starts at. */
  readonly start: number;
  /** The items a forward step shows its start from (`chapterLeads`). */
  readonly leads: readonly number[];
  readonly x: number;
  readonly y: number;
  /** Its box's height where the lines through it need more. */
  readonly h?: number;
  /** The routes' lines through it; absent for none. */
  readonly bundle?: Bundle;
}

/**
 * A "continues" tick (`TICK`): where a band cut crosses a line, `out` at
 * the band's right edge and `in` at the next band's left edge, at the
 * line's height in each. Drawn in that line's own look: a stretch's (by
 * position in `MapModel.runs`, its read state) or a connector kind's.
 */
export interface MapTick {
  /** Where the line meets the band's edge. */
  readonly x: number;
  readonly y: number;
  readonly side: "out" | "in";
  readonly line: "run" | "join" | "return" | "feed";
  /** The stretch, by position in `MapModel.runs`; -1 for a connector. */
  readonly run: number;
  /** The band it is drawn in, by position in `MapModel.bands`. */
  readonly band: number;
  /** A connector's owner (`MapLink.of`). */
  readonly of?: LinkOwner;
  /** The routes' lines it ends together; absent: one ordinary line. */
  readonly bundle?: Bundle;
}

/**
 * One band's box, world units: from its left edge (where the story starts,
 * or its lines resume) to its right edge (where they are cut, or the story
 * ends), and from the top to the bottom of what it draws at scale 1
 * (`DRAWN_REACH`: its cards with their rings, counts, nodes, ticks, and
 * the "you are here" ring wherever that can sit).
 */
export interface MapBand {
  readonly x0: number;
  readonly y0: number;
  readonly x1: number;
  readonly y1: number;
  /** Where along the strip it starts and ends (`MapStrip`, x from 0). */
  readonly start: number;
  readonly end: number;
  /**
   * Its main line, world y: every line in it sits as far below this as it
   * does below the main line on the strip (`MapStrip`), in every band.
   */
  readonly line: number;
}

export interface MapModel {
  readonly runs: readonly MapRun[];
  readonly decisions: readonly MapDecision[];
  readonly routes: readonly MapRoute[];
  /** The shared span boxes, each decision's after its routes. */
  readonly spans: readonly MapSpan[];
  /** The chapters' headings, in the order they are laid out (`layOutStrip`). */
  readonly chapters: readonly MapChapter[];
  /**
   * The connectors, each with its bounding box (for culling): decision ->
   * route pill curves (`branch`), continuing and `continue` routes (and
   * shared spans) into their join (`join`), routes with `then` on to their
   * span's box (`feed`), and the ways back (`return`, a link per piece:
   * its climb, its lane per band, its drop; `head`, its arrowhead). A
   * join, return or feed line a band cut crosses is one link per band.
   */
  readonly links: readonly MapLink[];
  /** The ways back to a choice (`MapLink.of` names them by position). */
  readonly returns: readonly MapReturn[];
  /** The "continues" ticks, an out and an in for every line a cut crosses. */
  readonly ticks: readonly MapTick[];
  /**
   * Join dots and end marks, world points. A join is drawn as a dot only
   * where lines meet: two or more arrive, or none (the dot then starts the
   * line carrying on); where a single line arrives it runs on with no dot
   * (Phase 63 item 12g), and the join is left out here.
   */
  readonly joins: readonly MapMark[];
  readonly ends: readonly MapMark[];
  /** Per join dot: its decision (machine index). */
  readonly joinOwners: readonly number[];
  /** Per end mark: the route or span it ends; null for the story's. */
  readonly endOwners: readonly (LinkOwner | null)[];
  /** Where the story starts (a dot). */
  readonly start: { x: number; y: number };
  /** The main line's end mark, when the main line ends in a run (else null). */
  readonly storyEnd: { x: number; y: number } | null;
  /**
   * The world box everything drawn lies in (boxes, lines, end marks, screen
   * counts), without the layout's padding: what Fit fills the view with.
   */
  readonly bounds: { x0: number; y0: number; x1: number; y1: number };
  /** The layout's size, its padding included. */
  readonly width: number;
  readonly height: number;
  /** The bands, top to bottom (one when nothing is cut). */
  readonly bands: readonly MapBand[];
  readonly itemCount: number;
  /**
   * Decision nodes by machine index (`undefined` for a decision the layout
   * could not place: one whose `after` lies where no story line reaches).
   */
  readonly decisionAt: readonly (MapDecision | undefined)[];
  /** Decision index by decision id (the choice view names it by id). */
  readonly decisionById: ReadonlyMap<string, number>;
  /**
   * The routes with lines of their own (render/routelines.ts); absent in a
   * story in which nothing tests an earlier choice.
   */
  readonly lines?: RouteLines;
}

/**
 * A join dot or an end mark. With `half`, one across routes' lines side by
 * side: a bar that reaches that far above and below its point.
 */
export interface MapMark {
  readonly x: number;
  readonly y: number;
  readonly half?: number;
}

/** A part's mark (`MapRoute.part`), world units. */
export const PART = { w: 9, h: 20, over: 7 } as const;

/** A decision node's box: how wide, and how tall about its row. */
export function nodeBox(node: { readonly test?: true; readonly h?: number }): {
  w: number;
  h: number;
} {
  const { decW, decH } = MAP_GEOMETRY;
  return node.test ? { w: 0, h: 0 } : { w: decW, h: node.h ?? decH };
}

/** A route pill's, a part's mark's or a shared span's box, the same way. */
export function pillBox(pill: { readonly part?: true; readonly h?: number }): {
  w: number;
  h: number;
} {
  const { routeW, routeH } = MAP_GEOMETRY;
  return pill.part
    ? { w: PART.w, h: pill.h ?? PART.h }
    : { w: routeW, h: pill.h ?? routeH };
}

/** How far a bundle's outermost lines run from its middle; 0 for none. */
const halfOf = (bundle: Bundle | null | undefined): number => bundle?.half ?? 0;

/** `h` when the lines of `bundle` need a box taller than `least`. */
function tall(
  bundle: Bundle | null,
  least: number,
  over: number,
): { h?: number } {
  const h = 2 * halfOf(bundle) + BUNDLE.stroke + over;
  return h > least ? { h } : {};
}

/** A bundle as an element's field, left out where there is none. */
const lined = (bundle: Bundle | null | undefined): { bundle?: Bundle } =>
  bundle ? { bundle } : {};

/**
 * How a shared span's end leads on: by its `then` or `result`, an ending one
 * by `endingAt` (`endingsOf`).
 */
function spanOutcome(
  { then, result, endIndex }: ResolvedDecision["shared"][number],
  endingAt: (index: number) => RouteOutcome,
): RouteOutcome {
  if (then !== undefined) return "shared";
  if (result === "ending") return endingAt(endIndex);
  return result === "continue" ? "continues" : "returns";
}

/**
 * How the story goes on from the end of a route or shared span that is an
 * ending by its own `result`, by the item it ends on: as the innermost one
 * ending there does (machine.ts `endOutcome`, the end card's rule).
 */
function endingsOf(
  decisions: readonly ResolvedDecision[],
): (index: number) => RouteOutcome {
  const innermost = new Map<number, { start: number; holder: Holder }>();
  const add = (start: number, end: number, holder: Holder) => {
    const known = innermost.get(end);
    if (known === undefined || start > known.start)
      innermost.set(end, { start, holder });
  };
  for (const { index: decision, routes, shared } of decisions) {
    routes.forEach(({ startIndex, endIndex }, route) => {
      add(startIndex, endIndex, { frame: { decision, route } });
    });
    shared.forEach(({ startIndex, endIndex }, span) => {
      add(startIndex, endIndex, { ref: { decision, span } });
    });
  }
  const around = ({ parent, holderSpan, afterIndex }: ResolvedDecision) => {
    if (parent < 0) return null;
    if (holderSpan >= 0) return { ref: { decision: parent, span: holderSpan } };
    const route = decisions[parent].routes.findIndex(
      (r) => afterIndex >= r.startIndex && afterIndex <= r.endIndex,
    );
    return { frame: { decision: parent, route } };
  };
  return (index) => {
    const holder = innermost.get(index)?.holder ?? null;
    const outcome = endOutcome(decisions, index, holder, around);
    return outcome === "shared" || outcome === "returns" ? outcome : "ends";
  };
}

type Mutable<T> = { -readonly [K in keyof T]: T[K] };

/**
 * A connector before its path data is written: a branch curve from (ax, ay)
 * to (bx, by), a route's line from its end (ax, ay) along its row to the
 * join column bx, then up to the decision's row by, or a feed line from a
 * route's end (ax, ay) along its row to the column mx, down it to the
 * span's row by and along that into the span's box at bx. Kept as numbers
 * so a block laid out once can be moved (tucked in, then placed in its
 * band) by adding offsets.
 */
interface RawLink {
  kind: LinkKind;
  ax: number;
  ay: number;
  bx: number;
  by: number;
  /** A feed line's column down (`FEED_R` left of its box); else bx. */
  mx: number;
  /** What it belongs to (`MapLink.of`). */
  of?: LinkOwner;
  /** The routes' lines it is drawn as; absent: one ordinary line. */
  fan?: Fan;
  /**
   * How far before its end a join line starts to turn; `TURN_R` when
   * absent.
   */
  zone?: number;
}

/**
 * How routes' lines run along a connector: which (`lines`), where each is
 * at its start (`from`) and its end (`to`), and in which column it goes up
 * or down between the two (`cols`), so that no two cross that need not. A
 * line folded at one end only comes out of the strand there, or into it.
 */
interface Fan {
  readonly lines: Bundle;
  readonly from: Bundle | null;
  readonly to: Bundle | null;
  readonly cols: Bundle;
}

/** The room a bundle's lines take to turn from one row to another. */
const fanRoom = (bundle: Bundle | null): number =>
  2 * BUNDLE.r + 2 * halfOf(bundle);

/** The lines along a connector as drawn: those folded at both ends as one. */
function lanesOf({ lines, from, to }: Fan): Omit<Lane, "dy">[] {
  const through = lines.ids.filter(
    (id) => from?.folded.has(id) && to?.folded.has(id),
  );
  const own = lines.ids.filter((id) => !through.includes(id));
  return [
    ...own.map((id) => ({ line: id, holds: [id] })),
    ...(through.length > 0 ? [{ line: STRAND, holds: through }] : []),
  ];
}

/** A route or shared span, by its key in the layout's list. */
interface Owned {
  readonly kind: "route" | "span";
  readonly key: number;
}

/**
 * A way back as laid out (`StripReturn`): at row heights (its source's
 * line `lineS`, its choice's line `laneLine` laid out at `ty`, the lane `h`
 * above that line) until the lines have theirs, moved with its block. Its
 * climb's `hops` are the lines crossing it.
 */
interface RawReturn {
  target: number;
  of: Owned;
  fork: boolean;
  box: boolean;
  head: boolean;
  sx: number;
  sy: number;
  lineS: number;
  cx: number;
  laneLine: number;
  ty: number;
  h: number;
  lx: number;
  hops: number[];
}

/**
 * One lane of a choice's ways back, as laid out: from x0 (its drop) to x1
 * (its last climb), `h` above the choice's line (laid out at `ty`), what
 * it carries reaching `up` above and `down` below it.
 */
interface RawLane {
  target: number;
  line: number;
  ty: number;
  x0: number;
  x1: number;
  h: number;
  up: number;
  down: number;
}

/** The radius of a join line's turn up to its decision's row. */
const TURN_R = 24;
/**
 * A feed line's turns' radius: its column down lies this far left of its
 * span's box, half the gap there.
 */
const FEED_R = MAP_GEOMETRY.gap / 2;
/** How far apart the columns down of one decision's spans' feed lines are. */
const FEED_STEP = 12;

/**
 * The ways back to a choice (Phase 63 item 12e), world units. A way back
 * turns with radius `r` where it leaves its line, at the top of its climb
 * and where it drops onto the node. Its lane runs `gap` clear above the
 * tallest thing under it on the choice's line (`stroke` is half its
 * stroke's width), and its line gets `pad` more room above the lane. A
 * climb keeps `clear` from what it must not cross (a node, a pill, a
 * card, a count, a curve); a forward line crossing it leaves a gap `hop`
 * either side of the crossing. A choice with several lanes lands them
 * `landing` apart on its node's top, at most `lanes` of them.
 */
export const RETURN = {
  r: 8,
  gap: 10,
  stroke: 2,
  pad: 4,
  clear: 6,
  hop: 5.5,
  landing: 12,
  lanes: 3,
} as const;
/** A way back's arrowhead: `len` long, `half` wide either side. */
export const RETURN_HEAD = { len: 7, half: 4.5 } as const;
/**
 * A fork's peel off its route's line (Phase 63 item 12f): where a way back
 * leaves a line that goes on (a route going on to a between-only span), it
 * curves off it as a route leaves its choice, from along the line (`w`
 * before its climb) to straight up (`h` above the line), so it meets
 * another fork's climb above the line, clear of the gap (`RETURN.hop`)
 * that climb has where it crosses the line.
 */
export const FORK_PEEL = { w: 24, h: 16 } as const;

/** How far left of its climb a way back's turn up off its row starts. */
function turnOf(way: { readonly fork: boolean }): number {
  return way.fork ? FORK_PEEL.w : RETURN.r;
}

/** How far above its row a way back's turn up off it ends. */
function riseOf(way: { readonly fork: boolean }): number {
  return way.fork ? FORK_PEEL.h : RETURN.r;
}

/** A way back being laid out (`waysBack`). */
interface Way {
  of: Owned;
  fork: boolean;
  box: boolean;
  sx: number;
  sy: number;
  lineS: number;
  row: number;
  cx: number;
  /** The decision's route (or, past them, span) it leaves from. */
  key: number;
}

/** What lies on each row of a block (`rowsSince` in `layOutStrip`). */
interface BlockRows {
  readonly block: Map<number, number[]>;
  readonly across: Map<number, number[]>;
  /**
   * The lanes of the decisions inside, on their decisions' rows: above
   * those rows, so in a climb's way even on the row it leaves from.
   */
  readonly over: Map<number, number[]>;
  /** `block`'s ranges per row, sorted and merged, made on first use. */
  readonly merged: Map<number, Float64Array>;
}

/** A row's blocked ranges, sorted and merged (`BlockRows.merged`). */
function mergedRow(rows: BlockRows, row: number): Float64Array | undefined {
  const made = rows.merged.get(row);
  if (made !== undefined) return made;
  const list = rows.block.get(row);
  if (list === undefined) return undefined;
  const order = Array.from({ length: list.length / 2 }, (_, i) => i).sort(
    (a, b) => list[2 * a] - list[2 * b],
  );
  const out: number[] = [];
  for (const i of order) {
    const x0 = list[2 * i];
    const x1 = list[2 * i + 1];
    if (out.length > 0 && x0 <= out[out.length - 1])
      out[out.length - 1] = Math.max(out[out.length - 1], x1);
    else out.push(x0, x1);
  }
  const merged = Float64Array.from(out);
  rows.merged.set(row, merged);
  return merged;
}

/**
 * The climb column of a way back leaving its line at `from`, wanted at
 * `cx`, from row `bottom` up to its lane above row `top`: the first at or
 * right of `cx` whose climb, its turns included (the one off its own row
 * reaching `turn` left of it), keeps `RETURN.clear` from everything
 * blocked on those rows (on its own row, only from what starts past
 * `from`: its line's own end is behind it), and from any gate.
 */
function climbAt(
  rows: BlockRows,
  from: number,
  cx: number,
  top: number,
  bottom: number,
  turn: number,
  pastGates: (a: number, b: number) => number,
): number {
  let x = cx;
  for (let moved = true; moved; ) {
    moved = false;
    for (let r = top; r <= bottom; r += 1) {
      const m = mergedRow(rows, r);
      if (m === undefined) continue;
      const left = r === bottom ? turn : RETURN.r;
      const a = x - left - RETURN.clear;
      const b = x + RETURN.clear;
      const n = m.length / 2;
      let lo = 0;
      let hi = n;
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (m[2 * mid + 1] <= a) lo = mid + 1;
        else hi = mid;
      }
      if (r === bottom) while (lo < n && m[2 * lo] < from) lo += 1;
      if (lo < n && m[2 * lo] < b) {
        x = m[2 * lo + 1] + left + RETURN.clear;
        moved = true;
      }
      const over = rows.over.get(r);
      if (over !== undefined)
        for (let i = 0; i < over.length; i += 2)
          if (over[i] < b && over[i + 1] > a) {
            x = over[i + 1] + left + RETURN.clear;
            moved = true;
          }
    }
    const by = pastGates(x - turn - CUT_CLEAR, x + CUT_CLEAR);
    if (by > 0) {
      x += by;
      moved = true;
    }
  }
  return x;
}

/** The line of the forward line on `row` crossing x, or -1 (`BlockRows`). */
function acrossAt(rows: BlockRows, row: number, x: number): number {
  const list = rows.across.get(row);
  if (list === undefined) return -1;
  for (let i = 0; i < list.length; i += 3)
    if (list[i] < x && x < list[i + 1]) return list[i + 2];
  return -1;
}

/**
 * Each route's line along a connector: along its place in the row it
 * leaves, up or down a column of its own, along its place in the row it
 * comes to; one line of a turn never crosses another that ends on the same
 * side of it. A small step, and one to another place in its own row, is
 * one soft curve. A line that comes out of the strand, or goes into it, is
 * drawn as the strand along the strand's place: up to its own turn from it,
 * or on from its turn into it.
 */
function legsOf(raw: RawLink, fan: Fan): MapLeg[] {
  const { kind, ax, ay, bx, by, mx } = raw;
  const { from, to, cols } = fan;
  const { r } = BUNDLE;
  const wide = cols.half;
  /** Whether it goes to another row, not only to other places in its own. */
  const rows = Math.abs(by - ay) >= 2 * r;
  const columnOf = (id: number) => {
    const place = cols.off.get(id) ?? 0;
    return kind === "branch"
      ? ax + r + wide - place
      : kind === "join"
        ? bx - r - wide + place
        : mx - place;
  };
  // Where the last line of any row turns out of the strand's place, and the
  // first into it: what keeps to one row changes past it, or before it.
  const turned = (end: Bundle | null) =>
    cols.ids.flatMap((id) => (end?.folded.has(id) ? [columnOf(id)] : []));
  const inStrand = (end: Bundle | null) =>
    fan.lines.ids.filter((id) => end?.folded.has(id));
  const last = Math.max(ax, ...turned(from).map((x) => x - r));
  const first = Math.min(bx, ...turned(to).map((x) => x + r));
  return lanesOf(fan).flatMap(({ line, holds }) => {
    const [id] = holds;
    const y0 = ay + (from?.off.get(id) ?? 0);
    const y1 = by + (to?.off.get(id) ?? 0);
    const leaves = from?.folded.has(id) === true && line !== STRAND;
    const meets = to?.folded.has(id) === true;
    const step = Math.abs(y1 - y0);
    const column = columnOf(id);
    let start = ax;
    let end = bx;
    let d: string;
    if (rows && step >= 2 * r) {
      const turn = Math.sign(y1 - y0) * r;
      if (leaves) start = Math.max(ax, column - r);
      if (meets) end = Math.min(bx, column + r);
      d = `H${column - r}Q${column} ${y0} ${column} ${y0 + turn}V${y1 - turn}Q${column} ${y1} ${column + r} ${y1}H${end}`;
    } else {
      let x0 = kind === "branch" ? ax : bx - fanRoom(cols);
      let x1 = bx;
      if (kind === "feed")
        [x0, x1] = [mx - wide - r, Math.min(bx, mx + wide + r)];
      x0 = Math.max(ax, x0);
      if (leaves) start = last;
      if (meets) end = first;
      // The strand's own step keeps clear of the end its lines turn at.
      if (from?.folded.has(id) && (kind === "branch" || !meets)) x0 = last;
      if (meets && (kind !== "branch" || line !== STRAND)) x1 = first;
      const mid = (x0 + x1) / 2;
      d =
        step < 0.01
          ? `H${end}`
          : `H${x0}C${mid} ${y0} ${mid} ${y1} ${x1} ${y1}H${Math.max(x1, end)}`;
      if (step >= 0.01) end = Math.max(x1, end);
    }
    return [
      ...(start > ax
        ? [
            {
              line: STRAND,
              holds,
              among: inStrand(from),
              d: `M${ax} ${y0}H${start}`,
            },
          ]
        : []),
      { line, holds, d: `M${start} ${y0}${d}` },
      // From its end back, so that all there have one pattern.
      ...(end < bx
        ? [
            {
              line: STRAND,
              holds,
              among: inStrand(to),
              d: `M${bx} ${y1}H${end}`,
            },
          ]
        : []),
    ];
  });
}

function linkOf(raw: RawLink): MapLink {
  const { kind, ax, ay, bx, by, mx, fan } = raw;
  if (fan !== undefined) {
    const from = halfOf(fan.from);
    const to = halfOf(fan.to);
    return {
      kind,
      d: "",
      x0: ax,
      y0: Math.min(ay - from, by - to),
      x1: bx,
      y1: Math.max(ay + from, by + to),
      bundle: fan.lines,
      legs: legsOf(raw, fan),
    };
  }
  if (kind === "feed") {
    // Along the route's row, a quarter turn down the column, down to the
    // span's row, a quarter turn into its box.
    const r = Math.min(FEED_R, (by - ay) / 2);
    const d =
      r <= 0
        ? `M${ax} ${ay}H${bx}`
        : `M${ax} ${ay}H${mx - r}Q${mx} ${ay} ${mx} ${ay + r}V${by - r}Q${mx} ${by} ${mx + r} ${by}H${bx}`;
    return { kind, d, x0: ax, y0: ay, x1: bx, y1: by };
  }
  if (kind === "branch") {
    const midX = (ax + bx) / 2;
    return {
      kind,
      d: `M${ax} ${ay}C${midX} ${ay} ${midX} ${by} ${bx} ${by}`,
      x0: ax,
      y0: Math.min(ay, by),
      x1: bx,
      y1: Math.max(ay, by),
    };
  }
  const r = Math.min(TURN_R, ay - by);
  const d =
    ay === by
      ? `M${ax} ${ay}H${bx}`
      : `M${ax} ${ay}H${bx - r}Q${bx} ${ay} ${bx} ${ay - r}V${by}`;
  return { kind, d, x0: ax, y0: by, x1: bx, y1: ay };
}

/** A join or feed line's straight piece in a band it only crosses. */
function straightLink(
  kind: "join" | "feed",
  x0: number,
  x1: number,
  y: number,
  fan?: Fan,
): MapLink {
  if (fan === undefined)
    return { kind, d: `M${x0} ${y}H${x1}`, x0, y0: y, x1, y1: y };
  const half = halfOf(fan.from);
  return {
    kind,
    d: "",
    x0,
    y0: y - half,
    x1,
    y1: y + half,
    bundle: fan.lines,
    legs: lanesOf({ ...fan, to: fan.from }).map((lane) => ({
      ...lane,
      d: `M${x0} ${y + (fan.from?.off.get(lane.holds[0]) ?? 0)}H${x1}`,
    })),
  };
}

/** One placed block's extent: its line's end, rows, and what lies below. */
interface Block {
  /** Where the block's line ends (its right edge). */
  x: number;
  /**
   * The count group still open where its line ends (a stretch ending
   * there, or one a join with no dot runs straight on from), which a
   * stretch starting there joins; -1 for none (`stripOf`).
   */
  carry: number;
  /** Rows it takes, its own included. */
  rows: number;
  /**
   * The leftmost x of anything it draws below its own row (Infinity when
   * it is one row): its first nested decision box's right edge, where that
   * decision's branch curves start.
   */
  belowLeft: number;
  /** The routes' lines running where its line ends. */
  out: Bundle | null;
}

/**
 * A stretch's count line: a compact stretch shows its screen count above
 * its line; one holding cards says it under them, with its bookmarks, in
 * the UI language (its length spaces the cards, so a new language lays the
 * map out again: render/branchmap.ts).
 */
export function countText(screens: number, bookmarks: number): string {
  if (bookmarks === 0) return formatNumber(screens);
  return `${t("map.count.screens", { count: screens })} · ${t("map.count.bookmarks", { count: bookmarks })}`;
}

/**
 * Where a strip element sits across: how far below the main line its line
 * is (0 on the main line; `lineOffsets`), the same in every band.
 */
interface OnLine {
  readonly y: number;
}

/** A stretch on the strip (`MapStrip`). */
export interface StripRun extends OnLine {
  readonly start: number;
  readonly end: number;
  readonly x0: number;
  readonly x1: number;
  readonly bookmarks: readonly number[];
  /** Its count line (`MapRun.count`), x along the strip. */
  readonly count: StripCount | null;
  /** As `MapRun.bundle`. */
  readonly bundle?: Bundle;
  /** As `MapRun.lead`. */
  readonly lead?: number;
}

/** A count line on the strip (`MapCount`), `x` along the strip. */
export interface StripCount {
  readonly x: number;
  readonly screens: number;
  readonly bookmarks: number;
  /** The stretches it counts, by position in `MapStrip.runs`. */
  readonly runs: readonly number[];
}

/** A decision node on the strip. */
export interface StripNode extends OnLine {
  readonly index: number;
  readonly prompt: string;
  readonly afterIndex: number;
  /** The enclosing decision (`MapDecision.parent`); -1 on the main line. */
  readonly parent: number;
  readonly x: number;
  readonly routes: readonly number[];
  readonly spans: readonly number[];
  /** Where the story carries on after it (`MapDecision.next`). */
  readonly next: number;
  /** As `MapDecision`'s. */
  readonly test?: true;
  readonly h?: number;
  readonly bundle?: Bundle;
}

/** A route pill on the strip, its line ending at `endX` at its height. */
export interface StripRoute extends OnLine {
  readonly decision: number;
  readonly route: number;
  readonly label: string;
  readonly startIndex: number;
  readonly endIndex: number;
  readonly outcome: RouteOutcome;
  readonly x: number;
  readonly endX: number;
  readonly span: number;
  /** As `MapRoute`'s. */
  readonly filler?: true;
  readonly part?: true;
  readonly h?: number;
  readonly bundle?: Bundle;
  readonly out?: Bundle;
}

/** A shared span's box on the strip, its line ending at `endX`. */
export interface StripSpan extends OnLine {
  readonly decision: number;
  readonly span: number;
  readonly id: string;
  readonly startIndex: number;
  readonly endIndex: number;
  readonly outcome: RouteOutcome;
  readonly x: number;
  readonly endX: number;
  readonly leads: readonly number[];
  readonly feeds: number;
  /** As `MapSpan`'s. */
  readonly h?: number;
  readonly bundle?: Bundle;
  readonly out?: Bundle;
}

/** A connector on the strip: from (ax, ay) to (bx, by) (`RawLink`). */
export interface StripLink {
  readonly kind: LinkKind;
  readonly ax: number;
  readonly ay: number;
  readonly bx: number;
  readonly by: number;
  readonly mx: number;
  readonly of?: LinkOwner;
  /** Drawn in this stretch's look (`MapLink.run`), by position in `runs`. */
  readonly run?: number;
  /** As `RawLink`'s. */
  readonly fan?: Fan;
  readonly zone?: number;
}

/**
 * A join (`of`: its decision, as a number) or end mark (`of`: what it
 * ends; absent for the story's own) on the strip. A join is drawn as a
 * dot only where lines meet (`dot`: two or more arrive, or none); where a
 * single line arrives it runs on through it (Phase 63 item 12g).
 */
export interface StripPoint extends OnLine {
  readonly x: number;
  readonly of?: LinkOwner | number;
  readonly dot?: boolean;
  /** As `MapMark.half`. */
  readonly half?: number;
}

/**
 * A way back on the strip (`MapReturn`), at its strip heights: its line
 * starts at (sx, sy) (a route's or span's end; where a fork peels off
 * its forward line, `FORK_PEEL`; a box's left edge, on the lane), runs
 * along that row to its climb column cx, up it to the lane at ly with a
 * turn either end (`turnOf`, `riseOf` the one off its row),
 * left along the lane to lx, and, with a head, turns down at lx onto the
 * node's top (`top`). Its climb leaves a gap at each height in `hops`,
 * where a forward line, or another way's run along its row, crosses it.
 */
export interface StripReturn extends MapReturn {
  readonly sx: number;
  readonly sy: number;
  readonly cx: number;
  readonly ly: number;
  readonly lx: number;
  readonly top: number;
  readonly hops: readonly number[];
  /** How far either side of each hop routes' lines run (0 or absent: none). */
  readonly hopHalves?: readonly number[];
  /** How far either side of its start the lines it ends run, where they do. */
  readonly cap?: number;
}

/** A chapter's heading on the strip, on the line its start is on. */
export interface StripChapter extends OnLine {
  readonly index: number;
  readonly id: string;
  readonly label: string;
  readonly start: number;
  readonly leads: readonly number[];
  readonly x: number;
  /** As `MapChapter`'s. */
  readonly h?: number;
  readonly bundle?: Bundle;
}

/**
 * A chapter as `layOutStrip` takes it: render/chapters.ts
 * `ResolvedChapter`, its start an item index, in ascending order of start
 * (one start each).
 */
export interface ChapterStart {
  readonly index: number;
  readonly id: string;
  readonly label: string;
  readonly start: number;
  /** The items a forward step shows its start from; none when absent. */
  readonly leads?: readonly number[];
}

/**
 * The tree laid out as one long strip, before it is cut into bands
 * (`cutBands`): every element at an x from the story's start (0) and a
 * height below the main line (0), its line's (`lineOffsets`), which a band
 * keeps. With it, where a band may be cut and what each band would hold,
 * so cutting it at any width is linear in what it draws. Laid out once per
 * manifest and set of bookmarked screens (`layOutStrip`); never changed
 * after.
 */
export interface MapStrip {
  readonly itemCount: number;
  /** How many decisions the machine resolved (placed or not). */
  readonly decisionCount: number;
  readonly decisionById: ReadonlyMap<string, number>;
  /** Where its drawing ends on the right. */
  readonly length: number;
  /** Its stretches, by `start`. */
  readonly runs: readonly StripRun[];
  /** Its decision nodes, by machine index. */
  readonly nodes: readonly StripNode[];
  /** Its route pills (what `StripNode.routes` and `MapModel.routes` index). */
  readonly routes: readonly StripRoute[];
  /** Its shared span boxes (what `StripNode.spans` and `MapModel.spans` index). */
  readonly spans: readonly StripSpan[];
  /** Its chapters' headings, in the order they are laid out. */
  readonly chapters: readonly StripChapter[];
  readonly links: readonly StripLink[];
  /** The ways back to a choice. */
  readonly returns: readonly StripReturn[];
  readonly joins: readonly StripPoint[];
  readonly ends: readonly StripPoint[];
  /** The main line's end mark, by position in `ends`; -1 when none. */
  readonly storyEnd: number;
  /**
   * Where a band cut may fall: [from, to] pairs, ascending and apart (a pair
   * may be a single point: the middle of the gap between two cards).
   * Everything a cut there crosses is a straight horizontal line.
   */
  readonly windows: Float64Array;
  /**
   * What a band holds: for every element (but pills and branch curves,
   * which their routes' first stretches stand for, reaching less far), how
   * many windows lie before its left and right ends (no end lies in one)
   * and its lowest line's height. A band holds what lies between its cuts'
   * windows.
   */
  readonly held: {
    readonly w0: Int32Array;
    readonly w1: Int32Array;
    readonly y: Float64Array;
    /** How far it is drawn above and below its line (`DRAWN_REACH`). */
    readonly up: Float64Array;
    readonly down: Float64Array;
    /** How far it is drawn either side where a cut crosses it (ticks). */
    readonly cut: Float64Array;
  };
  /**
   * Every card: how many windows lie before it, its line's height, and how
   * far it is drawn below its line (above: `DRAWN_REACH.card`).
   */
  readonly cards: {
    readonly w: Int32Array;
    readonly y: Float64Array;
    readonly down: Float64Array;
  };
  /** As `MapModel.lines`. */
  readonly lines?: RouteLines;
  /** How many of its decisions were laid out with gates (`GATE`). */
  readonly gates?: number;
}

/**
 * Lays the decision tree out as one strip (see `MapStrip`), with a card's
 * room for each bookmarked item in `bookmarkItems` (item indices; one per
 * bookmark, so a screen bookmarked twice is listed twice). Pure; call once
 * per manifest and set of bookmarked screens, then `cutBands` at each
 * width.
 *
 * A bookmark sits on the stretch holding its screen. A screen no stretch
 * holds (say, one between a choice's routes that no route covers) goes at
 * the end of the stretch `runAt` names for it, the nearest one before it,
 * as the "you are here" marker does: never dropped from the map.
 *
 * Each of `chapters` (render/chapters.ts `resolveChapters`) gets its
 * heading at its start, on the line holding that item (the main line, a
 * route's, a shared span's); one whose start no stretch holds (an item
 * between a choice's routes that no route covers) is left off.
 */
export function layOutStrip(
  items: readonly Item[],
  branches: readonly Branch[] | undefined,
  bookmarkItems: readonly number[] = [],
  chapters: readonly ChapterStart[] = [],
): MapStrip {
  const valid = bookmarkItems.filter(
    (i) => Number.isInteger(i) && i >= 0 && i < items.length,
  );
  const decisions = resolveDecisions(items, branches ?? []);
  const told: Told = { items, decisions, lines: routeLines(decisions) };
  /** Laid out, then again where it needs gates to be cut (`GATE`). */
  const layOut = (marks: readonly number[]): MapStrip => {
    const strip = stripOf(told, marks, chapters, new Map());
    const gates = told.lines === null ? new Map() : gatesOf(strip);
    return gates.size === 0 ? strip : stripOf(told, marks, chapters, gates);
  };
  const strip = layOut(valid);
  // Stretches never depend on the bookmarks (only their lengths do), so
  // a second pass with the stray screens moved onto a stretch's last one
  // gives the same stretches; it runs only when there is a stray.
  const held = (i: number) => {
    const run = runAt(strip.runs, i);
    return run !== undefined && i >= run.start && i <= run.end;
  };
  if (valid.every(held)) return strip;
  return layOut(
    valid.map((i) => {
      if (held(i)) return i;
      const run = runAt(strip.runs, i);
      if (run === undefined) return i;
      return i < run.start ? run.start : run.end;
    }),
  );
}

/** A story as `stripOf` lays it out. */
interface Told {
  readonly items: readonly Item[];
  readonly decisions: readonly ResolvedDecision[];
  readonly lines: RouteLines | null;
}

/**
 * The decisions of the story line that need gates (`GATE`), by machine
 * index, and how far right of each its first one lies: at the last place to
 * cut before its first stretch without one, all left of which stays as it
 * is.
 */
function gatesOf(strip: MapStrip): Map<number, number> {
  const gates = new Map<number, number>();
  const { windows, length } = strip;
  const top = strip.nodes
    .filter(({ parent }) => parent < 0)
    .sort((a, b) => a.x - b.x);
  let next = 0;
  let from = 0;
  for (let i = 0; i <= windows.length; i += 2) {
    const to = i < windows.length ? windows[i] : length;
    if (to - from > GATE.wide) {
      while (next < top.length && top[next].x <= from) next += 1;
      // The one it begins in, and any that begins in it.
      for (let k = Math.max(0, next - 1); k < top.length; k += 1) {
        const { index, x } = top[k];
        if (x >= to) break;
        if (!gates.has(index))
          gates.set(index, from > x ? from - x : GATE.step);
      }
    }
    from = windows[i + 1];
  }
  return gates;
}

function stripOf(
  { items, decisions, lines }: Told,
  bookmarkItems: readonly number[],
  chapterStarts: readonly ChapterStart[],
  gates: ReadonlyMap<number, number>,
): MapStrip {
  const g = MAP_GEOMETRY;
  const endingAt = endingsOf(decisions);
  // The bookmarks' item indices, ascending: a stretch takes the ones in its
  // range (binary search), so the cost stays linear in stretches.
  const marked = [...bookmarkItems].sort((a, b) => a - b);
  const firstAtOrAfter = (index: number) => {
    let lo = 0;
    let hi = marked.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (marked[mid] < index) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };
  const linesAt = (index: number) => lines?.at(index) ?? null;
  const linesIn = (...bundles: (Bundle | null | undefined)[]) =>
    lines?.together(...bundles) ?? null;
  // The lines at the ends of the parts that go on into each shared span
  // (`"decision:span"`): those of a choice in play there may stop at its box.
  const intoSpan = new Map<string, Bundle | null>();
  if (lines !== null)
    for (const { routes: own, shared } of decisions)
      for (const { then, endIndex } of [...own, ...shared]) {
        if (then === undefined) continue;
        const to = `${then.decision}:${then.span}`;
        intoSpan.set(to, linesIn(intoSpan.get(to) ?? null, linesAt(endIndex)));
      }
  /**
   * The room past a line's end for its routes' columns down to the span its
   * `then` names, where that is another decision's than `decision`.
   */
  const columnRoom = (
    then: SpanRef | undefined,
    decision: number,
    out: Bundle | null,
  ) => {
    if (lines === null || then === undefined || then.decision === decision)
      return 0;
    const { startIndex } = decisions[then.decision].shared[then.span];
    const all = linesIn(
      linesAt(startIndex),
      intoSpan.get(`${then.decision}:${then.span}`) ?? null,
      out,
    );
    return all === null ? 0 : 2 * all.half + BUNDLE.pitch;
  };
  /**
   * The room gates keep past the end of a line for its turn down to the
   * span its `then` names, where that is another decision's (else 0).
   */
  const nestedFeedRoom = (then: SpanRef | undefined, decision: number) =>
    then === undefined || then.decision === decision
      ? 0
      : 2 * FEED_R + columnRoom(then, decision, null) + CUT_CLEAR;
  const children = new Map<number, ResolvedDecision[]>();
  for (const decision of decisions) {
    const list = children.get(decision.parent) ?? [];
    list.push(decision);
    children.set(decision.parent, list);
  }
  for (const list of children.values())
    list.sort((a, b) => a.afterIndex - b.afterIndex);
  // Every decision by its `after` item, for the `then`s inside a span.
  const byAfter = [...decisions].sort((a, b) => a.afterIndex - b.afterIndex);
  const firstAfter = (index: number) => {
    let lo = 0;
    let hi = byAfter.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (byAfter[mid].afterIndex < index) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };
  // A decision's spans in the order they go down the map: a span after
  // every span feeding it, by its own `then` or one of a route or span
  // inside it (the machine drops a `then` that would go round, so there
  // is always one to take; the earliest in `shared` when several are).
  function spanOrder(decision: ResolvedDecision): number[] {
    const n = decision.shared.length;
    const feeds = decision.shared.map(() => new Set<number>());
    decision.shared.forEach((span, a) => {
      const add = (then: SpanRef | undefined) => {
        if (then?.decision === decision.index && then.span !== a)
          feeds[a].add(then.span);
      };
      add(span.then);
      for (
        let i = firstAfter(span.startIndex);
        i < byAfter.length && byAfter[i].afterIndex <= span.endIndex;
        i += 1
      ) {
        for (const route of byAfter[i].routes) add(route.then);
        for (const inner of byAfter[i].shared) add(inner.then);
      }
    });
    const done = decision.shared.map(() => false);
    const order: number[] = [];
    while (order.length < n) {
      let pick = done.findIndex(
        (d, a) => !d && !feeds.some((to, b) => !done[b] && to.has(a)),
      );
      if (pick < 0) pick = done.indexOf(false);
      done[pick] = true;
      order.push(pick);
    }
    return order;
  }

  // Laid out on rows (y at whole multiples of rowH), each element on a
  // line: the main line (0), or a route's that leaves its decision's line
  // for a row below (a decision's first route carries its line on). Once
  // laid out, every line gets its height (`lineOffsets`) and each element
  // its line's.
  type Laid<T> = Mutable<T> & { line: number };
  // Each stretch with its count group (Phase 63 item 12g): stretches a
  // join with no dot runs straight through share one count line.
  const runs: (Laid<StripRun> & { group: number })[] = [];
  /** Each count group's stretches, by position in `runs`, left to right. */
  const groups: number[][] = [];
  const mapDecisions: Laid<StripNode>[] = [];
  const routes: Laid<StripRoute>[] = [];
  const spans: (Laid<StripSpan> & { leads: number[] })[] = [];
  // `bare`: the one line into a join with no dot, along the join's own
  // line (Phase 63 item 12h); drawn in a stretch's look (`StripLink.run`).
  const raw: (RawLink & { lineA: number; lineB: number; bare?: boolean })[] =
    [];
  const joins: Laid<StripPoint>[] = [];
  const ends: Laid<StripPoint>[] = [];
  const chapters: Laid<StripChapter>[] = [];
  const placed = new Set<number>();
  let lineCount = 1;
  // The routes with `then` laid out so far whose span is not yet: by
  // "decision:span", the routes' keys (a nested route's span is its
  // enclosing decision's, laid out after it).
  const feeds = new Map<string, { route: boolean; key: number }[]>();
  // The ways back laid out so far whose choice is not yet (Phase 63 item
  // 12e): by that choice's index, the routes and spans going back to it
  // (its own `return` routes and spans, and a route nested in it at any
  // depth whose `returnTo` names it, laid out before it ends).
  const backTo = new Map<number, Owned[]>();
  // The ways back (`StripReturn`, at row heights until the lines have
  // theirs) and the lanes they run along, one per lane of a choice: what
  // a lane of an enclosing choice must clear and a climb must not cross.
  const returns: RawReturn[] = [];
  const lanes: RawLane[] = [];
  // A line drawn on a lane (a between-only span's): its choice's line and
  // how far above it the lane runs. It takes no row of its own.
  const pinned = new Map<number, { base: number; h: number }>();

  // Everything is laid out where its block starts and then moved as a
  // block: `mark` notes how much of each list exists, `shift` moves what
  // was added between two marks.
  type Mark = readonly number[];
  const mark = (): Mark => [
    runs.length,
    mapDecisions.length,
    routes.length,
    raw.length,
    joins.length,
    ends.length,
    spans.length,
    chapters.length,
    returns.length,
    lanes.length,
  ];
  function shift(from: Mark, to: Mark, dx: number, dy: number): void {
    for (let i = from[0]; i < to[0]; i += 1) {
      runs[i].x0 += dx;
      runs[i].x1 += dx;
      runs[i].y += dy;
    }
    for (let i = from[1]; i < to[1]; i += 1) {
      mapDecisions[i].x += dx;
      mapDecisions[i].y += dy;
    }
    for (let i = from[2]; i < to[2]; i += 1) {
      routes[i].x += dx;
      routes[i].endX += dx;
      routes[i].y += dy;
    }
    for (let i = from[3]; i < to[3]; i += 1) {
      raw[i].ax += dx;
      raw[i].bx += dx;
      raw[i].mx += dx;
      raw[i].ay += dy;
      raw[i].by += dy;
    }
    for (let i = from[4]; i < to[4]; i += 1) {
      joins[i].x += dx;
      joins[i].y += dy;
    }
    for (let i = from[5]; i < to[5]; i += 1) {
      ends[i].x += dx;
      ends[i].y += dy;
    }
    for (let i = from[6]; i < to[6]; i += 1) {
      spans[i].x += dx;
      spans[i].endX += dx;
      spans[i].y += dy;
    }
    for (let i = from[7]; i < to[7]; i += 1) {
      chapters[i].x += dx;
      chapters[i].y += dy;
    }
    for (let i = from[8]; i < to[8]; i += 1) {
      returns[i].sx += dx;
      returns[i].cx += dx;
      returns[i].lx += dx;
      returns[i].sy += dy;
      returns[i].ty += dy;
    }
    for (let i = from[9]; i < to[9]; i += 1) {
      lanes[i].x0 += dx;
      lanes[i].x1 += dx;
      lanes[i].ty += dy;
    }
  }

  // The gates (`GATE`) of the decision being laid out: where the first one
  // is; and all there are, by the x they start from and end at.
  let gate: number | null = null;
  const gated: { from: number; to: number }[] = [];
  /** The first gate past `a`, by more than a hair. */
  const nextGate = (a: number): number =>
    gate === null
      ? Number.POSITIVE_INFINITY
      : gate +
        Math.max(0, Math.floor((a + 1e-6 - gate) / GATE.step) + 1) * GATE.step;
  /** How much further right a thing over (a, b) must go to be over none. */
  const pastGates = (a: number, b: number): number => {
    const next = nextGate(a);
    return next < b - 1e-6 && b - a <= GATE.step ? next - a : 0;
  };

  // The chapters by start (ascending, one each): a stretch finds the ones
  // in its range by binary search.
  const firstChapterAt = (index: number) => {
    let lo = 0;
    let hi = chapterStarts.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (chapterStarts[mid].start < index) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };
  /** The room of the heading a stretch starts with, if it does. */
  const headingRoom = (start: number) =>
    chapterStarts[firstChapterAt(start)]?.start === start ? CHAPTER.w : 0;
  // A stretch of a line from item `start` to `end` at x: split at each
  // chapter start in it, the chapter's heading between the two parts. Its
  // first part joins count group `carry` (one open where it starts: -1 for
  // none); a heading starts a new one. `room`: how far past its end gates
  // keep clear of what follows it. Returns where it ends (its last part is
  // the last of `runs`).
  const addRun = (
    start: number,
    end: number,
    x: number,
    y: number,
    ln: number,
    carry: number,
    room: number,
  ): number => {
    let x0 = x;
    let first = start;
    let group = carry;
    for (
      let k = firstChapterAt(start);
      k < chapterStarts.length && chapterStarts[k].start <= end;
      k += 1
    ) {
      const chapter = chapterStarts[k];
      if (chapter.start > first) {
        const heading = CHAPTER.w + CUT_CLEAR;
        x0 = addPlainRun(first, chapter.start - 1, x0, y, ln, group, heading);
        first = chapter.start;
      }
      group = -1;
      const bundle = linesAt(chapter.start);
      chapters.push({
        index: chapter.index,
        id: chapter.id,
        label: chapter.label,
        start: chapter.start,
        leads: chapter.leads ?? [],
        x: x0,
        y,
        line: ln,
        ...tall(bundle, CHAPTER.h, 8),
        ...lined(bundle),
      });
      x0 += CHAPTER.w;
    }
    return addPlainRun(first, end, x0, y, ln, group, room);
  };
  function addPlainRun(
    start: number,
    end: number,
    x: number,
    y: number,
    ln: number,
    carry: number,
    room: number,
  ): number {
    const bookmarks = marked.slice(
      firstAtOrAfter(start),
      firstAtOrAfter(end + 1),
    );
    let w =
      bookmarks.length === 0
        ? g.runW
        : bookmarks.length * CARD.pitch - CARD.gap + 2 * CARD.inset;
    let lead = 0;
    if (gate !== null) {
      if (bookmarks.length > 0) {
        // The gates fall between two cards, or before the first.
        const first = x + CARD.inset - CARD.gap / 2;
        const next = nextGate(first);
        if (next < x + w) lead = (next - first) % CARD.pitch;
        w += lead;
      } else {
        // Its count needs room on one side of a gate.
        const count = 2 * countHalf(end - start + 1) + 2 * CUT_CLEAR + 8;
        const at = pastGates(x, x + w);
        if (at > 0 && at < count) w = Math.max(w, at + count);
      }
      w += pastGates(x + w - CUT_CLEAR, x + w + room);
    }
    const group = carry >= 0 ? carry : groups.length;
    if (group === groups.length) groups.push([]);
    groups[group].push(runs.length);
    runs.push({
      start,
      end,
      x0: x,
      x1: x + w,
      y,
      bookmarks,
      count: null,
      line: ln,
      group,
      ...lined(linesAt(start)),
      ...(lead > 0 ? { lead } : {}),
    });
    return x + w;
  }

  // One line of story from item `start` to `end` inside decision `parent`'s
  // route, starting at world x, on row centre y, on line `ln`.
  function line(
    start: number,
    end: number,
    parent: number,
    x0: number,
    y: number,
    ln: number,
    /** How far past its end gates keep clear of what ends it. */
    tail: number,
  ): Block {
    let x = x0;
    let rows = 1;
    let belowLeft = Number.POSITIVE_INFINITY;
    let idx = start;
    // The count group open where the line is (a join with no dot passes
    // its arriving line's on); a node ends it.
    let carry = -1;
    let out: Bundle | null = null;
    for (const decision of children.get(parent) ?? []) {
      if (decision.afterIndex < idx || decision.afterIndex > end) continue;
      if (placed.has(decision.index)) continue;
      const head = headOf(decision);
      x = addRun(idx, decision.afterIndex, x, y, ln, carry, head.w);
      const block = layoutDecision(decision, x, y, ln, end, head, tail);
      x = block.x;
      carry = block.carry;
      out = block.out;
      rows = Math.max(rows, block.rows);
      belowLeft = Math.min(belowLeft, block.belowLeft);
      const next = continuationOf(decision);
      if (next <= decision.afterIndex || next > end) {
        idx = end + 1;
        break;
      }
      idx = next;
    }
    if (idx <= end) {
      x = addRun(idx, end, x, y, ln, carry, tail);
      carry = runs[runs.length - 1].group;
      out = linesAt(runs[runs.length - 1].start);
    }
    return { x, rows, belowLeft, carry, out };
  }

  /**
   * The lines coming to a decision and leaving it for its routes, and how
   * far its node, their curves and its pills (with a heading a route starts
   * with) reach along its line, clear of a cut.
   */
  function headOf(decision: ResolvedDecision) {
    // A test of an earlier choice (Phase 69 item 3) has no node: the
    // routes' lines come to it and part, each to the part it reads, and
    // the lines that pass it by keep to its own row. Any other decision's
    // node has the lines through it leave for each of its routes, with
    // each route's own line when it has them.
    const test = lines?.tests.has(decision.index) === true;
    const coming = linesAt(decision.afterIndex);
    const leaving = linesIn(
      coming,
      lines?.of(lines.linesOf(decision.index)) ?? null,
    );
    // A route's own stretch may have lines out that are folded here: each
    // has a column of its own.
    const parting = linesIn(
      leaving,
      ...decision.routes.map((route) => linesAt(route.startIndex)),
    );
    const nodeW = test ? 0 : g.decW;
    const pillW = test ? PART.w : g.routeW;
    const pills = nodeW + Math.max(g.gap, parting ? fanRoom(parting) : 0);
    const headings = decision.routes.map((route) =>
      headingRoom(route.startIndex),
    );
    const w = pills + pillW + Math.max(0, ...headings) + CUT_CLEAR;
    return { test, coming, leaving, parting, nodeW, pillW, pills, w };
  }

  function layoutDecision(
    decision: ResolvedDecision,
    x: number,
    y: number,
    ln: number,
    /** The last item of the line it is on, and that line's `tail`. */
    end: number,
    head: ReturnType<typeof headOf>,
    tail: number,
  ): Block {
    placed.add(decision.index);
    const firstGate =
      decision.parent < 0 ? gates.get(decision.index) : undefined;
    if (firstGate !== undefined) gate = x + firstGate;
    const start = mark();
    const routeKeys: number[] = [];
    const { test, coming, leaving, parting, nodeW, pillW } = head;
    const passers = test
      ? (lines?.passing(decision.index, coming?.ids ?? []) ?? null)
      : null;
    const passing =
      passers === null
        ? null
        : (lines?.of(passers, (id) => coming?.folded.has(id) === true) ?? null);
    const bx = x + head.pills;
    // Per row under the decision (0: its own), the leftmost x anything
    // placed so far draws there; rows past the end are free.
    const left: number[] = [];
    const occupy = (row: number, from: number) => {
      left[row] = Math.min(left[row] ?? Number.POSITIVE_INFINITY, from);
    };
    const fits = (row: number, rows: number, reach: number) => {
      for (let j = row; j < row + rows; j += 1)
        if ((left[j] ?? Number.POSITIVE_INFINITY) < reach) return false;
      return true;
    };
    let bottom = 0;
    if (passers !== null) {
      occupy(0, x);
      bottom = 1;
    }
    let furthest = bx + pillW;
    // The count group open at the first route's end (`Block.carry`).
    let carryFirst = -1;
    const pending: { key: number; endX: number; y: number }[] = [];
    decision.routes.forEach((route, routeIdx) => {
      const first = routeIdx === 0 && passers === null;
      const outcome: RouteOutcome =
        route.then !== undefined
          ? "shared"
          : joinsAtContinue(route)
            ? "continues"
            : route.result === "return"
              ? "returns"
              : endingAt(route.endIndex);
      // Laid out under everything so far, then, for an ending, moved up
      // to the first row where it clears what is already there.
      const own = first ? ln : lineCount++;
      const before = mark();
      const inner = line(
        route.startIndex,
        route.endIndex,
        decision.index,
        bx + pillW,
        y + bottom * g.rowH,
        own,
        outcome === "ends"
          ? END_MARK_ROOM
          : Math.max(CUT_JOINT, nestedFeedRoom(route.then, decision.index)),
      );
      if (first) carryFirst = inner.carry;
      let row = bottom;
      if (outcome === "ends" && !first) {
        const reach = inner.x + END_REACH + g.gap;
        for (let r = 1; r < bottom; r += 1)
          if (fits(r, inner.rows, reach)) {
            row = r;
            break;
          }
        if (row !== bottom) shift(before, mark(), 0, (row - bottom) * g.rowH);
      }
      occupy(row, bx);
      for (let j = 1; j < inner.rows; j += 1) occupy(row + j, inner.belowLeft);
      bottom = Math.max(bottom, row + inner.rows);
      const ry = y + row * g.rowH;
      const key = routes.length;
      const bundle = linesAt(route.startIndex);
      raw.push({
        kind: "branch",
        ax: x + nodeW,
        ay: y,
        bx,
        by: ry,
        mx: bx,
        lineA: ln,
        lineB: own,
        of: { kind: "route", key },
        ...(bundle && leaving && parting
          ? { fan: { lines: bundle, from: leaving, to: bundle, cols: parting } }
          : {}),
      });
      routes.push({
        decision: decision.index,
        route: routeIdx,
        label: route.label,
        startIndex: route.startIndex,
        endIndex: route.endIndex,
        outcome,
        x: bx,
        y: ry,
        endX: inner.x,
        span: -1,
        line: own,
        ...(route.filler === true ? { filler: true as const } : {}),
        ...(test ? { part: true as const } : {}),
        ...tall(
          bundle,
          test ? PART.h : g.routeH,
          test ? PART.over : g.routeH - 18,
        ),
        ...lined(bundle),
        ...(inner.out ? { out: inner.out } : {}),
      });
      routeKeys.push(key);
      if (route.then !== undefined) {
        const at = `${route.then.decision}:${route.then.span}`;
        const list = feeds.get(at) ?? [];
        list.push({ route: true, key });
        feeds.set(at, list);
      } else if (route.returnTo !== undefined)
        goBack(route.returnTo, { kind: "route", key });
      else if (route.result === "return" && outcome === "returns")
        goBack(decision.index, { kind: "route", key });
      else if (outcome === "continues" || outcome === "ends")
        pending.push({ key, endX: inner.x, y: ry });
      const columns = columnRoom(route.then, decision.index, inner.out);
      furthest = Math.max(furthest, inner.x + columns);
    });
    // The shared spans: each on rows of its own under every route (as
    // many as its line takes, a decision it holds drawn inside it as one
    // inside a route), the boxes in one column right of every route's line
    // (nested lines included), each with its own column down for its feed
    // lines, a lower span's further left. A route of this decision feeds
    // along its row to that column, down it and into the box; a nested
    // route's row goes on past its end (its own decision's join, the
    // enclosing route's line), so its feed turns down at once and runs
    // along the span's row, which nothing else is on. Spans go down in the
    // order their feeds run (`spanOrder`), so a span fed by another span,
    // or by a route inside one, is laid out on a row below it, its box
    // right of that feeder's end. A between-only span is not among them:
    // it is drawn on its choice's lane (`waysBack`).
    const drawn = spanOrder(decision).filter(
      (at) => !decision.shared[at].between,
    );
    const n = drawn.length;
    // How wide the columns down to each span's box are, by its place among
    // them: none for an ordinary line's.
    const wide = drawn.map(
      (at) =>
        2 *
        halfOf(
          linesIn(
            linesAt(decision.shared[at].startIndex),
            intoSpan.get(`${decision.index}:${at}`) ?? null,
          ),
        ),
    );
    const allWide = wide.reduce((sum, w) => sum + w, 0);
    const headings = drawn.map((at) =>
      headingRoom(decision.shared[at].startIndex),
    );
    const boxRoom = g.routeW + Math.max(0, ...headings) + CUT_CLEAR;
    let spanX = furthest + g.gap + Math.max(0, n - 1) * FEED_STEP + allWide;
    if (n > 0) spanX += pastGates(furthest - CUT_CLEAR, spanX + boxRoom);
    let reach = furthest;
    const firstLate = { route: routes.length, span: spans.length };
    const spanKeys: number[] = new Array(decision.shared.length).fill(-1);
    const betweens: number[] = [];
    let pos = 0;
    for (const at of spanOrder(decision)) {
      const span = decision.shared[at];
      if (span.between) {
        betweens.push(at);
        continue;
      }
      const outcome = spanOutcome(span, endingAt);
      const sy = y + bottom * g.rowH;
      const own = lineCount++;
      const feeders = feeds.get(`${decision.index}:${at}`) ?? [];
      feeds.delete(`${decision.index}:${at}`);
      const fed = feeders.map((f) => (f.route ? routes[f.key] : spans[f.key]));
      // Lines that stop where the span starts end at its box.
      const entered = linesAt(span.startIndex);
      const into = linesIn(entered, ...fed.map((from) => from.out ?? null));
      // A feeder laid out inside a span above (or that span itself) may end
      // right of the column: the box goes past it.
      let boxX = spanX;
      feeders.forEach((f, i) => {
        if (f.key < (f.route ? firstLate.route : firstLate.span)) return;
        boxX = Math.max(
          boxX,
          fed[i].endX + 2 * FEED_R + 2 * halfOf(into) + g.gap,
        );
      });
      if (boxX > spanX)
        boxX += pastGates(
          boxX - 2 * FEED_R - 2 * halfOf(into) - CUT_CLEAR,
          boxX + boxRoom,
        );
      const block = line(
        span.startIndex,
        span.endIndex,
        decision.index,
        boxX + g.routeW,
        sy,
        own,
        outcome === "ends"
          ? END_MARK_ROOM
          : Math.max(CUT_JOINT, nestedFeedRoom(span.then, decision.index)),
      );
      bottom += block.rows;
      const key = spans.length;
      const leads: number[] = [];
      const after = wide.slice(pos + 1).reduce((sum, w) => sum + w, 0);
      const column =
        boxX - FEED_R - (n - 1 - pos) * FEED_STEP - after - wide[pos] / 2;
      pos += 1;
      feeders.forEach((f, i) => {
        const from = fed[i];
        const of: LinkOwner = f.route
          ? { kind: "route", key: f.key }
          : { kind: "span", key: f.key };
        const fan: { fan?: Fan } =
          from.out && into
            ? { fan: { lines: from.out, from: from.out, to: into, cols: into } }
            : {};
        if (f.route) {
          routes[f.key].span = key;
          leads.push(f.key);
        } else {
          spans[f.key].feeds = key;
          leads.push(...spans[f.key].leads);
        }
        if (f.route && from.decision === decision.index) {
          raw.push({
            kind: "feed",
            ax: from.endX,
            ay: from.y,
            bx: boxX,
            by: sy,
            mx: column,
            lineA: from.line,
            lineB: own,
            of,
            ...fan,
          });
          return;
        }
        const half = fan.fan === undefined ? 0 : halfOf(into);
        const down = from.endX + 2 * FEED_R + 2 * half;
        raw.push({
          kind: "feed",
          ax: from.endX,
          ay: from.y,
          bx: down,
          by: sy,
          mx: from.endX + FEED_R + half,
          lineA: from.line,
          lineB: own,
          of,
          ...fan,
        });
        raw.push({
          kind: "feed",
          ax: down,
          ay: sy,
          bx: boxX,
          by: sy,
          mx: boxX,
          lineA: own,
          lineB: own,
          of,
          ...(fan.fan === undefined ? {} : { fan: { ...fan.fan, from: into } }),
        });
      });
      spans.push({
        decision: decision.index,
        span: at,
        id: span.id,
        startIndex: span.startIndex,
        endIndex: span.endIndex,
        outcome,
        x: boxX,
        endX: block.x,
        y: sy,
        leads: [...new Set(leads)].sort((a, b) => a - b),
        feeds: -1,
        line: own,
        ...tall(into, g.routeH, g.routeH - 18),
        ...lined(entered),
        ...(block.out ? { out: block.out } : {}),
      });
      spanKeys[at] = key;
      if (span.then !== undefined) {
        const to = `${span.then.decision}:${span.then.span}`;
        const list = feeds.get(to) ?? [];
        list.push({ route: false, key });
        feeds.set(to, list);
      } else if (span.result === "return")
        goBack(decision.index, { kind: "span", key });
      const columns = columnRoom(span.then, decision.index, block.out);
      reach = Math.max(reach, block.x + columns);
    }
    // The routes' lines arriving at its join, those of its routes that fork
    // for a between-only span among them, and those that go on from it.
    const onward = pending.filter(
      ({ key }) => routes[key].outcome === "continues",
    );
    const joining = [
      ...onward.map(({ key }) => routes[key]),
      ...betweens.flatMap((at) =>
        (feeds.get(`${decision.index}:${at}`) ?? [])
          .filter((f) => f.route)
          .map((f) => routes[f.key]),
      ),
      ...spanKeys
        .filter((key) => key >= 0 && spans[key].outcome === "continues")
        .map((key) => spans[key]),
    ];
    const merging = linesIn(passing, ...joining.map((end) => end.out));
    const next = continuationOf(decision);
    const goingOn =
      next > decision.afterIndex && next <= end
        ? linesAt(next)
        : (lines?.of(
            lines.past(decision.index, merging?.ids ?? []),
            (id) => merging?.folded.has(id) === true,
          ) ?? null);
    // They come to it as they go on from it: folded or out.
    const arrivingLines =
      merging &&
      (lines?.of(merging.ids, (id) =>
        (goingOn?.off.has(id) ? goingOn : merging).folded.has(id),
      ) ??
        null);
    // Room for their columns up to its row, where any comes from another.
    const across = joining.some((end) => end.line !== ln);
    const columns = linesIn(arrivingLines, merging);
    const zone = columns && across ? fanRoom(columns) + 2 : 0;
    // How far before its join gates keep clear of the lines' turns, or of
    // their moving over to other places; and how far past it.
    const moves = [passing, ...joining.map((one) => one.out)].some(
      (one) => one && one !== arrivingLines,
    );
    const turning = across
      ? Math.max(TURN_R, zone)
      : columns && moves
        ? fanRoom(columns)
        : 0;
    const follows = next > decision.afterIndex && next <= end;
    const past = Math.max(
      JOIN_ROOM,
      follows ? headingRoom(next) + CUT_CLEAR : tail,
    );
    const nodeHeight = tall(leaving, g.decH, g.decH - 16);
    // The ways back to this choice (over the top, in lanes above its
    // routes), a between-only span on its lane, and where its join goes.
    const { joinX, forks } = waysBack(
      decision,
      x,
      y,
      ln,
      start,
      reach,
      betweens,
      pending,
      spanKeys,
      {
        w: nodeW,
        h: nodeBox({ ...(test ? { test } : {}), ...nodeHeight }).h,
        right: bx + pillW,
        zone,
        passes: passers !== null,
        turning,
        past,
      },
    );
    let joined = false;
    // Where each route's and span's line ends: an end mark, or a line on
    // into the join (a route going on into a between-only span also goes
    // on to what follows the choice, its way back forking off that line).
    const ending: {
      outcome: RouteOutcome;
      endX: number;
      y: number;
      line: number;
      of: LinkOwner;
      out?: Bundle | undefined;
    }[] = [
      ...(passers === null
        ? []
        : [
            {
              outcome: "continues" as const,
              endX: x,
              y,
              line: ln,
              of: { kind: "test", key: decision.index } as const,
              out: passing ?? undefined,
            },
          ]),
      ...pending.map(({ key, endX, y: at }) => ({
        outcome: routes[key].outcome,
        endX,
        y: at,
        line: routes[key].line,
        of: { kind: "route", key } as const,
        out: routes[key].out,
      })),
      ...spanKeys
        .filter((key) => key >= 0)
        .map((key) => ({ span: spans[key], key }))
        .filter(
          ({ span }) => span.outcome === "continues" || span.outcome === "ends",
        )
        .map(({ span, key }) => ({
          outcome: span.outcome,
          endX: span.endX,
          y: span.y,
          line: span.line,
          of: { kind: "span", key } as const,
          out: span.out,
        })),
      ...forks.map((key) => ({
        outcome: "continues" as const,
        endX: routes[key].endX,
        y: routes[key].y,
        line: routes[key].line,
        of: { kind: "route", key } as const,
        out: routes[key].out,
      })),
    ];
    // The lines arriving at the join: its dot is drawn only where they
    // meet (two or more), or where none does and it starts the line
    // carrying on; a single one runs on through it (Phase 63 item 12g).
    let arrivals = 0;
    let arriving: (typeof ending)[number] | null = null;
    let arrivingLink = -1;
    for (const one of ending) {
      const { outcome, endX, y: lineY, line: lineOf, of, out } = one;
      if (outcome === "ends") {
        ends.push({
          x: endX + END_MARK_DX,
          y: lineY,
          line: lineOf,
          of,
          ...endHalf(out),
        });
        continue;
      }
      joined = true;
      arrivals += 1;
      arriving = one;
      arrivingLink = raw.length;
      raw.push({
        kind: "join",
        ax: endX,
        ay: lineY,
        bx: joinX,
        by: y,
        mx: joinX,
        lineA: lineOf,
        lineB: ln,
        of,
        ...(zone > 0 ? { zone: Math.max(TURN_R, zone) } : {}),
        ...(out && arrivingLines && columns
          ? {
              fan: {
                lines: out,
                from: of.kind === "test" ? coming : out,
                to: arrivingLines,
                cols: columns,
              },
            }
          : {}),
      });
    }
    // A single line along the join's own line runs straight through it:
    // drawn on in a stretch's look, with no connector piece between.
    if (arrivals === 1 && arriving !== null && arriving.line === ln)
      raw[arrivingLink].bare = true;
    // Routes' lines come together with no mark at a test's join; a bar
    // across them stands for the dot at any other, and wherever some of
    // them stop or start there.
    const changes = arrivingLines !== goingOn;
    const barred = arrivingLines !== null || goingOn !== null;
    if (joined || next > decision.afterIndex)
      joins.push({
        x: joinX,
        y,
        line: ln,
        of: decision.index,
        dot: barred ? changes || (!test && arrivals !== 1) : arrivals !== 1,
        ...(barred
          ? {
              half: Math.max(halfOf(arrivingLines), halfOf(goingOn)) + BAR_OVER,
            }
          : {}),
      });
    // A single line arriving straight along the decision's own line (its
    // first route, not forking) carries its count group on through the
    // join: the stretches either side share one count line.
    const straight =
      arrivals === 1 &&
      !changes &&
      arriving !== null &&
      arriving.of.kind === "route" &&
      arriving.line === ln &&
      !forks.includes(arriving.of.key);
    mapDecisions.push({
      index: decision.index,
      prompt: decision.prompt,
      afterIndex: decision.afterIndex,
      parent: decision.parent,
      x,
      y,
      routes: routeKeys,
      spans: spanKeys.filter((key) => key >= 0),
      next,
      line: ln,
      ...(test ? { test: true as const } : nodeHeight),
      ...lined(leaving),
    });
    const rows = Math.max(1, bottom);
    if (firstGate !== undefined && gate !== null) {
      gated.push({ from: gate, to: joinX });
      gate = null;
    }
    return {
      x: joinX,
      carry: straight ? carryFirst : -1,
      rows,
      belowLeft: rows > 1 ? x + nodeW : Number.POSITIVE_INFINITY,
      out: goingOn,
    };
  }

  /** The routes' lines out of a route's or span's end. */
  const outOf = (of: Owned): Bundle | undefined =>
    of.kind === "route" ? routes[of.key].out : spans[of.key].out;

  /** Notes a route or span going back to decision `target`. */
  function goBack(target: number, owned: Owned): void {
    const list = backTo.get(target) ?? [];
    list.push(owned);
    backTo.set(target, list);
  }

  const rowOf = (y: number) => Math.round(y / g.rowH);
  // Half a compact count's width, by its screens (formatting is slow, and
  // the ways back ask for every stretch under them).
  const halves = new Map<number, number>();
  const countHalf = (screens: number): number => {
    let half = halves.get(screens);
    if (half === undefined) {
      half = (countText(screens, 0).length * COUNT_EM * 12) / 2;
      halves.set(screens, half);
    }
    return half;
  };

  /**
   * What lies on each row of the block laid out since `from`, for the ways
   * back (Phase 63 item 12e): where a climb must not pass (`block`, x
   * ranges: a node, a pill, a span's box, a card, a count, a chapter's
   * heading, a join dot, an end mark, a curve or a column of a connector,
   * and the lanes, climbs and runs of the ways back laid out already), and
   * the forward lines a climb crosses with a hop (`across`: x0, x1, line in
   * threes). Rows by the layout's row heights (`rowOf`), only those from
   * `rowLo` to `rowHi`, and only what reaches right of `minX` (no climb
   * goes left of it).
   */
  function rowsSince(
    from: Mark,
    minX: number,
    rowLo: number,
    rowHi: number,
  ): BlockRows {
    const block = new Map<number, number[]>();
    const across = new Map<number, number[]>();
    const add = (row: number, x0: number, x1: number) => {
      if (row < rowLo || row > rowHi || x1 < minX) return;
      let list = block.get(row);
      if (list === undefined) {
        list = [];
        block.set(row, list);
      }
      list.push(x0, x1);
    };
    const addRows = (r0: number, r1: number, x0: number, x1: number) => {
      if (x1 < minX) return;
      const hi = Math.min(Math.max(r0, r1), rowHi);
      for (let r = Math.max(Math.min(r0, r1), rowLo); r <= hi; r += 1)
        add(r, x0, x1);
    };
    const flat = (row: number, x0: number, x1: number, ln: number) => {
      if (pinned.has(ln) || !(x1 > x0)) return;
      if (row < rowLo || row > rowHi || x1 < minX) return;
      let list = across.get(row);
      if (list === undefined) {
        list = [];
        across.set(row, list);
      }
      list.push(x0, x1, ln);
    };
    const R = RETURN.r;
    // A count group's count line, centred on its stretches together (as
    // far as they go so far), besides each stretch's own middle, where it
    // goes should a climb end up crossing the centre (`stripOf`, below).
    const seen = new Set<number>();
    for (let i = from[0]; i < runs.length; i += 1) {
      const r = runs[i];
      const row = rowOf(r.y);
      flat(row, r.x0, r.x1, r.line);
      const group = groups[r.group];
      if (group.length > 1 && !seen.has(r.group)) {
        seen.add(r.group);
        let screens = 0;
        let cards = 0;
        for (const k of group) {
          screens += runs[k].end - runs[k].start + 1;
          cards += runs[k].bookmarks.length;
        }
        if (cards === 0) {
          const mid =
            (runs[group[0]].x0 + runs[group[group.length - 1]].x1) / 2;
          const half = countHalf(screens) + 2;
          add(row, mid - half, mid + half);
        }
      }
      if (r.bookmarks.length === 0) {
        const mid = (r.x0 + r.x1) / 2;
        const half = countHalf(r.end - r.start + 1) + 2;
        add(row, mid - half, mid + half);
      } else
        for (let j = 0; j < r.bookmarks.length; j += 1) {
          const at = r.x0 + cardLeft(r, j);
          add(row, at - 3, at + CARD.w + 3);
        }
    }
    for (let i = from[1]; i < mapDecisions.length; i += 1) {
      const d = mapDecisions[i];
      const row = rowOf(d.y);
      const right = d.x + nodeBox(d).w;
      add(row, d.x - 2, right + 2);
      let low = row;
      for (const key of d.routes) low = Math.max(low, rowOf(routes[key].y));
      const pills = d.routes.length > 0 ? routes[d.routes[0]].x : right;
      if (low > row) addRows(row + 1, low, right - 1, pills + 1);
    }
    for (let i = from[2]; i < routes.length; i += 1) {
      const r = routes[i];
      add(rowOf(r.y), r.x - 2, r.x + pillBox(r).w + 2);
    }
    for (let i = from[3]; i < raw.length; i += 1) {
      const l = raw[i];
      if (l.kind === "branch") continue;
      const rowA = rowOf(l.ay);
      const rowB = rowOf(l.by);
      if (l.kind === "feed") {
        if (rowA === rowB) {
          flat(rowA, l.ax, l.bx, l.lineA);
          continue;
        }
        const turn = FEED_R + halfOf(l.fan?.cols);
        flat(rowA, l.ax, l.mx - turn, l.lineA);
        addRows(rowA, rowB, l.mx - turn - 2, l.mx + turn + 2);
        flat(rowB, l.mx + turn, l.bx, l.lineB);
        continue;
      }
      if (rowA === rowB) {
        flat(rowA, l.ax, l.bx, l.lineA);
        continue;
      }
      const turn = l.zone ?? TURN_R;
      flat(rowA, l.ax, l.bx - turn, l.lineA);
      addRows(rowB + 1, rowA, l.bx - turn - 2, l.bx + 2);
    }
    for (let i = from[4]; i < joins.length; i += 1)
      if (joins[i].dot !== false)
        add(rowOf(joins[i].y), joins[i].x - 7, joins[i].x + 7);
    for (let i = from[5]; i < ends.length; i += 1)
      add(rowOf(ends[i].y), ends[i].x - 9, ends[i].x + 9);
    for (let i = from[6]; i < spans.length; i += 1) {
      const sp = spans[i];
      add(rowOf(sp.y), sp.x - 2, sp.x + g.routeW + 2);
    }
    for (let i = from[7]; i < chapters.length; i += 1) {
      const c = chapters[i];
      add(rowOf(c.y), c.x - 1, c.x + CHAPTER.w + 1);
      flat(rowOf(c.y), c.x, c.x + CHAPTER.w, c.line);
    }
    for (let i = from[8]; i < returns.length; i += 1) {
      const r = returns[i];
      if (r.box) continue;
      addRows(rowOf(r.ty), rowOf(r.sy), r.cx - R - 2, r.cx + 2);
      add(rowOf(r.sy), r.sx, r.cx);
    }
    const over = new Map<number, number[]>();
    for (let i = from[9]; i < lanes.length; i += 1) {
      const lane = lanes[i];
      const row = rowOf(lane.ty);
      if (row < rowLo || row > rowHi || lane.x1 + 2 < minX) continue;
      add(row, lane.x0 - 2, lane.x1 + 2);
      const list = over.get(row) ?? [];
      list.push(lane.x0 - 2, lane.x1 + 2);
      over.set(row, list);
    }
    return { block, across, over, merged: new Map() };
  }

  /**
   * The ways back to `decision` (Phase 63 item 12e), laid out once its
   * routes and spans are: each from where its route or span ends (`back`:
   * its own `return` routes and spans, and routes nested in it whose
   * `returnTo` names it), up a climb clear of everything it would cross but
   * forward lines (pushed right past a node, a pill, a card, a curve, and
   * past the lanes of the decisions inside that it would cross, so lanes
   * nest and never cross), left along a lane above the decision's line,
   * and down onto its node with an arrowhead. Ways back that leave from one
   * of its routes or spans share a lane; lanes of one decision that would
   * interleave merge, the one reaching further right runs higher and lands
   * further left on the node, at most `RETURN.lanes` of them. A
   * between-only span is drawn on its lane, right of everything its routes
   * draw: each route going on to it forks there, its way back peeling off
   * its line (`FORK_PEEL`) into one climb with the others' to the lane and
   * running into the span's line, whose own way back runs on from the box
   * to the node; the routes' forward lines go on to the join.
   * Each lane runs `RETURN.gap` above the tallest thing under it on the
   * decision's line (an inner lane included); its join goes right of every
   * climb. Returns that join's x and the routes forking for a between-only
   * span.
   */
  function waysBack(
    decision: ResolvedDecision,
    x: number,
    y: number,
    ln: number,
    start: Mark,
    reach: number,
    betweens: readonly number[],
    pending: readonly { key: number; endX: number; y: number }[],
    spanKeys: number[],
    /**
     * Its node's width and height, where its pills end, how much room its
     * routes' lines take to turn up to its join (0: none), and whether some
     * pass it by along its row.
     */
    node: {
      w: number;
      h: number;
      right: number;
      zone: number;
      passes: boolean;
      /** How far before and past its join gates keep clear of (`GATE`). */
      turning: number;
      past: number;
    },
  ): { joinX: number; forks: number[] } {
    const owned = backTo.get(decision.index) ?? [];
    backTo.delete(decision.index);
    const joinAt = (at: number) =>
      at + pastGates(at - node.turning - CUT_CLEAR, at + node.past);
    const plainJoin = reach + Math.max(g.gap, node.zone);
    const turnW = Math.max(TURN_R, node.zone);
    if (owned.length === 0 && betweens.length === 0)
      return { joinX: joinAt(plainJoin), forks: [] };
    const R = RETURN.r;
    // Only the rows from the decision's down to its lowest way's source,
    // right of the leftmost source (a between-only span's forks and box:
    // everything).
    let minX = Number.POSITIVE_INFINITY;
    let rowHi = rowOf(y);
    for (const of of owned) {
      const el = of.kind === "route" ? routes[of.key] : spans[of.key];
      minX = Math.min(minX, el.endX);
      rowHi = Math.max(rowHi, rowOf(el.y));
    }
    if (betweens.length > 0) {
      minX = Number.NEGATIVE_INFINITY;
      rowHi = Number.POSITIVE_INFINITY;
    }
    const rows = rowsSince(start, minX - RETURN.clear - 1, rowOf(y), rowHi);
    // The decision's own end marks, not laid yet, stand in a climb's way.
    const endMark = (endX: number, at: number) => {
      const row = rowOf(at);
      const list = rows.block.get(row) ?? [];
      list.push(endX + END_MARK_DX - 9, endX + END_MARK_DX + 9);
      rows.block.set(row, list);
    };
    for (const p of pending)
      if (routes[p.key].outcome === "ends") endMark(p.endX, p.y);
    for (const key of spanKeys)
      if (key >= 0 && spans[key].outcome === "ends")
        endMark(spans[key].endX, spans[key].y);
    const dRow = rowOf(y);
    const nRoutes = decision.routes.length;
    // Which of the decision's routes (or, past them, spans) holds an item.
    const keyOf = (item: number): number => {
      for (let i = 0; i < nRoutes; i += 1) {
        const r = decision.routes[i];
        if (item >= r.startIndex && item <= r.endIndex) return i;
      }
      for (let j = 0; j < decision.shared.length; j += 1) {
        const s = decision.shared[j];
        if (item >= s.startIndex && item <= s.endIndex) return nRoutes + j;
      }
      return -1;
    };
    const ways: Way[] = owned.map((of) => {
      const el = of.kind === "route" ? routes[of.key] : spans[of.key];
      const row = rowOf(el.y);
      return {
        of,
        fork: false,
        box: false,
        sx: el.endX,
        sy: el.y,
        lineS: el.line,
        row,
        cx: climbAt(rows, el.endX, el.endX + R, dRow, row, R, pastGates),
        key: keyOf(el.startIndex),
      };
    });
    let maxDirect = Number.NEGATIVE_INFINITY;
    for (const w of ways) maxDirect = Math.max(maxDirect, w.cx);
    // A between-only span (one at most, by the format), on the lane.
    const forks: number[] = [];
    let box: { line: number; at: Mark; end: number } | null = null;
    for (const at of betweens) {
      const span = decision.shared[at];
      const own = lineCount++;
      const feeders = feeds.get(`${decision.index}:${at}`) ?? [];
      feeds.delete(`${decision.index}:${at}`);
      // On the lane right of the direct ways' climbs (their lane must not
      // pass through it) and of the decision's pills, and as far left as
      // its line's end allows: the forks climb right of that and of the
      // routes' ends.
      const boxRoom = g.routeW + headingRoom(span.startIndex) + CUT_CLEAR;
      const clearBox = (at: number) =>
        at + pastGates(at - CUT_CLEAR, at + boxRoom);
      let boxX = clearBox(Math.max(reach, maxDirect + R) + g.gap);
      const at0 = mark();
      const block = line(
        span.startIndex,
        span.endIndex,
        decision.index,
        boxX + g.routeW,
        y,
        own,
        CUT_JOINT,
      );
      const leftmost = Math.max(
        maxDirect + R + g.gap,
        node.right + g.gap,
        reach - (block.x - boxX),
      );
      // Laid out clear of gates, it stays where it is.
      if (leftmost < boxX && gate === null) {
        const dx = leftmost - boxX;
        shift(at0, mark(), dx, 0);
        block.x += dx;
        boxX = leftmost;
      }
      const key = spans.length;
      const leads: number[] = [];
      for (const f of feeders)
        if (f.route) {
          routes[f.key].span = key;
          leads.push(f.key);
          forks.push(f.key);
        }
      spans.push({
        decision: decision.index,
        span: at,
        id: span.id,
        startIndex: span.startIndex,
        endIndex: span.endIndex,
        // Its end offers its choice again whenever reading enters it
        // (after the last route it is skipped): drawn going back, as a
        // `return` route is, never an end mark.
        outcome: "returns",
        x: boxX,
        endX: block.x,
        y,
        leads: [...new Set(leads)].sort((a, b) => a - b),
        feeds: -1,
        line: own,
      });
      spanKeys[at] = key;
      box = { line: own, at: at0, end: block.x };
      // The forks peel off their lines (`FORK_PEEL`) half a gap past the
      // routes' ends and the span's line, into one climb: a fork from a
      // higher line meets the climbs from below above that line, which
      // they cross with a gap.
      const past = Math.max(block.x, reach);
      let forkX = past + g.gap / 2 + FORK_PEEL.w;
      for (let moved = true; moved; ) {
        moved = false;
        for (const k of forks) {
          const at = climbAt(
            rows,
            past,
            forkX,
            dRow,
            rowOf(routes[k].y),
            FORK_PEEL.w,
            pastGates,
          );
          if (at > forkX) {
            forkX = at;
            moved = true;
          }
        }
      }
      for (const k of forks) {
        const r = routes[k];
        const row = rowOf(r.y);
        const cx = forkX;
        ways.push({
          of: { kind: "route", key: k },
          fork: true,
          box: false,
          sx: cx - FORK_PEEL.w,
          sy: r.y,
          lineS: r.line,
          row,
          cx,
          key: 0,
        });
      }
      ways.push({
        of: { kind: "span", key },
        fork: false,
        box: true,
        sx: boxX,
        sy: y,
        lineS: own,
        row: dRow,
        cx: boxX + R,
        key: 0,
      });
    }
    // Its join right of every climb: clear of its dot, and of its joining
    // lines' turns up from the rows below.
    let maxCx = Number.NEGATIVE_INFINITY;
    for (const w of ways) if (!w.box) maxCx = Math.max(maxCx, w.cx);
    const turns =
      pending.some(
        (p) => routes[p.key].outcome === "continues" && rowOf(p.y) !== dRow,
      ) ||
      forks.some((k) => rowOf(routes[k].y) !== dRow) ||
      spanKeys.some(
        (key) =>
          key >= 0 &&
          spans[key].outcome === "continues" &&
          rowOf(spans[key].y) !== dRow,
      );
    const joinX = joinAt(
      Math.max(
        plainJoin,
        box === null ? Number.NEGATIVE_INFINITY : box.end + g.gap,
        maxCx + RETURN.clear + (turns ? turnW : 7),
      ),
    );
    // The decision's own forward lines, not laid yet, cross its climbs too.
    const forward = (endX: number, at: number, lineOf: number) => {
      const row = rowOf(at);
      const to = row === dRow ? joinX : joinX - turnW;
      let list = rows.across.get(row);
      if (list === undefined) {
        list = [];
        rows.across.set(row, list);
      }
      list.push(endX, to, lineOf);
    };
    if (node.passes) forward(x, y, ln);
    for (const p of pending)
      if (routes[p.key].outcome === "continues")
        forward(p.endX, p.y, routes[p.key].line);
    for (const k of forks) forward(routes[k].endX, routes[k].y, routes[k].line);
    for (const key of spanKeys)
      if (key >= 0 && spans[key].outcome === "continues")
        forward(spans[key].endX, spans[key].y, spans[key].line);
    // The lanes: one per group of ways back, innermost first.
    let groups: Way[][];
    if (box !== null) groups = [ways];
    else {
      const byKey = new Map<number, Way[]>();
      for (const w of ways) {
        const list = byKey.get(w.key) ?? [];
        list.push(w);
        byKey.set(w.key, list);
      }
      const ranges = [...byKey.values()]
        .map((list) => ({
          list,
          lo: Math.min(...list.map((w) => w.cx)),
          hi: Math.max(...list.map((w) => w.cx)),
        }))
        .sort((a, b) => a.lo - b.lo);
      const merged: typeof ranges = [];
      const apart = 2 * R + RETURN.clear;
      for (const range of ranges) {
        const last = merged[merged.length - 1];
        if (last !== undefined && range.lo <= last.hi + apart) {
          last.list = [...last.list, ...range.list];
          last.hi = Math.max(last.hi, range.hi);
        } else merged.push({ ...range });
      }
      while (merged.length > RETURN.lanes) {
        const [a, b] = merged.splice(0, 2);
        merged.unshift({
          list: [...a.list, ...b.list],
          lo: a.lo,
          hi: Math.max(a.hi, b.hi),
        });
      }
      groups = merged.map((m) => m.list);
    }
    // What lies under the lanes on the decision's line: how far up each
    // thing there is drawn, over its x range (the node itself, its first
    // route's pill and line, the decisions on it and their lanes).
    const under: number[] = [x, x + node.w, node.h / 2 + 1.5];
    const runUp = (r: StripRun) =>
      Math.max(COUNT_REACH + halfOf(r.bundle), DRAWN_REACH.here);
    for (let i = start[0]; i < runs.length; i += 1)
      if (runs[i].line === ln)
        under.push(
          runs[i].x0,
          runs[i].x1,
          runs[i].bookmarks.length > 0
            ? Math.max(DRAWN_REACH.card, halfOf(runs[i].bundle))
            : runUp(runs[i]),
        );
    for (let i = start[1]; i < mapDecisions.length; i += 1)
      if (mapDecisions[i].line === ln)
        under.push(
          mapDecisions[i].x,
          mapDecisions[i].x + nodeBox(mapDecisions[i]).w,
          nodeBox(mapDecisions[i]).h / 2 + 1.5,
        );
    for (let i = start[2]; i < routes.length; i += 1)
      if (routes[i].line === ln && routes[i].y === y)
        under.push(
          routes[i].x,
          routes[i].x + pillBox(routes[i]).w,
          pillBox(routes[i]).h / 2 + 1.75,
        );
    for (let i = start[4]; i < joins.length; i += 1)
      if (joins[i].line === ln)
        under.push(
          joins[i].x - 5,
          joins[i].x + 5,
          DRAWN_REACH.join + (joins[i].half ?? 0),
        );
    for (let i = start[5]; i < ends.length; i += 1)
      if (ends[i].line === ln)
        under.push(ends[i].x - 7, ends[i].x + 7, DRAWN_REACH.here);
    for (let i = start[7]; i < chapters.length; i += 1)
      if (chapters[i].line === ln)
        under.push(
          chapters[i].x,
          chapters[i].x + CHAPTER.w,
          (chapters[i].h ?? CHAPTER.h) / 2 + 1.25,
        );
    for (let i = start[9]; i < lanes.length; i += 1)
      if (lanes[i].line === ln)
        under.push(lanes[i].x0, lanes[i].x1, lanes[i].h + lanes[i].up);
    const underIn = (a: number, b: number) => {
      let most = 0;
      for (let i = 0; i < under.length; i += 3)
        if (under[i + 1] >= a && under[i] <= b && under[i + 2] > most)
          most = under[i + 2];
      return most;
    };
    // What a between-only span's line on the lane reaches above and below.
    let boxUp = 0;
    let boxDown = 0;
    if (box !== null) {
      boxUp = boxDown = DRAWN_REACH.decision;
      for (let i = box.at[0]; i < runs.length; i += 1)
        if (runs[i].line === box.line) {
          const cards = runs[i].bookmarks.length > 0;
          const half = halfOf(runs[i].bundle);
          boxUp = Math.max(
            boxUp,
            half,
            cards ? DRAWN_REACH.card : runUp(runs[i]),
          );
          boxDown = Math.max(
            boxDown,
            half,
            cards ? DRAWN_REACH.cardCount : DRAWN_REACH.here,
          );
        }
      for (let i = box.at[7]; i < chapters.length; i += 1)
        if (chapters[i].line === box.line) {
          boxUp = Math.max(boxUp, DRAWN_REACH.chapter);
          boxDown = Math.max(boxDown, DRAWN_REACH.chapter);
        }
    }
    const lowest = node.h / 2 + R + RETURN_HEAD.len + 2;
    const mid = x + node.w / 2;
    let below = 0;
    groups.forEach((list, i) => {
      const landing = mid + ((groups.length - 1) / 2 - i) * RETURN.landing;
      let hi = Number.NEGATIVE_INFINITY;
      for (const w of list) hi = Math.max(hi, w.cx);
      const carries = box !== null;
      const up = carries ? Math.max(RETURN.stroke, boxUp) : RETURN.stroke;
      const down = carries ? Math.max(RETURN.stroke, boxDown) : RETURN.stroke;
      const x0 = landing - RETURN_HEAD.half - 1;
      const x1 = hi + 1;
      const h = Math.max(
        Math.max(below, underIn(x0 - R, x1)) + RETURN.gap + down,
        lowest,
      );
      below = h + up;
      lanes.push({
        target: decision.index,
        line: ln,
        ty: y,
        x0,
        x1,
        h,
        up,
        down,
      });
      if (box !== null) pinned.set(box.line, { base: ln, h });
      for (const w of list) {
        const hops: number[] = [];
        if (!w.box)
          for (let r = dRow; r < w.row; r += 1) {
            const at = acrossAt(rows, r, w.cx);
            if (at >= 0 && !hops.includes(at)) hops.push(at);
          }
        returns.push({
          target: decision.index,
          of: w.of,
          fork: w.fork,
          box: w.box,
          head: !w.fork,
          sx: w.sx,
          sy: w.sy,
          lineS: w.lineS,
          cx: w.cx,
          laneLine: ln,
          ty: y,
          h,
          lx: w.fork && box !== null ? box.end : landing,
          hops,
        });
      }
    });
    return { joinX, forks };
  }

  // The main line along row 0 from x 0, one top-level decision after
  // another, the story's tail and end mark after the last.
  const last = items.length - 1;
  let x = 0;
  let idx = 0;
  let carry = -1;
  for (const decision of children.get(-1) ?? []) {
    if (decision.afterIndex < idx || decision.afterIndex > last) continue;
    if (placed.has(decision.index)) continue;
    const head = headOf(decision);
    x = addRun(idx, decision.afterIndex, x, 0, 0, carry, head.w);
    const block = layoutDecision(decision, x, 0, 0, last, head, 0);
    x = block.x;
    carry = block.carry;
    const next = continuationOf(decision);
    if (next <= decision.afterIndex || next > last) {
      idx = last + 1;
      break;
    }
    idx = next;
  }
  let storyEnd = -1;
  if (idx <= last) {
    x = addRun(idx, last, x, 0, 0, carry, END_MARK_ROOM);
    storyEnd = ends.length;
    ends.push({
      x: x + END_MARK_DX,
      y: 0,
      line: 0,
      ...endHalf(linesAt(runs[runs.length - 1].start)),
    });
  }

  // Each line's row (where its pill was laid out), the x it spans (from
  // its decision's box, over the branch curves, to its join or past its
  // end mark by the "you are here" ring that can sit there) and its cards;
  // then its height, and every element's.
  const rows = new Int32Array(lineCount);
  const from = new Float64Array(lineCount).fill(Number.POSITIVE_INFINITY);
  const to = new Float64Array(lineCount).fill(Number.NEGATIVE_INFINITY);
  // A line drawn on a lane takes no part: its lane's choice's line makes
  // the lane's room (`lanes` below), and it sits its lane's height above.
  const span = (ln: number, x0: number, x1: number) => {
    if (pinned.has(ln)) return;
    if (x0 < from[ln]) from[ln] = x0;
    if (x1 > to[ln]) to[ln] = x1;
  };
  // The rooms lines need past `LINE_ROOM` (line, x0, x1, up, down in
  // fives): a card's, and a lane's over the choice's line it runs above.
  const roomRanges: number[] = [];
  const ring = DRAWN_REACH.card - CARD.h / 2;
  // Routes' lines side by side reach out from the line they are drawn on.
  const widen = (ln: number, x0: number, x1: number, half: number) => {
    if (half <= 0 || pinned.has(ln)) return;
    roomRanges.push(ln, x0, x1, LINE_ROOM + half, LINE_ROOM + half);
    widened.push({ line: ln, x0, x1, half });
  };
  const widened: { line: number; x0: number; x1: number; half: number }[] = [];
  for (const r of runs) {
    span(r.line, r.x0, r.x1);
    widen(r.line, r.x0, r.x1, halfOf(r.bundle));
    if (r.bookmarks.length > 0 && !pinned.has(r.line))
      roomRanges.push(
        r.line,
        r.x0 + cardLeft(r, 0) - ring,
        r.x1 - CARD.inset + ring,
        LINE_ROOM + CARD_ABOVE,
        LINE_ROOM + CARD_BELOW,
      );
  }
  for (const lane of lanes)
    roomRanges.push(
      lane.line,
      lane.x0 - RETURN.r,
      lane.x1 + RETURN.r,
      lane.h + lane.up + RETURN.pad,
      LINE_ROOM,
    );
  // A way back's run along its row and its climb's foot are its line's.
  for (const r of returns) if (!r.box) span(r.lineS, r.sx, r.cx + 2);
  for (const d of mapDecisions) {
    span(d.line, d.x, d.x + nodeBox(d).w);
    widen(d.line, d.x, d.x + nodeBox(d).w, halfOf(d.bundle));
  }
  for (const c of chapters) {
    span(c.line, c.x, c.x + CHAPTER.w);
    widen(c.line, c.x, c.x + CHAPTER.w, halfOf(c.bundle));
  }
  for (const r of routes) {
    rows[r.line] = Math.round(r.y / g.rowH);
    span(r.line, r.x - g.gap, r.x + pillBox(r).w);
    widen(r.line, r.x - g.gap, r.x + pillBox(r).w, halfOf(r.bundle));
  }
  for (const r of spans) {
    rows[r.line] = Math.round(r.y / g.rowH);
    span(r.line, r.x - g.gap, r.x + g.routeW);
    widen(r.line, r.x - g.gap, r.x + g.routeW, halfOf(r.bundle));
  }
  for (const l of raw)
    if (l.kind === "feed") {
      // Along its route's row to its column down, along its span's after.
      span(l.lineA, l.ax, l.mx);
      span(l.lineB, l.mx, l.bx);
    } else if (l.kind !== "branch") span(l.lineA, l.ax, l.bx);
  for (const l of raw) {
    if (l.fan === undefined) continue;
    if (l.kind === "feed") {
      widen(l.lineA, l.ax, l.mx, halfOf(l.fan.from));
      widen(l.lineB, l.mx, l.bx, halfOf(l.fan.to));
    } else if (l.kind === "join") {
      widen(l.lineA, l.ax, l.bx, halfOf(l.fan.from));
      if (l.lineA === l.lineB) widen(l.lineB, l.ax, l.bx, halfOf(l.fan.to));
    }
  }
  for (const p of joins) span(p.line, p.x - 5, p.x + 5);
  for (const p of ends) span(p.line, p.x - 7, p.x + DRAWN_REACH.here);
  rows[0] = 0;
  const offset = lineOffsets(rows, from, to, roomRanges);
  for (const [ln, { base, h }] of pinned) offset[ln] = offset[base] - h;
  for (const list of [runs, mapDecisions, routes, spans, joins, ends, chapters])
    for (const e of list) e.y = offset[e.line];
  for (const l of raw) {
    l.ay = offset[l.lineA];
    l.by = offset[l.lineB];
  }
  // How far routes' lines reach either side of line `ln` at `x`.
  const byLine = new Map<number, typeof widened>();
  for (const one of widened) {
    const list = byLine.get(one.line) ?? [];
    list.push(one);
    byLine.set(one.line, list);
  }
  const halfAt = (ln: number, x: number) => {
    let half = 0;
    for (const one of byLine.get(ln) ?? [])
      if (one.x0 <= x && x <= one.x1) half = Math.max(half, one.half);
    return half;
  };
  const heights = new Map(
    mapDecisions.map((d) => [d.index, nodeBox(d).h] as const),
  );
  const stripReturns: StripReturn[] = returns.map((r) => {
    const base = offset[r.laneLine];
    const ly = base - r.h;
    const hops = r.hops.map((ln) => halfAt(ln, r.cx));
    const cap = r.box || r.fork ? 0 : halfOf(outOf(r.of));
    return {
      target: r.target,
      of: r.of,
      fork: r.fork,
      box: r.box,
      head: r.head,
      sx: r.sx,
      sy: r.box ? ly : offset[r.lineS],
      cx: r.cx,
      ly,
      lx: r.lx,
      top: base - (heights.get(r.target) ?? g.decH) / 2,
      hops: r.hops.map((ln) => offset[ln]),
      ...(hops.some((half) => half > 0) ? { hopHalves: hops } : {}),
      ...(cap > 0 ? { cap: cap + BAR_OVER } : {}),
    };
  });
  // A way leaving from inside another decision's way back (that one's
  // lane above it, its climb right of it) runs along its row through that
  // climb, which has a gap there: lanes never cross. By the lines' heights
  // as laid out.
  for (const w of stripReturns) {
    if (w.box || w.fork || !(w.cx - RETURN.r > w.sx)) continue;
    for (const inner of stripReturns)
      if (
        !inner.box &&
        inner.cx > w.sx &&
        inner.cx < w.cx - RETURN.r &&
        w.sy > inner.ly + RETURN.r &&
        w.sy < inner.sy - riseOf(inner) &&
        !inner.hops.includes(w.sy)
      ) {
        (inner.hops as number[]).push(w.sy);
        (inner.hopHalves as number[] | undefined)?.push(0);
      }
  }
  for (const r of stripReturns) {
    if (r.hopHalves === undefined) {
      (r.hops as number[]).sort((a, b) => b - a);
      continue;
    }
    const halves = r.hopHalves;
    const both = r.hops.map((at, k) => ({ at, half: halves[k] }));
    both.sort((a, b) => b.at - a.at);
    const sorted = r as Mutable<StripReturn>;
    sorted.hops = both.map(({ at }) => at);
    sorted.hopHalves = both.map(({ half }) => half);
  }
  // The count lines (Phase 63 item 12g): one per count group, on its
  // first stretch (with cards, on the first one holding cards, its text
  // under that one's first card). A compact group of several stretches
  // has it centred on them together, the join between included, or as
  // near that as clears the ways back's climbs crossing them (one laid
  // out while the group was shorter: the climb of a way back from a
  // sibling route, up between the stretch and the join), else in the
  // middle of the longest of them.
  const climbs = stripReturns.filter((r) => !r.box);
  // The point nearest `at` in [lo, hi] where a count `half` wide clears
  // every climb up across (or off) line y; NaN for none.
  const clearOf = (
    at: number,
    half: number,
    y: number,
    lo: number,
    hi: number,
  ) => {
    const out = gatesIn(lo, hi).flatMap((x) => [
      x - half - CUT_CLEAR,
      x + half + CUT_CLEAR,
    ]);
    for (const r of climbs)
      if (r.ly < y && r.sy >= y)
        out.push(
          r.cx - half - RETURN.clear - (r.sy === y ? turnOf(r) : 0),
          r.cx + half + RETURN.clear,
        );
    const free = (p: number) => {
      if (p < lo || p > hi) return false;
      for (let i = 0; i < out.length; i += 2)
        if (p > out[i] && p < out[i + 1]) return false;
      return true;
    };
    let best = Number.NaN;
    for (const p of [at, ...out])
      if (free(p) && !(Math.abs(p - at) >= Math.abs(best - at))) best = p;
    return best;
  };
  /** The gates between two places. */
  const gatesIn = (lo: number, hi: number): number[] =>
    gated.flatMap(({ from, to }) => {
      const at = Math.max(0, Math.ceil((lo - from) / GATE.step));
      const past = Math.floor((Math.min(to, hi) - from) / GATE.step) + 1;
      return Array.from(
        { length: Math.max(0, past - at) },
        (_, k) => from + (at + k) * GATE.step,
      );
    });
  const counted: [(typeof runs)[number], number, number, number][] = [];
  for (const group of groups) {
    const members = group.map((k) => runs[k]);
    let screens = 0;
    let cards = 0;
    for (const m of members) {
      screens += m.end - m.start + 1;
      cards += m.bookmarks.length;
    }
    let carrier = members[0];
    let at: number;
    if (cards > 0) {
      carrier = members.find((m) => m.bookmarks.length > 0) ?? carrier;
      at = carrier.x0 + cardLeft(carrier, 0);
    } else {
      const tail = members[members.length - 1];
      at = (carrier.x0 + tail.x1) / 2;
      if (
        members.length > 1 ||
        (gated.length > 0 && gatesIn(carrier.x0, tail.x1).length > 0)
      ) {
        const half = countHalf(screens) + 2;
        const near = clearOf(
          at,
          half,
          tail.y,
          carrier.x0 + half,
          tail.x1 - half,
        );
        if (Number.isNaN(near)) {
          let longest = carrier;
          for (const m of members)
            if (m.x1 - m.x0 > longest.x1 - longest.x0) longest = m;
          at = (longest.x0 + longest.x1) / 2;
        } else at = near;
      }
    }
    counted.push([carrier, at, screens, cards]);
  }
  const groupRuns = groups.map((group) => group.map((k) => runs[k]));
  runs.sort((a, b) => a.start - b.start);
  const runKey = new Map(runs.map((r, i) => [r, i]));
  for (const [carrier, at, screens, cards] of counted)
    carrier.count = {
      x: at,
      screens,
      bookmarks: cards,
      runs: groupRuns[carrier.group]
        .map((r) => runKey.get(r) ?? -1)
        .sort((a, b) => a - b),
    };

  // Each bare join line (Phase 63 item 12h) takes the look of the stretch
  // it runs straight on from (through a chain of them: nested joins with
  // no dot, one after another), else (a line from a dot before it) of the
  // stretch it runs straight into; with neither it stays a join line.
  const bare = raw.filter((l) => l.bare === true);
  if (bare.length > 0) {
    const at = (ln: number, x: number) => `${ln}|${Math.round(x * 1e6)}`;
    const endsAt = new Map<string, number>();
    const startsAt = new Map<string, number>();
    runs.forEach((r, k) => {
      endsAt.set(at(r.line, r.x1), k);
      startsAt.set(at(r.line, r.x0), k);
    });
    const looks = new Map<(typeof bare)[number], number>();
    for (const l of [...bare].sort((p, q) => p.ax - q.ax)) {
      const k = endsAt.get(at(l.lineA, l.ax));
      if (k === undefined) continue;
      looks.set(l, k);
      endsAt.set(at(l.lineB, l.bx), k);
    }
    for (const l of [...bare].sort((p, q) => q.ax - p.ax)) {
      if (looks.has(l)) continue;
      const k = startsAt.get(at(l.lineB, l.bx));
      if (k === undefined) continue;
      looks.set(l, k);
      startsAt.set(at(l.lineA, l.ax), k);
    }
    for (const l of bare) {
      delete l.bare;
      const k = looks.get(l);
      if (k !== undefined) (l as Mutable<StripLink>).run = k;
    }
  }

  mapDecisions.sort((a, b) => a.index - b.index);
  const stripRuns: readonly StripRun[] = runs;
  const nodes: readonly StripNode[] = mapDecisions;
  const stripRoutes: readonly StripRoute[] = routes;
  const stripSpans: readonly StripSpan[] = spans;
  const links: readonly StripLink[] = raw;
  const stripJoins: readonly StripPoint[] = joins;
  const stripEnds: readonly StripPoint[] = ends;
  const stripChapters: readonly StripChapter[] = chapters;

  // What a band holds (x extent, lowest line's height), and where a cut
  // may not fall: open x ranges, so two touching ones (two cards' halves
  // of the gap between them) leave the point they share. Flat lists, as
  // long as they can get.
  let cardCount = 0;
  for (const r of stripRuns) cardCount += r.bookmarks.length;
  const elements =
    nodes.length +
    stripSpans.length +
    stripJoins.length +
    stripEnds.length +
    stripChapters.length;
  const held = new Float64Array(
    5 *
      (1 +
        stripRuns.length +
        2 * links.length +
        2 * stripReturns.length +
        elements),
  );
  const blocked = new Float64Array(
    2 *
      (1 +
        2 * stripRuns.length +
        cardCount +
        2 * links.length +
        3 * stripReturns.length +
        elements),
  );
  const cards = new Float64Array(3 * cardCount);
  let nHeld = 0;
  let nBlocked = 0;
  let nCards = 0;
  // Each with how far it is drawn above and below its line, and where a
  // cut crosses it (its ticks drawn, `cut`).
  const hold = (
    x0: number,
    x1: number,
    y: number,
    reach: number,
    cut = reach,
  ) => {
    const at = 5 * nHeld;
    held[at] = x0;
    held[at + 1] = x1;
    held[at + 2] = y;
    held[at + 3] = reach;
    held[at + 4] = cut;
    nHeld += 1;
  };
  const block = (x0: number, x1: number) => {
    blocked[2 * nBlocked] = x0;
    blocked[2 * nBlocked + 1] = x1;
    nBlocked += 1;
  };
  const reach = DRAWN_REACH;
  hold(-6, 6, 0, reach.here);
  block(-6 - CUT_CLEAR, 6 + CUT_CLEAR);
  // A stretch's ends need no range of their own: it starts after a pill,
  // a join or the start dot, and ends at a node, an end mark (where no line
  // goes on) or a connector's start, which has one.
  for (const r of stripRuns) {
    // Its count above it (12 px type) lies inside the ring's reach; over
    // routes' lines it lies above them.
    const half = halfOf(r.bundle);
    hold(
      r.x0,
      r.x1,
      r.y,
      half > 0 ? Math.max(reach.here, half + COUNT_REACH) : reach.here,
    );
    const n = r.bookmarks.length;
    const c = r.count;
    for (let j = 0; j < n; j += 1) {
      const left = r.x0 + cardLeft(r, j);
      cards[3 * nCards] = left;
      cards[3 * nCards + 1] = r.y;
      // The first card of the stretch carrying a count has it under it.
      cards[3 * nCards + 2] =
        (j === 0 && c !== null ? reach.cardCount : reach.card) +
        Math.max(0, half - CARD.h / 2);
      nCards += 1;
      block(left - CARD.gap / 2, left + CARD.w + CARD.gap / 2);
    }
    if (c === null) continue;
    if (c.bookmarks === 0) {
      // A count line over several stretches may lie over the join between.
      const wide = (countText(c.screens, 0).length * COUNT_EM * 12) / 2;
      if (c.runs.length > 1) hold(c.x - wide, c.x + wide, r.y, reach.here);
      block(c.x - wide - CUT_CLEAR, c.x + wide + CUT_CLEAR);
      continue;
    }
    const text = countText(c.screens, c.bookmarks).length * COUNT_EM * 11;
    block(c.x - CUT_CLEAR, c.x + text + CUT_CLEAR);
  }
  // A decision's box, its branch curves and its pills (all at one x) as
  // one range.
  for (const d of nodes) {
    const { w, h } = nodeBox(d);
    hold(d.x, d.x + w, d.y, h / 2 + 1.5);
    const pill = d.routes.length > 0 ? stripRoutes[d.routes[0]] : null;
    const pillsEnd =
      pill === null
        ? d.x + g.decW + g.gap + g.routeW
        : pill.x + pillBox(pill).w;
    block(d.x - CUT_CLEAR, pillsEnd + CUT_CLEAR);
  }
  // A span's box as a node's (its stretch starts at the box).
  for (const sp of stripSpans) {
    hold(
      sp.x,
      sp.x + g.routeW,
      sp.y,
      Math.max(reach.decision, pillBox(sp).h / 2 + 1.5),
    );
    block(sp.x - CUT_CLEAR, sp.x + g.routeW + CUT_CLEAR);
  }
  // A chapter's heading, its leads and box as one: a cut never splits it.
  for (const c of stripChapters) {
    hold(c.x, c.x + CHAPTER.w, c.y, (c.h ?? CHAPTER.h) / 2 + 1.25);
    block(c.x - CUT_CLEAR, c.x + CHAPTER.w + CUT_CLEAR);
  }
  // A pill and its branch curve need no record: its route's first stretch
  // starts at the pill, on its line, in the same band. A join, return or
  // feed line may be cut only along its straight run, not its turns.
  for (const l of links) {
    if (l.kind === "branch") continue;
    // A feed line runs along its route's row, then down to its span's
    // (below it): each where it lies. A join line's turn up
    // ends at its decision's join dot, which is held.
    const from = reach.tick + halfOf(l.fan?.from);
    const to = reach.tick + halfOf(l.fan?.to);
    const turn = FEED_R + halfOf(l.fan?.cols);
    if (l.kind === "feed") {
      hold(l.ax, l.mx, l.ay, from);
      if (l.ay !== l.by) hold(l.mx - turn, l.bx, l.by, to);
    } else hold(l.ax, l.bx, Math.max(l.ay, l.by), from);
    block(l.ax - CUT_JOINT, l.ax + CUT_JOINT);
    // Along one row routes' lines may still move over to their places in
    // the next bundle, at its end.
    const moves = l.fan !== undefined && l.fan.from !== l.fan.to;
    if (l.ay === l.by && !moves) continue;
    if (l.kind === "feed") block(l.mx - turn - CUT_CLEAR, l.bx + CUT_CLEAR);
    else {
      const zone = moves ? fanRoom(l.fan?.cols ?? null) : TURN_R;
      block(l.bx - (l.zone ?? zone) - CUT_CLEAR, l.bx + CUT_CLEAR);
    }
  }
  // A way back may be cut along its run on its row and along its lane,
  // not through its climb or its drop onto the node (each with its turns).
  const R = RETURN.r;
  // A way back's stroke, round caps and all (as `bounds` holds it).
  const lineReach = RETURN.stroke;
  for (const r of stripReturns) {
    if (!r.box) {
      hold(r.sx, r.cx, r.sy, lineReach, reach.tick);
      block(r.cx - turnOf(r) - CUT_CLEAR, r.cx + CUT_CLEAR);
      if (!r.fork && r.cx - R > r.sx) block(r.sx - CUT_JOINT, r.sx + CUT_JOINT);
    }
    hold(
      r.lx - RETURN_HEAD.half,
      r.box ? r.sx : r.cx,
      r.ly,
      lineReach,
      reach.tick,
    );
    if (r.head)
      block(r.lx - RETURN_HEAD.half - CUT_CLEAR, r.lx + R + CUT_CLEAR);
    else block(r.lx - CUT_JOINT, r.lx + CUT_JOINT);
  }
  for (const p of stripJoins) {
    if (p.dot === false) continue;
    hold(p.x - 5, p.x + 5, p.y, reach.join + (p.half ?? 0));
    block(p.x - 5 - CUT_CLEAR, p.x + 5 + CUT_CLEAR);
  }
  for (const p of stripEnds) {
    hold(p.x - 7, p.x + 7, p.y, Math.max(reach.here, (p.half ?? 0) + 2));
    block(p.x - 7 - CUT_CLEAR, p.x + 7 + CUT_CLEAR);
  }
  let length = 6;
  for (let i = 0; i < nHeld; i += 1)
    if (held[5 * i + 1] > length) length = held[5 * i + 1];
  // The windows: the free points between blocked ranges, from their
  // starts and their ends each in order (an end first at a tie: a point two
  // ranges only touch is free).
  const starts = new Float64Array(nBlocked);
  const stops = new Float64Array(nBlocked);
  for (let i = 0; i < nBlocked; i += 1) {
    starts[i] = blocked[2 * i];
    stops[i] = blocked[2 * i + 1];
  }
  starts.sort();
  stops.sort();
  const windows: number[] = [];
  let open = 0;
  let free = Number.NEGATIVE_INFINITY;
  for (let i = 0, j = 0; i < nBlocked; )
    if (j < nBlocked && stops[j] <= starts[i]) {
      open -= 1;
      if (open === 0) free = stops[j];
      j += 1;
    } else {
      if (open === 0 && free > 0) windows.push(free, starts[i]);
      open += 1;
      i += 1;
    }
  // Every element's ends, and every card's left edge, lie in blocked
  // ranges, so how many windows come before one says which band holds it
  // once the cuts are known (`planBands`).
  const nWindows = windows.length / 2;
  const slot = (x: number) => {
    let lo = 0;
    let hi = nWindows;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (windows[2 * mid] < x) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };
  const heldColumns = {
    w0: new Int32Array(nHeld),
    w1: new Int32Array(nHeld),
    y: new Float64Array(nHeld),
    up: new Float64Array(nHeld),
    down: new Float64Array(nHeld),
    cut: new Float64Array(nHeld),
  };
  for (let i = 0; i < nHeld; i += 1) {
    heldColumns.w0[i] = slot(held[5 * i]);
    heldColumns.w1[i] = slot(held[5 * i + 1]);
    heldColumns.y[i] = held[5 * i + 2];
    heldColumns.up[i] = held[5 * i + 3];
    heldColumns.down[i] = held[5 * i + 3];
    heldColumns.cut[i] = held[5 * i + 4];
  }
  const cardColumns = {
    w: new Int32Array(nCards),
    y: new Float64Array(nCards),
    down: new Float64Array(nCards),
  };
  for (let i = 0; i < nCards; i += 1) {
    cardColumns.w[i] = slot(cards[3 * i]);
    cardColumns.y[i] = cards[3 * i + 1];
    cardColumns.down[i] = cards[3 * i + 2];
  }

  const decisionById = new Map<string, number>();
  for (const decision of decisions)
    decisionById.set(decision.id, decision.index);
  return {
    itemCount: items.length,
    decisionCount: decisions.length,
    decisionById,
    length,
    runs: stripRuns,
    nodes,
    routes: stripRoutes,
    spans: stripSpans,
    chapters: stripChapters,
    links,
    returns: stripReturns,
    joins: stripJoins,
    ends: stripEnds,
    storyEnd,
    windows: Float64Array.from(windows),
    held: heldColumns,
    cards: cardColumns,
    ...(lines === null ? {} : { lines }),
    ...(gated.length === 0 ? {} : { gates: gated.length }),
  };
}

/** How far a bar across routes' lines reaches past the outermost. */
const BAR_OVER = 5;

/** An end mark's reach where it ends several routes' lines. */
function endHalf(bundle: Bundle | null | undefined): { half?: number } {
  const half = halfOf(bundle);
  return half > 0 ? { half: half + BAR_OVER } : {};
}

/** A line's room above and below it where it holds no card. */
const LINE_ROOM = MAP_GEOMETRY.rowH / 2;

/**
 * Each line's height below the main line (docs/plan.md Phase 42), from
 * `rows` (the row each line was laid out on: line 0, the main line, on row
 * 0), the x each spans (`from`..`to`) and the rooms some of its pieces
 * need (`ranges`: line, x0, x1, up, down in fives: a card's, `CARD_ABOVE`
 * and `CARD_BELOW` more than `LINE_ROOM`; a lane's above its choice's line,
 * Phase 63 item 12e). A line takes `LINE_ROOM` above and below it, or the
 * most any range over that x asks; it sits just low enough that its room
 * clears, at every x it spans, the room of the lines above it there. So
 * two lines overlapping in x are `rowH` apart unless a card on one of them
 * lies over the other or a lane runs between them. A skyline, row by row:
 * the lowest room so far at each x (a max tree over the spans' ends), read
 * over a line's span and raised to its own room. Lines on one row never
 * overlap in x (the layout keeps them apart), and those on lower rows lie
 * under them, so the rows' order is the lines' order down. Linear in lines
 * and ranges, times a sort and a logarithm.
 */
function lineOffsets(
  rows: Int32Array,
  from: Float64Array,
  to: Float64Array,
  ranges: readonly number[],
): Float64Array {
  const n = rows.length;
  const offset = new Float64Array(n);
  // Each line's ranges, by x: a linked list through `nextRange`.
  const nRanges = ranges.length / 5;
  const firstRange = new Int32Array(n).fill(-1);
  const nextRange = new Int32Array(nRanges).fill(-1);
  const byX = Array.from({ length: nRanges }, (_, i) => i).sort(
    (a, b) => ranges[5 * b + 1] - ranges[5 * a + 1],
  );
  for (const c of byX) {
    const ln = ranges[5 * c];
    nextRange[c] = firstRange[ln];
    firstRange[ln] = c;
  }
  // The x every span and range starts and ends at, in order: the tree's
  // leaves are the gaps between them.
  const xs: number[] = [];
  for (let ln = 0; ln < n; ln += 1)
    if (from[ln] < to[ln]) xs.push(from[ln], to[ln]);
  for (let c = 0; c < nRanges; c += 1)
    xs.push(ranges[5 * c + 1], ranges[5 * c + 2]);
  const sorted = Float64Array.from(xs).sort();
  let m = 0;
  for (let i = 0; i < sorted.length; i += 1)
    if (m === 0 || sorted[i] !== sorted[m - 1]) sorted[m++] = sorted[i];
  const at = (x: number) => {
    let lo = 0;
    let hi = m - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (sorted[mid] < x) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };
  let size = 1;
  while (size < m) size *= 2;
  // `low[k]`: the lowest room raised anywhere under node k; `all[k]`: the
  // room raised over all of it. Raising only ever lowers a room (a line
  // sits below the rooms it reads), so a raise is a max.
  const low = new Float64Array(2 * size).fill(Number.NEGATIVE_INFINITY);
  const all = new Float64Array(2 * size).fill(Number.NEGATIVE_INFINITY);
  const read = (
    k: number,
    k0: number,
    k1: number,
    a: number,
    b: number,
  ): number => {
    if (b <= k0 || k1 <= a) return Number.NEGATIVE_INFINITY;
    if (a <= k0 && k1 <= b) return low[k];
    const mid = (k0 + k1) >> 1;
    return Math.max(
      all[k],
      read(2 * k, k0, mid, a, b),
      read(2 * k + 1, mid, k1, a, b),
    );
  };
  const raise = (
    k: number,
    k0: number,
    k1: number,
    a: number,
    b: number,
    v: number,
  ) => {
    if (b <= k0 || k1 <= a) return;
    if (v > low[k]) low[k] = v;
    if (a <= k0 && k1 <= b) {
      if (v > all[k]) all[k] = v;
      return;
    }
    const mid = (k0 + k1) >> 1;
    raise(2 * k, k0, mid, a, b, v);
    raise(2 * k + 1, mid, k1, a, b, v);
  };
  // A line's pieces, left to right, each with the room it needs above and
  // below: between its ranges' ends, the most of the ranges over it (they
  // may overlap: a card under a lane), else `LINE_ROOM`; `visit` gets each
  // piece's leaves and rooms.
  const cuts: number[] = [];
  const pieces = (
    ln: number,
    visit: (a: number, b: number, up: number, down: number) => void,
  ) => {
    if (firstRange[ln] < 0) {
      visit(at(from[ln]), at(to[ln]), LINE_ROOM, LINE_ROOM);
      return;
    }
    cuts.length = 0;
    cuts.push(from[ln], to[ln]);
    for (let c = firstRange[ln]; c >= 0; c = nextRange[c]) {
      const x0 = ranges[5 * c + 1];
      const x1 = ranges[5 * c + 2];
      if (x0 > from[ln] && x0 < to[ln]) cuts.push(x0);
      if (x1 > from[ln] && x1 < to[ln]) cuts.push(x1);
    }
    cuts.sort((p, q) => p - q);
    // The first range not over yet: they are in order of where they start.
    let first = firstRange[ln];
    for (let i = 0; i + 1 < cuts.length; i += 1) {
      const a = cuts[i];
      const b = cuts[i + 1];
      if (!(b > a)) continue;
      let up = LINE_ROOM;
      let down = LINE_ROOM;
      while (first >= 0 && ranges[5 * first + 2] <= a) first = nextRange[first];
      for (let c = first; c >= 0; c = nextRange[c]) {
        if (ranges[5 * c + 1] >= b) break;
        if (ranges[5 * c + 2] <= a) continue;
        up = Math.max(up, ranges[5 * c + 3]);
        down = Math.max(down, ranges[5 * c + 4]);
      }
      visit(at(a), at(b), up, down);
    }
  };
  const order = Array.from({ length: n }, (_, i) => i).sort(
    (a, b) => rows[a] - rows[b] || from[a] - from[b],
  );
  for (const ln of order) {
    if (!(from[ln] < to[ln])) {
      offset[ln] = rows[ln] * MAP_GEOMETRY.rowH;
      continue;
    }
    let y = Number.NEGATIVE_INFINITY;
    if (ln !== 0)
      pieces(ln, (a, b, up) => {
        const above = read(1, 0, size, a, b);
        if (above + up > y) y = above + up;
      });
    if (ln === 0 || y === Number.NEGATIVE_INFINITY)
      y = rows[ln] * MAP_GEOMETRY.rowH;
    offset[ln] = y;
    pieces(ln, (a, b, _up, down) => raise(1, 0, size, a, b, y + down));
  }
  return offset;
}

/**
 * Where the bands start along the strip for bands `room` wide: band 0 at
 * the story's start (0), each next one at the furthest window point within
 * `room` of the last; where none lies within it, at the first one past it
 * (that band is wider than asked). A window the last cut lies in is used
 * again only for a full band, so no band holds nothing but lines. Linear
 * in windows (and bands); always ends, every cut being past the last.
 */
function cutPoints(
  windows: Float64Array,
  length: number,
  room: number,
): { cuts: number[]; at: number[] } {
  const cuts = [0];
  // The window each cut lies in (-1 for band 0's start).
  const where = [-1];
  const n = windows.length / 2;
  let c = 0;
  let at = -1;
  let next = 0;
  while (length > c + room) {
    const limit = c + room;
    while (next < n && windows[2 * next] <= limit) next += 1;
    const last = next - 1;
    let x: number;
    if (last > at) {
      x = Math.min(windows[2 * last + 1], limit);
      at = last;
    } else if (at >= 0 && windows[2 * at + 1] >= limit) x = limit;
    else if (at + 1 < n) {
      at += 1;
      x = windows[2 * at];
    } else break;
    cuts.push(x);
    where.push(at);
    c = x;
  }
  return { cuts, at: where };
}

/** The band of strip x: the last one starting before it. */
function bandAt(from: readonly number[], x: number): number {
  let lo = 0;
  let hi = from.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (from[mid] < x) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/** How a strip is cut into bands at one width (`planBands`). */
interface BandPlan {
  /** Where each band starts and ends along the strip. */
  readonly from: readonly number[];
  readonly to: readonly number[];
  /** Each band's main line, and the top and bottom of what it draws. */
  readonly mainY: readonly number[];
  readonly top: readonly number[];
  readonly bottom: readonly number[];
  readonly width: number;
  readonly height: number;
}

/**
 * The bands a strip is cut into for a layout `width` wide, padding
 * included: where each starts and ends, and where its main line sits. A
 * band's top and bottom are the extent of what it draws (`DRAWN_REACH`),
 * every line at its strip height below the band's main line, and each band
 * sits `wrapGap` under the one before, between those. Linear in what the
 * strip holds.
 */
function planBands(strip: MapStrip, width: number): BandPlan {
  const g = MAP_GEOMETRY;
  const room = Math.max(MIN_BAND_ROOM, width - 2 * g.pad);
  const cut = cutPoints(strip.windows, strip.length, room);
  const from = cut.cuts;
  const bands = from.length;
  const to = from.map((_, b) => (b + 1 < bands ? from[b + 1] : strip.length));
  // The band past the first w windows: the cuts in them, counted.
  const bandPast = new Int32Array(strip.windows.length / 2 + 1);
  for (let b = 1; b < bands; b += 1) bandPast[cut.at[b] + 1] += 1;
  for (let w = 1; w < bandPast.length; w += 1) bandPast[w] += bandPast[w - 1];
  // Each band's drawn top and bottom, from its main line: what it holds
  // (only a straight line crosses a cut: it is in every band it crosses).
  const above = new Float64Array(bands).fill(Number.POSITIVE_INFINITY);
  const below = new Float64Array(bands).fill(Number.NEGATIVE_INFINITY);
  const { w0, w1, up, down, cut: cutReach } = strip.held;
  const lineY = strip.held.y;
  for (let i = 0; i < w0.length; i += 1) {
    const first = bandPast[w0[i]];
    const last = bandPast[w1[i]];
    const top = lineY[i] - (first < last ? cutReach[i] : up[i]);
    const bottom = lineY[i] + (first < last ? cutReach[i] : down[i]);
    for (let b = first; b <= last; b += 1) {
      if (top < above[b]) above[b] = top;
      if (bottom > below[b]) below[b] = bottom;
    }
  }
  const cardsIn = strip.cards;
  for (let i = 0; i < cardsIn.w.length; i += 1) {
    const b = bandPast[cardsIn.w[i]];
    const cy = cardsIn.y[i];
    if (cy - DRAWN_REACH.card < above[b]) above[b] = cy - DRAWN_REACH.card;
    if (cy + cardsIn.down[i] > below[b]) below[b] = cy + cardsIn.down[i];
  }
  // Each band under the one before, wrapGap between what they draw.
  const mainY: number[] = [];
  const top: number[] = [];
  const bottom: number[] = [];
  let y = g.pad;
  let widest = 0;
  for (let b = 0; b < bands; b += 1) {
    if (above[b] > below[b]) {
      above[b] = -g.rowH / 2;
      below[b] = g.rowH / 2;
    }
    top.push(y);
    mainY.push(y - above[b]);
    bottom.push(y - above[b] + below[b]);
    y = bottom[b] + g.wrapGap;
    widest = Math.max(widest, to[b] - from[b]);
  }
  return {
    from,
    to,
    mainY,
    top,
    bottom,
    width: widest + 2 * g.pad,
    height: bottom[bands - 1] + g.pad,
  };
}

/**
 * The size of the layout `cutBands` makes of `strip` at `width`, its
 * padding included, without making it: what a chooser of widths compares.
 */
export function bandsShape(
  strip: MapStrip,
  width: number,
): { width: number; height: number; bands: number } {
  const plan = planBands(strip, width);
  return { width: plan.width, height: plan.height, bands: plan.from.length };
}

/**
 * The band width (the layout's, its padding included) at which the whole
 * of `strip` shows largest in a vw x vh view: Fit's (docs/plan.md Phase
 * 41, "Two views"), the width and the scale chosen together. A width is
 * scored by the scale at which its layout's size, less its padding (plus
 * the ticks' reach past the bands' edges where it is cut), fits the view
 * less `FIT_MARGIN_PX` a side, up to `MAX_SCALE`; a tie goes to
 * the wider width (fewer bands, so a small map stays on one line once it
 * reaches 3x). First, for one band, two, three and so on, the narrowest
 * width that still takes that many (the bands come out even, the layout
 * as narrow as that count allows); each band more makes the layout
 * narrower and deeper, so once the scale its depth allows has fallen short
 * of the best twice, no later count can win. Then, as where a cut falls
 * moves cards and deep segments between bands (and so their heights), a
 * few widths inside the best count's range and its neighbours' are tried
 * too. Each count is a binary search over cut counts (linear in windows);
 * each width tried one `bandsShape`. Pure.
 */
export function fitWidth(strip: MapStrip, vw: number, vh: number): number {
  const pad2 = 2 * MAP_GEOMETRY.pad;
  const m2 = 2 * FIT_MARGIN_PX;
  const length = strip.length;
  const across = Math.max(1, vw - m2);
  const down = Math.max(1, vh - m2);
  const count = (room: number) =>
    cutPoints(strip.windows, length, room).cuts.length;
  let best = length + pad2;
  let bestScale = 0;
  // The scale bands `room` wide show the map at, and that its depth allows.
  // Cut, the ticks reach past the bands' edges on both sides (`tickBox`).
  const ticks = 2 * (TICK.reach + TICK.lean);
  const score = (room: number) => {
    const shape = bandsShape(strip, room + pad2);
    const deep = down / Math.max(1, shape.height - pad2);
    const wide = shape.width - pad2 + (shape.bands > 1 ? ticks : 0);
    const scale = Math.min(MAX_SCALE, across / Math.max(1, wide), deep);
    if (scale > bestScale * (1 + 1e-9)) {
      best = room + pad2;
      bestScale = scale;
    }
    return { scale, deep };
  };
  // Each count's narrowest room, widest (one band) first.
  const rooms: number[] = [];
  const most = count(MIN_BAND_ROOM);
  let short = 0;
  let at = -1;
  for (let k = 1; k <= most && short < 2; k += 1) {
    let lo = Math.max(MIN_BAND_ROOM, length / k);
    let hi = Math.max(lo, length);
    if (count(lo) <= k) hi = lo;
    while (hi - lo > 0.5) {
      const mid = (lo + hi) / 2;
      if (count(mid) <= k) hi = mid;
      else lo = mid;
    }
    // No width takes exactly k bands: the same layout as a count before.
    if (hi === rooms[rooms.length - 1]) continue;
    rooms.push(hi);
    const was = bestScale;
    const { deep } = score(hi);
    if (bestScale > was) {
      at = rooms.length - 1;
      short = 0;
    } else if (deep < bestScale) short += 1;
  }
  // Inside the best count's range of widths, and its neighbours': from
  // its narrowest up to the next fewer bands' narrowest (one band's is
  // the whole strip: wider is the same layout).
  const tries = 6;
  for (let i = Math.max(1, at - 1); i <= at + 1 && i < rooms.length; i += 1)
    for (let j = 1; j <= tries; j += 1)
      score(rooms[i] * (rooms[i - 1] / rooms[i]) ** (j / (tries + 1)));
  return best;
}

/**
 * The strip cut into bands for a layout `width` wide, its padding included
 * (at scale 1 that many CSS pixels; a band wider than asked only where no cut
 * lies within it): each band starts at the left padding, under the one
 * before, and everything is placed in the band that holds it, a line a cut
 * crosses as a piece per band with a "continues" tick pair at each cut.
 * Pure; linear in what the strip holds.
 */
export function cutBands(strip: MapStrip, width: number): MapModel {
  const g = MAP_GEOMETRY;
  const plan = planBands(strip, width);
  const { from, to } = plan;
  const wx = (b: number, x: number) => x - from[b] + g.pad;
  const wy = (b: number, y: number) => plan.mainY[b] + y;
  const bandOf = (x: number) => bandAt(from, x);
  const ticks: MapTick[] = [];

  const runs: MapRun[] = strip.runs.map((r, i) => {
    const first = bandOf(r.x0);
    const last = bandOf(r.x1);
    const pieces: MapPiece[] = [];
    for (let b = first; b <= last; b += 1) {
      const a = b === first ? r.x0 : from[b];
      const z = b === last ? r.x1 : to[b];
      const y = wy(b, r.y);
      pieces.push({ x0: wx(b, a), x1: wx(b, z), y, at: a - r.x0 });
      if (b > first)
        ticks.push({
          x: g.pad,
          y,
          side: "in",
          line: "run",
          run: i,
          band: b,
          ...lined(r.bundle),
        });
      if (b < last)
        ticks.push({
          x: wx(b, z),
          y,
          side: "out",
          line: "run",
          run: i,
          band: b,
          ...lined(r.bundle),
        });
    }
    const c = r.count;
    const at = c === null ? -1 : bandOf(c.x);
    return {
      start: r.start,
      end: r.end,
      x0: pieces[0].x0,
      x1: pieces[0].x1,
      y: pieces[0].y,
      bookmarks: r.bookmarks,
      length: r.x1 - r.x0,
      pieces,
      count:
        c === null
          ? null
          : {
              x: wx(at, c.x),
              // Over the topmost of routes' lines, or under the lowest
              // where they reach past the cards.
              y:
                wy(at, r.y) +
                (c.bookmarks === 0
                  ? -halfOf(r.bundle)
                  : Math.max(0, halfOf(r.bundle) - CARD.h / 2)),
              screens: c.screens,
              bookmarks: c.bookmarks,
              runs: c.runs,
            },
      ...lined(r.bundle),
      ...(r.lead === undefined ? {} : { lead: r.lead }),
    };
  });
  const decisions: MapDecision[] = strip.nodes.map((d) => {
    const b = bandOf(d.x);
    return {
      index: d.index,
      prompt: d.prompt,
      afterIndex: d.afterIndex,
      parent: d.parent,
      x: wx(b, d.x),
      y: wy(b, d.y),
      routes: d.routes,
      spans: d.spans,
      next: d.next,
      ...(d.test ? { test: d.test } : {}),
      ...(d.h === undefined ? {} : { h: d.h }),
      ...lined(d.bundle),
    };
  });
  const routes: MapRoute[] = strip.routes.map((r) => {
    const b = bandOf(r.x);
    const e = bandOf(r.endX);
    return {
      decision: r.decision,
      route: r.route,
      label: r.label,
      startIndex: r.startIndex,
      endIndex: r.endIndex,
      outcome: r.outcome,
      x: wx(b, r.x),
      y: wy(b, r.y),
      endX: wx(e, r.endX),
      endY: wy(e, r.y),
      span: r.span,
      ...(r.filler === true ? { filler: true as const } : {}),
      ...(r.part ? { part: r.part } : {}),
      ...(r.h === undefined ? {} : { h: r.h }),
      ...lined(r.bundle),
      ...(r.out ? { out: r.out } : {}),
    };
  });
  const spans: MapSpan[] = strip.spans.map((sp) => {
    const b = bandOf(sp.x);
    const e = bandOf(sp.endX);
    return {
      decision: sp.decision,
      span: sp.span,
      id: sp.id,
      startIndex: sp.startIndex,
      endIndex: sp.endIndex,
      outcome: sp.outcome,
      x: wx(b, sp.x),
      y: wy(b, sp.y),
      endX: wx(e, sp.endX),
      endY: wy(e, sp.y),
      leads: sp.leads,
      feeds: sp.feeds,
      ...(sp.h === undefined ? {} : { h: sp.h }),
      ...lined(sp.bundle),
      ...(sp.out ? { out: sp.out } : {}),
    };
  });
  // A branch curve is never cut. A join or feed line is cut only along its
  // straight run: a straight piece per band it crosses, its
  // turns (up to the decision's row, down to the span's) in the last.
  // A bare join line (`MapLink.run`) is cut as its stretch is: its ticks
  // in that stretch's look.
  const links: MapLink[] = [];
  const owned = (link: MapLink, l: StripLink): MapLink =>
    l.of === undefined && l.run === undefined
      ? link
      : {
          ...link,
          ...(l.of === undefined ? {} : { of: l.of }),
          ...(l.run === undefined ? {} : { run: l.run }),
        };
  for (const l of strip.links) {
    const first = bandOf(l.ax);
    const last = l.kind === "branch" ? first : bandOf(l.bx);
    const line = l.kind === "feed" ? "feed" : "join";
    const tick: Pick<MapTick, "line" | "run" | "of" | "bundle"> = {
      ...(l.run === undefined
        ? {
            line,
            run: -1,
            ...(l.of === undefined ? {} : { of: l.of }),
          }
        : { line: "run" as const, run: l.run }),
      ...lined(l.fan?.from),
    };
    for (let b = first; b <= last; b += 1) {
      const a = b === first ? l.ax : from[b];
      const ay = wy(b, l.ay);
      if (l.kind !== "branch" && b > first)
        ticks.push({ x: g.pad, y: ay, side: "in", band: b, ...tick });
      if (l.kind !== "branch" && b < last) {
        links.push(
          owned(straightLink(line, wx(b, a), wx(b, to[b]), ay, l.fan), l),
        );
        ticks.push({ x: wx(b, to[b]), y: ay, side: "out", band: b, ...tick });
        continue;
      }
      links.push(
        owned(
          linkOf({
            kind: l.kind,
            ax: wx(b, a),
            ay,
            bx: wx(b, l.bx),
            by: wy(b, l.by),
            mx: wx(b, l.mx),
            ...(l.fan === undefined ? {} : { fan: l.fan }),
          }),
          l,
        ),
      );
    }
  }
  // The ways back (`StripReturn`): a straight piece per band their run
  // along their row and their lane cross, with ticks at each cut; the
  // climb, with its gaps, and the drop, with the arrowhead, whole.
  const R = RETURN.r;
  const returns: MapReturn[] = [];
  strip.returns.forEach((r, i) => {
    returns.push({
      target: r.target,
      of: r.of,
      fork: r.fork,
      box: r.box,
      head: r.head,
    });
    const of: LinkOwner = { kind: "return", key: i };
    // A straight run from strip x `a` to `z` (a < z) at strip height y:
    // its pieces in the bands it crosses but the last (or, `back`, the
    // first), each with its ticks; returns that band and where in it the
    // run starts (or ends).
    const straight = (
      a: number,
      z: number,
      y: number,
      back: boolean,
    ): { band: number; x: number } => {
      const first = bandOf(a);
      const last = bandOf(z);
      const keep = back ? first : last;
      for (let b = first; b <= last; b += 1) {
        const p0 = b === first ? a : from[b];
        const p1 = b === last ? z : to[b];
        const by = wy(b, y);
        if (b > first)
          ticks.push({
            x: g.pad,
            y: by,
            side: "in",
            line: "return",
            run: -1,
            band: b,
            of,
          });
        if (b < last)
          ticks.push({
            x: wx(b, to[b]),
            y: by,
            side: "out",
            line: "return",
            run: -1,
            band: b,
            of,
          });
        if (b === keep) continue;
        links.push({
          kind: "return",
          d: `M${wx(b, p0)} ${by}H${wx(b, p1)}`,
          x0: wx(b, p0),
          y0: by,
          x1: wx(b, p1),
          y1: by,
          of,
        });
      }
      return back
        ? { band: first, x: wx(first, Math.min(z, to[first])) }
        : { band: last, x: wx(last, Math.max(a, from[last])) };
    };
    if (!r.box) {
      // Along its row, then the climb, whole, from its turn up off the row
      // (a fork's peel off its line: `FORK_PEEL`).
      const turn = turnOf(r);
      const rise = riseOf(r);
      const run = straight(
        Math.min(r.sx, r.cx - turn),
        r.cx - turn,
        r.sy,
        false,
      );
      const b = run.band;
      const cx = wx(b, r.cx);
      const sy = wy(b, r.sy);
      const ly = wy(b, r.ly);
      // Where it ends routes' lines, a bar across them.
      if (r.cap !== undefined) {
        const at = bandOf(r.sx);
        const x = wx(at, r.sx);
        const y = wy(at, r.sy);
        links.push({
          kind: "return",
          d: `M${x} ${y - r.cap}V${y + r.cap}`,
          x0: x,
          y0: y - r.cap,
          x1: x,
          y1: y + r.cap,
          of,
        });
      }
      if (run.x < cx - turn)
        links.push({
          kind: "return",
          d: `M${run.x} ${sy}H${cx - turn}`,
          x0: run.x,
          y0: sy,
          x1: cx - turn,
          y1: sy,
          of,
        });
      let d = `M${cx - turn} ${sy}Q${cx} ${sy} ${cx} ${sy - rise}`;
      r.hops.forEach((hop, k) => {
        const hy = wy(b, hop);
        const gap = RETURN.hop + (r.hopHalves?.[k] ?? 0);
        if (hy + gap >= sy - rise || hy - gap <= ly + R) return;
        d += `V${hy + gap}M${cx} ${hy - gap}`;
      });
      d += `V${ly + R}Q${cx} ${ly} ${cx - R} ${ly}`;
      links.push({
        kind: "return",
        d,
        x0: cx - turn,
        y0: ly,
        x1: cx,
        y1: sy,
        of,
      });
    }
    // The lane, right to left, then the drop onto the node with its head.
    const right = r.box ? r.sx : r.cx - R;
    const left = r.head ? r.lx + R : r.lx;
    if (right > left) {
      const lane = straight(left, right, r.ly, true);
      const b = lane.band;
      const ly = wy(b, r.ly);
      if (lane.x > wx(b, left))
        links.push({
          kind: "return",
          d: `M${wx(b, left)} ${ly}H${lane.x}`,
          x0: wx(b, left),
          y0: ly,
          x1: lane.x,
          y1: ly,
          of,
        });
      if (r.head) {
        const lx = wx(b, r.lx);
        const top = wy(b, r.top);
        const tip = top - RETURN_HEAD.len + 1;
        links.push({
          kind: "return",
          d: `M${lx + R} ${ly}Q${lx} ${ly} ${lx} ${ly + R}V${tip}`,
          x0: lx,
          y0: ly,
          x1: lx + R,
          y1: tip,
          of,
        });
        const half = RETURN_HEAD.half;
        links.push({
          kind: "head",
          d: `M${lx - half} ${top - RETURN_HEAD.len}L${lx} ${top}L${lx + half} ${top - RETURN_HEAD.len}Z`,
          x0: lx - half,
          y0: top - RETURN_HEAD.len,
          x1: lx + half,
          y1: top,
          of,
        });
      }
    }
  });
  const pointOf = (p: StripPoint): MapMark => {
    const b = bandOf(p.x);
    return {
      x: wx(b, p.x),
      y: wy(b, p.y),
      ...(p.half === undefined ? {} : { half: p.half }),
    };
  };
  // A join is drawn only where lines meet (`StripPoint.dot`).
  const dots = strip.joins.filter((p) => p.dot !== false);
  const joins = dots.map(pointOf);
  const ends = strip.ends.map(pointOf);
  const joinOwners = dots.map((p) => (typeof p.of === "number" ? p.of : -1));
  const endOwners = strip.ends.map((p) =>
    p.of === undefined || typeof p.of === "number" ? null : p.of,
  );
  const chapters: MapChapter[] = strip.chapters.map((c) => {
    const b = bandOf(c.x);
    return {
      index: c.index,
      id: c.id,
      label: c.label,
      start: c.start,
      leads: c.leads,
      x: wx(b, c.x),
      y: wy(b, c.y),
      ...(c.h === undefined ? {} : { h: c.h }),
      ...lined(c.bundle),
    };
  });
  const start = { x: g.pad, y: plan.mainY[0] };
  const bands: MapBand[] = from.map((_, b) => ({
    x0: g.pad,
    y0: plan.top[b],
    x1: wx(b, to[b]),
    y1: plan.bottom[b],
    start: from[b],
    end: to[b],
    line: plan.mainY[b],
  }));
  const decisionAt: (MapDecision | undefined)[] = Array.from(
    { length: strip.decisionCount },
    () => undefined,
  );
  for (const node of decisions) decisionAt[node.index] = node;
  return {
    runs,
    decisions,
    routes,
    spans,
    chapters,
    links,
    returns,
    ticks,
    joins,
    ends,
    joinOwners,
    endOwners,
    start,
    storyEnd: strip.storyEnd >= 0 ? ends[strip.storyEnd] : null,
    bounds: boundsOf(
      runs,
      decisions,
      [...routes, ...spans],
      links,
      joins,
      ends,
      start,
      ticks,
      chapters,
    ),
    width: plan.width,
    height: plan.height,
    bands,
    itemCount: strip.itemCount,
    decisionAt,
    decisionById: strip.decisionById,
    ...(strip.lines === undefined ? {} : { lines: strip.lines }),
  };
}

/** Above a stretch's line, its screen count's text reaches this far. */
const COUNT_REACH = 16;

/** The world box a tick's stub and slash lie in. */
export function tickBox(tick: MapTick): {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
} {
  const span = TICK.reach + TICK.lean;
  const x0 = tick.side === "out" ? tick.x : tick.x - span;
  const rise = TICK.rise + halfOf(tick.bundle);
  return { x0, y0: tick.y - rise, x1: x0 + span, y1: tick.y + rise };
}

/**
 * A tick's path data (`TICK`): its line's stub out past the band's edge
 * (right of an out tick, left of an in tick), drawn as the line is, and
 * the slash across the stub's end, drawn solid in the line's colour and
 * weight (render/branchmap.ts `linesMarkup`), so a dotted or dashed line's
 * tick reads as a tick too. Routes' lines side by side have a stub each
 * (`legs`) and one slash across them all.
 */
export function tickPaths(tick: MapTick): {
  stub: string;
  slash: string;
  legs?: MapLeg[];
} {
  const { reach, lean } = TICK;
  const { bundle } = tick;
  const rise = TICK.rise + halfOf(bundle);
  const out = tick.side === "out";
  const cx = out ? tick.x + reach : tick.x - reach;
  return {
    stub: `M${out ? tick.x : cx} ${tick.y}h${reach}`,
    slash: `M${cx - lean} ${tick.y + rise}l${2 * lean} ${-2 * rise}`,
    ...(bundle === undefined
      ? {}
      : {
          legs: bundle.drawn.map(({ line, holds, dy }) => ({
            line,
            holds,
            d: `M${out ? tick.x : cx} ${tick.y + dy}h${reach}`,
          })),
        }),
  };
}

/** The world box everything drawn lies in (see `MapModel.bounds`). */
function boundsOf(
  runs: readonly MapRun[],
  decisions: readonly MapDecision[],
  /** The route pills, the parts' marks and the span boxes (`pillBox`). */
  routes: readonly { x: number; y: number; part?: true; h?: number }[],
  links: readonly MapLink[],
  joins: readonly MapMark[],
  ends: readonly MapMark[],
  start: { x: number; y: number },
  ticks: readonly MapTick[],
  chapters: readonly MapChapter[],
): { x0: number; y0: number; x1: number; y1: number } {
  const box = {
    x0: start.x - 6,
    y0: start.y - 6,
    x1: start.x + 6,
    y1: start.y + 6,
  };
  const add = (x0: number, y0: number, x1: number, y1: number) => {
    if (x0 < box.x0) box.x0 = x0;
    if (y0 < box.y0) box.y0 = y0;
    if (x1 > box.x1) box.x1 = x1;
    if (y1 > box.y1) box.y1 = y1;
  };
  for (const r of runs) {
    const half = halfOf(r.bundle);
    for (const p of r.pieces)
      if (r.bookmarks.length === 0)
        add(p.x0, p.y - COUNT_REACH - half, p.x1, p.y + half);
      else {
        const over = Math.max(0, half - CARD.h / 2);
        add(
          p.x0,
          p.y - CARD.h / 2 - over,
          p.x1,
          p.y + CARD_COUNT_DY + 4 + over,
        );
      }
  }
  for (const d of decisions) {
    const { w, h } = nodeBox(d);
    add(d.x, d.y - h / 2, d.x + w, d.y + h / 2);
  }
  for (const r of routes) {
    const { w, h } = pillBox(r);
    add(r.x, r.y - h / 2, r.x + w, r.y + h / 2);
  }
  for (const l of links) add(l.x0, l.y0, l.x1, l.y1);
  for (const p of joins) {
    const half = p.half ?? 5;
    add(p.x - 5, p.y - half, p.x + 5, p.y + half);
  }
  for (const p of ends) {
    const half = Math.max(7, p.half ?? 0);
    add(p.x - 7, p.y - half, p.x + 7, p.y + half);
  }
  for (const t of ticks) {
    const b = tickBox(t);
    add(b.x0, b.y0, b.x1, b.y1);
  }
  for (const c of chapters) {
    const h = c.h ?? CHAPTER.h;
    add(c.x, c.y - h / 2, c.x + CHAPTER.w, c.y + h / 2);
  }
  return box;
}

/** What the reader's state says, as the map needs it. */
export interface MapReader {
  /** Every item index seen (any order). */
  readonly visited: readonly number[];
  /** Routes ever entered, per decision (the choice rows' seen marks). */
  readonly playedRoutes: readonly RouteSet[];
  /** Routes played through to their end, per decision. */
  readonly completedRoutes?: readonly RouteSet[];
  /** The route last picked at each decision (the wheel follows it). */
  readonly lastPicks?: readonly ContextFrame[];
  /** The item on screen. */
  readonly cursor: number;
  /** The decision whose choice screen is up, by id; absent: none. */
  readonly choiceId?: string;
  /**
   * The map's Spoilers toggle (the `mapSpoilers` setting); absent or false:
   * the text of every decision not reached is hidden (`MapMarks.hidden`).
   */
  readonly spoilers?: boolean;
  /** The words shown (Phase 56); absent: the manifest's. */
  readonly words?: MapWords;
}

/** A route as the reader stands with it. */
export type RouteMark = "unseen" | "partly" | "played";
/** A stretch of screens as the reader stands with it. */
export type RunMark = "unseen" | "partly" | "seen";

export interface MapMarks {
  /**
   * Per decision (by machine index): its `after` item has been seen, a
   * route of it entered, or a decision nested in it reached (`markMap`).
   */
  readonly reached: readonly boolean[];
  /**
   * Per decision: its question and its routes' labels are new to the
   * reader and Spoilers is off, so the map shows placeholders instead
   * (`promptText`, `routeText`). A decision not reached; nested ones under
   * it are not reached either, so their text is hidden too.
   */
  readonly hidden: readonly boolean[];
  /** Per decision: how many of its routes are played. */
  readonly playedCount: readonly number[];
  /** Per `MapModel.routes` entry. */
  readonly routes: readonly RouteMark[];
  /** Per `MapModel.routes` entry: the last pick at its decision. */
  readonly lastPick: readonly boolean[];
  /**
   * Per `MapModel.spans` entry, as a route's: played once a route feeding
   * it was played through it (completed, or entered and the span's last
   * screen seen), partly once any of its screens was seen.
   */
  readonly spans: readonly RouteMark[];
  /** Per `MapModel.runs` entry. */
  readonly runs: readonly RunMark[];
  /**
   * Per `MapModel.chapters` entry: reached, its start item seen or what a
   * forward step from a seen item shows next (one of its `leads` seen).
   */
  readonly chapterReached: readonly boolean[];
  /**
   * Per `MapModel.chapters` entry: a click lands on its start (`jumpFor`),
   * reached or Spoilers on.
   */
  readonly chapterOpen: readonly boolean[];
  /**
   * Per `MapModel.chapters` entry: not reached and Spoilers is off, so the
   * map shows the catalogue's placeholder instead of its label
   * (`chapterText`).
   */
  readonly chapterHidden: readonly boolean[];
  /** The "you are here" point, in world units. */
  readonly here: { x: number; y: number; decision: number };
  /** The words shown (`MapReader.words`); absent: the manifest's. */
  readonly words?: MapWords;
}

/**
 * The marks for one reader state. A route is PLAYED once the reader went
 * all the way through it (completed, or entered and its last screen seen),
 * PARTLY seen when they entered it or saw any of its screens, else unseen.
 * A decision is REACHED once its `after` item has been seen, a route of
 * it entered, or a decision nested in it reached (the machine's rule,
 * `Machine.showChoice`): then it and its routes can be jumped to. Linear
 * in runs, routes and decisions, plus one pass over the seen set.
 */
export function markMap(model: MapModel, reader: MapReader): MapMarks {
  const count = model.itemCount;
  const seen = new Uint8Array(count);
  for (const index of reader.visited)
    if (index >= 0 && index < count) seen[index] = 1;
  const prefix = new Int32Array(count + 1);
  for (let i = 0; i < count; i += 1) prefix[i + 1] = prefix[i] + seen[i];
  const seenIn = (start: number, end: number) =>
    prefix[end + 1] - prefix[start];

  const setOf = (sets: readonly RouteSet[] | undefined) => {
    const map = new Map<number, Set<number>>();
    for (const set of sets ?? []) map.set(set.decision, new Set(set.routes));
    return map;
  };
  const played = setOf(reader.playedRoutes);
  const completed = setOf(reader.completedRoutes);
  const picks = new Map<number, number>();
  for (const frame of reader.lastPicks ?? [])
    picks.set(frame.decision, frame.route);

  const playedCount = model.decisionAt.map(() => 0);
  const routes: RouteMark[] = model.routes.map((route) => {
    const entered = played.get(route.decision)?.has(route.route) === true;
    const done =
      completed.get(route.decision)?.has(route.route) === true ||
      (entered && seen[route.endIndex] === 1);
    if (done) {
      playedCount[route.decision] += 1;
      return "played";
    }
    return entered || seenIn(route.startIndex, route.endIndex) > 0
      ? "partly"
      : "unseen";
  });
  const lastPick = model.routes.map(
    (route) => picks.get(route.decision) === route.route,
  );
  const spans: RouteMark[] = model.spans.map((span) => {
    const through = span.leads.some((key) => {
      const lead = model.routes[key];
      return (
        completed.get(lead.decision)?.has(lead.route) === true ||
        (played.get(lead.decision)?.has(lead.route) === true &&
          seen[span.endIndex] === 1)
      );
    });
    if (through) return "played";
    return seenIn(span.startIndex, span.endIndex) > 0 ? "partly" : "unseen";
  });
  // Reached: the `after` item seen, or a route of it entered (whatever led
  // there: a pick, a chapter jump with Spoilers on), or a decision nested
  // in it reached. The machine's own rule (`Machine.showChoice`), so every
  // click the map offers lands.
  const enteredAny = (decision: number) =>
    (played.get(decision)?.size ?? 0) > 0 ||
    (completed.get(decision)?.size ?? 0) > 0;
  const reached = model.decisionAt.map(
    (d) => d !== undefined && (seen[d.afterIndex] === 1 || enteredAny(d.index)),
  );
  const raised = new Uint8Array(reached.length);
  reached.forEach((r, start) => {
    if (!r) return;
    for (
      let up = model.decisionAt[start]?.parent ?? -1;
      up >= 0 && up < reached.length && raised[up] === 0;
      up = model.decisionAt[up]?.parent ?? -1
    ) {
      raised[up] = 1;
      if (model.decisionAt[up] !== undefined) reached[up] = true;
    }
  });
  const hidden = reached.map((r) => !r && reader.spoilers !== true);
  const runs: RunMark[] = model.runs.map((run) => {
    const n = seenIn(run.start, run.end);
    if (n === 0) return "unseen";
    return n === run.end - run.start + 1 ? "seen" : "partly";
  });
  const chapterReached = model.chapters.map(
    (chapter) =>
      seen[chapter.start] === 1 || chapter.leads.some((i) => seen[i] === 1),
  );
  const chapterOpen = chapterReached.map((r) => r || reader.spoilers === true);
  const chapterHidden = chapterReached.map(
    (r) => !r && reader.spoilers !== true,
  );
  return {
    reached,
    hidden,
    playedCount,
    routes,
    lastPick,
    spans,
    runs,
    chapterReached,
    chapterOpen,
    chapterHidden,
    here: hereOf(model, reader),
    ...(reader.words === undefined ? {} : { words: reader.words }),
  };
}

/**
 * The placeholders shown, with Spoilers off, for text the reader has not
 * met: the catalogue's `map.hidden.prompt` and `map.hidden.route`.
 */

/** A decision's question as the map may show it (full, untruncated). */
export function promptText(
  model: MapModel,
  marks: MapMarks,
  decision: number,
): string {
  if (marks.hidden[decision]) return t("map.hidden.prompt");
  return promptShown(model, marks, decision)?.text ?? "";
}

let stockPrompts: ReadonlySet<string> | undefined;

/**
 * A decision's question in the shown language and the language it is in,
 * or null while it is hidden (or not in the model).
 */
export function promptShown(
  model: MapModel,
  marks: MapMarks,
  decision: number,
): MapShownText | null {
  if (marks.hidden[decision]) return null;
  const base = model.decisionAt[decision]?.prompt;
  if (base === undefined) return null;
  // The converter's own question of a test with no choice known behind it
  // is no words of the game's (Phase 69 item 3).
  stockPrompts ??= everyWording("converter.condition.prompt");
  if (stockPrompts.has(base))
    return { text: t("map.prompt.earlier"), lang: "" };
  const shown = marks.words?.prompt(decision, base) ?? { text: base, lang: "" };
  // The map draws the plain shown text (docs/plan.md Phase 57 item 2).
  return { ...shown, text: shownText(shown.text) };
}

/**
 * A route's label in the shown language and the language it is in, or
 * null while it is hidden.
 */
export function routeShown(
  model: MapModel,
  marks: MapMarks,
  key: number,
): MapShownText | null {
  const route = model.routes[key];
  if (route === undefined || marks.hidden[route.decision]) return null;
  const shown = marks.words?.label(
    route.decision,
    route.route,
    route.label,
  ) ?? {
    text: route.label,
    lang: "",
  };
  // The map draws the plain shown text (docs/plan.md Phase 57 item 2).
  return { ...shown, text: shownText(shown.text) };
}

/**
 * A route's label as the map may show it (full, untruncated, no choice
 * number). A hidden one is the placeholder whatever the real label is, so
 * nothing about it reaches the page.
 */
export function routeText(
  model: MapModel,
  marks: MapMarks,
  key: number,
): string {
  const route = model.routes[key];
  return marks.hidden[route.decision]
    ? t("map.hidden.route")
    : (routeShown(model, marks, key)?.text ?? shownText(route.label));
}

/**
 * A chapter's label in the shown language and the language it is in, or
 * null while it is hidden (or not in the model). Plain text: a label is
 * drawn as written, its text tags never read.
 */
export function chapterShown(
  model: MapModel,
  marks: MapMarks,
  key: number,
): MapShownText | null {
  const chapter = model.chapters[key];
  if (chapter === undefined || marks.chapterHidden[key]) return null;
  return (
    marks.words?.chapter?.(chapter.index, chapter.label) ?? {
      text: chapter.label,
      lang: "",
    }
  );
}

/**
 * A chapter's label as the map may show it (full, untruncated): with
 * Spoilers off, the catalogue's `map.hidden.chapter` for one not reached,
 * whatever its label, so nothing of it reaches the page.
 */
export function chapterText(
  model: MapModel,
  marks: MapMarks,
  key: number,
): string {
  if (marks.chapterHidden[key]) return t("map.hidden.chapter");
  return chapterShown(model, marks, key)?.text ?? "";
}

/**
 * Where a route with a line of its own differs from its choice's others
 * after its own part (`RouteLine.parts`), in story order, each in words:
 * the chapter that starts it or its opening words, else the chapter it is
 * in; the catalogue's for one the route passes by, and (Spoilers off) for
 * one not reached. None for any other route.
 */
export function laterParts(
  model: MapModel,
  marks: MapMarks,
  key: number,
): { text: string; lang?: string }[] {
  const route = model.routes[key];
  const line = model.lines?.linesOf(route.decision)[route.route];
  if (line === undefined || model.lines === undefined) return [];
  const chapterAt = (index: number, from: number) => {
    let found = -1;
    model.chapters.forEach((chapter, k) => {
      if (chapter.start < from || chapter.start > index) return;
      if (found < 0 || chapter.start > model.chapters[found].start) found = k;
    });
    return found;
  };
  const chapter = (k: number) => {
    const lang = chapterShown(model, marks, k)?.lang;
    return {
      text: chapterText(model, marks, k),
      ...(lang ? { lang } : {}),
    };
  };
  return model.lines.lines[line].parts.slice(1).map((part) => {
    if (marks.hidden[part.decision]) return { text: t("map.hidden.part") };
    if (part.route < 0) return { text: t("map.part.passed") };
    const { startIndex, endIndex } = part;
    const own = chapterAt(startIndex, startIndex);
    if (own >= 0) return chapter(own);
    const words = marks.words?.opening?.(startIndex, endIndex);
    if (words) {
      const { lang } = words;
      return { text: shownText(words.text), ...(lang ? { lang } : {}) };
    }
    const around = chapterAt(startIndex, 0);
    if (around >= 0) return chapter(around);
    const place = model.decisionAt[part.decision]?.routes[part.route];
    return { text: place === undefined ? "" : routeText(model, marks, place) };
  });
}

/**
 * How wide `char` is drawn, in ems of its type: a wide East Asian one (the
 * CJK ideographs, kana, Hangul, the full-width forms) a whole em, a
 * combining mark or a joiner nothing, anything else a little more than an
 * average Latin letter's share. An estimate on the safe side, for
 * `fitChapterLabel`.
 */
function charEms(char: string): number {
  const code = char.codePointAt(0) ?? 0;
  if (/\p{M}|\u200d|\ufe0f/u.test(char)) return 0;
  if (
    (code >= 0x1100 && code <= 0x115f) ||
    (code >= 0x2e80 && code <= 0xa4cf) ||
    (code >= 0xac00 && code <= 0xd7a3) ||
    (code >= 0xf900 && code <= 0xfaff) ||
    (code >= 0xfe30 && code <= 0xfe4f) ||
    (code >= 0xff00 && code <= 0xff60) ||
    (code >= 0xffe0 && code <= 0xffe6) ||
    code >= 0x1f300
  )
    return 1;
  return 0.58;
}

/**
 * A chapter label as its heading's box can hold it (`CHAPTER`): whole
 * when it fits, else cut at a character and ended with "…", its full text
 * in the heading's tooltip and label. Blanks are folded to single spaces.
 * Pure.
 */
export function fitChapterLabel(text: string): string {
  const room = (CHAPTER.w - 2 * CHAPTER.lead - 2 * CHAPTER.pad) / CHAPTER.font;
  const chars = Array.from(text.replace(/\s+/g, " ").trim());
  let used = 0;
  for (let i = 0; i < chars.length; i += 1) {
    used += charEms(chars[i]);
    if (used > room) {
      const ellipsis = charEms("…");
      let cut = i;
      let width = used - charEms(chars[i]);
      while (cut > 0 && width + ellipsis > room) {
        cut -= 1;
        width -= charEms(chars[cut]);
      }
      return `${chars.slice(0, cut).join("").trimEnd()}…`;
    }
  }
  return chars.join("");
}

/** How far before a decision box the marker sits while its choice is up. */
export const HERE_DECISION_GAP = 22;

/**
 * Where the reader is: just before the decision box while its choice
 * screen is up; on the start dot while the story's first screen is up (a
 * first load, and every boot after "Reset progress"); on an end mark while
 * the item on screen is the last one of the line that mark ends (an ending
 * route's, or the story's: its last screen, and the end state after it,
 * which stays there); otherwise the point along the stretch holding the
 * item on screen.
 */
function hereOf(
  model: MapModel,
  reader: MapReader,
): { x: number; y: number; decision: number } {
  if (reader.choiceId !== undefined) {
    const index = model.decisionById.get(reader.choiceId);
    const node = index === undefined ? undefined : model.decisionAt[index];
    if (node !== undefined)
      return { x: node.x - HERE_DECISION_GAP, y: node.y, decision: node.index };
  }
  // The first screen is the story's start: the marker sits on the start
  // dot itself, not a fraction of the first stretch to its right (with a
  // short first stretch that fraction is half the stretch).
  if (reader.cursor <= 0) return { ...model.start, decision: -1 };
  const run = runAt(model.runs, reader.cursor);
  if (run === undefined) return { ...model.start, decision: -1 };
  const end = endMarkAt(model, run, reader.cursor);
  if (end !== null) return { ...end, decision: -1 };
  return { ...itemPoint(run, reader.cursor), decision: -1 };
}

/** How far along its stretch a stretch's `j`-th card starts. */
function cardLeft({ lead = 0 }: { readonly lead?: number }, j: number): number {
  return CARD.inset + lead + j * CARD.pitch;
}

/** How far along its stretch a stretch's `j`-th card's centre is. */
function cardAlong(run: MapRun, j: number): number {
  return cardLeft(run, j) + CARD.w / 2;
}

/**
 * The world point `at` along a stretch: on the piece holding it (the later
 * one exactly at a cut), so a point past a band cut is in the next band.
 */
export function pointAlong(run: MapRun, at: number): { x: number; y: number } {
  const pieces = run.pieces;
  let piece = pieces[0];
  for (let i = 1; i < pieces.length && pieces[i].at <= at; i += 1)
    piece = pieces[i];
  return { x: piece.x0 + at - piece.at, y: piece.y };
}

/**
 * Where item `index` sits on `run`'s line (clamped into the stretch), on
 * the piece holding that place (`pointAlong`). Without cards, its share of
 * the stretch. With cards, the place is exact for a bookmarked screen —
 * its card's centre (several cards on one screen: their middle) — and the
 * screens between run evenly from one card to the next, so a point on the
 * line and the cards always agree on story order.
 */
export function itemPoint(
  run: MapRun,
  index: number,
): { x: number; y: number } {
  return pointAlong(run, itemAlong(run, index));
}

function itemAlong(run: MapRun, index: number): number {
  const n = run.end - run.start + 1;
  const u = Math.min(Math.max(index - run.start, 0), n - 1) + 0.5;
  const marks = run.bookmarks;
  if (marks.length === 0) return (run.length * u) / n;
  let pu = 0;
  let px = 0;
  for (let j = 0; j < marks.length; ) {
    let k = j;
    while (k + 1 < marks.length && marks[k + 1] === marks[j]) k += 1;
    const au = marks[j] - run.start + 0.5;
    const ax = (cardAlong(run, j) + cardAlong(run, k)) / 2;
    if (u <= au) return u === au ? ax : px + ((ax - px) * (u - pu)) / (au - pu);
    pu = au;
    px = ax;
    j = k + 1;
  }
  return px + ((run.length - px) * (u - pu)) / (n - pu);
}

/**
 * The end mark the reader stands on, or null: `cursor` is the last item of
 * `run` (the stretch holding it), and that stretch is the last of a line
 * ending in a mark — an ending route's own line (nested ones included), an
 * ending shared span's, or the main line. A route whose line ends in a
 * nested decision's join has no stretch ending there, so its mark is never
 * matched by one inside.
 */
function endMarkAt(
  model: MapModel,
  run: MapRun,
  cursor: number,
): { x: number; y: number } | null {
  if (run.end !== cursor) return null;
  const last = run.pieces[run.pieces.length - 1];
  for (const route of model.routes)
    if (
      route.outcome === "ends" &&
      route.endIndex === cursor &&
      route.endX === last.x1 &&
      route.endY === last.y
    )
      return { x: route.endX + END_MARK_DX, y: route.endY };
  for (const span of model.spans)
    if (
      span.outcome === "ends" &&
      span.endIndex === cursor &&
      span.endX === last.x1 &&
      span.endY === last.y
    )
      return { x: span.endX + END_MARK_DX, y: span.endY };
  if (cursor === model.itemCount - 1 && model.storyEnd !== null)
    return model.storyEnd;
  return null;
}

/** The run holding item `index`, else the nearest one before it. */
export function runAt<R extends { readonly start: number }>(
  runs: readonly R[],
  index: number,
): R | undefined {
  let low = 0;
  let high = runs.length - 1;
  let found: R | undefined;
  while (low <= high) {
    const mid = (low + high) >> 1;
    if (runs[mid].start <= index) {
      found = runs[mid];
      low = mid + 1;
    } else high = mid - 1;
  }
  return found ?? runs[0];
}

/** Something on the map the reader clicked (a span by `MapModel.spans`). */
export type MapTarget =
  | { readonly kind: "decision"; readonly decision: number }
  | { readonly kind: "route"; readonly key: number }
  | { readonly kind: "span"; readonly key: number }
  | { readonly kind: "chapter"; readonly key: number };

/** What a click asks the machine for, or null for an inert target. */
export type MapJump =
  | { readonly kind: "choice"; readonly decision: number }
  | {
      readonly kind: "route";
      readonly decision: number;
      readonly route: number;
      /** The earlier routes a part is read on (`RouteLines.picksFor`). */
      readonly picks?: readonly { decision: number; route: number }[];
    }
  | {
      readonly kind: "span";
      readonly decision: number;
      readonly span: number;
    }
  | { readonly kind: "chapter"; readonly start: number };

/**
 * The click rule: a reached decision opens its choice screen; a route of a
 * reached decision is entered at its first screen, as a pick would, and a
 * shared span of one at its first screen, by a route leading in
 * (`Machine.enterSpan`). An open chapter (`MapMarks.chapterOpen`: reached,
 * or Spoilers on) lands on its start, the routes around it opened
 * (`Machine.enterAt`). Anything else — an unreached decision, its routes
 * and spans, a chapter not reached with Spoilers off — is inert (null).
 */
export function jumpFor(
  model: MapModel,
  marks: MapMarks,
  target: MapTarget,
): MapJump | null {
  if (target.kind === "chapter") {
    const chapter = model.chapters[target.key];
    if (chapter === undefined || marks.chapterOpen[target.key] !== true)
      return null;
    return { kind: "chapter", start: chapter.start };
  }
  if (target.kind === "decision") {
    if (marks.reached[target.decision] !== true) return null;
    return { kind: "choice", decision: target.decision };
  }
  if (target.kind === "span") {
    const span = model.spans[target.key];
    if (span === undefined || marks.reached[span.decision] !== true)
      return null;
    return { kind: "span", decision: span.decision, span: span.span };
  }
  const route = model.routes[target.key];
  if (route === undefined || marks.reached[route.decision] !== true)
    return null;
  const { decision, route: at } = route;
  const picks = route.part
    ? model.lines?.picksFor(decision, at, (of) =>
        (model.decisionAt[of]?.routes ?? []).findIndex(
          (key) => marks.lastPick[key],
        ),
      )
    : undefined;
  return { kind: "route", decision, route: at, ...(picks ? { picks } : {}) };
}

/** The machine operations a jump uses (render/../machine Machine). */
export interface JumpOps {
  /** The decision index whose choice screen is up, or -1. */
  openChoice(): number;
  /** Whether that open choice is one the wheel walked onto. */
  walkedChoice(): boolean;
  showChoice(decision: number): void;
  choose(
    route: number,
    picks?: readonly { decision: number; route: number }[],
  ): void;
  enterSpan(decision: number, span: number): void;
  /**
   * Lands on a chapter's start item, the routes around it opened
   * (main.ts: `Machine.enterAt`).
   */
  goToChapter(start: number): void;
}

/**
 * Runs a jump through the machine's own operations: the choice screen as a
 * wheel step shows it (`showChoice`), and a route entered by a real pick
 * from that screen (`choose`), so seen marks, played routes and last picks
 * move exactly as they would for a reader who wheeled there and picked. A
 * part of a later test is entered on the route it was clicked on.
 * A choice the reading itself opened is left as it is (answered in place).
 * A shared span is entered as `u` enters content (`Machine.enterSpan`).
 * A chapter is the shell's (`goToChapter`).
 */
export function runJump(jump: MapJump, ops: JumpOps): void {
  if (jump.kind === "chapter") {
    ops.goToChapter(jump.start);
    return;
  }
  if (jump.kind === "span") {
    ops.enterSpan(jump.decision, jump.span);
    return;
  }
  const open = ops.openChoice();
  if (jump.kind === "choice") {
    if (open === jump.decision && !ops.walkedChoice()) return;
    ops.showChoice(jump.decision);
    return;
  }
  if (open !== jump.decision) ops.showChoice(jump.decision);
  ops.choose(jump.route, jump.picks);
}

// ---------------------------------------------------------------------------
// View arithmetic: screen = world * scale + (x, y).
// ---------------------------------------------------------------------------

export interface MapView {
  readonly x: number;
  readonly y: number;
  readonly scale: number;
}

/**
 * The largest Fit enlarges a small map: 3x, where a card is three times
 * its Full size (scale 1, the old `t` screen's size), so a tiny story (one
 * stretch) is not blown up further.
 */
export const MAX_SCALE = 3;

/** Screen pixels Fit leaves between the tree and each edge of the view. */
export const FIT_MARGIN_PX = 32;

/**
 * How far the "you are here" marker reaches from its point, in screen
 * pixels at any scale: its ring (r 13) above, its centred "you are here"
 * label (13 px, letter-spaced, 4 px halo, baseline 32 px below) to each
 * side and below, with a few pixels' slack. The branch map draws it in
 * screen space, so Fit leaves this room around it.
 */
export const HERE_REACH = { side: 58, up: 18, down: 42 } as const;

/** Screen pixels kept between the marker's reach and the view's edge. */
const HERE_MARGIN_PX = 6;

/** One edge of what a view must show, on one axis: screen = a * scale + c. */
interface Edge {
  readonly a: number;
  readonly c: number;
}

/** The low and high edges a framed view keeps inside [0, room] on one axis. */
interface Axis {
  readonly lo: readonly Edge[];
  readonly hi: readonly Edge[];
}

/** The largest scale at which every lo..hi span fits in `room`. */
function axisScale(axis: Axis, room: number): number {
  let scale = Infinity;
  for (const hi of axis.hi)
    for (const lo of axis.lo) {
      const da = hi.a - lo.a;
      if (da > 0) scale = Math.min(scale, Math.max(1, room - hi.c + lo.c) / da);
    }
  return scale;
}

/** The offset that centres the axis's extent at `scale` in `room`. */
function axisOffset(axis: Axis, scale: number, room: number): number {
  const lo = Math.min(...axis.lo.map((e) => e.a * scale + e.c));
  const hi = Math.max(...axis.hi.map((e) => e.a * scale + e.c));
  return room / 2 - (lo + hi) / 2;
}

/**
 * What a whole-tree view keeps inside the viewport: the tree's drawn box
 * (`bounds`) with `FIT_MARGIN_PX` a side and, when `here` is given, the
 * marker's screen-space reach (`HERE_REACH`) around that point.
 */
function wholeAxes(
  model: MapModel,
  here: { x: number; y: number } | undefined,
): { x: Axis; y: Axis } {
  const b = model.bounds;
  const m = FIT_MARGIN_PX;
  const r = HERE_REACH;
  const k = HERE_MARGIN_PX;
  const x: Axis = {
    lo: [{ a: b.x0, c: -m }],
    hi: [{ a: b.x1, c: m }],
  };
  const y: Axis = {
    lo: [{ a: b.y0, c: -m }],
    hi: [{ a: b.y1, c: m }],
  };
  if (here === undefined) return { x, y };
  return {
    x: {
      lo: [...x.lo, { a: here.x, c: -r.side - k }],
      hi: [...x.hi, { a: here.x, c: r.side + k }],
    },
    y: {
      lo: [...y.lo, { a: here.y, c: -r.up - k }],
      hi: [...y.hi, { a: here.y, c: r.down + k }],
    },
  };
}

/**
 * The whole-tree framing at `scale`, centred on what it keeps in view, at
 * a whole screen pixel (so the still picture is not drawn between pixels).
 */
function framed(
  axes: { x: Axis; y: Axis },
  vw: number,
  vh: number,
  scale: number,
): MapView {
  return {
    scale,
    x: Math.round(axisOffset(axes.x, scale, vw)),
    y: Math.round(axisOffset(axes.y, scale, vh)),
  };
}

/**
 * The view showing the whole tree, centred, as large as the view allows:
 * the tree's drawn box (`bounds`, not the layout's padding) fills the
 * view less `FIT_MARGIN_PX` a side along its tighter axis. With `here`
 * (the marker's world point), the marker's fixed-size ring and label stay
 * inside the view too: where it sits by an edge of the tree, the scale is
 * solved with its pixel reach as the extra margin on that side. Only
 * `MAX_SCALE` caps it, so a tiny story (one stretch) is not blown up
 * further. Fit's layout is cut at `fitWidth`'s width.
 */
export function fitView(
  model: MapModel,
  vw: number,
  vh: number,
  here?: { x: number; y: number },
): MapView {
  const axes = wholeAxes(model, here);
  const scale = Math.min(
    MAX_SCALE,
    axisScale(axes.x, vw),
    axisScale(axes.y, vh),
  );
  return framed(axes, vw, vh, scale);
}

/**
 * A Full size view scrolled to `y` (the screen y of the layout's top; its
 * x and scale kept): never past the map's top or bottom, and a map no
 * taller than the view sits still in the middle of it.
 */
export function scrollView(
  model: MapModel,
  vh: number,
  view: MapView,
  y: number,
): MapView {
  const room = vh - model.height * view.scale;
  return {
    ...view,
    y: room >= 0 ? Math.round(room / 2) : Math.min(0, Math.max(room, y)),
  };
}

/**
 * Screen pixels Full size keeps between the layout and each side of the
 * view, past its own padding: room for the "you are here" marker's label
 * (`HERE_REACH`) where the marker sits at a band's very start or end.
 */
export const FULL_SIZE_INSET =
  HERE_REACH.side + HERE_MARGIN_PX - MAP_GEOMETRY.pad;

/**
 * The layout width Full size cuts the bands at in a map view `vw` wide:
 * the view's width less `FULL_SIZE_INSET` a side.
 */
export function fullSizeWidth(vw: number): number {
  return vw - 2 * FULL_SIZE_INSET;
}

/**
 * Full size's scale in a map view `vw` wide: exactly 1 (a card at the old
 * `t` screen's size), the bands being cut to the view's width
 * (`fullSizeWidth`). Where some stretch of the map has no place to cut
 * within that width (the bands run past it: cards stacked on several rows
 * over one span, in a narrow window), the scale that brings the widest
 * band inside it, so nothing runs off the view's sides and nothing has to
 * move sideways.
 */
export function fullSizeScale(model: MapModel, vw: number): number {
  const room = fullSizeWidth(vw);
  return model.width <= room ? 1 : room / model.width;
}

/**
 * The Full size view (docs/plan.md Phase 41, "Two views"): at
 * `fullSizeScale` (1 but where the layout cannot be cut to the view's
 * width), the layout (cut at `fullSizeWidth`, `cutBands`) centred across
 * the view, and scrolled so world y `cy` is at the view's middle, as near
 * as its top and bottom allow (`scrollView`).
 */
export function fullSizeView(
  model: MapModel,
  vw: number,
  vh: number,
  cy: number,
): MapView {
  const scale = fullSizeScale(model, vw);
  const x = Math.max(0, Math.round((vw - model.width * scale) / 2));
  return scrollView(model, vh, { x, y: 0, scale }, vh / 2 - cy * scale);
}

/**
 * Where a Full size view's middle is (`MapPlace`): the band nearest it,
 * the place along the strip at world x `wx` (by default the view's middle
 * across; N passes its card's), kept within that band, which may be
 * shorter than half the view, and how far below the band's main line the
 * middle is.
 */
export function placeOf(
  model: MapModel,
  view: MapView,
  vw: number,
  vh: number,
  wx: number = (vw / 2 - view.x) / view.scale,
): MapPlace {
  const cy = (vh / 2 - view.y) / view.scale;
  let band = model.bands[0];
  let gap = Number.POSITIVE_INFINITY;
  for (const b of model.bands) {
    const d = cy < b.y0 ? b.y0 - cy : cy > b.y1 ? cy - b.y1 : 0;
    if (d < gap) {
      gap = d;
      band = b;
    }
  }
  // Within the band: its end is the next band's start.
  const at = Math.min(
    band.end - 0.5,
    Math.max(band.start, band.start + wx - band.x0),
  );
  return { at, dy: cy - band.line };
}

/**
 * The world y a place is at on `model`, cut at any width: in the band
 * holding its place along the strip, as far below that band's main line
 * (every line keeps its strip height in every band, so a place on a line
 * comes back on it), kept within the band and half the gap to its
 * neighbours (a band cut elsewhere may be shallower).
 */
export function placeY(model: MapModel, place: MapPlace): number {
  let band = model.bands[0];
  for (const b of model.bands) if (b.start <= place.at) band = b;
  const half = MAP_GEOMETRY.wrapGap / 2;
  return Math.min(
    band.y1 + half,
    Math.max(band.y0 - half, band.line + place.dy),
  );
}

/**
 * A fingerprint of a strip (`layOutStrip`): every stretch, box, pill and
 * span box position on it (its x and its line's height) and the item count, each
 * to a hundredth, hashed (FNV-1a
 * over their 16-bit halves, 32 bits; no strings, so it is cheap). Another
 * game version, or another set of bookmarked screens, gives another one;
 * the band width does not enter it, so a remembered place (`MapPlace`)
 * stays valid across window sizes. Linear in stretches, decisions and
 * routes.
 */
export function stripSignature(strip: MapStrip): string {
  let hash = 0x811c9dc5;
  // Each number to a hundredth, folded in as two 16-bit halves.
  const mix = (n: number) => {
    const v = Math.round(n * 100) | 0;
    hash = Math.imul(hash ^ (v & 0xffff), 0x01000193);
    hash = Math.imul(hash ^ (v >>> 16), 0x01000193);
  };
  mix(strip.itemCount);
  for (const r of strip.runs) {
    mix(r.start);
    mix(r.end);
    mix(r.x0);
    mix(r.x1);
    mix(r.y);
  }
  for (const d of strip.nodes) {
    mix(d.index);
    mix(d.x);
    mix(d.y);
  }
  for (const r of strip.routes) {
    mix(r.decision);
    mix(r.x);
    mix(r.y);
    mix(r.endX);
  }
  for (const r of strip.spans) {
    mix(r.decision);
    mix(r.x);
    mix(r.y);
    mix(r.endX);
  }
  for (const c of strip.chapters) {
    mix(c.start);
    mix(c.x);
    mix(c.y);
  }
  return `${strip.itemCount}:${(hash >>> 0).toString(36)}`;
}

/**
 * The view memory an open starts from (docs/plan.md Phase 41,
 * "Remembered view"), on the layout whose signature is `layout`: nothing
 * remembered (a first open, a reset, an older record) is Full size,
 * centred on "you are here"; else the remembered view, with its Full size
 * place only if it was taken on this layout (a bookmark added or deleted
 * since makes a Full size open centre on "you are here").
 */
export function openingRecord(
  saved: SavedMapView | null | undefined,
  layout: string,
): SavedMapView {
  if (saved == null) return { view: "full", layout, place: null };
  return {
    view: saved.view,
    layout,
    place: saved.layout === layout ? saved.place : null,
  };
}

/**
 * A reader's move on the map: C ("centre": Full size, centred on "you are
 * here"), a scroll, a drag or N ("place": Full size, its middle there),
 * and F or the header's halves ("view").
 */
export type MapMove =
  | { readonly kind: "centre" }
  | { readonly kind: "place"; readonly place: MapPlace }
  | { readonly kind: "view"; readonly view: "full" | "fit" };

/**
 * The view memory after a move: C and a place go to Full size, C as
 * "centred" (null), so the next Full size open centres on "you are here"
 * again; switching views keeps Full size's place, for when the reader
 * comes back to it.
 */
export function remember(record: SavedMapView, move: MapMove): SavedMapView {
  if (move.kind === "centre") return { ...record, view: "full", place: null };
  if (move.kind === "place")
    return { ...record, view: "full", place: move.place };
  return { ...record, view: move.view };
}

/**
 * The view `record` shows on `model` (cut for its view) in a vw x vh map
 * view: Fit's (`fitView`, the marker kept inside), or Full size at its
 * place, or centred on "you are here" (`here`) when it has none.
 */
export function viewFor(
  model: MapModel,
  record: SavedMapView,
  here: { x: number; y: number },
  vw: number,
  vh: number,
): MapView {
  if (record.view === "fit") return fitView(model, vw, vh, here);
  const cy = record.place === null ? here.y : placeY(model, record.place);
  return fullSizeView(model, vw, vh, cy);
}

/**
 * Below this scale the map draws its nodes merged into a few paths, one
 * per look, rather than as a focusable group each (render/branchmap.ts
 * `boxesMarkup`, `figuresMarkup`): the same capsules, marks and figures,
 * so the look does not change (docs/plan.md Phase 41), only the cost of a
 * view holding hundreds of nodes (a Fit of a large map). There a node
 * takes no keyboard focus and shows no hover ring; clicks and tooltips
 * find it from the layout (`hitTest`) as everywhere.
 */
export const NODE_GROUP_MIN_SCALE = 0.6;
/**
 * A tree this small (decisions plus routes) keeps its node groups further
 * out, down to `SMALL_NODE_GROUP_MIN_SCALE`: they cost little, and its
 * fitted view is often just under the normal threshold.
 */
export const SMALL_TREE_NODES = 200;
export const SMALL_NODE_GROUP_MIN_SCALE = 0.3;

/** The scale below which this model's nodes are drawn merged. */
export function nodeGroupMinScale(model: MapModel): number {
  return model.decisions.length + model.routes.length <= SMALL_TREE_NODES
    ? SMALL_NODE_GROUP_MIN_SCALE
    : NODE_GROUP_MIN_SCALE;
}

/**
 * How tall the map's tallest digits paint at scale 1, in CSS pixels: the
 * node figures' ink (13 px type, render/branchmap.ts
 * `NODE_FIGURE_BASELINE`); the counts' 12 and 11 px digits are smaller.
 */
export const FIGURE_INK_PX = 9.4;

/**
 * Whether the counts and figures are drawn at this scale and device pixel
 * ratio: not where even the tallest digits would paint under one device
 * pixel tall, too small to read as figures (below about 0.106x on a 1x
 * screen: perf:map's 570-decision tree with 180 bookmarks fits at 0.105x
 * in 1920x1080). Drawing them there would cost a large tree's open the
 * first rasterisation of thousands of sub-pixel strings (docs/perf.md,
 * Phase 41); at every other scale they are drawn, as at Full size.
 */
export function figuresVisible(scale: number, pixelRatio: number): boolean {
  return scale * pixelRatio * FIGURE_INK_PX >= 1;
}

/**
 * How the map draws its tree at this scale and device pixel ratio, with
 * one look at every scale (render/branchmap.ts `treeMarkup`): its nodes as
 * focusable groups ("groups"); smaller, merged into a few paths with
 * their counts and figures beside them ("merged"); and where those could
 * not be seen (`figuresVisible`), without them ("bare").
 */
export type MapDrawing = "groups" | "merged" | "bare";

export function mapDrawing(
  model: MapModel,
  scale: number,
  pixelRatio: number,
): MapDrawing {
  if (scale >= nodeGroupMinScale(model)) return "groups";
  return figuresVisible(scale, pixelRatio) ? "merged" : "bare";
}

/** The world rectangle a view shows, for culling. */
export function visibleWorld(
  view: MapView,
  vw: number,
  vh: number,
): { x0: number; y0: number; x1: number; y1: number } {
  return {
    x0: -view.x / view.scale,
    y0: -view.y / view.scale,
    x1: (vw - view.x) / view.scale,
    y1: (vh - view.y) / view.scale,
  };
}

/** How far round a part's small mark a point still lands on it. */
const PART_SLACK = 4;

/**
 * The node under world point (wx, wy), or null: what a click or hover
 * lands on, at any scale (a merged drawing has no per-node element).
 * Linear in nodes.
 */
export function hitTest(
  model: MapModel,
  wx: number,
  wy: number,
): MapTarget | null {
  for (const node of model.decisions) {
    if (node.test) continue;
    const { w, h } = nodeBox(node);
    if (wx >= node.x && wx <= node.x + w && Math.abs(wy - node.y) <= h / 2)
      return { kind: "decision", decision: node.index };
  }
  for (let key = 0; key < model.routes.length; key += 1) {
    const route = model.routes[key];
    const { w, h } = pillBox(route);
    const slack = route.part ? PART_SLACK : 0;
    if (
      wx >= route.x - slack &&
      wx <= route.x + w + slack &&
      Math.abs(wy - route.y) <= h / 2 + slack
    )
      return { kind: "route", key };
  }
  for (let key = 0; key < model.spans.length; key += 1) {
    const span = model.spans[key];
    const { w, h } = pillBox(span);
    if (wx >= span.x && wx <= span.x + w && Math.abs(wy - span.y) <= h / 2)
      return { kind: "span", key };
  }
  for (let key = 0; key < model.chapters.length; key += 1) {
    const chapter = model.chapters[key];
    if (
      wx >= chapter.x + CHAPTER.lead &&
      wx <= chapter.x + CHAPTER.w - CHAPTER.lead &&
      Math.abs(wy - chapter.y) <= (chapter.h ?? CHAPTER.h) / 2
    )
      return { kind: "chapter", key };
  }
  return null;
}

/**
 * What the hover lights (Phase 63 items 12e and 12g): a target's path, by
 * position in the model's lists (decisions by machine index). The rest of
 * the map dims.
 */
export interface LitPath {
  /** Decision nodes: those on the path, and the next choice it meets. */
  readonly decisions: ReadonlySet<number>;
  readonly routes: ReadonlySet<number>;
  readonly spans: ReadonlySet<number>;
  readonly runs: ReadonlySet<number>;
  readonly returns: ReadonlySet<number>;
  readonly chapters: ReadonlySet<number>;
  /** Decisions whose join a lit line runs into. */
  readonly joins: ReadonlySet<number>;
  /** End marks, by position in `MapModel.ends`. */
  readonly ends: ReadonlySet<number>;
  /**
   * Routes and spans only whose end is on the path (the path runs on
   * along their line's last stretches from a join inside them): their
   * lines on from the end (join, feed) light, not their pill, box or
   * branch curve.
   */
  readonly tails: {
    readonly routes: ReadonlySet<number>;
    readonly spans: ReadonlySet<number>;
  };
  /**
   * The routes' lines lit, by `RouteLine.id`, when it is theirs
   * (`linesLit`): only these, of all that run side by side on it, are
   * drawn. Absent: all of them.
   */
  readonly lines?: ReadonlySet<number>;
}

/** Whether a lit path takes in something these routes' lines run through. */
export function bundleLit(lit: LitPath, bundle: Bundle | undefined): boolean {
  const { lines } = lit;
  return (
    lines !== undefined && bundle?.ids.some((id) => lines.has(id)) === true
  );
}

/**
 * Whether a connector (or tick) with this owner belongs to `lit`: a
 * route's or span's, when it is lit, or (but its branch curve) when only
 * its end is (`LitPath.tails`).
 */
export function ownerLit(
  lit: LitPath,
  of: LinkOwner | undefined,
  kind: LinkKind = "join",
): boolean {
  if (of === undefined) return false;
  const tail = kind !== "branch";
  if (of.kind === "route")
    return lit.routes.has(of.key) || (tail && lit.tails.routes.has(of.key));
  if (of.kind === "span")
    return lit.spans.has(of.key) || (tail && lit.tails.spans.has(of.key));
  if (of.kind === "test") return lit.decisions.has(of.key);
  return lit.returns.has(of.key);
}

/**
 * What lights (Phase 63 items 12e, 12g and 12i): a map target, or a line
 * hovered (`lineAt`), which lights its routes (by position in
 * `MapModel.routes`) together, as if all their pills were hovered.
 */
export type LitTarget =
  | MapTarget
  | { readonly kind: "line"; readonly routes: readonly number[] };

/**
 * What `litPath` reads off a model besides its lists, made once per model
 * (`pathIndex`): what each route and span ends in (by `idOf`: a route by
 * its key, a span by -1 - key), the decisions in `after` order and by
 * parent, and the stretches and headings in start order.
 */
interface PathIndex {
  readonly waysOf: ReadonlyMap<number, readonly number[]>;
  readonly endsOf: ReadonlyMap<number, readonly number[]>;
  readonly storyEnd: number;
  readonly joinsOf: ReadonlySet<number>;
  readonly byAfter: readonly MapDecision[];
  readonly siblings: ReadonlyMap<number, readonly MapDecision[]>;
  readonly runOrder: readonly number[];
  readonly chapterOrder: readonly number[];
}

const pathIndexes = new WeakMap<MapModel, PathIndex>();

const idOf = (kind: "route" | "span", key: number) =>
  kind === "route" ? key : -1 - key;

function pathIndex(model: MapModel): PathIndex {
  const made = pathIndexes.get(model);
  if (made !== undefined) return made;
  const waysOf = new Map<number, number[]>();
  model.returns.forEach((way, key) => {
    const id = idOf(way.of.kind, way.of.key);
    const list = waysOf.get(id) ?? [];
    list.push(key);
    waysOf.set(id, list);
  });
  const endsOf = new Map<number, number[]>();
  let storyEnd = -1;
  model.endOwners.forEach((of, key) => {
    if (of === null) {
      storyEnd = key;
      return;
    }
    if (of.kind === "return" || of.kind === "test") return;
    const id = idOf(of.kind, of.key);
    const list = endsOf.get(id) ?? [];
    list.push(key);
    endsOf.set(id, list);
  });
  const joinsOf = new Set<number>();
  for (const link of model.links)
    if (
      link.kind === "join" &&
      link.of !== undefined &&
      link.of.kind !== "return" &&
      link.of.kind !== "test"
    )
      joinsOf.add(idOf(link.of.kind, link.of.key));
  const byAfter = [...model.decisions].sort(
    (a, b) => a.afterIndex - b.afterIndex,
  );
  const siblings = new Map<number, MapDecision[]>();
  for (const node of byAfter) {
    const list = siblings.get(node.parent) ?? [];
    list.push(node);
    siblings.set(node.parent, list);
  }
  const order = (starts: readonly { readonly start: number }[]) =>
    starts
      .map((_, i) => i)
      .sort((a, b) => starts[a].start - starts[b].start || a - b);
  const index: PathIndex = {
    waysOf,
    endsOf,
    storyEnd,
    joinsOf,
    byAfter,
    siblings,
    runOrder: order(model.runs),
    chapterOrder: order(model.chapters),
  };
  pathIndexes.set(model, index);
  return index;
}

/** The first position in `order` whose start (`starts`) is at or past `at`. */
function firstStart(
  order: readonly number[],
  starts: readonly { readonly start: number }[],
  at: number,
): number {
  let lo = 0;
  let hi = order.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (starts[order[mid]].start < at) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/**
 * A route pill's, span box's or choice node's path (Phase 63 items 12e
 * and 12g), what its hover and focus light: a route's line and everything
 * on it (its nested choices with all their routes and spans), the shared
 * span it goes on into (and that one's, on), every way back leaving any
 * of them (a fork's both ways), and on from its end until the reader's
 * path can next change: through its choice's join and along the line
 * carrying on (out of a choice nested in a route, on along that route to
 * its end and from there the same way) to the next choice's node (the
 * node, not its routes), an end mark, or a way back's arrowhead. A span's
 * the same from its box; a choice node's every route and span; a line's
 * (Phase 63 item 12i) its routes' paths together. Null for a chapter
 * heading, or a line with no routes, which light nothing. Pure (what it
 * reads off the model is made once per model); linear in the path (and a
 * sort). A test of an earlier choice is no choice met: the path goes on
 * through all its parts. For a choice with lines of its own (Phase 69 item
 * 3), a route of it, or a part of a later test, it is those routes' lines
 * instead, from the choice to their last effect (`linesLit`).
 */
export function litPath(model: MapModel, target: LitTarget): LitPath | null {
  if (target.kind === "chapter") return null;
  if (target.kind === "line" && target.routes.length === 0) return null;
  const lines = linesOf(model, target);
  if (lines.length > 0) return linesLit(model, new Set(lines));
  const {
    waysOf,
    endsOf,
    storyEnd,
    joinsOf,
    byAfter,
    siblings,
    runOrder,
    chapterOrder,
  } = pathIndex(model);
  const decisions = new Set<number>();
  const routes = new Set<number>();
  const spans = new Set<number>();
  const returns = new Set<number>();
  const ends = new Set<number>();
  const joins = new Set<number>();
  const tails = { routes: new Set<number>(), spans: new Set<number>() };
  /** Next choices met: lit as nodes only. */
  const stops = new Set<number>();
  /** Item ranges the path covers (stretches and headings in them light). */
  const ranges: [number, number][] = [];
  // The decisions inside a range, and the next choice on a line, by their
  // `after` item.
  const firstAfter = (index: number) => {
    let lo = 0;
    let hi = byAfter.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (byAfter[mid].afterIndex < index) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  };

  const queue: { kind: "route" | "span"; key: number }[] = [];
  const queued = new Set<number>();
  const endLater = (kind: "route" | "span", key: number) => {
    const id = idOf(kind, key);
    if (queued.has(id)) return;
    queued.add(id);
    queue.push({ kind, key });
  };
  // A route's or span's range is on the path, and with it every choice
  // inside, with all its routes and spans.
  const cover = (a: number, z: number) => {
    ranges.push([a, z]);
    for (let i = firstAfter(a); i < byAfter.length; i += 1) {
      const node = byAfter[i];
      if (node.afterIndex > z) break;
      addDecision(node);
    }
  };
  function addDecision(node: MapDecision): void {
    if (decisions.has(node.index)) return;
    decisions.add(node.index);
    for (const key of node.routes) addRoute(key);
    for (const key of node.spans) addSpan(key);
  }
  function addRoute(key: number): void {
    if (routes.has(key)) return;
    const route = model.routes[key];
    routes.add(key);
    endLater("route", key);
    cover(route.startIndex, route.endIndex);
  }
  function addSpan(key: number): void {
    if (spans.has(key)) return;
    const span = model.spans[key];
    spans.add(key);
    endLater("span", key);
    cover(span.startIndex, span.endIndex);
  }
  // The route or span holding a decision (null on the main line).
  const holderOf = (
    node: MapDecision,
  ): { kind: "route" | "span"; key: number } | null => {
    const parent = model.decisionAt[node.parent];
    if (parent === undefined) return null;
    for (const key of parent.routes) {
      const r = model.routes[key];
      if (node.afterIndex >= r.startIndex && node.afterIndex <= r.endIndex)
        return { kind: "route", key };
    }
    for (const key of parent.spans) {
      const sp = model.spans[key];
      if (node.afterIndex >= sp.startIndex && node.afterIndex <= sp.endIndex)
        return { kind: "span", key };
    }
    return null;
  };
  // The line carrying on from a decision's join: to the next choice on
  // it, else to its end, and on from the end of the route or span holding
  // it (the story's end mark on the main line).
  const reached = new Set<number>();
  const reach = (index: number) => {
    if (reached.has(index)) return;
    reached.add(index);
    joins.add(index);
    const node = model.decisionAt[index];
    if (node === undefined) return;
    const holder = holderOf(node);
    const hi =
      holder === null
        ? model.itemCount - 1
        : holder.kind === "route"
          ? model.routes[holder.key].endIndex
          : model.spans[holder.key].endIndex;
    let c = node.next;
    if (c > node.afterIndex && c <= hi) {
      let next: MapDecision | undefined;
      let ended = false;
      for (const sib of siblings.get(node.parent) ?? []) {
        if (sib.afterIndex < c || sib.afterIndex > hi) continue;
        if (sib.test !== true) {
          next = sib;
          break;
        }
        // On through a test, by all its parts, from its join.
        ranges.push([c, sib.afterIndex]);
        addDecision(sib);
        reached.add(sib.index);
        joins.add(sib.index);
        ended = sib.next <= sib.afterIndex || sib.next > hi;
        if (ended) break;
        c = sib.next;
      }
      if (!ended) ranges.push([c, next === undefined ? hi : next.afterIndex]);
      if (next !== undefined) {
        stops.add(next.index);
        return;
      }
    }
    if (holder === null) {
      if (storyEnd >= 0) ends.add(storyEnd);
      return;
    }
    tails[holder.kind === "route" ? "routes" : "spans"].add(holder.key);
    endLater(holder.kind, holder.key);
  };
  // What a route's or span's end leads to: its ways back, its end mark,
  // its decision's join and on, the shared span it goes on into.
  const endOf = (kind: "route" | "span", key: number) => {
    const id = idOf(kind, key);
    for (const way of waysOf.get(id) ?? []) returns.add(way);
    for (const end of endsOf.get(id) ?? []) ends.add(end);
    const owner = kind === "route" ? model.routes[key] : model.spans[key];
    if (joinsOf.has(id)) reach(owner.decision);
    const fed =
      kind === "route" ? model.routes[key].span : model.spans[key].feeds;
    if (fed >= 0) addSpan(fed);
  };

  if (target.kind === "route") addRoute(target.key);
  else if (target.kind === "span") addSpan(target.key);
  else if (target.kind === "line")
    for (const key of target.routes) addRoute(key);
  else {
    const node = model.decisionAt[target.decision];
    if (node === undefined) return null;
    addDecision(node);
  }
  for (let next = queue.pop(); next !== undefined; next = queue.pop())
    endOf(next.kind, next.key);
  for (const index of stops) decisions.add(index);

  // The stretches and headings inside what the path covers: a stretch
  // starting in a range and ending in it, a heading starting in one.
  ranges.sort((a, b) => a[0] - b[0]);
  const merged: [number, number][] = [];
  for (const [a, z] of ranges) {
    const last = merged[merged.length - 1];
    if (last !== undefined && a <= last[1] + 1) last[1] = Math.max(last[1], z);
    else merged.push([a, z]);
  }
  const inside = (
    order: readonly number[],
    starts: readonly { readonly start: number; readonly end?: number }[],
  ): Set<number> => {
    const keys: number[] = [];
    for (const [a, z] of merged)
      for (let i = firstStart(order, starts, a); i < order.length; i += 1) {
        const key = order[i];
        const one = starts[key];
        if (one.start > z) break;
        if (one.end === undefined || one.end <= z) keys.push(key);
      }
    return new Set(keys.sort((a, b) => a - b));
  };
  return {
    decisions,
    routes,
    spans,
    runs: inside(runOrder, model.runs),
    returns,
    chapters: inside(chapterOrder, model.chapters),
    joins,
    ends,
    tails,
  };
}

/**
 * The routes' lines a target stands for, by `RouteLine.id`: a choice's
 * all, a route's own, those reading a part that its test tells apart, and
 * a hovered line's routes' together. None for anything else, whose path is
 * the ordinary one.
 */
export function linesOf(model: MapModel, target: LitTarget): number[] {
  const { lines } = model;
  if (lines === undefined) return [];
  const ofRoute = (key: number): readonly number[] => {
    const route = model.routes[key];
    if (route === undefined) return [];
    if (route.part)
      return lines.readingOf(route.decision, route.bundle?.ids ?? []);
    const own = lines.linesOf(route.decision);
    return own.length > 0 ? [own[route.route]] : [];
  };
  if (target.kind === "decision") return [...lines.linesOf(target.decision)];
  if (target.kind === "route") return [...ofRoute(target.key)];
  if (target.kind !== "line") return [];
  const each = target.routes.map(ofRoute);
  return each.some((ids) => ids.length === 0) ? [] : each.flat();
}

/**
 * The path of routes' lines (`LitPath.lines`): everything they run through
 * from their choice to its last effect, whatever else runs beside them
 * left out. Linear in the model.
 */
function linesLit(model: MapModel, lines: ReadonlySet<number>): LitPath {
  const { waysOf, endsOf } = pathIndex(model);
  const lit = {
    decisions: new Set<number>(),
    routes: new Set<number>(),
    spans: new Set<number>(),
    runs: new Set<number>(),
    returns: new Set<number>(),
    chapters: new Set<number>(),
    joins: new Set<number>(),
    ends: new Set<number>(),
    tails: { routes: new Set<number>(), spans: new Set<number>() },
    lines,
  };
  const has = (bundle: Bundle | undefined) => bundleLit(lit, bundle);
  const take = (
    list: readonly { readonly bundle?: Bundle }[],
    to: Set<number>,
  ) => {
    list.forEach((one, key) => {
      if (has(one.bundle)) to.add(key);
    });
  };
  for (const node of model.decisions)
    if (has(node.bundle)) lit.decisions.add(node.index);
  take(model.routes, lit.routes);
  take(model.spans, lit.spans);
  take(model.runs, lit.runs);
  take(model.chapters, lit.chapters);
  // What ends them: a way back, or an end mark.
  const stop = (kind: "route" | "span", key: number) => {
    const own = kind === "route" ? model.routes[key] : model.spans[key];
    if (!has(own.out)) return;
    for (const way of waysOf.get(idOf(kind, key)) ?? []) lit.returns.add(way);
    for (const end of endsOf.get(idOf(kind, key)) ?? []) lit.ends.add(end);
  };
  model.routes.forEach((_, key) => {
    stop("route", key);
  });
  model.spans.forEach((_, key) => {
    stop("span", key);
  });
  for (const link of model.links) {
    if (link.kind !== "join" || !has(link.bundle)) continue;
    const { of } = link;
    if (of === undefined || of.kind === "return") continue;
    lit.joins.add(
      of.kind === "test"
        ? of.key
        : of.kind === "route"
          ? model.routes[of.key].decision
          : model.spans[of.key].decision,
    );
  }
  const last = model.runs[model.runs.length - 1];
  if (
    last !== undefined &&
    last.end === model.itemCount - 1 &&
    has(last.bundle)
  )
    model.endOwners.forEach((of, key) => {
      if (of === null) lit.ends.add(key);
    });
  return lit;
}

/**
 * Which routes each line lights (Phase 63 item 12i), by position in
 * `MapModel.routes`, ascending: those whose own path from their pill
 * (`litPath`) takes in the line, but a route holding the line's own route
 * or shared span inside it (deeper, in one of its nested choices) when a
 * route inside it lights the line too: that one says more, where the
 * holder's path takes in everything inside it (hovering a line inside
 * Route 3 would light all Route 3). Per stretch (by position in
 * `MapModel.runs`; its own route or span the innermost holding its
 * items), per connector (`MapModel.links`: a bare join line as its
 * stretch, `MapLink.run`; else its owner's, a way back's the route or
 * span it leaves), per "continues" tick (`MapModel.ticks`) and per
 * chapter heading's leads (`MapModel.chapters`). Lines lighting the same
 * routes share one array. Made once per model; linear in the routes'
 * paths together.
 */
export interface LineRoutes {
  readonly runs: readonly (readonly number[])[];
  readonly links: readonly (readonly number[])[];
  readonly ticks: readonly (readonly number[])[];
  readonly chapters: readonly (readonly number[])[];
}

const lineRoutesMade = new WeakMap<MapModel, LineRoutes>();

export function lineRoutes(model: MapModel): LineRoutes {
  const made = lineRoutesMade.get(model);
  if (made !== undefined) return made;
  const lists = (n: number) => Array.from({ length: n }, (): number[] => []);
  const runs = lists(model.runs.length);
  const chapters = lists(model.chapters.length);
  const returns = lists(model.returns.length);
  const routeFull = lists(model.routes.length);
  const routeTail = lists(model.routes.length);
  const spanFull = lists(model.spans.length);
  const spanTail = lists(model.spans.length);
  // A way back that ends routes' lines: those routes, by their pills.
  const pills = pillsOf(model);
  model.returns.forEach(({ of }, k) => {
    const from = of.kind === "route" ? model.routes : model.spans;
    for (const id of from[of.key].out?.ids ?? []) returns[k].push(...pills[id]);
  });
  for (let key = 0; key < model.routes.length; key += 1) {
    // A route with lines of its own lights those (`lineGrid` has them).
    if (linesOf(model, { kind: "route", key }).length > 0) continue;
    const lit = litPath(model, { kind: "route", key });
    if (lit === null) continue;
    for (const k of lit.runs) runs[k].push(key);
    for (const k of lit.chapters) chapters[k].push(key);
    for (const k of lit.returns) returns[k].push(key);
    for (const k of lit.routes) routeFull[k].push(key);
    for (const k of lit.spans) spanFull[k].push(key);
    for (const k of lit.tails.routes) routeTail[k].push(key);
    for (const k of lit.tails.spans) spanTail[k].push(key);
  }
  // Each line's own route or span (`idOf`), null on the main line: a
  // stretch's or heading's, the innermost whose items hold its start (the
  // ranges nest), found in one sweep in start order.
  const ranges = [
    ...model.routes.map((r, key) => ({ id: idOf("route", key), r })),
    ...model.spans.map((r, key) => ({ id: idOf("span", key), r })),
  ].sort(
    (a, b) => a.r.startIndex - b.r.startIndex || b.r.endIndex - a.r.endIndex,
  );
  const homes = (starts: readonly { readonly start: number }[]) => {
    const out: (number | null)[] = starts.map(() => null);
    const order = starts
      .map((_, i) => i)
      .sort((a, b) => starts[a].start - starts[b].start);
    const open: { id: number; end: number }[] = [];
    let next = 0;
    for (const i of order) {
      const at = starts[i].start;
      while (next < ranges.length && ranges[next].r.startIndex <= at) {
        const { id, r } = ranges[next];
        while (open.length > 0 && open[open.length - 1].end < r.startIndex)
          open.pop();
        open.push({ id, end: r.endIndex });
        next += 1;
      }
      while (open.length > 0 && open[open.length - 1].end < at) open.pop();
      out[i] = open.length > 0 ? open[open.length - 1].id : null;
    }
    return out;
  };
  const runHome = homes(model.runs);
  const chapterHome = homes(model.chapters);
  const rangeOf = (id: number) =>
    id >= 0 ? model.routes[id] : model.spans[-1 - id];
  /** Whether route or span `id` lies inside route `key` (not it). */
  const within = (id: number, key: number) => {
    if (id === key) return false;
    const a = rangeOf(id);
    const b = model.routes[key];
    return a.startIndex >= b.startIndex && a.endIndex <= b.endIndex;
  };
  // One array per distinct set of routes; each set as a line with its own
  // route or span `home` lights it.
  const shared = new Map<string, readonly number[]>();
  const intern = (list: readonly number[]): readonly number[] => {
    const id = list.join(",");
    const known = shared.get(id);
    if (known !== undefined) return known;
    shared.set(id, list);
    return list;
  };
  const kept = new Map<string, readonly number[]>();
  const keep = (list: readonly number[], home: number | null) => {
    if (home === null || list.length < 2) return intern(list);
    const id = `${home}|${list.join(",")}`;
    const known = kept.get(id);
    if (known !== undefined) return known;
    const out = intern(
      list.filter(
        (key) =>
          !(
            within(home, key) &&
            list.some((other) => other !== key && within(other, key))
          ),
      ),
    );
    kept.set(id, out);
    return out;
  };
  const union = (a: readonly number[], b: readonly number[]) =>
    b.length === 0
      ? a
      : a.length === 0
        ? b
        : [...new Set([...a, ...b])].sort((x, y) => x - y);
  const owned = (of: LinkOwner | undefined, kind: LinkKind) => {
    if (of === undefined) return intern([]);
    if (of.kind === "return") {
      const way = model.returns[of.key];
      return keep(returns[of.key], idOf(way.of.kind, way.of.key));
    }
    if (of.kind === "test") return intern([]);
    const tail = kind !== "branch";
    if (of.kind === "route")
      return keep(
        union(routeFull[of.key], tail ? routeTail[of.key] : []),
        idOf("route", of.key),
      );
    return keep(
      union(spanFull[of.key], tail ? spanTail[of.key] : []),
      idOf("span", of.key),
    );
  };
  const runSets = runs.map((list, k) => keep(list, runHome[k]));
  const lines: LineRoutes = {
    runs: runSets,
    links: model.links.map((link) =>
      link.run !== undefined ? runSets[link.run] : owned(link.of, link.kind),
    ),
    ticks: model.ticks.map((tick) =>
      tick.line === "run" ? runSets[tick.run] : owned(tick.of, "join"),
    ),
    chapters: chapters.map((list, k) => keep(list, chapterHome[k])),
  };
  lineRoutesMade.set(model, lines);
  return lines;
}

/**
 * The lines as straight segments for `lineAt`, in a grid of `LINE_CELL`
 * world units: each segment's ends (x0 y0 x1 y1) and routes
 * (`LineRoutes`), and per cell the segments touching it.
 */
interface LineGrid {
  readonly segs: Float64Array;
  readonly routes: readonly (readonly number[])[];
  /** For the routes of a strand's lines, the choices they are of. */
  readonly strands: ReadonlyMap<readonly number[], readonly number[]>;
  readonly cells: ReadonlyMap<number, readonly number[]>;
}

const LINE_CELL = 64;
/** How many straight pieces a curve is drawn with for `lineAt`. */
const CURVE_STEPS = 8;
const lineGrids = new WeakMap<MapModel, LineGrid>();

/**
 * An SVG path's lines as straight segments (x0 y0 x1 y1 each), for the
 * commands the map's lines use: M, L, H, V, Q, C and Z, and h and l.
 * Curves as `CURVE_STEPS` pieces. Pure.
 */
export function pathSegments(d: string): number[] {
  const out: number[] = [];
  const tokens = d.match(/[A-Za-z]|-?\d*\.?\d+(?:e[-+]?\d+)?/g) ?? [];
  let i = 0;
  let x = 0;
  let y = 0;
  let sx = 0;
  let sy = 0;
  let cmd = "";
  const num = () => Number(tokens[i++]);
  const to = (nx: number, ny: number) => {
    out.push(x, y, nx, ny);
    x = nx;
    y = ny;
  };
  while (i < tokens.length) {
    if (/[A-Za-z]/.test(tokens[i])) cmd = tokens[i++];
    if (cmd === "M") {
      x = num();
      y = num();
      sx = x;
      sy = y;
      cmd = "L";
    } else if (cmd === "L") to(num(), num());
    else if (cmd === "l") {
      const dx = num();
      to(x + dx, y + num());
    } else if (cmd === "H") to(num(), y);
    else if (cmd === "h") to(x + num(), y);
    else if (cmd === "V") to(x, num());
    else if (cmd === "Q" || cmd === "C") {
      const pts = [x, y];
      for (let k = cmd === "Q" ? 4 : 6; k > 0; k -= 1) pts.push(num());
      const n = pts.length / 2 - 1;
      for (let s = 1; s <= CURVE_STEPS; s += 1) {
        const t = s / CURVE_STEPS;
        // De Casteljau's rule.
        const p = pts.slice();
        for (let r = n; r > 0; r -= 1)
          for (let k = 0; k < r; k += 1) {
            p[2 * k] += (p[2 * k + 2] - p[2 * k]) * t;
            p[2 * k + 1] += (p[2 * k + 3] - p[2 * k + 1]) * t;
          }
        out.push(x, y, p[0], p[1]);
        x = p[0];
        y = p[1];
      }
      // The curve ends exactly on its end point.
      out[out.length - 2] = pts[pts.length - 2];
      out[out.length - 1] = pts[pts.length - 1];
      x = pts[pts.length - 2];
      y = pts[pts.length - 1];
    } else if (cmd === "Z" || cmd === "z") to(sx, sy);
    else break;
  }
  return out;
}

/** For each route's line, its route's pill: a line lights as its pill does. */
function pillsOf(model: MapModel): number[][] {
  return (model.lines?.lines ?? []).map(({ choice, route }) => {
    const key = model.decisionAt[choice]?.routes[route];
    return key === undefined ? [] : [key];
  });
}

function lineGrid(model: MapModel): LineGrid {
  const made = lineGrids.get(model);
  if (made !== undefined) return made;
  const by = lineRoutes(model);
  const pills = pillsOf(model);
  const segs: number[] = [];
  const routes: (readonly number[])[] = [];
  const add = (list: readonly number[], set: readonly number[]) => {
    for (let k = 0; k < list.length; k += 4) {
      segs.push(list[k], list[k + 1], list[k + 2], list[k + 3]);
      routes.push(set);
    }
  };
  // A strand lights the routes of all the lines in it.
  const strands = new Map<readonly number[], readonly number[]>();
  const strandOf = new Map<string, readonly number[]>();
  const of = (holds: readonly number[]): readonly number[] => {
    if (holds.length === 1) return pills[holds[0]];
    const id = holds.join();
    const known = strandOf.get(id);
    if (known !== undefined) return known;
    const all = holds.flatMap((line) => pills[line]);
    const choices = new Set(all.map((key) => model.routes[key].decision));
    strandOf.set(id, all);
    strands.set(all, [...choices]);
    return all;
  };
  const along = (
    bundle: Bundle | undefined,
    y: number,
    ordinary: readonly number[],
    list: (y: number) => number[],
  ) => {
    if (bundle === undefined) add(list(y), ordinary);
    else for (const { holds, dy } of bundle.drawn) add(list(y + dy), of(holds));
  };
  model.runs.forEach((run, k) => {
    for (const p of run.pieces)
      along(run.bundle, p.y, by.runs[k], (y) => [p.x0, y, p.x1, y]);
  });
  const legs = (list: readonly MapLeg[]) => {
    for (const { holds, among = holds, d } of list)
      add(pathSegments(d), of(among));
  };
  model.links.forEach((link, k) => {
    if (link.legs !== undefined) legs(link.legs);
    else add(pathSegments(link.d), by.links[k]);
  });
  model.ticks.forEach((tick, k) => {
    const paths = tickPaths(tick);
    if (paths.legs !== undefined) legs(paths.legs);
    else add(pathSegments(paths.stub), by.ticks[k]);
  });
  const { w, lead } = CHAPTER;
  model.chapters.forEach((c, k) => {
    along(c.bundle, c.y, by.chapters[k], (y) => [
      ...[c.x, y, c.x + lead, y],
      ...[c.x + w - lead, y, c.x + w, y],
    ]);
  });
  const cells = new Map<number, number[]>();
  const cellOf = (v: number) => Math.max(0, Math.floor(v / LINE_CELL));
  for (let s = 0; s < routes.length; s += 1) {
    const x0 = segs[4 * s];
    const y0 = segs[4 * s + 1];
    const x1 = segs[4 * s + 2];
    const y1 = segs[4 * s + 3];
    for (
      let cy = cellOf(Math.min(y0, y1));
      cy <= cellOf(Math.max(y0, y1));
      cy += 1
    )
      for (
        let cx = cellOf(Math.min(x0, x1));
        cx <= cellOf(Math.max(x0, x1));
        cx += 1
      ) {
        const key = cy * 65536 + cx;
        const list = cells.get(key);
        if (list === undefined) cells.set(key, [s]);
        else list.push(s);
      }
  }
  const grid: LineGrid = {
    segs: Float64Array.from(segs),
    routes,
    strands,
    cells,
  };
  lineGrids.set(model, grid);
  return grid;
}

/**
 * Half a line's hit area, in CSS pixels (Phase 63 item 12i): a line is
 * hovered within this of its middle, 11 px across at any scale.
 */
export const LINE_HIT_PX = 5.5;

/**
 * The routes the line under world point (wx, wy) lights (`LineRoutes`),
 * or null where no line is within `LINE_HIT_PX` screen pixels (`px`: a
 * screen pixel in world units). Lines drawn over one another (a shared
 * lane, the curves leaving one choice) within a pixel of the nearest one
 * light their routes together; a line no route's path takes in gives an
 * empty list. What lies over the lines (nodes, cards) is the caller's to
 * test first. The lines are laid out for it once per model.
 */
export function lineAt(
  model: MapModel,
  wx: number,
  wy: number,
  px: number,
): readonly number[] | null {
  const found = linesNear(model, wx, wy, px);
  if (found.length === 0) return null;
  const { routes } = lineGrid(model);
  const keys = new Set<number>();
  for (const { s, d } of found)
    if (d <= found[0].d + px) for (const key of routes[s]) keys.add(key);
  return [...keys].sort((a, b) => a - b);
}

/**
 * The choices, by machine index, whose routes' lines are folded into the
 * strand under a world point, in story order; null where the nearest line
 * is not a strand of several. As `lineAt`.
 */
export function strandAt(
  model: MapModel,
  wx: number,
  wy: number,
  px: number,
): readonly number[] | null {
  const [nearest] = linesNear(model, wx, wy, px);
  if (nearest === undefined) return null;
  const { routes, strands } = lineGrid(model);
  return strands.get(routes[nearest.s]) ?? null;
}

/** The segments of lines within `LINE_HIT_PX` of a point, nearest first. */
function linesNear(
  model: MapModel,
  wx: number,
  wy: number,
  px: number,
): { s: number; d: number }[] {
  const { segs, cells } = lineGrid(model);
  const reach = LINE_HIT_PX * px;
  const found: { s: number; d: number }[] = [];
  const seen = new Set<number>();
  const lo = (v: number) => Math.max(0, Math.floor((v - reach) / LINE_CELL));
  const hi = (v: number) => Math.max(0, Math.floor((v + reach) / LINE_CELL));
  for (let cy = lo(wy); cy <= hi(wy); cy += 1)
    for (let cx = lo(wx); cx <= hi(wx); cx += 1)
      for (const s of cells.get(cy * 65536 + cx) ?? []) {
        if (seen.has(s)) continue;
        seen.add(s);
        const x0 = segs[4 * s];
        const y0 = segs[4 * s + 1];
        const dx = segs[4 * s + 2] - x0;
        const dy = segs[4 * s + 3] - y0;
        const len = dx * dx + dy * dy;
        const t =
          len === 0
            ? 0
            : Math.max(0, Math.min(1, ((wx - x0) * dx + (wy - y0) * dy) / len));
        const d = Math.hypot(wx - x0 - t * dx, wy - y0 - t * dy);
        if (d <= reach) found.push({ s, d });
      }
  return found.sort((a, b) => a.d - b.d);
}

/** One bookmark's card on the map, world units. */
export interface CardSlot {
  /** The card's left and top edges. */
  readonly x: number;
  readonly y: number;
  /** Its centre, on its stretch's line at its screen's place. */
  readonly cx: number;
  readonly cy: number;
}

/**
 * Each bookmark's card, in the order given: on the stretch `layOutStrip`
 * sized for it (the one holding its item, else the nearest before it),
 * side by side in story order (item order; on one screen, oldest first),
 * centred on the line, each on the piece of a cut stretch holding it
 * (`pointAlong`). Null for an item outside the manifest, or a
 * bookmark beyond those the model was built with. Linear in bookmarks
 * (plus a sort).
 */
export function cardSlots(
  model: MapModel,
  bookmarks: readonly { itemIndex: number; timestampMs: number }[],
): (CardSlot | null)[] {
  const out: (CardSlot | null)[] = bookmarks.map(() => null);
  const byRun = new Map<MapRun, number[]>();
  bookmarks.forEach((b, i) => {
    const index = b.itemIndex;
    if (!Number.isInteger(index) || index < 0 || index >= model.itemCount)
      return;
    const run = runAt(model.runs, index);
    if (run === undefined) return;
    const list = byRun.get(run) ?? [];
    list.push(i);
    byRun.set(run, list);
  });
  for (const [run, list] of byRun) {
    list.sort(
      (a, b) =>
        bookmarks[a].itemIndex - bookmarks[b].itemIndex ||
        bookmarks[a].timestampMs - bookmarks[b].timestampMs ||
        a - b,
    );
    list.forEach((i, j) => {
      if (j >= run.bookmarks.length) return;
      const c = pointAlong(run, cardAlong(run, j));
      out[i] = { x: c.x - CARD.w / 2, y: c.y - CARD.h / 2, cx: c.x, cy: c.y };
    });
  }
  return out;
}
